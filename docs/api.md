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
| `POST` | `/api/v1/test-sessions` | Utworzenie asynchronicznej sesji analizy |
| `GET` | `/api/v1/test-sessions` | Historia sesji bieżącego procesu |
| `GET` | `/api/v1/test-sessions/{id}` | Stan i postęp sesji |
| `GET` | `/api/v1/test-sessions/{id}/result` | Wynik zakończonej sesji |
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

- `short_window` — pierwsze 5000 rekordów oczyszczonego zbioru `corrected`;
- `long_window` — pierwsze 10 000 rekordów tego zbioru;
- `full_test` — pełny oczyszczony zbiór `corrected` w naturalnej kolejności.

Każdy tryb zawsze wybiera te same rekordy, dzięki czemu wyniki są powtarzalne.
Metadane wyboru zawierają tryb oraz początek i koniec zakresu w oczyszczonym
zbiorze. Każdy tryb jest uruchamiany jako osobna sesja przez endpoint
`POST /api/v1/test-sessions`.

## Sesje analizy

Sesja pozwala uruchomić dłuższą predykcję bez blokowania żądania HTTP. Przykład
utworzenia sesji:

```json
{
  "mode": "long_window"
}
```

Odpowiedź `202 Accepted` zawiera identyfikator oraz początkowy stan. Frontend
odpytuje endpoint statusu i pokazuje między innymi:

- etap `queued`, `preparing`, `prediction`, `aggregation` albo stan końcowy;
- procent postępu;
- liczbę sklasyfikowanych i wszystkich rekordów;
- czas rozpoczęcia i zakończenia;
- informację, czy duży wynik można już pobrać.

Wynik jest dostępny przez osobny endpoint dopiero po zakończeniu. Próba jego
pobrania wcześniej zwraca `409 Conflict`. Backend dopuszcza jedną aktywną
sesję, aby wielokrotne kliknięcie nie uruchamiało kilku kosztownych analiz.
Próba utworzenia drugiej sesji zwraca `409 Conflict`. Frontend wyszukuje wtedy
aktywną sesję w historii i dołącza do niej, więc odświeżenie strony lub druga
karta przeglądarki nie przerywają analizy.

Niepoprawne dane wejściowe zwracają `422 Unprocessable Content` z listą pól
`type`, `loc` i `msg`. Odpowiedź celowo nie powtarza przesłanej wartości, ponieważ
`NaN` i `Infinity` nie są poprawnymi liczbami w formacie JSON.

Historia ostatnich dziesięciu sesji jest przechowywana wyłącznie w pamięci
procesu i znika po restarcie backendu. Jest to zamierzone zachowanie aplikacji
demonstracyjnej: każde uruchomienie reprezentuje nową, niezależną symulację
monitoringu na danych testowych.

Frontend nie pobiera gotowego scenariusza podczas startu. Najpierw pokazuje
katalog trybów, następnie tworzy sesję, odpytuje jej rzeczywisty postęp i pobiera
wynik dopiero po zakończeniu obliczeń. Tempo odtwarzania wynika z pola
`interval_ms` i jest takie samo dla każdego zakresu. Frontend może je jednakowo
przyspieszyć albo przejść od razu do końca.

Wynik zawiera tablicę `predictions` z numerem rekordu, przewidzianą klasą i
pewnością każdej indywidualnej decyzji. Tablica `batches` wyznacza wyłącznie
kolejne kroki odtwarzania po 50 rekordów. Każdy element `incidents` zawiera
tablicę `records` z cechami połączeń należących do incydentu, bez prawdziwych
etykiet zbioru. Nie istnieje próg udziału ataków wymagany do utworzenia wykrycia.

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
