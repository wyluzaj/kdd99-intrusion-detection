"""Testy przygotowania scenariusza dla interfejsów użytkownika."""

from pathlib import Path

import pandas as pd

import ids_kdd99.demo as demo
from ids_kdd99.data import ATTACK_CLASS_COLUMN, FEATURE_COLUMNS, TARGET_COLUMN
from ids_kdd99.inference import InferenceService
from ids_kdd99.models import build_model_pipelines
from ids_kdd99.test_modes import TestMode as Mode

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


def test_prepares_framework_independent_demo_payload(monkeypatch) -> None:
    """Scenariusz powinien zawierać timeline, incydenty i ocenę."""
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
    monkeypatch.setattr(
        demo,
        "load_monitoring_dataset",
        lambda *_args, **_kwargs: dataset,
    )

    payload = demo.prepare_demo_payload(service)

    assert payload["total_records"] == 100
    assert payload["test"] == {
        "mode": "short_window",
        "seed": 42,
        "source_start": None,
        "source_end": None,
    }
    assert len(payload["batches"]) == 2
    assert payload["batches"][0]["attack_class"] is None
    assert payload["batches"][1]["attack_class"] == "DoS"
    assert payload["batches"][1]["alarm_count"] == 50
    assert payload["batches"][1]["dominant_class_count"] == 50
    assert len(payload["predictions"]) == 100
    assert payload["predictions"][50]["record_number"] == 51
    assert payload["predictions"][50]["predicted_class"] == "DoS"
    assert payload["incidents"][0]["attack_class"] == "DoS"
    assert payload["incidents"][0]["start_record"] == 51
    assert payload["evaluation"]["accuracy"] == 1.0
    assert payload["evaluation"]["confusion"]["row_labels"] == ["DoS", "Normal"]
    assert payload["evaluation"]["confusion"]["column_labels"] == [
        "DoS",
        "Normal",
    ]


def test_prepares_full_test_payload_with_selection_metadata(monkeypatch) -> None:
    """Pełna analiza powinna opisywać wykorzystany zakres źródłowy."""
    dataset = _dataset()
    extra = dataset.iloc[:3].copy()
    extra[ATTACK_CLASS_COLUMN] = ["Probe", "R2L", "U2R"]
    training = pd.concat([dataset, extra], ignore_index=True)
    pipeline = build_model_pipelines(MODEL_FEATURES)["decision_tree"]
    pipeline.fit(training.loc[:, MODEL_FEATURES], training[ATTACK_CLASS_COLUMN])
    service = InferenceService(pipeline, artifact_sha256="c" * 64)
    monkeypatch.setattr(
        demo,
        "load_cleaned_test_dataset",
        lambda *_args, **_kwargs: dataset,
    )

    payload = demo.prepare_test_payload(service, Mode.FULL_TEST)

    assert payload["total_records"] == len(dataset)
    assert payload["test"] == {
        "mode": "full_test",
        "seed": None,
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
