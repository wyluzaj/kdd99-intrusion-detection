# Plan realizacji projektu

## 1. Pozyskanie i wczytanie danych

- wykorzystanie `kddcup.data_10_percent` jako zbioru bazowego,
- wykorzystanie `corrected` wyłącznie jako zewnętrznego zbioru testowego,
- walidacja liczby kolumn i etykiet,
- mapowanie szczegółowych nazw ataków na pięć klas.

## 2. Analiza i czyszczenie danych

- opis liczebności klas i typów cech,
- wykrycie brakujących lub nieprawidłowych wartości,
- usunięcie dokładnych duplikatów,
- usunięcie ze zbioru testowego rekordów obecnych także w zbiorze bazowym,
- usunięcie kolumn stałych,
- zapis statystyk czyszczenia umożliwiających opisanie procesu w pracy.

## 3. Preprocessing

- kodowanie cech kategorycznych przez `OneHotEncoder`,
- skalowanie cech numerycznych dla modeli, które tego wymagają,
- umieszczenie preprocessingu wewnątrz pipeline’ów scikit-learn,
- niedopuszczenie do dopasowania transformacji na foldzie walidacyjnym.

## 4. Porównanie algorytmów

Porównane zostaną:

- Decision Tree,
- Random Forest,
- k-Nearest Neighbors,
- Logistic Regression,
- Gaussian Naive Bayes,
- Multi-layer Perceptron.

Każdy algorytm otrzyma te same podziały utworzone przez pięciokrotną
`StratifiedKFold` z tasowaniem i `random_state=42`.

## 5. Metryki i wybór modelu

Głównym kryterium będzie średnie macro F1. Dodatkowo zostaną zapisane:

- odchylenie standardowe macro F1,
- macro precision i macro recall,
- weighted F1 i balanced accuracy,
- F1 i recall dla każdej klasy,
- czas treningu i predykcji.

Przy prawie identycznym macro F1 rozstrzygające będą kolejno: macro recall,
recall dla U2R, recall dla R2L, stabilność między foldami i czas predykcji.

## 6. Model końcowy i test zewnętrzny

- utworzenie nowego pipeline’u zwycięskiego algorytmu,
- trening na całym oczyszczonym zbiorze bazowym,
- jednorazowa ocena na `corrected`,
- zapis modelu jako artefaktu `.joblib` poza repozytorium Git.

## 7. Aplikacja

Prototyp Streamlit odtwarza rekordy z `corrected` jako symulowany strumień
i pozwala zweryfikować sposób prezentowania incydentów. Docelowa aplikacja
będzie rozdzielona na backend FastAPI, frontend React oraz kontenery Docker.
Backend udostępnia wersjonowane endpointy predykcji, natomiast frontend będzie
odpowiadał za konsolę operatora. Aplikacja nie trenuje modelu ani nie
przechwytuje prawdziwych pakietów sieciowych.

## 8. Dokumentacja i testy

Każdy etap otrzyma testy automatyczne, opis sposobu uruchomienia oraz wyniki
potrzebne do przygotowania części badawczej pracy inżynierskiej.
