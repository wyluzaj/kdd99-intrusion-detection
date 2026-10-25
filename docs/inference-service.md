# Warstwa predykcji modelu IDS

Moduł `ids_kdd99.inference` stanowi niezależny od interfejsu użytkownika rdzeń
przyszłego backendu. Nie uruchamia treningu i nie potrzebuje etykiet
`attack_type` ani `attack_class`. Wczytuje gotowy pipeline, sprawdza jego
kontrakt, waliduje rekordy i zwraca wyniki w postaci obiektów Pythona.

## Kontrakt wejścia

Pełny rekord KDD Cup 1999 zawiera 41 cech. Końcowy model wykorzystuje 39 z nich,
ponieważ `num_outbound_cmds` i `is_host_login` były stałe w zbiorze treningowym
i zostały usunięte podczas czyszczenia. Usługa:

- przyjmuje pełny rekord 41-cechowy i pomija dwie niewykorzystywane cechy;
- akceptuje również rekord po czyszczeniu, jeśli zawiera wszystkie 39 cech
  zapisanych w modelu;
- ustawia kolumny dokładnie w kolejności wymaganej przez pipeline;
- odrzuca brakujące cechy, nieznane kolumny, etykiety, puste wartości,
  niepoprawne liczby i wartości nieskończone.

API HTTP powstające w kolejnym etapie będzie wymagać od klienta pełnego
rekordu 41-cechowego. Elastyczność warstwy wewnętrznej jest potrzebna również
do obsługi oczyszczonego scenariusza demonstracyjnego.

## Predykcja

```python
from ids_kdd99.inference import InferenceService

service = InferenceService.from_artifact("artifacts/final-model/random_forest.joblib")

result = service.predict_one(record)
print(result.predicted_class)
print(result.confidence)
print(result.probabilities)

results = service.predict_batch([record_1, record_2])
```

Wynik pojedynczego rekordu zawiera:

- `predicted_class` — jedną z klas `Normal`, `DoS`, `Probe`, `R2L`, `U2R`;
- `confidence` — prawdopodobieństwo przypisane wybranej klasie;
- `probabilities` — prawdopodobieństwa wszystkich pięciu klas.

Właściwość `model_info` udostępnia pełny skrót SHA-256 artefaktu, skróconą
wersję modelu, wersję scikit-learn, klasy oraz oczekiwany schemat cech. Skrót
pozwala stwierdzić, czy dwa uruchomienia korzystają z dokładnie tego samego
pliku modelu.

## Bezpieczne wczytywanie artefaktu

Plik `.joblib` jest oparty na mechanizmie pickle i podczas wczytywania może
wykonać zawarty w nim kod. Z tego powodu ścieżka modelu jest konfiguracją
aplikacji, a nie parametrem podawanym przez użytkownika lub publiczne API.
Należy wczytywać wyłącznie artefakt wygenerowany przez ten projekt.

Po deserializacji usługa sprawdza, czy obiekt:

- udostępnia `predict` i `predict_proba`;
- zawiera dopasowany schemat znanych cech KDD;
- rozpoznaje dokładnie pięć klas używanych w projekcie.

Walidacja kontraktu ogranicza błędy konfiguracji, ale nie sprawia, że obcy plik
joblib staje się bezpieczny.

## Testy

Testy jednostkowe tworzą mały rzeczywisty pipeline scikit-learn, zapisują go
do tymczasowego pliku i sprawdzają predykcję pojedynczą, wsadową, metadane oraz
błędy schematu. Jeżeli lokalnie istnieje końcowy artefakt Random Forest,
wykonywany jest również test jego prawdziwego kontraktu.
