# Aplikacja demonstracyjna IDS

Dashboard Streamlit odtwarza kolejne rekordy niezależnego zbioru `corrected`
jako symulowany strumień ruchu. Aplikacja korzysta z wcześniej wytrenowanego
pipeline’u Random Forest, wykrywa spójne epizody zagrożeń i nie wykonuje
treningu.

## Uruchomienie

Najpierw należy utworzyć końcowy model:

```powershell
python -m ids_kdd99.final_cli
```

Następnie można uruchomić aplikację:

```powershell
streamlit run src/ids_kdd99/app.py
```

Domyślne lokalizacje:

- model: `artifacts/final-model/random_forest.joblib`,
- dane bazowe: `data/raw/kddcup.data_10_percent_corrected`,
- dane strumienia: `data/raw/corrected`.

Ścieżki można zmienić w panelu bocznym.

## Obsługa

Po otwarciu aplikacji monitoring uruchamia się automatycznie. Rekordy testowe
są układane w powtarzalny scenariusz zawierający okresy normalnego ruchu oraz
oddzielne fazy `Probe`, `DoS`, `R2L` i `U2R`. Każda predykcja nadal powstaje na
podstawie rzeczywistego rekordu zbioru `corrected`; etykieta służy jedynie do
przygotowania kolejności demonstracji i nie jest przekazywana modelowi.

Aplikacja przetwarza 25 rekordów co 0,5 sekundy, czyli symuluje 50 zdarzeń na
sekundę. Epizod rozpoczyna się, gdy co najmniej 25% predykcji w partii stanowią
alarmy. Kończy się po dwóch kolejnych partiach poniżej progu.

Użytkownik nie wybiera liczby rekordów. Może:

- wstrzymać i wznowić strumień,
- rozpocząć scenariusz od początku,
- obserwować aktualny stan i historię zakończonych epizodów.

Zakładka **Monitoring** pokazuje:

- bieżący stan sieci,
- dominującą klasę zagrożenia,
- udział alarmów w ostatniej partii,
- czas trwania i średnią pewność aktywnego epizodu,
- zalecane działanie,
- procentowy wykres ruchu normalnego i podejrzanego w czasie symulacji.

Każdy punkt wykresu odpowiada jednej partii 25 rekordów. Czerwona linia
pokazuje udział predykcji innych niż `Normal`, zielona udział ruchu normalnego,
a żółta stały próg alarmowy 25%. Wykres nie przedstawia przepustowości ani
liczby rzeczywistych pakietów w sieci.

Sekcja **Historia zakończonych zagrożeń** oraz zakładka **Historia wykryć**
przedstawiają jeden wiersz dla całego okresu
utrzymywania się danego zagrożenia. Nie pokazuje każdego rekordu jako osobnego
incydentu.

Zakładka **Ocena modelu** zawiera accuracy, liczniki błędów, rozkład klas
i macierz pomyłek. Oddzielenie tej zakładki jest celowe: etykiety rzeczywiste
są znane w eksperymencie, ale nie byłyby dostępne w prawdziwym monitoringu.

Model nie otrzymuje rzeczywistych etykiet jako cech wejściowych.

## Ograniczenia

Aplikacja nie przechwytuje prawdziwych pakietów sieciowych i nie jest gotowym
produkcyjnym systemem bezpieczeństwa. KDD99 nie zawiera adresów IP ani
rzeczywistych znaczników czasu, dlatego aplikacja nie może wskazać lub
zablokować źródła ataku. Czas przedstawiony na ekranie jest czasem symulacji,
a nie znacznikiem czasu z danych. Aplikacja demonstruje proces wykrycia
i zakończenia epizodu oraz pozwala osobno ocenić błędy modelu.
