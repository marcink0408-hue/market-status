"""Strategia BREAKOUT_DONCHIAN — wybicie z konsolidacji."""

from __future__ import annotations

from typing import Optional

from ..contracts import (
    Direction,
    EvidenceStatus,
    IndicatorResult,
    StrategyInput,
    StrategyResult,
    StrategyType,
    Timeframe,
)
from .interface import Strategy, StrategyCondition, calculate_conformity


def _get_indicator(indicators: list[IndicatorResult], name: str, timeframe: str) -> Optional[float]:
    for ind in indicators:
        if ind.name == name and ind.timeframe == timeframe and ind.is_valid:
            return ind.value
    return None


def _get_candle_field(candles: list, field: str, index: int = -1) -> Optional[float]:
    if not candles or index >= len(candles) or index < -len(candles):
        return None
    try:
        val = getattr(candles[index], field)
        return float(val) if val is not None else None
    except Exception:
        return None


class BreakoutDonchianStrategy(Strategy):
    def __init__(
        self,
        strategy_id: str = "breakout_donchian",
        strategy_name: str = "Breakout Donchian",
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
    def supported_instruments(self) -> Optional[list[str]]:
        return None

    @property
    def supported_classes(self) -> Optional[list[str]]:
        return None

    @property
    def required_timeframes(self) -> list[str]:
        return [Timeframe.D1, Timeframe.H4, Timeframe.H1]

    @property
    def required_indicators(self) -> list[str]:
        return ["ATR14", "donchian_upper", "donchian_lower", "SMA50", "SMA200"]

    @property
    def required_data(self) -> list[str]:
        return ["ohlc_d1", "ohlc_h4", "ohlc_h1"]

    @property
    def params(self) -> dict:
        return {
            "proximity_atr": 0.5,
            "entry_buffer_atr": 0.1,
            "sl_buffer_atr": 0.2,
            "sl_min_atr": 1.0,
            "sl_max_atr": 3.0,
            "rr": 2.0,
        }

    @property
    def enabled(self) -> bool:
        return True

    def is_applicable(self, symbol: str) -> bool:
        return True

    def evaluate(self, inputs: StrategyInput) -> StrategyResult:
        ctx = inputs.market_context
        structure = inputs.market_structure
        indicators = inputs.indicators
        candles_h4 = inputs.candles_h4
        candles_h1 = inputs.candles_h1

        p = self.params
        direction = Direction.NONE
        conditions: list[StrategyCondition] = []
        rejection_reason: Optional[str] = None

        # KONTEKST D1
        atr_d1 = _get_indicator(indicators, "ATR14", Timeframe.D1)
        sma50 = _get_indicator(indicators, "SMA50", Timeframe.D1)
        sma200 = _get_indicator(indicators, "SMA200", Timeframe.D1)
        trend_dir = ctx.trend_direction if ctx.trend_direction in (Direction.LONG, Direction.SHORT) else Direction.NONE

        cond_atr = atr_d1 is not None and atr_d1 > 0
        conditions.append(StrategyCondition(
            name="ATR14(D1) > 0", met=cond_atr, weight=2.0,
            direction=None, description=f"atr14={atr_d1}",
        ))
        if not cond_atr:
            rejection_reason = "Brak ATR14(D1)"

        cond_trend = trend_dir != Direction.NONE
        conditions.append(StrategyCondition(
            name="Trend D1 (filtr)", met=cond_trend, weight=1.0,
            direction=trend_dir, description=f"trend={trend_dir}",
        ))

        if not cond_atr:
            conformity = calculate_conformity(conditions)
            return StrategyResult(
                strategy_id=self.strategy_id, strategy_name=self.strategy_name,
                version=self._version, symbol=inputs.symbol,
                direction=Direction.NONE, conformity_pct=conformity["best_pct"],
                evidence_status=self._evidence, is_ready=False,
                rejection_reason=rejection_reason, confidence="LOW",
            )

        preferred_direction = trend_dir

        # STRUKTURA H4
        donchian_upper = _get_indicator(indicators, "donchian_upper", Timeframe.H4)
        donchian_lower = _get_indicator(indicators, "donchian_lower", Timeframe.H4)
        last_close_h4 = _get_candle_field(candles_h4, "close")
        last_high_h4 = _get_candle_field(candles_h4, "high")
        last_low_h4 = _get_candle_field(candles_h4, "low")
        swing_high = structure.swing_high
        swing_low = structure.swing_low

        near_upper = False
        near_lower = False
        if atr_d1 and donchian_upper is not None and last_close_h4 is not None:
            near_upper = abs(last_close_h4 - donchian_upper) <= p["proximity_atr"] * atr_d1
        if atr_d1 and donchian_lower is not None and last_close_h4 is not None:
            near_lower = abs(last_close_h4 - donchian_lower) <= p["proximity_atr"] * atr_d1

        cond_proximity = near_upper or near_lower
        conditions.append(StrategyCondition(
            name="Cena blisko Donchiana(H4)", met=cond_proximity, weight=2.0,
            direction=Direction.LONG if near_upper else (Direction.SHORT if near_lower else None),
            description=f"close={last_close_h4}, upper={donchian_upper}, lower={donchian_lower}",
        ))
        if not cond_proximity:
            rejection_reason = rejection_reason or "Cena daleko od Donchiana"

        breakout_upper = last_high_h4 is not None and donchian_upper is not None and last_high_h4 > donchian_upper
        breakout_lower = last_low_h4 is not None and donchian_lower is not None and last_low_h4 < donchian_lower
        cond_breakout = breakout_upper or breakout_lower
        conditions.append(StrategyCondition(
            name="Wybicie poza Donchian(H4)", met=cond_breakout, weight=2.0,
            direction=Direction.LONG if breakout_upper else (Direction.SHORT if breakout_lower else None),
            description=f"high={last_high_h4}, low={last_low_h4}",
        ))
        if not cond_breakout:
            rejection_reason = rejection_reason or "Brak wybicia poza Donchian"

        if breakout_upper:
            direction = Direction.LONG
        elif breakout_lower:
            direction = Direction.SHORT
        elif preferred_direction != Direction.NONE:
            direction = preferred_direction

        # AKTYWACJA H1
        last_close_h1 = _get_candle_field(candles_h1, "close")
        prev_close_h1 = _get_candle_field(candles_h1, "close", index=-2) if len(candles_h1) >= 2 else None

        cond_trigger = False
        trig_desc = ""
        if direction == Direction.LONG and donchian_upper is not None:
            cond_trigger = (last_close_h1 is not None and prev_close_h1 is not None
                and prev_close_h1 <= donchian_upper and last_close_h1 > donchian_upper)
            trig_desc = f"close={last_close_h1}, prev={prev_close_h1}, upper={donchian_upper}"
        elif direction == Direction.SHORT and donchian_lower is not None:
            cond_trigger = (last_close_h1 is not None and prev_close_h1 is not None
                and prev_close_h1 >= donchian_lower and last_close_h1 < donchian_lower)
            trig_desc = f"close={last_close_h1}, prev={prev_close_h1}, lower={donchian_lower}"

        conditions.append(StrategyCondition(
            name="Trigger H1: wybicie Donchiana", met=cond_trigger, weight=3.0,
            direction=direction, description=trig_desc,
        ))
        if not cond_trigger:
            rejection_reason = rejection_reason or "Brak triggera H1"

        # WYNIK
        conformity = calculate_conformity(conditions)
        best_pct = conformity["best_pct"]
        all_met = all(c.met for c in conditions if c.direction in (None, direction))
        is_ready = best_pct >= 100.0 and all_met

        entry: Optional[float] = None
        stop_loss: Optional[float] = None
        take_profit: Optional[float] = None

        if is_ready and direction != Direction.NONE and atr_d1:
            if direction == Direction.LONG:
                level = donchian_upper if donchian_upper is not None else last_close_h4
                entry = level + p["entry_buffer_atr"] * atr_d1
                sl_base = donchian_lower if donchian_lower is not None else (swing_low if swing_low is not None else level - 2.0 * atr_d1)
                stop_loss = sl_base - p["sl_buffer_atr"] * atr_d1
            else:
                level = donchian_lower if donchian_lower is not None else last_close_h4
                entry = level - p["entry_buffer_atr"] * atr_d1
                sl_base = donchian_upper if donchian_upper is not None else (swing_high if swing_high is not None else level + 2.0 * atr_d1)
                stop_loss = sl_base + p["sl_buffer_atr"] * atr_d1

            min_dist = p["sl_min_atr"] * atr_d1
            max_dist = p["sl_max_atr"] * atr_d1
            dist = abs(entry - stop_loss)
            if dist < min_dist:
                stop_loss = entry - min_dist if direction == Direction.LONG else entry + min_dist
            elif dist > max_dist:
                stop_loss = entry - max_dist if direction == Direction.LONG else entry + max_dist

            risk = abs(entry - stop_loss)
            if direction == Direction.LONG:
                take_profit = entry + p["rr"] * risk if risk > 0 else None
            else:
                take_profit = entry - p["rr"] * risk if risk > 0 else None

        signal: Optional[dict] = None
        if entry is not None and stop_loss is not None and take_profit is not None:
            signal = {
                "entry": round(entry, 5),
                "stop_loss": round(stop_loss, 5),
                "take_profit": round(take_profit, 5),
                "atr": round(atr_d1, 5) if atr_d1 else None,
                "rr": p["rr"],
                "direction": direction,
            }

        confidence = "HIGH" if is_ready else ("MEDIUM" if best_pct >= 60.0 else "LOW")

        return StrategyResult(
            strategy_id=self.strategy_id, strategy_name=self.strategy_name,
            version=self._version, symbol=inputs.symbol,
            direction=direction, conformity_pct=best_pct,
            evidence_status=self._evidence, is_ready=is_ready,
            conditions_met=[c.name for c in conditions if c.met],
            conditions_missing=[c.name for c in conditions if not c.met],
            signal=signal,
            rejection_reason=rejection_reason if not is_ready else None,
            confidence=confidence,
        )
