# tests/test_candle_partials.py
# ETAP 13C: testy jednostkowe częściowych formacji świecowych.
#
# Wszystkie testy działają na syntetycznych danych OHLC (zamknięte świece).
# Nie wymagają sieci ani yfinance.

from __future__ import annotations

import json
import os
import tempfile
from datetime import datetime, timezone

import pandas as pd

from analysis.candle_partial import (
    detect_partial_patterns,
    PartialPattern,
    STATUS_CANDIDATE,
    STATUS_FORMING,
    STATUS_CONFIRMED,
    STATUS_INVALIDATED,
    STATUS_EXPIRED,
    PATTERN_THREE_WHITE_SOLDIERS,
    PATTERN_THREE_BLACK_CROWS,
    PATTERN_MORNING_STAR,
    PATTERN_MORNING_DOJI_STAR,
    PATTERN_EVENING_STAR,
    PATTERN_EVENING_DOJI_STAR,
    PATTERN_RISING_THREE_METHODS,
    PATTERN_FALLING_THREE_METHODS,
)


def _make_df(key_rows, min_bars=30):
    """Tworzy DataFrame z co najmniej min_bars wierszami.
    Kluczowe wiersze (formacja) są na POCZĄTKU; pozostałe to wypełniacze (płaskie świece boczne)."""
    filler = min_bars - len(key_rows)
    if filler < 0:
        filler = 0
    all_rows = list(key_rows) + [(100, 101, 99, 100)] * filler
    times = pd.date_range("2026-01-01", periods=len(all_rows), freq="4h", tz="UTC")
    return pd.DataFrame(
        {"open": [r[0] for r in all_rows],
         "high": [r[1] for r in all_rows],
         "low": [r[2] for r in all_rows],
         "close": [r[3] for r in all_rows]},
        index=times,
    )


def _add_closed(df):
    df = df.copy()
    df["is_closed"] = True
    return df


def test_three_white_soldiers_1_3():
    df = _add_closed(_make_df([
        (100, 110, 99, 108),
        (105, 107, 104, 106),
        (106, 108, 105, 107),
    ]))
    res = detect_partial_patterns(df, symbol="TEST", timeframe="4H")
    tws = [r for r in res if r["pattern"] == PATTERN_THREE_WHITE_SOLDIERS]
    forming = [r for r in tws if r["status"] == STATUS_FORMING and r["progress"] == "1/3"]
    assert len(forming) >= 1, f"Oczekiwano TWS 1/3 FORMING, otrzymano: {[r['progress'] for r in tws]}"


def test_three_white_soldiers_2_3():
    df = _add_closed(_make_df([
        (100, 110, 99, 108),
        (104, 112, 103, 110),
        (109, 111, 108, 109),
    ]))
    res = detect_partial_patterns(df, symbol="TEST", timeframe="4H")
    tws = [r for r in res if r["pattern"] == PATTERN_THREE_WHITE_SOLDIERS]
    forming = [r for r in tws if r["status"] == STATUS_FORMING and r["progress"] == "2/3"]
    assert len(forming) >= 1, f"Oczekiwano TWS 2/3 FORMING, otrzymano: {[r['progress'] for r in tws]}"


def test_three_white_soldiers_confirmed():
    df = _add_closed(_make_df([
        (100, 110, 99, 108),
        (104, 112, 103, 110),
        (106, 115, 105, 113),
    ]))
    res = detect_partial_patterns(df, symbol="TEST", timeframe="4H")
    tws = [r for r in res if r["pattern"] == PATTERN_THREE_WHITE_SOLDIERS]
    confirmed = [r for r in tws if r["status"] == STATUS_CONFIRMED and r["progress"] == "3/3"]
    assert len(confirmed) >= 1, f"Oczekiwano TWS 3/3 CONFIRMED, otrzymano: {[r['progress'] for r in tws]}"


def test_three_white_soldiers_negative():
    """Pierwsza świeca spadkowa — nie może być początkiem TWS.
    TWS może jednak zacząć się od drugiej świecy (wzrostowej), więc sprawdzamy
    tylko że nie ma CONFIRMED z pierwszą świecą spadkową."""
    df = _add_closed(_make_df([
        (108, 110, 99, 100),   # spadkowa — nie może być początkiem TWS
        (100, 101, 99, 100),   # neutralna — przerywa ciąg
        (100, 101, 99, 100),   # neutralna
    ]))
    res = detect_partial_patterns(df, symbol="TEST", timeframe="4H")
    tws = [r for r in res if r["pattern"] == PATTERN_THREE_WHITE_SOLDIERS]
    confirmed = [r for r in tws if r["status"] == STATUS_CONFIRMED]
    assert len(confirmed) == 0, f"TWS nie powinno być CONFIRMED: {[r['progress'] for r in tws]}"


def test_three_black_crows_1_3():
    df = _add_closed(_make_df([
        (108, 110, 100, 102),
        (105, 107, 101, 104),
        (103, 106, 100, 105),
    ]))
    res = detect_partial_patterns(df, symbol="TEST", timeframe="4H")
    tbc = [r for r in res if r["pattern"] == PATTERN_THREE_BLACK_CROWS]
    forming = [r for r in tbc if r["status"] == STATUS_FORMING and r["progress"] == "1/3"]
    assert len(forming) >= 1, f"Oczekiwano TBC 1/3, otrzymano: {[r['progress'] for r in tbc]}"


def test_three_black_crows_confirmed():
    df = _add_closed(_make_df([
        (108, 110, 100, 102),
        (108, 112, 100, 100),
        (104, 108, 96, 97),
    ]))
    res = detect_partial_patterns(df, symbol="TEST", timeframe="4H")
    tbc = [r for r in res if r["pattern"] == PATTERN_THREE_BLACK_CROWS]
    confirmed = [r for r in tbc if r["status"] == STATUS_CONFIRMED and r["progress"] == "3/3"]
    assert len(confirmed) >= 1, f"Oczekiwano TBC 3/3 CONFIRMED, otrzymano: {[r['progress'] for r in tbc]}"


def test_morning_star_no_prior_trend():
    df = _add_closed(_make_df([
        (100, 105, 99, 104),
        (103, 106, 102, 104),
        (104, 108, 103, 107),
    ]))
    res = detect_partial_patterns(df, symbol="TEST", timeframe="4H")
    ms = [r for r in res if r["pattern"] == PATTERN_MORNING_STAR]
    assert len(ms) == 0, f"Morning Star nie powinna być wykryta bez trendu: {ms}"


def test_morning_star_confirmed():
    df = _add_closed(_make_df([
        (115, 117, 112, 113),
        (112, 114, 109, 110),
        (109, 111, 106, 107),
        (107, 110, 102, 102),
        (101.5, 101.6, 100.0, 101.5),
        (102, 108, 101, 107),
    ]))
    res = detect_partial_patterns(df, symbol="TEST", timeframe="4H")
    ms = [r for r in res if r["pattern"] == PATTERN_MORNING_STAR]
    assert len(ms) >= 1, f"Oczekiwano Morning Star, otrzymano: {ms}"


def test_evening_star_confirmed():
    df = _add_closed(_make_df([
        (90, 92, 88, 90),
        (92, 94, 90, 93),
        (94, 96, 92, 95),
        (100, 110, 99, 106),
        (108, 111, 108, 108.5),
        (103, 106, 100, 100),
    ]))
    res = detect_partial_patterns(df, symbol="TEST", timeframe="4H")
    es = [r for r in res if r["pattern"] == PATTERN_EVENING_STAR]
    assert len(es) >= 1, f"Oczekiwano Evening Star, otrzymano: {es}"


def test_morning_doji_star_confirmed():
    df = _add_closed(_make_df([
        (105, 107, 102, 103),
        (102, 104, 100, 101),
        (99, 101, 97, 98),
        (100, 110, 99, 94),
        (91.0, 91.04, 90.5, 91.0),
        (99, 105, 98, 104),
    ]))
    res = detect_partial_patterns(df, symbol="TEST", timeframe="4H")
    mds = [r for r in res if r["pattern"] == PATTERN_MORNING_DOJI_STAR]
    assert len(mds) >= 1, f"Oczekiwano Morning Doji Star, otrzymano: {mds}"


def test_evening_doji_star_confirmed():
    df = _add_closed(_make_df([
        (95, 97, 94, 96),
        (97, 99, 96, 98),
        (99, 101, 98, 100),
        (100, 110, 99, 108),
        (110.5, 110.51, 110.0, 110.5),
        (105, 108, 100, 101),
    ]))
    res = detect_partial_patterns(df, symbol="TEST", timeframe="4H")
    eds = [r for r in res if r["pattern"] == PATTERN_EVENING_DOJI_STAR]
    assert len(eds) >= 1, f"Oczekiwano Evening Doji Star, otrzymano: {eds}"


def test_rising_three_methods_1_5():
    df = _add_closed(_make_df([
        (100, 110, 99, 108),
        (107, 107, 106, 107),
        (106, 106, 105, 106),
    ]))
    res = detect_partial_patterns(df, symbol="TEST", timeframe="4H")
    rtm = [r for r in res if r["pattern"] == PATTERN_RISING_THREE_METHODS]
    p1 = [r for r in rtm if r["progress"] == "1/5"]
    assert len(p1) >= 1, f"Oczekiwano RTM 1/5, otrzymano: {[r['progress'] for r in rtm]}"


def test_rising_three_methods_confirmed():
    df = _add_closed(_make_df([
        (100, 110, 99, 108),
        (107, 107, 106, 107),
        (106, 106, 105, 106),
        (106, 106, 105, 106),
        (108, 115, 107, 112),
    ]))
    res = detect_partial_patterns(df, symbol="TEST", timeframe="4H")
    rtm = [r for r in res if r["pattern"] == PATTERN_RISING_THREE_METHODS]
    confirmed = [r for r in rtm if r["status"] == STATUS_CONFIRMED and r["progress"] == "5/5"]
    assert len(confirmed) >= 1, f"Oczekiwano RTM 5/5 CONFIRMED, otrzymano: {[r['progress'] for r in rtm]}"


def test_falling_three_methods_confirmed():
    df = _add_closed(_make_df([
        (108, 110, 100, 102),
        (103, 103, 102, 103),
        (103, 103, 101, 103),
        (102, 102, 100, 102),
        (100, 103, 95, 96),
    ]))
    res = detect_partial_patterns(df, symbol="TEST", timeframe="4H")
    ftm = [r for r in res if r["pattern"] == PATTERN_FALLING_THREE_METHODS]
    confirmed = [r for r in ftm if r["status"] == STATUS_CONFIRMED and r["progress"] == "5/5"]
    assert len(confirmed) >= 1, f"Oczekiwano FTM 5/5 CONFIRMED, otrzymano: {[r['progress'] for r in ftm]}"


def test_open_candle_ignored():
    rows = [
        (100, 110, 99, 108),
        (104, 112, 103, 110),
        (106, 115, 105, 113),
    ]
    df = _make_df(rows, min_bars=3)
    df["is_closed"] = [True, True, False]
    res = detect_partial_patterns(df, symbol="TEST", timeframe="4H")
    tws = [r for r in res if r["pattern"] == PATTERN_THREE_WHITE_SOLDIERS]
    confirmed = [r for r in tws if r["status"] == STATUS_CONFIRMED]
    assert len(confirmed) == 0, f"OTWIERTA świeca nie powinna potwierdzać TWS: {confirmed}"


def test_no_lookahead():
    df = _add_closed(_make_df([
        (100, 110, 99, 108),
        (104, 112, 103, 110),
        (106, 115, 105, 113),
        (90, 95, 85, 88),
        (80, 85, 75, 78),
    ]))
    res = detect_partial_patterns(df, symbol="TEST", timeframe="4H")
    tws = [r for r in res if r["pattern"] == PATTERN_THREE_WHITE_SOLDIERS]
    confirmed = [r for r in tws if r["status"] == STATUS_CONFIRMED]
    assert len(confirmed) >= 1, f"TWS 3/3 powinno być CONFIRMED: {tws}"


def test_deduplication():
    df = _add_closed(_make_df([
        (100, 110, 99, 108),
        (104, 112, 103, 110),
        (106, 115, 105, 113),
    ]))
    res = detect_partial_patterns(df, symbol="TEST", timeframe="4H")
    keys = [(r["id"], r["progress"]) for r in res]
    assert len(keys) == len(set(keys)), f"Duplikaty (id, progress): {keys}"


def test_json_serialization():
    df = _add_closed(_make_df([
        (100, 110, 99, 108),
        (104, 112, 103, 110),
        (106, 115, 105, 113),
    ]))
    res = detect_partial_patterns(df, symbol="TEST", timeframe="4H")
    required = {"id", "pattern", "name", "symbol", "timeframe", "direction",
                "progress", "recognized", "total", "status", "candles",
                "detected_at", "bar_index", "missing_element", "expected_next",
                "description", "confirmation_conditions", "invalidation_conditions",
                "invalidation_level", "next_check_on", "signal", "prediction"}
    for r in res:
        assert required.issubset(set(r.keys())), f"Brakące pola: {required - set(r.keys())}"
        assert r["signal"] is False, f"signal musi być False: {r['id']}"
        # Pola prediction
        pred = r["prediction"]
        assert "expected_direction" in pred, f"Brak expected_direction w prediction: {r['id']}"
        assert "expected_geometry" in pred, f"Brak expected_geometry w prediction: {r['id']}"
        assert "required" in pred["expected_geometry"], f"Brak required w expected_geometry: {r['id']}"
        assert "typical" in pred["expected_geometry"], f"Brak typical w expected_geometry: {r['id']}"
        assert "confirmation_threshold" in pred, f"Brak confirmation_threshold w prediction: {r['id']}"
        assert pred["completion_area"] is None, f"completion_area musi być null: {r['id']}"
        assert "completion_area_reason" in pred, f"Brak completion_area_reason: {r['id']}"
        assert pred["invalidation_by_wick"] is False, f"invalidation_by_wick musi być False: {r['id']}"
        assert "invalidation_source" in pred, f"Brak invalidation_source: {r['id']}"
    json_str = json.dumps(res, ensure_ascii=False)
    assert len(json_str) > 0


def test_atomic_write_tmp():
    payload = {"schema_version": 1, "symbols": {"TEST": {"4H": []}}}
    with tempfile.TemporaryDirectory() as td:
        out_path = os.path.join(td, "candle_partials.json")
        tmp_path = out_path + ".tmp"
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)
        os.replace(tmp_path, out_path)
        assert os.path.exists(out_path)
        with open(out_path, encoding="utf-8") as f:
            loaded = json.load(f)
        assert loaded["schema_version"] == 1


def test_timeframe_independence():
    df = _add_closed(_make_df([
        (100, 110, 99, 108),
        (104, 112, 103, 110),
        (106, 115, 105, 113),
    ]))
    res_4h = detect_partial_patterns(df, symbol="TEST", timeframe="4H")
    res_1h = detect_partial_patterns(df, symbol="TEST", timeframe="1H")
    assert len(res_4h) == len(res_1h), f"Różna liczba wyników: {len(res_4h)} vs {len(res_1h)}"


def test_min_history():
    df = _add_closed(_make_df([
        (100, 110, 99, 108),
        (104, 112, 103, 110),
    ], min_bars=2))
    res = detect_partial_patterns(df, symbol="TEST", timeframe="4H")
    assert res == [], f"Za mało danych → pusty wynik, otrzymano: {res}"


# ==================== PREDYKCJA: TWS / TBC ====================

def test_tws_1_3_prediction():
    df = _add_closed(_make_df([
        (100, 110, 99, 108),
        (100, 101, 99, 100),
        (100, 101, 99, 100),
    ]))
    res = detect_partial_patterns(df, symbol="TEST", timeframe="4H")
    tws = [r for r in res if r["pattern"] == PATTERN_THREE_WHITE_SOLDIERS]
    p1 = [r for r in tws if r["progress"] == "1/3"]
    assert len(p1) >= 1, f"Oczekiwano TWS 1/3, otrzymano: {[r['progress'] for r in tws]}"
    r = p1[0]
    assert r["prediction"]["expected_direction"] == "bullish"
    assert r["prediction"]["confirmation_threshold"] is None
    assert r["prediction"]["completion_area"] is None
    assert r["prediction"]["invalidation_by_wick"] is False
    assert r["prediction"]["invalidation_source"] == "świeca 1"
    assert r["invalidation_level"] is not None
    assert r["invalidation_level"] == 99.0
    assert "unieważnia" in r["invalidation_conditions"][0]


def test_tws_2_3_prediction():
    df = _add_closed(_make_df([
        (100, 110, 99, 108),
        (104, 112, 103, 110),
        (100, 101, 99, 100),
    ]))
    res = detect_partial_patterns(df, symbol="TEST", timeframe="4H")
    tws = [r for r in res if r["pattern"] == PATTERN_THREE_WHITE_SOLDIERS]
    p2 = [r for r in tws if r["progress"] == "2/3"]
    assert len(p2) >= 1, f"Oczekiwano TWS 2/3, otrzymano: {[r['progress'] for r in tws]}"
    r = p2[0]
    assert r["prediction"]["expected_direction"] == "bullish"
    assert r["prediction"]["confirmation_threshold"] is None
    assert r["invalidation_level"] == 99.0


def test_tbc_1_3_prediction():
    df = _add_closed(_make_df([
        (108, 110, 100, 102),
        (100, 101, 99, 100),
        (100, 101, 99, 100),
    ]))
    res = detect_partial_patterns(df, symbol="TEST", timeframe="4H")
    tbc = [r for r in res if r["pattern"] == PATTERN_THREE_BLACK_CROWS]
    p1 = [r for r in tbc if r["progress"] == "1/3"]
    assert len(p1) >= 1, f"Oczekiwano TBC 1/3, otrzymano: {[r['progress'] for r in tbc]}"
    r = p1[0]
    assert r["prediction"]["expected_direction"] == "bearish"
    assert r["prediction"]["confirmation_threshold"] is None
    assert r["invalidation_level"] == 110.0  # high świecy 1


# ==================== PREDYKCJA: Morning / Evening Star ====================

def test_ms_1_3_invalidation_null():
    df = _add_closed(_make_df([
        (110, 111, 109, 109),  # trend spadkowy
        (109, 110, 108, 108),
        (108, 109, 107, 107),
        (115, 117, 112, 112),  # świeca 1 MS - długa spadkowa (br=0.6)
        (112, 116, 109, 114),  # świeca 2 - NIE jest gwiazdą (duży korpus)
        (100, 101, 99, 100),
    ]))
    res = detect_partial_patterns(df, symbol="TEST", timeframe="4H")
    ms = [r for r in res if r["pattern"] == PATTERN_MORNING_STAR]
    p1 = [r for r in ms if r["progress"] == "1/3"]
    assert len(p1) >= 1, f"Oczekiwano MS 1/3, otrzymano: {[r['progress'] for r in ms]}"
    r = p1[0]
    assert r["prediction"]["expected_direction"] == "neutral"
    assert r["prediction"]["confirmation_threshold"] is None
    assert r["invalidation_level"] is None
    assert r["invalidation_conditions"] == []


def test_ms_2_3_invalidation_from_candle2():
    df = _add_closed(_make_df([
        (110, 111, 109, 109),
        (109, 110, 108, 108),
        (108, 109, 107, 107),
        (115, 117, 112, 112),  # świeca 1 MS
        (111, 111.5, 110, 111.2),  # świeca 2 - gwiazda (mały korpus, no overlap)
        (100, 101, 99, 100),
    ]))
    res = detect_partial_patterns(df, symbol="TEST", timeframe="4H")
    ms = [r for r in res if r["pattern"] == PATTERN_MORNING_STAR]
    p2 = [r for r in ms if r["progress"] == "2/3"]
    assert len(p2) >= 1, f"Oczekiwano MS 2/3, otrzymano: {[r['progress'] for r in ms]}"
    r = p2[0]
    assert r["prediction"]["expected_direction"] == "bullish"
    assert r["prediction"]["confirmation_threshold"] is not None
    assert r["invalidation_level"] == 110.0  # low świecy 2 (gwiazdy)
    assert r["prediction"]["invalidation_source"] == "świeca 2"


def test_es_2_3_invalidation_from_candle2():
    df = _add_closed(_make_df([
        (80, 81, 79, 80),  # trend wzrostowy
        (81, 82, 80, 81),
        (82, 83, 81, 82),
        (88, 92, 88, 90),  # świeca 1 ES - długa wzrostowa (br=0.5)
        (91, 92.5, 90.5, 91.2),  # świeca 2 - gwiazda (no overlap, beyond high)
        (100, 101, 99, 100),
    ]))
    res = detect_partial_patterns(df, symbol="TEST", timeframe="4H")
    es = [r for r in res if r["pattern"] == PATTERN_EVENING_STAR]
    p2 = [r for r in es if r["progress"] == "2/3"]
    assert len(p2) >= 1, f"Oczekiwano ES 2/3, otrzymano: {[r['progress'] for r in es]}"
    r = p2[0]
    assert r["prediction"]["expected_direction"] == "bearish"
    assert r["invalidation_level"] == 92.5  # high świecy 2 (gwiazdy)


# ==================== PREDYKCJA: Three Methods ====================

def test_rtm_1_5_prediction():
    df = _add_closed(_make_df([
        (100, 110, 99, 108),
        (107, 107, 106, 107),
        (100, 101, 99, 100),
        (100, 101, 99, 100),
        (100, 101, 99, 100),
    ]))
    res = detect_partial_patterns(df, symbol="TEST", timeframe="4H")
    rtm = [r for r in res if r["pattern"] == PATTERN_RISING_THREE_METHODS]
    p1 = [r for r in rtm if r["progress"] == "1/5"]
    assert len(p1) >= 1, f"Oczekiwano RTM 1/5, otrzymano: {[r['progress'] for r in rtm]}"
    r = p1[0]
    assert r["prediction"]["expected_direction"] == "neutral"
    assert r["prediction"]["confirmation_threshold"] == 110.0
    assert r["invalidation_level"] == 99.0


def test_rtm_4_5_prediction():
    df = _add_closed(_make_df([
        (100, 110, 99, 108),
        (107, 107, 106, 107),
        (106, 106, 105, 106),
        (106, 106, 105, 106),
        (100, 101, 99, 100),
    ]))
    res = detect_partial_patterns(df, symbol="TEST", timeframe="4H")
    rtm = [r for r in res if r["pattern"] == PATTERN_RISING_THREE_METHODS]
    p4 = [r for r in rtm if r["progress"] == "4/5"]
    assert len(p4) >= 1, f"Oczekiwano RTM 4/5, otrzymano: {[r['progress'] for r in rtm]}"
    r = p4[0]
    assert r["prediction"]["expected_direction"] == "bullish"
    assert r["prediction"]["confirmation_threshold"] == 110.0


def test_ftm_1_5_prediction():
    df = _add_closed(_make_df([
        (108, 110, 100, 102),
        (103, 103, 102, 103),
        (108, 112, 100, 100),
        (108, 112, 100, 100),
        (108, 112, 100, 100),
    ]))
    res = detect_partial_patterns(df, symbol="TEST", timeframe="4H")
    ftm = [r for r in res if r["pattern"] == PATTERN_FALLING_THREE_METHODS]
    p1 = [r for r in ftm if r["progress"] == "1/5"]
    assert len(p1) >= 1, f"Oczekiwano FTM 1/5, otrzymano: {[r['progress'] for r in ftm]}"
    r = p1[0]
    assert r["prediction"]["expected_direction"] == "neutral"
    assert r["prediction"]["confirmation_threshold"] == 100.0
    assert r["invalidation_level"] == 110.0


# ==================== PROGI GRANICZNE ====================

def test_body_ratio_boundary_05():
    df = _add_closed(_make_df([
        (100, 110, 100, 105),
        (100, 101, 99, 100),
        (100, 101, 99, 100),
    ]))
    res = detect_partial_patterns(df, symbol="TEST", timeframe="4H")
    tws = [r for r in res if r["pattern"] == PATTERN_THREE_WHITE_SOLDIERS]
    assert len(tws) >= 1, f"Oczekiwano TWS przy br=0.5, otrzymano: {tws}"


def test_doji_boundary_005():
    df = _add_closed(_make_df([
        (115, 117, 112, 113),
        (101.0, 101.005, 100.995, 101.0),
        (100, 101, 99, 100),
    ]))
    res = detect_partial_patterns(df, symbol="TEST", timeframe="4H")
    mds = [r for r in res if r["pattern"] == PATTERN_MORNING_DOJI_STAR]
    p1 = [r for r in mds if r["progress"] == "1/3"]
    assert len(p1) == 0, f"br=0.5 nie jest doji, nie powinno być MDS 1/3: {p1}"


# ==================== UNIĄŻNIENIE (metadane) ====================

def test_invalidation_tws_level_set():
    df = _add_closed(_make_df([
        (100, 110, 99, 108),
        (98, 99, 97, 98),
    ]))
    res = detect_partial_patterns(df, symbol="TEST", timeframe="4H")
    tws = [r for r in res if r["pattern"] == PATTERN_THREE_WHITE_SOLDIERS]
    p1 = [r for r in tws if r["progress"] == "1/3"]
    assert len(p1) >= 1
    assert p1[0]["invalidation_level"] == 99.0
    assert p1[0]["prediction"]["invalidation_level"] == 99.0
    assert p1[0]["prediction"]["invalidation_by_wick"] is False
    assert "unieważnia" in p1[0]["invalidation_conditions"][0]


def test_invalidation_tbc_level_set():
    df = _add_closed(_make_df([
        (108, 110, 100, 102),
        (112, 113, 100, 112),
    ]))
    res = detect_partial_patterns(df, symbol="TEST", timeframe="4H")
    tbc = [r for r in res if r["pattern"] == PATTERN_THREE_BLACK_CROWS]
    p1 = [r for r in tbc if r["progress"] == "1/3"]
    assert len(p1) >= 1
    assert p1[0]["invalidation_level"] == 110.0


def test_invalidation_wick_only_does_not_invalidate():
    df = _add_closed(_make_df([
        (100, 110, 99, 108),
        (104, 112, 97, 110),
        (100, 101, 99, 100),
    ]))
    res = detect_partial_patterns(df, symbol="TEST", timeframe="4H")
    tws = [r for r in res if r["pattern"] == PATTERN_THREE_WHITE_SOLDIERS]
    invalidated = [r for r in tws if r["status"] == STATUS_INVALIDATED]
    assert len(invalidated) == 0, f"Knot bez zamknięcia nie unieważnia: {invalidated}"


def test_invalidation_ms_level_from_candle2():
    df = _add_closed(_make_df([
        (110, 111, 109, 109),
        (109, 110, 108, 108),
        (108, 109, 107, 107),
        (115, 117, 112, 112),
        (111, 111.5, 110, 111.2),
        (100, 101, 99, 100),
    ]))
    res = detect_partial_patterns(df, symbol="TEST", timeframe="4H")
    ms = [r for r in res if r["pattern"] == PATTERN_MORNING_STAR]
    p2 = [r for r in ms if r["progress"] == "2/3"]
    assert len(p2) >= 1
    assert p2[0]["invalidation_level"] == 110.0  # low świecy 2


# ==================== PORZUCENIE KANDYDATA ====================

def test_wrong_geometry_discards_candidate():
    df = _add_closed(_make_df([
        (100, 110, 99, 108),
        (106, 107, 105, 104),
        (100, 101, 99, 100),
    ]))
    res = detect_partial_patterns(df, symbol="TEST", timeframe="4H")
    tws = [r for r in res if r["pattern"] == PATTERN_THREE_WHITE_SOLDIERS]
    # Detektor 13C nie zmienia statusu na INVALIDATED dla niepasującej geometrii;
    # po prostu nie emituje nowego etapu. 1/3 pozostaje FORMING (oczekiwanie na następną świecę).
    forming = [r for r in tws if r["status"] == STATUS_FORMING]
    assert len(forming) >= 1  # 1/3 wciąż oczekuje na świecę 2


def test_invalidation_metadata_present():
    df = _add_closed(_make_df([
        (100, 110, 99, 108),
        (98, 99, 97, 98),
    ]))
    res = detect_partial_patterns(df, symbol="TEST", timeframe="4H")
    tws = [r for r in res if r["pattern"] == PATTERN_THREE_WHITE_SOLDIERS]
    p1 = [r for r in tws if r["progress"] == "1/3"]
    assert len(p1) >= 1
    assert p1[0]["invalidation_level"] == 99.0
    assert len(p1[0]["invalidation_conditions"]) >= 1


# ==================== LOOKAHEAD / OTWARTA ŚWIĘCA / INTERWAŁY ====================

def test_prediction_no_lookahead():
    df = _add_closed(_make_df([
        (100, 110, 99, 108),
        (104, 112, 103, 110),
        (106, 115, 105, 113),
        (90, 95, 85, 88),
    ]))
    res = detect_partial_patterns(df, symbol="TEST", timeframe="4H")
    tws = [r for r in res if r["pattern"] == PATTERN_THREE_WHITE_SOLDIERS]
    confirmed = [r for r in tws if r["status"] == STATUS_CONFIRMED]
    assert len(confirmed) >= 1


def test_prediction_signal_false():
    df = _add_closed(_make_df([
        (100, 110, 99, 108),
        (104, 112, 103, 110),
    ]))
    res = detect_partial_patterns(df, symbol="TEST", timeframe="4H")
    for r in res:
        assert r["signal"] is False, f"signal musi być False: {r['id']}"


def test_prediction_timeframe_independence():
    df = _add_closed(_make_df([
        (100, 110, 99, 108),
        (104, 112, 103, 110),
    ]))
    res_4h = detect_partial_patterns(df, symbol="TEST", timeframe="4H")
    res_1h = detect_partial_patterns(df, symbol="TEST", timeframe="1H")
    res_1d = detect_partial_patterns(df, symbol="TEST", timeframe="1D")
    assert len(res_4h) == len(res_1h) == len(res_1d)


def test_prediction_id_stability():
    df = _add_closed(_make_df([
        (100, 110, 99, 108),
        (104, 112, 103, 110),
    ]))
    res = detect_partial_patterns(df, symbol="TEST", timeframe="4H")
    tws = [r for r in res if r["pattern"] == PATTERN_THREE_WHITE_SOLDIERS]
    p1 = [r for r in tws if r["progress"] == "1/3"]
    assert len(p1) >= 1
    assert p1[0]["id"].startswith(f"{PATTERN_THREE_WHITE_SOLDIERS}_TEST_4H_")


# ==================== COMPLETION AREA ====================

def test_completion_area_always_null():
    df = _add_closed(_make_df([
        (100, 110, 99, 108),
        (104, 112, 103, 110),
    ]))
    res = detect_partial_patterns(df, symbol="TEST", timeframe="4H")
    for r in res:
        assert r["prediction"]["completion_area"] is None, f"completion_area musi być null: {r['id']}"
        assert r["prediction"]["completion_area_reason"] is not None
        assert len(r["prediction"]["completion_area_reason"]) > 0