"""Testy konfiguracji lite/config.py."""
from lite.config import (
    FX_SYMBOLS,
    JPY_SYMBOLS,
    MIN_CANDLES,
    SNAPSHOT_TFS,
    SYMBOLS,
    ZONE_BONUS_1D,
    ZONE_FRESHNESS_DECAY,
    ZONE_MAX_ABOVE,
    ZONE_MAX_BELOW,
    ZONE_MAX_OTHER,
    ZONE_MIN_WIDTH_ATR_MULT,
    ZONE_PIVOT_K,
    ZONE_TOL_ATR_MULT,
)


def test_symbols_11():
    assert len(SYMBOLS) == 11


def test_min_candles_4h_is_220():
    # EMA200 potrzebuje 200 swiec; min 4H = 220.
    assert MIN_CANDLES["4H"] == 220
    assert MIN_CANDLES["1D"] == 250
    assert MIN_CANDLES["1H"] == 300


def test_snapshot_tfs():
    assert SNAPSHOT_TFS == ("1H", "4H", "1D")


def test_fx_and_jpy_classification():
    assert "usdjpy" in JPY_SYMBOLS
    assert "usdjpy" in FX_SYMBOLS
    assert "eurusd" in FX_SYMBOLS
    assert "w20" not in FX_SYMBOLS


def test_zone_constants():
    assert ZONE_PIVOT_K == 5
    assert ZONE_TOL_ATR_MULT == 0.5
    assert ZONE_MIN_WIDTH_ATR_MULT == 0.2
    assert ZONE_MAX_ABOVE == 4
    assert ZONE_MAX_BELOW == 4
    assert ZONE_MAX_OTHER == 8
    assert ZONE_BONUS_1D == 2.0
    assert ZONE_FRESHNESS_DECAY == 0.95