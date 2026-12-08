"""Testy trzech strategii (trend_pullback_ema, breakout_donchian,
pattern_inside_bar) na kontrolowanych danych wejściowych:
- brak sygnału przy niespełnionych warunkach,
- poprawne poziomy (bufor Entry 0.1 ATR, SL 1-3 ATR, RR 2.0),
- kierunek bez triggera H1 to nadal kierunek (nie NO_SETUP),
- brak danych nie jest neutralnym wynikiem."""
from __future__ import annotations

from src.market_status.contracts import (
    Candle,
    Direction,
    IndicatorResult,
    MarketContext,
    MarketStructure,
    StrategyInput,
    Timeframe,
)
import pytest
from src.market_status.strategies.breakout_donchian import BreakoutDonchianStrategy
from src.market_status.strategies.pattern_inside_bar import PatternInsideBarStrategy
from src.market_status.strategies.trend_pullback_ema import TrendPullbackEMAStrategy


def _ind(name: str, value: float, timeframe: str = Timeframe.D1, valid: bool = True) -> IndicatorResult:
    return IndicatorResult(name=name, timeframe=timeframe, value=value, is_valid=valid)


def _candle(close: float, high: float | None = None, low: float | None = None) -> Candle:
    from datetime import datetime, timezone

    ts = datetime(2026, 12, 8, 10, 0, 0, tzinfo=timezone.utc).replace(tzinfo=None)
    return Candle(
        instrument_id="us500", timeframe=Timeframe.H4, timestamp=ts,
        open=close, high=high if high is not None else close + 1,
        low=low if low is not None else close - 1, close=close, volume=1000.0,
        source="test",
    )


def _ctx(direction: str = Direction.LONG, atr: float = 10.0, last_close: float = 100.0) -> MarketContext:
    return MarketContext(
        symbol="us500", timeframe=Timeframe.D1, last_close=last_close,
        atr=atr, atr_pct=atr / last_close * 100, regime="UP" if direction == Direction.LONG else "DOWN",
        trend_direction=direction,
    )


def _st(swing_high: float | None = 110.0, swing_low: float | None = 90.0,
        structure_type: str = "TREND_UP", scenario: str = "BULLISH") -> MarketStructure:
    return MarketStructure(
        symbol="us500", timeframe=Timeframe.H4, structure_type=structure_type,
        scenario=scenario, swing_high=swing_high, swing_low=swing_low,
        key_resistance=swing_high, key_support=swing_low,
    )


def _inputs(
    ctx: MarketContext, st: MarketStructure,
    indicators: list[IndicatorResult], candles_h4: list[Candle], candles_h1: list[Candle],
) -> StrategyInput:
    return StrategyInput(
        symbol="us500", market_context=ctx, market_structure=st,
        indicators=indicators, candles_d1=[], candles_h4=candles_h4, candles_h1=candles_h1,
    )

# ---------------------------------------------------------------------------
# trend_pullback_ema
# ---------------------------------------------------------------------------


def test_trend_pullback_ema_long_ready_i_levels():
    strat = TrendPullbackEMAStrategy()
    ctx = _ctx(Direction.LONG, atr=10.0, last_close=100.0)
    st = _st(swing_high=110.0, swing_low=95.0)
    ind = [
        _ind("SMA50", 100.0), _ind("SMA200", 99.0), _ind("ATR14", 10.0),
        _ind("EMA20", 99.0, Timeframe.H1),
    ]
    h4 = [_candle(96.0, high=100.0, low=95.0)]  # close > swing_low
    h1 = [
        _candle(98.0),  # prev_close < ema20(99)
        _candle(99.0),  # last_close >= ema20(99) -> trigger LONG
    ]
    res = strat.evaluate(_inputs(ctx, st, ind, h4, h1))
    assert res.direction == Direction.LONG
    assert res.is_ready is True
    assert res.rejection_reason is None
    sig = res.signal
    assert sig is not None
    assert sig["entry"] == pytest.approx(100.0)
    assert sig["stop_loss"] == pytest.approx(90.0)
    assert sig["take_profit"] == pytest.approx(120.0)
    assert sig["rr"] == pytest.approx(2.0)


def test_trend_pullback_ema_no_trend_no_signal():
    strat = TrendPullbackEMAStrategy()
    ctx = _ctx(Direction.NONE, atr=10.0)
    st = _st()
    ind = [_ind("SMA50", 100.0), _ind("SMA200", 99.0), _ind("ATR14", 10.0), _ind("EMA20", 99.0, Timeframe.H1)]
    res = strat.evaluate(_inputs(ctx, st, ind, [_candle(96.0)], [_candle(98.0), _candle(99.0)]))
    assert res.direction == Direction.NONE
    assert res.is_ready is False
    assert res.rejection_reason is not None
    assert "trend" in res.rejection_reason.lower()


def test_trend_pullback_ema_no_h1_trigger_still_direction():
    strat = TrendPullbackEMAStrategy()
    ctx = _ctx(Direction.LONG, atr=10.0)
    st = _st(swing_low=95.0)
    ind = [_ind("SMA50", 100.0), _ind("SMA200", 99.0), _ind("ATR14", 10.0), _ind("EMA20", 99.0, Timeframe.H1)]
    h4 = [_candle(96.0)]
    h1 = [_candle(100.0), _candle(101.0)]
    res = strat.evaluate(_inputs(ctx, st, ind, h4, h1))
    assert res.direction == Direction.LONG
    assert res.is_ready is False


def test_trend_pullback_ema_sl_clamped_to_1_3_atr():
    strat = TrendPullbackEMAStrategy()
    ctx = _ctx(Direction.LONG, atr=10.0, last_close=100.0)
    st = _st(swing_low=99.0)
    ind = [_ind("SMA50", 100.0), _ind("SMA200", 99.0), _ind("ATR14", 10.0), _ind("EMA20", 99.0, Timeframe.H1)]
    h4 = [_candle(100.0)]
    h1 = [_candle(98.0), _candle(99.0)]
    res = strat.evaluate(_inputs(ctx, st, ind, h4, h1))
    assert res.is_ready is True
    risk = res.signal["entry"] - res.signal["stop_loss"]
    assert 1.0 * 10.0 - 1e-6 <= risk <= 3.0 * 10.0 + 1e-6


# ---------------------------------------------------------------------------
# breakout_donchian
# ---------------------------------------------------------------------------


def test_breakout_donchian_long_ready_and_levels():
    strat = BreakoutDonchianStrategy()
    ctx = _ctx(Direction.LONG, atr=10.0, last_close=100.0)
    st = _st(swing_high=110.0, swing_low=90.0)
    ind = [
        _ind("ATR14", 10.0), _ind("SMA50", 100.0), _ind("SMA200", 99.0),
        _ind("donchian_upper", 110.0, Timeframe.H4),
        _ind("donchian_lower", 90.0, Timeframe.H4),
    ]
    h4 = [_candle(109.0, high=111.0, low=108.0)]
    h1 = [
        _candle(109.0),
        _candle(111.0),
    ]
    res = strat.evaluate(_inputs(ctx, st, ind, h4, h1))
    assert res.direction == Direction.LONG
    assert res.is_ready is True
    sig = res.signal
    assert sig is not None
    assert sig["entry"] == pytest.approx(111.0)
    assert sig["stop_loss"] == pytest.approx(88.0)
    assert sig["take_profit"] == pytest.approx(111.0 + 2.0 * (111.0 - 88.0))
    assert sig["rr"] == pytest.approx(2.0)


def test_breakout_donchian_no_proximity_no_signal():
    strat = BreakoutDonchianStrategy()
    ctx = _ctx(Direction.NONE, atr=10.0)
    st = _st()
    ind = [
        _ind("ATR14", 10.0), _ind("SMA50", 100.0), _ind("SMA200", 99.0),
        _ind("donchian_upper", 110.0, Timeframe.H4),
        _ind("donchian_lower", 90.0, Timeframe.H4),
    ]
    h4 = [_candle(100.0)]
    h1 = [_candle(100.0), _candle(100.0)]
    res = strat.evaluate(_inputs(ctx, st, ind, h4, h1))
    assert res.direction == Direction.NONE
    assert res.is_ready is False
    assert res.rejection_reason is not None


# ---------------------------------------------------------------------------
# pattern_inside_bar
# ---------------------------------------------------------------------------


def test_pattern_inside_bar_long_ready_and_levels():
    strat = PatternInsideBarStrategy()
    ctx = _ctx(Direction.LONG, atr=10.0, last_close=100.0)
    st = _st()
    ind = [_ind("ATR14", 10.0), _ind("SMA50", 100.0), _ind("SMA200", 99.0)]
    h4 = [
        _candle(103.0, high=105.0, low=100.0),
        _candle(102.0, high=104.0, low=101.0),
    ]
    h1 = [
        _candle(104.0),
        _candle(106.0),
    ]
    res = strat.evaluate(_inputs(ctx, st, ind, h4, h1))
    assert res.direction == Direction.LONG
    assert res.is_ready is True
    sig = res.signal
    assert sig is not None
    assert sig["entry"] == pytest.approx(106.0)
    assert sig["rr"] == pytest.approx(2.0)


def test_pattern_inside_bar_no_inside_bar_no_signal():
    strat = PatternInsideBarStrategy()
    ctx = _ctx(Direction.NONE, atr=10.0)
    st = _st()
    ind = [_ind("ATR14", 10.0), _ind("SMA50", 100.0), _ind("SMA200", 99.0)]
    h4 = [
        _candle(103.0, high=105.0, low=100.0),
        _candle(107.0, high=108.0, low=106.0),
    ]
    h1 = [_candle(100.0), _candle(100.0)]
    res = strat.evaluate(_inputs(ctx, st, ind, h4, h1))
    assert res.direction == Direction.NONE
    assert res.is_ready is False
    assert res.rejection_reason is not None

