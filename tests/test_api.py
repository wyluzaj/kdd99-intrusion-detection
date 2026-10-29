"""Testy kontraktu HTTP backendu IDS."""

from collections.abc import Iterator
from threading import Event
from time import sleep
from unittest.mock import Mock

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from ids_kdd99.api import create_app
from ids_kdd99.data import FEATURE_COLUMNS
from ids_kdd99.inference import InferenceService
from ids_kdd99.models import build_model_pipelines

MODEL_FEATURES = tuple(
    column
    for column in FEATURE_COLUMNS
    if column not in {"num_outbound_cmds", "is_host_login"}
)
RATE_FEATURES = {
    "serror_rate",
    "srv_serror_rate",
    "rerror_rate",
    "srv_rerror_rate",
    "same_srv_rate",
    "diff_srv_rate",
    "srv_diff_host_rate",
    "dst_host_same_srv_rate",
    "dst_host_diff_srv_rate",
    "dst_host_same_src_port_rate",
    "dst_host_srv_diff_host_rate",
    "dst_host_serror_rate",
    "dst_host_srv_serror_rate",
    "dst_host_rerror_rate",
    "dst_host_srv_rerror_rate",
}


def _make_record(index: int = 0) -> dict[str, object]:
    """Utwórz poprawne żądanie zawierające dokładnie 41 cech."""
    record: dict[str, object] = {column: 0 for column in FEATURE_COLUMNS}
    record.update({column: 0.0 for column in RATE_FEATURES})
    record["duration"] = index
    record["protocol_type"] = ("tcp", "udp", "icmp")[index % 3]
    record["service"] = ("http", "domain_u", "private")[index % 3]
    record["flag"] = ("SF", "S0", "REJ")[index % 3]
    return record


def _session_result_payload(total_records: int = 100) -> dict[str, object]:
    """Utwórz minimalny poprawny wynik gotowej sesji analizy."""
    return {
        "test": {
            "mode": "full_test",
            "seed": None,
            "source_start": 1,
            "source_end": total_records,
        },
        "total_records": total_records,
        "batch_size": 50,
        "interval_ms": 1000,
        "batches": [],
        "predictions": [],
        "incidents": [],
        "evaluation": {
            "processed": total_records,
            "accuracy": 1.0,
            "missed_attacks": 0,
            "false_alarms": 0,
            "class_counts": {"Normal": total_records},
            "confusion": {
                "row_labels": ["Normal"],
                "column_labels": ["Normal"],
                "values": [[total_records]],
            },
        },
    }


def _wait_for_session(client: TestClient, session_id: str) -> dict[str, object]:
    """Odpytuj krótko API, aż zadanie w tle osiągnie stan końcowy."""
    for _ in range(100):
        payload = client.get(f"/api/v1/test-sessions/{session_id}").json()
        if payload["status"] in {"completed", "failed"}:
            return payload
        sleep(0.01)
    raise AssertionError("Sesja API nie zakończyła się w oczekiwanym czasie.")


@pytest.fixture(scope="module")
def inference_service() -> InferenceService:
    """Dopasuj mały pięcioklasowy model dla testów endpointów."""
    records = [_make_record(index) for index in range(15)]
    pipeline = build_model_pipelines(MODEL_FEATURES)["decision_tree"]
    pipeline.fit(
        pd.DataFrame(records).loc[:, MODEL_FEATURES],
        pd.Series(["Normal", "DoS", "Probe", "R2L", "U2R"] * 3),
    )
    return InferenceService(pipeline, artifact_sha256="a" * 64)


@pytest.fixture
def client(inference_service: InferenceService) -> Iterator[TestClient]:
    """Uruchom API z modelem wstrzykniętym zamiast pliku produkcyjnego."""
    with TestClient(create_app(inference_service)) as test_client:
        yield test_client


def test_health_reports_ready_model(client: TestClient) -> None:
    """Healthcheck powinien potwierdzać gotowość i wersję modelu."""
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ready", "model_version": "aaaaaaaaaaaa"}


def test_exposes_model_contract(client: TestClient) -> None:
    """Frontend powinien móc sprawdzić klasy i liczbę cech modelu."""
    response = client.get("/api/v1/model")

    assert response.status_code == 200
    payload = response.json()
    assert payload["input_feature_count"] == 41
    assert payload["model_feature_count"] == 39
    assert payload["artifact_sha256"] == "a" * 64
    assert payload["classes"] == ["DoS", "Normal", "Probe", "R2L", "U2R"]


def test_predicts_single_record(client: TestClient) -> None:
    """Endpoint pojedynczy powinien zwracać kompletny wynik predykcji."""
    response = client.post("/api/v1/predict", json=_make_record())

    assert response.status_code == 200
    payload = response.json()
    assert payload["predicted_class"] in {"Normal", "DoS", "Probe", "R2L", "U2R"}
    assert payload["model_version"] == "aaaaaaaaaaaa"
    assert payload["confidence"] == payload["probabilities"][payload["predicted_class"]]
    assert sum(payload["probabilities"].values()) == pytest.approx(1.0)


def test_exposes_available_test_modes(client: TestClient, monkeypatch) -> None:
    """Frontend powinien otrzymać katalog wariantów wraz z liczbą rekordów."""
    monkeypatch.setattr(
        "ids_kdd99.api.load_cleaned_test_dataset",
        Mock(return_value=pd.DataFrame(index=range(12_000))),
    )

    response = client.get("/api/v1/test-modes")

    assert response.status_code == 200
    modes = response.json()["modes"]
    assert [item["mode"] for item in modes] == [
        "short_window",
        "random_window",
        "full_test",
    ]
    assert [item["record_count"] for item in modes] == [5_000, 10_000, 12_000]
    assert all(item["available"] for item in modes)


def test_runs_selected_test_as_background_session(
    client: TestClient,
    monkeypatch,
) -> None:
    """Utworzenie sesji powinno szybko zwrócić ID, status i oddzielny wynik."""
    dataset = pd.DataFrame({"value": range(100)})
    result_payload = _session_result_payload()
    monkeypatch.setattr(
        "ids_kdd99.api.load_cleaned_test_dataset",
        Mock(return_value=dataset),
    )
    monkeypatch.setattr(
        "ids_kdd99.api.prepare_selected_test_payload",
        Mock(return_value=result_payload),
    )

    created = client.post(
        "/api/v1/test-sessions",
        json={"mode": "full_test"},
    )

    assert created.status_code == 202
    created_payload = created.json()
    session_id = created_payload["session_id"]
    assert created_payload["mode"] == "full_test"
    assert created_payload["total_records"] == 100

    completed = _wait_for_session(client, session_id)
    assert completed["status"] == "completed"
    assert completed["progress_percent"] == 100.0
    assert completed["result_available"]

    result = client.get(f"/api/v1/test-sessions/{session_id}/result")
    assert result.status_code == 200
    assert result.json() == result_payload

    history = client.get("/api/v1/test-sessions")
    assert history.status_code == 200
    assert history.json()["sessions"][0]["session_id"] == session_id


def test_rejects_second_active_api_session(
    client: TestClient,
    monkeypatch,
) -> None:
    """API nie powinno uruchamiać dwóch kosztownych analiz jednocześnie."""
    started = Event()
    release = Event()

    def blocking_prepare(*_args):
        started.set()
        release.wait(timeout=2)
        return _session_result_payload()

    monkeypatch.setattr(
        "ids_kdd99.api.load_cleaned_test_dataset",
        Mock(return_value=pd.DataFrame({"value": range(100)})),
    )
    monkeypatch.setattr(
        "ids_kdd99.api.prepare_selected_test_payload",
        blocking_prepare,
    )

    first = client.post("/api/v1/test-sessions", json={"mode": "full_test"})
    assert first.status_code == 202
    assert started.wait(timeout=1)

    try:
        pending_result = client.get(
            f"/api/v1/test-sessions/{first.json()['session_id']}/result"
        )
        second = client.post(
            "/api/v1/test-sessions",
            json={"mode": "full_test"},
        )

        assert pending_result.status_code == 409
        assert second.status_code == 409
    finally:
        release.set()


def test_reports_unknown_session(client: TestClient) -> None:
    """Nieznany identyfikator powinien zwracać stabilne HTTP 404."""
    response = client.get("/api/v1/test-sessions/not-found")

    assert response.status_code == 404


def test_predicts_batch(client: TestClient) -> None:
    """Endpoint wsadowy powinien zachować liczbę oraz kolejność rekordów."""
    response = client.post(
        "/api/v1/predict/batch",
        json={"records": [_make_record(1), _make_record(2)]},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["count"] == 2
    assert len(payload["predictions"]) == 2
    assert payload["model_version"] == "aaaaaaaaaaaa"


def test_rejects_missing_feature(client: TestClient) -> None:
    """Brak jednej z 41 cech powinien zakończyć się odpowiedzią 422."""
    record = _make_record()
    del record["duration"]

    response = client.post("/api/v1/predict", json=record)

    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"][-1] == "duration"


def test_rejects_labels_and_unknown_fields(client: TestClient) -> None:
    """Klient nie może przesłać etykiety ani dodatkowej kolumny."""
    record = _make_record()
    record["attack_class"] = "Normal"

    response = client.post("/api/v1/predict", json=record)

    assert response.status_code == 422
    assert response.json()["detail"][0]["type"] == "extra_forbidden"


def test_rejects_value_outside_kdd_range(client: TestClient) -> None:
    """Udział większy od jedności powinien zostać odrzucony przed modelem."""
    record = _make_record()
    record["serror_rate"] = 1.1

    response = client.post("/api/v1/predict", json=record)

    assert response.status_code == 422


def test_rejects_empty_batch(client: TestClient) -> None:
    """Endpoint wsadowy nie powinien przyjmować pustego żądania."""
    response = client.post("/api/v1/predict/batch", json={"records": []})

    assert response.status_code == 422


def test_openapi_documents_all_input_features(client: TestClient) -> None:
    """Dokumentacja OpenAPI powinna prezentować pełne 41 pól rekordu."""
    response = client.get("/openapi.json")

    properties = response.json()["components"]["schemas"]["KddRecord"]["properties"]
    assert tuple(properties) == FEATURE_COLUMNS


def test_allows_configured_react_development_origin(client: TestClient) -> None:
    """Lokalny frontend React powinien przejść kontrolę CORS."""
    response = client.options(
        "/api/v1/predict",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "POST",
        },
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"


def test_allows_ip_address_react_development_origin(client: TestClient) -> None:
    """Frontend otwarty przez 127.0.0.1 także powinien przejść kontrolę CORS."""
    response = client.options(
        "/api/v1/demo",
        headers={
            "Origin": "http://127.0.0.1:5173",
            "Access-Control-Request-Method": "GET",
        },
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://127.0.0.1:5173"


def test_serves_and_caches_demo_scenario(client: TestClient, monkeypatch) -> None:
    """Scenariusz powinien zostać przygotowany tylko przy pierwszym żądaniu."""
    payload = {
        "test": {
            "mode": "short_window",
            "seed": 42,
            "source_start": None,
            "source_end": None,
        },
        "total_records": 50,
        "batch_size": 50,
        "interval_ms": 1000,
        "batches": [
            {
                "time_seconds": 1,
                "record_end": 50,
                "attack_share": 0.0,
                "attack_class": None,
                "alarm_count": 0,
                "dominant_class_count": 0,
                "confidence": None,
            }
        ],
        "predictions": [
            {
                "record_number": number,
                "predicted_class": "Normal",
                "confidence": 1.0,
            }
            for number in range(1, 51)
        ],
        "incidents": [],
        "evaluation": {
            "processed": 50,
            "accuracy": 1.0,
            "missed_attacks": 0,
            "false_alarms": 0,
            "class_counts": {"Normal": 50},
            "confusion": {
                "row_labels": ["Normal"],
                "column_labels": ["Normal"],
                "values": [[50]],
            },
        },
    }
    prepare = Mock(return_value=payload)
    monkeypatch.setattr("ids_kdd99.api.prepare_demo_payload", prepare)

    first = client.get("/api/v1/demo")
    second = client.get("/api/v1/demo")

    assert first.status_code == 200
    assert first.json() == payload
    assert second.json() == payload
    prepare.assert_called_once()


def test_reports_missing_demo_data_as_unavailable(
    client: TestClient,
    monkeypatch,
) -> None:
    """Brak lokalnych zbiorów powinien dawać czytelną odpowiedź HTTP 503."""
    monkeypatch.setattr(
        "ids_kdd99.api.prepare_demo_payload",
        Mock(side_effect=FileNotFoundError("brak pliku")),
    )

    response = client.get("/api/v1/demo")

    assert response.status_code == 503
    assert response.json() == {
        "detail": (
            "Dane demonstracyjne są niedostępne. "
            "Sprawdź konfigurację IDS_TRAINING_PATH i IDS_TEST_PATH."
        )
    }
