"""Testy konfiguracji pipeline’ów modeli."""

import warnings

import pandas as pd
from sklearn.exceptions import ConvergenceWarning
from sklearn.linear_model import LogisticRegression
from sklearn.naive_bayes import GaussianNB
from sklearn.neural_network import MLPClassifier
from sklearn.preprocessing import StandardScaler

from ids_kdd99.models import build_model_pipelines

FEATURE_COLUMNS = ("duration", "protocol_type", "service", "flag")


def test_builds_all_six_model_pipelines() -> None:
    """Fabryka powinna zwrócić dokładnie sześć uzgodnionych algorytmów."""
    pipelines = build_model_pipelines(FEATURE_COLUMNS)

    assert set(pipelines) == {
        "decision_tree",
        "random_forest",
        "knn",
        "logistic_regression",
        "gaussian_naive_bayes",
        "mlp",
    }


def test_uses_scaling_only_for_scale_sensitive_models() -> None:
    """Skalowanie powinno trafić do k-NN, regresji logistycznej i MLP."""
    pipelines = build_model_pipelines(FEATURE_COLUMNS)
    scaled_models = {"knn", "logistic_regression", "mlp"}

    for name, pipeline in pipelines.items():
        preprocessor = pipeline.named_steps["preprocessing"]
        numeric_pipeline = next(
            transformer
            for transformer_name, transformer, _ in preprocessor.transformers
            if transformer_name == "numeric"
        )
        has_scaler = any(
            isinstance(transformer, StandardScaler)
            for _, transformer in numeric_pipeline.steps
        )
        assert has_scaler is (name in scaled_models)


def test_gaussian_naive_bayes_uses_dense_preprocessing() -> None:
    """GaussianNB powinien otrzymać gęstą macierz zgodną z jego interfejsem."""
    pipeline = build_model_pipelines(FEATURE_COLUMNS)["gaussian_naive_bayes"]
    preprocessor = pipeline.named_steps["preprocessing"]

    assert isinstance(pipeline.named_steps["classifier"], GaussianNB)
    assert preprocessor.sparse_threshold == 0.0


def test_pipelines_can_fit_and_predict_small_multiclass_sample() -> None:
    """Każdy pipeline powinien przejść pełną ścieżkę fit i predict."""
    features = pd.DataFrame(
        {
            "duration": list(range(15)),
            "protocol_type": ["tcp", "udp", "icmp"] * 5,
            "service": ["http", "domain_u", "private"] * 5,
            "flag": ["SF", "S0", "REJ"] * 5,
        }
    )
    target = pd.Series(["Normal", "DoS", "Probe", "R2L", "U2R"] * 3)

    with warnings.catch_warnings():
        warnings.simplefilter("ignore", ConvergenceWarning)
        for pipeline in build_model_pipelines(features.columns).values():
            predictions = pipeline.fit(features, target).predict(features)
            assert len(predictions) == len(target)


def test_mlp_is_reproducible() -> None:
    """Model MLP powinien mieć ustawione ziarno losowości."""
    pipeline = build_model_pipelines(FEATURE_COLUMNS)["mlp"]

    assert isinstance(pipeline.named_steps["classifier"], MLPClassifier)
    assert pipeline.named_steps["classifier"].random_state == 42


def test_logistic_regression_has_extended_iteration_limit() -> None:
    """Regresja powinna mieć zapas iteracji potrzebny do osiągnięcia zbieżności."""
    pipeline = build_model_pipelines(FEATURE_COLUMNS)["logistic_regression"]
    classifier = pipeline.named_steps["classifier"]

    assert isinstance(classifier, LogisticRegression)
    assert classifier.max_iter == 1000
