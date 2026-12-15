"""Testy centralnej polityki świeżości (FreshnessEvaluator): statusy
CURRENT / DELAYED_OK / STALE / INCOMPLETE / UNRELIABLE, weekendy,
różne interwały, niepełna ostatnia świeca, opóźnienie dostawcy."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pandas as pd
import pytest

from src.market_status.contracts import (
    Candle,
    DataQuality,
    DataQualityLevel,
    Timeframe,
)
from src.market_status.ops.config import OpsConfig
from src.market_status.ops.freshness import FreshnessEvaluator, FreshnessLevel


def _naive_utc(ts: datetime) -> datetime:
    if ts.tzinfo is not None:
        ts = ts.astimezone(timezone.utc).replace(tzinfo=None)
    return ts


def _candles(n: int, last: datetime) -> list[Candle]:
    base = _naive_utc(last) - timedelta(days=n - 1)
    out = []
    for i in range(n):
        out.append(
            Candle(
                instrument_id="us500",
                timeframe=Timeframe.D1,
                timestamp=_naive_utc(base + timedelta(days=i)),
                open=100.0 + i,
                high=105.0 + i,
                low=99.0 + i,
                close=101.0 + i,
                volume=1000.0,
                source="test",
                quality=DataQualityLevel.OK,
            )
        )
    return out


def _quality(bars_count: int, last_bar_time: datetime, complete: bool = True,
             error: str | None = None, ohlc_violations: int = 0,
             duplicates: int = 0) -> DataQuality:
    return DataQuality(
        symbol="us500", timeframe="D1", bars_count=bars_count,
        min_bars_required=250, last_bar_time=_naive_utc(last_bar_time),
        data_age_days=None, is_fresh=True, has_gaps=False,
        high_equals_low_count=0, ohlc_violations_count=ohlc_violations,
        is_complete=complete, error=error,
    )


def _evaluator(reference_now: datetime) -> FreshnessEvaluator:
    return FreshnessEvaluator(OpsConfig(max_data_age_days_d1=4, provider_delay_minutes=0))

def test_freshness_current_when_recent_and_complete():
    ref = _naive_utc(datetime(2026, 12, 8, 10, 0, 0))
    last = ref - timedelta(days=2)
    ev = _evaluator(ref)
    candles = _candles(260, last)
    q = _quality(260, last)
    a = ev.evaluate("us500", Timeframe.D1, candles, quality=q, reference_now=ref)
    assert a.level == FreshnessLevel.CURRENT
    assert a.is_fresh is True
    assert a.is_reliable is True
    assert a.publishable is True


def test_freshness_stale_when_too_old():
    ref = _naive_utc(datetime(2026, 12, 8, 10, 0, 0))
    last = ref - timedelta(days=10)
    ev = _evaluator(ref)
    candles = _candles(260, last)
    q = _quality(260, last)
    a = ev.evaluate("us500", Timeframe.D1, candles, quality=q, reference_now=ref)
    assert a.level == FreshnessLevel.STALE
    assert a.is_fresh is False


def test_freshness_weekend_not_automatically_stale():
    ref = _naive_utc(datetime(2026, 12, 6, 10, 0, 0))  # niedziela
    last = ref - timedelta(days=3)  # piątek
    ev = _evaluator(ref)
    candles = _candles(260, last)
    q = _quality(260, last)
    a = ev.evaluate("us500", Timeframe.D1, candles, instrument_market_tz="America/New_York",
                    quality=q, reference_now=ref)
    assert a.level != FreshnessLevel.STALE


def test_freshness_incomplete_when_few_bars():
    ref = _naive_utc(datetime(2026, 12, 8, 10, 0, 0))
    last = ref - timedelta(days=1)
    ev = _evaluator(ref)
    candles = _candles(50, last)
    q = _quality(50, last, complete=False, error="Za mało świec")
    a = ev.evaluate("us500", Timeframe.D1, candles, quality=q, reference_now=ref)
    assert a.level == FreshnessLevel.INCOMPLETE


def test_freshness_unreliable_when_critical_errors():
    ref = _naive_utc(datetime(2026, 12, 8, 10, 0, 0))
    last = ref - timedelta(days=1)
    ev = _evaluator(ref)
    candles = _candles(260, last)
    q = DataQuality(
        symbol="us500", timeframe="D1", bars_count=260, min_bars_required=250,
        last_bar_time=_naive_utc(last), data_age_days=1.0, is_fresh=True,
        has_gaps=False, high_equals_low_count=0, ohlc_violations_count=0,
        is_complete=True, error="Brak danych",
    )
    a = ev.evaluate("us500", Timeframe.D1, candles, quality=q, reference_now=ref)
    assert a.level == FreshnessLevel.UNRELIABLE
    assert a.is_reliable is False


def test_freshness_unreliable_when_ohlc_violations():
    ref = _naive_utc(datetime(2026, 12, 8, 10, 0, 0))
    last = ref - timedelta(days=1)
    ev = _evaluator(ref)
    candles = _candles(260, last)
    q = _quality(260, last, ohlc_violations=5)
    a = ev.evaluate("us500", Timeframe.D1, candles, quality=q, reference_now=ref)
    assert a.level == FreshnessLevel.UNRELIABLE
    assert a.is_reliable is False


def test_freshness_delayed_ok_when_slightly_old():
    ref = _naive_utc(datetime(2026, 12, 8, 10, 0, 0))
    last = ref - timedelta(days=4, hours=12)
    ev = _evaluator(ref)
    candles = _candles(260, last)
    q = _quality(260, last)
    a = ev.evaluate("us500", Timeframe.D1, candles, quality=q, reference_now=ref)
    assert a.level == FreshnessLevel.DELAYED_OK
    assert a.is_fresh is True


def test_freshness_h4_one_day_limit():
    ref = _naive_utc(datetime(2026, 12, 8, 10, 0, 0))
    last = ref - timedelta(days=3)
    ev = _evaluator(ref)
    candles = _candles(260, last)
    q = _quality(260, last)
    a = ev.evaluate("usdjpy", Timeframe.W1, candles, quality=q, reference_now=ref)
    assert a.level == FreshnessLevel.DELAYED_OK


def test_freshness_h1_six_hours():
    ref = _naive_utc(datetime(2026, 12, 8, 10, 0, 0))
    last = ref - timedelta(days=2)
    ev = _evaluator(ref)
    candles = _candles(260, last)
    q = _quality(260, last)
    a = ev.evaluate("usdjpy", Timeframe.MN1, candles, quality=q, reference_now=ref)
    assert a.level == FreshnessLevel.DELAYED_OK


def test_freshness_no_candles_unreliable():
    ref = _naive_utc(datetime(2026, 12, 8, 10, 0, 0))
    ev = _evaluator(ref)
    q = _quality(0, ref, complete=False, error="Brak danych")
    a = ev.evaluate("us500", Timeframe.D1, [], quality=q, reference_now=ref)
    assert a.level == FreshnessLevel.UNRELIABLE
    assert a.is_reliable is False


def test_publishable_only_current_or_delayed_and_reliable():
    ref = _naive_utc(datetime(2026, 12, 8, 10, 0, 0))
    last = ref - timedelta(days=2)
    ev = _evaluator(ref)
    candles = _candles(260, last)
    q = _quality(260, last)
    a = ev.evaluate("us500", Timeframe.D1, candles, quality=q, reference_now=ref)
    assert a.publishable is True
    q2 = _quality(260, last, ohlc_violations=3)
    a2 = ev.evaluate("us500", Timeframe.D1, candles, quality=q2, reference_now=ref)
    assert a2.publishable is False

