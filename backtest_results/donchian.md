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
- n = 4219, WR = 32.7%, PF = 1.03
- sredni R brutto = +0.02  CI 95% = [-0.07, 0.11]
- sredni R netto (swap 1x) = -0.14  CI 95% = [-0.22, -0.06]
- mediana R netto (swap 1x) = -0.79
- sredni koszt transakcji w R (swap 1x) = +0.153
- sredni czas trzymania = 28.8 dni
- udzial 5% najlepszych w sumie R = +1734.5%

#### Po grupach aktywow
| Grupa | n | WR % | PF | sredni R brutto | CI 95% brutto | sredni R netto | CI 95% netto | koszt R | sredni dni |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| AKCJE | 1701 | 33.8 | 1.09 | +0.05 | [-0.07, 0.17] | -0.09 | [-0.20, 0.02] | +0.132 | 28.8 |
| INDEKSY | 926 | 32.3 | 0.82 | -0.11 | [-0.30, 0.09] | -0.28 | [-0.45, -0.09] | +0.160 | 26.0 |
| KRIPTO | 106 | 41.5 | 4.28 | +1.60 | [0.44, 3.39] | +1.32 | [0.23, 3.00] | +0.275 | 23.5 |
| SUROWCE | 933 | 30.7 | 0.97 | -0.02 | [-0.16, 0.13] | -0.21 | [-0.33, -0.07] | +0.182 | 25.0 |
| WALUTY | 553 | 31.5 | 0.82 | -0.10 | [-0.25, 0.04] | -0.25 | [-0.38, -0.10] | +0.137 | 41.0 |

#### Po kierunku (LONG / SHORT)
### LONG (swap 1x (biezace))
- n = 2241, WR = 39.2%, PF = 1.53
- sredni R brutto = +0.28  CI 95% = [0.15, 0.41]
- sredni R netto (swap 1x) = +0.04  CI 95% = [-0.08, 0.16]
- mediana R netto (swap 1x) = -0.66
- sredni koszt transakcji w R (swap 1x) = +0.235
- sredni czas trzymania = 32.5 dni
- udzial 5% najlepszych w sumie R = +129.9%

### SHORT (swap 1x (biezace))
- n = 1978, WR = 25.2%, PF = 0.56
- sredni R brutto = -0.28  CI 95% = [-0.40, -0.14]
- sredni R netto (swap 1x) = -0.35  CI 95% = [-0.47, -0.21]
- mediana R netto (swap 1x) = -0.97
- sredni koszt transakcji w R (swap 1x) = +0.061
- sredni czas trzymania = 24.6 dni
- udzial 5% najlepszych w sumie R = -69.5%


### Polowa I: 2017-2021
### Ogolnie (swap 1x (biezace))
- n = 2089, WR = 33.5%, PF = 1.18
- sredni R brutto = +0.10  CI 95% = [-0.03, 0.23]
- sredni R netto (swap 1x) = -0.08  CI 95% = [-0.20, 0.05]
- mediana R netto (swap 1x) = -0.81
- sredni koszt transakcji w R (swap 1x) = +0.178
- sredni czas trzymania = 29.4 dni
- udzial 5% najlepszych w sumie R = +337.5%

#### Po grupach aktywow
| Grupa | n | WR % | PF | sredni R brutto | CI 95% brutto | sredni R netto | CI 95% netto | koszt R | sredni dni |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| AKCJE | 837 | 34.3 | 1.14 | +0.08 | [-0.11, 0.27] | -0.08 | [-0.25, 0.09] | +0.154 | 29.2 |
| INDEKSY | 460 | 33.3 | 0.97 | -0.02 | [-0.27, 0.29] | -0.21 | [-0.44, 0.09] | +0.185 | 26.4 |
| KRIPTO | 50 | 46.0 | 7.00 | +2.73 | [0.46, 6.38] | +2.42 | [0.29, 5.89] | +0.287 | 25.7 |
| SUROWCE | 465 | 32.3 | 1.15 | +0.09 | [-0.09, 0.28] | -0.14 | [-0.30, 0.04] | +0.220 | 25.9 |
| WALUTY | 277 | 31.4 | 0.84 | -0.09 | [-0.27, 0.10] | -0.25 | [-0.42, -0.05] | +0.149 | 41.0 |

#### Po kierunku (LONG / SHORT)
### LONG (swap 1x (biezace))
- n = 1125, WR = 42.6%, PF = 1.92
- sredni R brutto = +0.44  CI 95% = [0.26, 0.62]
- sredni R netto (swap 1x) = +0.16  CI 95% = [-0.01, 0.33]
- mediana R netto (swap 1x) = -0.55
- sredni koszt transakcji w R (swap 1x) = +0.272
- sredni czas trzymania = 34.8 dni
- udzial 5% najlepszych w sumie R = +93.6%

### SHORT (swap 1x (biezace))
- n = 964, WR = 22.9%, PF = 0.56
- sredni R brutto = -0.30  CI 95% = [-0.49, -0.05]
- sredni R netto (swap 1x) = -0.37  CI 95% = [-0.56, -0.12]
- mediana R netto (swap 1x) = -1.01
- sredni koszt transakcji w R (swap 1x) = +0.068
- sredni czas trzymania = 23.0 dni
- udzial 5% najlepszych w sumie R = -78.9%


### Polowa II: 2022-2026
### Ogolnie (swap 1x (biezace))
- n = 2130, WR = 31.8%, PF = 0.89
- sredni R brutto = -0.06  CI 95% = [-0.18, 0.05]
- sredni R netto (swap 1x) = -0.20  CI 95% = [-0.30, -0.09]
- mediana R netto (swap 1x) = -0.77
- sredni koszt transakcji w R (swap 1x) = +0.129
- sredni czas trzymania = 28.3 dni
- udzial 5% najlepszych w sumie R = -398.9%

#### Po grupach aktywow
| Grupa | n | WR % | PF | sredni R brutto | CI 95% brutto | sredni R netto | CI 95% netto | koszt R | sredni dni |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| AKCJE | 864 | 33.3 | 1.03 | +0.02 | [-0.13, 0.18] | -0.10 | [-0.23, 0.05] | +0.111 | 28.4 |
| INDEKSY | 466 | 31.3 | 0.68 | -0.21 | [-0.48, 0.05] | -0.35 | [-0.61, -0.12] | +0.135 | 25.5 |
| KRIPTO | 56 | 37.5 | 2.15 | +0.60 | [-0.02, 1.35] | +0.33 | [-0.22, 0.99] | +0.263 | 21.6 |
| SUROWCE | 468 | 29.1 | 0.80 | -0.13 | [-0.32, 0.09] | -0.28 | [-0.46, -0.08] | +0.145 | 24.1 |
| WALUTY | 276 | 31.5 | 0.79 | -0.12 | [-0.32, 0.11] | -0.24 | [-0.45, -0.02] | +0.125 | 40.9 |

#### Po kierunku (LONG / SHORT)
### LONG (swap 1x (biezace))
- n = 1116, WR = 35.8%, PF = 1.21
- sredni R brutto = +0.12  CI 95% = [-0.06, 0.29]
- sredni R netto (swap 1x) = -0.08  CI 95% = [-0.25, 0.07]
- mediana R netto (swap 1x) = -0.75
- sredni koszt transakcji w R (swap 1x) = +0.198
- sredni czas trzymania = 30.1 dni
- udzial 5% najlepszych w sumie R = +259.7%

### SHORT (swap 1x (biezace))
- n = 1014, WR = 27.4%, PF = 0.56
- sredni R brutto = -0.27  CI 95% = [-0.41, -0.13]
- sredni R netto (swap 1x) = -0.33  CI 95% = [-0.47, -0.19]
- mediana R netto (swap 1x) = -0.80
- sredni koszt transakcji w R (swap 1x) = +0.054
- sredni czas trzymania = 26.2 dni
- udzial 5% najlepszych w sumie R = -60.3%


## Donchian 20/10 — R netto dla roznych swapow (ogolnie)

| Swap | n | WR % | PF | sredni R netto | CI 95% netto | sredni koszt R | sredni dni |
|---|---:|---:|---:|---:|---:|---:|---:|
| 0.0x | 4219 | 32.7 | 1.03 | -0.01 | [-0.09, 0.08] | +0.017 | 28.8 |
| 1x (bieżący) | 4219 | 32.7 | 1.03 | -0.14 | [-0.22, -0.06] | +0.153 | 28.8 |
| 2.0x | 4219 | 32.7 | 1.03 | -0.28 | [-0.35, -0.20] | +0.290 | 28.8 |

## Porównanie z obecnym setupem (RR 1:2, EMA 9/107 + SuperTrend 17/4)

Oba na tych samych danych (10y, D1), te same koszty (swap 1x).

### Ogolnie (wszystkie instrumenty)
- Donchian 20/10: n = 4219, WR = 32.7%, PF = 1.03,
  sredni R brutto = +0.02, sredni R netto = -0.14  CI = [-0.22, -0.06]
- Obecny (RR 1:2): n = 1805, WR = 36.2%, PF = 1.07,
  sredni R brutto = +0.05, sredni R netto = -0.08  CI = [-0.17, 0.01]
- Roznica sredniej R netto (Donchian - obecny) = -0.06 R.

### Polowa I: 2017-2021
- Donchian 20/10: n = 2089, WR = 33.5%, PF = 1.18,
  sredni R brutto = +0.10, sredni R netto = -0.08  CI = [-0.20, 0.05]
- Obecny (RR 1:2): n = 918, WR = 36.3%, PF = 1.08,
  sredni R brutto = +0.05, sredni R netto = -0.09  CI = [-0.21, 0.02]
- Roznica sredniej R netto (Donchian - obecny) = +0.01 R.

### Polowa II: 2022-2026
- Donchian 20/10: n = 2130, WR = 31.8%, PF = 0.89,
  sredni R brutto = -0.06, sredni R netto = -0.20  CI = [-0.30, -0.09]
- Obecny (RR 1:2): n = 887, WR = 36.1%, PF = 1.07,
  sredni R brutto = +0.05, sredni R netto = -0.07  CI = [-0.20, 0.07]
- Roznica sredniej R netto (Donchian - obecny) = -0.13 R.

## Przykladowe transakcje (Donchian 20/10, pierwsze 3 LONG i 3 SHORT)

### LONG
| Instrument | Wejscie | Wyjscie | Dni | Koszt R | R brutto | R netto | Wynik |
|---|---|---|---:|---:|---:|---:|---|
| US500 | 2017-02-10 | 2017-03-22 | 39 | +0.000 | +1.06 | +0.00 | Donchian |
| US500 | 2017-04-26 | 2017-05-18 | 22 | +0.000 | -0.98 | +0.00 | Donchian |
| US500 | 2017-05-26 | 2017-08-11 | 77 | +0.000 | +0.90 | +0.00 | Donchian |

### SHORT
| Instrument | Wejscie | Wyjscie | Dni | Koszt R | R brutto | R netto | Wynik |
|---|---|---|---:|---:|---:|---:|---|
| US500 | 2017-03-22 | 2017-04-05 | 14 | +0.000 | -1.00 | +0.00 | SL |
| US500 | 2017-08-11 | 2017-08-16 | 5 | +0.000 | -1.00 | +0.00 | SL |
| US500 | 2017-08-18 | 2017-08-30 | 12 | +0.000 | -1.00 | +0.00 | SL |

## Kryterium: czy Donchian 20/10 jest lepszy od obecnego setupu?

Kryterium ustalone z góry: Donchian przechodzi tylko, jeśli w OBU połowach (2017-2021 i 2022-2026)
ma średnią R netto > 0 oraz wyższą niż obecny setup (RR 1:2).

- Polowa I (2017-2021): Donchian R netto = -0.08, obecny R netto = -0.09
- Polowa II (2022-2026): Donchian R netto = -0.20, obecny R netto = -0.07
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