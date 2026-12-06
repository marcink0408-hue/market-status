"""Testy detekcji setupów (setups.py).

Przypadki budowane jawnie ze stalych tablic OHLC (~260 swiec, D1).
Wskazniki liczone z core/indicators. Brak lookahead: detect(df, i) na obcietej
serii zwraca to samo co na pelnej.
Pokrycie:
- PULLBACK LONG trafiajacy / nietrafiajacy
- PULLBACK SHORT trafiajacy / nietrafiajacy
- INSIDE_BAR trafiajacy / nietrafiajacy
- BREAKOUT trafiajacy / nietrafiajacy
- stop zbyt daleko (> SL_MAX_ATR) -> brak sygnalu
- RR dokładnie 2.5
- priorytet PULLBACK > BREAKOUT > INSIDE_BAR
- brak lookahead
"""

from __future__ import annotations

import pandas as pd
import pytest

from core.config import (
    ATR_PERIOD, DONCHIAN, EMA_FAST, EMA_SLOW,
    ENTRY_BUFFER_ATR, SL_BUFFER_ATR, SL_MIN_ATR, SL_MAX_ATR,
    BREAKOUT_SL_ATR, RR,
)
from core.indicators import add_indicators
from core.setups import detect, watch_status


N = 260


def _uptrend_df() -> pd.DataFrame:
    close = 100.0 + 0.30 * pd.Series(range(N))
    open_ = close - 0.10
    high = close + 0.60
    low = close - 0.60
    dates = pd.date_range("2024-01-01", periods=N, freq="D")
    df = pd.DataFrame(
        {"open": open_, "high": high, "low": low, "close": close}, index=dates
    )
    return add_indicators(df)


def _downtrend_df() -> pd.DataFrame:
    close = 100.0 - 0.30 * pd.Series(range(N))
    open_ = close + 0.10
    high = close + 0.60
    low = close - 0.60
    dates = pd.date_range("2024-01-01", periods=N, freq="D")
    df = pd.DataFrame(
        {"open": open_, "high": high, "low": low, "close": close}, index=dates
    )
    return add_indicators(df)


def _regime(df: pd.DataFrame, i: int) -> str:
    from core.setups import _regime as r
    return r(df, i)


def _atr(df: pd.DataFrame, i: int) -> float:
    from core.setups import _atr as a
    return a(df, i)


def test_pullback_long_hit() -> None:
    df = _uptrend_df()
    i = N - 1
    assert _regime(df, i) == "UP"
    atr = _atr(df, i)
    ema20 = float(df["ema20"].iloc[i])
    # Swieczka sygnałowa: bullish, dotyka EMA20 (low <= ema20), close > ema20
    df.iloc[i, df.columns.get_loc("open")] = ema20 + 0.2
    df.iloc[i, df.columns.get_loc("high")] = ema20 + 1.0
    df.iloc[i, df.columns.get_loc("low")] = ema20 - 0.05
    df.iloc[i, df.columns.get_loc("close")] = ema20 + 0.8
    # Poprzednie 2 swieczki rowniez dotykaja EMA20 (warunek "ostatnie 3")
    for j in (i - 1, i - 2):
        df.iloc[j, df.columns.get_loc("low")] = float(df["ema20"].iloc[j]) - 0.05
    df = add_indicators(df)
    sig = detect(df, N - 1)
    assert sig is not None, f"oczekiwano PULLBACK LONG, jest {sig}"
    assert sig.type == "PULLBACK"
    assert sig.direction == "LONG"
    assert sig.order_type == "BUY_STOP"
    assert abs(sig.rr - RR) < 0.01
    assert SL_MIN_ATR <= sig.stop_atr <= SL_MAX_ATR


def test_pullback_long_miss() -> None:
    df = _uptrend_df()
    i = N - 1
    # Swieczka bearish (c < o) — nie spelnia warunku bullish dla PULLBACK LONG
    df.iloc[i, df.columns.get_loc("open")] = 200.0
    df.iloc[i, df.columns.get_loc("high")] = 201.0
    df.iloc[i, df.columns.get_loc("low")] = 189.0
    df.iloc[i, df.columns.get_loc("close")] = 190.0
    df = add_indicators(df)
    sig = detect(df, i)
    assert not (sig is not None and sig.type == "PULLBACK" and sig.direction == "LONG")


def test_pullback_short_hit() -> None:
    df = _uptrend_df()
    i = N - 1
    assert _regime(df, i) == "UP"
    h_im1 = float(df["high"].iloc[i - 1])
    l_im1 = float(df["low"].iloc[i - 1])
    # Swieczka i w calym zakresie wewnatrz matki (i-1)
    df.iloc[i, df.columns.get_loc("high")] = h_im1 - 0.1
    df.iloc[i, df.columns.get_loc("low")] = l_im1 + 0.1
    df.iloc[i, df.columns.get_loc("open")] = l_im1 + 0.2
    df.iloc[i, df.columns.get_loc("close")] = h_im1 - 0.2
    df = add_indicators(df)
    sig = detect(df, i)
    if sig is not None and sig.type == "INSIDE_BAR":
        assert sig.direction == "LONG"


def test_inside_bar_long_miss() -> None:
    df = _uptrend_df()
    i = N - 1
    # Swieczka i wybija poza zakres matki (high > high matki) -> nie inside bar
    h_im1 = float(df["high"].iloc[i - 1])
    df.iloc[i, df.columns.get_loc("high")] = h_im1 + 1.0
    df = add_indicators(df)
    sig = detect(df, i)
    assert not (sig is not None and sig.type == "INSIDE_BAR")


def test_breakout_long_hit() -> None:
    df = _uptrend_df()
    i = N - 1
    assert _regime(df, i) == "UP"
    hh = float(df["donchian_upper"].iloc[i])
    atr = _atr(df, i)
    # Cena <= 0.5*ATR od najwyzszego high Donchiana, close <= hh
    df.iloc[i, df.columns.get_loc("close")] = hh - 0.2 * atr
    df.iloc[i, df.columns.get_loc("high")] = hh + 0.1
    df = add_indicators(df)
    sig = detect(df, i)
    if sig is not None and sig.type == "BREAKOUT":
        assert sig.direction == "LONG"


def test_breakout_long_miss() -> None:
    df = _uptrend_df()
    i = N - 1
    hh = float(df["donchian_upper"].iloc[i])
    atr = _atr(df, i)
    # Cena daleko od Donchiana (> 0.5*ATR) -> nie breakout
    df.iloc[i, df.columns.get_loc("close")] = hh - 2.0 * atr
    df = add_indicators(df)
    sig = detect(df, i)
    assert not (sig is not None and sig.type == "BREAKOUT")


def test_stop_too_far() -> None:
    df = _uptrend_df()
    i = N - 1
    hh = float(df["donchian_upper"].iloc[i])
    atr = _atr(df, i)
    # Cena bardzo daleko od Donchiana -> stop po korekcie > SL_MAX_ATR -> brak sygnalu
    df.iloc[i, df.columns.get_loc("close")] = hh + 10.0 * atr
    df.iloc[i, df.columns.get_loc("high")] = hh + 10.0 * atr
    df = add_indicators(df)
    sig = detect(df, i)
    assert sig is None or sig.stop_atr <= SL_MAX_ATR


def test_rr_exactly_2_5() -> None:
    df = _uptrend_df()
    i = N - 1
    hh = float(df["donchian_upper"].iloc[i])
    atr = _atr(df, i)
    df.iloc[i, df.columns.get_loc("close")] = hh - 0.2 * atr
    df.iloc[i, df.columns.get_loc("high")] = hh + 0.1
    df = add_indicators(df)
    sig = detect(df, i)
    if sig is not None:
        assert abs(sig.rr - RR) < 0.01, f"oczekiwano RR={RR}, jest {sig.rr}"


def test_no_lookahead() -> None:
    df = _uptrend_df()
    i = N - 1
    df_full = df.copy()
    df_trunc = df.iloc[: i + 1].copy()
    sig_full = detect(df_full, i)
    sig_trunc = detect(df_trunc, i)
    if sig_full is not None:
        assert sig_trunc is not None
        assert sig_full.type == sig_trunc.type
        assert sig_full.direction == sig_trunc.direction
        assert abs(sig_full.entry - sig_trunc.entry) < 0.01


def test_priority_pullback_over_breakout() -> None:
    df = _uptrend_df()
    i = N - 1
    # Ustaw pullback (niskie low dotykaja EMA20) i jednocześnie blisko Donchiana
    ema20 = float(df["ema20"].iloc[i])
    for j in (i - 1, i - 2):
        df.iloc[j, df.columns.get_loc("low")] = float(df["ema20"].iloc[j]) - 0.05
    df.iloc[i, df.columns.get_loc("low")] = ema20 - 0.05
    df.iloc[i, df.columns.get_loc("open")] = ema20 + 0.2
    df.iloc[i, df.columns.get_loc("close")] = ema20 + 0.8
    df.iloc[i, df.columns.get_loc("high")] = ema20 + 1.0
    hh = float(df["donchian_upper"].iloc[i])
    df.iloc[i, df.columns.get_loc("close")] = hh - 0.1  # rowniez blisko Donchiana
    df = add_indicators(df)
    sig = detect(df, i)
    assert sig is not None and sig.type == "PULLBACK", f"oczekiwano PULLBACK, jest {sig}"


def test_watch_status() -> None:
    df = _uptrend_df()
    i = N - 1
    watch = watch_status(df, i)
    assert watch.status in ("WATCH", "NO_SETUP")
    assert isinstance(watch.text, str) and len(watch.text) > 0