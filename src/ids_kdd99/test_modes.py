"""Wybór danych dla kontrolowanej prezentacji i testów modelu."""

from dataclasses import dataclass
from enum import StrEnum
from random import Random

import pandas as pd

SHORT_WINDOW_RECORD_COUNT = 5_000
RANDOM_WINDOW_RECORD_COUNT = 10_000
DEFAULT_WINDOW_SEED = 42


class TestMode(StrEnum):
    """Obsługiwane sposoby wyboru rekordów z oczyszczonego testu."""

    SHORT_WINDOW = "short_window"
    RANDOM_WINDOW = "random_window"
    FULL_TEST = "full_test"


@dataclass(frozen=True)
class TestSelection:
    """Wybrane dane wraz z informacją pozwalającą odtworzyć test."""

    mode: TestMode
    dataset: pd.DataFrame
    seed: int | None
    source_start: int | None
    source_end: int | None


@dataclass(frozen=True)
class TestModeDescription:
    """Opis trybu prezentowany klientom API."""

    mode: TestMode
    name: str
    description: str
    record_count: int
    available: bool


def select_test_dataset(
    cleaned_test: pd.DataFrame,
    mode: TestMode,
    seed: int = DEFAULT_WINDOW_SEED,
) -> TestSelection:
    """Wybierz powtarzalny zestaw rekordów zgodnie z żądanym trybem."""
    if cleaned_test.empty:
        raise ValueError("Oczyszczony zbiór testowy jest pusty.")

    if mode is TestMode.SHORT_WINDOW:
        return _select_random_window(
            cleaned_test,
            seed,
            SHORT_WINDOW_RECORD_COUNT,
            mode,
        )
    if mode is TestMode.RANDOM_WINDOW:
        return _select_random_window(
            cleaned_test,
            seed,
            RANDOM_WINDOW_RECORD_COUNT,
            mode,
        )
    if mode is TestMode.FULL_TEST:
        return TestSelection(
            mode=mode,
            dataset=cleaned_test.reset_index(drop=True).copy(),
            seed=None,
            source_start=1,
            source_end=len(cleaned_test),
        )
    raise ValueError(f"Nieobsługiwany tryb testu: {mode}.")


def describe_test_modes(total_test_records: int) -> tuple[TestModeDescription, ...]:
    """Zwróć katalog trybów wraz z ich dostępnością dla danych lokalnych."""
    if total_test_records < 0:
        raise ValueError("Liczba rekordów testowych nie może być ujemna.")
    return (
        TestModeDescription(
            mode=TestMode.SHORT_WINDOW,
            name="Krótka analiza",
            description=(
                "Losowy, spójny fragment 5000 rekordów bez zmiany ich kolejności."
            ),
            record_count=SHORT_WINDOW_RECORD_COUNT,
            available=total_test_records >= SHORT_WINDOW_RECORD_COUNT,
        ),
        TestModeDescription(
            mode=TestMode.RANDOM_WINDOW,
            name="Rozszerzona analiza",
            description=(
                "Spójny fragment 10000 rekordów zachowujący naturalną kolejność."
            ),
            record_count=RANDOM_WINDOW_RECORD_COUNT,
            available=total_test_records >= RANDOM_WINDOW_RECORD_COUNT,
        ),
        TestModeDescription(
            mode=TestMode.FULL_TEST,
            name="Pełna ocena",
            description="Cały oczyszczony zbiór corrected w naturalnej kolejności.",
            record_count=total_test_records,
            available=total_test_records > 0,
        ),
    )


def _select_random_window(
    cleaned_test: pd.DataFrame,
    seed: int,
    record_count: int,
    mode: TestMode,
) -> TestSelection:
    """Wylosuj spójne okno bez zmiany kolejności rekordów wewnątrz niego."""
    if len(cleaned_test) < record_count:
        raise ValueError(
            f"Oczyszczony test nie zawiera {record_count} rekordów wymaganych "
            "przez okno."
        )
    maximum_start = len(cleaned_test) - record_count
    start = Random(seed).randint(0, maximum_start)
    end = start + record_count
    return TestSelection(
        mode=mode,
        dataset=cleaned_test.iloc[start:end].reset_index(drop=True).copy(),
        seed=seed,
        source_start=start + 1,
        source_end=end,
    )
