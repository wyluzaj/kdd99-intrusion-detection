"""Dashboard scenariuszowego monitoringu ruchu przez model IDS."""

from pathlib import Path

import joblib
import pandas as pd
import streamlit as st

from ids_kdd99.data import apply_cleaning_plan, fit_cleaning_plan, load_kdd_dataset
from ids_kdd99.monitoring import (
    SCENARIO_PHASES,
    ThreatEpisode,
    advance_episode,
    analyze_batch,
    build_monitoring_scenario,
    build_threat_timeline,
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
STREAM_BATCH_SIZE = 25
STREAM_INTERVAL_SECONDS = 0.5
SIMULATED_EVENTS_PER_SECOND = STREAM_BATCH_SIZE / STREAM_INTERVAL_SECONDS
ATTACK_SHARE_THRESHOLD = 0.25
STATE_VERSION = 2

RECOMMENDATIONS = {
    "DoS": "Sprawdź dostępność usługi i zastosuj ograniczenie natężenia ruchu.",
    "Probe": "Zweryfikuj skanowane usługi i poszukaj dalszej aktywności źródła.",
    "R2L": "Sprawdź nieudane logowania i zabezpiecz potencjalnie przejęte konto.",
    "U2R": "Odizoluj zagrożony host i rozpocznij analizę eskalacji uprawnień.",
}


@st.cache_resource
def load_model(path: str):
    """Wczytaj zapisany pipeline modelu tylko raz na sesję aplikacji."""
    return joblib.load(path)


@st.cache_data
def load_monitoring_dataset(training_path: str, test_path: str) -> pd.DataFrame:
    """Oczyść test i zbuduj z niego powtarzalny scenariusz monitoringu."""
    raw_training = load_kdd_dataset(training_path)
    raw_test = load_kdd_dataset(test_path)
    _, cleaning_plan, _ = fit_cleaning_plan(raw_training)
    cleaned_test, _ = apply_cleaning_plan(
        raw_test,
        cleaning_plan,
        reference_dataset=raw_training,
    )
    return build_monitoring_scenario(cleaned_test)


def main() -> None:
    """Uruchom demonstrację wykrywania spójnych epizodów zagrożeń."""
    st.set_page_config(page_title="KDD99 IDS", page_icon="🛡️", layout="wide")
    st.title("Monitoring bezpieczeństwa sieci")
    st.caption(
        "Model analizuje scenariusz utworzony z rzeczywistych rekordów KDD99 "
        "i sygnalizuje okresy podwyższonego zagrożenia."
    )

    with st.sidebar:
        st.header("Źródła demonstracji")
        model_path = st.text_input("Model", str(DEFAULT_MODEL_PATH))
        training_path = st.text_input("Dane treningowe", str(DEFAULT_TRAINING_PATH))
        test_path = st.text_input("Dane monitoringu", str(DEFAULT_TEST_PATH))
        st.divider()
        st.caption(
            f"Tempo symulacji: {SIMULATED_EVENTS_PER_SECOND:.0f} rekordów na sekundę."
        )
        st.caption(f"Liczba faz scenariusza: {len(SCENARIO_PHASES)}.")

    try:
        pipeline = load_model(model_path)
        dataset = load_monitoring_dataset(training_path, test_path)
    except (FileNotFoundError, OSError, ValueError) as error:
        st.error(f"Nie można przygotować aplikacji: {error}")
        st.info(
            "Najpierw uruchom `python -m ids_kdd99.final_cli`, "
            "aby utworzyć model końcowy."
        )
        st.stop()

    _initialize_state()
    _show_controls(len(dataset))
    _monitoring_dashboard(pipeline, dataset)


def _show_controls(dataset_size: int) -> None:
    """Pokaż sterowanie przebiegiem demonstracji."""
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
            "Od początku",
            width="stretch",
            on_click=_reset_state,
        )
    with status_column:
        if st.session_state.stream_position >= dataset_size:
            st.success("Scenariusz zakończony")
        elif st.session_state.stream_running:
            st.info("● Monitoring aktywny")
        else:
            st.warning("Monitoring wstrzymany")


@st.fragment(run_every=STREAM_INTERVAL_SECONDS)
def _monitoring_dashboard(pipeline, dataset: pd.DataFrame) -> None:
    """Przetwarzaj scenariusz i odświeżaj dashboard."""
    if st.session_state.stream_running and st.session_state.stream_position < len(
        dataset
    ):
        batch_start = st.session_state.stream_position
        new_events = predict_stream_batch(
            pipeline,
            dataset,
            batch_start,
            STREAM_BATCH_SIZE,
        )
        signal = analyze_batch(new_events, ATTACK_SHARE_THRESHOLD)
        active, history = advance_episode(
            st.session_state.active_episode,
            st.session_state.episode_history,
            signal,
            batch_start + 1,
            batch_start + len(new_events),
        )
        st.session_state.active_episode = active
        st.session_state.episode_history = history
        st.session_state.latest_signal = signal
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
        text=(
            f"Czas symulacji: {_format_duration(position)} · "
            f"przeanalizowano {position:,} z {len(dataset):,} rekordów"
        ),
    )

    monitoring_tab, history_tab, evaluation_tab = st.tabs(
        ["Monitoring", "Historia wykryć", "Ocena modelu"]
    )
    with monitoring_tab:
        _show_monitoring()
    with history_tab:
        _show_history()
    with evaluation_tab:
        _show_model_evaluation(st.session_state.stream_events)


def _initialize_state() -> None:
    """Utwórz stan nowej demonstracji."""
    if st.session_state.get("state_version") != STATE_VERSION:
        _reset_state()


def _reset_state() -> None:
    """Wyczyść przebieg, aktywny epizod i historię."""
    st.session_state.state_version = STATE_VERSION
    st.session_state.stream_position = 0
    st.session_state.stream_events = pd.DataFrame(columns=EVENT_COLUMNS)
    st.session_state.stream_running = True
    st.session_state.active_episode = None
    st.session_state.episode_history = []
    st.session_state.latest_signal = None


def _toggle_stream() -> None:
    """Wstrzymaj albo wznów automatyczny monitoring."""
    st.session_state.stream_running = not st.session_state.stream_running


def _show_monitoring() -> None:
    """Pokaż aktualny stan sieci i przebieg ostatnich predykcji."""
    active: ThreatEpisode | None = st.session_state.active_episode
    signal = st.session_state.latest_signal

    if active is None:
        st.success("### Stan sieci: brak aktywnego zagrożenia")
        st.write(
            "Model nie obserwuje obecnie utrzymującej się przewagi podejrzanego ruchu."
        )
    else:
        st.error(f"### Stan sieci: wykryto {active.attack_class}")
        st.write(
            "Sygnał przekroczył próg i utrzymuje się w kolejnych partiach "
            "analizowanego ruchu."
        )

    metrics = st.columns(4)
    metrics[0].metric("Aktualny sygnał", active.attack_class if active else "Normalny")
    metrics[1].metric(
        "Udział alarmów",
        f"{signal.attack_share:.0%}" if signal is not None else "0%",
        help="Odsetek rekordów ostatniej partii uznanych za atak.",
    )
    metrics[2].metric(
        "Czas trwania",
        _episode_duration(active) if active else "—",
    )
    metrics[3].metric(
        "Pewność modelu",
        _format_confidence(active.mean_confidence) if active else "—",
    )

    if active is not None:
        recommendation = RECOMMENDATIONS.get(
            active.attack_class,
            "Zweryfikuj ruch i kontekst alarmu.",
        )
        st.warning(f"**Zalecane działanie:** {recommendation}")

    st.subheader("Udział podejrzanego ruchu w czasie")
    chart_data = build_threat_timeline(
        st.session_state.stream_events,
        batch_size=STREAM_BATCH_SIZE,
        interval_seconds=STREAM_INTERVAL_SECONDS,
        threshold=ATTACK_SHARE_THRESHOLD,
    )
    if chart_data.empty:
        st.caption("Oczekiwanie na pierwsze rekordy.")
    else:
        st.line_chart(
            chart_data,
            height=280,
            color=["#2E7D32", "#D32F2F", "#F9A825"],
        )
        st.caption(
            "Każdy punkt obejmuje 25 rekordów. Czerwona linia pokazuje odsetek "
            "predykcji ataku; przekroczenie żółtego progu 25% uruchamia epizod."
        )

    st.subheader("Historia zakończonych zagrożeń")
    st.caption(
        "Aktywne zagrożenie jest widoczne u góry. Do tej tabeli trafia dopiero "
        "po powrocie ruchu poniżej progu alarmowego."
    )
    recent = _episodes_table(st.session_state.episode_history[-5:])
    history_placeholder = st.empty()
    with history_placeholder.container():
        if recent.empty:
            st.caption("Żaden epizod zagrożenia nie został jeszcze zakończony.")
        else:
            st.dataframe(recent, hide_index=True, width="stretch")


def _show_history() -> None:
    """Pokaż aktywny epizod i historię zakończonych wykryć."""
    st.subheader("Historia epizodów zagrożeń")
    rows: list[dict[str, object]] = []
    for number, episode in enumerate(st.session_state.episode_history, start=1):
        rows.append(_episode_row(number, episode, "Zakończony"))
    active = st.session_state.active_episode
    if active is not None:
        rows.append(_episode_row(len(rows) + 1, active, "Aktywny"))

    if not rows:
        st.info("Historia jest pusta. Scenariusz rozpoczął się od normalnego ruchu.")
        return
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
    st.caption(
        "Epizod rozpoczyna się, gdy co najmniej 25% partii stanowią alarmy, "
        "i kończy po dwóch kolejnych partiach poniżej tego progu."
    )


def _show_model_evaluation(events: pd.DataFrame) -> None:
    """Pokaż wyniki badawcze dostępne dzięki etykietom KDD99."""
    st.info(
        "Ta zakładka służy do oceny naukowej. W rzeczywistym monitoringu "
        "prawidłowe etykiety nie byłyby znane."
    )
    summary = summarize_stream(events)
    first_row = st.columns(4)
    first_row[0].metric("Przetworzone", f"{summary.processed:,}")
    first_row[1].metric("Accuracy", f"{summary.accuracy:.2%}")
    first_row[2].metric("Pominięte ataki", f"{summary.missed_attacks:,}")
    first_row[3].metric("Fałszywe alarmy", f"{summary.false_alarms:,}")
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


def _episodes_table(episodes: list[ThreatEpisode]) -> pd.DataFrame:
    """Zamień listę epizodów na tabelę do wyświetlenia."""
    rows = [
        _episode_row(number, episode, "Zakończony")
        for number, episode in enumerate(episodes, start=1)
    ]
    return pd.DataFrame(rows)


def _episode_row(
    number: int,
    episode: ThreatEpisode,
    status: str,
) -> dict[str, object]:
    """Zbuduj czytelny wiersz podsumowania epizodu."""
    return {
        "ID": f"EP-{number:03d}",
        "Status": status,
        "Zagrożenie": episode.attack_class,
        "Początek": _format_duration(episode.start_record),
        "Koniec": "—" if status == "Aktywny" else _format_duration(episode.end_record),
        "Czas trwania": _episode_duration(episode),
        "Alarmy": episode.event_count,
        "Pewność": _format_confidence(episode.mean_confidence),
    }


def _episode_duration(episode: ThreatEpisode) -> str:
    """Sformatuj czas epizodu na podstawie numerów rekordów."""
    return _format_duration(episode.end_record - episode.start_record + 1)


def _format_duration(records: int) -> str:
    """Przelicz liczbę rekordów na czas symulacji."""
    seconds = int(records / SIMULATED_EVENTS_PER_SECOND)
    minutes, seconds = divmod(seconds, 60)
    return f"{minutes:02d}:{seconds:02d}"


def _format_confidence(confidence: float | None) -> str:
    """Sformatuj pewność albo oznacz jej brak."""
    return f"{confidence:.1%}" if confidence is not None else "brak"


if __name__ == "__main__":
    main()
