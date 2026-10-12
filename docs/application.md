# Aplikacja demonstracyjna

Dashboard Streamlit odtwarza kolejne rekordy niezależnego zbioru `corrected`
jako symulowany strumień ruchu. Aplikacja korzysta z wcześniej wytrenowanego
pipeline’u Random Forest i nie wykonuje treningu.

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

Suwak określa liczbę rekordów przetwarzanych po naciśnięciu przycisku
„Przetwórz partię”. Dashboard pokazuje:

- stan ostatniego rekordu,
- liczbę przetworzonych rekordów,
- bieżące accuracy,
- liczbę alarmów, rzeczywistych, wykrytych i pominiętych ataków,
- liczbę fałszywych alarmów,
- rozkład przewidzianych klas,
- macierz pomyłek,
- ostatnie zdarzenia z rzeczywistą i przewidzianą klasą.

Rzeczywiste etykiety są wyświetlane wyłącznie dlatego, że jest to aplikacja
demonstracyjna oparta na oznaczonym zbiorze testowym. Model nie otrzymuje ich
jako cech wejściowych.

## Ograniczenia

Aplikacja nie przechwytuje prawdziwych pakietów sieciowych i nie jest gotowym
produkcyjnym systemem bezpieczeństwa. Symuluje strumień, aby czytelnie pokazać
działanie modelu oraz jego błędy na danych zawierających nowe typy ataków.
