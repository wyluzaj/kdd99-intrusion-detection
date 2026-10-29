"""Wybór danych dla kontrolowanej prezentacji i testów modelu."""

from dataclasses import dataclass
from enum import StrEnum
from random import Random

import pandas as pd

from ids_kdd99.monitoring import SCENARIO_PHASES, build_monitoring_scenario

GUIDED_RECORD_COUNT = sum(size for _, _, size in SCENARIO_PHASES)
RANDOM_WINDOW_RECORD_COUNT = 10_000
DEFAULT_WINDOW_SEED = 42


class TestMode(StrEnum):
    """Obsługiwane sposoby wyboru rekordów z oczyszczonego testu."""

    GUIDED = "guided"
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

    if mode is TestMode.GUIDED:
        return TestSelection(
            mode=mode,
            dataset=build_monitoring_scenario(cleaned_test),
            seed=DEFAULT_WINDOW_SEED,
            source_start=None,
            source_end=None,
        )
    if mode is TestMode.RANDOM_WINDOW:
        return _select_random_window(cleaned_test, seed)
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
            mode=TestMode.GUIDED,
            name="Prezentacja kontrolowana",
            description=(
                "Powtarzalny przebieg 4900 rekordów zawierający wszystkie klasy."
            ),
            record_count=GUIDED_RECORD_COUNT,
            available=total_test_records > 0,
        ),
        TestModeDescription(
            mode=TestMode.RANDOM_WINDOW,
            name="Losowe okno",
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


def _select_random_window(cleaned_test: pd.DataFrame, seed: int) -> TestSelection:
    """Wylosuj spójne okno bez zmiany kolejności rekordów wewnątrz niego."""
    if len(cleaned_test) < RANDOM_WINDOW_RECORD_COUNT:
        raise ValueError(
            "Oczyszczony test nie zawiera 10000 rekordów wymaganych przez okno."
        )
    maximum_start = len(cleaned_test) - RANDOM_WINDOW_RECORD_COUNT
    start = Random(seed).randint(0, maximum_start)
    end = start + RANDOM_WINDOW_RECORD_COUNT
    return TestSelection(
        mode=TestMode.RANDOM_WINDOW,
        dataset=cleaned_test.iloc[start:end].reset_index(drop=True).copy(),
        seed=seed,
        source_start=start + 1,
        source_end=end,
    )
