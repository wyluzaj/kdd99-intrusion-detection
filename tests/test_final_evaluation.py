"""Testy treningu i zapisu wyników końcowego modelu."""

from pathlib import Path

import joblib
import pandas as pd

from ids_kdd99.final_evaluation import fit_and_evaluate, save_final_artifacts
from ids_kdd99.models import build_model_pipelines


def _make_dataset() -> tuple[pd.DataFrame, pd.Series]:
    """Utwórz mały zbiór zawierający wszystkie klasy."""
    labels = ["Normal", "DoS", "Probe", "R2L", "U2R"]
    features = pd.DataFrame(
        {
            "duration": list(range(25)),
            "protocol_type": ["tcp", "udp", "icmp", "tcp", "udp"] * 5,
            "service": ["http", "private", "eco_i", "ftp", "smtp"] * 5,
            "flag": ["SF", "S0", "REJ", "RSTO", "RSTR"] * 5,
        }
    )
    return features, pd.Series(labels * 5)


def test_calculates_global_class_and_confusion_metrics() -> None:
    """Ocena powinna obejmować trzy uzupełniające się widoki jakości."""
    features, target = _make_dataset()
    pipeline = build_model_pipelines(features.columns)["decision_tree"]

    evaluation = fit_and_evaluate(
        pipeline,
        features,
        target,
        features,
        target,
        training_attack_types=pd.Series(["known"] * len(target)),
        test_attack_types=pd.Series(["known"] * 20 + ["unseen"] * 5),
    )

    assert 0 <= evaluation.summary.loc[0, "accuracy"] <= 1
    assert set(evaluation.per_class["class"]) == {
        "Normal",
        "DoS",
        "Probe",
        "R2L",
        "U2R",
    }
    assert evaluation.confusion_matrix.shape == (5, 5)
    assert set(evaluation.attack_novelty["group"]) == {"known", "unseen"}


def test_saves_model_and_result_tables(tmp_path: Path) -> None:
    """Wszystkie artefakty powinny zostać zapisane w katalogu docelowym."""
    features, target = _make_dataset()
    pipeline = build_model_pipelines(features.columns)["decision_tree"]
    evaluation = fit_and_evaluate(
        pipeline,
        features,
        target,
        features,
        target,
    )

    save_final_artifacts(evaluation, pipeline, tmp_path)

    assert (tmp_path / "summary.csv").is_file()
    assert (tmp_path / "per_class.csv").is_file()
    assert (tmp_path / "confusion_matrix.csv").is_file()
    assert (tmp_path / "attack_novelty.csv").is_file()
    model_path = tmp_path / "random_forest.joblib"
    assert model_path.is_file()
    restored_pipeline = joblib.load(model_path)
    assert len(restored_pipeline.predict(features)) == len(features)
