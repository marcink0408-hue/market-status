"""Testy oceny strategii S4 na danych z data_cache/ (bez sieci)."""
from __future__ import annotations

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest

from scripts.evaluate_strategy import simulate_s4, _load_df, D_END, V_START, V_END, H_START
from core.strategy_registry import get as registry_get

INSTRUMENTS = ["us500", "uk100", "eurusd", "usdjpy", "gold"]

DFS = {sym: _load_df(sym) for sym in INSTRUMENTS}


@pytest.mark.parametrize("sym", INSTRUMENTS)
@pytest.mark.parametrize(
    "start,end",
    [(None, D_END), (V_START, V_END), (H_START, None)],
)
def test_s4_min_20_trades_per_period(sym, start, end):
    """Każdy instrument daje >=20 transakcji S4 w każdym okresie D, V i H."""
    df = DFS[sym]
    trades = simulate_s4(df, sym, start, end)
    assert len(trades) >= 20, f"{sym}: okres ma {len(trades)} transakcji S4"


def test_s4_live_vs_backtest_consistency_last300():
    """Sygnały S4 na żywo (rejestr, ostatnie 300 świec) są zgodne z backtestem (simulate_s4)."""
    eval_s4 = registry_get("S4").evaluate
    for sym in INSTRUMENTS:
        df = DFS[sym]
        window = df.tail(300)
        trades = simulate_s4(df, sym, None, None)
        window_dates = set(window.index.map(lambda ts: ts.date().isoformat()))
        bt_in_window = [t for t in trades if t["signal_date"] in window_dates]
        assert len(bt_in_window) > 0, f"{sym}: brak transakcji backtest w ostatnich 300 świecach"

        mismatches = 0
        checked = 0
        for t in bt_in_window:
            sd = t["signal_date"]
            mask = df.index.map(lambda ts: ts.date().isoformat()) == sd
            if not mask.any():
                continue
            pos = df.index.get_loc(df.index[mask][0])
            sig = eval_s4(df.iloc[: pos + 1], {})
            checked += 1
            s = sig.get("signal")
            if s is None:
                mismatches += 1
                continue
            if abs(float(s["entry"]) - float(t["signal_entry"])) > 1e-6:
                mismatches += 1
            elif s["direction"] != t["direction"]:
                mismatches += 1
        assert mismatches == 0, f"{sym}: {mismatches}/{checked} niezgodności live-vs-backtest S4"
