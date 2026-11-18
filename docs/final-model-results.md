# Końcowy model i test zewnętrzny

## Metodyka

Random Forest, zwycięzca pięciokrotnej walidacji krzyżowej, został dopasowany
na całym oczyszczonym zbiorze bazowym zawierającym 145 586 rekordów. Następnie
wykonano jedną ocenę na 69 959 rekordach niezależnego zbioru `corrected`.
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
| Accuracy | 0,9237 |
| Balanced accuracy | 0,5374 |
| Macro precision | 0,8825 |
| Macro recall | 0,5374 |
| Macro F1 | 0,5829 |
| Weighted precision | 0,9266 |
| Weighted recall | 0,9237 |
| Weighted F1 | 0,9078 |

Accuracy jest wysokie, ale nie opisuje poprawnie jakości wykrywania rzadkich
ataków. Różnica między accuracy `0,9237` a macro F1 `0,5829` wynika z silnego
niezrównoważenia klas. Liczna klasa Normal ma duży wpływ na accuracy, podczas
gdy każda klasa ma jednakowy wpływ na macro F1.

Trening trwał około 27,06 s, a predykcja całego zbioru testowego około 1,51 s.
Czasy są zależne od komputera i mają charakter orientacyjny.

## Metryki klas

| Klasa | Precision | Recall | F1 | Liczba rekordów |
|---|---:|---:|---:|---:|
| Normal | 0,9065 | 0,9950 | 0,9487 | 47 484 |
| DoS | 0,9857 | 0,9207 | 0,9521 | 16 779 |
| Probe | 0,8736 | 0,6069 | 0,7162 | 2 597 |
| R2L | 0,9798 | 0,1179 | 0,2105 | 2 884 |
| U2R | 0,6667 | 0,0465 | 0,0870 | 215 |

Model dobrze rozpoznaje Normal i DoS, ale pomija większość ataków R2L i U2R.
Wysokie precision tych klas nie rekompensuje bardzo niskiego recall: model
rzadko zgłasza te ataki, choć jeśli już je zgłosi, zwykle ma rację.

## Macierz pomyłek

Wiersze oznaczają klasę rzeczywistą, a kolumny klasę przewidzianą.

| Rzeczywista \ przewidziana | Normal | DoS | Probe | R2L | U2R |
|---|---:|---:|---:|---:|---:|
| Normal | 47 247 | 47 | 186 | 2 | 2 |
| DoS | 1 301 | 15 448 | 30 | 0 | 0 |
| Probe | 844 | 177 | 1 576 | 0 | 0 |
| R2L | 2 540 | 0 | 1 | 340 | 3 |
| U2R | 189 | 0 | 11 | 5 | 10 |

Najważniejszym problemem jest klasyfikowanie ataków jako ruch Normal: dotyczy
to 2 540 rekordów R2L i 189 rekordów U2R.

## Nowe typy ataków

Zbiór treningowy zawiera 23 typy ruchu i ataków, a oczyszczony test 38.
W teście znajduje się 17 typów ataków niewystępujących w treningu:

`apache2`, `httptunnel`, `mailbomb`, `mscan`, `named`, `processtable`, `ps`,
`saint`, `sendmail`, `snmpgetattack`, `snmpguess`, `sqlattack`, `udpstorm`,
`worm`, `xlock`, `xsnoop` oraz `xterm`.

| Grupa rekordów testowych | Liczba | Accuracy |
|---|---:|---:|
| Typ obecny w treningu | 65 972 | 0,9651 |
| Typ nieobecny w treningu | 3 987 | 0,2388 |

Dla nowych typów R2L recall wynosi `0`, a dla nowych typów U2R `0,0284`.
Wyniki wskazują na zmianę rozkładu danych oraz ograniczoną zdolność modelu
do rozpoznawania nieznanych wcześniej wariantów ataków. Jest to istotne
ograniczenie klasyfikatora nadzorowanego opartego na historycznych etykietach.

## Wyniki typów ataków

Plik `per_attack_type.csv` podaje dla każdego szczegółowego typu ruchu w
oczyszczonym teście: klasę, obecność typu w treningu (`in_training`), liczbę
rekordów w treningu i teście, liczbę rekordów przypisanych do właściwej klasy
(`correct_class`, `recall`), liczbę i udział rekordów uznanych za Normal
(`as_normal`, `as_normal_share`) oraz najczęstszą predykcję.

Tabela wyjaśnia, skąd biorą się pominięte ataki w macierzy pomyłek:

- DoS: 1 291 z 1 301 rekordów uznanych za Normal należy do trzech typów
  nieobecnych w treningu (`processtable` 744, `mailbomb` 308, `apache2` 239).
- Probe: 830 z 844 rekordów uznanych za Normal to nowy typ `mscan`.
- R2L: `guess_passwd` i `warezmaster` to 2 304 z 2 884 rekordów testowych,
  a w treningu było ich 53 i 20; żaden z 1 302 rekordów `guess_passwd` nie
  został przypisany do R2L.
- U2R: 145 z 215 rekordów to nowy typ `httptunnel`; żaden nie został
  przypisany do U2R.

## Wniosek

Random Forest pozostaje najlepszym z porównanych klasyfikatorów i zapewnia
szybką predykcję, ale w obecnej postaci nie powinien być przedstawiany jako
skuteczny system wykrywania nowych ataków. Wysokie accuracy maskuje słabą
czułość klas R2L i U2R. Aplikacja demonstracyjna pokazuje podczas odtwarzania
tylko klasę przewidzianą, tak jak działający system, który nie zna etykiet.
Klasy rzeczywiste i błędne klasyfikacje pojawiają się zbiorczo po zakończeniu
analizy, w macierzy pomyłek widoku „Model i wyniki”. Opis pracy powinien
uwzględniać ten wynik jako ograniczenie rozwiązania.

Model znajduje się lokalnie w ignorowanym katalogu `artifacts/final-model/`.
Tabele wynikowe i manifest użyte w pracy są przechowywane w
`reports/experiments/final-model/`.
