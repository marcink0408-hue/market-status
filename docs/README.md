# Market Status – Skaner EMA 9 / 107 / 200

Minimalistyczny skaner przecięć średnich EMA dla 11 instrumentów, działający na GitHub Pages.

## Struktura projektu

```
market-status-clean/
├── backend/                 # Backend Python (obliczenia EMA, detekcja przecięć)
│   ├── __init__.py
│   ├── config.py            # Konfiguracja instrumentów i symboli Yahoo Finance
│   ├── indicators.py        # Obliczanie EMA i detekcja przecięć
│   ├── scanner.py           # Pobieranie danych, analiza instrumentów
│   └── generate.py          # Punkt wejścia – generuje pliki JSON
├── frontend/                # Frontend statyczny (HTML/JS/CSS) publikowany na GitHub Pages
│   ├── index.html
│   ├── app.js
│   └── style.css
├── .github/workflows/
│   └── update.yml           # GitHub Actions: auto-aktualizacja Mon–Fri + deploy Pages
├── docs/
│   └── README.md            # Niniejsza dokumentacja
├── requirements.txt         # Zależności Python: yfinance, pandas, numpy
└── .gitignore
```

## Instrumenty (11)

| # | Instrument | Grupa | Symbol Yahoo Finance |
|---|------------|-------|----------------------|
| 1 | US500 | Indeksy | ^GSPC |
| 2 | EU50 | Indeksy | ^STOXX50E |
| 3 | UK100 | Indeksy | ^FTSE |
| 4 | GOLD | Surowce | GC=F |
| 5 | SILVER | Surowce | SI=F |
| 6 | COPPER | Surowce | HG=F |
| 7 | EURPLN | Waluty | EURPLN=X |
| 8 | EURUSD | Waluty | EURUSD=X |
| 9 | USDPLN | Waluty | USDPLN=X |
| 10 | USDJPY | Waluty | USDJPY=X |
| 11 | BITCOIN | Kryptowaluty | BTC-USD |

Symbole pochodzą z istniejącego rejestru projektu (`src/market_status/data/registry.py` oraz `output/state.json`).

## Źródło danych

Jedynym dostawcą danych jest Yahoo Finance (biblioteka `yfinance`).

Pobierane interwały:
- **D1** – świece dzienne (`interval="1d"`)
- **W1** – świece tygodniowe (`interval="1wk"`)
- **MN1** – świece miesięczne (`interval="1mo"`)

Dla każdego instrumentu pobierana jest maksymalna dostępna historia (`period="max"`).
Obliczenia wykonuje się na cenach zamknięcia (`Close`).

Statusy danych:
- **AKTUALNE** – dane pobrane, wystarczająca historia (≥ 200 świec do EMA 200)
- **ZA MAŁO HISTORII** – za mało świec do EMA 200
- **BRAK DANYCH** – nie zwrócono żadnych danych
- **BŁĄD POBIERANIA** – błąd podczas pobierania z Yahoo Finance

## Logika EMA

Obliczane średnie wykładnicze: **EMA 9**, **EMA 107**, **EMA 200**.

### Pierwszy sygnał: EMA 9 / EMA 107
- **LONG** – EMA 9 przecina EMA 107 od dołu do góry (poprzednia świeca: EMA9 ≤ EMA107, bieżąca: EMA9 > EMA107)
- **SHORT** – EMA 9 przecina EMA 107 od góry do dołu (poprzednia świeca: EMA9 ≥ EMA107, bieżąca: EMA9 < EMA107)

### Drugi sygnał: EMA 9 / EMA 200
- **LONG** – EMA 9 przecina EMA 200 od dołu do góry
- **SHORT** – EMA 9 przecina EMA 200 od góry do dołu

Zasady:
- Sygnał wynika wyłącznie z rzeczywistego przecięcia na kolejnych zamkniętych świecach.
- Samego położenia średnich (jedna powyżej/drugiej poniżej) nie traktuje się jako sygnału.
- Przecięcia EMA 9/107 i EMA 9/200 liczone są niezależnie.
- Brak przecięcia = brak nowego sygnału (światło szare).
- Stan światła utrzymuje się do wystąpienia przecięcia w przeciwnym kierunku.

## Światełka sygnałowe

Każdy instrument ma dwa niezależne światła:

**EMA 9 / 107** – zielone (LONG), czerwone (SHORT), szare (brak sygnału/brak danych)
**EMA 9 / 200** – zielone (LONG), czerwone (SHORT), szare (brak sygnału/brak danych)

Światła są niezależne – mogą mieć różne kolory, co jest poprawną sytuacją.

## Kontrakt JSON

Dane publikowane jako pliki JSON (`frontend/data/D1.json`, `W1.json`, `MN1.json`):

```json
{
  "interval": "D1",
  "generated_at": "2026-12-17T...",
  "instruments": [
    {
      "symbol": "us500",
      "name": "US500",
      "group": "INDEKSY",
      "provider_symbol": "^GSPC",
      "last_close": 6974.08,
      "last_close_date": "2026-12-16",
      "data_status": "AKTUALNE",
      "ema_9": 6950.12,
      "ema_107": 6920.45,
      "ema_200": 6800.30,
      "crossover_9_107": {
        "direction": "LONG",
        "date": "2026-12-10",
        "ema_fast": 6940.50,
        "ema_slow": 6935.20,
        "close": 6950.12
      },
      "crossover_9_200": null
    }
  ]
}
```

## Automatyczna aktualizacja

Workflow `.github/workflows/update.yml`:

- Uruchamiany automatycznie po każdym pushu na gałąź `market-status-clean`.
- Można uruchomić ręcznie przez zakładkę Actions w GitHubie (`workflow_dispatch`).
- Pobiera dane z Yahoo Finance, oblicza EMA i przecięcia, generuje pliki JSON.
- Wdraża frontend na GitHub Pages pod ścieżką `/market-status/` w środowisku `github-pages`.

Gałąź publikująca: `market-status-clean`.

## Lokalne uruchomienie backendu

```bash
pip install -r requirements.txt
python -m backend.generate
```

Wygeneruje pliki `frontend/data/D1.json`, `W1.json`, `MN1.json` oraz `data/` (dla GitHub Pages).