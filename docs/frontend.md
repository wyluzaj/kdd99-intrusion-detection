# Frontend React — XNetwork

Frontend w katalogu `frontend/` jest konsolą operatora XNetwork dla backendu
FastAPI. Po otwarciu pobiera stan serwera, informacje o modelu oraz katalog
dostępnych zakresów. Użytkownik wybiera spójne okno 5000 lub 10000 rekordów
albo pełny test i nie wpisuje ręcznie 41 cech.

Wybrany fragment jest liczony przez backend w sesji asynchronicznej, a następnie
animowany lokalnie przez React. Ekran nie jest cyklicznie przeładowywany.
Niezależnie od wybranego zakresu odtwarzanie trwa około 90 sekund, czyli tyle
co analiza 5000 rekordów. Czas przygotowania wyniku przez backend może być
dłuższy dla większego zbioru.

## Uruchomienie

Backend i frontend uruchamia się w dwóch terminalach. W pierwszym:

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

Monitoring uruchamia się automatycznie i pokazuje:

- postęp analizy nad wykresem;
- udział indywidualnych predykcji innych niż `Normal` w ostatnich 50 rekordach;
- klasę aktywnego incydentu;
- przesuwany wykres indywidualnych predykcji z klasą i pewnością;
- ostatnie wykryte epizody.

Przyciski pozwalają wstrzymać, wznowić i rozpocząć analizę od początku.
Wykres ma postać ciągłej linii schodkowej: poziomy odcinek pokazuje klasę
rekordu, pionowy skok jej zmianę, a markery wyróżniają wykrycia ataków.
Przeciągnięcie myszą pozwala wrócić do wcześniejszego fragmentu również podczas
odtwarzania, kółko myszy zmienia skalę, a wskazanie lub kliknięcie rekordu
pokazuje jego numer, klasę i pewność. Zdarzenie kółka jest obsługiwane przez
wykres i nie przewija ani nie skaluje całej strony. Podwójne kliknięcie albo przycisk „Powrót
do bieżącego” przywraca śledzenie najnowszych decyzji. Kliknięcie markera ataku
wyróżnia powiązany incydent w sekcji „Ostatnie wykrycia”, również gdy wybrany
epizod jest starszy niż trzy najnowsze pozycje. Cała karta jest klikalna i
otwiera dokładnie ten incydent w rejestrze.

### Rejestr incydentów

Rejestr zawiera jeden wpis dla całego epizodu, a nie osobny alarm dla każdego
rekordu. Każda predykcja ataku jest jednak wykryciem, a wpis łączy wyłącznie
sąsiadujące wykrycia tej samej klasy. Operator może potwierdzić incydent,
zamknąć go po zakończeniu epizodu i dodać do niego notatkę. Statusy i notatki
są stanem bieżącej analizy w przeglądarce. Są czyszczone po odświeżeniu strony,
rozpoczęciu nowej analizy albo użyciu przycisku „Od początku” i nie są
zapisywane w bazie danych.
Rejestr można uporządkować od najnowszych wpisów albo według typu incydentu.
Jeżeli operator wybierze konkretny wpis, pozostaje on pierwszym elementem listy
również wtedy, gdy monitoring wykrywa kolejne zdarzenia.

### Model i wyniki

Widok pokazuje wersję i skrót SHA-256 aktywnego modelu, liczbę cech oraz rozkład
predykcji. Accuracy, fałszywe alarmy i pominięte ataki dotyczą wybranego zakresu.
Oficjalne wyniki pełnego testu pozostają w raportach eksperymentalnych.

Przełącznik w panelu bocznym pozwala wybrać jasny albo ciemny motyw. Wybór jest
zapamiętywany w przeglądarce, a przy pierwszym uruchomieniu aplikacja respektuje
preferencję systemową.

## Kontrola jakości

```powershell
cd frontend
npm run typecheck
npm run test
npm run build
```

Build produkcyjny trafia do ignorowanego katalogu `frontend/dist/`.
