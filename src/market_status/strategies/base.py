"""Klasy bazowe strategii — implementacje wspólnej logiki dla konkretnych strategii.

Każda konkretna strategia dziedziczy po Strategy i implementuje evaluate().
Brak powielania obliczeń — wskaźniki pobierane z StrategyInput.
Klasy bazowe nie implementują jeszcze końcowych reguł handlowych — tylko
szablony dla rodzajów strategii (trend, wybicie).
"""

from __future__ import annotations

from ..contracts import (
    Direction,
    EvidenceStatus,
    IndicatorResult,
    MarketContext,
    MarketStructure,
    SignalStatus,
    StrategyInput,
    StrategyResult,
    StrategyType,
    Timeframe,
)
from .interface import Strategy, StrategyCondition, calculate_conformity


class BaseTrendStrategy(Strategy):
    """Bazowa strategia trendu — wyznacza kierunek na podstawie kontekstu rynku (D1).

    Nie generuje sygnału wejścia (tylko kierunek). Używana jako filtr
    dla strategii generujących sygnały.
    """

    def __init__(
        self,
        strategy_id: str,
        strategy_name: str,
        version: str = "1.0.0",
        evidence_status: str = EvidenceStatus.OBSERWACJA,
    ):
        self._id = strategy_id
        self._name = strategy_name
        self._version = version
        self._evidence = evidence_status

    @property
    def strategy_id(self) -> str:
        return self._id

    @property
    def strategy_name(self) -> str:
        return self._name

    @property
    def version(self) -> str:
        return self._version

    @property
    def strategy_type(self) -> str:
        return StrategyType.TREND

    @property
    def evidence_status(self) -> str:
        return self._evidence

    @property
    def supported_instruments(self):
        return None

    @property
    def supported_classes(self):
        return None

    @property
    def required_timeframes(self) -> list[str]:
        return [Timeframe.D1]

    @property
    def required_indicators(self) -> list[str]:
        return ["sma50", "sma200"]

    @property
    def required_data(self) -> list[str]:
        return ["ohlc_d1"]

    @property
    def params(self) -> dict:
        return {}

    @property
    def enabled(self) -> bool:
        return True

    def is_applicable(self, symbol: str) -> bool:
        return True

    def evaluate(self, inputs: StrategyInput) -> StrategyResult:
        ctx = inputs.market_context
        direction = ctx.trend_direction
        conditions = [
            StrategyCondition(
                name="Reżim zgodny z kierunkiem",
                met=ctx.trend_direction != Direction.NONE,
                weight=1.0,
                direction=ctx.trend_direction,
            ),
        ]
        conformity = calculate_conformity(conditions)

        return StrategyResult(
            strategy_id=self.strategy_id,
            strategy_name=self.strategy_name,
            version=self._version,
            symbol=inputs.symbol,
            direction=direction,
            conformity_pct=conformity["best_pct"],
            evidence_status=self._evidence,
            conditions_met=[c.name for c in conditions if c.met],
            conditions_missing=[c.name for c in conditions if not c.met],
            is_ready=conformity["best_pct"] >= 100.0,
        )


class BaseBreakoutStrategy(Strategy):
    """Bazowa strategia wybicia — generuje sygnał gdy cena blisko kanału Donchiana.

    Przykładowa implementacja — ma zostać rozwinięta w kolejnych krokach.
    Nie implementuje jeszcze ostatecznych reguł handlowych.
    """

    def __init__(
        self,
        strategy_id: str,
        strategy_name: str,
        version: str = "1.0.0",
        evidence_status: str = EvidenceStatus.OBSERWACJA,
    ):
        self._id = strategy_id
        self._name = strategy_name
        self._version = version
        self._evidence = evidence_status

    @property
    def strategy_id(self) -> str:
        return self._id

    @property
    def strategy_name(self) -> str:
        return self._name

    @property
    def version(self) -> str:
        return self._version

    @property
    def strategy_type(self) -> str:
        return StrategyType.BREAKOUT

    @property
    def evidence_status(self) -> str:
        return self._evidence

    @property
    def supported_instruments(self):
        return None

    @property
    def supported_classes(self):
        return None

    @property
    def required_timeframes(self) -> list[str]:
        return [Timeframe.D1, Timeframe.H4]

    @property
    def required_indicators(self) -> list[str]:
        return ["atr14", "donchian_upper", "donchian_lower"]

    @property
    def required_data(self) -> list[str]:
        return ["ohlc_d1", "ohlc_h4"]

    @property
    def params(self) -> dict:
        return {}

    @property
    def enabled(self) -> bool:
        return True

    def is_applicable(self, symbol: str) -> bool:
        return True

    def evaluate(self, inputs: StrategyInput) -> StrategyResult:
        ctx = inputs.market_context
        structure = inputs.market_structure

        conditions: list[StrategyCondition] = []

        # Warunek: cena blisko kluczowego poziomu (opór/wsparcie)
        near_level = False
        if ctx.last_close is not None and structure.key_resistance is not None:
            near_level = abs(ctx.last_close - structure.key_resistance) / ctx.last_close < 0.01
        conditions.append(
            StrategyCondition(
                name="Cena blisko poziomu kluczowego",
                met=near_level,
                weight=1.0,
                direction=ctx.trend_direction,
            )
        )

        # Warunek: NR7 wykryty na H4
        conditions.append(
            StrategyCondition(
                name="NR7 na H4",
                met=structure.nr7_detected,
                weight=1.0,
                direction=ctx.trend_direction,
            )
        )

        # Warunek: reżim zgodny z kierunkiem
        conditions.append(
            StrategyCondition(
                name="Reżim zgodny z kierunkiem",
                met=ctx.trend_direction != Direction.NONE,
                weight=1.0,
                direction=ctx.trend_direction,
            )
        )

        conformity = calculate_conformity(conditions)
        direction = conformity["best_direction"] if conformity["best_pct"] > 0 else Direction.NONE

        return StrategyResult(
            strategy_id=self.strategy_id,
            strategy_name=self.strategy_name,
            version=self._version,
            symbol=inputs.symbol,
            direction=direction,
            conformity_pct=conformity["best_pct"],
            evidence_status=self._evidence,
            conditions_met=[c.name for c in conditions if c.met],
            conditions_missing=[c.name for c in conditions if not c.met],
            is_ready=conformity["best_pct"] >= 100.0,
        )