"""Strategia TREND_PULLBACK_EMA — kontynuacja trendu po korekce.

Problem rynkowy: rozpoznawanie końca korekty w ramach trendu D1 i powrotu ceny
w kierunku trendu głównego.

Dane: D1 (trend, ATR), H4 (struktura, swing low/high), H1 (trigger EMA20).
Typ: CONTINUATION. Wymaga wyraźnego trendu D1 — nie działa w RANGE.
"""

from __future__ import annotations

from typing import Optional

from ..contracts import (
    Direction,
    EvidenceStatus,
    IndicatorResult,
    MarketContext,
    MarketStructure,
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


class TrendPullbackEMAStrategy(Strategy):
    def __init__(
        self,
        strategy_id: str = "trend_pullback_ema",
        strategy_name: str = "Trend Pullback EMA",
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
        return StrategyType.CONTINUATION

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
        return ["SMA50", "SMA200", "ATR14", "EMA20"]

    @property
    def required_data(self) -> list[str]:
        return ["ohlc_d1", "ohlc_h4", "ohlc_h1"]

    @property
    def params(self) -> dict:
        return {
            "pullback_max_atr": 2.0,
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
        sma50 = _get_indicator(indicators, "SMA50", Timeframe.D1)
        sma200 = _get_indicator(indicators, "SMA200", Timeframe.D1)
        atr_d1 = _get_indicator(indicators, "ATR14", Timeframe.D1)
        trend_dir = ctx.trend_direction if ctx.trend_direction in (Direction.LONG, Direction.SHORT) else Direction.NONE

        cond_trend = trend_dir != Direction.NONE
        conditions.append(StrategyCondition(
            name="Wyraźny trend D1", met=cond_trend, weight=2.0,
            direction=trend_dir,
            description=f"trend={trend_dir}, sma50={sma50}, sma200={sma200}",
        ))
        if not cond_trend:
            rejection_reason = "Brak wyraźnego trendu D1"

        cond_atr = atr_d1 is not None and atr_d1 > 0
        conditions.append(StrategyCondition(
            name="ATR14(D1) > 0", met=cond_atr, weight=1.0,
            direction=None, description=f"atr14={atr_d1}",
        ))
        if not cond_atr:
            rejection_reason = rejection_reason or "Brak ATR14(D1)"

        if not cond_trend or not cond_atr:
            conformity = calculate_conformity(conditions)
            return StrategyResult(
                strategy_id=self.strategy_id, strategy_name=self.strategy_name,
                version=self._version, symbol=inputs.symbol,
                direction=Direction.NONE, conformity_pct=conformity["best_pct"],
                evidence_status=self._evidence, is_ready=False,
                rejection_reason=rejection_reason, confidence="LOW",
            )

        direction = trend_dir

        # STRUKTURA H4
        swing_high = structure.swing_high
        swing_low = structure.swing_low
        last_close_h4 = _get_candle_field(candles_h4, "close")

        if direction == Direction.LONG:
            cond_structure = swing_low is not None and last_close_h4 is not None and last_close_h4 > swing_low
            struct_desc = f"close={last_close_h4}, swing_low={swing_low}"
        else:
            cond_structure = swing_high is not None and last_close_h4 is not None and last_close_h4 < swing_high
            struct_desc = f"close={last_close_h4}, swing_high={swing_high}"

        conditions.append(StrategyCondition(
            name="Struktura H4", met=cond_structure, weight=2.0,
            direction=direction, description=struct_desc,
        ))
        if not cond_structure:
            rejection_reason = rejection_reason or "Struktura H4 unieważniona"

        pullback_depth = 0.0
        if direction == Direction.LONG and swing_low is not None and last_close_h4 is not None and atr_d1:
            pullback_depth = last_close_h4 - swing_low
            cond_depth = pullback_depth <= p["pullback_max_atr"] * atr_d1
        elif direction == Direction.SHORT and swing_high is not None and last_close_h4 is not None and atr_d1:
            pullback_depth = swing_high - last_close_h4
            cond_depth = pullback_depth <= p["pullback_max_atr"] * atr_d1
        else:
            cond_depth = False

        conditions.append(StrategyCondition(
            name=f"Głębokość korekty <= {p['pullback_max_atr']} * ATR",
            met=cond_depth, weight=1.5, direction=direction,
            description=f"depth={pullback_depth:.4f}",
        ))
        if not cond_depth:
            rejection_reason = rejection_reason or "Korekta zbyt głęboka"

        # AKTYWACJA H1
        ema20_h1 = _get_indicator(indicators, "EMA20", Timeframe.H1)
        last_close_h1 = _get_candle_field(candles_h1, "close")
        prev_close_h1 = _get_candle_field(candles_h1, "close", index=-2) if len(candles_h1) >= 2 else None

        if direction == Direction.LONG:
            cond_trigger = (ema20_h1 is not None and last_close_h1 is not None
                and prev_close_h1 is not None and prev_close_h1 < ema20_h1
                and last_close_h1 >= ema20_h1)
            trig_desc = f"close={last_close_h1}, prev={prev_close_h1}, ema20={ema20_h1}"
        else:
            cond_trigger = (ema20_h1 is not None and last_close_h1 is not None
                and prev_close_h1 is not None and prev_close_h1 > ema20_h1
                and last_close_h1 <= ema20_h1)
            trig_desc = f"close={last_close_h1}, prev={prev_close_h1}, ema20={ema20_h1}"

        conditions.append(StrategyCondition(
            name="Trigger H1: powrót do EMA20", met=cond_trigger, weight=2.5,
            direction=direction, description=trig_desc,
        ))
        if not cond_trigger:
            rejection_reason = rejection_reason or "Brak triggera H1"

        cond_ema = ema20_h1 is not None
        conditions.append(StrategyCondition(
            name="EMA20(H1)", met=cond_ema, weight=1.0, direction=direction,
            description=f"ema20={ema20_h1}",
        ))
        if not cond_ema:
            rejection_reason = rejection_reason or "Brak EMA20(H1)"

        # WYNIK
        conformity = calculate_conformity(conditions)
        best_pct = conformity["best_pct"]
        all_met = all(c.met for c in conditions if c.direction in (None, direction))
        is_ready = best_pct >= 100.0 and all_met

        entry: Optional[float] = None
        stop_loss: Optional[float] = None
        take_profit: Optional[float] = None

        if is_ready and direction != Direction.NONE and atr_d1 and ctx.last_close:
            last_close_d1 = ctx.last_close
            if direction == Direction.LONG:
                entry = ema20_h1 + p["entry_buffer_atr"] * atr_d1 if ema20_h1 else None
                sl_base = swing_low if swing_low is not None else last_close_d1 - p["sl_min_atr"] * atr_d1
                stop_loss = sl_base - p["sl_buffer_atr"] * atr_d1
                min_dist = p["sl_min_atr"] * atr_d1
                max_dist = p["sl_max_atr"] * atr_d1
                dist = entry - stop_loss
                if dist < min_dist:
                    stop_loss = entry - min_dist
                elif dist > max_dist:
                    stop_loss = entry - max_dist
                risk = entry - stop_loss
                take_profit = entry + p["rr"] * risk if risk > 0 else None
            else:
                entry = ema20_h1 - p["entry_buffer_atr"] * atr_d1 if ema20_h1 else None
                sl_base = swing_high if swing_high is not None else last_close_d1 + p["sl_min_atr"] * atr_d1
                stop_loss = sl_base + p["sl_buffer_atr"] * atr_d1
                min_dist = p["sl_min_atr"] * atr_d1
                max_dist = p["sl_max_atr"] * atr_d1
                dist = stop_loss - entry
                if dist < min_dist:
                    stop_loss = entry + min_dist
                elif dist > max_dist:
                    stop_loss = entry + max_dist
                risk = stop_loss - entry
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
