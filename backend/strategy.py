"""Pobieranie danych, wskaźniki i sygnał EMA 9/107 + SuperTrend 17/4 (H1)."""

from datetime import datetime, timedelta, timezone

import pandas as pd
import yfinance as yf

from .config import (
    ATR_PERIOD,
    EMA_FAST,
    EMA_SLOW,
    INTERVAL,
    MIN_CANDLES,
    PERIOD,
    SL_ATR_MULT,
    SUPER_TREND_MULT,
    SUPER_TREND_PERIOD,
    TP_RR,
)

STATUS_BRAK_DANYCH = "BRAK DANYCH"
MAX_FETCH_ATTEMPTS = 3

PRICE_4_DECIMALS = {"EURUSD", "EURPLN", "USDPLN"}


def fetch_data(provider_symbol: str) -> pd.DataFrame | None:
    now = datetime.now(timezone.utc)
    last_error = None

    for attempt in range(MAX_FETCH_ATTEMPTS):
        try:
            ticker = yf.Ticker(provider_symbol)
            df = ticker.history(interval=INTERVAL, period=PERIOD)

            if df is None or df.empty:
                last_error = "pusta odpowiedź"
                continue

            if len(df) < MIN_CANDLES:
                end = now
                start = end - timedelta(days=180)
                df2 = ticker.history(interval=INTERVAL, start=start, end=end)
                if df2 is not None and not df2.empty and len(df2) > len(df):
                    df = df2

            if df is None or df.empty or len(df) < MIN_CANDLES:
                last_error = f"za mało świec ({len(df) if df is not None else 0})"
                continue

            df = df[["Open", "High", "Low", "Close"]].copy()
            df.index = pd.to_datetime(df.index)
            df = df[~df.index.duplicated(keep="first")]
            df = df.sort_index()
            df = df.dropna(subset=["Open", "High", "Low", "Close"])
            df = df[(df["Open"] > 0) & (df["High"] > 0) & (df["Low"] > 0) & (df["Close"] > 0)]
            df = df[df["High"] >= df["Low"]]

            df = df[df.index + pd.Timedelta(hours=1) <= now]

            if len(df) < MIN_CANDLES:
                last_error = f"za mało zamkniętych świec ({len(df)})"
                continue

            return df

        except Exception as exc:
            last_error = str(exc)

    return None


def _wilder_atr(df: pd.DataFrame, period: int = ATR_PERIOD) -> pd.Series:
    high = df["High"]
    low = df["Low"]
    close = df["Close"]
    prev_close = close.shift(1)
    tr = pd.concat(
        [high - low, (high - prev_close).abs(), (low - prev_close).abs()], axis=1
    ).max(axis=1)
    return tr.ewm(alpha=1.0 / period, adjust=False).mean()


def _supertrend(df: pd.DataFrame, period: int = SUPER_TREND_PERIOD, mult: float = SUPER_TREND_MULT):
    atr = _wilder_atr(df, period)
    hl2 = (df["High"] + df["Low"]) / 2.0
    upper_raw = hl2 + mult * atr
    lower_raw = hl2 - mult * atr

    n = len(df)
    upper = [0.0] * n
    lower = [0.0] * n
    trend = [0] * n
    st = [0.0] * n

    for i in range(n):
        if i == 0:
            upper[i] = float(upper_raw.iloc[i])
            lower[i] = float(lower_raw.iloc[i])
            trend[i] = 1
            st[i] = lower[i]
            continue

        prev_close = float(df["Close"].iloc[i - 1])
        prev_upper = upper[i - 1]
        prev_lower = lower[i - 1]
        prev_trend = trend[i - 1]

        curr_upper = float(upper_raw.iloc[i])
        curr_lower = float(lower_raw.iloc[i])

        if prev_close > prev_upper:
            upper[i] = curr_upper
        else:
            upper[i] = min(curr_upper, prev_upper)

        if prev_close < prev_lower:
            lower[i] = curr_lower
        else:
            lower[i] = max(curr_lower, prev_lower)

        curr_close = float(df["Close"].iloc[i])
        if prev_trend == 1:
            if curr_close <= prev_lower:
                trend[i] = -1
                st[i] = upper[i]
            else:
                trend[i] = 1
                st[i] = lower[i]
        else:
            if curr_close >= prev_upper:
                trend[i] = 1
                st[i] = lower[i]
            else:
                trend[i] = -1
                st[i] = upper[i]

    return (
        pd.Series(st, index=df.index),
        pd.Series(trend, index=df.index),
        pd.Series(st, index=df.index),
    )


def compute_indicators(df: pd.DataFrame) -> dict:
    closes = df["Close"]
    ema_fast = closes.ewm(span=EMA_FAST, adjust=False).mean()
    ema_slow = closes.ewm(span=EMA_SLOW, adjust=False).mean()
    atr = _wilder_atr(df, ATR_PERIOD)
    st_value, st_trend, st_line = _supertrend(df)

    last = {
        "close": float(closes.iloc[-1]),
        "ema_fast": float(ema_fast.iloc[-1]),
        "ema_slow": float(ema_slow.iloc[-1]),
        "atr": float(atr.iloc[-1]),
        "st_value": float(st_value.iloc[-1]),
        "st_trend": int(st_trend.iloc[-1]),
        "candle_time": df.index[-1],
    }
    prev = {
        "ema_fast": float(ema_fast.iloc[-2]),
        "ema_slow": float(ema_slow.iloc[-2]),
    }
    return {"last": last, "prev": prev}


def compute_signal(df: pd.DataFrame) -> dict | None:
    if len(df) < max(EMA_SLOW, ATR_PERIOD, SUPER_TREND_PERIOD) + 2:
        return None

    ind = compute_indicators(df)
    last = ind["last"]
    prev = ind["prev"]

    close = last["close"]
    ema_fast = last["ema_fast"]
    ema_slow = last["ema_slow"]
    prev_fast = prev["ema_fast"]
    prev_slow = prev["ema_slow"]
    st_trend = last["st_trend"]
    st_line = last["st_value"]

    direction = None
    if ema_fast > ema_slow and prev_fast <= prev_slow and st_trend == 1 and close > st_line:
        direction = "LONG"
    elif ema_fast < ema_slow and prev_fast >= prev_slow and st_trend == -1 and close < st_line:
        direction = "SHORT"

    if direction is None:
        return None

    atr = last["atr"]
    entry = close
    risk = SL_ATR_MULT * atr

    if direction == "LONG":
        sl = entry - risk
        tp = entry + TP_RR * risk
    else:
        sl = entry + risk
        tp = entry - TP_RR * risk

    return {
        "direction": direction,
        "entry": round(entry, 6),
        "sl": round(sl, 6),
        "tp": round(tp, 6),
        "rr": TP_RR,
        "candle_time": last["candle_time"],
        "ema_fast": round(ema_fast, 6),
        "ema_slow": round(ema_slow, 6),
        "st_trend": st_trend,
        "st_line": round(st_line, 6),
        "atr": round(atr, 6),
    }


def format_price(value: float | None, instrument_name: str) -> str:
    if value is None:
        return "—"
    if instrument_name in PRICE_4_DECIMALS:
        return f"{value:.4f}"
    return f"{value:.2f}"