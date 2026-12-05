# tests/test_data_quality_gate.py — bramka jakości danych w analyze_trend / direction_v2 (Faza 2g, pkt 3).
# config.py: TREND_MIN_BARS_1D=250, TREND_MIN_BARS_4H=300,
# TREND_MAX_AGE_DAYS_1D=2, TREND_MAX_AGE_HOURS_4H=12.
# Za mało świec lub nieaktualne dane -> data_ok=False, kierunek BRAK, reason po polsku.
from __future__ import annotations

from datetime import datetime, timezone

import pandas as pd
import pytest

from analysis.trend import analyze_trend, direction_v2
from config import TREND_MIN_BARS_1D, TREND_MIN_BARS_4H

REF = datetime(2026, 12, 5, 12, 0, 0, tzinfo=timezone.utc)


def _make_df(closes, start="2024-01-01", freq="h"):
    n = len(closes)
    idx = pd.date_range(start, periods=n, freq=freq, tz="UTC")
    close = pd.Series(closes, index=idx)
    return pd.DataFrame({
        "open": close + 0.1,
        "high": close + 0.5,
        "low": close - 0.5,
        "close": close,
    })


def _uptrend_closes(n, base=100.0):
    closes = []
    for _ in range(n):
        for j in range(4):
            closes.append(base + 2 * j)
        for j in range(3, -1, -1):
            closes.append(base + 2 * j - 2)
        base += 6
    return closes


def test_w20_1d_za_malo_danych():
    """w20 ma 120 świec 1D (< TREND_MIN_BARS_1D=250) -> BRAK, reason 'za mało danych 1D'."""
    # _uptrend_closes(30) = 240 świec < 250
    df = _make_df(_uptrend_closes(30), freq="D")
    assert len(df) == 240 < TREND_MIN_BARS_1D
    res = analyze_trend(df, "w20", "1D",
                        min_bars=TREND_MIN_BARS_1D,
                        max_age_hours=None,
                        reference_time=REF)
    assert res["trend"] == "UNKNOWN"
    assert res["data_ok"] is False
    assert "za mało danych 1D" in res["reason"]

    d, c, r = direction_v2(res["trend"], "UP", res["data_ok"], True)
    assert d == "BRAK"


def test_eurpln_1d_nieaktualne_dane():
    """eurpln: ostatnia 1D z 2026-12-02, wiek 3 dni > TREND_MAX_AGE_DAYS_1D=2 -> BRAK."""
    n = 400
    last = pd.Timestamp("2026-12-02", tz="UTC")
    start = last - pd.Timedelta(days=n - 1)
    idx = pd.date_range(start, periods=n, freq="D", tz="UTC")
    closes = list(range(100, 100 + n))
    df = pd.DataFrame({
        "open": pd.Series(closes, index=idx) + 0.1,
        "high": pd.Series(closes, index=idx) + 0.5,
        "low": pd.Series(closes, index=idx) - 0.5,
        "close": pd.Series(closes, index=idx),
    })
    assert str(df.index[-1].date()) == "2026-12-02"

    from config import TREND_MAX_AGE_DAYS_1D
    res = analyze_trend(df, "eurpln", "1D",
                        min_bars=TREND_MIN_BARS_1D,
                        max_age_hours=float(TREND_MAX_AGE_DAYS_1D * 24),
                        reference_time=REF)
    assert res["trend"] == "UNKNOWN"
    assert res["data_ok"] is False
    assert "nieaktualne" in res["reason"].lower()

    d, c, r = direction_v2(res["trend"], "UP", res["data_ok"], True)
    assert d == "BRAK"


def test_4h_za_malo_danych():
    """Za mało świec 4H (< TREND_MIN_BARS_4H=300) -> data_ok=False, BRAK."""
    # _uptrend_closes(30) = 240 świec < 300
    df = _make_df(_uptrend_closes(30))
    assert len(df) == 240 < TREND_MIN_BARS_4H
    res = analyze_trend(df, "TEST", "4H",
                        min_bars=TREND_MIN_BARS_4H,
                        max_age_hours=None,
                        reference_time=REF)
    assert res["data_ok"] is False
    assert "za mało danych 4H" in res["reason"]

    d, c, r = direction_v2("UP", res["trend"], True, res["data_ok"])
    assert d == "BRAK"


def test_4h_nieaktualne_dane():
    """Ostatnia świeca 4H sprzed >12h -> data_ok=False, reason 'nieaktualne dane'."""
    from config import TREND_MAX_AGE_HOURS_4H
    n = 400
    last = REF - pd.Timedelta(hours=20)
    start = last - pd.Timedelta(hours=4 * (n - 1))
    idx = pd.date_range(start, periods=n, freq="h", tz="UTC")
    closes = list(range(100, 100 + n))
    df = pd.DataFrame({
        "open": pd.Series(closes, index=idx) + 0.1,
        "high": pd.Series(closes, index=idx) + 0.5,
        "low": pd.Series(closes, index=idx) - 0.5,
        "close": pd.Series(closes, index=idx),
    })
    res = analyze_trend(df, "TEST", "4H",
                        min_bars=TREND_MIN_BARS_4H,
                        max_age_hours=float(TREND_MAX_AGE_HOURS_4H),
                        reference_time=REF)
    assert res["data_ok"] is False
    assert "nieaktualne" in res["reason"].lower()

    d, c, r = direction_v2("UP", res["trend"], True, res["data_ok"])
    assert d == "BRAK"


def test_dane_ok_przekraczaja_bramke():
    """Wystarczająco świec i aktualne dane -> data_ok=True, kierunek wyliczany."""
    from config import TREND_MAX_AGE_HOURS_4H
    # _uptrend_closes(50) = 400 świec >= 300, ostatnia blisko REF -> aktualne
    n_cycles = 50
    n = n_cycles * 8
    last = REF - pd.Timedelta(hours=4)
    start = last - pd.Timedelta(hours=4 * (n - 1))
    idx = pd.date_range(start, periods=n, freq="4h", tz="UTC")
    closes = _uptrend_closes(n_cycles)
    df = pd.DataFrame({
        "open": pd.Series(closes, index=idx) + 0.1,
        "high": pd.Series(closes, index=idx) + 0.5,
        "low": pd.Series(closes, index=idx) - 0.5,
        "close": pd.Series(closes, index=idx),
    })
    res = analyze_trend(df, "TEST", "4H",
                        min_bars=TREND_MIN_BARS_4H,
                        max_age_hours=float(TREND_MAX_AGE_HOURS_4H),
                        reference_time=REF)
    assert res["data_ok"] is True, f"reason={res['reason']}"
    assert res["trend"] in ("UP", "DOWN", "RANGE")

    d, c, r = direction_v2(res["trend"], "UP", True, True)
    assert d != "BRAK"
