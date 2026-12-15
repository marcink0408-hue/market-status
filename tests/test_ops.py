"""Testy warstwy OPS: bezpieczna publikacja (SafePublisher), blokada
równoczesnych przebiegów (RunLock), historia przebiegów (RunHistoryStore)
oraz scenariusze Orkiestratora z mockami."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import json
import os
import pytest

from src.market_status.contracts import (
    DataQualityLevel, EngineRunReport, EngineStatus,
)
from src.market_status.ops.config import OpsConfig
from src.market_status.ops.freshness import FreshnessLevel
from src.market_status.ops.monitoring import AlertManager
from src.market_status.ops.orchestrator import RunOrchestrator, OrchestratorResult
from src.market_status.ops.publish import (
    InstrumentPublication, PublicationContract, PublicationResult, SafePublisher,
)
from src.market_status.ops.run_manager import (
    RunConcurrencyError, RunHistoryStore, RunLock, RunRecord,
    RUN_STATUS_FULL_SUCCESS, RUN_STATUS_PARTIAL_SUCCESS,
    RUN_STATUS_NO_CURRENT_DATA,
)


def _utc(ts):
    if ts.tzinfo:
        ts = ts.astimezone(timezone.utc).replace(tzinfo=None)
    return ts


def _contract(run_status=EngineStatus.OK, data_status=FreshnessLevel.CURRENT,
              run_id="run_1", instruments=None):
    return PublicationContract(
        run_id=run_id,
        generated_at=_utc(datetime(2026, 12, 8, 10, 0, 0)).isoformat(),
        run_status=run_status,
        data_status=data_status,
        instruments=instruments or [
            InstrumentPublication(
                symbol="us500", xtb_symbol="US500", group="INDEKSY",
                price=5500.0, status="READY", data_reliable=True,
                data_freshness={"D1": "CURRENT"},
            )
        ],
    )

# ---------------------------------------------------------------------------
# SafePublisher
# ---------------------------------------------------------------------------


def test_publish_atomic_and_last_good_preserved(tmp_path):
    pub = SafePublisher(output_dir=str(tmp_path / "output"))
    contract = _contract()
    result = pub.publish(contract)
    assert result.ok is True
    assert os.path.exists(os.path.join(str(tmp_path / "output"), "state.json"))
    # pierwszy przebieg nie ma poprzedniego stanu do zachowania
    assert not os.path.exists(os.path.join(str(tmp_path / "output"), "state.last_good.json"))

    contract2 = _contract(run_id="run_2")
    prev = json.loads(
        open(os.path.join(str(tmp_path / "output"), "state.json"), encoding="utf-8").read())
    result2 = pub.publish(contract2, previous_state=prev)
    assert result2.ok is True
    assert result2.previous_state_preserved is True
    lg = json.load(open(os.path.join(str(tmp_path / "output"), "state.last_good.json"),
                        encoding="utf-8"))
    assert lg["run_id"] == "run_1"  # ostatni dobry stan zachowany


def test_publish_incomplete_run_not_published(tmp_path):
    pub = SafePublisher(output_dir=str(tmp_path / "output"))
    contract = _contract(run_status=EngineStatus.FAILED, instruments=[])
    result = pub.publish(contract)
    assert result.ok is False
    assert result.previous_state_preserved is True
    assert not os.path.exists(os.path.join(str(tmp_path / "output"), "state.json"))


def test_contract_validation_errors(tmp_path):
    pub = SafePublisher(output_dir=str(tmp_path / "output"))
    c = _contract(run_id="")
    assert pub.validate_contract(c)
    c2 = PublicationContract(
        run_id="c2",
        generated_at=_utc(datetime(2026, 12, 8, 10, 0, 0)).isoformat(),
        run_status=EngineStatus.OK,
        data_status=FreshnessLevel.CURRENT,
        instruments=[],
    )
    assert pub.validate_contract(c2)
    c3 = _contract(
        instruments=[
            InstrumentPublication(
                symbol="us500", xtb_symbol="US500", group="INDEKSY",
                status="DATA_ERROR", data_reliable=True,
                data_freshness={"D1": "CURRENT"},
            )
        ],
    )
    assert pub.validate_contract(c3)
    c4 = _contract()
    assert pub.validate_contract(c4) == []


def test_last_good_state_missing(tmp_path):
    pub = SafePublisher(output_dir=str(tmp_path / "output"))
    assert pub.last_good_state() is None


# ---------------------------------------------------------------------------
# RunLock
# ---------------------------------------------------------------------------


def test_run_lock_acquire_release(tmp_path, monkeypatch):
    lock = RunLock(runs_dir=str(tmp_path / "runs"))
    assert lock.acquire("run_1", pid=os.getpid(), started_at="t0") is True
    assert lock._owned is True
    lock2 = RunLock(runs_dir=str(tmp_path / "runs"))
    monkeypatch.setattr(RunLock, "_process_alive", staticmethod(lambda pid: True))
    with pytest.raises(RunConcurrencyError):
        lock2.acquire("run_2", pid=999, started_at="t1")
    lock.release()


def test_run_lock_stale_takeover(tmp_path, monkeypatch):
    monkeypatch.setattr(RunLock, "_process_alive", staticmethod(lambda pid: False))
    lock_path = os.path.join(str(tmp_path / "runs"), ".run.lock")
    os.makedirs(os.path.dirname(lock_path), exist_ok=True)
    with open(lock_path, "w", encoding="utf-8") as f:
        json.dump({"run_id": "dead", "pid": 999999, "started_at": "t0"}, f)
    lock = RunLock(runs_dir=str(tmp_path / "runs"))
    assert lock.acquire("run_new", pid=1, started_at="t1") is True
    lock.release()


# ---------------------------------------------------------------------------
# RunHistoryStore
# ---------------------------------------------------------------------------


def test_history_store_idempotent_no_overwrite(tmp_path):
    store = RunHistoryStore(runs_dir=str(tmp_path / "runs"))
    rec = RunRecord(run_id="run_1", started_at="t0")
    rec.finished_at = "t1"
    rec.status = RUN_STATUS_FULL_SUCCESS
    assert store.save(rec) is True
    assert store.save(rec) is False  # zakończony nie może być nadpisany


def test_history_store_last_good(tmp_path):
    store = RunHistoryStore(runs_dir=str(tmp_path / "runs"))
    assert store.last_good() is None
    r1 = RunRecord(run_id="r1", started_at="t0", finished_at="t1",
                   status=RUN_STATUS_PARTIAL_SUCCESS)
    r2 = RunRecord(run_id="r2", started_at="t0", finished_at="t1",
                   status=RUN_STATUS_FULL_SUCCESS)
    store.save(r1)
    store.save(r2)
    lg = store.last_good()
    assert lg is not None
    assert lg.run_id == "r2"  # ostatni sukces


# ---------------------------------------------------------------------------
# Orkiestrator — scenariusze z mockami
# ---------------------------------------------------------------------------


def _fake_engine(report):
    class E:
        VERSION = "3.0.0-rebuild"
        instrument_registry = None

        def analyze_all(self, symbols=None):
            return report

    return E()


def test_orchestrator_full_success(tmp_path):
    from src.market_status.data.interfaces import FetchResult, DataProvider
    from src.market_status.contracts import Candle, Timeframe

    class FakeProvider(DataProvider):
        provider_name = "fake"
        provider_type = "fake"

        def fetch_candles(self, instrument_id, timeframe, start=None, end=None, limit=None):
            base = _utc(datetime(2026, 12, 14, 10, 0, 0))
            candles = []
            close = 100.0
            for i in range(300):
                ts = base - timedelta(days=299 - i)
                close += (0.5 if i % 2 == 0 else -0.3)
                candles.append(Candle(
                    instrument_id=instrument_id, timeframe=timeframe, timestamp=ts,
                    open=close, high=close + 1, low=close - 1, close=close,
                    volume=1000.0, source="fake", quality=DataQualityLevel.OK,
                ))
            return FetchResult(candles=candles, provider="fake", fetched_at=base)

        def supports_timeframe(self, tf):
            return True

        def health_check(self):
            return True, None

    report = EngineRunReport(
        run_id="run_1", engine_status=EngineStatus.OK,
        total_instruments=1, successful_instruments=1, data_error_instruments=0,
    )
    engine = _fake_engine(report)
    pub = SafePublisher(output_dir=str(tmp_path / "output"))
    alert = AlertManager()
    orch = RunOrchestrator(
        config=OpsConfig(output_dir=str(tmp_path / "output"),
                         runs_dir=str(tmp_path / "runs")),
        provider=FakeProvider(), engine=engine, alert_manager=alert,
        publisher=pub,
    )
    res = orch.run(symbols=["us500"], timeframes=["D1"], force=True)
    assert res.status in (RUN_STATUS_FULL_SUCCESS, RUN_STATUS_PARTIAL_SUCCESS)
    assert res.publication_result is not None
    assert res.publication_result.ok is True


def test_orchestrator_no_current_data(tmp_path):
    from src.market_status.data.interfaces import FetchResult, DataProvider
    from src.market_status.contracts import Candle, Timeframe

    class EmptyProvider(DataProvider):
        provider_name = "fake"
        provider_type = "fake"

        def fetch_candles(self, instrument_id, timeframe, start=None, end=None, limit=None):
            return FetchResult(
                candles=[], provider="fake",
                fetched_at=_utc(datetime(2026, 12, 8)),
                error="Brak danych", error_code="NO_HISTORY",
            )

        def supports_timeframe(self, tf):
            return True

        def health_check(self):
            return True, None

    report = EngineRunReport(run_id="run_2", engine_status=EngineStatus.DATA_ERROR,
                             total_instruments=1, successful_instruments=0,
                             data_error_instruments=1)
    engine = _fake_engine(report)
    orch = RunOrchestrator(
        config=OpsConfig(output_dir=str(tmp_path / "output"),
                         runs_dir=str(tmp_path / "runs")),
        provider=EmptyProvider(), engine=engine,
    )
    res = orch.run(symbols=["us500"], timeframes=["D1"], force=True)
    assert res.status in (RUN_STATUS_NO_CURRENT_DATA, RUN_STATUS_PARTIAL_SUCCESS)

