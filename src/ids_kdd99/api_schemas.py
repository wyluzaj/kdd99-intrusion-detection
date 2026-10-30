"""Schematy HTTP dla API klasyfikującego rekordy KDD99."""

from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from ids_kdd99.test_modes import TestMode

NonNegativeInt = Annotated[int, Field(ge=0)]
BinaryInt = Annotated[int, Field(ge=0, le=1)]
Rate = Annotated[float, Field(ge=0.0, le=1.0)]
Category = Annotated[str, Field(min_length=1)]


class KddRecord(BaseModel):
    """Pełny nieetykietowany rekord 41 cech KDD Cup 1999."""

    model_config = ConfigDict(extra="forbid", strict=True)

    duration: NonNegativeInt
    protocol_type: Category
    service: Category
    flag: Category
    src_bytes: NonNegativeInt
    dst_bytes: NonNegativeInt
    land: BinaryInt
    wrong_fragment: NonNegativeInt
    urgent: NonNegativeInt
    hot: NonNegativeInt
    num_failed_logins: NonNegativeInt
    logged_in: BinaryInt
    num_compromised: NonNegativeInt
    root_shell: BinaryInt
    su_attempted: Annotated[int, Field(ge=0, le=2)]
    num_root: NonNegativeInt
    num_file_creations: NonNegativeInt
    num_shells: NonNegativeInt
    num_access_files: NonNegativeInt
    num_outbound_cmds: NonNegativeInt
    is_host_login: BinaryInt
    is_guest_login: BinaryInt
    count: NonNegativeInt
    srv_count: NonNegativeInt
    serror_rate: Rate
    srv_serror_rate: Rate
    rerror_rate: Rate
    srv_rerror_rate: Rate
    same_srv_rate: Rate
    diff_srv_rate: Rate
    srv_diff_host_rate: Rate
    dst_host_count: NonNegativeInt
    dst_host_srv_count: NonNegativeInt
    dst_host_same_srv_rate: Rate
    dst_host_diff_srv_rate: Rate
    dst_host_same_src_port_rate: Rate
    dst_host_srv_diff_host_rate: Rate
    dst_host_serror_rate: Rate
    dst_host_srv_serror_rate: Rate
    dst_host_rerror_rate: Rate
    dst_host_srv_rerror_rate: Rate


class BatchPredictionRequest(BaseModel):
    """Partia rekordów z limitem chroniącym proces API."""

    model_config = ConfigDict(extra="forbid", strict=True)

    records: Annotated[list[KddRecord], Field(min_length=1, max_length=1000)]


class PredictionResponse(BaseModel):
    """Odpowiedź klasyfikatora dla jednego rekordu."""

    predicted_class: str
    confidence: float
    probabilities: dict[str, float]
    model_version: str


class BatchPredictionResponse(BaseModel):
    """Odpowiedź klasyfikatora dla partii rekordów."""

    count: int
    predictions: list[PredictionResponse]
    model_version: str


class HealthResponse(BaseModel):
    """Stan gotowości procesu API."""

    status: str
    model_version: str


class ModelInfoResponse(BaseModel):
    """Publiczne metadane aktywnego artefaktu modelu."""

    model_type: str
    model_version: str
    artifact_sha256: str
    sklearn_version: str
    input_feature_count: int
    model_feature_count: int
    expected_features: list[str]
    classes: list[str]


class TestModeResponse(BaseModel):
    """Jeden dostępny sposób wyboru danych testowych."""

    mode: str
    name: str
    description: str
    record_count: int
    available: bool


class TestModesResponse(BaseModel):
    """Katalog trybów obsługiwanych przez backend."""

    modes: list[TestModeResponse]


class TestSelectionResponse(BaseModel):
    """Metadane umożliwiające odtworzenie wyboru danych."""

    mode: str
    source_start: int | None
    source_end: int | None


class TestSessionCreateRequest(BaseModel):
    """Wybór danych dla nowej sesji wykonywanej w tle."""

    model_config = ConfigDict(extra="forbid")

    mode: TestMode


class TestSessionResponse(BaseModel):
    """Stan przygotowania i wykonania jednej sesji analizy."""

    session_id: str
    mode: str
    source_start: int | None
    source_end: int | None
    status: str
    stage: str
    progress_percent: Annotated[float, Field(ge=0.0, le=100.0)]
    processed_records: NonNegativeInt
    total_records: NonNegativeInt
    created_at: datetime
    started_at: datetime | None
    completed_at: datetime | None
    error: str | None
    result_available: bool


class TestSessionsResponse(BaseModel):
    """Ograniczona historia sesji przechowywanych przez bieżący proces."""

    sessions: list[TestSessionResponse]


class DemoBatch(BaseModel):
    """Ostatni rekord kolejnego kroku odtwarzania."""

    record_end: int


class DemoPrediction(BaseModel):
    """Indywidualna decyzja klasyfikatora dla jednego rekordu."""

    record_number: int
    predicted_class: str
    confidence: float | None


class IncidentEvidenceResponse(BaseModel):
    """Czytelny kontekst rekordów tworzących incydent."""

    suspicious_records: int
    protocol: str
    service: str
    flag: str
    median_duration: str
    median_source_bytes: str
    median_destination_bytes: str
    mean_connection_count: str
    mean_syn_error_rate: str


class IncidentRecordResponse(BaseModel):
    """Cechy pojedynczego rekordu należącego do incydentu."""

    record_number: int
    confidence: float | None
    protocol: str
    service: str
    flag: str
    duration: float
    source_bytes: float
    destination_bytes: float
    connection_count: float
    syn_error_rate: float


class DemoIncident(BaseModel):
    """Incydent przeznaczony do przedstawienia operatorowi."""

    id: str
    attack_class: str
    priority: str
    start_record: int
    end_record: int
    close_record: int
    event_count: int
    confidence: str
    recommendation: str
    evidence: IncidentEvidenceResponse
    records: list[IncidentRecordResponse]


class ConfusionResponse(BaseModel):
    """Macierz pomyłek scenariusza wraz z kolejnością klas."""

    row_labels: list[str]
    column_labels: list[str]
    values: list[list[int]]


class DemoEvaluationResponse(BaseModel):
    """Końcowe metryki obliczone dla całego scenariusza."""

    processed: int
    accuracy: float
    missed_attacks: int
    false_alarms: int
    class_counts: dict[str, int]
    confusion: ConfusionResponse


class DemoResponse(BaseModel):
    """Kompletny scenariusz animowany lokalnie przez frontend."""

    test: TestSelectionResponse
    total_records: int
    interval_ms: int
    batches: list[DemoBatch]
    predictions: list[DemoPrediction]
    incidents: list[DemoIncident]
    evaluation: DemoEvaluationResponse
