"""Wykonywanie jednej lokalnej sesji analizy poza wątkiem żądania HTTP."""

import logging
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum
from threading import Lock
from typing import Any, Protocol
from uuid import uuid4

from ids_kdd99.demo import ProgressCallback
from ids_kdd99.test_modes import TestSelection

LOGGER = logging.getLogger(__name__)


class SessionStatus(StrEnum):
    """Stan wykonania zadania analitycznego."""

    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class SessionRunner(Protocol):
    """Funkcja wykonująca analizę i raportująca jej postęp."""

    def __call__(self, progress_callback: ProgressCallback) -> dict[str, Any]:
        """Zwróć kompletny wynik analizy."""


class SessionNotFoundError(LookupError):
    """Żądana sesja nie istnieje lub została usunięta z pamięci."""


class SessionBusyError(RuntimeError):
    """Inna sesja jest w trakcie wykonywania."""


class SessionResultNotReadyError(RuntimeError):
    """Wynik sesji nie jest jeszcze dostępny."""


class SessionFailedError(RuntimeError):
    """Sesja zakończyła się błędem i nie ma poprawnego wyniku."""


@dataclass(frozen=True)
class SessionSnapshot:
    """Niemutowalny publiczny obraz bieżącego stanu sesji."""

    session_id: str
    mode: str
    seed: int | None
    source_start: int | None
    source_end: int | None
    status: SessionStatus
    stage: str
    progress_percent: float
    processed_records: int
    total_records: int
    created_at: datetime
    started_at: datetime | None
    completed_at: datetime | None
    error: str | None
    result_available: bool


@dataclass
class _SessionState:
    """Wewnętrzny mutowalny stan chroniony blokadą menedżera."""

    session_id: str
    mode: str
    seed: int | None
    source_start: int | None
    source_end: int | None
    status: SessionStatus
    stage: str
    progress_percent: float
    processed_records: int
    total_records: int
    created_at: datetime
    started_at: datetime | None = None
    completed_at: datetime | None = None
    error: str | None = None
    result: dict[str, Any] | None = None


class AnalysisSessionManager:
    """Uruchamiaj pojedyncze analizy i przechowuj ograniczoną historię."""

    def __init__(self, max_history: int = 10) -> None:
        if max_history <= 0:
            raise ValueError("Limit historii sesji musi być dodatni.")
        self._max_history = max_history
        self._sessions: OrderedDict[str, _SessionState] = OrderedDict()
        self._lock = Lock()
        self._executor = ThreadPoolExecutor(
            max_workers=1,
            thread_name_prefix="ids-analysis",
        )

    def create(
        self,
        selection: TestSelection,
        runner: SessionRunner,
    ) -> SessionSnapshot:
        """Zarejestruj sesję i rozpocznij analizę w tle."""
        with self._lock:
            if any(
                state.status in {SessionStatus.QUEUED, SessionStatus.RUNNING}
                for state in self._sessions.values()
            ):
                raise SessionBusyError("Inna sesja analizy jest już aktywna.")
            self._prune_history()
            session_id = str(uuid4())
            state = _SessionState(
                session_id=session_id,
                mode=selection.mode.value,
                seed=selection.seed,
                source_start=selection.source_start,
                source_end=selection.source_end,
                status=SessionStatus.QUEUED,
                stage="queued",
                progress_percent=0.0,
                processed_records=0,
                total_records=len(selection.dataset),
                created_at=datetime.now(UTC),
            )
            self._sessions[session_id] = state
            snapshot = _snapshot(state)
        self._executor.submit(self._run, session_id, runner)
        return snapshot

    def get(self, session_id: str) -> SessionSnapshot:
        """Pobierz bieżący stan wskazanej sesji."""
        with self._lock:
            state = self._sessions.get(session_id)
            if state is None:
                raise SessionNotFoundError(session_id)
            return _snapshot(state)

    def list(self) -> list[SessionSnapshot]:
        """Zwróć sesje od najnowszej do najstarszej."""
        with self._lock:
            return [_snapshot(state) for state in reversed(self._sessions.values())]

    def result(self, session_id: str) -> dict[str, Any]:
        """Zwróć wynik wyłącznie po prawidłowym zakończeniu sesji."""
        with self._lock:
            state = self._sessions.get(session_id)
            if state is None:
                raise SessionNotFoundError(session_id)
            if state.status is SessionStatus.FAILED:
                raise SessionFailedError(session_id)
            if state.status is not SessionStatus.COMPLETED or state.result is None:
                raise SessionResultNotReadyError(session_id)
            return state.result

    def shutdown(self) -> None:
        """Zatrzymaj przyjmowanie zadań podczas zamykania API."""
        self._executor.shutdown(wait=False, cancel_futures=True)

    def _run(self, session_id: str, runner: SessionRunner) -> None:
        """Wykonaj analizę i bezpiecznie opublikuj rezultat albo błąd."""
        with self._lock:
            state = self._sessions[session_id]
            state.status = SessionStatus.RUNNING
            state.stage = "preparing"
            state.started_at = datetime.now(UTC)
        try:
            result = runner(
                lambda stage, processed, total: self._update_progress(
                    session_id,
                    stage,
                    processed,
                    total,
                )
            )
        except Exception:  # noqa: BLE001 - granica zadania zapisuje kontrolowany błąd
            LOGGER.exception("Sesja analizy %s zakończyła się błędem.", session_id)
            with self._lock:
                state = self._sessions[session_id]
                state.status = SessionStatus.FAILED
                state.stage = "failed"
                state.completed_at = datetime.now(UTC)
                state.error = "Analiza nie powiodła się. Sprawdź logi backendu."
            return
        with self._lock:
            state = self._sessions[session_id]
            state.status = SessionStatus.COMPLETED
            state.stage = "completed"
            state.progress_percent = 100.0
            state.processed_records = state.total_records
            state.completed_at = datetime.now(UTC)
            state.result = result

    def _update_progress(
        self,
        session_id: str,
        stage: str,
        processed: int,
        total: int,
    ) -> None:
        """Przelicz postęp predykcji na stabilny procent całego zadania."""
        with self._lock:
            state = self._sessions[session_id]
            state.stage = stage
            state.processed_records = min(max(processed, 0), state.total_records)
            if stage == "prediction" and total > 0:
                state.progress_percent = round(
                    min(max(processed / total, 0.0), 1.0) * 90,
                    1,
                )
            elif stage == "aggregation":
                state.progress_percent = 95.0

    def _prune_history(self) -> None:
        """Usuń najstarsze zakończone wpisy ponad ustalony limit."""
        while len(self._sessions) >= self._max_history:
            removable_id = next(
                (
                    session_id
                    for session_id, state in self._sessions.items()
                    if state.status in {SessionStatus.COMPLETED, SessionStatus.FAILED}
                ),
                None,
            )
            if removable_id is None:
                raise SessionBusyError("Brak miejsca na kolejną aktywną sesję.")
            del self._sessions[removable_id]


def _snapshot(state: _SessionState) -> SessionSnapshot:
    """Skopiuj chroniony stan do obiektu bez możliwości modyfikacji."""
    return SessionSnapshot(
        session_id=state.session_id,
        mode=state.mode,
        seed=state.seed,
        source_start=state.source_start,
        source_end=state.source_end,
        status=state.status,
        stage=state.stage,
        progress_percent=state.progress_percent,
        processed_records=state.processed_records,
        total_records=state.total_records,
        created_at=state.created_at,
        started_at=state.started_at,
        completed_at=state.completed_at,
        error=state.error,
        result_available=state.result is not None,
    )
