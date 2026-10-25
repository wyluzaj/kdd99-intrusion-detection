"""Testy przygotowania cech i zmiennej docelowej."""

import pandas as pd
import pytest
from scipy import sparse

from ids_kdd99.data import ATTACK_CLASS_COLUMN, FEATURE_COLUMNS, TARGET_COLUMN
from ids_kdd99.preprocessing import (
    PreprocessingError,
    build_preprocessor,
    prepare_inference_features,
    split_features_and_target,
)


def _make_dataset() -> pd.DataFrame:
    """Utwórz mały oczyszczony zbiór do testów preprocessingu."""
    return pd.DataFrame(
        {
            "duration": [0, 10],
            "protocol_type": ["tcp", "udp"],
            "service": ["http", "domain_u"],
            "flag": ["SF", "SF"],
            TARGET_COLUMN: ["normal", "neptune"],
            ATTACK_CLASS_COLUMN: ["Normal", "DoS"],
        }
    )


def test_splits_features_without_leaking_labels() -> None:
    """Żadna z etykiet nie może znaleźć się w danych wejściowych modelu."""
    features, target = split_features_and_target(_make_dataset())

    assert list(features.columns) == [
        "duration",
        "protocol_type",
        "service",
        "flag",
    ]
    assert target.tolist() == ["Normal", "DoS"]
    assert TARGET_COLUMN not in features.columns
    assert ATTACK_CLASS_COLUMN not in features.columns


def test_handles_categories_not_seen_during_fitting() -> None:
    """Nieznana kategoria w teście nie powinna przerywać predykcji."""
    features, _ = split_features_and_target(_make_dataset())
    preprocessor = build_preprocessor(
        features.columns,
        scale_numeric=False,
        sparse_output=True,
    )
    transformed_training = preprocessor.fit_transform(features)
    unseen = pd.DataFrame(
        {
            "duration": [5],
            "protocol_type": ["icmp"],
            "service": ["private"],
            "flag": ["REJ"],
        }
    )

    transformed_unseen = preprocessor.transform(unseen)

    assert sparse.issparse(transformed_training)
    assert transformed_unseen.shape[1] == transformed_training.shape[1]


def test_can_create_dense_scaled_output() -> None:
    """Wariant gęsty powinien skalować cechy liczbowe."""
    features, _ = split_features_and_target(_make_dataset())
    preprocessor = build_preprocessor(
        features.columns,
        scale_numeric=True,
        sparse_output=False,
    )

    transformed = preprocessor.fit_transform(features)
    output_columns = preprocessor.get_feature_names_out().tolist()
    duration_index = output_columns.index("duration")

    assert not sparse.issparse(transformed)
    assert transformed[:, duration_index].tolist() == pytest.approx([-1.0, 1.0])


def test_rejects_unknown_feature_name() -> None:
    """Transformer powinien odrzucać cechy spoza schematu KDD."""
    with pytest.raises(PreprocessingError, match="unknown"):
        build_preprocessor(["duration", "unknown"], scale_numeric=False)


def test_rejects_unknown_dataset_column() -> None:
    """Podział danych powinien ujawniać przypadkowe dodatkowe kolumny."""
    dataset = _make_dataset().assign(unexpected=1)

    with pytest.raises(PreprocessingError, match="unexpected"):
        split_features_and_target(dataset)


def test_prepares_unlabelled_features_in_model_order() -> None:
    """Predykcja powinna działać bez etykiet i zachowywać kolejność modelu."""
    record = {
        column: "tcp" if column == "protocol_type" else 0 for column in FEATURE_COLUMNS
    }
    record["service"] = "http"
    record["flag"] = "SF"
    expected = ("service", "duration", "protocol_type", "flag")

    features = prepare_inference_features(pd.DataFrame([record]), expected)

    assert tuple(features.columns) == expected
    assert features.iloc[0].to_dict() == {
        "service": "http",
        "duration": 0,
        "protocol_type": "tcp",
        "flag": "SF",
    }


def test_rejects_label_in_inference_input() -> None:
    """Warstwa predykcji nie może przyjmować prawidłowej klasy rekordu."""
    dataset = _make_dataset().drop(columns=[ATTACK_CLASS_COLUMN])

    with pytest.raises(PreprocessingError, match="attack_type"):
        prepare_inference_features(
            dataset,
            ("duration", "protocol_type", "service", "flag"),
        )


def test_rejects_non_finite_inference_value() -> None:
    """Nieskończona wartość liczbowa nie może trafić do modelu."""
    dataset = _make_dataset().drop(columns=[TARGET_COLUMN, ATTACK_CLASS_COLUMN])
    dataset["duration"] = dataset["duration"].astype(float)
    dataset.loc[0, "duration"] = float("inf")

    with pytest.raises(PreprocessingError, match="skończone"):
        prepare_inference_features(dataset, tuple(dataset.columns))
