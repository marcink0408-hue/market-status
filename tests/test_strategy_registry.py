"""Testy StrategyRegistry: rejestracja, duplikaty, filtrowanie, wymagania,
izolacja błędów, wynik StrategyExecutionResult, współpraca z MarketEngine."""
from __future__ import annotations

import pytest

from src.market_status.contracts import (
    Direction,
    IndicatorResult,
    MarketContext,
    MarketStructure,
    StrategyExecutionStatus,
    StrategyInput,
    StrategyResult,
    StrategyType,
    Timeframe,
)
from src.market_status.strategies.interface import Strategy
from src.market_status.strategies.registry import StrategyRegistry


class _RaisingStrategy(Strategy):
    def __init__(self):
        self._id = "raising"
    @property
    def strategy_id(self): return self._id
    @property
    def strategy_name(self): return "Raising"
    @property
    def version(self): return "1.0.0"
    @property
    def strategy_type(self): return StrategyType.TREND
    @property
    def evidence_status(self): return "OBSERWACJA"
    @property
    def supported_instruments(self): return None
    @property
    def supported_classes(self): return None
    @property
    def required_timeframes(self): return [Timeframe.D1]
    @property
    def required_indicators(self): return []
    @property
    def required_data(self): return ["ohlc_d1"]
    @property
    def params(self): return {}
    @property
    def enabled(self): return True
    def evaluate(self, inputs): raise RuntimeError("boom")


class _NoSignalStrategy(Strategy):
    def __init__(self):
        self._id = "nosignal"
    @property
    def strategy_id(self): return self._id
    @property
    def strategy_name(self): return "NoSignal"
    @property
    def version(self): return "1.0.0"
    @property
    def strategy_type(self): return StrategyType.TREND
    @property
    def evidence_status(self): return "OBSERWACJA"
    @property
    def supported_instruments(self): return None
    @property
    def supported_classes(self): return None
    @property
    def required_timeframes(self): return [Timeframe.D1]
    @property
    def required_indicators(self): return []
    @property
    def required_data(self): return ["ohlc_d1"]
    @property
    def params(self): return {}
    @property
    def enabled(self): return True
    def evaluate(self, inputs):
        return StrategyResult(
            strategy_id=self._id, strategy_name=self.strategy_name, version="1.0.0",
            symbol=inputs.symbol, direction=Direction.NONE, conformity_pct=0.0,
            evidence_status="OBSERWACJA", is_ready=False,
            rejection_reason="brak sygnału",
        )

def _base_inputs() -> StrategyInput:
    return StrategyInput(
        symbol="us500",
        market_context=MarketContext(symbol="us500", timeframe=Timeframe.D1, trend_direction=Direction.LONG),
        market_structure=MarketStructure(symbol="us500", timeframe=Timeframe.H4),
        indicators=[IndicatorResult(name="SMA50", timeframe=Timeframe.D1, value=100.0, is_valid=True)],
    )


def test_register_duplicate_rejected():
    reg = StrategyRegistry()
    reg.register(_NoSignalStrategy())
    with pytest.raises(ValueError):
        reg.register(_NoSignalStrategy())


def test_get_list_active_config():
    reg = StrategyRegistry()
    s = _NoSignalStrategy()
    reg.register(s)
    assert reg.get("nosignal") is s
    assert reg.get_config("nosignal").strategy_id == "nosignal"
    assert reg.get_active() == [s]
    assert reg.unregister("nosignal") is True
    assert reg.get("nosignal") is None
    assert reg.unregister("nosignal") is False


def test_filter_by_instrument_and_class():
    reg = StrategyRegistry()

    class _IndexOnly(_NoSignalStrategy):
        @property
        def supported_classes(self): return ["INDEX"]
        @property
        def strategy_id(self): return "indexonly"
    reg.register(_IndexOnly())
    assert len(reg.filter_by_instrument("us500")) == 1


def test_filter_by_timeframe():
    reg = StrategyRegistry()
    reg.register(_NoSignalStrategy())
    assert len(reg.filter_by_timeframe("D1")) == 1
    assert len(reg.filter_by_timeframe("H1")) == 0


def test_check_requirements_missing():
    reg = StrategyRegistry()
    reg.register(_NoSignalStrategy())
    missing = reg.check_requirements("nosignal", available_timeframes=["H1"], available_indicators=[])
    assert missing == ["timeframe:D1"]


def test_evaluate_all_missing_data_and_success():
    reg = StrategyRegistry()
    reg.register(_NoSignalStrategy())
    results = reg.evaluate_all("us500", _base_inputs(),
                               available_timeframes=["D1"], available_indicators=["sma50"])
    assert len(results) == 1
    er = results[0]
    assert er.execution_status == StrategyExecutionStatus.SUCCESS
    assert er.result is not None
    assert er.result.direction == Direction.NONE
    assert er.result.is_ready is False


def test_evaluate_all_isolation_error():
    reg = StrategyRegistry()
    reg.register(_RaisingStrategy())
    reg.register(_NoSignalStrategy())
    results = reg.evaluate_all("us500", _base_inputs(),
                               available_timeframes=["D1"], available_indicators=[])
    by_id = {er.strategy_id: er for er in results}
    assert by_id["raising"].execution_status == StrategyExecutionStatus.STRATEGY_ERROR
    assert by_id["raising"].error is not None
    assert by_id["nosignal"].execution_status == StrategyExecutionStatus.SUCCESS


def test_best_strategy():
    reg = StrategyRegistry()
    res1 = StrategyResult(
        strategy_id="a", strategy_name="A", version="1.0.0", symbol="us500",
        direction=Direction.LONG, conformity_pct=80.0,
        evidence_status="OBSERWACJA", is_ready=False,
    )
    res2 = StrategyResult(
        strategy_id="b", strategy_name="B", version="1.0.0", symbol="us500",
        direction=Direction.LONG, conformity_pct=90.0,
        evidence_status="KANDYDAT", is_ready=False,
    )
    best = reg.best_strategy([res1, res2])
    assert best.strategy_id == "b"

