"""Renderowanie płynnej konsoli incydentów działającej w przeglądarce."""

import json
from pathlib import Path
from typing import Any

TEMPLATE_PATH = Path(__file__).with_name("dashboard_template.html")


def render_dashboard_html(payload: dict[str, Any]) -> str:
    """Wstaw dane symulacji do samodzielnego interfejsu HTML."""
    template = TEMPLATE_PATH.read_text(encoding="utf-8")
    serialized = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    serialized = serialized.replace("</", "<\\/")
    return template.replace("__DASHBOARD_PAYLOAD__", serialized)
