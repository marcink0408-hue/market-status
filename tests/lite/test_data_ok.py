"""Testy oceny jakosci/druznosti danych (lite/data.py: assess_data_ok)."""

import pandas as pd
import pytest

from lite.data import assess_data_ok

NOW = pd.Timestamp("2026-12-05 12:00:00", tz="UTC")


def _frame(n, last_offset_minutes=0, freq="1D"):
    idx = pd.date_range(
        end=NOW - pd.Timedelta(minutes=last_offset_minutes),
        periods=n,
        freq="h" if freq == "4H" else "D",
        tz="UTC",
    )
    return pd.DataFrame(
        {"open": 1.0, "high": 2.0, "low": 0.0, "close": 1.5}, index=idx
    )


def test_data_ok_fresh_enough():
    df_1d = _frame(300)  # ostatnia swieca wczoraj/teraz
    df_4h = _frame(400, freq="4H")
    ok, info = assess_data_ok(df_1d, df_4h, now=NOW)
    assert ok is True
    assert info["1D"]["ok"] is True
    assert info["4H"]["ok"] is True


def test_data_ok_1d_stale_4_days():
    # 1D: ostatnia swieca 4 dni temu > max 3 dni kalendarzowych.
    df_1d = _frame(300, last_offset_minutes=4 * 24 * 60)
    df_4h = _frame(400, freq="4H")
    ok, info = assess_data_ok(df_1d, df_4h, now=NOW)
    assert ok is False
    assert info["1D"]["stale"] is True
    assert info["4H"]["stale"] is False


def test_data_ok_4h_stale_30h():
    df_1d = _frame(300)
    df_4h = _frame(400, last_offset_minutes=30 * 60, freq="4H")
    ok, info = assess_data_ok(df_1d, df_4h, now=NOW)
    assert ok is False
    assert info["4H"]["stale"] is True


def test_data_ok_too_few_candles_1d():
    df_1d = _frame(100)  # min 250
    df_4h = _frame(400, freq="4H")
    ok, info = assess_data_ok(df_1d, df_4h, now=NOW)
    assert ok is False
    assert info["1D"]["candles_ok"] is False


def test_data_ok_too_few_candles_4h():
    df_1d = _frame(300)
    df_4h = _frame(219, freq="4H")  # min 220 (EMA200 potrzebuje 200 + zapas)
    ok, info = assess_data_ok(df_1d, df_4h, now=NOW)
    assert ok is False
    assert info["4H"]["candles_ok"] is False


def test_data_ok_empty_frames():
    ok, info = assess_data_ok(
        pd.DataFrame(columns=["open", "high", "low", "close"]),
        pd.DataFrame(columns=["open", "high", "low", "close"]),
        now=NOW,
    )
    assert ok is False
    assert info["1D"]["candles"] == 0
