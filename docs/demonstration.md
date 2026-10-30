# Scenariusz demonstracji aplikacji

Poniższy przebieg pozwala w około pięć minut pokazać kompletny rezultat części
aplikacyjnej pracy: uruchomienie dwóch usług, identyfikację modelu, monitoring,
wykrycie incydentu i ocenę wyników.

## Przygotowanie przed prezentacją

W lokalnych katalogach muszą znajdować się model i zbiory wymienione w
[`docker.md`](docker.md). Docker Desktop powinien być uruchomiony. W katalogu
projektu należy wykonać:

```powershell
docker compose up --build --detach
docker compose ps
```

Obie usługi powinny uzyskać status `healthy`. Następnie należy otworzyć
<http://127.0.0.1:8080>.

## Przebieg prezentacji

1. **Architektura.** Wyjaśnić, że React prezentuje konsolę operatora, Nginx
   serwuje frontend i przekazuje żądania, a FastAPI korzysta z wcześniej
   wytrenowanego pipeline'u Random Forest. Aplikacja nie trenuje modelu.
2. **Identyfikacja modelu.** W widoku „Model i wyniki” pokazać wersję modelu,
   skrót artefaktu, 41 cech wejściowych i 39 cech używanych przez model.
3. **Wybór danych.** Uruchomić krótką analizę pierwszych 5000 rekordów i
   wskazać zakres źródłowy zwrócony przez backend.
4. **Ruch normalny.** W monitoringu wskazać, że każdy rekord jest klasyfikowany
   osobno, a sąsiednie rekordy tej samej klasy tworzą ciągły pasek. Partie po 50
   służą wyłącznie płynnej prezentacji. Przeciągnąć wykres podczas odtwarzania i
   zmienić skalę kółkiem myszy.
5. **Wykrycie.** Po pierwszej predykcji innej niż `Normal` kliknąć klasę ataku na
   osi Y, aby przejść do ostatniego incydentu tej klasy, a kolejnymi kliknięciami
   do wcześniejszych. Wskazać pasek incydentu, aby pokazać jego numer, liczbę
   zdarzeń i pewność. Wyjaśnić, że nie istnieje próg liczby alarmów wymagany do
   utworzenia incydentu.
6. **Obsługa incydentu.** Kliknąć kartę ostatniego wykrycia, aby otworzyć
   odpowiadający mu wpis w rejestrze, omówić dowody i zalecane działanie, pokazać
   tabelę rekordów, dodać notatkę, potwierdzić incydent, a po zakończeniu
   epizodu zmienić jego status na zamknięty.
7. **Ocena.** Wyjaśnić, że metryki w interfejsie dotyczą wybranego fragmentu,
   natomiast oficjalna ocena pracy została wykonana na pełnym, oczyszczonym
   zbiorze `corrected` i jest zapisana w raportach.

Przyciski „Wstrzymaj” i „Wznów” pozwalają zatrzymać scenariusz podczas
omawiania widoku. „Od początku” przywraca stan początkowy bieżącej analizy.

## Najważniejsze zastrzeżenie

KDD99 nie zawiera adresów IP ani rzeczywistych znaczników czasu. Demonstracja
odtwarza cechy połączeń ze zbioru testowego i pokazuje proces klasyfikacji oraz
obsługi incydentu. Nie należy przedstawiać jej jako narzędzia przechwytującego
bieżące pakiety lub blokującego źródło ataku.

## Diagnostyka

Jeżeli interfejs zgłosi brak danych demonstracyjnych, należy sprawdzić pliki w
`data/raw/` i wartości `IDS_TRAINING_PATH` oraz `IDS_TEST_PATH`. Stan modelu
można sprawdzić pod <http://127.0.0.1:8001/api/v1/model>, a logi poleceniem:

```powershell
docker compose logs --tail 100
```

Po prezentacji usługi można zatrzymać poleceniem:

```powershell
docker compose down
```
