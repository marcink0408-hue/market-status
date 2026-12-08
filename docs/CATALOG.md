# CATALOG — Pakiety strategii rynkowych (skaner EOD D1)

Niniejszy dokument kataloguje rodziny strategii rozważane w projekcie, ich status wdrożenia oraz regułę łączenia pakietów w jednej strategii.

## P1 — Trend + poziomy (wdrożone jako S4)

Elementy:
- SMA 50 i SMA 200 (reżim trendu; LONG gdy SMA50 > SMA200, SHORT gdy SMA50 < SMA200),
- krzyże średnich: złoty krzyż (SMA50[i] > SMA200[i] i SMA50[i-1] <= SMA200[i-1]), krzyż śmierci (odwrotnie) — znaczniki ▲/▼ na wykresie,
- pivoty Fibonacciego tygodniowe (PP, R1, R2, R3, S1, S2, S3) z poprzedniego zamkniętego tygodnia kalendarzowego jako linie poziome z etykietami,
- pullback do SMA50 (ceny zbliżające się do SMA50),
- filtr ADX (opcjonalny, nie wdrożony w S4 — S4 opiera się wyłącznie na SMA50/200 i pivotach).

Wdrożenie: **S4 "Trend 50/200 + Pivot"** (reguły sztywne, bez optymalizacji) z mapą `live` dla wszystkich 5 instrumentów, status początkowy OBSERWACJA.

## P2 — Powrót do średniej

Elementy:
- RSI(2) + filtr SMA200 (KUP gdy RSI2 bardzo niski w trendu wzrostowym, SPRZEDAJ gdy bardzo wysoki w trendzie spadkowym),
- IBS (Internal Bar Score),
- Bollinger reversion (powrót do średniej Bollingera),
- Stochastic (przecięcia %K/%D w strefach przetransformowanych),
- Gap Fill (zamknięcie luki otwarcia).

## P3 — Zmienność

Elementy:
- NR7 (najmniejszy zakres H-L z 7 ostatnich świec) — wdrożone jako **S3** (status KANDYDAT dla gold),
- Bollinger Squeeze (ściśnięcie pasów Bollingera),
- Inside Bar (świecza w zakresie matki),
- Donchian (wybicie kanału Donchiana 20 — obecnie w silniku legacy_setups jako BREAKOUT).

## P4 — Momentum

Elementy:
- MACD (linia MACD i sygnał, histogram),
- SuperTrend (kierunek trendu i poziomy stop),
- przecięcie średnich 20/50 (EMA/SMA).

## P5 — Świece (jako wyzwalacz dla P1/P2)

Elementy:
- Pin Bar, Engulfing, Harami, Piercing, Dark Cloud Cover,
- gwiazdy (wieczorna, poranna), żołnierze i kruki (trzy białe士兵 / trzy czarne kruki),
- Doji, Marubozu.

W P5 wykorzystywane wyłącznie jako wyzwalacz (entry trigger) w ramach strategii z P1 (trend) lub P2 (powrót do średniej), nie jako samodzielna strategia.

## Niewykonalne teraz

- ORB (Opening Range Breakout) — wymaga danych intraday,
- VWAP — wymaga danych intraday i wolumenu,
- Overnight — wymaga danych sesyjnych (otwarcie/zamknięcie rynku),
- Gap and Go — wymaga wykrycia luki otwarcia i danych intraday,
- Volume Spike — wymaga wiarygodnych danych wolumenu (CFD XTB nie dostarcza spójnego wolumenu D1).

## Odłożone (trudne formacje)

Trudne formacje świecowe i wzorce harmoniczne (np. Gartley, Bat, Crab, cykle Ganna) odłożone — wymagają większej ilości danych i walidacji statystycznej przed wdrożeniem.

## Zasada łączenia pakietów

- **P2 (powrót do średniej) NIE łączy się z P3 (zmienność) ani P4 (momentum) w jednej strategii.** Pakiety P2 i P3/P4 mają sprzeczne założenia dotyczące kierunku ruchu ceny po sygnale.
- P1 (trend + poziomy) może być łączone z P5 (świece jako wyzwalacz).
- Każda nowa strategia (przed nadaniem statusu KANDYDAT) musi przejść skrypt `scripts/evaluate_strategy.py <id>` (backtest wektoryzowany D / V / H) i spełnić kryteria KANDYDAT: n_D >= 100, avgR_D > 0, n_V >= 30, avgR_V > 0 oraz w H: avgR_H > 0, n_H >= 30 i avgR_H / SE_H >= 2.0. W przeciwnym razie strategia otrzymuje status OBSERWACJA.
- Wielokrotne testowanie na tych samych danych historycznych podnosi ryzyko doboru do danych (data mining); wyniki wymagają weryfikacji out-of-sample.

## Status wdrożeń

| Pakiet | Strategia | id w rejestrze | Status |
|--------|-----------|----------------|--------|
| P1 | Trend 50/200 + Pivot | S4 | wdrożony, OBSERWACJA (wszystkie 5 instrumentów) |
| P3 | NR7 | S3 | wdrożony, KANDYDAT (gold), OBSERWACJA (reszta) |
| P1/P3 | Setupy klasyczne (PULLBACK/INSIDE_BAR/BREAKOUT) | legacy_setups | wdrożony, OBSERWACJA |
| P2 | — | — | nie wdrożone |
| P4 | — | — | nie wdrożone |
| P5 | — | — | nie wdrożone (tylko jako wyzwalacz) |
| niewykonalne | ORB, VWAP, Overnight, Gap and Go, Volume Spike | — | nie wdrożone (brak danych) |

## Strategie w silniku

Tabela przedstawia strategie z klucza `live` w `core/strategy_map.json` (id, polska nazwa, status) per instrument.

| Instrument | Strategia (id) | Polska nazwa | Status |
|------------|----------------|--------------|--------|
| us500 | legacy_setups | Setupy klasyczne | OBSERWACJA |
| us500 | S4 | Trend 50/200 + Pivot | OBSERWACJA |
| uk100 | legacy_setups | Setupy klasyczne | OBSERWACJA |
| uk100 | S4 | Trend 50/200 + Pivot | OBSERWACJA |
| eurusd | legacy_setups | Setupy klasyczne | OBSERWACJA |
| eurusd | S4 | Trend 50/200 + Pivot | OBSERWACJA |
| usdjpy | legacy_setups | Setupy klasyczne | OBSERWACJA |
| usdjpy | S4 | Trend 50/200 + Pivot | OBSERWACJA |
| gold | S3 | NR7 | KANDYDAT |
| gold | S4 | Trend 50/200 + Pivot | OBSERWACJA |

Statusy ustalane przez `scripts/evaluate_strategy.py` według kryteriów KANDYDAT: n_D >= 100, avgR_D > 0, n_V >= 30, avgR_V > 0 oraz w H: avgR_H > 0, n_H >= 30 i avgR_H / SE_H >= 2.0; w przeciwnym razie OBSERWACJA.