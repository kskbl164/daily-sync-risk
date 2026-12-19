"""规则公共基础设施：上下文、严重级别、风险构造与确定性 ID。"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any, Callable, Mapping, Sequence
from zoneinfo import ZoneInfo

from ..models import CalendarEvent, EventTime, Issue, Risk, Task

SEVERITY_ORDER = {"high": 0, "medium": 1, "low": 2}


@dataclass(frozen=True)
class RuleSpec:
    name: str
    func: Callable[["RuleContext"], list[Risk]]
    default_severity: str
    title: str


@dataclass
class RuleContext:
    events: Sequence[CalendarEvent]
    tasks: Sequence[Task]
    issues: Sequence[Issue]
    analysis_date: date
    display_timezone: ZoneInfo
    display_timezone_name: str
    warning_days: int
    overlap_policy: str
    blocked_labels: frozenset[str]
    severity_map: Mapping[str, str]

    def severity(self, rule: str) -> str:
        return self.severity_map[rule]


def format_display(value: datetime | None, tz: ZoneInfo) -> str | None:
    """把时间换算到显示时区并格式化；无时区的值原样返回，不做猜测。"""
    if value is None:
        return None
    if value.tzinfo is None:
        return value.isoformat(timespec="minutes")
    return value.astimezone(tz).isoformat(timespec="minutes")


def time_evidence(event_time: EventTime | None, tz: ZoneInfo) -> dict[str, Any] | None:
    """保留原始写法（raw/kind/tzid）以及按显示时区换算后的值。"""
    if event_time is None:
        return None
    return {
        "raw": event_time.raw,
        "kind": event_time.kind,
        "tzid": event_time.tzid,
        "display": format_display(event_time.value, tz),
    }


def make_risk(
    ctx: RuleContext,
    *,
    rule: str,
    affected_items: Sequence[str],
    reason: str,
    evidence: dict[str, Any],
    recommendation: str,
    confidence: str,
) -> Risk:
    affected = tuple(dict.fromkeys(item for item in affected_items if item))
    fingerprint = json.dumps(
        {"rule": rule, "affected": sorted(affected), "evidence": evidence},
        ensure_ascii=False,
        sort_keys=True,
        default=str,
    )
    digest = hashlib.sha1(fingerprint.encode("utf-8")).hexdigest()[:10]
    return Risk(
        id=f"{rule}:{digest}",
        rule=rule,
        severity=ctx.severity(rule),
        affected_items=affected,
        reason=reason,
        evidence=evidence,
        recommendation=recommendation,
        confidence=confidence,
    )
