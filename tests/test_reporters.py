import json
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from daily_sync_risk.config import validate_config
from daily_sync_risk.pipeline import Inputs, run_analysis
from daily_sync_risk.reporters import (
    render_html,
    render_json,
    render_markdown,
    render_report,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
SH = ZoneInfo("Asia/Shanghai")
NOW = datetime(2026, 12, 19, 20, 0, tzinfo=SH)


def sample_report(privacy: str = "standard"):
    config = validate_config(
        {
            "timezone": "Asia/Shanghai",
            "analysis_date": date(2026, 12, 19),
            "warning_days": 3,
            "privacy": privacy,
        }
    )
    return run_analysis(
        config,
        Inputs(
            calendar_paths=(str(REPO_ROOT / "examples" / "sample.ics"),),
            task_paths=(str(REPO_ROOT / "examples" / "sample_tasks.json"),),
        ),
        now=NOW,
    )


def test_generated_report_covers_all_rules_and_meta():
    report = sample_report()
    assert report.analysis_date == date(2026, 12, 19)
    assert report.timezone == "Asia/Shanghai"
    assert report.generated_at.isoformat(timespec="seconds") == "2026-12-19T20:00:00+08:00"
    assert [source.kind for source in report.sources] == ["calendar", "tasks_json"]
    assert report.summary["events_total"] == 6
    assert report.summary["events_usable_for_overlap"] == 4
    assert report.summary["tasks_total"] == 7
    for rule in (
        "calendar_overlap",
        "task_overdue",
        "task_due_soon",
        "task_blocked",
        "task_missing_assignee",
        "task_missing_due_date",
        "task_unfinished_dependency",
        "needs_confirmation",
    ):
        assert report.summary["by_rule"][rule] > 0, rule


def test_markdown_contains_required_sections():
    markdown = render_markdown(sample_report())
    for heading in (
        "# Daily Sync Risk 报告",
        "## 基本信息",
        "## 数据来源",
        "## 数据摘要",
        "## 风险统计",
        "## 风险详情",
        "## 未分析或无法解析的数据",
        "## 数据充分性提示",
        "## 隐私说明",
        "## 免责声明",
    ):
        assert heading in markdown
    assert "生成时间" in markdown
    assert "分析日期" in markdown
    assert "显示时区" in markdown
    assert "置信度" in markdown
    assert "证据" in markdown
    assert "建议" in markdown
    assert "需确认" in markdown
    assert "不是对结果、进度或任何个人表现的确定性预测" in markdown
    assert "必定" not in markdown
    assert "表现不佳" not in markdown


def test_json_report_is_machine_readable():
    text = render_json(sample_report())
    data = json.loads(text)
    assert data["schema_version"] == "1.0"
    assert data["analysis_date"] == "2026-12-19"
    assert data["timezone"] == "Asia/Shanghai"
    assert data["privacy"]["mode"] == "standard"
    assert data["privacy"]["note"]
    assert data["disclaimer"]
    assert data["sources"][0]["kind"] == "calendar"
    assert data["summary"]["risks_total"] == len(data["risks"])
    assert data["risks"]
    for risk in data["risks"]:
        assert set(risk.keys()) == {
            "id",
            "rule",
            "severity",
            "affected_items",
            "reason",
            "evidence",
            "recommendation",
            "confidence",
        }
        assert risk["severity"] in {"high", "medium", "low"}
        assert risk["confidence"] in {"high", "medium", "low"}
        assert risk["affected_items"]
        assert isinstance(risk["evidence"], dict)
    # 输出可再次作为 JSON 解析
    json.loads(render_json(sample_report()))
    assert data["unanalyzed"]


def test_html_is_self_contained_and_escaped(tmp_path):
    tasks_path = tmp_path / "tasks.json"
    tasks_path.write_text(
        json.dumps(
            [
                {
                    "id": "X1",
                    "title": "<script>alert(1)</script>",
                    "status": "open",
                    "due_date": "2026-12-18",
                    "assignee": "a@example.com",
                }
            ]
        ),
        encoding="utf-8",
    )
    config = validate_config(
        {"timezone": "Asia/Shanghai", "analysis_date": date(2026, 12, 19)}
    )
    report = run_analysis(config, Inputs(task_paths=(str(tasks_path),)), now=NOW)
    html = render_html(report)
    assert html.startswith("<!DOCTYPE html>")
    assert "Daily Sync Risk 报告" in html
    assert "<script>alert(1)</script>" not in html
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html
    assert "隐私说明" in html
    assert "免责声明" in html


def test_no_risk_message_is_explicit(tmp_path):
    tasks_path = tmp_path / "tasks.csv"
    tasks_path.write_text(
        "id,title,assignee,status,due_date,blocked,dependencies,labels,updated_at,source_url\n"
        "T-1,Done task,alice@example.com,done,2026-12-10,false,,,,\n",
        encoding="utf-8",
    )
    config = validate_config(
        {"timezone": "Asia/Shanghai", "analysis_date": date(2026, 12, 19)}
    )
    report = run_analysis(config, Inputs(task_paths=(str(tasks_path),)), now=NOW)
    assert report.summary["risks_total"] == 0
    markdown = render_markdown(report)
    assert "未发现可报告的风险" in markdown
    assert "没有导入任何日历事件" in markdown
    data = json.loads(render_json(report))
    assert data["risks"] == []
    assert data["unanalyzed"] == []


def test_redacted_mode_hides_identifying_text():
    report = sample_report(privacy="redacted")
    markdown = render_markdown(report)
    data = json.loads(render_json(report))
    combined = markdown + json.dumps(data, ensure_ascii=False)
    for raw in (
        "alice@example.com",
        "bob@example.com",
        "每日同步会",
        "设计评审",
        "上线检查清单",
        "平台组每日站会",
        "https://example.com/tasks/T-101",
    ):
        assert raw not in combined, raw
    assert data["privacy"]["mode"] == "redacted"
    assert data["risks"], "脱敏后仍应保留风险条目"
    assert "<人员-" in combined
    assert "<标题-" in combined


def test_render_report_dispatch():
    report = sample_report()
    assert render_report(report, "md") == render_markdown(report)
    assert render_report(report, "json") == render_json(report)
    assert render_report(report, "html") == render_html(report)
    try:
        render_report(report, "pdf")
    except ValueError as exc:
        assert "未知输出格式" in str(exc)
    else:  # pragma: no cover
        raise AssertionError("未知格式应该抛出 ValueError")
