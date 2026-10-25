"""Niezależna od interfejsu warstwa predykcji dla modelu IDS."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.base import BaseEstimator

from ids_kdd99.data import FEATURE_COLUMNS, AttackClass
from ids_kdd99.preprocessing import prepare_inference_features

ALLOWED_MODEL_SUFFIX = ".joblib"


class InferenceError(ValueError):
    """Błąd konfiguracji modelu albo wykonania predykcji."""


@dataclass(frozen=True)
class Prediction:
    """Wynik klasyfikacji jednego rekordu ruchu."""

    predicted_class: str
    confidence: float
    probabilities: dict[str, float]


@dataclass(frozen=True)
class ModelInfo:
    """Metadane pozwalające jednoznacznie zidentyfikować używany model."""

    model_type: str
    model_version: str
    artifact_sha256: str
    sklearn_version: str
    input_feature_count: int
    model_feature_count: int
    expected_features: tuple[str, ...]
    classes: tuple[str, ...]


class InferenceService:
    """Udostępnij predykcje zwalidowanego, jednokrotnie wczytanego modelu."""

    def __init__(
        self,
        model: BaseEstimator,
        *,
        artifact_sha256: str,
    ) -> None:
        """Zainicjalizuj usługę wcześniej zwalidowanym modelem."""
        expected_features, classes = _validate_model(model)
        self._model = model
        self._expected_features = expected_features
        self._classes = classes
        self._artifact_sha256 = artifact_sha256

    @classmethod
    def from_artifact(cls, path: str | Path) -> "InferenceService":
        """Wczytaj model z zaufanego pliku konfiguracyjnego aplikacji.

        Format joblib korzysta z mechanizmu pickle i może wykonywać kod podczas
        deserializacji. Metoda nie czyni obcego pliku bezpiecznym: wywołujący
        musi przekazać artefakt utworzony przez ten projekt, a nie plik przesłany
        przez użytkownika lub ścieżkę pochodzącą z publicznego żądania.
        """
        artifact_path = Path(path)
        if artifact_path.suffix.lower() != ALLOWED_MODEL_SUFFIX:
            raise InferenceError("Model musi być zapisany w pliku .joblib.")
        if not artifact_path.is_file():
            raise FileNotFoundError(f"Nie znaleziono modelu: {artifact_path}")

        artifact_hash = _calculate_sha256(artifact_path)
        model = joblib.load(artifact_path)
        return cls(model, artifact_sha256=artifact_hash)

    @property
    def model_info(self) -> ModelInfo:
        """Zwróć wersję, schemat i klasy aktywnego modelu."""
        model_type = f"{type(self._model).__module__}.{type(self._model).__qualname__}"
        return ModelInfo(
            model_type=model_type,
            model_version=self._artifact_sha256[:12],
            artifact_sha256=self._artifact_sha256,
            sklearn_version=sklearn.__version__,
            input_feature_count=len(FEATURE_COLUMNS),
            model_feature_count=len(self._expected_features),
            expected_features=self._expected_features,
            classes=self._classes,
        )

    def predict_one(self, record: Mapping[str, Any]) -> Prediction:
        """Sklasyfikuj pojedynczy nieetykietowany rekord KDD."""
        return self.predict_batch([record])[0]

    def predict_batch(
        self,
        records: Sequence[Mapping[str, Any]],
    ) -> list[Prediction]:
        """Sklasyfikuj partię nieetykietowanych rekordów KDD."""
        if not records:
            raise InferenceError("Partia do predykcji nie może być pusta.")
        return self.predict_frame(pd.DataFrame.from_records(records))

    def predict_frame(self, dataset: pd.DataFrame) -> list[Prediction]:
        """Sklasyfikuj rekordy przekazane w ramce danych."""
        features = prepare_inference_features(dataset, self._expected_features)
        predicted = np.asarray(self._model.predict(features), dtype=str)
        probabilities = np.asarray(self._model.predict_proba(features), dtype=float)

        expected_shape = (len(features), len(self._classes))
        if predicted.shape != (len(features),) or probabilities.shape != expected_shape:
            raise InferenceError("Model zwrócił wynik o niepoprawnym kształcie.")
        if not np.isfinite(probabilities).all():
            raise InferenceError("Model zwrócił niepoprawne prawdopodobieństwo.")

        results: list[Prediction] = []
        for raw_label, row in zip(predicted, probabilities, strict=True):
            label = str(raw_label)
            if label not in self._classes:
                raise InferenceError(f"Model zwrócił nieznaną klasę: {label}.")
            distribution = dict(zip(self._classes, row.tolist(), strict=True))
            results.append(
                Prediction(
                    predicted_class=label,
                    confidence=distribution[label],
                    probabilities=distribution,
                )
            )
        return results


def load_trusted_model(path: str | Path) -> BaseEstimator:
    """Wczytaj i zwaliduj zaufany model dla starszej aplikacji demonstracyjnej."""
    service = InferenceService.from_artifact(path)
    return service._model  # noqa: SLF001


def _validate_model(model: object) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """Sprawdź interfejs, schemat cech i klasy artefaktu modelu."""
    for method_name in ("predict", "predict_proba"):
        if not callable(getattr(model, method_name, None)):
            raise InferenceError(f"Artefakt nie udostępnia metody {method_name}.")

    raw_features = getattr(model, "feature_names_in_", None)
    raw_classes = getattr(model, "classes_", None)
    if raw_features is None or raw_classes is None:
        raise InferenceError("Artefakt nie zawiera dopasowanego schematu modelu.")

    expected_features = tuple(str(name) for name in raw_features)
    if not expected_features or len(expected_features) != len(set(expected_features)):
        raise InferenceError("Artefakt zawiera niepoprawny schemat cech.")
    unknown_features = sorted(set(expected_features) - set(FEATURE_COLUMNS))
    if unknown_features:
        columns = ", ".join(unknown_features)
        raise InferenceError(f"Artefakt oczekuje nieznanych cech: {columns}.")

    classes = tuple(str(label) for label in raw_classes)
    required_classes = {attack_class.value for attack_class in AttackClass}
    if set(classes) != required_classes or len(classes) != len(required_classes):
        raise InferenceError("Artefakt nie rozpoznaje wszystkich pięciu klas IDS.")
    return expected_features, classes


def _calculate_sha256(path: Path) -> str:
    """Oblicz skrót artefaktu bez wczytywania całego pliku do pamięci."""
    digest = sha256()
    with path.open("rb") as artifact:
        for chunk in iter(lambda: artifact.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()
