"""Zmienność rynku — ATR, odchylenie standardowe, zakresy cenowe.

Oblicza wskaźniki zmienności używane do wyznaczania poziomów SL/TP
oraz oceny warunków rynkowych.
"""

from __future__ import annotations

import pandas as pd


def atr(df: pd.DataFrame, period: int = 14) -> pd.Series:
    """ATR (Wilder) — średni prawdziwy zakres.

    Obliczenie przyczynowe: używa prev_close.shift(1) — brak lookahead.
    """
    high = df["high"]
    low = df["low"]
    close = df["close"]
    prev_close = close.shift(1)
    tr = pd.concat(
        [high - low, (high - prev_close).abs(), (low - prev_close).abs()], axis=1
    ).max(axis=1)
    return tr.ewm(alpha=1 / period, adjust=False).mean()


def atr_last(df: pd.DataFrame, period: int = 14) -> float | None:
    """Wartość ATR na ostatniej zamkniętej świece."""
    if df.empty:
        return None
    atr_series = atr(df, period)
    val = atr_series.iloc[-1]
    import math

    if pd.isna(val):
        return None
    return float(val)


def price_range(df: pd.DataFrame, lookback: int = 20) -> tuple[float, float]:
    """Zwraca (highest_high, lowest_low) z ostatnich N świec."""
    if df.empty:
        return 0.0, 0.0
    window = df.iloc[-lookback:]
    return float(window["high"].max()), float(window["low"].min())


def volatility_regime(atr_pct: Optional[float]) -> str:
    """Klasyfikuje zmienność na podstawie ATR w % ceny.

    Zwraca: LOW / NORMAL / HIGH / EXTREME
    """
    if atr_pct is None:
        return "UNKNOWN"
    if atr_pct < 0.5:
        return "LOW"
    if atr_pct < 1.5:
        return "NORMAL"
    if atr_pct < 3.0:
        return "HIGH"
    return "EXTREME"