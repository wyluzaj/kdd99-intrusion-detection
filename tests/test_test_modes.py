"""Testy wyboru danych dla dostępnych trybów analizy."""

import pandas as pd
import pytest

from ids_kdd99.test_modes import (
    GUIDED_RECORD_COUNT,
    RANDOM_WINDOW_RECORD_COUNT,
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


def test_builds_guided_selection_with_all_configured_phases() -> None:
    """Prezentacja powinna zachować dotychczasowy rozmiar i powtarzalność."""
    dataset = _full_dataset()

    first = select_test_dataset(dataset, Mode.GUIDED)
    second = select_test_dataset(dataset, Mode.GUIDED)

    assert len(first.dataset) == GUIDED_RECORD_COUNT
    assert set(first.dataset["attack_class"]) == {
        "Normal",
        "DoS",
        "Probe",
        "R2L",
        "U2R",
    }
    pd.testing.assert_frame_equal(first.dataset, second.dataset)
    assert first.source_start is None
    assert first.source_end is None


def test_selects_reproducible_contiguous_random_window() -> None:
    """To samo ziarno powinno odtwarzać ten sam spójny fragment testu."""
    dataset = _full_dataset()

    first = select_test_dataset(dataset, Mode.RANDOM_WINDOW, seed=17)
    second = select_test_dataset(dataset, Mode.RANDOM_WINDOW, seed=17)

    assert len(first.dataset) == RANDOM_WINDOW_RECORD_COUNT
    pd.testing.assert_frame_equal(first.dataset, second.dataset)
    assert first.source_start is not None
    assert first.source_end is not None
    assert first.source_end - first.source_start + 1 == RANDOM_WINDOW_RECORD_COUNT
    assert first.dataset["source_position"].is_monotonic_increasing


def test_different_seeds_can_select_different_windows() -> None:
    """Zmiana ziarna powinna umożliwiać uzyskanie innego przebiegu."""
    dataset = _full_dataset()

    first = select_test_dataset(dataset, Mode.RANDOM_WINDOW, seed=1)
    second = select_test_dataset(dataset, Mode.RANDOM_WINDOW, seed=2)

    assert first.source_start != second.source_start


def test_full_mode_preserves_every_record_in_natural_order() -> None:
    """Pełna ocena nie powinna losować ani przestawiać rekordów."""
    dataset = _full_dataset()

    selection = select_test_dataset(dataset, Mode.FULL_TEST)

    assert len(selection.dataset) == len(dataset)
    assert list(selection.dataset["source_position"]) == list(
        dataset["source_position"]
    )
    assert selection.source_start == 1
    assert selection.source_end == len(dataset)
    assert selection.seed is None


def test_rejects_random_window_when_dataset_is_too_small() -> None:
    """Tryb 10000 rekordów powinien zgłosić czytelny brak danych."""
    with pytest.raises(ValueError, match="10000"):
        select_test_dataset(_full_dataset(100), Mode.RANDOM_WINDOW)


def test_describes_availability_and_record_counts() -> None:
    """Katalog powinien informować klienta o dostępności każdego trybu."""
    descriptions = describe_test_modes(9_000)

    assert [item.mode for item in descriptions] == list(Mode)
    assert descriptions[0].record_count == GUIDED_RECORD_COUNT
    assert descriptions[0].available
    assert descriptions[1].record_count == RANDOM_WINDOW_RECORD_COUNT
    assert not descriptions[1].available
    assert descriptions[2].record_count == 9_000
