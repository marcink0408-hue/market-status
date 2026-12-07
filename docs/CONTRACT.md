# CONTRACT — kontrakt danych state.json i wykresów

Projekt: skaner End-of-Day D1 dla swing tradera XTB. `state.json` jest jedynym kontraktem danych między `core/` (Python) a frontendem. Frontend tylko wyświetla dane; nie liczy kapitału.

## Pliki

- `output/state.json` — wygenerowane przez `python run_daily.py` (pipeline).
- `output/chart/<XTB_SYMBOL>.json` — np. `output/chart/US500.json` (nazwa po symbolu XTB, wielkie litery).
- `history/signals.json` — historia sygnałów (idempotentnie, przechodzi między komputerami).
- Katalogi `output/` i `data_cache/` są gitignored (generowane lokalnie).

## state.json — struktura główna

```json
{
  "generated_at": "2026-12-07T20:00:00+00:00",
  "last_bar_date": "2026-12-07",
  "fx_rates": {},
  "opportunities": [ ... ],
  "instruments": [ ... ]
}
```

| Pole | Typ | Opis |
|------|-----|------|
| `generated_at` | string (ISO UTC) | czas wygenerowania stanu |
| `last_bar_date` | string (ISO date) | data ostatniej świecy D1 (dla ostrzeżenia o wieku danych > 4 dni) |
| `fx_rates` | object | kursy walut kwotowanych na PLN, klucze `USDPLN=X`, `GBPPLN=X`, `JPYPLN=X`, `EURPLN=X` (puste gdy brak sieci) |
| `opportunities` | array[]\|null | lista okazji (READY z kompletnym `order_ticket`) — jedno źródło prawdy dla banera frontendu i Telegrama; kolejność: KANDYDAT przed OBSERWACJA, w obrębie grupy alfabetycznie. Pola: `instrument`, `kierunek`, `strategia`, `evidence_status`, `entry`, `sl`, `tp`, `ważność`. Opcjonalne — gdy brak (dane demo, stare dane), front i Telegram obliczają listę tą samą regułą. |
| `instruments` | array | jeden wiersz per instrument |

## state.json — instruments[]

| Pole | Typ | Opis |
|------|-----|------|
| `symbol` | string | klucz configu: `us500`, `uk100`, `eurusd`, `usdjpy`, `gold` |
| `xtb_symbol` | string | symbol XTB: `US500`, `UK100`, `EURUSD`, `USDJPY`, `GOLD` |
| `group` | string | `INDEKSY` lub `USD` |
| `price` | float\|null | cena zamknięcia ostatniej świecy |
| `atr` | float\|null | ATR14 |
| `atr_pct` | float\|null | ATR w % ceny |
| `regime` | string | `UP` / `DOWN` / `RANGE` |
| `status` | string | `READY` \| `WATCH` \| `NO_SETUP` \| `DATA_ERROR` |
| `signal` | object\|null | sygnał setupu (tylko gdy `READY`) — patrz poniżej |
| `order_ticket` | object\|null | zlecenie oczekujące (tylko gdy `READY`) — patrz poniżej |
| `correlation_warning` | string[]\|null | inne symbole grupy z sygnałem tego dnia |
| `watch_text` | string\|null | opis obserwacji dla `WATCH` |
| `reason` | string\|null | powód statusu / błędu |
| `lot_info` | object\|null | spec instrumentu i status lotów (core/risk) |
| `error` | string\|null | obecny tylko dla `DATA_ERROR` |

### Opcjonalne pola sygnału (strategie na żywo)

Poniższe pola są dodawane do `signal` przez pipeline gdy instrument ma strategię z mapy `live` w `core/strategy_map.json`. Są opcjonalne — starsze dane (demo, historia sprzed zmiany) mogą ich nie mieć; frontend i `update_history()` muszą działać bez nich.

| Pole | Typ | Opis |
|------|-----|------|
| `strategy` | string\|null | nazwa strategii: `legacy_setups` (silnik PULLBACK/INSIDE_BAR/BREAKOUT), `S3` (NR7), itp. |
| `evidence_status` | string\|null | `"KANDYDAT"` — strategia z potwierdzoną przewagą w holdout; `"OBSERWACJA"` — tylko obserwacja, brak potwierdzonej przewagi |
| `valid_bars` | int|null | liczba świec ważności zlecenia (domyślnie `VALID_BARS` z config) |
| `time_exit_bars` | int|null | liczba świec do wyjścia czasowego (domyślnie `TIME_EXIT_BARS` z config) |
| `rr` | float|null | stosunek zysku do ryzyka (dla legacy_setups = `RR` z config, dla S3 = 2.0) |

## order_ticket (dla każdego instrumentu ze statusem READY)

`run_daily.py` dodaje do `instruments[]` pole `order_ticket` — odwzorowanie okna zlecenia oczekiwanego xStation (zakładka "Stop / Limit"). Wszystkie ceny zaokrąglone do `decimals` instrumentu (z `core/config.py`).

```json
{
  "xtb_symbol": "US500",
  "tab": "STOP_LIMIT",
  "side": "BUY",
  "entry": 5500.12,
  "sl": 5450.65,
  "tp": 5625.0,
  "sl_distance": 49.47,
  "tp_distance": 124.88,
  "sl_pips": 49.47,
  "tp_pips": 124.88,
  "sl_pct": 0.90,
  "tp_pct": 2.27,
  "expiry_date": "2026-12-10",
  "expiry_time": "23:00",
  "setup": "PULLBACK",
  "reason": "Pullback do EMA20 ...",
  "signal_bar_date": "2026-12-07T00:00:00",
  "rr": 2.5
}
```

| Pole | Typ | Opis |
|------|-----|------|
| `xtb_symbol` | string | symbol XTB |
| `tab` | string | zawsze `"STOP_LIMIT"` |
| `side` | string | `"BUY"` (LONG) / `"SELL"` (SHORT) |
| `entry`, `sl`, `tp` | float | cena wejścia, Stop Loss, Take Profit (zaokrąglone do decimals) |
| `sl_distance`, `tp_distance` | float | odległość w jednostkach ceny |
| `sl_pips`, `tp_pips` | float | odległość / `pip_size` |
| `sl_pct`, `tp_pct` | float | odległość jako % ceny wejścia |
| `expiry_date` | string (ISO date) | data wygaśnięcia = `valid_until` sygnału (3 świece D1) |
| `expiry_time` | string | `"23:00"` |
| `setup` | string | typ setupu: `PULLBACK` / `INSIDE_BAR` / `BREAKOUT` |
| `reason` | string | opis setupu po polsku |
| `signal_bar_date` | string (ISO) | data świecy sygnałowej |
| `rr` | float | stosunek zysku do ryzyka (2.5) |

Gdy instrument nie ma statusu `READY`, `order_ticket` = `null`.

## chart/<XTB_SYMBOL>.json

Ostatnie 300 świec D1 + wskaźniki. **Brak linii entry/SL/TP** (użytkownik ma je w xStation).

```json
{
  "symbol": "US500",
  "candles": [
    { "time": "2026-11-05", "o": 5400.0, "h": 5420.0, "l": 5390.0, "c": 5410.0,
      "ema20": 5405.0, "ema50": 5380.0, "donchian_upper": 5430.0, "donchian_lower": 5370.0 },
    ...
  ]
}
```

Każda świeca: `time` (YYYY-MM-DD), `o`, `h`, `l`, `c`, `ema20`, `ema50`, `donchian_upper`, `donchian_lower` (lub `null` przy braku danych).

## history/signals.json

```json
{
  "signals": {
    "US500+2026-12-07": {
      "symbol": "US500",
      "signal_bar_date": "2026-12-07",
      "type": "PULLBACK",
      "direction": "LONG",
      "order_type": "BUY_STOP",
      "entry": 5500.12,
      "stop": 5450.65,
      "target": 5625.0,
      "status": "PENDING",
      "result_r": null,
      "exit_reason": null,
      "exit_date": null,
      "created_at": "...",
      "updated_at": "..."
    }
  },
  "stats": {
    "total": 0, "pending": 0, "open": 0, "tp": 0, "sl": 0,
    "time_exit": 0, "expired": 0, "tp_pct": 0.0, "avg_r": 0.0, "median_r": 0.0,
    "by_strategy": {
      "gold+S3": { "symbol": "gold", "strategy": "S3", "n": 12, "avgR": 0.145, "SE": 0.0417, "t": 3.48 },
      "us500+legacy_setups": { "symbol": "us500", "strategy": "legacy_setups", "n": 5, "avgR": 0.02, "SE": 0.1, "t": null }
    },
    "updated_at": "..."
  }
}
```

### by_strategy (stats)

Sekcja opcjonalna, obecna gdy w historii są sygnały z polem `strategy`. Klucz: `symbol+strategia`. Dla każdej pary instrument + strategia:

| Pole | Typ | Opis |
|------|-----|------|
| `symbol` | string | klucz instrumentu (np. `gold`) |
| `strategy` | string | nazwa strategii (np. `S3`, `legacy_setups`) |
| `n` | int | liczba zamkniętych transakcji (status TP / SL / TIME_EXIT z result_r) |
| `avgR` | float | średni wynik w R |
| `SE` | float | błąd standardowy średniej |
| `t` | float\|null | `avgR / SE` tylko gdy `n >= 10` i `SE > 0`, w przeciwnym razie `null` |

Statusy sygnału: `PENDING` → `OPEN` → `TP` / `SL` / `TIME_EXIT` / `EXPIRED`. Wynik w R.

## Testy

- `tests/test_order_ticket.py` — pola order_ticket, zaokrąglenia, pipsy, %, side, expiry, update_state.
- `python -m pytest -q` — wszystkie testy muszą przechodzić.

## opportunities

`run_daily.py` oblicza listę okazji (funkcja `build_opportunities` w `scripts/telegram_message.py`) i zapisuje ją w `state.json` jako pole najwyższego poziomu `opportunities`. Reguła:

- tylko instrumenty ze statusem `READY` i kompletnym `order_ticket` (`entry`, `sl`, `tp`);
- kolejność: `KANDYDAT` przed `OBSERWACJA`, w obrębie grupy alfabetycznie po symbolu;
- pola: `instrument`, `kierunek` (`LONG`/`SHORT`), `strategia`, `evidence_status`, `entry`, `sl`, `tp`, `ważność`.

`scripts/telegram_message.py` oraz baner frontendu (`OkazjaBanners`) korzystają z `state.opportunities` jako jednego źródła prawdy. Gdy pole brak (dane demo, stare dane), obliczają listę tą samą regułą z `instruments[]`. Dzięki temu baner i wiadomość Telegram zawsze pokazują identyczną listę okazji.

## Uwagi

- Ceny z Yahoo Finance są orientacyjne względem CFD XTB.
- Kapitał użytkownika nie trafia do `state.json` ani do repozytorium; loty liczy frontend (localStorage) lub `core/risk.lots_for_risk` na podstawie ryzyka podanego przez użytkownika.
- Kursy FX w `state.json` są puste przy braku sieci (cron w GitHub Actions nie pobiera kursów).