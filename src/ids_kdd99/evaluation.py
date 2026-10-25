"""Konfiguracja oraz wykonanie porównania modeli."""

from collections.abc import Callable
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator
from sklearn.metrics import (
    balanced_accuracy_score,
    f1_score,
    make_scorer,
    precision_score,
    recall_score,
)
from sklearn.model_selection import StratifiedKFold, cross_validate

from ids_kdd99.data import AttackClass
from ids_kdd99.models import RANDOM_STATE
from ids_kdd99.reproducibility import (
    validate_experiment_manifest,
    write_experiment_manifest,
)

N_SPLITS = 5
CLASS_LABELS = tuple(attack_class.value for attack_class in AttackClass)


def build_cross_validator() -> StratifiedKFold:
    """Utwórz wspólny, powtarzalny podział dla wszystkich algorytmów."""
    return StratifiedKFold(
        n_splits=N_SPLITS,
        shuffle=True,
        random_state=RANDOM_STATE,
    )


def build_scoring() -> dict[str, str | Callable]:
    """Zbuduj zestaw metryk globalnych i wyników dla każdej klasy."""
    scoring: dict[str, str | Callable] = {
        "macro_f1": make_scorer(f1_score, average="macro", zero_division=0),
        "macro_precision": make_scorer(
            precision_score,
            average="macro",
            zero_division=0,
        ),
        "macro_recall": make_scorer(
            recall_score,
            average="macro",
            zero_division=0,
        ),
        "weighted_f1": make_scorer(
            f1_score,
            average="weighted",
            zero_division=0,
        ),
        "balanced_accuracy": make_scorer(balanced_accuracy_score),
    }
    for label in CLASS_LABELS:
        key = label.lower()
        scoring[f"f1_{key}"] = make_scorer(
            f1_score,
            labels=[label],
            average="macro",
            zero_division=0,
        )
        scoring[f"recall_{key}"] = make_scorer(
            recall_score,
            labels=[label],
            average="macro",
            zero_division=0,
        )
    return scoring


def evaluate_pipeline(
    model_name: str,
    pipeline: BaseEstimator,
    features: pd.DataFrame,
    target: pd.Series,
    *,
    cross_validator: StratifiedKFold | None = None,
    scoring: dict[str, str | Callable] | None = None,
    n_jobs: int = 1,
) -> pd.DataFrame:
    """Oceń jeden pipeline i zwróć osobny wiersz dla każdego foldu."""
    validator = cross_validator or build_cross_validator()
    selected_scoring = scoring or build_scoring()
    raw_results = cross_validate(
        pipeline,
        features,
        target,
        cv=validator,
        scoring=selected_scoring,
        n_jobs=n_jobs,
        return_train_score=False,
        error_score="raise",
    )

    fold_results = pd.DataFrame(
        {
            "model": model_name,
            "fold": np.arange(1, validator.get_n_splits() + 1),
            "fit_time": raw_results["fit_time"],
            "score_time": raw_results["score_time"],
        }
    )
    for metric_name in selected_scoring:
        fold_results[metric_name] = raw_results[f"test_{metric_name}"]
    return fold_results


def summarize_results(fold_results: pd.DataFrame) -> pd.DataFrame:
    """Oblicz średnie, odchylenia i ranking modeli."""
    _validate_fold_results(fold_results)
    numeric_columns = [
        column for column in fold_results.columns if column not in {"model", "fold"}
    ]
    summary = fold_results.groupby("model", sort=False)[numeric_columns].agg(
        ["mean", "std"]
    )
    summary.columns = [f"{metric}_{statistic}" for metric, statistic in summary.columns]
    summary = summary.reset_index()

    ranking_columns = [
        "macro_f1_mean",
        "macro_recall_mean",
        "recall_u2r_mean",
        "recall_r2l_mean",
        "macro_f1_std",
        "score_time_mean",
    ]
    summary = summary.sort_values(
        ranking_columns,
        ascending=[False, False, False, False, True, True],
        kind="stable",
    ).reset_index(drop=True)
    summary.insert(0, "rank", np.arange(1, len(summary) + 1))
    return summary


def evaluate_models(
    pipelines: dict[str, BaseEstimator],
    features: pd.DataFrame,
    target: pd.Series,
    *,
    output_directory: str | Path | None = None,
    n_jobs: int = 1,
    resume: bool = True,
    experiment_metadata: dict[str, object] | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Oceń modele kolejno i opcjonalnie zapisuj wyniki cząstkowe.

    Sekwencyjne wykonywanie modeli ogranicza szczytowe zużycie pamięci.
    Po każdym foldzie pliki wynikowe są nadpisywane kompletnym stanem bieżącym,
    dzięki czemu zakończone obliczenia pozostają dostępne po przerwaniu procesu.
    """
    completed_results = _load_existing_results(
        output_directory,
        resume=resume,
        experiment_metadata=experiment_metadata,
    )
    validator = build_cross_validator()
    scoring = build_scoring()
    splits = list(validator.split(features, target))

    for model_name, pipeline in pipelines.items():
        completed_folds = _completed_folds(completed_results, model_name)
        if len(completed_folds) == N_SPLITS:
            print(f"Pomijam ukończony model: {model_name}", flush=True)
            continue
        print(f"Rozpoczynam ocenę modelu: {model_name}", flush=True)
        for fold_number, split in enumerate(splits, start=1):
            if fold_number in completed_folds:
                print(f"Pomijam ukończony fold: {fold_number}", flush=True)
                continue
            model_results = _evaluate_single_fold(
                model_name,
                pipeline,
                features,
                target,
                fold_number=fold_number,
                split=split,
                scoring=scoring,
                n_jobs=n_jobs,
            )
            completed_results.append(model_results)
            fold_results = pd.concat(completed_results, ignore_index=True)
            summary = summarize_results(fold_results)
            if output_directory is not None:
                save_results(
                    fold_results,
                    summary,
                    output_directory,
                    experiment_metadata=experiment_metadata,
                )
            print(f"Zakończono fold: {fold_number}/{N_SPLITS}", flush=True)
        print(f"Zakończono ocenę modelu: {model_name}", flush=True)

    if not completed_results:
        raise ValueError("Nie wskazano żadnego modelu do oceny.")
    fold_results = pd.concat(completed_results, ignore_index=True)
    summary = summarize_results(fold_results)
    return fold_results, summary


def save_results(
    fold_results: pd.DataFrame,
    summary: pd.DataFrame,
    output_directory: str | Path,
    *,
    experiment_metadata: dict[str, object] | None = None,
) -> None:
    """Zapisz wyniki foldów oraz ranking w plikach CSV."""
    destination = Path(output_directory)
    destination.mkdir(parents=True, exist_ok=True)
    fold_results.to_csv(destination / "fold_results.csv", index=False)
    summary.to_csv(destination / "model_summary.csv", index=False)
    if experiment_metadata is not None:
        write_experiment_manifest(
            destination,
            experiment_metadata,
            output_files=("fold_results.csv", "model_summary.csv"),
        )


def _validate_fold_results(fold_results: pd.DataFrame) -> None:
    """Sprawdź dane wymagane do utworzenia ustalonego rankingu."""
    required_columns = {
        "model",
        "fold",
        "macro_f1",
        "macro_recall",
        "recall_u2r",
        "recall_r2l",
        "score_time",
    }
    missing_columns = sorted(required_columns - set(fold_results.columns))
    if missing_columns:
        columns = ", ".join(missing_columns)
        raise ValueError(f"Brak kolumn wymaganych do rankingu: {columns}.")


def _evaluate_single_fold(
    model_name: str,
    pipeline: BaseEstimator,
    features: pd.DataFrame,
    target: pd.Series,
    *,
    fold_number: int,
    split: tuple[np.ndarray, np.ndarray],
    scoring: dict[str, str | Callable],
    n_jobs: int,
) -> pd.DataFrame:
    """Oceń i sformatuj jeden wskazany fold."""
    raw_results = cross_validate(
        pipeline,
        features,
        target,
        cv=[split],
        scoring=scoring,
        n_jobs=n_jobs,
        return_train_score=False,
        error_score="raise",
    )
    result = {
        "model": model_name,
        "fold": fold_number,
        "fit_time": raw_results["fit_time"][0],
        "score_time": raw_results["score_time"][0],
    }
    result.update(
        {metric_name: raw_results[f"test_{metric_name}"][0] for metric_name in scoring}
    )
    return pd.DataFrame([result])


def _completed_folds(
    completed_results: list[pd.DataFrame],
    model_name: str,
) -> set[int]:
    """Zwróć numery foldów zapisanych już dla danego modelu."""
    if not completed_results:
        return set()
    existing = pd.concat(completed_results, ignore_index=True)
    folds = existing.loc[existing["model"] == model_name, "fold"]
    return {int(fold) for fold in folds}


def _load_existing_results(
    output_directory: str | Path | None,
    *,
    resume: bool,
    experiment_metadata: dict[str, object] | None,
) -> list[pd.DataFrame]:
    """Wczytaj wyniki foldów z poprzedniego uruchomienia."""
    if output_directory is None or not resume:
        return []
    results_path = Path(output_directory) / "fold_results.csv"
    if not results_path.is_file():
        return []
    if experiment_metadata is not None:
        validate_experiment_manifest(output_directory, experiment_metadata)

    existing = pd.read_csv(results_path)
    _validate_fold_results(existing)
    if existing.duplicated(subset=["model", "fold"]).any():
        raise ValueError("Plik wynikowy zawiera powtórzone foldy modelu.")
    valid_folds = existing["fold"].between(1, N_SPLITS)
    if not valid_folds.all():
        raise ValueError("Plik wynikowy zawiera numer foldu spoza zakresu 1-5.")
    return [existing] if not existing.empty else []
