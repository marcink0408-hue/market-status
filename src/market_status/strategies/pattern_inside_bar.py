"""Strategia PATTERN_INSIDE_BAR — wybicie z inside bar."""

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


class PatternInsideBarStrategy(Strategy):
    def __init__(
        self,
        strategy_id: str = "pattern_inside_bar",
        strategy_name: str = "Pattern Inside Bar",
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
        return StrategyType.PATTERN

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
        return ["ATR14", "SMA50", "SMA200"]

    @property
    def required_data(self) -> list[str]:
        return ["ohlc_d1", "ohlc_h4", "ohlc_h1"]

    @property
    def params(self) -> dict:
        return {
            "max_range_atr": 0.5,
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

        if cond_trend:
            direction = trend_dir

        # INSIDE BAR H4
        if len(candles_h4) < 2:
            conditions.append(StrategyCondition(
                name="Inside bar H4", met=False, weight=2.5,
                direction=None, description="Za mało świec H4",
            ))
            rejection_reason = rejection_reason or "Za mało danych H4"
            conformity = calculate_conformity(conditions)
            return StrategyResult(
                strategy_id=self.strategy_id, strategy_name=self.strategy_name,
                version=self._version, symbol=inputs.symbol,
                direction=Direction.NONE, conformity_pct=conformity["best_pct"],
                evidence_status=self._evidence, is_ready=False,
                rejection_reason=rejection_reason, confidence="LOW",
            )

        last_high = _get_candle_field(candles_h4, "high")
        last_low = _get_candle_field(candles_h4, "low")
        prev_high = _get_candle_field(candles_h4, "high", index=-2)
        prev_low = _get_candle_field(candles_h4, "low", index=-2)

        is_inside_bar = False
        if last_high is not None and last_low is not None and prev_high is not None and prev_low is not None:
            is_inside_bar = last_high <= prev_high and last_low >= prev_low

        conditions.append(StrategyCondition(
            name="Inside bar H4", met=is_inside_bar, weight=2.5,
            direction=None, description=f"last_h={last_high}, last_l={last_low}, prev_h={prev_high}, prev_l={prev_low}",
        ))
        if not is_inside_bar:
            rejection_reason = rejection_reason or "Brak inside bar H4"

        inside_range = 0.0
        cond_range = False
        if is_inside_bar and atr_d1 and last_high is not None and last_low is not None:
            inside_range = last_high - last_low
            cond_range = inside_range <= p["max_range_atr"] * atr_d1

        conditions.append(StrategyCondition(
            name=f"Zakres inside bar <= {p['max_range_atr']} * ATR",
            met=cond_range, weight=1.5, direction=None,
            description=f"range={inside_range:.4f}",
        ))
        if not cond_range:
            rejection_reason = rejection_reason or "Zakres inside bar zbyt szeroki"

        # AKTYWACJA H1
        last_close_h1 = _get_candle_field(candles_h1, "close")
        prev_close_h1 = _get_candle_field(candles_h1, "close", index=-2) if len(candles_h1) >= 2 else None

        cond_trigger_long = False
        cond_trigger_short = False
        trig_desc = ""

        if is_inside_bar and prev_high is not None and prev_low is not None:
            if direction == Direction.LONG or direction == Direction.NONE:
                cond_trigger_long = (last_close_h1 is not None and prev_close_h1 is not None
                    and prev_close_h1 <= prev_high and last_close_h1 > prev_high)
            if direction == Direction.SHORT or direction == Direction.NONE:
                cond_trigger_short = (last_close_h1 is not None and prev_close_h1 is not None
                    and prev_close_h1 >= prev_low and last_close_h1 < prev_low)

        if cond_trigger_long:
            direction = Direction.LONG
            trig_desc = f"close={last_close_h1}, prev_high={prev_high} -> LONG"
        elif cond_trigger_short:
            direction = Direction.SHORT
            trig_desc = f"close={last_close_h1}, prev_low={prev_low} -> SHORT"

        cond_trigger = cond_trigger_long or cond_trigger_short
        conditions.append(StrategyCondition(
            name="Trigger H1: wybicie inside bar", met=cond_trigger, weight=3.0,
            direction=direction, description=trig_desc,
        ))
        if not cond_trigger:
            rejection_reason = rejection_reason or "Brak triggera H1"

        if cond_trend and direction != Direction.NONE and direction != trend_dir:
            rejection_reason = rejection_reason or f"Wybicie {direction} sprzeczne z trendem D1 {trend_dir}"
            direction = Direction.NONE
            cond_trigger = False

        # WYNIK
        conformity = calculate_conformity(conditions)
        best_pct = conformity["best_pct"]
        all_met = all(c.met for c in conditions if c.direction in (None, direction))
        is_ready = best_pct >= 100.0 and all_met and direction != Direction.NONE

        entry: Optional[float] = None
        stop_loss: Optional[float] = None
        take_profit: Optional[float] = None

        if is_ready and direction != Direction.NONE and atr_d1:
            if direction == Direction.LONG:
                level = prev_high if prev_high is not None else last_high
                entry = level + p["entry_buffer_atr"] * atr_d1
                sl_base = last_low if last_low is not None else (prev_low if prev_low is not None else level - 2.0 * atr_d1)
                stop_loss = sl_base - p["sl_buffer_atr"] * atr_d1
            else:
                level = prev_low if prev_low is not None else last_low
                entry = level - p["entry_buffer_atr"] * atr_d1
                sl_base = last_high if last_high is not None else (prev_high if prev_high is not None else level + 2.0 * atr_d1)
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
