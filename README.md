# KDD99 Intrusion Detection

[![Kontrola jakości](https://github.com/wyluzaj/kdd99-intrusion-detection/actions/workflows/ci.yml/badge.svg)](https://github.com/wyluzaj/kdd99-intrusion-detection/actions/workflows/ci.yml)

Projekt pracy inżynierskiej poświęcony porównaniu metod uczenia maszynowego
oraz przygotowaniu aplikacji klasyfikującej ruch sieciowy na podstawie zbioru
KDD Cup 1999.

## Cel projektu

Projekt obejmuje dwa główne etapy:

1. część badawczą, w której zostaną przygotowane dane i porównane algorytmy
   klasyfikacji;
2. część aplikacyjną, prezentującą działanie wybranego modelu na symulowanym
   strumieniu rekordów sieciowych.

Porównywane będą następujące algorytmy:

- Decision Tree,
- Random Forest,
- k-Nearest Neighbors,
- Logistic Regression,
- Gaussian Naive Bayes,
- Multi-layer Perceptron.

Modele będą rozpoznawały pięć klas ruchu:

- `Normal`,
- `DoS`,
- `Probe`,
- `R2L`,
- `U2R`.

Głównym kryterium wyboru algorytmu będzie średnia wartość macro F1 uzyskana
w pięciokrotnej stratyfikowanej walidacji krzyżowej. Zbiór `corrected` zostanie
zachowany jako niezależny zbiór testowy.

## Wymagania

- Python 3.12 lub nowszy,
- zależności wymienione w `pyproject.toml`.

## Instalacja środowiska deweloperskiego

W systemie Windows:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
```

## Kontrola jakości

```powershell
ruff check .
ruff format --check .
pytest
```

Automatyczne formatowanie kodu można uruchomić poleceniem:

```powershell
ruff format .
```

Te same kontrole są automatycznie uruchamiane w GitHub Actions dla każdego
pull requestu kierowanego do gałęzi `main`. Pipeline dodatkowo testuje i buduje
frontend oraz sprawdza budowę obu obrazów Docker.

## Dane

Dane KDD Cup 1999 nie są przechowywane w repozytorium. Lokalne pliki należy
umieszczać w katalogu `data/`, który jest ignorowany przez Git. Dotyczy to
między innymi zbiorów `kddcup.data_10_percent` i `corrected`.

Modele zapisane w formacie `.joblib` również nie są dodawane do Git.

Szczegółowa instrukcja pobrania i umieszczenia plików znajduje się w
[`docs/data.md`](docs/data.md), a kolejne etapy opisuje
[`docs/plan.md`](docs/plan.md).

Wyniki pierwszej analizy rzeczywistych zbiorów i zasady ich czyszczenia
znajdują się w [`docs/data-analysis.md`](docs/data-analysis.md).

Sposób rozdzielenia cech, kodowania kategorii i skalowania opisano w
[`docs/preprocessing.md`](docs/preprocessing.md).

Konfigurację sześciu modeli, walidacji krzyżowej i metryk opisano w
[`docs/model-pipelines.md`](docs/model-pipelines.md).

Instrukcja uruchamiania porównania i zapisu wyników znajduje się w
[`docs/experiment.md`](docs/experiment.md).

Ranking sześciu modeli oraz interpretacja metryk klas i czasów znajdują się
w [`docs/model-comparison-results.md`](docs/model-comparison-results.md).

Wyniki końcowego treningu Random Forest i testu na niezależnym zbiorze
`corrected` opisano w
[`docs/final-model-results.md`](docs/final-model-results.md).

Opis archiwalnego prototypu Streamlit znajduje się w
[`docs/application.md`](docs/application.md). Docelowym interfejsem projektu
jest konsola React.

Dokładne środowisko, manifesty i sposób odtworzenia końcowych eksperymentów
opisano w [`docs/reproducibility.md`](docs/reproducibility.md).

Kontrakt rekordów bez etykiet, predykcję pojedynczą i wsadową oraz metadane
modelu opisano w
[`docs/inference-service.md`](docs/inference-service.md).

Uruchomienie backendu FastAPI, endpointy oraz konfigurację dla frontendu React
opisano w [`docs/api.md`](docs/api.md).

Uruchomienie i obsługę docelowej konsoli React opisano w
[`docs/frontend.md`](docs/frontend.md).

Uruchomienie kompletnej aplikacji React + FastAPI za pomocą Docker Compose
opisano w [`docs/docker.md`](docs/docker.md).

Gotowy przebieg prezentacji aplikacji na obronie znajduje się w
[`docs/demonstration.md`](docs/demonstration.md).

## Konwencja pracy z Git

Każda funkcjonalność powstaje na osobnej gałęzi. Stosowane prefiksy:

- `feat/` — nowe funkcjonalności,
- `fix/` — poprawki błędów,
- `test/` — testy,
- `docs/` — dokumentacja,
- `refactor/` — zmiany struktury kodu bez zmiany zachowania,
- `chore/` — konfiguracja i prace techniczne.

Pierwszą gałęzią roboczą jest `chore/project-setup`.

## Planowana struktura

```text
src/ids_kdd99/    kod źródłowy projektu
tests/            testy automatyczne
data/             lokalne dane, poza repozytorium
artifacts/        wyniki i zapisane modele, poza repozytorium
```
