"""Korelacja między sygnałami z tej samej grupy.

Dla sygnałów z tego samego dnia w tej samej grupie ustawia correlation_warning
(lista pozostałych symboli grupy z sygnałem). Sygnał nie jest ukrywany.
"""

from __future__ import annotations

from typing import Optional

from .config import GROUPS


def build_group_lookup() -> dict[str, str]:
    """Zwraca mapowanie symbol -> nazwa grupy."""
    lookup: dict[str, str] = {}
    for group_name, symbols in GROUPS.items():
        for sym in symbols:
            lookup[sym] = group_name
    return lookup


def correlation_warning(
    symbol: str,
    group_symbols_with_signal: list[str],
) -> Optional[list[str]]:
    """Zwraca listę pozostałych symboli z tej samej grupy, które mają sygnał,
    lub None gdy brak innych sygnałów w grupie."""
    others = [s for s in group_symbols_with_signal if s != symbol]
    return others if others else None