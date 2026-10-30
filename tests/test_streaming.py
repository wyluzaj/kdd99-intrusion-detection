"""Testy logiki symulowanego strumienia rekordów."""

import pandas as pd

from ids_kdd99.streaming import (
    build_confusion_table,
    summarize_stream,
)


def test_summarizes_alerts_and_detection_errors() -> None:
    """Podsumowanie powinno rozróżniać pominięcia i fałszywe alarmy."""
    events = pd.DataFrame(
        {
            "actual_class": ["Normal", "R2L", "DoS", "Normal", "Normal"],
            "predicted_class": ["Normal", "Normal", "Probe", "DoS", "Probe"],
            "correct": [True, False, False, False, False],
        }
    )

    summary = summarize_stream(events)

    assert summary.processed == 5
    assert summary.alarms == 3
    assert summary.accuracy == 0.2
    assert summary.attacks == 2
    assert summary.detected_attacks == 1
    assert summary.missed_attacks == 1
    assert summary.false_alarms == 2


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
