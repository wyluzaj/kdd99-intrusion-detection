# Preprocessing danych

## Rozdzielenie danych

Po czyszczeniu dane są dzielone na:

- `X` — wyłącznie cechy opisujące połączenie,
- `y` — ogólną klasę `Normal`, `DoS`, `Probe`, `R2L` albo `U2R`.

Kolumny `attack_type` i `attack_class` nie mogą znaleźć się w `X`, ponieważ
zawierają prawidłową odpowiedź. Ich użycie jako cech spowodowałoby wyciek
etykiety i sztucznie wysokie wyniki.

## Cechy kategoryczne

Do cech kategorycznych należą:

- `protocol_type`,
- `service`,
- `flag`.

Są kodowane przez `OneHotEncoder` z opcją `handle_unknown="ignore"`. Dzięki
temu kategoria występująca dopiero w `corrected` nie zatrzyma działania modelu.

## Cechy liczbowe

Brakujące wartości liczbowe są uzupełniane medianą. Dla modeli wrażliwych na
skalę wartości, takich jak k-NN, regresja logistyczna i MLP, stosowany będzie
`StandardScaler`. Modele drzewiaste nie wymagają skalowania.

## Ochrona przed wyciekiem danych

Preprocessor nie jest dopasowywany przed walidacją krzyżową. Zostanie
umieszczony w obiekcie `Pipeline` razem z klasyfikatorem:

```text
fold treningowy
    → dopasowanie imputacji, kodowania i skalowania
    → trening klasyfikatora

fold walidacyjny
    → transformacja wcześniej dopasowanym preprocesorem
    → predykcja
```

W ten sposób statystyki i kategorie foldu walidacyjnego nie wpływają na proces
uczenia.

## Weryfikacja na rzeczywistych danych

Preprocessor dopasowany wyłącznie na oczyszczonym zbiorze bazowym utworzył
116 cech po zakodowaniu kategorii. Oba zbiory otrzymały identyczny schemat:

| Zbiór | Przed transformacją | Po transformacji |
|---|---:|---:|
| Bazowy | 145 586 × 39 | 145 586 × 116 |
| `corrected` | 70 015 × 39 | 70 015 × 116 |

W obu przypadkach wynik ma postać rzadkiej macierzy CSR, co ogranicza zużycie
pamięci przez kolumny powstałe w wyniku one-hot encodingu.
