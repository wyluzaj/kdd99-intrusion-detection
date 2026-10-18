"""Testy renderowania przeglądarkowej konsoli incydentów."""

from ids_kdd99.web_dashboard import render_dashboard_html


def test_embeds_payload_in_dashboard_template() -> None:
    """Renderer powinien umieścić dane i usunąć znacznik szablonu."""
    html = render_dashboard_html({"batches": [], "name": "Probe"})

    assert "__DASHBOARD_PAYLOAD__" not in html
    assert '"name":"Probe"' in html
    assert "setInterval" in html


def test_escapes_closing_script_sequence_in_payload() -> None:
    """Dane nie powinny umożliwiać zamknięcia elementu script."""
    html = render_dashboard_html({"value": "</script>"})

    assert '"value":"<\\/script>"' in html
