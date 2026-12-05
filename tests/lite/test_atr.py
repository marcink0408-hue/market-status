"""Testy ATR (lite/trend.py: atr, wedlug Wildera)."""

import numpy as np
import pandas as pd
import pytest

from lite.trend import ATR_PERIOD, atr


def _make_df(close_values):
    close = pd.Series(close_values, dtype="float64")
    return pd.DataFrame(
        {"open": close, "high": close + 1.0, "low": close - 1.0, "close": close}
    )


def test_atr_warmup_and_first_value():
    # Rosnaca seria: TR stale = 2 (high-low=2, przesuniecia zamkniecia daja <=2).
    df = _make_df([float(i) for i in range(1, 40)])
    a = atr(df, period=14)
    # TR poprawne od indeksu 1; pierwszy ATR (srednia z tr[1:15]) w indeksie 14.
    assert a.iloc[:14].isna().all()
    assert not a.iloc[14:].isna().any()
    assert pytest.approx(float(a.iloc[14])) == 2.0


def test_atr_constant_series():
    # high=close+1, low=close-1 -> TR stale = 2 -> ATR = 2.
    df = _make_df([5.0] * 50)
    a = atr(df, period=14)
    assert a.iloc[:14].isna().all()
    assert not a.iloc[14:].isna().any()
    assert pytest.approx(float(a.iloc[14])) == 2.0
    assert (a.iloc[14:] == 2.0).all()


def test_atr_known_recursion():
    df = _make_df([1.0, 3.0, 2.0, 5.0, 4.0, 7.0, 6.0, 8.0, 7.0, 9.0,
                   8.0, 10.0, 9.0, 11.0, 10.0, 12.0])
    a = atr(df, period=4)
    # TR (indeks 1..): 3, 2, 4, 2, 4, 2, 3, 2, 2, 2, 3, 2, 3, 2, 3
    # seed w idx4 = mean(TR[1:5]) = (3+2+4+2)/4 = 2.75
    assert a.iloc[:4].isna().all()
    assert pytest.approx(float(a.iloc[4])) == 2.75
    # idx5: TR=4 -> (2.75*3+4)/4 = 3.0625
    assert pytest.approx(float(a.iloc[5])) == 3.0625
    # idx6: TR=2 -> (3.0625*3+2)/4 = 2.796875
    assert pytest.approx(float(a.iloc[6])) == 2.796875


def test_atr_no_lookahead_truncation():
    close = pd.Series([100.0 + (i % 5) * 2.0 + i * 0.1 for i in range(120)],
                      dtype="float64")
    df = pd.DataFrame({"open": close, "high": close + 1.5, "low": close - 1.5, "close": close})
    full = atr(df, ATR_PERIOD)
    for k in (30, 60, 100, 120):
        truncated = atr(df.iloc[:k], ATR_PERIOD)
        assert pytest.approx(float(truncated.iloc[-1])) == float(full.iloc[k - 1])
