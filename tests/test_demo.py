"""Testy przygotowania scenariusza dla interfejsów użytkownika."""

import pandas as pd

import ids_kdd99.demo as demo
from ids_kdd99.data import ATTACK_CLASS_COLUMN, FEATURE_COLUMNS, TARGET_COLUMN
from ids_kdd99.inference import InferenceService
from ids_kdd99.models import build_model_pipelines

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
    monkeypatch.setattr(demo, "load_monitoring_dataset", lambda *_: dataset)

    payload = demo.prepare_demo_payload(service)

    assert payload["total_records"] == 100
    assert len(payload["batches"]) == 2
    assert payload["batches"][0]["attack_class"] is None
    assert payload["batches"][1]["attack_class"] == "DoS"
    assert payload["batches"][1]["alarm_count"] == 50
    assert payload["batches"][1]["dominant_class_count"] == 50
    assert payload["incidents"][0]["attack_class"] == "DoS"
    assert payload["evaluation"]["accuracy"] == 1.0
    assert payload["evaluation"]["confusion"]["row_labels"] == ["DoS", "Normal"]
    assert payload["evaluation"]["confusion"]["column_labels"] == [
        "DoS",
        "Normal",
    ]
