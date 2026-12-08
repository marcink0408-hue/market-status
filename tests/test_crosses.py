"""Testy krzyży SMA 50/200 w pliku wykresu (core.indicators.build_chart_payload)."""

from __future__ import annotations

import pandas as pd

from core.indicators import build_chart_payload


def _make_cross_df() -> pd.DataFrame:
    # Pierwsze 200 świec: close = 100. Następne 50: close = 300 -> złoty krzyż
    # na indeksie 200 (SMA50 > SMA200 po raz pierwszy).
    dates = pd.date_range("2024-01-01", periods=250, freq="D")
    close = [100.0] * 200 + [300.0] * 50
    open_ = close
    high = [c + 1 for c in close]
    low = [c - 1 for c in close]
    return pd.DataFrame({"open": open_, "high": high, "low": low, "close": close}, index=dates)


def test_golden_cross_detected():
    df = _make_cross_df()
    payload = build_chart_payload(df, "test", "TEST", 2)
    crosses = payload["crosses"]
    assert len(crosses) >= 1
    gold = [c for c in crosses if c["typ"] == "złoty krzyż"]
    assert len(gold) == 1
    assert gold[0]["index"] == 200


def test_sma50_sma200_aligned_and_nulls():
    df = _make_cross_df()
    payload = build_chart_payload(df, "test", "TEST", 2)
    candles = payload["candles"]  # ostatnie 500 = wszystkie 250
    # Pierwsze 49 świec: sma50 = null (brak danych).
    null_sma50 = sum(1 for c in candles if c["sma50"] is None)
    assert null_sma50 == 49
    # Pierwsze 199 świec: sma200 = null.
    null_sma200 = sum(1 for c in candles if c["sma200"] is None)
    assert null_sma200 == 199
    # last_close = ostatnia cena = 300.
    assert payload["last_close"] == 300.0