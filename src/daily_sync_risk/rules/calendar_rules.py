"""日历规则：同一参与者或同一团队单元的有效事件时间重叠。"""

from __future__ import annotations

from itertools import combinations
from typing import Any

from ..models import CalendarEvent, Risk
from .base import RuleContext, format_display, make_risk, time_evidence


def _event_evidence(event: CalendarEvent, ctx: RuleContext) -> dict[str, Any]:
    return {
        "event_id": event.uid,
        "title": event.title,
        "start": time_evidence(event.start, ctx.display_timezone),
        "end": time_evidence(event.end, ctx.display_timezone),
        "participants": [attendee.identifier for attendee in event.attendees],
        "organizer": event.organizer.identifier if event.organizer else None,
        "team_units": list(event.team_units),
        "source": event.source,
    }


def calendar_overlap(ctx: RuleContext) -> list[Risk]:
    risks: list[Risk] = []
    usable = [event for event in ctx.events if event.has_reliable_time]

    for first, second in combinations(usable, 2):
        if first.start is None or first.end is None or second.start is None or second.end is None:
            continue
        if (
            first.start.value is None
            or first.end.value is None
            or second.start.value is None
            or second.end.value is None
        ):
            continue

        overlap_start = max(first.start.value, second.start.value)
        overlap_end = min(first.end.value, second.end.value)
        if overlap_start >= overlap_end:
            continue

        shared_people = sorted(
            {attendee.identifier for attendee in first.attendees}
            & {attendee.identifier for attendee in second.attendees}
        )
        shared_teams = sorted(set(first.team_units) & set(second.team_units))

        policy = ctx.overlap_policy
        matched_people = shared_people if policy in ("both", "participant") else []
        matched_teams = shared_teams if policy in ("both", "team") else []
        if not matched_people and not matched_teams:
            continue

        people_labels: dict[str, str] = {}
        for event in (first, second):
            for attendee in event.attendees:
                people_labels.setdefault(attendee.identifier, attendee.label)
        matched_people_labels = [people_labels.get(ident, ident) for ident in matched_people]

        shared_parts: list[str] = []
        if matched_people_labels:
            shared_parts.append("共同参与者：" + "、".join(matched_people_labels))
        if matched_teams:
            shared_parts.append("共同团队单元：" + "、".join(matched_teams))

        overlap_minutes = int((overlap_end - overlap_start).total_seconds() // 60)
        reason = (
            f"事件「{first.title or '（无标题）'}」与「{second.title or '（无标题）'}」"
            f"在时间上重叠 {overlap_minutes} 分钟（{'；'.join(shared_parts)}），"
            "可能造成同一参与者或团队需要同时处理两件事。"
        )

        evidence = {
            "display_timezone": ctx.display_timezone_name,
            "overlap_start_display": format_display(overlap_start, ctx.display_timezone),
            "overlap_end_display": format_display(overlap_end, ctx.display_timezone),
            "overlap_minutes": overlap_minutes,
            "event_a": _event_evidence(first, ctx),
            "event_b": _event_evidence(second, ctx),
            "shared_participants": matched_people,
            "shared_team_units": matched_teams,
            "overlap_policy": policy,
            "time_note": "display 字段已换算到显示时区；raw/kind/tzid 保留原始时间写法与时区含义。",
        }
        risks.append(
            make_risk(
                ctx,
                rule="calendar_overlap",
                affected_items=[first.uid, second.uid],
                reason=reason,
                evidence=evidence,
                recommendation="确认是否需要调整其中一个日程，或明确各自的实际出席人；如果时间可以错开，请更新日历。",
                confidence="high",
            )
        )
    return risks
