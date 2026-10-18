"""Testy trwałej ewidencji incydentów."""

from datetime import UTC, datetime

import pandas as pd
import pytest

from ids_kdd99.incidents import IncidentStore


def _events() -> pd.DataFrame:
    """Utwórz alarmy i ruch normalny dla testu agregacji."""
    return pd.DataFrame(
        {
            "sequence_number": [1, 2, 3, 4],
            "protocol_type": ["tcp", "tcp", "tcp", "icmp"],
            "service": ["http", "http", "http", "eco_i"],
            "flag": ["S0", "S0", "SF", "REJ"],
            "actual_class": ["DoS", "DoS", "Normal", "Probe"],
            "predicted_class": ["DoS", "DoS", "Normal", "Probe"],
            "correct": [True, True, True, True],
            "confidence": [0.9, 0.8, 0.99, 0.7],
        }
    )


def test_groups_related_alerts_and_ignores_normal_traffic(tmp_path) -> None:
    """Powiązane alarmy powinny utworzyć jeden trwały incydent."""
    database = tmp_path / "incidents.sqlite3"
    observed_at = datetime(2026, 10, 18, 10, 30, tzinfo=UTC)

    store = IncidentStore(database)
    alarm_count = store.ingest(_events(), observed_at)
    incidents = store.list_incidents()

    assert alarm_count == 3
    assert len(incidents) == 2
    dos = incidents.loc[incidents["attack_class"] == "DoS"].iloc[0]
    assert dos["event_count"] == 2
    assert dos["severity"] == "Wysoki"
    assert dos["status"] == "Nowy"
    assert len(store.list_events(int(dos["id"]))) == 2

    reopened = IncidentStore(database)
    assert len(reopened.list_incidents()) == 2


def test_closed_incident_is_not_reused(tmp_path) -> None:
    """Kolejny alarm po zamknięciu powinien utworzyć nowy incydent."""
    store = IncidentStore(tmp_path / "incidents.sqlite3")
    one_alarm = _events().iloc[[0]]
    store.ingest(one_alarm)
    first_id = int(store.list_incidents().iloc[0]["id"])

    store.update_status(first_id, "Zamknięty")
    store.ingest(one_alarm)

    assert len(store.list_incidents()) == 2


def test_rejects_unknown_incident_status(tmp_path) -> None:
    """Magazyn nie powinien przyjąć statusu spoza procesu obsługi."""
    store = IncidentStore(tmp_path / "incidents.sqlite3")

    with pytest.raises(ValueError, match="Nieobsługiwany status"):
        store.update_status(1, "Usunięty")


def test_clear_removes_incidents_and_evidence(tmp_path) -> None:
    """Reset symulacji powinien wyczyścić całą kolejkę."""
    store = IncidentStore(tmp_path / "incidents.sqlite3")
    store.ingest(_events())

    store.clear()

    assert store.list_incidents().empty
