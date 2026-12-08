"""Kierunek rynku — niezależne zagadnienie nr 1.

Kierunek jest wyznaczany na podstawie kontekstu D1 (SMA50/SMA200, EMA).
Nie zależy od triggera H1 ani gotowości do wejścia.
"""

from __future__ import annotations

from ..contracts import Direction, MarketContext


def market_direction(context: MarketContext) -> str:
    """Zwraca kierunek rynku z kontekstu D1.

    Zwraca LONG / SHORT / NONE. NONE oznacza brak wyraźnego kierunku,
    nie brak danych.
    """
    return context.trend_direction if context.trend_direction in (Direction.LONG, Direction.SHORT) else Direction.NONE


def direction_from_strategy_result(direction: str, trend_direction: str) -> str:
    """Łączy kierunek strategii z kierunkiem trendu.

    Jeśli strategia podaje kierunek zgodny z trendem — zwraca go.
    Jeśli strategia podaje kierunek sprzeczny z trendem — zwraca NONE (sprzeczność).
    Jeśli strategia nie podaje kierunku — zwraca kierunek trendu.
    """
    if direction not in (Direction.LONG, Direction.SHORT):
        return trend_direction
    if trend_direction == Direction.NONE:
        return direction
    if direction == trend_direction:
        return direction
    return Direction.NONE