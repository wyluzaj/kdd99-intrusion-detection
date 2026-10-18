# Aplikacja demonstracyjna SOC

Dashboard Streamlit odtwarza kolejne rekordy niezależnego zbioru `corrected`
jako symulowany strumień ruchu. Aplikacja korzysta z wcześniej wytrenowanego
pipeline’u Random Forest, grupuje alarmy w incydenty i nie wykonuje treningu.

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

Po otwarciu aplikacji strumień uruchamia się automatycznie. Dane testowe są
tasowane w powtarzalny sposób z `random_state=42`, aby kolejne fragmenty
zawierały reprezentatywną mieszankę klas. Aplikacja przetwarza 100 rekordów
co 0,5 sekundy, czyli symuluje około 200 zdarzeń na sekundę.

Użytkownik nie wybiera liczby rekordów. Może:

- wstrzymać i wznowić strumień,
- wyczyścić i rozpocząć symulację od początku,
- otworzyć szczegóły incydentu,
- zmienić status na `Nowy`, `Potwierdzony`, `W analizie` lub `Zamknięty`.

Zakładka **Centrum incydentów** pokazuje:

- trwałą kolejkę incydentów zapisaną w `artifacts/application/incidents.sqlite3`,
- poziom ważności i etap obsługi,
- liczbę zagregowanych alarmów,
- protokół, usługę oraz czas pierwszego i ostatniego wykrycia,
- zalecane działanie i zdarzenia stanowiące dowody.

Alarmy są grupowane według przewidzianej klasy, protokołu i usługi. Zamknięty
incydent nie jest ponownie otwierany — kolejny pasujący alarm tworzy nowy.

Zakładka **Ocena modelu** zawiera accuracy, liczniki błędów, rozkład klas
i macierz pomyłek. Oddzielenie tej zakładki jest celowe: etykiety rzeczywiste
są znane w eksperymencie, ale nie byłyby dostępne w prawdziwym monitoringu.

Model nie otrzymuje rzeczywistych etykiet jako cech wejściowych.

## Ograniczenia

Aplikacja nie przechwytuje prawdziwych pakietów sieciowych i nie jest gotowym
produkcyjnym systemem bezpieczeństwa. KDD99 nie zawiera adresów IP ani
rzeczywistych znaczników czasu, dlatego aplikacja nie może wskazać lub
zablokować źródła ataku. Symuluje proces wykrycia, agregacji i obsługi
incydentu oraz pozwala osobno ocenić błędy modelu.
