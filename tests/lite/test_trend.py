"""Testy trendu na interwale (lite/trend.py: trend_tf)."""

import pandas as pd
import pytest

from lite.trend import DOWN, RANGE, UNKNOWN, UP, trend_tf


def _make_df(closes):
    close = pd.Series(closes, dtype="float64")
    return pd.DataFrame(
        {"open": close, "high": close + 1.0, "low": close - 1.0, "close": close}
    )


def test_trend_up():
    closes = [100.0 + i * 2.0 for i in range(300)]
    res = trend_tf(_make_df(closes), "1D")
    assert res["trend"] == UP
    assert res["ok"] is True
    assert res["candles"] == 300


def test_trend_down():
    closes = [400.0 - i * 2.0 for i in range(300)]
    res = trend_tf(_make_df(closes), "4H")
    assert res["trend"] == DOWN
    assert res["ok"] is True


def test_trend_range():
    # Stalna zamkniecia: close == EMA50 == EMA200 -> nie spelnia zadnego z
    # ostrych wartunków -> RANGE.
    res = trend_tf(_make_df([100.0] * 300), "1D")
    assert res["trend"] == RANGE
    assert res["ok"] is True


def test_trend_unknown_too_few_candles():
    res = trend_tf(_make_df([100.0 + i for i in range(100)]), "1D")  # min 250
    assert res["trend"] == UNKNOWN
    assert res["ok"] is False
    assert "za malo" in res["reason"]


def test_trend_unknown_too_few_candles_4h():
    res = trend_tf(_make_df([100.0 + i for i in range(200)]), "4H")  # min 300
    assert res["trend"] == UNKNOWN
    assert res["ok"] is False


def test_trend_returns_close_and_ema():
    res = trend_tf(_make_df([100.0 + i * 2.0 for i in range(300)]), "1D")
    assert res["close"] == 698.0
    assert res["ema_fast"] is not None
    assert res["ema_slow"] is not None
    assert res["atr"] is not None
    assert isinstance(res["reason"], str) and len(res["reason"]) > 0


@pytest.mark.parametrize("tf", ["1D", "4H"])
def test_trend_tf_parameter(tf):
    res = trend_tf(_make_df([100.0 + i * 2.0 for i in range(400)]), tf)
    assert res["trend"] == UP
