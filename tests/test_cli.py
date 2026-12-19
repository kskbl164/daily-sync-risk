import json
from pathlib import Path

from daily_sync_risk.cli import main

REPO_ROOT = Path(__file__).resolve().parents[1]
CAL = REPO_ROOT / "examples" / "sample.ics"
TASKS = REPO_ROOT / "examples" / "sample_tasks.json"


def test_cli_json_to_file(tmp_path, capsys):
    out = tmp_path / "report.json"
    code = main(
        [
            "--calendar",
            str(CAL),
            "--tasks",
            str(TASKS),
            "--date",
            "2026-12-19",
            "--timezone",
            "Asia/Shanghai",
            "--format",
            "json",
            "--out",
            str(out),
        ]
    )
    assert code == 0
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["analysis_date"] == "2026-12-19"
    assert data["timezone"] == "Asia/Shanghai"
    assert data["summary"]["risks_total"] > 0
    assert "报告已写入" in capsys.readouterr().err


def test_cli_rejects_bad_date(capsys):
    code = main(["--calendar", str(CAL), "--date", "2026-13-01"])
    assert code == 2
    assert "analysis_date" in capsys.readouterr().err


def test_cli_missing_inputs(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    code = main([])
    assert code == 2
    assert "未指定" in capsys.readouterr().err


def test_cli_missing_file(capsys):
    code = main(["--calendar", "no-such-file.ics"])
    assert code == 2
    assert "无法读取日历文件" in capsys.readouterr().err


def test_cli_demo_mode(monkeypatch, capsys):
    monkeypatch.chdir(REPO_ROOT)
    code = main(["--date", "2026-12-19"])
    assert code == 0
    captured = capsys.readouterr()
    assert "# Daily Sync Risk 报告" in captured.out
    assert "使用 examples/ 示例数据" in captured.err


def test_cli_config_and_override(tmp_path, capsys):
    config = tmp_path / "config.yaml"
    config.write_text(
        "timezone: Asia/Shanghai\nanalysis_date: 2026-12-19\nprivacy: redacted\n",
        encoding="utf-8",
    )
    code = main(
        [
            "--config",
            str(config),
            "--calendar",
            str(CAL),
            "--tasks",
            str(TASKS),
            "--format",
            "json",
        ]
    )
    assert code == 0
    data = json.loads(capsys.readouterr().out)
    assert data["privacy"]["mode"] == "redacted"
    assert data["analysis_date"] == "2026-12-19"
    assert "alice@example.com" not in json.dumps(data, ensure_ascii=False)


def test_cli_rejects_bad_github_limit(capsys):
    code = main(["--github-repo", "owner/repo", "--github-limit", "0"])
    assert code == 2
    assert "github-limit" in capsys.readouterr().err
