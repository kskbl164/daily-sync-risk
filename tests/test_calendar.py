from datetime import UTC, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from daily_sync_risk.calendar import load_ics, parse_ics
from daily_sync_risk.errors import InputError

REPO_ROOT = Path(__file__).resolve().parents[1]
SAMPLE_ICS = REPO_ROOT / "examples" / "sample.ics"
SH = ZoneInfo("Asia/Shanghai")


def _by_uid(events):
    return {event.uid: event for event in events}


def test_load_sample_calendar():
    events, issues = load_ics(SAMPLE_ICS)
    assert len(events) == 6

    event = _by_uid(events)["evt-daily-sync"]
    assert event.title == "每日同步会"
    assert event.start is not None and event.start.kind == "zoned"
    assert event.start.tzid == "Asia/Shanghai"
    assert event.start.value == datetime(2026, 12, 21, 9, 0, tzinfo=SH)
    assert event.end is not None and event.end.value == datetime(2026, 12, 21, 9, 30, tzinfo=SH)
    assert [attendee.identifier for attendee in event.attendees] == [
        "alice@example.com",
        "bob@example.com",
    ]
    assert event.attendees[0].display == "Alice"
    assert event.organizer is not None and event.organizer.display == "Alice"
    assert event.team_units == ("platform",)
    assert "同步进度和阻塞项" in (event.description or "")
    assert event.has_reliable_time

    # 浮动时间与全天事件都会产生数据问题
    messages = [issue.message for issue in issues]
    assert any("时区" in message for message in messages)
    assert any("全天" in message for message in messages)


def test_floating_event_is_flagged_not_guessed():
    events, issues = load_ics(SAMPLE_ICS)
    event = _by_uid(events)["evt-floating"]
    assert event.start is not None and event.start.kind == "floating"
    assert event.start.value is not None and event.start.value.tzinfo is None
    assert not event.has_reliable_time
    assert any("时区" in issue.message for issue in issues if issue.item == "evt-floating")
    # 折行被正确拼接
    assert "需要用户确认时区" in (event.description or "")


def test_all_day_event_flagged_and_excluded_from_overlap():
    events, issues = load_ics(SAMPLE_ICS)
    event = _by_uid(events)["evt-all-day"]
    assert event.start is not None and event.start.kind == "date"
    assert event.end is not None
    assert event.start.value is not None and event.end.value is not None
    assert event.end.value - event.start.value == timedelta(days=1)
    assert not event.has_reliable_time
    assert any("全天" in issue.message for issue in issues if issue.item == "evt-all-day")


def test_utc_event_keeps_utc_meaning():
    events, _issues = load_ics(SAMPLE_ICS)
    event = _by_uid(events)["evt-utc"]
    assert event.start is not None and event.start.kind == "utc"
    assert event.start.tzid == "UTC"
    assert event.start.value == datetime(2026, 12, 23, 8, 0, tzinfo=UTC)
    assert event.has_reliable_time


def test_unknown_tzid_is_reported():
    events, issues = load_ics(REPO_ROOT / "tests" / "fixtures" / "mini.ics")
    event = _by_uid(events)["fixture-unknown-tz"]
    assert event.start is not None and event.start.kind == "unknown_tz"
    assert not event.has_reliable_time
    assert any("TZID" in issue.message for issue in issues)


def test_duration_and_recurrence():
    text = """BEGIN:VCALENDAR
BEGIN:VEVENT
UID:dur-1
SUMMARY:Duration event
DTSTART;TZID=Asia/Shanghai:20261221T090000
DURATION:PT45M
END:VEVENT
BEGIN:VEVENT
UID:rec-1
SUMMARY:Recurring event
DTSTART;TZID=Asia/Shanghai:20261222T100000
DTEND;TZID=Asia/Shanghai:20261222T103000
RRULE:FREQ=WEEKLY
END:VEVENT
END:VCALENDAR
"""
    events, issues = parse_ics(text)
    by_uid = _by_uid(events)

    duration_event = by_uid["dur-1"]
    assert duration_event.start is not None and duration_event.end is not None
    assert duration_event.end.value - duration_event.start.value == timedelta(minutes=45)

    recurring = by_uid["rec-1"]
    assert recurring.recurring
    assert not recurring.has_reliable_time
    assert any("重复" in issue.message for issue in issues if issue.item == "rec-1")


def test_invalid_time_and_missing_uid_are_reported():
    text = """BEGIN:VCALENDAR
BEGIN:VEVENT
SUMMARY:No UID, bad start
DTSTART:20261340T090000
DTEND:20261340T100000
END:VEVENT
END:VCALENDAR
"""
    events, issues = parse_ics(text)
    assert len(events) == 1
    assert events[0].uid.startswith("event:no-uid-")
    assert events[0].start is not None and events[0].start.kind == "invalid"
    messages = [issue.message for issue in issues]
    assert any("UID" in message for message in messages)
    assert any(("无法解析" in message or "不合法" in message) for message in messages)


def test_missing_start_and_end_before_start():
    text = """BEGIN:VCALENDAR
BEGIN:VEVENT
UID:bad-1
SUMMARY:Ends before start
DTSTART;TZID=Asia/Shanghai:20261221T100000
DTEND;TZID=Asia/Shanghai:20261221T090000
END:VEVENT
BEGIN:VEVENT
UID:no-start
SUMMARY:No start
END:VEVENT
END:VCALENDAR
"""
    events, issues = parse_ics(text)
    by_uid = _by_uid(events)
    assert not by_uid["bad-1"].has_reliable_time
    assert any(issue.item == "bad-1" and "早于" in issue.message for issue in issues)
    assert any(issue.item == "no-start" and "缺少开始时间" in issue.message for issue in issues)


def test_load_missing_file(tmp_path):
    with pytest.raises(InputError):
        load_ics(tmp_path / "does-not-exist.ics")
