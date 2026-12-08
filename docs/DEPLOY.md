# DEPLOY — Market Status (gałąź v3)

## Przepływ (cron -> analiza -> commit historii -> build -> publikacja -> Telegram)

Jedyna ścieżka produkcyjna to workflow `.github/workflows/daily.yml` na gałęzi `v3`:

1. **Triggery:** `schedule` (05:30 UTC, poniedziałek–piątek, `30 5 * * 1-5`), `workflow_dispatch` oraz `push` na `v3` ograniczony ścieżkami (`frontend-react/**`, `core/**`, `scripts/**`, `run_daily.py`, `requirements.txt`, `.github/workflows/daily.yml`).
2. **Analiza:** `checkout` (`ref: v3`), Python 3.12, `pip install -r requirements.txt`, `python run_daily.py` — generuje `output/state.json`, `output/chart/*.json` i aktualizuje `history/signals.json`.
3. **Commit historii:** automatyczny commit `history/signals.json` z `[skip ci]` na gałęzi `v3` (ścieżka `history/signals.json` nie jest w filtrze `push`, więc nie uruchamia nowego przebiegu).
4. **Build:** Node 20, `npm ci`, `npm run build` w `frontend-react` (`base: '/market-status/'`).
5. **Dane do builda:** `output/state.json`, `output/chart/*.json`, `history/signals.json` kopiowane do `frontend-react/dist/data/` (zgodnie z `dataDir()` — produkcja używa katalogu `data/`).
6. **Publikacja:** `actions/upload-pages-artifact@v3` + `actions/deploy-pages@v4` w środowisku `github-pages`.
7. **Telegram:** osobny job `telegram` (`needs: [analyze, publish]`, bez `continue-on-error` – błąd wysyłki jest widoczny jako czerwony job i nie blokuje publikacji strony, która odbywa się w osobnym jobie `publish`). Wysyłka tylko gdy analiza się powiodła oraz dla `schedule`, `workflow_dispatch` lub commita z frazą "telegram test" w treści. Skrypt `scripts/telegram_message.py` czyta `output/state.json` (pobrane z artefaktu `state-json`) i wysyła komunikat po polsku (zwykły tekst, bez `parse_mode`, maks. 4000 znaków) przez API Telegrama (`urllib`). Gdy brak sekretów — skrypt kończy się kodem 1 z komunikatem "BRAK SEKRETÓW...".

## Mechanizm publikacji i adres strony

- Mechanizm: **GitHub Pages Deploy (actions/deploy-pages)**, środowisko `github-pages` (źródło: GitHub Actions, nie gałąź `gh-pages` ani katalog `docs/`).
- Adres strony: `https://marcink0408-hue.github.io/market-status/` (base Vite: `/market-status/` — zgodny).
- `concurrency` grupy `publish-${{ github.ref }}` (`cancel-in-progress: false`) — jedna publikacja naraz.

## Wymagane sekrety (same nazwy)

- `TELEGRAM_BOT_TOKEN`
- `TELEGRAM_CHAT_ID`

(mapowane w kroku Telegram w `daily.yml`; brak = tylko podgląd, nie wysyłano)

## Weryfikacja (Faza 3)

- `npm run build` w `frontend-react` — przeszło lokalnie.
- `python scripts/telegram_message.py --dry-run` na wygenerowanym `output/state.json` — wypisuje poprawną treść (kod 0), nie wysyła (brak sekretów lokalnie).
- Wysyłka na żywo następuje w jobie `telegram` po commicie ze słowem "telegram test" w treści, po `schedule` lub po `workflow_dispatch` (gdy analiza się powiedzie).
- `gh` nie jest zainstalowane w tym środowisku, więc nie można było monitorować przebiegu na GitHub Actions ani wywołać `gh run watch`. Publikacja i przełączenie domyślnej gałęzi wymagają potwierdzenia ręcznego (patrz niżej).

## DOKŁADNE kroki kliknięć (jeśli pozostały)

1. **Upewnij się, że domyślna gałąź to `v3`:** Settings → General → Default branch → `v3` (jeśli nie, zmień na `v3` i zapisz). Stan repo: `git remote show origin` podaje `HEAD branch: v3`.
2. **Jeśli wdrożenie zostanie odrzucone przez reguły środowiska `github-pages`:** Settings → Environments → `github-pages` → Deployment branch policies → Add branch policy → `v3` → Save (przyczyna: `daily.yml` publikuje z `v3`, a środowisko może zezwalać tylko na `main`).
3. **W razie potrzeby włącz GitHub Pages:** Settings → Pages → Build and deployment → Source → GitHub Actions.

Jeśli wszystkie powyższe są już skonfigurowane poprawnie — **nic nie musisz klikać**.

---
## Rozbieżność baner vs Telegram (2026-12-07)

**Przyczyna:** Baner frontendu budował listę okazji z `instruments[]` (status `READY` z sygnałem), natomiast `scripts/telegram_message.py` budował ją niezależnie — i dodatkowo opublikowany `state.json` (adres budowany przez `dataDir()` w produkcji: `data/state.json`) mógł mieć inny status instrumentu niż lokalny np. `us500` = `NO_SETW` w publiku a `READY` lokalnie. W efekcie baner pokazywał okazję, której nie było w wiadomości Telegram (lub odwrotnie).

**Naprawa:** Wprowadzono jedno źródło prawdy — pole `opportunities` na najwyższym poziomie `state.json`, obliczane przez `run_daily.py` (funkcja `build_opportunities` w `scripts/telegram_message.py`): tylko `READY` z kompletnym `order_ticket`, kolejność `KANDYDAT` przed `OBSERWACJA`, alfabetycznie w obrębie grupy. `scripts/telegram_message.py` oraz baner frontendu (`OkazjaBanners`) korzystają z `state.opportunities`; gdy pole brak (dane demo, stare dane), obliczają listę tą samą regułą. Dzięki temu baner i wiadomość Telegram zawsze pokazują identyczną listę okazji.

**Kierunki:** w banerze i Telegramie kierunek to `KUP` / `SPRZEDAJ` (w panelu zlecenia pozostaje `Kupno (BUY)` / `Sprzedaż (SELL)`).

**Weryfikacja:** `python scripts/telegram_message.py --dry-run` na opublikowanym `state.json` musi zawierać każdą okazję z `opportunities`; wartości cen wg `formatPrice` (us500/uk100/gold/usdjpy = 2 miejsca, eurusd = 4 miejsca, przecinek, bez separatora tysięcy).

## Naprawa workflow daily.yml (2026-12-07)

**Przyczyna błędu:** GitHub odrzucił plik `.github/workflows/daily.yml` z komunikatem  
`Invalid workflow file: daily.yml (Line: 89, Col: 9): Unexpected value 'environment'`.  
Klucz `environment` znajdował się wewnątrz kroku `Deploy to GitHub Pages` (pod `steps`), podczas gdy jest dozwolony wyłącznie na poziomie JOBA (obok `runs-on`, `needs`, `permissions`, `steps`).

**Naprawa:** Przeniesiono `environment` (`name: github-pages`, `url: ${{ steps.deployment.outputs.page_url }}`) oraz `permissions` (`pages: write`, `id-token: write`) na poziom nowego jobu `deploy` z `needs: analyze-publish` i `runs-on: ubuntu-latest`. Krok `actions/deploy-pages@v4` z `id: deployment` pozostał w `steps` jobu `deploy`. Wszystkie pozostałe triggery i kroki (analiza, auto-comit historii, build, Telegram) zostały zachowane bez zmian.

**Weryfikacja składni:** Każdy plik z `.github/workflows/` wczytany przez `yaml.safe_load`; klucze jobów i kroków sprawdzone przeciwko dozwolonym zbiorom. Wynik: `commit_log.yml: OK`, `daily.yml: OK`, `deploy.yml: OK` — wszystkie pliki poprawne.

**Wynik przebiegu na GitHub Actions:** commit `d42e236` na branchu `v3`, push wykonany. Najnowszy przebieg `daily.yml` (run #63, id 47733344830, event `push`) zakończony `conclusion: success`. Strona dostępna pod `https://marcink0408-hue.github.io/market-status/`: `index.html` odwołuje się do `assets/index-DSvk56s0.js` zawierającego tekst `OBSERWACJA`; `state.json` (`/market-status/data/state.json`) zawiera pola per instrument: `strategy` oraz `evidence_status` (gold: `S3`/`KANDYDAT`, reszta: `legacy_setups`/`OBSERWACJA`).

## Ocena automatyczna strategii (`scripts/evaluate_strategy.py`)

Skrypt `python scripts/evaluate_strategy.py <id>` uruchamia wektoryzowany backtest strategii w trzech okresach:
- D (do 2015-12-31), V (2016-01-01 .. 2021-12-31), H (od 2022-01-01),
dla każdego instrumentu z `core/strategy_map.json`.
Reguły: koszt 0.05R, jedna pozycja na instrument, brak lookahead, SL przed TP, gap = wypełnienie po open.

Kryteria KANDYDAT: n_D >= 100, avgR_D > 0, n_V >= 30, avgR_V > 0 oraz w H: avgR_H > 0, n_H >= 30 i avgR_H / SE_H >= 2.0. W przeciwnym razie OBSERWACJA.
Wynik zapisywany jest w `core/strategy_map.json` (bez zmiany statusów innych strategii) oraz w `docs/STRATEGY_EVAL_<id>.md` (tabela n, avgR, SE dla D/V/H per instrument, status, uwaga o wielokrotnym testowaniu).

Uruchomiono raz dla S4: `python scripts/evaluate_strategy.py S4` → wynik w `docs/STRATEGY_EVAL_S4.md` (wszystkie instrumenty OBSERWACJA z powodu pustego okresu D — dane zaczynają się od 2024; strategie inne niż S4 nienaruszone).

## Weryfikacja przed commit/push

Lokalnie muszą przejść:
- `python -m pytest -q` (testy logiki Python, w tym pivots, krzyże SMA, zgodność % strategii),
- `npm test` (vitest, frontend),
- `npm run build` (frontend),
- `python scripts/telegram_message.py --dry-run` (treść Telegram, kod 0, bez wysyłki).

Po pushu monitoruje się przebieg `daily.yml` na branchu `v3` (job `telegram` uruchamiany dla commita z frazą "telegram test"). W razie niepowodzenia odczytuje się przyczynę z `.../actions/runs/<id>/jobs` i adnotacji `.../check-runs/<job_id>/annotations`, naprawia i powtarza (maks. 3 iteracje).
