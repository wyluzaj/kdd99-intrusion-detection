"""Testy dymne poleceń eksperymentów na małych plikach w formacie KDD."""

from pathlib import Path

import joblib
import pandas as pd
import pytest

from ids_kdd99 import cli, final_cli
from ids_kdd99.data import FEATURE_COLUMNS

ATTACK_TYPES = ("normal", "smurf", "portsweep", "guess_passwd", "buffer_overflow")


def _write_kdd_file(path: Path, first_duration: int = 0) -> Path:
    """Zapisz po sześć unikalnych rekordów każdej z pięciu klas."""
    rows = []
    for index in range(len(ATTACK_TYPES) * 6):
        row: dict[str, object] = dict.fromkeys(FEATURE_COLUMNS, 0)
        row["duration"] = first_duration + index
        row["protocol_type"] = ("tcp", "udp", "icmp")[index % 3]
        row["service"] = ("http", "domain_u", "private")[index % 3]
        row["flag"] = ("SF", "S0", "REJ")[index % 3]
        row["src_bytes"] = index % len(ATTACK_TYPES)
        row["attack_type"] = f"{ATTACK_TYPES[index % len(ATTACK_TYPES)]}."
        rows.append(row)
    pd.DataFrame(rows).to_csv(path, header=False, index=False)
    return path


def test_compare_command_saves_selected_model_results(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Porównanie powinno przyjąć dane z argumentów i wypisać ranking."""
    training = _write_kdd_file(tmp_path / "training")
    output = tmp_path / "comparison"
    monkeypatch.setattr(
        "sys.argv",
        [
            "kdd99-compare",
            "--training-data",
            str(training),
            "--output-directory",
            str(output),
            "--models",
            "decision_tree",
        ],
    )

    cli.main()

    printed = capsys.readouterr().out
    assert "Rekordy po czyszczeniu: 30" in printed
    assert "Modele: decision_tree" in printed
    summary = pd.read_csv(output / "model_summary.csv")
    assert summary["model"].tolist() == ["decision_tree"]
    assert (output / "manifest.json").is_file()


def test_compare_command_rejects_unknown_model(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Literówka w nazwie modelu powinna zatrzymać polecenie przed treningiem."""
    monkeypatch.setattr("sys.argv", ["kdd99-compare", "--models", "svm"])

    with pytest.raises(SystemExit) as error:
        cli.main()

    assert error.value.code == 2


def test_compare_command_reports_missing_data(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Brak pliku danych powinien być zgłoszony wprost."""
    monkeypatch.setattr(
        "sys.argv",
        ["kdd99-compare", "--training-data", str(tmp_path / "brak")],
    )

    with pytest.raises(FileNotFoundError, match="Nie znaleziono pliku danych"):
        cli.main()


def test_final_command_saves_model_and_tracked_report(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Ocena końcowa powinna zapisać model osobno od śledzonych wyników."""
    training = _write_kdd_file(tmp_path / "training")
    test = _write_kdd_file(tmp_path / "corrected", first_duration=1000)
    output = tmp_path / "final-model"
    report = tmp_path / "report"
    monkeypatch.setattr(
        "sys.argv",
        [
            "kdd99-evaluate-final",
            "--training-data",
            str(training),
            "--test-data",
            str(test),
            "--output-directory",
            str(output),
            "--report-directory",
            str(report),
        ],
    )

    final_cli.main()

    printed = capsys.readouterr().out
    assert "Rekordy treningowe po czyszczeniu: 30" in printed
    assert "Rekordy testowe po czyszczeniu: 30" in printed
    assert "Macierz pomyłek:" in printed
    model = joblib.load(output / "random_forest.joblib")
    assert set(model.classes_) == {"Normal", "DoS", "Probe", "R2L", "U2R"}
    assert (report / "summary.csv").is_file()
    assert (report / "manifest.json").is_file()
    assert not (report / "random_forest.joblib").exists()
