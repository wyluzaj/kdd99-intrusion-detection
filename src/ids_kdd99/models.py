"""Fabryka pipeline’ów sześciu algorytmów porównywanych w badaniu."""

from collections.abc import Sequence

from sklearn.base import ClassifierMixin
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.naive_bayes import GaussianNB
from sklearn.neighbors import KNeighborsClassifier
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import Pipeline
from sklearn.tree import DecisionTreeClassifier

from ids_kdd99.preprocessing import build_preprocessor

RANDOM_STATE = 42


def build_model_pipelines(
    feature_columns: Sequence[str],
) -> dict[str, Pipeline]:
    """Zbuduj pipeline’y wszystkich algorytmów używanych w porównaniu.

    Parametry klasyfikatorów pozostają domyślne. Ustawiany jest jedynie
    ``random_state`` w algorytmach losowych, aby eksperyment był powtarzalny.

    Args:
        feature_columns: Nazwy cech dostępnych po etapie czyszczenia.

    Returns:
        Słownik nazw technicznych i niedopasowanych pipeline’ów.
    """
    specifications: tuple[tuple[str, ClassifierMixin, bool, bool], ...] = (
        (
            "decision_tree",
            DecisionTreeClassifier(random_state=RANDOM_STATE),
            False,
            True,
        ),
        (
            "random_forest",
            RandomForestClassifier(random_state=RANDOM_STATE),
            False,
            True,
        ),
        ("knn", KNeighborsClassifier(n_jobs=-1), True, True),
        (
            "logistic_regression",
            LogisticRegression(max_iter=1000, random_state=RANDOM_STATE),
            True,
            True,
        ),
        ("gaussian_naive_bayes", GaussianNB(), False, False),
        (
            "mlp",
            MLPClassifier(random_state=RANDOM_STATE),
            True,
            True,
        ),
    )

    return {
        name: _build_pipeline(
            feature_columns,
            classifier,
            scale_numeric=scale_numeric,
            sparse_output=sparse_output,
        )
        for name, classifier, scale_numeric, sparse_output in specifications
    }


def _build_pipeline(
    feature_columns: Sequence[str],
    classifier: ClassifierMixin,
    *,
    scale_numeric: bool,
    sparse_output: bool,
) -> Pipeline:
    """Połącz właściwy wariant preprocessingu z klasyfikatorem."""
    return Pipeline(
        steps=[
            (
                "preprocessing",
                build_preprocessor(
                    feature_columns,
                    scale_numeric=scale_numeric,
                    sparse_output=sparse_output,
                ),
            ),
            ("classifier", classifier),
        ]
    )
