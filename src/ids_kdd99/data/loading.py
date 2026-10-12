"""Funkcje odpowiedzialne za bezpieczne wczytywanie danych KDD Cup 1999."""

from pathlib import Path

import pandas as pd
from pandas.errors import EmptyDataError, ParserError

from ids_kdd99.data.labels import ATTACK_TO_CLASS
from ids_kdd99.data.schema import ATTACK_CLASS_COLUMN, RAW_COLUMNS, TARGET_COLUMN


class DatasetFormatError(ValueError):
    """Błąd oznaczający niezgodność pliku z formatem KDD Cup 1999."""


def load_kdd_dataset(path: str | Path) -> pd.DataFrame:
    """Wczytaj zbiór KDD, zweryfikuj schemat i przypisz pięć klas ruchu.

    Funkcja zachowuje szczegółową etykietę w kolumnie ``attack_type`` oraz
    dodaje ogólną klasę w kolumnie ``attack_class``. Końcowa kropka obecna
    w oryginalnych etykietach jest usuwana.

    Args:
        path: Ścieżka do pliku tekstowego albo archiwum obsługiwanego przez
            mechanizm kompresji biblioteki pandas.

    Returns:
        Ramka danych zawierająca 41 cech, szczegółowy typ ataku i klasę ruchu.

    Raises:
        FileNotFoundError: Gdy wskazany plik nie istnieje.
        DatasetFormatError: Gdy plik jest pusty, ma nieprawidłową liczbę
            kolumn albo zawiera nieznaną etykietę.
    """
    dataset_path = Path(path)
    if not dataset_path.is_file():
        raise FileNotFoundError(f"Nie znaleziono pliku danych: {dataset_path}")

    try:
        frame = pd.read_csv(dataset_path, header=None, compression="infer")
    except (EmptyDataError, ParserError) as error:
        raise DatasetFormatError(
            f"Nie można odczytać pliku danych: {dataset_path}"
        ) from error

    expected_columns = len(RAW_COLUMNS)
    if frame.shape[1] != expected_columns:
        raise DatasetFormatError(
            "Nieprawidłowa liczba kolumn: "
            f"oczekiwano {expected_columns}, otrzymano {frame.shape[1]}."
        )

    frame.columns = RAW_COLUMNS
    if frame[TARGET_COLUMN].isna().any():
        raise DatasetFormatError("Kolumna etykiety zawiera pustą wartość.")

    frame[TARGET_COLUMN] = (
        frame[TARGET_COLUMN]
        .astype("string")
        .str.strip()
        .str.removesuffix(".")
        .str.lower()
    )
    frame[ATTACK_CLASS_COLUMN] = frame[TARGET_COLUMN].map(ATTACK_TO_CLASS)

    unknown_labels = sorted(
        frame.loc[frame[ATTACK_CLASS_COLUMN].isna(), TARGET_COLUMN].unique()
    )
    if unknown_labels:
        labels = ", ".join(unknown_labels)
        raise DatasetFormatError(f"Nieznane etykiety ataków: {labels}.")

    return frame
