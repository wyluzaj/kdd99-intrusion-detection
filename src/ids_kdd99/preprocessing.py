"""Preprocessing cech przygotowany do użycia wewnątrz pipeline’ów modeli."""

from collections.abc import Sequence

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from ids_kdd99.data.schema import (
    ATTACK_CLASS_COLUMN,
    CATEGORICAL_FEATURES,
    FEATURE_COLUMNS,
    TARGET_COLUMN,
)


class PreprocessingError(ValueError):
    """Błąd oznaczający niepoprawny schemat danych dla preprocessingu."""


def prepare_inference_features(
    dataset: pd.DataFrame,
    expected_features: Sequence[str],
) -> pd.DataFrame:
    """Sprawdź rekordy bez etykiet i ułóż cechy w kolejności modelu.

    Funkcja przyjmuje zarówno pełny rekord KDD z 41 cechami, jak i rekord po
    usunięciu cech stałych. Minimalny wymagany zestaw wynika z artefaktu
    modelu. Etykiety oraz kolumny spoza schematu KDD są odrzucane, aby warstwa
    predykcji nie mogła przypadkowo korzystać z prawidłowej odpowiedzi.

    Args:
        dataset: Jeden rekord lub partia rekordów przeznaczonych do predykcji.
        expected_features: Cechy zapisane w dopasowanym pipeline modelu.

    Returns:
        Kopię zwalidowanych cech w kolejności oczekiwanej przez model.

    Raises:
        PreprocessingError: Gdy dane nie pasują do schematu wejściowego.
    """
    expected = tuple(expected_features)
    _validate_feature_columns(expected)
    if dataset.empty:
        raise PreprocessingError("Partia do predykcji nie może być pusta.")
    if dataset.columns.has_duplicates:
        raise PreprocessingError("Dane wejściowe zawierają powtórzone kolumny.")

    unknown_columns = sorted(set(dataset.columns) - set(FEATURE_COLUMNS))
    if unknown_columns:
        columns = ", ".join(unknown_columns)
        raise PreprocessingError(
            f"Dane wejściowe zawierają nieznane kolumny: {columns}."
        )

    missing_columns = sorted(set(expected) - set(dataset.columns))
    if missing_columns:
        columns = ", ".join(missing_columns)
        raise PreprocessingError(f"Brak cech wymaganych przez model: {columns}.")

    features = dataset.loc[:, expected].copy()
    if features.isna().any().any():
        raise PreprocessingError("Dane wejściowe zawierają pustą wartość.")

    for column in CATEGORICAL_FEATURES:
        if column not in features:
            continue
        invalid = ~features[column].map(
            lambda value: isinstance(value, str) and bool(value)
        )
        if invalid.any():
            raise PreprocessingError(
                f"Cecha kategoryczna {column} musi być niepustym tekstem."
            )

    numeric_columns = [
        column for column in expected if column not in CATEGORICAL_FEATURES
    ]
    try:
        features[numeric_columns] = features[numeric_columns].apply(
            pd.to_numeric,
            errors="raise",
        )
    except (TypeError, ValueError) as error:
        raise PreprocessingError(
            "Cechy liczbowe zawierają niepoprawną wartość."
        ) from error
    if not np.isfinite(features[numeric_columns].to_numpy(dtype=float)).all():
        raise PreprocessingError("Cechy liczbowe muszą mieć skończone wartości.")

    return features


def split_features_and_target(
    dataset: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.Series]:
    """Oddziel cechy modelu od pięcioklasowej zmiennej docelowej.

    Szczegółowa etykieta ``attack_type`` nie trafia do cech, ponieważ jej
    użycie ujawniłoby modelowi prawidłową odpowiedź.

    Args:
        dataset: Oczyszczone dane KDD wraz z etykietami.

    Returns:
        Kopię ramki cech oraz kopię serii klas docelowych.
    """
    required_labels = {TARGET_COLUMN, ATTACK_CLASS_COLUMN}
    missing_labels = sorted(required_labels - set(dataset.columns))
    if missing_labels:
        columns = ", ".join(missing_labels)
        raise PreprocessingError(f"Brak wymaganych etykiet: {columns}.")

    feature_columns = [
        column for column in FEATURE_COLUMNS if column in dataset.columns
    ]
    if not feature_columns:
        raise PreprocessingError("Zbiór nie zawiera żadnej znanej cechy KDD.")

    allowed_columns = {*FEATURE_COLUMNS, *required_labels}
    unknown_columns = sorted(set(dataset.columns) - allowed_columns)
    if unknown_columns:
        columns = ", ".join(unknown_columns)
        raise PreprocessingError(f"Zbiór zawiera nieznane kolumny: {columns}.")

    if dataset[ATTACK_CLASS_COLUMN].isna().any():
        raise PreprocessingError("Zmienna docelowa zawiera pustą wartość.")

    features = dataset.loc[:, feature_columns].copy()
    target = dataset.loc[:, ATTACK_CLASS_COLUMN].copy()
    return features, target


def build_preprocessor(
    feature_columns: Sequence[str],
    *,
    scale_numeric: bool,
    sparse_output: bool = True,
) -> ColumnTransformer:
    """Zbuduj transformacje kategorii i cech liczbowych.

    Zwrócony obiekt nie jest dopasowany do danych. Należy umieścić go
    w ``Pipeline`` razem z klasyfikatorem, aby kodowanie i skalowanie były
    dopasowywane wyłącznie na części treningowej każdego foldu.

    Args:
        feature_columns: Nazwy cech dostępnych po czyszczeniu.
        scale_numeric: Czy standaryzować cechy liczbowe.
        sparse_output: Czy kodowanie kategorii ma zwracać macierz rzadką.

    Returns:
        Niedopasowany transformator kolumn scikit-learn.
    """
    columns = tuple(feature_columns)
    _validate_feature_columns(columns)
    categorical_columns = tuple(
        column for column in columns if column in CATEGORICAL_FEATURES
    )
    numeric_columns = tuple(
        column for column in columns if column not in CATEGORICAL_FEATURES
    )

    numeric_steps: list[tuple[str, object]] = [
        ("missing_values", SimpleImputer(strategy="median"))
    ]
    if scale_numeric:
        numeric_steps.append(("scaling", StandardScaler()))

    categorical_pipeline = Pipeline(
        steps=[
            ("missing_values", SimpleImputer(strategy="most_frequent")),
            (
                "one_hot_encoding",
                OneHotEncoder(
                    handle_unknown="ignore",
                    sparse_output=sparse_output,
                ),
            ),
        ]
    )
    numeric_pipeline = Pipeline(steps=numeric_steps)

    return ColumnTransformer(
        transformers=[
            ("categorical", categorical_pipeline, list(categorical_columns)),
            ("numeric", numeric_pipeline, list(numeric_columns)),
        ],
        remainder="drop",
        sparse_threshold=1.0 if sparse_output else 0.0,
        verbose_feature_names_out=False,
    )


def _validate_feature_columns(feature_columns: tuple[str, ...]) -> None:
    """Sprawdź nazwy cech przekazane do transformatora."""
    if not feature_columns:
        raise PreprocessingError("Lista cech nie może być pusta.")
    if len(feature_columns) != len(set(feature_columns)):
        raise PreprocessingError("Lista cech zawiera powtórzone nazwy.")

    unknown_columns = sorted(set(feature_columns) - set(FEATURE_COLUMNS))
    if unknown_columns:
        columns = ", ".join(unknown_columns)
        raise PreprocessingError(f"Nieznane cechy: {columns}.")
