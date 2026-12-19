from datetime import date, datetime
from zoneinfo import ZoneInfo

from daily_sync_risk.models import Attendee, CalendarEvent, EventTime, Issue, Task
from daily_sync_risk.rules import DEFAULT_SEVERITIES, RuleContext, evaluate_rules

SH = ZoneInfo("Asia/Shanghai")
ANALYSIS_DATE = date(2026, 12, 19)


def dt(day: int, hour: int, minute: int = 0) -> datetime:
    return datetime(2026, 12, day, hour, minute, tzinfo=SH)


def make_event(uid, title, start, end, attendees=(), teams=(), recurring=False):
    return CalendarEvent(
        uid=uid,
        title=title,
        start=EventTime(
            raw=start.strftime("%Y%m%dT%H%M%S"),
            value=start,
            kind="zoned",
            tzid="Asia/Shanghai",
        ),
        end=EventTime(
            raw=end.strftime("%Y%m%dT%H%M%S"),
            value=end,
            kind="zoned",
            tzid="Asia/Shanghai",
        ),
        organizer=None,
        attendees=tuple(Attendee(ident) for ident in attendees),
        description=None,
        team_units=tuple(teams),
        recurring=recurring,
        source="test.ics",
    )


def make_task(task_id: str, **overrides) -> Task:
    values = dict(
        title=f"Task {task_id}",
        assignee="alice@example.com",
        status="open",
        due_date=None,
        due_date_raw=None,
        blocked=False,
        dependencies=(),
        labels=(),
        updated_at=None,
        source_url=None,
        source="test.json",
    )
    values.update(overrides)
    return Task(id=task_id, **values)


def make_ctx(
    *,
    events=(),
    tasks=(),
    issues=(),
    analysis_date=ANALYSIS_DATE,
    warning_days=3,
    overlap_policy="both",
    blocked_labels=("blocked", "阻塞"),
    overrides=None,
):
    return RuleContext(
        events=tuple(events),
        tasks=tuple(tasks),
        issues=tuple(issues),
        analysis_date=analysis_date,
        display_timezone=SH,
        display_timezone_name="Asia/Shanghai",
        warning_days=warning_days,
        overlap_policy=overlap_policy,
        blocked_labels=frozenset(label.lower() for label in blocked_labels),
        severity_map={**DEFAULT_SEVERITIES, **(overrides or {})},
    )


def by_rule(risks, rule):
    return [risk for risk in risks if risk.rule == rule]


def test_overlap_same_participant():
    events = [
        make_event("a", "A", dt(21, 9, 0), dt(21, 9, 30), attendees=["alice@example.com"]),
        make_event(
            "b",
            "B",
            dt(21, 9, 15),
            dt(21, 10, 0),
            attendees=["alice@example.com", "bob@example.com"],
        ),
    ]
    risks = evaluate_rules(make_ctx(events=events))
    overlaps = by_rule(risks, "calendar_overlap")
    assert len(overlaps) == 1
    risk = overlaps[0]
    assert risk.severity == "high"
    assert risk.confidence == "high"
    assert set(risk.affected_items) == {"a", "b"}
    assert risk.evidence["overlap_minutes"] == 15
    assert risk.evidence["shared_participants"] == ["alice@example.com"]
    assert risk.evidence["shared_team_units"] == []
    assert risk.evidence["display_timezone"] == "Asia/Shanghai"
    assert risk.evidence["event_a"]["start"]["raw"] == "20261221T090000"
    assert risk.evidence["event_a"]["start"]["display"].startswith("2026-12-21T09:00")
    assert risk.evidence["overlap_start_display"].startswith("2026-12-21T09:15")
    # 风险条目必须包含要求的字段
    assert risk.id.startswith("calendar_overlap:")
    assert risk.reason and risk.recommendation


def test_overlap_requires_strict_overlap_and_shared_identity():
    adjacent = [
        make_event("a", "A", dt(21, 9, 0), dt(21, 10, 0), attendees=["alice@example.com"]),
        make_event("b", "B", dt(21, 10, 0), dt(21, 11, 0), attendees=["alice@example.com"]),
    ]
    assert by_rule(evaluate_rules(make_ctx(events=adjacent)), "calendar_overlap") == []

    different_people = [
        make_event("a", "A", dt(21, 9, 0), dt(21, 10, 0), attendees=["alice@example.com"]),
        make_event("b", "B", dt(21, 9, 30), dt(21, 10, 30), attendees=["bob@example.com"]),
    ]
    assert by_rule(evaluate_rules(make_ctx(events=different_people)), "calendar_overlap") == []


def test_overlap_team_policy():
    events = [
        make_event("a", "A", dt(21, 9, 0), dt(21, 9, 50), teams=["platform"]),
        make_event("b", "B", dt(21, 9, 20), dt(21, 10, 0), teams=["platform"]),
    ]
    both = by_rule(evaluate_rules(make_ctx(events=events)), "calendar_overlap")
    assert len(both) == 1
    assert both[0].evidence["shared_team_units"] == ["platform"]
    assert both[0].evidence["shared_participants"] == []

    participant_only = evaluate_rules(make_ctx(events=events, overlap_policy="participant"))
    assert by_rule(participant_only, "calendar_overlap") == []

    team_only = evaluate_rules(make_ctx(events=events, overlap_policy="team"))
    assert len(by_rule(team_only, "calendar_overlap")) == 1


def test_unreliable_or_recurring_events_are_not_compared():
    events = [
        make_event("a", "A", dt(21, 9, 0), dt(21, 10, 0), attendees=["alice@example.com"]),
        make_event(
            "b",
            "B",
            dt(21, 9, 0),
            dt(21, 10, 0),
            attendees=["alice@example.com"],
            recurring=True,
        ),
    ]
    issue = Issue("test.ics", "b", "RRULE", "事件包含重复规则，未参与冲突检查。需确认。")
    risks = evaluate_rules(make_ctx(events=events, issues=[issue]))
    assert by_rule(risks, "calendar_overlap") == []
    confirmation = by_rule(risks, "needs_confirmation")
    assert len(confirmation) == 1
    assert confirmation[0].confidence == "low"


def test_overdue_and_due_soon():
    tasks = [
        make_task("T1", due_date=date(2026, 12, 18), due_date_raw="2026-12-18"),
        make_task("T2", due_date=date(2026, 12, 19), due_date_raw="2026-12-19"),
        make_task("T3", due_date=date(2026, 12, 22), due_date_raw="2026-12-22"),
        make_task("T4", due_date=date(2026, 12, 23), due_date_raw="2026-12-23"),
        make_task("T5", status="done", due_date=date(2026, 12, 10), due_date_raw="2026-12-10"),
    ]
    risks = evaluate_rules(make_ctx(tasks=tasks))

    overdue = by_rule(risks, "task_overdue")
    assert [risk.affected_items[0] for risk in overdue] == ["T1"]
    assert overdue[0].severity == "high"
    assert overdue[0].evidence["overdue_days"] == 1

    due_soon = by_rule(risks, "task_due_soon")
    assert {risk.affected_items[0] for risk in due_soon} == {"T2", "T3"}
    assert due_soon[0].severity == "medium"
    days = {risk.affected_items[0]: risk.evidence["days_until_due"] for risk in due_soon}
    assert days == {"T2": 0, "T3": 3}


def test_warning_days_zero_only_reports_today():
    tasks = [
        make_task("T1", due_date=date(2026, 12, 19), due_date_raw="2026-12-19"),
        make_task("T2", due_date=date(2026, 12, 20), due_date_raw="2026-12-20"),
    ]
    risks = evaluate_rules(make_ctx(tasks=tasks, warning_days=0))
    assert [risk.affected_items[0] for risk in by_rule(risks, "task_due_soon")] == ["T1"]


def test_blocked_by_flag_or_label():
    tasks = [
        make_task("B1", blocked=True),
        make_task("B2", labels=("Blocked",)),
        make_task("B3", labels=("blocked",), status="done"),
    ]
    risks = by_rule(evaluate_rules(make_ctx(tasks=tasks)), "task_blocked")
    assert {risk.affected_items[0] for risk in risks} == {"B1", "B2"}
    assert all(risk.severity == "high" for risk in risks)
    b2 = next(risk for risk in risks if risk.affected_items[0] == "B2")
    assert b2.evidence["blocked_labels"] == ["Blocked"]


def test_missing_assignee_and_due_date():
    tasks = [
        make_task("M1", assignee=None, due_date=None, due_date_raw=None),
        make_task("M2", assignee="bob@example.com", due_date=date(2026, 12, 30), due_date_raw="2026-12-30"),
    ]
    risks = evaluate_rules(make_ctx(tasks=tasks))
    assert [risk.affected_items[0] for risk in by_rule(risks, "task_missing_assignee")] == ["M1"]
    assert [risk.affected_items[0] for risk in by_rule(risks, "task_missing_due_date")] == ["M1"]


def test_unparseable_due_date_become_needs_confirmation_not_missing():
    task = make_task("I1", due_date=None, due_date_raw="TBD")
    issue = Issue("test.json", "I1", "due_date", "无法解析截止日期「TBD」，未参与逾期/临近判断。需确认。")
    risks = evaluate_rules(make_ctx(tasks=[task], issues=[issue]))
    assert by_rule(risks, "task_missing_due_date") == []
    assert by_rule(risks, "task_overdue") == []
    assert by_rule(risks, "task_due_soon") == []
    confirmation = by_rule(risks, "needs_confirmation")
    assert any(risk.affected_items == ("I1",) for risk in confirmation)
    assert all(risk.confidence == "low" for risk in confirmation)


def test_unknown_status_is_needs_confirmation():
    task = make_task("U1", status=None, due_date=date(2026, 12, 1), due_date_raw="2026-12-01")
    risks = evaluate_rules(make_ctx(tasks=[task]))
    assert by_rule(risks, "task_overdue") == []
    assert by_rule(risks, "task_missing_due_date") == []
    confirmation = by_rule(risks, "needs_confirmation")
    assert len(confirmation) == 1
    assert "状态" in confirmation[0].reason


def test_dependencies():
    tasks = [
        make_task("D1", dependencies=("D2",)),
        make_task("D2", status="open"),
        make_task("D3", status="done"),
        make_task("D4", dependencies=("D3",)),
        make_task("DONE", status="done", dependencies=("D2",)),
        make_task("D5", dependencies=("MISSING",)),
        make_task("D6", dependencies=("U",)),
        make_task("U", status=None),
    ]
    risks = evaluate_rules(make_ctx(tasks=tasks))
    dependency_risks = by_rule(risks, "task_unfinished_dependency")
    assert {tuple(risk.affected_items) for risk in dependency_risks} == {("D1", "D2")}

    confirmation = by_rule(risks, "needs_confirmation")
    assert any("MISSING" in risk.affected_items for risk in confirmation)
    assert any(
        "D6" in risk.affected_items and "U" in risk.affected_items for risk in confirmation
    )


def test_severity_override_and_deterministic_ids():
    tasks = [make_task("O1", due_date=date(2026, 12, 18), due_date_raw="2026-12-18")]
    ctx = make_ctx(tasks=tasks, overrides={"task_overdue": "low"})
    first = evaluate_rules(ctx)
    second = evaluate_rules(ctx)
    overdue = by_rule(first, "task_overdue")
    assert overdue[0].severity == "low"
    assert [risk.id for risk in first] == [risk.id for risk in second]


def test_risk_fields_and_severity_sorting():
    tasks = [
        make_task(
            "S1",
            assignee=None,
            due_date=date(2026, 12, 18),
            due_date_raw="2026-12-18",
            blocked=True,
        )
    ]
    risks = evaluate_rules(make_ctx(tasks=tasks))
    for risk in risks:
        fields = [
            risk.id,
            risk.rule,
            risk.severity,
            risk.affected_items,
            risk.reason,
            risk.evidence,
            risk.recommendation,
            risk.confidence,
        ]
        assert all(field is not None for field in fields)
        assert isinstance(risk.evidence, dict)
        assert risk.severity in {"high", "medium", "low"}
        assert risk.confidence in {"high", "medium", "low"}
    order = [risk.severity for risk in risks]
    assert order == sorted(order, key={"high": 0, "medium": 1, "low": 2}.__getitem__)
