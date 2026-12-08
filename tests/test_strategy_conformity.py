"""Testy zgodności % i rejestru strategii (core.strategy_registry)."""

from __future__ import annotations

import pandas as pd
import pytest

from core.strategy_registry import REGISTRY, get as registry_get
from core.indicators import add_indicators, sma50, sma200


def _base_df(n: int = 260) -> pd.DataFrame:
    dates = pd.date_range("2024-01-01", periods=n, freq="D")
    close = 100.0 + 0.1 * pd.Series(range(n), index=dates)
    open_ = close - 0.1
    high = close + 0.5
    low = close - 0.5
    df = pd.DataFrame({"open": open_, "high": high, "low": low, "close": close}, index=dates)
    return add_indicators(df)


def test_registry_contains_expected_strategies():
    ids = sorted(REGISTRY.keys())
    assert "legacy_setups" in ids
    assert "S3" in ids
    assert "S4" in ids
    assert registry_get("legacy_setups").name == "Setupy klasyczne"
    assert registry_get("S3").name == "NR7"
    assert registry_get("S4").name == "Trend 50/200 + Pivot"


def test_legacy_setups_conformity_100_only_with_signal():
    df = _base_df()
    res = registry_get("legacy_setups").evaluate(df, {})
    assert "zgodnosc_pct" in res
    assert "brakuje" in res
    assert "conditions" in res
    assert "signal" in res
    # W syntheticznym df nie ma setupu -> zgodność < 100 lub sygnał None.
    assert res["signal"] is None or res["zgodnosc_pct"] == 100.0


def test_s3_nr7_conformity_rank():
    df = _base_df()
    res = registry_get("S3").evaluate(df, {})
    assert "zgodnosc_pct" in res
    assert "rank" in res
    assert res["zgodnosc_pct"] in (0.0, 60.0, 80.0, 100.0)
    if res["zgodnosc_pct"] < 100.0:
        assert res["brakuje"] == "NR7 (zakres najmniejszy z 7)"


def test_s4_no_pivots_returns_zero():
    # Za mało danych (n < 200) -> wczesny return, zgodność 0, brak sygnału.
    dates = pd.date_range("2024-01-01", periods=10, freq="D")
    close = pd.Series([100.0 + i for i in range(10)], index=dates)
    df = pd.DataFrame({
        "open": close, "high": close + 1, "low": close - 1, "close": close,
    }, index=dates)
    df = add_indicators(df)
    df["sma50"] = sma50(df["close"])
    df["sma200"] = sma200(df["close"])
    res = registry_get("S4").evaluate(df, {})
    assert res["zgodnosc_pct"] == 0.0
    assert res["signal"] is None
    assert res["direction"] is None