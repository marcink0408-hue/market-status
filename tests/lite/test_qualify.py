"""Testy sito jakości danych (lite/qualify.py) na ramkach syntetycznych — offline.
Kryteria integralnosci danych (nie wynikow handlowych), ustalone przed replayem.
"""
from __future__ import annotations

from datetime import date, timedelta

import pandas as pd
import pytest

from lite.qualify import qualify_symbol, MIN_CANDLES, MAX_LAST_AGE_DAYS

SNAPSHOT = date(2026, 12, 5)


def _base_df(n=2500, start=100.0, step=0.05, end=None):
    """Ramka D1 codzienna, poprawna OHLC, rosnaca langsam."""
    if end is None:
        end = SNAPSHOT - timedelta(days=1)
    idx = pd.date_range(end=end, periods=n, freq="D", tz="UTC")
    close = pd.Series([start + i * step for i in range(n)], dtype="float64", index=idx)
    return pd.DataFrame(
        {"open": close, "high": close + 1.0, "low": close - 1.0, "close": close},
        index=idx,
    )


def test_ok_symbol():
    res = qualify_symbol("TEST", _base_df(), SNAPSHOT)
    assert res.decision == "OK", res.reasons
    assert res.candles >= MIN_CANDLES


def test_too_few_candles():
    res = qualify_symbol("TEST", _base_df(n=100), SNAPSHOT)
    assert res.decision == "ODRZUCONY"
    assert f"< {MIN_CANDLES}" in res.reasons[0]


def test_nan_rejected():
    df = _base_df()
    df.iloc[10, df.columns.get_loc("close")] = float("nan")
    res = qualify_symbol("TEST", df, SNAPSHOT)
    assert res.decision == "ODRZUCONY"
    assert "NaN" in res.reasons[0]


def test_zero_rejected():
    df = _base_df()
    df.iloc[10, df.columns.get_loc("close")] = 0.0
    res = qualify_symbol("TEST", df, SNAPSHOT)
    assert res.decision == "ODRZUCONY"
    assert "zerowe" in res.reasons[0]


def test_gap_5_days_is_ok():
    """Przerwa 5 dni kalendarzowych (weekend/swieta) to nie luka -> OK.
    Ramka ma >=2000 swiec i konczy sie tuz przed snapshotem."""
    df = _base_df(n=2500)
    drop_dates = df.index[1001:1005]
    df = df.drop(index=drop_dates)
    res = qualify_symbol("TEST", df, SNAPSHOT)
    assert res.decision == "OK", res.reasons
    assert res.gap_events == 0
    assert res.candles >= MIN_CANDLES


def test_gap_7_days_is_a_gap():
    """Przerwa 7 dni kalendarzowych > 6 = luka (1 luka <= 3 -> OK)."""
    df = _base_df(n=2500)
    drop_dates = df.index[1001:1007]
    df = df.drop(index=drop_dates)
    res = qualify_symbol("TEST", df, SNAPSHOT)
    assert res.decision == "OK", res.reasons
    assert res.gap_events == 1
    assert res.gap_max_days == 7


def test_gap_11_days_rejected():
    """Luka dluzsza niz 10 dni -> odrzucenie."""
    df = _base_df(n=2500)
    drop_dates = df.index[1001:1011]
    df = df.drop(index=drop_dates)
    res = qualify_symbol("TEST", df, SNAPSHOT)
    assert res.decision == "ODRZUCONY"
    assert "najdluzsza luka" in res.reasons[0]


def test_four_gaps_rejected():
    """Cztery luki > 6 dni -> odrzucenie (max 3)."""
    df = _base_df(n=2500)
    for start in (1001, 1201, 1401, 1601):
        df = df.drop(index=df.index[start:start + 6])
    res = qualify_symbol("TEST", df, SNAPSHOT)
    assert res.decision == "ODRZUCONY"
    assert "luki >6 dni" in res.reasons[0]


def test_ohlc_violation_small_fixed():
    """Naruszenie <= 0.1 ATR -> naprawiane, instrument OK."""
    df = _base_df(step=0.5)
    i = 50
    atr_est = 1.0
    bad_high = df.iloc[i]["open"] - 0.05 * atr_est
    df.iloc[i, df.columns.get_loc("high")] = bad_high
    res = qualify_symbol("TEST", df, SNAPSHOT)
    assert res.decision == "OK", res.reasons
    assert res.ohlc_fixed_rows >= 1
    assert res.ohlc_removed_rows == 0


def test_ohlc_violation_large_removed():
    """Naruszenie > 0.1 ATR -> wiersz usuwany; >3 takie wiersze odrzucaja instrument."""
    df = _base_df(step=0.5)
    for i in (50, 100, 150, 200):
        df.iloc[i, df.columns.get_loc("low")] = df.iloc[i]["close"] + 5.0
    res = qualify_symbol("TEST", df, SNAPSHOT)
    assert res.decision == "ODRZUCONY", res.reasons
    assert res.ohlc_removed_rows >= 4
    assert "bledne OHLC" in res.reasons[0]


def test_last_candle_too_old_rejected():
    df = _base_df(end=SNAPSHOT - timedelta(days=10))
    res = qualify_symbol("TEST", df, SNAPSHOT)
    assert res.decision == "ODRZUCONY"
    assert "starsza niz" in res.reasons[0]


def test_config_min_candles_value():
    assert MIN_CANDLES == 2000