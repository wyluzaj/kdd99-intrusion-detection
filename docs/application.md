# Archiwalny prototyp Streamlit

Ten interfejs jest zachowany jako udokumentowany prototyp. Docelową aplikacją
jest frontend React współpracujący z FastAPI, uruchamiany zgodnie z instrukcją
w [`docker.md`](docker.md). Streamlit nie jest instalowany w podstawowym
środowisku ani w obrazie produkcyjnego backendu.

Dashboard Streamlit odtwarza kolejne rekordy niezależnego zbioru `corrected`
jako symulowany strumień ruchu. Aplikacja korzysta z wcześniej wytrenowanego
pipeline’u Random Forest, wykrywa spójne epizody zagrożeń i nie wykonuje
treningu.

Predykcje całego scenariusza są przygotowywane jednorazowo po uruchomieniu.
Następnie animacja, wykres, zakładki oraz działania operatora działają lokalnie
w przeglądarce. Dzięki temu ekran nie jest cyklicznie przeładowywany przez
Streamlit i kontrolki nie są blokowane podczas symulacji.

## Uruchomienie

Najpierw należy utworzyć końcowy model:

```powershell
python -m ids_kdd99.final_cli
```

Następnie można uruchomić aplikację:

```powershell
python -m pip install -e ".[legacy-dashboard]"
streamlit run src/ids_kdd99/app.py
```

Domyślne lokalizacje:

- model: `artifacts/final-model/random_forest.joblib`,
- dane bazowe: `data/raw/kddcup.data_10_percent_corrected`,
- dane strumienia: `data/raw/corrected`.

Ścieżki danych można zmienić w panelu bocznym. Ścieżka modelu jest stałą
konfiguracyjną aplikacji i nie może pochodzić od użytkownika, ponieważ format
joblib nie służy do bezpiecznego wczytywania obcych plików.

## Obsługa

Po wybraniu trybu aplikacja analizuje spójny fragment albo cały oczyszczony
zbiór `corrected`, bez przestawiania rekordów. Każdy rekord jest klasyfikowany
osobno. Predykcja inna niż `Normal` natychmiast tworzy wykrycie, również gdy
jest to pojedyncze `R2L` albo `U2R`.

Sąsiadujące wykrycia tej samej klasy są łączone w jeden incydent operatora.
Rekord `Normal` albo zmiana klasy kończy poprzedni incydent. Partie po 50
rekordów sterują wyłącznie tempem animacji i nie wpływają na decyzję modelu.

Użytkownik wybiera krótki fragment 5000 rekordów, rozszerzony fragment 10 000
rekordów albo pełny zbiór testowy. Następnie może:

- wstrzymać i wznowić strumień,
- rozpocząć scenariusz od początku,
- obserwować aktualny stan i historię zakończonych epizodów.

Zakładka **Centrum operacyjne** pokazuje:

- bieżący stan detekcji i natężenie alarmów,
- liczbę otwartych incydentów i najwyższy priorytet,
- kartę aktywnego incydentu z zalecanym działaniem,
- kolejkę incydentów ze statusem operatora,
- szczegóły i zagregowane dowody z analizowanych rekordów,
- przesuwany wykres indywidualnych predykcji.

Każdy poziomy odcinek linii schodkowej odpowiada indywidualnej predykcji, a
pionowy skok oznacza zmianę klasy. Oś pionowa przedstawia klasę, kolor rozróżnia
`Normal`, `DoS`, `Probe`, `R2L` i `U2R`, a oś pozioma pokazuje numery rekordów.
Wykrycia ataków mają dodatkowe markery. Użytkownik może w trakcie animacji
przeciągać wykres myszą, aby przeglądać historię, zmieniać skalę kółkiem myszy
oraz wskazać rekord, aby zobaczyć klasę i pewność. Przycisk „Powrót do
bieżącego” i podwójne kliknięcie ponownie włączają śledzenie najnowszych
rekordów. Kliknięcie wykrycia ataku wyróżnia również odpowiadający mu incydent
na liście „Ostatnie wykrycia”; starszy wybrany incydent pozostaje widoczny na
tej liście. Wykres nie przedstawia przepustowości ani liczby rzeczywistych
pakietów w sieci.

Zakładka **Rejestr incydentów** przedstawia jeden wiersz dla całego okresu
utrzymywania się danego zagrożenia. Incydenty można filtrować według typu oraz
statusu. Operator może potwierdzić wykrycie, dodać notatkę i zamknąć zakończony
incydent. Statusy i notatki są przechowywane wyłącznie w bieżącej sesji
przeglądarki i są czyszczone po odświeżeniu strony lub rozpoczęciu scenariusza
od początku.

Panel szczegółów pokazuje dominujący protokół, usługę i flagę oraz statystyki
wybranych cech KDD99, między innymi bajty źródła i celu, liczbę połączeń oraz
udział błędów SYN. Są to zagregowane cechy rekordów, a nie podgląd zawartości
pakietów.

Zakładka **Ocena modelu** zawiera accuracy, liczniki błędów, rozkład klas
i macierz pomyłek. Oddzielenie tej zakładki jest celowe: etykiety rzeczywiste
są znane w eksperymencie, ale nie byłyby dostępne w prawdziwym monitoringu.

Model nie otrzymuje rzeczywistych etykiet jako cech wejściowych.

## Dlaczego scenariusz zawiera 4 900 rekordów

Liczba 4 900 dotyczy wyłącznie demonstracji w aplikacji, a nie końcowej oceny
modelu. Scenariusz składa się z 98 partii po 50 rekordów, dlatego przy domyślnym
tempie trwa 98 sekund. Zawiera:

- 2 400 rekordów ruchu `Normal` rozdzielonych między fazy zagrożeń,
- 500 rekordów `Probe`,
- 1 200 rekordów `DoS`,
- 600 rekordów `R2L`,
- 200 rekordów `U2R`.

Rekordy są losowane w sposób powtarzalny z oczyszczonego zbioru `corrected`
i układane w fazy. Taki scenariusz ma trzy praktyczne zalety: trwa krócej niż
dwie minuty, zawsze pokazuje również rzadkie klasy `R2L` i `U2R` oraz pozwala
porównywać kolejne uruchomienia na tej samej sekwencji zdarzeń. Odtworzenie
całego surowego zbioru, który ma około 311 tysięcy rekordów, przy 50 rekordach
na sekundę trwałoby około 104 minut i przez znaczną część czasu pokazywałoby
powtarzalny ruch.

Pełny oczyszczony zbiór testowy nie jest pomijany. Polecenie
`python -m ids_kdd99.final_cli` wykorzystuje go do niezależnej końcowej oceny
modelu. Zakładka **Ocena modelu** w dashboardzie opisuje natomiast wynik na
4 900 rekordach scenariusza, aby pozostał zgodny z tym, co użytkownik właśnie
obserwuje.

## Ograniczenia

Aplikacja nie przechwytuje prawdziwych pakietów sieciowych i nie jest gotowym
produkcyjnym systemem bezpieczeństwa. KDD99 nie zawiera adresów IP ani
rzeczywistych znaczników czasu, dlatego aplikacja nie może wskazać lub
zablokować źródła ataku. Czas przedstawiony na ekranie jest czasem symulacji,
a nie znacznikiem czasu z danych. Aplikacja demonstruje proces wykrycia
i obsługi incydentu oraz pozwala osobno ocenić błędy modelu. Priorytety klas
mają charakter demonstracyjny i nie zastępują oceny ryzyka w konkretnym
środowisku sieciowym.
