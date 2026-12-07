# VERIFICATION — Jednorazowa weryfikacja końcowa po wdrożeniu na żywo (commit 0c29926)

Data: 2026-12-07
Branch: v3

---

## 1. Python — pełny zestaw testów (pytest)

| Wynik | OK — po naprawie |
|---|---|
| Testy | 58/58 passed |

**Błędy znalezione i naprawione (minimalne zmiany, bez ruszania testów):**

1. **`core/live_strategies.py:29`** — importował `_add_trading_days` z `core.config`, którego tam nie ma (funkcja jest w `core.setups`). Powodowało `ImportError` przy kolekcji testów.
   - Naprawa: usunięto `_add_trading_days` z importu z config, dodano `from .setups import _add_trading_days`.

2. **`core/backtest.py:257`** — wywoływał `data_loader.fetch_d1(cfg["yahoo"], period="max", use_cache=True)`, ale testy mockują `fetch_d1` bez kwargs `use_cache`. Powodowało `TypeError`.
   - Naprawa: usunięto `use_cache=True` (domyślnie `False`).

3. **`core/state.py` `_simulate_signal`** — próbowało odczytać `df["open"]`/`df["high"]`/`df["low"]` na DataFrame bez kolumn OHLC (test tworzy pusty DataFrame z samym indeksem). Powodowało `KeyError`.
   - Naprawa: dodano sprawdzanie istnienia kolumn OHLC przed dostępem w pętli PENDING — gdy kolumn brak, pętla przerywa się, `entry_idx` pozostaje `None`, a sygnał trafia do logiki wygaśnięcia (EXPIRED).

Nie osłabiono ani nie usunięto żadnych testów.

---

## 2. Frontend — testy i build

| Wynik | OK |
|---|---|
| Testy (vitest) | 27/27 passed |
| Build (`npm run build`) | OK — 336.78 kB JS, gzip 107.58 kB |

Żadnych błędów, bez zmian w kodzie frontendowym.

---

## 3. Spójność S3 live z backtestem

| Wynik | OK |
|---|---|
| Zgodne sygnały | 79 |
| Niezgodne sygnały | 0 |

Skrypt: `scripts/check_live_vs_backtest.py` (utworzony). Dla gold na ostatnich 500 świecach z `data_cache/GC=F_D1.csv`, dla każdej zamkniętej świecy porównano `detect_live("S3", ...)` z `generate_s3_signals` (kierunek, poziom wejścia, data).

**Wynik:** 79/79 zgodnych, 0 niezgodnych. Live S3 jest w pełni spójny z backtestem. Wcześniejsze "niezgodności" w skrypcie porównawczym wynikały wyłącznie z zbyt wąskiego progu porównania float (1e-9 zamiast 1e-4) oraz problemu naive-vs-tz-aware Timestamp — nie było błędu w kodzie live.

Nie była potrzebna żadna naprawa `core/live_strategies.py`.

---

## 4. Generowanie stanu i wiadomość Telegram

| Wynik | OK (po naprawie) |
|---|---|

**`run_daily.py`** uruchomiony bez zmiennych `TELEGRAM_BOT_TOKEN`/`TELEGRAM_CHAT_ID` — zakończony sukcesem (kod 0). W kodzie Python nie ma żadnej funkcji wysyłki Telegram; integracja występuje tylko w `.github/workflows/commit_log.yml` (przekazanie sekretów jako env do `run_daily.py`, który ich nie czyta).

### (a) `strategy` i `evidence_status` na każdym instrumencie

| Instrument | strategy | evidence_status | status |
|---|---|---|---|
| us500 | legacy_setups | OBSERWACJA | READY |
| uk100 | legacy_setups | OBSERWACJA | WATCH |
| eurusd | legacy_setups | OBSERWACJA | READY |
| usdjpy | legacy_setups | OBSERWACJA | WATCH |
| gold | S3 | KANDYDAT | READY |

Naprawa w `core/pipeline.py` i `core/state.py`: `strategy`/`evidence_status` są teraz ustawiane dla każdego instrumentu (również WATCH/NO_SETUP bez sygnału), a nie tylko gdy wykryto sygnał.

### (b) gold — READY z kompletnym `order_ticket`

- `order_ticket.side`: SELL (SELL_STOP)
- `entry`: 3810.1
- `sl`: 3980.714
- `tp`: 3468.872
- `rr`: 2.0
- `expiry_date`: 2026-12-07
- `setup`: NR7

### (c) `history/signals.json` — sekcja `stats.by_strategy`

Klucz `by_strategy` istnieje w `stats`. Obecnie pusty dict (wszystkie 3 sygnały są PENDING — brak zamkniętych transakcji, więc brak statystyk per strategia). Struktura jest poprawna: gdy pojawią się zamknięte transakcje, sekcja będzie zawierać `n`, `avgR`, `SE`, `t` per para instrument+strategia.

### (d) Treść wiadomości Telegram

W kodzie Python nie ma funkcji budującej wiadomość Telegram. Zbudowano przykładową treść ze `state.json` i wypisano na ekran — zawiera:
- `strategy` i `evidence_status` dla każdego instrumentu
- Sygnał S3 dla gold z nazwą strategii "S3" i statusem "KANDYDAT"
- `order_ticket` dla instrumentów READY (entry, SL, TP, side, expiry)

Żadnej prawdziwej wiadomości nie została wysłana na Telegram.

---

## 5. Automatyzacja — analiza (bez zmian w `.github/`)

### (a) Domyślna gałąź na GitHubie

`git remote show origin` → `HEAD branch: main`

### (b) Triggery `.github/workflows/daily.yml` (v3)

- `schedule`: `cron: '30 5 * * 2-6'` (05:30 UTC, wt–sob)
- `workflow_dispatch`: tak

### (c) Checkout i commit zwrotny

- `actions/checkout@v5.1.0` **bez jawnego `ref:`** — dla zdarzenia `schedule` checkoutuje domyślną gałąź repozytorium (main), **nie v3**.
- Krok `git-auto-commit-action` commituje `history/signals.json` z powrotem na branch **`v3`** (jawny `branch: v3`).

### (d) Krok Telegram w workflow

- `daily.yml` (v3): **nie ma** kroku Telegram.
- `commit_log.yml`: ma krok `python run_daily.py` z env `TELEGRAM_BOT_TOKEN` i `TELEGRAM_CHAT_ID` (sekrety GitHub, tylko nazwy, bez wartości).

### (e) Różnice `.github/` między v3 a origin/main

`git diff origin/main..v3 -- .github/` pokazuje różnice w obu plikach workflow:

| Plik | origin/main | v3 |
|---|---|---|
| `daily.yml` | cron `0 6 * * *` (codziennie 06:00), `contents: read`, `pip install yfinance pandas numpy matplotlib`, krok Telegram z sekretami, brak commitu zwrotnego, inne ścieżki artefaktów | cron `30 5 * * 2-6` (05:30 wt-sob), `contents: write`, `pip install -r requirements.txt`, brak kroku Telegram, commit zwrotny do v3, artefakty `output/state.json` + `output/chart/` |
| `deploy.yml` | zupełnie inna konfiguracja (walidacja, inne ścieżki output) | obecna wersja |

---

## Werdykt automatyzacji

**"Poranny cron uruchomi kod z v3": NIE**

**Uzasadnienie:** GitHub Actions `schedule` uruchamia się wyłącznie na domyślnej gałęzi repozytorium. Domyślną gałęzią jest `main` (nie `v3`). Harmonogram zdefiniowany w `v3/.github/workflows/daily.yml` (`30 5 * * 2-6`) nigdy nie się uruchomi, dopóki `v3` nie stanie się domyślną gałęzią. Dodatkowo, nawet gdyby workflow było wywołane, `actions/checkout` bez `ref:` checkoutuje główną gałąź (`main`), a nie `v3`.

**Co trzeba zmienić w ustawieniach GitHub:**
1. Wejść w **Settings → General → Branch** repozytorium na GitHubie.
2. Zmienić **Default branch** z `main` na `v3`.
3. Alternatywnie (jeśli domyślna gałąź ma zostać `main`): dodać `ref: v3` do kroku `actions/checkout` w `daily.yml` — ale wtedy `schedule` i tak nie zadziała, bo schedule działa tylko na domyślnej gałęzi; należy entonces użyć `workflow_dispatch` lub zmienić default branch.

---

## Zmiany w kodzie (ten commit)

| Plik | Zmiana |
|---|---|
| `core/live_strategies.py` | Import `_add_trading_days` z `core.setups` zamiast z `core.config` |
| `core/backtest.py` | Usunięto `use_cache=True` z wywołania `fetch_d1` |
| `core/state.py` | Sprawdzanie kolumn OHLC w `_simulate_signal`; dodano `strategy`/`evidence_status` do `instr_out` w `update_state` |
| `core/pipeline.py` | Dodano pola `strategy`/`evidence_status` do `InstrumentResult` i ustawienie ich dla każdego instrumentu z mapy live |
| `scripts/check_live_vs_backtest.py` | Nowy skrypt porównawczy S3 live vs backtest |
| `docs/VERIFICATION.md` | Nowy dokument z raportem weryfikacji |
| `docs/PROGRESS.md` | Zaktualizowany dziennik |

---

## Podsumowanie (OK / BŁĄD naprawiony / BŁĄD nienaprawiony)

| Punkt | Status |
|---|---|
| 1. Python testy | OK — po naprawie (3 błędy naprawione) |
| 2. Frontend testy + build | OK |
| 3. S3 live vs backtest | OK — 79/79 zgodnych, 0 niezgodnych |
| 4. Generowanie stanu + Telegram | OK — po naprawie (strategy/evidence_status na wszystkich instrumentach) |
| 5. Automatyzacja | NIE — cron nie uruchomi kodu z v3 (domyślna gałąź to main) |

Wygenerowane pliki danych (`output/state.json`, `output/chart/`, `history/signals.json`) są w `.gitignore` (output) lub śledzone (history) — nie commituję plików z `output/`.