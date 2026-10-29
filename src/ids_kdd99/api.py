"""Aplikacja FastAPI udostępniająca model IDS przez HTTP."""

import logging
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from threading import Lock
from time import perf_counter

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from ids_kdd99.api_schemas import (
    BatchPredictionRequest,
    BatchPredictionResponse,
    DemoResponse,
    HealthResponse,
    KddRecord,
    ModelInfoResponse,
    PredictionResponse,
    TestModeResponse,
    TestModesResponse,
)
from ids_kdd99.demo import (
    DEFAULT_DATA_CACHE_PATH,
    DEFAULT_TEST_PATH,
    DEFAULT_TRAINING_PATH,
    load_cleaned_test_dataset,
    prepare_demo_payload,
)
from ids_kdd99.inference import InferenceService, Prediction
from ids_kdd99.preprocessing import PreprocessingError
from ids_kdd99.test_modes import describe_test_modes

DEFAULT_MODEL_PATH = Path("artifacts/final-model/random_forest.joblib")
DEFAULT_CORS_ORIGINS = (
    "http://127.0.0.1:3000",
    "http://127.0.0.1:5173",
    "http://localhost:3000",
    "http://localhost:5173",
)
API_PREFIX = "/api/v1"
LOGGER = logging.getLogger(__name__)


def create_app(service: InferenceService | None = None) -> FastAPI:
    """Zbuduj API, opcjonalnie wstrzykując usługę na potrzeby testów."""

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        """Wczytaj model dokładnie raz przed przyjęciem pierwszego żądania."""
        application.state.inference_service = service or InferenceService.from_artifact(
            _configured_model_path()
        )
        application.state.demo_payload = None
        application.state.demo_lock = Lock()
        if _configured_cache_prewarm():
            started_at = perf_counter()
            try:
                load_cleaned_test_dataset(
                    _configured_training_path(),
                    _configured_test_path(),
                    _configured_data_cache_path(),
                )
                LOGGER.info(
                    "Cache danych testowych jest gotowy (%.2f s).",
                    perf_counter() - started_at,
                )
            except FileNotFoundError:
                LOGGER.warning(
                    "Nie przygotowano cache: brakuje lokalnych danych KDD99."
                )
        yield

    application = FastAPI(
        title="KDD99 Intrusion Detection API",
        description=(
            "Klasyfikacja rekordów KDD Cup 1999 do klas Normal, DoS, Probe, R2L i U2R."
        ),
        version="1.0.0",
        lifespan=lifespan,
    )
    application.add_middleware(
        CORSMiddleware,
        allow_origins=list(_configured_cors_origins()),
        allow_credentials=False,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
    )

    @application.exception_handler(PreprocessingError)
    async def handle_preprocessing_error(
        _request: Request,
        error: PreprocessingError,
    ) -> JSONResponse:
        """Zamień błąd warstwy danych na odpowiedź klienta HTTP 422."""
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            content={"detail": str(error)},
        )

    @application.get("/health", response_model=HealthResponse, tags=["system"])
    def health(request: Request) -> HealthResponse:
        """Potwierdź gotowość API i zwróć wersję aktywnego modelu."""
        model_version = _service(request).model_info.model_version
        return HealthResponse(status="ready", model_version=model_version)

    @application.get(
        f"{API_PREFIX}/model",
        response_model=ModelInfoResponse,
        tags=["model"],
    )
    def model_info(request: Request) -> ModelInfoResponse:
        """Zwróć wersję, klasy oraz schemat aktywnego modelu."""
        info = _service(request).model_info
        return ModelInfoResponse(
            model_type=info.model_type,
            model_version=info.model_version,
            artifact_sha256=info.artifact_sha256,
            sklearn_version=info.sklearn_version,
            input_feature_count=info.input_feature_count,
            model_feature_count=info.model_feature_count,
            expected_features=list(info.expected_features),
            classes=list(info.classes),
        )

    @application.get(
        f"{API_PREFIX}/test-modes",
        response_model=TestModesResponse,
        tags=["tests"],
    )
    def test_modes() -> TestModesResponse:
        """Zwróć dostępne warianty danych przed utworzeniem sesji testowej."""
        try:
            dataset = load_cleaned_test_dataset(
                _configured_training_path(),
                _configured_test_path(),
                _configured_data_cache_path(),
            )
        except FileNotFoundError as error:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Dane testowe są niedostępne.",
            ) from error
        return TestModesResponse(
            modes=[
                TestModeResponse(
                    mode=item.mode.value,
                    name=item.name,
                    description=item.description,
                    record_count=item.record_count,
                    available=item.available,
                )
                for item in describe_test_modes(len(dataset))
            ]
        )

    @application.get(
        f"{API_PREFIX}/demo",
        response_model=DemoResponse,
        tags=["demonstration"],
    )
    def demo(request: Request) -> dict[str, object]:
        """Przygotuj raz scenariusz monitoringu dla frontendu."""
        if request.app.state.demo_payload is None:
            with request.app.state.demo_lock:
                if request.app.state.demo_payload is None:
                    try:
                        request.app.state.demo_payload = prepare_demo_payload(
                            _service(request),
                            _configured_training_path(),
                            _configured_test_path(),
                            _configured_data_cache_path(),
                        )
                    except FileNotFoundError as error:
                        raise HTTPException(
                            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                            detail=(
                                "Dane demonstracyjne są niedostępne. "
                                "Sprawdź konfigurację IDS_TRAINING_PATH "
                                "i IDS_TEST_PATH."
                            ),
                        ) from error
        return request.app.state.demo_payload

    @application.post(
        f"{API_PREFIX}/predict",
        response_model=PredictionResponse,
        tags=["predictions"],
    )
    def predict(record: KddRecord, request: Request) -> PredictionResponse:
        """Sklasyfikuj jeden pełny rekord KDD99."""
        inference_service = _service(request)
        prediction = inference_service.predict_one(record.model_dump())
        return _prediction_response(
            prediction,
            inference_service.model_info.model_version,
        )

    @application.post(
        f"{API_PREFIX}/predict/batch",
        response_model=BatchPredictionResponse,
        tags=["predictions"],
    )
    def predict_batch(
        batch: BatchPredictionRequest,
        request: Request,
    ) -> BatchPredictionResponse:
        """Sklasyfikuj od 1 do 1000 pełnych rekordów KDD99."""
        inference_service = _service(request)
        model_version = inference_service.model_info.model_version
        predictions = inference_service.predict_batch(
            [record.model_dump() for record in batch.records]
        )
        responses = [
            _prediction_response(prediction, model_version)
            for prediction in predictions
        ]
        return BatchPredictionResponse(
            count=len(responses),
            predictions=responses,
            model_version=model_version,
        )

    return application


def _service(request: Request) -> InferenceService:
    """Pobierz usługę wczytaną podczas startu aplikacji."""
    return request.app.state.inference_service


def _prediction_response(
    prediction: Prediction,
    model_version: str,
) -> PredictionResponse:
    """Zamień wynik warstwy domenowej na stabilny kontrakt HTTP."""
    return PredictionResponse(
        predicted_class=prediction.predicted_class,
        confidence=prediction.confidence,
        probabilities=prediction.probabilities,
        model_version=model_version,
    )


def _configured_model_path() -> Path:
    """Pobierz zaufaną ścieżkę modelu z konfiguracji procesu."""
    return Path(os.environ.get("IDS_MODEL_PATH", DEFAULT_MODEL_PATH))


def _configured_training_path() -> Path:
    """Pobierz ścieżkę zbioru bazowego z konfiguracji procesu."""
    return Path(os.environ.get("IDS_TRAINING_PATH", DEFAULT_TRAINING_PATH))


def _configured_test_path() -> Path:
    """Pobierz ścieżkę zbioru testowego z konfiguracji procesu."""
    return Path(os.environ.get("IDS_TEST_PATH", DEFAULT_TEST_PATH))


def _configured_data_cache_path() -> Path:
    """Pobierz zaufaną ścieżkę cache oczyszczonych danych testowych."""
    return Path(os.environ.get("IDS_DATA_CACHE_PATH", DEFAULT_DATA_CACHE_PATH))


def _configured_cache_prewarm() -> bool:
    """Określ, czy przygotować cache przed zgłoszeniem gotowości API."""
    return os.environ.get("IDS_PREWARM_DATA_CACHE", "0").lower() in {
        "1",
        "true",
        "yes",
    }


def _configured_cors_origins() -> tuple[str, ...]:
    """Pobierz dozwolone źródła frontendu z konfiguracji procesu."""
    configured = os.environ.get("IDS_CORS_ORIGINS")
    if configured is None:
        return DEFAULT_CORS_ORIGINS
    return tuple(origin.strip() for origin in configured.split(",") if origin.strip())


app = create_app()
