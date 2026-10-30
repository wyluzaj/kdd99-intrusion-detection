# Frontend React — XNetwork

Frontend w katalogu `frontend/` jest konsolą operatora XNetwork dla backendu
FastAPI. Po otwarciu pobiera stan serwera, informacje o modelu oraz katalog
dostępnych zakresów. Użytkownik wybiera pierwsze 5000 lub 10 000 rekordów
albo pełny test i nie wpisuje ręcznie 41 cech.

Wybrany fragment jest liczony przez backend w sesji asynchronicznej, a następnie
animowany lokalnie przez React. Ekran nie jest cyklicznie przeładowywany.
Takie rozwiązanie przyjęto na potrzeby demonstracji: gotowy wynik umożliwia
wstrzymanie, zmianę tempa i przejście do końca analizy. W rzeczywistym systemie
ruch sieciowy byłby analizowany na bieżąco.
Każdy zakres jest odtwarzany w tym samym tempie: jedna partia 50 rekordów na
sekundę (`interval_ms` z backendu), czyli 5000 rekordów w około 1:40, 10000 w
około 3:20, a pełny test w około 23 minuty. Selektor 1×/5×/20× mnoży to tempo
jednakowo dla wszystkich zakresów, a przycisk „Przejdź do końca” od razu kończy
odtwarzanie i odblokowuje wyniki. Czas przygotowania wyniku przez backend może
być dłuższy dla większego zbioru.

Backend prowadzi jedną analizę naraz. Jeśli po odświeżeniu strony albo w drugiej
karcie analiza nadal trwa, kliknięcie „Rozpocznij analizę” dołącza do niej, a
wynik dotyczy zakresu wybranego przy jej uruchomieniu. Błąd analizy jest
pokazywany na ekranie wyboru zakresu, a ekran błędu połączenia pojawia się tylko
wtedy, gdy backend przestaje odpowiadać.

## Uruchomienie

Całą aplikację uruchamia jedno polecenie opisane w [`docker.md`](docker.md):

```powershell
docker compose up --build
```

Konsola będzie dostępna pod `http://127.0.0.1:8080`.

### Tryb programistyczny

Podczas pracy nad kodem backend i frontend można uruchomić bez Dockera, w dwóch
terminalach. W pierwszym:

```powershell
.\.venv\Scripts\Activate.ps1
uvicorn ids_kdd99.api:app --reload
```

W drugim:

```powershell
cd frontend
npm install
npm run dev
```

Konsola będzie dostępna pod `http://127.0.0.1:5173`. Sam ekran wyboru nie
uruchamia predykcji. Po wskazaniu zakresu frontend pokazuje rzeczywisty postęp
analizy i przechodzi do monitoringu po pobraniu wyniku.

Adres backendu można zmienić w `frontend/.env`:

```text
VITE_API_URL=http://127.0.0.1:8000
```

## Widoki

### Monitoring

Monitoring uruchamia się automatycznie i odtwarza historyczne rekordy KDD Cup
1999. Aplikacja nie przechwytuje ruchu sieciowego na żywo. Widok pokazuje:

- pasek stanu z postępem i pozostałym czasem, liczbą wykrytych ataków oraz liczbą
  incydentów do przejrzenia;
- przesuwany wykres klasyfikacji kolejnych rekordów;
- ostatnie wykryte epizody;
- skumulowaną liczbę wykryć według klasy, liczoną wyłącznie z predykcji.

Przyciski pozwalają wstrzymać, wznowić, zmienić tempo, przejść do końca i
rozpocząć analizę od początku.
Każda klasa ma na wykresie własny wiersz. Rekord jest wąskim prostokątem, a
sąsiednie rekordy tej samej klasy tworzą jeden ciągły pasek, dzięki czemu serie
ataków są widoczne od razu.
Przeciągnięcie myszą pozwala wrócić do wcześniejszego fragmentu również podczas
odtwarzania, kółko myszy zmienia skalę, a wskazanie paska ataku pokazuje numer
incydentu, klasę, liczbę zdarzeń i pewność. Wykres działa na poziomie incydentów,
a szczegóły pojedynczych rekordów znajdują się w rejestrze. Zdarzenie kółka jest
obsługiwane przez wykres i nie przewija ani nie skaluje całej strony. Podwójne
kliknięcie albo przycisk „Powrót do najnowszych” przywraca śledzenie najnowszych
decyzji. Kliknięcie paska ataku zaznacza cały incydent białą ramką wewnątrz paska
i wyróżnia go w sekcji „Ostatnie wykrycia”, również gdy wybrany epizod jest
starszy niż trzy najnowsze pozycje. Cała karta jest klikalna i
otwiera dokładnie ten incydent w rejestrze. Kliknięcie klasy ataku na osi Y
przewija wykres do ostatniego wykrytego incydentu tej klasy i ustawia go na środku
wykresu, a kolejne kliknięcia cofają do wcześniejszych incydentów. Po najstarszym
wraca najnowszy, a klasa bez wykryć jest nieaktywna.

### Rejestr incydentów

Rejestr zawiera jeden wpis dla całego epizodu, a nie osobny alarm dla każdego
rekordu. Każda predykcja ataku jest jednak wykryciem, a wpis łączy wyłącznie
sąsiadujące wykrycia tej samej klasy. Operator może potwierdzić incydent,
zamknąć go po zakończeniu epizodu i dodać do niego notatkę. Statusy i notatki
są stanem bieżącej analizy w przeglądarce. Są czyszczone po odświeżeniu strony,
rozpoczęciu nowej analizy albo użyciu przycisku „Od początku” i nie są
zapisywane w bazie danych.
Rejestr można uporządkować od najnowszych lub najstarszych wpisów, według
priorytetu, liczby zdarzeń, najwyższej lub najniższej pewności albo typu incydentu oraz zawęzić
według typu ataku i statusu. Filtry działają również na zakładce „Z notatkami”,
która zbiera incydenty z zapisaną notatką i pokazuje jej pierwszy wiersz. Lista
jest podzielona na strony po 50 wpisów, a zmiana sortowania, filtrów lub zakładki
wraca do pierwszej strony.

Aplikacja jest prototypem. Pewność to ocena modelu, a nie potwierdzenie ataku:
w rzeczywistym systemie prawdziwa klasa nie jest znana, dlatego incydent musi
zweryfikować operator. Ocenę jakości można policzyć wyłącznie dzięki etykietom
zbioru KDD Cup 1999 i dlatego rejestr celowo nie oznacza pojedynczych wpisów
jako trafnych lub fałszywych.

Kliknięcie wpisu pokazuje podsumowanie dowodów, w tym liczbę podejrzanych
rekordów, oraz notatkę. Przycisk „Pokaż rekordy” rozwija tabelę cech każdego rekordu incydentu,
po 50 wierszy naraz. Podczas odtwarzania tabela obejmuje tylko rekordy już
przeanalizowane i nie zawiera prawdziwych etykiet zbioru. Otwarty wpis pozostaje
pierwszym elementem każdej strony również wtedy, gdy monitoring wykrywa kolejne
zdarzenia. „Zamknij
notatkę” zwija wyłącznie edytor: szczegóły incydentu pozostają widoczne, a notatkę
można ponownie otworzyć przyciskiem „Edytuj notatkę” albo „Dodaj notatkę”. Ponowne
kliknięcie wpisu zwija szczegóły, przywraca go na miejsce wynikające z aktywnego
sortowania i przewija widok na początek listy. Niezapisane zmiany są zachowywane automatycznie przy zamknięciu,
przejściu do innego wpisu i opuszczeniu widoku, a zapisanie pustej notatki usuwa
ją. Otwarcie incydentu z sekcji „Ostatnie wykrycia” czyści filtry, które by go
ukrywały. Zapis notatki, zmiana statusu i eksport są potwierdzane krótkim
komunikatem.

„Eksportuj CSV” zapisuje wszystkie dotychczasowe incydenty, niezależnie od
filtrów, razem ze statusami i notatkami. Plik ma kodowanie UTF-8 z BOM i separator
średnik, dzięki czemu otwiera się poprawnie w polskim Excelu.

### Model i wyniki

Po przetworzeniu wszystkich rekordów widok pokazuje accuracy, macro F1, fałszywe
alarmy, pominięte ataki, rozkład predykcji, macierz pomyłek oraz precyzję,
czułość, F1 i liczność każdej klasy. Metryka bez zdefiniowanej wartości jest
oznaczana kreską, a macro F1 obejmuje klasy obecne w wybranym zakresie. Wartości
te dotyczą wybranego zakresu, a oficjalne wyniki pełnego testu pozostają w
raportach eksperymentalnych. Poniżej znajdują się wersja i skrót SHA-256
aktywnego modelu, liczba cech oraz tryb, liczba rekordów i fragment zbioru
bieżącej analizy.

Przełącznik w panelu bocznym pozwala wybrać jasny albo ciemny motyw. Wybór jest
zapamiętywany w przeglądarce, a przy pierwszym uruchomieniu aplikacja respektuje
preferencję systemową. Na szerszych ekranach panel boczny można zwinąć do samych
ikon i ponownie rozwinąć; ten wybór również jest zapamiętywany. Na węższych
ekranach panel jest zwijany automatycznie.

## Kontrola jakości

```powershell
cd frontend
npm run typecheck
npm run test
npm run build
```

Build produkcyjny trafia do ignorowanego katalogu `frontend/dist/`.
