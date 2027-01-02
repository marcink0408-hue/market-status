# Backtest D1 na 51 instrumentach: RR 1:2 kontra RR 1:1.5, koszty XTB

Silnik sygnałów: `backend/strategy.py` (`find_all_signals`, bufor 0.1 x ATR, okno 5 swiec, filtr |EMA9-EMA107| > 0.1 x ATR(14)).
Parametry: SL = 1.5 x ATR(14), EMA 9/107, SuperTrend 17/4, okno sygnału = 5 swiec.
Dane: Yahoo Finance, period=10y, interval=1d, tylko zamkniete swiece.
Wejscie: otwarcie nastepnej swiecy po swiecy sygnalu. SL i TP w jednej swiecy = SL.
Luka za SL (otwarcie juz poza poziomem SL) = wyjscie po otwarciu.
Wyniki w R (jednostka ryzyka = odleglosc wejscie -> SL).

Liczba instrumentow: 51

## RR 1:2 (TP = 2.0 x SL)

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


## RR 1:1.5 (TP = 1.5 x SL)

### Ogolnie (wszystkie instrumenty)
### Ogolnie
- n = 1826, WR = 42.3%, PF = 1.05
- sredni R brutto = +0.03  CI 95% = [-0.04, 0.10]
- sredni R netto  = -0.08  CI 95% = [-0.15, -0.01]
- sredni koszt transakcji w R = +0.101
- sredni czas trzymania = 14.1 dni

#### Po grupach aktywow
| Grupa | n | WR % | PF | sredni R brutto | CI 95% brutto | sredni R netto | CI 95% netto | koszt R | sredni dni |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| AKCJE | 670 | 43.1 | 1.08 | +0.05 | [-0.06, 0.16] | -0.05 | [-0.15, 0.06] | +0.088 | 13.0 |
| INDEKSY | 398 | 38.2 | 0.91 | -0.06 | [-0.21, 0.11] | -0.17 | [-0.33, -0.01] | +0.112 | 12.1 |
| KRIPTO | 38 | 55.3 | 1.85 | +0.38 | [0.01, 0.76] | +0.26 | [-0.11, 0.64] | +0.116 | 7.7 |
| SUROWCE | 443 | 42.2 | 1.00 | -0.00 | [-0.14, 0.13] | -0.12 | [-0.26, 0.01] | +0.114 | 11.4 |
| WALUTY | 277 | 44.8 | 1.19 | +0.11 | [-0.04, 0.27] | +0.01 | [-0.14, 0.17] | +0.093 | 25.1 |

#### Po kierunku (LONG / SHORT)
### LONG
- n = 1060, WR = 45.2%, PF = 1.18
- sredni R brutto = +0.10  CI 95% = [-0.00, 0.21]
- sredni R netto  = -0.03  CI 95% = [-0.14, 0.07]
- sredni koszt transakcji w R = +0.132
- sredni czas trzymania = 14.1 dni

### SHORT
- n = 766, WR = 38.4%, PF = 0.89
- sredni R brutto = -0.07  CI 95% = [-0.18, 0.04]
- sredni R netto  = -0.14  CI 95% = [-0.25, -0.03]
- sredni koszt transakcji w R = +0.059
- sredni czas trzymania = 14.2 dni


### Polowa I: 2017-2021
### Ogolnie
- n = 925, WR = 42.1%, PF = 1.04
- sredni R brutto = +0.02  CI 95% = [-0.08, 0.12]
- sredni R netto  = -0.09  CI 95% = [-0.19, 0.00]
- sredni koszt transakcji w R = +0.110
- sredni czas trzymania = 13.7 dni

#### Po grupach aktywow
| Grupa | n | WR % | PF | sredni R brutto | CI 95% brutto | sredni R netto | CI 95% netto | koszt R | sredni dni |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| AKCJE | 317 | 43.2 | 1.10 | +0.06 | [-0.10, 0.21] | -0.04 | [-0.19, 0.10] | +0.095 | 13.7 |
| INDEKSY | 208 | 38.9 | 0.94 | -0.03 | [-0.28, 0.21] | -0.17 | [-0.41, 0.06] | +0.130 | 12.5 |
| KRIPTO | 18 | 72.2 | 3.90 | +0.81 | [0.32, 1.22] | +0.72 | [0.22, 1.16] | +0.075 | 7.6 |
| SUROWCE | 236 | 41.1 | 0.94 | -0.04 | [-0.22, 0.14] | -0.18 | [-0.35, -0.00] | +0.127 | 9.8 |
| WALUTY | 146 | 41.8 | 1.05 | +0.03 | [-0.16, 0.23] | -0.07 | [-0.26, 0.13] | +0.093 | 22.3 |

#### Po kierunku (LONG / SHORT)
### LONG
- n = 560, WR = 46.6%, PF = 1.26
- sredni R brutto = +0.14  CI 95% = [-0.01, 0.28]
- sredni R netto  = -0.00  CI 95% = [-0.15, 0.13]
- sredni koszt transakcji w R = +0.139
- sredni czas trzymania = 13.9 dni

### SHORT
- n = 365, WR = 35.1%, PF = 0.76
- sredni R brutto = -0.16  CI 95% = [-0.32, -0.01]
- sredni R netto  = -0.23  CI 95% = [-0.40, -0.08]
- sredni koszt transakcji w R = +0.066
- sredni czas trzymania = 13.3 dni


### Polowa II: 2022-2026
### Ogolnie
- n = 901, WR = 42.6%, PF = 1.07
- sredni R brutto = +0.04  CI 95% = [-0.07, 0.15]
- sredni R netto  = -0.06  CI 95% = [-0.17, 0.05]
- sredni koszt transakcji w R = +0.092
- sredni czas trzymania = 14.6 dni

#### Po grupach aktywow
| Grupa | n | WR % | PF | sredni R brutto | CI 95% brutto | sredni R netto | CI 95% netto | koszt R | sredni dni |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| AKCJE | 353 | 43.1 | 1.07 | +0.04 | [-0.10, 0.19] | -0.05 | [-0.19, 0.10] | +0.083 | 12.3 |
| INDEKSY | 190 | 37.4 | 0.88 | -0.08 | [-0.29, 0.16] | -0.18 | [-0.38, 0.05] | +0.092 | 11.5 |
| KRIPTO | 20 | 40.0 | 1.00 | +0.00 | [-0.50, 0.50] | -0.16 | [-0.66, 0.35] | +0.152 | 7.7 |
| SUROWCE | 207 | 43.5 | 1.08 | +0.05 | [-0.16, 0.26] | -0.06 | [-0.26, 0.15] | +0.100 | 13.3 |
| WALUTY | 131 | 48.1 | 1.37 | +0.19 | [-0.06, 0.44] | +0.10 | [-0.17, 0.35] | +0.092 | 28.3 |

#### Po kierunku (LONG / SHORT)
### LONG
- n = 500, WR = 43.6%, PF = 1.10
- sredni R brutto = +0.06  CI 95% = [-0.09, 0.22]
- sredni R netto  = -0.07  CI 95% = [-0.22, 0.09]
- sredni koszt transakcji w R = +0.123
- sredni czas trzymania = 14.3 dni

### SHORT
- n = 401, WR = 41.4%, PF = 1.02
- sredni R brutto = +0.01  CI 95% = [-0.14, 0.16]
- sredni R netto  = -0.05  CI 95% = [-0.20, 0.10]
- sredni koszt transakcji w R = +0.053
- sredni czas trzymania = 15.0 dni


## Wyniki per instrument (obie RR)

| Instrument | Grupa | Zakres dat | Transakcje RR2 | WR RR2 % | R netto RR2 | Transakcje RR1.5 | WR RR1.5 % | R netto RR1.5 |
|---|---|---|---:|---:|---:|---:|---:|---:|
| US500 | INDEKSY | 2017-01-03 -> 2026-12-31 | 41 | 36.6 | -0.10 | 41 | 39.0 | -0.20 |
| US30 | INDEKSY | 2017-01-03 -> 2026-12-31 | 39 | 28.2 | -0.30 | 39 | 35.9 | -0.21 |
| US100 | INDEKSY | 2017-01-03 -> 2026-12-31 | 32 | 37.5 | +0.01 | 33 | 36.4 | -0.18 |
| US2000 | INDEKSY | 2017-01-03 -> 2026-12-31 | 38 | 36.8 | -0.02 | 38 | 42.1 | -0.02 |
| EU50 | INDEKSY | 2016-12-30 -> 2026-12-31 | 41 | 26.8 | -0.36 | 41 | 36.6 | -0.22 |
| FR40 | INDEKSY | 2017-01-02 -> 2026-12-31 | 50 | 32.0 | -0.20 | 50 | 38.0 | -0.18 |
| DE40 | INDEKSY | 2016-12-30 -> 2026-12-30 | 34 | 35.3 | -0.10 | 34 | 35.3 | -0.25 |
| UK100 | INDEKSY | 2017-01-03 -> 2026-12-31 | 44 | 25.0 | -0.46 | 44 | 29.5 | -0.44 |
| JP225 | INDEKSY | 2016-12-30 -> 2026-12-30 | 43 | 32.6 | -0.15 | 43 | 37.2 | -0.18 |
| HK50 | INDEKSY | 2017-01-03 -> 2026-12-31 | 35 | 45.7 | +0.23 | 35 | 54.3 | +0.24 |
| GOLD | SUROWCE | 2017-01-03 -> 2026-12-31 | 32 | 37.5 | -0.08 | 32 | 43.8 | -0.07 |
| SILVER | SUROWCE | 2017-01-03 -> 2026-12-31 | 54 | 35.2 | -0.17 | 54 | 42.6 | -0.13 |
| PLATINUM | SUROWCE | 2017-01-03 -> 2026-12-31 | 59 | 28.8 | -0.54 | 64 | 37.5 | -0.41 |
| PALLADIUM | SUROWCE | 2017-01-03 -> 2026-12-31 | 63 | 44.4 | +0.04 | 65 | 50.8 | +0.07 |
| COPPER | SUROWCE | 2017-01-03 -> 2026-12-31 | 44 | 34.1 | -0.17 | 44 | 34.1 | -0.32 |
| CORN | SUROWCE | 2017-01-03 -> 2026-12-31 | 38 | 31.6 | -0.15 | 38 | 39.5 | -0.10 |
| WHEAT | SUROWCE | 2017-01-03 -> 2026-12-31 | 42 | 33.3 | -0.11 | 42 | 38.1 | -0.15 |
| WTI | SUROWCE | 2017-01-03 -> 2026-12-31 | 36 | 36.1 | -0.11 | 36 | 44.4 | -0.02 |
| BRENT | SUROWCE | 2017-01-03 -> 2026-12-31 | 28 | 46.4 | +0.22 | 28 | 60.7 | +0.40 |
| NATGAS | SUROWCE | 2017-01-03 -> 2026-12-31 | 40 | 22.5 | -0.46 | 40 | 35.0 | -0.22 |
| BITCOIN | KRIPTO | 2017-01-02 -> 2027-01-02 | 38 | 52.6 | +0.44 | 38 | 55.3 | +0.26 |
| EURUSD | WALUTY | 2017-01-02 -> 2026-12-31 | 21 | 38.1 | +0.02 | 21 | 42.9 | -0.04 |
| GBPUSD | WALUTY | 2017-01-02 -> 2026-12-31 | 34 | 47.1 | +0.30 | 34 | 55.9 | +0.33 |
| USDJPY | WALUTY | 2017-01-02 -> 2026-12-31 | 26 | 38.5 | -0.01 | 27 | 44.4 | +0.01 |
| USDCHF | WALUTY | 2017-01-02 -> 2026-12-31 | 27 | 37.0 | +0.03 | 27 | 48.1 | +0.13 |
| AUDUSD | WALUTY | 2017-01-02 -> 2027-01-02 | 31 | 35.5 | -0.03 | 31 | 35.5 | -0.20 |
| NZDUSD | WALUTY | 2017-01-02 -> 2027-01-02 | 28 | 46.4 | +0.26 | 30 | 46.7 | +0.08 |
| USDCAD | WALUTY | 2017-01-02 -> 2027-01-02 | 26 | 34.6 | -0.19 | 26 | 42.3 | -0.13 |
| EURPLN | WALUTY | 2017-01-02 -> 2026-12-31 | 33 | 33.3 | -0.20 | 35 | 42.9 | -0.08 |
| USDPLN | WALUTY | 2017-01-02 -> 2026-12-31 | 22 | 50.0 | +0.40 | 22 | 50.0 | +0.17 |
| EURGBP | WALUTY | 2017-01-02 -> 2026-12-31 | 21 | 33.3 | -0.25 | 24 | 37.5 | -0.22 |
| AAPL | AKCJE | 2017-01-03 -> 2026-12-31 | 33 | 39.4 | +0.10 | 33 | 45.5 | +0.03 |
| MSFT | AKCJE | 2017-01-03 -> 2026-12-31 | 31 | 58.1 | +0.54 | 32 | 59.4 | +0.34 |
| NVDA | AKCJE | 2017-01-03 -> 2026-12-31 | 33 | 45.5 | +0.27 | 33 | 45.5 | +0.06 |
| AMZN | AKCJE | 2017-01-03 -> 2026-12-31 | 41 | 26.8 | -0.38 | 41 | 41.5 | -0.12 |
| GOOGL | AKCJE | 2017-01-03 -> 2026-12-31 | 31 | 35.5 | -0.10 | 31 | 35.5 | -0.25 |
| META | AKCJE | 2017-01-03 -> 2026-12-31 | 31 | 45.2 | +0.15 | 31 | 48.4 | +0.04 |
| TSLA | AKCJE | 2017-01-03 -> 2026-12-31 | 37 | 29.7 | -0.23 | 37 | 37.8 | -0.17 |
| AVGO | AKCJE | 2017-01-03 -> 2026-12-31 | 25 | 36.0 | -0.09 | 25 | 48.0 | +0.07 |
| JPM | AKCJE | 2017-01-03 -> 2026-12-31 | 35 | 31.4 | -0.21 | 37 | 40.5 | -0.12 |
| V | AKCJE | 2017-01-03 -> 2026-12-31 | 32 | 28.1 | -0.25 | 32 | 31.2 | -0.29 |
| XOM | AKCJE | 2017-01-03 -> 2026-12-31 | 42 | 31.0 | -0.17 | 42 | 40.5 | -0.08 |
| UNH | AKCJE | 2017-01-03 -> 2026-12-31 | 34 | 23.5 | -0.44 | 34 | 29.4 | -0.39 |
| JNJ | AKCJE | 2017-01-03 -> 2026-12-31 | 39 | 28.2 | -0.34 | 39 | 38.5 | -0.20 |
| WMT | AKCJE | 2017-01-03 -> 2026-12-31 | 27 | 55.6 | +0.41 | 28 | 64.3 | +0.46 |
| MA | AKCJE | 2017-01-03 -> 2026-12-31 | 31 | 29.0 | -0.28 | 32 | 37.5 | -0.16 |
| PG | AKCJE | 2017-01-03 -> 2026-12-31 | 37 | 37.8 | -0.03 | 37 | 43.2 | -0.05 |
| HD | AKCJE | 2017-01-03 -> 2026-12-31 | 40 | 35.0 | -0.10 | 40 | 40.0 | -0.13 |
| COST | AKCJE | 2017-01-03 -> 2026-12-31 | 28 | 42.9 | +0.12 | 28 | 57.1 | +0.32 |
| NFLX | AKCJE | 2017-01-03 -> 2026-12-31 | 22 | 50.0 | +0.38 | 22 | 50.0 | +0.15 |
| AMD | AKCJE | 2017-01-03 -> 2026-12-31 | 36 | 38.9 | +0.04 | 36 | 41.7 | -0.08 |

## Przykladowe transakcje (RR 1:2, pierwsze 3 LONG i 3 SHORT)

### LONG
| Instrument | Wejscie | Wyjscie | Dni | Koszt R | R brutto | R netto | Wynik |
|---|---|---|---:|---:|---:|---:|---|
| US500 | 2017-01-05 | 2017-02-10 | 36 | +0.755 | +2.00 | +1.24 | TP |
| US500 | 2017-04-18 | 2017-04-25 | 7 | +0.228 | +2.00 | +1.76 | TP |
| US500 | 2017-09-12 | 2017-10-05 | 23 | +0.486 | +2.00 | +1.51 | TP |

### SHORT
| Instrument | Wejscie | Wyjscie | Dni | Koszt R | R brutto | R netto | Wynik |
|---|---|---|---:|---:|---:|---:|---|
| US500 | 2018-03-28 | 2018-04-16 | 19 | +0.007 | -1.00 | -1.01 | SL |
| US500 | 2018-10-16 | 2018-10-16 | 0 | +0.018 | -1.00 | -1.02 | SL |
| US500 | 2019-06-03 | 2019-06-04 | 1 | +0.011 | -1.00 | -1.02 | SL |

## Kryterium: czy RR 1.5 jest lepsze od RR 2.0?

Kryterium ustalone z góry: RR 1.5 jest lepsze tylko, jesli w OBU polowach (2017-2021 i 2022-2026)
ma srednia R netto > 0 oraz wyksza niz RR 2.0.

- Polowa I (2017-2021): RR 1:2 R netto = -0.09, RR 1.5 R netto = -0.09
- Polowa II (2022-2026): RR 1:2 R netto = -0.07, RR 1.5 R netto = -0.06
- Warunek polowa I: R netto RR1.5 > 0 i > RR2: NIE
- Warunek polowa II: R netto RR1.5 > 0 i > RR2: NIE
=> **Kryterium NIESPELNIONE: RR 1.5 nie jest lepsze od RR 1:2.**

## Zalozenia kosztowe
- Spread w % ceny na transakcję: forex 0.01, indeksy i GOLD 0.02, reszta 0.10 (założenie).
- Swap: dzisiejsze swapy XTB zastosowane do całej historii (stałe przez cały okres).
- cost_pct = spread - swap × dni (ujemny swap zwiększa koszt, dodatni go zmniejsza).
- cost_R = cost_pct / ryzyko w % ceny. R_po = R_brutto - cost_R.
- Przewalutowanie (rachunek w PLN): R_netto = R_po - 0.005 × |R_po| dla instrumentów nie-PLN;
  dla EURPLN i USDPLN R_netto = R_po. Opłata od wyniku, nie od wartości pozycji.

Uwaga: to diagnostyka, nie optymalizacja. Nie dobierano parametrów ani nie typowano najlepszych instrumentów.
Brak wysyłki do Firebase ani Telegrama.