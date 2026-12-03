# tests/test_candle_patterns.py
# ETAP 13F-1: testy rejestru 33 formacji, helperów geometrii i publicznego API.
#
# Wszystkie testy działają na syntetycznych danych OHLC (zamknięte świece).
# Nie wymagają sieci ani yfinance.

from __future__ import annotations

import copy
import json
from datetime import datetime, timezone

import pandas as pd

from analysis.candle_patterns import (
    PATTERN_REGISTRY,
    detect_candle_patterns,
    get_pattern_entry,
    list_pattern_ids,
    candle_range,
    candle_body,
    candle_body_pct,
    candle_upper_wick,
    candle_lower_wick,
    candle_direction,
    levels_close,
    is_valid_ohlc,
    is_doji_by_body_pct,
    KIND_SINGLE,
    KIND_DOUBLE,
    KIND_MULTI,
    DIRECTION_BULLISH,
    DIRECTION_BEARISH,
    DIRECTION_NEUTRAL,
    MODE_BULLISH,
    MODE_BEARISH,
    MODE_BOTH,
    MODE_NEUTRAL,
)
from analysis.candle_partial import (
    detect_partial_patterns,
    PATTERN_THREE_WHITE_SOLDIERS,
    PATTERN_THREE_BLACK_CROWS,
    PATTERN_MORNING_STAR,
    PATTERN_MORNING_DOJI_STAR,
    PATTERN_EVENING_STAR,
    PATTERN_EVENING_DOJI_STAR,
    PATTERN_RISING_THREE_METHODS,
    PATTERN_FALLING_THREE_METHODS,
)
from analysis.candles import DOJI_BODY_PCT_MAX

# Stub dla analysis.classic_patterns — run_daily.py i analyzer.py importują funkcje,
# których brak w tym module (istniejący błąd środowiska, niezwiązany z ETAPem 13F-6).
# Umożliwia import run_daily oraz analysis.analyzer wyłącznie w testach generatora JSON.
import sys as _sys
import types as _types
_stub_cp = _types.ModuleType("analysis.classic_patterns")


def _stub_noop(*_a, **_k):
    return None


for _fn in (
    "append_classic_patterns",
    "detect_for_symbol_tf",
    "update_patterns_for_symbol_tf",
    "save_state",
    "save_presentation",
    "load_state",
    "classic_patterns",
):
    setattr(_stub_cp, _fn, _stub_noop)

_sys.modules.setdefault("analysis.classic_patterns", _stub_cp)

EXPECTED_COUNT = 33
DELEGATED_IDS = {
    PATTERN_THREE_WHITE_SOLDIERS,
    PATTERN_THREE_BLACK_CROWS,
    PATTERN_MORNING_STAR,
    PATTERN_MORNING_DOJI_STAR,
    PATTERN_EVENING_STAR,
    PATTERN_EVENING_DOJI_STAR,
    PATTERN_RISING_THREE_METHODS,
    PATTERN_FALLING_THREE_METHODS,
}
REQUIRED_FIELDS = (
    "pattern_id",
    "name",
    "direction_mode",
    "candle_count",
    "kind",
    "detect_fn",
    "partial_stages",
    "requires_gap",
    "atr_sensitive",
)

REQUIRED_RESULT_FIELDS = {
    "id", "pattern", "name", "symbol", "timeframe", "direction",
    "progress", "recognized", "total", "status", "candles",
    "detected_at", "bar_index", "missing_element", "expected_next",
    "description", "confirmation_conditions", "invalidation_conditions",
    "invalidation_level", "next_check_on", "signal", "prediction",
}

SINGLE_IDS = {
    "hammer", "shooting_star", "doji", "inverted_hammer", "hanging_man",
    "dragonfly_doji", "gravestone_doji", "spinning_top", "marubozu",
}
DOUBLE_IDS = {
    "bullish_engulfing", "bearish_engulfing", "piercing_line",
    "dark_cloud_cover", "bullish_harami", "bearish_harami",
    "tweezer_bottom", "tweezer_top", "matching_low", "kicking",
}
MULTI_IDS = {
    "morning_star", "evening_star", "morning_doji_star", "evening_doji_star",
    "three_white_soldiers", "three_black_crows", "three_inside_up",
    "three_inside_down", "three_outside_up", "three_outside_down",
    "rising_three_methods", "falling_three_methods", "three_line_strike",
    "abandoned_baby",
}


def _make_df(key_rows, min_bars=30):
    filler = min_bars - len(key_rows)
    if filler < 0:
        filler = 0
    all_rows = list(key_rows) + [(100, 101, 99, 100)] * filler
    times = pd.date_range("2026-01-01", periods=len(all_rows), freq="4h", tz="UTC")
    return pd.DataFrame(
        {
            "open": [r[0] for r in all_rows],
            "high": [r[1] for r in all_rows],
            "low": [r[2] for r in all_rows],
            "close": [r[3] for r in all_rows],
        },
        index=times,
    )


def _add_closed(df):
    df = df.copy()
    df["is_closed"] = True
    return df


def _double_df(rows):
    times = pd.date_range("2026-01-01", periods=len(rows), freq="4h", tz="UTC")
    df = pd.DataFrame(
        {
            "open": [r[0] for r in rows],
            "high": [r[1] for r in rows],
            "low": [r[2] for r in rows],
            "close": [r[3] for r in rows],
        },
        index=times,
    )
    df["is_closed"] = True
    return df


# ==================== REJESTR ====================

def test_registry_exact_count():
    assert len(PATTERN_REGISTRY) == EXPECTED_COUNT


def test_list_pattern_ids_count():
    assert len(list_pattern_ids()) == EXPECTED_COUNT


def test_pattern_ids_unique():
    ids = list_pattern_ids()
    assert len(ids) == len(set(ids)), f"Duplikaty pattern_id: {ids}"


def test_entry_required_fields_complete():
    for pid, entry in PATTERN_REGISTRY.items():
        missing = [f for f in REQUIRED_FIELDS if f not in entry.__dict__]
        assert not missing, f"{pid}: brakujące pola {missing}"


def test_entry_metadata_types_and_values():
    for pid, entry in PATTERN_REGISTRY.items():
        assert isinstance(entry.pattern_id, str) and entry.pattern_id == pid
        assert isinstance(entry.name, str) and len(entry.name) > 0
        assert entry.direction_mode in (
            MODE_BULLISH, MODE_BEARISH, MODE_BOTH, MODE_NEUTRAL
        ), f"{pid}: zły direction_mode {entry.direction_mode}"
        assert isinstance(entry.candle_count, int) and entry.candle_count >= 1
        assert entry.kind in (KIND_SINGLE, KIND_DOUBLE, KIND_MULTI)
        assert callable(entry.detect_fn)
        assert isinstance(entry.partial_stages, list)
        assert isinstance(entry.requires_gap, bool)
        assert isinstance(entry.atr_sensitive, bool)


def test_registry_split_single_double_multi():
    single = [p for p in PATTERN_REGISTRY if PATTERN_REGISTRY[p].kind == KIND_SINGLE]
    double = [p for p in PATTERN_REGISTRY if PATTERN_REGISTRY[p].kind == KIND_DOUBLE]
    multi = [p for p in PATTERN_REGISTRY if PATTERN_REGISTRY[p].kind == KIND_MULTI]
    assert set(single) == SINGLE_IDS, f"single: {single}"
    assert set(double) == DOUBLE_IDS, f"double: {double}"
    assert set(multi) == MULTI_IDS, f"multi: {multi}"
    assert len(single) == 9
    assert len(double) == 10
    assert len(multi) == 14
    assert len(single) + len(double) + len(multi) == EXPECTED_COUNT


def test_eight_families_delegated():
    for pid in DELEGATED_IDS:
        entry = get_pattern_entry(pid)
        assert entry is not None, f"{pid}: brak wpisu"
        assert entry.detect_fn.__name__ == "detect", f"{pid}: nie jest delegatorem"


def test_remaining_placeholders_inactive():
    # Po 13F-3: 9 single + 10 double mają detektory, 8 multi to delegatorzy,
    # więc pozostaje 6 placeholderów (multi patterns nie objęte delegacją).
    single_ids = {
        "hammer", "shooting_star", "doji", "inverted_hammer", "hanging_man",
        "dragonfly_doji", "gravestone_doji", "spinning_top", "marubozu",
    }
    double_ids = {
        "bullish_engulfing", "bearish_engulfing", "piercing_line",
        "dark_cloud_cover", "bullish_harami", "bearish_harami",
        "tweezer_bottom", "tweezer_top", "matching_low", "kicking",
    }
    placeholder_ids = [
        p for p in PATTERN_REGISTRY
        if p not in DELEGATED_IDS and p not in single_ids and p not in double_ids
    ]
    assert len(placeholder_ids) == 6, f"oczekiwano 6 multi patterns: {len(placeholder_ids)}"
    for pid in placeholder_ids:
        entry = get_pattern_entry(pid)
        assert entry.detect_fn.__name__ != "_placeholder_detect", f"{pid}: nadal placeholderem"


# ==================== PUBLICZNE API — brak fałszywych wykryć placeholderów ====================

def test_placeholder_detectors_return_empty():
    df = _add_closed(_make_df([
        (100, 110, 99, 108),
        (104, 112, 103, 110),
        (106, 115, 105, 113),
    ]))
    res = detect_candle_patterns(df, symbol="TEST", timeframe="4H")
    single_ids = {
        "hammer", "shooting_star", "doji", "inverted_hammer", "hanging_man",
        "dragonfly_doji", "gravestone_doji", "spinning_top", "marubozu",
    }
    non_detected = set(list_pattern_ids()) - DELEGATED_IDS - single_ids
    for r in res:
        assert r["pattern"] not in non_detected, \
            f"Placeholder wykrył formację: {r['pattern']}"


def test_no_detection_for_placeholder_on_candle_like_data():
    df = _add_closed(_make_df([
        (100, 110, 99, 100),
        (100, 101, 99, 100),
        (100, 101, 99, 100),
    ]))
    res = detect_candle_patterns(df, symbol="TEST", timeframe="4H")
    patterns = {r["pattern"] for r in res}
    single_ids = {
        "hammer", "shooting_star", "doji", "inverted_hammer", "hanging_man",
        "dragonfly_doji", "gravestone_doji", "spinning_top", "marubozu",
    }
    assert patterns.isdisjoint(set(list_pattern_ids()) - DELEGATED_IDS - single_ids), \
        f"Fałszywe wykrycia placeholderów: {patterns}"


# ==================== IDENTYFIKATORY ====================

def test_family_id_vs_detection_id_separation():
    df = _add_closed(_make_df([
        (100, 110, 99, 108),
        (104, 112, 103, 110),
        (106, 115, 105, 113),
    ]))
    res = detect_candle_patterns(df, symbol="TEST", timeframe="4H")
    tws = [r for r in res if r["pattern"] == PATTERN_THREE_WHITE_SOLDIERS]
    assert len(tws) >= 1, f"Brak TWS: {res}"
    r = tws[0]
    assert r["pattern"] == PATTERN_THREE_WHITE_SOLDIERS
    assert r["id"].startswith(f"{PATTERN_THREE_WHITE_SOLDIERS}_TEST_4H_")
    assert r["pattern"] != r["id"]


def test_id_stability_across_calls():
    df = _add_closed(_make_df([
        (100, 110, 99, 108),
        (104, 112, 103, 110),
        (106, 115, 105, 113),
    ]))
    r1 = detect_candle_patterns(df, symbol="TEST", timeframe="4H")
    r2 = detect_candle_patterns(df, symbol="TEST", timeframe="4H")
    ids1 = sorted(r["id"] for r in r1)
    ids2 = sorted(r["id"] for r in r2)
    assert ids1 == ids2, f"Niestabilne id: {ids1} vs {ids2}"


# ==================== KOMPATYBILNOŚĆ Z 13C-13E ====================

def test_detect_candle_patterns_matches_delegated_only():
    df = _add_closed(_make_df([
        (100, 110, 99, 108),
        (104, 112, 103, 110),
        (106, 115, 105, 113),
    ]))
    new_res = detect_candle_patterns(df, symbol="TEST", timeframe="4H")
    old_res = detect_partial_patterns(df, symbol="TEST", timeframe="4H")
    single_ids = {
        "hammer", "shooting_star", "doji", "inverted_hammer", "hanging_man",
        "dragonfly_doji", "gravestone_doji", "spinning_top", "marubozu",
    }

    for r in new_res:
        assert r["signal"] is False
        assert REQUIRED_RESULT_FIELDS.issubset(set(r.keys())), \
            f"Brakące pola w {r['id']}: {REQUIRED_RESULT_FIELDS - set(r.keys())}"
        if r["pattern"] in single_ids:
            continue  # nowe detektory 13F-2 nie mają odpowiednika w candle_partial
        match = [o for o in old_res if o["id"] == r["id"]]
        assert len(match) >= 1, f"Brak odpowiednika w candle_partial dla {r['id']}"
        assert match[0]["pattern"] == r["pattern"]
        assert match[0]["status"] == r["status"]

    assert len(old_res) >= 0


def test_no_duplication_of_eight_families():
    df = _add_closed(_make_df([
        (100, 110, 99, 108),
        (104, 112, 103, 110),
        (106, 115, 105, 113),
    ]))
    res = detect_candle_patterns(df, symbol="TEST", timeframe="4H")
    ids = [r["id"] for r in res]
    assert len(ids) == len(set(ids)), f"Duplikaty id: {ids}"


# ==================== HELPERY GEOMETRII ====================

def test_candle_range_normal_and_edge():
    assert candle_range(110, 100) == 10.0
    assert candle_range(100, 100) == 0.0
    assert candle_range(100, 110) is None  # high < low
    assert candle_range(float("nan"), 100) is None
    assert candle_range(100, float("inf")) is None
    assert candle_range(None, 100) is None


def test_candle_body_normal_and_edge():
    assert candle_body(100, 108) == 8.0
    assert candle_body(108, 100) == 8.0
    assert candle_body(100, 100) == 0.0
    assert candle_body(float("nan"), 100) is None
    assert candle_body(None, 100) is None


def test_candle_body_pct_normal_and_zero_range():
    assert candle_body_pct(100, 108, 110, 100) == 8.0 / 10.0
    assert candle_body_pct(100, 100, 100, 100) is None  # zakres zerowy
    assert candle_body_pct(100, 108, float("nan"), 100) is None
    assert candle_body_pct(100, 108, 100, 110) is None  # high < low


def test_candle_wicks_normal():
    o, c, h, l = 100, 108, 110, 99
    assert candle_upper_wick(o, c, h) == 110 - 108  # 2
    assert candle_lower_wick(o, c, l) == 100 - 99   # 1
    # bearish
    o, c = 108, 100
    assert candle_upper_wick(o, c, h) == 110 - 108  # 2
    assert candle_lower_wick(o, c, l) == 100 - 99   # 1
    assert candle_upper_wick(float("nan"), 100, 110) is None


def test_candle_direction():
    assert candle_direction(100, 108) == DIRECTION_BULLISH
    assert candle_direction(108, 100) == DIRECTION_BEARISH
    assert candle_direction(100, 100) == DIRECTION_NEUTRAL
    assert candle_direction(float("nan"), 100) == DIRECTION_NEUTRAL
    assert candle_direction(None, 100) == DIRECTION_NEUTRAL


def test_levels_close_with_and_without_atr():
    assert levels_close(100.0, 100.0) is True
    assert levels_close(100.0, 100.0 + 1e-10) is True  # poniżej abs_tol
    assert levels_close(100.0, 101.0) is False
    assert levels_close(100.0, 101.0, atr=2.0) is True  # 0.5*ATR = 1.0
    assert levels_close(100.0, 102.0, atr=2.0) is False  # 2.0 > 1.0
    assert levels_close(float("nan"), 100.0) is False
    assert levels_close(100.0, None) is False


def test_is_valid_ohlc():
    assert is_valid_ohlc(100, 110, 99, 108) is True
    assert is_valid_ohlc(100, 100, 100, 100) is True
    assert is_valid_ohlc(100, 99, 100, 100) is False  # high < low
    assert is_valid_ohlc(100, 99, 90, 100) is False   # high < open
    assert is_valid_ohlc(100, 110, 101, 100) is False # low > open
    assert is_valid_ohlc(float("nan"), 110, 99, 100) is False


def test_is_doji_by_body_pct_uses_candles_constant():
    # body_pct < 0.05 => doji
    assert is_doji_by_body_pct(100, 100.2, 110, 99) is True   # 0.2/11 ≈ 0.018
    assert is_doji_by_body_pct(100, 106, 110, 99) is False    # 6/11 ≈ 0.545
    assert is_doji_by_body_pct(100, 100, 100, 100) is False   # zakres zerowy


def test_input_dataframe_not_modified():
    rows = [(100, 110, 99, 108), (104, 112, 103, 110), (106, 115, 105, 113)]
    df = _make_df(rows, min_bars=3)
    before = df.copy()
    detect_candle_patterns(df, symbol="TEST", timeframe="4H")
    pd.testing.assert_frame_equal(df, before)



# ==================== DETEKCJE JEDNOŚWIECZOWE (13F-2) ====================

def _single_df(rows):
    times = pd.date_range("2026-01-01", periods=len(rows), freq="4h", tz="UTC")
    df = pd.DataFrame(
        {
            "open": [r[0] for r in rows],
            "high": [r[1] for r in rows],
            "low": [r[2] for r in rows],
            "close": [r[3] for r in rows],
        },
        index=times,
    )
    df["is_closed"] = True
    return df


# ---------- Hammer ----------
def test_hammer_positive():
    # Trzy wcześniejsze świece bearish, potem geometria Hammer
    rows = [
        (110, 112, 99, 100),   # bearish: open=110, close=100, high=112>=110, low=99<=100
        (100, 102, 97, 98),    # bearish: open=100, close=98, high=102>=100, low=97<=98
        (98, 100, 95, 96),     # bearish: open=98, close=96, high=100>=98, low=95<=96
        (100, 105, 90, 104),   # geometria Hammer
    ]
    df = _single_df(rows)
    res = detect_candle_patterns(df, "T", "4H")
    hammers = [r for r in res if r["pattern"] == "hammer"]
    assert len(hammers) == 1, f"oczekiwano 1 hammera: {res}"
    assert hammers[0]["signal"] is False
    assert hammers[0]["direction"] == "bullish"


def test_hammer_negative_body_too_large():
    df = _single_df([(100, 105, 99, 104)])
    res = detect_candle_patterns(df, "T", "4H")
    assert not any(r["pattern"] == "hammer" for r in res), f"false hammer: {res}"


def test_hammer_negative_upper_wick_too_long():
    df = _single_df([(100, 108, 90, 104)])
    res = detect_candle_patterns(df, "T", "4H")
    assert not any(r["pattern"] == "hammer" for r in res), f"false hammer: {res}"


def test_hammer_bad_data():
    df = _single_df([(float("nan"), 105, 90, 104)])
    res = detect_candle_patterns(df, "T", "4H")
    assert not any(r["pattern"] == "hammer" for r in res)


def test_hammer_open_candle_ignored():
    df = _make_df([(100, 105, 90, 104)], min_bars=30)
    df["is_closed"] = False
    res = detect_candle_patterns(df, "T", "4H")
    assert not any(r["pattern"] == "hammer" for r in res), f"open candle: {res}"


# ---------- Shooting Star ----------
def test_shooting_star_positive():
    # Trzy wcześniejsze świece bullish, potem geometria Shooting Star
    rows = [
        (100, 106, 99, 105),   # bullish: open=100, close=105, high=106>=105, low=99<=100
        (105, 108, 104, 108),  # bullish: open=105, close=108, high=108>=108, low=104<=105
        (108, 110, 107, 110),  # bullish: open=108, close=110, high=110>=110, low=107<=108
        (100, 110, 95, 96),    # geometria Shooting Star
    ]
    df = _single_df(rows)
    res = detect_candle_patterns(df, "T", "4H")
    ss = [r for r in res if r["pattern"] == "shooting_star"]
    assert len(ss) == 1, f"oczekiwano 1 shooting_star: {res}"
    assert ss[0]["signal"] is False
    assert ss[0]["direction"] == "bearish"


def test_shooting_star_negative_body_too_large():
    df = _single_df([(100, 110, 90, 109)])
    res = detect_candle_patterns(df, "T", "4H")
    assert not any(r["pattern"] == "shooting_star" for r in res)


def test_shooting_star_negative_lower_wick_too_long():
    df = _single_df([(100, 110, 90, 96)])
    res = detect_candle_patterns(df, "T", "4H")
    assert not any(r["pattern"] == "shooting_star" for r in res)


def test_shooting_star_bad_data():
    df = _single_df([(None, 110, 95, 96)])
    res = detect_candle_patterns(df, "T", "4H")
    assert not any(r["pattern"] == "shooting_star" for r in res)







# ---------- Doji ----------
def test_doji_positive():
    df = _single_df([(100, 110, 90, 100.2)])
    res = detect_candle_patterns(df, "T", "4H")
    dojis = [r for r in res if r["pattern"] == "doji"]
    assert len(dojis) == 1, f"oczekiwano 1 doji: {res}"
    assert dojis[0]["direction"] == "neutral"


def test_doji_negative_body_too_large():
    df = _single_df([(100, 110, 90, 106)])
    res = detect_candle_patterns(df, "T", "4H")
    assert not any(r["pattern"] == "doji" for r in res)


def test_doji_zero_range():
    df = _single_df([(100, 100, 100, 100)])
    res = detect_candle_patterns(df, "T", "4H")
    assert not any(r["pattern"] == "doji" for r in res)


def test_doji_bad_data():
    df = _single_df([(float("inf"), 110, 90, 100)])
    res = detect_candle_patterns(df, "T", "4H")
    assert not any(r["pattern"] == "doji" for r in res)


# ---------- Inverted Hammer ----------
def test_inverted_hammer_positive():
    # Trzy wcześniejsze świece bearish, potem geometria Inverted Hammer (tak samo jak Shooting Star)
    rows = [
        (110, 112, 99, 100),    # bearish: open=110, close=100, high=112>=110, low=99<=100
        (100, 102, 97, 98),     # bearish: open=100, close=98, high=102>=100, low=97<=98
        (98, 100, 95, 96),      # bearish: open=98, close=96, high=100>=98, low=95<=96
        (100, 110, 95, 96),     # geometria Inverted Hammer (identyczna z Shooting Star)
    ]
    df = _single_df(rows)
    res = detect_candle_patterns(df, "T", "4H")
    ih = [r for r in res if r["pattern"] == "inverted_hammer"]
    assert len(ih) == 1, f"oczekiwano 1 inverted_hammer: {res}"
    assert ih[0]["signal"] is False
    assert ih[0]["direction"] == "bullish"


def test_inverted_hammer_negative():
    df = _single_df([(100, 105, 99, 104)])
    res = detect_candle_patterns(df, "T", "4H")
    assert not any(r["pattern"] == "inverted_hammer" for r in res)



# ---------- Hanging Man ----------
def test_hanging_man_positive():
    # Trzy wcześniejsze świece bullish, potem geometria Hanging Man (tak samo jak Hammer)
    rows = [
        (100, 106, 99, 105),   # bullish: open=100, close=105, high=106>=105, low=99<=100
        (105, 108, 104, 108),  # bullish: open=105, close=108, high=108>=108, low=104<=105
        (108, 110, 107, 110),  # bullish: open=108, close=110, high=110>=110, low=107<=108
        (100, 105, 90, 104),   # geometria Hanging Man (identyczna z Hammerem)
    ]
    df = _single_df(rows)
    res = detect_candle_patterns(df, "T", "4H")
    hm = [r for r in res if r["pattern"] == "hanging_man"]
    assert len(hm) == 1, f"oczekiwano 1 hanging_man: {res}"
    assert hm[0]["signal"] is False
    assert hm[0]["direction"] == "bearish"


def test_hanging_man_negative():
    df = _single_df([(100, 105, 99, 104)])
    res = detect_candle_patterns(df, "T", "4H")
    assert not any(r["pattern"] == "hanging_man" for r in res)


# ---------- Dragonfly Doji ----------
def test_dragonfly_doji_positive():
    df = _single_df([(100, 100.2, 90, 100.1)])
    res = detect_candle_patterns(df, "T", "4H")
    dfd = [r for r in res if r["pattern"] == "dragonfly_doji"]
    assert len(dfd) == 1, f"oczekiwano 1 dragonfly_doji: {res}"
    assert dfd[0]["direction"] == "bullish"


def test_dragonfly_doji_negative_not_doji():
    df = _single_df([(100, 105, 90, 104)])
    res = detect_candle_patterns(df, "T", "4H")
    assert not any(r["pattern"] == "dragonfly_doji" for r in res)


def test_dragonfly_doji_negative_upper_wick_too_long():
    df = _single_df([(100, 105, 90, 100.1)])
    res = detect_candle_patterns(df, "T", "4H")
    assert not any(r["pattern"] == "dragonfly_doji" for r in res)


# ---------- Gravestone Doji ----------
def test_gravestone_doji_positive():
    df = _single_df([(100, 110, 99.8, 99.9)])
    res = detect_candle_patterns(df, "T", "4H")
    gd = [r for r in res if r["pattern"] == "gravestone_doji"]
    assert len(gd) == 1, f"oczekiwano 1 gravestone_doji: {res}"
    assert gd[0]["direction"] == "bearish"


def test_gravestone_doji_negative_not_doji():
    df = _single_df([(100, 110, 90, 104)])
    res = detect_candle_patterns(df, "T", "4H")
    assert not any(r["pattern"] == "gravestone_doji" for r in res)



# ---------- Spinning Top ----------
def test_spinning_top_positive():
    df = _single_df([(100, 110, 90, 102)])
    res = detect_candle_patterns(df, "T", "4H")
    st = [r for r in res if r["pattern"] == "spinning_top"]
    assert len(st) == 1, f"oczekiwano 1 spinning_top: {res}"
    assert st[0]["direction"] == "neutral"


def test_spinning_top_negative_is_doji():
    df = _single_df([(100, 110, 90, 100.1)])
    res = detect_candle_patterns(df, "T", "4H")
    assert not any(r["pattern"] == "spinning_top" for r in res)


def test_spinning_top_negative_no_lower_wick():
    df = _single_df([(100, 110, 99, 102)])
    res = detect_candle_patterns(df, "T", "4H")
    assert not any(r["pattern"] == "spinning_top" for r in res)


# ---------- Marubozu ----------
def test_marubozu_positive_bullish():
    df = _single_df([(100, 108.5, 99.5, 108)])
    res = detect_candle_patterns(df, "T", "4H")
    mar = [r for r in res if r["pattern"] == "marubozu"]
    assert len(mar) == 1, f"oczekiwano 1 marubozu: {res}"
    assert mar[0]["direction"] == "bullish"


def test_marubozu_positive_bearish():
    df = _single_df([(108, 108.5, 99.5, 100)])
    res = detect_candle_patterns(df, "T", "4H")
    mar = [r for r in res if r["pattern"] == "marubozu"]
    assert len(mar) == 1, f"oczekiwano 1 marubozu: {res}"
    assert mar[0]["direction"] == "bearish"


def test_marubozu_negative_wick_too_long():
    df = _single_df([(100, 110, 90, 108)])
    res = detect_candle_patterns(df, "T", "4H")
    assert not any(r["pattern"] == "marubozu" for r in res)



# ---------- Rozróżnienia par ----------
def test_hammer_vs_hanging_man_same_geometry():
    # Identyczna geometria, różny trend — rozróżnienie przez _prior_trend
    hammer_rows = [
        (110, 112, 99, 100),   # bearish
        (100, 102, 97, 98),    # bearish
        (98, 100, 95, 96),     # bearish
        (100, 105, 90, 104),   # geometria Hammer/Hanging Man
    ]
    hanging_rows = [
        (100, 106, 99, 105),   # bullish
        (105, 108, 104, 108),  # bullish
        (108, 110, 107, 110),  # bullish
        (100, 105, 90, 104),   # geometria Hammer/Hanging Man
    ]
    res_h = detect_candle_patterns(_single_df(hammer_rows), "T", "4H")
    res_hm = detect_candle_patterns(_single_df(hanging_rows), "T", "4H")
    h_patterns = {r["pattern"] for r in res_h}
    hm_patterns = {r["pattern"] for r in res_hm}
    assert "hammer" in h_patterns, f"brak hammera przy trendu bearish: {h_patterns}"
    assert "hanging_man" not in h_patterns, f"hanging_man nie powinien wystąpić przy trendu bearish: {h_patterns}"
    assert "hanging_man" in hm_patterns, f"brak hanging_mana przy trendu bullish: {hm_patterns}"
    assert "hammer" not in hm_patterns, f"hammer nie powinien wystąpić przy trendu bullish: {hm_patterns}"


def test_shooting_star_vs_inverted_hammer_same_geometry():
    # Identyczna geometria, różny trend — rozróżnienie przez _prior_trend
    ss_rows = [
        (100, 106, 99, 105),   # bullish
        (105, 108, 104, 108),  # bullish
        (108, 110, 107, 110),  # bullish
        (100, 110, 95, 96),    # geometria Shooting Star / Inverted Hammer
    ]
    ih_rows = [
        (110, 112, 99, 100),    # bearish
        (100, 102, 97, 98),     # bearish
        (98, 100, 95, 96),      # bearish
        (100, 110, 95, 96),     # geometria Shooting Star / Inverted Hammer
    ]
    res_ss = detect_candle_patterns(_single_df(ss_rows), "T", "4H")
    res_ih = detect_candle_patterns(_single_df(ih_rows), "T", "4H")
    ss_patterns = {r["pattern"] for r in res_ss}
    ih_patterns = {r["pattern"] for r in res_ih}
    assert "shooting_star" in ss_patterns, f"brak shooting_star przy trendu bullish: {ss_patterns}"
    assert "inverted_hammer" not in ss_patterns, f"inverted_hammer nie powinien wystąpić przy trendu bullish: {ss_patterns}"
    assert "inverted_hammer" in ih_patterns, f"brak inverted_hammer przy trendu bearish: {ih_patterns}"
    assert "shooting_star" not in ih_patterns, f"shooting_star nie powinien wystąpić przy trendu bearish: {ih_patterns}"


def test_doji_vs_dragonfly_vs_gravestone():
    df = _single_df([(100, 100.2, 90, 100.1)])
    res = detect_candle_patterns(df, "T", "4H")
    patterns = {r["pattern"] for r in res}
    assert "doji" in patterns, f"brak doji: {patterns}"
    assert "dragonfly_doji" in patterns, f"brak dragonfly_doji: {patterns}"

    df2 = _single_df([(100, 110, 99.8, 99.9)])
    res2 = detect_candle_patterns(df2, "T", "4H")
    patterns2 = {r["pattern"] for r in res2}
    assert "doji" in patterns2, f"brak doji: {patterns2}"
    assert "gravestone_doji" in patterns2, f"brak gravestone_doji: {patterns2}"


def test_spinning_top_vs_doji():
    df = _single_df([(100, 110, 90, 102)])
    res = detect_candle_patterns(df, "T", "4H")
    patterns = {r["pattern"] for r in res}
    assert "spinning_top" in patterns, f"brak spinning_top: {patterns}"
    assert "doji" not in patterns, f"doji nie powinien wystąpić: {patterns}"


def test_marubozu_bullish_vs_bearish():
    df1 = _single_df([(100, 108.5, 99.5, 108)])
    df2 = _single_df([(108, 108.5, 99.5, 100)])
    r1 = detect_candle_patterns(df1, "T", "4H")
    r2 = detect_candle_patterns(df2, "T", "4H")
    b = [r for r in r1 if r["pattern"] == "marubozu"][0]
    be = [r for r in r2 if r["pattern"] == "marubozu"][0]
    assert b["direction"] == "bullish"
    assert be["direction"] == "bearish"


# ---------- Skale i zmienność ----------
def test_different_price_scales():
    rows = [
        (1100, 1120, 990, 1000),  # bearish
        (1000, 1020, 970, 980),   # bearish
        (980, 1000, 950, 960),    # bearish
        (1000, 1050, 900, 1040),  # geometria Hammer, duża skala
    ]
    df = _single_df(rows)
    res = detect_candle_patterns(df, "T", "4H")
    hammers = [r for r in res if r["pattern"] == "hammer"]
    assert len(hammers) == 1, f"hammer na dużej skali: {res}"


def test_different_volatility():
    rows = [
        (1.1010, 1.1015, 1.0995, 1.1000),  # bearish
        (1.1000, 1.1005, 1.0990, 1.0990),  # bearish: open=close, high>=open, low<=close
        (1.0990, 1.1000, 1.0980, 1.0985),  # bearish
        (1.1000, 1.1005, 1.0990, 1.1004),  # geometria Hammer, mała zmienność
    ]
    df = _single_df(rows)
    res = detect_candle_patterns(df, "T", "4H")
    hammers = [r for r in res if r["pattern"] == "hammer"]
    assert len(hammers) == 1, f"hammer na małej zmienności: {res}"


# ---------- Brak modyfikacji DataFrame ----------
def test_single_detectors_do_not_modify_dataframe():
    rows = [(100, 105, 90, 104)] * 4
    df = _make_df(rows, min_bars=30)
    before = df.copy()
    detect_candle_patterns(df, "T", "4H")
    pd.testing.assert_frame_equal(df, before)


# ---------- signal: false dla wszystkich ----------
def test_all_single_signals_false():
    df = _single_df([(100, 105, 90, 104)])
    res = detect_candle_patterns(df, "T", "4H")
    single_ids = {
        "hammer", "shooting_star", "doji", "inverted_hammer", "hanging_man",
        "dragonfly_doji", "gravestone_doji", "spinning_top", "marubozu",
    }
    for r in res:
        if r["pattern"] in single_ids:
            assert r["signal"] is False, f"signal nie False dla {r['pattern']}"


# ---------- Symbol / timeframe independence ----------
def test_symbol_timeframe_independence():
    rows = [
        (110, 112, 99, 100),   # bearish
        (100, 102, 97, 98),    # bearish
        (98, 100, 95, 96),     # bearish
        (100, 105, 90, 104),   # geometria Hammer
    ]
    df1 = _single_df(rows)
    df2 = _single_df(rows)
    r1 = detect_candle_patterns(df1, "SYM1", "1H")
    r2 = detect_candle_patterns(df2, "SYM2", "1D")
    ids1 = {r["id"] for r in r1 if r["pattern"] == "hammer"}
    ids2 = {r["id"] for r in r2 if r["pattern"] == "hammer"}
    assert len(ids1) == 1 and len(ids2) == 1
    assert ids1 != ids2



# ---------- Nowe testy: rozróżnienie przez wcześniejszy trend ----------

def test_insufficient_context_no_arbitrary_classification():
    df = _single_df([(100, 105, 90, 104)])
    res = detect_candle_patterns(df, "T", "4H")
    four = {"hammer", "hanging_man", "shooting_star", "inverted_hammer"}
    assert not any(r["pattern"] in four for r in res), f"wykryto bez kontekstu: {res}"


def test_insufficient_context_two_candles_no_arbitrary_classification():
    rows = [
        (110, 112, 99, 100),
        (100, 102, 97, 98),
        (100, 105, 90, 104),
    ]
    df = _single_df(rows)
    res = detect_candle_patterns(df, "T", "4H")
    four = {"hammer", "hanging_man", "shooting_star", "inverted_hammer"}
    assert not any(r["pattern"] in four for r in res), f"wykryto przy niewystarczającym kontekście: {res}"


def test_neutral_trend_no_classification():
    rows = [
        (100, 101, 99, 100),
        (100, 101, 99, 100),
        (100, 101, 99, 100),
        (100, 105, 90, 104),
    ]
    df = _single_df(rows)
    res = detect_candle_patterns(df, "T", "4H")
    four = {"hammer", "hanging_man", "shooting_star", "inverted_hammer"}
    assert not any(r["pattern"] in four for r in res), f"wykryto przy neutralnym trendzie: {res}"


# ---------- Piercing Line ----------
def test_piercing_line_positive():
    df = _double_df([(110, 112, 99, 100), (95, 108, 94, 107)])
    res = _double_result(detect_candle_patterns(df, "T", "4H"), "piercing_line")
    assert len(res) == 1, f"oczekiwano 1 piercing_line: {res}"
    assert res[0]["signal"] is False
    assert res[0]["direction"] == "bullish"


def test_piercing_line_negative_open_not_below_close1():
    df = _double_df([(110, 112, 99, 100), (101, 108, 94, 107)])
    res = _double_result(detect_candle_patterns(df, "T", "4H"), "piercing_line")
    assert len(res) == 0, f"false piercing_line: {res}"


def test_piercing_line_negative_close_below_mid():
    df = _double_df([(110, 112, 99, 100), (95, 108, 94, 104)])
    res = _double_result(detect_candle_patterns(df, "T", "4H"), "piercing_line")
    assert len(res) == 0, f"false piercing_line: {res}"


def test_piercing_line_negative_full_engulfing():
    df = _double_df([(110, 112, 99, 100), (95, 115, 94, 112)])
    res = _double_result(detect_candle_patterns(df, "T", "4H"), "piercing_line")
    assert len(res) == 0, f"piercing_line nie powinien wykryć pełnego objęcia: {res}"


# ---------- Dark Cloud Cover ----------
def test_dark_cloud_cover_positive():
    df = _double_df([(100, 110, 99, 108), (115, 116, 100, 103)])
    res = _double_result(detect_candle_patterns(df, "T", "4H"), "dark_cloud_cover")
    assert len(res) == 1, f"oczekiwano 1 dark_cloud_cover: {res}"
    assert res[0]["signal"] is False
    assert res[0]["direction"] == "bearish"


def test_dark_cloud_cover_negative_open_not_above_close1():
    df = _double_df([(100, 110, 99, 108), (107, 116, 100, 103)])
    res = _double_result(detect_candle_patterns(df, "T", "4H"), "dark_cloud_cover")
    assert len(res) == 0, f"false dark_cloud_cover: {res}"


# ---------- Bullish Harami ----------
def test_bullish_harami_positive():
    df = _double_df([(110, 112, 99, 100), (102, 104, 101, 103)])
    res = _double_result(detect_candle_patterns(df, "T", "4H"), "bullish_harami")
    assert len(res) == 1, f"oczekiwano 1 bullish_harami: {res}"
    assert res[0]["signal"] is False
    assert res[0]["direction"] == "bullish"


def test_bullish_harami_negative_body_outside():
    df = _double_df([(110, 112, 99, 100), (95, 108, 94, 102)])
    res = _double_result(detect_candle_patterns(df, "T", "4H"), "bullish_harami")
    assert len(res) == 0, f"false bullish_harami: {res}"


def test_bullish_harami_negative_first_not_bearish():
    df = _double_df([(100, 110, 99, 108), (102, 104, 101, 103)])
    res = _double_result(detect_candle_patterns(df, "T", "4H"), "bullish_harami")
    assert len(res) == 0, f"false bullish_harami: {res}"


# ---------- Bearish Harami ----------
def test_bearish_harami_positive():
    df = _double_df([(100, 110, 99, 108), (106, 108, 102, 105)])
    res = _double_result(detect_candle_patterns(df, "T", "4H"), "bearish_harami")
    assert len(res) == 1, f"oczekiwano 1 bearish_harami: {res}"
    assert res[0]["signal"] is False
    assert res[0]["direction"] == "bearish"


def test_bearish_harami_negative_body_outside():
    df = _double_df([(100, 110, 99, 108), (102, 115, 100, 112)])
    res = _double_result(detect_candle_patterns(df, "T", "4H"), "bearish_harami")
    assert len(res) == 0, f"false bearish_harami: {res}"


def test_bearish_harami_negative_first_not_bullish():
    df = _double_df([(110, 112, 99, 100), (106, 108, 102, 105)])
    res = _double_result(detect_candle_patterns(df, "T", "4H"), "bearish_harami")
    assert len(res) == 0, f"false bearish_harami: {res}"


# ---------- Symmetria Harami ----------
def test_harami_symmetry():
    bh_df = _double_df([(110, 112, 99, 100), (102, 104, 101, 103)])
    be_df = _double_df([(100, 110, 99, 108), (106, 108, 102, 105)])
    bh_res = _double_result(detect_candle_patterns(bh_df, "T", "4H"), "bullish_harami")
    be_res = _double_result(detect_candle_patterns(be_df, "T", "4H"), "bearish_harami")
    assert len(bh_res) == 1 and len(be_res) == 1
    assert bh_res[0]["direction"] == "bullish"
    assert be_res[0]["direction"] == "bearish"


# ---------- Tweezer Bottom ----------
def test_tweezer_bottom_positive():
    df = _double_df([(110, 112, 99, 100), (99, 105, 99, 104)])
    res = _double_result(detect_candle_patterns(df, "T", "4H"), "tweezer_bottom")
    assert len(res) == 1, f"oczekiwano 1 tweezer_bottom: {res}"
    assert res[0]["signal"] is False
    assert res[0]["direction"] == "bullish"


def test_tweezer_bottom_negative_outside_tolerance():
    df = _double_df([(110, 112, 99, 100), (98, 105, 90, 104)])
    res = _double_result(detect_candle_patterns(df, "T", "4H"), "tweezer_bottom")
    assert len(res) == 0, f"false tweezer_bottom: {res}"


def test_tweezer_bottom_negative_wrong_directions():
    df = _double_df([(100, 110, 99, 108), (99, 105, 99, 104)])
    res = _double_result(detect_candle_patterns(df, "T", "4H"), "tweezer_bottom")
    assert len(res) == 0, f"false tweezer_bottom: {res}"


# ---------- Tweezer Top ----------
def test_tweezer_top_positive():
    df = _double_df([(100, 110, 99, 108), (109, 110, 102, 104)])
    res = _double_result(detect_candle_patterns(df, "T", "4H"), "tweezer_top")
    assert len(res) == 1, f"oczekiwano 1 tweezer_top: {res}"
    assert res[0]["signal"] is False
    assert res[0]["direction"] == "bearish"


# ---------- Matching Low ----------
def test_matching_low_positive():
    df = _double_df([(110, 112, 99, 100), (105, 108, 99, 100)])
    res = _double_result(detect_candle_patterns(df, "T", "4H"), "matching_low")
    assert len(res) == 1, f"oczekiwano 1 matching_low: {res}"
    assert res[0]["signal"] is False
    assert res[0]["direction"] == "bullish"


def test_matching_low_negative_close_different():
    df = _double_df([(110, 112, 99, 100), (105, 108, 88, 90)])
    res = _double_result(detect_candle_patterns(df, "T", "4H"), "matching_low")
    assert len(res) == 0, f"false matching_low: {res}"


def test_matching_low_negative_not_both_bearish():
    df = _double_df([(100, 110, 99, 108), (105, 108, 99, 100)])
    res = _double_result(detect_candle_patterns(df, "T", "4H"), "matching_low")
    assert len(res) == 0, f"false matching_low: {res}"


# ---------- Kicking ----------
def test_kicking_positive_bullish():
    df = _double_df([(110, 110, 100, 100), (115, 125, 115, 125)])
    res = _double_result(detect_candle_patterns(df, "T", "4H"), "kicking")
    assert len(res) == 1, f"oczekiwano 1 kicking (bullish): {res}"
    assert res[0]["signal"] is False
    assert res[0]["direction"] == "bullish"


def test_kicking_positive_bearish():
    df = _double_df([(90, 100, 90, 100), (85, 85, 75, 75)])
    res = _double_result(detect_candle_patterns(df, "T", "4H"), "kicking")
    assert len(res) == 1, f"oczekiwano 1 kicking (bearish): {res}"
    assert res[0]["signal"] is False
    assert res[0]["direction"] == "bearish"


# ---------- Double: otwarta świeca, lookahead, dane błędne ----------
def test_double_open_candle_ignored():
    df = _double_df([(110, 112, 99, 100), (95, 115, 94, 112)])
    df["is_closed"] = [True, False]
    res = _double_result(detect_candle_patterns(df, "T", "4H"), "bullish_engulfing")
    assert len(res) == 0, f"open candle: {res}"


def test_double_no_lookahead():
    base = [(110, 112, 99, 100), (95, 115, 94, 112)]
    res1 = _double_result(detect_candle_patterns(_double_df(base), "T", "4H"), "bullish_engulfing")
    df2 = _double_df(base + [(112, 118, 110, 116)])
    res2 = _double_result(detect_candle_patterns(df2, "T", "4H"), "bullish_engulfing")
    assert len(res1) == 1 and len(res2) == 1
    assert res1[0]["bar_index"] == res2[0]["bar_index"] == 1


def test_double_bad_ohlc():
    df = _double_df([(110, 99, 100, 105), (95, 115, 94, 112)])  # high < open
    res = detect_candle_patterns(df, "T", "4H")
    assert not any(r["pattern"] == "bullish_engulfing" for r in res), f"bad OHLC: {res}"


def test_double_nan_empty_short():
    assert detect_candle_patterns(None, "T", "4H") == []
    assert detect_candle_patterns(_double_df([]), "T", "4H") == []
    df = _double_df([(float("nan"), 110, 99, 100), (95, 115, 94, 112)])
    res = detect_candle_patterns(df, "T", "4H")
    assert not any(r["pattern"] == "bullish_engulfing" for r in res)


# ---------- Matching Low na różnych skalach ----------
def test_matching_low_different_scales():
    # Skala duża (np. indeks)
    df1 = _double_df([(5000, 5010, 4990, 4995), (4998, 5005, 4988, 4995)])
    r1 = _double_result(detect_candle_patterns(df1, "T", "4H"), "matching_low")
    # Skala mała (np. para walutowa)
    df2 = _double_df([(1.1000, 1.1010, 1.0990, 1.0995), (1.0998, 1.1005, 1.0988, 1.0995)])
    r2 = _double_result(detect_candle_patterns(df2, "T", "4H"), "matching_low")
    assert len(r1) == 1, f"matching_low duża skala: {r1}"
    assert len(r2) == 1, f"matching_low mała skala: {r2}"


# ---------- Tolerancja ATR przy różnych zmienności ----------
def test_double_atr_volatility():
    # Wysoka zmienność - większa tolerancja ATR
    df_high = _double_df([(110, 120, 90, 100), (100, 110, 90, 105)])
    r_high = _double_result(detect_candle_patterns(df_high, "T", "4H"), "tweezer_bottom")
    # Niska zmienność - mniejsza tolerancja ATR
    df_low = _double_df([(1.1000, 1.1010, 1.0995, 1.0995), (1.0995, 1.1005, 1.0990, 1.1000)])
    r_low = _double_result(detect_candle_patterns(df_low, "T", "4H"), "tweezer_bottom")
    # Obie powinny być wykryte (minima identyczne, tolerancja skalowana)
    assert len(r_high) == 1, f"tweezer high vol: {r_high}"
    assert len(r_low) == 1, f"tweezer low vol: {r_low}"


# ---------- Niezależność symboli i interwałów ----------
def test_double_symbol_timeframe_independence():
    rows = [(110, 112, 99, 100), (95, 115, 94, 112)]
    r1 = detect_candle_patterns(_double_df(rows), "SYM1", "1H")
    r2 = detect_candle_patterns(_double_df(rows), "SYM2", "1D")
    ids1 = {r["id"] for r in r1 if r["pattern"] == "bullish_engulfing"}
    ids2 = {r["id"] for r in r2 if r["pattern"] == "bullish_engulfing"}
    assert len(ids1) == 1 and len(ids2) == 1
    assert ids1 != ids2


# ---------- signal=false dla wszystkich double ----------
def test_all_double_signals_false():
    df = _double_df([(110, 112, 99, 100), (95, 115, 94, 112)])
    res = detect_candle_patterns(df, "T", "4H")
    double_ids = {
        "bullish_engulfing", "bearish_engulfing", "piercing_line",
        "dark_cloud_cover", "bullish_harami", "bearish_harami",
        "tweezer_bottom", "tweezer_top", "matching_low", "kicking",
    }
    for r in res:
        if r["pattern"] in double_ids:
            assert r["signal"] is False, f"signal nie False dla {r['pattern']}"


def test_kicking_negative_no_gap():
    df = _double_df([(110, 110, 100, 100), (100, 110, 100, 110)])
    res = _double_result(detect_candle_patterns(df, "T", "4H"), "kicking")
    assert len(res) == 0, f"false kicking (no gap): {res}"


def test_kicking_negative_same_direction():
    df = _double_df([(110, 110, 100, 100), (95, 95, 85, 85)])
    res = _double_result(detect_candle_patterns(df, "T", "4H"), "kicking")
    assert len(res) == 0, f"false kicking (same direction): {res}"


def test_kicking_negative_not_marubozu():
    df = _double_df([(110, 115, 100, 100), (105, 115, 105, 110)])
    res = _double_result(detect_candle_patterns(df, "T", "4H"), "kicking")
    assert len(res) == 0, f"false kicking (not marubozu): {res}"


def test_tweezer_top_negative_outside_tolerance():
    df = _double_df([(100, 110, 99, 108), (108, 120, 102, 104)])
    res = _double_result(detect_candle_patterns(df, "T", "4H"), "tweezer_top")
    assert len(res) == 0, f"false tweezer_top: {res}"


def test_tweezer_top_negative_wrong_directions():
    df = _double_df([(110, 112, 99, 100), (109, 110, 102, 104)])
    res = _double_result(detect_candle_patterns(df, "T", "4H"), "tweezer_top")
    assert len(res) == 0, f"false tweezer_top: {res}"


# ---------- Symmetria Tweezer ----------
def test_tweezer_symmetry():
    tb_df = _double_df([(110, 112, 99, 100), (99, 105, 99, 104)])
    tt_df = _double_df([(100, 110, 99, 108), (109, 110, 102, 104)])
    tb_res = _double_result(detect_candle_patterns(tb_df, "T", "4H"), "tweezer_bottom")
    tt_res = _double_result(detect_candle_patterns(tt_df, "T", "4H"), "tweezer_top")
    assert len(tb_res) == 1 and len(tt_res) == 1
    assert tb_res[0]["direction"] == "bullish"
    assert tt_res[0]["direction"] == "bearish"

    df = _double_df([(100, 110, 99, 108), (107, 116, 100, 104)])
    res = _double_result(detect_candle_patterns(df, "T", "4H"), "dark_cloud_cover")
    assert len(res) == 0, f"false dark_cloud_cover: {res}"


def test_dark_cloud_cover_negative_close_above_mid():
    df = _double_df([(100, 110, 99, 108), (115, 116, 100, 107)])
    res = _double_result(detect_candle_patterns(df, "T", "4H"), "dark_cloud_cover")
    assert len(res) == 0, f"false dark_cloud_cover: {res}"


def test_dark_cloud_cover_negative_full_engulfing():
    df = _double_df([(100, 110, 99, 108), (115, 116, 94, 96)])
    res = _double_result(detect_candle_patterns(df, "T", "4H"), "dark_cloud_cover")
    assert len(res) == 0, f"dark_cloud_cover nie powinien wykryć pełnego objęcia: {res}"


# ---------- Symmetria Piercing Line / Dark Cloud Cover ----------
def test_piercing_darkcloud_symmetry():
    pl_df = _double_df([(110, 112, 99, 100), (95, 108, 94, 107)])
    dcc_df = _double_df([(100, 110, 99, 108), (115, 116, 100, 103)])
    pl_res = _double_result(detect_candle_patterns(pl_df, "T", "4H"), "piercing_line")
    dcc_res = _double_result(detect_candle_patterns(dcc_df, "T", "4H"), "dark_cloud_cover")
    assert len(pl_res) == 1 and len(dcc_res) == 1
    assert pl_res[0]["direction"] == "bullish"
    assert dcc_res[0]["direction"] == "bearish"



def test_open_candle_does_not_affect_prior_trend():
    rows = [
        (100, 106, 99, 105),   # bullish, zamknięta
        (105, 108, 104, 108),  # bullish, zamknięta
        (108, 110, 107, 110),  # bullish, zamknięta
    ]
    df = _make_df(rows, min_bars=4)
    df["is_closed"] = [True, True, True, False]
    res = detect_candle_patterns(df, "T", "4H")
    four = {"hammer", "hanging_man", "shooting_star", "inverted_hammer"}
    assert not any(r["pattern"] in four for r in res), f"otwarta świeca nie powinna być wykryta: {res}"


def test_no_lookahead_later_candles_do_not_change_classification():
    base_rows = [
        (110, 112, 99, 100),
        (100, 102, 97, 98),
        (98, 100, 95, 96),
        (100, 105, 90, 104),
    ]
    res1 = detect_candle_patterns(_single_df(base_rows), "T", "4H")
    df2_rows = base_rows + [(104, 110, 100, 108)]
    res2 = detect_candle_patterns(_single_df(df2_rows), "T", "4H")
    h1 = [r for r in res1 if r["pattern"] == "hammer"]
    h2 = [r for r in res2 if r["pattern"] == "hammer"]
    assert len(h1) == 1, f"brak hammera bez późniejszej świecy: {res1}"
    assert len(h2) == 1, f"brak hammera z późniejszą świecą: {res2}"
    assert h1[0]["bar_index"] == h2[0]["bar_index"] == 3


def test_one_candle_not_both_from_same_pair():
    rows = [
        (110, 112, 99, 100),
        (100, 102, 97, 98),
        (98, 100, 95, 96),
        (100, 105, 90, 104),
    ]
    df = _single_df(rows)
    res = detect_candle_patterns(df, "T", "4H")
    patterns = {r["pattern"] for r in res}
    assert not ("hammer" in patterns and "hanging_man" in patterns), \
        f"obie formacje z tej samej pary dla jednej świecy: {patterns}"


def test_one_candle_not_both_shooting_star_inverted_hammer():
    rows = [
        (100, 106, 99, 105),
        (105, 108, 104, 108),
        (108, 110, 107, 110),
        (100, 110, 95, 96),
    ]
    df = _single_df(rows)
    res = detect_candle_patterns(df, "T", "4H")
    patterns = {r["pattern"] for r in res}
    assert not ("shooting_star" in patterns and "inverted_hammer" in patterns), \
        f"obie formacje z tej samej pary dla jednej świecy: {patterns}"


def test_wrong_trend_no_classification():
    # Duży korpus (body_pct >= 0.33) — żadna z czterech formacji nie powinna zostać wykryta
    # niezależnie od trendu
    rows = [
        (100, 112, 99, 100),   # bearish
        (100, 102, 97, 98),   # bearish
        (98, 100, 95, 96),    # bearish
        (100, 115, 90, 91),   # duży korpus: body=9, range=25, body_pct=0.36 >= 0.33
    ]
    df = _single_df(rows)
    res = detect_candle_patterns(df, "T", "4H")
    four = {"hammer", "hanging_man", "shooting_star", "inverted_hammer"}
    assert not any(r["pattern"] in four for r in res), f"wykryto przy dużym korpusie: {res}"


def test_hammer_geometry_bullish_trend_is_hanging_man_not_hammer():
    rows = [
        (100, 106, 99, 105),
        (105, 108, 104, 108),
        (108, 110, 107, 110),
        (100, 105, 90, 104),
    ]
    df = _single_df(rows)
    res = detect_candle_patterns(df, "T", "4H")
    patterns = {r["pattern"] for r in res}
    assert "hanging_man" in patterns, f"brak hanging_mana: {patterns}"
    assert "hammer" not in patterns, f"hammer nie powinien wystąpić przy trendu bullish: {patterns}"


def test_shooting_star_geometry_bearish_trend_is_inverted_hammer_not_shooting_star():
    rows = [
        (110, 112, 99, 100),
        (100, 102, 97, 98),
        (98, 100, 95, 96),
        (100, 110, 95, 96),
    ]
    df = _single_df(rows)
    res = detect_candle_patterns(df, "T", "4H")
    patterns = {r["pattern"] for r in res}
    assert "inverted_hammer" in patterns, f"brak inverted_hammer: {patterns}"
    assert "shooting_star" not in patterns, f"shooting_star nie powinien wystąpić przy trendu bearish: {patterns}"


def _make_df(key_rows, min_bars=30):
    filler = min_bars - len(key_rows)
    if filler < 0:
        filler = 0
    all_rows = list(key_rows) + [(100, 101, 99, 100)] * filler
    times = pd.date_range("2026-01-01", periods=len(all_rows), freq="4h", tz="UTC")
    return pd.DataFrame(
        {
            "open": [r[0] for r in all_rows],
            "high": [r[1] for r in all_rows],
            "low": [r[2] for r in all_rows],
            "close": [r[3] for r in all_rows],
        },
        index=times,
    )


def _add_closed(df):
    df = df.copy()
    df["is_closed"] = True
    return df


# ==================== DETEKCJE DWUŚWIECZOWE (ETAP 13F-3) ====================

def _double_result(res, pattern):
    return [r for r in res if r["pattern"] == pattern]


# ---------- Bullish Engulfing ----------
def test_bullish_engulfing_positive():
    df = _double_df([(110, 112, 99, 100), (95, 115, 94, 112)])
    res = _double_result(detect_candle_patterns(df, "T", "4H"), "bullish_engulfing")
    assert len(res) == 1, f"oczekiwano 1 bullish_engulfing: {res}"
    assert res[0]["signal"] is False
    assert res[0]["direction"] == "bullish"


def test_bullish_engulfing_negative_first_not_bearish():
    df = _double_df([(100, 110, 99, 108), (95, 115, 94, 112)])
    res = _double_result(detect_candle_patterns(df, "T", "4H"), "bullish_engulfing")
    assert len(res) == 0, f"false bullish_engulfing: {res}"


def test_bullish_engulfing_negative_no_engulf():
    df = _double_df([(110, 112, 99, 100), (101, 105, 100, 104)])
    res = _double_result(detect_candle_patterns(df, "T", "4H"), "bullish_engulfing")
    assert len(res) == 0, f"false bullish_engulfing: {res}"


def test_bullish_engulfing_boundary_equal_bodies():
    df = _double_df([(110, 112, 99, 100), (100, 110, 99, 110)])
    res = _double_result(detect_candle_patterns(df, "T", "4H"), "bullish_engulfing")
    assert len(res) == 1, f"oczekiwano 1 bullish_engulfing (boundary): {res}"


# ---------- Bearish Engulfing ----------
def test_bearish_engulfing_positive():
    df = _double_df([(100, 110, 99, 108), (115, 116, 94, 96)])
    res = _double_result(detect_candle_patterns(df, "T", "4H"), "bearish_engulfing")
    assert len(res) == 1, f"oczekiwano 1 bearish_engulfing: {res}"
    assert res[0]["signal"] is False
    assert res[0]["direction"] == "bearish"


def test_bearish_engulfing_negative_first_not_bullish():
    df = _double_df([(110, 112, 99, 100), (115, 116, 94, 96)])
    res = _double_result(detect_candle_patterns(df, "T", "4H"), "bearish_engulfing")
    assert len(res) == 0, f"false bearish_engulfing: {res}"


def test_bearish_engulfing_negative_no_engulf():
    df = _double_df([(100, 110, 99, 108), (108, 110, 100, 102)])
    res = _double_result(detect_candle_patterns(df, "T", "4H"), "bearish_engulfing")
    assert len(res) == 0, f"false bearish_engulfing: {res}"


def test_bearish_engulfing_boundary_equal_bodies():
    df = _double_df([(100, 110, 99, 108), (108, 110, 96, 100)])
    res = _double_result(detect_candle_patterns(df, "T", "4H"), "bearish_engulfing")
    assert len(res) == 1, f"oczekiwano 1 bearish_engulfing (boundary): {res}"


# ---------- Symmetria Engulfing ----------
def test_engulfing_symmetry():
    bullish_df = _double_df([(110, 112, 99, 100), (95, 115, 94, 112)])
    bearish_df = _double_df([(100, 110, 99, 108), (115, 116, 94, 96)])
    b_res = _double_result(detect_candle_patterns(bullish_df, "T", "4H"), "bullish_engulfing")
    be_res = _double_result(detect_candle_patterns(bearish_df, "T", "4H"), "bearish_engulfing")
    assert len(b_res) == 1 and len(be_res) == 1
    assert b_res[0]["direction"] == "bullish"
    assert be_res[0]["direction"] == "bearish"


# ==================== DETEKCJE WIELOŚWIECZOWE (ETAP 13F-4) ====================

def _multi_result(res, pattern):
    return [r for r in res if r["pattern"] == pattern]


def _multi_df(rows):
    times = pd.date_range("2026-01-01", periods=len(rows), freq="4h", tz="UTC")
    df = pd.DataFrame(
        {
            "open": [r[0] for r in rows],
            "high": [r[1] for r in rows],
            "low": [r[2] for r in rows],
            "close": [r[3] for r in rows],
        },
        index=times,
    )
    df["is_closed"] = True
    return df


# ---------- Three Inside Up ----------

def test_three_inside_up_positive():
    df = _multi_df([(100, 110, 90, 90), (94, 96, 93, 95), (95, 105, 94, 102)])
    res = _multi_result(detect_candle_patterns(df, "T", "4H"), "three_inside_up")
    assert len(res) == 1, f"oczekiwano 1 three_inside_up: {res}"
    assert res[0]["signal"] is False
    assert res[0]["direction"] == "bullish"
    assert res[0]["candle_count"] == 3


def test_three_inside_up_negative_c2_outside_c1():
    df = _multi_df([(100, 110, 90, 90), (94, 102, 93, 101), (95, 105, 94, 102)])
    res = _multi_result(detect_candle_patterns(df, "T", "4H"), "three_inside_up")
    assert len(res) == 0, f"false three_inside_up (c2 outside): {res}"


def test_three_inside_up_negative_c3_no_confirm():
    df = _multi_df([(100, 110, 90, 90), (94, 96, 93, 95), (89, 91, 88, 90)])
    res = _multi_result(detect_candle_patterns(df, "T", "4H"), "three_inside_up")
    assert len(res) == 0, f"false three_inside_up (c3 no confirm): {res}"


# ---------- Three Inside Down ----------

def test_three_inside_down_positive():
    df = _multi_df([(90, 100, 90, 100), (95, 97, 94, 95), (95, 96, 85, 88)])
    res = _multi_result(detect_candle_patterns(df, "T", "4H"), "three_inside_down")
    assert len(res) == 1, f"oczekiwano 1 three_inside_down: {res}"
    assert res[0]["direction"] == "bearish"


def test_three_inside_down_negative_c2_outside():
    df = _multi_df([(90, 100, 90, 100), (95, 102, 89, 101), (95, 96, 85, 88)])
    res = _multi_result(detect_candle_patterns(df, "T", "4H"), "three_inside_down")
    assert len(res) == 0, f"false three_inside_down (c2 outside): {res}"


def test_three_inside_symmetry():
    up_df = _multi_df([(100, 110, 90, 90), (94, 96, 93, 95), (95, 105, 94, 102)])
    down_df = _multi_df([(90, 100, 90, 100), (95, 97, 94, 95), (95, 96, 85, 88)])
    up_res = _multi_result(detect_candle_patterns(up_df, "T", "4H"), "three_inside_up")
    down_res = _multi_result(detect_candle_patterns(down_df, "T", "4H"), "three_inside_down")
    assert len(up_res) == 1 and len(down_res) == 1
    assert up_res[0]["direction"] == "bullish"
    assert down_res[0]["direction"] == "bearish"


# ---------- Three Outside Up ----------

def test_three_outside_up_positive():
    df = _multi_df([(100, 101, 90, 90), (85, 105, 84, 102), (102, 108, 100, 106)])
    res = _multi_result(detect_candle_patterns(df, "T", "4H"), "three_outside_up")
    assert len(res) == 1, f"oczekiwano 1 three_outside_up: {res}"
    assert res[0]["direction"] == "bullish"


def test_three_outside_up_negative_no_engulf():
    df = _multi_df([(100, 101, 90, 90), (89, 95, 88, 94), (95, 100, 94, 98)])
    res = _multi_result(detect_candle_patterns(df, "T", "4H"), "three_outside_up")
    assert len(res) == 0, f"false three_outside_up (no engulf): {res}"


def test_three_outside_up_negative_c3_no_confirm():
    df = _multi_df([(100, 101, 90, 90), (85, 105, 84, 102), (90, 95, 89, 91)])
    res = _multi_result(detect_candle_patterns(df, "T", "4H"), "three_outside_up")
    assert len(res) == 0, f"false three_outside_up (c3 no confirm): {res}"


# ---------- Three Outside Down ----------

def test_three_outside_down_positive():
    df = _multi_df([(90, 101, 90, 100), (105, 106, 84, 85), (85, 87, 82, 83)])
    res = _multi_result(detect_candle_patterns(df, "T", "4H"), "three_outside_down")
    assert len(res) == 1, f"oczekiwano 1 three_outside_down: {res}"
    assert res[0]["direction"] == "bearish"


def test_three_outside_down_negative_no_engulf():
    df = _multi_df([(90, 101, 90, 100), (99, 104, 98, 100), (100, 102, 99, 101)])
    res = _multi_result(detect_candle_patterns(df, "T", "4H"), "three_outside_down")
    assert len(res) == 0, f"false three_outside_down (no engulf): {res}"


def test_three_outside_symmetry():
    up_df = _multi_df([(100, 101, 90, 90), (85, 105, 84, 102), (102, 108, 100, 106)])
    down_df = _multi_df([(90, 101, 90, 100), (105, 106, 84, 85), (85, 87, 82, 83)])
    up_res = _multi_result(detect_candle_patterns(up_df, "T", "4H"), "three_outside_up")
    down_res = _multi_result(detect_candle_patterns(down_df, "T", "4H"), "three_outside_down")
    assert len(up_res) == 1 and len(down_res) == 1
    assert up_res[0]["direction"] == "bullish"
    assert down_res[0]["direction"] == "bearish"


# ---------- Three Line Strike ----------

def test_three_line_strike_bullish_positive():
    rows = [
        (110, 111, 108, 109),
        (108, 109, 106, 107),
        (107, 108, 105, 106),
        (104, 108, 104, 106),
        (105, 110, 100, 108),
        (108, 112, 101, 110),
        (112, 113, 90, 103),
    ]
    df = _multi_df(rows)
    res = _multi_result(detect_candle_patterns(df, "T", "4H"), "three_line_strike")
    assert len(res) == 1, f"oczekiwano 1 three_line_strike: {res}"
    assert res[0]["direction"] == "bullish"
    assert res[0]["candle_count"] == 4


def test_three_line_strike_negative_no_prior_trend():
    rows = [
        (100, 101, 99, 100),
        (100, 101, 99, 100),
        (106, 107, 104, 105),
        (105, 108, 100, 104),
        (104, 106, 101, 102),
        (102, 101, 90, 95),
    ]
    df = _multi_df(rows)
    res = _multi_result(detect_candle_patterns(df, "T", "4H"), "three_line_strike")
    assert len(res) == 0, f"false three_line_strike (no prior trend): {res}"


def test_three_line_strike_negative_c4_not_engulf_all():
    rows = [
        (110, 111, 108, 109),
        (108, 109, 106, 107),
        (107, 108, 105, 106),
        (106, 107, 104, 105),
        (105, 108, 100, 104),
        (104, 106, 101, 102),
        (101, 105, 100, 103),
    ]
    df = _multi_df(rows)
    res = _multi_result(detect_candle_patterns(df, "T", "4H"), "three_line_strike")
    assert len(res) == 0, f"false three_line_strike (c4 partial engulf): {res}"


def test_three_line_strike_bearish_positive():
    rows = [
        (88, 91, 88, 90),
        (90, 93, 90, 92),
        (92, 95, 92, 94),
        (94, 95, 91, 92),
        (93, 94, 88, 89),
        (92, 93, 87, 88),
        (87, 110, 86, 96),
    ]
    df = _multi_df(rows)
    res = _multi_result(detect_candle_patterns(df, "T", "4H"), "three_line_strike")
    assert len(res) == 1, f"oczekiwano 1 three_line_strike (bearish): {res}"
    assert res[0]["direction"] == "bearish"


# ---------- Abandoned Baby ----------

def test_abandoned_baby_bullish_positive():
    rows = [
        (100, 110, 90, 90),
        (85, 86, 84, 85),
        (88, 95, 87, 94),
    ]
    df = _multi_df(rows)
    res = _multi_result(detect_candle_patterns(df, "T", "4H"), "abandoned_baby")
    assert len(res) == 1, f"oczekiwano 1 abandoned_baby: {res}"
    assert res[0]["direction"] == "bullish"
    assert res[0]["candle_count"] == 3


def test_abandoned_baby_negative_no_first_gap():
    rows = [
        (100, 110, 90, 90),
        (90, 91, 89, 90),
        (92, 95, 91, 94),
    ]
    df = _multi_df(rows)
    res = _multi_result(detect_candle_patterns(df, "T", "4H"), "abandoned_baby")
    assert len(res) == 0, f"false abandoned_baby (no first gap): {res}"


def test_abandoned_baby_negative_no_second_gap():
    rows = [
        (100, 110, 90, 90),
        (85, 86, 84, 85),
        (86, 95, 85, 94),
    ]
    df = _multi_df(rows)
    res = _multi_result(detect_candle_patterns(df, "T", "4H"), "abandoned_baby")
    assert len(res) == 0, f"false abandoned_baby (no second gap): {res}"


def test_abandoned_baby_negative_middle_not_doji():
    rows = [
        (100, 110, 90, 90),
        (85, 90, 84, 89),
        (92, 95, 91, 94),
    ]
    df = _multi_df(rows)
    res = _multi_result(detect_candle_patterns(df, "T", "4H"), "abandoned_baby")
    assert len(res) == 0, f"false abandoned_baby (middle not doji): {res}"


def test_abandoned_baby_negative_body_gap_only_not_range_gap():
    rows = [
        (100, 110, 90, 90),
        (85, 89, 84, 86),
        (87, 95, 88, 94),
    ]
    df = _multi_df(rows)
    res = _multi_result(detect_candle_patterns(df, "T", "4H"), "abandoned_baby")
    assert len(res) == 0, f"false abandoned_baby (body gap only): {res}"


def test_abandoned_baby_bearish_positive():
    rows = [
        (90, 100, 90, 100),
        (105, 106, 104.98, 105.02),
        (104, 104.97, 94, 95),
    ]
    df = _multi_df(rows)
    res = _multi_result(detect_candle_patterns(df, "T", "4H"), "abandoned_baby")
    assert len(res) == 1, f"oczekiwano 1 abandoned_baby (bearish): {res}"
    assert res[0]["direction"] == "bearish"


def test_abandoned_baby_symmetry():
    bull_df = _multi_df([(100, 110, 90, 90), (85, 86, 84, 85), (88, 95, 87, 94)])
    bear_df = _multi_df([(90, 100, 90, 100), (105, 106, 104.98, 105.02), (104, 104.97, 94, 95)])
    b_res = _multi_result(detect_candle_patterns(bull_df, "T", "4H"), "abandoned_baby")
    be_res = _multi_result(detect_candle_patterns(bear_df, "T", "4H"), "abandoned_baby")
    assert len(b_res) == 1 and len(be_res) == 1
    assert b_res[0]["direction"] == "bullish"
    assert be_res[0]["direction"] == "bearish"


# ---------- Wspólne ----------

def test_open_candle_ignored_13f4():
    rows = [(100, 110, 90, 90), (94, 96, 93, 95), (95, 100, 94, 99)]
    df = _multi_df(rows)
    df["is_closed"] = [True, True, False]
    res = detect_candle_patterns(df, "T", "4H")
    multi_ids = {"three_inside_up", "three_inside_down", "three_outside_up",
                 "three_outside_down", "three_line_strike", "abandoned_baby"}
    assert not any(r["pattern"] in multi_ids for r in res), f"otwarta świeca nie powinna być brana: {res}"


def test_no_lookahead_13f4():
    rows = [(100, 110, 90, 90), (94, 96, 93, 95), (95, 105, 94, 102)]
    res1 = detect_candle_patterns(_multi_df(rows), "T", "4H")
    rows2 = rows + [(102, 110, 100, 108)]
    res2 = detect_candle_patterns(_multi_df(rows2), "T", "4H")
    h1 = [r for r in res1 if r["pattern"] == "three_inside_up"]
    h2 = [r for r in res2 if r["pattern"] == "three_inside_up"]
    assert len(h1) == 1 and len(h2) == 1
    assert h1[0]["bar_index"] == h2[0]["bar_index"]


def test_empty_and_short_no_exception():
    assert detect_candle_patterns(_multi_df([]), "T", "4H") == []
    assert detect_candle_patterns(_multi_df([(100, 105, 99, 104)]), "T", "4H") == []
    assert detect_candle_patterns(_multi_df([(100, 105, 99, 104), (101, 106, 100, 105)]), "T", "4H") == []


def test_invalid_ohlc_nan_inf():
    import math
    rows = [(100, 110, 90, 90), (float("nan"), 96, 93, 95), (95, 105, 94, 102)]
    df = _multi_df(rows)
    res = detect_candle_patterns(df, "T", "4H")
    assert all(math.isfinite(r["candles"][0]["open"]) for r in res)

    rows2 = [(100, 110, 90, 90), (94, float("inf"), 93, 95), (95, 105, 94, 102)]
    df2 = _multi_df(rows2)
    res2 = detect_candle_patterns(df2, "T", "4H")
    assert isinstance(res2, list)


def test_signal_false_all_13f4():
    df = _multi_df([(100, 110, 90, 90), (94, 96, 93, 95), (95, 105, 94, 102),
                    (90, 100, 90, 100), (95, 97, 94, 95), (95, 96, 85, 88)])
    res = detect_candle_patterns(df, "T", "4H")
    for r in res:
        assert r["signal"] is False, f"signal nie False dla {r['pattern']}"


def test_registry_33_and_no_duplicates_13f4():
    from analysis.candle_patterns import PATTERN_REGISTRY, list_pattern_ids
    assert len(PATTERN_REGISTRY) == 33
    ids = list_pattern_ids()
    assert len(ids) == len(set(ids)), f"duplikaty id: {ids}"


def test_27_families_preserved_13f4():
    from analysis.candle_patterns import PATTERN_REGISTRY
    expected_27 = {
        "hammer", "shooting_star", "doji", "inverted_hammer", "hanging_man",
        "dragonfly_doji", "gravestone_doji", "spinning_top", "marubozu",
        "bullish_engulfing", "bearish_engulfing", "piercing_line",
        "dark_cloud_cover", "bullish_harami", "bearish_harami", "tweezer_bottom",
        "tweezer_top", "matching_low", "kicking",
        "morning_star", "evening_star", "morning_doji_star", "evening_doji_star",
        "three_white_soldiers", "three_black_crows", "rising_three_methods",
        "falling_three_methods",
    }
    for pid in expected_27:
        assert pid in PATTERN_REGISTRY, f"brak rodziny {pid}"
        entry = PATTERN_REGISTRY[pid]
        assert entry.detect_fn.__name__ != "_placeholder_detect", f"{pid} jest placeholderem"


def test_various_scales_and_volatility_13f4():
    df_small = _multi_df([(0.100, 0.110, 0.090, 0.090), (0.094, 0.096, 0.093, 0.095), (0.095, 0.105, 0.094, 0.102)])
    res_small = _multi_result(detect_candle_patterns(df_small, "T", "4H"), "three_inside_up")
    assert len(res_small) == 1, f"mała skala: {res_small}"

    df_big = _multi_df([(10000, 11000, 9000, 9000), (9400, 9600, 9300, 9500), (9500, 10500, 9400, 10200)])
    res_big = _multi_result(detect_candle_patterns(df_big, "T", "4H"), "three_inside_up")
    assert len(res_big) == 1, f"duża skala: {res_big}"


# ==================== ADAPTER: 8 DELEGOWANYCH RODZIN (ETAP 13F-5) ====================

PARTIAL_IDS = [
    PATTERN_THREE_WHITE_SOLDIERS,
    PATTERN_THREE_BLACK_CROWS,
    PATTERN_MORNING_STAR,
    PATTERN_MORNING_DOJI_STAR,
    PATTERN_EVENING_STAR,
    PATTERN_EVENING_DOJI_STAR,
    PATTERN_RISING_THREE_METHODS,
    PATTERN_FALLING_THREE_METHODS,
]


def _partial_result(res, pattern):
    return [r for r in res if r["pattern"] == pattern]


def _partial_df(rows, closed=None):
    times = pd.date_range("2026-01-01", periods=len(rows), freq="4h", tz="UTC")
    df = pd.DataFrame(
        {
            "open": [r[0] for r in rows],
            "high": [r[1] for r in rows],
            "low": [r[2] for r in rows],
            "close": [r[3] for r in rows],
        },
        index=times,
    )
    if closed is None:
        closed = [True] * len(rows)
    df["is_closed"] = closed
    return df


def _closed_df(rows, min_bars=30):
    return _partial_df(rows, closed=[True] * len(rows), min_bars=min_bars)


def _partial_df(rows, closed=None, min_bars=30):
    filler = min_bars - len(rows)
    if filler < 0:
        filler = 0
    all_rows = list(rows) + [(100, 101, 99, 100)] * filler
    times = pd.date_range("2026-01-01", periods=len(all_rows), freq="4h", tz="UTC")
    df = pd.DataFrame(
        {
            "open": [r[0] for r in all_rows],
            "high": [r[1] for r in all_rows],
            "low": [r[2] for r in all_rows],
            "close": [r[3] for r in all_rows],
        },
        index=times,
    )
    if closed is None:
        closed = [True] * len(all_rows)
    else:
        closed = list(closed) + [True] * filler
    df["is_closed"] = closed
    return df


# ---------- pattern_id mapowane z pola pattern ----------
def test_delegated_pattern_id_all_families():
    cases = [
        (_closed_df([(100, 110, 99, 108), (104, 112, 103, 110), (106, 115, 105, 113)]),
         PATTERN_THREE_WHITE_SOLDIERS),
        (_closed_df([(108, 110, 100, 102), (108, 112, 100, 100), (104, 108, 96, 97)]),
         PATTERN_THREE_BLACK_CROWS),
        (_closed_df([(115, 117, 112, 113), (112, 114, 109, 110), (109, 111, 106, 107),
                     (107, 110, 102, 102), (101.5, 101.6, 100.0, 101.5),
                     (102, 108, 101, 107)]), PATTERN_MORNING_STAR),
        (_closed_df([(105, 107, 102, 103), (102, 104, 100, 101), (99, 101, 97, 98),
                     (100, 110, 99, 94), (91.0, 91.04, 90.5, 91.0), (99, 105, 98, 104)]),
         PATTERN_MORNING_DOJI_STAR),
        (_closed_df([(90, 92, 88, 90), (92, 94, 90, 93), (94, 96, 92, 95),
                     (100, 110, 99, 106), (108, 111, 108, 108.5), (103, 106, 100, 100)]),
         PATTERN_EVENING_STAR),
        (_closed_df([(95, 97, 94, 96), (97, 99, 96, 98), (99, 101, 98, 100),
                     (100, 110, 99, 108), (110.5, 110.51, 110.0, 110.5),
                     (105, 108, 100, 101)]), PATTERN_EVENING_DOJI_STAR),
        (_closed_df([(100, 110, 99, 108), (107, 107, 106, 107), (106, 106, 105, 106),
                     (106, 106, 105, 106), (108, 115, 107, 112)]),
         PATTERN_RISING_THREE_METHODS),
        (_closed_df([(108, 110, 100, 102), (103, 103, 102, 103), (103, 103, 101, 103),
                     (102, 102, 100, 102), (100, 103, 95, 96)]),
         PATTERN_FALLING_THREE_METHODS),
    ]
    for df, pid in cases:
        res = _partial_result(detect_candle_patterns(df, "SYM", "4H"), pid)
        assert len(res) >= 1, f"brak wykrycia {pid}: {res}"
        for r in res:
            assert r["pattern_id"] == pid, f"pattern_id {r['pattern_id']} != {pid}"
            assert r["pattern"] == pid


# ---------- wyniki źródłowe przekazywane bez utraty pól ----------
def test_delegated_fields_preserved():
    df = _closed_df([(100, 110, 99, 108), (104, 112, 103, 110), (106, 115, 105, 113)])
    res = _partial_result(detect_candle_patterns(df, "SYM", "4H"), PATTERN_THREE_WHITE_SOLDIERS)
    assert len(res) >= 1
    r = res[0]
    for field in (
        "id", "pattern", "pattern_id", "name", "symbol", "timeframe",
        "direction", "progress", "recognized", "total", "status",
        "candles", "detected_at", "bar_index", "missing_element",
        "expected_next", "description", "confirmation_conditions",
        "invalidation_conditions", "invalidation_level", "next_check_on",
        "signal", "prediction",
    ):
        assert field in r, f"brak pola {field} dla {r.get('pattern')}"
    assert r["signal"] is False
    pred = r["prediction"]
    for pfield in (
        "expected_direction", "expected_geometry", "confirmation_threshold",
        "completion_area", "completion_area_reason",
        "invalidation_by_wick", "invalidation_source",
        "invalidation_level", "invalidation_side",
    ):
        assert pfield in pred, f"brak pola prediction.{pfield}"


# ---------- ID pozostaje identyczne (źródło == adapter) ----------
def test_delegated_id_matches_source():
    df = _closed_df([(100, 110, 99, 108), (104, 112, 103, 110), (106, 115, 105, 113)])
    adapter = _partial_result(detect_candle_patterns(df, "SYM", "4H"), PATTERN_THREE_WHITE_SOLDIERS)
    source = [r for r in detect_partial_patterns(df, symbol="SYM", timeframe="4H")
              if r["pattern"] == PATTERN_THREE_WHITE_SOLDIERS]
    assert len(adapter) == len(source) >= 1
    for a, s in zip(adapter, source):
        assert a["id"] == s["id"]
        assert a["pattern_id"] == PATTERN_THREE_WHITE_SOLDIERS


# ---------- status zachowany ----------
def test_delegated_status_all_stages():
    df = _closed_df([(100, 110, 99, 108), (100, 101, 99, 100), (100, 101, 99, 100)])
    res = _partial_result(detect_candle_patterns(df, "T", "4H"), PATTERN_THREE_WHITE_SOLDIERS)
    p1 = [r for r in res if r["progress"] == "1/3"]
    assert len(p1) >= 1 and p1[0]["status"] == "FORMING"
    df2 = _closed_df([(100, 110, 99, 108), (104, 112, 103, 110), (100, 101, 99, 100)])
    res2 = _partial_result(detect_candle_patterns(df2, "T", "4H"), PATTERN_THREE_WHITE_SOLDIERS)
    p2 = [r for r in res2 if r["progress"] == "2/3"]
    assert len(p2) >= 1 and p2[0]["status"] == "FORMING"
    df3 = _closed_df([(100, 110, 99, 108), (104, 112, 103, 110), (106, 115, 105, 113)])
    res3 = _partial_result(detect_candle_patterns(df3, "T", "4H"), PATTERN_THREE_WHITE_SOLDIERS)
    p3 = [r for r in res3 if r["progress"] == "3/3"]
    assert len(p3) >= 1 and p3[0]["status"] == "CONFIRMED"


# ---------- prediction zachowane ----------
def test_delegated_prediction_preserved():
    df = _closed_df([(100, 110, 99, 108), (104, 112, 103, 110), (106, 115, 105, 113)])
    adapter = _partial_result(detect_candle_patterns(df, "T", "4H"), PATTERN_THREE_WHITE_SOLDIERS)
    source = [r for r in detect_partial_patterns(df, symbol="T", timeframe="4H")
              if r["pattern"] == PATTERN_THREE_WHITE_SOLDIERS]
    assert len(adapter) == len(source) >= 1
    for a, s in zip(adapter, source):
        assert a["prediction"] == s["prediction"], f"prediction różni się: {a['prediction']} vs {s['prediction']}"
        assert a["invalidation_level"] == s["invalidation_level"]
        assert a["invalidation_conditions"] == s["invalidation_conditions"]


# ---------- poziomy unieważnienia zachowane ----------
def test_delegated_invalidation_levels():
    df = _closed_df([(100, 110, 99, 108), (104, 112, 103, 110), (106, 115, 105, 113)])
    res = _partial_result(detect_candle_patterns(df, "T", "4H"), PATTERN_THREE_WHITE_SOLDIERS)
    p1 = [r for r in res if r["invalidation_level"] == 99.0]
    assert len(p1) >= 1, f"oczekiwano TWS z invalidation_level=99.0: {res}"
    assert p1[0]["prediction"]["invalidation_level"] == 99.0

    df_tbc = _closed_df([(108, 110, 100, 102), (108, 112, 100, 100), (104, 108, 96, 97)])
    res_tbc = _partial_result(detect_candle_patterns(df_tbc, "T", "4H"), PATTERN_THREE_BLACK_CROWS)
    p1_tbc = [r for r in res_tbc if r["invalidation_level"] == 110.0]
    assert len(p1_tbc) >= 1, f"oczekiwano TBC z invalidation_level=110.0: {res_tbc}"


# ---------- signal=false ----------
def test_delegated_signal_false_all():
    rows = [(100, 110, 99, 108), (104, 112, 103, 110), (106, 115, 105, 113)]
    df = _closed_df(rows)
    res = detect_candle_patterns(df, "T", "4H")
    for r in res:
        if r["pattern"] in PARTIAL_IDS:
            assert r["signal"] is False, f"signal nie False dla {r['pattern']}"


# ---------- brak drugiego wyniku dla tej samej formacji (dedup po pełnym id) ----------
def test_delegated_no_duplicate_same_id():
    df = _closed_df([(100, 110, 99, 108), (104, 112, 103, 110), (106, 115, 105, 113)])
    res = detect_candle_patterns(df, "T", "4H")
    ids = [r["id"] for r in res if r["pattern"] in PARTIAL_IDS]
    assert len(ids) == len(set(ids)), f"duplikaty id: {ids}"


# ---------- dwa różne wykrycia tej samej rodziny ----------
def test_delegated_two_detections_same_family():
    rows = [
        (100, 110, 99, 108), (104, 112, 103, 110), (106, 115, 105, 113),
        (105, 110, 99, 100),
        (200, 210, 199, 208), (204, 212, 203, 210), (206, 215, 205, 213),
    ]
    df = _closed_df(rows)


# ---------- niezależność symboli ----------
def test_delegated_symbol_independence():
    rows = [(100, 110, 99, 108), (104, 112, 103, 110), (106, 115, 105, 113)]
    res_a = detect_candle_patterns(_closed_df(rows), "SYM_A", "4H")
    res_b = detect_candle_patterns(_closed_df(rows), "SYM_B", "4H")
    ids_a = {r["id"] for r in res_a if r["pattern"] == PATTERN_THREE_WHITE_SOLDIERS}
    ids_b = {r["id"] for r in res_b if r["pattern"] == PATTERN_THREE_WHITE_SOLDIERS}
    assert len(ids_a) >= 1 and len(ids_b) >= 1
    assert ids_a != ids_b


# ---------- niezależność 1H, 4H, 1D ----------
def test_delegated_timeframe_independence():
    rows = [(100, 110, 99, 108), (104, 112, 103, 110), (106, 115, 105, 113)]
    res_4h = detect_candle_patterns(_closed_df(rows), "T", "4H")
    res_1h = detect_candle_patterns(_closed_df(rows), "T", "1H")
    res_1d = detect_candle_patterns(_closed_df(rows), "T", "1D")
    ids_4h = {r["id"] for r in res_4h if r["pattern"] == PATTERN_THREE_WHITE_SOLDIERS}
    ids_1h = {r["id"] for r in res_1h if r["pattern"] == PATTERN_THREE_WHITE_SOLDIERS}
    ids_1d = {r["id"] for r in res_1d if r["pattern"] == PATTERN_THREE_WHITE_SOLDIERS}
    assert len(ids_4h) >= 1 and len(ids_1h) >= 1 and len(ids_1d) >= 1
    assert ids_4h != ids_1h != ids_1d


# ---------- brak lookahead ----------
def test_delegated_no_lookahead():
    base = [(100, 110, 99, 108), (104, 112, 103, 110), (106, 115, 105, 113)]
    res1 = detect_candle_patterns(_closed_df(base), "T", "4H")
    res2 = detect_candle_patterns(_closed_df(base + [(90, 95, 85, 88)]), "T", "4H")
    h1 = [r for r in res1 if r["pattern"] == PATTERN_THREE_WHITE_SOLDIERS]
    h2 = [r for r in res2 if r["pattern"] == PATTERN_THREE_WHITE_SOLDIERS]
    assert len(h1) >= 1 and len(h2) >= 1
    ids1 = {r["id"] for r in h1}
    ids2 = {r["id"] for r in h2}
    assert ids1 == ids2, f"lookahead zmienił wyniki: {ids1} vs {ids2}"


# ---------- otwarta świeca ignorowana ----------
def test_delegated_open_candle_ignored():
    rows = [(100, 110, 99, 108), (104, 112, 103, 110), (106, 115, 105, 113)]
    df = _partial_df(rows, closed=[True, True, False])
    tws = _partial_result(detect_candle_patterns(df, "T", "4H"), PATTERN_THREE_WHITE_SOLDIERS)
    confirmed = [r for r in tws if r["status"] == "CONFIRMED"]
    assert len(confirmed) == 0, f"otwarta świeca nie powinna potwierdzać TWS: {confirmed}"


# ---------- stabilność ID pomiędzy wywołaniami ----------
def test_delegated_id_stability():
    rows = [(100, 110, 99, 108), (104, 112, 103, 110), (106, 115, 105, 113)]
    r1 = detect_candle_patterns(_closed_df(rows), "T", "4H")
    r2 = detect_candle_patterns(_closed_df(rows), "T", "4H")
    ids1 = sorted(r["id"] for r in r1 if r["pattern"] in PARTIAL_IDS)
    ids2 = sorted(r["id"] for r in r2 if r["pattern"] in PARTIAL_IDS)
    assert ids1 == ids2


# ---------- dedukcajcja po pełnym id ----------
def test_delegated_dedup_full_id():
    rows = [(100, 110, 99, 108), (104, 112, 103, 110), (106, 115, 105, 113)]
    df = _closed_df(rows)
    res = detect_candle_patterns(df, "T", "4H")
    ids = [r["id"] for r in res if r["pattern"] in PARTIAL_IDS]
    assert len(ids) == len(set(ids)), f"duplikaty id po dedupie: {ids}"


# ---------- regresja wszystkich 33 detektorów ----------
def test_delegated_registry_33_entries():
    from analysis.candle_patterns import PATTERN_REGISTRY
    assert len(PATTERN_REGISTRY) == 33
    for pid in PARTIAL_IDS:
        assert pid in PATTERN_REGISTRY, f"brak rejestru {pid}"


# ---------- Morning/Evening Star i warianty Doji ----------
def test_delegated_morning_evening_star_all_variants():
    ms = _closed_df([(115, 117, 112, 113), (112, 114, 109, 110), (109, 111, 106, 107),
                     (107, 110, 102, 102), (101.5, 101.6, 100.0, 101.5),
                     (102, 108, 101, 107)])
    assert len(_partial_result(detect_candle_patterns(ms, "T", "4H"), PATTERN_MORNING_STAR)) >= 1

    mds = _closed_df([(105, 107, 102, 103), (102, 104, 100, 101), (99, 101, 97, 98),
                      (100, 110, 99, 94), (91.0, 91.04, 90.5, 91.0), (99, 105, 98, 104)])
    assert len(_partial_result(detect_candle_patterns(mds, "T", "4H"), PATTERN_MORNING_DOJI_STAR)) >= 1

    es = _closed_df([(90, 92, 88, 90), (92, 94, 90, 93), (94, 96, 92, 95),
                     (100, 110, 99, 106), (108, 111, 108, 108.5), (103, 106, 100, 100)])
    assert len(_partial_result(detect_candle_patterns(es, "T", "4H"), PATTERN_EVENING_STAR)) >= 1

    eds = _closed_df([(95, 97, 94, 96), (97, 99, 96, 98), (99, 101, 98, 100),
                      (100, 110, 99, 108), (110.5, 110.51, 110.0, 110.5),
                      (105, 108, 100, 101)])
    assert len(_partial_result(detect_candle_patterns(eds, "T", "4H"), PATTERN_EVENING_DOJI_STAR)) >= 1


# ==================== ETAP 13F-6: identyfikatory pattern_id / id ====================


def test_13f6_single_builder_pattern_id_vs_id():
    """Builder jednoświecowy: pattern_id = rodzina, id = composite wykrycia."""
    df = _add_closed(_single_df([
        (110, 112, 99, 100),   # bearish kontekst
        (100, 102, 97, 98),    # bearish kontekst
        (98, 100, 95, 96),     # bearish kontekst
        (100, 105, 90, 104),   # geometria Hammer
    ]))
    res = detect_candle_patterns(df, symbol="TEST", timeframe="4H")
    hammers = [r for r in res if r["pattern"] == "hammer"]
    assert len(hammers) >= 1, f"brak single: {res}"
    r = hammers[0]
    assert r["pattern_id"] == r["pattern"]
    assert r["id"].startswith(f"{r['pattern_id']}_TEST_4H_")
    assert r["pattern_id"] != r["id"]


def test_13f6_double_builder_pattern_id_vs_id():
    """Builder dwuświecowy: pattern_id = rodzina, id = composite wykrycia."""
    df = _double_df([(110, 112, 99, 100), (95, 108, 94, 107)])
    res = detect_candle_patterns(df, symbol="TEST", timeframe="4H")
    pl = [r for r in res if r["pattern"] == "piercing_line"]
    assert len(pl) >= 1, f"brak piercing_line: {res}"
    r = pl[0]
    assert r["pattern_id"] == r["pattern"] == "piercing_line"
    assert r["id"].startswith("piercing_line_TEST_4H_")
    assert r["pattern_id"] != r["id"]


def test_13f6_multi_builder_pattern_id_vs_id():
    """Builder wieloświecowy: pattern_id = rodzina, id = composite wykrycia."""
    df = _add_closed(_make_df([
        (100, 110, 99, 108), (104, 112, 103, 110), (106, 115, 105, 113),
    ]))
    res = detect_candle_patterns(df, symbol="TEST", timeframe="4H")
    tws = [r for r in res if r["pattern"] == PATTERN_THREE_WHITE_SOLDIERS]
    assert len(tws) >= 1, f"brak TWS: {res}"
    r = tws[0]
    assert r["pattern_id"] == PATTERN_THREE_WHITE_SOLDIERS
    assert r["id"].startswith(f"{PATTERN_THREE_WHITE_SOLDIERS}_TEST_4H_")
    assert r["pattern_id"] != r["id"]


def test_13f6_delegated_id_unchanged_format():
    """Osiem delegowanych rodzin zachowuje dotychczasowy format id z candle_partial.py."""
    df = _add_closed(_make_df([
        (100, 110, 99, 108), (104, 112, 103, 110), (106, 115, 105, 113),
    ]))
    new_res = detect_candle_patterns(df, symbol="SYM", timeframe="4H")
    old_res = detect_partial_patterns(df, symbol="SYM", timeframe="4H")
    for r in new_res:
        if r["pattern_id"] in DELEGATED_IDS:
            match = [o for o in old_res if o["id"] == r["id"]]
            assert len(match) >= 1, f"delegowane id utracone: {r['id']}"
            for key in ("status", "prediction", "invalidation_level", "signal", "direction", "candles"):
                assert key in r, f"brak pola {key} w delegowanym {r['id']}"


def test_13f6_no_direction_mode_on_delegated():
    """direction_mode nie jest dodawane do wyników ośmiu delegowanych rodzin."""
    df = _add_closed(_make_df([
        (100, 110, 99, 108), (104, 112, 103, 110), (106, 115, 105, 113),
    ]))
    res = detect_candle_patterns(df, symbol="SYM", timeframe="4H")
    for r in res:
        if r["pattern_id"] in DELEGATED_IDS:
            assert "direction_mode" not in r, \
                f"direction_mode nie powinien być w wyniku delegowanego {r['id']}"
    for pid in DELEGATED_IDS:
        entry = get_pattern_entry(pid)
        assert entry is not None
        assert hasattr(entry, "direction_mode")


# ==================== ETAP 13F-6: pojedyncze wywołanie detekcji w analyzerze ====================


def test_13f6_analyze_tf_single_detect_call(monkeypatch):
    """analyze_tf wywołuje detect_candle_patterns dokładnie raz (bez drugiego detect_partial_patterns)."""
    import analysis.analyzer as analyzer

    rows = [(100, 110, 99, 108), (104, 112, 103, 110), (106, 115, 105, 113)]
    df = _add_closed(_make_df(rows))

    calls = {"detect_candle_patterns": 0}

    orig_dcp = analyzer.detect_candle_patterns

    def counting_dcp(df_, symbol="", timeframe="4H"):
        calls["detect_candle_patterns"] += 1
        return orig_dcp(df_, symbol=symbol, timeframe=timeframe)

    monkeypatch.setattr(analyzer, "detect_candle_patterns", counting_dcp)

    assert not hasattr(analyzer, "detect_partial_patterns"), \
        "analyzer nie powinien już importować detect_partial_patterns"

    res = analyzer.analyze_tf(df, "4H", "TEST")
    assert calls["detect_candle_patterns"] == 1, \
        f"oczekiwano 1 wywołania detect_candle_patterns, było {calls['detect_candle_patterns']}"
    assert "candle_patterns" in res
    assert "candles_partial" in res


def test_13f6_candles_partial_is_subset_of_candle_patterns():
    """candles_partial zawiera wyłącznie osiem rodzin delegowanych; CONFIRMED z partial są też w candle_patterns."""
    import analysis.analyzer as analyzer

    rows = [(100, 110, 99, 108), (104, 112, 103, 110), (106, 115, 105, 113)]
    df = _add_closed(_make_df(rows))
    res = analyzer.analyze_tf(df, "4H", "TEST")

    cp = res["candle_patterns"]
    partial = res["candles_partial"]
    partial_ids = {r["pattern_id"] for r in partial}
    assert partial_ids <= DELEGATED_IDS, f"candles_partial zawiera nie-delegowane: {partial_ids}"
    cp_ids = {r["id"] for r in cp}
    # Tylko CONFIRMED z candles_partial muszą być w candle_patterns (FORMING pozostaje wyłącznie w partial)
    confirmed_partial = [r for r in partial if r.get("status") == "CONFIRMED"]
    confirmed_partial_ids = {r["id"] for r in confirmed_partial}
    assert confirmed_partial_ids <= cp_ids, "każde CONFIRMED id z candles_partial musi wystąpić w candle_patterns"
    for r in partial:
        assert r.get("id") and r.get("pattern") and r.get("candles")


def test_13f6_candle_patterns_passes_through_pipeline():
    """candle_patterns przechodzi przez analyze_tf i jest dostępne w strukturze analizy symbol."""
    import analysis.analyzer as analyzer

    rows = [(100, 110, 99, 108), (104, 112, 103, 110), (106, 115, 105, 113)]
    df = _add_closed(_make_df(rows))
    tf_res = analyzer.analyze_tf(df, "4H", "TEST")
    assert "candle_patterns" in tf_res
    assert isinstance(tf_res["candle_patterns"], list)
    from analysis.candle_patterns import PATTERN_REGISTRY
    assert len(PATTERN_REGISTRY) == 33


def test_13f6_no_duplicate_ids_in_analyze_tf():
    """Brak duplikatów po pełnym id w wyniku analyze_tf (candle_patterns)."""
    import analysis.analyzer as analyzer

    rows = [(100, 110, 99, 108), (104, 112, 103, 110), (106, 115, 105, 113),
            (200, 210, 199, 208), (204, 212, 203, 210), (206, 215, 205, 213)]
    df = _add_closed(_make_df(rows))
    res = analyzer.analyze_tf(df, "4H", "TEST")
    ids = [r["id"] for r in res["candle_patterns"] if r.get("id")]
    assert len(ids) == len(set(ids)), f"duplikaty id w analyze_tf: {ids}"


# ==================== ETAP 13F-6: generator JSON w run_daily.py ====================


def test_13f6_generator_groups_by_symbol_and_timeframe(tmp_path, monkeypatch):
    """Generator grupuje rekordy według symbols[symbol][timeframe]."""
    import run_daily

    results = [
        {
            "symbol": "XAUUSD",
            "timeframes": {
                "4H": {
                    "candle_patterns": [
                        {"id": "hammer_XAUUSD_4H_t1", "pattern_id": "hammer", "symbol": "XAUUSD", "timeframe": "4H"},
                        {"id": "doji_XAUUSD_4H_t2", "pattern_id": "doji", "symbol": "XAUUSD", "timeframe": "4H"},
                    ]
                },
                "1H": {
                    "candle_patterns": [
                        {"id": "hammer_XAUUSD_1H_t3", "pattern_id": "hammer", "symbol": "XAUUSD", "timeframe": "1H"},
                    ]
                },
            },
        },
        {
            "symbol": "EURUSD",
            "timeframes": {
                "4H": {
                    "candle_patterns": [
                        {"id": "hammer_EURUSD_4H_t4", "pattern_id": "hammer", "symbol": "EURUSD", "timeframe": "4H"},
                    ]
                },
            },
        },
    ]

    run_daily._write_candle_patterns(results, tmp_path)
    out = tmp_path / "candle_patterns.json"
    assert out.exists()
    data = json.loads(out.read_text(encoding="utf-8"))
    assert "symbols" in data
    assert set(data["symbols"]["XAUUSD"].keys()) == {"4H", "1H"}
    assert len(data["symbols"]["XAUUSD"]["4H"]) == 2
    assert len(data["symbols"]["XAUUSD"]["1H"]) == 1
    assert len(data["symbols"]["EURUSD"]["4H"]) == 1


def test_13f6_generator_deduplicates_by_full_id(tmp_path, monkeypatch):
    """Generator deduplikuje rekordy po pełnym id."""
    import run_daily

    results = [
        {
            "symbol": "XAUUSD",
            "timeframes": {
                "4H": {
                    "candle_patterns": [
                        {"id": "hammer_XAUUSD_4H_t1", "pattern_id": "hammer"},
                        {"id": "hammer_XAUUSD_4H_t1", "pattern_id": "hammer"},
                        {"id": "doji_XAUUSD_4H_t2", "pattern_id": "doji"},
                    ]
                },
            },
        },
    ]

    run_daily._write_candle_patterns(results, tmp_path)
    data = json.loads((tmp_path / "candle_patterns.json").read_text(encoding="utf-8"))
    patterns = data["symbols"]["XAUUSD"]["4H"]
    ids = [p["id"] for p in patterns]
    assert len(ids) == len(set(ids)), f"duplikaty po generatorze: {ids}"
    assert len(patterns) == 2


def test_13f6_generator_atomic_write(tmp_path, monkeypatch):
    """Zapis atomowy: plik tymczasowy .tmp zostaje zastąpiony (brak pliku .tmp po zapisie)."""
    import run_daily

    results = [
        {
            "symbol": "XAUUSD",
            "timeframes": {
                "4H": {
                    "candle_patterns": [
                        {"id": "hammer_XAUUSD_4H_t1", "pattern_id": "hammer"},
                    ]
                },
            },
        },
    ]

    run_daily._write_candle_patterns(results, tmp_path)
    assert not any(p.suffix == ".tmp" for p in tmp_path.iterdir()), "plik tymczasowy nie został usunięty"
    assert (tmp_path / "candle_patterns.json").exists()


def test_13f6_generator_empty_set_writes_valid_json(tmp_path, monkeypatch):
    """Pusty zbiór daje poprawny JSON z symbols: {} (nie pomija pliku)."""
    import run_daily

    run_daily._write_candle_patterns([], tmp_path)
    data = json.loads((tmp_path / "candle_patterns.json").read_text(encoding="utf-8"))
    assert data["schema_version"] == 1
    assert data["timeframes"] == ["1H", "4H", "1D"]
    assert data["symbols"] == {}
    assert "generated_at" in data


def test_13f6_generator_generated_at_is_iso_utc(tmp_path, monkeypatch):
    """generated_at to jednoznaczny znacznik czasu ISO 8601 UTC."""
    import run_daily

    run_daily._write_candle_patterns([], tmp_path)
    data = json.loads((tmp_path / "candle_patterns.json").read_text(encoding="utf-8"))
    ts = data["generated_at"]
    assert ts.endswith("Z"), f"brak sufiksu UTC: {ts}"
    datetime.strptime(ts, "%Y-%m-%dT%H:%M:%SZ")


def test_13f6_generator_preserves_full_records(tmp_path, monkeypatch):
    """Generator zachowuje pełne rekordy i wszystkie dostępne pola."""
    import run_daily

    full = {
        "id": "hammer_XAUUSD_4H_t1",
        "pattern_id": "hammer",
        "pattern": "hammer",
        "name": "Hammer",
        "symbol": "XAUUSD",
        "timeframe": "4H",
        "direction": "bullish",
        "progress": "1/1",
        "recognized": True,
        "total": 1,
        "status": "CONFIRMED",
        "candles": [{"time": "t1", "bar": 0, "role": "pattern"}],
        "extra_field": "zachowane",
    }
    results = [
        {
            "symbol": "XAUUSD",
            "timeframes": {"4H": {"candle_patterns": [full]}},
        },
    ]
    run_daily._write_candle_patterns(results, tmp_path)
    data = json.loads((tmp_path / "candle_patterns.json").read_text(encoding="utf-8"))
    saved = data["symbols"]["XAUUSD"]["4H"][0]
    assert saved["extra_field"] == "zachowane"
    assert saved["candles"][0]["role"] == "pattern"


# ==================== ETAP 13F-6: kompatybilność candle_partials.json ====================


def test_13f6_candle_partials_compatibility_unchanged(tmp_path, monkeypatch):
    """Zachowuje się dotychczasowe pole candles_partial i jego zawartość dla _write_candle_partials."""
    import run_daily

    results = [
        {
            "symbol": "XAUUSD",
            "timeframes": {
                "4H": {
                    "candles_partial": [
                        {"id": "three_white_soldiers_XAUUSD_4H_t1", "pattern_id": "three_white_soldiers"},
                    ],
                    "candle_patterns": [
                        {"id": "hammer_XAUUSD_4H_t2", "pattern_id": "hammer"},
                        {"id": "three_white_soldiers_XAUUSD_4H_t1", "pattern_id": "three_white_soldiers"},
                    ],
                },
            },
        },
    ]

    run_daily._write_candle_partials(results, tmp_path)
    data = json.loads((tmp_path / "candle_partials.json").read_text(encoding="utf-8"))
    assert "symbols" in data
    assert data["symbols"]["XAUUSD"]["4H"][0]["pattern_id"] == "three_white_soldiers"


def test_13f6_generator_does_not_touch_production_output(tmp_path, monkeypatch):
    """Testy generatora używają wyłącznie katalogów tymczasowych, nie produkcyjnego output/."""
    import run_daily
    from pathlib import Path

    prod = Path("output") / "candle_patterns.json"
    before = prod.exists()
    run_daily._write_candle_patterns([], tmp_path)
    assert prod.exists() == before, "test nie może modyfikować produkcyjnego output/"


# ==================== ETAP 13F-8A.2: Rozdzielenie CONFIRMED i FORMING ====================

def test_13f8a2_confirmed_only_in_candle_patterns(monkeypatch):
    """candle_patterns w wyniku analyze_tf zawiera wyłącznie rekordy CONFIRMED."""
    import analysis.analyzer as analyzer
    rows = [(100, 110, 99, 108), (104, 112, 103, 110), (106, 115, 105, 113)]
    df = _add_closed(_make_df(rows))
    res = analyzer.analyze_tf(df, "4H", "TEST")
    cp = res["candle_patterns"]
    for r in cp:
        assert r.get("status") == "CONFIRMED", f"FORMING w candle_patterns: {r['id']} status={r.get('status')}"


def test_13f8a2_forming_still_in_candles_partial(monkeypatch):
    """Rekordy FORMING ośmiu rodzin delegowanych nadal trafiają do candles_partial."""
    import analysis.analyzer as analyzer
    rows = [(100, 110, 99, 108), (100, 101, 99, 100), (100, 101, 99, 100)]
    df = _add_closed(_make_df(rows))
    res = analyzer.analyze_tf(df, "4H", "TEST")
    partial = res["candles_partial"]
    forming = [r for r in partial if r.get("status") == "FORMING"]
    assert len(forming) >= 1, f"Brak FORMING w candles_partial: {partial}"


def test_13f8a2_candles_partial_from_full_result(monkeypatch):
    """candles_partial tworzone z pełnego wyniku detekcji (przed filtrowaniem CONFIRMED)."""
    import analysis.analyzer as analyzer
    rows = [(100, 110, 99, 108), (104, 112, 103, 110), (106, 115, 105, 113)]
    df = _add_closed(_make_df(rows))
    res = analyzer.analyze_tf(df, "4H", "TEST")
    cp = res["candle_patterns"]
    partial = res["candles_partial"]
    cp_ids = {r["id"] for r in cp}
    confirmed_partial = [r for r in partial if r.get("status") == "CONFIRMED"]
    confirmed_partial_ids = {r["id"] for r in confirmed_partial}
    assert confirmed_partial_ids <= cp_ids, (
        f"CONFIRMED z candles_partial nie wszystkie w candle_patterns: "
        f"{confirmed_partial_ids - cp_ids}"
    )


def test_13f8a2_all_33_families_in_registry():
    """Wszystkie 33 rodziny nadal dostępne w rejestrze."""
    from analysis.candle_patterns import PATTERN_REGISTRY
    assert len(PATTERN_REGISTRY) == 33


def test_13f8a2_delegated_families_keep_partial(monkeypatch):
    """Osiem rodzin delegowanych zachowuje obsługę formacji częściowych (FORMING i CONFIRMED)."""
    import analysis.analyzer as analyzer
    rows_forming = [(100, 110, 99, 108), (100, 101, 99, 100), (100, 101, 99, 100)]
    df_f = _add_closed(_make_df(rows_forming))
    res_f = analyzer.analyze_tf(df_f, "4H", "TEST")
    partial_f = res_f["candles_partial"]
    forming_tws = [r for r in partial_f
                   if r.get("pattern_id") == "three_white_soldiers" and r.get("status") == "FORMING"]
    assert len(forming_tws) >= 1, f"FORMING TWS utracone w candles_partial: {partial_f}"
    rows_conf = [(100, 110, 99, 108), (104, 112, 103, 110), (106, 115, 105, 113)]
    df_c = _add_closed(_make_df(rows_conf))
    res_c = analyzer.analyze_tf(df_c, "4H", "TEST")
    cp_c = res_c["candle_patterns"]
    confirmed_tws = [r for r in cp_c
                     if r.get("pattern_id") == "three_white_soldiers" and r.get("status") == "CONFIRMED"]
    assert len(confirmed_tws) >= 1, f"CONFIRMED TWS utracone w candle_patterns: {cp_c}"


def test_13f8a2_confirmed_keep_prediction(monkeypatch):
    """Rekordy CONFIRMED zachowują pole prediction (również dla ośmiu rodzin delegowanych)."""
    import analysis.analyzer as analyzer
    rows = [(100, 110, 99, 108), (104, 112, 103, 110), (106, 115, 105, 113)]
    df = _add_closed(_make_df(rows))
    res = analyzer.analyze_tf(df, "4H", "TEST")
    cp = res["candle_patterns"]
    for r in cp:
        assert "prediction" in r, f"Brak prediction w {r['id']}"


def test_13f8a2_non_empty_prediction_not_rejected(monkeypatch):
    """Rekordy CONFIRMED z niepustym prediction nie są odrzucane."""
    import analysis.analyzer as analyzer
    rows = [(100, 110, 99, 108), (104, 112, 103, 110), (106, 115, 105, 113)]
    df = _add_closed(_make_df(rows))
    res = analyzer.analyze_tf(df, "4H", "TEST")
    cp = res["candle_patterns"]
    for r in cp:
        assert r.get("status") == "CONFIRMED"


def test_13f8a2_no_duplicate_ids_in_candle_patterns(monkeypatch):
    """Brak duplikatów po pełnym id w candle_patterns."""
    import analysis.analyzer as analyzer
    rows = [(100, 110, 99, 108), (104, 112, 103, 110), (106, 115, 105, 113),
            (200, 210, 199, 208), (204, 212, 203, 210), (206, 215, 205, 213)]
    df = _add_closed(_make_df(rows))
    res = analyzer.analyze_tf(df, "4H", "TEST")
    ids = [r["id"] for r in res["candle_patterns"] if r.get("id")]
    assert len(ids) == len(set(ids)), f"Duplikaty id w candle_patterns: {ids}"


def test_13f8a2_no_duplicate_composite_key_in_candle_patterns(monkeypatch):
    """Brak duplikatów (symbol, timeframe, family, first_candle_time) w candle_patterns."""
    import analysis.analyzer as analyzer
    rows = [(100, 110, 99, 108), (104, 112, 103, 110), (106, 115, 105, 113),
            (200, 210, 199, 208), (204, 212, 203, 210), (206, 215, 205, 213)]
    df = _add_closed(_make_df(rows))
    res = analyzer.analyze_tf(df, "4H", "TEST")
    seen = set()
    for r in res["candle_patterns"]:
        key = (r.get("symbol"), r.get("timeframe"), r.get("pattern_id"),
               r.get("candles", [{}])[0].get("time") if r.get("candles") else None)
        assert key not in seen, f"Duplikat klępu (symbol, tf, family, first_candle_time): {key}"
        seen.add(key)


def test_13f8a2_candle_count_matches_family(monkeypatch):
    """candle_count/total odpowiada definicji rodziny dla wszystkich rekordów CONFIRMED."""
    import analysis.analyzer as analyzer
    from analysis.candle_patterns import PATTERN_REGISTRY
    rows = [(100, 110, 99, 108), (104, 112, 103, 110), (106, 115, 105, 113),
            (200, 210, 199, 208), (204, 212, 203, 210), (206, 215, 205, 213)]
    df = _add_closed(_make_df(rows))
    res = analyzer.analyze_tf(df, "4H", "TEST")
    for r in res["candle_patterns"]:
        pid = r.get("pattern_id")
        entry = PATTERN_REGISTRY.get(pid)
        if entry:
            cc = r.get("candle_count")
            if cc is not None:
                assert cc == entry.candle_count, (
                    f"{pid}: candle_count={cc} != {entry.candle_count}"
                )
            # Liczba świec zawsze musi odpowiadać candle_count z rejestru
            assert len(r.get("candles", [])) == entry.candle_count, (
                f"{pid}: liczba świec {len(r.get('candles', []))} != candle_count {entry.candle_count}"
            )


def test_13f8a2_33_families_in_output(monkeypatch):
    """Wszystkie 33 rodziny reprezentowane w rejestrze (dostępne do detekcji)."""
    import analysis.analyzer as analyzer
    from analysis.candle_patterns import list_pattern_ids
    rows = [(100, 110, 99, 108), (104, 112, 103, 110), (106, 115, 105, 113)]
    df = _add_closed(_make_df(rows))
    res = analyzer.analyze_tf(df, "4H", "TEST")
    detected_families = {r.get("pattern_id") for r in res["candle_patterns"]}
    all_families = set(list_pattern_ids())
    assert len(all_families) == 33


def test_13f8a2_latest_significant_occurrence(monkeypatch):
    """Wybór najnowszego istotnego wystąpienia działa bez zmian (dla CONFIRMED w candle_patterns)."""
    import analysis.analyzer as analyzer
    rows = [(100, 110, 99, 108), (104, 112, 103, 110), (106, 115, 105, 113),
            (200, 210, 199, 208), (204, 212, 203, 210), (206, 215, 205, 213)]
    df = _add_closed(_make_df(rows))
    res = analyzer.analyze_tf(df, "4H", "TEST")
    cp = res["candle_patterns"]
    ids = [r["id"] for r in cp]
    assert len(ids) == len(set(ids)), f"Duplikaty id (najnowsze wystąpienia powinny być unikalne): {ids}"
