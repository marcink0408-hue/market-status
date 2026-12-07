# README — Skaner End-of-Day D1

## Czym jest projekt

Skaner End-of-Day D1 dla swing tradera XTB. Generuje sygnały wejścia (zlecenia oczekujące)
dla 5 instrumentów: US500, UK100, EURUSD, USDJPY, GOLD. Interwał D1, filtr trendu EMA20/EMA50,
setupy: Pullback do EMA20, Inside Bar, wybicie Donchiana 20. RR 2.5, ważność sygnału 3 świece D1.

## Struktura

- `core/` — silnik Pythona (config, data_loader, indicators, setups, risk, correlation, pipeline, state, backtest)
- `run_daily.py` — dzienne generowanie `output/state.json` i wykresów `output/chart/`
- `core/backtest.py` — jednorazowy raport backtestu (`docs/BACKTEST.md`)
- `tests/` — testy pytest (test_setups.py, test_state.py)
- `frontend-react/` — frontend React + Vite + Tailwind (tylko wyświetla dane)
- `.github/workflows/` — GitHub Actions (generowanie danych)

## Jak uruchomić — nowy komputer

```bash
git clone <repo>
git checkout v3
pip install -r requirements.txt
python run_daily.py              # wygeneruje output/state.json i output/chart/<XTB_SYMBOL>.json
pytest                           # uruchamia testy Pythona (core/)
cd frontend-react
npm ci                           # lub npm install
npm run dev                      # uruchamia frontend (Vite)
# otworzyć http://localhost:5173/market-status/?demo=1  — tryb demo z danymi przykładowymi
```

Dla trybu demo (bez sieci, bez prawdziwego sygnału): `/?demo=1` ładuje
`frontend-react/public/demo/state.json` i `public/demo/chart/US500.json`,
pokazuje baner "TRYB DEMO - dane przykładowe" oraz modal z panelem zlecenia
US500 (SELL, setup PULLBACK). Przycisk "WEJDŹ W POZYCJĘ" otwiera xStation w
nowej karcie (adres `XSTATION_URL` w `core/config.py`, do potwierdzenia przez
użytkownika). Strona nie ma dostępu do konta XTB — nie składa zlecenia.

```bash
python -m core.backtest --years 10  # raport backtestu (wymaga danych yfinance)
```

## Struktura

- `core/` — silnik Pythona (config, data_loader, indicators, setups, risk, correlation, pipeline, state, backtest)
- `run_daily.py` — dzienne generowanie `output/state.json` (z `order_ticket` dla READY) i wykresów `output/chart/`
- `core/backtest.py` — jednorazowy raport backtestu (`docs/BACKTEST.md`)
- `tests/` — testy pytest
- `frontend-react/` — React + Vite + Tailwind (tylko wyświetla dane; `npm run dev`, `npm run build`, `npm test`)
- `scripts/make_demo_data.js` — generator danych demo
- `.github/workflows/` — GitHub Actions: `daily.yml` (cron), `deploy.yml` (GitHub Pages)

## Tagi archiwalne

`archive-main-2026-12-05`, `archive-lite-2026-12-05`, `archive-v2-2026-12-06` — stare wersje, nie modyfikować.

## Zasada pracy na 3 komputerach

Na początku sesji: `git pull`. Na końcu: commit i `git push` na gałęzi `v3`. Nigdy nie commituj na `main` bez zgody.

## Dodanie nowej pary instrument + strategia do `live`

1. Otwórz `core/strategy_map.json`.
2. Dodaj/wpisz dla instrumentu klucz `live` jako listę obiektów, np.:
   ```json
   "eurusd": {
     "strategy": null,
     "holdout": null,
     "live": [
       {"strategy": "S2", "status": "KANDYDAT"}
     ]
   }
   ```
3. Dodaj funkcję detekcji w rejestrze w `core/live_strategies.py` (słownik `_STRATEGY_REGISTRY`) pod nazwą używaną w mapie, np. `"S2": _detect_s2`. Funkcja `detect_live(strategy_name, df, cfg)` musi zwracać ten sam typ sygnału (dict) co używa pipeline — pola zgodne z `asdict(setups.Signal)`.
4. Pipeline uruchomi automatycznie wszystkie strategie z mapy `live` dla danego instrumentu i doda pola `strategy`, `evidence_status`, `valid_bars`, `time_exit_bars`, `rr` do sygnału i `order_ticket`.
5. Jeśli klucz `live` brakuje lub plik jest nieczytelny, pipeline działa jak dotąd (legacy_setups dla wszystkich instrumentów, status OBSERWACJA).