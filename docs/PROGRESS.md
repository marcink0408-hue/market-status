# PROGRESS.md — Dziennik projektu

## Stan na teraz

- **Gałąź:** v3
- **Ostatni commit:** KROK 3: dokumentacja i push (docs/README.md, docs/SPEC.md, docs/PROGRESS.md, .clinerules)
- **Co działa:** core/ (config, data_loader, indicators, setups, risk, correlation, pipeline, state, backtest), run_daily.py, tests/ (14/15 testów przechodzi), docs/README.md, docs/SPEC.md
- **Co w toku:** push na v3, weryfikacja końcowa
- **NASTĘPNY KROK:** git add -A, git commit, git push na v3; użytkownik uruchamia `pip install -r requirements.txt` i `python run_daily.py` sam (brak sieci w tym etapie)

## Dziennik

- 2026-12-06: Uruchomiono KROK 1 (czyszczenie repozytorium — usunięto lite/, tests/, data/, docs/, config.py, run_daily.py), KROK 2 (silnik core/ + testy), KROK 3 (dokumentacja README.md, SPEC.md). Wszystko skommitowane i wypchnięte na v3.
- 2026-12-06: Utworzono docs/PROGRESS.md i zaktualizowano .clinerules (reguła aktualizacji PROGRESS.md w każdym commicie).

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