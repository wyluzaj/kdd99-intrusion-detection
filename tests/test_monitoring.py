"""Testy scenariusza monitoringu i epizodów zagrożeń."""

import pandas as pd
import pytest

from ids_kdd99.monitoring import (
    ThreatEpisode,
    ThreatSignal,
    advance_episode,
    analyze_batch,
    build_monitoring_scenario,
    build_threat_timeline,
    summarize_episode_evidence,
)


def test_builds_ordered_scenario_from_selected_classes() -> None:
    """Scenariusz powinien zachować kolejność i rozmiar faz."""
    dataset = pd.DataFrame(
        {
            "attack_class": ["Normal", "Normal", "DoS"],
            "value": [1, 2, 3],
        }
    )
    phases = (("Spokój", "Normal", 2), ("Atak", "DoS", 2))

    scenario = build_monitoring_scenario(dataset, phases, random_state=1)

    assert list(scenario["attack_class"]) == ["Normal", "Normal", "DoS", "DoS"]
    assert list(scenario.columns) == list(dataset.columns)


def test_recognizes_dominant_attack_above_threshold() -> None:
    """Partia z dużym udziałem alarmów powinna zwrócić sygnał ataku."""
    events = pd.DataFrame(
        {
            "predicted_class": ["Normal", "DoS", "DoS", "Probe"],
            "confidence": [0.9, 0.8, 1.0, 0.7],
        }
    )

    signal = analyze_batch(events, minimum_attack_share=0.5)

    assert signal.attack_class == "DoS"
    assert signal.attack_share == 0.75
    assert signal.alarm_count == 3
    assert signal.dominant_class_count == 2
    assert signal.confidence == pytest.approx(0.9)


def test_treats_sparse_alerts_as_normal_state() -> None:
    """Pojedynczy alarm poniżej progu nie powinien rozpoczynać epizodu."""
    events = pd.DataFrame(
        {
            "predicted_class": ["Normal", "Normal", "Normal", "Probe"],
            "confidence": [0.9, 0.9, 0.9, 0.6],
        }
    )

    signal = analyze_batch(events, minimum_attack_share=0.5)

    assert signal.attack_class is None
    assert signal.attack_share == 0.25
    assert signal.alarm_count == 1
    assert signal.dominant_class_count == 0


def test_builds_percentage_timeline_with_alarm_threshold() -> None:
    """Wykres powinien pokazywać procent ruchu i czas zamiast numeru partii."""
    events = pd.DataFrame(
        {
            "sequence_number": [1, 2, 3, 4],
            "predicted_class": ["Normal", "DoS", "Probe", "Probe"],
        }
    )

    timeline = build_threat_timeline(events, 2, 0.5, 0.25)

    assert list(timeline.index) == [0.5, 1.0]
    assert timeline.index.name == "Czas symulacji [s]"
    assert list(timeline["Natężenie alarmów (%)"]) == [50.0, 100.0]
    assert list(timeline["Próg alarmowy (%)"]) == [25.0, 25.0]


def test_summarizes_evidence_for_selected_episode() -> None:
    """Szczegóły powinny agregować tylko alarmy należące do epizodu."""
    events = pd.DataFrame(
        {
            "sequence_number": [1, 2, 3, 4],
            "predicted_class": ["Normal", "Probe", "Probe", "DoS"],
            "protocol_type": ["tcp", "tcp", "tcp", "udp"],
            "service": ["http", "private", "private", "domain_u"],
            "flag": ["SF", "S0", "S0", "REJ"],
            "duration": [0, 2, 4, 0],
            "src_bytes": [10, 100, 300, 0],
            "dst_bytes": [20, 50, 150, 0],
            "count": [1, 10, 20, 5],
            "serror_rate": [0.0, 0.6, 0.8, 0.1],
        }
    )
    episode = ThreatEpisode("Probe", 1, 3, 2, 1.8, 2)

    evidence = summarize_episode_evidence(events, episode)

    assert evidence.suspicious_records == 2
    assert evidence.protocol == "tcp"
    assert evidence.service == "private"
    assert evidence.flag == "S0"
    assert evidence.median_duration == 3.0
    assert evidence.median_source_bytes == 200.0
    assert evidence.mean_connection_count == 15.0
    assert evidence.mean_syn_error_rate == pytest.approx(0.7)


def test_opens_updates_and_closes_episode_after_two_normal_batches() -> None:
    """Epizod powinien przetrwać krótką przerwę i trafić do historii."""
    attack = ThreatSignal("DoS", 0.8, 8, 8, 0.9)
    normal = ThreatSignal(None, 0.0, 0, 0, None)

    active, history = advance_episode(None, [], attack, 1, 10)
    active, history = advance_episode(active, history, attack, 11, 20)
    active, history = advance_episode(active, history, normal, 21, 30)

    assert active is not None
    assert active.event_count == 16
    assert active.mean_confidence == pytest.approx(0.9)
    assert not history

    active, history = advance_episode(active, history, normal, 31, 40)

    assert active is None
    assert len(history) == 1
    assert history[0].end_record == 20


def test_switching_attack_class_closes_previous_episode() -> None:
    """Zmiana dominującego ataku powinna rozpocząć nowy epizod."""
    active = ThreatEpisode("Probe", 1, 10, 7, 6.3, 7)

    current, history = advance_episode(
        active,
        [],
        ThreatSignal("R2L", 0.6, 6, 6, 0.8),
        11,
        20,
    )

    assert history == [active]
    assert current is not None
    assert current.attack_class == "R2L"
