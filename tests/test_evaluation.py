"""Testy wspólnej konfiguracji oceny modeli."""

import numpy as np

from ids_kdd99.evaluation import (
    CLASS_LABELS,
    N_SPLITS,
    build_cross_validator,
    build_scoring,
)


def test_cross_validator_is_stratified_and_reproducible() -> None:
    """Wszystkie modele powinny otrzymać te same pięć podziałów."""
    validator = build_cross_validator()

    assert validator.n_splits == 5
    assert validator.shuffle is True
    assert validator.random_state == 42
    assert N_SPLITS == 5


def test_cross_validator_preserves_classes_in_each_fold() -> None:
    """Każdy fold powinien zawierać przykłady wszystkich pięciu klas."""
    features = np.arange(50).reshape(-1, 1)
    target = np.repeat(CLASS_LABELS, 10)

    for _, validation_indices in build_cross_validator().split(features, target):
        assert set(target[validation_indices]) == set(CLASS_LABELS)


def test_scoring_contains_global_and_per_class_metrics() -> None:
    """Zestaw ocen powinien obejmować metryki globalne i każdą klasę."""
    scoring = build_scoring()

    assert {
        "macro_f1",
        "macro_precision",
        "macro_recall",
        "weighted_f1",
        "balanced_accuracy",
    }.issubset(scoring)
    for label in CLASS_LABELS:
        assert f"f1_{label.lower()}" in scoring
        assert f"recall_{label.lower()}" in scoring
