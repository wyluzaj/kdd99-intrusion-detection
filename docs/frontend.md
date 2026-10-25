# Frontend React

Frontend w katalogu `frontend/` jest docelową konsolą operatora dla backendu
FastAPI. Po otwarciu automatycznie pobiera stan serwera, informacje o modelu
oraz przygotowany scenariusz 4900 rekordów. Użytkownik nie wybiera liczby
rekordów i nie wpisuje ręcznie 41 cech.

Scenariusz jest liczony przez backend tylko przy pierwszym żądaniu, a następnie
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

Konsola będzie dostępna pod `http://127.0.0.1:5173`. Pierwsze otwarcie może
trwać kilka sekund, ponieważ backend czyści dane, wybiera rekordy scenariusza
i wykonuje predykcje. Kolejne pobrania korzystają z pamięci procesu API.

Adres backendu można zmienić w `frontend/.env`:

```text
VITE_API_URL=http://127.0.0.1:8000
```

## Widoki

### Monitoring

Monitoring uruchamia się automatycznie i pokazuje:

- postęp scenariusza oraz bieżącą partię 50 rekordów;
- udział predykcji innych niż `Normal` i próg alarmowy 25%;
- aktywny incydent z klasą, pewnością i zaleceniem;
- wykres natężenia alarmów;
- ostatnie wykryte epizody.

Przyciski pozwalają wstrzymać, wznowić i rozpocząć demonstrację od początku.

### Rejestr incydentów

Rejestr zawiera jeden wpis dla całego epizodu, a nie osobny alarm dla każdego
rekordu. Operator może potwierdzić incydent i zamknąć go po zakończeniu
epizodu. Statusy są stanem lokalnej sesji przeglądarki i nie są jeszcze
zapisywane w bazie danych.

### Model i jakość

Widok pokazuje wersję i skrót SHA-256 aktywnego modelu, liczbę cech oraz rozkład
predykcji. Accuracy, fałszywe alarmy i pominięte ataki dotyczą wyłącznie 4900
rekordów demonstracji. Oficjalne wyniki pełnego testu pozostają w raportach
eksperymentalnych.

## Kontrola jakości

```powershell
cd frontend
npm run typecheck
npm run test
npm run build
```

Build produkcyjny trafia do ignorowanego katalogu `frontend/dist/`.
