# Przygotowanie danych KDD Cup 1999

## Wymagane pliki

Do wykonania projektu potrzebne są dwa pliki:

| Plik | Zastosowanie |
|---|---|
| `kddcup.data_10_percent_corrected` | walidacja krzyżowa i trening końcowego modelu |
| `corrected` | niezależny test końcowego modelu i symulacja w aplikacji |

Pomocniczo można pobrać również `kddcup.names` oraz
`training_attack_types`, ale program nie będzie od nich zależał.

Oficjalne pliki są dostępne na stronie konkursu KDD Cup 1999:

- <http://kdd.org/cupfiles/KDDCupData/1999/kddcup.data_10_percent.zip>
- <http://kdd.org/cupfiles/KDDCupData/1999/corrected.zip>
- <http://kdd.org/cupfiles/KDDCupData/1999/kddcup.names>
- <http://kdd.org/cupfiles/KDDCupData/1999/training_attack_types>

## Lokalizacja

Rozpakowane pliki należy umieścić w następującym katalogu:

```text
data/raw/
├── kddcup.data_10_percent_corrected
└── corrected
```

Nazwa archiwum zawiera fragment `kddcup.data_10_percent.zip`, natomiast
znajdujący się w nim rozpakowany plik może mieć nazwę
`kddcup.data_10_percent_corrected`. Loader nie uzależnia działania od nazwy
pliku.

Katalog `data/` jest ignorowany przez Git. Pliki nie zostaną wysłane do
repozytorium GitHub.

Loader obsługuje również pojedynczy plik skompresowany jako `.gz` albo `.zip`.
Każdy wiersz musi zawierać 41 cech i szczegółową etykietę jako ostatnią,
42. kolumnę.
