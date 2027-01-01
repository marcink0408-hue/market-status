# Diagnostyka backtestu D1 – EMA 9/107 + SuperTrend 17/4 (okno 5 swiec)

Silnik: `backend/strategy.py` (`find_all_signals`, bufor 0.1 x ATR, okno 5 swiec).
Parametry niezmienione: SL = 1.5 x ATR(14), TP = 2 x SL (RR 1:2), EMA 9/107, SuperTrend 17/4.
Instrumenty: z `backend/config.py` (11 symboli, D1, pobrane period=10y, interval=1d).
Wejscie: otwarcie nastepnej swiecy po swiecy sygnalu. SL i TP w jednej swiecy = SL.
Luka za SL (otwarcie juz poza poziomem SL) = wyjscie po otwarciu.
Wyniki w R (jednostka ryzyka = odleglosc wejscie->SL).

## Zaklady kosztowe (slowniki do edycji w kodzie)
- Spread w % ceny na transakcję: forex 0.01, indeksy 0.02, zloto 0.02, pozostale 0.10.
- Swap w % ceny za dzien trzymania: forex 0.005, domyslnie 0.015.
- Koszt transakcji (R) = (spread + swap x dni) / ryzyko w % ceny.
  To zalozenia (nie koszty rzeczywiste brokera), opisane w raporcie.

Legenda: n = liczba transakcji, WR = win rate (R brutto > 0), PF = profit factor,
  mean R brutto/netto = srednia R przed i po kosztach, CI 95% = bootstrap po miesiacach wejścia,
  bootstrap: resamplowanie miesięcy ze zwracaniem, srednia ze WSZYSTKICH transakcji w miesiącach,
  n_boot=10000, seed=42.

## Dane pobrane na instrument (11 symboli)
| Instrument | Grupa | Swiecy | Zakres dat | Transakcje |
|---|---|---:|---|---:|
| us500 | INDEKSY | 2513 | 2017-01-03 -> 2026-12-31 | 42 |
| eu50 | INDEKSY | 2512 | 2016-12-30 -> 2026-12-31 | 41 |
| uk100 | INDEKSY | 2525 | 2017-01-03 -> 2026-12-31 | 44 |
| gold | SUROWCE | 2515 | 2017-01-03 -> 2026-12-31 | 32 |
| silver | SUROWCE | 2514 | 2017-01-03 -> 2026-12-31 | 54 |
| copper | SUROWCE | 2515 | 2017-01-03 -> 2026-12-31 | 44 |
| eurpln | WALUTY | 2602 | 2017-01-02 -> 2027-01-01 | 35 |
| eurusd | WALUTY | 2601 | 2017-01-02 -> 2027-01-01 | 21 |
| usdpln | WALUTY | 2600 | 2017-01-02 -> 2026-12-31 | 22 |
| usdjpy | WALUTY | 2601 | 2017-01-02 -> 2027-01-01 | 27 |
| bitcoin | KRIPTO | 3653 | 2017-01-01 -> 2027-01-01 | 38 |

**Uwaga:** wszystkie 11 instrumentów ma dane — żaden nie brakuje. Wcześniejsze 10 wynikało zapewne z filtra okresu 5y / MIN_CANDLES=300 w `fetch_data` silnika; diagnostyka pobiera okres 10y bez tego filtra.

## Ogolnie (wszystkie instrumenty)
### Ogolnie
- n = 400, WR = 36.0%, PF = 1.08
- sredni R brutto = +0.05  CI 95% = [-0.10, 0.21]
- sredni R netto  = -0.08  CI 95% = [-0.23, 0.07]
- sredni koszt transakcji w R = +0.132  (spread +0.024 + swap +0.107)
- sredni czas trzymania = 16.4 dni

#### Po grupach aktywow
| Grupa | n | WR % | PF | sredni R brutto | CI 95% brutto | sredni R netto | CI 95% netto | koszt R (spr+swap) | sredni dni |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| INDEKSY | 127 | 30.7 | 0.87 | -0.09 | [-0.35, 0.18] | -0.24 | [-0.48, 0.01] | +0.145 | 16.3 |
| KRIPTO | 38 | 52.6 | 2.21 | +0.57 | [0.13, 1.03] | +0.53 | [0.09, 0.99] | +0.040 | 9.7 |
| SUROWCE | 130 | 33.8 | 0.95 | -0.04 | [-0.31, 0.27] | -0.16 | [-0.43, 0.14] | +0.128 | 11.5 |
| WALUTY | 105 | 39.0 | 1.25 | +0.15 | [-0.18, 0.50] | +0.00 | [-0.33, 0.35] | +0.152 | 25.1 |

#### Po kierunku (LONG / SHORT)
### LONG
- n = 229, WR = 38.9%, PF = 1.18
- sredni R brutto = +0.12  CI 95% = [-0.09, 0.33]
- sredni R netto  = -0.03  CI 95% = [-0.23, 0.18]
- sredni koszt transakcji w R = +0.147  (spread +0.026 + swap +0.121)
- sredni czas trzymania = 17.2 dni

### SHORT
- n = 171, WR = 32.2%, PF = 0.96
- sredni R brutto = -0.03  CI 95% = [-0.27, 0.22]
- sredni R netto  = -0.14  CI 95% = [-0.39, 0.12]
- sredni koszt transakcji w R = +0.111  (spread +0.022 + swap +0.089)
- sredni czas trzymania = 15.4 dni


## Polowa I: 2017-2021
### Ogolnie
- n = 210, WR = 35.7%, PF = 1.04
- sredni R brutto = +0.03  CI 95% = [-0.15, 0.22]
- sredni R netto  = -0.11  CI 95% = [-0.27, 0.08]
- sredni koszt transakcji w R = +0.135  (spread +0.027 + swap +0.108)
- sredni czas trzymania = 15.3 dni

#### Po grupach aktywow
| Grupa | n | WR % | PF | sredni R brutto | CI 95% brutto | sredni R netto | CI 95% netto | koszt R (spr+swap) | sredni dni |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| INDEKSY | 64 | 32.8 | 1.03 | +0.02 | [-0.35, 0.39] | -0.14 | [-0.49, 0.20] | +0.162 | 16.2 |
| KRIPTO | 18 | 66.7 | 3.96 | +0.99 | [0.34, 1.61] | +0.95 | [0.31, 1.58] | +0.033 | 11.4 |
| SUROWCE | 70 | 32.9 | 0.77 | -0.16 | [-0.44, 0.11] | -0.30 | [-0.57, -0.03] | +0.136 | 9.2 |
| WALUTY | 58 | 32.8 | 0.95 | -0.03 | [-0.42, 0.41] | -0.17 | [-0.55, 0.26] | +0.136 | 23.1 |

#### Po kierunku (LONG / SHORT)
### LONG
- n = 121, WR = 40.5%, PF = 1.27
- sredni R brutto = +0.16  CI 95% = [-0.11, 0.47]
- sredni R netto  = +0.02  CI 95% = [-0.24, 0.32]
- sredni koszt transakcji w R = +0.144  (spread +0.030 + swap +0.114)
- sredni czas trzymania = 15.4 dni

### SHORT
- n = 89, WR = 29.2%, PF = 0.79
- sredni R brutto = -0.15  CI 95% = [-0.40, 0.10]
- sredni R netto  = -0.28  CI 95% = [-0.53, -0.02]
- sredni koszt transakcji w R = +0.123  (spread +0.024 + swap +0.099)
- sredni czas trzymania = 15.2 dni


## Polowa II: 2022-2026
### Ogolnie
- n = 190, WR = 36.3%, PF = 1.13
- sredni R brutto = +0.08  CI 95% = [-0.16, 0.33]
- sredni R netto  = -0.04  CI 95% = [-0.28, 0.20]
- sredni koszt transakcji w R = +0.127  (spread +0.021 + swap +0.107)
- sredni czas trzymania = 17.6 dni

#### Po grupach aktywow
| Grupa | n | WR % | PF | sredni R brutto | CI 95% brutto | sredni R netto | CI 95% netto | koszt R (spr+swap) | sredni dni |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| INDEKSY | 63 | 28.6 | 0.72 | -0.20 | [-0.55, 0.18] | -0.33 | [-0.65, 0.02] | +0.128 | 16.5 |
| KRIPTO | 20 | 40.0 | 1.34 | +0.20 | [-0.40, 0.80] | +0.16 | [-0.44, 0.76] | +0.045 | 8.2 |
| SUROWCE | 60 | 35.0 | 1.16 | +0.11 | [-0.37, 0.72] | -0.01 | [-0.49, 0.59] | +0.119 | 14.1 |
| WALUTY | 47 | 46.8 | 1.69 | +0.38 | [-0.14, 0.93] | +0.21 | [-0.33, 0.77] | +0.172 | 27.7 |

#### Po kierunku (LONG / SHORT)
### LONG
- n = 108, WR = 37.0%, PF = 1.10
- sredni R brutto = +0.06  CI 95% = [-0.23, 0.38]
- sredni R netto  = -0.09  CI 95% = [-0.37, 0.22]
- sredni koszt transakcji w R = +0.151  (spread +0.022 + swap +0.129)
- sredni czas trzymania = 19.2 dni

### SHORT
- n = 82, WR = 35.4%, PF = 1.17
- sredni R brutto = +0.11  CI 95% = [-0.29, 0.53]
- sredni R netto  = +0.02  CI 95% = [-0.39, 0.43]
- sredni koszt transakcji w R = +0.097  (spread +0.020 + swap +0.077)
- sredni czas trzymania = 15.5 dni


## Wnioski z obu polow
- Sredni R brutto: polowa I = +0.03, polowa II = +0.08 (roznica -0.06 R).
- Win rate: polowa I = 35.7%, polowa II = 36.3% (roznica -0.6 pp).
- Profit factor: polowa I = 1.04, polowa II = 1.13 (roznica -0.09).
- Liczba transakcji: polowa I = 210, polowa II = 190.

Interpretacja: wnioskujemy z powyzszych liczb; nie ma tu gotowych formułek.
Różnice między polowami i cechy utrzymujące się sa oceniane na podstawie faktycznych wartosci.

Uwaga: to diagnostyka, nie optymalizacja. Parametry i lista instrumentow nie zostaly zmienione.
Brak wysyłki do Firebase ani Telegrama.