"""Testy pivotów Fibonacciego tygodniowych (core.indicators.weekly_fib_pivots).

Przykład z zadania: H=110, L=100, C=105 -> PP=105, R1=108,82, R2=111,18,
R3=115, S1=101,18, S2=98,82, S3=95.
"""

from __future__ import annotations

import pandas as pd
import pytest

from core.indicators import weekly_fib_pivots


def _week_df(days, high, low, close):
    rows = []
    for d, h, l_, c in zip(days, high, low, close):
        rows.append({"open": c, "high": h, "low": l_, "close": c})
    return pd.DataFrame(rows, index=pd.DatetimeIndex(days))


def test_weekly_fib_pivots_example():
    # Tydzień 1 (zamknięty) - dowolny, aby bounds miał >= 2 elementy.
    w1 = pd.date_range("2026-01-05", periods=5, freq="D")
    df1 = _week_df(w1, [100.0]*5, [90.0]*5, [95.0]*5)
    # Tydzień 2 (zamknięty) - będzie bounds[-2], czyli "poprzedni zamknięty".
    w2 = pd.date_range("2026-01-12", periods=5, freq="D")
    # Ostatnia sesja tygodnia (piątek) ma close=105, high=110, low=100.
    high = [110.0, 110.0, 110.0, 110.0, 110.0]
    low = [100.0, 100.0, 100.0, 100.0, 100.0]
    close = [102.0, 103.0, 104.0, 103.0, 105.0]
    df2 = _week_df(w2, high, low, close)
    # Tydzień 3 (częściowy, nie zamknięty) - bounds[-1], ignorowany przy wyborze bounds[-2].
    w3 = pd.date_range("2026-01-19", periods=2, freq="D")
    df3 = _week_df(w3, [107.0, 108.0], [104.0, 105.0], [106.0, 107.0])

    df = pd.concat([df1, df2, df3])
    p = weekly_fib_pivots(df)

    assert p is not None
    assert p["week_start"] == "2026-01-12"
    assert p["week_end"] == "2026-01-16"
    assert p["pp"] == 105.0
    assert p["r1"] == 108.82
    assert p["r2"] == 111.18
    assert p["r3"] == 115.0
    assert p["s1"] == 101.18
    assert p["s2"] == 98.82
    assert p["s3"] == 95.0


def test_weekly_fib_pivots_not_enough_weeks():
    # Jeden tydzień -> brak poprzedniego zamkniętego -> None.
    w1 = pd.date_range("2026-01-05", periods=5, freq="D")
    df = _week_df(w1, [100.0]*5, [90.0]*5, [95.0]*5)
    assert weekly_fib_pivots(df) is None