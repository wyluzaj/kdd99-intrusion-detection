"""Trening i niezależna ocena końcowego modelu IDS."""

from dataclasses import dataclass
from pathlib import Path
from time import perf_counter

import joblib
import pandas as pd
from sklearn.base import BaseEstimator
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
)

from ids_kdd99.evaluation import CLASS_LABELS
from ids_kdd99.reproducibility import write_experiment_manifest


@dataclass(frozen=True)
class FinalEvaluation:
    """Wyniki jednokrotnej oceny na niezależnym zbiorze testowym."""

    summary: pd.DataFrame
    per_class: pd.DataFrame
    confusion_matrix: pd.DataFrame


def fit_and_evaluate(
    pipeline: BaseEstimator,
    training_features: pd.DataFrame,
    training_target: pd.Series,
    test_features: pd.DataFrame,
    test_target: pd.Series,
) -> FinalEvaluation:
    """Dopasuj model i oceń go jednokrotnie na danych testowych."""
    fit_started = perf_counter()
    fitted_pipeline = pipeline.fit(training_features, training_target)
    fit_time = perf_counter() - fit_started

    prediction_started = perf_counter()
    predictions = fitted_pipeline.predict(test_features)
    prediction_time = perf_counter() - prediction_started

    summary = pd.DataFrame(
        [
            {
                "training_rows": len(training_features),
                "test_rows": len(test_features),
                "accuracy": accuracy_score(test_target, predictions),
                "balanced_accuracy": balanced_accuracy_score(
                    test_target,
                    predictions,
                ),
                "macro_precision": precision_score(
                    test_target,
                    predictions,
                    average="macro",
                    zero_division=0,
                ),
                "macro_recall": recall_score(
                    test_target,
                    predictions,
                    average="macro",
                    zero_division=0,
                ),
                "macro_f1": f1_score(
                    test_target,
                    predictions,
                    average="macro",
                    zero_division=0,
                ),
                "weighted_precision": precision_score(
                    test_target,
                    predictions,
                    average="weighted",
                    zero_division=0,
                ),
                "weighted_recall": recall_score(
                    test_target,
                    predictions,
                    average="weighted",
                    zero_division=0,
                ),
                "weighted_f1": f1_score(
                    test_target,
                    predictions,
                    average="weighted",
                    zero_division=0,
                ),
                "fit_time": fit_time,
                "prediction_time": prediction_time,
            }
        ]
    )
    report = classification_report(
        test_target,
        predictions,
        labels=CLASS_LABELS,
        output_dict=True,
        zero_division=0,
    )
    per_class = pd.DataFrame(
        [
            {
                "class": label,
                "precision": report[label]["precision"],
                "recall": report[label]["recall"],
                "f1": report[label]["f1-score"],
                "support": int(report[label]["support"]),
            }
            for label in CLASS_LABELS
        ]
    )
    matrix = confusion_matrix(test_target, predictions, labels=CLASS_LABELS)
    confusion = pd.DataFrame(
        matrix,
        index=[f"actual_{label}" for label in CLASS_LABELS],
        columns=[f"predicted_{label}" for label in CLASS_LABELS],
    )
    return FinalEvaluation(summary, per_class, confusion)


def save_final_artifacts(
    evaluation: FinalEvaluation,
    fitted_pipeline: BaseEstimator,
    output_directory: str | Path,
    *,
    experiment_metadata: dict[str, object] | None = None,
    report_directory: str | Path | None = None,
) -> None:
    """Zapisz model i tabele wynikowe poza repozytorium Git."""
    destination = Path(output_directory)
    destination.mkdir(parents=True, exist_ok=True)
    evaluation.summary.to_csv(destination / "summary.csv", index=False)
    evaluation.per_class.to_csv(destination / "per_class.csv", index=False)
    evaluation.confusion_matrix.to_csv(destination / "confusion_matrix.csv")
    joblib.dump(fitted_pipeline, destination / "random_forest.joblib")
    output_files = (
        "summary.csv",
        "per_class.csv",
        "confusion_matrix.csv",
        "random_forest.joblib",
    )
    if experiment_metadata is not None:
        write_experiment_manifest(
            destination,
            experiment_metadata,
            output_files=output_files,
        )
    if report_directory is not None:
        report_destination = Path(report_directory)
        report_destination.mkdir(parents=True, exist_ok=True)
        evaluation.summary.to_csv(report_destination / "summary.csv", index=False)
        evaluation.per_class.to_csv(report_destination / "per_class.csv", index=False)
        evaluation.confusion_matrix.to_csv(report_destination / "confusion_matrix.csv")
        if experiment_metadata is not None:
            write_experiment_manifest(
                report_destination,
                experiment_metadata,
                output_files=(
                    "summary.csv",
                    "per_class.csv",
                    "confusion_matrix.csv",
                ),
            )
