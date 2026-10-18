"""Trwała ewidencja incydentów wykrytych przez model IDS."""

from __future__ import annotations

import sqlite3
from datetime import datetime
from pathlib import Path

import pandas as pd

SEVERITY_BY_CLASS = {
    "U2R": "Krytyczny",
    "R2L": "Wysoki",
    "DoS": "Wysoki",
    "Probe": "Średni",
}
INCIDENT_STATUSES = ("Nowy", "Potwierdzony", "W analizie", "Zamknięty")


class IncidentStore:
    """Zapisuj alarmy i grupuj je w trwałe incydenty SQLite."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._create_schema()

    def _connect(self) -> sqlite3.Connection:
        """Utwórz połączenie zwracające wiersze dostępne po nazwach kolumn."""
        connection = sqlite3.connect(self.path)
        connection.row_factory = sqlite3.Row
        return connection

    def _create_schema(self) -> None:
        """Utwórz tabele wymagane przez kolejkę incydentów."""
        with self._connect() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS incidents (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    attack_class TEXT NOT NULL,
                    protocol TEXT NOT NULL,
                    service TEXT NOT NULL,
                    severity TEXT NOT NULL,
                    status TEXT NOT NULL,
                    event_count INTEGER NOT NULL,
                    first_seen TEXT NOT NULL,
                    last_seen TEXT NOT NULL,
                    sample_flag TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS incident_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    incident_id INTEGER NOT NULL,
                    sequence_number INTEGER NOT NULL,
                    observed_at TEXT NOT NULL,
                    flag TEXT NOT NULL,
                    actual_class TEXT,
                    correct INTEGER,
                    confidence REAL,
                    FOREIGN KEY (incident_id) REFERENCES incidents(id)
                );
                """
            )

    def ingest(self, events: pd.DataFrame, observed_at: datetime | None = None) -> int:
        """Dodaj alarmy z partii i zwróć liczbę przetworzonych alarmów."""
        alarms = events.loc[events["predicted_class"] != "Normal"]
        if alarms.empty:
            return 0

        timestamp = (observed_at or datetime.now().astimezone()).isoformat(
            timespec="seconds"
        )
        with self._connect() as connection:
            for event in alarms.to_dict(orient="records"):
                incident_id = self._find_or_create_incident(
                    connection,
                    event,
                    timestamp,
                )
                connection.execute(
                    """
                    INSERT INTO incident_events (
                        incident_id, sequence_number, observed_at, flag,
                        actual_class, correct, confidence
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        incident_id,
                        int(event["sequence_number"]),
                        timestamp,
                        str(event["flag"]),
                        event.get("actual_class"),
                        int(bool(event.get("correct"))),
                        _optional_float(event.get("confidence")),
                    ),
                )
        return len(alarms)

    def _find_or_create_incident(
        self,
        connection: sqlite3.Connection,
        event: dict,
        timestamp: str,
    ) -> int:
        """Znajdź otwarty incydent tego samego rodzaju albo utwórz nowy."""
        key = (
            str(event["predicted_class"]),
            str(event["protocol_type"]),
            str(event["service"]),
        )
        existing = connection.execute(
            """
            SELECT id FROM incidents
            WHERE attack_class = ? AND protocol = ? AND service = ?
              AND status != 'Zamknięty'
            ORDER BY id DESC LIMIT 1
            """,
            key,
        ).fetchone()
        if existing is not None:
            incident_id = int(existing["id"])
            connection.execute(
                """
                UPDATE incidents
                SET event_count = event_count + 1,
                    last_seen = ?, sample_flag = ?
                WHERE id = ?
                """,
                (timestamp, str(event["flag"]), incident_id),
            )
            return incident_id

        cursor = connection.execute(
            """
            INSERT INTO incidents (
                attack_class, protocol, service, severity, status,
                event_count, first_seen, last_seen, sample_flag
            ) VALUES (?, ?, ?, ?, 'Nowy', 1, ?, ?, ?)
            """,
            (
                *key,
                SEVERITY_BY_CLASS.get(key[0], "Średni"),
                timestamp,
                timestamp,
                str(event["flag"]),
            ),
        )
        return int(cursor.lastrowid)

    def list_incidents(self) -> pd.DataFrame:
        """Zwróć incydenty od ostatnio aktualizowanego."""
        with self._connect() as connection:
            return pd.read_sql_query(
                "SELECT * FROM incidents ORDER BY last_seen DESC, id DESC",
                connection,
            )

    def list_events(self, incident_id: int) -> pd.DataFrame:
        """Zwróć dowody należące do wskazanego incydentu."""
        with self._connect() as connection:
            return pd.read_sql_query(
                """
                SELECT sequence_number, observed_at, flag, confidence
                FROM incident_events
                WHERE incident_id = ?
                ORDER BY id DESC
                """,
                connection,
                params=(incident_id,),
            )

    def update_status(self, incident_id: int, status: str) -> None:
        """Zmień etap obsługi incydentu."""
        if status not in INCIDENT_STATUSES:
            raise ValueError(f"Nieobsługiwany status incydentu: {status}.")
        with self._connect() as connection:
            connection.execute(
                "UPDATE incidents SET status = ? WHERE id = ?",
                (status, incident_id),
            )

    def clear(self) -> None:
        """Usuń dane bieżącej symulacji, zachowując strukturę bazy."""
        with self._connect() as connection:
            connection.execute("DELETE FROM incident_events")
            connection.execute("DELETE FROM incidents")


def _optional_float(value: object) -> float | None:
    """Zamień wartość na liczbę, pozostawiając brak danych jako NULL."""
    if value is None or pd.isna(value):
        return None
    return float(value)
