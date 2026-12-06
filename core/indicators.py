"""Wskaźniki przyczynowe (bez lookahead): EMA, ATR14 Wilder, Donchian 20."""

from __future__ import annotations

import pandas as pd

from .config import ATR_PERIOD, DONCHIAN, EMA_FAST, EMA_SLOW


def ema(series: pd.Series, period: int) -> pd.Series:
    """EMA z pandas ewm (adjust=False) — przyczynowe."""
    return series.ewm(span=period, adjust=False).mean()


def atr14(df: pd.DataFrame, period: int = ATR_PERIOD) -> pd.Series:
    """ATR Wilder — średnia prawdziwego zakresu."""
    high = df["high"]
    low = df["low"]
    close = df["close"]
    prev_close = close.shift(1)
    tr = pd.concat(
        [high - low, (high - prev_close).abs(), (low - prev_close).abs()], axis=1
    ).max(axis=1)
    return tr.ewm(alpha=1 / period, adjust=False).mean()


def donchian(df: pd.DataFrame, period: int = DONCHIAN) -> tuple[pd.Series, pd.Series]:
    """Donchian: najwyższy high i najniższy low z `period` swiecz POPRZEDZAJĄCYCH
    swiecę bieżącą (shift(1) przed rolling, więc brak lookahead)."""
    upper = df["high"].shift(1).rolling(window=period).max()
    lower = df["low"].shift(1).rolling(window=period).min()
    return upper, lower


def sma(series: pd.Series, period: int) -> pd.Series:
    """SMA prosta (średnia krocząca) — przyczynowa."""
    return series.rolling(window=period, min_periods=period).mean()


def rsi_wilder(series: pd.Series, period: int) -> pd.Series:
    """RSI z wygładzaniem Wildera (okres `period`), przyczynowy."""
    delta = series.diff()
    gain = delta.clip(lower=0.0)
    loss = (-delta).clip(lower=0.0)
    avg_gain = gain.ewm(alpha=1 / period, adjust=False, min_periods=period).mean()
    avg_loss = loss.ewm(alpha=1 / period, adjust=False, min_periods=period).mean()
    rs = avg_gain / avg_loss
    rsi = 100.0 - (100.0 / (1.0 + rs))
    return rsi


def add_indicators(df: pd.DataFrame) -> pd.DataFrame:
    """Dodaje do ramki: ema20, ema50, atr14, donchian_upper, donchian_lower."""
    df = df.copy()
    df["ema20"] = ema(df["close"], EMA_FAST)
    df["ema50"] = ema(df["close"], EMA_SLOW)
    df["atr14"] = atr14(df, ATR_PERIOD)
    dc_up, dc_low = donchian(df, DONCHIAN)
    df["donchian_upper"] = dc_up
    df["donchian_lower"] = dc_low
    return df