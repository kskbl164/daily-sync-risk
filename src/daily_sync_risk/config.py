"""配置加载与校验。

未指定的字段使用内置默认值；未知键会被视为错误，避免拼写错误被静默忽略。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path
from typing import Any, Mapping
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import yaml

from .errors import ConfigError
from .rules import RULE_NAMES

SEVERITIES = ("high", "medium", "low")
PRIVACY_MODES = ("standard", "redacted")
OVERLAP_POLICIES = ("both", "participant", "team")
DEFAULT_BLOCKED_LABELS = ("blocked", "阻塞")
KNOWN_KEYS = (
    "timezone",
    "analysis_date",
    "warning_days",
    "overlap_policy",
    "severity_overrides",
    "excluded_labels",
    "privacy",
    "blocked_labels",
)


@dataclass(frozen=True)
class Config:
    timezone: str = "UTC"
    analysis_date: date | None = None
    warning_days: int = 3
    overlap_policy: str = "both"
    severity_overrides: Mapping[str, str] = field(default_factory=dict)
    excluded_labels: tuple[str, ...] = ()
    privacy: str = "standard"
    blocked_labels: tuple[str, ...] = DEFAULT_BLOCKED_LABELS


def _string_list(value: Any, name: str) -> tuple[str, ...]:
    if value is None:
        return ()
    if isinstance(value, str) or not isinstance(value, (list, tuple)):
        raise ConfigError(f"{name} 必须是字符串列表")
    result: list[str] = []
    for item in value:
        if not isinstance(item, str) or not item.strip():
            raise ConfigError(f"{name} 中的每一项都必须是非空字符串")
        result.append(item.strip())
    return tuple(result)


def validate_config(data: Mapping[str, Any] | None, base: Config | None = None) -> Config:
    """校验配置映射。base 中的值先作为默认值，再由 data 覆盖。"""
    base_config = base or Config()
    if data is None:
        data = {}
    if not isinstance(data, Mapping):
        raise ConfigError("配置必须是键值映射")

    unknown = sorted(set(data) - set(KNOWN_KEYS))
    if unknown:
        raise ConfigError(f"配置包含不支持的键：{', '.join(str(key) for key in unknown)}")

    merged = config_to_mapping(base_config)
    merged.update(dict(data))

    timezone = merged.get("timezone")
    if not isinstance(timezone, str) or not timezone.strip():
        raise ConfigError("timezone 必须是非空的 IANA 时区名称，例如 Asia/Shanghai")
    timezone = timezone.strip()
    try:
        ZoneInfo(timezone)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise ConfigError(f"无法识别的时区：{timezone}") from exc

    raw_date = merged.get("analysis_date")
    analysis_date: date | None
    if raw_date is None or raw_date == "":
        analysis_date = None
    elif isinstance(raw_date, datetime):
        raise ConfigError("analysis_date 只接受日期（YYYY-MM-DD），不接受时间")
    elif isinstance(raw_date, date):
        analysis_date = raw_date
    elif isinstance(raw_date, str):
        try:
            analysis_date = date.fromisoformat(raw_date.strip())
        except ValueError as exc:
            raise ConfigError(
                f"analysis_date 格式应为 YYYY-MM-DD，实际为：{raw_date}"
            ) from exc
    else:
        raise ConfigError("analysis_date 必须是 YYYY-MM-DD 字符串，或留空使用系统日期")

    warning_days = merged.get("warning_days")
    if (
        isinstance(warning_days, bool)
        or not isinstance(warning_days, int)
        or not (0 <= warning_days <= 365)
    ):
        raise ConfigError("warning_days 必须是 0–365 的整数")

    overlap_policy = merged.get("overlap_policy")
    if overlap_policy not in OVERLAP_POLICIES:
        raise ConfigError(
            f"overlap_policy 必须是 {', '.join(OVERLAP_POLICIES)} 之一"
        )

    raw_overrides = merged.get("severity_overrides")
    if raw_overrides is None:
        raw_overrides = {}
    if not isinstance(raw_overrides, Mapping):
        raise ConfigError("severity_overrides 必须是“规则名: 级别”的映射")
    severity_overrides: dict[str, str] = {}
    for rule, level in raw_overrides.items():
        if rule not in RULE_NAMES:
            raise ConfigError(f"severity_overrides 包含未知规则：{rule}")
        if level not in SEVERITIES:
            raise ConfigError(
                f"规则 {rule} 的级别必须是 high/medium/low，实际为：{level}"
            )
        severity_overrides[str(rule)] = str(level)

    excluded_labels = _string_list(merged.get("excluded_labels"), "excluded_labels")
    blocked_labels = _string_list(merged.get("blocked_labels"), "blocked_labels")

    privacy = merged.get("privacy")
    if privacy not in PRIVACY_MODES:
        raise ConfigError("privacy 必须是 standard 或 redacted")

    return Config(
        timezone=timezone,
        analysis_date=analysis_date,
        warning_days=warning_days,
        overlap_policy=overlap_policy,
        severity_overrides=severity_overrides,
        excluded_labels=excluded_labels,
        privacy=privacy,
        blocked_labels=blocked_labels,
    )


def config_to_mapping(config: Config) -> dict[str, Any]:
    return {
        "timezone": config.timezone,
        "analysis_date": config.analysis_date,
        "warning_days": config.warning_days,
        "overlap_policy": config.overlap_policy,
        "severity_overrides": dict(config.severity_overrides),
        "excluded_labels": list(config.excluded_labels),
        "privacy": config.privacy,
        "blocked_labels": list(config.blocked_labels),
    }


def load_config(path: str | Path | None = None) -> Config:
    if path is None:
        return validate_config({})
    file_path = Path(path)
    try:
        text = file_path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError) as exc:
        raise ConfigError(f"无法读取配置文件 {file_path}：{exc}") from exc
    try:
        raw = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        raise ConfigError(f"配置文件不是合法的 YAML：{exc}") from exc
    if raw is None:
        raw = {}
    return validate_config(raw)
