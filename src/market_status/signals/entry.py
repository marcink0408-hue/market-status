"""Entry — poziom wejścia do transakcji.

Każda strategia definiuje własny poziom wejścia. Warstwa dostarcza
wspólne narzędzia do wyznaczania entry na podstawie poziomów technicznych.
"""

from __future__ import annotations

from typing import Optional


def entry_from_level(
    level: float,
    buffer_atr: float,
    atr: float,
    direction: str,
) -> float:
    """Oblicza poziom wejścia z buforem ATR od poziomu technicznego.

    LONG: entry = level + buffer_atr * ATR (zlecenie STOP powyżej poziomu)
    SHORT: entry = level - buffer_atr * ATR (zlecenie STOP poniżej poziomu)
    """
    if direction == "LONG":
        return level + buffer_atr * atr
    if direction == "SHORT":
        return level - buffer_atr * atr
    return level


def calculate_rr(entry: float, stop_loss: float, tp1: float, direction: str) -> Optional[float]:
    """Oblicza stosunek zysku do ryzyka (RR) dla sygnału."""
    risk = abs(entry - stop_loss)
    if risk == 0:
        return None
    if direction == "LONG":
        reward = tp1 - entry
    else:
        reward = entry - tp1
    if reward <= 0:
        return None
    return round(reward / risk, 2)