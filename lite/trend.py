# lite/trend.py
# pylint: disable=import-error
"""Indykatory trendu i regula kierunku dla lekkiego silnika (krok 1).

Regula trendu na interwale (trend_tf):
  UP   gdy close > EMA50 > EMA200
  DOWN gdy close < EMA50 < EMA200
  w przeciwnym razie RANGE
  za mało swiec -> UNKNOWN

Regula kierunku (1D + 4H):
  1D UP   + 4H UP   = LONG   (conviction wysoka)
  1D DOWN + 4H DOWN = SHORT  (conviction wysoka)
  1D RANGE + 4H UP/DOWN = kierunek z 4H (conviction niska)
  przeciwne 1D i 4H, trendowy 1D + RANGE 4H, RANGE+RANGE, UNKNOWN,
  lub nieaktualne dane = BRAK (conviction brak)

Wszystkie teksty reason po polsku. Obliczenia sa wsteczne (brak lookahead):
wartosc dla ostatniej swiecy zalezy tylko od swiec do niej wlacznie.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from lite.config import ATR_PERIOD, EMA_FAST, EMA_SLOW, MIN_CANDLES  # noqa: E402

UP = "UP"
DOWN = "DOWN"
RANGE = "RANGE"
UNKNOWN = "UNKNOWN"

LONG = "LONG"
SHORT = "SHORT"
BRAK = "BRAK"

CONVICTION_HIGH = "wysoka"
CONVICTION_LOW = "niska"
CONVICTION_NONE = "brak"


def ema(series: pd.Series, period: int) -> pd.Series:
    """EMA rekurencka (adjusted=False). Pierwsze wartosci az do period-1 sa NaN."""
    return series.ewm(span=period, adjust=False, min_periods=period).mean()


def atr(df: pd.DataFrame, period: int = ATR_PERIOD) -> pd.Series:
    """ATR wedlug Wildera.

    TR = max(high-low, |high-prev_close|, |low-prev_close|).
    Pierwsza wartosc ATR = srednia z pierwszych `period` wartosci TR,
    nastepnie ATR[i] = (ATR[i-1]*(period-1) + TR[i]) / period.
    """
    high = df["high"].astype("float64")
    low = df["low"].astype("float64")
    close = df["close"].astype("float64")
    prev_close = close.shift(1)

    tr = pd.concat(
        [high - low, (high - prev_close).abs(), (low - prev_close).abs()],
        axis=1,
    ).max(axis=1)

    out = pd.Series(np.nan, index=tr.index, dtype="float64")
    n = len(tr)
    if n > period:
        seed = tr.iloc[1 : period + 1].mean()  # TR jest poprawne od indeksu 1
        out.iloc[period] = seed
        for i in range(period + 1, n):
            out.iloc[i] = (out.iloc[i - 1] * (period - 1) + tr.iloc[i]) / period
    return out


def trend_tf(df: pd.DataFrame, tf: str = "1D") -> dict:
    """Trend na jednym interwale.

    Zwraca slownik: trend (UP/DOWN/RANGE/UNKNOWN), close, ema_fast,
    ema_slow, atr, candles, ok, reason (po polsku).
    """
    tf = tf.upper()
    min_n = int(MIN_CANDLES.get(tf, 0))
    n = int(len(df)) if df is not None else 0

    result = {
        "trend": UNKNOWN,
        "close": None,
        "ema_fast": None,
        "ema_slow": None,
        "atr": None,
        "candles": n,
        "ok": False,
        "reason": "",
    }

    if n < min_n:
        result["reason"] = (
            f"za malo swiec na {tf}: {n} < minimum {min_n}"
        )
        return result

    close = df["close"].iloc[-1]
    ema_fast = ema(df["close"], EMA_FAST).iloc[-1]
    ema_slow = ema(df["close"], EMA_SLOW).iloc[-1]
    atr_val = atr(df).iloc[-1]

    if pd.isna(close) or pd.isna(ema_fast) or pd.isna(ema_slow):
        result["reason"] = "nieprawidlowe wartosci indykatorów (NaN)"
        return result

    if close > ema_fast > ema_slow:
        trend = UP
    elif close < ema_fast < ema_slow:
        trend = DOWN
    else:
        trend = RANGE

    atr_float = float(atr_val) if not pd.isna(atr_val) else None
    result.update(
        trend=trend,
        close=float(close),
        ema_fast=float(ema_fast),
        ema_slow=float(ema_slow),
        atr=atr_float,
        ok=True,
        reason=(
            f"{tf} {trend}: close={close:.4f}, "
            f"EMA{EMA_FAST}={ema_fast:.4f}, EMA{EMA_SLOW}={ema_slow:.4f}"
        ),
    )
    return result


def direction(trend_1d: str, trend_4h: str, data_ok: bool) -> tuple[str, str, str]:
    """Kierunek pozycji z trendu 1D i 4H.

    Zwraca (direction, conviction, reason po polsku).
    """
    if not data_ok:
        return BRAK, CONVICTION_NONE, (
            "Dane nieaktualne lub niewystarczajace (data_ok=False)"
        )

    if trend_1d == UNKNOWN or trend_4h == UNKNOWN:
        return BRAK, CONVICTION_NONE, (
            "Brak wystarczajacych danych do wyznaczenia trendu (UNKNOWN)"
        )

    if trend_1d == UP and trend_4h == UP:
        return LONG, CONVICTION_HIGH, (
            "1D UP i 4H UP (close > EMA50 > EMA200 na obu interwalach)"
        )
    if trend_1d == DOWN and trend_4h == DOWN:
        return SHORT, CONVICTION_HIGH, (
            "1D DOWN i 4H DOWN (close < EMA50 < EMA200 na obu interwalach)"
        )
    if trend_1d == RANGE and trend_4h == UP:
        return LONG, CONVICTION_LOW, (
            "1D RANGE, 4H UP — kierunek wyznaczony przez 4H, niska convainction"
        )
    if trend_1d == RANGE and trend_4h == DOWN:
        return SHORT, CONVICTION_LOW, (
            "1D RANGE, 4H DOWN — kierunek wyznaczony przez 4H, niska convainction"
        )

    reasons = {
        (UP, DOWN): "Trendy przeciwne: 1D UP, 4H DOWN — brak kierunku",
        (DOWN, UP): "Trendy przeciwne: 1D DOWN, 4H UP — brak kierunku",
        (UP, RANGE): "1D UP, 4H RANGE — brak potwierdzenia kierunku na 4H",
        (DOWN, RANGE): "1D DOWN, 4H RANGE — brak potwierdzenia kierunku na 4H",
        (RANGE, RANGE): "1D RANGE i 4H RANGE — brak wyraźnego trendu",
    }
    key = (trend_1d, trend_4h)
    return BRAK, CONVICTION_NONE, reasons.get(
        key, "Brak warunkow dla kierunku LONG lub SHORT"
    )
