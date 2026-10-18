"""Panel SOC prezentujący incydenty wykryte przez końcowy model IDS."""

from pathlib import Path

import joblib
import pandas as pd
import streamlit as st

from ids_kdd99.data import apply_cleaning_plan, fit_cleaning_plan, load_kdd_dataset
from ids_kdd99.incidents import INCIDENT_STATUSES, IncidentStore
from ids_kdd99.streaming import (
    EVENT_COLUMNS,
    build_confusion_table,
    predict_stream_batch,
    summarize_stream,
)

DEFAULT_MODEL_PATH = Path("artifacts/final-model/random_forest.joblib")
DEFAULT_TRAINING_PATH = Path("data/raw/kddcup.data_10_percent_corrected")
DEFAULT_TEST_PATH = Path("data/raw/corrected")
DEFAULT_DATABASE_PATH = Path("artifacts/application/incidents.sqlite3")
STREAM_BATCH_SIZE = 100
STREAM_INTERVAL_SECONDS = 0.5
STREAM_RANDOM_STATE = 42

RECOMMENDATIONS = {
    "DoS": "Sprawdź obciążenie usługi i rozważ ograniczenie natężenia ruchu.",
    "Probe": "Zweryfikuj skanowane usługi i poszukaj dalszej aktywności źródła.",
    "R2L": "Sprawdź próby logowania i zabezpiecz potencjalnie przejęte konto.",
    "U2R": "Odizoluj zagrożony host i rozpocznij analizę eskalacji uprawnień.",
}


@st.cache_resource
def load_model(path: str):
    """Wczytaj zapisany pipeline modelu tylko raz na sesję aplikacji."""
    return joblib.load(path)


@st.cache_resource
def load_incident_store(path: str) -> IncidentStore:
    """Otwórz trwały magazyn incydentów tylko raz na sesję."""
    return IncidentStore(path)


@st.cache_data
def load_test_dataset(training_path: str, test_path: str) -> pd.DataFrame:
    """Przygotuj test zgodnie z planem dopasowanym na treningu."""
    raw_training = load_kdd_dataset(training_path)
    raw_test = load_kdd_dataset(test_path)
    _, cleaning_plan, _ = fit_cleaning_plan(raw_training)
    cleaned_test, _ = apply_cleaning_plan(
        raw_test,
        cleaning_plan,
        reference_dataset=raw_training,
    )
    return cleaned_test.sample(
        frac=1,
        random_state=STREAM_RANDOM_STATE,
    ).reset_index(drop=True)


def main() -> None:
    """Wyświetl centrum incydentów i uruchom symulowany monitoring."""
    st.set_page_config(page_title="KDD99 SOC", page_icon="🛡️", layout="wide")
    st.title("Centrum incydentów sieciowych")
    st.caption(
        "Model analizuje symulowany strumień KDD99, a powiązane alarmy "
        "są grupowane w trwałe incydenty wymagające obsługi."
    )

    with st.sidebar:
        st.header("Źródła symulacji")
        model_path = st.text_input("Model", str(DEFAULT_MODEL_PATH))
        training_path = st.text_input("Dane treningowe", str(DEFAULT_TRAINING_PATH))
        test_path = st.text_input("Dane strumienia", str(DEFAULT_TEST_PATH))
        st.caption(
            f"Tempo: {STREAM_BATCH_SIZE} rekordów co {STREAM_INTERVAL_SECONDS:g} s."
        )

    try:
        pipeline = load_model(model_path)
        dataset = load_test_dataset(training_path, test_path)
        store = load_incident_store(str(DEFAULT_DATABASE_PATH))
    except (FileNotFoundError, OSError, ValueError) as error:
        st.error(f"Nie można przygotować aplikacji: {error}")
        st.info(
            "Najpierw uruchom `python -m ids_kdd99.final_cli`, "
            "aby utworzyć model końcowy."
        )
        st.stop()

    _initialize_state()
    st.session_state.incident_store_path = str(DEFAULT_DATABASE_PATH)
    _show_stream_controls(len(dataset))
    _stream_dashboard(pipeline, dataset, store)


def _show_stream_controls(dataset_size: int) -> None:
    """Pokaż podstawowe sterowanie monitoringiem."""
    first_button, second_button, status_column = st.columns([1, 1, 3])
    with first_button:
        toggle_label = "Wstrzymaj" if st.session_state.stream_running else "Wznów"
        st.button(
            toggle_label,
            type="primary",
            disabled=st.session_state.stream_position >= dataset_size,
            width="stretch",
            on_click=_toggle_stream,
        )
    with second_button:
        st.button(
            "Wyczyść symulację",
            width="stretch",
            on_click=_reset_state,
        )
    with status_column:
        if st.session_state.stream_position >= dataset_size:
            st.success("Analiza danych zakończona")
        elif st.session_state.stream_running:
            st.info("● Monitoring aktywny")
        else:
            st.warning("Monitoring wstrzymany")


@st.fragment(run_every=STREAM_INTERVAL_SECONDS)
def _stream_dashboard(
    pipeline,
    dataset: pd.DataFrame,
    store: IncidentStore,
) -> None:
    """Analizuj partie danych i odświeżaj centrum incydentów."""
    if st.session_state.stream_running and st.session_state.stream_position < len(
        dataset
    ):
        new_events = predict_stream_batch(
            pipeline,
            dataset,
            st.session_state.stream_position,
            STREAM_BATCH_SIZE,
        )
        store.ingest(new_events)
        st.session_state.stream_events = pd.concat(
            [st.session_state.stream_events, new_events],
            ignore_index=True,
        )
        st.session_state.stream_position += len(new_events)
        if st.session_state.stream_position >= len(dataset):
            st.session_state.stream_running = False

    position = st.session_state.stream_position
    st.progress(
        position / len(dataset),
        text=f"Przeanalizowano {position:,} z {len(dataset):,} rekordów",
    )

    operations_tab, evaluation_tab = st.tabs(["Centrum incydentów", "Ocena modelu"])
    with operations_tab:
        _show_incident_center(store)
    with evaluation_tab:
        _show_model_evaluation(st.session_state.stream_events)


def _initialize_state() -> None:
    """Utwórz pusty stan symulacji przy pierwszym uruchomieniu."""
    if "stream_position" not in st.session_state:
        st.session_state.stream_position = 0
    if "stream_events" not in st.session_state:
        st.session_state.stream_events = pd.DataFrame(columns=EVENT_COLUMNS)
    if "stream_running" not in st.session_state:
        st.session_state.stream_running = True


def _reset_state() -> None:
    """Wyczyść strumień oraz incydenty bieżącej symulacji."""
    database_path = st.session_state.get(
        "incident_store_path",
        str(DEFAULT_DATABASE_PATH),
    )
    IncidentStore(database_path).clear()
    st.session_state.stream_position = 0
    st.session_state.stream_events = pd.DataFrame(columns=EVENT_COLUMNS)
    st.session_state.stream_running = True


def _toggle_stream() -> None:
    """Przełącz stan uruchomienia symulowanego strumienia."""
    st.session_state.stream_running = not st.session_state.stream_running


def _show_incident_center(store: IncidentStore) -> None:
    """Pokaż trwałą kolejkę i szczegóły incydentów."""
    incidents = store.list_incidents()
    if incidents.empty:
        active = new = critical = incidents
    else:
        active = incidents.loc[incidents["status"] != "Zamknięty"]
        new = incidents.loc[incidents["status"] == "Nowy"]
        critical = active.loc[active["severity"] == "Krytyczny"]

    metrics = st.columns(4)
    metrics[0].metric("Aktywne incydenty", len(active))
    metrics[1].metric("Nowe", len(new))
    metrics[2].metric("Krytyczne", len(critical))
    metrics[3].metric(
        "Zdarzenia alarmowe",
        int(incidents["event_count"].sum()) if not incidents.empty else 0,
    )

    st.subheader("Kolejka incydentów")
    if incidents.empty:
        st.info("Brak incydentów. Monitoring oczekuje na pierwszy alarm.")
        return

    queue = incidents[
        [
            "id",
            "severity",
            "status",
            "attack_class",
            "protocol",
            "service",
            "event_count",
            "first_seen",
            "last_seen",
        ]
    ].rename(
        columns={
            "id": "ID",
            "severity": "Priorytet",
            "status": "Status",
            "attack_class": "Klasa",
            "protocol": "Protokół",
            "service": "Usługa",
            "event_count": "Zdarzenia",
            "first_seen": "Pierwsze wykrycie",
            "last_seen": "Ostatnie wykrycie",
        }
    )
    st.dataframe(queue, hide_index=True, width="stretch")

    incident_ids = incidents["id"].astype(int).tolist()
    labels = {
        int(row.id): (
            f"INC-{int(row.id):04d} · {row.attack_class} · {row.service} · {row.status}"
        )
        for row in incidents.itertuples()
    }
    selected_id = st.selectbox(
        "Otwórz incydent",
        incident_ids,
        format_func=labels.get,
    )
    selected = incidents.loc[incidents["id"] == selected_id].iloc[0]
    _show_incident_details(store, selected)


def _show_incident_details(store: IncidentStore, incident: pd.Series) -> None:
    """Pokaż kontekst, zalecenie i zmianę statusu incydentu."""
    st.subheader(f"INC-{int(incident['id']):04d}: {incident['attack_class']}")
    details = st.columns(4)
    details[0].metric("Priorytet", incident["severity"])
    details[1].metric("Status", incident["status"])
    details[2].metric("Liczba zdarzeń", int(incident["event_count"]))
    details[3].metric("Usługa", f"{incident['protocol']} / {incident['service']}")

    recommendation = RECOMMENDATIONS.get(
        incident["attack_class"],
        "Zweryfikuj kontekst zdarzenia przed podjęciem działania.",
    )
    st.warning(f"Zalecane działanie: {recommendation}")
    st.caption(
        "KDD99 nie zawiera adresów IP, dlatego aplikacja nie może wskazać "
        "ani automatycznie zablokować rzeczywistego źródła ruchu."
    )

    status_column, button_column = st.columns([3, 1])
    current_index = INCIDENT_STATUSES.index(incident["status"])
    with status_column:
        new_status = st.selectbox(
            "Etap obsługi",
            INCIDENT_STATUSES,
            index=current_index,
            key=f"status_{int(incident['id'])}",
        )
    with button_column:
        st.write("")
        if st.button(
            "Zapisz status",
            key=f"save_status_{int(incident['id'])}",
            width="stretch",
        ):
            store.update_status(int(incident["id"]), new_status)
            st.rerun(scope="fragment")

    with st.expander("Dowody — zdarzenia tworzące incydent"):
        evidence = store.list_events(int(incident["id"])).rename(
            columns={
                "sequence_number": "Numer rekordu",
                "observed_at": "Czas obserwacji",
                "flag": "Flaga połączenia",
                "confidence": "Pewność modelu",
            }
        )
        if "Pewność modelu" in evidence:
            evidence["Pewność modelu"] = evidence["Pewność modelu"].map(
                lambda value: f"{value:.1%}" if pd.notna(value) else "brak"
            )
        st.dataframe(evidence, hide_index=True, width="stretch")


def _show_model_evaluation(events: pd.DataFrame) -> None:
    """Pokaż metryki dostępne wyłącznie dzięki etykietom zbioru testowego."""
    st.info(
        "Ta zakładka służy do oceny naukowej. W rzeczywistym monitoringu "
        "prawidłowe etykiety nie byłyby znane."
    )
    summary = summarize_stream(events)
    first_row = st.columns(3)
    first_row[0].metric("Przetworzone", f"{summary.processed:,}")
    first_row[1].metric("Accuracy", f"{summary.accuracy:.2%}")
    first_row[2].metric("Predykcje ataku", f"{summary.alarms:,}")

    second_row = st.columns(4)
    second_row[0].metric("Ataki rzeczywiste", f"{summary.attacks:,}")
    second_row[1].metric("Wykryte", f"{summary.detected_attacks:,}")
    second_row[2].metric("Pominięte", f"{summary.missed_attacks:,}")
    second_row[3].metric("Fałszywe alarmy", f"{summary.false_alarms:,}")
    if events.empty:
        return

    left, right = st.columns(2)
    with left:
        st.subheader("Klasy przewidziane")
        counts = events["predicted_class"].value_counts().rename("Liczba")
        st.bar_chart(counts)
    with right:
        st.subheader("Macierz pomyłek")
        st.dataframe(build_confusion_table(events), width="stretch")


if __name__ == "__main__":
    main()
