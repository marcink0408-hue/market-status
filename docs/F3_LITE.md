# docs/F3_LITE.md — Faza 1 (f3-lite): intencja odtworzona na aktualnym main

## Cel
Faza 1 odtwarza intencję oryginalnego commita `2eeb227` na aktualnym kodzie (gałąź `f3-lite`, main + commit `f69ba4f` "fix(E4): izolacja setup_lifecycle per instrument"). Nie stosuje się cherry-picka ze względu na konflikty; zmiany są nanoszone ręcznie, zachowując rozwiązania E4 (per-instrument `state_path`) bez ich duplikowania.

Zakres: tylko `analysis/analyzer.py`, `analysis/setup_lifecycle.py`, `tests/test_setup_lifecycle.py`, `tests/test_trigger_1h.py`. Frontend, `output/`, `config.py` (poza koniecznością) oraz `.github/workflows/` pozostają nienaruszone. Nie uruchamia się `run_daily.py`.

## Potok decyzyjny
```
TREND -> MIEJSCE -> TRIGGER -> RYZYKO -> LIFECYCLE -> JSON
```
1. **TREND** — kierunek rynku (LONG/SHORT/BRAK KIERUNKU) z kontekstu 1D i struktury 4H (make_decision, dane 4H).
2. **MIEJSCE** — strefy S/R 1D (etap B2); te same poziomy dla 1H/4H/1D.
3. **TRIGGER** — wyzwalacz 1H (etap 10A) oceniany na scalonych strefach 4H(+1D) przez `evaluate_trigger_1h(_merge_zones_4h_1d(sr_zones_4h, sr_zones_1d))`; wariant A (wybicie poziomu S/R) i wariant B (formacja w strefie / <= 0.5 ATR). Inside-bar break wyłączony (nie jest wyzwalaczem trigger B).
4. **RYZYKO** — Entry/SL/TP/RR osobno dla LONG i SHORT (etap 10B): calculate_sl, calculate_tp, calculate_rr, fallback_tp_from_levels; walidacja stron i RR >= 1.5.
5. **LIFECYCLE** — SetupLifecycle/manage_lifecycle z wymaganym `state_path` (per instrument); statusy AKTYWNY / OCZEKUJĄCY / POTWIERDZONY / UNIEWAŻNIONY / WYGASŁY; wygaśnięcie 5 dni od `activated_at`.
6. **JSON** — `status.json`, `ohlc.json` itp. generowane przez `run_daily.py` (nie ruszane w tej fazie).

## Tabela kierunku 1D / 4H
| 1D \ 4H | UP | DOWN | RANGE | brak danych |
|---------|-----|------|-------|-------------|
| UP | LONG | BRAK (przeciwne) | BRAK | BRAK |
| DOWN | BRAK (przeciwne) | SHORT | BRAK | BRAK |
| RANGE | kierunek 4H, conviction "niska" | kierunek 4H, conviction "niska" | BRAK | BRAK |
| brak danych | BRAK | BRAK | BRAK | BRAK |

Brak danych 1H nie zmienia kierunku rynku — wpływa wyłącznie na możliwość wejścia (brak triggera = brak wejścia).

## Bramki / checklista wejścia
- trend zgodny (1D i 4H nie są w konflikcie),
- miejsce (cena w strefie S/R lub w jej sąsiedztwie <= 0.5 ATR),
- trigger (potwierdzony wyzwalacz 1H na scalonych strefach 4H+1D),
- RR >= 1.5 (walidacja calculate_rr),
- brak blokad (brak potwierdzonego wyzwalacza 1H, RR poniżej 1.5, nieprawidłowe Entry/SL/TP, brak poziomu unieważnienia, dane nieaktualne).

Wejście dopuszczalne wyłącznie gdy wszystkie bramki spełnione i gotowość >= progi (30/55/80).

## Statusy setupu
- **BRAK KIERUNKU** — brak gotowego kierunku LONG/SHORT.
- **KIERUNEK** — znaleziono kierunek, brak potwierdzonego triggera 1H.
- **GOTOWY** — readiness >= 80 i trigger potwierdzony (POTWIERDZONY).
- **WEJŚCIE** — signal_status PENDING/ACTIVE, entry dotknięte (evaluate_signal).
- **UNIEWAŻNIONY** — zmiana kierunku LONG<->SHORT, invalidation_level przekroczone (zamknięcie 1H).
- **WYGASŁY** — setup stracił ważność po 5 dniach od `activated_at`.

## Harmonogram
Docelowo: cron godzinowy w dni robocze (zmiana po replayu danych). Obecnie `daily.yml` uruchamia się codziennie o 6:00 UTC (schedule) oraz ręcznie (workflow_dispatch); `commit_log.yml` tylko workflow_dispatch. Żaden workflow nie uruchamia się na push do gałęzi innych niż `main` (deploy.yml ma `push: branches: [main]` oraz `workflow_run` z Daily Analysis).

## Kandydaci do wycięcia w Fazie 4
- `harmonics` — tylko prezentacja, brak wpływu na decyzję (analiza: podwójne naliczanie pkt w readiness + confidence).
- `classic_patterns` — tylko prezentacja, brak wpływu na decyzję.
- `candle_partial` — tylko prezentacja (delegatorzy do candle_patterns).
- `renko` — nie uczestniczy w żadnej decyzji.
- stary `decision/readiness` (decision.py _levels, make_decision poziomy) — nie publikuje poziomów; zastąpione przez fazę 1 (poziomy None bez triggera, publikacja tylko po triggerze 1H).
- komponenty frontendu powiązane z wyżej wymienionymi (jeśli nieodzowne dla wyświetlania JSON).

## Zachowane zabezpieczenia
- `state_path` wymagany (brak domyślnego STATE_PATH) — izolacja per instrument (E4).
- Brak lookahead we wszystkich detektorach; wyłącznie zamknięte świece (`is_closed`).
- Brak fallbacku `pillars >= 3` (auto-akceptacja usunięta, etap B1).
- MTF liczony osobno dla LONG i SHORT (bez przenoszenia punktów między kierunkami).
- 8 blokad centralnie w Pythonie (`_check_blockers`); brak triggera 1H = blokada wejścia.
- Walidacja zamkniętej świecy 4H przed `make_decision` (otwarta → decision BRAK, powód "Brak zamkniętej świecy 4H", poziomy None).
- `evaluate_signal` obsługuje słownik BRAK (wczesny return gdy decision ∉ {LONG, SHORT}); `formatPrice`/`SetupSummary`/`DecisionDetails` frontendu znoszą `None` (wyświetlają "brak danych"/"—").

## Plan faz 0-5
- Faza 0 — audyt (ukończony: ENGINE_DEEP_ANALYSIS, PROGRESS).
- Faza 1 — odtworzona na aktualnym main (ten dokument; commity A i B).
- Faza 2 — okno detekcji formacji świecowych (CANDLE_DETECT_WINDOW/MARGIN, test równoważności z pełną serią; wzorzec w `C:\Users\Dom\Desktop\faza2.patch` i `tests/test_candle_window_equivalence.py`); pliki wciąż nieśledzone: `analysis/trend.py`, `scripts/offline_run.py`, `tests/test_candle_window_equivalence.py`.
- Faza 3 — `analysis/trend.py` + testy (brak lookahead) i pola SHADOW w `analyzer.py`.
- Faza 4 — wycięcie kandydatów powyżej; tabela stare `decision` vs `direction_v2`.
- Faza 5 — finalizacja i walidacja.

## Decyzje
- Inside-bar break wyłączony (nie jest wyzwalaczem trigger B) — patrz `tests/test_trigger_1h.py::test_inside_bar_not_trigger_b`.

## Wynik testów (po commitach A+B)
- `pytest` (bez `tests/test_candle_window_equivalence.py`, plik fazy 2): 745 passed, 62 failed — identycznie jak na czystym main; 62 niepowodzenia to błędy pre-existing (wygasłe setupy z `make_df` z 2026, `timedelta` w `classic_patterns.py`, `freq="H"` w pandas, klasyczne formacje); brak regresji. Nowe testy fazy 1: `StatePathRequiredTests` (3) + 7 testów `test_trigger_1h.py` — wszystkie przechodzą.