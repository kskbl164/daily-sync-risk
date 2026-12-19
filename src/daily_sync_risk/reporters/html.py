"""独立 HTML 报告：无外部资源，样式内联。"""

from __future__ import annotations

import html
import json

from ..models import ReportData
from .common import (
    report_title,
    risk_title,
    rule_hits_text,
    severity_counts_text,
    summary_lines,
)

_CSS = """
:root { color-scheme: light dark; }
body { font-family: -apple-system, "Segoe UI", "PingFang SC", "Microsoft YaHei", sans-serif;
       margin: 0; padding: 24px; line-height: 1.6; background: #f6f7f9; color: #1c1e21; }
main { max-width: 960px; margin: 0 auto; background: #fff; padding: 28px 32px;
       border-radius: 10px; box-shadow: 0 1px 4px rgba(0,0,0,.08); }
h1 { margin-top: 0; font-size: 1.6rem; }
h2 { margin-top: 2rem; font-size: 1.2rem; border-bottom: 1px solid #e3e5e8; padding-bottom: 6px; }
h3 { font-size: 1rem; margin: 0 0 10px; }
.disclaimer { background: #fff8e6; border-left: 4px solid #e0a800; padding: 10px 14px; }
.meta, .source { color: #555; }
.badge { display: inline-block; padding: 1px 8px; border-radius: 999px; font-size: .78rem;
         color: #fff; vertical-align: middle; }
.badge.high { background: #c0392b; }
.badge.medium { background: #b9770e; }
.badge.low { background: #5b7c99; }
.rule { color: #666; font-weight: normal; font-size: .85rem; }
.risk { border: 1px solid #e3e5e8; border-left: 4px solid #b9770e; border-radius: 6px;
        padding: 14px 18px; margin-bottom: 14px; }
dl { display: grid; grid-template-columns: 5.5em 1fr; gap: 4px 10px; margin: 0; }
dt { color: #666; }
dd { margin: 0; overflow-wrap: anywhere; }
pre { background: #f3f4f6; padding: 10px; border-radius: 6px; overflow-x: auto; font-size: .82rem; }
ul { padding-left: 1.2rem; }
code { background: #f3f4f6; padding: 1px 4px; border-radius: 3px; }
footer { margin-top: 2rem; color: #666; font-size: .85rem; }
"""


def render_html(data: ReportData) -> str:
    esc = html.escape

    def code(value: object) -> str:
        return f"<code>{esc(str(value))}</code>"

    parts: list[str] = []
    add = parts.append

    add("<!DOCTYPE html>")
    add('<html lang="zh-CN">')
    add("<head>")
    add('<meta charset="utf-8">')
    add('<meta name="viewport" content="width=device-width, initial-scale=1">')
    add(f"<title>{esc(report_title(data))}</title>")
    add(f"<style>{_CSS}</style>")
    add("</head>")
    add("<body>")
    add("<main>")
    add(f"<h1>{esc(report_title(data))}</h1>")
    add(f'<p class="disclaimer">{esc(data.disclaimer)}</p>')

    add("<h2>基本信息</h2>")
    add('<ul class="meta">')
    add(f"<li>生成时间：{esc(data.generated_at.isoformat(timespec='seconds'))}</li>")
    add(f"<li>分析日期：{esc(data.analysis_date.isoformat())}</li>")
    add(f"<li>显示时区：{esc(data.timezone)}</li>")
    add(f"<li>隐私模式：{esc(data.privacy_mode)}</li>")
    add("</ul>")

    add("<h2>数据来源</h2>")
    if data.sources:
        add('<ul class="source">')
        for source in data.sources:
            note = f"，{source.note}" if source.note else ""
            add(
                "<li>"
                + code(source.kind)
                + f"：{esc(source.location)}（{source.item_count} 条{esc(note)}）</li>"
            )
        add("</ul>")
    else:
        add("<p>无</p>")

    add("<h2>数据摘要</h2>")
    add("<ul>")
    for line in summary_lines(data.summary):
        add(f"<li>{esc(line)}</li>")
    add("</ul>")

    add("<h2>风险统计</h2>")
    add("<ul>")
    add(f"<li>风险总数：{data.summary.get('risks_total', 0)}</li>")
    add(f"<li>按级别：{esc(severity_counts_text(data.summary))}</li>")
    add(f"<li>规则命中：{esc(rule_hits_text(data.summary))}</li>")
    if data.notes:
        for note in data.notes:
            add(f"<li>备注：{esc(note)}</li>")
    add("</ul>")

    add("<h2>风险详情</h2>")
    if not data.risks:
        add("<p>未发现可报告的风险。</p>")
    for index, risk in enumerate(data.risks, start=1):
        add('<article class="risk">')
        add(
            f'<h3><span class="badge {esc(risk.severity)}">{esc(risk.severity)}</span> '
            f"{index}. {esc(risk_title(risk))} "
            f'<span class="rule">{esc(risk.rule)}</span></h3>'
        )
        add("<dl>")
        add(f"<dt>置信度</dt><dd>{esc(risk.confidence)}</dd>")
        add(f"<dt>风险 ID</dt><dd>{code(risk.id)}</dd>")
        affected = "、".join(code(item) for item in risk.affected_items) or "无"
        add(f"<dt>涉及条目</dt><dd>{affected}</dd>")
        add(f"<dt>原因</dt><dd>{esc(risk.reason)}</dd>")
        evidence = json.dumps(risk.evidence, ensure_ascii=False, indent=2, default=str)
        add(f"<dt>证据</dt><dd><pre>{esc(evidence)}</pre></dd>")
        add(f"<dt>建议</dt><dd>{esc(risk.recommendation)}</dd>")
        add("</dl>")
        add("</article>")

    add("<h2>未分析或无法解析的数据</h2>")
    if data.unanalyzed:
        add("<ul>")
        for issue in data.unanalyzed:
            add(
                f"<li>{code(issue.item)}（字段 {code(issue.field or '未注明')}）："
                f"{esc(issue.message)}（来源：{esc(issue.source)}）</li>"
            )
        add("</ul>")
    else:
        add("<p>无</p>")

    add("<h2>数据充分性提示</h2>")
    add("<ul>")
    confirmation = data.summary.get("by_rule", {}).get("needs_confirmation", 0)
    if confirmation:
        add(
            f"<li>有 {confirmation} 项数据不足或无法可靠解析，已标记为“需确认”，"
            "相关结论可能不完整。</li>"
        )
    if data.summary.get("risks_total", 0) == 0:
        add(
            "<li>基于当前已提供的数据，未发现可报告的风险；这不代表不存在问题，"
            "请留意数据是否完整。</li>"
        )
    if data.summary.get("events_total", 0) == 0:
        add("<li>没有导入任何日历事件，日程冲突分析未执行。</li>")
    if data.summary.get("tasks_total", 0) == 0:
        add("<li>没有导入任何任务，任务相关判断未执行。</li>")
    if (
        not confirmation
        and data.summary.get("risks_total", 0) > 0
        and data.summary.get("events_total", 0) > 0
        and data.summary.get("tasks_total", 0) > 0
    ):
        add("<li>已按当前输入完成可执行的规则检查；风险项需要人工确认。</li>")
    add("</ul>")

    add("<h2>隐私说明</h2>")
    add(f"<p>{esc(data.privacy_note)}</p>")
    add("<h2>免责声明</h2>")
    add(f"<p>{esc(data.disclaimer)}</p>")
    add("</main>")
    add("</body>")
    add("</html>")
    return "\n".join(parts) + "\n"
