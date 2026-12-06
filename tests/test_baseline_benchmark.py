"""Testy jednostkowe na sztucznych danych dla baseline i benchmarku (bez lookahead)."""

from __future__ import annotations

import numpy as np
import pandas as pd

from core.backtest_report import (
    _donchian_channels,
    simulate_baseline_one,
    simulate_benchmark_trades,
)
from core.config import DONCHIAN, TIME_EXIT_BARS


def _sdf(n: int = 300, seed: int = 1) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    dates = pd.bdate_range(start="2020-01-01", periods=n)
    close = 100.0 * np.exp(np.cumsum(rng.normal(0.0005, 0.01, size=n)))
    open_ = close * (1 + rng.normal(0, 0.002, size=n))
    high = np.maximum(open_, close) * (1 + np.abs(rng.normal(0, 0.004, size=n)))
    low = np.minimum(open_, close) * (1 - np.abs(rng.normal(0, 0.004, size=n)))
    atr = np.abs(rng.normal(1.0, 0.2, size=n))
    df = pd.DataFrame(
        {
            "open": open_,
            "high": high,
            "low": low,
            "close": close,
            "atr14": atr,
            "ema20": close - 0.5,
            "ema50": close - 1.0,
        },
        index=dates,
    )
    return df


def test_donchian_channels_no_lookahead() -> None:
    """upper[i] = max high z poprzednich 55 (nie zawiera high[i])."""
    df = _sdf(200)
    up, lo = _donchian_channels(df, 55)
    # Wstaw ogromny high w indeksie 100 — nie może wpłynąć na upper[100] (tylko przeszłość)
    df2 = df.copy()
    df2.at[df2.index[100], "high"] = 1e9
    up2, _ = _donchian_channels(df2, 55)
    assert up.iloc[100] == up2.iloc[100], "lookahead w kanale górnym"
    assert up.iloc[100] <= df["high"].iloc[:100].max(), "kanał zawiera przyszłość"


def test_benchmark_entry_on_next_open() -> None:
    """Wejście benchmarku po open następnej świecy, nie na close sygnałowej."""
    df = _sdf(200)
    # wymuś sygnał LONG w indeksie 60: close[60] > upper55[60]
    df2 = df.copy()
    up, _ = _donchian_channels(df2, 55)
    up60 = float(up.iloc[60])
    df2.at[df2.index[60], "close"] = up60 + 10.0  # wybicie
    df2.at[df2.index[61], "open"] = 50.0  # open następnej — wejście tu, nie close[60]
    df2.at[df2.index[61], "high"] = 51.0
    df2.at[df2.index[61], "low"] = 49.0
    df2.at[df2.index[61], "close"] = 50.0
    # atr[60] -> stop = entry - 2*atr
    atr60 = float(df2["atr14"].iloc[60])

    sigs = [{
        "symbol": "T", "type": "BENCHMARK", "direction": "LONG",
        "entry": up60, "stop": None, "target": None,
        "signal_idx": 60, "signal_date": df2.index[60], "atr": atr60,
    }]
    trades = simulate_benchmark_trades(df2, "T", sigs)
    assert len(trades) == 1
    assert abs(trades[0]["entry"] - 50.0) < 1e-6, f"wejście powinno być open[61]=50, jest {trades[0]['entry']}"
    assert abs(trades[0]["stop"] - (50.0 - 2.0 * atr60)) < 1e-6


def test_baseline_entry_on_next_open() -> None:
    """Baseline: wejście na open następnej świecy, SL=1.5*ATR z dnia sygnału, kierunek z reżimu."""
    df = _sdf(200)
    df2 = df.copy()
    # reżim UP w indeksie 50 (close > ema50 i ema20>ema50) — nie mamy ema, więc symulujemy przez available
    # Wywołaj simulate_baseline_one z available=[50], k=1
    atr50 = float(df2["atr14"].iloc[50])
    rng = np.random.default_rng(0)
    trades = simulate_baseline_one(df2, "T", [50], 1, None, None, rng)
    assert len(trades) == 1
    assert abs(trades[0]["entry"] - float(df2["open"].iloc[51])) < 1e-6, "wejście na open następnej"
    exp_stop_long = trades[0]["entry"] - 1.5 * atr50
    assert abs(trades[0]["stop"] - exp_stop_long) < 1e-6
    assert trades[0]["direction"] == "LONG"
