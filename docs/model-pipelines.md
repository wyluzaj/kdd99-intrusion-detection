# Pipeline’y modeli i walidacja

## Porównywane algorytmy

Projekt porównuje sześć klasyfikatorów:

1. Decision Tree,
2. Random Forest,
3. k-Nearest Neighbors,
4. Logistic Regression,
5. Gaussian Naive Bayes,
6. Multi-layer Perceptron.

Każdy klasyfikator jest połączony z odpowiednim preprocesorem w jednym
obiekcie `Pipeline`. Parametry modeli pozostają domyślne. Dla algorytmów
losowych ustawiono jedynie `random_state=42`, aby wyniki były powtarzalne.

## Warianty preprocessingu

| Model | Skalowanie liczb | Reprezentacja po kodowaniu |
|---|---|---|
| Decision Tree | nie | rzadka |
| Random Forest | nie | rzadka |
| k-NN | tak | rzadka |
| Logistic Regression | tak | rzadka |
| Gaussian Naive Bayes | nie | gęsta |
| MLP | tak | rzadka |

Gaussian Naive Bayes otrzymuje gęstą macierz, ponieważ nie obsługuje macierzy
rzadkich. Pozostałe modele korzystają z reprezentacji ograniczającej zużycie
pamięci.

## Walidacja krzyżowa

Wszystkie modele będą oceniane na identycznych podziałach:

```python
StratifiedKFold(
    n_splits=5,
    shuffle=True,
    random_state=42,
)
```

Stratyfikacja jest istotna ze względu na bardzo małą klasę U2R. W zbiorze
bazowym po czyszczeniu znajdują się 52 takie rekordy, więc każdy fold nadal
może zawierać przykłady tej klasy.

## Metryki

W każdej iteracji zostaną zapisane:

- macro F1,
- macro precision,
- macro recall,
- weighted F1,
- balanced accuracy,
- F1 każdej klasy,
- recall każdej klasy,
- czas treningu,
- czas predykcji.

Głównym kryterium wyboru pozostaje średnie macro F1 z pięciu foldów.
