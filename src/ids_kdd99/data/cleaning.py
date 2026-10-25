"""Czyszczenie danych bez wykorzystywania informacji ze zbioru testowego."""

from dataclasses import dataclass

import pandas as pd

from ids_kdd99.data.schema import (
    ATTACK_CLASS_COLUMN,
    FEATURE_COLUMNS,
    RAW_COLUMNS,
)


class DatasetCleaningError(ValueError):
    """Błąd oznaczający, że zbioru nie można bezpiecznie oczyścić."""


@dataclass(frozen=True)
class CleaningPlan:
    """Plan transformacji ustalony wyłącznie na zbiorze bazowym."""

    constant_feature_columns: tuple[str, ...]


@dataclass(frozen=True)
class CleaningReport:
    """Podsumowanie zmian wykonanych podczas czyszczenia zbioru."""

    input_rows: int
    output_rows: int
    duplicate_rows_removed: int
    shared_rows_removed: int
    constant_feature_columns_removed: tuple[str, ...]


def fit_cleaning_plan(
    dataset: pd.DataFrame,
) -> tuple[pd.DataFrame, CleaningPlan, CleaningReport]:
    """Oczyść zbiór bazowy i wyznacz plan dla późniejszych danych.

    Kolumny stałe są wykrywane dopiero po usunięciu dokładnych duplikatów.
    Powstały plan należy zastosować do zbioru testowego, zamiast ponownie
    wykrywać na nim kolumny stałe.

    Args:
        dataset: Dane zwrócone przez funkcję ``load_kdd_dataset``.

    Returns:
        Oczyszczone dane, plan transformacji i raport z czyszczenia.
    """
    _validate_dataset(dataset)
    deduplicated = dataset.drop_duplicates(ignore_index=True)
    constant_columns = tuple(
        column
        for column in FEATURE_COLUMNS
        if deduplicated[column].nunique(dropna=False) <= 1
    )
    plan = CleaningPlan(constant_feature_columns=constant_columns)
    return _apply_plan_to_deduplicated(
        dataset,
        deduplicated,
        plan,
        shared_rows_removed=0,
    )


def apply_cleaning_plan(
    dataset: pd.DataFrame,
    plan: CleaningPlan,
    reference_dataset: pd.DataFrame,
) -> tuple[pd.DataFrame, CleaningReport]:
    """Przygotuj dane testowe zgodnie z planem ze zbioru bazowego.

    Po usunięciu duplikatów funkcja usuwa również rekordy występujące
    w zbiorze bazowym. Zapobiega to ocenianiu modelu na obserwacjach, które
    mogły zostać użyte podczas jego treningu.

    Args:
        dataset: Dane zwrócone przez funkcję ``load_kdd_dataset``.
        plan: Plan dopasowany wcześniej do zbioru bazowego.
        reference_dataset: Surowy zbiór bazowy użyty do utworzenia planu.

    Returns:
        Oczyszczone dane i raport z czyszczenia.
    """
    _validate_dataset(dataset)
    _validate_dataset(reference_dataset)
    unknown_columns = sorted(set(plan.constant_feature_columns) - set(FEATURE_COLUMNS))
    if unknown_columns:
        columns = ", ".join(unknown_columns)
        raise DatasetCleaningError(f"Plan zawiera nieznane cechy: {columns}.")

    deduplicated = dataset.drop_duplicates(ignore_index=True)
    without_shared_records = _remove_shared_records(
        deduplicated,
        reference_dataset,
    )
    shared_rows_removed = len(deduplicated) - len(without_shared_records)
    cleaned, _, report = _apply_plan_to_deduplicated(
        dataset,
        without_shared_records,
        plan,
        shared_rows_removed=shared_rows_removed,
    )
    return cleaned, report


def count_shared_records(first: pd.DataFrame, second: pd.DataFrame) -> int:
    """Policz unikalne wektory cech występujące w obu zbiorach."""
    _validate_dataset(first)
    _validate_dataset(second)
    first_unique = first.loc[:, FEATURE_COLUMNS].drop_duplicates()
    second_unique = second.loc[:, FEATURE_COLUMNS].drop_duplicates()
    shared = first_unique.merge(
        second_unique,
        how="inner",
        on=list(FEATURE_COLUMNS),
    )
    return len(shared)


def _apply_plan_to_deduplicated(
    original: pd.DataFrame,
    deduplicated: pd.DataFrame,
    plan: CleaningPlan,
    shared_rows_removed: int,
) -> tuple[pd.DataFrame, CleaningPlan, CleaningReport]:
    """Zastosuj sprawdzony plan do danych bez duplikatów."""
    cleaned = deduplicated.drop(columns=list(plan.constant_feature_columns))
    report = CleaningReport(
        input_rows=len(original),
        output_rows=len(cleaned),
        duplicate_rows_removed=(
            len(original) - len(deduplicated) - shared_rows_removed
        ),
        shared_rows_removed=shared_rows_removed,
        constant_feature_columns_removed=plan.constant_feature_columns,
    )
    return cleaned, plan, report


def _remove_shared_records(
    dataset: pd.DataFrame,
    reference_dataset: pd.DataFrame,
) -> pd.DataFrame:
    """Usuń rekordy obecne także w zbiorze referencyjnym."""
    reference_index = pd.MultiIndex.from_frame(
        reference_dataset.loc[:, FEATURE_COLUMNS].drop_duplicates()
    )
    dataset_index = pd.MultiIndex.from_frame(dataset.loc[:, FEATURE_COLUMNS])
    unique_to_dataset = ~dataset_index.isin(reference_index)
    return dataset.loc[unique_to_dataset].reset_index(drop=True)


def _validate_dataset(dataset: pd.DataFrame) -> None:
    """Sprawdź obecność kolumn wymaganych przez etap czyszczenia."""
    required_columns = {*RAW_COLUMNS, ATTACK_CLASS_COLUMN}
    missing_columns = sorted(required_columns - set(dataset.columns))
    if missing_columns:
        columns = ", ".join(missing_columns)
        raise DatasetCleaningError(f"Brak wymaganych kolumn: {columns}.")
