"""Polecenie treningu i niezależnej oceny końcowego modelu."""

import argparse
from dataclasses import asdict
from pathlib import Path

from ids_kdd99.data import (
    TARGET_COLUMN,
    apply_cleaning_plan,
    fit_cleaning_plan,
    load_kdd_dataset,
)
from ids_kdd99.final_evaluation import fit_and_evaluate, save_final_artifacts
from ids_kdd99.models import build_model_pipelines
from ids_kdd99.preprocessing import split_features_and_target
from ids_kdd99.reproducibility import build_experiment_metadata

DEFAULT_TRAINING_DATA = Path("data/raw/kddcup.data_10_percent_corrected")
DEFAULT_TEST_DATA = Path("data/raw/corrected")
DEFAULT_OUTPUT_DIRECTORY = Path("artifacts/final-model")
DEFAULT_REPORT_DIRECTORY = Path("reports/experiments/final-model")


def main() -> None:
    """Wytrenuj Random Forest i oceń go na zbiorze `corrected`."""
    arguments = _parse_arguments()
    raw_training = load_kdd_dataset(arguments.training_data)
    raw_test = load_kdd_dataset(arguments.test_data)
    training, cleaning_plan, training_report = fit_cleaning_plan(raw_training)
    test, test_report = apply_cleaning_plan(
        raw_test,
        cleaning_plan,
        reference_dataset=raw_training,
    )
    training_features, training_target = split_features_and_target(training)
    test_features, test_target = split_features_and_target(test)
    pipeline = build_model_pipelines(training_features.columns)["random_forest"]
    experiment_metadata = build_experiment_metadata(
        "final-model-evaluation",
        input_files={
            "training_data": arguments.training_data,
            "test_data": arguments.test_data,
        },
        configuration={
            "training_cleaning_report": asdict(training_report),
            "test_cleaning_report": asdict(test_report),
            "feature_columns": list(training_features.columns),
            "training_class_distribution": (
                training_target.value_counts().sort_index().to_dict()
            ),
            "test_class_distribution": (
                test_target.value_counts().sort_index().to_dict()
            ),
            "model": pipeline.get_params(deep=True),
        },
    )

    print(f"Rekordy treningowe po czyszczeniu: {training_report.output_rows}")
    print(f"Rekordy testowe po czyszczeniu: {test_report.output_rows}")
    print("Trenuję końcowy model Random Forest...", flush=True)
    evaluation = fit_and_evaluate(
        pipeline,
        training_features,
        training_target,
        test_features,
        test_target,
        training_attack_types=training[TARGET_COLUMN],
        test_attack_types=test[TARGET_COLUMN],
    )
    save_final_artifacts(
        evaluation,
        pipeline,
        arguments.output_directory,
        experiment_metadata=experiment_metadata,
        report_directory=arguments.report_directory,
    )

    print(evaluation.summary.to_string(index=False))
    print("\nMetryki klas:")
    print(evaluation.per_class.to_string(index=False))
    print("\nMacierz pomyłek:")
    print(evaluation.confusion_matrix.to_string())
    print(f"\nArtefakty zapisano w: {arguments.output_directory.resolve()}")


def _parse_arguments() -> argparse.Namespace:
    """Odczytaj argumenty polecenia oceny końcowej."""
    parser = argparse.ArgumentParser(
        description="Trening Random Forest i test na niezależnym zbiorze corrected.",
    )
    parser.add_argument(
        "--training-data",
        type=Path,
        default=DEFAULT_TRAINING_DATA,
        help="Ścieżka do bazowego pliku KDD.",
    )
    parser.add_argument(
        "--test-data",
        type=Path,
        default=DEFAULT_TEST_DATA,
        help="Ścieżka do niezależnego pliku corrected.",
    )
    parser.add_argument(
        "--output-directory",
        type=Path,
        default=DEFAULT_OUTPUT_DIRECTORY,
        help="Katalog na model i wyniki CSV.",
    )
    parser.add_argument(
        "--report-directory",
        type=Path,
        default=DEFAULT_REPORT_DIRECTORY,
        help="Śledzony katalog na wyniki i manifest bez pliku modelu.",
    )
    return parser.parse_args()


if __name__ == "__main__":
    main()
