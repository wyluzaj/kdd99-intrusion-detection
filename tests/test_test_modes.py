"""Testy wyboru danych dla dostępnych trybów analizy."""

import pandas as pd
import pytest

from ids_kdd99.test_modes import (
    LONG_WINDOW_RECORD_COUNT,
    SHORT_WINDOW_RECORD_COUNT,
    describe_test_modes,
    select_test_dataset,
)
from ids_kdd99.test_modes import TestMode as Mode


def _full_dataset(size: int = 12_000) -> pd.DataFrame:
    """Utwórz dane z klasami wymaganymi przez prezentację kontrolowaną."""
    classes = ["Normal", "DoS", "Probe", "R2L", "U2R"]
    return pd.DataFrame(
        {
            "source_position": range(1, size + 1),
            "attack_class": [classes[index % len(classes)] for index in range(size)],
        }
    )


@pytest.mark.parametrize(
    ("mode", "record_count"),
    [
        (Mode.SHORT_WINDOW, SHORT_WINDOW_RECORD_COUNT),
        (Mode.LONG_WINDOW, LONG_WINDOW_RECORD_COUNT),
    ],
)
def test_selects_first_records_in_natural_order(mode: Mode, record_count: int) -> None:
    """Tryby skrócone powinny zawsze wybierać początek zbioru testowego."""
    dataset = _full_dataset()

    selection = select_test_dataset(dataset, mode)

    assert list(selection.dataset["source_position"]) == list(
        range(1, record_count + 1)
    )
    assert selection.source_start == 1
    assert selection.source_end == record_count


def test_full_mode_preserves_every_record_in_natural_order() -> None:
    """Pełna ocena nie powinna przestawiać rekordów."""
    dataset = _full_dataset()

    selection = select_test_dataset(dataset, Mode.FULL_TEST)

    assert len(selection.dataset) == len(dataset)
    assert list(selection.dataset["source_position"]) == list(
        dataset["source_position"]
    )
    assert selection.source_start == 1
    assert selection.source_end == len(dataset)


def test_rejects_long_window_when_dataset_is_too_small() -> None:
    """Tryb 10000 rekordów powinien zgłosić czytelny brak danych."""
    with pytest.raises(ValueError, match="10000"):
        select_test_dataset(_full_dataset(100), Mode.LONG_WINDOW)


def test_rejects_short_window_when_dataset_is_too_small() -> None:
    """Krótki tryb nie powinien sztucznie powielać brakujących rekordów."""
    with pytest.raises(ValueError, match="5000"):
        select_test_dataset(_full_dataset(100), Mode.SHORT_WINDOW)


def test_describes_availability_and_record_counts() -> None:
    """Katalog powinien informować klienta o dostępności każdego trybu."""
    descriptions = describe_test_modes(9_000)

    assert [item.mode for item in descriptions] == list(Mode)
    assert descriptions[0].record_count == SHORT_WINDOW_RECORD_COUNT
    assert descriptions[0].available
    assert descriptions[1].record_count == LONG_WINDOW_RECORD_COUNT
    assert not descriptions[1].available
    assert descriptions[2].record_count == 9_000
    assert [item.description for item in describe_test_modes(69_959)] == [
        "Pierwsze 5000 rekordów ze zbioru testowego.",
        "Pierwsze 10 000 rekordów ze zbioru testowego.",
        "Wszystkie 69 959 rekordów ze zbioru testowego.",
    ]
