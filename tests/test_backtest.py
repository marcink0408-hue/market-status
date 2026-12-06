"""Testy end-to-end dla core.backtest (bez sieci, syntetyczne dane)."""

from __future__ import annotations

from datetime import datetime

import numpy as np
import pandas as pd
import pytest

from core import backtest as bt
from core import data_loader
from core import setups
from core.config import INSTRUMENTS
from core.setups import Signal


def _make_df(n: int = 1500, seed: int = 42) -> pd.DataFrame:
    """Syntetyczna ramka OHLC z DatetimeIndex: trend hausse + korekty."""
    rng = np.random.default_rng(seed)
    dates = pd.bdate_range(start="2014-01-01", periods=n)
    returns = rng.normal(0.0005, 0.015, size=n)
    close = 100.0 * np.exp(np.cumsum(returns))
    open_ = close * (1 + rng.normal(0, 0.003, size=n))
    high = np.maximum(open_, close) * (1 + np.abs(rng.normal(0, 0.005, size=n)))
    low = np.minimum(open_, close) * (1 - np.abs(rng.normal(0, 0.005, size=n)))
    return pd.DataFrame({"open": open_, "high": high, "low": low, "close": close}, index=dates)


def _fake_fetch(symbol: str, period: str = "10y"):
    return (_make_df().copy(), None)


def _test_trade(t: dict) -> None:
    """Wspólne asercje dla jednej transakcji."""
    direction = t["direction"]
    entry, stop, target = t["entry"], t["stop"], t["target"]
    signal_entry = t["signal_entry"]
    if direction == "LONG":
        assert stop < entry < target, f"LONG: {stop} < {entry} < {target}"
    else:
        assert stop > entry > target, f"SHORT: {stop} > {entry} > {target}"
    risk = abs(signal_entry - stop)
    assert risk > 0
    rr_theoretical = abs(target - signal_entry) / risk
    assert abs(rr_theoretical - 2.5) < 1e-3, f"RR teoretyczny: {rr_theoretical}"
    # data wejścia > data sygnału (dla EXPIRED nie było wejścia, więc entry_date == signal_date)
    if t["exit_reason"] != "EXPIRED":
        assert t["entry_date"] > t["signal_date"], f"{t['entry_date']} <= {t['signal_date']}"


def test_run_backtest_end_to_end(monkeypatch: pytest.MonkeyPatch) -> None:
    """Pełny run_backtest na 5 instrumentach z monkeypatchowanymi danymi."""
    monkeypatch.setattr(data_loader, "fetch_d1", _fake_fetch)
    monkeypatch.setattr(bt, "_write_backtest_md", lambda report: None)

    report = bt.run_backtest(years=10)

    assert "trades" in report
    trades = report["trades"]
    assert isinstance(trades, list)

    # brak dwóch jednoczesnych pozycji na tym samym instrumencie
    per_symbol: dict[str, list[tuple[str, str]]] = {}
    for t in trades:
        per_symbol.setdefault(t["symbol"], []).append((t["signal_date"], t["entry_date"]))
        _test_trade(t)

    for symbol, intervals in per_symbol.items():
        intervals.sort()
        for (s1, e1), (s2, e2) in zip(intervals, intervals[1:]):
            assert e1 <= s2, f"nakładające się pozycje na {symbol}: {e1} > {s2}"


def _make_signal_df() -> pd.DataFrame:
    """Mała ramka z wskaźnikami i DatetimeIndex."""
    n = 60
    dates = pd.bdate_range(start="2024-01-01", periods=n)
    close = np.linspace(100, 120, n)
    open_ = close - 0.5
    high = close + 1.0
    low = close - 1.0
    df = pd.DataFrame(
        {"open": open_, "high": high, "low": low, "close": close},
        index=dates,
    )
    df["ema20"] = close
    df["ema50"] = close - 2
    df["atr14"] = 2.0
    df["donchian_upper"] = close + 1
    df["donchian_lower"] = close - 1
    return df


def test_simulate_gap_fill_and_sl_priority(monkeypatch: pytest.MonkeyPatch) -> None:
    """Wypełnienie stop po open (luka) + SL przed TP w jednej świecy + brak lookahead."""
    sig = Signal(
        type="PULLBACK",
        direction="LONG",
        order_type="BUY_STOP",
        entry=100.0,
        stop=90.0,
        target=125.0,
        rr=2.5,
        stop_atr=1.0,
        stop_pct=10.0,
        target_pct=25.0,
        valid_until=datetime(2024, 1, 25),
        reason="test",
        signal_bar_date=datetime(2024, 1, 20),
    )

    def case(entry_o, entry_h, entry_l, exit_o, exit_h, exit_l, expected_entry, expected_reason):
        df = _make_signal_df()
        # sygnał na indeksie 29, wejście na 30, rozstrzygnięcie na 31
        df.at[df.index[30], "open"] = entry_o
        df.at[df.index[30], "high"] = entry_h
        df.at[df.index[30], "low"] = entry_l
        df.at[df.index[30], "close"] = entry_o
        df.at[df.index[31], "open"] = exit_o
        df.at[df.index[31], "high"] = exit_h
        df.at[df.index[31], "low"] = exit_l
        df.at[df.index[31], "close"] = exit_o

        original_detect = setups.detect
        calls = []

        def mock_detect(d, i):
            calls.append(i)
            if i == 29:
                return sig
            return None

        setups.detect = mock_detect
        try:
            trades = bt._simulate(df, "TEST", years=10)
        finally:
            setups.detect = original_detect

        assert len(trades) == 1, f"oczekiwano 1 transakcji, otrzymano {len(trades)}: {trades}"
        t = trades[0]
        assert t["entry"] == expected_entry, f"entry: {t['entry']} != {expected_entry}"
        assert t["exit_reason"] == expected_reason, f"exit_reason: {t['exit_reason']} != {expected_reason}"
        # brak lookahead: detect wywoływane tylko dla i >= DONCHIAN (przyczynowo)
        assert all(c >= bt.DONCHIAN for c in calls), f"lookahead: detect wywołany na {calls}"
        return t

    # Przypadek 1: luka powyżej entry -> wypełnienie po open (max(o, entry) = open)
    # wejście na 30 (h=103 >= 100), entry_price=max(102,100)=102; 31 bez SL/TP -> TIME_EXIT
    t1 = case(102.0, 103.0, 101.0, 110.0, 111.0, 109.0, 102.0, "TIME_EXIT")
    assert t1["entry"] == 102.0

    # Przypadek 2: w jednej świecy dotknięto i SL i TP -> SL;
    # wejście na 30 (o=100 <= entry=100 -> entry_price=100), 31: l=85<=stop=90 -> SL
    t2 = case(100.0, 101.0, 99.0, 95.0, 130.0, 85.0, 100.0, "SL")
    assert t2["entry"] == 100.0
    assert t2["exit_reason"] == "SL"

    # Przypadek 3: open poniżej entry -> wypełnienie po entry (max(o, entry) = entry)
    # wejście na 30 (h=105 >= 100), entry_price=max(98,100)=100; 31 bez SL/TP -> TIME_EXIT
    t3 = case(98.0, 105.0, 97.0, 110.0, 111.0, 109.0, 100.0, "TIME_EXIT")
    assert t3["entry"] == 100.0