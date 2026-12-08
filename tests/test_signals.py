"""Testy warstwy SIGNALS: tworzenie i idempotencja, cykl życia (wszystkie
statusy), reguła 5-dniowej wygaśnięcia (nie resetowana przy aktualizacji),
detekcja zdarzeń cenowych, odporność na uszkodzone repozytorium."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from src.market_status.contracts import (
    Direction,
    StrategyResult,
)
from src.market_status.signals.clock import FixedClock
from src.market_status.signals.lifecycle import (
    SignalStatus,
    is_legal_transition,
    is_terminal,
)
from src.market_status.signals.manager import SignalManager
from src.market_status.signals.model import Signal
from src.market_status.signals.detection import detect_price_events
from src.market_status.signals.repository import JsonSignalRepository


def _naive_utc(ts):
    if ts.tzinfo:
        ts = ts.astimezone(timezone.utc).replace(tzinfo=None)
    return ts


def _result(direction=Direction.LONG, conformity=100.0, is_ready=True):
    return StrategyResult(
        strategy_id="trend_pullback_ema", strategy_name="Trend Pullback EMA",
        version="1.0.0", symbol="us500", direction=direction,
        conformity_pct=conformity, evidence_status="OBSERWACJA",
        is_ready=is_ready,
        signal={"entry": 100.0, "stop_loss": 90.0, "take_profit": 120.0,
                "rr": 2.0, "atr": 10.0},
    )


def _smgr(tmp_path, moment=None):
    repo = JsonSignalRepository(base_dir=str(tmp_path / "signals"))
    clock = FixedClock(moment or _naive_utc(datetime(2026, 12, 1, 10, 0, 0)))
    return SignalManager(repository=repo, clock=clock)

# ---------------------------------------------------------------------------
# Tworzenie i idempotencja
# ---------------------------------------------------------------------------


def test_create_candidate_and_idempotency(tmp_path):
    sm = _smgr(tmp_path)
    r1 = sm.process_strategy_result("us500", "trend_pullback_ema", "1.0.0",
                                    "CONTINUATION", _result())
    r2 = sm.process_strategy_result("us500", "trend_pullback_ema", "1.0.0",
                                    "CONTINUATION", _result())
    assert r1.created is True
    assert r2.created is False  # duplikat nie tworzy nowego sygnału
    assert r1.signal_id == r2.signal_id
    sig = sm.get_signal(r1.signal_id)
    assert sig.lifecycle_status == SignalStatus.CANDIDATE
    assert sig.direction == Direction.LONG


def test_no_signal_does_not_create_active(tmp_path):
    sm = _smgr(tmp_path)
    res = sm.process_strategy_result("usdjpy", "trend_pullback_ema", "1.0.0",
                                     "CONTINUATION",
                                     StrategyResult(
                                         strategy_id="trend_pullback_ema",
                                         strategy_name="TPE", version="1.0.0",
                                         symbol="usdjpy", direction=Direction.NONE,
                                         conformity_pct=0.0, evidence_status="OBSERWACJA",
                                         is_ready=False,
                                         rejection_reason="brak trendu",
                                     ))
    assert res.created is False
    assert sm.list_signals() == []


# ---------------------------------------------------------------------------
# Cykl życia i reguła 5-dniowej wygaśnięcia
# ---------------------------------------------------------------------------


def test_all_lifecycle_statuses_valid():
    terminal = {
        SignalStatus.INVALIDATED, SignalStatus.EXPIRED,
        SignalStatus.CANCELLED, SignalStatus.CLOSED,
    }
    for st in (SignalStatus.CANDIDATE, SignalStatus.ACTIVE,
               SignalStatus.ENTRY_REACHED, SignalStatus.TARGET_REACHED,
               SignalStatus.STOP_LOSS_REACHED, SignalStatus.INVALIDATED,
               SignalStatus.EXPIRED, SignalStatus.CANCELLED,
               SignalStatus.CLOSED):
        assert is_terminal(st) == (st in terminal)
    assert is_legal_transition(SignalStatus.CANDIDATE, SignalStatus.ACTIVE)
    assert is_legal_transition(SignalStatus.ACTIVE, SignalStatus.ENTRY_REACHED)
    assert not is_legal_transition(SignalStatus.CLOSED, SignalStatus.ACTIVE)


def test_expiry_five_days_not_reset_on_update(tmp_path):
    moment = _naive_utc(datetime(2026, 12, 1, 10, 0, 0))
    sm = _smgr(tmp_path, moment)
    res = sm.process_strategy_result("us500", "trend_pullback_ema", "1.0.0",
                                     "CONTINUATION", _result())
    act = sm.activate_signal(res.signal_id)
    assert act.activated is True
    sig = sm.get_signal(res.signal_id)
    assert sig.valid_until == moment + timedelta(days=5)
    assert sig.lifecycle_status == SignalStatus.ACTIVE

    # aktualizacja sygnału (nowa analiza) NIE resetuje valid_until
    later = moment + timedelta(days=2)
    sm._clock = FixedClock(later)
    sm.process_strategy_result("us500", "trend_pullback_ema", "1.0.0",
                               "CONTINUATION", _result())
    sig = sm.get_signal(res.signal_id)
    assert sig.valid_until == moment + timedelta(days=5)  # nie zmienione

    # wygaśnięcie w dniu 5
    expiry_day = moment + timedelta(days=5)
    sm._clock = FixedClock(expiry_day)
    out = sm.expire_signals(as_of=expiry_day)
    sig = sm.get_signal(res.signal_id)
    assert sig.lifecycle_status == SignalStatus.EXPIRED


def test_not_expired_before_day_five(tmp_path):
    moment = _naive_utc(datetime(2026, 12, 1, 10, 0, 0))
    sm = _smgr(tmp_path, moment)
    res = sm.process_strategy_result("us500", "trend_pullback_ema", "1.0.0",
                                     "CONTINUATION", _result())
    sm.activate_signal(res.signal_id)
    day4 = moment + timedelta(days=4)
    sm._clock = FixedClock(day4)
    out = sm.expire_signals(as_of=day4)
    sig = sm.get_signal(res.signal_id)
    assert sig.lifecycle_status == SignalStatus.ACTIVE  # jeszcze nie wygasł


# ---------------------------------------------------------------------------
# Detekcja zdarzeń cenowych
# ---------------------------------------------------------------------------


def test_detection_entry_sl_tp_and_ambiguous():
    sig = Signal(
        instrument_id="us500", strategy_id="s", strategy_version="1.0.0",
        direction=Direction.LONG, entry=100.0, stop_loss=90.0,
        take_profit=120.0,
    )
    ts = _naive_utc(datetime(2026, 12, 1, 10, 0, 0))

    det = detect_price_events(sig, 105.0, 95.0, 102.0, ts)
    assert any(e.event_type == "entry_reached" for e in det.events)

    det = detect_price_events(sig, 105.0, 85.0, 90.0, ts)
    assert any(e.event_type == "stop_loss_reached" for e in det.events)

    det = detect_price_events(sig, 125.0, 115.0, 118.0, ts)
    assert any(e.event_type == "take_profit_reached" for e in det.events)

    # ambiguous: SL i TP w jednej świecy, entry nie trafione
    sig2 = Signal(
        instrument_id="us500", strategy_id="s", strategy_version="1.0.0",
        direction=Direction.LONG, entry=120.0, stop_loss=90.0,
        take_profit=110.0,
    )
    det = detect_price_events(sig2, 115.0, 85.0, 100.0, ts)
    assert det.ambiguous is True
    assert len(det.events) == 2  # SL + TP, bez entry


def test_monitor_candle_transitions(tmp_path):
    moment = _naive_utc(datetime(2026, 12, 1, 10, 0, 0))
    sm = _smgr(tmp_path, moment)
    res = sm.process_strategy_result("us500", "trend_pullback_ema", "1.0.0",
                                     "CONTINUATION", _result())
    sm.activate_signal(res.signal_id)
    # najpierw Entry (ACTIVE -> ENTRY_REACHED), potem SL (-> STOP_LOSS_REACHED -> CLOSED)
    ts_entry = moment + timedelta(days=1)
    sm.monitor_candle(res.signal_id, 105.0, 99.0, 101.0, ts_entry)
    sig = sm.get_signal(res.signal_id)
    assert sig.lifecycle_status == SignalStatus.ENTRY_REACHED
    ts_sl = moment + timedelta(days=2)
    sm.monitor_candle(res.signal_id, 95.0, 85.0, 90.0, ts_sl)
    sig = sm.get_signal(res.signal_id)
    assert sig.lifecycle_status == SignalStatus.CLOSED


# ---------------------------------------------------------------------------
# Odporność na uszkodzone repozytorium
# ---------------------------------------------------------------------------


def test_corrupted_signals_file_graceful(tmp_path):
    import os
    d = tmp_path / "signals"
    d.mkdir()
    with open(d / "signals.json", "w", encoding="utf-8") as f:
        f.write("{niepoprawne json")
    repo = JsonSignalRepository(base_dir=str(d))
    diag = repo.diagnostics()
    assert diag["total_signals"] == 0
    assert len(diag["load_errors"]) >= 1
    # po zapisie nowego sygnału plik jest ponownie poprawny
    repo.save_signal(Signal(
        instrument_id="us500", strategy_id="s", strategy_version="1.0.0",
        direction=Direction.LONG,
    ))
    assert len(repo.list_signals()) == 1

