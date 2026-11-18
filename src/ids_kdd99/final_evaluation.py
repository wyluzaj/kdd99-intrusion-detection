"""Trening i niezależna ocena końcowego modelu IDS."""

from dataclasses import dataclass
from pathlib import Path
from time import perf_counter
from typing import Any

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
    attack_novelty: pd.DataFrame
    per_attack_type: pd.DataFrame


def fit_and_evaluate(
    pipeline: BaseEstimator,
    training_features: pd.DataFrame,
    training_target: pd.Series,
    test_features: pd.DataFrame,
    test_target: pd.Series,
    *,
    training_attack_types: pd.Series | None = None,
    test_attack_types: pd.Series | None = None,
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
    attack_novelty = _summarize_attack_novelty(
        test_target,
        predictions,
        training_attack_types,
        test_attack_types,
    )
    per_attack_type = _summarize_attack_types(
        test_target,
        predictions,
        training_attack_types,
        test_attack_types,
    )
    return FinalEvaluation(
        summary,
        per_class,
        confusion,
        attack_novelty,
        per_attack_type,
    )


def _summarize_attack_novelty(
    test_target: pd.Series,
    predictions: Any,
    training_attack_types: pd.Series | None,
    test_attack_types: pd.Series | None,
) -> pd.DataFrame:
    """Porównaj wyniki typów ataków znanych i nieznanych w treningu."""
    columns = (
        "group",
        "rows",
        "attack_types",
        "accuracy",
        "recall_r2l",
        "recall_u2r",
    )
    if training_attack_types is None or test_attack_types is None:
        return pd.DataFrame(columns=columns)
    if len(test_attack_types) != len(test_target):
        raise ValueError("Liczba typów ataków nie odpowiada zbiorowi testowemu.")

    predicted = pd.Series(predictions, index=test_target.index)
    known_types = set(training_attack_types.astype(str))
    is_known = test_attack_types.astype(str).isin(known_types)
    rows = []
    for group, mask in (("known", is_known), ("unseen", ~is_known)):
        actual_group = test_target.loc[mask]
        predicted_group = predicted.loc[mask]
        if actual_group.empty:
            rows.append(
                {
                    "group": group,
                    "rows": 0,
                    "attack_types": 0,
                    "accuracy": 0.0,
                    "recall_r2l": 0.0,
                    "recall_u2r": 0.0,
                }
            )
            continue
        rows.append(
            {
                "group": group,
                "rows": int(mask.sum()),
                "attack_types": int(test_attack_types.loc[mask].nunique()),
                "accuracy": accuracy_score(actual_group, predicted_group),
                "recall_r2l": recall_score(
                    actual_group,
                    predicted_group,
                    labels=["R2L"],
                    average="macro",
                    zero_division=0,
                ),
                "recall_u2r": recall_score(
                    actual_group,
                    predicted_group,
                    labels=["U2R"],
                    average="macro",
                    zero_division=0,
                ),
            }
        )
    return pd.DataFrame(rows, columns=columns)


def _summarize_attack_types(
    test_target: pd.Series,
    predictions: Any,
    training_attack_types: pd.Series | None,
    test_attack_types: pd.Series | None,
) -> pd.DataFrame:
    """Policz, jak model klasyfikuje rekordy każdego szczegółowego typu."""
    columns = (
        "attack_type",
        "class",
        "in_training",
        "train_rows",
        "test_rows",
        "correct_class",
        "recall",
        "as_normal",
        "as_normal_share",
        "most_common_pred",
    )
    if training_attack_types is None or test_attack_types is None:
        return pd.DataFrame(columns=columns)
    if len(test_attack_types) != len(test_target):
        raise ValueError("Liczba typów ataków nie odpowiada zbiorowi testowemu.")

    training_counts = training_attack_types.astype(str).value_counts()
    results = pd.DataFrame(
        {
            "attack_type": test_attack_types.astype(str).to_numpy(),
            "class": test_target.to_numpy(),
            "prediction": pd.Series(predictions).to_numpy(),
        }
    )
    rows = []
    for attack_type, group in results.groupby("attack_type"):
        correct = group["prediction"] == group["class"]
        as_normal = group["prediction"] == "Normal"
        rows.append(
            {
                "attack_type": attack_type,
                "class": group["class"].iloc[0],
                "in_training": attack_type in training_counts.index,
                "train_rows": int(training_counts.get(attack_type, 0)),
                "test_rows": len(group),
                "correct_class": int(correct.sum()),
                "recall": round(float(correct.mean()), 4),
                "as_normal": int(as_normal.sum()),
                "as_normal_share": round(float(as_normal.mean()), 4),
                "most_common_pred": group["prediction"].value_counts().idxmax(),
            }
        )
    return (
        pd.DataFrame(rows, columns=columns)
        .sort_values(["class", "test_rows"], ascending=[True, False])
        .reset_index(drop=True)
    )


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
    evaluation.attack_novelty.to_csv(destination / "attack_novelty.csv", index=False)
    evaluation.per_attack_type.to_csv(
        destination / "per_attack_type.csv",
        index=False,
    )
    joblib.dump(fitted_pipeline, destination / "random_forest.joblib")
    output_files = (
        "summary.csv",
        "per_class.csv",
        "confusion_matrix.csv",
        "attack_novelty.csv",
        "per_attack_type.csv",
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
        evaluation.attack_novelty.to_csv(
            report_destination / "attack_novelty.csv",
            index=False,
        )
        evaluation.per_attack_type.to_csv(
            report_destination / "per_attack_type.csv",
            index=False,
        )
        if experiment_metadata is not None:
            write_experiment_manifest(
                report_destination,
                experiment_metadata,
                output_files=(
                    "summary.csv",
                    "per_class.csv",
                    "confusion_matrix.csv",
                    "attack_novelty.csv",
                    "per_attack_type.csv",
                ),
            )
