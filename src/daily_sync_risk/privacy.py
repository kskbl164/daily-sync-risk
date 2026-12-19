"""隐私模式与脱敏工具。

redacted 模式下，报告中的姓名、邮箱、标题、描述、团队名、来源链接会替换为稳定占位符
（同一条目在所有出现位置使用同一个占位符），方便在不暴露原始信息的情况下分享报告。
"""

from __future__ import annotations

from typing import Any, Iterable

from .models import CalendarEvent, Issue, Risk, Task

DISCLAIMER = (
    "Daily Sync Risk 是本地运行的辅助工具：报告中的风险项表示“基于当前数据值得确认的情况”，"
    "不是对结果、进度或任何个人表现的确定性预测。请结合实际情况与相关人确认后再做决定。"
)

STANDARD_PRIVACY_NOTE = (
    "本工具默认只在本地读取你提供的文件；只有显式提供 --github-repo 时才会调用 GitHub 只读 API。"
    "当前隐私模式为 standard：报告会保留参与者、负责人、任务/事件标题、描述和来源链接等原始信息，"
    "分享前请自行评估是否需要脱敏。"
)

REDACTED_PRIVACY_NOTE = (
    "本工具默认只在本地读取你提供的文件；只有显式提供 --github-repo 时才会调用 GitHub 只读 API。"
    "当前隐私模式为 redacted：报告中的姓名、邮箱、任务与事件标题、描述、团队名和链接"
    "已替换为稳定占位符，风险结构与统计仍保留。"
)

_CATEGORY_PREFIX = {
    "person": "人员",
    "title": "标题",
    "team": "团队",
    "url": "链接",
    "text": "内容",
}


def privacy_note(mode: str) -> str:
    return REDACTED_PRIVACY_NOTE if mode == "redacted" else STANDARD_PRIVACY_NOTE


class Redactor:
    def __init__(self) -> None:
        self._aliases: dict[str, str] = {}
        self._counts: dict[str, int] = {}

    def register(self, value: str | None, category: str) -> None:
        if not isinstance(value, str):
            return
        text = value.strip()
        if not text or text in self._aliases:
            return
        self._counts[category] = self._counts.get(category, 0) + 1
        prefix = _CATEGORY_PREFIX.get(category, "内容")
        self._aliases[text] = f"<{prefix}-{self._counts[category]}>"

    def text(self, value: str) -> str:
        result = value
        for raw in sorted(self._aliases, key=len, reverse=True):
            if raw in result:
                result = result.replace(raw, self._aliases[raw])
        return result

    def obj(self, value: Any) -> Any:
        if isinstance(value, str):
            return self.text(value)
        if isinstance(value, list):
            return [self.obj(item) for item in value]
        if isinstance(value, tuple):
            return [self.obj(item) for item in value]
        if isinstance(value, dict):
            return {key: self.obj(item) for key, item in value.items()}
        return value

    def risk(self, risk: Risk) -> Risk:
        return Risk(
            id=risk.id,
            rule=risk.rule,
            severity=risk.severity,
            affected_items=tuple(self.text(item) for item in risk.affected_items),
            reason=self.text(risk.reason),
            evidence=self.obj(risk.evidence),
            recommendation=self.text(risk.recommendation),
            confidence=risk.confidence,
        )

    def issue(self, issue: Issue) -> Issue:
        return Issue(
            source=self.text(issue.source),
            item=self.text(issue.item),
            field=issue.field,
            message=self.text(issue.message),
        )


def build_redactor(
    events: Iterable[CalendarEvent] = (), tasks: Iterable[Task] = ()
) -> Redactor:
    redactor = Redactor()
    for event in events:
        redactor.register(event.title, "title")
        redactor.register(event.description, "text")
        if event.organizer is not None:
            redactor.register(event.organizer.identifier, "person")
            redactor.register(event.organizer.display, "person")
        for attendee in event.attendees:
            redactor.register(attendee.identifier, "person")
            redactor.register(attendee.display, "person")
        for team in event.team_units:
            redactor.register(team, "team")
    for task in tasks:
        redactor.register(task.title, "title")
        redactor.register(task.assignee, "person")
        redactor.register(task.source_url, "url")
    return redactor
