"""Dashboard scenariuszowego monitoringu ruchu przez model IDS."""

from pathlib import Path
from time import monotonic

import altair as alt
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
    summarize_episode_evidence,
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
STREAM_BATCH_SIZE = 50
STREAM_INTERVAL_SECONDS = 1.0
SIMULATED_EVENTS_PER_SECOND = STREAM_BATCH_SIZE / STREAM_INTERVAL_SECONDS
ATTACK_SHARE_THRESHOLD = 0.25
STATE_VERSION = 4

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

PRIORITY_COLORS = {
    "Krytyczny": "#b91c1c",
    "Wysoki": "#dc2626",
    "Średni": "#d97706",
    "Niski": "#2563eb",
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
    _apply_styles()
    st.markdown(
        '<p class="eyebrow">LABORATORYJNE CENTRUM OPERACYJNE</p>',
        unsafe_allow_html=True,
    )
    st.title("Centrum monitorowania incydentów")
    st.caption(
        "Model analizuje symulowany strumień rzeczywistych rekordów KDD99. "
        "Alarmy są grupowane w incydenty, które można zweryfikować i zamknąć."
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
        current_time = monotonic()
        elapsed = current_time - st.session_state.stream_last_update
        batch_count = max(1, int(elapsed / STREAM_INTERVAL_SECONDS))
        st.session_state.stream_last_update = current_time
        for _ in range(min(batch_count, 5)):
            _process_next_batch(pipeline, dataset)
            if st.session_state.stream_position >= len(dataset):
                st.session_state.stream_running = False
                break

    position = st.session_state.stream_position
    st.progress(
        position / len(dataset),
        text=(
            f"Czas symulacji: {_format_duration(position)} · "
            f"przeanalizowano {position:,} z {len(dataset):,} rekordów"
        ),
    )

    monitoring_tab, history_tab, evaluation_tab = st.tabs(
        ["Centrum operacyjne", "Rejestr incydentów", "Ocena modelu"]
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
    st.session_state.incident_statuses = {}
    st.session_state.incident_notes = {}
    st.session_state.stream_last_update = monotonic()


def _toggle_stream() -> None:
    """Wstrzymaj albo wznów automatyczny monitoring."""
    st.session_state.stream_running = not st.session_state.stream_running
    st.session_state.stream_last_update = monotonic()


def _process_next_batch(pipeline, dataset: pd.DataFrame) -> None:
    """Przetwórz jedną partię i zaktualizuj stan detekcji."""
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


def _show_monitoring() -> None:
    """Pokaż centrum operacyjne z alarmami i obsługą incydentów."""
    active: ThreatEpisode | None = st.session_state.active_episode
    signal = st.session_state.latest_signal
    entries = _incident_entries()
    open_incidents = sum(_incident_status(entry) != "Zamknięty" for entry in entries)

    metrics = st.columns(4)
    metrics[0].metric("Stan detekcji", active.attack_class if active else "Stabilny")
    metrics[1].metric(
        "Natężenie alarmów",
        f"{signal.attack_share:.0%}" if signal is not None else "0%",
        help="Odsetek rekordów ostatniej partii uznanych za atak.",
    )
    metrics[2].metric("Otwarte incydenty", open_incidents)
    metrics[3].metric(
        "Najwyższy priorytet",
        PRIORITIES.get(active.attack_class, "Brak")
        if active
        else _highest_priority(entries),
    )

    chart_column, incident_column = st.columns([1.7, 1], gap="large")
    with chart_column:
        _show_threat_chart()
    with incident_column:
        _show_active_incident(active)

    st.subheader("Kolejka incydentów")
    st.caption(
        "Alarmy są grupowane w epizody. Najnowsze zdarzenia znajdują się na górze."
    )
    if not entries:
        st.info("Brak incydentów. System oczekuje na przekroczenie progu alarmowego.")
        return
    queue = pd.DataFrame([_incident_row(entry) for entry in reversed(entries)])
    st.dataframe(queue, hide_index=True, width="stretch")
    _show_incident_details(entries)


def _show_threat_chart() -> None:
    """Pokaż pojedynczy wykres natężenia alarmów z okresami incydentów."""
    st.subheader("Natężenie alarmów w czasie")
    timeline = build_threat_timeline(
        st.session_state.stream_events,
        batch_size=STREAM_BATCH_SIZE,
        interval_seconds=STREAM_INTERVAL_SECONDS,
        threshold=ATTACK_SHARE_THRESHOLD,
        window=1500,
    )
    if timeline.empty:
        st.caption("Oczekiwanie na pierwsze rekordy.")
        return

    chart_frame = timeline.reset_index().rename(
        columns={
            "Czas symulacji [s]": "time_seconds",
            "Natężenie alarmów (%)": "alarm_share",
            "Próg alarmowy (%)": "alarm_threshold",
        }
    )
    x_axis = alt.X(
        field="time_seconds",
        type="quantitative",
        title="Czas symulacji [s]",
        axis=alt.Axis(grid=False),
    )
    risk_area = (
        alt.Chart(chart_frame)
        .mark_area(
            line={"color": "#dc2626", "strokeWidth": 2},
            color=alt.Gradient(
                gradient="linear",
                stops=[
                    alt.GradientStop(color="#fecaca", offset=0),
                    alt.GradientStop(color="#dc2626", offset=1),
                ],
                x1=1,
                x2=1,
                y1=1,
                y2=0,
            ),
            opacity=0.72,
        )
        .encode(
            x=x_axis,
            y=alt.Y(
                field="alarm_share",
                type="quantitative",
                title="Alarmy [%]",
                scale=alt.Scale(domain=[0, 100]),
            ),
            tooltip=[
                alt.Tooltip(
                    field="time_seconds",
                    type="quantitative",
                    title="Czas symulacji [s]",
                    format=".1f",
                ),
                alt.Tooltip(
                    field="alarm_share",
                    type="quantitative",
                    title="Natężenie alarmów [%]",
                    format=".0f",
                ),
            ],
        )
    )
    threshold = (
        alt.Chart(chart_frame)
        .mark_line(color="#d97706", strokeDash=[7, 5], strokeWidth=2)
        .encode(
            x=x_axis,
            y=alt.Y(field="alarm_threshold", type="quantitative"),
        )
    )
    layers: list[alt.Chart] = [risk_area, threshold]
    spans = _episode_spans(float(timeline.index.min()), float(timeline.index.max()))
    if not spans.empty:
        episode_areas = (
            alt.Chart(spans)
            .mark_rect(opacity=0.1)
            .encode(
                x=alt.X("Początek:Q"),
                x2="Koniec:Q",
                color=alt.Color(
                    "Zagrożenie:N",
                    scale=alt.Scale(
                        domain=["Probe", "DoS", "R2L", "U2R"],
                        range=["#f59e0b", "#dc2626", "#7c3aed", "#991b1b"],
                    ),
                    legend=alt.Legend(title="Incydent"),
                ),
                tooltip=["ID:N", "Zagrożenie:N", "Status:N"],
            )
        )
        layers.insert(0, episode_areas)
    chart = alt.layer(*layers).properties(height=310).configure_view(stroke=None)
    st.altair_chart(chart, width="stretch")
    st.caption(
        "Czerwony obszar pokazuje udział predykcji ataku w partii 50 rekordów. "
        "Linia przerywana oznacza próg 25%, a kolorowe pasy — wykryte incydenty."
    )


def _show_active_incident(active: ThreatEpisode | None) -> None:
    """Pokaż kartę aktywnego zagrożenia i zalecenie dla operatora."""
    st.subheader("Aktualna sytuacja")
    with st.container(border=True):
        if active is None:
            st.success("**Brak aktywnego zagrożenia**")
            st.write("Ostatnie partie ruchu znajdują się poniżej progu alarmowego.")
            st.caption("Nowe wykrycie automatycznie pojawi się w tym miejscu.")
            return

        priority = PRIORITIES.get(active.attack_class, "Średni")
        color = PRIORITY_COLORS[priority]
        st.markdown(
            f'<span class="priority" style="background:{color}">{priority}</span>',
            unsafe_allow_html=True,
        )
        st.markdown(f"### {active.attack_class}")
        st.write(
            f"Trwa od **{_format_duration(active.start_record)}** · "
            f"{active.event_count} alarmów · "
            f"pewność {_format_confidence(active.mean_confidence)}"
        )
        st.warning(
            RECOMMENDATIONS.get(
                active.attack_class,
                "Zweryfikuj ruch i kontekst alarmu.",
            )
        )


def _show_incident_details(entries: list[dict[str, object]]) -> None:
    """Pokaż szczegóły, dowody i działania dla wybranego incydentu."""
    st.subheader("Analiza wybranego incydentu")
    by_id = {str(entry["id"]): entry for entry in entries}
    options = list(reversed(by_id))
    selected_id = st.selectbox(
        "Wybierz incydent",
        options,
        format_func=lambda incident_id: _incident_option(by_id[incident_id]),
    )
    entry = by_id[selected_id]
    episode = entry["episode"]
    if not isinstance(episode, ThreatEpisode):
        return

    summary_column, evidence_column = st.columns([1, 1.35], gap="large")
    with summary_column:
        _show_incident_summary(entry, episode)
    with evidence_column:
        _show_incident_evidence(episode)


def _show_incident_summary(
    entry: dict[str, object],
    episode: ThreatEpisode,
) -> None:
    """Pokaż metadane, status oraz akcje operatora."""
    status = _incident_status(entry)
    priority = PRIORITIES.get(episode.attack_class, "Średni")
    with st.container(border=True):
        st.markdown(f"#### {entry['id']} · {episode.attack_class}")
        st.write(f"**Priorytet:** {priority}  \n**Status:** {status}")
        st.write(
            f"**Początek:** {_format_duration(episode.start_record)}  \n"
            f"**Koniec:** "
            f"{'trwa' if entry['active'] else _format_duration(episode.end_record)}  \n"
            f"**Czas trwania:** {_episode_duration(episode)}  \n"
            f"**Pewność modelu:** {_format_confidence(episode.mean_confidence)}"
        )
        action_columns = st.columns(2)
        incident_key = str(entry["key"])
        action_columns[0].button(
            "Potwierdź",
            key=f"ack-{incident_key}",
            disabled=status in {"Potwierdzony", "Zamknięty"},
            on_click=_set_incident_status,
            args=(incident_key, "Potwierdzony"),
            width="stretch",
        )
        if status == "Zamknięty":
            action_columns[1].button(
                "Otwórz ponownie",
                key=f"reopen-{incident_key}",
                on_click=_set_incident_status,
                args=(incident_key, "Nowy"),
                width="stretch",
            )
        else:
            action_columns[1].button(
                "Zamknij",
                key=f"close-{incident_key}",
                disabled=bool(entry["active"]),
                help="Aktywny incydent można zamknąć po ustaniu sygnału.",
                on_click=_set_incident_status,
                args=(incident_key, "Zamknięty"),
                width="stretch",
            )
        st.text_area(
            "Notatka operatora",
            key=f"note-{incident_key}",
            placeholder="Wpisz wynik weryfikacji lub podjęte działanie…",
        )


def _show_incident_evidence(episode: ThreatEpisode) -> None:
    """Pokaż zagregowane cechy rekordów jako kontekst wykrycia."""
    evidence = summarize_episode_evidence(st.session_state.stream_events, episode)
    with st.container(border=True):
        st.markdown("#### Dowody z analizowanego ruchu")
        first_row = st.columns(3)
        first_row[0].metric("Protokół", evidence.protocol)
        first_row[1].metric("Usługa", evidence.service)
        first_row[2].metric("Flaga", evidence.flag)
        details = pd.DataFrame(
            {
                "Cecha": [
                    "Rekordy podejrzane",
                    "Mediana czasu połączenia",
                    "Mediana bajtów źródła",
                    "Mediana bajtów celu",
                    "Średnia liczba połączeń",
                    "Średni udział błędów SYN",
                ],
                "Wartość": [
                    str(evidence.suspicious_records),
                    _format_number(evidence.median_duration, " s"),
                    _format_number(evidence.median_source_bytes, " B"),
                    _format_number(evidence.median_destination_bytes, " B"),
                    _format_number(evidence.mean_connection_count),
                    _format_percentage(evidence.mean_syn_error_rate),
                ],
            }
        )
        st.dataframe(details, hide_index=True, width="stretch")
        st.info(
            "To zagregowany kontekst alarmów, a nie zawartość pakietów. "
            "Model podejmuje decyzję na podstawie pełnego zestawu cech KDD99."
        )
        st.markdown(
            "**Zalecenie:** "
            + RECOMMENDATIONS.get(
                episode.attack_class,
                "Zweryfikuj ruch i kontekst alarmu.",
            )
        )


def _show_history() -> None:
    """Pokaż filtrowalny rejestr wszystkich incydentów."""
    st.subheader("Rejestr incydentów")
    st.caption(
        "Status operatora jest niezależny od stanu detekcji i pozostaje zapisany "
        "podczas bieżącej sesji."
    )
    entries = _incident_entries()
    if not entries:
        st.info("Rejestr jest pusty. Scenariusz rozpoczął się od normalnego ruchu.")
        return

    filters = st.columns(2)
    available_classes = sorted({entry["episode"].attack_class for entry in entries})
    selected_classes = filters[0].multiselect(
        "Typ zagrożenia",
        available_classes,
        default=available_classes,
    )
    available_statuses = ["Aktywny", "Nowy", "Potwierdzony", "Zamknięty"]
    selected_statuses = filters[1].multiselect(
        "Status",
        available_statuses,
        default=available_statuses,
    )
    filtered = [
        entry
        for entry in entries
        if entry["episode"].attack_class in selected_classes
        and _incident_status(entry) in selected_statuses
    ]
    st.dataframe(
        pd.DataFrame([_incident_row(entry) for entry in reversed(filtered)]),
        hide_index=True,
        width="stretch",
    )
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


def _incident_entries() -> list[dict[str, object]]:
    """Zbuduj chronologiczną listę incydentów ze stabilnymi identyfikatorami."""
    entries: list[dict[str, object]] = []
    episodes = list(st.session_state.episode_history)
    for number, episode in enumerate(episodes, start=1):
        entries.append(_incident_entry(number, episode, active=False))
    active = st.session_state.active_episode
    if active is not None:
        entries.append(_incident_entry(len(entries) + 1, active, active=True))
    return entries


def _incident_entry(
    number: int,
    episode: ThreatEpisode,
    *,
    active: bool,
) -> dict[str, object]:
    """Zbuduj wewnętrzną reprezentację incydentu."""
    return {
        "ID": f"EP-{number:03d}",
        "id": f"EP-{number:03d}",
        "key": f"{episode.attack_class}-{episode.start_record}",
        "episode": episode,
        "active": active,
    }


def _incident_row(entry: dict[str, object]) -> dict[str, object]:
    """Zbuduj czytelny wiersz kolejki incydentów."""
    episode = entry["episode"]
    if not isinstance(episode, ThreatEpisode):
        raise TypeError("Wpis incydentu nie zawiera epizodu.")
    return {
        "ID": entry["id"],
        "Priorytet": PRIORITIES.get(episode.attack_class, "Średni"),
        "Zagrożenie": episode.attack_class,
        "Początek": _format_duration(episode.start_record),
        "Koniec": "trwa" if entry["active"] else _format_duration(episode.end_record),
        "Czas trwania": _episode_duration(episode),
        "Alarmy": episode.event_count,
        "Pewność": _format_confidence(episode.mean_confidence),
        "Status": _incident_status(entry),
    }


def _incident_status(entry: dict[str, object]) -> str:
    """Zwróć status operatora albo stan domyślny detekcji."""
    saved = st.session_state.incident_statuses.get(str(entry["key"]))
    if saved is not None:
        return str(saved)
    return "Aktywny" if entry["active"] else "Nowy"


def _set_incident_status(incident_key: str, status: str) -> None:
    """Zapisz decyzję operatora dotyczącą incydentu."""
    st.session_state.incident_statuses[incident_key] = status


def _incident_option(entry: dict[str, object]) -> str:
    """Sformatuj incydent do pola wyboru."""
    episode = entry["episode"]
    if not isinstance(episode, ThreatEpisode):
        return str(entry["id"])
    return (
        f"{entry['id']} · {episode.attack_class} · "
        f"{_format_duration(episode.start_record)} · {_incident_status(entry)}"
    )


def _highest_priority(entries: list[dict[str, object]]) -> str:
    """Zwróć najwyższy priorytet spośród niezamkniętych incydentów."""
    rank = {"Brak": 0, "Niski": 1, "Średni": 2, "Wysoki": 3, "Krytyczny": 4}
    priorities = [
        PRIORITIES.get(entry["episode"].attack_class, "Średni")
        for entry in entries
        if _incident_status(entry) != "Zamknięty"
    ]
    return max(priorities, key=rank.get, default="Brak")


def _episode_spans(minimum_time: float, maximum_time: float) -> pd.DataFrame:
    """Zbuduj przedziały incydentów widoczne na aktualnym wykresie."""
    rows: list[dict[str, object]] = []
    for entry in _incident_entries():
        episode = entry["episode"]
        if not isinstance(episode, ThreatEpisode):
            continue
        start = episode.start_record / SIMULATED_EVENTS_PER_SECOND
        end = episode.end_record / SIMULATED_EVENTS_PER_SECOND
        if end < minimum_time or start > maximum_time:
            continue
        rows.append(
            {
                "ID": entry["id"],
                "Zagrożenie": episode.attack_class,
                "Status": _incident_status(entry),
                "Początek": max(start, minimum_time),
                "Koniec": min(end, maximum_time),
            }
        )
    return pd.DataFrame(rows)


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


def _format_number(value: float | None, suffix: str = "") -> str:
    """Sformatuj wartość liczbową prezentowaną w szczegółach incydentu."""
    if value is None:
        return "brak danych"
    return f"{value:,.1f}{suffix}"


def _format_percentage(value: float | None) -> str:
    """Sformatuj udział dziesiętny jako procent."""
    if value is None:
        return "brak danych"
    return f"{value:.1%}"


def _apply_styles() -> None:
    """Nadaj dashboardowi spójny wygląd konsoli operacyjnej."""
    st.markdown(
        """
        <style>
        .stApp { background: #f6f8fb; }
        .block-container { max-width: 1480px; padding-top: 2rem; }
        .eyebrow {
            color: #475569;
            font-size: 0.72rem;
            font-weight: 750;
            letter-spacing: 0.14em;
            margin-bottom: -0.6rem;
        }
        [data-testid="stMetric"] {
            background: #ffffff;
            border: 1px solid #e2e8f0;
            border-radius: 0.8rem;
            padding: 0.85rem 1rem;
            box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
        }
        [data-testid="stVerticalBlockBorderWrapper"] {
            background: #ffffff;
            border-color: #e2e8f0;
            box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
        }
        .priority {
            border-radius: 999px;
            color: white;
            display: inline-block;
            font-size: 0.72rem;
            font-weight: 750;
            letter-spacing: 0.04em;
            padding: 0.25rem 0.65rem;
            text-transform: uppercase;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


if __name__ == "__main__":
    main()
