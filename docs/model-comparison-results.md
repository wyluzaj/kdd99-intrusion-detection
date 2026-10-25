# Wyniki porównania modeli

## Warunki eksperymentu

Eksperyment końcowy wykonano 25 października 2026 roku na oczyszczonym zbiorze
`kddcup.data_10_percent_corrected`. Plik wejściowy miał sumę SHA-256:

```text
F8C8267EBCD9C0ED1FD7D6277FE5BFFF8732E9B7DB8E61B873542B2A534B6F9A
```

Po usunięciu duplikatów i dwóch cech stałych do walidacji wykorzystano
145 586 rekordów oraz 39 cech. Każdy model oceniono na tych samych pięciu
stratyfikowanych podziałach z `random_state=42`. Łącznie wykonano 30
dopasowań. Zbiór `corrected` nie uczestniczył w tym porównaniu i pozostaje
niezależnym zbiorem testowym.

## Ranking

| Miejsce | Model | Macro F1 | Odch. std. | Macro precision | Macro recall | Weighted F1 |
|---:|---|---:|---:|---:|---:|---:|
| 1 | Random Forest | 0,9432 | 0,0208 | 0,9719 | 0,9210 | 0,9993 |
| 2 | MLP | 0,9215 | 0,0194 | 0,9393 | 0,9095 | 0,9987 |
| 3 | k-NN | 0,9084 | 0,0109 | 0,9542 | 0,8826 | 0,9982 |
| 4 | Decision Tree | 0,9001 | 0,0121 | 0,8963 | 0,9060 | 0,9989 |
| 5 | Logistic Regression | 0,8940 | 0,0439 | 0,9369 | 0,8694 | 0,9969 |
| 6 | Gaussian Naive Bayes | 0,3505 | 0,0782 | 0,3888 | 0,5046 | 0,7126 |

Ranking utworzono przede wszystkim według średniego macro F1. Weighted F1
jest bardzo wysoki dla pierwszych pięciu modeli, ale ze względu na silne
niezrównoważenie klas nadmiernie odzwierciedla wyniki klas większościowych.
Dlatego nie był głównym kryterium wyboru.

## Czułość klas

| Model | Normal | DoS | Probe | R2L | U2R |
|---|---:|---:|---:|---:|---:|
| Random Forest | 0,9998 | 0,9999 | 0,9911 | 0,9580 | 0,6564 |
| MLP | 0,9993 | 0,9997 | 0,9869 | 0,9470 | 0,6145 |
| k-NN | 0,9989 | 0,9995 | 0,9747 | 0,9419 | 0,4982 |
| Decision Tree | 0,9992 | 0,9998 | 0,9887 | 0,9660 | 0,5764 |
| Logistic Regression | 0,9981 | 0,9990 | 0,9559 | 0,8939 | 0,5000 |
| Gaussian Naive Bayes | 0,5684 | 0,9794 | 0,1746 | 0,1081 | 0,6927 |

Najtrudniejszą klasą jest U2R, która po czyszczeniu ma tylko 52 przykłady.
Random Forest osiąga najlepszy kompromis między klasami. GaussianNB uzyskuje
wysoki recall U2R, lecz jego F1 dla U2R wynosi tylko 0,0794, co wskazuje na
dużą liczbę fałszywych alarmów; sam recall nie wystarcza więc do uznania tego
modelu za dobry.

## Czas wykonania

| Model | Średni trening foldu [s] | Średnia ocena foldu [s] |
|---|---:|---:|
| Random Forest | 20,37 | 2,08 |
| MLP | 148,06 | 2,49 |
| k-NN | 1,67 | 265,82 |
| Decision Tree | 2,64 | 1,76 |
| Logistic Regression | 19,33 | 3,16 |
| Gaussian Naive Bayes | 1,91 | 2,76 |

Czasy zależą od komputera i służą do porównania względnego. k-NN praktycznie
nie ponosi kosztu uczenia, ale ma zdecydowanie najdroższą predykcję. Ogranicza
to jego przydatność w aplikacji IDS przetwarzającej strumień rekordów.

## Wniosek

Random Forest jest kandydatem do dalszej oceny, ponieważ zajął pierwsze
miejsce według macro F1, osiągnął najwyższy recall U2R spośród modeli o dobrej
ogólnej jakości i ma znacznie krótszy czas predykcji niż k-NN. Nie jest to
jeszcze wynik końcowy: przed wyborem modelu do aplikacji należy dopasować go
na całym zbiorze treningowym i jednokrotnie ocenić na niezależnym zbiorze
`corrected`.

Pełne wyniki foldów i manifest eksperymentu znajdują się w śledzonym katalogu
`reports/experiments/model-comparison/`. Manifest wiąże tabele z wersją kodu,
środowiskiem, konfiguracją oraz sumą SHA-256 danych wejściowych.
