"""分析流水线：导入数据 -> 过滤 -> 规则评估 -> 生成 ReportData。"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Sequence
from zoneinfo import ZoneInfo

from .calendar import load_ics
from .config import Config
from .errors import InputError
from .github import fetch_github_issues
from .models import (
    CalendarEvent,
    Issue,
    ReportData,
    Risk,
    SourceSummary,
    Task,
)
from .privacy import DISCLAIMER, build_redactor, privacy_note
from .rules import DEFAULT_SEVERITIES, RULE_NAMES, RuleContext, evaluate_rules
from .tasks import load_tasks, tasks_source_kind


@dataclass(frozen=True)
class Inputs:
    calendar_paths: tuple[str, ...] = ()
    task_paths: tuple[str, ...] = ()
    github_repo: str | None = None
    github_limit: int = 100


def _build_summary(
    events: Sequence[CalendarEvent],
    all_tasks: Sequence[Task],
    active_tasks: Sequence[Task],
    excluded_count: int,
    issues: Sequence[Issue],
    risks: Sequence[Risk],
) -> dict[str, Any]:
    by_severity: dict[str, int] = {"high": 0, "medium": 0, "low": 0}
    by_rule: dict[str, int] = {name: 0 for name in RULE_NAMES}
    for risk in risks:
        by_severity[risk.severity] = by_severity.get(risk.severity, 0) + 1
        by_rule[risk.rule] = by_rule.get(risk.rule, 0) + 1
    return {
        "events_total": len(events),
        "events_usable_for_overlap": sum(1 for event in events if event.has_reliable_time),
        "tasks_total": len(all_tasks),
        "tasks_analyzed": len(active_tasks),
        "tasks_open": sum(1 for task in active_tasks if task.is_open),
        "tasks_done": sum(1 for task in active_tasks if task.is_done),
        "tasks_unknown_status": sum(
            1 for task in active_tasks if task.status_norm is None
        ),
        "tasks_excluded_by_label": excluded_count,
        "issues_total": len(issues),
        "risks_total": len(risks),
        "by_severity": by_severity,
        "by_rule": by_rule,
    }


def run_analysis(
    config: Config,
    inputs: Inputs,
    *,
    now: datetime | None = None,
) -> ReportData:
    """执行一次完整分析，返回可交给各个 reporter 的 ReportData。"""
    if not inputs.calendar_paths and not inputs.task_paths and not inputs.github_repo:
        raise InputError("没有提供任何数据来源（日历、任务文件或 GitHub 仓库）。")

    tz = ZoneInfo(config.timezone)
    if now is None:
        current = datetime.now(tz)
    elif now.tzinfo is None:
        current = now.replace(tzinfo=tz)
    else:
        current = now.astimezone(tz)
    analysis_date = config.analysis_date or current.date()

    events: list[CalendarEvent] = []
    all_tasks: list[Task] = []
    issues: list[Issue] = []
    sources: list[SourceSummary] = []

    for calendar_path in inputs.calendar_paths:
        parsed_events, parse_issues = load_ics(calendar_path)
        events.extend(parsed_events)
        issues.extend(parse_issues)
        sources.append(
            SourceSummary("calendar", str(calendar_path), len(parsed_events))
        )

    for task_path in inputs.task_paths:
        parsed_tasks, parse_issues = load_tasks(task_path)
        all_tasks.extend(parsed_tasks)
        issues.extend(parse_issues)
        sources.append(
            SourceSummary(tasks_source_kind(task_path), str(task_path), len(parsed_tasks))
        )

    if inputs.github_repo:
        repo = inputs.github_repo.strip()
        parts = repo.split("/")
        if len(parts) != 2 or not parts[0].strip() or not parts[1].strip():
            raise InputError("--github-repo 需要形如 OWNER/REPO 的仓库名")
        owner, name = parts[0].strip(), parts[1].strip()
        github_tasks, github_issues, github_source = fetch_github_issues(
            owner, name, limit=inputs.github_limit
        )
        all_tasks.extend(github_tasks)
        issues.extend(github_issues)
        sources.append(github_source)

    excluded = {label.strip().lower() for label in config.excluded_labels}
    active_tasks: list[Task] = []
    excluded_ids: list[str] = []
    for task in all_tasks:
        if excluded and any(label.strip().lower() in excluded for label in task.labels):
            excluded_ids.append(task.id)
        else:
            active_tasks.append(task)

    severity_map = {**DEFAULT_SEVERITIES, **dict(config.severity_overrides)}
    context = RuleContext(
        events=events,
        tasks=active_tasks,
        issues=issues,
        analysis_date=analysis_date,
        display_timezone=tz,
        display_timezone_name=config.timezone,
        warning_days=config.warning_days,
        overlap_policy=config.overlap_policy,
        blocked_labels=frozenset(
            label.strip().lower() for label in config.blocked_labels
        ),
        severity_map=severity_map,
    )
    risks = evaluate_rules(context)

    unanalyzed: list[Issue] = list(issues)
    notes: list[str] = []
    if excluded_ids:
        notes.append(
            f"按 excluded_labels 排除了 {len(excluded_ids)} 个任务："
            + "、".join(excluded_ids)
            + "。这些任务未参与风险判断。"
        )

    if config.privacy == "redacted":
        redactor = build_redactor(events, active_tasks)
        risks = [redactor.risk(risk) for risk in risks]
        unanalyzed = [redactor.issue(issue) for issue in unanalyzed]
        notes = [redactor.text(note) for note in notes]

    summary = _build_summary(
        events, all_tasks, active_tasks, len(excluded_ids), issues, risks
    )

    return ReportData(
        generated_at=current,
        analysis_date=analysis_date,
        timezone=config.timezone,
        privacy_mode=config.privacy,
        sources=tuple(sources),
        events=tuple(events),
        tasks=tuple(active_tasks),
        risks=tuple(risks),
        unanalyzed=tuple(unanalyzed),
        notes=tuple(notes),
        summary=summary,
        privacy_note=privacy_note(config.privacy),
        disclaimer=DISCLAIMER,
    )
