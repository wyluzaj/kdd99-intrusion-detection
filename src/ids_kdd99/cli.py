"""Polecenia uruchamiające eksperymenty projektu."""

import argparse
from dataclasses import asdict
from pathlib import Path

from ids_kdd99.data import fit_cleaning_plan, load_kdd_dataset
from ids_kdd99.evaluation import N_SPLITS, evaluate_models
from ids_kdd99.models import RANDOM_STATE, build_model_pipelines
from ids_kdd99.preprocessing import split_features_and_target
from ids_kdd99.reproducibility import build_experiment_metadata

DEFAULT_TRAINING_DATA = Path("data/raw/kddcup.data_10_percent_corrected")
DEFAULT_OUTPUT_DIRECTORY = Path("artifacts/experiments/model-comparison")


def main() -> None:
    """Uruchom porównanie modeli z argumentami wiersza poleceń."""
    arguments = _parse_arguments()
    raw_dataset = load_kdd_dataset(arguments.training_data)
    cleaned_dataset, _, cleaning_report = fit_cleaning_plan(raw_dataset)
    features, target = split_features_and_target(cleaned_dataset)
    pipelines = build_model_pipelines(features.columns)
    if arguments.models:
        pipelines = {name: pipelines[name] for name in arguments.models}
    experiment_metadata = build_experiment_metadata(
        "model-comparison",
        input_files={"training_data": arguments.training_data},
        configuration={
            "cleaning_report": asdict(cleaning_report),
            "feature_columns": list(features.columns),
            "class_distribution": target.value_counts().sort_index().to_dict(),
            "cross_validation": {
                "type": "StratifiedKFold",
                "n_splits": N_SPLITS,
                "shuffle": True,
                "random_state": RANDOM_STATE,
            },
            "models": {
                name: pipeline.get_params(deep=True)
                for name, pipeline in pipelines.items()
            },
        },
    )

    print(f"Rekordy przed czyszczeniem: {cleaning_report.input_rows}")
    print(f"Rekordy po czyszczeniu: {cleaning_report.output_rows}")
    print(f"Modele: {', '.join(pipelines)}")
    _, summary = evaluate_models(
        pipelines,
        features,
        target,
        output_directory=arguments.output_directory,
        n_jobs=arguments.n_jobs,
        resume=not arguments.restart,
        experiment_metadata=experiment_metadata,
    )
    columns = ["rank", "model", "macro_f1_mean", "macro_f1_std"]
    print(summary.loc[:, columns].to_string(index=False))
    print(f"Wyniki zapisano w: {arguments.output_directory.resolve()}")


def _parse_arguments() -> argparse.Namespace:
    """Odczytaj i zweryfikuj argumenty eksperymentu."""
    parser = argparse.ArgumentParser(
        description="Porównanie modeli klasyfikacji KDD Cup 1999.",
    )
    parser.add_argument(
        "--training-data",
        type=Path,
        default=DEFAULT_TRAINING_DATA,
        help="Ścieżka do bazowego pliku KDD.",
    )
    parser.add_argument(
        "--output-directory",
        type=Path,
        default=DEFAULT_OUTPUT_DIRECTORY,
        help="Katalog na wyniki CSV.",
    )
    parser.add_argument(
        "--models",
        nargs="+",
        choices=[
            "decision_tree",
            "random_forest",
            "knn",
            "logistic_regression",
            "gaussian_naive_bayes",
            "mlp",
        ],
        help="Opcjonalna lista modeli do uruchomienia.",
    )
    parser.add_argument(
        "--n-jobs",
        type=int,
        default=1,
        help="Liczba równoległych foldów; domyślnie 1 dla ochrony pamięci.",
    )
    parser.add_argument(
        "--restart",
        action="store_true",
        help="Nie wczytuj ukończonych wyników z katalogu docelowego.",
    )
    return parser.parse_args()
