# AUDIT_REDESIGN — Audyt TYLKO DO ODCZYTU (branch v3)

Zasady: brak jakichkolwiek zmian w kodzie, danych ani konfiguracji. Raport opiera się wyłącznie na odczytanych plikach, poleceniach terminala i publicznym API GitHuba. Gdzie coś nie mogło zostać ustalone, zaznaczono "NIE USTALONO" z przyczyną. Brak propozycji rozwiązań ani ulepszeń.

## 0. STRESZCZENIE

### Metadane
- Hash HEAD (branch v3, origin/v3): 15c12a53a23697b42fa63b557afdf4eaa1b5fed1
- Data audytu: 2026-12-08 (środowisko lokalne); pliki repo do 2026-12-08
- Python: 3.15.2 (lokalne .venv; workflow daily.yml deklaruje Python 3.12)
- Node: v24.22.1, npm: 11.19.1
- Kluczowe pakiety (pip freeze): yfinance==1.8.0, pandas==3.1.2, numpy==2.5.5, pytest==9.2.0 (requirements.txt ma 4 linie)
- npm ls --depth=0 (frontend): react 18.3.1, react-dom 18.3.1, vite 5.4.21, vitest 2.1.9, tailwindcss 3.4.19, @vitejs/plugin-react 4.7.0, autoprefixer 10.7.0, postcss 8.5.33, lightweight-charts 4.2.2, jsdom 24.1.3, @testing-library/jest-dom 6.9.1, @testing-library/react 16.3.3
- Rozmiar repozytorium: 14,49 MB, 231 pliki (bez node_modules/.venv/.git)
- Liczba commitów: 237

### Ostatnie 40 komunikatów (git log --oneline -40)
15c12a5 Auto-update: remove order panel and chart footer, fix chart labels pivots and toggles, repair S4 evaluation
71d20ec [skip ci] automatyczna aktualizacja historii sygnałów (history/signals.json)
517a567 telegram test: uruchomienie jobu Telegram w daily.yml
678e0f2 Merge branch 'v3' of ... into v3
b8455df telegram test: weryfikacja jobu Telegram w daily.yml
5164fa7 [skip ci] automatyczna aktualizacja historii sygnałów (history/signals.json)
73623db Merge remote changes (history/signals.json)
d0ae79b Auto-update: chart fixes, SMA 50/200 crosses and Fibonacci pivots, multi-strategy engine with conformity percent, S4 trend-pivot (telegram test)
724c3a3 [skip ci] automatyczna aktualizacja historii sygnałów
38af027 Uruchomienie zadania Telegram (telegram test)
c9610bd Uruchomienie zadania Telegram (telegram test)
f18c49a Merge branch 'v3' of ... into v3
0bfd22c Wyzwolenie zadania Telegram (telegram test)
b3edf7e [skip ci] automatyczna aktualizacja historii sygnałów
038c765 Resolve merge conflict in history/signals.json (take remote/cron version)
cc0bdd5 Auto-update: unified price format, fixed watch text numbers, zoomable chart, shared opportunities list (telegram test)
1a8d875 [skip ci] automatyczna aktualizacja historii sygnałów
ccc84e7 [skip ci] automatyczna aktualizacja historii sygnałów
597840b Resolve history/signals.json merge conflict (take remote/cron version)
7537e66 Auto-update: Polish UI layout, fixed chart rendering, separate Telegram job
5c4bbe0 [skip ci] automatyczna aktualizacja historii sygnałów
e6415f6 Auto-update: fix tile layout, working D1 chart tab, simplified order panel, remove capital/risk inputs
8604a3a [skip ci] automatyczna aktualizacja historii sygnałów
3c49c66 docs: record daily workflow fix and deployment verification
b898121 [skip ci] automatyczna aktualizacja historii sygnałów
d42e236 Auto-update: fix invalid environment key in daily workflow and verify deployment
9cdba1a Auto-update: publish v3 frontend and data from daily workflow, add Telegram message
ef339fc [skip ci] automatyczna aktualizacja historii sygnałów
27f996e Auto-update: final verification of live strategies, Telegram message check and automation report
0c29926 Auto-update: per-instrument live strategies with evidence status and per-strategy stats
962f2a3 Auto-update: round 2 strategy research (stricter holdout rule, turn-of-month, NR7 breadth test)
58431f9 Auto-update: add per-instrument strategy research (trend, RSI2 mean reversion, NR7) with D/V/H split
c3973be Auto-update: add .clineignore and speed rules for Cline
a25a63a Auto-update: audit W3 backtest, fix simulation issues, keep live data path unchanged
4e1c069 Auto-update: diagnose low fill rate and add W3 entry variant with frequency report
6efb364 Auto-update: add 3A acceptance criteria and verdict docs
2321f05 chore: add .venv to gitignore, fix .clinerules branch to v3, add tree.txt
199964d WIP: weryfikacja 3A (baseline, benchmark, warianty wyjścia), niedokończone
26ba8e9 core/backtest_report.py, tests/test_baseline_benchmark.py, docs/BACKTEST.md — raport backtestu W0/W1/W2
b6310f1 docs/PROGRESS.md: Stan na teraz — raport po naprawie TDZ, testy i build (4/4)

### 10 najważniejszych ustaleń (top 5 ryzyk wiarygodności sygnałów wg kolejności)
1. Brak jakiegokolwiek alertu przy niepowodzeniu przebiegu workflow ani przy nieświeżych danych (poza warningiem w frontendzie >4 dni). 51,4% przebiegów daily.yml (37/72) zakończonych failure, w tym klaster 29–30 października 2026.
2. Brak walidacji schematu state.json. Opublikowany state.json (state_published.json) NIE ma pola najwyższego poziomu `opportunities` mimo że CONTRACT.md je deklaruje; zawiera wyłącznie `generated_at`, `last_bar_date`, `fx_rates`, `instruments`.
3. Wyniki strategii pochodzą z wielokrotnego testowania tych samych danych historycznych bez korekty wielokrotnej (data mining); tylko gold/S3 ma status KANDYDAT (t=2.79 w H), reszta OBSERWACJA lub bez strategii.
4. Jakość danych w data_cache/: us500_D1.csv i gold_D1.csv zawierają tysiące świec high==low oraz naruszeń spójności OHLC; ^GSPC_D1.csv cache ma tylko 260 świec (2026-03-23 → 2026-12-07) vs pełna historia 24 849 świec (1928 → 2026-12-04).
5. Sygnały opierają się wyłącznie na danych Yahoo Finance (ceny orientacyjne względem CFD XTB); system nie uwzględnia spreadów, swapów, godzin handlu CFD, kalendarza makro, rozmiaru pozycji ani ryzyka portfelowego.
## 1. MAPA KODU

### Tabela plików odpowiedzialności (bez node_modules, .venv, dist, data_cache, output) — część 1 (core, scripts, tests)
| Katalog | Plik (linie) | Odpowiedzialność (jedno zdanie) |
|---|---|---|
| core/ | config.py (156) | Specyfikacje 5 instrumentów (yahoo, xtb_symbol, group, decimals, spec, value_per_point, min_lot, pip_size) oraz parametry strategii (EMA 20/50, SMA 50/200, ATR 14, Donchian 20, RR 2.5, SL 1.0–3.0 ATR, VALID_BARS 3, TIME_EXIT_BARS 20, ENTRY_MODE=level, FX pary, XSTATION_URL). |
| core/ | setups.py (363) | Detekcja setupów legacy (PULLBACK, INSIDE_BAR, BREAKOUT) na zamkniętej świecy D1; klasy Signal/Watch; priorytet PULLBACK > BREAKOUT > INSIDE_BAR; valid_until = +3 dni handlowe; wszystkie obliczenia przyczynowe. |
| core/ | indicators.py (274) | Wskaźniki przyczynowe: EMA 20/50, ATR14 Wilder, Donchian 20 (shift(1) przed rolling), SMA 50/200, pivoty Fibonacciego tygodniowe, NR7, build_chart_payload (500 świec, crosses, pivots_weekly). |
| core/ | state.py (451) | Atomowy zapis JSON (.tmp+replace); update_state (buduje state.json z order_ticket); update_history (cykl życia sygnału PENDING→OPEN→TP/SL/TIME_EXIT/EXPIRED, stats, by_strategy); _simulate_signal; _build_order_ticket. |
| core/ | pipeline.py (213) | Gówny potok: data_loader → indicators → live_strategies → risk → correlation; błąd jednego instrumentu → DATA_ERROR, nie przerywa reszty; MIN_BARS=250, MAX_DATA_AGE_DAYS=4. |
| core/ | live_strategies.py (227) | Detekcja na żywo dla strategii z mapy live: legacy_setups (deleguje do setups.detect), S3/NR7 (własna, taka sama jak strategies.generate_s3_signals); rejestr _STRATEGY_REGISTRY = {legacy_setups, S3}. |
| core/ | strategy_registry.py (359) | Rejestr REGISTRY z trzema strategiami: legacy_setups ("Setupy klasyczne"), S3 ("NR7"), S4 ("Trend 50/200 + Pivot"); każda ma evaluate(df, cfg) zwracającą conditions z wagami; zgodność % = suma wag spełnionych / suma wag najlepszego kierunku; READY tylko przy 100%. |
| core/ | strategy_backtest.py (265) | Symulacja S2 (RSI2 mean reversion, wyjście po 10 świecach lub SMA5) i S3 (NR7, entry po open t+1, wyjście po 20 świecach); runner run_strategy (S1 via core.backtest _simulate, S2, S3); _stats (n, avgR, SE, win_rate, sumR). |
| core/ | backtest.py (490) | Silnik backtestu (tryby "level" W0 i "next_open" W3); importowany przez strategy_backtest.py (_simulate). |
| core/ | risk.py (227) | fx_rate_to_account (kursy do PLN), lot_info (spec instrumentu, status OK/UNVERIFIED_NO_LOTS), lots_for_risk (liczba lotów, zaokrąglenie w dół do lot_step, min_lot). Nie liczy kapitału użytkownika. |
| core/ | backtest_report.py (777) | Samodzielny skrypt raportu backtestu W0/W1/W2, baseline losowy, benchmark Donchian 55; NIGDY nie importowany przez żaden inny moduł. |
| scripts/ | telegram_message.py (233) | build_opportunities (jedno źródło prawdy dla banera i Telegrama), build_message, format_price, send_message (urllib, --dry-run). |
| scripts/ | evaluate_strategy.py (365) | Automatyczna ocena strategii (D/V/H) z zapisem do core/strategy_map.json i docs/STRATEGY_EVAL_S4.md; kryteria KANDYDAT/OBSERWACJA. |
| scripts/ | run_strategy_research.py (210) | Runda 1 badań S1/S2/S3 (15 kombinacji, D/V/H); zapis output/strategy_research.json. |
| scripts/ | run_strategy_research_round2.py (481) | Runda 2: reewaluacja holdoutu, S4 turn_of_month, NR7 breadth na 8 rynkach; zapis output/strategy_research_round2.json. |
| scripts/ | check_live_vs_backtest.py (132) | Porównanie sygnałów na żywo vs backtest (79 dopasowań, 0 rozbieżności dla gold, 500 świec). |
| scripts/ | diag_setups.py | Skrypt diagnostyczny setupów (importuje setups, indicators). |
| tests/ | test_setups.py (256) | Testy setupów legacy (pullback/inside_bar/breakout, stop, RR, brak lookahead, priorytet, watch, valid_until, smoke). |
| tests/ | test_state.py (203) | Testy update_history (TP/SL/gap/wygasnięcie, idempotencja, atomowy zapis). |
| tests/ | test_backtest.py (162) | Testy backtestu end-to-end, gap fill i priorytet SL. |
| tests/ | test_baseline_benchmark.py | Testy braku lookahead kanałów Donchiana i wejścia benchmarku. |
| tests/ | test_crosses.py | Test złotego krzyża SMA. |
| tests/ | test_data_loader.py (150) | Testy pobierania danych yfinance (ramka, MultiIndex, pusta, dzisiejsza świeca). |
| tests/ | test_order_ticket.py | Testy pól order_ticket, zaokrągleń, pipsów, %, side, expiry, update_state. |
| tests/ | test_risk.py (176) | Testy lots_for_risk (eurusd, zaokrąglenie, brak wartości punktu, brak kursu FX, ryzyko zero, us500 poniżej min_lot). |
| tests/ | test_pivots.py | Testy tygodniowych pivotów Fibonacciego. |
| tests/ | test_format_price.py | Testy reguły formatowania cen. |
| tests/ | test_telegram_message.py | Testy build_opportunities (kolejność), format ceny w Telegramie. |
### Tabela plików odpowiedzialności — frontend-react/src i docs
| Katalog | Plik (linie) | Odpowiedzialność (jedno zdanie) |
|---|---|---|
| frontend-react/src/ | App.jsx (4322) | Gówny komponent: stan powitania, wybór domyślnego instrumentu, panele błąd/ładowanie/witaj. |
| frontend-react/src/ | hooks/useMarketData.js (3840) | Pobieranie state.json i chart/*.json, tryb demo, warning nieaktualnych danych, loadChart per symbol. |
| frontend-react/src/ | components/chart/PriceChart.jsx (482) | Wykres D1 w SVG: świece, wskaźniki, poziomy entry/SL/TP, pivoty, krzyże; zoom/pan/kółko. |
| frontend-react/src/ | components/instruments/InstrumentPanel.jsx (1112) | Kafelki instrumentów posortowane (READY > WATCH > reszta). |
| frontend-react/src/ | components/instruments/InstrumentTile.jsx (4778) | Kafelek instrumentu: trend, status, strategia, pasek zgodności %, korelacja, watch_text. |
| frontend-react/src/ | components/okazja/OkazjaBanners.jsx (1152) | Baner okazji z jednej listy źródła prawdy. |
| frontend-react/src/ | components/okazja/OkazjaBanner.jsx (2107) | Baner OKAZJA: symbol, kierunek, evidence pill, poziomy wejście/SL/TP/ważne do. |
| frontend-react/src/ | components/layout/ErrorBoundary.jsx (2660) | Granica błędów Reacta. |
| frontend-react/src/ | components/layout/Header.jsx (487) | Nagłówek z informacją o trybie demo. |
| frontend-react/src/ | components/layout/Layout.jsx (383) | Układ strony (pozostałość, nieimportowany). |
| frontend-react/src/ | components/layout/Sidebar.jsx (1344) | Pasek boczny (pozostałość, nieimportowany). |
| frontend-react/src/ | components/layout/StatusIndicator.jsx (15) | Wskaźnik statusu (kolor). |
| frontend-react/src/ | components/layout/WelcomeScreen.jsx (3367) | Ekran powitalny. |
| frontend-react/src/ | components/history/HistoryTab.jsx (4564) | Zakładka historii sygnałów (stats, tabela, per strategia) — nieimportowana. |
| frontend-react/src/ | components/workspace/MainWorkspace.jsx (1839) | Obszar wykresu: ładuje chart dla aktywnego instrumentu. |
| frontend-react/src/ | utils/format.js (139) | Formatowanie cen, formatWatchText (regex na tekście backendu), isRecentBar. |
| frontend-react/src/ | utils/opportunities.js (1723) | computeOpportunities (identyczna reguła co build_opportunities w Pythonie). |
| frontend-react/src/ | utils/lot.js (2296) | lotsForRisk — lustrzane odbicie core/risk.py (nieimportowane). |
| frontend-react/src/ | utils/welcome.js (1536) | Podsumowanie powitania. |
| frontend-react/src/ | utils/demo.js (444) | Dane/demo (nieimportowane). |
| frontend-react/src/ | config.js (2069) | Konfiguracja frontendu: XSTATION_URL, DECIMALS (eurusd=5), MAX_DATA_AGE_DAYS=4, dataDir(). |
| frontend-react/src/ | main.jsx (13) | Punkt wejścia Reacta z ErrorBoundary i StrictMode. |
| frontend-react/src/ | index.css (382) | Style CSS (zmienne CSS, Tailwindベース). |
| docs/ | SPEC.md, CONTRACT.md, PROGRESS.md, AGENTS.md, .clinerules | Dokumentacja, kontrakt danych, specyfikacja, zasady repo (nienaruszalne). |
| docs/ | BACKTEST.md, FREQUENCY.md, AUDIT_W3.md, STRATEGY_RESEARCH.md, STRATEGY_RESEARCH_ROUND2.md, STRATEGY_EVAL_S4.md, CRITERIA_3A.md, VERIFICATION.md, DEPLOY.md, CATALOG.md | Raporty badań strategii, kryteria 3A, weryfikacja, wdrożenie, katalog pakietów. |
### Tabela plików odpowiedzialności — .github i root
| Katalog | Plik (linie) | Odpowiedzialność (jedno zdanie) |
|---|---|---|
| .github/ | workflows/daily.yml (135) | Gówny workflow: cron 05:30 UTC pon–pt, analyze→commit historii→build→publish→telegram. |
| .github/ | workflows/commit_log.yml | Workflow workflow_dispatch: checkout, Python, pip yfinance pandas numpy, python run_daily.py (sekrety Telegrama przekazane do env). |
| .github/ | workflows/deploy.yml | Workflow workflow_dispatch: build/deploy React frontendu do GitHub Pages; znajduje najnowsze udane uruchomienie daily.yml, pobiera artefakty, buduje, deployuje. |
| root | run_daily.py (223) | Skrypt dziennego skanowania: generuje output/state.json, output/chart/*.json, history/signals.json; kod 0 gdy conajmniej jeden instrument != DATA_ERROR, 1 gdy wszystkie DATA_ERROR. |
| root | requirements.txt (4) | Zależności Python (yfinance, pandas, numpy, pytest). |
| root | Kalkulator_XTB.html (239) | Kalkulator XTB (nienaruszalny, zewnętrzny). |
| root | AGENTS.md (13), .clinerules (16), .gitignore (24) | Zasady repo (nienaruszalne). |

### 30 największych plików (linie)
frontend-react/package-lock.json 4093; frontend-react/public/demo/chart/US500.json 3305; core/backtest_report.py 777; core/backtest.py 490; frontend-react/src/components/chart/PriceChart.jsx 482; scripts/run_strategy_research_round2.py 481; core/state.py 451; diff_core_tests.txt 415; diff_core_tests_decoded.txt 414; frontend-react/src/index.css 382; scripts/evaluate_strategy.py 365; core/setups.py 363; core/strategy_registry.py 359; frontend-react/public/demo/state.json 336; core/indicators.py 274; core/strategy_backtest.py 265; tests/test_setups.py 256; Kalkulator_XTB.html 239; scripts/telegram_message.py 233; core/live_strategies.py 227; run_daily.py 223; tests/chart.test.js 221; docs/CONTRACT.md 217; core/pipeline.py 213; scripts/run_strategy_research.py 210; tests/test_state.py 203; core/data_loader.py 193; docs/BACKTEST.md 182; history/signals.json 178; tests/test_risk.py 176; docs/VERIFICATION.md 168.

### Moduły/pliki nieużywane
- Python: core/backtest_report.py — nigdzie nie importowane (samodzielny skrypt raportu). Skrypty scripts/check_live_vs_backtest.py, scripts/diag_setups.py, scripts/evaluate_strategy.py, scripts/run_strategy_research.py, scripts/run_strategy_research_round2.py nie są importowane przez żaden inny moduł (jednorazowe skrypty badawcze/diagnostyczne).
- JS (src/, heurystyka importów): components/history/HistoryTab.jsx, components/layout/Layout.jsx, components/layout/Sidebar.jsx, components/layout/StatusIndicator.jsx, utils/demo.js, utils/lot.js nie są importowane przez żaden inny plik src/ (pozostałości po usuniętych zakładkach). PriceChart.jsx IS importowany przez MainWorkspace.jsx.

### Zduplikowana logika
1. Formatowanie cen: core/config.py (decimals: eurusd=5, usdjpy=3, gold=2) vs frontend utils/format.js PRICE_DECIMALS (eurusd=4, usdjpy=2, gold=2) vs scripts/telegram_message.py PRICE_DECIMALS (eurusd=4). Trzy osobne definicje; formatPrice w JS używa 4 miejsc dla eurusd, podczas gdy config Python i JS deklarują 5 — rozbieżność formatu ceny EUR/USD.
2. Liczba lotów: core/risk.py lots_for_risk vs frontend utils/lot.js lotsForRisk — lustrzane odbicie (zadeklarowane w komentarzu), identyczne zasady (wartość SL na 1 lot, zaokrąglenie w dół, min_lot).
3. Lista okazji: run_daily.py wywołuje scripts/telegram_message.build_opportunities; frontend utils/opportunities.computeOpportunities — identyczna reguła (READY + kompletnie order_ticket, KANDYDAT przed OBSERWACJA, alfabetycznie).
4. Logika setupów w wielu miejscach: core/setups.py (detekcja na żywo, poziom entry z buforem 0.1 ATR, VALID_BARS=3), core/backtest.py (W0, tryb "level"), core/strategy_backtest.py (S2/S3, tryb "next_open") — podobna, ale nie identyczna logika wejścia/SL/TP.
5. watch_text: backend generuje opis z nawiasem "(odległość X <= Y ATR)"; frontend utils/format.js formatWatchText usuwa ten nawias regex-em i formatuje liczby — kruche parsowanie tekstu backendu.

### Katalogi/pliki wyglądające na pozostałość po starej wersji z main
- tests/chart.test.js i tests/price-format.test.js w katalogu root — różnią się od plików w frontend-react/tests/ (inne hasze MD5), nie są uruchamiane przez vitest. Prawdopodobnie pozostałość.
- frontend-react/public/demo/ (demo/state.json, demo/chart/US500.json, demo/history/signals.json) — dane demo, nieaktualizowane przez pipeline; używane tylko gdy ?demo=1.
- daily_run.log, tree.txt, diff_core_tests.txt, diff_core_tests_decoded.txt — pliki robocze w katalogu root (daily_run.log to wyjście skanera).
- Kalkulator_XTB.html — nienaruszalny, zewnętrzny (per AGENTS.md), niepowiązany z kodem skanera.
## 2. PRZEPŁYW DANYCH krok po kroku

Każdy krok: wejście → wyjście → obsługa błędów.

### Krok 1. Pobranie danych — core/data_loader.fetch_d1(symbol, period="10y", use_cache=False)
- Wejście: symbol (tickr Yahoo, np. ^GSPC, GC=F), period, use_cache.
- Wyjście: ramka pandas (open, high, low, close, indeks UTC bez strefy) lub (None, komunikat błędu).
- Obsługa błędów: use_cache=True odczytuje data_cache/<symbol>_D1.csv (tylko gdy jawnie żądane — backtest); domyślnie (use_cache=False) pobiera świeże dane z yfinance (ścieżka produkcyjna pipeline/run_daily). Pusta ramka → błąd "Brak danych". Błąd pobierania (wyjątek yfinance) → "Blad pobierania <symbol>: <exc>". Po czyszczeniu brak poprawnych OHLC → błąd. <MIN_BARS (250) świec → błąd. Odrzucona świeca >= dzis UTC (niezamknięta). Ostatnia świeca high==low → usunięta. Wiek ostatniej świecy > MAX_DATA_AGE_DAYS (4) → błąd "Dane nieaktualne... wiek X dni > 4". Zapis do cache CSV w łapie wyjątku (brak cache nie jest krytyczny — cicho ignorowane).

### Krok 2. Czyszczenie — core/data_loader._clean_ohlc(df)
- Wejście: ramka z yfinance (ew. MultiIndex kolumn).
- Wyjście: ramka [open, high, low, close], indeks UTC bez strefy, posortowana, deduplikowana (keep last), bez NaN.
- Obsługa błędów: MultiIndex spłaszczany (poziom z wartościami open/high/low/close). Brak wymaganych kolumn → zwraca ramkę bez further processing. Naprawa drobnych naruszeń high/low (<=0.1*ATR) przez nadpisanie high/low; większe naruszenia lub high<=low → wiersz usuwany.

### Krok 3. Wskaźniki — core/indicators.add_indicators(df)
- Wejście: czysta ramka OHLC.
- Wyjście: ramka z kolumnami ema20, ema50, atr14, donchian_upper, donchian_lower.
- Obsługa błędów: brak jawnych — obliczenia przyczynowe (ewm, rolling, shift(1)); brak danych → NaN, obsługiwane dalej (pd.isna checks w setups/pipeline).

### Krok 4. Strategie — core/pipeline.run() → core/live_strategies.detect_live + core/setups.detect/watch_status
- Wejście: ramka z wskaźnikami, config instrumentu, strategy_map.json (live strategie per symbol).
- Wyjście: InstrumentResult per symbol (price, atr, atr_pct, regime, status READY/WATCH/NO_SETUP/DATA_ERROR, signal lub null, watch_text, strategy, evidence_status, lot_info, correlation_warning).
- Obsługa błędów: cały blok per instrument w try/except Exception → status DATA_ERROR, error="Wyjątek: <exc>" (połykane, cicho — patrz sekcja 12). Niepobranie danych / za mało świec → DATA_ERROR. Nieznana strategia w detect_live → None (błąd nie przerywa potoku). Jeśli żadna strategia nie daje sygnału → watch_status (WATCH/NO_SETUP).

### Krok 5. Stan — core/state.update_state + run_daily (opportunities)
- Wejście: instrument_results, last_bar_date, fx_rates ({} bez sieci w cronie).
- Wyjście: state.json z kluczami generated_at, last_bar_date, fx_rates, instruments[] (każdy z order_ticket gdy READY, strategie, najlepsza). run_daily dodaje pole opportunities (build_opportunities z scripts/telegram_message).
- Obsługa błędów: build_opportunities w try/except → opportunities=[] (cicho). Atomowy zapis JSON (.tmp + os.replace).
### Krok 6. Zapis wykresów — run_daily._build_chart → core/indicators.build_chart_payload
- Wejście: ramka z wskaźnikami, symbol, xtb_symbol, decimals.
- Wyjście: output/chart/<XTB_SYMBOL>.json (symbol, xtb_symbol, decimals, last_close, last_bar_date, candles[] do 500, crosses, pivots, pivots_weekly).
- Obsługa błędów: try/except Exception → chart=None, błąd jednego wykresu nie przerywa reszty.

### Krok 7. Historia sygnałów — core/state.update_history(history, instruments, df_by_symbol)
- Wejście: istniejąca history/signals.json, instrument_results (z signal), ramki danych per symbol.
- Wyjście: zaktualizowana history/signals.json (signals[] idempotentnie klucz symbol+signal_bar_date, stats, by_strategy).
- Obsługa błędów: sygnał bez symbolu/bar_date pominięty; brak ramki dla symbolu → pominięcie symulacji cyklu życia.

### Krok 8. Workflow — .github/workflows/daily.yml (job analyze)
- Trigger: schedule (30 5 * * 1-5), workflow_dispatch, push na v3 (ścieżki frontend-react/**, core/**, scripts/**, run_daily.py, requirements.txt, daily.yml).
- Kroki: checkout v3, setup Python 3.12, pip install -r requirements.txt, python run_daily.py (kod 1 gdy wszystkie DATA_ERROR), commit historii ([skip ci], file_pattern history/signals.json), setup Node 20, npm ci, npm run build, kopiowanie output/state.json + chart/*.json + history/signals.json do frontend-react/dist/data/, upload-pages-artifact, upload state-json artifact.
- Job publish (needs analyze): actions/deploy-pages@v4, environment github-pages.
- Job telegram (needs analyze+publish, if always() && analyze.success && (schedule/dispatch/commit "telegram test")): checkout, Python, download artifact state-json, python scripts/telegram_message.py (sekrety TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID).
- Obsługa błędów: job telegram nie ma continue-on-error — błąd wysyłki jest czerwonym jobem, ale nie blokuje publikacji (osobny job publish). Brak kroku testów (pytest/vitest) przed buildem/publikacją.

### Krok 9. Budowa i publikacja strony — frontend-react (npm ci, npm run build, base /market-status/)
- Wejście: kod źródłowy + dist/data/ (state.json, chart/*.json, history/signals.json skopiowane z output/ i history/).
- Wyjście: frontend-react/dist/ (index.html, assets/*.js, assets/*.css), upload-pages-artifact, deploy-pages do GitHub Pages (https://marcink0408-hue.github.io/market-status/).
- Obsługa błędów: build falling → zadanie build się nie powiedzie, brak publikacji. deploy.yml (osobny, workflow_dispatch) znajduje najnowsze udane uruchomienie daily.yml przez gh run list, pobiera artefakty, buduje, deployuje.

### Krok 10. Telegram — scripts/telegram_message.py
- Wejście: output/state.json (lub --state), zmienne środowiskowe TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID.
- Wyjście: wiadomość tekstowa (max 4000 znaków) przez urllib POST do api.telegram.org; --dry-run tylko wypisuje treść (kod 0).
- Obsługa błędów: brak pliku/nieprawidłowy JSON → kod 1. Brak sekretów → "BRAK SEKRETÓW...", kod 1. Błąd HTTP API → kod 1. Wysyłka tylko gdy analyze successo i trigger schedule/dispatch/"telegram test".
## 3. SCHEMATY (dosłownie z faktycznych plików)

### (a) Pełny wpis jednego instrumentu READY i jednego WATCH z opublikowanego state.json (output/state_published.json, wygenerowane 2026-12-07T21:04:33+00:00, last_bar_date 2026-12-07)

Klucze najwyższego poziomu state.json (opublikowany): `generated_at`, `last_bar_date`, `fx_rates`, `instruments`. Pole `opportunities` (deklarowane w CONTRACT.md jako pole najwyższego poziomu) jest **NIEOBECNE** w opublikowanym pliku — rozbieżność z kontraktem (szczegóły w sekcjach 4 i 12).

Wpis READY — `uk100` (strategia legacy_setups, evidence_status OBSERWACJA, setup BREAKOUT, order_ticket kompletny):
```json
{
  "symbol": "uk100",
  "xtb_symbol": "UK100",
  "group": "INDEKSY",
  "price": 10976.9297,
  "atr": 113.8016,
  "atr_pct": 1.04,
  "regime": "UP",
  "status": "READY",
  "strategy": "legacy_setups",
  "evidence_status": "OBSERWACJA",
  "signal": {
    "type": "BREAKOUT",
    "direction": "LONG",
    "order_type": "BUY_STOP",
    "entry": 11032.979765,
    "stop": 10862.27743,
    "target": 11459.735604,
    "rr": 2.5,
    "stop_atr": 1.5,
    "stop_pct": 1.55,
    "target_pct": 3.87,
    "valid_until": "2026-12-10T00:00:00",
    "reason": "Wybicie Donchiana 20: cena <= 0.5*ATR od najwyzszego high, wejscie powyzej hh + 0.1 ATR",
    "signal_bar_date": "2026-12-07T00:00:00",
    "strategy": "legacy_setups",
    "evidence_status": "OBSERWACJA",
    "valid_bars": 3,
    "time_exit_bars": 20
  },
  "correlation_warning": null,
  "watch_text": null,
  "reason": null,
  "lot_info": { "contract_size_text": "10 GBP za punkt", "value_per_point": 10.0, "value_per_point_verified": true, "quote_ccy": "GBP", "min_lot": 0.01, "min_lot_verified": true, "lot_step": 0.01, "lot_step_verified": false, "pip_size": 1.0, "pip_size_verified": false, "verified": true, "source": "panel xStation 2026-12-06", "note": null, "fx_to_account": null, "status": "OK" },
  "order_ticket": {
    "xtb_symbol": "UK100", "tab": "STOP_LIMIT", "side": "BUY", "entry": 11032.98, "sl": 10862.28, "tp": 11459.74,
    "sl_distance": 170.7, "tp_distance": 426.76, "sl_pips": 170.7, "tp_pips": 426.76, "sl_pct": 1.5472, "tp_pct": 3.868,
    "expiry_date": "2026-12-10", "expiry_time": "23:00", "setup": "BREAKOUT",
    "reason": "Wybicie Donchiana 20: cena <= 0.5*ATR od najwyzszego high, wejscie powyzej hh + 0.1 ATR",
    "signal_bar_date": "2026-12-07T00:00:00", "rr": 2.5
  }
}
```

Wpis WATCH — `eurusd` (strategia legacy_setups, evidence_status OBSERWACJA, bez sygnału, watch_text z opisem obserwacji):
```json
{
  "symbol": "eurusd",
  "xtb_symbol": "EURUSD",
  "group": "USD",
  "price": 1.0873,
  "atr": 0.0069,
  "atr_pct": 0.63,
  "regime": "DOWN",
  "status": "WATCH",
  "strategy": "legacy_setups",
  "evidence_status": "OBSERWACJA",
  "signal": null,
  "correlation_warning": null,
  "watch_text": "Obserwuj wybicie Donchiana dolnego ok. 1.0792 (odległość 0.01 <= 1.5 ATR)",
  "reason": "Obserwuj wybicie Donchiana dolnego ok. 1.0792 (odległość 0.01 <= 1.5 ATR)",
  "lot_info": { "contract_size_text": "100 000 EUR", "value_per_point": 100000.0, "value_per_point_verified": true, "quote_ccy": "USD", "min_lot": 0.01, "min_lot_verified": true, "lot_step": 0.01, "lot_step_verified": false, "pip_size": 0.0001, "pip_size_verified": false, "verified": true, "source": "panel xStation 2026-12-06", "note": null, "fx_to_account": null, "status": "OK" },
  "order_ticket": null
}
```

### (b) Klucze pliku wykresu i przykładowe elementy (output/chart/US500.json, 500 świec, 2024-12-09 → 2026-12-07)

Klucze najwyższego poziomu: `symbol`, `xtb_symbol`, `decimals`, `last_close`, `last_bar_date`, `candles`, `crosses`, `pivots`, `pivots_weekly`.

3 przykładowe świece (pierwsze 3 i ostatnia z tablicy `candles`; pola: time, o, h, l, c, sma50, sma200):
- {"time": "2024-12-09", "o": 6083.01, "h": 6088.51, "l": 6048.63, "c": 6052.85, "sma50": 5879.72, "sma200": 5486.34}
- {"time": "2024-12-10", "o": 6057.59, "h": 6065.4, "l": 6029.89, "c": 6034.91, "sma50": 5885.17, "sma200": 5491.17}
- {"time": "2024-12-11", "o": 6060.15, "h": 6092.59, "l": 6060.15, "c": 6084.19, "sma50": 5892.68, "sma200": 5496.2}
- ostatnia: {"time": "2026-12-07", "o": 7259.1, "h": 7265.63, "l": 7200.67, "c": 7222.54, "sma50": 7550.57, "sma200": 7368.83}

Pojedynczy element `crosses` (krzyże SMA 50/200, indeks względem pełnej tablicy candles przed obcięciem do 500):
- {"index": 85, "time": "2025-04-14", "typ": "krzyż śmierci"}
- {"index": 138, "time": "2025-07-01", "typ": "złoty krzyż"}

Pojedynczy element `pivots_weekly` (poziomy Fibonacciego dla tygodnia, od/do):
- {"od": "2024-12-09", "do": "2024-12-13", "PP": 6074.5435, "R1": 6099.977, "R2": 6115.6899, "R3": 6141.1235, "S1": 6049.1099, "S2": 6033.397, "S3": 6007.9634}

Pojedynczy element `pivots` (obiekt, poprzedni zamknięty tydzień):
- {"pp": 7331.21, "r1": 7391.627, "r2": 7428.9526, "r3": 7489.3696, "s1": 7270.793, "s2": 7233.4673, "s3": 7173.0503, "week_start": "2026-11-30", "week_end": "2026-12-04"}
### (c) Struktura history/signals.json

Klucze najwyższego poziomu: `signals` (obiekt, klucz = symbol+signal_bar_date) i `stats`.

Pola jednego sygnału (zgodnie z update_history() w core/state.py i CONTRACT.md): `symbol`, `signal_bar_date`, `type`, `direction`, `order_type`, `entry`, `stop`, `target`, `strategy`, `evidence_status`, `valid_bars`, `time_exit_bars`, `rr`, `status`, `result_r`, `exit_reason`, `exit_date`, `created_at`, `updated_at`.

`stats`: `total`, `pending`, `open`, `tp`, `sl`, `time_exit`, `expired`, `tp_pct`, `avg_r`, `median_r`, `by_strategy`, `updated_at`. `by_strategy` — klucz `symbol+strategia`, pola: `symbol`, `strategy`, `n` (zamknięte TP/SL/TIME_EXIT z result_r), `avgR`, `SE`, `t` (avgR/SE tylko gdy n>=10 i SE>0, else null).

Aktualna zawartość history/signals.json (odczyt z repo): 7 sygnałów łącznie — 6 ze statusem PENDING, 1 ze statusem TIME_EXIT. Sekcja `by_strategy` zawiera 1 wpis. Sygnały zapisywane w momencie wygenerowania (status PENDING, created_at, dane świecy: entry/stop/target/signal_bar_date). W sygnale historii NIE ma pola zgodnosc_pct — nie da się z historii odtworzyć kalibracji "Zgodność % -> wynik" (zgodność % występuje tylko w bieżącym state.json w instruments[].strategies[].zgodnosc_pct, nie jest przenoszona do historii).

### (d) Pełna zawartość core/strategy_map.json
```json
{
  "us500": {
    "strategy": "S3",
    "holdout": null,
    "live": [
      { "strategy": "legacy_setups", "status": "OBSERWACJA" },
      { "strategy": "S4", "status": "OBSERWACJA" }
    ]
  },
  "uk100": {
    "strategy": "S2",
    "holdout": null,
    "live": [
      { "strategy": "legacy_setups", "status": "OBSERWACJA" },
      { "strategy": "S4", "status": "OBSERWACJA" }
    ]
  },
  "eurusd": {
    "strategy": null,
    "holdout": null,
    "live": [
      { "strategy": "legacy_setups", "status": "OBSERWACJA" },
      { "strategy": "S4", "status": "OBSERWACJA" }
    ]
  },
  "usdjpy": {
    "strategy": null,
    "holdout": null,
    "live": [
      { "strategy": "legacy_setups", "status": "OBSERWACJA" },
      { "strategy": "S4", "status": "OBSERWACJA" }
    ]
  },
  "gold": {
    "strategy": "S3",
    "holdout": "KANDYDAT",
    "live": [
      { "strategy": "S3", "status": "KANDYDAT" },
      { "strategy": "S4", "status": "OBSERWACJA" }
    ]
  }
}
```

### (e) Stałe z core/config.py (cały blok parametrów, linie 119-156)
```python
# Parametry strategii
EMA_FAST = 20
EMA_SLOW = 50
SMA_FAST = 50
SMA_SLOW = 200
ATR_PERIOD = 14
DONCHIAN = 20
MIN_BARS = 250
MAX_DATA_AGE_DAYS = 4
ENTRY_BUFFER_ATR = 0.1
SL_BUFFER_ATR = 0.2
SL_MIN_ATR = 1.0
SL_MAX_ATR = 3.0
BREAKOUT_SL_ATR = 1.5
RR = 2.5
VALID_BARS = 3
TIME_EXIT_BARS = 20
WATCH_PULLBACK_ATR = 1.0
WATCH_BREAKOUT_ATR = 1.5

# W3 wariant wejścia: "level" = obecne zachowanie W0 (zlecenie stop oczekujące
# na poziomie entry przez VALID_BARS świec); "next_open" = wejście po open
# następnej świecy po sygnale ... Domyślnie "level" zachowuje obecne zachowanie silnika na żywo (W0).
ENTRY_MODE = "level"

# Liczba świec ważności zlecenia dla trybu "level" (W0). Dla "next_open"
# wejście następuje natychmiast przy open następnej świecy ...
VALID_BARS_W3 = 3

# Kursy walut kwotowanych na PLN (pobierane do state.json fx_rates; bez sieci = puste).
FX_PAIRS_FOR_CONVERSION = ["USDPLN=X", "GBPPLN=X", "JPYPLN=X", "EURPLN=X"]

# Adres xStation (używany przez przycisk "WEJDŹ W POZYCJĘ" w frontendzie).
XSTATION_URL = "https://xstation5.com/"
```
## 4. SILNIK STRATEGII (jak działa w KODZIE, nie wg dokumentów)

### Rejestr strategii
`core/strategy_registry.py` REGISTRY zawiera 3 strategie: `legacy_setups` ("Setupy klasyczne"), `S3` ("NR7"), `S4` ("Trend 50/200 + Pivot"). Każda ma `evaluate(df, cfg)` zwracającą `conditions` (lista {nazwa, spełniony, waga, direction}) oraz opcjonalny `signal`. Zgodność % = suma wag spełnionych / suma wag dla najlepszego kierunku (0–100). READY tylko przy zgodności 100%.
Rozbieżność: `core/live_strategies.py` ma własny `_STRATEGY_REGISTRY = {legacy_setups, S3}` — **nie zawiera S4**, mimo że `strategy_map.json` wymienia S4 jako strategię `live` dla każdego instrumentu. W pipeline S4 nie daje więc sygnału na żywo (detect_live zwraca None dla nieznanej nazwy, błąd nie przerywa potoku).

### legacy_setups — Pullback / Inside Bar / BREAKOUT (core/setups.py)
Detekcja na zamkniętej świecy D1, priorytet: PULLBACK > BREAKOUT > INSIDE_BAR. Wszystko przyczynowe (brak lookahead). Parametry: RR=2.5, ENTRY_BUFFER_ATR=0.1, SL_BUFFER_ATR=0.2, SL_MIN_ATR=1.0, SL_MAX_ATR=3.0, BREAKOUT_SL_ATR=1.5, VALID_BARS=3, TIME_EXIT_BARS=20.

- **Pullback** (regime UP lub DOWN; ostatnie 3 świeczki w tym sygnałowa dotykają EMA20; świeca sygnałowa bullish LONG lub bearish SHORT; c w górnej/dolnej 30% range). entry = high ± 0.1*ATR. stop = min low 3 ∓ 0.2*ATR, korygowany do [1.0, 3.0] ATR. target = entry ± 2.5*dist. valid_until = sygnał + 3 dni handlowe.
- **Inside Bar** (świeca i w zakresie matki i-1; range matki >= 0.8*ATR). entry = high matki ± 0.1*ATR. stop = low matki ∓ 0.2*ATR (koryg. [1.0,3.0] ATR). target 2.5R.
- **BREAKOUT** (Donchian 20; regime UP/RANGE → LONG gdy cena <= 0.5*ATR od najwyższego high; regime DOWN → SHORT gdy cena >= 0.5*ATR od najniższego low). entry = hh/dl ± 0.1*ATR. stop = entry ∓ 1.5*ATR. target 2.5R.

Warunki READY (legacy): `strategy_registry._evaluate_legacy` — warunki "Reżim zgodny z kierunkiem" (waga 1.0) i "Setup spełniony (READY)" (waga 2.0); READY tylko gdy setup spełniony → zgodność 100%.
Warunki WATCH: `setups.watch_status` — regime UP/DOWN i (pullback do EMA20 w odległości <= 1.0 ATR LUB wybicie Donchiana górnego/dolnego w odległości <= 1.5 ATR), else NO_SETUP.
Wejście/SL/TP/ważność/czas życia: zlecenie oczekujące BUY_STOP/SELL_STOP na poziomie entry (tryb "level"), ważne VALID_BARS=3 świec; wypełnienie gdy cena trafi poziom w tym oknie, else EXPIRED. Wyjście czasowe po TIME_EXIT_BARS=20 świecach (po close). SL przed TP w jednej świecy. RR=2.5. Koszt 0.05R (w backtestcie/historii).
### S3 — NR7 (core/live_strategies._detect_s3, strategy_registry._evaluate_nr7, core/strategy_backtest.simulate_s3)
Reguły (na ostatniej zamkniętej świecy t): zakres H-L najmniejszy z 7 ostatnich świec (t-6..t); kierunek: Close[t] > EMA(50)[t] → LONG, w przeciwnym razie SHORT. Wejście: zlecenie stop na High[t] (LONG) / Low[t] (SHORT), ważne 1 świecę (valid_bars=1). SL = 1.5*ATR(14)[t] od poziomu wejścia, TP = 2R (RR=2.0). Wyjście czasowe po 20 świecach (time_exit_bars=20).
Zgodność % (strategy_registry): "NR7 (zakres najmniejszy z 7)" waga 1.0; jeśli nie NR7: rank 2 → 80%, rank 3 → 60%, else 0%. READY tylko przy 100% (is_nr7).

### S4 — Trend 50/200 + Pivot (core/strategy_registry._evaluate_s4)
Reżim: SMA50 > SMA200 → LONG; SMA50 < SMA200 → SHORT; równe → brak kierunku. Pivoty Fibonacciego z poprzedniego zamkniętego tygodnia (PP, R1..R3, S1..S3). LONG: l <= s1/s2 i c > poziom; SHORT: h >= r1/r2 i c < poziom. Warunki zgodności (waga 1.0 każdy): "Reżim zgodny z kierunkiem (SMA50 vs SMA200)", "Cena blisko poziomu pivot (<= 0,5 ATR)", "Dotknięcie poziomu pivot", "Zamknięcie po właściwej stronie poziomu". READY tylko przy 100%.
entry = poziom pivot; stop = 1.5*ATR; target = 2R; valid_until = 1 sesję; time_exit_bars = 15 (w polu sygnału). RR=2.0.
Uwaga: S4 nie jest wykrywalny na żywo w pipeline (brak w live_strategies._STRATEGY_REGISTRY) — patrz rozbieżność powyżej.

### Inne zarejestrowane
Rejestr strategy_registry zawiera wyłącznie legacy_setups, S3, S4. Strategie S1 (trend_w3) i S2 (rsi2_meanrev) występują tylko w badaniach historycznych (docs/STRATEGY_RESEARCH.md, evaluate_strategy.py S2 przez strategy_backtest.simulate_s2) — nie są w rejestrze na żywo.

### Jak liczona jest "Zgodność %" i jak wybierana jest `najlepsza`
`strategy_registry._conformity`: warunki podzielone po kierunku LONG/SHORT. Dla każdego kierunku: pct = suma wag spełnionych / suma wag * 100. `missing` = pierwszy niespełniony warunek po polsku. Wybierany kierunek z najwyższym pct. W `run_daily.py`: lista strategii per instrument sortowana po (-zgodnosc_pct, rank_status gdzie KANDYDAT=0, OBSERWACJA=1); `najlepsza` = id strategii z pierwszej pozycji (najwyższa zgodność; remis: KANDYDAT przed OBSERWACJA).

### Jak nadawany i aktualizowany jest status KANDYDAT/OBSERWACJA
Nadawany wyłącznie przez skrypt `scripts/evaluate_strategy.py <id>` (backtest D/V/H, kryteria KANDYDAT: n_D>=100, avgR_D>0, n_V>=30, avgR_V>0, oraz w H: avgR_H>0, n_H>=30, avgR_H/SE_H>=2.0; w przeciwnym razie OBSERWACJA). Wynik zapisywany w `core/strategy_map.json` (pole `live[].status` i `holdout`). **Nie jest aktualizowane automatycznie** w pipeline/run_daily — pipeline tylko odczytuje status z mapy i wpisuje do `instruments[].evidence_status`. Brak jakiejkolwiek automatycznej aktualizacji statusu na podstawie nowych sygnałów.

### Rozbieżności między kodem a docs/SPEC.md oraz docs/CONTRACT.md
1. CONTRACT: `state.json` ma pole najwyższego poziomu `opportunities` — opublikowany state.json (state_published.json) go NIE MA (klucze: generated_at, last_bar_date, fx_rates, instruments).
2. CONTRACT: wykres — "Brak kanału Donchiana i EMA 20/50 (usunięte z wykresu)". Rzeczywisty chart ma sma50/sma200 i crosses SMA50/200 oraz `pivots_weekly` (lista), o których CONTRACT nie wspomina w tabeli pól. `pivots` (obiekt) obecny jak w CONTRACT.
3. Frontend: `config.js` DECIMALS eurusd=5, a `utils/format.js` PRICE_DECIMALS eurusd=4 i `scripts/telegram_message.py` PRICE_DECIMALS eurusd=4 — rozbieżność formatu ceny EUR/USD między Python (5), JS config (5) a JS format/Telegram (4).
4. `live_strategies._STRATEGY_REGISTRY` nie zawiera S4 mimo obecności w mapie live — S4 nie generuje sygnału na żywo (rozbieżność ze stratégie_map.json).
5. `scripts/evaluate_strategy.py` ma własną implementację S4 (simulate_s4) różniącą się od `strategy_registry._evaluate_s4` — dwie niezależne implementacje tej samej strategii.
## 5. BACKTEST I OCENA

### Semantyka symulacji w kodzie
- **W0 (tryb "level", obecne zachowanie na żywo)** — core/backtest.py (_simulate): sygnał generuje zlecenie oczekujące BUY_STOP/SELL_STOP na poziomie entry; zlecenie ważne przez VALID_BARS=3 świec po sygnale; cena musi trafić poziom w tym oknie, w przeciwnym razie sygnał wygasa (EXPIRED). entry = max(open, entry_level) przy gapie powyżej poziomu (LONG) / min(open, entry_level) (SHORT).
- **W3 (tryb "next_open")** — core/strategy_backtest.py (S2, S3) i core/backtest.py: wejście po open następnej świecy (t+1); SL i TP liczone od FAKTYCZNEJ ceny wejścia (open t+1), nie od poziomu zlecenia (błąd naprawiony per docs/AUDIT_W3); RR=2.5, koszt 0.05R, jedna pozycja na instrument, SL przed TP w tej samej świecy, wyjście czasowe (S2: 10 świec / SMA5; S3: 20 świec; S4: 15 świec).
- **avgR** = suma result_r / n (gdzie result_r = gross_r − 0.05). **SE** = odchylenie standardowe próby / sqrt(n) (core/strategy_backtest._stats: var/(n−1), sqrt, /sqrt(n); n<=1 → SE=0).
- **Wypełnienie**: w jednej świecy SL sprawdzane przed TP (pesymistycznie); gap na open poza SL/TP → wypełnienie po cenie open tej świecy.

### Miejsca potencjalnego lookahead (dane z t+1 lub późniejsze)
W **DETEKCJI na żywo** (setups.py, live_strategies.py, pipeline.py, indicators.py) nie stwierdzono użycia danych z t+1 ani późniejszych — detekcja na indeksie i (zamknięta świeca t); wskaźniki przyczynowe (Donchian shift(1) przed rolling, ATR z prev_close.shift(1)); data_loader odrzuca świecę >= dzis UTC (niezamkniętą).
W **BACKTESTCE** (symulacja historyczna, celowe użycie danych przyszłych do wyceny transakcji, nie błąd detekcji):
- core/strategy_backtest.py `simulate_s2`: entry_price = open[entry_idx] gdzie entry_idx = i+1 (świeca t+1) — linie ok. 78–79.
- core/strategy_backtest.py `simulate_s3`: entry_idx = i+1, o = open[entry_idx] — linie ok. 162–165.
- core/backtest.py `_simulate` (tryb "next_open"): wejście przy open[i+1] — **dokładne numery linii NIE USTALONO** (pliku nie odczytano w tej sesji).
W trybie produkcyjnym na żywo (ENTRY_MODE="level") nie ma lookahead (wew. zlecenie oczekujące na cenach znanych w dniu t+1..t+3, ale detekcja przyczynowa).

### Różnice między kodem backtestu a kodem na żywo per strategia
- **legacy_setups**: na żywo tryb "level" (zlecenie oczekujące, VALID_BARS=3). Backtest W0: ten sam tryb level (zgodne). Backtest W3 (next_open): inna semantyka niż na żywo (na żywo nie ma trybu next_open).
- **S3 NR7**: na żywo — zlecenie stop na High[t]/Low[t], ważne 1 świecę (live_strategies._detect_s3). Backtest S3 (strategy_backtest.simulate_s3) — entry po open[t+1] = max(open, entry_level) / min(open, entry_level); przy gapie poza poziomem transakcja nie dochodzi do skutku (wygasa). Różna semantyka wejścia.
- **S4 Trend 50/200 + Pivot**: **nie ma detekcji na żywo w pipeline** (brak w live_strategies._STRATEGY_REGISTRY). Backtest S4 existiert tylko w scripts/evaluate_strategy.py (simulate_s4: entry na poziomie pivot przy open[t+1], SL=1.5*ATR, TP=2R, wyjście po 15 świecach). Na żywo S4 nie generuje sygnału.

### Strefy czasowe i sesje
- Indeks danych: UTC bez strefy (data_loader _clean_ohlc: tz_convert UTC, tz_localize None).
- "Ważne do" (valid_until): signal_bar_date + VALID_BARS dni handlowych, pomija soboty i niedziele (weekday < 5, setups._add_trading_days i strategy_registry._add_trading_days).
- Weekendy: pomijane wyłącznie w valid_until; w samej detekcji/symulacji D1 nie ma specjalnego traktowania weekendów (dane D1 zawierają tylko dni handlowe z yfinance).
- Święta: **NIE są uwzględniane** (tylko sobota/niedziela).
- Rollover 22:00 UTC dla FX: **NIE jest obsługiwany** (dane D1 dzienne, nie ma konwersji sesyjnej ani rozróżnienia sesji FX).
## 6. JAKOŚĆ DANYCH

Skrypt jednorazowy `output/audit_data_quality.py` uruchomiony dla każdego pliku w `data_cache/` (19 plików). Wynik zapisany w `output/audit_data_quality_report.txt`.

| plik | pierwsze | ostatnie | świeczki | indeks | duplikaty | najdł. przerwa | przerwy >5d | przerwy >1d | high==low | OHLC błędne | ruchy >10% | skoki >3% (close→następny open) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| AUDUSD=X_D1.csv | 2006-05-16 | 2026-12-06 | 5333 | naive | 0 | 5 | 0 | 1087 | 0 | 0 | 0 | — |
| EURUSD=X_D1.csv | 2016-12-08 | 2026-12-08 | 2599 | naive | 0 | 5 | 0 | 529 | 0 | 0 | 0 | — |
| GBPUSD=X_D1.csv | 2003-12-01 | 2026-12-06 | 5964 | naive | 0 | 6 | 1 | 1218 | 0 | 0 | 0 | — |
| GC=F_D1.csv | 2016-12-07 | 2026-12-07 | 2439 | naive | 0 | 13 | 4 | 572 | 0 | 0 | 1 | 1 |
| HG=F_D1.csv | 2000-08-30 | 2026-12-06 | 6324 | naive | 0 | 8 | 10 | 1543 | 0 | 0 | 5 | 145 |
| PL=F_D1.csv | 1997-10-29 | 2026-12-06 | 3201 | naive | 0 | 80 | 318 | 1235 | 0 | 0 | 28 | 255 |
| SI=F_D1.csv | 2000-08-30 | 2026-12-06 | 4749 | naive | 0 | 50 | 207 | 1576 | 0 | 0 | 23 | 323 |
| USDJPY=X_D1.csv | 2016-12-08 | 2026-12-08 | 2599 | naive | 0 | 5 | 0 | 529 | 0 | 0 | 0 | — |
| ^FTSE_D1.csv | 2016-12-07 | 2026-12-04 | 2524 | naive | 0 | 5 | 0 | 529 | 0 | 0 | 1 | — |
| ^GDAXI_D1.csv | 1993-12-14 | 2026-12-04 | 8357 | naive | 0 | 6 | 9 | 1771 | 0 | 0 | 5 | — |
| ^GSPC_D1.csv | 2026-03-23 | 2026-12-07 | 260 | naive | 0 | 1 | 0 | 0 | 0 | 0 | 0 | — |
| ^N225_D1.csv | 1988-04-08 | 2026-12-04 | 9486 | naive | 0 | 11 | 42 | 2158 | 0 | 0 | 6 | — |
| ^NDX_D1.csv | 1985-10-01 | 2026-12-04 | 10374 | naive | 0 | 7 | 1 | 2249 | 0 | 0 | 15 | — |
| eurusd_D1.csv | 2003-12-01 | 2026-12-06 | 5972 | naive | 0 | 18 | 2 | 1213 | 14 | 146 | 3 | — |
| gold_D1.csv | 2000-08-30 | 2026-12-04 | 6592 | naive | 0 | 5 | 0 | 1427 | 979 | 1192 | 1 | — |
| uk100_D1.csv | 1984-01-03 | 2026-12-04 | 10845 | naive | 0 | 5 | 0 | 2273 | 5 | 5 | 3 | — |
| us500_D1.csv | 1928-01-03 | 2026-12-04 | 24849 | naive | 0 | 12 | 2 | 5527 | 8546 | 8546 | 12 | — |
| usdjpy_D1.csv | 1996-10-30 | 2026-12-04 | 7805 | naive | 0 | 18 | 2 | 1592 | 11 | 288 | 2 | — |

Ustalenia:
- Wszystkie indeksy są naive (brak strefy czasowej); nie wykryto duplikatów dat.
- Największe problemy jakościowe: `us500_D1.csv` — 8 546 świec high==low oraz 8 546 naruszeń spójności OHLC, 12 ruchów dziennych >10%; `gold_D1.csv` — 979 high==low, 1 192 naruszeń OHLC; `eurusd_D1.csv` — 14 high==low, 146 naruszeń OHLC.
- Kontrakty terminowe (*=F) wykazują skoki >3% między zamknięciem a następnym otwarciem (rollover kontraktu): SI=F 323, PL=F 255, HG=F 145, GC=F 1.
- `^GSPC_D1.csv` (cache pod tickrem Yahoo) zawiera tylko 260 świec (2026-03-23 → 2026-12-07), podczas gdy `us500_D1.csv` (pod nazwą instrumentu) zawiera pełną historię 24 849 świec (1928 → 2026-12-04). Pipeline zapisuje cache pod kluczem tickra Yahoo z danymi 10-letnimi, więc okres D (<2015-12-31) jest pusty dla tego klucza (per docs/STRATEGY_EVAL_S4.md).

### Dzisiejsza / niezamknięta świeca i nieaktualne dane
- `data_loader.fetch_d1` odrzuca świecę >= dzis UTC (`df = df[df.index < today_utc]`) oraz usuwa ostatnią świecę jeśli `high == low`. Niezamknięta dzisiejsza świeca nie trafia więc do `state.json`; jeśli wszystkie świece są niezamknięte → błąd "Wszystkie swieczki sa niezakonczone".
- Nieaktualne dane: wiek ostatniej świecy > `MAX_DATA_AGE_DAYS` (4) → `DATA_ERROR` z komunikatem "Dane nieaktualne...". Frontend pokazuje warning `dataAgeWarning` gdy wiek > 4 dni (MAX_DATA_AGE_DAYS).
## 7. TABELA DOWODÓW (strategia × instrument × okres: n, avgR, SE, status)

Źródła: docs/BACKTEST.md, docs/FREQUENCY.md, docs/AUDIT_W3.md, docs/STRATEGY_RESEARCH.md, docs/STRATEGY_RESEARCH_ROUND2.md, docs/STRATEGY_EVAL_S4.md, output/strategy_research.json, output/strategy_research_round2.json.

### S1 / S2 / S3 — discovery (D) i validation (V)
Źródło: docs/STRATEGY_RESEARCH.md (tabela 15 kombinacji) oraz output/strategy_research.json.

| Instrument | Strategia | Okres | n | avgR | SE | status (kryteria D/V) |
|---|---|---|---|---|---|---|
| us500 | S1 | D | 915 | 0.0743 | 0.0409 | kwalifikuje (n>=100, avgR>0) |
| us500 | S1 | V | 96 | 0.2264 | 0.1368 | kwalifikuje (n>=30, avgR>0) |
| us500 | S2 | D | 1365 | 0.0736 | 0.0210 | kwalifikuje |
| us500 | S2 | V | 106 | 0.0250 | 0.0855 | kwalifikuje |
| us500 | S3 | D | 1325 | 0.0789 | 0.0359 | kwalifikuje (wybrany, najwyższy avgR_D) |
| us500 | S3 | V | 152 | 0.1270 | 0.1107 | kwalifikuje |
| uk100 | S1 | D | 590 | 0.0490 | 0.0523 | kwalifikuje D |
| uk100 | S1 | V | 111 | -0.1492 | 0.1051 | NIE kwalifikuje V (avgR<0) |
| uk100 | S2 | D | 671 | 0.0316 | 0.0315 | kwalifikuje (wybrany) |
| uk100 | S2 | V | 113 | 0.0932 | 0.0774 | kwalifikuje |
| uk100 | S3 | D | 749 | 0.0588 | 0.0503 | kwalifikuje D |
| uk100 | S3 | V | 129 | -0.2068 | 0.1045 | NIE kwalifikuje V |
| eurusd | S1 | D | 233 | 0.0668 | 0.0831 | kwalifikuje D |
| eurusd | S1 | V | 109 | -0.0206 | 0.1127 | NIE kwalifikuje V |
| eurusd | S2 | D | 244 | -0.0012 | 0.0495 | NIE kwalifikuje D (avgR≈0, nie >0) |
| eurusd | S2 | V | 136 | -0.0027 | 0.0605 | NIE kwalifikuje V |
| eurusd | S3 | D | 301 | -0.0528 | 0.0742 | NIE kwalifikuje D |
| eurusd | S3 | V | 143 | 0.0542 | 0.1045 | kwalifikuje V |
| usdjpy | S1 | D | 370 | -0.0846 | 0.0610 | NIE kwalifikuje D |
| usdjpy | S1 | V | 110 | -0.0226 | 0.1064 | NIE kwalifikuje V |
| usdjpy | S2 | D | 404 | -0.0341 | 0.0367 | NIE kwalifikuje D |
| usdjpy | S2 | V | 135 | -0.0063 | 0.0564 | NIE kwalifikuje V |
| usdjpy | S3 | D | 468 | -0.0685 | 0.0597 | NIE kwalifikuje D |
| usdjpy | S3 | V | 146 | -0.0065 | 0.1034 | NIE kwalifikuje V |
| gold | S1 | D | 229 | 0.0321 | 0.0911 | kwalifikuje D |
| gold | S1 | V | 107 | -0.0041 | 0.1295 | NIE kwalifikuje V |
| gold | S2 | D | 227 | 0.0297 | 0.0599 | kwalifikuje D |
| gold | S2 | V | 123 | 0.0555 | 0.0801 | kwalifikuje V |
| gold | S3 | D | 291 | 0.0533 | 0.0832 | kwalifikuje (wybrany) |
| gold | S3 | V | 135 | 0.0443 | 0.1176 | kwalifikuje |

### S1 / S2 / S3 — holdout (H), uruchomiony raz tylko dla wybranej strategii
Źródło: docs/STRATEGY_RESEARCH.md + output/strategy_research_round2.json (reewaluacja).

| Instrument | Strategia | Okres | n | avgR | SE | werdykt |
|---|---|---|---|---|---|---|
| us500 | S3 | H | 117 | -0.0761 | 0.1198 | ODRZUCONA (avgR<0, t=-0.64) |
| uk100 | S2 | H | 106 | -0.2447 | 0.0822 | ODRZUCONA (avgR<0, t=-2.98) |
| gold | S3 | H | 127 | 0.3418 | 0.1226 | POTWIERDZONA → w round2: KANDYDAT (t=2.79, n>=30, avgR>0) |
| eurusd | — | H | — | — | — | BEZ STRATEGII (brak kwalifikującego) |
| usdjpy | — | H | — | — | — | BEZ STRATEGII (brak kwalifikującego) |

Łączna liczba przetestowanych kombinacji strategia × instrument (S1–S3): 15 (3 strategie × 5 instrumentów). Okresy H uruchomione: 3 (tylko wybrane strategie per instrument).
### S4 — turn_of_month (tylko us500 i uk100, tylko LONG)
Źródło: docs/STRATEGY_RESEARCH_ROUND2.md (part B) oraz output/strategy_research_round2.json.

| Instrument | Okres | n | avgR | SE | kwalifikuje D/V | werdykt H |
|---|---|---|---|---|---|---|
| us500 | D | 648 | 0.0445 | 0.0187 | TAK | H n=59 avgR=0.0156 SE=0.0592 → ODRZUCONA |
| us500 | V | 72 | 0.0492 | 0.0584 | | |
| uk100 | D | 384 | 0.0737 | 0.0261 | TAK | H n=59 avgR=-0.0012 SE=0.0623 → ODRZUCONA |
| uk100 | V | 72 | 0.0138 | 0.0601 | | |

### S3 — NR7 breadth test (8 nowych rynków, D/V/H)
Źródło: docs/STRATEGY_RESEARCH_ROUND2.md (part C). Brak kolumny SE (tylko n, avgR).

| Instrument | Yahoo | D: n | D: avgR | V: n | V: avgR | H: n | H: avgR |
|---|---|---|---|---|---|---|---|
| silver | SI=F | 242 | 0.0232 | 118 | -0.1866 | 100 | 0.1986 |
| copper | HG=F | 371 | 0.0203 | 147 | -0.0353 | 109 | -0.1255 |
| platinum | PL=F | 243 | 0.0313 | 46 | -0.0065 | 39 | 0.0269 |
| dax | ^GDAXI | 547 | 0.0263 | 140 | -0.2051 | 116 | 0.0400 |
| nasdaq | ^NDX | 723 | 0.1508 | 161 | 0.2283 | 118 | 0.0025 |
| nikkei | ^N225 | 625 | 0.1189 | 147 | -0.3314 | 109 | -0.2584 |
| gbpusd | GBPUSD=X | 290 | -0.0320 | 133 | 0.0423 | 111 | 0.0120 |
| audusd | AUDUSD=X | 210 | -0.1142 | 153 | -0.0117 | 111 | -0.2015 |
Werdykt NR7 breadth: **NIE POTWIERDZONO** (średnia avgR ujemna w V=-0.0633 i H=-0.0382; t_H=-0.73 < 2.0).

### S4 — ocena wektorowa (scripts/evaluate_strategy.py, D/V/H)
Źródło: docs/STRATEGY_EVAL_S4.md. Inna implementacja niż S4 turn_of_month powyżej. Wszystkie instrumenty OBSERWACJA.

| Instrument | D: n | D: avgR | V: n | V: avgR | H: n | H: avgR | H: SE | status |
|---|---|---|---|---|---|---|---|---|
| us500 | 810 | 0.0314 | 79 | 0.0334 | 75 | 0.0785 | 0.1553 | OBSERWACJA |
| uk100 | 447 | 0.0534 | 92 | -0.0786 | 72 | 0.0898 | 0.1590 | OBSERWACJA |
| eurusd | 150 | 0.0457 | 83 | 0.0275 | 69 | 0.0832 | 0.1503 | OBSERWACJA |
| usdjpy | 266 | -0.0806 | 82 | -0.0101 | 67 | -0.1081 | 0.1478 | OBSERWACJA |
| gold | 175 | 0.1232 | 79 | -0.1055 | 72 | 0.1008 | 0.1501 | OBSERWACJA |
Uwaga: wcześniej n_D=0 dla wszystkich (błąd źródła danych w evaluate_strategy.py — cache pod tickrem Yahoo z 10-letnimi danymi, okres D pusty); naprawione przez odczyt z nazwy instrumentu. Żaden instrument nie spełnia kryteriów KANDYDAT (avgR_H/SE_H < 2.0).

### Podsumowanie liczbowe
- Łącznie przetestowanych kombinacji strategia × instrument: **25** (15 z rundy 1: S1/S2/S3 × 5 instrumentów + 2 nowe S4 na us500/uk100 + 8 nowe S3 NR7 na nowych rynkach).
- Okresy H uruchomione dotąd: us500/S3, uk100/S2, gold/S3 (S1–S3); us500, uk100 (S4 turn_of_month); 8 rynków (S3 NR7 breadth).
- Tylko gold/S3 spełnia regułę KANDYDAT w H (avgR_H=0.3418, n_H=127, t=2.79).

### Wyniki błędne lub niespójne
1. BACKTEST.md (okres A, us500): sygnały=0 we wszystkich latach 2016–2025, a docs/FREQUENCY.md (W0, okres A) podaje us500 sygnały=109 — rozbieżność spowodowana inną wersją `data_cache/` (stary cache tylko 2026 vs pełna historia).
2. BACKTEST.md per instrument (us500 W0 avgR/syg=0.0548) vs FREQUENCY.md (us500 avgR/wypełnioną=0.119) — różne mianowniki (per sygnał vs per wypełnioną transakcję).
3. Dwie niezależne implementacje S4: `scripts/evaluate_strategy.py` (simulate_s4) i `docs/STRATEGY_RESEARCH_ROUND2.md` (S4 turn_of_month) dają różne wyniki dla tego samego instrumentu (np. us500 H avgR=0.0785 vs 0.0156).
4. eurusd/usdjpy mają status "BEZ STRATEGII" w S1–S3, ale S4 generuje dla nich transakcje (eurusd D n=150 avgR=0.0457).
5. Brak korekty wielokrotnej przy 25 kombinacjach — oczekiwana liczba wyników uznanych za istotne przez przypadek ok. 1,25 (per docs/STRATEGY_RESEARCH_ROUND2.md).
## 8. OPERACJE I NIEZAWODNOŚĆ

### full content .github/workflows/daily.yml (dosłownie)
```yaml
name: Daily Analysis v3

on:
  schedule:
    # 05:30 UTC, poniedziałek–piątek (po zamknięciu D1 poprzedniego dnia;
    # w poniedziałek rano przychodzą sygnały z piątkowego zamknięcia).
    - cron: '30 5 * * 1-5'
  workflow_dispatch:
  push:
    branches:
      - v3
    paths:
      - 'frontend-react/**'
      - 'core/**'
      - 'scripts/**'
      - 'run_daily.py'
      - 'requirements.txt'
      - '.github/workflows/daily.yml'

permissions:
  contents: write   # automatyczny commit historii przez github-actions[bot]
  pages: write      # publikacja GitHub Pages (actions/deploy-pages)
  id-token: write   # OIDC dla actions/deploy-pages

concurrency:
  group: publish-${{ github.ref }}
  cancel-in-progress: false

jobs:
  analyze:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout v3
        uses: actions/checkout@v5.1.0
        with:
          ref: v3

      - name: Set up Python
        uses: actions/setup-python@v6.3.0
        with:
          python-version: '3.12'

      - name: Install dependencies
        run: pip install -r requirements.txt

      - name: Uruchom skaner EOD D1
        run: python run_daily.py
        # run_daily.py zwraca kod 1 gdy wszystkie instrumenty mają DATA_ERROR.

      - name: Commit zmienioną historię sygnałów ([skip ci])
        if: success()
        uses: stefanzweifel/git-auto-commit-action@v5
        with:
          commit_message: '[skip ci] automatyczna aktualizacja historii sygnałów (history/signals.json)'
          branch: v3
          file_pattern: history/signals.json
          commit_user_name: github-actions[bot]
          commit_user_email: github-actions[bot]@github.com
          commit_author: github-actions[bot] <github-actions[bot]@github.com>

      - name: Set up Node
        uses: actions/setup-node@v5
        with:
          node-version: '20'
          cache: 'npm'
          cache-dependency-path: frontend-react/package.json

      - name: Zainstaluj zależności frontend
        working-directory: frontend-react
        run: npm ci

      - name: Build React app
        working-directory: frontend-react
        run: npm run build

      - name: Skopiuj dane do builda (data/ zgodnie z dataDir())
        run: |
          rm -rf frontend-react/dist/data
          mkdir -p frontend-react/dist/data/chart frontend-react/dist/data/history
          cp output/state.json frontend-react/dist/data/
          cp output/chart/*.json frontend-react/dist/data/chart/
          cp history/signals.json frontend-react/dist/data/history/signals.json

      - name: Upload artifact do GitHub Pages
        uses: actions/upload-pages-artifact@v3
        with:
          path: frontend-react/dist

      - name: Upload state.json dla zadania telegram
        uses: actions/upload-artifact@v4
        with:
          name: state-json
          path: output/state.json
          retention-days: 7

  publish:
    needs: analyze
    runs-on: ubuntu-latest
    permissions:
      pages: write
      id-token: write
    environment:
      name: github-pages
      url: ${{ steps.deployment.outputs.page_url }}
    steps:
      - name: Deploy to GitHub Pages
        id: deployment
        uses: actions/deploy-pages@v4

  telegram:
    needs: [analyze, publish]
    if: always() && needs.analyze.result == 'success' && (github.event_name == 'schedule' || github.event_name == 'workflow_dispatch' || contains(github.event.head_commit.message, 'telegram test'))
    runs-on: ubuntu-latest
    steps:
      - name: Checkout v3
        uses: actions/checkout@v5.1.0
        with:
          ref: v3

      - name: Set up Python
        uses: actions/setup-python@v6.3.0
        with:
          python-version: '3.12'

      - name: Pobierz artefakt state.json
        uses: actions/download-artifact@v4
        with:
          name: state-json
          path: output/

      - name: Wyślij komunikat na Telegrama
        env:
          TELEGRAM_BOT_TOKEN: ${{ secrets.TELEGRAM_BOT_TOKEN }}
          TELEGRAM_CHAT_ID: ${{ secrets.TELEGRAM_CHAT_ID }}
        run: python scripts/telegram_message.py
```

### Pozostałe workflow
- `commit_log.yml` (name: Manual Market Analysis, `workflow_dispatch`): checkout, Python 3.12, `pip install yfinance pandas numpy`, `python run_daily.py` z sekretami Telegrama w env. Brak publish/telegram jobów.
- `deploy.yml` (name: Deploy React Frontend to GitHub Pages, `workflow_dispatch`): znajduje najnowsze udane uruchomienie daily.yml na `main` przez `gh run list`, pobiera artefakty, buduje frontendu, deployuje Pages. Uwaga: odwołuje się do branch `main` (nie v3) — potencjalna rozbieżność.

### concurrency / permissions / sekretów
- `daily.yml`: concurrency group `publish-${{ github.ref }}`, `cancel-in-progress: false`. Uprawnienia na poziomie workflow: `contents: write`, `pages: write`, `id-token: write`. Job publish: `pages: write`, `id-token: write`, environment `github-pages`.
- Sekrety (tylko nazwy, bez wartości): `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` (mapowane w kroku Telegram w daily.yml; w commit_log przekazane do env run_daily.py).

### Wyniki przebiegów z publicznego API GitHuba (daily.yml, 72 runów pobrane, per_page=50 × 2 strony)
- Liczba przebiegów: 72 (total_count=72).
- Odsetek sukcesów: 35 success / 37 failure (48,6% / 51,4%).
- Mediana czasu trwania: 0,5 min; maksimum: 18,9 min.
- Wszystkie niepowodzenia (37): job `analyze`, szybkie (~0,1–0,5 min); klaster 29–30 października 2026 (37 failure z rzędu, od 2026-10-29 do 2026-11-30), potem same sukcesy. Ostatni failure: run 47731678000, push, 2026-12-07T01:51, commit "Auto-update: publish v3 frontend and data from daily workflow, add Te…". Przyczyna niepowodzeń NIE USTALONO — pobranie logów jobów przez API zwróciło 403 (wymagany token GitHub, brak w tym środowisku); znane tylko nazwy jobów (`analyze`) i czas trwania.
### Zachowanie w scenariuszach (na podstawie kodu)
- **Yahoo zwraca pustą ramkę dla jednego instrumentu** → `data_loader.fetch_d1` zwraca (None, błąd); pipeline ustawia `DATA_ERROR` dla tego instrumentu, błąd nie przerywa reszty (try/except per instrument w `pipeline.run`).
- **Yahoo zwraca pustą ramkę dla wszystkich instrumentów** → wszystkie DATA_ERROR; `run_daily.py` zwraca kod 1 ("BLAD: wszystkie instrumenty maja DATA_ERROR.").
- **Ostatnia świeca starsza niż 4 dni** → `fetch_d1` błąd "Dane nieaktualne... wiek X dni > 4" → DATA_ERROR dla instrumentu; frontend pokazuje warning `dataAgeWarning` (>4 dni, MAX_DATA_AGE_DAYS=4).
- **Błąd zapisu state.json** → `_atomic_write_json` / `_write_json` nie mają obsługi wyjątków — wyjątek przerwie `run_daily.py` (kod niezerowy); nie ma mechanizmu awaryjnego (fallbacku).
- **Workflow nie działał przez 3 dni** → sygnały PENDING pozostają w `history/signals.json` (idempotencja po kluczu symbol+signal_bar_date); przy następnym uruchomieniu `update_history` symuluje cykl życia (PENDING→OPEN→TP/SL/TIME_EXIT/EXPIRED) na dostępnych danych. Nie ma automatycznego wygasania PENDING po upływie czasu — tylko po `valid_bars` (EXPIRED) lub danych rynkowych.
- **Dwa uruchomienia tego samego dnia** → idempotentne: istniejący klucz sygnału zachowuje status, aktualizowany tylko `updated_at` (brak duplikatów).
- **Błąd w jednej strategii** → nie wywraca całego przebiegu: `pipeline.run` łapie wyjątek per instrument (DATA_ERROR); `_build_chart` łapie wyjątek per wykres (chart=None); `build_opportunities` łapie (opportunities=[]). Tylko gdy WSZystkie instrumenty DATA_ERROR → kod 1.

### Czy istnieje JAKIEKOLWIEK alert, gdy przebieg się nie uda lub dane są nieświeże?
Nie. Brak alertu e-mail/Slack/GitHub przy niepowodzeniu workflow (job `telegram` ma `if: always() && ...` ale wysyła tylko gdy analyze sukces; brak secretów = kod 1, ciche). Brak alertu przy nieświeżych danych — jedyny mechanizm to warning baneru w frontendzie (`dataAgeWarning` gdy wiek > 4 dni), widziany tylko przez użytkownika otwierającego stronę.

### Czy workflow uruchamia testy przed publikacją?
Nie. `daily.yml` nie zawiera kroku `pytest` ani `npm test` przed buildem/publikacją. Weryfikacja (pytest, npm test, npm run build, telegram --dry-run) jest wymagana lokalnie per docs/DEPLOY.md, ale nie jest egzekwowana w CI.

### Skrypt telegram — sygnatury funkcji (scripts/telegram_message.py)
- `format_price(symbol: str, value: Optional[float]) -> str`
- `valid_until_pl(valid_until: Optional[str]) -> str`
- `build_opportunities(instruments: list) -> list[dict]`
- `build_message(state: dict) -> str`
- `send_message(token: str, chat_id: str, text: str) -> None`
- `main() -> int` (argumenty CLI: `--state` domyślnie `output/state.json`, `--dry-run`)
- Stałe: `PRICE_DECIMALS` (us500/uk100/gold/usdjpy=2, eurusd=4), `DIRECTION_PL` (SHORT→SPRZEDAJ, LONG→KUP), `MAX_CHARS=4000`, `TELEGRAM_API`.

### Przykład wygenerowanej wiadomości (--dry-run na aktualnym output/state.json, wygenerowane 2026-12-08)
```
Rynek XTB ------ dane z 2026-12-08
Brak okazji.
```
(Uwaga: aktualny lokalny `output/state.json` nie zawiera instrumentu READY z kompletnym order_ticket, więc lista okazji jest pusta. W opublikowanym state.json z 2026-12-07 są 2 okazje: uk100 BREAKOUT LONG i gold NR7 SHORT.)
## 9. CYKL ŻYCIA SYGNAŁU I ŻYWA STATYSTYKA

### Stany i przejścia zaimplementowane w update_history() (core/state.py)
Klucz sygnału: `symbol+signal_bar_date` (idempotentnie). Przejścia:
- `PENDING` → `OPEN`: w pętli po `valid_bars` świecach po sygnale (indeksy i+1 .. i+valid_bars); dla LONG warunek `high >= entry`, cena wejścia `max(open, entry)`; dla SHORT `low <= entry`, cena `min(open, entry)` (gap poza poziomem → wypełnienie po open tej świecy).
- `PENDING` → `EXPIRED`: jeśli nie było wypełnienia w `valid_bars` świecach i minęły one (`n - 1 > i + valid_bars`).
- `OPEN` → `TP` / `SL`: w jednej świecy SL sprawdzane PRZED TP; przy dotknięciu SL i TP w tej samej świecy liczy się SL. Przy gapsie: cena wyjścia = open jeśli open po drugiej stronie poziomu,否则 poziom (SL/TP).
- `OPEN` → `TIME_EXIT`: po `time_exit_bars` świecach (domyślnie 20), wyjście po `close` ostatniej świecy okna.
- `EXPIRED`: stan końcowy (brak powrotu).
Sygnały już zamknięte (nie PENDING/OPEN) nie są ruszane (idempotencja). Każdy przejście zapisuje `updated_at`; przy pierwszym pojawieniu `created_at`.

### Wynik w R
`risk = abs(entry_price - stop)`. `gross = (exit_price - entry_price) / risk` (LONG) lub `(entry_price - exit_price) / risk` (SHORT). `result_r = gross - 0.05` (COST_R). Wynik `None` dla PENDING/OPEN/EXPIRED (bez exit_price).

### Liczenie stats i by_strategy
`stats`: total, pending, open, tp, sl, time_exit, expired, tp_pct (tp/total*100), avg_r (średnia z result_r nie-None), median_r (mediana), by_strategy, updated_at.
`by_strategy` (klucz `symbol+strategia`): tylko sygnały TP/SL/TIME_EXIT z result_r; `n`, `avgR`, `SE` (odchylenie/sqrt(n), n<=1 → 0), `t` = avgR/SE tylko gdy n>=10 i SE>0, else null.

### Aktualna zawartość history/signals.json
7 sygnałów łącznie: 6 ze statusem PENDING, 1 ze statusem TIME_EXIT. Sekcja `by_strategy`: 1 wpis. Brak sygnałów TP/SL w tej chwili.

### Zapis sygnału w momencie wygenerowania
Tak — `update_history` tworzy sygnał ze statusem `PENDING` zaraz przy wygenerowaniu (z `created_at`, `entry`, `stop`, `target`, `signal_bar_date`, `type`, `direction`, `strategy`, `evidence_status`, `valid_bars`, `time_exit_bars`, `rr`).

### Czy da się z historii odtworzyć kalibrację "Zgodność % -> wynik"?
Nie. `history/signals.json` nie zawiera pola `zgodnosc_pct` (ani `brakuje`). Zgodność % występuje tylko w bieżącym `state.json` (`instruments[].strategies[].zgodnosc_pct`) i nie jest przenoszona do historii sygnałów. Brak powiązania zgodności % z rzeczywistym wynikiem transakcji w historii.
## 10. FRONTEND

### Drzewo src/ z liczbą linii
| Plik | Linie |
|---|---|
| App.jsx | 4322 |
| config.js | 2069 |
| index.css | 382 |
| main.jsx | 360 |
| hooks/useMarketData.js | 3840 |
| utils/format.js | 139 |
| utils/opportunities.js | 1723 |
| utils/lot.js | 2296 |
| utils/welcome.js | 1536 |
| utils/demo.js | 444 |
| test/setupTests.js | 35 |
| components/chart/PriceChart.jsx | 482 |
| components/history/HistoryTab.jsx | 4564 |
| components/instruments/InstrumentPanel.jsx | 1112 |
| components/instruments/InstrumentTile.jsx | 4778 |
| components/layout/ErrorBoundary.jsx | 2660 |
| components/layout/Header.jsx | 487 |
| components/layout/Layout.jsx | 383 |
| components/layout/Sidebar.jsx | 1344 |
| components/layout/StatusIndicator.jsx | 15 |
| components/layout/WelcomeScreen.jsx | 3367 |
| components/okazja/OkazjaBanner.jsx | 2107 |
| components/okazja/OkazjaBanners.jsx | 1152 |
| components/workspace/MainWorkspace.jsx | 1839 |

### Komponenty i odpowiedzialność
- `App` — stan powitania, wybór domyślnego instrumentu (pierwszy READY, KANDYDAT przed OBSERWACJA, gold na końcu), panele błąd/ładowanie/witaj.
- `InstrumentPanel` — kafelki instrumentów posortowane (READY > WATCH > reszta, alfabetycznie).
- `InstrumentTile` — kafelek: trend, status, strategia, pasek zgodności %, korelacja, watch_text, błąd.
- `PriceChart` — wykres D1 (SVG).
- `MainWorkspace` — ładuje chart dla aktywnego instrumentu, przekazuje signal do PriceChart.
- `OkazjaBanners` / `OkazjaBanner` — baner okaza z jednej listy źródła prawdy.
- `HistoryTab` — tabela historii sygnałów i stats per strategia (nieimportowana, nieużywana).
- `WelcomeScreen` — ekran powitalny. `ErrorBoundary` — granica błędów Reacta. `Header` — nagłówek (tryb demo). `Layout`, `Sidebar`, `StatusIndicator` — nieimportowane (pozostałości).

### Pobieranie danych i zarządzanie stanem
`useMarketData.js`: fetch `state.json` i `chart/<symbol>.json` (`cache: 'no-store'`, cache-busting `?v=Date.now()`); tryb demo gdy `?demo=1` (ścieżki `demo/...`); `loadChart(symbol)` leniwie (przy wyborze instrumentu); `dataAgeWarning` przez `isRecentBar(lastBarDate, 4)`; błędy → status `error` z komunikatem i przyciskiem "Spróbuj ponownie". Stan trzymany wyłącznie w pamięci komponentu (brak Redux/Context). Frontend NIE liczy kapitału (kapitał i ryzyko w localStorage, użytkownik podaje).

### Implementacja wykresu
Technika: React + SVG (ręczne wyliczanie skal X/Y, brak biblioteki wykresów mimo że `lightweight-charts` w package.json jest zainstalowane — nieużywane).
Linie/elementy: świece (o,h,l,c, kolor wzrost/spadek), EMA20, SMA50, SMA200, kanał Donchiana (donchian_upper/lower, pokazywane przy toggle "Krzyże"), poziomy entry/SL/TP (linie przerywane + etykiety po prawej, tylko gdy w zakresie osi), ostatnie zamknięcie (linia + etykieta), pivoty tygodniowe (odcinki od pierwszej do ostatniej świecy tygodnia, etykiety tylko bieżący tydzień, przy >150 widocznych świec tylko bieżący), krzyże SMA50/200 (▲ złoty, ▼ śmierć).
Interakcje: kółko myszy zoom (1.15/0.87), przeciąganie pan, podwójne kliknięcie reset, przycisk "Resetuj widok", toggles (SMA50, SMA200, Krzyże, Pivot). Domyślnie ostatnie 120 świec, min. 20 widocznych.
Wydajność przy 500 świecach: **NIE USTALONO** (brak pomiarów wydajności, brak testów wydajnościowych).
### Podejście do CSS
Plik `index.css` (382 linii): zmienne CSS (m.in. `--brand-red`, `--brand-red-hover`, `--glow-red`, `--text-muted`), style komponentów (paski, bannery, wykres). Tailwind przez `postcss.config.js` (6 linii) i `tailwind.config.js` (24 linhas) — klasy utility używane w komponentach JSX.

### Rozmiar paczki (npm run build)
Brak ostrzeżeń budowania (czysty). Wyjścia:
- `dist/index.html` — 0,97 kB (gzip 0,59 kB)
- `dist/assets/index-CkAZnfH7.js` — 170,70 kB (gzip 55,67 kB)
- `dist/assets/index-XdhH9RYg.css` — 32,63 kB (gzip 7,60 kB)

### Responsywność
`max-w-[1800px] mx-auto`, `md:p-6`, kontener wykresu z `overflow: auto`. Nie znamy udokumentowanych znanych problemów — brak testów responsywnych i brak audytu (NIE USTALONO).

### Dostępność
- `role="alert"`, `aria-live="polite"` na banerach okaza i błędów.
- `aria-label` na przyciskach (np. "Resetuj widok"), `aria-pressed` na kafelkach, `aria-hidden="true"` na dekoratywnych ikonach/svg.
- Etykiety poziomów wykresu jako `<text>` z `textAnchor`.
- Nie ma pełnego audytu kontrastu ani nawigacji klawiatury (NIE USTALONO).

### Ostrzeżenia z budowania
Brak (build zakończony sukcesem, bez ostrzeżeń).

### Funkcje dłuższe niż 150 linii
`PriceChart.jsx` — 482 linii; główna funkcja komponentu `PriceChart` ma ok. 400 linii ciała (render SVG, obsługa zdarzeń, etykiety). Pozostałe funkcje < 150 linii.

### Logika duplikowana względem Pythona
1. Formatowanie cen: `utils/format.js` `formatPrice` (us500/uk100/gold/usdjpy=2, eurusd=4) vs Python `core/config.py` (decimals eurusd=5) vs `scripts/telegram_message.py` `format_price` (eurusd=4) — rozbieżność eurusd (4 vs 5).
2. Liczba lotów: `utils/lot.js` `lotsForRisk` vs `core/risk.py` `lots_for_risk` — lustrzane odbicie (zasady identyczne, zadeklarowane w komentarzu).
3. Lista okazji: `utils/opportunities.js` `computeOpportunities` vs `scripts/telegram_message.py` `build_opportunities` — identyczna reguła (READY + kompletny order_ticket, KANDYDAT przed OBSERWACJA, alfabetycznie).
## 11. TESTY

### Python (pytest)
- **86 testów, wszystkie passed** (`pytest -q`: `86 passed in 111.61s`).
- Uwaga: repo **nie zawiera `pytest.ini`/`conftest.py`/`pyproject.toml`**; testy importują `core.*`, więc wymagają ręcznie ustawionego `PYTHONPATH=.` (w innym wypadku zbieranie kończy się `ModuleNotFoundError: No module named 'core'`). CI (`daily.yml`) nie uruchamia testów w ogóle.
- Pliki i liczba testów (per `def test_`):
  - tests/test_backtest.py — 2 (test_run_backtest_end_to_end, test_simulate_gap_fill_and_sl_priority)
  - tests/test_baseline_benchmark.py — 3 (donchiana no-lookahead, benchmark entry next-open x2)
  - tests/test_crosses.py — ≥1 (test_golden_cross_detected)
  - tests/test_data_loader.py — 4 (normal frame, MultiIndex, empty frame, today candle removed)
  - tests/test_order_ticket.py — 6 (long us500, short eurusd 5 decimals, entry z sygnału, none signal, update_state z/bez order_ticket)
  - tests/test_pivots.py — 2 (weekly fib pivots example, not enough weeks)
  - tests/test_risk.py — 12 (eurusd example, rounding down, no value per point gold, no fx rate, zero risk, us500 below min lot, lot_info eurusd/gold/us500, all spec fields, fx_rate_to_account)
  - tests/test_setups.py — 13+ (pullback hit/miss x3, inside bar miss, breakout hit/miss, stop too far, rr 2.5, no lookahead, priority pullback>breakout, watch status, valid_until piątek/środa, wtorek/piątek, smoke detect all bars, smoke backtest+pipeline)
  - tests/test_state.py — 7 (atomic write, load missing, update_state structure, history idempotency, tp/sl same candle is SL, gap entry, wygaśnięcie PENDING)
  - tests/test_registry.py — 4 (registry contains expected, legacy conformity 100, s3 nr7 conformity rank, s4 no pivots zero)
  - tests/test_telegram_message.py — 3 (build_opportunities order, telegram message 3 in order, format price)
  - tests/test_format_price.py — 1 (test_format_price_rule)

### JavaScript (vitest)
- **43 testów, 9 plików, 2 nieprawidłowe** (`npm test`: `Tests 2 failed | 41 passed (43)`, `Test Files 1 failed | 8 passed (9)`, 24,14s).
- Nieprawidłowe: oba w `tests/price-format.test.js` (formatPrice w DOM: liczba non-eurusd nie ma >4 miejsc; panel zlecenia READY pokazuje ceny z 2 miejscami).
- Pliki: app.test.js, chart-rules.test.js, chart.test.js, demo.test.js, format-watch.test.js, format.test.js, lot.test.js, price-format.test.js, welcome.test.js.

### Moduły/komponenty bez żadnych testów
- Python: `core/backtest_report.py` (brak testów), `core/pipeline.py` (brak dedykowanego pliku testowego), `core/live_strategies.py` (brak), `core/strategy_backtest.py` (brak dedykowanego; backtest pokrywane end-to-end w test_backtest.py), `core/config.py` (brak dedykowanego). Częściowo pokryte: `core/indicators.py` (test_crosses, test_pivots), `core/strategy_registry.py` (test_rejestru).
- Frontend (brak dedykowanych testów komponentów): HistoryTab, InstrumentTile, InstrumentPanel, OkazjaBanner, OkazjaBanners, PriceChart (częściowo przez chart.test.js/App), MainWorkspace, Layout, Sidebar, WelcomeScreen, ErrorBoundary, Header.
## 12. DŁUG TECHNICZNY — 20 najpoważniejszych problemów (plik i linia)

1. `core/pipeline.py:141` — `except Exception` w `_load_strategy_map`: ciche fallback do `{}` (brak logu, brak sygnału o braku strategii).
2. `core/pipeline.py:190` — `except Exception as exc` w `run`: połyka wyjątek per instrument (ustawia DATA_ERROR + komunikat w `error`, częściowo widoczne).
3. `core/state.py:116` — `except Exception` w `_find_bar_index`: zwraca `None` cicho (brak sygnału o braku danych dla symbolu w Historii).
4. `core/data_loader.py:141` — `except Exception` w `fetch_d1` (odczyt cache): ciche `pass`, fall-through do pobrania.
5. `core/data_loader.py:190` — `except Exception` w `fetch_d1` (zapis cache): ciche `pass`.
6. `run_daily.py:64` — `except Exception` w `_build_chart`: zwraca `None`, błąd wykresu niewidoczny w konsoli.
7. `frontend-react/src/utils/format.js:3-9` — `PRICE_DECIMALS` eurusd=4, rozbieżne z `core/config.py` (decimals eurusd=5) i frontend `config.js` (5).
8. `frontend-react/src/utils/format.js:46-50` — kruche regex parsowanie `watch_text` z backendu (usuwa "(odległość ...)"), formatowanie liczb token po tokenie.
9. `core/live_strategies.py:212-215` — `_STRATEGY_REGISTRY` nie zawiera `S4` mimo że `strategy_map.json` wymienia S4 jako `live` dla każdego instrumentu (S4 nie daje sygnału na żywo).
10. Brak walidacji schematu `state.json` (brak pliku/linii — ogólne, cały pipeline; opublikowany state bez `opportunities` mimo CONTRACT.md).
11. `.github/workflows/daily.yml` — brak jakiegokolwiek alertu przy niepowodzeniu workflow ani przy nieświeżych danych.
12. `.github/workflows/daily.yml` — brak kroku testów (`pytest`/`vitest`) przed buildem/publikacją.
13. Brak `pytest.ini`/`conftest.py`/`pyproject.toml` — testy Python wymagają ręcznie `PYTHONPATH=.` (import `core`).
14. `core/backtest_report.py` — samodzielny skrypt, nigdzie nie importowany (martwy kod, 777 linii).
15. `frontend-react/src/utils/lot.js` — nieimportowane w aplikacji (lustrzane odbicie `core/risk.py`, nieużywane).
16. `components/history/HistoryTab.jsx`, `components/layout/Layout.jsx`, `components/layout/Sidebar.jsx` — nieimportowane (pozostałości po usuniętych zakładkach).
17. `scripts/check_live_vs_backtest.py`, `diag_setups.py`, `evaluate_strategy.py`, `run_strategy_research.py`, `run_strategy_research_round2.py` — jednorazowe skrypty badawcze/diagnostyczne, nieintegrowane z potokiem.
18. Nadużycia `print` w `run_daily.py` (wypisywanie wyników do konsoli, brak logowania strukturalnego).
19. `tests/chart.test.js`, `tests/price-format.test.js` w katalogu root — pozostałość, nie uruchamiane przez vitest, różne od plików w `frontend-react/tests/`.
20. Brak obsługi świąt i rollover 22:00 UTC dla FX (tylko sobota/niedziela w `valid_until`; `core/setups.py:86-98`, `core/strategy_registry.py:211-218`).

Dodatkowe (poza Top 20): `TODO|FIXME|HACK` — nie stwierdzono (skan zwrócił 0 trafień); magiczne liczby: `VALID_BARS=3`, `TIME_EXIT_BARS=20`, `RR=2.5`, `COST_R=0.05`, `SL_MIN/MAX_ATR=1.0/3.0`, `ENTRY_BUFFER_ATR=0.1`, `MAX_DATA_AGE_DAYS=4` (wszystkie w `core/config.py`); mieszanie języków — nazwy funkcji po angielsku, komunikaty i opisy setupów po polsku (np. `reason`, `watch_text`, nazwy testów `test_wygasniecie_pending`, komunikaty UI po polsku).
## 13. OGRANICZENIA PRODUKTU (fakty wynikające z kodu i konfiguracji)

- System **nie wie o spreadach i swapach XTB** — koszt transakcji to stały 0.05R (tylko w backtestcie/historii); swap pominięty (per docs/STRATEGY_RESEARCH.md, STRATEGY_EVAL_S4.md).
- **Nie uwzględnia kalendarza wydarzeń makro** — brak jakiegokolwiek źródła danych makroekonomicznych w kodzie.
- **Nie zna godzin handlu CFD** — dane D1 dzienne z yfinance, bez rozróżnienia sesji handlowych XTB.
- **Różnice Yahoo vs XTB** — ceny bazują na yfinance (tylko orientacyjne względem CFD XTB, per CONTRACT.md); spec instrumentów (value_per_point, min_lot) z xStation 2026-12-06, ale ceny z Yahoo.
- **Nie liczy rozmiaru pozycji** — kapitał użytkownika nie trafia do state.json ani repozytorium; loty liczona w przeglądarce (localStorage) lub `core/risk.lots_for_risk` na ryzyko podane przez użytkownika.
- **Korelacje między sygnałami** tylko informacyjne (`correlation_warning` w state.json), nie blokują otwarcia pozycji.
- **Brak ryzyka portfelowego** — reguła jednej pozycji na instrument, brak limitu równoczesnych pozycji, brak kapitału w stanie.
- **Brak alertów** — jedyny mechanizm ostrzegania to warning baneru frontendu (>4 dni, MAX_DATA_AGE_DAYS=4), widziany tylko przez użytkownika strony.

## BRAKUJĄCE INFORMACJE

- Dokładne numery linii potencjalnego lookahead w `core/backtest.py` — pliku nie odczytano w tej sesji (tylko `core/strategy_backtest.py`).
- Przyczyna niepowodzeń jobów `analyze` w GitHub Actions — pobranie logów zwróciło 403 (wymagany token GitHub, brak w środowisku); znane tylko nazwy jobów i czasy trwania.
- Pełna zawartość `requirements.txt` (4 linie, nie odczytano szczegółów) — znane tylko kluczowe pakiety z `pip freeze`.
- Dokładne wartości `stats` w `history/signals.json` (znane tylko: 7 sygnałów, 6 PENDING, 1 TIME_EXIT, `by_strategy` 1 wpis).
- Czy lokalny `output/state.json` zawiera pole `opportunities` (telegram `--dry-run` pokazał "Brak okazji" — nie wiadomo czy brak pola, czy brak instrumentu READY).
- Wydajność frontendu przy 500 świecach — nie mierzona, brak testów wydajnościowych.
- Pełny audyt dostępności (kontrast, nawigacja klawiatura) — nie przeprowadzono.
