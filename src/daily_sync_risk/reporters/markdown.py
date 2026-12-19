"""Markdown 报告：适合在终端查看，也适合贴进 issue / 文档。"""

from __future__ import annotations

import json

from ..models import ReportData
from .common import (
    report_title,
    risk_title,
    rule_hits_text,
    severity_counts_text,
    summary_lines,
)


def _code(value: str) -> str:
    return "`" + str(value).replace("`", "'") + "`"


def _one_line(value: str) -> str:
    return " ".join(str(value).split())


def render_markdown(data: ReportData) -> str:
    lines: list[str] = []
    add = lines.append

    add(f"# {report_title(data)}")
    add("")
    add(f"> {data.disclaimer}")
    add("")
    add("## 基本信息")
    add("")
    add(f"- 生成时间：{data.generated_at.isoformat(timespec='seconds')}")
    add(f"- 分析日期：{data.analysis_date.isoformat()}")
    add(f"- 显示时区：{data.timezone}")
    add(f"- 隐私模式：{data.privacy_mode}")
    add("")
    add("## 数据来源")
    add("")
    if data.sources:
        for source in data.sources:
            note = f"，{source.note}" if source.note else ""
            add(
                f"- {source.kind}：{_code(source.location)}"
                f"（{source.item_count} 条{note}）"
            )
    else:
        add("- 无")
    add("")
    add("## 数据摘要")
    add("")
    for line in summary_lines(data.summary):
        add(f"- {line}")
    add("")
    add("## 风险统计")
    add("")
    add(f"- 风险总数：{data.summary.get('risks_total', 0)}")
    add(f"- 按级别：{severity_counts_text(data.summary)}")
    add(f"- 规则命中：{rule_hits_text(data.summary)}")
    if data.notes:
        for note in data.notes:
            add(f"- 备注：{note}")
    add("")
    add("## 风险详情")
    add("")
    if not data.risks:
        add("未发现可报告的风险。")
        add("")
    for index, risk in enumerate(data.risks, start=1):
        add(f"### {index}. [{risk.severity}] {risk_title(risk)}（{risk.rule}）")
        add("")
        add(f"- 置信度：{risk.confidence}")
        add(f"- 风险 ID：{_code(risk.id)}")
        affected = "、".join(_code(item) for item in risk.affected_items) or "无"
        add(f"- 涉及条目：{affected}")
        add(f"- 原因：{_one_line(risk.reason)}")
        add("- 证据：")
        add("")
        add("```json")
        add(json.dumps(risk.evidence, ensure_ascii=False, indent=2, default=str))
        add("```")
        add("")
        add(f"- 建议：{_one_line(risk.recommendation)}")
        add("")
    add("## 未分析或无法解析的数据")
    add("")
    if data.unanalyzed:
        for issue in data.unanalyzed:
            add(
                f"- {_code(issue.item)}（字段 {_code(issue.field or '未注明')}）："
                f"{_one_line(issue.message)}（来源：{issue.source}）"
            )
    else:
        add("- 无")
    add("")
    add("## 数据充分性提示")
    add("")
    confirmation = data.summary.get("by_rule", {}).get("needs_confirmation", 0)
    if confirmation:
        add(
            f"- 有 {confirmation} 项数据不足或无法可靠解析，已标记为“需确认”，"
            "相关结论可能不完整。"
        )
    if data.summary.get("risks_total", 0) == 0:
        add("- 基于当前已提供的数据，未发现可报告的风险；这不代表不存在问题，请留意数据是否完整。")
    if data.summary.get("events_total", 0) == 0:
        add("- 没有导入任何日历事件，日程冲突分析未执行。")
    if data.summary.get("tasks_total", 0) == 0:
        add("- 没有导入任何任务，任务相关判断未执行。")
    if (
        not confirmation
        and data.summary.get("risks_total", 0) > 0
        and data.summary.get("events_total", 0) > 0
        and data.summary.get("tasks_total", 0) > 0
    ):
        add("- 已按当前输入完成可执行的规则检查；风险项需要人工确认。")
    add("")
    add("## 隐私说明")
    add("")
    add(data.privacy_note)
    add("")
    add("## 免责声明")
    add("")
    add(data.disclaimer)
    return "\n".join(lines) + "\n"
