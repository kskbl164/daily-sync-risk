"""任务规则：逾期、临近截止、阻塞、缺少负责人/截止日期、未完成依赖。"""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from ..models import Risk, Task
from .base import RuleContext, make_risk


def _title(task: Task) -> str:
    return task.title or "（无标题）"


def task_evidence(task: Task) -> dict[str, Any]:
    return {
        "task_id": task.id,
        "title": task.title,
        "status": task.status,
        "assignee": task.assignee,
        "due_date": task.due_date.isoformat() if task.due_date else None,
        "due_date_raw": task.due_date_raw,
        "blocked": task.blocked,
        "labels": list(task.labels),
        "dependencies": list(task.dependencies),
        "updated_at": task.updated_at.isoformat() if task.updated_at else None,
        "source_url": task.source_url,
        "source": task.source,
    }


def _open_tasks(ctx: RuleContext) -> list[Task]:
    return [task for task in ctx.tasks if task.is_open]


def task_overdue(ctx: RuleContext) -> list[Risk]:
    risks: list[Risk] = []
    for task in _open_tasks(ctx):
        if task.due_date is None or task.due_date >= ctx.analysis_date:
            continue
        overdue_days = (ctx.analysis_date - task.due_date).days
        reason = (
            f"任务「{_title(task)}」尚未完成（状态：{task.status}），截止日期 "
            f"{task.due_date.isoformat()} 早于分析日期 {ctx.analysis_date.isoformat()}，"
            f"已逾期 {overdue_days} 天。"
        )
        evidence = {
            **task_evidence(task),
            "analysis_date": ctx.analysis_date.isoformat(),
            "overdue_days": overdue_days,
        }
        risks.append(
            make_risk(
                ctx,
                rule="task_overdue",
                affected_items=[task.id],
                reason=reason,
                evidence=evidence,
                recommendation="确认任务当前进度与新的可行截止日期，并与相关人同步；若任务已不再需要，请更新状态。",
                confidence="high",
            )
        )
    return risks


def task_due_soon(ctx: RuleContext) -> list[Risk]:
    risks: list[Risk] = []
    horizon = ctx.analysis_date + timedelta(days=ctx.warning_days)
    for task in _open_tasks(ctx):
        if task.due_date is None:
            continue
        if not (ctx.analysis_date <= task.due_date <= horizon):
            continue
        days_left = (task.due_date - ctx.analysis_date).days
        if days_left == 0:
            timing = "将在分析当天到期"
        else:
            timing = f"将在 {days_left} 天后到期"
        reason = (
            f"任务「{_title(task)}」尚未完成（状态：{task.status}），{timing}"
            f"（截止日期 {task.due_date.isoformat()}，警告窗口 {ctx.warning_days} 天）。"
        )
        evidence = {
            **task_evidence(task),
            "analysis_date": ctx.analysis_date.isoformat(),
            "days_until_due": days_left,
            "warning_days": ctx.warning_days,
        }
        risks.append(
            make_risk(
                ctx,
                rule="task_due_soon",
                affected_items=[task.id],
                reason=reason,
                evidence=evidence,
                recommendation="确认剩余工作量和截止日期是否仍然可行；如有阻塞或风险，请尽早说明并调整计划。",
                confidence="high",
            )
        )
    return risks


def task_blocked(ctx: RuleContext) -> list[Risk]:
    risks: list[Risk] = []
    for task in _open_tasks(ctx):
        matched_labels = sorted(
            {label for label in task.labels if label.strip().lower() in ctx.blocked_labels}
        )
        if not task.blocked and not matched_labels:
            continue

        reasons: list[str] = []
        if task.blocked:
            reasons.append("blocked 标记为 true")
        if matched_labels:
            reasons.append("命中阻塞标签：" + "、".join(matched_labels))
        reason = (
            f"任务「{_title(task)}」被标记为阻塞（{'；'.join(reasons)}），"
            "在阻塞解除前可能无法继续推进。"
        )
        evidence = {
            **task_evidence(task),
            "blocked_labels": matched_labels,
            "configured_blocked_labels": sorted(ctx.blocked_labels),
        }
        risks.append(
            make_risk(
                ctx,
                rule="task_blocked",
                affected_items=[task.id],
                reason=reason,
                evidence=evidence,
                recommendation="确认阻塞原因、解除条件和跟进人，必要时更新任务状态与说明，让相关人及时了解。",
                confidence="high",
            )
        )
    return risks


def task_missing_assignee(ctx: RuleContext) -> list[Risk]:
    risks: list[Risk] = []
    for task in _open_tasks(ctx):
        if task.assignee:
            continue
        reason = f"任务「{_title(task)}」尚未完成，但缺少负责人（assignee 为空或未提供）。"
        evidence = {
            **task_evidence(task),
            "analysis_date": ctx.analysis_date.isoformat(),
        }
        risks.append(
            make_risk(
                ctx,
                rule="task_missing_assignee",
                affected_items=[task.id],
                reason=reason,
                evidence=evidence,
                recommendation="为该任务指定负责人；如果确实暂不需要负责人，请在任务说明中写清楚。",
                confidence="high",
            )
        )
    return risks


def task_missing_due_date(ctx: RuleContext) -> list[Risk]:
    risks: list[Risk] = []
    for task in _open_tasks(ctx):
        raw = (task.due_date_raw or "").strip()
        if task.due_date is not None or raw != "":
            # 有原始文本但解析失败的任务由 needs_confirmation 处理，不在这里重复报告
            continue
        reason = f"任务「{_title(task)}」尚未完成，但没有截止日期（due_date 为空或未提供）。"
        evidence = {
            **task_evidence(task),
            "analysis_date": ctx.analysis_date.isoformat(),
        }
        risks.append(
            make_risk(
                ctx,
                rule="task_missing_due_date",
                affected_items=[task.id],
                reason=reason,
                evidence=evidence,
                recommendation="补充截止日期；如果确实没有截止日期，请说明原因或目标时间范围。",
                confidence="high",
            )
        )
    return risks


def task_unfinished_dependency(ctx: RuleContext) -> list[Risk]:
    risks: list[Risk] = []
    task_map = {task.id: task for task in ctx.tasks}
    for task in _open_tasks(ctx):
        for dep_id in task.dependencies:
            dependency = task_map.get(dep_id)
            if dependency is None or not dependency.is_open:
                # 找不到依赖或依赖状态未知的情况由 needs_confirmation 处理；
                # 已经关闭的依赖不需要报告。
                continue
            reason = (
                f"任务「{_title(task)}」尚未完成，且它依赖的任务「{_title(dependency)}」"
                f"（{dependency.id}）仍未完成（状态：{dependency.status}）。"
            )
            evidence = {
                "task": task_evidence(task),
                "dependency": task_evidence(dependency),
                "analysis_date": ctx.analysis_date.isoformat(),
            }
            risks.append(
                make_risk(
                    ctx,
                    rule="task_unfinished_dependency",
                    affected_items=[task.id, dependency.id],
                    reason=reason,
                    evidence=evidence,
                    recommendation="与依赖任务的负责人确认完成时间，评估是否需要调整顺序、拆分任务或提前沟通。",
                    confidence="high",
                )
            )
    return risks
