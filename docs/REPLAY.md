# Replay 10 lat — raport kontroli sensownosci regul (Czesc 1)

## Sito jakosci danych (lite/qualify.py, snapshot 2026-12-05) — po korekcie kryteriow

Kryteria integralnosci danych (ustalone z gory, przed replayem):
  - >= 2000 swiec D1; ostatnia swieca <= 4 dni vs snapshot; brak NaN/zer
  - OHLC: naruszenie <= 0.1 ATR(14) naprawiane (high=max(high,open,close), low=min(low,open,close));
    naruszenie > 0.1 ATR(14) = wiersz usuwany; po naprawie max 3 wiersze bledne
  - luka = odstęp miedzy kolejnymi swiecami D1 > 6 dni kalendarzowych; max 3 luki i zadna dluzsza niz 10 dni
  - skoki |close/close_prev-1| > 12% <= 3; ATR(14)/cena > 0.05%

| symbol | swiece | pierwsza | ostatnia | luki (>6d) | luki daty | skoki >12% | OHCL napr/usu/bledne | decyzja |
|--------|--------|----------|----------|------------|-----------|------------|----------------------|---------|
| us500 | 2514 | 2016-12-05 | 2026-12-04 | 0 | - | 0 | 0/0/0 | OK |
| uk100 | 2526 | 2016-12-05 | 2026-12-04 | 0 | - | 0 | 0/0/0 | OK |
| eurusd | 2602 | 2016-12-05 | 2026-12-04 | 0 | - | 0 | 67/2/2 | OK |
| usdjpy | 2602 | 2016-12-05 | 2026-12-04 | 0 | - | 0 | 159/2/2 | OK |
| gold | 2516 | 2016-12-05 | 2026-12-04 | 0 | - | 0 | 0/0/0 | OK |

Wszystkie 5 instrumentow przechodza sito -> gracz replayu na wszystkich 5. Brak instrumentow w DEFERRED z tego cyklu.
