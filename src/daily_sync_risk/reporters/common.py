"""报告渲染共用的小工具。"""

from __future__ import annotations

from typing import Any

from ..models import ReportData, Risk
from ..rules import RULE_TITLES

SEVERITY_ORDER = ("high", "medium", "low")


def risk_to_dict(risk: Risk) -> dict[str, Any]:
    return {
        "id": risk.id,
        "rule": risk.rule,
        "severity": risk.severity,
        "affected_items": list(risk.affected_items),
        "reason": risk.reason,
        "evidence": risk.evidence,
        "recommendation": risk.recommendation,
        "confidence": risk.confidence,
    }


def risk_title(risk: Risk) -> str:
    return RULE_TITLES.get(risk.rule, risk.rule)


def rule_hits_text(summary: dict[str, Any]) -> str:
    hits = [
        f"{rule} {count}"
        for rule, count in summary.get("by_rule", {}).items()
        if count
    ]
    return "、".join(hits) if hits else "无"


def severity_counts_text(summary: dict[str, Any]) -> str:
    by_severity = summary.get("by_severity", {})
    return " / ".join(
        f"{level} {by_severity.get(level, 0)}" for level in SEVERITY_ORDER
    )


def summary_lines(summary: dict[str, Any]) -> list[str]:
    """给 Markdown / HTML 共用的“数据摘要”纯文本行。"""
    return [
        f"事件：共 {summary.get('events_total', 0)} 个，其中 "
        f"{summary.get('events_usable_for_overlap', 0)} 个具备可比较的时间与时区",
        f"任务：共 {summary.get('tasks_total', 0)} 个；进入分析 "
        f"{summary.get('tasks_analyzed', 0)} 个（未完成 {summary.get('tasks_open', 0)}，"
        f"已完成 {summary.get('tasks_done', 0)}，状态未知 {summary.get('tasks_unknown_status', 0)}），"
        f"按标签排除 {summary.get('tasks_excluded_by_label', 0)} 个",
        f"解析/数据问题：{summary.get('issues_total', 0)} 条",
    ]


def source_line(kind: str, location: str, items: int, note: str = "") -> str:
    suffix = f"，{note}" if note else ""
    return f"{kind}：{location}（{items} 条{suffix}）"


def report_title(data: ReportData) -> str:
    return f"Daily Sync Risk 报告 - {data.analysis_date.isoformat()}"
