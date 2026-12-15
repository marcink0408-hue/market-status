"""Warstwa STRATEGIES — pojedyncza strategia ICHI + EMA65 + SuperTrend.

W nowej wersji Market Status pozostaje wyłącznie jedna strategia:

ICHI + EMA65 + SUPERTREND (`ichi_supertrend`) — Ichimoku Kinko Hyo
(9/26/52/26) + SuperTrend (ATR 17 × 4) + EMA 65 z ośmioma etapami
rozwoju setupu.

Pozostałe trzy strategie (trend_pullback_ema, breakout_donchian,
pattern_inside_bar) zostały usunięte — nie są częścią tej wersji
aplikacji i nie są rejestrowane w rejestrze.
"""

from .ichi_supertrend import IchiSuperTrendStrategy
from .registry import registry

# Rejestracja jedynej obsługiwanej strategii w centralnym rejestrze,
# aby silnik (MarketEngine) i warstwa RESEARCH miały z czego korzystać.
# Rejestr odrzuca duplikaty, więc ponowny import jest bezpieczny.
for _strategy in (
    IchiSuperTrendStrategy(),
):
    try:
        registry.register(_strategy)
    except ValueError:
        # Już zarejestrowana (np. wielokrotny import) — ignorujemy.
        pass

__all__ = [
    "IchiSuperTrendStrategy",
    "registry",
]