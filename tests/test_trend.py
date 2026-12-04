# tests/test_trend.py — testy syntetyczne dla analysis/trend.py (Faza 2, F3-LITE).
from __future__ import annotations

import pandas as pd
import pytest

from analysis.trend import analyze_trend, direction_v2


def _make_df(close_values, start="2024-01-01", freq="h"):
    n = len(close_values)
    idx = pd.date_range(start, periods=n, freq=freq, tz="UTC")
    close = pd.Series(close_values, index=idx)
    high = close + 0.5
    low = close - 0.5
    open_ = close + 0.1
    return pd.DataFrame({"open": open_, "high": high, "low": low, "close": close})


def _make_uptrend_closes(n_cycles=4):
    """Generuje ceny z wyraźnym trendem wzrostowym (HH + HL).

    Każdy cykl: wzrost do szczytu (swing high), korekta do dołka (swing low),
    kolejny wyższy szczyt i wyższy dołek. Odległość między swingami wystarczająca
    dla SWING_CONFIRMATION_BARS=3 (potwierdzenie 3 świec z każdej strony).
    """
    closes = []
    base = 100.0
    for cycle in range(n_cycles):
        # Wzrost do swing high (4 świece w górę)
        for j in range(4):
            closes.append(base + j)
        # Korekta w dół do swing low (4 świece w dół, ale nie poniżej poprzedniego dołka)
        for j in range(3, -1, -1):
            closes.append(base + j)
        base += 4  # kolejny cykl zaczyna się wyżej (wyższe szczyty i dołki)
    return closes


def _make_downtrend_closes(n_cycles=4):
    """Generuje ceny z wyraźnym trendem spadkowym (LH + LL)."""
    closes = []
    base = 200.0
    for cycle in range(n_cycles):
        # Spadek do swing low (4 świece w dół)
        for j in range(4):
            closes.append(base - j)
        # Odbicie w górę do swing high (4 świece w górę, ale nie powyżej poprzedniego szczytu)
        for j in range(3, -1, -1):
            closes.append(base - j)
        base -= 4  # kolejny cykl niżej (niższe szczyty i niższe dołki)
    return closes


def _make_range_closes(n_cycles=8):
    """Generuje ceny w zakresie bocznym (brak jasnego trendu).

    Ostatnie dwa różne poziomy szczytów to LH (opad), ale ostatnie dwa
    różne poziomy dołków to HL (wzrost) — mieszanka HH/HL/LH/LL daje RANGE.
    """
    closes = []
    for cycle in range(n_cycles):
        # Wyższy szczyt, wyższy dołek (HH + HL)
        for j in range(4):
            closes.append(100 + j)
        for j in range(3, -1, -1):
            closes.append(100 + j)
        # Niższy szczyt, wyższy dołek (LH + HL) — mieszanka
        for j in range(4):
            closes.append(95 + j)
        for j in range(3, -1, -1):
            closes.append(102 + j)
    return closes


def test_analyze_trend_pure_uptrend():
    closes = _make_uptrend_closes(8)
    df = _make_df(closes)
    res = analyze_trend(df, "TEST", "4H")
    assert res["trend"] == "UP", f"Oczekiwano UP, otrzymano {res['trend']} ({res['reason']})"
    assert res["data_ok"] is True


def test_analyze_trend_pure_downtrend():
    closes = _make_downtrend_closes(8)
    df = _make_df(closes)
    res = analyze_trend(df, "TEST", "4H")
    assert res["trend"] == "DOWN", f"Oczekiwano DOWN, otrzymano {res['trend']} ({res['reason']})"
    assert res["data_ok"] is True


def test_analyze_trend_range():
    closes = _make_range_closes(8)
    df = _make_df(closes)
    res = analyze_trend(df, "TEST", "4H")
    assert res["trend"] == "RANGE", f"Oczekiwano RANGE, otrzymano {res['trend']} ({res['reason']})"
    assert res["data_ok"] is True


def test_analyze_trend_insufficient_data():
    df = _make_df([100, 101, 102, 103, 104])
    res = analyze_trend(df, "TEST", "4H")
    assert res["trend"] == "UNKNOWN"
    assert res["data_ok"] is False


def test_analyze_trend_ema_values():
    closes = list(range(250, 0, -1))
    df = _make_df(closes)
    res = analyze_trend(df, "TEST", "4H")
    assert res["ema50"] is not None


def test_analyze_trend_bos_up():
    closes = _make_uptrend_closes(8)
    closes.append(closes[-1] + 10)
    df = _make_df(closes)
    res = analyze_trend(df, "TEST", "4H")
    assert res["trend"] == "UP"
    assert "bos" in res


def test_analyze_trend_wick_does_not_change_trend():
    closes = _make_uptrend_closes(8)
    closes = closes[:200]
    idx = pd.date_range("2024-01-01", periods=len(closes), freq="h", tz="UTC")
    highs = [c + 10 for c in closes]
    lows = [c - 0.5 for c in closes]
    df = pd.DataFrame({"open": closes, "high": highs, "low": lows, "close": closes}, index=idx)
    res = analyze_trend(df, "TEST", "4H")
    assert res["trend"] in ("UP", "RANGE"), f"Trend nie powinien zmienić się na DOWN przez knot: {res['trend']}"


def test_analyze_trend_swing_noise_filter():
    closes = [100.0 + (i % 3) * 0.01 for i in range(100)]
    df = _make_df(closes)
    res = analyze_trend(df, "TEST", "4H")
    assert res["trend"] in ("RANGE", "UNKNOWN")


# ---------------------------------------------------------------------------
# direction_v2 — tabela kierunku 1D/4H
# ---------------------------------------------------------------------------

def test_direction_v2_both_up():
    d, c, r = direction_v2("UP", "UP", True, True)
    assert d == "LONG"
    assert c == "wysoka"
    assert "UP" in r


def test_direction_v2_both_down():
    d, c, r = direction_v2("DOWN", "DOWN", True, True)
    assert d == "SHORT"
    assert c == "wysoka"
    assert "DOWN" in r


def test_direction_v2_conflict():
    d, c, r = direction_v2("UP", "DOWN", True, True)
    assert d == "BRAK"
    assert c is None

    d, c, r = direction_v2("DOWN", "UP", True, True)
    assert d == "BRAK"


def test_direction_v2_1d_range_4h_up():
    d, c, r = direction_v2("RANGE", "UP", True, True)
    assert d == "LONG"
    assert c == "niska"


def test_direction_v2_1d_range_4h_down():
    d, c, r = direction_v2("RANGE", "DOWN", True, True)
    assert d == "SHORT"
    assert c == "niska"


def test_direction_v2_1d_up_4h_range():
    d, c, r = direction_v2("UP", "RANGE", True, True)
    assert d == "BRAK"


def test_direction_v2_1d_down_4h_range():
    d, c, r = direction_v2("DOWN", "RANGE", True, True)
    assert d == "BRAK"


def test_direction_v2_both_range():
    d, c, r = direction_v2("RANGE", "RANGE", True, True)
    assert d == "BRAK"


def test_direction_v2_missing_1d():
    d, c, r = direction_v2("UNKNOWN", "UP", False, True)
    assert d == "BRAK"


def test_direction_v2_missing_4h():
    d, c, r = direction_v2("UP", "UNKNOWN", True, False)
    assert d == "BRAK"


def test_direction_v2_1h_irrelevant():
    d, c, r = direction_v2("UP", "UP", True, True)
    assert d == "LONG"


# ---------------------------------------------------------------------------
# Brak lookahead — wynik na obciętej serii == wynik na pełnej serii
# ---------------------------------------------------------------------------

def test_no_lookahead_trend_stable_after_extension():
    closes = _make_uptrend_closes(10)

    df_full = _make_df(closes)
    res_full = analyze_trend(df_full, "TEST", "4H")

    df_cut = _make_df(closes[:-20])
    res_cut = analyze_trend(df_cut, "TEST", "4H")

    # Trend musi być taki sam (brak lookahead: stare swingi nie zmieniają się po dopisaniu nowych danych).
    assert res_cut["trend"] == res_full["trend"] == "UP", (
        f"Obcięte: {res_cut['trend']}, Pełne: {res_full['trend']}"
    )


def test_no_lookahead_1d_4h_direction_stable():
    closes = _make_uptrend_closes(10)

    df_full_1d = _make_df(closes)
    df_full_4h = _make_df(closes)
    res_1d_full = analyze_trend(df_full_1d, "TEST", "1D")
    res_4h_full = analyze_trend(df_full_4h, "TEST", "4H")
    dir_full = direction_v2(res_1d_full["trend"], res_4h_full["trend"],
                            res_1d_full["data_ok"], res_4h_full["data_ok"])

    df_cut_1d = _make_df(closes[:-20])
    df_cut_4h = _make_df(closes[:-20])
    res_1d_cut = analyze_trend(df_cut_1d, "TEST", "1D")
    res_4h_cut = analyze_trend(df_cut_4h, "TEST", "4H")
    dir_cut = direction_v2(res_1d_cut["trend"], res_4h_cut["trend"],
                           res_1d_cut["data_ok"], res_4h_cut["data_ok"])

    assert dir_cut[0] == dir_full[0], f"Obcięte: {dir_cut}, Pełne: {dir_full}"
    assert dir_cut[1] == dir_full[1]