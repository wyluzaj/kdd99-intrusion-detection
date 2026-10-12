"""Wspólna konfiguracja walidacji krzyżowej i metryk modeli."""

from collections.abc import Callable

from sklearn.metrics import (
    balanced_accuracy_score,
    f1_score,
    make_scorer,
    precision_score,
    recall_score,
)
from sklearn.model_selection import StratifiedKFold

from ids_kdd99.data import AttackClass
from ids_kdd99.models import RANDOM_STATE

N_SPLITS = 5
CLASS_LABELS = tuple(attack_class.value for attack_class in AttackClass)


def build_cross_validator() -> StratifiedKFold:
    """Utwórz wspólny, powtarzalny podział dla wszystkich algorytmów."""
    return StratifiedKFold(
        n_splits=N_SPLITS,
        shuffle=True,
        random_state=RANDOM_STATE,
    )


def build_scoring() -> dict[str, str | Callable]:
    """Zbuduj zestaw metryk globalnych i wyników dla każdej klasy."""
    scoring: dict[str, str | Callable] = {
        "macro_f1": make_scorer(f1_score, average="macro", zero_division=0),
        "macro_precision": make_scorer(
            precision_score,
            average="macro",
            zero_division=0,
        ),
        "macro_recall": make_scorer(
            recall_score,
            average="macro",
            zero_division=0,
        ),
        "weighted_f1": make_scorer(
            f1_score,
            average="weighted",
            zero_division=0,
        ),
        "balanced_accuracy": make_scorer(balanced_accuracy_score),
    }
    for label in CLASS_LABELS:
        key = label.lower()
        scoring[f"f1_{key}"] = make_scorer(
            f1_score,
            labels=[label],
            average="macro",
            zero_division=0,
        )
        scoring[f"recall_{key}"] = make_scorer(
            recall_score,
            labels=[label],
            average="macro",
            zero_division=0,
        )
    return scoring
