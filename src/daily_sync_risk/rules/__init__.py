"""规则注册表与统一评估入口。

每条规则是一个独立函数，接收 RuleContext 并返回 Risk 列表，可单独测试。
"""

from __future__ import annotations

from ..models import Risk
from .base import (
    SEVERITY_ORDER,
    RuleContext,
    RuleSpec,
    format_display,
    make_risk,
    time_evidence,
)
from .calendar_rules import calendar_overlap
from .data_rules import needs_confirmation
from .task_rules import (
    task_blocked,
    task_due_soon,
    task_missing_assignee,
    task_missing_due_date,
    task_overdue,
    task_unfinished_dependency,
)

RULE_SPECS: tuple[RuleSpec, ...] = (
    RuleSpec("calendar_overlap", calendar_overlap, "high", "日程重叠"),
    RuleSpec("task_overdue", task_overdue, "high", "任务逾期"),
    RuleSpec("task_due_soon", task_due_soon, "medium", "截止日期临近"),
    RuleSpec("task_blocked", task_blocked, "high", "阻塞项"),
    RuleSpec("task_missing_assignee", task_missing_assignee, "medium", "缺少负责人"),
    RuleSpec("task_missing_due_date", task_missing_due_date, "medium", "缺少截止日期"),
    RuleSpec(
        "task_unfinished_dependency",
        task_unfinished_dependency,
        "high",
        "未完成依赖",
    ),
    RuleSpec("needs_confirmation", needs_confirmation, "low", "数据不足需确认"),
)

RULE_NAMES: tuple[str, ...] = tuple(spec.name for spec in RULE_SPECS)
RULE_TITLES: dict[str, str] = {spec.name: spec.title for spec in RULE_SPECS}
DEFAULT_SEVERITIES: dict[str, str] = {
    spec.name: spec.default_severity for spec in RULE_SPECS
}


def evaluate_rules(ctx: RuleContext) -> list[Risk]:
    risks: list[Risk] = []
    for spec in RULE_SPECS:
        risks.extend(spec.func(ctx))
    rank = {name: index for index, name in enumerate(RULE_NAMES)}
    risks.sort(
        key=lambda risk: (
            SEVERITY_ORDER.get(risk.severity, 3),
            rank.get(risk.rule, 99),
            risk.id,
        )
    )
    return risks


__all__ = [
    "DEFAULT_SEVERITIES",
    "RULE_NAMES",
    "RULE_SPECS",
    "RULE_TITLES",
    "RuleContext",
    "RuleSpec",
    "SEVERITY_ORDER",
    "evaluate_rules",
    "format_display",
    "make_risk",
    "time_evidence",
]
