"""Detekcja trendu — kierunek rynku (LONG / SHORT / NONE).

Kierunek rynku jest wyznaczany na podstawie danych D1 (SMA50/SMA200,
EMA20/EMA50) i może być niezależny od gotowości do wejścia (trigger H1).
Brak triggera H1 nie oznacza automatycznie braku kierunku rynku.
"""

from __future__ import annotations

from typing import Optional

import pandas as pd

from ..contracts import Direction


def detect_trend_direction(df: pd.DataFrame) -> tuple[str, Optional[float]]:
    """Wykrywa kierunek trendu na podstawie SMA50/SMA200.

    Returns:
        (direction: LONG/SHORT/NONE, strength: 0.0-1.0 lub None)
    """
    if df.empty or "sma50" not in df.columns or "sma200" not in df.columns:
        return Direction.NONE, None

    i = len(df) - 1
    sma50 = df["sma50"].iloc[i]
    sma200 = df["sma200"].iloc[i]

    if pd.isna(sma50) or pd.isna(sma200):
        return Direction.NONE, None

    if sma50 > sma200:
        strength = min(1.0, abs(float(sma50 - sma200)) / float(sma200) * 100.0)
        return Direction.LONG, strength
    if sma50 < sma200:
        strength = min(1.0, abs(float(sma200 - sma50)) / float(sma200) * 100.0)
        return Direction.SHORT, strength
    return Direction.NONE, 0.0


def detect_trend_from_ema(df: pd.DataFrame) -> tuple[str, Optional[float]]:
    """Wykrywa kierunek trendu na podstawie EMA20/EMA50 (alternatywny filtr)."""
    if df.empty or "ema20" not in df.columns or "ema50" not in df.columns:
        return Direction.NONE, None

    i = len(df) - 1
    ema20 = df["ema20"].iloc[i]
    ema50 = df["ema50"].iloc[i]

    if pd.isna(ema20) or pd.isna(ema50):
        return Direction.NONE, None

    if ema20 > ema50:
        return Direction.LONG, None
    if ema20 < ema50:
        return Direction.SHORT, None
    return Direction.NONE, None


def is_trend_aligned(direction: str, trend_direction: str) -> bool:
    """Sprawdza czy kierunek sygnału jest zgodny z trendem rynku.

    NONE zawsze uznawane za niezwiązane z trendem (brak sprzeczności).
    """
    if trend_direction == Direction.NONE:
        return True
    return direction == Direction.NONE or direction == trend_direction