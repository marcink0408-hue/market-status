"""Testy warstwy MARKET: build_market_context, build_market_structure,
MultiTimeframeAnalyzer (cztery wymiary: kierunek, jakość, gotowość, kwalifikacja)."""
from __future__ import annotations

import pandas as pd
import pytest

from src.market_status.contracts import (
    DataQuality,
    DataQualityLevel,
    Direction,
    MarketContext,
    MarketStructure,
    MultiTimeframeAnalysis,
    Timeframe,
)
from src.market_status.market.context import build_market_context
from src.market_status.market.multi_timeframe import MultiTimeframeAnalyzer
from src.market_status.market.structure import build_market_structure


def _df(rows: int = 300, trend: str = "UP") -> pd.DataFrame:
    import numpy as np

    np.random.seed(7)
    close = 100.0 + np.cumsum(np.random.randn(rows) * 0.1)
    if trend == "UP":
        sma50 = close * 1.02
        sma200 = close * 0.98
    elif trend == "DOWN":
        sma50 = close * 0.98
        sma200 = close * 1.02
    else:
        sma50 = close * 1.0
        sma200 = close * 1.0
    idx = pd.date_range("2026-11-01", periods=rows, freq="D")
    return pd.DataFrame(
        {
            "open": close,
            "high": close * 1.01,
            "low": close * 0.99,
            "close": close,
            "volume": 1000.0,
            "sma50": sma50,
            "sma200": sma200,
            "ema20": close * 1.005,
            "ema50": close * 1.002,
            "atr14": close * 0.015,
            "donchian_upper": close * 1.05,
            "donchian_lower": close * 0.95,
        },
        index=idx,
    )

# ---------------------------------------------------------------------------
# build_market_context
# ---------------------------------------------------------------------------


def test_build_market_context_up_trend_long():
    ctx = build_market_context("us500", _df(trend="UP"))
    assert ctx.regime == "UP"
    assert ctx.trend_direction == Direction.LONG
    assert ctx.trend_strength is not None and ctx.trend_strength > 0
    assert ctx.error is None


def test_build_market_context_down_trend_short():
    ctx = build_market_context("us500", _df(trend="DOWN"))
    assert ctx.regime == "DOWN"
    assert ctx.trend_direction == Direction.SHORT


def test_build_market_context_range_none():
    ctx = build_market_context("us500", _df(trend="RANGE"))
    assert ctx.regime == "RANGE"
    assert ctx.trend_direction == Direction.NONE


def test_build_market_context_fallback_price_vs_sma50():
    df = pd.DataFrame(
        {
            "open": [100.0] * 5,
            "high": [101.0] * 5,
            "low": [99.0] * 5,
            "close": [100.0] * 5,
            "volume": [1000.0] * 5,
            "sma50": [99.0] * 5,
        },
        index=pd.date_range("2026-11-01", periods=5, freq="D"),
    )
    ctx = build_market_context("us500", df)
    assert ctx.trend_direction == Direction.LONG  # close > sma50 (brak sma200)


def test_build_market_context_empty_error():
    ctx = build_market_context("usdjpy", pd.DataFrame())
    assert ctx.error is not None
    assert ctx.trend_direction == Direction.NONE
    assert ctx.regime == "RANGE"


def test_build_market_context_atr_and_indicators():
    ctx = build_market_context("us500", _df(trend="UP"))
    assert ctx.atr is not None and ctx.atr > 0
    assert ctx.atr_pct is not None
    assert ctx.sma50 is not None and ctx.sma200 is not None
    assert ctx.ema20 is not None
    assert ctx.donchian_upper is not None


# ---------------------------------------------------------------------------
# build_market_structure
# ---------------------------------------------------------------------------


def test_build_market_structure_trend_up_bullish():
    df = pd.DataFrame(
        {
            "high": [100.0 + i for i in range(25)],
            "low": [90.0 + i for i in range(25)],
            "close": [99.0 + i for i in range(25)],
        }
    )
    st = build_market_structure("us500", df)
    assert st.structure_type == "TREND_UP"
    assert st.scenario == "BULLISH"
    assert st.key_resistance is not None
    assert st.key_support is not None


def test_build_market_structure_trend_down_bearish():
    df = pd.DataFrame(
        {
            "high": [125.0 - i for i in range(25)],
            "low": [115.0 - i for i in range(25)],
            "close": [115.0 - i for i in range(25)],
        }
    )
    st = build_market_structure("us500", df)
    assert st.structure_type == "TREND_DOWN"
    assert st.scenario == "BEARISH"


def test_build_market_structure_range_neutral():
    df = pd.DataFrame(
        {
            "high": [105.0] * 25,
            "low": [95.0] * 25,
            "close": [100.0] * 25,
        }
    )
    st = build_market_structure("us500", df)
    assert st.structure_type == "RANGE"
    assert st.scenario == "NEUTRAL"


def test_build_market_structure_nr7():
    df = pd.DataFrame(
        {
            "high": [101.0] * 7,
            "low": [99.0] * 7,
            "close": [100.0] * 7,
        }
    )
    df.loc[6, "high"] = 100.1
    df.loc[6, "low"] = 99.9
    st = build_market_structure("us500", df)
    assert st.nr7_detected is True


def test_build_market_structure_empty_error():
    st = build_market_structure("usdjpy", pd.DataFrame())
    assert st.structure_type == "UNKNOWN"
    assert st.scenario == "NEUTRAL"


# ---------------------------------------------------------------------------
# MultiTimeframeAnalyzer — cztery wymiary
# ---------------------------------------------------------------------------


def _d1_ctx(direction: str, regime: str, atr: float = 10.0, complete: bool = True) -> MarketContext:
    dq = DataQuality(
        symbol="us500", timeframe="D1", bars_count=300, min_bars_required=250,
        last_bar_time=None, data_age_days=1.0, is_fresh=True, has_gaps=False,
        high_equals_low_count=0, ohlc_violations_count=0, is_complete=complete,
    )
    return MarketContext(
        symbol="us500", timeframe=Timeframe.D1, last_close=100.0, atr=atr,
        regime=regime, trend_direction=direction, data_quality=dq,
    )


def _h4(structure_type: str = "TREND_UP", scenario: str = "BULLISH") -> MarketStructure:
    return MarketStructure(
        symbol="us500", timeframe=Timeframe.H4, structure_type=structure_type,
        scenario=scenario, swing_high=110.0, swing_low=90.0,
        key_resistance=110.0, key_support=90.0,
    )


def test_mtf_direction_without_h1_trigger_stays_direction():
    res = MultiTimeframeAnalyzer().analyze(
        symbol="us500", d1_context=_d1_ctx(Direction.LONG, "UP"),
        h4_structure=_h4("TREND_UP", "BULLISH"), h1_context=None,
    )
    assert res.direction == Direction.LONG
    assert res.entry_ready is False
    assert res.data_sufficient is True


def test_mtf_short_without_h1_trigger_stays_short():
    res = MultiTimeframeAnalyzer().analyze(
        symbol="usdjpy", d1_context=_d1_ctx(Direction.SHORT, "DOWN"),
        h4_structure=_h4("TREND_DOWN", "BEARISH"), h1_context=None,
    )
    assert res.direction == Direction.SHORT


def test_mtf_no_direction_only_when_indeterminate():
    res = MultiTimeframeAnalyzer().analyze(
        symbol="eurusd", d1_context=_d1_ctx(Direction.NONE, "RANGE"),
        h4_structure=None, h1_context=None,
    )
    assert res.direction == Direction.NONE


def test_mtf_entry_ready_false_without_h1():
    res = MultiTimeframeAnalyzer().analyze(
        symbol="us500", d1_context=_d1_ctx(Direction.LONG, "UP"),
        h4_structure=_h4(), h1_context=None,
    )
    assert res.entry_ready is False


def test_mtf_trade_qualified_requires_direction_and_quality_and_atr():
    res = MultiTimeframeAnalyzer().analyze(
        symbol="us500", d1_context=_d1_ctx(Direction.LONG, "UP", atr=10.0),
        h4_structure=_h4("TREND_UP", "BULLISH"), h1_context=None,
    )
    assert res.trade_qualified is True
    assert res.setup_quality == "STRONG"


def test_mtf_not_qualified_when_direction_none():
    res = MultiTimeframeAnalyzer().analyze(
        symbol="eurusd", d1_context=_d1_ctx(Direction.NONE, "RANGE"),
        h4_structure=_h4("TREND_UP", "BULLISH"), h1_context=None,
    )
    assert res.trade_qualified is False
    assert res.direction == Direction.NONE


def test_mtf_not_qualified_when_weak_setup():
    res = MultiTimeframeAnalyzer().analyze(
        symbol="us500", d1_context=_d1_ctx(Direction.LONG, "UP"),
        h4_structure=_h4("RANGE", "NEUTRAL"), h1_context=None,
    )
    assert res.setup_quality == "WEAK"
    assert res.trade_qualified is False


def test_mtf_not_qualified_without_atr():
    res = MultiTimeframeAnalyzer().analyze(
        symbol="us500", d1_context=_d1_ctx(Direction.LONG, "UP", atr=None),
        h4_structure=_h4("TREND_UP", "BULLISH"), h1_context=None,
    )
    assert res.trade_qualified is False


def test_mtf_data_insufficient_without_d1():
    res = MultiTimeframeAnalyzer().analyze(
        symbol="us500", d1_context=None, h4_structure=_h4(), h1_context=None,
    )
    assert res.data_sufficient is False
    assert res.direction == Direction.NONE


def test_mtf_h1_context_does_not_change_direction():
    h1 = _d1_ctx(Direction.SHORT, "DOWN")
    res = MultiTimeframeAnalyzer().analyze(
        symbol="us500", d1_context=_d1_ctx(Direction.LONG, "UP"),
        h4_structure=_h4("TREND_UP", "BULLISH"), h1_context=h1,
    )
    assert res.direction == Direction.LONG


def test_mtf_notes_record_direction_without_trigger():
    res = MultiTimeframeAnalyzer().analyze(
        symbol="us500", d1_context=_d1_ctx(Direction.LONG, "UP"),
        h4_structure=_h4(), h1_context=None,
    )
    assert any("kierunek" in n.lower() and "trigger" in n.lower() for n in res.notes)


def test_multi_timeframe_analysis_frozen():
    m = MultiTimeframeAnalysis(
        symbol="us500", d1_context=None, h4_structure=None, h1_context=None,
        direction=Direction.NONE, setup_quality="NONE", entry_ready=False,
        trade_qualified=False, data_sufficient=False, notes=[],
    )
    with pytest.raises(Exception):
        m.direction = "LONG"

