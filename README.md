# XNetwork – ML-based network intrusion detection

> 🇬🇧 **English summary.** Full documentation in Polish below (engineering thesis).

Engineering thesis project: a comparison of machine learning methods for classifying network traffic on the **KDD Cup 1999** dataset, and **XNetwork**, a web console that classifies a replayed stream of historical records with the selected model (it does not capture live traffic).

- **6 models compared:** Decision Tree, Random Forest, k-NN, Logistic Regression, Gaussian Naive Bayes, MLP.
- **5 classes:** Normal, DoS, Probe, R2L, U2R.
- **Selection criterion:** macro F1 in stratified 5-fold cross-validation. **Random Forest** won, reaching accuracy 0.9237 and macro F1 0.5829 on the independent `corrected` test set (the gap comes from the rare R2L and U2R classes).
- **Stack:** Python, pandas, scikit-learn, FastAPI, React + TypeScript (Vite), Docker Compose, pytest, Vitest, Ruff, GitHub Actions CI.

**Results**

![Model comparison](docs/model-comparison.png)

![Confusion matrix](docs/confusion-matrix.png)

The model recognises Normal and DoS traffic well but misses most R2L and U2R attacks. A large part of the misses comes from attack types that appear in the test set but never in the training data (17 new types), which is a known limitation of supervised detection based on historical labels.

**Quick start**

The dataset and the trained model are not stored in the repository.

1. Download [kddcup.data_10_percent.zip](http://kdd.org/cupfiles/KDDCupData/1999/kddcup.data_10_percent.zip) and [corrected.zip](http://kdd.org/cupfiles/KDDCupData/1999/corrected.zip) from the official KDD Cup 1999 page and unzip them into `data/raw/`.
2. Install the package (`pip install -e ".[dev]"`) and train the final model with `kdd99-evaluate-final`.
3. Start the app with `docker compose up --build -d` and open the console at http://127.0.0.1:8080.

---
# KDD99 Intrusion Detection

[![Kontrola jakości](https://github.com/wyluzaj/kdd99-intrusion-detection/actions/workflows/ci.yml/badge.svg)](https://github.com/wyluzaj/kdd99-intrusion-detection/actions/workflows/ci.yml)

Projekt pracy inżynierskiej poświęcony porównaniu metod uczenia maszynowego
oraz przygotowaniu aplikacji klasyfikującej ruch sieciowy na podstawie zbioru
KDD Cup 1999.

## Cel projektu

Projekt składa się z dwóch części:

1. badawczej, w której przygotowano dane i porównano algorytmy klasyfikacji;
2. aplikacyjnej, czyli konsoli XNetwork pokazującej działanie wybranego modelu
   na odtwarzanym strumieniu historycznych rekordów KDD Cup 1999. Aplikacja
   nie przechwytuje rzeczywistego ruchu sieciowego.

Porównano następujące algorytmy:

- Decision Tree,
- Random Forest,
- k-Nearest Neighbors,
- Logistic Regression,
- Gaussian Naive Bayes,
- Multi-layer Perceptron.

Modele rozpoznają pięć klas ruchu:

- `Normal`,
- `DoS`,
- `Probe`,
- `R2L`,
- `U2R`.

Głównym kryterium wyboru algorytmu była średnia wartość macro F1 uzyskana
w pięciokrotnej stratyfikowanej walidacji krzyżowej. Najlepszy okazał się
Random Forest. Na niezależnym zbiorze `corrected` osiągnął accuracy 0,9237
i macro F1 0,5829. Różnica między tymi wartościami wynika ze słabego
rozpoznawania klas R2L i U2R, co opisano w
[`docs/final-model-results.md`](docs/final-model-results.md).

## Szybkie uruchomienie

Aplikacja wymaga lokalnego modelu i danych, które nie są częścią repozytorium:

```text
artifacts/final-model/random_forest.joblib
data/raw/kddcup.data_10_percent_corrected
data/raw/corrected
```

Dane należy pobrać zgodnie z [`docs/data.md`](docs/data.md), a model wytrenować
poleceniem `kdd99-evaluate-final`. Następnie, przy działającym Docker Desktop:

```powershell
docker compose up --build -d
```

Konsola jest dostępna pod adresem <http://127.0.0.1:8080>, a API pod adresem
<http://127.0.0.1:8001>. Szczegóły opisano w [`docs/docker.md`](docs/docker.md).

## Wymagania

- Python 3.12 lub nowszy,
- zależności wymienione w `pyproject.toml`,
- Node.js i npm do pracy nad frontendem,
- Docker Desktop do uruchomienia kompletnej aplikacji.

## Instalacja środowiska deweloperskiego

W systemie Windows:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
cd frontend
npm ci
```

## Kontrola jakości

```powershell
ruff check .
ruff format --check .
pytest
cd frontend
npm test
npm run build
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

## Struktura projektu

```text
src/ids_kdd99/    kod eksperymentów, modelu i API FastAPI
tests/            testy backendu
frontend/         konsola React XNetwork z testami Vitest
docker/           obrazy backendu i frontendu
docs/             dokumentacja danych, eksperymentów i aplikacji
reports/          śledzone wyniki eksperymentów i manifesty
data/             lokalne dane, poza repozytorium
artifacts/        zapisane modele, poza repozytorium
```
