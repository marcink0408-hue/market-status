"""Testy warstwy DATA: rejestr instrumentów, normalizacja OHLC, walidacja,
jakość, cache. Kontrolowane dane testowe — bez sieci."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pandas as pd
import pytest

from src.market_status.contracts import (
    Candle,
    DataQualityLevel,
    Direction,
    InstrumentClass,
    Timeframe,
)
from src.market_status.data.cache import CacheEntry, FileCacheBackend, OHLCCache
from src.market_status.data.ohlc import deduplicate_candles, normalize_dataframe, sort_candles
from src.market_status.data.provider import (
    FetchResult,
    ProviderErrorCategory,
    YahooFinanceProvider,
)
from src.market_status.data.quality import assess_quality
from src.market_status.data.registry import (
    DEFAULT_REGISTRY,
    InstrumentRegistry,
    get_instrument,
    list_instruments,
)
from src.market_status.data.validation import validate_candles


def _naive_utc(ts: datetime) -> datetime:
    if ts.tzinfo is not None:
        ts = ts.astimezone(timezone.utc).replace(tzinfo=None)
    return ts


def _unique_candles(n: int = 10) -> list[Candle]:
    base = datetime(2026, 11, 27, 9, 30, 0)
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
                volume=1000.0 + i,
                source="test",
                quality=DataQualityLevel.OK,
            )
        )
    return out

# ---------------------------------------------------------------------------
# Rejestr instrumentów
# ---------------------------------------------------------------------------


def test_registry_list_and_get():
    assert list_instruments() == list(DEFAULT_REGISTRY.list_instruments())
    assert len(DEFAULT_REGISTRY.list_symbols()) == 12
    inst = get_instrument("us500")
    assert inst is not None
    assert inst.symbol == "us500"
    assert inst.xtb_symbol == "US500"
    assert inst.provider_symbol == "^GSPC"
    assert get_instrument("nieznane") is None


def test_registry_instrument_classes_and_groups():
    symbols = [i.symbol for i in list_instruments() if i.instrument_class == InstrumentClass.INDEX]
    assert "us500" in symbols and "uk100" in symbols
    forex = [i.symbol for i in list_instruments() if i.instrument_class == InstrumentClass.FOREX]
    assert "eurusd" in forex and "usdjpy" in forex
    kom = [i.symbol for i in list_instruments() if i.instrument_class == InstrumentClass.COMMODITY]
    assert "gold" in kom


def test_registry_duplicate_rejected():
    reg = InstrumentRegistry({"eurusd": get_instrument("eurusd")})
    reg.register(get_instrument("us500"))  # pierwsze rejestracja OK
    with pytest.raises(Exception):
        reg.register(get_instrument("us500"))  # duplikat odrzucany


def test_registry_provider_symbol_mapping():
    reg = DEFAULT_REGISTRY
    assert reg.provider_symbol_for("us500") == "^GSPC"
    assert reg.get_by_provider_symbol("^GSPC").symbol == "us500"
    assert reg.get_by_symbol("eurusd").symbol == "eurusd"
    assert reg.require("gold").instrument_id == "gold"
    with pytest.raises(Exception):
        reg.require("nie_exists")


# ---------------------------------------------------------------------------
# Normalizacja OHLC
# ---------------------------------------------------------------------------


def test_normalize_dataframe_valid():
    df = pd.DataFrame(
        {
            "open": [100.0, 101.0],
            "high": [105.0, 106.0],
            "low": [99.0, 100.0],
            "close": [101.0, 102.0],
            "volume": [1000.0, 1100.0],
        },
        index=pd.to_datetime(["2026-11-27", "2026-11-28"]),
    )
    candles = normalize_dataframe(df, "us500", Timeframe.D1, source="test")
    assert len(candles) == 2
    assert candles[0].open == 100.0 and candles[0].close == 101.0
    assert candles[0].volume == 1000.0
    assert candles[0].quality == DataQualityLevel.OK


def test_normalize_dataframe_high_equals_low_warning():
    df = pd.DataFrame(
        {"open": [100.0], "high": [100.0], "low": [100.0], "close": [100.0], "volume": [100.0]},
        index=pd.to_datetime(["2026-11-27"]),
    )
    candles = normalize_dataframe(df, "us500", Timeframe.D1, source="test")
    assert len(candles) == 1
    assert candles[0].quality == DataQualityLevel.WARNING
    assert candles[0].quality_note is not None and "high == low" in candles[0].quality_note


def test_normalize_dataframe_ohlc_violation_warning():
    df = pd.DataFrame(
        {"open": [100.0], "high": [101.0], "low": [99.0], "close": [102.0], "volume": [100.0]},
        index=pd.to_datetime(["2026-11-27"]),
    )
    candles = normalize_dataframe(df, "us500", Timeframe.D1, source="test")
    assert len(candles) == 1
    assert candles[0].quality == DataQualityLevel.WARNING


def test_normalize_dataframe_negative_price():
    df = pd.DataFrame(
        {"open": [-1.0], "high": [1.0], "low": [0.5], "close": [0.8], "volume": [100.0]},
        index=pd.to_datetime(["2026-11-27"]),
    )
    candles = normalize_dataframe(df, "us500", Timeframe.D1, source="test")
    assert len(candles) == 1


def test_normalize_dataframe_missing_columns_error():
    df = pd.DataFrame({"open": [1.0], "high": [2.0], "low": [0.5]}, index=pd.to_datetime(["2026-11-27"]))
    with pytest.raises(Exception):
        normalize_dataframe(df, "us500", Timeframe.D1, source="test")


def test_normalize_dataframe_empty():
    assert normalize_dataframe(pd.DataFrame(), "us500", Timeframe.D1, source="test") == []


def test_normalize_dataframe_duplicates_removed():
    df = pd.DataFrame(
        {
            "open": [100.0, 100.0, 102.0],
            "high": [105.0, 105.0, 107.0],
            "low": [99.0, 99.0, 100.0],
            "close": [101.0, 101.0, 103.0],
        },
        index=pd.to_datetime(["2026-11-27", "2026-11-27", "2026-11-28"]),
    )
    candles = normalize_dataframe(df, "us500", Timeframe.D1, source="test")
    assert len(candles) == 2  # duplikat usunięty (keep last)


def test_deduplicate_and_sort_candles():
    c1 = Candle(
        instrument_id="us500", timeframe=Timeframe.D1,
        timestamp=_naive_utc(datetime(2026, 11, 28)), open=1, high=2, low=0, close=1,
        volume=1, source="t", quality=DataQualityLevel.OK,
    )
    c2 = Candle(
        instrument_id="us500", timeframe=Timeframe.D1,
        timestamp=_naive_utc(datetime(2026, 11, 27)), open=1, high=2, low=0, close=1,
        volume=1, source="t", quality=DataQualityLevel.OK,
    )
    c3 = Candle(
        instrument_id="us500", timeframe=Timeframe.D1,
        timestamp=_naive_utc(datetime(2026, 11, 29)), open=9, high=9, low=9, close=9,
        volume=9, source="t", quality=DataQualityLevel.OK,
    )
    deduped = deduplicate_candles([c1, c2, c3, c1])
    assert len(deduped) == 3
    sorted_c = sort_candles(deduped)
    assert [c.timestamp for c in sorted_c] == [
        _naive_utc(datetime(2026, 11, 27)),
        _naive_utc(datetime(2026, 11, 28)),
        _naive_utc(datetime(2026, 11, 29)),
    ]


# ---------------------------------------------------------------------------
# Walidacja
# ---------------------------------------------------------------------------


def test_validate_candles_empty():
    res = validate_candles([], "us500", Timeframe.D1)
    assert res.is_valid is False
    assert res.quality_level == DataQualityLevel.ERROR
    assert "Brak danych" in res.errors[0]


def test_validate_candles_insufficient_history():
    res = validate_candles(_unique_candles(10), "us500", Timeframe.D1, min_bars=250)
    assert res.is_valid is False
    assert res.quality_level == DataQualityLevel.QUARANTINE
    assert any("Niewystarczająca historia" in e for e in res.errors)


def test_validate_candles_negative_price():
    bad = list(_unique_candles(260))
    bad[5] = Candle(
        instrument_id="us500", timeframe=Timeframe.D1,
        timestamp=_naive_utc(datetime(2026, 11, 27, 9, 30, 0)),
        open=-5.0, high=1.0, low=0.5, close=0.8, volume=100.0,
        source="t", quality=DataQualityLevel.OK,
    )
    res = validate_candles(bad, "us500", Timeframe.D1, min_bars=1)
    assert res.negative_price_count >= 1
    assert res.is_valid is False


def test_validate_candles_high_equals_low_info_not_error():
    candles = list(_unique_candles(260))
    candles[10] = Candle(
        instrument_id="us500", timeframe=Timeframe.D1,
        timestamp=_naive_utc(datetime(2026, 11, 27, 9, 30, 0)),
        open=100.0, high=100.0, low=100.0, close=100.0, volume=100.0,
        source="t", quality=DataQualityLevel.OK,
    )
    res = validate_candles(candles, "us500", Timeframe.D1, min_bars=1)
    assert res.high_equals_low_count >= 1


def test_validate_candles_ohlc_violation_warning():
    candles = list(_unique_candles(260))
    candles[20] = Candle(
        instrument_id="us500", timeframe=Timeframe.D1,
        timestamp=_naive_utc(datetime(2026, 11, 27, 9, 30, 0)),
        open=100.0, high=101.0, low=99.0, close=102.0, volume=100.0,
        source="t", quality=DataQualityLevel.OK,
    )
    res = validate_candles(candles, "us500", Timeframe.D1, min_bars=1)
    assert res.ohlc_violations_count >= 1


def test_validate_candles_stale_data():
    candles = []
    for i in range(260):
        candles.append(
            Candle(
                instrument_id="us500", timeframe=Timeframe.D1,
                timestamp=_naive_utc(datetime(2026, 11, 1, 9, 30, 0)),
                open=100.0 + i, high=105.0 + i, low=99.0 + i, close=101.0 + i,
                volume=1000.0, source="t", quality=DataQualityLevel.OK,
            )
        )
    res = validate_candles(candles, "us500", Timeframe.D1, min_bars=1, max_data_age_days=4)
    assert res.is_valid is False
    assert any("nieaktualne" in e for e in res.errors)


# ---------------------------------------------------------------------------
# Jakość (assess_quality)
# ---------------------------------------------------------------------------


def test_assess_quality_empty():
    dq = assess_quality(None, "usdjpy", "D1")
    assert dq.is_complete is False
    assert dq.is_fresh is False
    assert dq.bars_count == 0
    assert dq.error is not None


def test_assess_quality_ok():
    df = pd.DataFrame(
        {
            "open": [100.0] * 300,
            "high": [105.0] * 300,
            "low": [99.0] * 300,
            "close": [101.0] * 300,
            "volume": [1000.0] * 300,
        },
        index=pd.date_range("2026-11-01", periods=300, freq="D"),
    )
    dq = assess_quality(df, "us500", "D1", min_bars=250, max_data_age_days=4)
    assert dq.is_complete is True
    assert dq.bars_count == 300


# ---------------------------------------------------------------------------
# Cache
# ---------------------------------------------------------------------------


def test_cache_save_load_roundtrip(tmp_path):
    backend = FileCacheBackend(str(tmp_path / "cache"))
    cache = OHLCCache(backend=backend, default_ttl_seconds=3600)
    candles = _unique_candles(3)
    assert cache.save("us500", "D1", candles, source="test") is True
    loaded = cache.load("us500", "D1", require_fresh=True)
    assert loaded is not None
    assert len(loaded) == 3
    assert loaded[0].instrument_id == "us500"


def test_cache_entry_is_fresh_past_expiry():
    entry = CacheEntry(
        instrument_id="us500", timeframe="D1", source="test",
        candles=_unique_candles(3),
        fetched_at=_naive_utc(datetime(2026, 11, 1)),
        expires_at=_naive_utc(datetime(2026, 11, 2)),  # wyraźnie w przeszłości
    )
    assert entry.is_fresh is False


def test_cache_corrupted_file_returns_none(tmp_path):
    import os

    backend = FileCacheBackend(str(tmp_path / "cache"))
    cache = OHLCCache(backend=backend)
    path = os.path.join(tmp_path, "cache", "us500_D1.json")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write("{niepoprawne json")
    loaded = cache.load("us500", "D1", require_fresh=True)
    assert loaded is None


def test_cache_entry_to_from_dict():
    candles = _unique_candles(2)
    entry = CacheEntry(
        instrument_id="us500", timeframe="D1", source="test",
        candles=candles,
        fetched_at=_naive_utc(datetime(2026, 12, 6, 20, 0, 0)),
        expires_at=None,
    )
    d = entry.to_dict()
    e2 = CacheEntry.from_dict(d)
    assert e2.instrument_id == "us500"
    assert len(e2.candles) == 2
    assert e2.candles[0].close == candles[0].close


# ---------------------------------------------------------------------------
# Dostawca: normalizacja ramki (bez sieci)
# ---------------------------------------------------------------------------


def test_provider_normalize_multiindex_columns():
    df = pd.DataFrame(
        {
            ("open", "^GSPC"): [100.0, 101.0],
            ("high", "^GSPC"): [105.0, 106.0],
            ("low", "^GSPC"): [99.0, 100.0],
            ("close", "^GSPC"): [101.0, 102.0],
            ("volume", "^GSPC"): [1000.0, 1100.0],
        },
        index=pd.to_datetime(["2026-11-27", "2026-11-28"]),
    )
    provider = YahooFinanceProvider()
    candles = provider._normalize_dataframe(df, "us500", Timeframe.D1)
    assert len(candles) == 2
    assert candles[0].close == 101.0


def test_fetch_result_ok_property():
    res = FetchResult(candles=[], provider="yahoo", fetched_at=_naive_utc(datetime(2026, 12, 6)))
    assert res.ok is False
    res2 = FetchResult(
        candles=_unique_candles(1), provider="yahoo", fetched_at=_naive_utc(datetime(2026, 12, 6))
    )
    assert res2.ok is True


def test_provider_error_categories():
    assert ProviderErrorCategory.CONNECTION == "CONNECTION"
    assert ProviderErrorCategory.NO_HISTORY == "NO_HISTORY"
    assert ProviderErrorCategory.PARSE_ERROR == "PARSE_ERROR"
    assert ProviderErrorCategory.INSTRUMENT_NOT_FOUND == "INSTRUMENT_NOT_FOUND"

