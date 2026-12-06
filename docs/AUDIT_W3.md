# Audyt wariantu W3 i danych z docs/FREQUENCY.md

Data audytu: 2026-12-06. Wszystkie liczby pochodzą z uruchomionego backtestu (`core/backtest.py`) na danych wyłącznie z `data_cache/` (brak sieci). Okresy: A = 2016-2021, B = 2022-2026, razem = 2016-2026. Instrumenty: us500, uk100, eurusd, usdjpy, gold. Koszt transakcji: 0.05R. RR = 2.5, SL 1.0-3.0 ATR, wyjście czasowe po 20 świec, reguła jednej pozycji na instrument.

## 1. Przyczyna anomalii A (wypełnienia W0: ~4/instrument → 689 łącznie)

**Różnica wynika wyłącznie ze zmiany DANYCH, nie kodu.**

## 2. Przegląd kodu W3 (core/backtest.py) — punkt / OK lub BŁĄD / odniesienie

| # | Punkt kontroli | Wynik | Odniesienie (plik / funkcja) |
|---|---|---|---|
| 1 | Sygnał wyłącznie z danych zamknięcia świecy t; wejście po open t+1; brak lookahead | OK | `core/backtest.py` `_simulate` (tryb `next_open`); `core/setups.py` `detect`; wskaźniki przyczynowe (`core/indicators.py`: ATR z `prev_close.shift(1)`, EMA, Donchian `shift(1).rolling`) |
| 2 | SL i TP od FAKTYCZNEJ ceny wejścia (open t+1), RR 2.5, limity SL [1.0-3.0] ATR | **BŁĄD (naprawiono)** | `core/backtest.py` `_simulate` — wcześniej stop/target z `sig.entry`/`sig.stop`/`sig.target` zamiast od `entry_price = open[i+1]` |
| 3 | ATR i wskaźniki świecy sygnału bez danych z przyszłości | OK | `core/indicators.py` (wszystkie obliczenia przyczynowe; Donchian `shift(1)` przed rolling) |
| 4 | Świeca wejścia: SL przed TP w tej samej świecy (pesymistycznie); gap na open poza SL → wypełnienie po open | OK | `core/backtest.py` `_simulate_exit` (SL sprawdzane przed TP w tej samej świecy) |

## 3. Znalezione i naprawione błędy

**Błąd 1 (krytyczny, źródło anomalni B) — W3: SL/TP liczone od poziomu zlecenia oczekującego, nie od faktycznego wejścia.**
W trybie `next_open` (`core/backtest.py`, `_simulate`) wejście następuje przy `open[i+1]`, ale `stop`/`target` pobierano z `sig.stop`/`sig.target`, wyliczonych względem `sig.entry` (poziomu zlecenia oczekującego). Skutek: `risk = abs(open[i+1] - sig.stop)` nie był równe `stop_atr * ATR`, RR nie wynosiło 2.5, a odległość SL w jednostkach ATR wychodziła poza przedział [1.0, 3.0]. Wynik w R był zniekształcony, co sztucznie podawało avgR W3 = 0.208 (werdykt "istotne statystycznie") przy czym baseline i Donchian dawały wyniki bliskie zera.


## 4. Wyniki po poprawkach (dane z data_cache/, okresy A / B / razem)

### W0 (reguły z commitu 26ba8e9, tryb "level" — niezmienione)

Per instrument (okres razem): us500 n=147 avgR=0.1194; uk100 n=149 avgR=-0.0885; eurusd n=127 avgR=0.032; usdjpy n=127 avgR=0.0393; gold n=139 avgR=0.2631.

| Okres | n | avgR/wypełnioną | SE | ±2SE | Istotne? |
|---|---|---|---|---|---|
| A | 373 | 0.008 | 0.0695 | 0.1391 | NIE |
| B | 319 | 0.137 | 0.0771 | 0.1542 | NIE |
| razem | 689 | 0.0726 | 0.0518 | 0.1036 | NIE |

### W3 (next_open, POPRAWIONY)

Per instrument (okres razem):

| Instrument | n | avgR/wypełnioną | SE | ±2SE | Percentyl vs baseline | Placebo avgR (kierunek odwrócony) |
|---|---|---|---|---|---|---|
| us500 | 187 | 0.1427 | 0.0954 | 0.1907 | 67.0 | -0.2022 |
| uk100 | 202 | -0.1894 | 0.0817 | 0.1634 | 64.2 | +0.1543* |
| eurusd | 201 | 0.0251 | 0.0812 | 0.1624 | 88.2 | -0.0760 |
| usdjpy | 194 | 0.0686 | 0.0863 | 0.1726 | 62.4 | -0.1759 |
| gold | 196 | 0.1994 | 0.0982 | 0.1964 | 31.8 | -0.0592 |


## 5. Zakres dat danych per instrument

| Instrument | Liczba świec D1 | Pierwsza data | Ostatnia data |
|---|---|---|---|
| us500 | 16303 | 1962-01-02 | 2026-12-04 |
| uk100 | 10840 | 1984-01-03 | 2026-12-04 |
| eurusd | 5953 | 2003-12-01 | 2026-12-06 |
| usdjpy | 7778 | 1996-10-30 | 2026-12-04 |
| gold | 5510 | 2000-08-31 | 2026-12-04 |

## 6. Wynik punktu 5 — data_loader a ścieżka produkcyjna

`core/data_loader.py`: `fetch_d1(symbol, period, use_cache=False)`. Domyślnie (`use_cache=False`) zawsze pobiera świeże dane z yfinance — ścieżka produkcyjna używana przez `core/pipeline.py` i `run_daily.py` (wywołują `fetch_d1(cfg["yahoo"])` bez parametru). Cache CSV (`data_cache/<symbol>_D1.csv`) odczytywany jest wyłącznie gdy wywołujący (backtest) przekaże jawnie `use_cache=True`; `core/backtest.py` `run_backtest` przekazuje `use_cache=True`.

**Gwarancja spełniona:** domyślna ścieżka (pipeline, run_daily) zawsze pobiera świeże dane z yfinance jak przed zmianą; backtest używa cache tylko przez jawny parametr. Nie zmieniono domyślnych wartości `ENTRY_MODE` ani innych parametrów silnika na żywo.

## 7. Werdykt

- **Czy W3 daje średnio >= 1 wypełnioną transakcję tygodniowo łącznie (5 instrumentów)?** TAK. W3 (razem) = 980 wypełnień w ok. 574 tygodniach (2016-2026) ≈ 1.71/tydzień ≥ 1.
- **Czy avgR jest odróżnialny od zera?** NIE. Kryterium TAK tylko gdy jednocześnie: |avgR| > 2SE, n >= 100 i percentyl vs baseline >= 95. Dla W3 (razem): |0.0468| < 0.0797 (2SE) — niespełnione; n=980 ≥ 100 — spełnione; percentyl 56.4 < 95 — niespełnione. Więc **NIE**.

**Podsumowanie:** po poprawce błędu symulacji W3 (SL/TP od faktycznej ceny wejścia) średnie R W3 spadły z 0.208 do 0.0468 i nie są statystycznie odróżnialne od zera. W3 spełnia warunek częstotliwości (≥1 wypełnienie/tydzień), ale nie wykazuje przewagi nad baseline ani istotności statystycznej.

\* uk100: oryginalny W3 jest ujemny, więc odwrócenie kierunku daje dodatni placebo — nie jest to systematyczny błąd (przy dodatnim oryginale flipped jest ujemny/bliski zera).

| Okres | n | avgR/wypełnioną | SE | ±2SE |
|---|---|---|---|---|
| A | 533 | -0.0 | 0.0527 | 0.1054 |
| B | 449 | 0.0975 | 0.0605 | 0.1209 |
| razem | 980 | 0.0468 | 0.0399 | 0.0797 |

**Baseline losowy** (500 powtórzeń, stałe ziarno 42, taka sama liczba wejść co W3, kierunek z reżimu UP/DOWN, SL = 1.5 ATR, TP = 2.5×SL, wyjście czasowe po 20 świec, koszt 0.05R): średnia baseline (razem) = 0.0168 (2500 powtórzeń łącznie). Percentyl W3 (razem) w rozkładzie baseline = 56.4 (per instrument: 67.0 / 64.2 / 88.2 / 62.4 / 31.8).

**Placebo (kierunek odwrócony LONG<->SHORT):** brak wyraźnie dodatniego avgR — tam gdzie oryginał jest dodatni, flipped jest ujemny lub bliski zera (us500 -0.2022, eurusd -0.0760, usdjpy -0.1759, gold -0.0592). Brak systematycznego błędu długiego stronniczego; symulacja jest czysta. W3 po prostu nie przewyższa losowego baseline w sposób statystycznie istotny.

**Naprawa:** w `_simulate`, dla `entry_mode == "next_open"`, stop i target liczone od faktycznego `entry_price`:
`risk = sig.stop_atr * atr[i]` (stop_atr już ahałowany do [SL_MIN_ATR, SL_MAX_ATR] w `setups._adjust_stop`), `stop = entry_price ± risk`, `target = entry_price ± RR * risk`. Zachowane: wejście przy open t+1, RR = 2.5, koszt 0.05R, SL przed TP, jedna pozycja na instrument. Nie dopasowano parametrów pod wynik.

**Nie zmieniono:** `ENTRY_MODE` (domyślnie `"level"`), żadnych parametrów strategii (`RR`, `SL_MIN_ATR`, `SL_MAX_ATR`, `VALID_BARS`, `TIME_EXIT_BARS`), frontendu, testów, `Kalkulator_XTB.html`, `history/signals.json`, `.github/`, `requirements.txt`.

| 5 | Koszt 0.05R odejmowany w każdej transakcji | OK | `core/backtest.py` `_finish_trade` (`result_r = gross_r - 0.05`) |
| 6 | Reguła jednej pozycji na instrument działa dla W3 (brak nakładania) | OK | `core/backtest.py` `_simulate` (kolejny `i = exit_idx + 1`) |


W commitcie `26ba8e9` (stary `docs/BACKTEST.md`) instrument us500 w `data_cache/` zawierał jedynie dane z 2026 (wszystkie wcześniejsze lata: n=0 sygnałów), więc W0 dawało pojedyncze wypełnienia (~4 na instrument, ~21 łącznie). Obecny `data_cache/` zawiera pełną historię (us500 od 1962-01-02, 16303 świec), więc W0 ma znacznie więcej sygnałów i wypełnień.

Diff `git diff 26ba8e9..HEAD -- core/ tests` potwierdza, że logika W0 (tryb `"level"`) jest niezmieniona — tylko otoczka parametrów (`start_date`/`end_date`/`entry_mode`); pętla wypełnienia (`VALID_BARS=3`, `max(o, entry)`/`min(o, entry)`) jest identyczna.

**Dowód:** stare W0 z commitu `26ba8e9` uruchomione na obecnym, pełnym cache daje 630 wypełnień (`years=10` ≈ 2016-2026) i 689 na pełnym okresie 2016-2026 — zbliżone do obecnych 689. Stary kod + nowe dane = duża liczba wypełnień. Anomalii A nie trzeba naprawiać w kodzie; jest to skutek uzupełnienia cache o pełną historię (zauważone już we FREQUENCY.md, sekcja "Przyczyna niskiej liczby wypełnień").
