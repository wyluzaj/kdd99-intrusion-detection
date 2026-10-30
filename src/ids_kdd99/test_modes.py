"""Wybór danych dla kontrolowanej prezentacji i testów modelu."""

from dataclasses import dataclass
from enum import StrEnum

import pandas as pd

SHORT_WINDOW_RECORD_COUNT = 5_000
LONG_WINDOW_RECORD_COUNT = 10_000


class TestMode(StrEnum):
    """Obsługiwane sposoby wyboru rekordów z oczyszczonego testu."""

    SHORT_WINDOW = "short_window"
    LONG_WINDOW = "long_window"
    FULL_TEST = "full_test"


@dataclass(frozen=True)
class TestSelection:
    """Wybrane dane wraz z informacją o ich położeniu w zbiorze testowym."""

    mode: TestMode
    dataset: pd.DataFrame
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
) -> TestSelection:
    """Wybierz zestaw rekordów zgodnie z żądanym trybem."""
    if cleaned_test.empty:
        raise ValueError("Oczyszczony zbiór testowy jest pusty.")

    if mode is TestMode.SHORT_WINDOW:
        return _select_first_records(cleaned_test, SHORT_WINDOW_RECORD_COUNT, mode)
    if mode is TestMode.LONG_WINDOW:
        return _select_first_records(cleaned_test, LONG_WINDOW_RECORD_COUNT, mode)
    if mode is TestMode.FULL_TEST:
        return TestSelection(
            mode=mode,
            dataset=cleaned_test.reset_index(drop=True).copy(),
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
            description=_first_records_description(SHORT_WINDOW_RECORD_COUNT),
            record_count=SHORT_WINDOW_RECORD_COUNT,
            available=total_test_records >= SHORT_WINDOW_RECORD_COUNT,
        ),
        TestModeDescription(
            mode=TestMode.LONG_WINDOW,
            name="Rozszerzona analiza",
            description=_first_records_description(LONG_WINDOW_RECORD_COUNT),
            record_count=LONG_WINDOW_RECORD_COUNT,
            available=total_test_records >= LONG_WINDOW_RECORD_COUNT,
        ),
        TestModeDescription(
            mode=TestMode.FULL_TEST,
            name="Pełna ocena",
            description=(
                f"Wszystkie {_format_record_count(total_test_records)} rekordów "
                "ze zbioru testowego."
            ),
            record_count=total_test_records,
            available=total_test_records > 0,
        ),
    )


def _first_records_description(record_count: int) -> str:
    """Zbuduj opis trybu analizującego początek zbioru testowego."""
    return (
        f"Pierwsze {_format_record_count(record_count)} rekordów ze zbioru testowego."
    )


def _format_record_count(record_count: int) -> str:
    """Zapisz liczbę tak samo jak frontend, z polskim separatorem tysięcy."""
    if record_count < 10_000:
        return str(record_count)
    return f"{record_count:,}".replace(",", " ")


def _select_first_records(
    cleaned_test: pd.DataFrame,
    record_count: int,
    mode: TestMode,
) -> TestSelection:
    """Wybierz początek zbioru bez zmiany kolejności rekordów."""
    if len(cleaned_test) < record_count:
        raise ValueError(
            f"Oczyszczony test nie zawiera {record_count} rekordów wymaganych "
            "przez ten tryb."
        )
    return TestSelection(
        mode=mode,
        dataset=cleaned_test.iloc[:record_count].reset_index(drop=True).copy(),
        source_start=1,
        source_end=record_count,
    )
