# tests/test_candle_window_equivalence.py
# Równoważność detect_candle_patterns: pełna seria vs okno (CANDLE_DETECT_WINDOW + MARGIN).
from __future__ import annotations

import json

import pandas as pd

from analysis.candle_patterns import detect_candle_patterns
from config import CANDLE_DETECT_MARGIN, CANDLE_DETECT_WINDOW, SYMBOLS


def _load_ohlc_df(symbol_key: str, tf: str) -> pd.DataFrame:
    path = "output/ohlc.json"
    with open(path, encoding="utf-8") as f:
        ohlc = json.load(f)
    sym = ohlc["symbols"][symbol_key]
    tf_map = {"1H": "1H", "4H": "4H", "1D": "1D"}
    candles = (sym["timeframes"][tf_map[tf]]["candles"]) if tf_map[tf] in sym["timeframes"] else []
    df = pd.DataFrame(candles)
    df["time"] = pd.to_datetime(df["time"], unit="s", utc=True)
    df = df.set_index("time").sort_index()[["open", "high", "low", "close"]].astype(float)
    return df


def _key_set(results):
    return {
        (r.get("name"), int(r.get("bar_index")), r.get("direction"))
        for r in results
    }


def test_window_equivalence_real_data():
    """Na prawdziwych danych (ohlc.json) formacje w zakresie okna (poza marginesem)
    muszą być identyczne na pełnej serii i na oknie.

    Dla danych rzeczywistych testujemy tylko 4H (pełna detekcja bez okna na 1H
    byłaby zbyt wolna; 1H jest pokryte testem syntetycznym).
    """
    for symbol_key in list(SYMBOLS)[:3]:
        for tf in ("4H",):  # 1H pominięty – pełna detekcja bez okna jest zbyt wolna
            df = _load_ohlc_df(symbol_key, tf)
            if len(df) < CANDLE_DETECT_WINDOW + CANDLE_DETECT_MARGIN + 10:
                continue
            full = detect_candle_patterns(df, symbol=symbol_key, timeframe=tf)
            win = detect_candle_patterns(
                df, symbol=symbol_key, timeframe=tf,
                window=CANDLE_DETECT_WINDOW, margin=CANDLE_DETECT_MARGIN,
            )
            start = len(df) - CANDLE_DETECT_WINDOW - CANDLE_DETECT_MARGIN
            # Tylko formacje poza marginesem (pełne okno ATR) muszą być identyczne.
            full_in = {k for k in _key_set(full) if k[1] >= start + CANDLE_DETECT_MARGIN}
            win_in = {k for k in _key_set(win) if k[1] >= start + CANDLE_DETECT_MARGIN}
            assert full_in == win_in, (
                f"Różnice {symbol_key}/{tf}: "
                f"tylko_full={sorted(full_in - win_in)[:5]}, "
                f"tylko_win={sorted(win_in - full_in)[:5]}"
            )


def test_window_equivalence_synthetic():
    """Na syntetycznych danych (trend + szum) formacje w oknie są identyczne."""
    import numpy as np
    rng = np.random.default_rng(42)
    n = 600
    close = 100 + np.cumsum(rng.normal(0, 1, n))
    # wstrzyknij wyraźny wzorzec (bullish engulfing) na indeksie n-50
    close[n - 51] = close[n - 52] - 2
    close[n - 50] = close[n - 51] + 5
    open_ = close - rng.normal(0, 0.5, n)
    high = np.maximum(open_, close) + rng.uniform(0, 1, n)
    low = np.minimum(open_, close) - rng.uniform(0, 1, n)
    idx = pd.date_range("2024-01-01", periods=n, freq="h", tz="UTC")
    df = pd.DataFrame({"open": open_, "high": high, "low": low, "close": close}, index=idx)

    full = detect_candle_patterns(df, symbol="SYN", timeframe="1H")
    win = detect_candle_patterns(
        df, symbol="SYN", timeframe="1H",
        window=CANDLE_DETECT_WINDOW, margin=CANDLE_DETECT_MARGIN,
    )
    start = len(df) - CANDLE_DETECT_WINDOW - CANDLE_DETECT_MARGIN
    full_in = {k for k in _key_set(full) if k[1] >= start + CANDLE_DETECT_MARGIN}
    win_in = {k for k in _key_set(win) if k[1] >= start + CANDLE_DETECT_MARGIN}
    assert full_in == win_in, (
        f"Syntetyczne różnice: tylko_full={sorted(full_in - win_in)[:5]}, "
        f"tylko_win={sorted(win_in - full_in)[:5]}"
    )
