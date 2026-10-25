"""Testy wykonania i zapisu eksperymentu."""

from pathlib import Path

import pandas as pd
import pytest

from ids_kdd99.evaluation import evaluate_models, save_results, summarize_results
from ids_kdd99.models import build_model_pipelines
from ids_kdd99.reproducibility import ExperimentMismatchError


def _make_multiclass_sample() -> tuple[pd.DataFrame, pd.Series]:
    """Utwórz próbkę wystarczającą do pięciokrotnej stratyfikacji."""
    labels = ["Normal", "DoS", "Probe", "R2L", "U2R"]
    features = pd.DataFrame(
        {
            "duration": list(range(50)),
            "protocol_type": ["tcp", "udp"] * 25,
            "service": ["http", "private"] * 25,
            "flag": ["SF", "S0"] * 25,
        }
    )
    target = pd.Series(labels * 10)
    return features, target


def test_evaluates_model_and_builds_ranking(tmp_path: Path) -> None:
    """Runner powinien zwrócić pięć foldów i ranking modelu."""
    features, target = _make_multiclass_sample()
    tree = build_model_pipelines(features.columns)["decision_tree"]

    fold_results, summary = evaluate_models(
        {"decision_tree": tree},
        features,
        target,
        output_directory=tmp_path,
    )

    assert len(fold_results) == 5
    assert summary.loc[0, "rank"] == 1
    assert summary.loc[0, "model"] == "decision_tree"
    assert (tmp_path / "fold_results.csv").is_file()
    assert (tmp_path / "model_summary.csv").is_file()


def test_saves_results_without_dataframe_index(tmp_path: Path) -> None:
    """Pliki CSV nie powinny zawierać technicznego indeksu pandas."""
    folds = pd.DataFrame({"model": ["example"], "fold": [1]})
    summary = pd.DataFrame({"rank": [1], "model": ["example"]})

    save_results(folds, summary, tmp_path)

    saved_folds = pd.read_csv(tmp_path / "fold_results.csv")
    saved_summary = pd.read_csv(tmp_path / "model_summary.csv")
    assert list(saved_folds.columns) == ["model", "fold"]
    assert list(saved_summary.columns) == ["rank", "model"]


def test_resumes_without_duplicating_completed_model(tmp_path: Path) -> None:
    """Wznowienie nie powinno ponownie liczyć ani duplikować modelu."""
    features, target = _make_multiclass_sample()
    tree = build_model_pipelines(features.columns)["decision_tree"]
    pipelines = {"decision_tree": tree}

    first_folds, _ = evaluate_models(
        pipelines,
        features,
        target,
        output_directory=tmp_path,
    )
    resumed_folds, _ = evaluate_models(
        pipelines,
        features,
        target,
        output_directory=tmp_path,
    )

    assert len(first_folds) == 5
    assert len(resumed_folds) == 5


def test_resumes_partially_completed_model(tmp_path: Path) -> None:
    """Wznowienie powinno zachować gotowe foldy i obliczyć brakujące."""
    features, target = _make_multiclass_sample()
    tree = build_model_pipelines(features.columns)["decision_tree"]
    pipelines = {"decision_tree": tree}
    complete_folds, _ = evaluate_models(pipelines, features, target)
    partial_folds = complete_folds.iloc[:2].copy()
    save_results(partial_folds, summarize_results(partial_folds), tmp_path)

    resumed_folds, _ = evaluate_models(
        pipelines,
        features,
        target,
        output_directory=tmp_path,
    )

    assert len(resumed_folds) == 5
    assert set(resumed_folds["fold"]) == {1, 2, 3, 4, 5}


def test_rejects_resume_for_different_experiment(tmp_path: Path) -> None:
    """Runner nie powinien wykorzystywać wyników innej konfiguracji."""
    features, target = _make_multiclass_sample()
    tree = build_model_pipelines(features.columns)["decision_tree"]
    pipelines = {"decision_tree": tree}
    evaluate_models(
        pipelines,
        features,
        target,
        output_directory=tmp_path,
        experiment_metadata={"configuration": "first"},
    )

    with pytest.raises(ExperimentMismatchError, match="innej konfiguracji"):
        evaluate_models(
            pipelines,
            features,
            target,
            output_directory=tmp_path,
            experiment_metadata={"configuration": "second"},
        )
