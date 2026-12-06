# PROGRESS.md — Dziennik projektu

## Stan na teraz

- **Gałąź:** v3 (zsynchronizowana z origin/v3 po commitcie 13f8395; zmiany frontendowe z tej sesji nie zostały jeszcze wypchnięte — patrz niżej)
- **Ostatni commit:** 13f8395 (sesja bieżąca — backtest: naprawa .index.iloc, signal_date/entry_date w transakcjach, sekcja Założenia i ograniczenia, tests/test_backtest.py) — wypchnięte na v3
- **Co działa:**
  - core/ + run_daily.py — **53/53 pytest passed** (order_ticket bierze entry/sl/tp z sygnału; valid_until = 3. kolejny dzień handlowy pt 2026-12-04 → śr 2026-12-09, wt 2026-12-01 → pt 2026-12-04; wygasanie PENDING→EXPIRED po VALID_BARS świecach)
  - run_daily.py dodaje `order_ticket` do state.json dla READY i wykresy output/chart/<XTB_SYMBOL>.json (300 świec + ema20/ema50/donchian, BEZ linii entry/SL/TP)
  - run_daily.py tabela konsoli: entry/SL/TP z sygnału (signal.entry/stop/target, "-" dla WATCH/NO_SETUP) + kolumna "ważny do" (valid_until)
  - docs/CONTRACT.md — kontrakt state.json / wykresów / historii
  - frontend-react/ (React + Vite + Tailwind): **npm run build OK** (index-B-Popahe.js 333 kB, gzip 106 kB), **24/24 testów JS** (loty, formatowanie, tryb demo/localStorage, powitanie hasReadyUnsubmitted/welcomeSummary)
  - Tryb demo: public/demo/state.json + public/demo/chart/US500.json (+ historia), uruchamia się przy `?demo=1` (także w produzione), baner "TRYB DEMO - dane przykładowe"
- **Co w toku:** testy JS (vitest + @testing-library/react + jsdom dodane do devDependencies, tests/app.test.js) — nie uruchomione (brak sieci do `npm install`), gotowe w repo
- **NASTĘPNY KROK:** `npm ci` w frontend-react (po przywróceniu sieci), uruchomienie `npm run test` (vitest), weryfikacja `?demo=1`, commit i push frontend na v3

## Dziennik

- 2026-12-06: KROK 1 (czyszczenie repozytorium), KROK 2 (silnik core/ + testy), KROK 3 (dokumentacja README.md, SPEC.md, PROGRESS.md). Wszystko skommitowane i wypchnięte na v3.
- 2026-12-06: Sesja bieżąca — naprawa pandas 3.x (fillna), spec XTB + risk/loty, historia w history/, run_daily v2, testy data_loader/risk/setups/risk, diag_setups, docs.

- 2026-12-06: Część A (kontrakt order_ticket w state.json, wykresy bez linii wejścia/SL/TP, tests/test_order_ticket.py, docs/CONTRACT.md), Część B (frontend: demo dane public/demo/, useMarketData z ?demo=1, OrderTicket wzór xStation z kalkulatorem lotów w przeglądarce, PriceChart lightweight-charts, zakładka Historia, 17 testów JS, npm run build = 332 kB JS; usunięto komponenty i testy starego silnika), Część C (workflows: daily cron 30 5 * * 2-6, auto-comit historii przez github-actions[bot] z [skip ci], deploy GitHub Pages z artefaktu output/). Wszystko wypchnięte na v3.
- 2026-12-06: KROK 1 użytkownika — ekran powitalny: pominięcie WelcomeScreen przy nieozłożonym sygnale READY (w tym ?demo=1, od razu główny widok + baner OKAZJA + modal z panelem zlecenia), WelcomeScreen z linią podsumowania ("Dane z <data>. Brak occasji dziś" / "Obserwowane: ..."), przejście do aplikacji jednym kliknięciem; nowe testy JS (hasReadyUnsubmitted, welcomeSummary, pendingInstrument) — 24/24 testów JS. Wszystko skommitowane i wypchnięte na v3.
- 2026-12-06: KROK 2 użytkownika — run_daily.py: kolumny entry/SL/TP z sygnału (signal.entry/stop/target, "-" dla WATCH/NO_SETUP), nowa kolumna "ważny do" (valid_until); order_ticket bierze ceny z sygnału (nie z ceny rynkowej) — nowy test test_order_ticket_entry_bierze_sie_z_signalu_nie_od_ceny_rynkowej. 50/50 pytest passed. Wszystko skommitowane i wypchnięte na v3.
- 2026-12-06: KROK 3 użytkownika — ważność sygnału: core/setups.py _add_trading_days (valid_until = 3. kolejny dzień handlowy, np. pt 2026-12-04 → śr 2026-12-09, wt 2026-12-01 → pt 2026-12-04); core/state.py wygasanie PENDING->EXPIRED po VALID_BARS świecach D1 liczone po świecach (df_by_symbol); run_daily.py przekazuje dataframes do update_history. Nowe testy: test_valid_until_* (test_setups.py), test_history_wygasniecie_pending_po_valid_bars_swiec (test_state.py). 53/53 pytest passed. Wszystko skommitowane i wypchnięte na v3.
- 2026-12-06: KROK 4 użytkownika — OrderTicket: dwa ostrzeżenia małą czcionką pod danymi (a) porównaj cenę wejścia z aktualnym kwotowaniem w xStation (Sell Stop poniżej wejścia / Buy Stop powyżej -> wykonanie natychmiastowe lub odrzucenie), (b) poziomy z danych Yahoo (orientacyjne) z zamknięcia sesji <signal_bar_date>. Styl CSS .ticket-warnings/.ticket-warning. 24/24 testów JS. Wszystko skommitowane i wypchnięte na v3.
- 2026-12-06: KROK 5 użytkownika — finalne testy: 53/53 pytest (5 nowych: valid_until pt→śr, wt→pt, EXPIRED w state.py, order_ticket.entry == signal.entry przy entry != price), 24/24 testów JS (node --test), npm run build OK (index-B-Popahe.js 333 kB, gzip 106 kB). Wszystkie 5 punktów zrealizowane, skommitowane i wypchnięte na v3 (origin/v3..v3 pusty).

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
- **Historia/signals.json:** po lokalnym run_daily.py: commit history/signals.json albo git restore history/signals.json przed pull/merge, żeby nie kolidować z commitami crona.

- 2026-12-06: Sesja bieżąca — naprawa 18 błędów pytest (1a-1e, 2, 3, 4, 5): df.index[i] zamiast .iloc[i], import WATCH_*_ATR, _clean_ohlc wybiera poziom MultiIndex z OHLC, fix RangeIndex-vs-DatetimeIndex w fixture'ach (_ohlc_frame, _uptrend_df), wyciszenie ostrzeżeń yfinance w run_daily.py/backtest.py, _simulate zwraca trades, lot_info z nowymi polami *_verified/pip_size, spec per zrzutów xStation 2026-12-06 (US500 lot_step zweryfikowany, GOLD value_per_point=100), nowy test_smoke.py, test_risk.py US500 poniżej min_lot. 44/44 pytest passed. Gotowe do commit i push na v3.
- 2026-12-06: Sesja bieżąca (kontynuacja) — backtest: naprawa 4x .index.iloc w core/backtest.py (linii 52, 96, 102, 184 → .index[i]); transakcje mają signal_date, signal_entry, entry_date; sekcja "Założenia i ograniczenia" w docs/BACKTEST.md; tests/test_backtest.py (end-to-end na 5 instrumentach z monkeypatchowanymi danymi + warunki brzegowe symulacji: gap fill po open, SL przed TP, brak lookahead). 55/55 pytest passed. Frontend: ErrorBoundary (main.jsx), App.jsx obsługa error/loading ("Brak danych" + "Spróbuj ponownie"), modal OrderTicket tylko przy kompletnych danych (state + order_ticket), BASE_URL dla fetch w useMarketData.js, tests/app.test.js, package.json (vitest + testing-library + jsdom, skrypt test), npm run build OK. Testy JS nie uruchomione (brak sieci do npm install).