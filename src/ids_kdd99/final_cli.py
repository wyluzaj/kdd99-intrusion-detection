"""Polecenie treningu i niezależnej oceny końcowego modelu."""

import argparse
from pathlib import Path

from ids_kdd99.data import (
    apply_cleaning_plan,
    fit_cleaning_plan,
    load_kdd_dataset,
)
from ids_kdd99.final_evaluation import fit_and_evaluate, save_final_artifacts
from ids_kdd99.models import build_model_pipelines
from ids_kdd99.preprocessing import split_features_and_target

DEFAULT_TRAINING_DATA = Path("data/raw/kddcup.data_10_percent_corrected")
DEFAULT_TEST_DATA = Path("data/raw/corrected")
DEFAULT_OUTPUT_DIRECTORY = Path("artifacts/final-model")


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

    print(f"Rekordy treningowe po czyszczeniu: {training_report.output_rows}")
    print(f"Rekordy testowe po czyszczeniu: {test_report.output_rows}")
    print("Trenuję końcowy model Random Forest...", flush=True)
    evaluation = fit_and_evaluate(
        pipeline,
        training_features,
        training_target,
        test_features,
        test_target,
    )
    save_final_artifacts(evaluation, pipeline, arguments.output_directory)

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
    return parser.parse_args()


if __name__ == "__main__":
    main()
