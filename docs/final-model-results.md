# Końcowy model i test zewnętrzny

## Metodyka

Random Forest, zwycięzca pięciokrotnej walidacji krzyżowej, został dopasowany
na całym oczyszczonym zbiorze bazowym zawierającym 145 586 rekordów. Następnie
wykonano jedną ocenę na 70 015 rekordach niezależnego zbioru `corrected`.
Z testu wcześniej usunięto duplikaty wewnętrzne oraz rekordy obecne również
w zbiorze treningowym.

Takie postępowanie oddziela wybór algorytmu od końcowej oceny jego zdolności
do uogólniania. Zbiór `corrected` nie uczestniczył w wyborze modelu ani
dopasowaniu preprocessingu.

Eksperyment można odtworzyć poleceniem:

```powershell
kdd99-evaluate-final
```

## Metryki globalne

| Metryka | Wynik |
|---|---:|
| Accuracy | 0,9230 |
| Balanced accuracy | 0,5372 |
| Macro precision | 0,8822 |
| Macro recall | 0,5372 |
| Macro F1 | 0,5824 |
| Weighted precision | 0,9259 |
| Weighted recall | 0,9230 |
| Weighted F1 | 0,9070 |

Accuracy jest wysokie, ale nie opisuje poprawnie jakości wykrywania rzadkich
ataków. Różnica między accuracy `0,9230` a macro F1 `0,5824` wynika z silnego
niezrównoważenia klas. Liczna klasa Normal ma duży wpływ na accuracy, podczas
gdy każda klasa ma jednakowy wpływ na macro F1.

Trening trwał około 40,49 s, a predykcja całego zbioru testowego około 1,97 s.
Czasy są zależne od komputera i mają charakter orientacyjny.

## Metryki klas

| Klasa | Precision | Recall | F1 | Liczba rekordów |
|---|---:|---:|---:|---:|
| Normal | 0,9060 | 0,9946 | 0,9482 | 47 504 |
| DoS | 0,9844 | 0,9207 | 0,9515 | 16 779 |
| Probe | 0,8740 | 0,6075 | 0,7168 | 2 604 |
| R2L | 0,9798 | 0,1167 | 0,2086 | 2 913 |
| U2R | 0,6667 | 0,0465 | 0,0870 | 215 |

Model dobrze rozpoznaje Normal i DoS, ale pomija większość ataków R2L i U2R.
Wysokie precision tych klas nie rekompensuje bardzo niskiego recall: model
rzadko zgłasza te ataki, choć jeśli już je zgłosi, zwykle ma rację.

## Macierz pomyłek

Wiersze oznaczają klasę rzeczywistą, a kolumny klasę przewidzianą.

| Rzeczywista \ przewidziana | Normal | DoS | Probe | R2L | U2R |
|---|---:|---:|---:|---:|---:|
| Normal | 47 247 | 67 | 186 | 2 | 2 |
| DoS | 1 301 | 15 448 | 30 | 0 | 0 |
| Probe | 844 | 178 | 1 582 | 0 | 0 |
| R2L | 2 569 | 0 | 1 | 340 | 3 |
| U2R | 189 | 0 | 11 | 5 | 10 |

Najważniejszym problemem jest klasyfikowanie ataków jako ruch Normal: dotyczy
to 2 569 rekordów R2L i 189 rekordów U2R.

## Nowe typy ataków

Zbiór treningowy zawiera 23 typy ruchu i ataków, a oczyszczony test 38.
W teście znajduje się 17 typów ataków niewystępujących w treningu:

`apache2`, `httptunnel`, `mailbomb`, `mscan`, `named`, `processtable`, `ps`,
`saint`, `sendmail`, `snmpgetattack`, `snmpguess`, `sqlattack`, `udpstorm`,
`worm`, `xlock`, `xsnoop` oraz `xterm`.

| Grupa rekordów testowych | Liczba | Accuracy |
|---|---:|---:|
| Typ obecny w treningu | 65 993 | 0,9648 |
| Typ nieobecny w treningu | 4 022 | 0,2382 |

Dla nowych typów R2L recall wynosi `0`, a dla nowych typów U2R `0,0284`.
Wyniki wskazują na zmianę rozkładu danych oraz ograniczoną zdolność modelu
do rozpoznawania nieznanych wcześniej wariantów ataków. Jest to istotne
ograniczenie klasyfikatora nadzorowanego opartego na historycznych etykietach.

## Wniosek

Random Forest pozostaje najlepszym z porównanych klasyfikatorów i zapewnia
szybką predykcję, ale w obecnej postaci nie powinien być przedstawiany jako
skuteczny system wykrywania nowych ataków. Wysokie accuracy maskuje słabą
czułość klas R2L i U2R. Aplikacja demonstracyjna powinna wyraźnie prezentować
klasę przewidzianą, rzeczywistą oraz błędne klasyfikacje, a opis pracy powinien
uwzględniać ten wynik jako ograniczenie rozwiązania.

Model oraz pełne tabele CSV znajdują się lokalnie w
`artifacts/final-model/`. Katalog jest ignorowany przez Git.
