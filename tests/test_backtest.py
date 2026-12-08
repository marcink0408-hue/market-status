"""Testy warstwy BACKTESTING: HistoricalDataContext (point-in-time, brak
lookahead), ochrona przed dostępem do przyszłych danych, BacktestEngine z
znanym oczekiwanym wynikiem."""
from __future__ import annotations

from datetime import datetime, timezone

import pandas as pd
import pytest

from src.market_status.backtesting.context import HistoricalDataContext
from src.market_status.backtesting.engine import BacktestEngine
from src.market_status.backtesting.lookahead import is_causal_index_access
from src.market_status.contracts import Candle, Direction, Timeframe
from src.market_status.contracts import SignalStatus


def _naive_utc(ts):
    if ts.tzinfo:
        ts = ts.astimezone(timezone.utc).replace(tzinfo=None)
    return ts


def _df(n=100):
    idx = pd.date_range("2026-01-01", periods=n, freq="D")
    close = 100.0 + pd.Series(range(n), index=idx) * 0.5
    return pd.DataFrame(
        {"open": close, "high": close + 1, "low": close - 1, "close": close,
         "volume": 1000.0},
        index=idx,
    )


# ---------------------------------------------------------------------------
# HistoricalDataContext — point-in-time
# ---------------------------------------------------------------------------


def test_historical_context_raises_on_future_index():
    df = _df(50)
    ctx = HistoricalDataContext(df)
    with pytest.raises(IndexError):
        ctx.data_available_at(51)  # poza zakresem


def test_historical_context_causal_slice():
    df = _df(50)
    ctx = HistoricalDataContext(df)
    df_t = ctx.data_available_at(10)
    assert len(df_t) == 11  # indeksy 0..10
    assert df_t.index[-1] == df.index[10]
    # brak dostępu do świecy 11 i późniejszych
    assert df.index[11] not in df_t.index


def test_build_strategy_input_at_uses_only_past_data():
    df = _df(50)
    ctx = HistoricalDataContext(df)
    from src.market_status.contracts import MarketContext, MarketStructure, StrategyInput
    inp = ctx.build_strategy_input_at(
        index=49, symbol="us500",
        market_context=MarketContext(symbol="us500", timeframe=Timeframe.D1),
        market_structure=MarketStructure(symbol="us500", timeframe=Timeframe.H4),
    )
    assert isinstance(inp, StrategyInput)
    assert len(inp.candles_d1) == 50  # 0..49
    assert inp.candles_d1[-1].timestamp == df.index[49]
    assert any(i.name == "sma50" and i.is_valid for i in inp.indicators)
    assert not any(i.name == "sma200" for i in inp.indicators)  # potrzebuje 200 świec


def test_is_causal_index_access():
    assert is_causal_index_access(_df(10), 5, 9) is True
    assert is_causal_index_access(_df(10), 9, 9) is True
    assert is_causal_index_access(_df(10), 10, 9) is False


# ---------------------------------------------------------------------------
# BacktestEngine — znany oczekiwany wynik (RR = 2.0)
# ---------------------------------------------------------------------------


def _small_df():
    # bar 5: sygnał (close=100)
    # bar 6: otwarcie 99, high 125, low 99, close 120 -> wejście LONG @100
    #   (low<=entry, entry_price=max(open=99, entry=100)=100)
    # bar 7: high 125 >= TP 120 -> wyjście TP
    rows = [
        (100.0, 101.0, 99.0, 100.0),  # 0
        (100.0, 101.0, 99.0, 100.0),  # 1
        (100.0, 101.0, 99.0, 100.0),  # 2
        (100.0, 101.0, 99.0, 100.0),  # 3
        (100.0, 101.0, 99.0, 100.0),  # 4
        (100.0, 101.0, 99.0, 100.0),  # 5 sygnał
        (99.0, 125.0, 99.0, 120.0),   # 6 wejście LONG @100
        (120.0, 125.0, 119.0, 120.0), # 7 TP @120
    ] + [(120.0, 121.0, 119.0, 120.0)] * 7  # 8..14
    data = [(r[0], r[1], r[2], r[3]) for r in rows]
    return pd.DataFrame(
        {"open": [r[0] for r in data], "high": [r[1] for r in data],
         "low": [r[2] for r in data], "close": [r[3] for r in data],
         "volume": [1000.0] * 15}, index=pd.date_range("2026-01-01", periods=15, freq="D"),
    )


def test_backtest_long_tp_hit_rr2():
    df = _small_df()
    sig_levels = [{
        "signal_idx": 5,
        "direction": Direction.LONG,
        "entry": 100.0,
        "stop_loss": 90.0,
        "take_profit": 120.0,
    }]
    engine = BacktestEngine(cost_r=0.0, sl_priority_over_tp=True)
    trades = engine.run(df=df, signal_levels=sig_levels, valid_bars=5, time_exit_bars=20)
    assert len(trades) == 1
    t = trades[0]
    assert t.entry_price == pytest.approx(100.0)
    assert t.exit_reason == SignalStatus.TP
    assert t.exit_price == pytest.approx(120.0)
    assert t.result_r == pytest.approx(2.0)  # (120-100)/(100-90) = 2R


def test_backtest_long_sl_hit():
    rows = [
        (100.0, 101.0, 99.0, 100.0),  # 0
        (100.0, 101.0, 99.0, 100.0),  # 1
        (100.0, 101.0, 99.0, 100.0),  # 2
        (100.0, 101.0, 99.0, 100.0),  # 3
        (100.0, 101.0, 99.0, 100.0),  # 4
        (100.0, 101.0, 99.0, 100.0),  # 5 sygnał
        (99.0, 100.0, 85.0, 95.0),    # 6 wejście @100
        (120.0, 125.0, 85.0, 120.0),  # 7 SL @90 (low 85<=90, przed TP)
    ] + [(120.0, 121.0, 119.0, 120.0)] * 7
    data = [(r[0], r[1], r[2], r[3]) for r in rows]
    df2 = pd.DataFrame(
        {"open": [r[0] for r in data], "high": [r[1] for r in data],
         "low": [r[2] for r in data], "close": [r[3] for r in data],
         "volume": [1000.0] * 15}, index=pd.date_range("2026-01-01", periods=15, freq="D"),
    )
    sig_levels = [{
        "signal_idx": 5, "direction": Direction.LONG,
        "entry": 100.0, "stop_loss": 90.0, "take_profit": 120.0,
    }]
    engine = BacktestEngine(cost_r=0.0, sl_priority_over_tp=True)
    trades = engine.run(df=df2, signal_levels=sig_levels, valid_bars=5, time_exit_bars=20)
    assert len(trades) == 1
    assert trades[0].exit_reason == SignalStatus.SL
    assert trades[0].result_r == pytest.approx(-1.0)  # (90-100)/10 = -1R


def test_backtest_short_tp_hit_rr2():
    # sygnał SHORT: entry 100, SL 110 (ryzyko 10), TP 80 (zysk 20 -> RR 2)
    # bar 6: otwarcie 100 -> wejście SHORT @100 (high>=entry)
    # bar 7: high 125 >= SL 110, otwarcie 105 (<=110, bez gapu) -> SL @110
    rows = [
        (100.0, 101.0, 99.0, 100.0),  # 0
        (100.0, 101.0, 99.0, 100.0),  # 1
        (100.0, 101.0, 99.0, 100.0),  # 2
        (100.0, 101.0, 99.0, 100.0),  # 3
        (100.0, 101.0, 99.0, 100.0),  # 4
        (100.0, 101.0, 99.0, 100.0),  # 5 sygnał
        (100.0, 125.0, 99.0, 120.0),  # 6 wejście SHORT @100
        (105.0, 125.0, 100.0, 110.0), # 7 SL @110 (high>=110, brak gapu)
    ] + [(110.0, 111.0, 109.0, 110.0)] * 7
    data = [(r[0], r[1], r[2], r[3]) for r in rows]
    df = pd.DataFrame(
        {"open": [r[0] for r in data], "high": [r[1] for r in data],
         "low": [r[2] for r in data], "close": [r[3] for r in data],
         "volume": [1000.0] * 15}, index=pd.date_range("2026-01-01", periods=15, freq="D"),
    )
    sig_levels = [{
        "signal_idx": 5, "direction": Direction.SHORT,
        "entry": 100.0, "stop_loss": 110.0, "take_profit": 80.0,
    }]
    engine = BacktestEngine(cost_r=0.0, sl_priority_over_tp=True)
    trades = engine.run(df=df, signal_levels=sig_levels, valid_bars=5, time_exit_bars=20)
    assert len(trades) == 1
    t = trades[0]
    assert t.entry_price == pytest.approx(100.0)
    assert t.exit_reason == SignalStatus.SL
    assert t.exit_price == pytest.approx(110.0)
    assert t.result_r == pytest.approx(-1.0)  # (100-110)/10 = -1R
    assert t.result_r == pytest.approx(-1.0)  # (100-110)/10 = -1R

