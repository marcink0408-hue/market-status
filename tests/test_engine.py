"""Testy MarketEngine: pełny przebieg, wiele instrumentów, izolacja awarii
jednego instrumentu, agregacja strategii, cache wskaźników w ramach przebiegu."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pandas as pd
import pytest

from src.market_status.contracts import (
    Candle,
    DataQualityLevel,
    Direction,
    EngineRunReport,
    EngineStatus,
    StrategyExecutionStatus,
    Timeframe,
)
from src.market_status.data.interfaces import DataProvider, FetchResult
from src.market_status.data.registry import DEFAULT_REGISTRY
from src.market_status.engine.market_engine import MarketEngine
from src.market_status.indicators.framework import default_indicator_engine


def _naive_utc(ts: datetime) -> datetime:
    if ts.tzinfo is not None:
        ts = ts.astimezone(timezone.utc).replace(tzinfo=None)
    return ts


def _candles(n: int = 300, last: datetime | None = None) -> list[Candle]:
    base = _naive_utc(last or datetime(2026, 12, 14, 10, 0, 0))
    out = []
    close = 100.0
    for i in range(n):
        ts = base - timedelta(days=n - 1 - i)
        close += (0.5 if i % 2 == 0 else -0.3)
        out.append(Candle(
            instrument_id="us500", timeframe=Timeframe.D1, timestamp=ts,
            open=close, high=close + 1.0, low=close - 1.0, close=close,
            volume=1000.0, source="mock", quality=DataQualityLevel.OK,
        ))
    return out


class _MockProvider(DataProvider):
    def __init__(self, candles_by_tf: dict, errors: dict | None = None):
        self.candles_by_tf = candles_by_tf
        self.errors = errors or {}
        self.calls = []
    @property
    def provider_name(self): return "mock"
    @property
    def provider_type(self): return "mock"
    def fetch_candles(self, instrument_id, timeframe, start=None, end=None, limit=None):
        self.calls.append((instrument_id, timeframe))
        key = (instrument_id, timeframe)
        if key in self.errors:
            err, code = self.errors[key]
            return FetchResult([], "mock", _naive_utc(datetime(2026, 12, 8)), error=err, error_code=code)
        return FetchResult(self.candles_by_tf.get(key, []), "mock", _naive_utc(datetime(2026, 12, 8)))
    def supports_timeframe(self, timeframe): return timeframe in ("D1", "W1", "MN1")
    def health_check(self): return True, None


def _build_candles_by_tf(symbols: dict) -> dict:
    out = {}
    for symbol, n in symbols.items():
        base = _naive_utc(datetime(2026, 12, 14, 10, 0, 0))
        close = 100.0
        d1 = []
        for i in range(n):
            ts = base - timedelta(days=n - 1 - i)
            close += (0.4 if i % 2 == 0 else -0.2)
            d1.append(Candle(
                instrument_id=symbol, timeframe=Timeframe.D1, timestamp=ts,
                open=close, high=close + 1.0, low=close - 1.0, close=close,
                volume=1000.0, source="mock", quality=DataQualityLevel.OK,
            ))
        out[(symbol, Timeframe.D1)] = d1
        out[(symbol, Timeframe.W1)] = d1[: max(1, n // 4)]
        out[(symbol, Timeframe.MN1)] = d1[: max(1, n // 4)]
    return out


def test_engine_analyze_all_ok():
    provider = _MockProvider(_build_candles_by_tf({"us500": 300, "gold": 300}))
    engine = MarketEngine(provider=provider, indicator_engine=default_indicator_engine())
    report = engine.analyze_all(symbols=["us500", "gold"])
    assert isinstance(report, EngineRunReport)
    assert report.total_instruments == 2
    assert report.successful_instruments == 2
    assert report.data_error_instruments == 0
    assert report.engine_status == EngineStatus.OK
    by_sym = {a.symbol: a for a in report.analyses}
    assert "us500" in by_sym and "gold" in by_sym
    # strategie uruchomione
    assert len(by_sym["us500"].execution_results) == 1
    assert all(er.execution_status == StrategyExecutionStatus.SUCCESS for er in by_sym["us500"].execution_results)


def test_engine_isolation_one_instrument_fails():
    candles = _build_candles_by_tf({"us500": 300, "usdjpy": 300})
    provider = _MockProvider(candles, errors={("usdjpy", Timeframe.D1): ("Brak danych", "NO_HISTORY")})
    engine = MarketEngine(provider=provider, indicator_engine=default_indicator_engine())
    report = engine.analyze_all(symbols=["us500", "usdjpy"])
    assert report.total_instruments == 2
    assert report.successful_instruments == 1
    assert report.data_error_instruments == 1
    assert report.engine_status in (EngineStatus.PARTIAL, EngineStatus.OK)
    by_sym = {a.symbol: a for a in report.analyses}
    assert by_sym["us500"].engine_status == EngineStatus.OK
    assert by_sym["usdjpy"].engine_status == EngineStatus.DATA_ERROR
    assert by_sym["usdjpy"].error is not None


def test_engine_unknown_instrument():
    provider = _MockProvider({})
    engine = MarketEngine(provider=provider)
    analysis = engine.analyze("nieznane")
    assert analysis.engine_status == EngineStatus.DATA_ERROR
    assert "Nieznany instrument" in analysis.error


def test_engine_indicator_cache_per_run():
    provider = _MockProvider(_build_candles_by_tf({"us500": 300}))
    eng = default_indicator_engine()
    engine = MarketEngine(provider=provider, indicator_engine=eng)
    engine.analyze_all(symbols=["us500"])
    keys_before = sorted(eng._cache.keys())
    engine.analyze_all(symbols=["us500"])
    keys_after = sorted(eng._cache.keys())
    assert keys_before == keys_after  # cache czyszczone na start każdego symbolu — nie rośnie w nieskończoność
