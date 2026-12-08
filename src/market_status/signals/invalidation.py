"""Warunki unieważnienia sygnału — kiedy sygnał traci ważność.

Unieważnienie może nastąpić przez: wygaśnięcie czasowe, zmianę kierunku trendu,
przekroczenie maksymalnej liczby świec ważności, lub warunek specyficzny
dla strategii.
"""

from __future__ import annotations

from datetime import datetime, timedelta


def is_expired(
    signal_bar_time: datetime,
    valid_bars: int,
    current_time: Optional[datetime] = None,
) -> bool:
    """Sprawdza czy sygnał wygasł po valid_bars świecach.

    Na D1 zakładamy że valid_bars to liczba dni handlowych.
    """
    if current_time is None:
        current_time = datetime.now()
    expiry = signal_bar_time + timedelta(days=valid_bars)
    return current_time > expiry


def invalidation_on_trend_reversal(
    current_direction: str,
    signal_direction: str,
) -> bool:
    """Sygnał jest unieważniony jeśli trend odwrócił się w przeciwną stronę."""
    if current_direction not in ("LONG", "SHORT"):
        return False
    return current_direction != signal_direction


def build_invalidation_reason(
    expired: bool,
    trend_reversed: bool,
    custom: Optional[str] = None,
) -> Optional[str]:
    """Buduje czytelny powód unieważnienia sygnału."""
    reasons: list[str] = []
    if expired:
        reasons.append("Wygasł ważności")
    if trend_reversed:
        reasons.append("Odwrócenie trendu")
    if custom:
        reasons.append(custom)
    return "; ".join(reasons) if reasons else None