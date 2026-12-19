"""iCalendar (.ics) 解析。

目标是“忠实地读取并标注问题”，而不是猜测缺失信息：
- 没有 TZID 也不是 UTC 的时间记为 floating（自由时间），不参与日程重叠判断；
- 不认识的 TZID 记为 unknown_tz，同样不参与判断；
- 重复事件（RRULE/RDATE）不展开重复实例，跳过并标记；
- 仅日期事件记为 date（全天），不参与时间重叠判断。
"""

from __future__ import annotations

import re
from datetime import UTC, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from .errors import InputError
from .models import Attendee, CalendarEvent, EventTime, Issue


def _unfold(text: str) -> list[str]:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    lines: list[str] = []
    for raw in text.split("\n"):
        if raw[:1] in (" ", "\t") and lines:
            lines[-1] += raw[1:]
        else:
            lines.append(raw)
    return lines


def _split_outside_quotes(text: str, sep: str) -> list[str]:
    parts: list[str] = []
    buf: list[str] = []
    in_quotes = False
    for ch in text:
        if ch == '"':
            in_quotes = not in_quotes
            buf.append(ch)
        elif ch == sep and not in_quotes:
            parts.append("".join(buf))
            buf = []
        else:
            buf.append(ch)
    parts.append("".join(buf))
    return parts


def _parse_content_line(line: str) -> tuple[str, dict[str, str], str]:
    colon = -1
    in_quotes = False
    for idx, ch in enumerate(line):
        if ch == '"':
            in_quotes = not in_quotes
        elif ch == ":" and not in_quotes:
            colon = idx
            break
    if colon < 0:
        raise ValueError("缺少冒号分隔符")
    left = line[:colon]
    value = line[colon + 1 :]
    segments = _split_outside_quotes(left, ";")
    name = segments[0].strip().upper()
    if not name:
        raise ValueError("属性名为空")
    params: dict[str, str] = {}
    for segment in segments[1:]:
        if "=" in segment:
            key, val = segment.split("=", 1)
            params[key.strip().upper()] = val.strip().strip('"')
    return name, params, value


def _unescape_text(value: str) -> str:
    def repl(match: re.Match[str]) -> str:
        token = match.group(1)
        return {"n": "\n", "N": "\n", ",": ",", ";": ";", "\\": "\\"}.get(token, match.group(0))

    return re.sub(r"\\([nN,;\\])", repl, value)


_DATETIME_RE = re.compile(r"^(\d{4})(\d{2})(\d{2})T(\d{2})(\d{2})(\d{2})?(Z?)$")
_DATE_RE = re.compile(r"^(\d{4})(\d{2})(\d{2})$")
_DURATION_RE = re.compile(r"^([+-])?P(?:(\d+)W)?(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?$")


def _parse_event_time(params: dict[str, str], raw: str) -> tuple[EventTime, str | None]:
    """返回 (EventTime, 问题说明)。问题说明为 None 表示没有需要报告的问题。"""
    value = raw.strip()
    value_type = params.get("VALUE", "").upper()
    tzid = params.get("TZID")

    date_match = _DATE_RE.match(value)
    if date_match or value_type == "DATE":
        if not date_match:
            return EventTime(raw=value, value=None, kind="invalid", tzid=tzid), f"无法解析日期值「{value}」，需确认。"
        year, month, day = (int(date_match.group(i)) for i in (1, 2, 3))
        try:
            dt = datetime(year, month, day)
        except ValueError:
            return EventTime(raw=value, value=None, kind="invalid", tzid=tzid), f"日期值「{value}」不合法，需确认。"
        return EventTime(raw=value, value=dt, kind="date", tzid=tzid), None

    match = _DATETIME_RE.match(value)
    if not match:
        return EventTime(raw=value, value=None, kind="invalid", tzid=tzid), f"无法解析时间值「{value}」，需确认。"

    year = int(match.group(1))
    month = int(match.group(2))
    day = int(match.group(3))
    hour = int(match.group(4))
    minute = int(match.group(5))
    second = int(match.group(6) or "0")
    is_utc = match.group(7) == "Z"
    try:
        naive = datetime(year, month, day, hour, minute, second)
    except ValueError:
        return EventTime(raw=value, value=None, kind="invalid", tzid=tzid), f"时间值「{value}」不合法，需确认。"

    if is_utc:
        return EventTime(raw=value, value=naive.replace(tzinfo=UTC), kind="utc", tzid="UTC"), None
    if tzid:
        try:
            zone = ZoneInfo(tzid)
        except (ZoneInfoNotFoundError, ValueError):
            return (
                EventTime(raw=value, value=naive, kind="unknown_tz", tzid=tzid),
                f"时区 TZID「{tzid}」无法识别，未做换算，需确认。",
            )
        return EventTime(raw=value, value=naive.replace(tzinfo=zone), kind="zoned", tzid=tzid), None
    return (
        EventTime(raw=value, value=naive, kind="floating", tzid=None),
        "事件时间未指定时区（floating time），无法可靠换算，需确认。",
    )


def _parse_duration(value: str) -> timedelta | None:
    match = _DURATION_RE.match(value.strip())
    if not match:
        return None
    if not any(match.groups()[1:]):
        return None
    sign = -1 if match.group(1) == "-" else 1
    weeks, days, hours, minutes, seconds = (int(g) if g else 0 for g in match.groups()[1:])
    return sign * timedelta(weeks=weeks, days=days, hours=hours, minutes=minutes, seconds=seconds)


def _parse_attendee(params: dict[str, str], value: str) -> Attendee:
    raw = value.strip()
    identifier = raw
    if raw.lower().startswith("mailto:"):
        identifier = raw[7:]
    identifier = identifier.strip().lower()
    display = params.get("CN")
    if display:
        display = _unescape_text(display)
    return Attendee(identifier=identifier, display=display)


def _parse_event(lines: list[str], source: str, index: int) -> tuple[CalendarEvent | None, list[Issue]]:
    issues: list[Issue] = []
    bad_lines: list[str] = []
    props: list[tuple[str, dict[str, str], str]] = []
    for line in lines:
        try:
            props.append(_parse_content_line(line))
        except ValueError:
            bad_lines.append(line)

    first: dict[str, tuple[dict[str, str], str]] = {}
    repeated: dict[str, list[tuple[dict[str, str], str]]] = {}
    for name, params, value in props:
        first.setdefault(name, (params, value))
        repeated.setdefault(name, []).append((params, value))

    uid_entry = first.get("UID")
    uid = uid_entry[1].strip() if uid_entry else ""
    locator = f"event:no-uid-{index}"
    if not uid:
        uid = locator
        issues.append(Issue(source, locator, "UID", "事件缺少 UID，已使用位置标识代替。需确认。"))
    for bad_line in bad_lines:
        issues.append(Issue(source, uid, "line", f"无法解析的属性行已忽略：{bad_line[:80]}"))

    title_entry = first.get("SUMMARY")
    title = _unescape_text(title_entry[1]).strip() if title_entry else ""
    if not title:
        issues.append(Issue(source, uid, "SUMMARY", "事件缺少标题。需确认。"))

    seen_problems: set[str] = set()

    def parse_time_prop(name: str) -> EventTime | None:
        entry = first.get(name)
        if entry is None:
            return None
        params, value = entry
        event_time, problem = _parse_event_time(params, value)
        if problem and problem not in seen_problems:
            seen_problems.add(problem)
            issues.append(Issue(source, uid, name, problem))
        return event_time

    start = parse_time_prop("DTSTART")
    if start is None:
        issues.append(Issue(source, uid, "DTSTART", "事件缺少开始时间（DTSTART），未参与冲突检查。需确认。"))
    elif start.kind == "date":
        issues.append(
            Issue(
                source,
                uid,
                "DTSTART",
                "全天事件（仅日期）没有具体时间，未参与日程冲突检查。需确认。",
            )
        )

    end = parse_time_prop("DTEND")
    if end is None:
        duration_entry = first.get("DURATION")
        if duration_entry is not None:
            duration = _parse_duration(duration_entry[1])
            if duration is None:
                issues.append(
                    Issue(source, uid, "DURATION", f"无法解析时长「{duration_entry[1]}」。需确认。")
                )
            elif start is not None and start.value is not None:
                end = EventTime(
                    raw=f"duration:{duration_entry[1].strip()}",
                    value=start.value + duration,
                    kind=start.kind,
                    tzid=start.tzid,
                )
        elif start is not None and start.value is not None:
            # RFC 5545：没有 DTEND/DURATION 时，DATE-TIME 事件默认与开始同时结束；
            # DATE（全天）事件默认持续一天。
            if start.kind == "date":
                end_value = start.value + timedelta(days=1)
            else:
                end_value = start.value
            end = EventTime(raw="", value=end_value, kind=start.kind, tzid=start.tzid)

    if start is not None and end is not None and start.value is not None and end.value is not None:
        start_aware = start.value.tzinfo is not None
        end_aware = end.value.tzinfo is not None
        if start_aware != end_aware:
            issues.append(
                Issue(
                    source,
                    uid,
                    "DTSTART/DTEND",
                    "开始与结束的时区信息不一致，无法换算，未参与日程冲突检查。需确认。",
                )
            )
        elif end.value < start.value:
            issues.append(
                Issue(source, uid, "DTEND", "结束时间早于开始时间，未参与日程冲突检查。需确认。")
            )

    recurring = ("RRULE" in first) or ("RDATE" in first)
    if recurring:
        issues.append(
            Issue(
                source,
                uid,
                "RRULE",
                "事件包含重复规则（RRULE/RDATE），本工具未展开重复实例，未参与日程冲突检查。需确认。",
            )
        )

    attendees: list[Attendee] = []
    seen_attendees: set[str] = set()
    for params, value in repeated.get("ATTENDEE", []):
        attendee = _parse_attendee(params, value)
        if attendee.identifier and attendee.identifier not in seen_attendees:
            seen_attendees.add(attendee.identifier)
            attendees.append(attendee)

    organizer = None
    organizer_entry = first.get("ORGANIZER")
    if organizer_entry is not None:
        organizer = _parse_attendee(organizer_entry[0], organizer_entry[1])

    teams: list[str] = []
    for _params, value in repeated.get("X-TEAM", []):
        for part in value.split(","):
            team = part.strip().lower()
            if team and team not in teams:
                teams.append(team)
    for _params, value in repeated.get("CATEGORIES", []):
        for part in value.split(","):
            token = part.strip()
            if token.lower().startswith("team:"):
                team = token.split(":", 1)[1].strip().lower()
                if team and team not in teams:
                    teams.append(team)

    description_entry = first.get("DESCRIPTION")
    description = _unescape_text(description_entry[1]).strip() if description_entry else ""
    if not description:
        description = None

    event = CalendarEvent(
        uid=uid,
        title=title,
        start=start,
        end=end,
        organizer=organizer,
        attendees=tuple(attendees),
        description=description,
        team_units=tuple(teams),
        recurring=recurring,
        source=source,
    )
    return event, issues


def parse_ics(text: str, source: str = "calendar.ics") -> tuple[list[CalendarEvent], list[Issue]]:
    """解析 iCalendar 文本，返回事件和需要确认的数据问题。"""
    lines = _unfold(text)
    events: list[CalendarEvent] = []
    issues: list[Issue] = []
    current: list[str] | None = None
    in_valarm = False
    event_index = 0

    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue
        upper = stripped.upper()
        if upper == "BEGIN:VEVENT":
            current = []
            in_valarm = False
            continue
        if current is None:
            continue
        if upper == "END:VEVENT":
            event_index += 1
            event, event_issues = _parse_event(current, source, event_index)
            if event is not None:
                events.append(event)
            issues.extend(event_issues)
            current = None
            in_valarm = False
            continue
        if upper == "BEGIN:VALARM":
            in_valarm = True
            continue
        if upper == "END:VALARM":
            in_valarm = False
            continue
        if not in_valarm:
            current.append(stripped)

    if current is not None:
        issues.append(
            Issue(
                source,
                f"event:line-{event_index + 1}",
                "VEVENT",
                "VEVENT 未正常结束，已忽略。需确认文件完整性。",
            )
        )
    return events, issues


def load_ics(path: str | Path) -> tuple[list[CalendarEvent], list[Issue]]:
    file_path = Path(path)
    try:
        text = file_path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError) as exc:
        raise InputError(f"无法读取日历文件 {file_path}：{exc}") from exc
    return parse_ics(text, str(file_path))
