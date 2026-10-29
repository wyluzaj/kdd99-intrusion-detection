"""Przygotowanie danych demonstracyjnych niezależne od interfejsu."""

import os
import pickle
from pathlib import Path
from typing import Any, Protocol

import joblib
import numpy as np
import pandas as pd

from ids_kdd99.data import (
    TARGET_COLUMN,
    apply_cleaning_plan,
    fit_cleaning_plan,
    load_kdd_dataset,
)
from ids_kdd99.inference import InferenceService
from ids_kdd99.monitoring import (
    ThreatEpisode,
    advance_episode,
    analyze_batch,
    summarize_episode_evidence,
)
from ids_kdd99.preprocessing import split_features_and_target
from ids_kdd99.streaming import build_confusion_table, summarize_stream
from ids_kdd99.test_modes import (
    DEFAULT_WINDOW_SEED,
    SHORT_WINDOW_RECORD_COUNT,
    TestMode,
    TestSelection,
    select_test_dataset,
)

DEFAULT_TRAINING_PATH = Path("data/raw/kddcup.data_10_percent_corrected")
DEFAULT_TEST_PATH = Path("data/raw/corrected")
DEFAULT_DATA_CACHE_PATH = Path("runtime/cache/cleaned-test.joblib")
DATA_CACHE_VERSION = 2
PREDICTION_CHUNK_SIZE = 1_000
STREAM_BATCH_SIZE = 50
STREAM_INTERVAL_SECONDS = 1
SIMULATED_EVENTS_PER_SECOND = STREAM_BATCH_SIZE / STREAM_INTERVAL_SECONDS
ATTACK_SHARE_THRESHOLD = 0.25
SCENARIO_RECORD_COUNT = SHORT_WINDOW_RECORD_COUNT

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


def prepare_demo_payload(
    service: InferenceService,
    training_path: str | Path = DEFAULT_TRAINING_PATH,
    test_path: str | Path = DEFAULT_TEST_PATH,
    data_cache_path: str | Path | None = DEFAULT_DATA_CACHE_PATH,
) -> dict[str, Any]:
    """Wykonaj predykcje i przygotuj scenariusz animowany przez frontend."""
    dataset = load_monitoring_dataset(
        training_path,
        test_path,
        data_cache_path=data_cache_path,
    )
    return prepare_selected_test_payload(
        service,
        TestSelection(
            mode=TestMode.SHORT_WINDOW,
            dataset=dataset,
            seed=DEFAULT_WINDOW_SEED,
            source_start=None,
            source_end=None,
        ),
    )


def prepare_test_payload(
    service: InferenceService,
    mode: TestMode,
    seed: int = DEFAULT_WINDOW_SEED,
    training_path: str | Path = DEFAULT_TRAINING_PATH,
    test_path: str | Path = DEFAULT_TEST_PATH,
    data_cache_path: str | Path | None = DEFAULT_DATA_CACHE_PATH,
    progress_callback: ProgressCallback | None = None,
) -> dict[str, Any]:
    """Przygotuj analizę danych wybranych w jednym z dostępnych trybów."""
    cleaned_test = load_cleaned_test_dataset(
        training_path,
        test_path,
        data_cache_path=data_cache_path,
    )
    selection = select_test_dataset(cleaned_test, mode, seed)
    return prepare_selected_test_payload(service, selection, progress_callback)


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

    batches: list[dict[str, object]] = []
    active: ThreatEpisode | None = None
    history: list[ThreatEpisode] = []
    closure_records: dict[tuple[str, int], int] = {}

    for batch_number, start in enumerate(range(0, len(events), STREAM_BATCH_SIZE), 1):
        batch = events.iloc[start : start + STREAM_BATCH_SIZE]
        signal = analyze_batch(batch, ATTACK_SHARE_THRESHOLD)
        previous_history_size = len(history)
        active, history = advance_episode(
            active,
            history,
            signal,
            start + 1,
            start + len(batch),
        )
        for closed in history[previous_history_size:]:
            closure_records[_episode_key(closed)] = start + len(batch)
        batches.append(
            {
                "time_seconds": batch_number * STREAM_INTERVAL_SECONDS,
                "record_end": start + len(batch),
                "attack_share": round(signal.attack_share * 100, 2),
                "attack_class": signal.attack_class,
                "alarm_count": signal.alarm_count,
                "dominant_class_count": signal.dominant_class_count,
                "confidence": signal.confidence,
            }
        )

    episodes = list(history)
    if active is not None:
        episodes.append(active)
        closure_records[_episode_key(active)] = len(events)

    incidents = [
        _incident_payload(number, episode, closure_records, events)
        for number, episode in enumerate(episodes, start=1)
    ]
    summary = summarize_stream(events)
    confusion = build_confusion_table(events)
    class_counts = events["predicted_class"].value_counts()

    return {
        "test": {
            "mode": selection.mode.value,
            "seed": selection.seed,
            "source_start": selection.source_start,
            "source_end": selection.source_end,
        },
        "total_records": len(events),
        "batch_size": STREAM_BATCH_SIZE,
        "interval_ms": STREAM_INTERVAL_SECONDS * 1000,
        "threshold": ATTACK_SHARE_THRESHOLD * 100,
        "batches": batches,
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


def load_monitoring_dataset(
    training_path: str | Path,
    test_path: str | Path,
    data_cache_path: str | Path | None = DEFAULT_DATA_CACHE_PATH,
) -> pd.DataFrame:
    """Oczyść test i zbuduj z niego powtarzalny scenariusz monitoringu."""
    cleaned_test = load_cleaned_test_dataset(
        training_path,
        test_path,
        data_cache_path=data_cache_path,
    )
    return select_test_dataset(cleaned_test, TestMode.SHORT_WINDOW).dataset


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
            "srv_count": dataset["srv_count"].to_numpy(),
            "serror_rate": dataset["serror_rate"].to_numpy(),
            "rerror_rate": dataset["rerror_rate"].to_numpy(),
            "num_failed_logins": dataset["num_failed_logins"].to_numpy(),
            "attack_type": dataset[TARGET_COLUMN].to_numpy(),
            "actual_class": actual_classes.to_numpy(),
            "predicted_class": predicted_classes,
            "confidence": confidence,
            "correct": np.asarray(predicted_classes) == actual_classes.to_numpy(),
        }
    )


def _incident_payload(
    number: int,
    episode: ThreatEpisode,
    closure_records: dict[tuple[str, int], int],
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
        "close_record": closure_records[_episode_key(episode)],
        "start_seconds": int(episode.start_record / SIMULATED_EVENTS_PER_SECOND),
        "end_seconds": int(episode.end_record / SIMULATED_EVENTS_PER_SECOND),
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
    }


def _episode_key(episode: ThreatEpisode) -> tuple[str, int]:
    """Zbuduj stabilny klucz epizodu niezależny od jego aktualizacji."""
    return episode.attack_class, episode.start_record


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
