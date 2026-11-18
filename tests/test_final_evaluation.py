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


class _FixedPredictions:
    """Model testowy zwracający z góry ustalone predykcje."""

    def __init__(self, predictions: list[str]) -> None:
        self.predictions = predictions

    def fit(self, features: pd.DataFrame, target: pd.Series) -> "_FixedPredictions":
        return self

    def predict(self, features: pd.DataFrame) -> list[str]:
        return self.predictions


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
    per_type = evaluation.per_attack_type.set_index("attack_type")
    assert per_type.loc["known", "test_rows"] == 20
    assert per_type.loc["unseen", "test_rows"] == 5
    assert bool(per_type.loc["known", "in_training"])
    assert not bool(per_type.loc["unseen", "in_training"])
    assert per_type.loc["unseen", "train_rows"] == 0


def test_counts_records_of_each_attack_type() -> None:
    """Raport typów ataków powinien liczyć poprawne i pominięte rekordy."""
    target = pd.Series(["DoS", "DoS", "DoS", "Normal"])
    features = pd.DataFrame({"x": range(4)})

    evaluation = fit_and_evaluate(
        _FixedPredictions(["DoS", "Normal", "Normal", "Normal"]),
        features,
        target,
        features,
        target,
        training_attack_types=pd.Series(["neptune", "normal"]),
        test_attack_types=pd.Series(["neptune", "neptune", "apache2", "normal"]),
    )

    per_type = evaluation.per_attack_type.set_index("attack_type")
    assert per_type.loc["neptune", "correct_class"] == 1
    assert per_type.loc["neptune", "as_normal"] == 1
    assert per_type.loc["neptune", "recall"] == 0.5
    assert per_type.loc["apache2", "correct_class"] == 0
    assert per_type.loc["apache2", "most_common_pred"] == "Normal"
    assert not bool(per_type.loc["apache2", "in_training"])
    assert per_type.loc["normal", "train_rows"] == 1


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
    assert (tmp_path / "per_attack_type.csv").is_file()
    model_path = tmp_path / "random_forest.joblib"
    assert model_path.is_file()
    restored_pipeline = joblib.load(model_path)
    assert len(restored_pipeline.predict(features)) == len(features)
