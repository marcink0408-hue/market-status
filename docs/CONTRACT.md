# docs/CONTRACT.md — schemat wyjść silnika swing (krok B3)

## lite_out/swing.json (karta dzienna, atomowy zapis)

Lista obiektów, po jednym na symbol z `lite/swing.py:evaluate`:
- `symbol` (str): klucz symbolu, np. "eurusd".
- `date` (str | null): data ostatniej zamkniętej świecy D1 (ISO UTC).
- `cena` (float | null): cena zamknięcia ostatniej świecy D1.
- `atr` (float | null): ATR(14) na ostatniej świecy D1.
- `trend_d1` (str): UP / DOWN / RANGE / UNKNOWN — trend D1 po EMA50/EMA200.
- `trend_w1` (str): UP / DOWN / RANGE / UNKNOWN — filtr tygodniowy (W-FRI).
- `direction` (str): LONG / SHORT / BRAK.
- `status` (str): BRAK KIERUNKU / OBSERWUJ / PRZYGOTOWANIE / SYGNAŁ.
- `reason` (str): uzasadnienie po polsku (przyczynę braku kierunku, strefę do obserwacji lub sygnał z poziomami).
- `watch_zone` (dict | null): strefa do obserwacji przy OBSERWUJ: {low, high, tf, touches, dist_atr}.
- `signal` (dict | null): przy SYGNAŁ: {type, entry, stop, target, rr, stop_atr, risk_per_unit, valid_until}.
  - `type`: "engulfing" / "pin_bar" / "wybicie_korekty".
  - `entry` (float): cena zamknięcia świecy sygnałowej.
  - `stop` (float): SL (min(low, wsparcie.low) - 0.5 ATR dla LONG, lustrzanie SHORT).
  - `target` (float): TP (najbliższa strefa przeciwna).
  - `rr` (float): stosunek zysk/ryzyko >= SWING_MIN_RR.
  - `stop_atr` (float): dystans SL w múltiplikatorach ATR.
  - `risk_per_unit` (float): ryzyko na jednostkę (z configu).
  - `valid_until` (str): data wygaśnięcia sygnału wejścia (+3 świece D1).
- `management` (dict | null): podpowiedzi UI: {move_sl_to_entry_at, time_exit_bars=20}.
- `correlation_group` (str | null): grupa korelacji z configu (USD / AKCJE / METALE) lub null.

## state/signals_history.json (rejestr, atomowy zapis .tmp + replace)

Obiekt: {"version": 1, "signals": [ <rekord> ]}.
Jeden aktywny sygnał na symbol (status "oczekuje" lub "w toku").
Pola rekordu:
- `symbol` (str), `direction` (str): LONG / SHORT.
- `entry` (float), `stop` (float), `target` (float), `rr` (float): poziomy z sygnału.
- `atr` (float): ATR przy otwarciu.
- `date` (str): data sygnału wejścia (ISO).
- `valid_until` (str): data wygaśnięcia wejścia.
- `status` (str): oczekuje / w toku / zakończony.
- `wynik` (str): TP / SL / czas / wygasły / pominięty / otwarty.
- `wynik_R` (float | null): wynik w R (TP=+RR, SL=-1, czas=(close-entry)/risk).
- `cena_wejscia` (float | null): cena wykonania wejścia.
- `data_wejscia` (str | null), `data_zamkniecia` (str | null): daty (ISO).
- `trigger` (str | null): typ triggera.
- `management` (dict | null): z sygnału (move_sl_to_entry_at, time_exit_bars).