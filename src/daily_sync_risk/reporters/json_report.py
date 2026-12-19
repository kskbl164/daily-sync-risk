"""JSON 报告：用于机器读取与二次处理。"""

from __future__ import annotations

import json

from ..models import ReportData
from .common import risk_to_dict


def render_json(data: ReportData) -> str:
    payload = {
        "schema_version": data.schema_version,
        "generated_at": data.generated_at.isoformat(timespec="seconds"),
        "analysis_date": data.analysis_date.isoformat(),
        "timezone": data.timezone,
        "privacy": {
            "mode": data.privacy_mode,
            "note": data.privacy_note,
        },
        "sources": [
            {
                "kind": source.kind,
                "location": source.location,
                "items": source.item_count,
                "note": source.note,
            }
            for source in data.sources
        ],
        "summary": data.summary,
        "risks": [risk_to_dict(risk) for risk in data.risks],
        "unanalyzed": [
            {
                "source": issue.source,
                "item": issue.item,
                "field": issue.field,
                "message": issue.message,
            }
            for issue in data.unanalyzed
        ],
        "notes": list(data.notes),
        "disclaimer": data.disclaimer,
    }
    return json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
