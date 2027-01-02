# Backtest Donchian 20/10 na D1 — porównanie z obecnym setupem (RR 1:2)

Liczba instrumentów: 51
Dane: Yahoo Finance, period=10y, interval=1d, tylko zamknięte świece.
Reguły: LONG gdy close > max High z poprzednich 20 świec; SHORT gdy close < min Low z poprzednich 20.
Wejście na otwarciu następnej świecy. Stop = 2 × ATR(14) ze świecy sygnału (1R).
Wyjście: LONG gdy close < min Low z poprzednich 10; SHORT gdy close > max High z poprzednich 10.
Realizacja wyjścia na następnym otwarciu. Bez TP, bez filtrów. Jedna pozycja na instrument.
Wyniki w R (1R = odległość wejście → stop).

## Donchian 20/10 — netto przy swap 1x (biezace)

### Ogolnie (wszystkie instrumenty)
### Ogolnie (swap 1x (biezace))
- n = 16567, WR = 31.9%, PF = 1.09
- sredni R brutto = +0.05  CI 95% = [-0.05, 0.16]
- sredni R netto (swap 1x) = -0.14  CI 95% = [-0.23, -0.04]
- mediana R netto (swap 1x) = -0.89
- sredni koszt transakcji w R (swap 1x) = +0.184
- sredni czas trzymania = 27.8 dni
- udzial 5% najlepszych w sumie R = +618.3%

#### Po grupach aktywow
| Grupa | n | WR % | PF | sredni R brutto | CI 95% brutto | sredni R netto | CI 95% netto | koszt R | sredni dni |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| AKCJE | 7064 | 33.3 | 1.18 | +0.10 | [-0.03, 0.24] | -0.07 | [-0.19, 0.06] | +0.165 | 29.2 |
| INDEKSY | 3968 | 31.1 | 0.81 | -0.11 | [-0.27, 0.05] | -0.32 | [-0.46, -0.18] | +0.202 | 24.9 |
| KRIPTO | 446 | 42.6 | 6.12 | +2.45 | [0.84, 4.71] | +2.08 | [0.56, 4.23] | +0.354 | 26.7 |
| SUROWCE | 3778 | 29.8 | 0.91 | -0.06 | [-0.19, 0.08] | -0.26 | [-0.39, -0.13] | +0.200 | 24.7 |
| WALUTY | 1311 | 29.5 | 0.68 | -0.19 | [-0.32, -0.05] | -0.31 | [-0.44, -0.18] | +0.120 | 38.8 |

#### Po kierunku (LONG / SHORT)
### LONG (swap 1x (biezace))
- n = 10585, WR = 36.8%, PF = 1.49
- sredni R brutto = +0.27  CI 95% = [0.13, 0.43]
- sredni R netto (swap 1x) = +0.01  CI 95% = [-0.12, 0.16]
- mediana R netto (swap 1x) = -0.79
- sredni koszt transakcji w R (swap 1x) = +0.256
- sredni czas trzymania = 30.6 dni
- udzial 5% najlepszych w sumie R = +144.4%

### SHORT (swap 1x (biezace))
- n = 5982, WR = 23.4%, PF = 0.50
- sredni R brutto = -0.34  CI 95% = [-0.44, -0.22]
- sredni R netto (swap 1x) = -0.40  CI 95% = [-0.50, -0.28]
- mediana R netto (swap 1x) = -1.01
- sredni koszt transakcji w R (swap 1x) = +0.055
- sredni czas trzymania = 22.8 dni
- udzial 5% najlepszych w sumie R = -57.9%


### Polowa I: 2017-2021
### Ogolnie (swap 1x (biezace))
- n = 8396, WR = 33.0%, PF = 1.26
- sredni R brutto = +0.16  CI 95% = [0.01, 0.32]
- sredni R netto (swap 1x) = -0.07  CI 95% = [-0.20, 0.08]
- mediana R netto (swap 1x) = -0.93
- sredni koszt transakcji w R (swap 1x) = +0.217
- sredni czas trzymania = 28.5 dni
- udzial 5% najlepszych w sumie R = +255.1%

#### Po grupach aktywow
| Grupa | n | WR % | PF | sredni R brutto | CI 95% brutto | sredni R netto | CI 95% netto | koszt R | sredni dni |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| AKCJE | 3515 | 34.7 | 1.31 | +0.18 | [-0.01, 0.39] | -0.02 | [-0.20, 0.18] | +0.195 | 29.9 |
| INDEKSY | 2055 | 31.9 | 0.88 | -0.07 | [-0.27, 0.15] | -0.31 | [-0.48, -0.11] | +0.230 | 24.9 |
| KRIPTO | 252 | 45.6 | 9.34 | +3.85 | [1.08, 7.78] | +3.44 | [0.83, 7.18] | +0.388 | 29.6 |
| SUROWCE | 1925 | 30.9 | 1.00 | -0.00 | [-0.18, 0.18] | -0.26 | [-0.41, -0.09] | +0.247 | 25.6 |
| WALUTY | 649 | 28.7 | 0.64 | -0.21 | [-0.35, -0.07] | -0.36 | [-0.49, -0.22] | +0.141 | 40.0 |

#### Po kierunku (LONG / SHORT)
### LONG (swap 1x (biezace))
- n = 5750, WR = 38.3%, PF = 1.70
- sredni R brutto = +0.38  CI 95% = [0.18, 0.62]
- sredni R netto (swap 1x) = +0.09  CI 95% = [-0.10, 0.31]
- mediana R netto (swap 1x) = -0.77
- sredni koszt transakcji w R (swap 1x) = +0.286
- sredni czas trzymania = 31.5 dni
- udzial 5% najlepszych w sumie R = +121.0%

### SHORT (swap 1x (biezace))
- n = 2646, WR = 21.4%, PF = 0.52
- sredni R brutto = -0.34  CI 95% = [-0.52, -0.12]
- sredni R netto (swap 1x) = -0.41  CI 95% = [-0.59, -0.20]
- mediana R netto (swap 1x) = -1.01
- sredni koszt transakcji w R (swap 1x) = +0.067
- sredni czas trzymania = 21.9 dni
- udzial 5% najlepszych w sumie R = -69.6%


### Polowa II: 2022-2026
### Ogolnie (swap 1x (biezace))
- n = 8171, WR = 30.8%, PF = 0.92
- sredni R brutto = -0.05  CI 95% = [-0.18, 0.09]
- sredni R netto (swap 1x) = -0.21  CI 95% = [-0.32, -0.08]
- mediana R netto (swap 1x) = -0.86
- sredni koszt transakcji w R (swap 1x) = +0.149
- sredni czas trzymania = 27.1 dni
- udzial 5% najlepszych w sumie R = -520.1%

#### Po grupach aktywow
| Grupa | n | WR % | PF | sredni R brutto | CI 95% brutto | sredni R netto | CI 95% netto | koszt R | sredni dni |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| AKCJE | 3549 | 32.0 | 1.04 | +0.02 | [-0.15, 0.21] | -0.12 | [-0.27, 0.05] | +0.135 | 28.5 |
| INDEKSY | 1913 | 30.3 | 0.75 | -0.16 | [-0.39, 0.08] | -0.34 | [-0.54, -0.13] | +0.172 | 24.8 |
| KRIPTO | 194 | 38.7 | 2.26 | +0.63 | [0.02, 1.24] | +0.31 | [-0.23, 0.86] | +0.309 | 22.8 |
| SUROWCE | 1853 | 28.6 | 0.82 | -0.11 | [-0.33, 0.11] | -0.27 | [-0.47, -0.07] | +0.152 | 23.7 |
| WALUTY | 662 | 30.4 | 0.72 | -0.17 | [-0.37, 0.06] | -0.27 | [-0.48, -0.03] | +0.099 | 37.5 |

#### Po kierunku (LONG / SHORT)
### LONG (swap 1x (biezace))
- n = 4835, WR = 34.9%, PF = 1.25
- sredni R brutto = +0.14  CI 95% = [-0.05, 0.35]
- sredni R netto (swap 1x) = -0.08  CI 95% = [-0.26, 0.10]
- mediana R netto (swap 1x) = -0.81
- sredni koszt transakcji w R (swap 1x) = +0.220
- sredni czas trzymania = 29.6 dni
- udzial 5% najlepszych w sumie R = +218.5%

### SHORT (swap 1x (biezace))
- n = 3336, WR = 25.0%, PF = 0.49
- sredni R brutto = -0.33  CI 95% = [-0.46, -0.20]
- sredni R netto (swap 1x) = -0.38  CI 95% = [-0.51, -0.25]
- mediana R netto (swap 1x) = -0.92
- sredni koszt transakcji w R (swap 1x) = +0.045
- sredni czas trzymania = 23.6 dni
- udzial 5% najlepszych w sumie R = -48.4%


## Donchian 20/10 — R netto dla roznych swapow (ogolnie)

| Swap | n | WR % | PF | sredni R netto | CI 95% netto | sredni koszt R | sredni dni |
|---|---:|---:|---:|---:|---:|---:|---:|
| 0.0x | 16567 | 31.9 | 1.09 | +0.03 | [-0.07, 0.14] | +0.019 | 27.8 |
| 1x (bieżący) | 16567 | 31.9 | 1.09 | -0.14 | [-0.23, -0.04] | +0.184 | 27.8 |
| 2.0x | 16567 | 31.9 | 1.09 | -0.30 | [-0.38, -0.21] | +0.348 | 27.8 |

## Porównanie z obecnym setupem (RR 1:2, EMA 9/107 + SuperTrend 17/4)

Oba na tych samych danych (10y, D1), te same koszty (swap 1x).

### Ogolnie (wszystkie instrumenty)
- Donchian 20/10: n = 16567, WR = 31.9%, PF = 1.09,
  sredni R brutto = +0.05, sredni R netto = -0.14  CI = [-0.23, -0.04]
- Obecny (RR 1:2): n = 1853, WR = 35.9%, PF = 1.06,
  sredni R brutto = +0.04, sredni R netto = +0.02  CI = [-0.07, 0.12]
- Roznica sredniej R netto (Donchian - obecny) = -0.16 R.

### Polowa I: 2017-2021
- Donchian 20/10: n = 8396, WR = 33.0%, PF = 1.26,
  sredni R brutto = +0.16, sredni R netto = -0.07  CI = [-0.20, 0.08]
- Obecny (RR 1:2): n = 937, WR = 36.3%, PF = 1.08,
  sredni R brutto = +0.05, sredni R netto = +0.04  CI = [-0.09, 0.17]
- Roznica sredniej R netto (Donchian - obecny) = -0.10 R.

### Polowa II: 2022-2026
- Donchian 20/10: n = 8171, WR = 30.8%, PF = 0.92,
  sredni R brutto = -0.05, sredni R netto = -0.21  CI = [-0.32, -0.08]
- Obecny (RR 1:2): n = 916, WR = 35.6%, PF = 1.05,
  sredni R brutto = +0.03, sredni R netto = +0.00  CI = [-0.13, 0.15]
- Roznica sredniej R netto (Donchian - obecny) = -0.21 R.

## Kryterium: czy Donchian 20/10 jest lepszy od obecnego setupu?

Kryterium ustalone z góry: Donchian przechodzi tylko, jeśli w OBU połowach (2017-2021 i 2022-2026)
ma średnią R netto > 0 oraz wyższą niż obecny setup (RR 1:2).

- Polowa I (2017-2021): Donchian R netto = -0.07, obecny R netto = +0.04
- Polowa II (2022-2026): Donchian R netto = -0.21, obecny R netto = +0.00
- Warunek polowa I: R netto > 0 i > obecny: NIE
- Warunek polowa II: R netto > 0 i > obecny: NIE
=> **Kryterium NIE SPEŁNIONE: Donchian 20/10 nie jest lepszy od obecnego setupu.**

## Założenia kosztowe
- Spread w % ceny na transakcję: forex 0.01, indeksy i GOLD 0.02, reszta 0.10 (założenie).
- Swap: dzisiejsze swapy XTB zastosowane do całej historii (stałe przez cały okres), warianty 0x, 1x, 2x.
- cost_pct = spread - swap × dni (ujemny swap zwiększa koszt, dodatni go zmniejsza).
- cost_R = cost_pct / ryzyko w % ceny. R_po = R_brutto - cost_R.
- Przewalutowanie (rachunek w PLN): R_netto = R_po - 0.005 × |R_po| dla instrumentów nie-PLN;
  dla EURPLN i USDPLN R_netto = R_po. Opłata od wyniku, nie od wartości pozycji.

Uwaga: to diagnostyka, nie optymalizacja. Reguły Donchian 20/10 ustalone z góry, bez zmiany parametrów.
Brak wysyłki do Firebase ani Telegrama.