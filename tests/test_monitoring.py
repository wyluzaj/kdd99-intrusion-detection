"""Testy scenariusza monitoringu i epizodów zagrożeń."""

import pandas as pd
import pytest

from ids_kdd99.monitoring import (
    ThreatEpisode,
    analyze_batch,
    build_detection_episodes,
    build_threat_timeline,
    summarize_episode_evidence,
)


def test_summarizes_dominant_attack_without_detection_threshold() -> None:
    """Partia służy wyłącznie do podsumowania indywidualnych wykryć."""
    events = pd.DataFrame(
        {
            "predicted_class": ["Normal", "DoS", "DoS", "Probe"],
            "confidence": [0.9, 0.8, 1.0, 0.7],
        }
    )

    signal = analyze_batch(events)

    assert signal.attack_class == "DoS"
    assert signal.attack_share == 0.75
    assert signal.alarm_count == 3
    assert signal.dominant_class_count == 2
    assert signal.confidence == pytest.approx(0.9)


def test_preserves_single_detection_in_batch_summary() -> None:
    """Pojedyncze wykrycie nie może zostać odrzucone z powodu udziału w partii."""
    events = pd.DataFrame(
        {
            "predicted_class": ["Normal", "Normal", "Normal", "Probe"],
            "confidence": [0.9, 0.9, 0.9, 0.6],
        }
    )

    signal = analyze_batch(events)

    assert signal.attack_class == "Probe"
    assert signal.attack_share == 0.25
    assert signal.alarm_count == 1
    assert signal.dominant_class_count == 1
    assert signal.confidence == pytest.approx(0.6)


def test_builds_informational_percentage_timeline_without_threshold() -> None:
    """Agregacja wykresu nie może wprowadzać progu decyzyjnego."""
    events = pd.DataFrame(
        {
            "sequence_number": [1, 2, 3, 4],
            "predicted_class": ["Normal", "DoS", "Probe", "Probe"],
        }
    )

    timeline = build_threat_timeline(events, 2, 0.5)

    assert list(timeline.index) == [0.5, 1.0]
    assert timeline.index.name == "Czas symulacji [s]"
    assert list(timeline["Natężenie alarmów (%)"]) == [50.0, 100.0]
    assert list(timeline.columns) == ["Natężenie alarmów (%)"]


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


def test_builds_incidents_from_each_individual_detection() -> None:
    """Normalny rekord i zmiana klasy powinny rozdzielać incydenty."""
    events = pd.DataFrame(
        {
            "sequence_number": [1, 2, 3, 4, 5, 6, 7],
            "predicted_class": [
                "Normal",
                "U2R",
                "Normal",
                "DoS",
                "DoS",
                "Probe",
                "Normal",
            ],
            "confidence": [0.99, 0.71, 0.98, 0.8, 0.9, 0.75, 0.99],
        }
    )

    episodes = build_detection_episodes(events)

    ranges = [
        (item.attack_class, item.start_record, item.end_record)
        for item, _ in episodes
    ]
    assert ranges == [
        ("U2R", 2, 2),
        ("DoS", 4, 5),
        ("Probe", 6, 6),
    ]
    assert [close_record for _, close_record in episodes] == [3, 6, 7]
    assert episodes[0][0].event_count == 1
    assert episodes[0][0].mean_confidence == pytest.approx(0.71)


def test_keeps_final_single_detection_as_incident() -> None:
    """Atak w ostatnim rekordzie również musi utworzyć incydent."""
    events = pd.DataFrame(
        {
            "sequence_number": [1, 2],
            "predicted_class": ["Normal", "R2L"],
            "confidence": [0.99, 0.63],
        }
    )

    episodes = build_detection_episodes(events)

    assert len(episodes) == 1
    assert episodes[0][0].attack_class == "R2L"
    assert episodes[0][0].start_record == 2
    assert episodes[0][1] == 2
