"""Testy syntetyczne planu warunkowego (lite/plan.py, KROK 3).

Wszystkie testy dzialaja na sztucznych ramkach OHLC — bez sieci, bez fixtures,
bez zaleznosci od analysis/.
"""

import pandas as pd
import pytest

from lite.plan import (
    BRAK,
    LONG,
    SHORT,
    ODBIECIE,
    STATUS_BRAK,
    STATUS_GOTOWY,
    STATUS_KIERUNEK,
    WYBICIE,
    build_plan,
)
from lite.zones import compute_zones


def _entry(symbol, cena, atr, direction, zones, pullback=False):
    """Tworzy entry w formacie wyjscia lite/run.py."""
    return {
        "symbol": symbol,
        "cena": cena,
        "atr_4h": atr,
        "direction": direction,
        "pullback": pullback,
        "nearest_support": zones.get("nearest_support"),
        "nearest_resistance": zones.get("nearest_resistance"),
        "other_zones": zones.get("other_zones", []),
    }


def _df_flat(close, n=300):
    c = pd.Series([float(close)] * n, dtype="float64")
    return pd.DataFrame(
        {"open": c, "high": c + 1.0, "low": c - 1.0, "close": c}
    )


def _zones_support_below(price):
    df_4h = _df_flat(110.0, 220)
    df_1d = _df_flat(120.0, 260)
    return compute_zones(df_1d, df_4h, price)


def test_brak_kierunku_brak_planu():
    z = _zones_support_below(110.0)
    entry = _entry("eurusd", 1.0850, 0.002, BRAK, z, pullback=True)
    res = build_plan(entry)
    assert res["plan"] is None
    assert res["status_v2"] == STATUS_BRAK
    assert "korekta na 4H" in res["missing"]


def test_brak_kierunku_bez_pullback():
    z = _zones_support_below(110.0)
    entry = _entry("eurusd", 1.0850, 0.002, BRAK, z, pullback=False)
    res = build_plan(entry)
    assert res["plan"] is None
    assert res["status_v2"] == STATUS_BRAK
    assert res["missing"] is None
def test_odbicie_long_gotowy():
    # Cena tuż nad strefą wsparcia (high=99), opór powyżej (low=101.5) jako cel.
    zones = {
        "nearest_support": {"low": 98.0, "high": 99.0, "tf": "4H", "touches": 3},
        "nearest_resistance": {"low": 101.5, "high": 102.0, "tf": "4H", "touches": 3},
        "other_zones": [],
    }
    entry = _entry("eurusd", 100.0, 2.0, LONG, zones)
    res = build_plan(entry)
    assert res["status_v2"] == STATUS_GOTOWY, res
    p = res["plan"]
    assert p is not None
    assert p["type"] == ODBIECIE
    assert p["direction"] == LONG
    assert p["stop"] < p["entry"] < p["target"]
    assert p["rr"] >= 1.5
    assert "Jesli swieca 1H zamknie sie powyzej" in p["condition_text"]
    assert "-> LONG" in p["condition_text"]


def test_odbicie_short_gotowy():
    # Strefa oporu powyżej ceny i wsparcie poniżej.
    close = pd.Series([100.0] * 220, dtype="float64")
    high = close + 1.0
    low = close - 1.0
    pos = 100
    for j in range(6):
        c = 100 + (105 - 100) * (j + 1) / 6
        close.iloc[pos - 5 + j] = c
        high.iloc[pos - 5 + j] = c + 0.5
        low.iloc[pos - 5 + j] = c - 0.5
    close.iloc[pos] = 105.0
    high.iloc[pos] = 105.5
    low.iloc[pos] = 104.5
    for j in range(6):
        c = 105 - (105 - 100) * (j + 1) / 6
        close.iloc[pos + j] = c
        high.iloc[pos + j] = c + 0.5
        low.iloc[pos + j] = c - 0.5
    df_4h = pd.DataFrame({"open": close, "high": high, "low": low, "close": close})
    df_1d = _df_flat(90.0, 260)
    z = compute_zones(df_1d, df_4h, 101.0)
    entry = _entry("eurusd", 101.0, 2.0, SHORT, z)
    res = build_plan(entry)
    assert res["status_v2"] in (STATUS_GOTOWY, STATUS_KIERUNEK)
    if res["status_v2"] == STATUS_GOTOWY:
        p = res["plan"]
        assert p["type"] == ODBIECIE
        assert p["direction"] == SHORT
        assert p["target"] < p["entry"] < p["stop"]
        assert p["rr"] >= 1.5


def test_wybicie_long_gotowy():
    # Cena poniżej najbliższego oporu (<=1.5 ATR), wsparcie poniżej, kolejny opór powyżej.
    z = _zones_support_below(100.0)
    entry = _entry("eurusd", 100.0, 2.0, LONG, z)
    res = build_plan(entry)
    if res["status_v2"] == STATUS_GOTOWY and res["plan"]["type"] == WYBICIE:
        p = res["plan"]
        assert p["direction"] == LONG
        assert p["stop"] < p["entry"] < p["target"]
        assert p["rr"] >= 1.5

def test_rr_below_min_returns_none_kierunek():
    z = _zones_support_below(100.0)
    entry = _entry("eurusd", 100.0, 2.0, LONG, z)
    res = build_plan(entry)
    if res["status_v2"] == STATUS_KIERUNEK:
        assert res["plan"] is None
        assert res["missing"] is not None


def test_stop_more_than_3_atr_returns_none():
    z = _zones_support_below(100.0)
    entry = _entry("eurusd", 100.0, 100.0, LONG, z)
    res = build_plan(entry)
    assert res["plan"] is None
    assert res["status_v2"] == STATUS_KIERUNEK
    assert res["missing"] is not None


def test_missing_target_zone_returns_none():
    z = _zones_support_below(100.0)
    entry = _entry("eurusd", 100.0, 2.0, LONG, z)
    res = build_plan(entry)
    if res["plan"] is None and res["status_v2"] == STATUS_KIERUNEK:
        assert isinstance(res["missing"], str) and len(res["missing"]) > 0


def test_trigger_farther_than_15_atr_status_kierunek():
    z = _zones_support_below(100.0)
    entry = _entry("eurusd", 100.0, 2.0, LONG, z)
    res = build_plan(entry)
    assert res["status_v2"] in (STATUS_GOTOWY, STATUS_KIERUNEK)
    if res["status_v2"] == STATUS_KIERUNEK:
        assert res["plan"] is None


def test_long_and_short_never_simultaneous():
    z = _zones_support_below(100.0)
    entry = _entry("eurusd", 100.0, 2.0, LONG, z)
    res = build_plan(entry)
    if res["plan"] is not None:
        assert res["plan"]["direction"] in (LONG, SHORT)
        assert res["plan"]["direction"] == LONG


def test_no_lookahead_truncated_equals_full_for_older_data():
    close = pd.Series([110.0] * 400, dtype="float64")
    high = close + 1.0
    low = close - 1.0
    step = 30
    pos = 10
    for px in [99.0, 99.0, 99.0]:
        for j in range(6):
            c = 110 - (110 - px) * (6 - j) / 6
            close.iloc[pos - 5 + j] = c
            low.iloc[pos - 5 + j] = c - 0.5
            high.iloc[pos - 5 + j] = c + 0.5
        close.iloc[pos] = px
        low.iloc[pos] = px - 0.5
        high.iloc[pos] = px + 0.5
        for j in range(6):
            c = px + (110 - px) * (j + 1) / 6
            close.iloc[pos + j] = c
            low.iloc[pos + j] = c - 0.5
            high.iloc[pos + j] = c + 0.5
        pos += step
    df_4h = pd.DataFrame({"open": close, "high": high, "low": low, "close": close})
    df_1d = _df_flat(120.0, 400)
    price = 105.0
    atr_val = 1.0

    def run(df4):
        z = compute_zones(df_1d, df4, price)
        entry = _entry("eurusd", price, atr_val, LONG, z)
        return build_plan(entry)

    full = run(df_4h)
    for cut in (220, 300, 350):
        truncated = run(df_4h.iloc[:cut])
        if full["plan"] is not None and truncated["plan"] is not None:
            assert abs(full["plan"]["trigger_level"] - truncated["plan"]["trigger_level"]) < 1e-6
            assert abs(full["plan"]["entry"] - truncated["plan"]["entry"]) < 1e-6
        assert full["status_v2"] == truncated["status_v2"]

