"""报告输出入口。"""

from __future__ import annotations

from ..models import ReportData
from .html import render_html
from .json_report import render_json
from .markdown import render_markdown

_FORMATS = {
    "md": render_markdown,
    "markdown": render_markdown,
    "json": render_json,
    "html": render_html,
}


def render_report(data: ReportData, fmt: str = "md") -> str:
    try:
        renderer = _FORMATS[fmt.lower()]
    except KeyError as exc:
        raise ValueError(f"未知输出格式：{fmt}（可选：md、json、html）") from exc
    return renderer(data)


__all__ = ["render_html", "render_json", "render_markdown", "render_report"]
