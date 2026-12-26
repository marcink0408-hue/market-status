"""Setup: 3 przecięcia średnich kroczących.

Wszystkie średnie liczone z Close:
- SMMA(n): start = SMA z n, potem (poprzednia*(n-1)+close)/n
- LWMA(n): wagi 1..n, najnowsza świeca ma wagę n
- EMA(n): używa istniejącej calculate_ema

Trzy układy (lista konfiguracyjna na górze pliku):
  1) EMA(10) / LWMA(10)
  2) SMMA(8) / LWMA(33)
  3) EMA(10) / SMMA(50)  (w interfejsie opisane jako MMA 50)

Zasady:
- Tylko ZAMKNIĘTE świece: pomiń ostatnią świecę, jeśli jej dzień/tydzień/miesiąc
  jeszcze się nie skończył (UTC).
- Przecięcie w górę: fast[t-1] <= slow[t-1] i fast[t] > slow[t] => LONG.
  Odwrotnie => SHORT.
- Dla każdego układu zwróć: nazwa, aktualny układ (LONG/SHORT), kierunek i
  datę ostatniego przecięcia, wiek w świecach, świeże = wiek <= 4.
- Sygnał zbiorczy: LONG, jeśli co najmniej 2 układy mają świeże przecięcie
  LONG; SHORT analogicznie; inaczej CZEKAJ. Dodaj licznik świeżych LONG i SHORT.
- Dla sygnału LONG/SHORT policz Entry/SL/TP/RR funkcją compute_entry_sl_tp
  na strefach z części B.
- Gdy zamkniętych świec jest mniej niż 60: status "ZA MAŁO HISTORII".
"""

from datetime import datetime, timezone

import pandas as pd

from .indicators import calculate_ema, compute_entry_sl_tp


# ---------------------------------------------------------------------------
# Konfiguracja układów średnich (łatwo zmienić typ średniej)
# ---------------------------------------------------------------------------
MA_SETUPS = [
    {"name": "EMA 10 / LWMA 10", "fast_type": "ema", "fast_period": 10,
     "slow_type": "lwma", "slow_period": 10},
    {"name": "SMMA 8 / LWMA 33", "fast_type": "smma", "fast_period": 8,
     "slow_type": "lwma", "slow_period": 33},
    {"name": "EMA 10 / MMA 50", "fast_type": "ema", "fast_period": 10,
     "slow_type": "smma", "slow_period": 50},
]

MIN_CLOSED_BARS = 60
FRESH_MAX_AGE = 4


def _is_candle_closed(ts: pd.Timestamp, timeframe: str) -> bool:
    """Sprawdza czy dana świeca jest zamknięta (jej okres już się skończył w UTC)."""
    now = datetime.now(timezone.utc)
    ts_utc = ts.tz_convert(timezone.utc) if ts.tzinfo else ts.tz_localize(timezone.utc)

    if timeframe == "D1":
        return ts_utc.date() < now.date()
    elif timeframe == "W1":
        now_week_start = now - pd.Timedelta(days=now.weekday())
        ts_week_start = ts_utc - pd.Timedelta(days=ts_utc.weekday())
        return ts_week_start < now_week_start
    elif timeframe == "MN1":
        return (ts_utc.year, ts_utc.month) < (now.year, now.month)
    return True


def _smma(prices: pd.Series, period: int) -> pd.Series:
    """Smoothed Moving Average (SMMA).

    Pierwsza wartość = SMA z pierwszych `period` okresów,
    potem: SMMA_t = (SMMA_{t-1} * (n-1) + close_t) / n
    """
    n = len(prices)
    if n < period:
        return pd.Series([float("nan")] * n, index=prices.index)

    result = pd.Series([float("nan")] * n, index=prices.index)
    result.iloc[period - 1] = prices.iloc[:period].mean()
    for i in range(period, n):
        result.iloc[i] = (result.iloc[i - 1] * (period - 1) + prices.iloc[i]) / period
    return result


def _lwma(prices: pd.Series, period: int) -> pd.Series:
    """Linear Weighted Moving Average (LWMA).

    Wagi 1..n, najnowsza świeca ma wagę n.
    """
    n = len(prices)
    if n < period:
        return pd.Series([float("nan")] * n, index=prices.index)

    weights = pd.Series(range(1, period + 1), dtype=float)
    weight_sum = weights.sum()
    result = pd.Series([float("nan")] * n, index=prices.index)

    for i in range(period - 1, n):
        window = prices.iloc[i - period + 1 : i + 1]
        result.iloc[i] = float((window * weights).sum() / weight_sum)
    return result


def _ma_series(prices: pd.Series, ma_type: str, period: int) -> pd.Series:
    """Zwraca serię średniej kroczącej dla danego typu i okresu."""
    if ma_type == "ema":
        return calculate_ema(prices, period)
    elif ma_type == "smma":
        return _smma(prices, period)
    elif ma_type == "lwma":
        return _lwma(prices, period)
    else:
        raise ValueError(f"Nieznany typ średniej: {ma_type}")


def analyze_setup_ma(
    df: pd.DataFrame,
    timeframe: str,
    zones: list[dict] | None = None,
    current_price: float | None = None,
) -> dict:
    """Analizuje 3 układy przecięć średnich dla danego instrumentu i interwału.

    Zwraca dict z polami:
        status: "ZA MAŁO HISTORII" | "OK"
        setups: lista dictów po jednym na układ
        signal: "LONG" | "SHORT" | "CZEKAJ"
        fresh_long: liczba świeżych przecięć LONG
        fresh_short: liczba świeżych przecięć SHORT
        entry_sl_tp: wynik compute_entry_sl_tp (jeśli signal != CZEKAJ)
    """
    result = {
        "status": "OK",
        "setups": [],
        "signal": "CZEKAJ",
        "fresh_long": 0,
        "fresh_short": 0,
        "entry_sl_tp": None,
    }

    if df is None or df.empty:
        result["status"] = "ZA MAŁO HISTORII"
        return result

    required = ["Open", "High", "Low", "Close"]
    if not all(c in df.columns for c in required):
        result["status"] = "ZA MAŁO HISTORII"
        return result

    closes = df["Close"]
    n_bars = len(closes)

    if n_bars < MIN_CLOSED_BARS:
        result["status"] = "ZA MAŁO HISTORII"
        return result

    df_work = df.copy()
    last_ts = df_work.index[-1]
    if not _is_candle_closed(last_ts, timeframe):
        df_work = df_work.iloc[:-1]
        closes = df_work["Close"]
        n_bars = len(closes)

    if n_bars < MIN_CLOSED_BARS:
        result["status"] = "ZA MAŁO HISTORII"
        return result

    setups = []
    fresh_long_count = 0
    fresh_short_count = 0

    for setup_cfg in MA_SETUPS:
        name = setup_cfg["name"]
        fast_series = _ma_series(closes, setup_cfg["fast_type"], setup_cfg["fast_period"])
        slow_series = _ma_series(closes, setup_cfg["slow_type"], setup_cfg["slow_period"])

        direction = None
        cross_date = None
        cross_age = None

        for i in range(len(fast_series) - 1, 0, -1):
            fast_prev = fast_series.iloc[i - 1]
            slow_prev = slow_series.iloc[i - 1]
            fast_curr = fast_series.iloc[i]
            slow_curr = slow_series.iloc[i]

            if pd.isna(fast_prev) or pd.isna(slow_prev) or pd.isna(fast_curr) or pd.isna(slow_curr):
                continue

            if fast_prev <= slow_prev and fast_curr > slow_curr:
                direction = "LONG"
                cross_date = str(fast_series.index[i].date())
                cross_age = len(fast_series) - 1 - i
                break
            elif fast_prev >= slow_prev and fast_curr < slow_curr:
                direction = "SHORT"
                cross_date = str(fast_series.index[i].date())
                cross_age = len(fast_series) - 1 - i
                break

        is_fresh = cross_age is not None and cross_age <= FRESH_MAX_AGE
        if direction == "LONG" and is_fresh:
            fresh_long_count += 1
        elif direction == "SHORT" and is_fresh:
            fresh_short_count += 1

        setups.append({
            "name": name,
            "direction": direction,
            "layout": direction,
            "cross_date": cross_date,
            "cross_age": cross_age,
            "is_fresh": is_fresh,
        })

    if fresh_long_count >= 2:
        signal = "LONG"
    elif fresh_short_count >= 2:
        signal = "SHORT"
    else:
        signal = "CZEKAJ"

    result["setups"] = setups
    result["signal"] = signal
    result["fresh_long"] = fresh_long_count
    result["fresh_short"] = fresh_short_count

    if signal in ("LONG", "SHORT") and current_price is not None and current_price > 0:
        crossover = {"direction": signal}
        eslt = compute_entry_sl_tp(df_work, zones or [], crossover, current_price)
        result["entry_sl_tp"] = eslt

    return result