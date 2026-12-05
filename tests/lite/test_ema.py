"""Testy EMA (lite/trend.py: ema)."""

import pandas as pd
import pytest

from lite.trend import EMA_FAST, EMA_SLOW, ema


def test_ema_warmup_nan():
    s = pd.Series(range(1, 101), dtype="float64")
    e = ema(s, 10)
    assert e.iloc[:9].isna().all()
    assert not e.iloc[9:].isna().any()


def test_ema_constant_series():
    s = pd.Series([7.0] * 60, dtype="float64")
    e = ema(s, 20)
    assert not e.iloc[19:].isna().any()
    assert (e.iloc[19:] == 7.0).all()


def test_ema_known_values():
    s = pd.Series([1.0, 2.0, 3.0, 4.0, 5.0, 6.0], dtype="float64")
    e = ema(s, 4)
    # alpha = 2/(4+1) = 0.4, rekursja od indeksu 0; min_periods=4 -> pierwsze 3 NaN.
    assert e.iloc[:3].isna().all()
    assert pytest.approx(float(e.iloc[3])) == 2.824
    assert pytest.approx(float(e.iloc[4])) == 3.6944


def test_ema_no_lookahead_truncation():
    """EMA dla swiecy i na obretej serii == na pelnej (brak lookahead)."""
    s = pd.Series([100.0 + i * 0.5 + (i % 7) for i in range(400)], dtype="float64")
    full = ema(s, EMA_FAST)
    for k in (50, 100, 200, 300, 400):
        truncated = ema(s.iloc[:k], EMA_FAST)
        assert pytest.approx(float(truncated.iloc[-1])) == float(full.iloc[k - 1])


def test_ema_slow_is_lagging_on_uptrend():
    s = pd.Series([100.0 + i * 2.0 for i in range(300)], dtype="float64")
    e_fast = ema(s, EMA_FAST).iloc[-1]
    e_slow = ema(s, EMA_SLOW).iloc[-1]
    assert s.iloc[-1] > e_fast > e_slow


def test_ema_slow_is_leading_on_downtrend():
    s = pd.Series([400.0 - i * 2.0 for i in range(300)], dtype="float64")
    e_fast = ema(s, EMA_FAST).iloc[-1]
    e_slow = ema(s, EMA_SLOW).iloc[-1]
    assert s.iloc[-1] < e_fast < e_slow
