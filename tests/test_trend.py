# tests/test_trend.py — testy syntetyczne dla analysis/trend.py (Faza 2c, F3-LITE).
# Detekcja pivotów ZigZag bez lookahead, próg TREND_ZIGZAG_ATR × ATR(14).
from __future__ import annotations

import pandas as pd
import pytest

from analysis.trend import analyze_trend, direction_v2, detect_pivots_zigzag
from config import TREND_MIN_BARS

# Domyślny próg z config.py (TREND_ZIGZAG_ATR = 2.0). Testy syntetyczne są
# skaliowane tak, by odwrócenia zamknięcia wyraźnie przewyższały 2 × ATR(14).
ZZ_MULT = 2.0

# Testy syntetyczne używają krótkich serii — min_bars=TREND_MIN_BARS (50)
# omija bramkę jakości (300/250), która dotyczy tylko danych rynkowych.
MIN_BARS_TEST = TREND_MIN_BARS


def _make_df(closes, high_wick=0.5, low_wick=0.5, start="2024-01-01", freq="h"):
    n = len(closes)
    idx = pd.date_range(start, periods=n, freq=freq, tz="UTC")
    close = pd.Series(closes, index=idx)
    high = close + high_wick
    low = close - low_wick
    open_ = close + 0.1
    return pd.DataFrame({"open": open_, "high": high, "low": low, "close": close})


def _make_uptrend_closes(n_cycles=10):
    """Czysty wzrost (HH + HL): wzrost 4×+2, korekta 4×−2, co cykl netto +6.

    Skok zamknięcia między cyklami (6 pkt) i korekta (8 pkt) przewyższają
    próg 2 × ATR(14) (ATR ≈ 2.5 → próg ≈ 5), więc pivoty są potwierdzane.
    """
    closes = []
    base = 100.0
    for _ in range(n_cycles):
        for j in range(4):
            closes.append(base + 2 * j)      # wzrost do szczytu
        for j in range(3, -1, -1):
            closes.append(base + 2 * j - 2)  # korekta, ale dołek wyższy niż w poprzednim cyklu
        base += 6  # wyższy szczyt i wyższy dołek
    return closes


def _make_downtrend_closes(n_cycles=10):
    """Czysty spadek (LH + LL): lusterko uptrendu."""
    closes = []
    base = 200.0
    for _ in range(n_cycles):
        for j in range(4):
            closes.append(base - 2 * j)      # spadek do dołka
        for j in range(3, -1, -1):
            closes.append(base - 2 * j + 2)  # odbicie, ale szczyt niższy niż w poprzednim cyklu
        base -= 6  # niższy szczyt i niższy dołek
    return closes


def _make_range_closes(n_cycles=10):
    """Boczny: cykl A (HH+HL) mieszany z cyklem B (LH+HL) — brak jasnej sekwencji."""
    closes = []
    for cycle in range(n_cycles):
        if cycle % 2 == 0:
            base = 100.0
            for j in range(4):
                closes.append(base + 2 * j)
            for j in range(3, -1, -1):
                closes.append(base + 2 * j - 2)
        else:
            base = 96.0
            for j in range(4):
                closes.append(base + 2 * j)
            for j in range(3, -1, -1):
                closes.append(base + 2 * j - 2)
    return closes


def test_analyze_trend_pure_uptrend():
    closes = _make_uptrend_closes(10)
    df = _make_df(closes)
    res = analyze_trend(df, "TEST", "4H", max_age_hours=None)
    assert res["trend"] == "UP", f"Oczekiwano UP, otrzymano {res['trend']} ({res['reason']})"
    assert res["data_ok"] is True
    assert res["pivot_count"] >= 4


def test_analyze_trend_pure_downtrend():
    closes = _make_downtrend_closes(10)
    df = _make_df(closes)
    res = analyze_trend(df, "TEST", "4H", max_age_hours=None)
    assert res["trend"] == "DOWN", f"Oczekiwano DOWN, otrzymano {res['trend']} ({res['reason']})"
    assert res["data_ok"] is True
    assert res["pivot_count"] >= 4


def test_analyze_trend_range():
    closes = _make_range_closes(10)
    df = _make_df(closes)
    res = analyze_trend(df, "TEST", "4H", max_age_hours=None)
    assert res["trend"] in ("RANGE", "UNKNOWN"), f"Oczekiwano RANGE/UNKNOWN, otrzymano {res['trend']} ({res['reason']})"


def test_analyze_trend_insufficient_data():
    df = _make_df([100, 101, 102, 103, 104])
    res = analyze_trend(df, "TEST", "4H", max_age_hours=None)
    assert res["trend"] == "UNKNOWN"
    assert res["data_ok"] is False


def test_analyze_trend_ema_values():
    closes = list(range(250, 0, -1))
    df = _make_df(closes)
    res = analyze_trend(df, "TEST", "4H", max_age_hours=None)
    assert res["ema50"] is not None


def test_analyze_trend_bos_up():
    closes = _make_uptrend_closes(8)
    closes.append(closes[-1] + 30)  # zamknięcie wybija ponad ostatni pivot HIGH
    df = _make_df(closes)
    res = analyze_trend(df, "TEST", "4H", max_age_hours=None)
    assert res["trend"] == "UP"
    assert res["bos"] is True


def test_analyze_trend_bos_down():
    closes = _make_downtrend_closes(8)
    closes.append(closes[-1] - 30)  # zamknięcie wybija poniżej ostatniego pivotu LOW
    df = _make_df(closes)
    res = analyze_trend(df, "TEST", "4H", max_age_hours=None)
    assert res["trend"] == "DOWN"
    assert res["bos"] is True


def test_analyze_trend_wick_knot_does_not_flip_to_down():
    """Jedna świeca z ogromnym knotem górnym nie odwraca trendu w DOWN.

    Próg ZigZag oparty na ATR(14) rośnie przy dużym zakresie świecy, więc
    knot sam w sobie nie tworzy potwierdzonego pivotu spadkowego.
    """
    closes = _make_uptrend_closes(8)
    closes = closes[:200]
    highs = list(closes)
    highs[50] = closes[50] + 1000.0  # gigantyczny knot górny (knot)
    df = _make_df(closes, high_wick=0.5)
    df["high"] = highs
    res = analyze_trend(df, "TEST", "4H", max_age_hours=None)
    assert res["trend"] != "DOWN", f"Knot nie może stworzyć trendu DOWN: {res['trend']}"


def test_analyze_trend_swing_noise_filter():
    """Szum mniejszy niż próg 2 × ATR(14) nie tworzy trendu."""
    closes = [100.0 + (i % 3) * 0.01 for i in range(200)]
    df = _make_df(closes)
    res = analyze_trend(df, "TEST", "4H", max_age_hours=None)
    assert res["trend"] in ("RANGE", "UNKNOWN"), f"Szum nie powinien tworzyć trendu: {res['trend']}"
    assert res["pivot_count"] == 0


# ---------------------------------------------------------------------------
# Brak lookahead — wynik na obciętej serii == wyniku na pełnej po dopisaniu
# późniejszych świec; potwierdzone pivoty nigdy się nie zmieniają.
# ---------------------------------------------------------------------------


def _series_equal_up_to(a, b, n):
    return [(p["type"], round(p["price"], 6)) for p in a[:n]] == [(p["type"], round(p["price"], 6)) for p in b[:n]]


def test_no_lookahead_trend_stable_after_extension():
    closes = _make_uptrend_closes(16)
    df_full = _make_df(closes)
    res_full = analyze_trend(df_full, "TEST", "4H", max_age_hours=None)
    df_cut = _make_df(closes[:-40])
    res_cut = analyze_trend(df_cut, "TEST", "4H", max_age_hours=None)
    # Stałe potwierdzone pivoty nie zmieniają się po dopisaniu nowych danych.
    n_cut = len(res_cut["pivots"])
    assert n_cut > 0
    assert _series_equal_up_to(res_full["pivots"], res_cut["pivots"], n_cut)
    assert res_cut["trend"] == res_full["trend"] == "UP"


def test_no_lookahead_cut_at_pivot_boundary():
    """Wynik dla świecy i na obciętej serii (przed nowymi świecami) jest identyczny."""
    closes = _make_uptrend_closes(12)
    cut_at = 80
    df_full = _make_df(closes)
    df_cut = _make_df(closes[:cut_at])
    res_full = analyze_trend(df_full, "TEST", "4H", max_age_hours=None)
    res_cut = analyze_trend(df_cut, "TEST", "4H", max_age_hours=None)
    n_cut = len(res_cut["pivots"])
    assert n_cut > 0
    assert _series_equal_up_to(res_full["pivots"], res_cut["pivots"], n_cut)
    assert res_cut["trend"] == res_full["trend"]


def test_no_lookahead_1d_4h_direction_stable():
    closes = _make_uptrend_closes(16)
    df_full_1d = _make_df(closes)
    df_full_4h = _make_df(closes)
    dir_full = direction_v2(
        analyze_trend(df_full_1d, "TEST", "1D", max_age_hours=None)["trend"],
        analyze_trend(df_full_4h, "TEST", "4H", max_age_hours=None)["trend"],
        True, True,
    )
    df_cut_1d = _make_df(closes[:-40])
    df_cut_4h = _make_df(closes[:-40])
    dir_cut = direction_v2(
        analyze_trend(df_cut_1d, "TEST", "1D", max_age_hours=None)["trend"],
        analyze_trend(df_cut_4h, "TEST", "4H", max_age_hours=None)["trend"],
        True, True,
    )
    assert dir_cut[0] == dir_full[0], f"Obcięte: {dir_cut}, Pełne: {dir_full}"
    assert dir_cut[1] == dir_full[1]


# ---------------------------------------------------------------------------
# Czułość na próg TREND_ZIGZAG_ATR (im wyższy próg, tym mniej/równiej pivotów)
# ---------------------------------------------------------------------------


def test_zigzag_higher_threshold_fewer_pivots():
    closes = _make_uptrend_closes(12)
    df = _make_df(closes)
    p_low = analyze_trend(df, "TEST", "4H", zz_atr_mult=1.0, max_age_hours=None)["pivot_count"]
    p_base = analyze_trend(df, "TEST", "4H", zz_atr_mult=ZZ_MULT, max_age_hours=None)["pivot_count"]
    p_high = analyze_trend(df, "TEST", "4H", zz_atr_mult=4.0, max_age_hours=None)["pivot_count"]
    assert p_high <= p_base <= p_low, f"1.0:{p_low} 2.0:{p_base} 4.0:{p_high}"


def test_zigzag_trend_stable_below_threshold_noise():
    """Szum mniejszy niż próg nie zmienia trendu niezależnie od mnożnika w zakresie 1.5-3.0."""
    closes = _make_uptrend_closes(10)
    # dodajemy szum ±0.5 do zamknięć (mniejszy niż próg ~5)
    noisy = [c + (0.5 if i % 2 else -0.5) for i, c in enumerate(closes)]
    df = _make_df(noisy)
    trends = {analyze_trend(df, "TEST", "4H", zz_atr_mult=m, max_age_hours=None)["trend"] for m in (1.5, 2.0, 3.0)}
    # Szum mniejszy niż próg nie może stworzyć fałszywego kierunku (przy 3.0
    # może paść do UNKNOWN — konserwatyzm, nie błąd).
    assert trends <= {"UP", "UNKNOWN"} and "UP" in trends, trends


# ---------------------------------------------------------------------------
# Stary detektor swingów zachowany jako opcja do porównań (use_zigzag=False)
# ---------------------------------------------------------------------------


def test_old_swing_path_still_works():
    closes = _make_uptrend_closes(8)
    df = _make_df(closes)
    res = analyze_trend(df, "TEST", "4H", use_zigzag=False, max_age_hours=None)
    assert res["trend"] in ("UP", "RANGE", "UNKNOWN")
    assert res["swing_count"] == res["pivot_count"]
    assert res["pivots"]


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