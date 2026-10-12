"""Testy wczytywania danych KDD Cup 1999."""

from pathlib import Path

import pytest

from ids_kdd99.data import (
    ATTACK_CLASS_COLUMN,
    FEATURE_COLUMNS,
    TARGET_COLUMN,
    DatasetFormatError,
    load_kdd_dataset,
)


def _build_row(label: str) -> str:
    """Utwórz minimalny poprawny rekord zgodny ze schematem KDD."""
    values: list[str | int] = [0] * len(FEATURE_COLUMNS)
    values[FEATURE_COLUMNS.index("protocol_type")] = "tcp"
    values[FEATURE_COLUMNS.index("service")] = "http"
    values[FEATURE_COLUMNS.index("flag")] = "SF"
    return ",".join(str(value) for value in (*values, label))


def test_loads_records_and_maps_attack_classes(tmp_path: Path) -> None:
    """Loader powinien normalizować etykiety i przypisywać klasy ataków."""
    dataset_path = tmp_path / "sample.data"
    dataset_path.write_text(
        f"{_build_row('normal.')}\n{_build_row('neptune.')}\n",
        encoding="utf-8",
    )

    frame = load_kdd_dataset(dataset_path)

    assert frame.shape == (2, len(FEATURE_COLUMNS) + 2)
    assert frame[TARGET_COLUMN].tolist() == ["normal", "neptune"]
    assert frame[ATTACK_CLASS_COLUMN].tolist() == ["Normal", "DoS"]


def test_rejects_unknown_attack_label(tmp_path: Path) -> None:
    """Loader powinien zgłaszać nieznane etykiety zamiast je pomijać."""
    dataset_path = tmp_path / "unknown.data"
    dataset_path.write_text(_build_row("new_attack."), encoding="utf-8")

    with pytest.raises(DatasetFormatError, match="new_attack"):
        load_kdd_dataset(dataset_path)


def test_rejects_wrong_number_of_columns(tmp_path: Path) -> None:
    """Loader powinien odrzucać rekordy o błędnym schemacie."""
    dataset_path = tmp_path / "invalid.data"
    dataset_path.write_text("1,2,normal.\n", encoding="utf-8")

    with pytest.raises(DatasetFormatError, match="liczba kolumn"):
        load_kdd_dataset(dataset_path)


def test_reports_missing_file(tmp_path: Path) -> None:
    """Loader powinien jasno informować o braku pliku."""
    with pytest.raises(FileNotFoundError, match="Nie znaleziono"):
        load_kdd_dataset(tmp_path / "missing.data")
