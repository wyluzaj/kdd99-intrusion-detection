"""Testy czyszczenia zbiorów KDD Cup 1999."""

import pandas as pd
import pytest

from ids_kdd99.data import (
    ATTACK_CLASS_COLUMN,
    FEATURE_COLUMNS,
    TARGET_COLUMN,
    CleaningPlan,
    DatasetCleaningError,
    apply_cleaning_plan,
    count_shared_records,
    fit_cleaning_plan,
)


def _make_record(duration: int, attack_type: str, attack_class: str) -> dict:
    """Utwórz rekord zawierający wszystkie wymagane kolumny."""
    record = dict.fromkeys(FEATURE_COLUMNS, 0)
    record["duration"] = duration
    record["protocol_type"] = "tcp"
    record["service"] = "http"
    record["flag"] = "SF"
    record[TARGET_COLUMN] = attack_type
    record[ATTACK_CLASS_COLUMN] = attack_class
    return record


def test_fits_plan_on_training_data_without_mutating_input() -> None:
    """Plan powinien usuwać duplikaty i cechy stałe tylko z kopii danych."""
    normal = _make_record(0, "normal", "Normal")
    attack = _make_record(1, "neptune", "DoS")
    dataset = pd.DataFrame([normal, normal, attack])

    cleaned, plan, report = fit_cleaning_plan(dataset)

    assert len(dataset) == 3
    assert len(cleaned) == 2
    assert report.duplicate_rows_removed == 1
    assert "duration" not in plan.constant_feature_columns
    assert "protocol_type" in plan.constant_feature_columns
    assert TARGET_COLUMN in cleaned.columns
    assert ATTACK_CLASS_COLUMN in cleaned.columns


def test_applies_training_plan_to_evaluation_data() -> None:
    """Zbiór testowy powinien otrzymać plan i stracić wspólne rekordy."""
    shared = _make_record(3, "normal", "Normal")
    dataset = pd.DataFrame(
        [
            shared,
            shared,
            _make_record(4, "neptune", "DoS"),
        ]
    )
    reference = pd.DataFrame([shared])
    plan = CleaningPlan(constant_feature_columns=("service",))

    cleaned, report = apply_cleaning_plan(dataset, plan, reference)

    assert len(cleaned) == 1
    assert "service" not in cleaned.columns
    assert report.duplicate_rows_removed == 1
    assert report.shared_rows_removed == 1
    assert report.constant_feature_columns_removed == ("service",)


def test_rejects_dataset_with_missing_required_column() -> None:
    """Czyszczenie powinno odrzucać niekompletny schemat."""
    dataset = pd.DataFrame([_make_record(0, "normal", "Normal")]).drop(
        columns=["duration"]
    )

    with pytest.raises(DatasetCleaningError, match="duration"):
        fit_cleaning_plan(dataset)


def test_rejects_plan_with_unknown_feature() -> None:
    """Plan nie może usuwać kolumn spoza oficjalnego schematu cech."""
    dataset = pd.DataFrame([_make_record(0, "normal", "Normal")])
    plan = CleaningPlan(constant_feature_columns=("unknown",))

    with pytest.raises(DatasetCleaningError, match="unknown"):
        apply_cleaning_plan(dataset, plan, dataset)


def test_counts_unique_records_shared_between_datasets() -> None:
    """Kontrola powinna wykrywać wspólne cechy bez liczenia duplikatów."""
    shared = _make_record(1, "normal", "Normal")
    first = pd.DataFrame([shared, shared, _make_record(2, "neptune", "DoS")])
    second = pd.DataFrame([shared, _make_record(3, "satan", "Probe")])

    assert count_shared_records(first, second) == 1


def test_removes_shared_features_even_when_labels_differ() -> None:
    """Ta sama obserwacja nie może pozostać w teście pod inną etykietą."""
    training = pd.DataFrame([_make_record(7, "normal", "Normal")])
    evaluation = pd.DataFrame([_make_record(7, "neptune", "DoS")])
    plan = CleaningPlan(constant_feature_columns=())

    cleaned, report = apply_cleaning_plan(evaluation, plan, training)

    assert cleaned.empty
    assert report.shared_rows_removed == 1
    assert count_shared_records(training, evaluation) == 1
