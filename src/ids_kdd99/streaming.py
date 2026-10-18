"""Logika symulowanego strumienia rekordów KDD dla aplikacji."""

from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator

from ids_kdd99.data import TARGET_COLUMN
from ids_kdd99.preprocessing import split_features_and_target

EVENT_COLUMNS = (
    "sequence_number",
    "protocol_type",
    "service",
    "flag",
    "duration",
    "src_bytes",
    "dst_bytes",
    "count",
    "srv_count",
    "serror_rate",
    "rerror_rate",
    "num_failed_logins",
    "attack_type",
    "actual_class",
    "predicted_class",
    "confidence",
    "correct",
)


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


def predict_stream_batch(
    pipeline: BaseEstimator,
    dataset: pd.DataFrame,
    start: int,
    batch_size: int,
) -> pd.DataFrame:
    """Przewidź kolejną partię rekordów i zbuduj tabelę zdarzeń."""
    if start < 0:
        raise ValueError("Pozycja początkowa nie może być ujemna.")
    if batch_size <= 0:
        raise ValueError("Rozmiar partii musi być dodatni.")
    if start >= len(dataset):
        return pd.DataFrame(columns=EVENT_COLUMNS)

    stop = min(start + batch_size, len(dataset))
    batch = dataset.iloc[start:stop]
    features, actual_classes = split_features_and_target(batch)
    predicted_classes = pipeline.predict(features)
    confidence = np.full(len(batch), np.nan)
    if hasattr(pipeline, "predict_proba"):
        probabilities = pipeline.predict_proba(features)
        confidence = np.max(probabilities, axis=1)

    return pd.DataFrame(
        {
            "sequence_number": np.arange(start + 1, stop + 1),
            "protocol_type": batch["protocol_type"].to_numpy(),
            "service": batch["service"].to_numpy(),
            "flag": batch["flag"].to_numpy(),
            "duration": _event_values(batch, "duration"),
            "src_bytes": _event_values(batch, "src_bytes"),
            "dst_bytes": _event_values(batch, "dst_bytes"),
            "count": _event_values(batch, "count"),
            "srv_count": _event_values(batch, "srv_count"),
            "serror_rate": _event_values(batch, "serror_rate"),
            "rerror_rate": _event_values(batch, "rerror_rate"),
            "num_failed_logins": _event_values(batch, "num_failed_logins"),
            "attack_type": batch[TARGET_COLUMN].to_numpy(),
            "actual_class": actual_classes.to_numpy(),
            "predicted_class": predicted_classes,
            "confidence": confidence,
            "correct": predicted_classes == actual_classes.to_numpy(),
        }
    )


def _event_values(batch: pd.DataFrame, column: str) -> np.ndarray:
    """Pobierz cechę kontekstową albo zwróć brakujące wartości."""
    if column in batch:
        return batch[column].to_numpy()
    return np.full(len(batch), np.nan)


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
