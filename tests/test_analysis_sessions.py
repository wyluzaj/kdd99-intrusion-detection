"""Testy wykonywania analiz w tle i publikowania ich stanu."""

from threading import Event
from time import monotonic, sleep

import pandas as pd
import pytest

from ids_kdd99.analysis_sessions import (
    AnalysisSessionManager,
    SessionBusyError,
    SessionFailedError,
    SessionNotFoundError,
    SessionStatus,
)
from ids_kdd99.test_modes import TestMode as Mode
from ids_kdd99.test_modes import TestSelection as Selection


def _selection(size: int = 3) -> Selection:
    """Utwórz mały wybór danych niezależny od plików KDD99."""
    return Selection(
        mode=Mode.FULL_TEST,
        dataset=pd.DataFrame({"value": range(size)}),
        source_start=1,
        source_end=size,
    )


def _wait_for_terminal(
    manager: AnalysisSessionManager,
    session_id: str,
    timeout: float = 2.0,
):
    """Poczekaj krótko na zakończenie zadania wykonywanego w wątku."""
    deadline = monotonic() + timeout
    while monotonic() < deadline:
        snapshot = manager.get(session_id)
        if snapshot.status in {SessionStatus.COMPLETED, SessionStatus.FAILED}:
            return snapshot
        sleep(0.01)
    raise AssertionError("Sesja nie zakończyła się w oczekiwanym czasie.")


def test_completes_session_and_publishes_result() -> None:
    """Zakończone zadanie powinno udostępnić status, postęp i wynik."""
    manager = AnalysisSessionManager()
    try:
        created = manager.create(
            _selection(),
            lambda progress: _successful_run(progress),
        )

        completed = _wait_for_terminal(manager, created.session_id)

        assert completed.status is SessionStatus.COMPLETED
        assert completed.progress_percent == 100.0
        assert completed.processed_records == 3
        assert completed.result_available
        assert manager.result(created.session_id) == {"result": "ok"}
    finally:
        manager.shutdown()


def test_rejects_second_session_while_first_is_running() -> None:
    """Jednocześnie może działać tylko jedna kosztowna analiza."""
    manager = AnalysisSessionManager()
    started = Event()
    release = Event()

    def blocking_run(_progress):
        started.set()
        release.wait(timeout=2)
        return {"result": "ok"}

    try:
        first = manager.create(_selection(), blocking_run)
        assert started.wait(timeout=1)

        with pytest.raises(SessionBusyError, match="aktywna"):
            manager.create(_selection(), blocking_run)

        release.set()
        assert (
            _wait_for_terminal(manager, first.session_id).status
            is SessionStatus.COMPLETED
        )
    finally:
        release.set()
        manager.shutdown()


def test_reports_progress_before_session_finishes() -> None:
    """Stan powinien pokazywać liczbę sklasyfikowanych rekordów w trakcie pracy."""
    manager = AnalysisSessionManager()
    progress_reported = Event()
    release = Event()

    def progressing_run(progress):
        progress("prediction", 1, 3)
        progress_reported.set()
        release.wait(timeout=2)
        return {"result": "ok"}

    try:
        created = manager.create(_selection(), progressing_run)
        assert progress_reported.wait(timeout=1)

        running = manager.get(created.session_id)

        assert running.status is SessionStatus.RUNNING
        assert running.stage == "prediction"
        assert running.processed_records == 1
        assert running.progress_percent == 30.0
    finally:
        release.set()
        manager.shutdown()


def test_hides_result_when_background_analysis_fails() -> None:
    """Wyjątek zadania powinien dać kontrolowany błąd bez wyniku częściowego."""
    manager = AnalysisSessionManager()

    def failing_run(_progress):
        raise RuntimeError("wewnętrzny szczegół")

    try:
        created = manager.create(_selection(), failing_run)
        failed = _wait_for_terminal(manager, created.session_id)

        assert failed.status is SessionStatus.FAILED
        assert failed.stage == "failed"
        assert failed.error == "Analiza nie powiodła się. Sprawdź logi backendu."
        assert not failed.result_available
        with pytest.raises(SessionFailedError):
            manager.result(created.session_id)
    finally:
        manager.shutdown()


def _successful_run(progress):
    """Zwróć wynik po zasymulowaniu obu etapów raportowania."""
    progress("prediction", 3, 3)
    progress("aggregation", 3, 3)
    return {"result": "ok"}


def test_prunes_oldest_finished_session_over_history_limit() -> None:
    """Historia powinna zachować najnowsze sesje i usunąć najstarszą."""
    manager = AnalysisSessionManager(max_history=2)
    try:
        session_ids = []
        for _ in range(3):
            created = manager.create(_selection(), _successful_run)
            _wait_for_terminal(manager, created.session_id)
            session_ids.append(created.session_id)

        with pytest.raises(SessionNotFoundError):
            manager.get(session_ids[0])
        assert [item.session_id for item in manager.list()] == session_ids[:0:-1]
    finally:
        manager.shutdown()


def test_rejects_non_positive_history_limit() -> None:
    """Pusta historia nie pozwoliłaby odczytać wyniku żadnej sesji."""
    with pytest.raises(ValueError, match="Limit historii"):
        AnalysisSessionManager(max_history=0)
