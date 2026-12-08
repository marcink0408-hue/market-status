"""Poziomy techniczne — Donchian, pivoty Fibonacciego, poziomy wsparcia/oporu.

Centralne miejsce obliczania poziomów technicznych używanych przez
strategie i sygnały.
"""

from __future__ import annotations

from typing import Optional

import pandas as pd


def donchian_channel(df: pd.DataFrame, period: int = 20, shift: int = 1) -> tuple[pd.Series, pd.Series]:
    """Kanał Donchiana — górna i dolna granica z okresu N.

    shift=1 oznacza obliczenie na zamkniętej świecy poprzedniej (przyczynowo).
    """
    upper = df["high"].rolling(window=period, min_periods=period).max().shift(shift)
    lower = df["low"].rolling(window=period, min_periods=period).min().shift(shift)
    return upper, lower


def donchian_last(df: pd.DataFrame, period: int = 20) -> tuple[Optional[float], Optional[float]]:
    """Ostatnie wartości kanału Donchiana."""
    if df.empty:
        return None, None
    upper, lower = donchian_channel(df, period)
    return (
        float(upper.iloc[-1]) if pd.notna(upper.iloc[-1]) else None,
        float(lower.iloc[-1]) if pd.notna(lower.iloc[-1]) else None,
    )


def fibonacci_pivots(
    high: float,
    low: float,
    close: float,
    week_start: Optional[str] = None,
    week_end: Optional[str] = None,
) -> dict[str, Optional[float]]:
    """Pivoty Fibonacciego dla poprzedniego tygodnia.

    PP = (H + L + C) / 3
    R1 = PP + (H - L) * 0.382, R2 = PP + (H - L) * 0.618, R3 = PP + (H - L) * 1.0
    S1 = PP - (H - L) * 0.382, S2 = PP - (H - L) * 0.618, S3 = PP - (H - L) * 1.0
    """
    rng = high - low
    pp = (high + low + close) / 3.0
    return {
        "PP": pp,
        "R1": pp + rng * 0.382,
        "R2": pp + rng * 0.618,
        "R3": pp + rng * 1.0,
        "S1": pp - rng * 0.382,
        "S2": pp - rng * 0.618,
        "S3": pp - rng * 1.0,
        "week_start": week_start,
        "week_end": week_end,
    }


def nearest_level(price: float, levels: list[Optional[float]], max_distance: Optional[float] = None) -> Optional[float]:
    """Znajduje najbliższy poziom z listy do podanej ceny.

    Pomija None. Opcjonalnie filtruje po maksymalnej odległości.
    """
    valid = [l for l in levels if l is not None]
    if not valid:
        return None
    nearest = min(valid, key=lambda l: abs(l - price))
    if max_distance is not None and abs(nearest - price) > max_distance:
        return None
    return nearest