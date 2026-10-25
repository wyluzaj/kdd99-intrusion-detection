# Odtwarzalność eksperymentów

Końcowe wyniki projektu są związane z konkretnymi plikami danych, wersją kodu,
konfiguracją modeli oraz środowiskiem wykonawczym. Każde uruchomienie zapisuje
`manifest.json` zawierający:

- sumy SHA-256 i rozmiary plików wejściowych,
- commit Git,
- wersję Pythona, systemu i bibliotek obliczeniowych,
- raport czyszczenia oraz rozkład klas,
- nazwy cech i pełne parametry pipeline'ów,
- konfigurację walidacji krzyżowej,
- sumy SHA-256 plików wynikowych.

Mechanizm wznawiania porównania odrzuca wyniki, jeżeli manifest nie odpowiada
bieżącym danym, kodowi, środowisku lub konfiguracji. Chroni to przed
nieświadomym łączeniem foldów pochodzących z różnych eksperymentów.

## Środowisko referencyjne

Eksperyment końcowy wykonuje się w Pythonie 3.14.4. Dokładne wersje zależności
znajdują się w `requirements-lock.txt`. Środowisko można odtworzyć poleceniami:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements-lock.txt
python -m pip install -e . --no-deps
```

## Końcowe porównanie modeli

Wyniki przeznaczone do pracy należy obliczać bez korzystania z wcześniejszych
foldów:

```powershell
kdd99-compare `
  --restart `
  --output-directory reports/experiments/model-comparison
```

Katalog wynikowy zawiera `fold_results.csv`, `model_summary.csv` oraz
`manifest.json`.

## Końcowa ocena wybranego modelu

```powershell
kdd99-evaluate-final
```

Model `.joblib` trafia do ignorowanego katalogu `artifacts/final-model`.
Niewielkie tabele i manifest, które dokumentują wynik wykorzystany w pracy,
są zapisywane w `reports/experiments/final-model` i mogą być przechowywane
w repozytorium.

Zbiór `corrected` należy wykorzystywać wyłącznie do końcowej oceny wcześniej
wybranej konfiguracji. Nie należy dobierać parametrów modelu na podstawie
wyników tego testu.
