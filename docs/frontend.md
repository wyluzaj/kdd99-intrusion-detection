# Frontend React

Frontend w katalogu `frontend/` jest docelową konsolą operatora dla backendu
FastAPI. Po otwarciu pobiera stan serwera, informacje o modelu oraz katalog
dostępnych zakresów. Użytkownik wybiera spójne okno 5000 lub 10000 rekordów
albo pełny test i nie wpisuje ręcznie 41 cech.

Wybrany fragment jest liczony przez backend w sesji asynchronicznej, a następnie
animowany lokalnie przez React. Ekran nie jest cyklicznie przeładowywany.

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

- postęp scenariusza oraz bieżącą partię 50 rekordów;
- udział indywidualnych predykcji innych niż `Normal` w ostatniej partii;
- aktywny incydent z klasą, pewnością i zaleceniem;
- przesuwany wykres indywidualnych predykcji z klasą i pewnością;
- ostatnie wykryte epizody.

Przyciski pozwalają wstrzymać, wznowić i rozpocząć demonstrację od początku.
Wykres pokazuje 60, 100 albo 200 ostatnich decyzji modelu. Po zatrzymaniu
odtwarzania suwak pozwala wrócić do wcześniejszego fragmentu, a kliknięcie
punktu pokazuje numer rekordu, klasę i pewność predykcji.

### Rejestr incydentów

Rejestr zawiera jeden wpis dla całego epizodu, a nie osobny alarm dla każdego
rekordu. Każda predykcja ataku jest jednak wykryciem, a wpis łączy wyłącznie
sąsiadujące wykrycia tej samej klasy. Operator może potwierdzić incydent i zamknąć go po zakończeniu
epizodu. Statusy są stanem lokalnej sesji przeglądarki i nie są jeszcze
zapisywane w bazie danych.

### Model i jakość

Widok pokazuje wersję i skrót SHA-256 aktywnego modelu, liczbę cech oraz rozkład
predykcji. Accuracy, fałszywe alarmy i pominięte ataki dotyczą wybranego zakresu.
Oficjalne wyniki pełnego testu pozostają w raportach eksperymentalnych.

## Kontrola jakości

```powershell
cd frontend
npm run typecheck
npm run test
npm run build
```

Build produkcyjny trafia do ignorowanego katalogu `frontend/dist/`.
