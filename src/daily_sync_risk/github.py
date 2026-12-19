"""GitHub Issues 只读接入。

只使用 GET 请求；不会创建、修改、评论或关闭任何 Issue。
令牌从环境变量 GITHUB_TOKEN 读取（可不设置，公开仓库可用匿名只读）。
只保留分析需要的字段：编号、标题、状态、负责人、标签、时间、链接、依赖。
"""

from __future__ import annotations

import json
import os
import re
from datetime import datetime
from typing import Any
from urllib import error as urlerror
from urllib import parse as urlparse
from urllib import request as urlrequest

from .errors import GitHubError
from .models import Issue as DataIssue
from .models import SourceSummary, Task

API_VERSION = "2022-11-28"
USER_AGENT = "daily-sync-risk/0.1"


def _get_json(url: str, token: str | None, timeout: float) -> Any:
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": API_VERSION,
        "User-Agent": USER_AGENT,
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = urlrequest.Request(url, headers=headers, method="GET")
    try:
        with urlrequest.urlopen(request, timeout=timeout) as response:
            raw = response.read()
    except urlerror.HTTPError as exc:
        hints = ""
        if exc.code in (401, 403):
            hints = "（请检查 GITHUB_TOKEN 权限、令牌范围或 API 限流）"
        elif exc.code == 404:
            hints = "（仓库不存在或没有权限；私有仓库需要只读令牌）"
        raise GitHubError(f"GitHub API 请求失败：HTTP {exc.code}{hints}") from exc
    except (urlerror.URLError, TimeoutError, OSError) as exc:
        raise GitHubError(f"无法连接 GitHub API：{exc}") from exc
    try:
        return json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise GitHubError("GitHub API 返回了无法解析的响应") from exc


def _parse_updated_at(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        return datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        return None


def _task_from_issue(
    item: dict[str, Any],
    owner: str,
    repo: str,
    source: str,
    dependencies: tuple[str, ...],
) -> tuple[Task, list[DataIssue]]:
    issues: list[DataIssue] = []
    number = item.get("number")
    if isinstance(number, int):
        task_id = f"{owner}/{repo}#{number}"
    else:
        task_id = f"{source}#unknown"
        issues.append(DataIssue(source, task_id, "number", "Issue 缺少编号，已使用占位标识。需确认。"))

    raw_title = item.get("title")
    title = raw_title.strip() if isinstance(raw_title, str) else ""
    if not title:
        issues.append(DataIssue(source, task_id, "title", "Issue 缺少标题。需确认。"))

    raw_state = item.get("state")
    status = raw_state.strip() if isinstance(raw_state, str) and raw_state.strip() else None

    assignee: str | None = None
    assignees = item.get("assignees")
    if isinstance(assignees, list):
        logins = [
            entry["login"]
            for entry in assignees
            if isinstance(entry, dict) and isinstance(entry.get("login"), str)
        ]
        if logins:
            assignee = logins[0]
            if len(logins) > 1:
                issues.append(
                    DataIssue(
                        source,
                        task_id,
                        "assignees",
                        f"该 Issue 有 {len(logins)} 位负责人，当前仅使用第一位「{logins[0]}」。需确认。",
                    )
                )

    labels: list[str] = []
    raw_labels = item.get("labels")
    if isinstance(raw_labels, list):
        for entry in raw_labels:
            if isinstance(entry, dict) and isinstance(entry.get("name"), str):
                labels.append(entry["name"])
            elif isinstance(entry, str):
                labels.append(entry)

    updated_at = _parse_updated_at(item.get("updated_at"))
    html_url = item.get("html_url")
    source_url = html_url.strip() if isinstance(html_url, str) and html_url.strip() else None

    task = Task(
        id=task_id,
        title=title,
        assignee=assignee,
        status=status,
        due_date=None,
        due_date_raw=None,
        blocked=False,
        dependencies=dependencies,
        labels=tuple(labels),
        updated_at=updated_at,
        source_url=source_url,
        source=source,
    )
    return task, issues


def _fetch_dependencies(
    base: str,
    owner: str,
    repo: str,
    number: int,
    token: str | None,
    timeout: float,
) -> tuple[list[str], DataIssue | None]:
    url = f"{base}/repos/{owner}/{repo}/issues/{number}/dependencies/blocked_by?per_page=100"
    try:
        data = _get_json(url, token, timeout)
    except GitHubError as exc:
        return [], DataIssue(
            f"github:{owner}/{repo}",
            f"{owner}/{repo}#{number}",
            "dependencies",
            f"读取依赖失败：{exc}。依赖检查未完成，需确认。",
        )

    dependencies: list[str] = []
    if isinstance(data, list):
        for entry in data:
            if not isinstance(entry, dict):
                continue
            dep_number = entry.get("number")
            if not isinstance(dep_number, int):
                continue
            dep_owner, dep_repo = owner, repo
            repository_url = entry.get("repository_url")
            if isinstance(repository_url, str):
                match = re.search(r"/repos/([^/]+)/([^/]+)$", repository_url)
                if match:
                    dep_owner, dep_repo = match.group(1), match.group(2)
            dependencies.append(f"{dep_owner}/{dep_repo}#{dep_number}")
    return dependencies, None


def fetch_github_issues(
    owner: str,
    repo: str,
    *,
    token: str | None = None,
    api_url: str = "https://api.github.com",
    limit: int = 100,
    per_page: int = 50,
    timeout: float = 15.0,
    include_dependencies: bool = True,
) -> tuple[list[Task], list[DataIssue], SourceSummary]:
    """只读拉取仓库 Issues（跳过 Pull Request），返回任务、问题和来源摘要。"""
    if not owner or not repo:
        raise GitHubError("仓库参数必须形如 OWNER/REPO")
    if limit < 1:
        raise GitHubError("GitHub Issues 导入数量上限必须大于 0")
    if token is None:
        token = os.environ.get("GITHUB_TOKEN")

    base = api_url.rstrip("/")
    source = f"github:{owner}/{repo}"
    tasks: list[Task] = []
    data_issues: list[DataIssue] = []
    page = 1
    per_page = max(1, min(per_page, 100))

    while len(tasks) < limit and page <= 100:
        query = urlparse.urlencode(
            {
                "state": "all",
                "per_page": per_page,
                "page": page,
                "sort": "updated",
                "direction": "desc",
            }
        )
        batch = _get_json(f"{base}/repos/{owner}/{repo}/issues?{query}", token, timeout)
        if not isinstance(batch, list):
            raise GitHubError("GitHub API 返回的 issues 不是列表")

        for item in batch:
            if len(tasks) >= limit:
                break
            if not isinstance(item, dict) or "pull_request" in item:
                continue

            number = item.get("number")
            dependencies: tuple[str, ...] = ()
            if include_dependencies and isinstance(number, int):
                dep_list, dep_issue = _fetch_dependencies(
                    base, owner, repo, number, token, timeout
                )
                dependencies = tuple(dep_list)
                if dep_issue is not None:
                    data_issues.append(dep_issue)

            task, task_issues = _task_from_issue(
                item, owner, repo, source, dependencies
            )
            tasks.append(task)
            data_issues.extend(task_issues)

        if len(batch) < per_page:
            break
        page += 1

    summary = SourceSummary(
        kind="github",
        location=f"{owner}/{repo}",
        item_count=len(tasks),
        note="只读 GitHub Issues API（GET）；重复/分页与依赖读取失败会在“需确认”中提示。",
    )
    return tasks, data_issues, summary
