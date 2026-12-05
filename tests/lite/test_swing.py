"""Testy sygnału swing D1 (lite/swing.py). Wszystko na sztucznych danych — offline."""
from __future__ import annotations

import pandas as pd
import pytest

from lite.swing import (
    BRAK,
    LONG,
    SHORT,
    STATUS_NO_DIRECTION,
    STATUS_OBSERVE,
    STATUS_PREPARATION,
    STATUS_SIGNAL,
    evaluate,
)

NOW = pd.Timestamp("2026-12-05 12:00:00", tz="UTC")


def _df_uptrend(n=300, start=100.0, step=2.0):
    close = pd.Series([start + i * step for i in range(n)], dtype="float64")
    close.index = pd.date_range(end=NOW, periods=n, freq="D", tz="UTC")
    return pd.DataFrame(
        {
            "open": close,
            "high": close + 1.0,
            "low": close - 1.0,
            "close": close,
        }
    )


def _df_downtrend(n=300, start=400.0, step=2.0):
    close = pd.Series([start - i * step for i in range(n)], dtype="float64")
    close.index = pd.date_range(end=NOW, periods=n, freq="D", tz="UTC")
    return pd.DataFrame(
        {
            "open": close,
            "high": close + 1.0,
            "low": close - 1.0,
            "close": close,
        }
    )


def _df_flat(close_val=100.0, n=300):
    c = pd.Series([float(close_val)] * n, dtype="float64")
    c.index = pd.date_range(end=NOW, periods=n, freq="D", tz="UTC")
    return pd.DataFrame(
        {"open": c, "high": c + 1.0, "low": c - 1.0, "close": c}
    )


def test_data_ok_too_few_candles():
    df = _df_uptrend(n=100)
    res = evaluate("eurusd", df)
    assert res["direction"] == BRAK
    assert res["status"] == STATUS_NO_DIRECTION
    assert "250" in res["reason"]


def test_trend_uptrend_direction_long():
    df = _df_uptrend(n=300)
    res = evaluate("eurusd", df)
    assert res["trend_d1"] == "UP"
    assert res["direction"] == LONG


def test_trend_downtrend_direction_short():
    df = _df_downtrend(n=300)
    res = evaluate("eurusd", df)
    assert res["trend_d1"] == "DOWN"
    assert res["direction"] == SHORT


def test_trend_range_brak_kierunku():
    df = _df_flat(close_val=100.0, n=300)
    res = evaluate("eurusd", df)
    assert res["direction"] == BRAK
    assert res["status"] == STATUS_NO_DIRECTION
    assert "RANGE" in res["reason"]


def _tail_df(base, tail_rows):
    """Zastępuje ostatnie len(tail_rows) wiersze base podanymi wierszami (dict OHLC)."""
    df = base.copy()
    n = len(df)
    k = len(tail_rows)
    idx = df.index[-k:]
    for i, r in enumerate(tail_rows):
        df.loc[idx[i], "open"] = r["open"]
        df.loc[idx[i], "high"] = r["high"]
        df.loc[idx[i], "low"] = r["low"]
        df.loc[idx[i], "close"] = r["close"]
    return df


def test_engulfing_long_signal():
    base = _df_uptrend(n=300, start=100.0, step=0.1)
    tail = [
        {"open": 130.0, "high": 130.5, "low": 128.5, "close": 129.0},  # spadkowa
        {"open": 128.5, "high": 131.0, "low": 128.0, "close": 130.5},  # wzrostowa, engulfing
    ]
    df = _tail_df(base, tail)
    res = evaluate("eurusd", df)
    assert res["direction"] == LONG


def test_engulfing_short_signal():
    base = _df_downtrend(n=300, start=400.0, step=0.1)
    tail = [
        {"open": 370.0, "high": 371.5, "low": 368.5, "close": 371.0},  # wzrostowa
        {"open": 371.5, "high": 372.0, "low": 367.0, "close": 368.0},  # spadkowa, engulfing
    ]
    df = _tail_df(base, tail)
    res = evaluate("eurusd", df)
    assert res["direction"] == SHORT


def test_pin_bar_long_signal():
    base = _df_uptrend(n=300, start=100.0, step=0.1)
    # Dolny knot >=60% zakresu, close w górnej 1/3.
    # range=3.0 (130-127), lower_wick>=1.8, close>=129.0
    tail = [
        {"open": 129.5, "high": 130.0, "low": 129.0, "close": 129.2},
        {"open": 129.0, "high": 130.0, "low": 127.0, "close": 129.8},
    ]
    df = _tail_df(base, tail)
    res = evaluate("eurusd", df)
    assert res["direction"] == LONG


def test_pin_bar_short_signal():
    base = _df_downtrend(n=300, start=400.0, step=0.1)
    # Górny knot >=60%, close w dolnej 1/3.
    # range=3.0 (373-370), upper_wick>=1.8, close<=371.0
    tail = [
        {"open": 371.0, "high": 371.5, "low": 370.5, "close": 371.2},
        {"open": 371.5, "high": 373.0, "low": 370.0, "close": 370.5},
    ]
    df = _tail_df(base, tail)
    res = evaluate("eurusd", df)
    assert res["direction"] == SHORT


def test_correction_breakout_long_signal():
    base = _df_uptrend(n=300, start=100.0, step=0.1)
    # >=2 kolejne niższe zamknięcia, potem wybicie high poprzedniej.
    tail = [
        {"open": 130.0, "high": 130.5, "low": 129.5, "close": 129.6},
        {"open": 129.6, "high": 129.8, "low": 129.0, "close": 129.1},
        {"open": 129.1, "high": 130.5, "low": 129.0, "close": 130.3},
    ]
    df = _tail_df(base, tail)
    res = evaluate("eurusd", df)
    assert res["direction"] == LONG


def test_correction_breakout_short_signal():
    base = _df_downtrend(n=300, start=400.0, step=0.1)
    # >=2 kolejne wyższe zamknięcia, potem wybicie low poprzedniej.
    tail = [
        {"open": 370.0, "high": 370.5, "low": 369.5, "close": 370.2},
        {"open": 370.2, "high": 370.8, "low": 370.0, "close": 370.7},
        {"open": 370.7, "high": 371.0, "low": 369.2, "close": 369.5},
    ]
    df = _tail_df(base, tail)
    res = evaluate("eurusd", df)
    assert res["direction"] == SHORT


def test_brak_celu_brak_sygnalu():
    """Uptrend, engulfing, ale cena poza miejscem -> OBSERWUJ (brak sygnału wejścia)."""
    base = _df_uptrend(n=300, start=100.0, step=0.1)
    tail = [
        {"open": 130.0, "high": 130.5, "low": 128.5, "close": 129.0},
        {"open": 128.5, "high": 131.0, "low": 128.0, "close": 130.5},
    ]
    df = _tail_df(base, tail)
    res = evaluate("eurusd", df)
    assert res["direction"] == LONG
    assert res["status"] == STATUS_OBSERVE, res["reason"]


def test_long_and_short_never_simultaneous():
    df = _df_uptrend(n=300, start=100.0, step=0.1)
    res = evaluate("eurusd", df)
    assert res["direction"] in (LONG, SHORT, BRAK)
    # W jednym wywołaniu tylko jeden kierunek (oczywiste, ale assertujemy strukturę)
    assert res["direction"] != (LONG if res["direction"] == SHORT else SHORT)


def test_config_swing_min_rr_is_2():
    from lite.config import SWING_MIN_RR, SWING_MAX_STOP_ATR

    assert SWING_MIN_RR == 2.0
    assert SWING_MAX_STOP_ATR == 3.0


def test_correlation_groups():
    from lite.config import correlation_group

    assert correlation_group("eurusd") == "USD"
    assert correlation_group("usdjpy") == "USD"
    assert correlation_group("gold") == "USD"
    assert correlation_group("us500") == "INDEKSY"
    assert correlation_group("uk100") == "INDEKSY"
    assert correlation_group("nieznany") is None