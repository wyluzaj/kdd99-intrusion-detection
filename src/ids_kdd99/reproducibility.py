"""Metadane zapewniające odtwarzalność eksperymentów."""

from __future__ import annotations

import hashlib
import json
import math
import platform
import subprocess
from datetime import UTC, datetime
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from typing import Any

MANIFEST_FILENAME = "manifest.json"
TRACKED_PACKAGES = (
    "joblib",
    "numpy",
    "pandas",
    "scikit-learn",
    "scipy",
)


class ExperimentMismatchError(ValueError):
    """Błąd oznaczający próbę połączenia wyników różnych eksperymentów."""


def sha256_file(path: str | Path) -> str:
    """Oblicz sumę SHA-256 pliku bez wczytywania go w całości do pamięci."""
    digest = hashlib.sha256()
    with Path(path).open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest().upper()


def describe_input_file(path: str | Path) -> dict[str, object]:
    """Opisz plik wejściowy za pomocą ścieżki, rozmiaru i sumy kontrolnej."""
    source = Path(path)
    return {
        "path": source.as_posix(),
        "size_bytes": source.stat().st_size,
        "sha256": sha256_file(source),
    }


def runtime_metadata() -> dict[str, object]:
    """Zwróć wersje środowiska wpływające na wyniki eksperymentu."""
    packages: dict[str, str] = {}
    for package in TRACKED_PACKAGES:
        try:
            packages[package] = version(package)
        except PackageNotFoundError:
            packages[package] = "not-installed"
    return {
        "python": platform.python_version(),
        "python_implementation": platform.python_implementation(),
        "platform": platform.platform(),
        "packages": packages,
    }


def current_git_commit() -> str | None:
    """Odczytaj commit kodu użytego do uruchomienia eksperymentu."""
    try:
        result = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            check=True,
            capture_output=True,
            text=True,
        )
    except (FileNotFoundError, subprocess.CalledProcessError):
        return None
    return result.stdout.strip() or None


def build_experiment_metadata(
    name: str,
    *,
    input_files: dict[str, str | Path],
    configuration: dict[str, Any],
) -> dict[str, object]:
    """Zbuduj stabilny opis danych, kodu, środowiska i konfiguracji."""
    return {
        "schema_version": 1,
        "experiment": name,
        "git_commit": current_git_commit(),
        "runtime": runtime_metadata(),
        "inputs": {key: describe_input_file(path) for key, path in input_files.items()},
        "configuration": _to_json_value(configuration),
    }


def metadata_fingerprint(metadata: dict[str, object]) -> str:
    """Oblicz jednoznaczny skrót stabilnych metadanych eksperymentu."""
    serialized = json.dumps(
        metadata,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")
    return hashlib.sha256(serialized).hexdigest().upper()


def write_experiment_manifest(
    output_directory: str | Path,
    metadata: dict[str, object],
    *,
    output_files: tuple[str, ...],
) -> Path:
    """Zapisz manifest wraz z sumami kontrolnymi plików wynikowych."""
    destination = Path(output_directory)
    destination.mkdir(parents=True, exist_ok=True)
    outputs = {}
    for filename in output_files:
        output_path = destination / filename
        if output_path.is_file():
            outputs[filename] = {
                "size_bytes": output_path.stat().st_size,
                "sha256": sha256_file(output_path),
            }
    manifest = {
        "created_at_utc": datetime.now(UTC).isoformat(),
        "fingerprint": metadata_fingerprint(metadata),
        "metadata": metadata,
        "outputs": outputs,
    }
    manifest_path = destination / MANIFEST_FILENAME
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    return manifest_path


def validate_experiment_manifest(
    output_directory: str | Path,
    metadata: dict[str, object],
) -> None:
    """Sprawdź zgodność zapisanych wyników z bieżącym eksperymentem."""
    manifest_path = Path(output_directory) / MANIFEST_FILENAME
    if not manifest_path.is_file():
        raise ExperimentMismatchError(
            "Istnieją wyniki bez manifestu. Uruchom eksperyment z opcją --restart."
        )
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    expected = metadata_fingerprint(metadata)
    if manifest.get("fingerprint") != expected:
        raise ExperimentMismatchError(
            "Zapisane wyniki pochodzą z innej konfiguracji, wersji kodu "
            "lub danych. Uruchom eksperyment z opcją --restart."
        )
    for filename, description in manifest.get("outputs", {}).items():
        output_path = manifest_path.parent / filename
        if not output_path.is_file() or sha256_file(output_path) != description.get(
            "sha256"
        ):
            raise ExperimentMismatchError(
                f"Plik wynikowy {filename} nie jest zgodny z manifestem."
            )


def _to_json_value(value: Any) -> Any:
    """Zamień konfigurację bibliotek na stabilne wartości JSON."""
    if isinstance(value, float):
        if math.isnan(value):
            return "NaN"
        if math.isinf(value):
            return "Infinity" if value > 0 else "-Infinity"
        return value
    if value is None or isinstance(value, str | int | bool):
        return value
    if isinstance(value, Path):
        return value.as_posix()
    if isinstance(value, dict):
        return {
            str(key): _to_json_value(item)
            for key, item in sorted(value.items(), key=lambda pair: str(pair[0]))
        }
    if isinstance(value, list | tuple | set):
        return [_to_json_value(item) for item in value]
    return repr(value)
