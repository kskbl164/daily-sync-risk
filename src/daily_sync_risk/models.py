"""领域模型：日历事件、任务、数据问题、风险与报告数据。"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any

# 这些状态视为“已经关闭/完成”，不参与逾期、截止日期临近、依赖等判断。
# 保留原始大小写，比较时统一转小写。
CLOSED_STATUSES = frozenset(
    {"done", "closed", "completed", "resolved", "cancelled", "canceled", "wontfix"}
)


@dataclass(frozen=True)
class Issue:
    """解析或数据完整性问题。会被 needs_confirmation 规则转成“需确认”风险。"""

    source: str
    item: str
    field: str
    message: str


@dataclass(frozen=True)
class Attendee:
    """日历参与者。identifier 归一化为小写邮箱（或原始地址）。"""

    identifier: str
    display: str | None = None

    @property
    def label(self) -> str:
        if self.display and self.display.strip() and self.display.strip().lower() != self.identifier:
            return f"{self.display} <{self.identifier}>"
        return self.identifier


@dataclass(frozen=True)
class EventTime:
    """保留原始写法的时间值。

    kind:
      - utc: 以 Z 结尾的 UTC 时间
      - zoned: 带 TZID 且能识别
      - floating: 没有时区（不能可靠换算，绝不猜测）
      - date: 只有日期（全天事件）
      - unknown_tz: TZID 无法识别
      - invalid: 无法解析
    """

    raw: str
    value: datetime | None
    kind: str
    tzid: str | None = None


@dataclass(frozen=True)
class CalendarEvent:
    uid: str
    title: str
    start: EventTime | None
    end: EventTime | None
    organizer: Attendee | None
    attendees: tuple[Attendee, ...]
    description: str | None
    team_units: tuple[str, ...]
    recurring: bool
    source: str

    @property
    def has_reliable_time(self) -> bool:
        """两个时间点都带可靠时区、结束晚于开始、且不是未展开的重复事件。"""
        return bool(
            not self.recurring
            and self.start is not None
            and self.end is not None
            and self.start.kind in {"utc", "zoned"}
            and self.end.kind in {"utc", "zoned"}
            and self.start.value is not None
            and self.end.value is not None
            and self.end.value > self.start.value
        )


@dataclass(frozen=True)
class Task:
    id: str
    title: str
    assignee: str | None
    status: str | None
    due_date: date | None
    due_date_raw: str | None
    blocked: bool
    dependencies: tuple[str, ...]
    labels: tuple[str, ...]
    updated_at: datetime | None
    source_url: str | None
    source: str

    @property
    def status_norm(self) -> str | None:
        if self.status is None:
            return None
        value = self.status.strip().lower()
        return value or None

    @property
    def is_done(self) -> bool:
        norm = self.status_norm
        return norm is not None and norm in CLOSED_STATUSES

    @property
    def is_open(self) -> bool:
        norm = self.status_norm
        return norm is not None and norm not in CLOSED_STATUSES


@dataclass
class Risk:
    id: str
    rule: str
    severity: str
    affected_items: tuple[str, ...]
    reason: str
    evidence: dict[str, Any]
    recommendation: str
    confidence: str


@dataclass(frozen=True)
class SourceSummary:
    kind: str  # calendar / tasks_json / tasks_csv / github
    location: str
    item_count: int
    note: str = ""


@dataclass
class ReportData:
    generated_at: datetime
    analysis_date: date
    timezone: str
    privacy_mode: str
    sources: tuple[SourceSummary, ...]
    events: tuple[CalendarEvent, ...]
    tasks: tuple[Task, ...]
    risks: tuple[Risk, ...]
    unanalyzed: tuple[Issue, ...]
    notes: tuple[str, ...]
    summary: dict[str, Any]
    privacy_note: str
    disclaimer: str
    schema_version: str = "1.0"
    extra: dict[str, Any] = field(default_factory=dict)
