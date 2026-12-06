# PROGRESS.md — Dziennik projektu

## Stan na teraz

- **Gałąź:** v3
- **Ostatni commit:** KROK 5: naprawa błędów z tracebacków, testy setupów, smoke test, spec kontraktow XTB
- **Co działa:** core/ (config, data_loader, indicators, setups, risk, correlation, pipeline, state, backtest), run_daily.py, tests/ — **44/44 pytest passed**
- **Co w toku:** push na v3; użytkownik uruchamia `python run_daily.py` i `python -m core.backtest` lokalnie
- **Naprawione w tej sesji:**
  - 1a) core/setups.py: df.index.iloc[i] -> df.index[i] (linia ok. 113)
  - 1b) core/setups.py: import WATCH_PULLBACK_ATR + WATCH_BREAKOUT_ATR z core/config (NameError w watch_status)
  - 1c) core/data_loader.py _clean_ohlc: wybiera poziom MultiIndex z wartościami open/high/low/close (nie zawsze poziom 0); obsługa indeksu bez atrybutu .tz po pd.concat z mieszanymi strefami
  - 1d) tests/test_data_loader.py::_ohlc_frame: dodano .values (RangeIndex vs DatetimeIndex powodował NaN we wszystkich komórkach — _clean_ohlc zwracał 0 wierszy bo dropna usuwał same NaN); test_fetch_d1_today_candle_removed: porównanie tz-naive vs tz-naive
  - 1e) run_daily.py + core/backtest.py: warnings.filterwarnings("ignore", message=r".*inplace.*") oraz module=r"yfinance.*" PRZED importem yfinance
  - 2) tests/test_setups.py: _uptrend_df/_downtrend_df przebudowane — ~250 swiec trendu + 3 korekty + kontynuacja, ziarno 42, numpy .values, reżim UP/DOWN na ostatniej swiecy; SHORT = lustrzane odbicie (2*c - cena)
  - 3) tests/test_smoke.py: NOWY — 3 ziarna x 1500 swiec syntetycznych, detect dla kazdego i od 260, asercje RR=2.5, stop_atr [1.0,3.0], strony LONG/SHORT; backtest (monkeypatch fetch_d1) + pipeline (status w {READY,WATCH,NO_SETUP}, nigdy DATA_ERROR); liczba sygnałów per setup wypisywana (-s)
  - 4) core/config.py: spec per zrzutów xStation 2026-12-06 — value_per_point/pip_size/min_lot/lot_step, verified=True wszędzie, value_per_point_verified/min_lot_verified=True, lot_step_verified=True tylko US500, pip_size_verified=False, GOLD value_per_point=100 (nie None)
  - 4) tests/test_risk.py: GOLD zmieniony na value_per_point=100/status OK; nowy test us500_verified; nowy test lots_for_risk US500 (100 PLN, SL 100 pkt, USDPLN 4.1387 -> 0 lotow, PONIZEJ_MIN_LOT, ryzyko przy min locie 103.5 PLN); test_lot_info_all_spec_fields_present zaktualizowane
  - 5) core/risk.py::lot_info: dodano value_per_point_verified, min_lot_verified, lot_step_verified, pip_size_verified, pip_size
  - 5) core/backtest.py::_simulate: dodano return trades (było None -> TypeError w run_backtest)
- **NASTĘPNY KROK:** git add -A, git commit, git push na v3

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

- 2026-12-06: Sesja bieżąca — naprawa 18 błędów pytest (1a-1e, 2, 3, 4, 5): df.index[i] zamiast .iloc[i], import WATCH_*_ATR, _clean_ohlc wybiera poziom MultiIndex z OHLC, fix RangeIndex-vs-DatetimeIndex w fixture'ach (_ohlc_frame, _uptrend_df), wyciszenie ostrzeżeń yfinance w run_daily.py/backtest.py, _simulate zwraca trades, lot_info z nowymi polami *_verified/pip_size, spec per zrzutów xStation 2026-12-06 (US500 lot_step zweryfikowany, GOLD value_per_point=100), nowy test_smoke.py, test_risk.py US500 poniżej min_lot. 44/44 pytest passed. Gotowe do commit i push na v3.