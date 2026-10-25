"""Logika scenariusza monitoringu i wykrywania epizodów zagrożeń."""

from __future__ import annotations

from dataclasses import dataclass, replace

import pandas as pd

SCENARIO_PHASES = (
    ("Normalny ruch początkowy", "Normal", 800),
    ("Skanowanie sieci", "Probe", 500),
    ("Powrót do normalnego ruchu", "Normal", 400),
    ("Atak odmowy usługi", "DoS", 1200),
    ("Stabilizacja ruchu", "Normal", 400),
    ("Próba zdalnego dostępu", "R2L", 600),
    ("Ruch po incydencie", "Normal", 400),
    ("Eskalacja uprawnień", "U2R", 200),
    ("Końcowy ruch normalny", "Normal", 400),
)


@dataclass(frozen=True)
class ThreatSignal:
    """Wynik analizy jednej partii predykcji."""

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
    normal_batches: int = 0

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


def build_monitoring_scenario(
    dataset: pd.DataFrame,
    phases: tuple[tuple[str, str, int], ...] = SCENARIO_PHASES,
    random_state: int = 42,
) -> pd.DataFrame:
    """Ułóż rzeczywiste rekordy KDD w czytelny scenariusz demonstracyjny."""
    frames: list[pd.DataFrame] = []
    for phase_number, (_, attack_class, size) in enumerate(phases):
        candidates = dataset.loc[dataset["attack_class"] == attack_class]
        if candidates.empty:
            raise ValueError(f"Brak rekordów klasy {attack_class} dla scenariusza.")
        phase = candidates.sample(
            n=size,
            replace=len(candidates) < size,
            random_state=random_state + phase_number,
        ).copy()
        frames.append(phase)
    return pd.concat(frames, ignore_index=True)


def analyze_batch(
    events: pd.DataFrame,
    minimum_attack_share: float = 0.25,
) -> ThreatSignal:
    """Oceń, czy w partii dominuje sygnał określonego ataku."""
    if not 0 < minimum_attack_share <= 1:
        raise ValueError("Próg udziału ataków musi należeć do przedziału (0, 1].")
    if events.empty:
        return ThreatSignal(None, 0.0, 0, 0, None)

    alarms = events.loc[events["predicted_class"] != "Normal"]
    attack_share = len(alarms) / len(events)
    if alarms.empty or attack_share < minimum_attack_share:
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
    threshold: float,
    window: int = 500,
) -> pd.DataFrame:
    """Zbuduj przebieg natężenia alarmów i stałego progu alarmowego."""
    if batch_size <= 0 or interval_seconds <= 0:
        raise ValueError("Rozmiar partii i interwał muszą być dodatnie.")
    if not 0 < threshold <= 1:
        raise ValueError("Próg alarmowy musi należeć do przedziału (0, 1].")
    if events.empty:
        return pd.DataFrame()

    recent = events.tail(window).copy()
    recent["batch"] = (recent["sequence_number"].astype(int) - 1) // batch_size
    recent["is_suspicious"] = recent["predicted_class"] != "Normal"
    suspicious_share = recent.groupby("batch")["is_suspicious"].mean() * 100
    timeline = pd.DataFrame(
        {
            "Natężenie alarmów (%)": suspicious_share,
            "Próg alarmowy (%)": threshold * 100,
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


def advance_episode(
    active: ThreatEpisode | None,
    history: list[ThreatEpisode],
    signal: ThreatSignal,
    batch_start: int,
    batch_end: int,
    normal_batches_to_close: int = 2,
) -> tuple[ThreatEpisode | None, list[ThreatEpisode]]:
    """Zaktualizuj aktywny epizod i historię na podstawie nowego sygnału."""
    if normal_batches_to_close <= 0:
        raise ValueError("Liczba partii kończących epizod musi być dodatnia.")
    updated_history = list(history)

    if signal.attack_class is None:
        if active is None:
            return None, updated_history
        normal_batches = active.normal_batches + 1
        if normal_batches < normal_batches_to_close:
            return replace(active, normal_batches=normal_batches), updated_history
        updated_history.append(active)
        return None, updated_history

    confidence_sum = (
        signal.confidence * signal.dominant_class_count if signal.confidence else 0.0
    )
    confidence_count = (
        signal.dominant_class_count if signal.confidence is not None else 0
    )
    if active is None:
        return (
            ThreatEpisode(
                attack_class=signal.attack_class,
                start_record=batch_start,
                end_record=batch_end,
                event_count=signal.dominant_class_count,
                confidence_sum=confidence_sum,
                confidence_count=confidence_count,
            ),
            updated_history,
        )

    if active.attack_class != signal.attack_class:
        updated_history.append(active)
        return (
            ThreatEpisode(
                attack_class=signal.attack_class,
                start_record=batch_start,
                end_record=batch_end,
                event_count=signal.dominant_class_count,
                confidence_sum=confidence_sum,
                confidence_count=confidence_count,
            ),
            updated_history,
        )

    return (
        replace(
            active,
            end_record=batch_end,
            event_count=active.event_count + signal.dominant_class_count,
            confidence_sum=active.confidence_sum + confidence_sum,
            confidence_count=active.confidence_count + confidence_count,
            normal_batches=0,
        ),
        updated_history,
    )
