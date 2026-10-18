"""Testy logiki symulowanego strumienia rekordów."""

import numpy as np
import pandas as pd

from ids_kdd99.streaming import (
    build_confusion_table,
    predict_stream_batch,
    summarize_stream,
)


class FixedPredictor:
    """Prosty predyktor zwracający ustaloną sekwencję klas."""

    def __init__(self, predictions: list[str]) -> None:
        self.predictions = np.asarray(predictions)

    def predict(self, features: pd.DataFrame) -> np.ndarray:
        """Zwróć tyle predykcji, ile przekazano rekordów."""
        return self.predictions[: len(features)]


def _make_dataset() -> pd.DataFrame:
    """Utwórz minimalny poprawny fragment oczyszczonych danych."""
    return pd.DataFrame(
        {
            "duration": [0, 1, 2, 3],
            "protocol_type": ["tcp", "tcp", "udp", "icmp"],
            "service": ["http", "ftp", "private", "eco_i"],
            "flag": ["SF", "SF", "S0", "REJ"],
            "attack_type": ["normal", "guess_passwd", "neptune", "ipsweep"],
            "attack_class": ["Normal", "R2L", "DoS", "Probe"],
        }
    )


def test_predicts_selected_batch_and_preserves_context() -> None:
    """Partia powinna zawierać predykcję, etykietę i dane zdarzenia."""
    dataset = _make_dataset()
    predictor = FixedPredictor(["Normal", "DoS"])

    events = predict_stream_batch(predictor, dataset, start=1, batch_size=2)

    assert list(events["sequence_number"]) == [2, 3]
    assert list(events["actual_class"]) == ["R2L", "DoS"]
    assert list(events["predicted_class"]) == ["Normal", "DoS"]
    assert list(events["correct"]) == [False, True]
    assert list(events["service"]) == ["ftp", "private"]


def test_summarizes_alerts_and_detection_errors() -> None:
    """Podsumowanie powinno rozróżniać pominięcia i fałszywe alarmy."""
    events = pd.DataFrame(
        {
            "actual_class": ["Normal", "R2L", "DoS", "Normal"],
            "predicted_class": ["Normal", "Normal", "Probe", "DoS"],
            "correct": [True, False, False, False],
        }
    )

    summary = summarize_stream(events)

    assert summary.processed == 4
    assert summary.alarms == 2
    assert summary.accuracy == 0.25
    assert summary.attacks == 2
    assert summary.detected_attacks == 1
    assert summary.missed_attacks == 1
    assert summary.false_alarms == 1


def test_builds_confusion_table() -> None:
    """Macierz powinna zestawiać klasy rzeczywiste i przewidziane."""
    events = pd.DataFrame(
        {
            "actual_class": ["Normal", "R2L", "R2L"],
            "predicted_class": ["Normal", "Normal", "R2L"],
        }
    )

    table = build_confusion_table(events)

    assert table.loc["R2L", "Normal"] == 1
    assert table.loc["R2L", "R2L"] == 1


def test_returns_empty_batch_after_end_of_stream() -> None:
    """Po końcu danych funkcja powinna zwrócić pustą tabelę."""
    dataset = _make_dataset()
    predictor = FixedPredictor([])

    events = predict_stream_batch(predictor, dataset, start=4, batch_size=10)

    assert events.empty
