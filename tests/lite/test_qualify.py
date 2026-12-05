"""Testy sito jakości danych (lite/qualify.py) na ramkach syntetycznych — offline."""
from __future__ import annotations

from datetime import date, timedelta

import pandas as pd
import pytest

from lite.qualify import qualify_symbol, MIN_CANDLES, MAX_LAST_AGE_DAYS, MAX_GAP_PCT, MAX_JUMPS, MIN_ATR_RATIO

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


def test_ohlc_violation_rejected():
    df = _base_df()
    df.iloc[10, df.columns.get_loc("high")] = df.iloc[10]["open"] - 1.0  # high < open
    res = qualify_symbol("TEST", df, SNAPSHOT)
    assert res.decision == "ODRZUCONY"
    assert "naruszenia OHLC" in res.reasons[0]


def test_gap_too_high_rejected():
    df = _base_df(n=5000)
    # Usun co druga swiece -> luki ok. 50% > 2%, a swiec nadal >= 2000.
    df = df.iloc[::2]
    res = qualify_symbol("TEST", df, SNAPSHOT)
    assert res.decision == "ODRZUCONY"
    assert "luki" in res.reasons[0]


def test_jumps_too_many_rejected():
    df = _base_df()
    # 5 skokow >12% w roznych dniach.
    for i in (50, 150, 250, 350, 450):
        df.iloc[i + 1, df.columns.get_loc("close")] = df.iloc[i]["close"] * 1.15
        df.iloc[i + 1, df.columns.get_loc("high")] = df.iloc[i + 1]["close"] + 1.0
    res = qualify_symbol("TEST", df, SNAPSHOT)
    assert res.decision == "ODRZUCONY"
    assert "skoki >12%" in res.reasons[0]


def test_atr_ratio_too_low_rejected():
    df = _base_df(step=0.0001)  # minimalne zmiany -> ATR blisko zera
    df["high"] = df["close"] + 0.00001
    df["low"] = df["close"] - 0.00001
    res = qualify_symbol("TEST", df, SNAPSHOT)
    assert res.decision == "ODRZUCONY", res.reasons
    assert "ATR" in res.reasons[0]


def test_last_candle_too_old_rejected():
    df = _base_df(end=SNAPSHOT - timedelta(days=10))
    res = qualify_symbol("TEST", df, SNAPSHOT)
    assert res.decision == "ODRZUCONY"
    assert "starsza niz" in res.reasons[0]


def test_config_min_candles_value():
    assert MIN_CANDLES == 2000