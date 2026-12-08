"""Gotowość do wejścia — niezależne zagadnienie nr 2.

Gotowość oznacza że wszystkie warunki strategii są spełnione (100% zgodność).
Nie zależy od kierunku rynku — strategia może być gotowa w obie strony.
"""

from __future__ import annotations

from ..contracts import SignalStatus, StrategyResult


def is_ready(result: StrategyResult) -> bool:
    """Czy strategia daje sygnał READY (100% zgodności warunków)."""
    return result.is_ready


def readiness_status(conformity_pct: float, threshold: float = 100.0) -> str:
    """Zwraca status gotowości na podstawie procentu zgodności.

    READY tylko przy osiągnięciu progu (domyślnie 100%).
    """
    if conformity_pct >= threshold:
        return SignalStatus.READY
    if conformity_pct >= 60.0:
        return "WATCH"
    return "NO_SETUP"