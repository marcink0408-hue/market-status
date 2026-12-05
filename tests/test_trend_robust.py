# tests/test_trend_robust.py — opcja "stabilność" trendu (Faza 2f, pkt 3).
# analyze_trend_robust(df, symbol, timeframe): trend = wynik analyze_trend gdy
# identyczny dla dwóch sąsiednich progów (1D: 2.0 i 3.0; 4H: 1.5 i 2.0),
# w przeciwnym razie RANGE z unstable=True. Bez lookahead.
# Domyślne działanie analyze_trend pozostaje bez zmian.
from __future__ import annotations

from typing import Any

import pandas as pd
import pytest

from analysis import trend as trend_mod
from analysis.trend import TREND_ZIGZAG_ATR, analyze_trend, analyze_trend_robust  # noqa: E402

ZZ = TREND_ZIGZAG_ATR  # domyślny próg (2.0)


def _make_df(closes, high_wick=0.5, low_wick=0.5, start="2024-01-01", freq="h"):
    n = len(closes)
    idx = pd.date_range(start, periods=n, freq=freq, tz="UTC")
    close = pd.Series(closes, index=idx)
    return pd.DataFrame(
        {
            "open": close + 0.1,
            "high": close + high_wick,
            "low": close - low_wick,
            "close": close,
        }
    )


def _make_uptrend_closes(n_cycles=10):
    """Czysty wzrost (HH + HL): cykl netto +6, wahania wyraźnie ponad próg."""
    closes = []
    base = 100.0
    for _ in range(n_cycles):
        for j in range(4):
            closes.append(base + 2 * j)
        for j in range(3, -1, -1):
            closes.append(base + 2 * j - 2)
        base += 6
    return closes


def _robust_4h(closes):
    return analyze_trend_robust(_make_df(closes), "TEST", "4H")


def test_robust_stable_uptrend_4h() -> None:
    """1.5 i 2.0 dają UP dla 4H -> trend UP, unstable=False."""
    res = _robust_4h(_make_uptrend_closes(10))
    assert res["trend"] == "UP", f"Oczekiwano UP, otrzymano {res['trend']} ({res['reason']})"
    assert res["unstable"] is False
    assert res["data_ok"] is True
    assert set(res["thresholds"].keys()) == {"1.5", "2.0"}
    assert all(v["trend"] == "UP" for v in res["thresholds"].values())


def test_robust_stable_thresholds_1d() -> None:
    """Dla 1D progami sąsiednimi są 2.0 i 3.0."""
    res = analyze_trend_robust(_make_df(_make_uptrend_closes(10)), "TEST", "1D")
    assert set(res["thresholds"].keys()) == {"2.0", "3.0"}
    assert res["stable_thresholds"] == ["2.0", "3.0"]


def test_robust_unstable_when_thresholds_disagree(monkeypatch: pytest.MonkeyPatch) -> None:
    """2. Różne wyniki progów -> UNSTABLE z unstable=True (kierunek BRAK)."""

    def fake(df: pd.DataFrame | None, symbol: str = "TEST", timeframe: str = "4H", **kwargs: Any) -> dict[str, Any]:
        mult = kwargs.get("zz_atr_mult", ZZ)
        base = analyze_trend(pd.DataFrame(), symbol, timeframe, max_age_hours=None)  # szablon wyniku
        base.update(
            {
                "symbol": symbol,
                "timeframe": timeframe,
                "trend": "UP" if mult < 2.0 else "DOWN",
                "pivot_count": 3,
                "pivots": [],
                "last_swing_high": None,
                "last_swing_low": None,
                "trend_age": None,
                "price_vs_last_pivot": None,
                "bos": False,
                "ema50": None,
                "ema200": None,
                "data_ok": True,
                "reason": "fake",
            }
        )
        return base

    monkeypatch.setattr(trend_mod, "analyze_trend", fake)
    res = analyze_trend_robust(_make_df([100.0] * 60), "TEST", "4H")
    assert res["trend"] == "UNSTABLE"
    assert res["unstable"] is True
    assert "UNSTABLE" in res["reason"]
    assert res["data_ok"] is True  # UNSTABLE to zdefiniowany wynik (nie UNKNOWN)


def test_robust_no_lookahead_trend_identical_on_truncated_series() -> None:
    """3. Brak lookahead: obcięta seria daje ten sam stabilny wynik co pełna."""
    closes = _make_uptrend_closes(16)
    res_full = _robust_4h(closes)
    res_cut = _robust_4h(closes[:-40])
    assert res_cut["trend"] == res_full["trend"] == "UP"
    assert res_cut["unstable"] == res_full["unstable"] == False
    n_cut = len(res_cut["pivots"])
    assert n_cut > 0
    assert [(p["type"], round(p["price"], 6)) for p in res_full["pivots"][:n_cut]] == [
        (p["type"], round(p["price"], 6)) for p in res_cut["pivots"]
    ]


def test_robust_insufficient_data_unknown_not_unstable() -> None:
    """Za mało danych -> UNKNOWN z obu progów -> trend UNKNOWN, unstable=False."""
    df = _make_df([100.0, 101.0, 102.0])
    res = analyze_trend_robust(df, "TEST", "4H")
    assert res["trend"] == "UNKNOWN"
    assert res["unstable"] is False
    assert res["data_ok"] is False


def test_default_analyze_trend_unchanged() -> None:
    """Domyślne analyze_trend nadal używa TREND_ZIGZAG_ATR i nie zna unstable."""
    df = _make_df(_make_uptrend_closes(8))
    res = analyze_trend(df, "TEST", "4H", max_age_hours=None)
    assert "unstable" not in res
    res_z = analyze_trend(df, "TEST", "4H", zz_atr_mult=ZZ, max_age_hours=None)
    assert res_z["trend"] == res["trend"]
