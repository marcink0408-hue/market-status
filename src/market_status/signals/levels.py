"""SL, TP1, TP2 — poziomy wyjścia i zarządzanie ryzykiem na poziomie sygnału.

Stop Loss i Take Profit są liczane od poziomu wejścia z uwzględnieniem ATR.
Nie ma narzuconego jednego typu zlecenia dla wszystkich strategii.
"""

from __future__ import annotations

from typing import Optional


def stop_loss_from_atr(
    entry: float,
    atr: float,
    sl_atr_multiplier: float,
    direction: str,
) -> float:
    """Oblicza Stop Loss na podstawie ATR.

    LONG: stop = entry - sl_atr_multiplier * ATR
    SHORT: stop = entry + sl_atr_multiplier * ATR
    """
    if direction == "LONG":
        return entry - sl_atr_multiplier * atr
    if direction == "SHORT":
        return entry + sl_atr_multiplier * atr
    return entry


def tp_from_rr(
    entry: float,
    stop_loss: float,
    rr: float,
    direction: str,
) -> float:
    """Oblicza Take Profit na podstawie RR i odległości do SL."""
    risk = abs(entry - stop_loss)
    if direction == "LONG":
        return entry + risk * rr
    if direction == "SHORT":
        return entry - risk * rr
    return entry


def tp1_tp2_from_entry(
    entry: float,
    stop_loss: float,
    rr1: float,
    rr2: float,
    direction: str,
) -> tuple[Optional[float], Optional[float]]:
    """Oblicza TP1 i TP2 na podstawie dwóch różnych poziomów RR."""
    tp1 = tp_from_rr(entry, stop_loss, rr1, direction)
    tp2 = tp_from_rr(entry, stop_loss, rr2, direction)
    return tp1, tp2