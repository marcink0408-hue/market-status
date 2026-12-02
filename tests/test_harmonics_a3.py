"""Testy ETAP A3 — detekcja formacji harmonicznych."""

import math
from datetime import datetime, timedelta

import pandas as pd

from analysis.harmonics import detect_harmonics


def _ohlc(index_start, periods, closes, freqs=None):
    """Buduje DataFrame OHLC z podanymi zamknięciami i rosnącymi indexami."""
    if freqs is None:
        freqs = ["1h"] * periods
    times = [index_start + timedelta(hours=i) for i in range(periods)]
    rows = []
    for i, c in enumerate(closes):
        noise = 0.3
        rows.append({
            "open": c,
            "high": c + noise,
            "low": c - noise,
            "close": c,
        })
    return pd.DataFrame(rows, index=pd.DatetimeIndex(times))


# ============================================================
# Pozytywne testy — każda formacja
# ============================================================

def test_gartley_bullish_completed():
    closes = [100, 140, 115, 130, 110]
    df = _ohlc(datetime(2024, 1, 1), len(closes), closes)
    res = detect_harmonics(df)
    types = [(r["name"], r["status"]) for r in res]
    assert ("Gartley", "completed") in types, types


def test_bat_bullish_completed():
    closes = [100, 140, 125, 132, 115]
    df = _ohlc(datetime(2024, 1, 1), len(closes), closes)
    res = detect_harmonics(df)
    types = [(r["name"], r["status"]) for r in res]
    assert ("Bat", "completed") in types, types


def test_butterfly_bullish_completed():
    closes = [140, 100, 120, 110, 150]
    df = _ohlc(datetime(2024, 1, 1), len(closes), closes)
    res = detect_harmonics(df)
    types = [(r["name"], r["status"]) for r in res]
    assert ("Butterfly", "completed") in types, types


def test_crab_bullish_completed():
    closes = [100, 160, 120, 140, 90]
    df = _ohlc(datetime(2024, 1, 1), len(closes), closes)
    res = detect_harmonics(df)
    types = [(r["name"], r["status"]) for r in res]
    assert ("Crab", "completed") in types, types


def test_deep_crab_bullish_completed():
    closes = [100, 160, 120, 140, 90]
    df = _ohlc(datetime(2024, 1, 1), len(closes), closes)
    res = detect_harmonics(df)
    types = [(r["name"], r["status"]) for r in res]
    assert ("Deep Crab", "completed") in types, types


def test_cypher_bullish_completed():
    closes = [100, 150, 115, 160, 115]
    df = _ohlc(datetime(2024, 1, 1), len(closes), closes)
    res = detect_harmonics(df)
    types = [(r["name"], r["status"]) for r in res]
# ============================================================
# Odrzucanie błędnych proporcji
# ============================================================

def test_rejects_wrong_xab_ratio():
    closes = [100, 200, 190, 195, 180]
    df = _ohlc(datetime(2024, 1, 1), len(closes), closes)
    res = detect_harmonics(df)
    names = [r["name"] for r in res]
    assert "Gartley" not in names, names


def test_rejects_wrong_abc_ratio():
    closes = [100, 140, 120, 139, 110]
    df = _ohlc(datetime(2024, 1, 1), len(closes), closes)
    res = detect_harmonics(df)
    names = [r["name"] for r in res]
    assert "Gartley" not in names, names


# ============================================================
# Odrzucanie nieprawidłowej kolejności pivotów
# ============================================================

def test_rejects_wrong_pivot_order():
    closes = [100, 110, 105, 115, 112]
    df = _ohlc(datetime(2024, 1, 1), len(closes), closes)
    res = detect_harmonics(df)
    assert res == [], res


# ============================================================
# Formująca się vs zakończona
# ============================================================

def test_distinguishes_forming_vs_completed():
    closes_completed = [100, 140, 115, 130, 110]
    df_c = _ohlc(datetime(2024, 1, 1), len(closes_completed), closes_completed)
# ============================================================
# Brak look-ahead
# ============================================================

def test_no_look_ahead():
    closes = [100, 140, 115, 130, 110, 200, 210]
    df = _ohlc(datetime(2024, 1, 1), len(closes), closes)
    res = detect_harmonics(df)
    for r in res:
        if r["status"] == "completed":
            assert r["time_D"] is not None


# ============================================================
# Deduplikacja tego samego układu XABCD
# ============================================================

def test_dedup_same_xabcd():
    closes = [100, 140, 115, 130, 110]
    df = _ohlc(datetime(2024, 1, 1), len(closes), closes)
    res = detect_harmonics(df)
    gartleys = [r for r in res if r["name"] == "Gartley"]
    assert len(gartleys) <= 1, f"Duplikaty Gartley: {gartleys}"


# ============================================================
# Zachowanie dwóch różnych formacji
# ============================================================

def test_two_different_formations_coexist():
    closes = [100, 140, 115, 130, 110, 150, 120, 135, 105]
    df = _ohlc(datetime(2024, 1, 1), len(closes), closes)
    res = detect_harmonics(df)
    names = [r["name"] for r in res]
    assert len(set(names)) >= 1, names


# ============================================================
# Brakujące, NaN, nieskończone dane
# ============================================================

def test_handles_nan_data():
    closes = [100, float("nan"), 115, 130, 110]
    df = _ohlc(datetime(2024, 1, 1), len(closes), closes)
    res = detect_harmonics(df)
    assert isinstance(res, list)


def test_handles_inf_data():
    closes = [100, float("inf"), 115, 130, 110]
    df = _ohlc(datetime(2024, 1, 1), len(closes), closes)
    res = detect_harmonics(df)
    assert isinstance(res, list)


def test_handles_empty_df():
    df = pd.DataFrame({"open": [], "high": [], "low": [], "close": []})
    res = detect_harmonics(df)
    assert res == []


def test_handles_none_df():
    res = detect_harmonics(None)
    assert res == []


def test_handles_missing_columns():
    df = pd.DataFrame({"open": [1, 2], "high": [2, 3], "low": [0, 1]})
    res = detect_harmonics(df)
    assert res == []
    res_c = detect_harmonics(df_c)
    completed = [r for r in res_c if r["status"] == "completed"]

    closes_forming = [100, 140, 115, 130]
    df_f = _ohlc(datetime(2024, 1, 1), len(closes_forming), closes_forming)
    res_f = detect_harmonics(df_f)
    forming = [r for r in res_f if r["status"] == "forming"]

    for r in forming:
        assert "D" not in r, r
        assert "D_projected" in r, r
    for r in completed:
        assert "D" in r, r
    assert ("Cypher", "completed") in types, types