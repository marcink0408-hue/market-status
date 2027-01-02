# Backtest obecnego setupu D1 z filtrem ADX(14) > 20 (RR 1:2)

Liczba instrumentów: 51
Dane: Yahoo Finance, period=10y, interval=1d, tylko zamknięte świece.
Sygnały: find_all_signals (EMA 9/107 + SuperTrend 17/4, okno 5 swiec, bufor 0.1 x ATR).
Filtr: sygnał przyjmowany tylko gdy ADX(14) na świecy sygnału > 20 (przed usuwaniem nakładających się pozycji).
Parametry: SL = 1.5 x ATR(14), TP = 2.0 x SL (RR 1:2), wejście na otwarciu następnej swiecy.
Wyniki w R (1R = odległość wejście → stop).

## Obecny setup (RR 1:2) — bez filtra ADX

### Ogolnie (wszystkie instrumenty)
### Ogolnie
- n = 1805, WR = 36.2%, PF = 1.07
- sredni R brutto = +0.05  CI 95% = [-0.04, 0.14]
- sredni R netto  = -0.08  CI 95% = [-0.17, 0.01]
- sredni koszt transakcji w R = +0.125
- sredni czas trzymania = 18.8 dni

#### Po grupach aktywow
| Grupa | n | WR % | PF | sredni R brutto | CI 95% brutto | sredni R netto | CI 95% netto | koszt R | sredni dni |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| AKCJE | 665 | 36.5 | 1.09 | +0.06 | [-0.07, 0.19] | -0.05 | [-0.18, 0.07] | +0.107 | 17.0 |
| INDEKSY | 397 | 33.2 | 0.98 | -0.01 | [-0.21, 0.19] | -0.16 | [-0.34, 0.03] | +0.139 | 15.6 |
| KRIPTO | 38 | 52.6 | 2.22 | +0.58 | [0.14, 1.03] | +0.44 | [0.00, 0.90] | +0.128 | 9.2 |
| SUROWCE | 436 | 34.9 | 0.97 | -0.02 | [-0.18, 0.13] | -0.17 | [-0.32, -0.02] | +0.142 | 16.1 |
| WALUTY | 269 | 39.4 | 1.27 | +0.16 | [-0.04, 0.37] | +0.03 | [-0.17, 0.25] | +0.123 | 33.9 |

#### Po kierunku (LONG / SHORT)
### LONG
- n = 1051, WR = 40.4%, PF = 1.29
- sredni R brutto = +0.18  CI 95% = [0.06, 0.31]
- sredni R netto  = +0.01  CI 95% = [-0.11, 0.13]
- sredni koszt transakcji w R = +0.165
- sredni czas trzymania = 18.5 dni

### SHORT
- n = 754, WR = 30.2%, PF = 0.82
- sredni R brutto = -0.13  CI 95% = [-0.27, -0.00]
- sredni R netto  = -0.21  CI 95% = [-0.34, -0.08]
- sredni koszt transakcji w R = +0.071
- sredni czas trzymania = 19.3 dni


### Polowa I: 2017-2021
### Ogolnie
- n = 918, WR = 36.3%, PF = 1.08
- sredni R brutto = +0.05  CI 95% = [-0.07, 0.17]
- sredni R netto  = -0.09  CI 95% = [-0.21, 0.02]
- sredni koszt transakcji w R = +0.138
- sredni czas trzymania = 18.3 dni

#### Po grupach aktywow
| Grupa | n | WR % | PF | sredni R brutto | CI 95% brutto | sredni R netto | CI 95% netto | koszt R | sredni dni |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| AKCJE | 313 | 37.1 | 1.13 | +0.08 | [-0.11, 0.29] | -0.04 | [-0.22, 0.15] | +0.115 | 18.1 |
| INDEKSY | 207 | 33.8 | 1.01 | +0.01 | [-0.28, 0.29] | -0.17 | [-0.44, 0.09] | +0.172 | 17.5 |
| KRIPTO | 18 | 66.7 | 4.00 | +1.00 | [0.33, 1.65] | +0.90 | [0.24, 1.54] | +0.096 | 10.3 |
| SUROWCE | 235 | 34.9 | 0.94 | -0.04 | [-0.24, 0.16] | -0.21 | [-0.39, -0.01] | +0.157 | 13.9 |
| WALUTY | 145 | 36.6 | 1.12 | +0.08 | [-0.18, 0.35] | -0.04 | [-0.31, 0.23] | +0.115 | 28.1 |

#### Po kierunku (LONG / SHORT)
### LONG
- n = 557, WR = 41.5%, PF = 1.35
- sredni R brutto = +0.21  CI 95% = [0.04, 0.37]
- sredni R netto  = +0.03  CI 95% = [-0.14, 0.18]
- sredni koszt transakcji w R = +0.177
- sredni czas trzymania = 18.4 dni

### SHORT
- n = 361, WR = 28.3%, PF = 0.74
- sredni R brutto = -0.20  CI 95% = [-0.38, -0.03]
- sredni R netto  = -0.28  CI 95% = [-0.46, -0.11]
- sredni koszt transakcji w R = +0.078
- sredni czas trzymania = 18.2 dni


### Polowa II: 2022-2026
### Ogolnie
- n = 887, WR = 36.1%, PF = 1.07
- sredni R brutto = +0.05  CI 95% = [-0.08, 0.19]
- sredni R netto  = -0.07  CI 95% = [-0.20, 0.07]
- sredni koszt transakcji w R = +0.112
- sredni czas trzymania = 19.4 dni

#### Po grupach aktywow
| Grupa | n | WR % | PF | sredni R brutto | CI 95% brutto | sredni R netto | CI 95% netto | koszt R | sredni dni |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| AKCJE | 352 | 36.1 | 1.06 | +0.04 | [-0.13, 0.21] | -0.07 | [-0.23, 0.10] | +0.100 | 16.0 |
| INDEKSY | 190 | 32.6 | 0.95 | -0.04 | [-0.29, 0.25] | -0.15 | [-0.39, 0.13] | +0.104 | 13.5 |
| KRIPTO | 20 | 40.0 | 1.33 | +0.20 | [-0.40, 0.80] | +0.04 | [-0.56, 0.64] | +0.157 | 8.2 |
| SUROWCE | 201 | 34.8 | 1.00 | -0.00 | [-0.24, 0.25] | -0.13 | [-0.36, 0.11] | +0.124 | 18.7 |
| WALUTY | 124 | 42.7 | 1.46 | +0.27 | [-0.04, 0.58] | +0.13 | [-0.20, 0.45] | +0.134 | 40.7 |

#### Po kierunku (LONG / SHORT)
### LONG
- n = 494, WR = 39.3%, PF = 1.23
- sredni R brutto = +0.14  CI 95% = [-0.04, 0.33]
- sredni R netto  = -0.01  CI 95% = [-0.18, 0.17]
- sredni koszt transakcji w R = +0.150
- sredni czas trzymania = 18.5 dni

### SHORT
- n = 393, WR = 32.1%, PF = 0.90
- sredni R brutto = -0.07  CI 95% = [-0.26, 0.12]
- sredni R netto  = -0.14  CI 95% = [-0.34, 0.05]
- sredni koszt transakcji w R = +0.064
- sredni czas trzymania = 20.4 dni


## Obecny setup (RR 1:2) — z filtrem ADX(14) > 20

### Ogolnie (wszystkie instrumenty)
### Ogolnie
- n = 862, WR = 35.2%, PF = 1.03
- sredni R brutto = +0.02  CI 95% = [-0.09, 0.14]
- sredni R netto  = -0.14  CI 95% = [-0.24, -0.03]
- sredni koszt transakcji w R = +0.152
- sredni czas trzymania = 19.2 dni

#### Po grupach aktywow
| Grupa | n | WR % | PF | sredni R brutto | CI 95% brutto | sredni R netto | CI 95% netto | koszt R | sredni dni |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| AKCJE | 321 | 34.0 | 0.97 | -0.02 | [-0.18, 0.15] | -0.13 | [-0.28, 0.03] | +0.103 | 15.6 |
| INDEKSY | 168 | 30.4 | 0.87 | -0.09 | [-0.36, 0.19] | -0.27 | [-0.53, 0.00] | +0.171 | 15.1 |
| KRIPTO | 29 | 48.3 | 1.87 | +0.45 | [-0.07, 0.97] | +0.36 | [-0.15, 0.89] | +0.083 | 7.2 |
| SUROWCE | 171 | 34.5 | 0.95 | -0.04 | [-0.27, 0.20] | -0.21 | [-0.44, 0.02] | +0.162 | 17.1 |
| WALUTY | 173 | 40.5 | 1.33 | +0.20 | [-0.05, 0.46] | -0.03 | [-0.29, 0.23] | +0.225 | 33.9 |

#### Po kierunku (LONG / SHORT)
### LONG
- n = 473, WR = 39.1%, PF = 1.24
- sredni R brutto = +0.15  CI 95% = [-0.02, 0.32]
- sredni R netto  = -0.05  CI 95% = [-0.21, 0.11]
- sredni koszt transakcji w R = +0.194
- sredni czas trzymania = 19.3 dni

### SHORT
- n = 389, WR = 30.3%, PF = 0.82
- sredni R brutto = -0.13  CI 95% = [-0.28, 0.03]
- sredni R netto  = -0.24  CI 95% = [-0.39, -0.07]
- sredni koszt transakcji w R = +0.101
- sredni czas trzymania = 19.0 dni


### Polowa I: 2017-2021
### Ogolnie
- n = 458, WR = 35.2%, PF = 1.02
- sredni R brutto = +0.02  CI 95% = [-0.13, 0.17]
- sredni R netto  = -0.15  CI 95% = [-0.28, -0.02]
- sredni koszt transakcji w R = +0.164
- sredni czas trzymania = 17.1 dni

#### Po grupach aktywow
| Grupa | n | WR % | PF | sredni R brutto | CI 95% brutto | sredni R netto | CI 95% netto | koszt R | sredni dni |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| AKCJE | 162 | 31.5 | 0.87 | -0.10 | [-0.35, 0.18] | -0.20 | [-0.44, 0.05] | +0.099 | 15.9 |
| INDEKSY | 91 | 30.8 | 0.87 | -0.09 | [-0.42, 0.22] | -0.31 | [-0.63, -0.01] | +0.211 | 17.3 |
| KRIPTO | 15 | 60.0 | 3.00 | +0.80 | [0.07, 1.47] | +0.70 | [-0.01, 1.38] | +0.088 | 10.0 |
| SUROWCE | 95 | 35.8 | 0.98 | -0.01 | [-0.35, 0.32] | -0.21 | [-0.54, 0.12] | +0.193 | 12.5 |
| WALUTY | 95 | 41.1 | 1.37 | +0.22 | [-0.11, 0.55] | -0.00 | [-0.32, 0.33] | +0.214 | 24.4 |

#### Po kierunku (LONG / SHORT)
### LONG
- n = 253, WR = 39.9%, PF = 1.28
- sredni R brutto = +0.17  CI 95% = [-0.06, 0.39]
- sredni R netto  = -0.04  CI 95% = [-0.26, 0.16]
- sredni koszt transakcji w R = +0.207
- sredni czas trzymania = 17.9 dni

### SHORT
- n = 205, WR = 29.3%, PF = 0.77
- sredni R brutto = -0.17  CI 95% = [-0.40, 0.05]
- sredni R netto  = -0.29  CI 95% = [-0.52, -0.07]
- sredni koszt transakcji w R = +0.111
- sredni czas trzymania = 16.0 dni


### Polowa II: 2022-2026
### Ogolnie
- n = 404, WR = 35.1%, PF = 1.05
- sredni R brutto = +0.03  CI 95% = [-0.13, 0.21]
- sredni R netto  = -0.11  CI 95% = [-0.27, 0.06]
- sredni koszt transakcji w R = +0.138
- sredni czas trzymania = 21.6 dni

#### Po grupach aktywow
| Grupa | n | WR % | PF | sredni R brutto | CI 95% brutto | sredni R netto | CI 95% netto | koszt R | sredni dni |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| AKCJE | 159 | 36.5 | 1.10 | +0.06 | [-0.14, 0.28] | -0.05 | [-0.24, 0.15] | +0.107 | 15.3 |
| INDEKSY | 77 | 29.9 | 0.87 | -0.09 | [-0.53, 0.40] | -0.22 | [-0.65, 0.25] | +0.124 | 12.4 |
| KRIPTO | 14 | 35.7 | 1.11 | +0.07 | [-0.57, 0.80] | -0.01 | [-0.68, 0.71] | +0.078 | 4.3 |
| SUROWCE | 76 | 32.9 | 0.90 | -0.07 | [-0.39, 0.26] | -0.20 | [-0.52, 0.12] | +0.123 | 22.9 |
| WALUTY | 78 | 39.7 | 1.28 | +0.17 | [-0.20, 0.59] | -0.07 | [-0.46, 0.36] | +0.239 | 45.4 |

#### Po kierunku (LONG / SHORT)
### LONG
- n = 220, WR = 38.2%, PF = 1.19
- sredni R brutto = +0.12  CI 95% = [-0.12, 0.37]
- sredni R netto  = -0.06  CI 95% = [-0.30, 0.19]
- sredni koszt transakcji w R = +0.178
- sredni czas trzymania = 20.9 dni

### SHORT
- n = 184, WR = 31.5%, PF = 0.89
- sredni R brutto = -0.08  CI 95% = [-0.28, 0.14]
- sredni R netto  = -0.17  CI 95% = [-0.37, 0.04]
- sredni koszt transakcji w R = +0.089
- sredni czas trzymania = 22.4 dni


## Porównanie: z filtrem ADX(14) > 20 vs bez filtra

Oba na tych samych danych (10y, D1), te same koszty (swap 1x).

### Ogolnie (wszystkie instrumenty)
- Bez filtra ADX: n = 1805, WR = 36.2%, PF = 1.07,
  sredni R brutto = +0.05, sredni R netto = -0.08  CI = [-0.17, 0.01]
- Z filtrem ADX > 20: n = 862, WR = 35.2%, PF = 1.03,
  sredni R brutto = +0.02, sredni R netto = -0.14  CI = [-0.24, -0.03]
- Roznica sredniej R netto (ADX - bez filtra) = -0.05 R.

### Polowa I: 2017-2021
- Bez filtra ADX: n = 918, WR = 36.3%, PF = 1.08,
  sredni R brutto = +0.05, sredni R netto = -0.09  CI = [-0.21, 0.02]
- Z filtrem ADX > 20: n = 458, WR = 35.2%, PF = 1.02,
  sredni R brutto = +0.02, sredni R netto = -0.15  CI = [-0.28, -0.02]
- Roznica sredniej R netto (ADX - bez filtra) = -0.06 R.

### Polowa II: 2022-2026
- Bez filtra ADX: n = 887, WR = 36.1%, PF = 1.07,
  sredni R brutto = +0.05, sredni R netto = -0.07  CI = [-0.20, 0.07]
- Z filtrem ADX > 20: n = 404, WR = 35.1%, PF = 1.05,
  sredni R brutto = +0.03, sredni R netto = -0.11  CI = [-0.27, 0.06]
- Roznica sredniej R netto (ADX - bez filtra) = -0.04 R.

## Kryterium: czy filtr ADX(14) > 20 poprawia wyniki?

Kryterium ustalone z góry: filtr przechodzi tylko, jeśli w OBU połowach (2017-2021 i 2022-2026)
srednia R netto > 0 oraz jest wyzsza niż bez filtra.

- Polowa I (2017-2021): ADX R netto = -0.15, bez filtra R netto = -0.09
- Polowa II (2022-2026): ADX R netto = -0.11, bez filtra R netto = -0.07
- Warunek polowa I: R netto > 0 i > bez filtra: NIE
- Warunek polowa II: R netto > 0 i > bez filtra: NIE
=> **Kryterium NIE SPEŁNIONE: filtr ADX(14) > 20 nie poprawia wyników.**

## Założenia kosztowe
- Spread w % ceny na transakcję: forex 0.01, indeksy i GOLD 0.02, reszta 0.10 (założenie).
- Swap: dzisiejsze swapy XTB zastosowane do całej historii (stałe przez cały okres).
- cost_pct = spread - swap × dni (ujemny swap zwiększa koszt, dodatni go zmniejsza).
- cost_R = cost_pct / ryzyko w % ceny. R_po = R_brutto - cost_R.
- Przewalutowanie (rachunek w PLN): R_netto = R_po - 0.005 × |R_po| dla instrumentów nie-PLN;
  dla EURPLN i USDPLN R_netto = R_po. Opłata od wyniku, nie od wartości pozycji.

Uwaga: to diagnostyka, nie optymalizacja. Filtr ADX(14) > 20 ustalony z góry, bez testowania innych progów.
Brak wysyłki do Firebase ani Telegrama.