# DEPLOY_REBUILD — Publikacja nowej aplikacji Market Status (gałąź `rebuild`)

Adres strony: `https://marcink0408-hue.github.io/market-status/`

## 1. PRZEPŁYW WDROŻENIA

Jedyna ścieżka produkcyjna dla nowej aplikacji to workflow `.github/workflows/deploy-rebuild.yml` na gałęzi `rebuild`:

1. **Triggery:** `push` na `rebuild` (plików istotnych: `src/market_status/**`, `frontend-react/**`, `requirements.txt`, `package.json`, `.github/workflows/deploy-rebuild.yml`), `workflow_dispatch`, `schedule` (05:30 UTC, pon–pt).
2. **Checkout:** wyłącznie gałąź `rebuild` (nigdy `main` ani `v3`).
3. **Backend (Python 3.12):** `pip install -r requirements.txt`, uruchomienie pipeline analitycznego przez `YahooFinanceProvider` + `RunOrchestrator` (klasy z `src/market_status/`). Wynik: `output/state.json` (kontrakt `PublicationContract`, zapis atomowy przez `SafePublisher`, mechanizm `last_good`).
4. **Frontend (Node 20):** `npm ci`, `npm run build` w `frontend-react` (`vite.config.js`: `base: '/market-status/'`).
5. **Dane do builda:** `output/state.json` → `frontend-react/dist/data/state.json`; `output/chart/*.json` → `frontend-react/dist/data/chart/` (tylko jeśli istnieją); `output/research_summary.json` → `frontend-react/dist/data/research_summary.json` (tylko jeśli istnieje).
6. **Publikacja:** `actions/upload-pages-artifact@v3` + `actions/deploy-pages@v4` w środowisku `github-pages`.

## 2. KONTRAKT DANYCH

Frontend otrzymuje wyłącznie dane z kontraktu `PublicationContract` (`state.json`):

- `instruments[]` — stan rynku, statusy (`READY` / `WATCH` / `NO_SETUP` / `DATA_ERROR`), ceny, ATR, režim, sygnały (ENTRY / SL / TP), strategie z poziomami zgodności, `najlepsza`.
- `active_signals`, `candidates`, `events` — sygnały lifecycle i historia zdarzeń.
- `lifecycle_statuses` — liczba sygnałów per status (ICHI i inne).
- `data_freshness`, `data_status`, `run_status` — aktualność i jakość danych.
- `diagnostics` — diagnostyka operacyjna (bez sekretów).
- `research` — podsumowanie RESEARCH z kontraktu publikacji.
- `warnings` — ostrzeżenia dla użytkownika.

Jeśli dane są niedostępne (`DATA_ERROR`, `NO_CURRENT_DATA`, brak pliku), frontend wyświetla czytelny komunikat o braku danych zamiast sztucznych informacji. Nie tworzy się przykładowych sygnałów.

## 3. ROZDZIELENIE STAREGO I NOWEGO SYSTEMU

| Aspekt | Stary system (v3) | Nowy system (rebuild) |
|--------|-------------------|----------------------|
| Workflow | `.github/workflows/daily.yml` | `.github/workflows/deploy-rebuild.yml` |
| Gałąź | `v3` | `rebuild` |
| Backend | `run_daily.py` / `core/` | `src/market_status/` (MarketEngine, OPS, SafePublisher) |
| Kontrakt | `state.json` (stara struktura) | `PublicationContract` (Pydantic) |
| Adres strony | Wspólny: `/market-status/` | Wspólny: `/market-status/` (nowy workflow nadpisuje) |

- Stary workflow `daily.yml` pozostaje nietknięty — nadal publikuje ze starszej architektury z gałęzi `v3`.
- Nowy workflow nie commituje na `main` ani `v3`, nie ingeruje w starą historię sygnałów, nie nadpisuje danych starego systemu.
- GitHub Pages ma jeden aktywny deployment — nowy workflow jest źródłem przyszłych publikacji pod adresem `/market-status/`.

## 4. UPRAWNIENIA GITHUB ACTIONS

Minimalne uprawnienia workflow:

- `contents: read` — checkout repozytorium.
- `pages: write` — publikacja przez `actions/deploy-pages`.
- `id-token: write` — OIDC dla `actions/deploy-pages`.

Brak zusätzkowych sekretów ani tokenów. Brak integracji z Telegramem w tym workflow.

## 5. URUCHOMIENIE RĘCZNE

Workflow można uruchomić ręcznie z poziomu GitHuba:
Actions → `Deploy Rebuild to GitHub Pages` → `Run workflow` (gałąź `rebuild`).

## 6. LOKALIZACJA OPUBLIKOWANYCH DANYCH

W artefakcie GitHub Pages (`frontend-react/dist/`):

| Ścieżka w dist | Źródło | Opis |
|----------------|--------|------|
| `data/state.json` | `output/state.json` | Kontrakt publikacji (wymagany) |
| `data/chart/<XTB>.json` | `output/chart/*.json` | Wykresy OHLC (opcjonalne) |
| `data/research_summary.json` | `output/research_summary.json` | Podsumowanie RESEARCH (opcjonalne) |

Katalogi `output/`, `data_cache/`, `state/`, `frontend-react/dist/` są gitignored — nie trafiają do repozytorium.

## 7. DIAGNOSTYKA BŁĘDÓW DEPLOYMENTU

Workflow rozróżnia:

- **Pełny sukces** (`FULL_SUCCESS`) — analiza i publikacja zakończone pomyślnie.
- **Częściowy sukces** (`PARTIAL_SUCCESS`) — część instrumentów przetworzona, publikacja wykonana.
- **Brak aktualnych danych** (`NO_CURRENT_DATA`) — pipeline nie publikuje nowych danych.
- **Błąd dostawcy** — Yahoo Finance niedostępny, komunikat w logach.
- **Błąd backendu** — wyjątek w `MarketEngine` lub `RunOrchestrator`.
- **Błąd budowania frontendu** — `npm run build` kończy się błędem.
- **Błąd publikacji GitHub Pages** — `actions/deploy-pages` kończy się błędem.

Nie ma masking błędów (`|| true`). Nie publikuje się niekompletnego builda.

Logi zawierają: wersję Pythona i Node, uruchomioną komendę backendu, wynik analizy, wygenerowane pliki, wynik buildu, wynik publikacji.

## 8. RÓŻNICA POMIĘDZY STARYM A NOWYM WDROŻENIEM

- **Stare (v3, `daily.yml`):** `checkout ref: v3`, `python run_daily.py`, auto-commit `history/signals.json` na `v3`, build frontendu, publikacja. Stara struktura `state.json`.
- **Nowe (rebuild, `deploy-rebuild.yml`):** `checkout ref: rebuild`, `YahooFinanceProvider` + `RunOrchestrator` (nowy backend `src/market_status/`), `SafePublisher` z kontraktem `PublicationContract`, build frontendu (`base: '/market-status/'`), publikacja. Nowa architektura z czterema strategiami, MTF D1/H4/H1, lifecycle sygnałów, systemem Research i Backtesting.

## 9. KROKI W USTAWIENIACH GITHUB (jeśli wymagane)

Jeśli wdrożenie zostanie odrzucone przez reguły środowiska `github-pages`:

1. **Settings → Environments → `github-pages` → Deployment branch policies → Add branch policy → `rebuild` → Save** (workflow publikuje z `rebuild`, środowisko może zezwalać tylko na `main`).
2. **Settings → Pages → Build and deployment → Source → GitHub Actions.**

Jeśli GitHub Pages jest już skonfigurowane dla `actions/deploy-pages`, nic nie trzeba klikać.

## 10. ZABEZPIECZENIA

- `concurrency` grupa `deploy-rebuild` — jedna publikacja naraz, brak konfliktów.
- `cancel-in-progress: false` — nie anuluje trwających wdrożeń.
- Nie ma `|| true` ani masking błędów.
- Brak odwołań do starego `run_ops.py` w nowym workflow.
- Brak odwołań do `v3` ani `main`.