# Uruchamianie aplikacji w Dockerze

Docker Compose uruchamia kompletną aplikację w dwóch kontenerach:

- `backend` — API FastAPI z modelem IDS;
- `frontend` — statyczna aplikacja React serwowana przez Nginx.

Nginx przekazuje żądania `/api/*` oraz `/health` do backendu. Dzięki temu
przeglądarka korzysta z jednego adresu aplikacji i nie wymaga osobnej
konfiguracji adresu API.

## Wymagane pliki lokalne

Przed uruchomieniem muszą istnieć:

```text
artifacts/final-model/random_forest.joblib
data/raw/kddcup.data_10_percent_corrected
data/raw/corrected
```

Katalogi `artifacts/` i `data/` są montowane w kontenerze backendu tylko do
odczytu. Nie trafiają do obrazu ani do repozytorium Git.

## Uruchomienie

Należy uruchomić Docker Desktop, a następnie w katalogu projektu wykonać:

```powershell
docker compose up --build
```

Po uzyskaniu przez usługi stanu gotowości dostępne są:

- konsola IDS: <http://127.0.0.1:8080>;
- dokumentacja API: <http://127.0.0.1:8001/docs>;
- kontrola gotowości: <http://127.0.0.1:8080/health>.

Pierwsze uruchomienie scenariusza demonstracyjnego może potrwać dłużej,
ponieważ backend wczytuje i przygotowuje lokalne zbiory KDD99. Kolejne
wywołania korzystają z danych przechowywanych w pamięci procesu.

Usługi można uruchomić w tle poleceniem:

```powershell
docker compose up --build --detach
```

Stan i logi można sprawdzić poleceniami:

```powershell
docker compose ps
docker compose logs --follow
```

Aplikację zatrzymuje i usuwa utworzone kontenery oraz sieć polecenie:

```powershell
docker compose down
```

## Zmiana portów

Domyślne porty można zmienić w lokalnym pliku `.env`, na przykład:

```dotenv
IDS_WEB_PORT=8090
IDS_API_PORT=8002
```

Porty są publikowane wyłącznie na lokalnym interfejsie `127.0.0.1`. Dzięki temu
demonstracyjny interfejs i API nie są bez dodatkowej konfiguracji dostępne dla
innych urządzeń w sieci.

Plik `.env` jest lokalny i nie należy go dodawać do repozytorium. Port API
domyślnie ustawiono na `8001`, aby nie kolidował z backendem uruchomionym
bezpośrednio poleceniem `uvicorn` na porcie `8000`.
