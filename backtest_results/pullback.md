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
- n = 3432, WR = 28.3%, PF = 1.07
- sredni R brutto = +0.05  CI 95% = [-0.05, 0.16]
- sredni R netto (swap 1x) = -0.11  CI 95% = [-0.20, -0.00]
- mediana R netto (swap 1x) = -1.02
- max drawdown w R (brutto) = -94.00
- sredni koszt transakcji w R (swap 1x) = +0.147
- sredni czas trzymania = 7.1 dni
- udzial 5% najlepszych w sumie R = +922.9%


#### Po grupach aktywow
| Grupa | n | WR % | PF | sredni R brutto | CI 95% brutto | sredni R netto | CI 95% netto | max DD R | koszt R | sredni dni |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| AKCJE | 1257 | 24.9 | 1.07 | +0.05 | [-0.12, 0.25] | -0.13 | [-0.29, 0.05] | -94.00 | +0.177 | 8.7 |
| INDEKSY | 525 | 23.8 | 0.88 | -0.08 | [-0.29, 0.16] | -0.26 | [-0.44, -0.04] | -58.05 | +0.167 | 7.8 |
| KRIPTO | 93 | 31.2 | 2.83 | +1.04 | [0.17, 2.14] | +0.81 | [-0.01, 1.84] | -9.43 | +0.220 | 8.5 |
| SUROWCE | 483 | 24.2 | 1.15 | +0.10 | [-0.18, 0.42] | -0.09 | [-0.35, 0.19] | -38.83 | +0.192 | 8.2 |
| WALUTY | 1074 | 35.9 | 0.99 | -0.00 | [-0.13, 0.13] | -0.08 | [-0.21, 0.05] | -60.45 | +0.076 | 4.3 |

#### Po kierunku (LONG / SHORT)
### LONG (swap 1x (biezace))
- n = 1927, WR = 28.7%, PF = 1.32
- sredni R brutto = +0.21  CI 95% = [0.05, 0.39]
- sredni R netto (swap 1x) = -0.00  CI 95% = [-0.15, 0.16]
- mediana R netto (swap 1x) = -1.03
- max drawdown w R (brutto) = -55.44
- sredni koszt transakcji w R (swap 1x) = +0.205
- sredni czas trzymania = 8.4 dni
- udzial 5% najlepszych w sumie R = +260.5%


### SHORT (swap 1x (biezace))
- n = 1505, WR = 27.7%, PF = 0.76
- sredni R brutto = -0.16  CI 95% = [-0.28, -0.03]
- sredni R netto (swap 1x) = -0.24  CI 95% = [-0.35, -0.11]
- mediana R netto (swap 1x) = -1.02
- max drawdown w R (brutto) = -245.29
- sredni koszt transakcji w R (swap 1x) = +0.073
- sredni czas trzymania = 5.5 dni
- udzial 5% najlepszych w sumie R = -185.3%



### Polowa I: 2017-2021
### Ogolnie (swap 1x (biezace))
- n = 1775, WR = 27.5%, PF = 1.06
- sredni R brutto = +0.04  CI 95% = [-0.10, 0.19]
- sredni R netto (swap 1x) = -0.13  CI 95% = [-0.26, 0.01]
- mediana R netto (swap 1x) = -1.02
- max drawdown w R (brutto) = -92.88
- sredni koszt transakcji w R (swap 1x) = +0.164
- sredni czas trzymania = 7.1 dni
- udzial 5% najlepszych w sumie R = +1130.8%


#### Po grupach aktywow
| Grupa | n | WR % | PF | sredni R brutto | CI 95% brutto | sredni R netto | CI 95% netto | max DD R | koszt R | sredni dni |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| AKCJE | 636 | 24.8 | 1.01 | +0.01 | [-0.21, 0.28] | -0.19 | [-0.40, 0.06] | -73.08 | +0.194 | 8.7 |
| INDEKSY | 296 | 22.0 | 0.73 | -0.19 | [-0.41, 0.07] | -0.37 | [-0.56, -0.15] | -67.04 | +0.174 | 7.1 |
| KRIPTO | 45 | 33.3 | 4.15 | +1.68 | [0.18, 3.84] | +1.42 | [0.01, 3.45] | -8.15 | +0.249 | 10.0 |
| SUROWCE | 234 | 26.1 | 1.50 | +0.34 | [-0.07, 0.78] | +0.08 | [-0.29, 0.48] | -19.16 | +0.251 | 9.0 |
| WALUTY | 564 | 33.7 | 0.89 | -0.06 | [-0.21, 0.09] | -0.15 | [-0.29, -0.00] | -79.67 | +0.082 | 4.3 |

#### Po kierunku (LONG / SHORT)
### LONG (swap 1x (biezace))
- n = 1043, WR = 28.9%, PF = 1.33
- sredni R brutto = +0.21  CI 95% = [0.00, 0.45]
- sredni R netto (swap 1x) = -0.02  CI 95% = [-0.21, 0.19]
- mediana R netto (swap 1x) = -1.03
- max drawdown w R (brutto) = -39.92
- sredni koszt transakcji w R (swap 1x) = +0.225
- sredni czas trzymania = 8.7 dni
- udzial 5% najlepszych w sumie R = +252.2%


### SHORT (swap 1x (biezace))
- n = 732, WR = 25.7%, PF = 0.69
- sredni R brutto = -0.20  CI 95% = [-0.37, -0.03]
- sredni R netto (swap 1x) = -0.29  CI 95% = [-0.45, -0.11]
- mediana R netto (swap 1x) = -1.02
- max drawdown w R (brutto) = -175.98
- sredni koszt transakcji w R (swap 1x) = +0.077
- sredni czas trzymania = 4.9 dni
- udzial 5% najlepszych w sumie R = -136.5%



### Polowa II: 2022-2026
### Ogolnie (swap 1x (biezace))
- n = 1657, WR = 29.0%, PF = 1.09
- sredni R brutto = +0.06  CI 95% = [-0.09, 0.23]
- sredni R netto (swap 1x) = -0.08  CI 95% = [-0.22, 0.08]
- mediana R netto (swap 1x) = -1.02
- max drawdown w R (brutto) = -52.25
- sredni koszt transakcji w R (swap 1x) = +0.129
- sredni czas trzymania = 7.1 dni
- udzial 5% najlepszych w sumie R = +775.4%


#### Po grupach aktywow
| Grupa | n | WR % | PF | sredni R brutto | CI 95% brutto | sredni R netto | CI 95% netto | max DD R | koszt R | sredni dni |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| AKCJE | 621 | 25.0 | 1.14 | +0.10 | [-0.15, 0.39] | -0.07 | [-0.30, 0.20] | -52.25 | +0.159 | 8.6 |
| INDEKSY | 229 | 26.2 | 1.08 | +0.06 | [-0.31, 0.52] | -0.11 | [-0.43, 0.30] | -24.50 | +0.159 | 8.7 |
| KRIPTO | 48 | 29.2 | 1.73 | +0.44 | [-0.33, 1.40] | +0.24 | [-0.49, 1.14] | -9.43 | +0.193 | 7.0 |
| SUROWCE | 249 | 22.5 | 0.83 | -0.12 | [-0.46, 0.35] | -0.26 | [-0.59, 0.18] | -37.14 | +0.136 | 7.3 |
| WALUTY | 510 | 38.4 | 1.11 | +0.06 | [-0.15, 0.30] | -0.01 | [-0.22, 0.22] | -30.91 | +0.068 | 4.3 |

#### Po kierunku (LONG / SHORT)
### LONG (swap 1x (biezace))
- n = 884, WR = 28.5%, PF = 1.32
- sredni R brutto = +0.21  CI 95% = [-0.03, 0.49]
- sredni R netto (swap 1x) = +0.02  CI 95% = [-0.20, 0.28]
- mediana R netto (swap 1x) = -1.03
- max drawdown w R (brutto) = -33.77
- sredni koszt transakcji w R (swap 1x) = +0.181
- sredni czas trzymania = 8.0 dni
- udzial 5% najlepszych w sumie R = +271.9%


### SHORT (swap 1x (biezace))
- n = 773, WR = 29.6%, PF = 0.82
- sredni R brutto = -0.12  CI 95% = [-0.28, 0.07]
- sredni R netto (swap 1x) = -0.19  CI 95% = [-0.35, -0.01]
- mediana R netto (swap 1x) = -1.02
- max drawdown w R (brutto) = -113.81
- sredni koszt transakcji w R (swap 1x) = +0.069
- sredni czas trzymania = 6.0 dni
- udzial 5% najlepszych w sumie R = -266.3%



## Pullback EMA 20 + ADX — R netto dla roznych swapow (ogolnie)

| Swap | n | WR % | PF | sredni R netto | CI 95% netto | max DD R | koszt R | sredni dni |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 0.0x | 3432 | 28.3 | 1.07 | -0.01 | [-0.11, 0.11] | -94.00 | +0.047 | 7.1 |
| 1x (bieżący) | 3432 | 28.3 | 1.07 | -0.11 | [-0.20, -0.00] | -94.00 | +0.147 | 7.1 |
| 2.0x | 3432 | 28.3 | 1.07 | -0.21 | [-0.30, -0.11] | -94.00 | +0.247 | 7.1 |


## Porównanie z obecnym setupem (RR 1:2, EMA 9/107 + SuperTrend 17/4)

Oba na tych samych danych (10y, D1), te same koszty (swap 1x).

### Ogolnie (wszystkie instrumenty)
- Pullback EMA20+ADX: n = 3432, WR = 28.3%, PF = 1.07,
  sredni R brutto = +0.05, sredni R netto = -0.11  CI = [-0.20, -0.00]
- Obecny (RR 1:2): n = 1805, WR = 36.2%, PF = 1.07,
  sredni R brutto = +0.05, sredni R netto = -0.08  CI = [-0.17, 0.01]
- Roznica sredniej R netto (Pullback - obecny) = -0.02 R.
- Donchian 20/10: n = 4218, WR = 32.7%, PF = 1.03,
  sredni R brutto = +0.02, sredni R netto = -0.14  CI = [-0.22, -0.06]
- Roznica sredniej R netto (Donchian - obecny) = -0.06 R.

### Polowa I: 2017-2021
- Pullback EMA20+ADX: n = 1775, WR = 27.5%, PF = 1.06,
  sredni R brutto = +0.04, sredni R netto = -0.13  CI = [-0.26, 0.01]
- Obecny (RR 1:2): n = 918, WR = 36.3%, PF = 1.08,
  sredni R brutto = +0.05, sredni R netto = -0.09  CI = [-0.21, 0.02]
- Roznica sredniej R netto (Pullback - obecny) = -0.04 R.
- Donchian 20/10: n = 4218, WR = 32.7%, PF = 1.03,
  sredni R brutto = +0.02, sredni R netto = -0.14  CI = [-0.22, -0.06]
- Roznica sredniej R netto (Donchian - obecny) = -0.05 R.

### Polowa II: 2022-2026
- Pullback EMA20+ADX: n = 1657, WR = 29.0%, PF = 1.09,
  sredni R brutto = +0.06, sredni R netto = -0.08  CI = [-0.22, 0.08]
- Obecny (RR 1:2): n = 887, WR = 36.1%, PF = 1.07,
  sredni R brutto = +0.05, sredni R netto = -0.07  CI = [-0.20, 0.07]
- Roznica sredniej R netto (Pullback - obecny) = -0.01 R.
- Donchian 20/10: n = 4218, WR = 32.7%, PF = 1.03,
  sredni R brutto = +0.02, sredni R netto = -0.14  CI = [-0.22, -0.06]
- Roznica sredniej R netto (Donchian - obecny) = -0.07 R.

## Przykladowe transakcje (Pullback EMA 20 + ADX, pierwsze 3 LONG i 3 SHORT)

### LONG
| Instrument | Wejscie | Wyjscie | Dni | Koszt R | R brutto | R netto | Wynik |
|---|---|---|---:|---:|---:|---:|---|
| US500 | 2017-01-12 | 2017-01-12 | 0 | +0.000 | -1.00 | +0.00 | SL |
| US500 | 2017-01-13 | 2017-01-20 | 7 | +0.000 | -0.15 | +0.00 | EMA20 |
| US500 | 2017-01-31 | 2017-03-22 | 49 | +0.000 | +8.83 | +0.00 | EMA20 |

### SHORT
| Instrument | Wejscie | Wyjscie | Dni | Koszt R | R brutto | R netto | Wynik |
|---|---|---|---:|---:|---:|---:|---|
| US500 | 2018-04-06 | 2018-04-11 | 5 | +0.000 | +0.07 | +0.00 | EMA20 |
| US500 | 2018-05-03 | 2018-05-04 | 1 | +0.000 | -1.00 | +0.00 | SL |
| US500 | 2018-07-02 | 2018-07-06 | 4 | +0.000 | -0.85 | +0.00 | EMA20 |

## Kryterium: czy Pullback EMA 20 + ADX jest lepszy od obecnego setupu?

Kryterium ustalone z góry: Pullback przechodzi tylko, jeśli w OBU połowach (2017-2021 i 2022-2026)
ma średnią R netto > 0 oraz wyższą niż obecny setup (RR 1:2).

- Polowa I (2017-2021): Pullback R netto = -0.13, obecny R netto = -0.09
- Polowa II (2022-2026): Pullback R netto = -0.08, obecny R netto = -0.07
- Warunek polowa I: R netto > 0 i > obecny: NIE
- Warunek polowa II: R netto > 0 i > obecny: NIE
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