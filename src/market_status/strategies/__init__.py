"""Warstwa STRATEGIES — niezależne strategie, wspólny interfejs strategii,
rejestr strategii i jednoznaczne warunki generowania konfiguracji.

Każda strategia jest niezależna i ma własny interfejs evaluate(). Nie ma
narzuconego jednego typu zlecenia dla wszystkich strategii.

Zarejestrowane strategie (rejestrowane automatycznie w globalnym rejestrze):
- trend_pullback_ema  — kontynuacja trendu po korekcie (CONTINUATION)
- breakout_donchian   — wybicie z konsolidacji kanału Donchiana (BREAKOUT)
- pattern_inside_bar  — wybicie z formacji inside bar (PATTERN)
- ichi_supertrend     — Ichimoku + SuperTrend + EMA 65 (TREND)
"""

from .breakout_donchian import BreakoutDonchianStrategy
from .ichi_supertrend import IchiSuperTrendStrategy
from .pattern_inside_bar import PatternInsideBarStrategy
from .trend_pullback_ema import TrendPullbackEMAStrategy
from .registry import registry

# Rejestracja domyślnych strategii w centralnym rejestrze, aby silnik
# (MarketEngine) i warstwa RESEARCH miały z jakich strategii korzystać.
# Rejestr odrzuca duplikaty, więc ponowny import jest bezpieczny.
for _strategy in (
    TrendPullbackEMAStrategy(),
    BreakoutDonchianStrategy(),
    PatternInsideBarStrategy(),
    IchiSuperTrendStrategy(),
):
    try:
        registry.register(_strategy)
    except ValueError:
        # Już zarejestrowana (np. wielokrotny import) — ignorujemy.
        pass

__all__ = [
    "BreakoutDonchianStrategy",
    "IchiSuperTrendStrategy",
    "PatternInsideBarStrategy",
    "TrendPullbackEMAStrategy",
    "registry",
]