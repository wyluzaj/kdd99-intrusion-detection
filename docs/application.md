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

Aplikacja przetwarza 50 rekordów co sekundę, czyli symuluje 50 zdarzeń na
sekundę. Epizod rozpoczyna się, gdy co najmniej 25% predykcji w partii stanowią
alarmy. Kończy się po dwóch kolejnych partiach poniżej progu.

Użytkownik nie wybiera liczby rekordów. Może:

- wstrzymać i wznowić strumień,
- rozpocząć scenariusz od początku,
- obserwować aktualny stan i historię zakończonych epizodów.

Zakładka **Centrum operacyjne** pokazuje:

- bieżący stan detekcji i natężenie alarmów,
- liczbę otwartych incydentów i najwyższy priorytet,
- kartę aktywnego incydentu z zalecanym działaniem,
- kolejkę incydentów ze statusem operatora,
- szczegóły i zagregowane dowody z analizowanych rekordów,
- wykres natężenia alarmów z progiem i okresami incydentów.

Każdy punkt wykresu odpowiada jednej partii 50 rekordów. Czerwony obszar
pokazuje udział predykcji innych niż `Normal`, przerywana linia stały próg
alarmowy 25%, a kolorowe pasy okresy wykrytych incydentów. Wykres nie
przedstawia przepustowości ani liczby rzeczywistych pakietów w sieci.

Zakładka **Rejestr incydentów** przedstawia jeden wiersz dla całego okresu
utrzymywania się danego zagrożenia. Incydenty można filtrować według typu oraz
statusu. Operator może potwierdzić wykrycie, dodać notatkę i zamknąć zakończony
incydent. Statusy i notatki są przechowywane wyłącznie w bieżącej sesji
Streamlit.

Panel szczegółów pokazuje dominujący protokół, usługę i flagę oraz statystyki
wybranych cech KDD99, między innymi bajty źródła i celu, liczbę połączeń oraz
udział błędów SYN. Są to zagregowane cechy rekordów, a nie podgląd zawartości
pakietów.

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
i obsługi incydentu oraz pozwala osobno ocenić błędy modelu. Priorytety klas
mają charakter demonstracyjny i nie zastępują oceny ryzyka w konkretnym
środowisku sieciowym.
