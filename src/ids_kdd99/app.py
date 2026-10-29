"""Płynna demonstracja konsoli incydentów opartej na danych KDD99."""

from pathlib import Path
from typing import Any

import pandas as pd
import streamlit as st

from ids_kdd99.data import apply_cleaning_plan, fit_cleaning_plan, load_kdd_dataset
from ids_kdd99.inference import load_trusted_model
from ids_kdd99.monitoring import (
    ThreatEpisode,
    advance_episode,
    analyze_batch,
    summarize_episode_evidence,
)
from ids_kdd99.streaming import (
    build_confusion_table,
    predict_stream_batch,
    summarize_stream,
)
from ids_kdd99.test_modes import (
    SHORT_WINDOW_RECORD_COUNT,
    TestMode,
    select_test_dataset,
)
from ids_kdd99.web_dashboard import render_dashboard_html

DEFAULT_MODEL_PATH = Path("artifacts/final-model/random_forest.joblib")
DEFAULT_TRAINING_PATH = Path("data/raw/kddcup.data_10_percent_corrected")
DEFAULT_TEST_PATH = Path("data/raw/corrected")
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


@st.cache_resource
def load_model(path: str):
    """Wczytaj zwalidowany pipeline modelu tylko raz na proces aplikacji."""
    return load_trusted_model(path)


@st.cache_data
def load_monitoring_dataset(training_path: str, test_path: str) -> pd.DataFrame:
    """Oczyść test i wybierz spójny fragment bez zmiany kolejności."""
    raw_training = load_kdd_dataset(training_path)
    raw_test = load_kdd_dataset(test_path)
    _, cleaning_plan, _ = fit_cleaning_plan(raw_training)
    cleaned_test, _ = apply_cleaning_plan(
        raw_test,
        cleaning_plan,
        reference_dataset=raw_training,
    )
    return select_test_dataset(cleaned_test, TestMode.SHORT_WINDOW).dataset


@st.cache_data(show_spinner=False)
def prepare_dashboard_payload(
    model_path: str,
    training_path: str,
    test_path: str,
) -> dict[str, Any]:
    """Wykonaj predykcje raz i przygotuj dane do animacji w przeglądarce."""
    pipeline = load_model(model_path)
    dataset = load_monitoring_dataset(training_path, test_path)
    events = predict_stream_batch(pipeline, dataset, 0, len(dataset))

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
            "median_source_bytes": _format_number(
                evidence.median_source_bytes,
                " B",
            ),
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


def main() -> None:
    """Uruchom konsolę incydentów bez cyklicznych rerunów Streamlit."""
    st.set_page_config(page_title="KDD99 IDS", page_icon="🛡️", layout="wide")
    st.markdown(
        """
        <style>
        .block-container { max-width: 1500px; padding-top: 1.8rem; }
        .stApp { background: #f5f7fb; }
        </style>
        """,
        unsafe_allow_html=True,
    )
    st.caption("LABORATORYJNE CENTRUM OPERACYJNE")
    st.title("Centrum monitorowania incydentów")
    st.caption(
        "Model analizuje symulowany strumień rzeczywistych rekordów KDD99. "
        "Animacja i działania operatora są wykonywane lokalnie, bez odświeżania strony."
    )

    with st.sidebar:
        st.header("Źródła demonstracji")
        with st.form("sources"):
            model_path = str(DEFAULT_MODEL_PATH)
            st.caption("Model skonfigurowany przez aplikację")
            st.code(model_path)
            training_path = st.text_input(
                "Dane treningowe",
                str(DEFAULT_TRAINING_PATH),
            )
            test_path = st.text_input("Dane monitoringu", str(DEFAULT_TEST_PATH))
            st.form_submit_button("Wczytaj źródła", width="stretch")
        st.divider()
        st.caption(
            f"Tempo symulacji: {SIMULATED_EVENTS_PER_SECOND:.0f} rekordów na sekundę."
        )
        st.info(
            f"Pokaz obejmuje spójne okno {SCENARIO_RECORD_COUNT:n} rekordów "
            "wybranych bez zmiany ich kolejności "
            "z pełnego zbioru `corrected`. Pełny oczyszczony zbiór jest "
            "używany osobno do końcowej oceny modelu."
        )

    try:
        with st.spinner("Przygotowywanie predykcji modelu…"):
            payload = prepare_dashboard_payload(
                model_path,
                training_path,
                test_path,
            )
    except (FileNotFoundError, OSError, ValueError) as error:
        st.error(f"Nie można przygotować aplikacji: {error}")
        st.info(
            "Najpierw uruchom `python -m ids_kdd99.final_cli`, "
            "aby utworzyć model końcowy."
        )
        st.stop()

    st.iframe(
        render_dashboard_html(payload),
        height=1180,
        alt="Interaktywna konsola monitorowania incydentów IDS",
    )
    st.caption(
        "KDD99 nie zawiera adresów IP ani rzeczywistych znaczników czasu. "
        "Widok jest laboratoryjną demonstracją obsługi wykryć, "
        "a nie systemem produkcyjnym."
    )


if __name__ == "__main__":
    main()
