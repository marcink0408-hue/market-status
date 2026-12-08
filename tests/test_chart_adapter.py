"""Testy adaptera danych wykresowych (chart_adapter).

Sprawdzają: poprawne odczytywanie świec OHLC, obsługę braku pliku, uszkodzonego
JSON, pustej listy świec, nieobsługiwanego interwału oraz mapowanie na model
Candle. Nie pobierają danych z sieci.
"""
from __future__ import annotations

import json
import os

import pytest

from src.market_status.data.chart_adapter import (
    ChartDataAdapter,
    ChartDataErrorCategory,
)


def _write_chart(tmp_path, symbol, candles, extra=None):
    directory = os.path.join(str(tmp_path), "chart")
    os.makedirs(directory, exist_ok=True)
    valid_closes = [c["c"] for c in candles if "c" in c]
    payload = {
        "symbol": symbol.lower(),
        "xtb_symbol": symbol.upper(),
        "decimals": 2,
        "last_close": valid_closes[-1] if valid_closes else None,
        "last_bar_date": candles[-1]["time"] if candles else None,
        "candles": candles,
        "crosses": [],
        "pivots": [],
        "pivots_weekly": [],
    }
    if extra:
        payload.update(extra)
    path = os.path.join(directory, f"{symbol.upper()}.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f)
    return directory


def _candles(n=5):
    return [
        {
            "time": f"2026-12-{8 - (n - 1 - i):02d}",
            "o": 100.0 + i,
            "h": 101.0 + i,
            "l": 99.0 + i,
            "c": 100.5 + i,
            "volume": 1000.0 + i,
        }
        for i in range(n)
    ]


# --------------------------------------------------------------------------- #
# Poprawne odczytywanie
# --------------------------------------------------------------------------- #


def test_adapter_reads_valid_chart(tmp_path):
    directory = _write_chart(tmp_path, "US500", _candles(5))
    adapter = ChartDataAdapter(charts_dir=directory)
    result = adapter.get_chart_data("us500", "D1")

    assert result.available is True
    assert result.symbol == "us500"
    assert result.xtb_symbol == "US500"
    assert result.timeframe == "D1"
    assert result.error is None
    assert result.decimals == 2
    assert result.last_close == 104.5
    assert len(result.candles) == 5

    first = result.candles[0]
    assert first.instrument_id == "us500"
    assert first.timeframe == "D1"
    assert first.open == 100.0
    assert first.high == 101.0
    assert first.low == 99.0
    assert first.close == 100.5
    assert first.volume == 1000.0
    assert first.source == "yahoo_chart_cache"


def test_adapter_available_symbols(tmp_path):
    _write_chart(tmp_path, "US500", _candles(3))
    _write_chart(tmp_path, "EURUSD", _candles(3))
    directory = os.path.join(str(tmp_path), "chart")
    adapter = ChartDataAdapter(charts_dir=directory)
    assert set(adapter.available_symbols()) == {"eurusd", "us500"}


def test_adapter_missing_file(tmp_path):
    directory = os.path.join(str(tmp_path), "chart")
    os.makedirs(directory, exist_ok=True)
    adapter = ChartDataAdapter(charts_dir=directory)
    result = adapter.get_chart_data("GOLD", "D1")

    assert result.available is False
    assert result.error_code == ChartDataErrorCategory.FILE_NOT_FOUND
    assert "Brak pliku" in result.error


def test_adapter_invalid_json(tmp_path):
    directory = _write_chart(tmp_path, "UK100", _candles(3))
    path = os.path.join(directory, "UK100.json")
    with open(path, "w", encoding="utf-8") as f:
        f.write("{niepoprawny json")

    adapter = ChartDataAdapter(charts_dir=directory)
    result = adapter.get_chart_data("uk100", "D1")

    assert result.available is False
    assert result.error_code == ChartDataErrorCategory.INVALID_JSON
    assert "nieprawidłowy JSON" in result.error


def test_adapter_no_candles(tmp_path):
    directory = _write_chart(tmp_path, "USDJPY", [], extra={"candles": []})
    adapter = ChartDataAdapter(charts_dir=directory)
    result = adapter.get_chart_data("usdjpy", "D1")

    assert result.available is False
    assert result.error_code == ChartDataErrorCategory.NO_CANDLES
    assert "Brak świec" in result.error or "nie zawiera poprawnych" in result.error


def test_adapter_unsupported_timeframe(tmp_path):
    directory = _write_chart(tmp_path, "GOLD", _candles(3))
    adapter = ChartDataAdapter(charts_dir=directory)
    result = adapter.get_chart_data("gold", "M1")

    assert result.available is False
    assert result.error_code == ChartDataErrorCategory.UNSUPPORTED_TIMEFRAME


def test_adapter_skips_invalid_candle_entries(tmp_path):
    candles = _candles(3) + [{"time": "2026-12-05"}]  # brak OHLC -> pominięty
    directory = _write_chart(tmp_path, "GOLD", candles)
    adapter = ChartDataAdapter(charts_dir=directory)
    result = adapter.get_chart_data("gold", "D1")

    assert result.available is True
    assert len(result.candles) == 3


def test_adapter_empty_charts_dir(tmp_path):
    directory = os.path.join(str(tmp_path), "chart")
    os.makedirs(directory, exist_ok=True)
    adapter = ChartDataAdapter(charts_dir=directory)
    assert adapter.available_symbols() == []
    result = adapter.get_chart_data("us500", "D1")
    assert result.available is False
    assert result.error_code == ChartDataErrorCategory.FILE_NOT_FOUND
