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
- n = 1853, WR = 35.9%, PF = 1.06
- sredni R brutto = +0.04  CI 95% = [-0.05, 0.13]
- sredni R netto  = -0.09  CI 95% = [-0.18, -0.00]
- sredni koszt transakcji w R = +0.126
- sredni czas trzymania = 19.1 dni

#### Po grupach aktywow
| Grupa | n | WR % | PF | sredni R brutto | CI 95% brutto | sredni R netto | CI 95% netto | koszt R | sredni dni |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| AKCJE | 676 | 36.4 | 1.08 | +0.06 | [-0.07, 0.19] | -0.06 | [-0.18, 0.06] | +0.108 | 17.0 |
| INDEKSY | 400 | 33.2 | 0.98 | -0.01 | [-0.21, 0.19] | -0.16 | [-0.34, 0.03] | +0.139 | 15.6 |
| KRIPTO | 38 | 52.6 | 2.22 | +0.58 | [0.14, 1.03] | +0.44 | [0.00, 0.90] | +0.128 | 9.2 |
| SUROWCE | 452 | 34.5 | 0.95 | -0.04 | [-0.19, 0.12] | -0.19 | [-0.33, -0.04] | +0.142 | 16.6 |
| WALUTY | 287 | 38.7 | 1.23 | +0.14 | [-0.05, 0.34] | +0.02 | [-0.19, 0.22] | +0.121 | 33.9 |

#### Po kierunku (LONG / SHORT)
### LONG
- n = 1072, WR = 40.2%, PF = 1.28
- sredni R brutto = +0.17  CI 95% = [0.05, 0.30]
- sredni R netto  = +0.00  CI 95% = [-0.12, 0.12]
- sredni koszt transakcji w R = +0.164
- sredni czas trzymania = 18.4 dni

### SHORT
- n = 781, WR = 30.1%, PF = 0.81
- sredni R brutto = -0.14  CI 95% = [-0.27, -0.01]
- sredni R netto  = -0.22  CI 95% = [-0.35, -0.09]
- sredni koszt transakcji w R = +0.073
- sredni czas trzymania = 20.0 dni


### Polowa I: 2017-2021
### Ogolnie
- n = 937, WR = 36.3%, PF = 1.08
- sredni R brutto = +0.05  CI 95% = [-0.07, 0.17]
- sredni R netto  = -0.09  CI 95% = [-0.21, 0.02]
- sredni koszt transakcji w R = +0.138
- sredni czas trzymania = 18.3 dni

#### Po grupach aktywow
| Grupa | n | WR % | PF | sredni R brutto | CI 95% brutto | sredni R netto | CI 95% netto | koszt R | sredni dni |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| AKCJE | 322 | 37.0 | 1.12 | +0.08 | [-0.11, 0.28] | -0.04 | [-0.22, 0.15] | +0.117 | 18.0 |
| INDEKSY | 209 | 34.0 | 1.02 | +0.01 | [-0.28, 0.30] | -0.17 | [-0.44, 0.11] | +0.172 | 17.5 |
| KRIPTO | 18 | 66.7 | 4.00 | +1.00 | [0.33, 1.65] | +0.90 | [0.24, 1.54] | +0.096 | 10.3 |
| SUROWCE | 238 | 34.9 | 0.95 | -0.04 | [-0.24, 0.17] | -0.20 | [-0.39, -0.01] | +0.157 | 14.0 |
| WALUTY | 150 | 36.7 | 1.12 | +0.08 | [-0.17, 0.35] | -0.04 | [-0.30, 0.24] | +0.112 | 28.1 |

#### Po kierunku (LONG / SHORT)
### LONG
- n = 568, WR = 41.5%, PF = 1.36
- sredni R brutto = +0.22  CI 95% = [0.04, 0.38]
- sredni R netto  = +0.03  CI 95% = [-0.13, 0.19]
- sredni koszt transakcji w R = +0.177
- sredni czas trzymania = 18.4 dni

### SHORT
- n = 369, WR = 28.2%, PF = 0.73
- sredni R brutto = -0.20  CI 95% = [-0.38, -0.03]
- sredni R netto  = -0.29  CI 95% = [-0.46, -0.12]
- sredni koszt transakcji w R = +0.078
- sredni czas trzymania = 18.3 dni


### Polowa II: 2022-2026
### Ogolnie
- n = 916, WR = 35.6%, PF = 1.05
- sredni R brutto = +0.03  CI 95% = [-0.10, 0.17]
- sredni R netto  = -0.09  CI 95% = [-0.22, 0.05]
- sredni koszt transakcji w R = +0.113
- sredni czas trzymania = 19.8 dni

#### Po grupach aktywow
| Grupa | n | WR % | PF | sredni R brutto | CI 95% brutto | sredni R netto | CI 95% netto | koszt R | sredni dni |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| AKCJE | 354 | 35.9 | 1.05 | +0.03 | [-0.13, 0.21] | -0.07 | [-0.23, 0.09] | +0.101 | 16.2 |
| INDEKSY | 191 | 32.5 | 0.94 | -0.04 | [-0.30, 0.25] | -0.15 | [-0.40, 0.12] | +0.103 | 13.5 |
| KRIPTO | 20 | 40.0 | 1.33 | +0.20 | [-0.40, 0.80] | +0.04 | [-0.56, 0.64] | +0.157 | 8.2 |
| SUROWCE | 214 | 34.1 | 0.95 | -0.04 | [-0.26, 0.21] | -0.17 | [-0.39, 0.07] | +0.124 | 19.5 |
| WALUTY | 137 | 40.9 | 1.35 | +0.21 | [-0.08, 0.51] | +0.07 | [-0.23, 0.38] | +0.132 | 40.2 |

#### Po kierunku (LONG / SHORT)
### LONG
- n = 504, WR = 38.7%, PF = 1.19
- sredni R brutto = +0.12  CI 95% = [-0.06, 0.31]
- sredni R netto  = -0.03  CI 95% = [-0.21, 0.15]
- sredni koszt transakcji w R = +0.149
- sredni czas trzymania = 18.4 dni

### SHORT
- n = 412, WR = 31.8%, PF = 0.89
- sredni R brutto = -0.08  CI 95% = [-0.27, 0.11]
- sredni R netto  = -0.15  CI 95% = [-0.34, 0.04]
- sredni koszt transakcji w R = +0.068
- sredni czas trzymania = 21.5 dni


## RR 1:1.5 (TP = 1.5 x SL)

### Ogolnie (wszystkie instrumenty)
### Ogolnie
- n = 1853, WR = 42.3%, PF = 1.05
- sredni R brutto = +0.03  CI 95% = [-0.04, 0.10]
- sredni R netto  = -0.08  CI 95% = [-0.15, -0.01]
- sredni koszt transakcji w R = +0.101
- sredni czas trzymania = 14.2 dni

#### Po grupach aktywow
| Grupa | n | WR % | PF | sredni R brutto | CI 95% brutto | sredni R netto | CI 95% netto | koszt R | sredni dni |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| AKCJE | 676 | 43.3 | 1.09 | +0.05 | [-0.05, 0.16] | -0.04 | [-0.14, 0.06] | +0.089 | 13.0 |
| INDEKSY | 400 | 38.2 | 0.91 | -0.05 | [-0.21, 0.11] | -0.17 | [-0.33, -0.01] | +0.112 | 12.0 |
| KRIPTO | 38 | 55.3 | 1.85 | +0.38 | [0.01, 0.76] | +0.26 | [-0.11, 0.64] | +0.116 | 7.7 |
| SUROWCE | 452 | 41.8 | 0.99 | -0.01 | [-0.14, 0.12] | -0.13 | [-0.26, 0.00] | +0.114 | 11.5 |
| WALUTY | 287 | 44.3 | 1.17 | +0.10 | [-0.05, 0.25] | -0.00 | [-0.16, 0.15] | +0.092 | 25.3 |

#### Po kierunku (LONG / SHORT)
### LONG
- n = 1072, WR = 45.1%, PF = 1.18
- sredni R brutto = +0.10  CI 95% = [-0.00, 0.21]
- sredni R netto  = -0.03  CI 95% = [-0.13, 0.07]
- sredni koszt transakcji w R = +0.131
- sredni czas trzymania = 14.0 dni

### SHORT
- n = 781, WR = 38.3%, PF = 0.89
- sredni R brutto = -0.07  CI 95% = [-0.18, 0.03]
- sredni R netto  = -0.14  CI 95% = [-0.25, -0.03]
- sredni koszt transakcji w R = +0.059
- sredni czas trzymania = 14.4 dni


### Polowa I: 2017-2021
### Ogolnie
- n = 937, WR = 42.2%, PF = 1.04
- sredni R brutto = +0.03  CI 95% = [-0.07, 0.12]
- sredni R netto  = -0.09  CI 95% = [-0.18, 0.00]
- sredni koszt transakcji w R = +0.110
- sredni czas trzymania = 13.6 dni

#### Po grupach aktywow
| Grupa | n | WR % | PF | sredni R brutto | CI 95% brutto | sredni R netto | CI 95% netto | koszt R | sredni dni |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| AKCJE | 322 | 43.5 | 1.11 | +0.06 | [-0.09, 0.22] | -0.04 | [-0.18, 0.11] | +0.096 | 13.7 |
| INDEKSY | 209 | 39.2 | 0.96 | -0.03 | [-0.28, 0.22] | -0.16 | [-0.40, 0.07] | +0.130 | 12.5 |
| KRIPTO | 18 | 72.2 | 3.90 | +0.81 | [0.32, 1.22] | +0.72 | [0.22, 1.16] | +0.075 | 7.6 |
| SUROWCE | 238 | 41.2 | 0.95 | -0.04 | [-0.21, 0.14] | -0.17 | [-0.34, 0.00] | +0.128 | 9.7 |
| WALUTY | 150 | 41.3 | 1.04 | +0.02 | [-0.17, 0.22] | -0.07 | [-0.27, 0.12] | +0.092 | 22.0 |

#### Po kierunku (LONG / SHORT)
### LONG
- n = 568, WR = 46.8%, PF = 1.27
- sredni R brutto = +0.15  CI 95% = [0.00, 0.29]
- sredni R netto  = +0.00  CI 95% = [-0.14, 0.14]
- sredni koszt transakcji w R = +0.139
- sredni czas trzymania = 13.9 dni

### SHORT
- n = 369, WR = 35.0%, PF = 0.76
- sredni R brutto = -0.17  CI 95% = [-0.33, -0.01]
- sredni R netto  = -0.24  CI 95% = [-0.40, -0.08]
- sredni koszt transakcji w R = +0.066
- sredni czas trzymania = 13.3 dni


### Polowa II: 2022-2026
### Ogolnie
- n = 916, WR = 42.4%, PF = 1.05
- sredni R brutto = +0.03  CI 95% = [-0.07, 0.14]
- sredni R netto  = -0.07  CI 95% = [-0.17, 0.04]
- sredni koszt transakcji w R = +0.091
- sredni czas trzymania = 14.8 dni

#### Po grupach aktywow
| Grupa | n | WR % | PF | sredni R brutto | CI 95% brutto | sredni R netto | CI 95% netto | koszt R | sredni dni |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| AKCJE | 354 | 43.2 | 1.08 | +0.05 | [-0.10, 0.19] | -0.04 | [-0.19, 0.10] | +0.083 | 12.3 |
| INDEKSY | 191 | 37.2 | 0.87 | -0.08 | [-0.29, 0.15] | -0.18 | [-0.38, 0.04] | +0.092 | 11.5 |
| KRIPTO | 20 | 40.0 | 1.00 | +0.00 | [-0.50, 0.50] | -0.16 | [-0.66, 0.35] | +0.152 | 7.7 |
| SUROWCE | 214 | 42.5 | 1.04 | +0.02 | [-0.17, 0.23] | -0.08 | [-0.28, 0.12] | +0.099 | 13.5 |
| WALUTY | 137 | 47.4 | 1.34 | +0.18 | [-0.06, 0.42] | +0.08 | [-0.17, 0.32] | +0.093 | 28.8 |

#### Po kierunku (LONG / SHORT)
### LONG
- n = 504, WR = 43.3%, PF = 1.09
- sredni R brutto = +0.05  CI 95% = [-0.11, 0.22]
- sredni R netto  = -0.08  CI 95% = [-0.23, 0.08]
- sredni koszt transakcji w R = +0.122
- sredni czas trzymania = 14.2 dni

### SHORT
- n = 412, WR = 41.3%, PF = 1.01
- sredni R brutto = +0.01  CI 95% = [-0.14, 0.15]
- sredni R netto  = -0.05  CI 95% = [-0.20, 0.10]
- sredni koszt transakcji w R = +0.054
- sredni czas trzymania = 15.4 dni


## Wyniki per instrument (obie RR)

| Instrument | Grupa | Zakres dat | Transakcje RR2 | WR RR2 % | R netto RR2 | Transakcje RR1.5 | WR RR1.5 % | R netto RR1.5 |
|---|---|---|---:|---:|---:|---:|---:|---:|
| US500 | INDEKSY | 2017-01-03 -> 2026-12-31 | 42 | 35.7 | -0.12 | 42 | 38.1 | -0.22 |
| US30 | INDEKSY | 2017-01-03 -> 2026-12-31 | 39 | 28.2 | -0.30 | 39 | 35.9 | -0.21 |
| US100 | INDEKSY | 2017-01-03 -> 2026-12-31 | 33 | 36.4 | -0.03 | 33 | 36.4 | -0.18 |
| US2000 | INDEKSY | 2017-01-03 -> 2026-12-31 | 38 | 36.8 | -0.02 | 38 | 42.1 | -0.02 |
| EU50 | INDEKSY | 2016-12-30 -> 2026-12-31 | 41 | 26.8 | -0.36 | 41 | 36.6 | -0.22 |
| FR40 | INDEKSY | 2017-01-02 -> 2026-12-31 | 50 | 32.0 | -0.20 | 50 | 38.0 | -0.18 |
| DE40 | INDEKSY | 2016-12-30 -> 2026-12-30 | 34 | 35.3 | -0.10 | 34 | 35.3 | -0.25 |
| UK100 | INDEKSY | 2017-01-03 -> 2026-12-31 | 44 | 25.0 | -0.46 | 44 | 29.5 | -0.44 |
| JP225 | INDEKSY | 2016-12-30 -> 2026-12-30 | 44 | 34.1 | -0.11 | 44 | 38.6 | -0.15 |
| HK50 | INDEKSY | 2017-01-03 -> 2026-12-31 | 35 | 45.7 | +0.23 | 35 | 54.3 | +0.24 |
| GOLD | SUROWCE | 2017-01-03 -> 2026-12-31 | 32 | 37.5 | -0.08 | 32 | 43.8 | -0.07 |
| SILVER | SUROWCE | 2017-01-03 -> 2026-12-31 | 54 | 35.2 | -0.17 | 54 | 42.6 | -0.13 |
| PLATINUM | SUROWCE | 2017-01-03 -> 2026-12-31 | 67 | 28.4 | -0.56 | 67 | 37.3 | -0.39 |
| PALLADIUM | SUROWCE | 2017-01-03 -> 2026-12-31 | 67 | 44.8 | +0.05 | 67 | 50.7 | +0.07 |
| COPPER | SUROWCE | 2017-01-03 -> 2026-12-31 | 44 | 34.1 | -0.17 | 44 | 34.1 | -0.32 |
| CORN | SUROWCE | 2017-01-03 -> 2026-12-31 | 38 | 31.6 | -0.15 | 38 | 39.5 | -0.10 |
| WHEAT | SUROWCE | 2017-01-03 -> 2026-12-31 | 42 | 33.3 | -0.11 | 42 | 38.1 | -0.15 |
| WTI | SUROWCE | 2017-01-03 -> 2026-12-31 | 36 | 36.1 | -0.11 | 36 | 44.4 | -0.02 |
| BRENT | SUROWCE | 2017-01-03 -> 2026-12-31 | 28 | 46.4 | +0.22 | 28 | 60.7 | +0.40 |
| NATGAS | SUROWCE | 2017-01-03 -> 2026-12-31 | 44 | 20.5 | -0.52 | 44 | 31.8 | -0.31 |
| BITCOIN | KRIPTO | 2017-01-02 -> 2027-01-02 | 38 | 52.6 | +0.44 | 38 | 55.3 | +0.26 |
| EURUSD | WALUTY | 2017-01-02 -> 2026-12-31 | 21 | 38.1 | +0.02 | 21 | 42.9 | -0.04 |
| GBPUSD | WALUTY | 2017-01-02 -> 2026-12-31 | 34 | 47.1 | +0.30 | 34 | 55.9 | +0.33 |
| USDJPY | WALUTY | 2017-01-02 -> 2026-12-31 | 27 | 40.7 | +0.07 | 27 | 44.4 | +0.01 |
| USDCHF | WALUTY | 2017-01-02 -> 2026-12-31 | 28 | 39.3 | +0.10 | 28 | 50.0 | +0.19 |
| AUDUSD | WALUTY | 2017-01-02 -> 2027-01-02 | 31 | 35.5 | -0.03 | 31 | 35.5 | -0.20 |
| NZDUSD | WALUTY | 2017-01-02 -> 2027-01-02 | 31 | 41.9 | +0.14 | 31 | 45.2 | +0.04 |
| USDCAD | WALUTY | 2017-01-02 -> 2027-01-02 | 32 | 31.2 | -0.29 | 32 | 40.6 | -0.16 |
| EURPLN | WALUTY | 2017-01-02 -> 2026-12-31 | 35 | 34.3 | -0.17 | 35 | 42.9 | -0.08 |
| USDPLN | WALUTY | 2017-01-02 -> 2026-12-31 | 22 | 50.0 | +0.40 | 22 | 50.0 | +0.17 |
| EURGBP | WALUTY | 2017-01-02 -> 2026-12-31 | 26 | 30.8 | -0.29 | 26 | 34.6 | -0.29 |
| AAPL | AKCJE | 2017-01-03 -> 2026-12-31 | 33 | 39.4 | +0.10 | 33 | 45.5 | +0.03 |
| MSFT | AKCJE | 2017-01-03 -> 2026-12-31 | 32 | 56.2 | +0.49 | 32 | 59.4 | +0.34 |
| NVDA | AKCJE | 2017-01-03 -> 2026-12-31 | 33 | 45.5 | +0.27 | 33 | 45.5 | +0.06 |
| AMZN | AKCJE | 2017-01-03 -> 2026-12-31 | 41 | 26.8 | -0.38 | 41 | 41.5 | -0.12 |
| GOOGL | AKCJE | 2017-01-03 -> 2026-12-31 | 31 | 35.5 | -0.10 | 31 | 35.5 | -0.25 |
| META | AKCJE | 2017-01-03 -> 2026-12-31 | 31 | 45.2 | +0.15 | 31 | 48.4 | +0.04 |
| TSLA | AKCJE | 2017-01-03 -> 2026-12-31 | 37 | 29.7 | -0.23 | 37 | 37.8 | -0.17 |
| AVGO | AKCJE | 2017-01-03 -> 2026-12-31 | 25 | 36.0 | -0.09 | 25 | 48.0 | +0.07 |
| JPM | AKCJE | 2017-01-03 -> 2026-12-31 | 38 | 28.9 | -0.30 | 38 | 42.1 | -0.09 |
| V | AKCJE | 2017-01-03 -> 2026-12-31 | 32 | 28.1 | -0.25 | 32 | 31.2 | -0.29 |
| XOM | AKCJE | 2017-01-03 -> 2026-12-31 | 43 | 30.2 | -0.19 | 43 | 39.5 | -0.10 |
| UNH | AKCJE | 2017-01-03 -> 2026-12-31 | 35 | 25.7 | -0.37 | 35 | 31.4 | -0.34 |
| JNJ | AKCJE | 2017-01-03 -> 2026-12-31 | 39 | 28.2 | -0.34 | 39 | 38.5 | -0.20 |
| WMT | AKCJE | 2017-01-03 -> 2026-12-31 | 29 | 55.2 | +0.41 | 29 | 65.5 | +0.49 |
| MA | AKCJE | 2017-01-03 -> 2026-12-31 | 32 | 28.1 | -0.31 | 32 | 37.5 | -0.16 |
| PG | AKCJE | 2017-01-03 -> 2026-12-31 | 37 | 37.8 | -0.03 | 37 | 43.2 | -0.05 |
| HD | AKCJE | 2017-01-03 -> 2026-12-31 | 41 | 36.6 | -0.06 | 41 | 41.5 | -0.10 |
| COST | AKCJE | 2017-01-03 -> 2026-12-31 | 28 | 42.9 | +0.12 | 28 | 57.1 | +0.32 |
| NFLX | AKCJE | 2017-01-03 -> 2026-12-31 | 23 | 47.8 | +0.31 | 23 | 47.8 | +0.10 |
| AMD | AKCJE | 2017-01-03 -> 2026-12-31 | 36 | 38.9 | +0.04 | 36 | 41.7 | -0.08 |

## Kryterium: czy RR 1.5 jest lepsze od RR 2.0?

Kryterium ustalone z góry: RR 1.5 jest lepsze tylko, jesli w OBU polowach (2017-2021 i 2022-2026)
ma srednia R netto > 0 oraz wyksza niz RR 2.0.

- Polowa I (2017-2021): RR 1:2 R netto = -0.09, RR 1.5 R netto = -0.09
- Polowa II (2022-2026): RR 1:2 R netto = -0.09, RR 1.5 R netto = -0.07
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