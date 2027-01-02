# Backtest Pullback EMA 20 + ADX na D1 — porównanie z obecnym setupem (RR 1:2)

Liczba instrumentów: 51
Dane: Yahoo Finance, period=10y, interval=1d, tylko zamknięte świece.
Reguły: LONG gdy EMA50 rośnie (vs 5 świec temu), close > EMA50, ADX(14) > 20,
  poprzedni close > poprzednia EMA20, Low <= EMA20 i close > EMA20. SHORT lustrzane odbicie.
Wejście na otwarciu następnej świecy. SL = dołek/szczyt świecy sygnału,
  odległość ograniczona do 0.5–1.5 × ATR(14). 1R = odległość wejście → stop.
Wyjście: LONG gdy close < EMA20, SHORT gdy close > EMA20, na następnym otwarciu.
Bez TP, bez częściowych wyjść. Jedna pozycja na instrument.
Wyniki w R (1R = odległość wejście → stop).

## Pullback EMA 20 + ADX — netto przy swap 1x (biezace)

### Ogolnie (wszystkie instrumenty)
### Ogolnie (swap 1x (biezace))
- n = 5156, WR = 29.2%, PF = 1.25
- sredni R brutto = +0.16  CI 95% = [0.01, 0.32]
- sredni R netto (swap 1x) = -0.01  CI 95% = [-0.15, 0.14]
- mediana R netto (swap 1x) = -1.02
- max drawdown w R (brutto) = -119.97
- sredni koszt transakcji w R (swap 1x) = +0.165
- sredni czas trzymania = 8.1 dni
- udzial 5% najlepszych w sumie R = +318.4%


#### Po grupach aktywow
| Grupa | n | WR % | PF | sredni R brutto | CI 95% brutto | sredni R netto | CI 95% netto | max DD R | koszt R | sredni dni |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| AKCJE | 1976 | 27.0 | 1.30 | +0.21 | [-0.05, 0.52] | +0.00 | [-0.24, 0.30] | -118.85 | +0.195 | 9.7 |
| INDEKSY | 748 | 24.5 | 0.88 | -0.08 | [-0.30, 0.18] | -0.27 | [-0.46, -0.05] | -85.73 | +0.181 | 8.4 |
| KRIPTO | 176 | 27.3 | 1.94 | +0.58 | [-0.03, 1.30] | +0.36 | [-0.20, 1.02] | -29.38 | +0.208 | 7.2 |
| SUROWCE | 785 | 26.5 | 1.48 | +0.31 | [-0.09, 0.81] | +0.09 | [-0.28, 0.56] | -53.04 | +0.210 | 9.4 |
| WALUTY | 1471 | 36.1 | 1.16 | +0.09 | [-0.09, 0.30] | -0.00 | [-0.18, 0.20] | -73.82 | +0.086 | 5.3 |

#### Po kierunku (LONG / SHORT)
### LONG (swap 1x (biezace))
- n = 2960, WR = 30.5%, PF = 1.63
- sredni R brutto = +0.40  CI 95% = [0.16, 0.66]
- sredni R netto (swap 1x) = +0.16  CI 95% = [-0.06, 0.40]
- mediana R netto (swap 1x) = -1.03
- max drawdown w R (brutto) = -71.68
- sredni koszt transakcji w R (swap 1x) = +0.232
- sredni czas trzymania = 9.7 dni
- udzial 5% najlepszych w sumie R = +157.7%


### SHORT (swap 1x (biezace))
- n = 2196, WR = 27.3%, PF = 0.75
- sredni R brutto = -0.16  CI 95% = [-0.28, -0.03]
- sredni R netto (swap 1x) = -0.24  CI 95% = [-0.35, -0.12]
- mediana R netto (swap 1x) = -1.02
- max drawdown w R (brutto) = -401.00
- sredni koszt transakcji w R (swap 1x) = +0.073
- sredni czas trzymania = 6.0 dni
- udzial 5% najlepszych w sumie R = -182.8%



### Polowa I: 2017-2021
### Ogolnie (swap 1x (biezace))
- n = 2653, WR = 29.1%, PF = 1.25
- sredni R brutto = +0.16  CI 95% = [-0.02, 0.37]
- sredni R netto (swap 1x) = -0.03  CI 95% = [-0.21, 0.17]
- mediana R netto (swap 1x) = -1.02
- max drawdown w R (brutto) = -116.68
- sredni koszt transakcji w R (swap 1x) = +0.184
- sredni czas trzymania = 8.3 dni
- udzial 5% najlepszych w sumie R = +303.8%


#### Po grupach aktywow
| Grupa | n | WR % | PF | sredni R brutto | CI 95% brutto | sredni R netto | CI 95% netto | max DD R | koszt R | sredni dni |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| AKCJE | 973 | 26.8 | 1.26 | +0.17 | [-0.14, 0.59] | -0.04 | [-0.34, 0.36] | -116.68 | +0.206 | 9.7 |
| INDEKSY | 405 | 23.7 | 0.79 | -0.14 | [-0.40, 0.15] | -0.35 | [-0.56, -0.11] | -82.55 | +0.202 | 8.1 |
| KRIPTO | 90 | 31.1 | 2.89 | +1.11 | [0.10, 2.37] | +0.85 | [-0.07, 2.02] | -10.95 | +0.244 | 8.7 |
| SUROWCE | 396 | 29.3 | 1.80 | +0.51 | [0.02, 1.08] | +0.23 | [-0.23, 0.76] | -28.42 | +0.272 | 10.7 |
| WALUTY | 789 | 34.5 | 1.03 | +0.02 | [-0.20, 0.28] | -0.08 | [-0.29, 0.16] | -71.44 | +0.097 | 5.4 |

#### Po kierunku (LONG / SHORT)
### LONG (swap 1x (biezace))
- n = 1610, WR = 31.2%, PF = 1.63
- sredni R brutto = +0.39  CI 95% = [0.13, 0.70]
- sredni R netto (swap 1x) = +0.13  CI 95% = [-0.12, 0.42]
- mediana R netto (swap 1x) = -1.03
- max drawdown w R (brutto) = -48.91
- sredni koszt transakcji w R (swap 1x) = +0.253
- sredni czas trzymania = 10.1 dni
- udzial 5% najlepszych w sumie R = +146.7%


### SHORT (swap 1x (biezace))
- n = 1043, WR = 26.0%, PF = 0.71
- sredni R brutto = -0.19  CI 95% = [-0.37, 0.00]
- sredni R netto (swap 1x) = -0.28  CI 95% = [-0.45, -0.08]
- mediana R netto (swap 1x) = -1.02
- max drawdown w R (brutto) = -248.33
- sredni koszt transakcji w R (swap 1x) = +0.079
- sredni czas trzymania = 5.5 dni
- udzial 5% najlepszych w sumie R = -149.8%



### Polowa II: 2022-2026
### Ogolnie (swap 1x (biezace))
- n = 2503, WR = 29.2%, PF = 1.24
- sredni R brutto = +0.16  CI 95% = [-0.06, 0.42]
- sredni R netto (swap 1x) = +0.01  CI 95% = [-0.20, 0.25]
- mediana R netto (swap 1x) = -1.02
- max drawdown w R (brutto) = -76.11
- sredni koszt transakcji w R (swap 1x) = +0.144
- sredni czas trzymania = 8.0 dni
- udzial 5% najlepszych w sumie R = +334.7%


#### Po grupach aktywow
| Grupa | n | WR % | PF | sredni R brutto | CI 95% brutto | sredni R netto | CI 95% netto | max DD R | koszt R | sredni dni |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| AKCJE | 1003 | 27.1 | 1.34 | +0.24 | [-0.14, 0.74] | +0.05 | [-0.29, 0.51] | -76.11 | +0.184 | 9.8 |
| INDEKSY | 343 | 25.4 | 0.98 | -0.01 | [-0.36, 0.42] | -0.18 | [-0.48, 0.20] | -36.12 | +0.155 | 8.7 |
| KRIPTO | 86 | 23.3 | 1.03 | +0.02 | [-0.46, 0.68] | -0.16 | [-0.61, 0.47] | -29.38 | +0.170 | 5.7 |
| SUROWCE | 389 | 23.7 | 1.17 | +0.11 | [-0.43, 0.89] | -0.04 | [-0.56, 0.69] | -46.18 | +0.148 | 8.1 |
| WALUTY | 682 | 38.0 | 1.30 | +0.17 | [-0.12, 0.52] | +0.09 | [-0.19, 0.42] | -35.49 | +0.074 | 5.2 |

#### Po kierunku (LONG / SHORT)
### LONG (swap 1x (biezace))
- n = 1350, WR = 29.7%, PF = 1.62
- sredni R brutto = +0.41  CI 95% = [0.01, 0.87]
- sredni R netto (swap 1x) = +0.19  CI 95% = [-0.17, 0.62]
- mediana R netto (swap 1x) = -1.03
- max drawdown w R (brutto) = -58.06
- sredni koszt transakcji w R (swap 1x) = +0.208
- sredni czas trzymania = 9.3 dni
- udzial 5% najlepszych w sumie R = +170.5%


### SHORT (swap 1x (biezace))
- n = 1153, WR = 28.5%, PF = 0.79
- sredni R brutto = -0.13  CI 95% = [-0.28, 0.04]
- sredni R netto (swap 1x) = -0.21  CI 95% = [-0.35, -0.04]
- mediana R netto (swap 1x) = -1.02
- max drawdown w R (brutto) = -154.38
- sredni koszt transakcji w R (swap 1x) = +0.068
- sredni czas trzymania = 6.5 dni
- udzial 5% najlepszych w sumie R = -227.0%



## Pullback EMA 20 + ADX — R netto dla roznych swapow (ogolnie)

| Swap | n | WR % | PF | sredni R netto | CI 95% netto | max DD R | koszt R | sredni dni |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 0.0x | 5156 | 29.2 | 1.25 | +0.10 | [-0.04, 0.27] | -119.97 | +0.048 | 8.1 |
| 1x (bieżący) | 5156 | 29.2 | 1.25 | -0.01 | [-0.15, 0.14] | -119.97 | +0.165 | 8.1 |
| 2.0x | 5156 | 29.2 | 1.25 | -0.13 | [-0.25, 0.02] | -119.97 | +0.281 | 8.1 |


## Porównanie z obecnym setupem (RR 1:2, EMA 9/107 + SuperTrend 17/4)

Oba na tych samych danych (10y, D1), te same koszty (swap 1x).

### Ogolnie (wszystkie instrumenty)
- Pullback EMA20+ADX: n = 5156, WR = 29.2%, PF = 1.25,
  sredni R brutto = +0.16, sredni R netto = -0.01  CI = [-0.15, 0.14]
- Obecny (RR 1:2): n = 1853, WR = 35.9%, PF = 1.06,
  sredni R brutto = +0.04, sredni R netto = +0.02  CI = [-0.07, 0.12]
- Roznica sredniej R netto (Pullback - obecny) = -0.03 R.
- Donchian 20/10: n = 16567, WR = 31.9%, PF = 1.09,
  sredni R brutto = +0.05, sredni R netto = -0.14  CI = [-0.23, -0.04]
- Roznica sredniej R netto (Donchian - obecny) = -0.16 R.

### Polowa I: 2017-2021
- Pullback EMA20+ADX: n = 2653, WR = 29.1%, PF = 1.25,
  sredni R brutto = +0.16, sredni R netto = -0.03  CI = [-0.21, 0.17]
- Obecny (RR 1:2): n = 937, WR = 36.3%, PF = 1.08,
  sredni R brutto = +0.05, sredni R netto = +0.04  CI = [-0.09, 0.17]
- Roznica sredniej R netto (Pullback - obecny) = -0.07 R.
- Donchian 20/10: n = 16567, WR = 31.9%, PF = 1.09,
  sredni R brutto = +0.05, sredni R netto = -0.14  CI = [-0.23, -0.04]
- Roznica sredniej R netto (Donchian - obecny) = -0.17 R.

### Polowa II: 2022-2026
- Pullback EMA20+ADX: n = 2503, WR = 29.2%, PF = 1.24,
  sredni R brutto = +0.16, sredni R netto = +0.01  CI = [-0.20, 0.25]
- Obecny (RR 1:2): n = 916, WR = 35.6%, PF = 1.05,
  sredni R brutto = +0.03, sredni R netto = +0.00  CI = [-0.13, 0.15]
- Roznica sredniej R netto (Pullback - obecny) = +0.00 R.
- Donchian 20/10: n = 16567, WR = 31.9%, PF = 1.09,
  sredni R brutto = +0.05, sredni R netto = -0.14  CI = [-0.23, -0.04]
- Roznica sredniej R netto (Donchian - obecny) = -0.14 R.

### Polowa II: 2022-2026
- Pullback EMA20+ADX: n = 2503, WR = 29.2%, PF = 1.24,
  sredni R brutto = +0.16, sredni R netto = +0.01  CI = [-0.20, 0.25]
- Obecny (RR 1:2): n = 916, WR = 35.6%, PF = 1.05,
  sredni R brutto = +0.03, sredni R netto = +0.00  CI = [-0.13, 0.15]
- Roznica sredniej R netto (Pullback - obecny) = +0.00 R.
- Donchian 20/10: n = 16567, WR = 31.9%, PF = 1.09,
  sredni R brutto = +0.05, sredni R netto = -0.14  CI = [-0.23, -0.04]
- Roznica sredniej R netto (Donchian - obecny) = -0.14 R.

## Kryterium: czy Pullback EMA 20 + ADX jest lepszy od obecnego setupu?

Kryterium ustalone z góry: Pullback przechodzi tylko, jeśli w OBU połowach (2017-2021 i 2022-2026)
ma średnią R netto > 0 oraz wyższą niż obecny setup (RR 1:2).

- Polowa I (2017-2021): Pullback R netto = -0.03, obecny R netto = +0.04
- Polowa II (2022-2026): Pullback R netto = +0.01, obecny R netto = +0.00
- Warunek polowa I: R netto > 0 i > obecny: NIE
- Warunek polowa II: R netto > 0 i > obecny: TAK
=> **Kryterium NIE SPEŁNIONE: Pullback EMA 20 + ADX nie jest lepszy od obecnego setupu.**

## Założenia kosztowe
- Spread w % ceny na transakcję: forex 0.01, indeksy i GOLD 0.02, reszta 0.10 (założenie).
- Swap: dzisiejsze swapy XTB zastosowane do całej historii (stałe przez cały okres), warianty 0x, 1x, 2x.
- cost_pct = spread - swap × dni (ujemny swap zwiększa koszt, dodatni go zmniejsza).
- cost_R = cost_pct / ryzyko w % ceny. R_po = R_brutto - cost_R.
- Przewalutowanie (rachunek w PLN): R_netto = R_po - 0.005 × |R_po| dla instrumentów nie-PLN;
  dla EURPLN i USDPLN R_netto = R_po. Opłata od wyniku, nie od wartości pozycji.

Uwaga: to diagnostyka, nie optymalizacja. Reguły Pullback EMA 20 + ADX ustalone z góry, bez zmiany parametrów.
Brak wysyłki do Firebase ani Telegrama.