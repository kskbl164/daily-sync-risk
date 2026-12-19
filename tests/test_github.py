import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from daily_sync_risk.errors import GitHubError
from daily_sync_risk.github import fetch_github_issues


def make_server(routes):
    requests: list[tuple[str, str, str | None]] = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802 - BaseHTTPRequestHandler 的约定名称
            path = self.path.split("?", 1)[0]
            requests.append((self.command, path, self.headers.get("Authorization")))
            status, payload = routes.get(path, (200, []))
            body = json.dumps(payload).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{server.server_address[1]}"
    return server, base, requests


def test_fetch_issues_readonly_and_mapping(monkeypatch):
    routes = {
        "/repos/o/r/issues": (
            200,
            [
                {
                    "number": 1,
                    "title": "Fix login",
                    "state": "open",
                    "assignees": [{"login": "alice"}],
                    "labels": [{"name": "blocked"}],
                    "updated_at": "2026-12-18T10:00:00Z",
                    "html_url": "https://github.com/o/r/issues/1",
                },
                {"number": 99, "title": "A pull request", "state": "open", "pull_request": {}},
                {
                    "number": 2,
                    "title": "Add tests",
                    "state": "closed",
                    "assignees": [],
                    "labels": [],
                    "updated_at": "2026-12-17T10:00:00Z",
                    "html_url": "https://github.com/o/r/issues/2",
                },
            ],
        ),
        "/repos/o/r/issues/1/dependencies/blocked_by": (
            200,
            [
                {
                    "number": 2,
                    "repository_url": "https://api.github.com/repos/other/project",
                }
            ],
        ),
        "/repos/o/r/issues/2/dependencies/blocked_by": (404, {"message": "Not Found"}),
    }
    server, base, requests = make_server(routes)
    try:
        monkeypatch.setenv("GITHUB_TOKEN", "env-token")
        tasks, issues, summary = fetch_github_issues(
            "o", "r", api_url=base, limit=10, per_page=10
        )
    finally:
        server.shutdown()
        server.server_close()

    assert [task.id for task in tasks] == ["o/r#1", "o/r#2"]
    first = tasks[0]
    assert first.title == "Fix login"
    assert first.assignee == "alice"
    assert first.labels == ("blocked",)
    assert first.status == "open"
    assert first.dependencies == ("other/project#2",)
    assert first.source_url == "https://github.com/o/r/issues/1"
    assert first.due_date is None

    second = tasks[1]
    assert second.status == "closed" and second.is_done
    assert second.assignee is None

    # 依赖接口失败不应中断主流程，只产生“需确认”数据问题
    assert any(
        issue.item == "o/r#2" and issue.field == "dependencies" for issue in issues
    )
    assert summary.kind == "github"
    assert summary.item_count == 2

    # 只发过 GET，且带上了环境变量里的令牌
    assert requests and all(method == "GET" for method, _, _ in requests)
    assert all(auth == "Bearer env-token" for _, _, auth in requests)
    assert any(path.endswith("/dependencies/blocked_by") for _, path, _ in requests)


def test_without_token_sends_no_authorization(monkeypatch):
    routes = {"/repos/o/r/issues": (200, [])}
    server, base, requests = make_server(routes)
    try:
        monkeypatch.delenv("GITHUB_TOKEN", raising=False)
        tasks, issues, _summary = fetch_github_issues(
            "o", "r", api_url=base, limit=5, per_page=5, include_dependencies=False
        )
    finally:
        server.shutdown()
        server.server_close()
    assert tasks == [] and issues == []
    assert requests and requests[0][2] is None


def test_http_error_raises_github_error(monkeypatch):
    routes = {"/repos/o/r/issues": (401, {"message": "Bad credentials"})}
    server, base, _requests = make_server(routes)
    try:
        monkeypatch.delenv("GITHUB_TOKEN", raising=False)
        with pytest.raises(GitHubError) as excinfo:
            fetch_github_issues("o", "r", api_url=base, limit=5, per_page=5)
    finally:
        server.shutdown()
        server.server_close()
    assert "HTTP 401" in str(excinfo.value)
    assert "GITHUB_TOKEN" in str(excinfo.value)
