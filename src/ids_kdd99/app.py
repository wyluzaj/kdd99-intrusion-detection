"""Dashboard Streamlit prezentujący działanie końcowego modelu IDS."""

from pathlib import Path

import joblib
import pandas as pd
import streamlit as st

from ids_kdd99.data import (
    apply_cleaning_plan,
    fit_cleaning_plan,
    load_kdd_dataset,
)
from ids_kdd99.streaming import (
    EVENT_COLUMNS,
    build_confusion_table,
    predict_stream_batch,
    summarize_stream,
)

DEFAULT_MODEL_PATH = Path("artifacts/final-model/random_forest.joblib")
DEFAULT_TRAINING_PATH = Path("data/raw/kddcup.data_10_percent_corrected")
DEFAULT_TEST_PATH = Path("data/raw/corrected")


@st.cache_resource
def load_model(path: str):
    """Wczytaj zapisany pipeline modelu tylko raz na sesję aplikacji."""
    return joblib.load(path)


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
    return cleaned_test


def main() -> None:
    """Wyświetl dashboard i obsłuż symulację strumienia."""
    st.set_page_config(
        page_title="KDD99 IDS",
        page_icon="🛡️",
        layout="wide",
    )
    st.title("System wykrywania intruzów — KDD Cup 1999")
    st.caption(
        "Demonstracja działania Random Forest na kolejnych rekordach "
        "niezależnego zbioru corrected."
    )

    with st.sidebar:
        st.header("Konfiguracja")
        model_path = st.text_input("Model", str(DEFAULT_MODEL_PATH))
        training_path = st.text_input("Dane treningowe", str(DEFAULT_TRAINING_PATH))
        test_path = st.text_input("Dane strumienia", str(DEFAULT_TEST_PATH))
        batch_size = st.slider("Rekordów w partii", 1, 500, 25)

    try:
        pipeline = load_model(model_path)
        dataset = load_test_dataset(training_path, test_path)
    except (FileNotFoundError, OSError, ValueError) as error:
        st.error(f"Nie można przygotować aplikacji: {error}")
        st.info(
            "Najpierw uruchom `python -m ids_kdd99.final_cli`, "
            "aby utworzyć model końcowy."
        )
        st.stop()

    _initialize_state()
    first_button, second_button, progress_column = st.columns([1, 1, 3])
    with first_button:
        process_next = st.button(
            "Przetwórz partię",
            type="primary",
            disabled=st.session_state.stream_position >= len(dataset),
            width="stretch",
        )
    with second_button:
        reset = st.button("Resetuj", width="stretch")

    if reset:
        _reset_state()
        st.rerun()
    if process_next:
        new_events = predict_stream_batch(
            pipeline,
            dataset,
            st.session_state.stream_position,
            batch_size,
        )
        st.session_state.stream_events = pd.concat(
            [st.session_state.stream_events, new_events],
            ignore_index=True,
        )
        st.session_state.stream_position += len(new_events)

    with progress_column:
        position = st.session_state.stream_position
        st.progress(
            position / len(dataset),
            text=f"Przetworzono {position:,} z {len(dataset):,}",
        )

    events = st.session_state.stream_events
    summary = summarize_stream(events)
    _show_status(events)
    _show_metrics(summary)
    _show_charts(events)
    _show_recent_events(events)


def _initialize_state() -> None:
    """Utwórz pusty stan symulacji przy pierwszym uruchomieniu."""
    if "stream_position" not in st.session_state:
        st.session_state.stream_position = 0
    if "stream_events" not in st.session_state:
        st.session_state.stream_events = pd.DataFrame(columns=EVENT_COLUMNS)


def _reset_state() -> None:
    """Wyczyść postęp i zdarzenia bieżącej symulacji."""
    st.session_state.stream_position = 0
    st.session_state.stream_events = pd.DataFrame(columns=EVENT_COLUMNS)


def _show_status(events: pd.DataFrame) -> None:
    """Pokaż status ostatniego rekordu strumienia."""
    if events.empty:
        st.info("Strumień oczekuje na pierwszą partię rekordów.")
        return
    latest = events.iloc[-1]
    predicted = latest["predicted_class"]
    if predicted == "Normal":
        st.success("Ostatni rekord został uznany za ruch normalny.")
    else:
        st.error(f"ALARM: wykryto klasę {predicted}.")


def _show_metrics(summary) -> None:
    """Pokaż najważniejsze liczniki strumienia."""
    first_row = st.columns(3)
    first_row[0].metric("Przetworzone", f"{summary.processed:,}")
    first_row[1].metric("Accuracy", f"{summary.accuracy:.2%}")
    first_row[2].metric("Alarmy", f"{summary.alarms:,}")

    second_row = st.columns(4)
    second_row[0].metric("Ataki rzeczywiste", f"{summary.attacks:,}")
    second_row[1].metric("Wykryte", f"{summary.detected_attacks:,}")
    second_row[2].metric("Pominięte", f"{summary.missed_attacks:,}")
    second_row[3].metric("Fałszywe alarmy", f"{summary.false_alarms:,}")


def _show_charts(events: pd.DataFrame) -> None:
    """Pokaż rozkłady klas i macierz pomyłek bieżącego fragmentu."""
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


def _show_recent_events(events: pd.DataFrame) -> None:
    """Pokaż ostatnie rekordy wraz z prawidłowością predykcji."""
    st.subheader("Ostatnie zdarzenia")
    if events.empty:
        st.caption("Brak przetworzonych zdarzeń.")
        return
    recent = events.tail(25).sort_values("sequence_number", ascending=False).copy()
    recent["correct"] = recent["correct"].map({True: "tak", False: "nie"})
    st.dataframe(recent, hide_index=True, width="stretch")


if __name__ == "__main__":
    main()
