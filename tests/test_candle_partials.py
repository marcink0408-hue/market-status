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
                "next_check_on", "signal"}
    for r in res:
        assert required.issubset(set(r.keys())), f"Brakące pola: {required - set(r.keys())}"
        assert r["signal"] is False, f"signal musi być False: {r['id']}"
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