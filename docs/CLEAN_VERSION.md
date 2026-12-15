# Market Status — wersja clean (gałąź `market-status-clean`)

Niezależna, czysta przebudowa aplikacji skanera EOD D1. Punktem wyjścia była gałąź `rebuild` (traktowana wyłącznie jako źródło kodu, komponentów i logiki wartego zachowania). Gałęzie `main`, `v3` i `rebuild` pozostają niezmienione.

## 1. Główna decyzja architektoniczna

Całkowicie nowa, uporządkowana wersja Market Status z czytelnym podziałem odpowiedzialności. Nie przenoszono błędów, zbędnych warstw ani niepotrzebnych zależności.

## 2. Strategia — tylko jedna

Pozostała wyłącznie jedna strategia:

**ICHI + EMA65 + SUPERTREND** (`ichi_supertrend`)

- Ichimoku: 9/26/52/26
- SuperTrend: ATR 17 × 4
- EMA 65
- osiem etapów rozwoju setupu (0 BRAK POTWIERDZONEGO TRENDU … 7 SETUP UNIEWAŻNIONY)
- warunki rozpoznawania trendu, cofnięcia/retestu, przygotowania setupu, gotowości, aktywacji, unieważnienia

Nie dodano pozostałych trzech strategii (trend_pullback_ema, breakout_donchian, pattern_inside_bar). Nie tworzy się fikcyjnych sygnałów — brak spełnionych warunków oznacza brak okazji.

## 3. Dane rynkowe

Jedynym dostawcą danych jest Yahoo Finance (yfinance). Brak płatnych dostawców, brak API XTB, brak alternatywnych providerów. Obsługa:
- pobierania i normalizacji OHLC,
- walidacji jakości i wykrywania braków/nieaktualnych danych,
- interwałów D1, H4, H1,
- rozróżnienia braku danych od braku sygnału.

## 4. Podział odpowiedzialności (moduły)

Wszystko w pakiecie `src/market_status/`:

- `contracts.py` — centralne kontrakty Pydantic (frozen, jedno źródło prawdy)
- `data/` — rejestr instrumentów, YahooFinanceProvider, normalizacja OHLC, walidacja, jakość
- `market/` — kontekst D1, struktura H4, zmienność, poziomy, analiza wielointerwałowa
- `indicators/` — EMA65, Ichimoku, ATR, SuperTrend (przyczynowe, bez lookahead)
- `strategies/` — wyłącznie `ichi_supertrend` + interfejs i rejestr
- `engine/` — MarketEngine, koordynacja analizy, agregacja wyników, raport przebiegu
- `signals/` — tworzenie, aktualizacja, unieważnianie i historia sygnałów (cykl życia)
- `research/` — klasy jakości dowodów, walk-forward, out-of-sample, holdout, multiple testing
- `backtesting/` — testy historyczne, walidacja poza próbą
- `reporting/` — dane dla frontendu (kontrakt publikacji JSON)
- `integrations/` — punkty integracji na przyszłość (np. Telegram — opcjonalne, nie blokujące)
- `ops/` — uruchamianie pipeline'u, konfiguracja, świeżość, publikacja, monitoring

## 5. Frontend

- React + Vite + Tailwind, wykresy `lightweight-charts`
- **Brak ekranu startowego** — po otwarciu aplikacji od razu panel Market Status
- Zachowana wizualna kopia ekranu startowego (`WelcomeScreen.jsx`) jako izolowany komponent: nieimportowany, nie podpięty pod routing, nie łączony z logiką strategii
- Wykres dostępny wyłącznie w szczegółach instrumentu (nie na głównym ekranie)
- Brak składania zleceń, brak połączenia z rachunkiem XTB, brak automatycznego handlu

## 6. Publikacja i GitHub Actions

- Workflow `.github/workflows/deploy-clean.yml` uruchamia pipeline na gałęzi `market-status-clean`
- Publikacja GitHub Pages przygotowana do niezależnego builda; produkcyjne wdrożenie dopiero po osobnej decyzji użytkownika
- Nie nadpisuje publikacji `main` / `v3` / `rebuild`

## 7. Ochrona danych i plików lokalnych

Chronione: `frontend-react/src/components/okazja/OrderModal.jsx`,
`frontend-react/src/components/okazja/OrderTicket.jsx`,
`frontend-react/src/components/okazja/OkazjaBanner.jsx`,
`frontend-react/src/components/okazja/OkazjaBanners.jsx` — nie nadpisywane, nie usuwane.

Zachowane lokalnie: dane Yahoo Finance, `output/chart/`, `.env`, cache, `.venv`, `node_modules`, `drzewo.txt`, `grafik-temp/`.
