"""Logika symulowanego strumienia rekordów KDD dla aplikacji."""

from dataclasses import dataclass

import pandas as pd


@dataclass(frozen=True)
class StreamSummary:
    """Liczniki opisujące dotychczas przetworzone rekordy."""

    processed: int
    alarms: int
    correct: int
    accuracy: float
    attacks: int
    detected_attacks: int
    false_alarms: int
    missed_attacks: int


def summarize_stream(events: pd.DataFrame) -> StreamSummary:
    """Oblicz stan dashboardu na podstawie przetworzonych zdarzeń."""
    if events.empty:
        return StreamSummary(0, 0, 0, 0.0, 0, 0, 0, 0)
    required_columns = {"actual_class", "predicted_class", "correct"}
    missing_columns = sorted(required_columns - set(events.columns))
    if missing_columns:
        columns = ", ".join(missing_columns)
        raise ValueError(f"Brak kolumn zdarzeń: {columns}.")

    actual_attack = events["actual_class"] != "Normal"
    predicted_attack = events["predicted_class"] != "Normal"
    processed = len(events)
    correct = int(events["correct"].sum())
    return StreamSummary(
        processed=processed,
        alarms=int(predicted_attack.sum()),
        correct=correct,
        accuracy=correct / processed,
        attacks=int(actual_attack.sum()),
        detected_attacks=int((actual_attack & predicted_attack).sum()),
        false_alarms=int((~actual_attack & predicted_attack).sum()),
        missed_attacks=int((actual_attack & ~predicted_attack).sum()),
    )


def build_confusion_table(events: pd.DataFrame) -> pd.DataFrame:
    """Zbuduj macierz pomyłek dla dotychczasowego fragmentu strumienia."""
    if events.empty:
        return pd.DataFrame()
    return pd.crosstab(
        events["actual_class"],
        events["predicted_class"],
        rownames=["Klasa rzeczywista"],
        colnames=["Klasa przewidziana"],
        dropna=False,
    )
