"""Logika scenariusza monitoringu i wykrywania epizodów zagrożeń."""

from __future__ import annotations

from dataclasses import dataclass, replace

import pandas as pd


@dataclass(frozen=True)
class ThreatSignal:
    """Podsumowanie technicznej partii predykcji."""

    attack_class: str | None
    attack_share: float
    alarm_count: int
    dominant_class_count: int
    confidence: float | None


@dataclass(frozen=True)
class ThreatEpisode:
    """Spójny okres, w którym model sygnalizował jedno zagrożenie."""

    attack_class: str
    start_record: int
    end_record: int
    event_count: int
    confidence_sum: float
    confidence_count: int

    @property
    def mean_confidence(self) -> float | None:
        """Zwróć średnią pewność predykcji w epizodzie."""
        if self.confidence_count == 0:
            return None
        return self.confidence_sum / self.confidence_count


@dataclass(frozen=True)
class EpisodeEvidence:
    """Zagregowane cechy rekordów tworzących jeden epizod."""

    suspicious_records: int
    protocol: str
    service: str
    flag: str
    median_duration: float | None
    median_source_bytes: float | None
    median_destination_bytes: float | None
    mean_connection_count: float | None
    mean_syn_error_rate: float | None


def analyze_batch(
    events: pd.DataFrame,
) -> ThreatSignal:
    """Podsumuj partię bez używania jej do podejmowania decyzji o wykryciu."""
    if events.empty:
        return ThreatSignal(None, 0.0, 0, 0, None)

    alarms = events.loc[events["predicted_class"] != "Normal"]
    attack_share = len(alarms) / len(events)
    if alarms.empty:
        return ThreatSignal(None, attack_share, len(alarms), 0, None)

    dominant_class = str(alarms["predicted_class"].value_counts().index[0])
    dominant = alarms.loc[alarms["predicted_class"] == dominant_class]
    confidence = None
    if "confidence" in dominant and dominant["confidence"].notna().any():
        confidence = float(dominant["confidence"].mean())
    return ThreatSignal(
        dominant_class,
        attack_share,
        len(alarms),
        len(dominant),
        confidence,
    )


def build_threat_timeline(
    events: pd.DataFrame,
    batch_size: int,
    interval_seconds: float,
    window: int = 500,
) -> pd.DataFrame:
    """Zbuduj informacyjny przebieg udziału wykryć w partiach technicznych."""
    if batch_size <= 0 or interval_seconds <= 0:
        raise ValueError("Rozmiar partii i interwał muszą być dodatnie.")
    if events.empty:
        return pd.DataFrame()

    recent = events.tail(window).copy()
    recent["batch"] = (recent["sequence_number"].astype(int) - 1) // batch_size
    recent["is_suspicious"] = recent["predicted_class"] != "Normal"
    suspicious_share = recent.groupby("batch")["is_suspicious"].mean() * 100
    timeline = pd.DataFrame(
        {
            "Natężenie alarmów (%)": suspicious_share,
        }
    )
    timeline.index = (timeline.index + 1) * interval_seconds
    timeline.index.name = "Czas symulacji [s]"
    return timeline


def summarize_episode_evidence(
    events: pd.DataFrame,
    episode: ThreatEpisode,
) -> EpisodeEvidence:
    """Podsumuj cechy alarmów należących do wskazanego epizodu."""
    required = {"sequence_number", "predicted_class"}
    missing = sorted(required - set(events.columns))
    if missing:
        columns = ", ".join(missing)
        raise ValueError(f"Brak kolumn wymaganych do analizy epizodu: {columns}.")

    selected = events.loc[
        events["sequence_number"].between(episode.start_record, episode.end_record)
        & (events["predicted_class"] == episode.attack_class)
    ]
    return EpisodeEvidence(
        suspicious_records=len(selected),
        protocol=_mode(selected, "protocol_type"),
        service=_mode(selected, "service"),
        flag=_mode(selected, "flag"),
        median_duration=_numeric_summary(selected, "duration", "median"),
        median_source_bytes=_numeric_summary(selected, "src_bytes", "median"),
        median_destination_bytes=_numeric_summary(selected, "dst_bytes", "median"),
        mean_connection_count=_numeric_summary(selected, "count", "mean"),
        mean_syn_error_rate=_numeric_summary(selected, "serror_rate", "mean"),
    )


def _mode(frame: pd.DataFrame, column: str) -> str:
    """Zwróć najczęstszą wartość tekstową albo oznaczenie braku danych."""
    if column not in frame or frame[column].dropna().empty:
        return "brak danych"
    return str(frame[column].mode().iloc[0])


def _numeric_summary(
    frame: pd.DataFrame,
    column: str,
    statistic: str,
) -> float | None:
    """Oblicz wskazaną statystykę liczbową z bezpieczną obsługą braków."""
    if column not in frame:
        return None
    values = pd.to_numeric(frame[column], errors="coerce").dropna()
    if values.empty:
        return None
    if statistic == "median":
        return float(values.median())
    if statistic == "mean":
        return float(values.mean())
    raise ValueError(f"Nieobsługiwana statystyka: {statistic}.")


def build_detection_episodes(
    events: pd.DataFrame,
) -> list[tuple[ThreatEpisode, int]]:
    """Połącz sąsiadujące wykrycia tej samej klasy w incydenty operatora.

    Każda predykcja inna niż ``Normal`` jest wykryciem. Rekord normalny albo
    zmiana klasy kończy bieżący incydent. Zwracany ``close_record`` oznacza
    pierwszy rekord, przy którym incydent nie jest już aktywny.
    """
    required = {"sequence_number", "predicted_class"}
    missing = sorted(required - set(events.columns))
    if missing:
        raise ValueError(
            "Brak kolumn wymaganych do budowania incydentów: "
            + ", ".join(missing)
            + "."
        )
    if events.empty:
        return []

    completed: list[tuple[ThreatEpisode, int]] = []
    active: ThreatEpisode | None = None

    for row in events.itertuples(index=False):
        record_number = int(row.sequence_number)
        attack_class = str(row.predicted_class)
        confidence = getattr(row, "confidence", None)
        has_confidence = confidence is not None and pd.notna(confidence)

        if attack_class == "Normal":
            if active is not None:
                completed.append((active, record_number))
                active = None
            continue

        if active is not None and (
            active.attack_class != attack_class
            or record_number != active.end_record + 1
        ):
            completed.append((active, record_number))
            active = None

        confidence_value = float(confidence) if has_confidence else 0.0
        confidence_count = int(has_confidence)
        if active is None:
            active = ThreatEpisode(
                attack_class=attack_class,
                start_record=record_number,
                end_record=record_number,
                event_count=1,
                confidence_sum=confidence_value,
                confidence_count=confidence_count,
            )
        else:
            active = replace(
                active,
                end_record=record_number,
                event_count=active.event_count + 1,
                confidence_sum=active.confidence_sum + confidence_value,
                confidence_count=active.confidence_count + confidence_count,
            )

    if active is not None:
        completed.append((active, int(events["sequence_number"].iloc[-1])))
    return completed
