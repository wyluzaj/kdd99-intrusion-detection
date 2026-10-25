# Uruchamianie porównania modeli

## Polecenie

Po zainstalowaniu projektu w środowisku deweloperskim pełne porównanie można
uruchomić poleceniem:

```powershell
kdd99-compare
```

Domyślnie program:

- wczytuje `data/raw/kddcup.data_10_percent_corrected`,
- usuwa duplikaty i kolumny stałe,
- ocenia kolejno wszystkie sześć modeli,
- używa pięciu stratyfikowanych foldów,
- zapisuje wyniki w `artifacts/experiments/model-comparison/`.

Katalog `artifacts/` nie jest śledzony przez Git.

## Wyniki

Program tworzy dwa pliki:

- `fold_results.csv` — metryki i czasy każdego z 30 treningów,
- `model_summary.csv` — średnie, odchylenia standardowe i ranking modeli.

Pliki są aktualizowane po zakończeniu każdego foldu. Pozwala to zachować
ukończone wyniki, jeżeli długi eksperyment zostanie przerwany.

Program zapisuje również `manifest.json` z sumą kontrolną danych, wersją kodu,
środowiskiem, konfiguracją i sumami plików wynikowych. Wznowienie zostanie
odrzucone, jeżeli którykolwiek z tych elementów nie odpowiada zapisanym
wynikom. W takim przypadku należy użyć opcji `--restart`.

Ponowne uruchomienie tego samego polecenia wczytuje plik `fold_results.csv`
i pomija wszystkie zapisane foldy. Opcja `--restart` wymusza obliczenie
wskazanych modeli od początku.

k-NN wykorzystuje wszystkie dostępne rdzenie podczas wyszukiwania sąsiadów.
Parametr `n_jobs` zmienia wyłącznie sposób wykonania obliczeń, a nie wybór
sąsiadów ani wyniki predykcji.

## Ranking

Modele są porządkowane kolejno według:

1. średniego macro F1 — malejąco,
2. średniego macro recall — malejąco,
3. recall dla U2R — malejąco,
4. recall dla R2L — malejąco,
5. odchylenia macro F1 — rosnąco,
6. czasu predykcji — rosnąco.

Pierwsze kryterium jest kryterium podstawowym. Pozostałe rozstrzygają jedynie
przypadki bardzo zbliżonych wyników.

## Uruchomienie wybranych modeli

Do testów technicznych można wskazać część modeli:

```powershell
kdd99-compare --models decision_tree gaussian_naive_bayes
```

Pełne wyniki badania muszą jednak obejmować wszystkie sześć algorytmów.

Końcowy, przeznaczony do publikacji przebieg opisano w
[`reproducibility.md`](reproducibility.md).

