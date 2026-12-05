"""Testy konfiguracji lite/config.py."""
from lite.config import (
    CORRELATION_GROUPS,
    DEFERRED,
    FX_SYMBOLS,
    JPY_SYMBOLS,
    MIN_CANDLES,
    SNAPSHOT_TFS,
    SYMBOLS,
    YF_TICKERS,
    ZONE_BONUS_1D,
    ZONE_FRESHNESS_DECAY,
    ZONE_MAX_ABOVE,
    ZONE_MAX_BELOW,
    ZONE_MAX_OTHER,
    ZONE_MIN_WIDTH_ATR_MULT,
    ZONE_PIVOT_K,
    ZONE_TOL_ATR_MULT,
)

ACTIVE = {"us500", "uk100", "eurusd", "usdjpy", "gold"}


def test_symbols_all_deferred_after_quality_site():
    """Po sito jakosci danych (2026-12-05) wszystkie 5 instrumentow odrzucone -> SYMBOLS puste, bez zamiennika."""
    assert set(SYMBOLS) == set()
    assert len(SYMBOLS) == 0


def test_deferred_reasons():
    assert set(DEFERRED) == {
        "w20", "eu50", "silver", "copper", "usdpln", "eurpln",
        "us500", "uk100", "eurusd", "usdjpy", "gold",
    }
    assert DEFERRED and all(isinstance(v, str) and v for v in DEFERRED.values())


def test_yf_tickers_active_only():
    assert set(YF_TICKERS) == ACTIVE
    assert YF_TICKERS["us500"] == "^GSPC"
    assert YF_TICKERS["uk100"] == "^FTSE"
    assert YF_TICKERS["eurusd"] == "EURUSD=X"
    assert YF_TICKERS["usdjpy"] == "USDJPY=X"
    assert YF_TICKERS["gold"] == "GC=F"


def test_min_candles_4h_is_220():
    # EMA200 potrzebuje 200 swiec; min 4H = 220.
    assert MIN_CANDLES["4H"] == 220
    assert MIN_CANDLES["1D"] == 250
    assert MIN_CANDLES["1H"] == 300


def test_snapshot_tfs():
    assert SNAPSHOT_TFS == ("1H", "4H", "1D")


def test_fx_and_jpy_classification():
    assert "usdjpy" in JPY_SYMBOLS
    assert "eurusd" in FX_SYMBOLS
    assert "usdjpy" not in FX_SYMBOLS
    assert "w20" not in FX_SYMBOLS
    assert "eurpln" not in FX_SYMBOLS
    assert "usdpln" not in FX_SYMBOLS


def test_correlation_groups_active():
    assert CORRELATION_GROUPS["USD"] == ["eurusd", "usdjpy", "gold"]
    assert CORRELATION_GROUPS["INDEKSY"] == ["us500", "uk100"]
    assert all(
        s in ACTIVE for group in CORRELATION_GROUPS.values() for s in group
    )


def test_zone_constants():
    assert ZONE_PIVOT_K == 5
    assert ZONE_TOL_ATR_MULT == 0.5
    assert ZONE_MIN_WIDTH_ATR_MULT == 0.2
    assert ZONE_MAX_ABOVE == 4
    assert ZONE_MAX_BELOW == 4
    assert ZONE_MAX_OTHER == 8
    assert ZONE_BONUS_1D == 2.0
    assert ZONE_FRESHNESS_DECAY == 0.95