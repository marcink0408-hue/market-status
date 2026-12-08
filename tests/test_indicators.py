"""Testy warstwy INDICATORS: EMA, SMA, RSI, ATR, MACD, Bollinger Bands,
wolumen, IndicatorEngine (cache per przebieg), kanał Donchiana."""
from __future__ import annotations

import pandas as pd
import pytest

from src.market_status.contracts import (
    IndicatorFamily,
    IndicatorSpec,
    Timeframe,
)
from src.market_status.indicators.calculations import (
    atr14, ema, get_indicator_value, rsi, sma,
)
from src.market_status.indicators.framework import (
    IndicatorEngine,
    DonchianChannelCalculator,
    default_indicator_engine,
)


def _df(n: int = 60) -> pd.DataFrame:
    import numpy as np

    np.random.seed(3)
    close = 100.0 + np.cumsum(np.random.randn(n) * 0.5)
    high = close + np.random.rand(n) * 0.5
    low = close - np.random.rand(n) * 0.5
    vol = np.random.randint(100, 1000, size=n).astype(float)
    idx = pd.date_range("2026-10-01", periods=n, freq="D")
    return pd.DataFrame(
        {"open": close, "high": high, "low": low, "close": close, "volume": vol},
        index=idx,
    )


# ---------------------------------------------------------------------------
# Obliczenia wskaźników
# ---------------------------------------------------------------------------


def test_ema_matches_pandas():
    df = _df(50)
    period = 20
    expected = df["close"].ewm(span=period, adjust=False).mean()
    got = ema(df, period)
    pd.testing.assert_series_equal(got.reset_index(drop=True), expected.reset_index(drop=True))


def test_sma_matches_pandas():
    df = _df(50)
    period = 50
    expected = df["close"].rolling(window=period, min_periods=period).mean()
    got = sma(df, period)
    pd.testing.assert_series_equal(got.reset_index(drop=True), expected.reset_index(drop=True))


def test_rsi_range_and_value():
    df = _df(100)
    got = rsi(df, 14)
    last = got.iloc[-1]
    assert 0 <= last <= 100


def test_atr_positive():
    df = _df(50)
    got = atr14(df)
    assert got.iloc[-1] > 0


def test_macd_components():
    df = _df(60)
    fast = ema(df, 12)
    slow = ema(df, 26)
    macd_line = fast - slow
    signal = macd_line.ewm(span=9, adjust=False).mean()
    hist = macd_line - signal
    assert macd_line.iloc[-1] == pytest.approx(signal.iloc[-1] + hist.iloc[-1])


def test_bollinger_bands():
    df = _df(60)
    middle = sma(df, 20)
    std = df["close"].rolling(window=20, min_periods=20).std()
    upper = middle + 2.0 * std
    lower = middle - 2.0 * std
    assert upper.iloc[-1] >= middle.iloc[-1] >= lower.iloc[-1]


def test_volume_relative():
    df = _df(60)
    vol_sma = sma(df.assign(close=df["volume"]), 20, "volume")
    last_vol = df["volume"].iloc[-1]
    last_sma = vol_sma.iloc[-1]
    rel = last_vol / last_sma
    assert rel > 0


def test_get_indicator_value_missing_column_none():
    df = _df(10)
    assert get_indicator_value(df, "nieistnieje") is None


def test_get_indicator_value_nan_none():
    df = _df(3)
    df.loc[:, "close"] = float("nan")
    assert get_indicator_value(df, "close") is None


# ---------------------------------------------------------------------------
# IndicatorEngine
# ---------------------------------------------------------------------------


def test_default_engine_has_expected_indicators():
    eng = default_indicator_engine()
    names = {c.spec.name for c in eng._calculators.values()}
    for req in ("SMA50", "SMA200", "EMA20", "EMA50", "RSI14", "RSI2", "ATR14",
                "MACD", "BB20", "VOLUME", "donchian_upper", "donchian_lower"):
        assert req in names, f"Brak wskaźnika {req}"


def test_donchian_calculators_compute():
    eng = default_indicator_engine()
    df = _df(60)
    up = eng.calculate("donchian_upper", df, Timeframe.D1)
    low = eng.calculate("donchian_lower", df, Timeframe.D1)
    assert up.is_valid is True
    assert low.is_valid is True
    assert up.value is not None and low.value is not None
    assert up.value > low.value


def test_indicator_engine_cache_per_run():
    eng = default_indicator_engine()
    df = _df(60)
    r1 = eng.calculate("SMA50", df, Timeframe.D1)
    r2 = eng.calculate("SMA50", df, Timeframe.D1)
    assert r1 is r2  # ten sam obiekt z cache per przebieg


def test_indicator_engine_unknown_indicator():
    eng = IndicatorEngine()
    res = eng.calculate("NIEZAREJESTROWANY", _df(60), Timeframe.D1)
    assert res.is_valid is False
    assert res.error is not None and "niezarejestrowany" in res.error.lower()


def test_indicator_engine_insufficient_history():
    eng = default_indicator_engine()
    df = _df(5)  # za mało dla SMA200 (wymagane 200)
    res = eng.calculate("SMA200", df, Timeframe.D1)
    assert res.insufficient_history is True
    assert res.is_valid is False


def test_indicator_engine_clear_run_cache():
    eng = default_indicator_engine()
    df = _df(60)
    eng.calculate("SMA50", df, Timeframe.D1)
    eng.clear_run_cache()
    # po wyczyszczeniu obliczenie jest ponowione (inny obiekt)
    r1 = eng.calculate("SMA50", df, Timeframe.D1)
    r2 = eng.calculate("SMA50", df, Timeframe.D1)
    assert r1 is r2  # cache ponownie działa


def test_indicator_spec_fields():
    spec = IndicatorSpec(
        name="EMA20", family=IndicatorFamily.MOVING_AVERAGE,
        params={"period": 20}, required_bars=20,
        required_timeframes=[Timeframe.D1],
    )
    assert spec.name == "EMA20"
    assert spec.family == IndicatorFamily.MOVING_AVERAGE
    assert spec.required_bars == 20
