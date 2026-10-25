# Wstępna analiza i czyszczenie danych

Analizę końcową wykonano 25 października 2026 r. przy użyciu loadera i funkcji
czyszczących dostępnych w projekcie.

## Zasady czyszczenia

1. Szczegółowe etykiety znormalizowano i przypisano do pięciu klas.
2. W każdym zbiorze usunięto dokładnie powtarzające się rekordy.
3. Kolumny stałe wykryto wyłącznie na zbiorze bazowym.
4. Ten sam zestaw kolumn usunięto następnie ze zbioru testowego.
5. Ze zbioru testowego usunięto wektory cech występujące także w zbiorze
   bazowym, niezależnie od przypisanej etykiety.

Ostatni krok ogranicza ryzyko zawyżenia wyników przez ocenianie modelu na
rekordach, które mogły uczestniczyć w treningu.

## Zbiór bazowy

Plik: `kddcup.data_10_percent_corrected`

| Wartość | Liczba |
|---|---:|
| Rekordy wejściowe | 494 021 |
| Usunięte duplikaty | 348 435 |
| Rekordy po czyszczeniu | 145 586 |
| Szczegółowe typy ruchu i ataków | 23 |

Rozkład klas po usunięciu duplikatów:

| Klasa | Liczba rekordów |
|---|---:|
| Normal | 87 832 |
| DoS | 54 572 |
| Probe | 2 131 |
| R2L | 999 |
| U2R | 52 |

## Zewnętrzny zbiór testowy

Plik: `corrected`

| Wartość | Liczba |
|---|---:|
| Rekordy wejściowe | 311 029 |
| Usunięte duplikaty wewnętrzne | 233 738 |
| Usunięte wektory cech obecne w zbiorze bazowym | 7 332 |
| Rekordy po czyszczeniu | 69 959 |
| Szczegółowe typy ruchu i ataków | 38 |

Rozkład klas po pełnym czyszczeniu:

| Klasa | Liczba rekordów |
|---|---:|
| Normal | 47 484 |
| DoS | 16 779 |
| Probe | 2 597 |
| R2L | 2 884 |
| U2R | 215 |

## Kolumny stałe

Na zbiorze bazowym wykryto dwie stałe cechy:

- `num_outbound_cmds`,
- `is_host_login`.

Po ich usunięciu oba zbiory zawierają 39 cech, szczegółową etykietę
`attack_type` oraz docelową klasę `attack_class`.

## Wniosek

Zbiory są silnie niezrównoważone, a klasa U2R jest szczególnie rzadka.
Uzasadnia to zastosowanie stratyfikowanej walidacji krzyżowej i macro F1 jako
głównej metryki porównania modeli.
