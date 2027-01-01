# Diagnostyka backtestu D1 – EMA 9/107 + SuperTrend 17/4 (okno 5 swiec)

Silnik: `backend/strategy.py` (`find_all_signals`, bufor 0.1 x ATR, okno 5 swiec).
Parametry niezmienione: SL = 1.5 x ATR(14), TP = 2 x SL (RR 1:2), EMA 9/107, SuperTrend 17/4.
Instrumenty: z `backend/config.py` (10 symboli, D1, 5y).
Wejscie: otwarcie nastepnej swiecy po swiecy sygnalu. SL i TP w jednej swiecy = SL.
Luka za SL (otwarcie juz poza poziomem SL) = wyjscie po otwarciu.
Wyniki w R (jednostka ryzyka = odleglosc wejscie->SL).

## Zaklady kosztowe (slowniki do edycji w kodzie)
- Spread w % ceny na transakcję: forex 0.01, indeksy 0.02, zloto 0.02, pozostale 0.10.
- Swap w % ceny za dzien trzymania: forex 0.005, domyslnie 0.015.
- Koszt transakcji (R) = (spread + swap x dni) / ryzyko w % ceny.
  To zalozenia (nie koszty rzeczywiste brokera), opisane w raporcie.

Legenda: n = liczba transakcji, WR = win rate (R brutto > 0), PF = profit factor,
  mean R gross / net = srednia R przed i po kosztach, CI 95% = bootstrap po miesiacach wejścia.

## Ogolnie (wszystkie instrumenty)
- n = 194, WR = 36.6%, PF = 1.15
- sredni R (brutto/przed kosztami) = +0.10  95% CI = [-0.16, 0.36]
- sredni R (netto/po kosztach)   = -0.03  95% CI = [-0.28, 0.23]

## Rozbicie na grupy aktywow
| Grupa | n | WR % | PF | sredni R brutto | CI 95% brutto | sredni R netto | CI 95% netto |
|---|---:|---:|---:|---:|---:|---:|---:|
| INDEKSY | 65 | 29.2 | 0.77 | -0.16 | [-0.51, 0.22] | -0.29 | [-0.63, 0.08] |
| KRIPTO | 20 | 45.0 | 1.64 | +0.35 | [-0.29, 0.98] | +0.31 | [-0.33, 0.93] |
| SUROWCE | 59 | 33.9 | 1.19 | +0.13 | [-0.34, 1.01] | +0.02 | [-0.47, 0.86] |
| WALUTY | 50 | 46.0 | 1.52 | +0.29 | [-0.12, 0.90] | +0.13 | [-0.43, 0.75] |

## Rozbicie na kierunek (LONG / SHORT)
### LONG
- n = 110, WR = 36.4%, PF = 1.08
- sredni R brutto = +0.06  CI 95% = [-0.16, 0.54]
- sredni R netto  = -0.09  CI 95% = [-0.28, 0.39]

### SHORT
- n = 84, WR = 36.9%, PF = 1.24
- sredni R brutto = +0.15  CI 95% = [-0.39, 0.36]
- sredni R netto  = +0.06  CI 95% = [-0.49, 0.26]

## Okresy: pierwsze 5 lat vs ostatnie 5 lat
- Zakres danych: 2022-01-04 -> 2026-12-03
- Pierwsze 5 lat: do 2027-01-04
- Ostatnie 5 lat: od 2021-12-02

### Pierwsze 5 lat
- n = 194, WR = 36.6%, PF = 1.15
- sredni R brutto = +0.10  CI 95% = [-0.16, 0.36]
- sredni R netto  = -0.03  CI 95% = [-0.28, 0.23]

### Ostatnie 5 lat
- n = 194, WR = 36.6%, PF = 1.15
- sredni R brutto = +0.10  CI 95% = [-0.16, 0.36]
- sredni R netto  = -0.03  CI 95% = [-0.28, 0.23]

## Różnice utrzymujące się w obu okresach
- Sredni R brutto: 
  podobny w obu okresach miedzy okresami.
- Win rate: 
  podobny w obu okresach (roznica < 3 pp).
- Profit factor: 
  porownywalny miedzy okresami.

Uwaga: to diagnostyka, nie optymalizacja. Parametry i lista instrumentow nie zostaly zmienione.
Brak wysyłki do Firebase ani Telegrama.

## Warunki ATR w silniku (backend/strategy.py)
- Bufor SuperTrend (ST_FLIP_BUFFER_ATR = 0.1): JUŻ BYŁ W KODZIE — kierunek zmienia się na wzrostowy dopiero gdy close > górna wstęga + 0.1 × ATR, a na spadkowy gdy close < dolna wstęga - 0.1 × ATR (ATR okresu 17, ten sam co SuperTrend). Sama linia bez przesunięcia.
- Filtr separacji (GAP_MULT = 0.1, |EMA9 - EMA107| > 0.1 × ATR(14)): JUŻ BYŁ W KODZIE — osobna reguła niż bufor, stosowana w `find_all_signals`.
Diagnostyka korzysta z tych samych funkcji ze `strategy.py` (`find_all_signals`); nie duplikuje logiki.