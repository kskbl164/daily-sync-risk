"""任务导入：JSON 与 CSV。

字段尽量宽松读取，但缺失或无法解析的关键信息绝不补造：
- 缺少 id 时用位置标识（task:row-N）并在数据问题中注明；
- 截止日期无法解析时保留原始文本并标记需确认；
- blocked 支持布尔值以及 true/false/yes/no 等字符串。
"""

from __future__ import annotations

import csv
import io
import json
import re
from datetime import date, datetime
from pathlib import Path
from typing import Any, Mapping

from .errors import InputError
from .models import Issue, Task


def _split_multi(value: Any) -> tuple[str, ...]:
    if value is None:
        return ()
    if isinstance(value, str):
        return tuple(part.strip() for part in re.split(r"[,;]", value) if part.strip())
    if isinstance(value, (list, tuple)):
        out: list[str] = []
        for item in value:
            if item is None:
                continue
            text = str(item).strip()
            if text:
                out.append(text)
        return tuple(out)
    text = str(value).strip()
    return (text,) if text else ()


def _parse_blocked(value: Any) -> tuple[bool, str | None]:
    if value is None or value == "":
        return False, None
    if isinstance(value, bool):
        return value, None
    text = str(value).strip().lower()
    if text in {"true", "1", "yes", "y", "是"}:
        return True, None
    if text in {"false", "0", "no", "n", "否"}:
        return False, None
    return False, f"无法识别的 blocked 值「{value}」，已按未阻塞处理。需确认。"


def _parse_due_date(value: Any) -> tuple[date | None, str | None, str | None]:
    """返回 (date 或 None, 原始文本或 None, 错误说明或 None)。"""
    if value is None:
        return None, None, None
    if isinstance(value, datetime):
        return value.date(), value.isoformat(), None
    if isinstance(value, date):
        return value, value.isoformat(), None
    if isinstance(value, str):
        raw = value.strip()
        if raw == "":
            return None, raw, None
        try:
            return date.fromisoformat(raw), raw, None
        except ValueError:
            pass
        try:
            return datetime.fromisoformat(raw.replace("Z", "+00:00")).date(), raw, None
        except ValueError:
            return None, raw, f"无法解析截止日期「{raw}」，未参与逾期/临近判断。需确认。"
    raw = str(value)
    return None, raw, f"无法解析截止日期「{raw}」，未参与逾期/临近判断。需确认。"


def _parse_updated_at(value: Any) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value
    if isinstance(value, date):
        return datetime(value.year, value.month, value.day)
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        return datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        return None


def _scalar_text(value: Any) -> str:
    if value is None or isinstance(value, (list, tuple, dict)):
        return ""
    return str(value).strip()


def _build_task(item: Mapping[str, Any], source: str, locator: str) -> tuple[Task, list[Issue]]:
    issues: list[Issue] = []

    raw_id = item.get("id")
    task_id = _scalar_text(raw_id)
    if not task_id:
        task_id = locator
        issues.append(Issue(source, locator, "id", "任务缺少 id，已使用位置标识代替。需确认。"))

    title = _scalar_text(item.get("title"))
    if not title:
        issues.append(Issue(source, task_id, "title", "任务缺少标题。需确认。"))

    raw_assignee = item.get("assignee")
    assignee: str | None = None
    if isinstance(raw_assignee, str):
        assignee = raw_assignee.strip() or None
    elif raw_assignee is not None and raw_assignee != "":
        issues.append(
            Issue(
                source,
                task_id,
                "assignee",
                f"assignee 的取值类型无法识别：{raw_assignee!r}，已按未指定负责人处理。需确认。",
            )
        )

    raw_status = item.get("status")
    status: str | None = None
    if isinstance(raw_status, str):
        status = raw_status.strip() or None
    elif raw_status is not None and raw_status != "":
        status = str(raw_status).strip() or None

    due_date, due_date_raw, due_problem = _parse_due_date(item.get("due_date"))
    if due_problem:
        issues.append(Issue(source, task_id, "due_date", due_problem))

    blocked, blocked_problem = _parse_blocked(item.get("blocked"))
    if blocked_problem:
        issues.append(Issue(source, task_id, "blocked", blocked_problem))

    dependencies = _split_multi(item.get("dependencies"))
    labels = _split_multi(item.get("labels"))

    updated_at = _parse_updated_at(item.get("updated_at"))
    raw_url = item.get("source_url")
    source_url = raw_url.strip() if isinstance(raw_url, str) and raw_url.strip() else None

    task = Task(
        id=task_id,
        title=title,
        assignee=assignee,
        status=status,
        due_date=due_date,
        due_date_raw=due_date_raw,
        blocked=blocked,
        dependencies=dependencies,
        labels=labels,
        updated_at=updated_at,
        source_url=source_url,
        source=source,
    )
    return task, issues


def parse_tasks_json(text: str, source: str = "tasks.json") -> tuple[list[Task], list[Issue]]:
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise InputError(
            f"任务 JSON 无法解析（{source}）：{exc.msg}（第 {exc.lineno} 行）"
        ) from exc

    if isinstance(data, dict):
        raw_tasks = data.get("tasks")
        if not isinstance(raw_tasks, list):
            raise InputError(f"任务 JSON（{source}）应为任务数组，或包含 tasks 数组的对象")
    elif isinstance(data, list):
        raw_tasks = data
    else:
        raise InputError(f"任务 JSON（{source}）应为任务数组，或包含 tasks 数组的对象")

    tasks: list[Task] = []
    issues: list[Issue] = []
    for index, raw in enumerate(raw_tasks, start=1):
        locator = f"task:row-{index}"
        if not isinstance(raw, dict):
            issues.append(Issue(source, locator, "", "任务条目不是对象，已跳过。需确认。"))
            continue
        task, task_issues = _build_task(raw, source, locator)
        tasks.append(task)
        issues.extend(task_issues)
    return tasks, issues


def parse_tasks_csv(text: str, source: str = "tasks.csv") -> tuple[list[Task], list[Issue]]:
    reader = csv.DictReader(io.StringIO(text))
    if reader.fieldnames is None:
        raise InputError(f"任务 CSV（{source}）为空或缺少表头")

    tasks: list[Task] = []
    issues: list[Issue] = []
    for index, row in enumerate(reader, start=2):
        locator = f"task:row-{index}"
        if all(value is None or str(value).strip() == "" for value in row.values()):
            continue
        item = {str(key).strip(): value for key, value in row.items() if key is not None}
        task, task_issues = _build_task(item, source, locator)
        tasks.append(task)
        issues.extend(task_issues)
    return tasks, issues


def tasks_source_kind(path: str | Path) -> str:
    return "tasks_csv" if Path(path).suffix.lower() == ".csv" else "tasks_json"


def load_tasks(path: str | Path) -> tuple[list[Task], list[Issue]]:
    file_path = Path(path)
    suffix = file_path.suffix.lower()
    if suffix not in {".json", ".csv"}:
        raise InputError(f"不支持的任务文件类型：{file_path}（只支持 .json 和 .csv）")
    try:
        text = file_path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError) as exc:
        raise InputError(f"无法读取任务文件 {file_path}：{exc}") from exc
    if suffix == ".json":
        return parse_tasks_json(text, str(file_path))
    return parse_tasks_csv(text, str(file_path))
