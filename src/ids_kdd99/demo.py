"""Przygotowanie danych demonstracyjnych niezależne od interfejsu."""

import os
import pickle
from pathlib import Path
from typing import Any, Protocol

import joblib
import numpy as np
import pandas as pd

from ids_kdd99.data import (
    apply_cleaning_plan,
    fit_cleaning_plan,
    load_kdd_dataset,
)
from ids_kdd99.inference import InferenceService
from ids_kdd99.monitoring import (
    ThreatEpisode,
    build_detection_episodes,
    summarize_episode_evidence,
)
from ids_kdd99.preprocessing import split_features_and_target
from ids_kdd99.streaming import build_confusion_table, summarize_stream
from ids_kdd99.test_modes import (
    TestSelection,
)

DEFAULT_TRAINING_PATH = Path("data/raw/kddcup.data_10_percent_corrected")
DEFAULT_TEST_PATH = Path("data/raw/corrected")
DEFAULT_DATA_CACHE_PATH = Path("runtime/cache/cleaned-test.joblib")
DATA_CACHE_VERSION = 2
PREDICTION_CHUNK_SIZE = 1_000
STREAM_BATCH_SIZE = 50
STREAM_INTERVAL_SECONDS = 1
RECOMMENDATIONS = {
    "DoS": "Sprawdź dostępność usługi i zastosuj ograniczenie natężenia ruchu.",
    "Probe": "Zweryfikuj skanowane usługi i poszukaj dalszej aktywności źródła.",
    "R2L": "Sprawdź nieudane logowania i zabezpiecz potencjalnie przejęte konto.",
    "U2R": "Odizoluj zagrożony host i rozpocznij analizę eskalacji uprawnień.",
}

PRIORITIES = {
    "DoS": "Wysoki",
    "Probe": "Średni",
    "R2L": "Wysoki",
    "U2R": "Krytyczny",
}


class ProgressCallback(Protocol):
    """Kontrakt raportowania postępu długiej analizy."""

    def __call__(self, stage: str, processed: int, total: int) -> None:
        """Przekaż etap oraz liczbę sklasyfikowanych rekordów."""


def prepare_selected_test_payload(
    service: InferenceService,
    selection: TestSelection,
    progress_callback: ProgressCallback | None = None,
) -> dict[str, Any]:
    """Wykonaj predykcje i zbuduj odpowiedź dla wybranego zestawu."""
    events = _predict_demo_events(
        service,
        selection.dataset,
        progress_callback=progress_callback,
    )
    if progress_callback is not None:
        progress_callback("aggregation", len(events), len(events))

    batches = [
        {"record_end": min(start + STREAM_BATCH_SIZE, len(events))}
        for start in range(0, len(events), STREAM_BATCH_SIZE)
    ]

    incidents = [
        _incident_payload(number, episode, close_record, events)
        for number, (episode, close_record) in enumerate(
            build_detection_episodes(events),
            start=1,
        )
    ]
    summary = summarize_stream(events)
    confusion = build_confusion_table(events)
    class_counts = events["predicted_class"].value_counts()

    return {
        "test": {
            "mode": selection.mode.value,
            "source_start": selection.source_start,
            "source_end": selection.source_end,
        },
        "total_records": len(events),
        "interval_ms": STREAM_INTERVAL_SECONDS * 1000,
        "batches": batches,
        "predictions": [
            {
                "record_number": int(row.sequence_number),
                "predicted_class": str(row.predicted_class),
                "confidence": (
                    float(row.confidence) if pd.notna(row.confidence) else None
                ),
            }
            for row in events.itertuples(index=False)
        ],
        "incidents": incidents,
        "evaluation": {
            "processed": summary.processed,
            "accuracy": summary.accuracy,
            "missed_attacks": summary.missed_attacks,
            "false_alarms": summary.false_alarms,
            "class_counts": {
                str(label): int(value) for label, value in class_counts.items()
            },
            "confusion": {
                "row_labels": [str(label) for label in confusion.index],
                "column_labels": [str(label) for label in confusion.columns],
                "values": confusion.astype(int).values.tolist(),
            },
        },
    }


def load_cleaned_test_dataset(
    training_path: str | Path,
    test_path: str | Path,
    data_cache_path: str | Path | None = DEFAULT_DATA_CACHE_PATH,
) -> pd.DataFrame:
    """Wczytaj oczyszczony test z cache albo przygotuj go ponownie."""
    training_path = Path(training_path)
    test_path = Path(test_path)
    fingerprint = _data_fingerprint(training_path, test_path)
    cache_path = Path(data_cache_path) if data_cache_path is not None else None

    if cache_path is not None:
        cached = _read_cleaned_test_cache(cache_path, fingerprint)
        if cached is not None:
            return cached

    raw_training = load_kdd_dataset(training_path)
    raw_test = load_kdd_dataset(test_path)
    _, cleaning_plan, _ = fit_cleaning_plan(raw_training)
    cleaned_test, _ = apply_cleaning_plan(
        raw_test,
        cleaning_plan,
        reference_dataset=raw_training,
    )
    cleaned_test = _portable_cache_frame(cleaned_test)
    if cache_path is not None:
        _write_cleaned_test_cache(cache_path, fingerprint, cleaned_test)
    return cleaned_test


def _data_fingerprint(
    training_path: Path,
    test_path: Path,
) -> dict[str, object]:
    """Zbuduj tani podpis źródeł pozwalający unieważnić nieaktualny cache."""
    return {
        "version": DATA_CACHE_VERSION,
        "training": _file_signature(training_path),
        "test": _file_signature(test_path),
    }


def _file_signature(path: Path) -> dict[str, int]:
    """Zwróć rozmiar i czas modyfikacji lokalnego pliku danych."""
    stat = path.stat()
    return {"size": stat.st_size, "mtime_ns": stat.st_mtime_ns}


def _read_cleaned_test_cache(
    cache_path: Path,
    fingerprint: dict[str, object],
) -> pd.DataFrame | None:
    """Wczytaj wyłącznie zgodny i kompletny cache danych testowych."""
    if not cache_path.is_file():
        return None
    try:
        payload = joblib.load(cache_path)
    except (
        EOFError,
        ModuleNotFoundError,
        OSError,
        TypeError,
        ValueError,
        pickle.UnpicklingError,
    ):
        return None
    if not isinstance(payload, dict) or payload.get("fingerprint") != fingerprint:
        return None
    dataset = payload.get("dataset")
    if not isinstance(dataset, pd.DataFrame):
        return None
    return dataset


def _portable_cache_frame(dataset: pd.DataFrame) -> pd.DataFrame:
    """Usuń zależność cache od opcjonalnego backendu tekstowego pyarrow."""
    portable = dataset.copy()
    for column in portable.columns:
        if isinstance(portable[column].dtype, pd.StringDtype):
            portable[column] = portable[column].astype(object)
    return portable


def _write_cleaned_test_cache(
    cache_path: Path,
    fingerprint: dict[str, object],
    dataset: pd.DataFrame,
) -> None:
    """Zapisz cache atomowo, aby przerwanie procesu go nie uszkodziło."""
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = cache_path.with_name(f".{cache_path.name}.tmp")
    try:
        joblib.dump(
            {"fingerprint": fingerprint, "dataset": dataset},
            temporary_path,
            compress=3,
        )
        os.replace(temporary_path, cache_path)
    finally:
        temporary_path.unlink(missing_ok=True)


def _predict_demo_events(
    service: InferenceService,
    dataset: pd.DataFrame,
    progress_callback: ProgressCallback | None = None,
) -> pd.DataFrame:
    """Połącz predykcje usługi z kontekstem znanym w demonstracji."""
    features, actual_classes = split_features_and_target(dataset)
    predictions = []
    total = len(features)
    if progress_callback is not None:
        progress_callback("prediction", 0, total)
    for start in range(0, total, PREDICTION_CHUNK_SIZE):
        stop = min(start + PREDICTION_CHUNK_SIZE, total)
        predictions.extend(service.predict_frame(features.iloc[start:stop]))
        if progress_callback is not None:
            progress_callback("prediction", stop, total)
    predicted_classes = [prediction.predicted_class for prediction in predictions]
    confidence = [prediction.confidence for prediction in predictions]
    return pd.DataFrame(
        {
            "sequence_number": np.arange(1, len(dataset) + 1),
            "protocol_type": dataset["protocol_type"].to_numpy(),
            "service": dataset["service"].to_numpy(),
            "flag": dataset["flag"].to_numpy(),
            "duration": dataset["duration"].to_numpy(),
            "src_bytes": dataset["src_bytes"].to_numpy(),
            "dst_bytes": dataset["dst_bytes"].to_numpy(),
            "count": dataset["count"].to_numpy(),
            "serror_rate": dataset["serror_rate"].to_numpy(),
            "actual_class": actual_classes.to_numpy(),
            "predicted_class": predicted_classes,
            "confidence": confidence,
            "correct": np.asarray(predicted_classes) == actual_classes.to_numpy(),
        }
    )


def _incident_payload(
    number: int,
    episode: ThreatEpisode,
    close_record: int,
    events: pd.DataFrame,
) -> dict[str, object]:
    """Zamień epizod na dane bezpieczne do pokazania w interfejsie."""
    evidence = summarize_episode_evidence(events, episode)
    return {
        "id": f"EP-{number:03d}",
        "attack_class": episode.attack_class,
        "priority": PRIORITIES.get(episode.attack_class, "Średni"),
        "start_record": episode.start_record,
        "end_record": episode.end_record,
        "close_record": close_record,
        "event_count": episode.event_count,
        "confidence": _format_confidence(episode.mean_confidence),
        "recommendation": RECOMMENDATIONS.get(
            episode.attack_class,
            "Zweryfikuj ruch i kontekst alarmu.",
        ),
        "evidence": {
            "suspicious_records": evidence.suspicious_records,
            "protocol": evidence.protocol,
            "service": evidence.service,
            "flag": evidence.flag,
            "median_duration": _format_number(evidence.median_duration, " s"),
            "median_source_bytes": _format_number(evidence.median_source_bytes, " B"),
            "median_destination_bytes": _format_number(
                evidence.median_destination_bytes,
                " B",
            ),
            "mean_connection_count": _format_number(evidence.mean_connection_count),
            "mean_syn_error_rate": _format_percentage(evidence.mean_syn_error_rate),
        },
        "records": _incident_records(events, episode),
    }


def _incident_records(
    events: pd.DataFrame,
    episode: ThreatEpisode,
) -> list[dict[str, object]]:
    """Zwróć cechy rekordów incydentu bez etykiet zbioru testowego."""
    selected = events.loc[
        events["sequence_number"].between(episode.start_record, episode.end_record)
        & (events["predicted_class"] == episode.attack_class)
    ]
    return [
        {
            "record_number": int(record["sequence_number"]),
            "confidence": (
                float(record["confidence"]) if pd.notna(record["confidence"]) else None
            ),
            "protocol": str(record["protocol_type"]),
            "service": str(record["service"]),
            "flag": str(record["flag"]),
            "duration": float(record["duration"]),
            "source_bytes": float(record["src_bytes"]),
            "destination_bytes": float(record["dst_bytes"]),
            "connection_count": float(record["count"]),
            "syn_error_rate": float(record["serror_rate"]),
        }
        for record in selected.to_dict("records")
    ]


def _format_confidence(confidence: float | None) -> str:
    """Sformatuj pewność albo oznacz jej brak."""
    return f"{confidence:.1%}" if confidence is not None else "brak"


def _format_number(value: float | None, suffix: str = "") -> str:
    """Sformatuj wartość liczbową z opcjonalną jednostką."""
    if value is None:
        return "brak danych"
    return f"{value:,.1f}{suffix}"


def _format_percentage(value: float | None) -> str:
    """Sformatuj udział dziesiętny jako procent."""
    if value is None:
        return "brak danych"
    return f"{value:.1%}"
