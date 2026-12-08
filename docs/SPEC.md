# SPEC — Skaner EOD D1 (skrócony opis zasad)

## Instrumenty (kolejność): us500, uk100, eurusd, usdjpy, gold

| Symbol | Yahoo | XTB | Grupa |
|--------|-------|-----|-------|
| us500 | ^GSPC | US500 | INDEKSY |
| uk100 | ^FTSE | UK100 | INDEKSY |
| eurusd | EURUSD=X | EURUSD | USD |
| usdjpy | USDJPY=X | USDJPY | USD |
| gold | GC=F | GOLD | USD |

Spec (tabela XTB wklejona przez uzytkownika 2026-12-06, NIEZWERYFIKOWANA - do potwierdzenia w xStation):

| Symbol | value_per_point | quote_ccy | min_lot | lot_step | verified | source |
|--------|-----------------|-----------|---------|----------|----------|--------|
| us500 | 50 | USD | 0.005 | 0.005 | False | tabela XTB 2026-12-06 |
| uk100 | 10 | GBP | 0.01 | 0.01 | False | tabela XTB 2026-12-06 |
| eurusd | 100000 | USD | 0.01 | 0.01 | False | tabela XTB 2026-12-06 |
| usdjpy | 100000 | JPY | 0.01 | 0.01 | False | tabela XTB 2026-12-06 |
| gold | None | USD | 0.001 | 0.001 | False | tabela XTB 2026-12-06; niejednoznaczna ("100 USD nominalnej wartosci"), nie liczyc lotow |

value_per_point = wartosc zmiany ceny o 1.0 dla 1 lota w walucie kwotowania.
Dla instrumentow z value_per_point=None (GOLD) lot_info.status = UNVERIFIED_NO_LOTS — nie liczyc lotow.
Kursy FX na PLN (USDPLN=X, GBPPLN=X, JPYPLN=X, EURPLN=X) przechowywane w state.json fx_rates.
Kapitał uzytkownika nie trafia do repozytorium ani state.json; loty licz through core/risk.lots_for_risk na podstawie ryzyka podanego przez uzytkownika.

## Parametry

EMA_FAST=20, EMA_SLOW=50, ATR=14, DONCHIAN=20, MIN_BARS=250, MAX_DATA_AGE_DAYS=4,
ENTRY_BUFFER_ATR=0.1, SL_BUFFER_ATR=0.2, SL_MIN_ATR=1.0, SL_MAX_ATR=3.0,
BREAKOUT_SL_ATR=1.5, RR=2.5, VALID_BARS=3, TIME_EXIT_BARS=20,
WATCH_PULLBACK_ATR=1.0, WATCH_BREAKOUT_ATR=1.5.

## Setupy (priorytet: PULLBACK > BREAKOUT > INSIDE_BAR)

- PULLBACK: reżim UP/DOWN, ostatnie 3 świece dotykają EMA20, świeca sygnałowa w kierunku trendu,
  entry = high ± 0.1*ATR, stop = min/max low z 3 świec ∓ 0.2*ATR
- INSIDE_BAR: świeca wewnątrz matki, range matki >= 0.8*ATR,
  entry = high/low matki ± 0.1*ATR, stop = low/high matki ∓ 0.2*ATR
- BREAKOUT: cena <= 0.5*ATR od Donchiana 20 (góra/dół),
  entry = Donchian ± 0.1*ATR, stop = entry ∓ 1.5*ATR

Wspólne: stop korygowany do min 1.0*ATR, odrzucany jeśli > 3.0*ATR. target = entry ± 2.5*(entry-stop).

## Stan sygnałów

PENDING -> OPEN (wejście w VALID_BARS, luka: max(open, entry)) -> TP / SL / TIME_EXIT (20 świec, close) / EXPIRED.
SL ma priorytet nad TP w jednej świecy. Wynik w R. Historia w output/history.json (idempotentnie).

## Korelacja

Ostrzeżenie dla sygnałów tej samej grupy w tym samym dniu. Sygnały nie są ukrywane.

## Kapitał

Nie trafia do repozytorium ani state.json. Loty liczy przeglądarka (localStorage).

## Weryfikacja silnika (etap 3A)

Formalne kryteria akceptacyjne i wer dykt etapu 3A są opisane w `docs/CRITERIA_3A.md`.

## Strategie na żywo i statusy

Rejestr strategii w `core/strategy_registry.py`: każda strategia ma id, polską nazwę wyświetlaną i funkcję
`evaluate(df, cfg)` zwracającą kierunek, listę warunków `[{nazwa, spełniony, waga}]` oraz ewentualny sygnał.
Zgodność % = suma wag spełnionych warunków / suma wag dla lepszego kierunku (0–100). Sygnał READY tylko przy 100%.

Zarejestrowane strategie:
- `legacy_setups` — "Setupy klasyczne": warunki mapowane z istniejącego silnika (reżim, setup blisko WATCH, setup spełniony READY) bez zmiany zachowania. Sygnał READY = 100% zgodności.
- `S3` — "NR7": 100% gdy NR7 (zakres H-L najmniejszy z 7 ostatnich świec), w przeciwnym razie malejąco wg rangi zakresu ostatniej świecy wśród 7 ostatnich (ranga 2 = 80%, 3 = 60%, poniżej 40% wyświetlany jako "—"). Kierunek z filtra trendu (SMA50).
- `S4` — "Trend 50/200 + Pivot": LONG gdy SMA50[t] > SMA200[t], SHORT gdy SMA50[t] < SMA200[t]. Wyzwalacz LONG: Low[t] <= S1/S2 i Close[t] > poziom; SHORT: High[t] >= R1/R2 i Close[t] < poziom. Stop = 1.5*ATR od wejścia, TP = 2R, ważne 1 sesję, wyjście czasowe po 15 świecach. 4 równe warunki zgodności: reżim, cena blisko poziomu (≤0.5 ATR), dotknięcie poziomu, zamknięcie po właściwej stronie.

Mapa `live` w `core/strategy_map.json` obsługuje listę strategii na instrument (`live: [{strategy, status}]`).
- `gold`: `[{"strategy": "S3", "status": "KANDYDAT"}, {"strategy": "S4", "status": "OBSERWACJA"}]`
- `us500`, `uk100`, `eurusd`, `usdjpy`: `[{"strategy": "legacy_setups", "status": "OBSERWACJA"}, {"strategy": "S4", "status": "OBSERWACJA"}]`

`state.json`: dla każdego instrumentu pole opcjonalne `strategies: [{id, nazwa, status, zgodnosc_pct, brakuje, gotowa}]` i `najlepsza` (id strategii z najwyższą zgodnością; remis: KANDYDAT przed OBSERWACJA).
Lista `opportunities` (baner i Telegram) obejmuje każdy sygnał READY ze wszystkich strategii, KANDYDAT primero. Telegram ma dodatkową linię "Blisko:" z instrumentami bez READY, których najlepsza zgodność >= 60% (nazwa strategii i %); maks. 4000 znaków.

Jeśli klucz `live` brakuje lub plik jest nieczytelny, pipeline działa jak dotąd (legacy_setups dla wszystkich instrumentów, status OBSERWACJA).

Każdy sygnał z strategii na żywo otrzymuje pola: `strategy`, `evidence_status` ("KANDYDAT" lub "OBSERWACJA") oraz parametry cyklu życia `valid_bars`, `time_exit_bars`, `rr` (dla legacy_setups wartości z config). Nowe pola są opcjonalne — frontend i `update_history()` działają też dla starych danych bez nich (dane demo).

Historia (`update_history`) używa parametrów cyklu życia z sygnału (gdy ich brak, wartości globalne). Semantyka wyjść jak w backteście: SL przed TP w jednej świecy, gap poza SL = wypełnienie po cenie open, koszt 0.05R doliczany do wyniku. Idempotencja zachowana. Sekcja `by_strategy` w `stats` pokazuje dla każdej pary instrument + strategia: n (zamknięte), avgR, SE oraz t (tylko gdy n >= 10, inaczej null).