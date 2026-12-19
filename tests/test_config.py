from datetime import date
from pathlib import Path

import pytest

from daily_sync_risk.config import config_to_mapping, load_config, validate_config
from daily_sync_risk.errors import ConfigError


def test_defaults():
    config = validate_config({})
    assert config.timezone == "UTC"
    assert config.analysis_date is None
    assert config.warning_days == 3
    assert config.overlap_policy == "both"
    assert dict(config.severity_overrides) == {}
    assert config.excluded_labels == ()
    assert config.privacy == "standard"
    assert "blocked" in config.blocked_labels


def test_load_yaml(tmp_path):
    path = tmp_path / "config.yaml"
    path.write_text(
        "timezone: Asia/Shanghai\n"
        "analysis_date: 2026-12-19\n"
        "warning_days: 5\n"
        "overlap_policy: participant\n"
        "severity_overrides:\n"
        "  task_overdue: low\n"
        "excluded_labels: [skip, 忽略]\n"
        "privacy: redacted\n"
        "blocked_labels: [blocked, 挂起]\n",
        encoding="utf-8",
    )
    config = load_config(path)
    assert config.timezone == "Asia/Shanghai"
    assert config.analysis_date == date(2026, 12, 19)
    assert config.warning_days == 5
    assert config.overlap_policy == "participant"
    assert dict(config.severity_overrides) == {"task_overdue": "low"}
    assert config.excluded_labels == ("skip", "忽略")
    assert config.privacy == "redacted"
    assert config.blocked_labels == ("blocked", "挂起")


def test_repo_config_file_is_valid():
    repo_root = Path(__file__).resolve().parents[1]
    config = load_config(repo_root / "config.yaml")
    assert config.timezone == "Asia/Shanghai"
    assert config.privacy == "standard"


@pytest.mark.parametrize(
    "data, fragment",
    [
        ({"timezone": "Mars/Olympus"}, "时区"),
        ({"timezone": ""}, "timezone"),
        ({"warning_days": -1}, "warning_days"),
        ({"warning_days": True}, "warning_days"),
        ({"warning_days": "3"}, "warning_days"),
        ({"overlap_policy": "weird"}, "overlap_policy"),
        ({"severity_overrides": {"no_such_rule": "high"}}, "未知规则"),
        ({"severity_overrides": {"task_overdue": "critical"}}, "high/medium/low"),
        ({"severity_overrides": ["task_overdue"]}, "severity_overrides"),
        ({"privacy": "secret"}, "privacy"),
        ({"unknown_key": 1}, "不支持的键"),
        ({"analysis_date": "2026-13-01"}, "analysis_date"),
        ({"excluded_labels": "skip"}, "excluded_labels"),
        ({"blocked_labels": [""]}, "blocked_labels"),
    ],
)
def test_invalid_config_is_rejected(data, fragment):
    with pytest.raises(ConfigError) as excinfo:
        validate_config(data)
    assert fragment in str(excinfo.value)


def test_invalid_yaml_and_missing_file(tmp_path):
    bad = tmp_path / "bad.yaml"
    bad.write_text("timezone: [unclosed\n", encoding="utf-8")
    with pytest.raises(ConfigError):
        load_config(bad)

    with pytest.raises(ConfigError):
        load_config(tmp_path / "missing.yaml")

    with pytest.raises(ConfigError):
        validate_config(["not", "a", "mapping"])  # type: ignore[arg-type]


def test_config_mapping_roundtrip():
    config = validate_config(
        {
            "timezone": "Asia/Shanghai",
            "analysis_date": "2026-12-19",
            "warning_days": 1,
            "overlap_policy": "team",
            "severity_overrides": {"task_blocked": "medium"},
            "excluded_labels": ["skip"],
            "privacy": "redacted",
            "blocked_labels": ["blocked"],
        }
    )
    again = validate_config(config_to_mapping(config))
    assert again == config
