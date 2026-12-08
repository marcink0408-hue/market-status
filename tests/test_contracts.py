"""Testy kontraktów centralnych (Pydantic v2): typy, enumy, walidacja,
serializacja/deserializacja, null, zgodność między warstwami."""
from __future__ import annotations

from datetime import datetime, timezone

import pytest
from pydantic import ValidationError

from src.market_status.contracts import (
    Candle,
    DataQuality,
    DataQualityLevel,
    Direction,
    EngineRunReport,
    EngineStatus,
    EvidenceStatus,
    Instrument,
    InstrumentClass,
    InstrumentSpec,
    MarketAnalysis,
    MarketContext,
    MarketStructure,
    MultiTimeframeAnalysis,
    ProviderType,
    SignalStatus,
    StrategyExecutionResult,
    StrategyExecutionStatus,
    StrategyResult,
    StrategyType,
    Timeframe,
    TimeframeRole,
    TradingSignal,
)
from src.market_status.ops.freshness import FreshnessLevel
from src.market_status.ops.publish import InstrumentPublication, PublicationContract
from src.market_status.signals.lifecycle import SignalStatus as LifecycleSignalStatus


def _naive_utc(ts: datetime) -> datetime:
    if ts.tzinfo is not None:
        ts = ts.astimezone(timezone.utc).replace(tzinfo=None)
    return ts
def test_instrument_spec_and_registry_contract():
    spec = InstrumentSpec(
        contract_size_text="50 USD za punkt",
        value_per_point=50.0,
        value_per_point_verified=True,
        quote_ccy="USD",
        min_lot=0.005,
        min_lot_verified=True,
        lot_step=0.005,
        lot_step_verified=True,
        pip_size=1.0,
        pip_size_verified=False,
        verified=True,
        source="panel xStation 2026-12-06",
    )
    inst = Instrument(
        instrument_id="us500", display_name="US 500", symbol="us500",
        instrument_class=InstrumentClass.INDEX, provider_symbol="^GSPC",
        xtb_symbol="US500", group="INDEKSY", intervals=["D1", "H4", "H1"],
        quote_ccy="USD", market_tz="America/New_York", params={},
        is_active=True, decimals=2, spec=spec,
    )
    assert inst.symbol == "us500"
    assert inst.xtb_symbol == "US500"
    assert inst.provider_symbol == "^GSPC"
    assert inst.is_active is True
    d = inst.model_dump(mode="json")
    inst2 = Instrument.model_validate(d)
    assert inst2 == inst


def test_engine_run_report_serialization():
    report = EngineRunReport(
        run_id="run_1",
        engine_version="3.0.0-rebuild",
        total_instruments=5,
        successful_instruments=4,
        data_error_instruments=1,
        engine_status=EngineStatus.PARTIAL,
        errors=["usdjpy: brak danych"],
    )
    d = report.model_dump(mode="json")
    r2 = EngineRunReport.model_validate(d)
    assert r2.run_id == "run_1"
    assert r2.engine_status == EngineStatus.PARTIAL
    assert r2.data_error_instruments == 1


def test_publication_contract_fields_and_research():
    contract = PublicationContract(
        run_id="run_1",
        generated_at=_naive_utc(datetime(2026, 12, 6, 20, 0, 0)).isoformat(),
        run_status=EngineStatus.OK,
        data_status=FreshnessLevel.CURRENT,
        instruments=[
            InstrumentPublication(
                symbol="us500", xtb_symbol="US500", group="INDEKSY",
                price=5500.0, atr=50.0, regime="UP", status="READY",
                signal={"entry": 5490.0, "stop_loss": 5450.0, "take_profit": 5600.0, "rr": 2.0},
                data_freshness={"D1": "CURRENT"},
                data_reliable=True,
            )
        ],
        research=[{"strategy_id": "trend_pullback_ema", "evidence_class": "PROMISING"}],
    )
    assert contract.schema_version == "1.0.0"
    assert contract.research == [{"strategy_id": "trend_pullback_ema", "evidence_class": "PROMISING"}]
    d = contract.model_dump(mode="json")
    c2 = PublicationContract.model_validate(d)
    assert c2.run_id == "run_1"
    assert len(c2.instruments) == 1
    assert c2.instruments[0].status == "READY"
    assert c2.instruments[0].signal["rr"] == 2.0
    assert c2.research[0]["evidence_class"] == "PROMISING"


def test_publication_contract_optional_fields_null():
    contract = PublicationContract(
        run_id="run_2",
        generated_at=_naive_utc(datetime(2026, 12, 6, 20, 0, 0)).isoformat(),
        run_status=EngineStatus.DATA_ERROR,
        data_status=FreshnessLevel.STALE,
        instruments=[],
    )
    assert contract.research == []
    assert contract.warnings == []
    assert contract.active_signals == []
    d = contract.model_dump(mode="json")
    PublicationContract.model_validate(d)


def test_signal_status_and_trading_signal_enum():
    assert LifecycleSignalStatus.CANDIDATE == "CANDIDATE"
    assert LifecycleSignalStatus.ACTIVE == "ACTIVE"
    assert LifecycleSignalStatus.ENTRY_REACHED == "ENTRY_REACHED"
    assert LifecycleSignalStatus.TARGET_REACHED == "TARGET_REACHED"
    assert LifecycleSignalStatus.STOP_LOSS_REACHED == "STOP_LOSS_REACHED"
    assert LifecycleSignalStatus.INVALIDATED == "INVALIDATED"
    assert LifecycleSignalStatus.EXPIRED == "EXPIRED"
    assert LifecycleSignalStatus.CANCELLED == "CANCELLED"
    assert LifecycleSignalStatus.CLOSED == "CLOSED"

    s = TradingSignal(
        symbol="us500", strategy_id="trend_pullback_ema", direction=Direction.LONG,
        entry=5490.0, stop_loss=5450.0, tp1=5590.0, tp2=5680.0,
        rr=2.0, valid_bars=3, time_exit_bars=20,
        signal_bar_time=_naive_utc(datetime(2026, 12, 6, 10, 0, 0)),
    )
    assert s.status == SignalStatus.PENDING
    assert s.direction == Direction.LONG


def test_timeframe_and_provider_type_values():
    assert Timeframe.D1 == "D1" and Timeframe.H4 == "H4" and Timeframe.H1 == "H1"
    assert ProviderType.YAHOO == "yahoo" and ProviderType.STOOQ == "stooq"
    assert TimeframeRole.D1_CONTEXT == "D1_CONTEXT"
    assert TimeframeRole.H1_ACTIVATION == "H1_ACTIVATION"
    assert StrategyType.TREND == "TREND"
    assert StrategyType.CONTINUATION == "CONTINUATION"
    assert StrategyType.BREAKOUT == "BREAKOUT"
    assert StrategyType.PATTERN == "PATTERN"


def test_data_quality_null_and_flags():
    dq = DataQuality(
        symbol="usdjpy", timeframe="D1", bars_count=0, min_bars_required=250,
        last_bar_time=None, data_age_days=None, is_fresh=False,
        has_gaps=False, is_complete=False, error="Brak danych",
    )
    assert dq.is_complete is False
    assert dq.error == "Brak danych"
    dq2 = DataQuality.model_validate(dq.model_dump(mode="json"))
    assert dq2 == dq


def test_market_analysis_optional_nulls():
    m = MarketAnalysis(
        symbol="usdjpy", xtb_symbol="USDJPY", group="USD",
        price=None, atr=None, atr_pct=None,
        market_context=MarketContext(symbol="usdjpy", timeframe=Timeframe.D1),
        market_structure=MarketStructure(symbol="usdjpy", timeframe=Timeframe.H4),
        engine_status=EngineStatus.DATA_ERROR,
        error="Brak kompletnych danych (D1)",
    )
    assert m.price is None
    assert m.best_strategy_id is None
    assert m.engine_status == EngineStatus.DATA_ERROR

