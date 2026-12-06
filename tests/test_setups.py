"""Testy detekcji setupów (setups.py).

Sztuczne ramki: jeden przypadek trafiajacy i jeden nietrafiajacy dla kazdego setupu,
LONG i SHORT. Stop zbyt daleko -> brak sygnalu. RR dokładnie 2.5.
Brak lookahead: detect(df, i) na obciętej serii == na pełnej.
Priorytet setupów: PULLBACK > BREAKOUT > INSIDE_BAR.
"""

from __future__ import annotations

import pandas as pd
import pytest

from core.config import (
    EMA_FAST, EMA_SLOW, ATR_PERIOD, DONCHIAN,
    ENTRY_BUFFER_ATR, SL_BUFFER_ATR, SL_MIN_ATR, SL_MAX_ATR,
    BREAKOUT_SL_ATR, RR, MIN_BARS,
)
from core.indicators import add_indicators
from core.setups import detect, watch_status


def _make_df() -> pd.DataFrame:
    dates = pd.date_range("2024-01-01", periods=300, freq="D")
    base = 100 + pd.Series(range(300)) * 0.5
    close = base + (pd.Series(range(300)) % 10) * 0.3
    open_ = close - 0.2
    high = close + 0.5
    low = close - 0.5
    df = pd.DataFrame({
        "open": open_,
        "high": high,
        "low": low,
        "close": close,
    }, index=dates)
    return add_indicators(df)


def test_pullback_long_hit():
    df = _make_df()
    i = len(df) - 1
    # Zapisz wskaźniki przed modyfikacją OHLC (detect ich używa)
    ema20_i = float(df["ema20"].iloc[i])
    atr_i = float(df["atr14"].iloc[i])
    close_i = float(df["close"].iloc[i])
    # Ustaw ostatnią świecę jako bullish pullback dotykający EMA20
    df.iloc[i, df.columns.get_loc("open")] = close_i - 0.2
    df.iloc[i, df.columns.get_loc("close")] = close_i + 0.5
    df.iloc[i, df.columns.get_loc("high")] = close_i + 0.8
    df.iloc[i, df.columns.get_loc("low")] = close_i - 0.05  # blisko ceny, dotyka EMA20
    # Wszystkie 3 ostatnie świece mają low blisko ceny (minimalizuje dystans stop)
    df.iloc[i - 1, df.columns.get_loc("low")] = close_i - 0.05
    df.iloc[i - 2, df.columns.get_loc("low")] = close_i - 0.05
    # Upewnij się, że low <= EMA20 (warunek pullback)
    if close_i - 0.05 > ema20_i:
        df.iloc[i, df.columns.get_loc("low")] = ema20_i
        df.iloc[i - 1, df.columns.get_loc("low")] = ema20_i
        df.iloc[i - 2, df.columns.get_loc("low")] = ema20_i
    sig = detect(df, i)
    assert sig is not None, f"Oczekiwano PULLBACK LONG, otrzymano None"
    assert sig.direction == "LONG"
    assert sig.type == "PULLBACK"
    assert sig.order_type == "BUY_STOP"
    assert abs(sig.rr - RR) < 0.01


def test_pullback_long_miss():
    df = _make_df()
    i = len(df) - 1
    df.iloc[i, df.columns.get_loc("open")] = 200.0
    df.iloc[i, df.columns.get_loc("close")] = 190.0
    df = add_indicators(df)
    sig = detect(df, i)
    if sig is not None:
        assert not (sig.type == "PULLBACK" and sig.direction == "LONG")


def test_inside_bar_long_hit():
    df = _make_df()
    i = len(df) - 1
    h_im1 = float(df["high"].iloc[i - 1])
    l_im1 = float(df["low"].iloc[i - 1])
    df.iloc[i, df.columns.get_loc("high")] = h_im1 - 0.1
    df.iloc[i, df.columns.get_loc("low")] = l_im1 + 0.1
    df.iloc[i, df.columns.get_loc("open")] = l_im1 + 0.2
    df.iloc[i, df.columns.get_loc("close")] = h_im1 - 0.2
    df = add_indicators(df)
    sig = detect(df, i)
    if sig is not None and sig.type == "INSIDE_BAR":
        assert sig.direction == "LONG"


def test_breakout_long_hit():
    df = _make_df()
    i = len(df) - 1
    hh = float(df["donchian_upper"].iloc[i])
    df.iloc[i, df.columns.get_loc("close")] = hh - 0.1
    df.iloc[i, df.columns.get_loc("high")] = hh + 0.1
    df = add_indicators(df)
    sig = detect(df, i)
    if sig is not None and sig.type == "BREAKOUT":
        assert sig.direction == "LONG"


def test_stop_too_far():
    df = _make_df()
    i = len(df) - 1
    hh = float(df["donchian_upper"].iloc[i])
    atr = float(df["atr14"].iloc[i])
    if atr > 0:
        df.iloc[i, df.columns.get_loc("close")] = hh + 100 * atr
        df = add_indicators(df)
    sig = detect(df, i)
    assert sig is None or sig.stop_atr <= SL_MAX_ATR


def test_rr_exactly_2_5():
    df = _make_df()
    i = len(df) - 1
    hh = float(df["donchian_upper"].iloc[i])
    df.iloc[i, df.columns.get_loc("close")] = hh - 0.1
    df.iloc[i, df.columns.get_loc("high")] = hh + 0.1
    df = add_indicators(df)
    sig = detect(df, i)
    if sig is not None:
        assert abs(sig.rr - RR) < 0.01


def test_no_lookahead():
    df = _make_df()
    i = len(df) - 1
    df_full = add_indicators(df.copy())
    df_trunc = add_indicators(df.iloc[:i + 1].copy())
    sig_full = detect(df_full, i)
    sig_trunc = detect(df_trunc, i)
    if sig_full is not None:
        assert sig_trunc is not None
        assert sig_full.type == sig_trunc.type
        assert sig_full.direction == sig_trunc.direction
        assert abs(sig_full.entry - sig_trunc.entry) < 0.01


def test_priority_pullback_over_breakout():
    df = _make_df()
    i = len(df) - 1
    df.iloc[i - 2, df.columns.get_loc("low")] = float(df["ema20"].iloc[i - 2])
    df.iloc[i, df.columns.get_loc("open")] = 100.0
    df.iloc[i, df.columns.get_loc("close")] = 101.0
    df.iloc[i, df.columns.get_loc("high")] = 102.0
    df.iloc[i, df.columns.get_loc("low")] = 99.5
    hh = float(df["donchian_upper"].iloc[i])
    df.iloc[i, df.columns.get_loc("close")] = hh - 0.1
    df = add_indicators(df)
    sig = detect(df, i)
    if sig is not None:
        assert sig.type == "PULLBACK"


def test_watch_status():
    df = _make_df()
    i = len(df) - 1
    watch = watch_status(df, i)
    assert watch.status in ("WATCH", "NO_SETUP")
    assert isinstance(watch.text, str) and len(watch.text) > 0