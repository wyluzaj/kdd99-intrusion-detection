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
    event_count: int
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
        return ThreatSignal(None, 0.0, 0, None)

    alarms = events.loc[events["predicted_class"] != "Normal"]
    attack_share = len(alarms) / len(events)
    if alarms.empty or attack_share < minimum_attack_share:
        return ThreatSignal(None, attack_share, len(alarms), None)

    dominant_class = str(alarms["predicted_class"].value_counts().index[0])
    dominant = alarms.loc[alarms["predicted_class"] == dominant_class]
    confidence = None
    if "confidence" in dominant and dominant["confidence"].notna().any():
        confidence = float(dominant["confidence"].mean())
    return ThreatSignal(
        dominant_class,
        attack_share,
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
    """Zbuduj procentowy przebieg ruchu normalnego i podejrzanego."""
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
            "Ruch normalny (%)": 100 - suspicious_share,
            "Ruch podejrzany (%)": suspicious_share,
            "Próg alarmowy (%)": threshold * 100,
        }
    )
    timeline.index = (timeline.index + 1) * interval_seconds
    timeline.index.name = "Czas symulacji [s]"
    return timeline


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
        signal.confidence * signal.event_count if signal.confidence else 0.0
    )
    confidence_count = signal.event_count if signal.confidence is not None else 0
    if active is None:
        return (
            ThreatEpisode(
                attack_class=signal.attack_class,
                start_record=batch_start,
                end_record=batch_end,
                event_count=signal.event_count,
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
                event_count=signal.event_count,
                confidence_sum=confidence_sum,
                confidence_count=confidence_count,
            ),
            updated_history,
        )

    return (
        replace(
            active,
            end_record=batch_end,
            event_count=active.event_count + signal.event_count,
            confidence_sum=active.confidence_sum + confidence_sum,
            confidence_count=active.confidence_count + confidence_count,
            normal_batches=0,
        ),
        updated_history,
    )
