# Typy danych udostępniane przez Market Status

## Źródła danych

Wszystkie dane pochodzą z plików JSON udostępnianych przez GitHub Pages:

- `data/state.json` – bieżący stan instrumentów i sygnałów
- `data/chart/<XTB_SYMBOL>.json` – dane wykresów (świece, wskaźniki)
- `history/signals.json` – historia sygnałów i statystyki

## Struktura instrumentu (z state.json)

```json
{
  "symbol": "us500",
  "xtb_symbol": "US500",
  "group": "INDEKSY",
  "price": 7187.85,
  "atr": 125.5,
  "atr_pct": 1.75,
  "regime": "DOWN",
  "status": "READY",
  "signal": {
    "type": "PULLBACK",
    "direction": "SHORT",
    "entry": 7187.85,
    "stop": 7447.41,
    "target": 6538.95,
    "strategy": "legacy_setups",
    "evidence_status": "OBSERWACJA",
    "status": "TIME_EXIT",
    "signal_bar_date": "2026-12-07T00:00:00"
  },
  "order_ticket": {
    "xtb_symbol": "US500",
    "tab": "STOP_LIMIT",
    "side": "SELL",
    "entry": 7187.85,
    "sl": 7447.41,
    "tp": 6538.95,
    "setup": "PULLBACK",
    "signal_bar_date": "2026-12-07T00:00:00",
    "rr": 2.5
  },
  "strategies": [...],
  "najlepsza": "legacy_setups"
}
```

## Statusy instrumentów

| Status | Opis |
|--------|------|
| `READY` | Instrument gotowy – ma sygnał lub setup |
| `WATCH` | Instrument obserwowany – bez sygnału |
| `NO_SETUP` | Brak setupu dla instrumentu |
| `DATA_ERROR` | Błąd pobierania danych |

## Statusy sygnałów

| Status | Opis | Interpretacja dla asystenta |
|--------|------|------------------------------|
| `PENDING` | Oczekuje na wejście | Sygnał oczekujący |
| `OPEN` | Pozycja otwarta | Sygnał aktywny |
| `TP` | Take Profit osiągnięty | Sygnał zakończony (zysk) |
| `SL` | Stop Loss trafiony | Sygnał zakończony (strata) |
| `TIME_EXIT` | Wyjście przez czas | Sygnał zakończony (czas) |
| `EXPIRED` | Sygnał wygasły | Sygnał zakończony (brak wejścia) |

## Pola order_ticket

| Pole | Typ | Opis |
|------|-----|------|
| `xtb_symbol` | string | Symbol XTB (np. `US500`) |
| `side` | string | `BUY` (LONG) / `SELL` (SHORT) |
| `entry` | float | Cena wejścia |
| `sl` | float | Stop Loss |
| `tp` | float | Take Profit |
| `setup` | string | Typ setupu (`PULLBACK`, `INSIDE_BAR`, `BREAKOUT`, `NR7`) |
| `signal_bar_date` | string | Data świecy sygnałowej (ISO) |
| `rr` | float | Stosunek zysku do ryzyka |

## Historia sygnałów (z history/signals.json)

Klucz: `<symbol>+<signal_bar_date>`

Pola: `symbol`, `signal_bar_date`, `type`, `direction`, `entry`, `stop`, `target`, `status`, `result_r`, `exit_reason`, `exit_date`, `evidence_status`, `strategy`, `created_at`, `updated_at`.

## Statystyki (stats)

| Pole | Typ | Opis |
|------|-----|------|
| `total` | int | Łączna liczba sygnałów |
| `pending` | int | Liczba oczekujących |
| `open` | int | Liczba otwartych |
| `tp` | int | Liczba zakończonych TP |
| `sl` | int | Liczba zakończonych SL |
| `time_exit` | int | Liczba zakończonych przez czas |
| `expired` | int | Liczba wygasłych |
| `tp_pct` | float | % zakończonych TP |
| `avg_r` | float | Średni wynik w R |
| `median_r` | float | Mediana wyniku w R |
| `by_strategy` | object | Statystyki per strategia |