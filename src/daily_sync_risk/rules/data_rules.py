"""数据不足规则：缺字段、解析失败、状态未知、依赖缺失等统一标记为“需确认”。"""

from __future__ import annotations

from typing import Any

from ..models import Risk, Task
from .base import RuleContext, make_risk

_RECOMMENDATION = "补充或核对该字段后重新运行分析；在此之前，不要把相关结论当作最终判断。"
_LOW_CONFIDENCE = "low"


def _task_ref(task: Task) -> dict[str, Any]:
    return {
        "task_id": task.id,
        "title": task.title,
        "status": task.status,
        "source": task.source,
        "due_date": task.due_date.isoformat() if task.due_date else None,
        "due_date_raw": task.due_date_raw,
    }


def needs_confirmation(ctx: RuleContext) -> list[Risk]:
    risks: list[Risk] = []
    seen: set[tuple[str, str]] = set()

    for issue in ctx.issues:
        key = (issue.item, issue.message)
        if key in seen:
            continue
        seen.add(key)
        reason = issue.message if "需确认" in issue.message else issue.message + "（需确认）"
        risks.append(
            make_risk(
                ctx,
                rule="needs_confirmation",
                affected_items=[issue.item],
                reason=reason,
                evidence={
                    "source": issue.source,
                    "item": issue.item,
                    "field": issue.field,
                    "message": issue.message,
                },
                recommendation=_RECOMMENDATION,
                confidence=_LOW_CONFIDENCE,
            )
        )

    for task in ctx.tasks:
        if task.status_norm is None:
            raw_status = task.status if task.status is not None else "（空）"
            reason = (
                f"任务「{task.title or '（无标题）'}」状态缺失或为空（原始值：{raw_status}），"
                "无法判断是否已完成，相关时间判断已跳过。需确认。"
            )
            risks.append(
                make_risk(
                    ctx,
                    rule="needs_confirmation",
                    affected_items=[task.id],
                    reason=reason,
                    evidence={**_task_ref(task), "field": "status"},
                    recommendation=_RECOMMENDATION,
                    confidence=_LOW_CONFIDENCE,
                )
            )

    task_map = {task.id: task for task in ctx.tasks}
    for task in ctx.tasks:
        if not task.is_open:
            continue
        for dependency_id in task.dependencies:
            dependency = task_map.get(dependency_id)
            if dependency is None:
                reason = (
                    f"任务「{task.title or '（无标题）'}」依赖的任务「{dependency_id}」"
                    "不在已导入的数据中，无法确认其是否完成。需确认。"
                )
                risks.append(
                    make_risk(
                        ctx,
                        rule="needs_confirmation",
                        affected_items=[task.id, dependency_id],
                        reason=reason,
                        evidence={
                            "task": _task_ref(task),
                            "missing_dependency": dependency_id,
                            "field": "dependencies",
                        },
                        recommendation=_RECOMMENDATION,
                        confidence=_LOW_CONFIDENCE,
                    )
                )
            elif dependency.status_norm is None:
                reason = (
                    f"任务「{task.title or '（无标题）'}」依赖的任务"
                    f"「{dependency.title or dependency.id}」状态缺失，无法确认是否完成。需确认。"
                )
                risks.append(
                    make_risk(
                        ctx,
                        rule="needs_confirmation",
                        affected_items=[task.id, dependency.id],
                        reason=reason,
                        evidence={
                            "task": _task_ref(task),
                            "dependency": _task_ref(dependency),
                            "field": "status",
                        },
                        recommendation=_RECOMMENDATION,
                        confidence=_LOW_CONFIDENCE,
                    )
                )
    return risks
