# Replay 10 lat — raport kontroli sensownosci regul (Czesc 1)

## Bramka — NIE SPEŁNIONA

Replay nie został wykonany, ponieważ **żaden z 5 aktywnych instrumentów nie przeszedł sito jakości danych** (patrz tabela ponizej). W efekcie nie ma instrumentu OK, dla którego można by uruchomić `lite/replay.py`, a zatem warunek (iii) (łącznie >= 30 sygnałów w 10 latach) nie może być spełniony (0 sygnałów).

| Warunek bramki | Wynik | Liczby |
|---|---|---|
| (i) łączna expectancy po kosztach > 0 | N/A (brak instrumentów OK) | 0 instrumentów OK |
| (ii) żaden rok kalendarzowy nie daje >50% sumy dodatnich R | N/A | — |
| (iii) łącznie >= 30 sygnałów w 10 latach | **NIE SPEŁNIONY** | 0 sygnałów (brak instrumentów OK) |

**Decyzja: kończymy po Części 1.** Nie przechodzimy do Części 2 (frontend/automat). W raporcie propozycje zmian (maks. 3), uzasadnione danymi, bez wdrażania.

## Tabela sito jakości danych (lite/qualify.py, snapshot 2026-12-05)

Kryteria (ustalone z góry): >=2000 swiec D1; ostatnia swieca <=4 dni vs snapshot; brak NaN/zer; high>=max(open,close), low<=min(open,close); luki dni handlowych <=2%; skoki |close/close_prev-1|>12% <=3; ATR(14)/cena >0.05%.

| symbol | lata | swiece | pierwsza | ostatnia | luki % | skoki (daty) | decyzja | powod |
|--------|------|--------|----------|----------|--------|--------------|---------|-------|
| us500 | 10.0 | 2514 | 2016-12-05 | 2026-12-04 | 3.82 | - | ODRZUCONY | luki 3.82% > 2.0% |
| uk100 | 10.0 | 2526 | 2016-12-05 | 2026-12-04 | 3.33 | - | ODRZUCONY | luki 3.33% > 2.0% |
| eurusd | 10.0 | 2602 | 2016-12-05 | 2026-12-04 | 0.31 | - | ODRZUCONY | naruszenia OHLC: 69 |
| usdjpy | 10.0 | 2602 | 2016-12-05 | 2026-12-04 | 0.31 | - | ODRZUCONY | naruszenia OHLC: 161 |
| gold | 10.0 | 2516 | 2016-12-05 | 2026-12-04 | 3.74 | - | ODRZUCONY | luki 3.74% > 2.0% |

Wszystkie 5 instrumentow przeniesiono do `DEFERRED` w `lite/config.py` (commit `6a72173`), bez zamiennika.

## Wyniki replayu

Nie wykonano (brak instrumentów OK). Brak metryk per symbol, per kierunek, per typ triggera, brak baseline, brak rozkładu statusów dziennych.

## Propozycje zmian (maksymalnie 3, uzasadnione danymi, bez wdrażania)

1. **Złagodź próg luk dni handlowych z 2% na ok. 4%.** Dwa indeksy (us500 3.82%, gold 3.74%) i uk100 (3.33%) odpadły wyłącznie z powodu luk causés świętami giełdowymi (np. Boże Narodzenie, Nowy Rok, Wielkanoc) — to cecha danych D1, nie błąd jakościowy. Przy progu 4% us500, uk100, gold spełniłyby kryterium luk.
2. **Obsłuż naruszenia OHLC w eurusd/usdjpy przez korektę źródłową zamiast odrzucenia.** 69 (eurusd) i 161 (usdjpy) wierszy ma `high < max(open, close)` lub `low > min(open, close)` — prawdopodobnie ułamkowe różnice cen z Yahoo (rounding). Poprawka `high = max(high, open, close)`, `low = min(low, open, close)` przed qualifikacją przywróciłaby oba instrumenty FX.
3. **Rozważ źródło alternatywne dla gold (GC=F ma luki z kontraktów terminowych).** Luki gold (3.74%) wynikają z przerw w notowaniach kontraktu terminowego. Źródło CFD lub ciągła seria sklejona mogłaby obniżyć luki poniżej 2%.

## Zastrzeżenie

To kontrola sensowności reguł na danych Yahoo (kontrakt terminowy dla złota), nie gwarancja skuteczności. Dane z Yahoo są orientacyjne — przed jakimkolwiek użyciem na rzeczywistym kapitale przeliczyć poziomy na kwotowanie XTB.
