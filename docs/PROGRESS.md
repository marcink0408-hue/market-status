# PROGRESS.md — Dziennik projektu

## Stan na teraz

- **Gałąź:** v3
- **Ostatni commit:** KROK 3+4: dokumentacja i pamięć projektu
- **Co działa:** core/ (config, data_loader, indicators, setups, risk, correlation, pipeline, state, backtest), run_daily.py, tests/
- **Co w toku:** KROK 5 (spec kontraktow XTB, ryzyko/loty), KROK 6 (historia sygnałów w history/), testy, push na v3
- **Naprawione w tej sesji:**
  - core/data_loader.py: fillna(method="ffill") -> .ffill().bfill() (pandas 3.x); fetch_d1 na yf.download (testowalne monkeypatch); wyciszenie FutureWarning yfinance/pandas
  - core/config.py: spec instrumentow z value_per_point, quote_ccy, min_lot, lot_step, verified, source, note (GOLD value_per_point=None)
  - core/risk.py: lot_info (contract_size_text, value_per_point, quote_ccy, min_lot, lot_step, verified, source, note, fx_to_account, status); fx_rate_to_account; lots_for_risk() z zaokragleniem W DOL do kroku
  - core/state.py: historia sygnałów w history/signals.json (nieignorowane, przechodzi między komputerami)
  - core/pipeline.py: pipeline zwraca tez dataframes z wskaznikami (run_daily nie pobiera drugi raz)
  - run_daily.py: jedno pobranie na instrument, błędy per instrument nie przerywaja reszty, kod wyjścia !=0 tylko gdy WSZYSTKIE DATA_ERROR, tabela w konsoli, zapis JSON atomowy utf-8/ensure_ascii=False, wyciszenie ostrzeżeń
  - tests/test_data_loader.py: _clean_ohlc (MultiIndex, naruszenia high/low, duplikaty, NaN, swieczka dzisiaj, high==low) + fetch_d1 monkeypatch (normal/MultiIndex/pusta)
  - tests/test_risk.py: lots_for_risk (przyklad EURUSD 100 PLN -> 0.05 lota, zaokraglenie w dol, UNVERIFIED_NO_LOTS, brak kursu, ryzyko zero)
  - tests/test_setups.py: przepisane na jawne tablice OHLC (~260 swiec): PULLBACK LONG/SHORT hit/miss, INSIDE_BAR hit/miss, BREAKOUT hit/miss, stop zbyt daleko, RR 2.5, priorytet, brak lookahead
  - scripts/diag_setups.py: diagnostyka sygnałów na syntetycznym ruchu
  - docs/SPEC.md, docs/PROGRESS.md zaktualizowane
- **NASTĘPNY KROK:** uruchomić `pytest` (max 2 poprawki), potem `git add -A`, `git commit`, `git push` na v3; użytkownik uruchamia `python run_daily.py` i `python -m core.backtest` lokalnie

## Dziennik

- 2026-12-06: KROK 1 (czyszczenie repozytorium), KROK 2 (silnik core/ + testy), KROK 3 (dokumentacja README.md, SPEC.md, PROGRESS.md). Wszystko skommitowane i wypchnięte na v3.
- 2026-12-06: Sesja bieżąca — naprawa pandas 3.x (fillna), spec XTB + risk/loty, historia w history/, run_daily v2, testy data_loader/risk/setups/risk, diag_setups, docs.

## Decyzje projektu (stałe, niezmienne bez zgody użytkownika)

- **Cel:** skaner End-of-Day D1 dla swing tradera XTB; użytkownik sprawdza raz dziennie wieczorem, składa zlecenia oczekujące i czeka na SL/TP. Brak niskich interwałów.
- **Instrumenty na start:** US500, UK100, EURUSD, USDJPY, GOLD (decyzja użytkownika, ostateczna). Odrzucone: kontrakty terminowe z Yahoo poza złotem, usdpln/eurpln (płynność), w20 (120 świec), eu50 (korelacja z us500).
- **Setupy:** pullback do EMA20, inside bar, wybicie Donchiana 20; filtr trendu EMA20/EMA50; RR 2.5; ryzyko 1%; zlecenia oczekujące, ważne 3 świece D1; wyjście czasowe 20 świec.
- **Korelacje:** ostrzeżenie, nie ukrywanie sygnałów (USD: eurusd, usdjpy, gold; INDEKSY: us500, uk100).
- **Kapitał użytkownika NIE trafia do repozytorium ani do state.json; loty liczy przeglądarka (localStorage).**
- **Ceny z Yahoo są orientacyjne względem CFD XTB (kontrakt terminowy dla złota); plan podaje też odległości w % i ATR.**
- **Reguła handlowa jest hipotezą do sprawdzenia:** core/backtest.py daje jednorazowy raport; wynik nie jest gwarancją skuteczności.
- **Historia:** tagi archiwalne archive-main-2026-12-05, archive-lite-2026-12-05, archive-v2-2026-12-06 (stary silnik, ZigZag, replay v2).
- **Lekcje:** nie pętlić się w Cline (bez Start-Sleep, bez ponawiania polecenia po błędzie, limit 120 s na polecenie); kryteria jakości danych nie mogą odrzucać instrumentów za święta giełdowe ani drobne artefakty OHLC (naprawiamy, nie odrzucamy).