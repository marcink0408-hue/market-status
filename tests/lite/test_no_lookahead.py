"""Testy braku lookahead: wynik dla ostatniej swiecy na obrej serii == na pelnej."""

import pandas as pd
import pytest

from lite.trend import atr, ema, trend_tf


def _df_uptrend(n):
    close = pd.Series([100.0 + i * 2.0 for i in range(n)], dtype="float64")
    return pd.DataFrame(
        {"open": close, "high": close + 1.0, "low": close - 1.0, "close": close}
    )


def test_ema_last_equal_on_truncation():
    s = pd.Series([100.0 + i * 0.7 + (i % 11) for i in range(500)], dtype="float64")
    full = ema(s, 50)
    for k in (51, 100, 250, 400, 500):
        truncated = ema(s.iloc[:k], 50)
        assert float(truncated.iloc[-1]) == pytest.approx(float(full.iloc[k - 1]))


def test_atr_last_equal_on_truncation():
    df = _df_uptrend(500)
    full = atr(df, 14)
    for k in (30, 100, 250, 400, 500):
        truncated = atr(df.iloc[:k], 14)
        assert float(truncated.iloc[-1]) == pytest.approx(float(full.iloc[k - 1]))


def test_trend_tf_stable_on_truncation():
    df_full = _df_uptrend(400)
    res_full = trend_tf(df_full, "1D")
    assert res_full["trend"] == "UP"
    for k in (250, 300, 350, 400):
        res = trend_tf(df_full.iloc[:k], "1D")
        assert res["trend"] == res_full["trend"]
        assert res["ok"] is True


def test_trend_tf_unknown_below_minimum_on_truncation():
    df_full = _df_uptrend(400)
    res = trend_tf(df_full.iloc[:100], "1D")  # min 250
    assert res["trend"] == "UNKNOWN"
    assert res["ok"] is False


def test_trend_4h_stable_on_truncation():
    df_full = _df_uptrend(400)
    res_full = trend_tf(df_full, "4H")
    for k in (300, 350, 400):
        res = trend_tf(df_full.iloc[:k], "4H")
        assert res["trend"] == res_full["trend"]
