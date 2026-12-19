from datetime import date
from pathlib import Path

import pytest

from daily_sync_risk.errors import InputError
from daily_sync_risk.tasks import (
    load_tasks,
    parse_tasks_csv,
    parse_tasks_json,
    tasks_source_kind,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
SAMPLE_TASKS = REPO_ROOT / "examples" / "sample_tasks.json"


def test_load_sample_json():
    tasks, issues = load_tasks(SAMPLE_TASKS)
    by_id = {task.id: task for task in tasks}
    assert len(tasks) == 7

    t101 = by_id["T-101"]
    assert t101.title == "上线检查清单"
    assert t101.assignee == "alice@example.com"
    assert t101.status == "in_progress"
    assert t101.due_date == date(2026, 12, 18)
    assert t101.blocked is True
    assert t101.dependencies == ("T-102",)
    assert t101.labels == ("release",)
    assert t101.is_open and not t101.is_done
    assert t101.source_url == "https://example.com/tasks/T-101"

    assert by_id["T-103"].assignee is None
    assert by_id["T-105"].is_done and not by_id["T-105"].is_open

    # T-107 的截止日期无法解析：原始值保留，不当作“没有截止日期”
    t107 = by_id["T-107"]
    assert t107.due_date is None
    assert t107.due_date_raw == "TBD"
    assert any(issue.item == "T-107" and issue.field == "due_date" for issue in issues)


def test_json_list_and_missing_fields():
    text = """[
      {"id": "A", "title": "No assignee", "status": "open"},
      {"title": "No id", "status": "open", "due_date": "2026-12-20", "blocked": "yes"},
      {"id": "C", "status": "open"}
    ]"""
    tasks, issues = parse_tasks_json(text)
    assert tasks[0].id == "A" and tasks[0].assignee is None
    assert tasks[1].id == "task:row-2"
    assert tasks[1].blocked is True
    assert tasks[2].title == ""
    assert any(issue.field == "id" and issue.item == "task:row-2" for issue in issues)
    assert any(issue.field == "title" and issue.item == "C" for issue in issues)


def test_csv_import_parses_lists_and_flags():
    text = """id,title,assignee,status,due_date,blocked,dependencies,labels,updated_at,source_url
T-1,First,alice@example.com,open,2026-12-20,true,"T-2;T-3","db,release",2026-12-18T10:00:00+08:00,https://example.com/T-1
,Draft,bob@example.com,in_progress,TBD,maybe,,,
"""
    tasks, issues = parse_tasks_csv(text)
    first = tasks[0]
    assert first.id == "T-1"
    assert first.blocked is True
    assert first.dependencies == ("T-2", "T-3")
    assert first.labels == ("db", "release")
    assert first.source_url == "https://example.com/T-1"

    second = tasks[1]
    assert second.id == "task:row-3"
    assert second.due_date is None and second.due_date_raw == "TBD"
    assert second.blocked is False
    messages = [issue.message for issue in issues if issue.item == "task:row-3"]
    assert any("id" in issue.field for issue in issues)
    assert any("截止日期" in message for message in messages)
    assert any("blocked" in message for message in messages)


def test_csv_from_sample_file():
    tasks, _issues = load_tasks(REPO_ROOT / "examples" / "sample_tasks.csv")
    assert [task.id for task in tasks] == ["C-201", "C-202", "C-203"]
    c202 = tasks[1]
    assert c202.blocked is True
    assert c202.dependencies == ("C-201",)
    assert c202.labels == ("auth", "blocked")


def test_invalid_json_raises_input_error():
    with pytest.raises(InputError):
        parse_tasks_json("{not json")
    with pytest.raises(InputError):
        parse_tasks_json('{"not_tasks": []}')
    with pytest.raises(InputError):
        parse_tasks_json("42")


def test_unsupported_suffix_raises_input_error(tmp_path):
    path = tmp_path / "tasks.txt"
    path.write_text("id,title\n1,x\n", encoding="utf-8")
    with pytest.raises(InputError):
        load_tasks(path)
    assert tasks_source_kind("x.JSON") == "tasks_json"
    assert tasks_source_kind("x.csv") == "tasks_csv"


def test_due_date_datetime_is_reduced_to_date():
    tasks, _issues = parse_tasks_json(
        '[{"id": "D", "title": "t", "status": "open", "due_date": "2026-12-20T23:30:00+08:00"}]'
    )
    assert tasks[0].due_date == date(2026, 12, 20)
