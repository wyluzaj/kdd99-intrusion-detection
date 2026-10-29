# Backend HTTP IDS

Backend FastAPI udostępnia gotową warstwę predykcji przez wersjonowane API.
Model jest wczytywany raz podczas uruchamiania procesu. Żaden endpoint nie
trenuje modelu ani nie przyjmuje ścieżki do pliku joblib.

## Uruchomienie

Najpierw należy zainstalować projekt i utworzyć końcowy model:

```powershell
python -m pip install -e ".[dev]"
python -m ids_kdd99.final_cli
```

Następnie można uruchomić serwer deweloperski:

```powershell
uvicorn ids_kdd99.api:app --reload
```

Domyślny adres API to `http://127.0.0.1:8000`. Interaktywna dokumentacja
OpenAPI jest dostępna pod `http://127.0.0.1:8000/docs`, a surowy schemat pod
`http://127.0.0.1:8000/openapi.json`.

## Endpointy

| Metoda | Ścieżka | Znaczenie |
|---|---|---|
| `GET` | `/health` | Gotowość procesu i wersja aktywnego modelu |
| `GET` | `/api/v1/model` | Klasy, cechy, wersja biblioteki i SHA-256 modelu |
| `GET` | `/api/v1/test-modes` | Katalog dostępnych wariantów danych testowych |
| `GET` | `/api/v1/demo` | Zagregowany scenariusz dla konsoli React |
| `POST` | `/api/v1/predict` | Predykcja jednego rekordu |
| `POST` | `/api/v1/predict/batch` | Predykcja partii od 1 do 1000 rekordów |

Żądanie predykcji pojedynczej zawiera dokładnie 41 cech zdefiniowanych przez
`KddRecord` w dokumentacji OpenAPI. Nie zawiera `attack_type` ani
`attack_class`. Odpowiedź ma postać:

```json
{
  "predicted_class": "Normal",
  "confidence": 0.98,
  "probabilities": {
    "DoS": 0.01,
    "Normal": 0.98,
    "Probe": 0.01,
    "R2L": 0.0,
    "U2R": 0.0
  },
  "model_version": "d951e8ab9d1b"
}
```

Niekompletne rekordy, dodatkowe pola, ujemne liczniki oraz udziały spoza
zakresu od 0 do 1 otrzymują odpowiedź `422 Unprocessable Content` i nie są
przekazywane do modelu.

## Tryby testowe

Endpoint `/api/v1/test-modes` opisuje trzy warianty wyboru danych:

- `guided` — kontrolowana prezentacja 4900 rekordów ze wszystkimi klasami;
- `random_window` — spójne okno 10000 rekordów, odtwarzalne przez ziarno;
- `full_test` — pełny oczyszczony zbiór `corrected` w naturalnej kolejności.

Tryb losowego okna nie miesza pojedynczych rekordów. Losowana jest wyłącznie
pozycja początku, a kolejność wewnątrz wybranego fragmentu pozostaje zgodna ze
zbiorem źródłowym. Metadane wyboru zawierają tryb, ziarno oraz początek i koniec
zakresu w oczyszczonym zbiorze. Uruchamianie trybu jako osobnej sesji zostanie
udostępnione przez kolejny kontrakt API.

## Konfiguracja

Konfigurację pokazuje plik `.env.example`:

- `IDS_MODEL_PATH` — zaufana lokalna ścieżka artefaktu;
- `IDS_TRAINING_PATH` — lokalna ścieżka zbioru bazowego;
- `IDS_TEST_PATH` — lokalna ścieżka zbioru `corrected`;
- `IDS_DATA_CACHE_PATH` — lokalny cache oczyszczonego zbioru testowego;
- `IDS_PREWARM_DATA_CACHE` — przygotowanie cache przed gotowością API;
- `IDS_CORS_ORIGINS` — lista adresów frontendów rozdzielonych przecinkami.

Domyślnie dozwolone są lokalne serwery deweloperskie React działające na
portach `5173` i `3000`. Plik `.env` jest ignorowany przez Git. Uvicorn może go
wczytać przez opcję `--env-file .env`.

API nie ma jeszcze uwierzytelniania ani limitowania liczby żądań w czasie.
Na tym etapie jest backendem lokalnej aplikacji demonstracyjnej, a nie usługą
przeznaczoną do publicznego wystawienia w internecie.

## Testy

Testy sprawdzają healthcheck, metadane modelu, predykcję pojedynczą i wsadową,
walidację schematu, limit pustej partii, dokumentację OpenAPI oraz CORS dla
frontendu React.
