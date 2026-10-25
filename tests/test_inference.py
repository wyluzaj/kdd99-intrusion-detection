"""Testy niezależnej od interfejsu warstwy predykcji."""

from hashlib import sha256
from pathlib import Path

import joblib
import pandas as pd
import pytest

from ids_kdd99.data import FEATURE_COLUMNS
from ids_kdd99.inference import InferenceError, InferenceService
from ids_kdd99.models import build_model_pipelines
from ids_kdd99.preprocessing import PreprocessingError

MODEL_FEATURES = tuple(
    column
    for column in FEATURE_COLUMNS
    if column not in {"num_outbound_cmds", "is_host_login"}
)
REAL_MODEL_PATH = Path("artifacts/final-model/random_forest.joblib")


def _make_record(index: int = 0) -> dict[str, object]:
    """Utwórz kompletny rekord 41 cech KDD bez etykiety."""
    record: dict[str, object] = {column: index for column in FEATURE_COLUMNS}
    record["protocol_type"] = ("tcp", "udp", "icmp")[index % 3]
    record["service"] = ("http", "domain_u", "private")[index % 3]
    record["flag"] = ("SF", "S0", "REJ")[index % 3]
    record["num_outbound_cmds"] = 0
    record["is_host_login"] = 0
    return record


@pytest.fixture
def inference_service(tmp_path: Path) -> InferenceService:
    """Zapisz i wczytaj mały artefakt zgodny z modelem produkcyjnym."""
    records = [_make_record(index) for index in range(15)]
    features = pd.DataFrame(records).loc[:, MODEL_FEATURES]
    target = pd.Series(["Normal", "DoS", "Probe", "R2L", "U2R"] * 3)
    pipeline = build_model_pipelines(MODEL_FEATURES)["decision_tree"]
    pipeline.fit(features, target)
    artifact_path = tmp_path / "model.joblib"
    joblib.dump(pipeline, artifact_path)
    return InferenceService.from_artifact(artifact_path)


def test_predicts_one_record_with_probabilities(
    inference_service: InferenceService,
) -> None:
    """Wynik ma zawierać klasę, pewność i pełny rozkład klas."""
    result = inference_service.predict_one(_make_record())

    assert isinstance(result.predicted_class, str)
    assert result.predicted_class in {"Normal", "DoS", "Probe", "R2L", "U2R"}
    assert result.confidence == result.probabilities[result.predicted_class]
    assert set(result.probabilities) == {"Normal", "DoS", "Probe", "R2L", "U2R"}
    assert sum(result.probabilities.values()) == pytest.approx(1.0)


def test_predicts_batch_without_labels(inference_service: InferenceService) -> None:
    """Usługa powinna klasyfikować wiele nieetykietowanych rekordów naraz."""
    results = inference_service.predict_batch([_make_record(1), _make_record(2)])

    assert len(results) == 2
    assert all(result.confidence >= 0.0 for result in results)


def test_accepts_full_record_when_model_uses_39_features(
    inference_service: InferenceService,
) -> None:
    """Dwie usunięte cechy stałe nie powinny blokować pełnego rekordu KDD."""
    info = inference_service.model_info

    assert info.input_feature_count == 41
    assert info.model_feature_count == 39
    assert "num_outbound_cmds" not in info.expected_features
    assert "is_host_login" not in info.expected_features


def test_exposes_stable_model_version(tmp_path: Path) -> None:
    """Wersja modelu powinna wynikać z pełnego skrótu pliku artefaktu."""
    records = [_make_record(index) for index in range(15)]
    pipeline = build_model_pipelines(MODEL_FEATURES)["decision_tree"]
    pipeline.fit(
        pd.DataFrame(records).loc[:, MODEL_FEATURES],
        pd.Series(["Normal", "DoS", "Probe", "R2L", "U2R"] * 3),
    )
    path = tmp_path / "versioned.joblib"
    joblib.dump(pipeline, path)

    info = InferenceService.from_artifact(path).model_info
    expected_hash = sha256(path.read_bytes()).hexdigest()

    assert info.artifact_sha256 == expected_hash
    assert info.model_version == expected_hash[:12]
    assert info.sklearn_version


def test_rejects_missing_model_feature(inference_service: InferenceService) -> None:
    """Niekompletny rekord powinien zwrócić czytelny błąd schematu."""
    record = _make_record()
    del record["duration"]

    with pytest.raises(PreprocessingError, match="duration"):
        inference_service.predict_one(record)


def test_rejects_unknown_input_column(inference_service: InferenceService) -> None:
    """Dodatkowa kolumna nie może zostać niezauważenie zignorowana."""
    record = _make_record()
    record["actual_class"] = "Normal"

    with pytest.raises(PreprocessingError, match="actual_class"):
        inference_service.predict_one(record)


def test_rejects_invalid_numeric_value(inference_service: InferenceService) -> None:
    """Tekstu nie można przekazać w miejscu liczbowej cechy KDD."""
    record = _make_record()
    record["duration"] = "nie-liczba"

    with pytest.raises(PreprocessingError, match="liczbowe"):
        inference_service.predict_one(record)


def test_rejects_empty_batch(inference_service: InferenceService) -> None:
    """Pusta partia nie jest poprawnym żądaniem predykcji."""
    with pytest.raises(InferenceError, match="pusta"):
        inference_service.predict_batch([])


def test_rejects_object_that_is_not_a_model(tmp_path: Path) -> None:
    """Sam poprawny format pliku nie wystarcza bez interfejsu klasyfikatora."""
    artifact_path = tmp_path / "invalid.joblib"
    joblib.dump({"classes": []}, artifact_path)

    with pytest.raises(InferenceError, match="predict"):
        InferenceService.from_artifact(artifact_path)


@pytest.mark.skipif(not REAL_MODEL_PATH.is_file(), reason="Brak lokalnego artefaktu")
def test_loads_real_final_model_artifact() -> None:
    """Lokalny końcowy Random Forest powinien przejść walidację kontraktu."""
    info = InferenceService.from_artifact(REAL_MODEL_PATH).model_info

    assert info.model_feature_count == 39
    assert info.classes == ("DoS", "Normal", "Probe", "R2L", "U2R")
