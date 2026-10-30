"""Testy przygotowania wyniku analizy dla API."""

from pathlib import Path

import pandas as pd

import ids_kdd99.demo as demo
from ids_kdd99.api_schemas import DemoResponse
from ids_kdd99.data import ATTACK_CLASS_COLUMN, FEATURE_COLUMNS, TARGET_COLUMN
from ids_kdd99.inference import InferenceService
from ids_kdd99.models import build_model_pipelines
from ids_kdd99.monitoring import ThreatEpisode
from ids_kdd99.test_modes import TestMode as Mode
from ids_kdd99.test_modes import TestSelection as Selection
from ids_kdd99.test_modes import select_test_dataset

MODEL_FEATURES = tuple(
    column
    for column in FEATURE_COLUMNS
    if column not in {"num_outbound_cmds", "is_host_login"}
)


def _dataset() -> pd.DataFrame:
    """Utwórz dwa pełne batche oznaczonych rekordów demonstracyjnych."""
    rows: list[dict[str, object]] = []
    for index in range(100):
        row: dict[str, object] = {column: index for column in FEATURE_COLUMNS}
        row["protocol_type"] = "tcp"
        row["service"] = "http"
        row["flag"] = "SF"
        row["num_outbound_cmds"] = 0
        row["is_host_login"] = 0
        row[TARGET_COLUMN] = "normal" if index < 50 else "neptune"
        row[ATTACK_CLASS_COLUMN] = "Normal" if index < 50 else "DoS"
        rows.append(row)
    return pd.DataFrame(rows)


def test_prepares_session_result_with_incidents_and_evaluation() -> None:
    """Wynik powinien zawierać predykcje, incydenty z rekordami i ocenę."""
    dataset = _dataset()
    extra = dataset.iloc[:3].copy()
    extra["duration"] = [100, 101, 102]
    extra[ATTACK_CLASS_COLUMN] = ["Probe", "R2L", "U2R"]
    training = pd.concat([dataset, extra], ignore_index=True)
    pipeline = build_model_pipelines(MODEL_FEATURES)["decision_tree"]
    pipeline.fit(
        training.loc[:, MODEL_FEATURES],
        training[ATTACK_CLASS_COLUMN],
    )
    service = InferenceService(pipeline, artifact_sha256="b" * 64)
    selection = Selection(
        mode=Mode.SHORT_WINDOW,
        dataset=dataset,
        source_start=None,
        source_end=None,
    )

    payload = demo.prepare_selected_test_payload(service, selection)

    assert payload["total_records"] == 100
    assert payload["test"] == {
        "mode": "short_window",
        "source_start": None,
        "source_end": None,
    }
    assert payload["batches"] == [{"record_end": 50}, {"record_end": 100}]
    assert len(payload["predictions"]) == 100
    assert payload["predictions"][50]["record_number"] == 51
    assert payload["predictions"][50]["predicted_class"] == "DoS"
    assert payload["incidents"][0]["attack_class"] == "DoS"
    assert payload["incidents"][0]["start_record"] == 51
    incident_records = payload["incidents"][0]["records"]
    assert len(incident_records) == payload["incidents"][0]["event_count"]
    assert incident_records[0]["record_number"] == 51
    assert "predicted_class" not in incident_records[0]
    assert "actual_class" not in incident_records[0]
    assert "attack_type" not in incident_records[0]
    assert DemoResponse.model_validate(payload).model_dump() == payload
    assert payload["evaluation"]["accuracy"] == 1.0
    assert payload["evaluation"]["confusion"]["row_labels"] == ["DoS", "Normal"]
    assert payload["evaluation"]["confusion"]["column_labels"] == [
        "DoS",
        "Normal",
    ]


def test_incident_records_keep_values_of_each_detection() -> None:
    """Tabela powinna pokazywać cechy rekordów wskazanych w incydencie."""
    events = pd.DataFrame(
        {
            "sequence_number": [1, 2, 3, 4],
            "protocol_type": ["tcp", "udp", "icmp", "tcp"],
            "service": ["http", "dns", "ecr_i", "ftp"],
            "flag": ["SF", "S0", "REJ", "SF"],
            "duration": [1, 2, 3, 4],
            "src_bytes": [10, 20, 30, 40],
            "dst_bytes": [100, 200, 300, 400],
            "count": [5, 6, 7, 8],
            "serror_rate": [0.1, 0.2, 0.3, 0.4],
            "predicted_class": ["DoS", "Normal", "DoS", "DoS"],
            "confidence": [0.8, 0.1, 0.9, 0.7],
        }
    )
    episode = ThreatEpisode("DoS", 1, 3, 2, 1.7, 2)

    records = demo._incident_records(events, episode)

    assert records == [
        {
            "record_number": 1,
            "confidence": 0.8,
            "protocol": "tcp",
            "service": "http",
            "flag": "SF",
            "duration": 1.0,
            "source_bytes": 10.0,
            "destination_bytes": 100.0,
            "connection_count": 5.0,
            "syn_error_rate": 0.1,
        },
        {
            "record_number": 3,
            "confidence": 0.9,
            "protocol": "icmp",
            "service": "ecr_i",
            "flag": "REJ",
            "duration": 3.0,
            "source_bytes": 30.0,
            "destination_bytes": 300.0,
            "connection_count": 7.0,
            "syn_error_rate": 0.3,
        },
    ]


def test_prepares_full_test_payload_with_selection_metadata() -> None:
    """Pełna analiza powinna opisywać wykorzystany zakres źródłowy."""
    dataset = _dataset().iloc[:75]
    extra = dataset.iloc[:3].copy()
    extra[ATTACK_CLASS_COLUMN] = ["Probe", "R2L", "U2R"]
    training = pd.concat([dataset, extra], ignore_index=True)
    pipeline = build_model_pipelines(MODEL_FEATURES)["decision_tree"]
    pipeline.fit(training.loc[:, MODEL_FEATURES], training[ATTACK_CLASS_COLUMN])
    service = InferenceService(pipeline, artifact_sha256="c" * 64)

    payload = demo.prepare_selected_test_payload(
        service,
        select_test_dataset(dataset, Mode.FULL_TEST),
    )

    assert payload["total_records"] == len(dataset)
    assert payload["batches"] == [{"record_end": 50}, {"record_end": 75}]
    assert payload["test"] == {
        "mode": "full_test",
        "source_start": 1,
        "source_end": len(dataset),
    }


def test_reuses_cached_cleaned_test_dataset(
    monkeypatch,
    tmp_path: Path,
) -> None:
    """Drugie wczytanie powinno ominąć kosztowne czyszczenie surowych danych."""
    training_path = tmp_path / "training"
    test_path = tmp_path / "test"
    cache_path = tmp_path / "cache" / "cleaned-test.joblib"
    training_path.write_text("training", encoding="utf-8")
    test_path.write_text("test", encoding="utf-8")
    cleaned = _dataset().iloc[:10].copy()
    loading_calls = 0

    def load_dataset(_path: Path) -> pd.DataFrame:
        nonlocal loading_calls
        loading_calls += 1
        return _dataset()

    monkeypatch.setattr(demo, "load_kdd_dataset", load_dataset)
    monkeypatch.setattr(
        demo,
        "fit_cleaning_plan",
        lambda dataset: (dataset, object(), object()),
    )
    monkeypatch.setattr(
        demo,
        "apply_cleaning_plan",
        lambda *_args, **_kwargs: (cleaned, object()),
    )

    first = demo.load_cleaned_test_dataset(
        training_path,
        test_path,
        cache_path,
    )
    second = demo.load_cleaned_test_dataset(
        training_path,
        test_path,
        cache_path,
    )

    expected = demo._portable_cache_frame(cleaned)
    pd.testing.assert_frame_equal(first, expected)
    pd.testing.assert_frame_equal(second, expected)
    assert cache_path.is_file()
    assert loading_calls == 2


def test_cache_converts_optional_arrow_strings_to_portable_objects() -> None:
    """Cache nie powinien wymagać pyarrow w obrazie produkcyjnym."""
    dataset = pd.DataFrame({"service": pd.Series(["http"], dtype="string")})

    portable = demo._portable_cache_frame(dataset)

    assert portable["service"].dtype == object


def test_invalidates_cache_after_source_file_change(
    monkeypatch,
    tmp_path: Path,
) -> None:
    """Zmiana pliku źródłowego powinna wymusić ponowne czyszczenie danych."""
    training_path = tmp_path / "training"
    test_path = tmp_path / "test"
    cache_path = tmp_path / "cache.joblib"
    training_path.write_text("training", encoding="utf-8")
    test_path.write_text("test", encoding="utf-8")
    loading_calls = 0

    def load_dataset(_path: Path) -> pd.DataFrame:
        nonlocal loading_calls
        loading_calls += 1
        return _dataset()

    monkeypatch.setattr(demo, "load_kdd_dataset", load_dataset)
    monkeypatch.setattr(
        demo,
        "fit_cleaning_plan",
        lambda dataset: (dataset, object(), object()),
    )
    monkeypatch.setattr(
        demo,
        "apply_cleaning_plan",
        lambda dataset, *_args, **_kwargs: (dataset, object()),
    )

    demo.load_cleaned_test_dataset(training_path, test_path, cache_path)
    test_path.write_text("test changed", encoding="utf-8")
    demo.load_cleaned_test_dataset(training_path, test_path, cache_path)

    assert loading_calls == 4
