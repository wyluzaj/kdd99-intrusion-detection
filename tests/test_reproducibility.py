"""Testy manifestów odtwarzalnych eksperymentów."""

import json
from pathlib import Path

import pytest

from ids_kdd99.reproducibility import (
    ExperimentMismatchError,
    build_experiment_metadata,
    sha256_file,
    validate_experiment_manifest,
    write_experiment_manifest,
)


def _metadata(input_path: Path, threshold: float = 0.25) -> dict[str, object]:
    """Utwórz minimalne metadane używane w testach."""
    return build_experiment_metadata(
        "test",
        input_files={"training": input_path},
        configuration={"threshold": threshold},
    )


def test_writes_manifest_with_input_and_output_hashes(tmp_path: Path) -> None:
    """Manifest powinien utrwalać tożsamość wejścia i wyniku."""
    input_path = tmp_path / "input.txt"
    input_path.write_text("dane", encoding="utf-8")
    output_path = tmp_path / "result.csv"
    output_path.write_text("metric\n1\n", encoding="utf-8")

    manifest_path = write_experiment_manifest(
        tmp_path,
        _metadata(input_path),
        output_files=("result.csv",),
    )
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    assert manifest["metadata"]["inputs"]["training"]["sha256"] == sha256_file(
        input_path
    )
    assert manifest["outputs"]["result.csv"]["sha256"] == sha256_file(output_path)


def test_rejects_resume_with_different_configuration(tmp_path: Path) -> None:
    """Wznowienie nie może łączyć wyników różnych konfiguracji."""
    input_path = tmp_path / "input.txt"
    input_path.write_text("dane", encoding="utf-8")
    write_experiment_manifest(
        tmp_path,
        _metadata(input_path),
        output_files=(),
    )

    with pytest.raises(ExperimentMismatchError, match="innej konfiguracji"):
        validate_experiment_manifest(tmp_path, _metadata(input_path, threshold=0.5))


def test_rejects_modified_output_file(tmp_path: Path) -> None:
    """Zmiana wyniku po zapisie manifestu powinna zostać wykryta."""
    input_path = tmp_path / "input.txt"
    input_path.write_text("dane", encoding="utf-8")
    output_path = tmp_path / "result.csv"
    output_path.write_text("metric\n1\n", encoding="utf-8")
    metadata = _metadata(input_path)
    write_experiment_manifest(
        tmp_path,
        metadata,
        output_files=("result.csv",),
    )
    output_path.write_text("metric\n2\n", encoding="utf-8")

    with pytest.raises(ExperimentMismatchError, match="result.csv"):
        validate_experiment_manifest(tmp_path, metadata)


def test_writes_strict_json_for_non_finite_configuration_values(
    tmp_path: Path,
) -> None:
    """Manifest powinien być zgodny ze standardem JSON także dla wartości NaN."""
    input_path = tmp_path / "input.txt"
    input_path.write_text("dane", encoding="utf-8")
    metadata = build_experiment_metadata(
        "test",
        input_files={"training": input_path},
        configuration={"missing_value": float("nan")},
    )

    manifest_path = write_experiment_manifest(tmp_path, metadata, output_files=())
    serialized = manifest_path.read_text(encoding="utf-8")
    manifest = json.loads(
        serialized,
        parse_constant=lambda value: pytest.fail(f"Niedozwolona stała: {value}"),
    )

    assert manifest["metadata"]["configuration"]["missing_value"] == "NaN"
