"""Testy naprawy agregacji formacji klasycznych (ETAP 15A.3.4).

Sprawdzają, że save_presentation() i run_detection_all() zachowują dane
wszystkich symboli i interwałów w timeframes[tf].symbols[sym], zamiast
nadpisywać je kolejno.
"""
import json

import pytest

from analysis.classic_patterns import save_presentation, CLASSIC_SCHEMA_VERSION


def _make_presentation(symbol: str, timeframe: str, patterns: list, updated: str = "2026-01-01T00:00:00Z") -> dict:
    return {
        "schema_version": CLASSIC_SCHEMA_VERSION,
        "timeframe": timeframe,
        "updated": updated,
        "symbols": {symbol: patterns},
    }


def _load(classic_path) -> dict:
    return json.loads(classic_path.read_text(encoding="utf-8"))


def test_two_symbols_same_timeframe_both_preserved(tmp_path, monkeypatch):
    classic_path = tmp_path / "classic_patterns.json"
    import analysis.classic_patterns as cp
    monkeypatch.setattr(cp, "CLASSIC_PATH", classic_path)

    pres = _make_presentation("w20", "4H", [{"id": "a1", "status": "FORMUJĄCA SIĘ"}])
    pres["symbols"]["us500"] = [{"id": "b1", "status": "FORMUJĄCA SIĘ"}]
    save_presentation({"4H": pres})

    data = _load(classic_path)
    assert data["timeframes"]["4H"]["symbols"]["w20"][0]["id"] == "a1"
    assert data["timeframes"]["4H"]["symbols"]["us500"][0]["id"] == "b1"


def test_one_symbol_multiple_timeframes_no_mixing(tmp_path, monkeypatch):
    classic_path = tmp_path / "classic_patterns.json"
    import analysis.classic_patterns as cp
    monkeypatch.setattr(cp, "CLASSIC_PATH", classic_path)

    pres = {
        "4H": _make_presentation("w20", "4H", [{"id": "a1", "status": "FORMUJĄCA SIĘ"}]),
        "1H": _make_presentation("w20", "1H", [{"id": "c1", "status": "FORMUJĄCA SIĘ"}]),
        "1D": _make_presentation("w20", "1D", [{"id": "d1", "status": "FORMUJĄCA SIĘ"}]),
    }
    save_presentation(pres)

    data = _load(classic_path)
    assert data["timeframes"]["4H"]["symbols"]["w20"][0]["id"] == "a1"
    assert data["timeframes"]["1H"]["symbols"]["w20"][0]["id"] == "c1"
    assert data["timeframes"]["1D"]["symbols"]["w20"][0]["id"] == "d1"


def test_update_one_symbol_keeps_others(tmp_path, monkeypatch):
    classic_path = tmp_path / "classic_patterns.json"
    import analysis.classic_patterns as cp
    monkeypatch.setattr(cp, "CLASSIC_PATH", classic_path)

    pres1 = _make_presentation("w20", "4H", [{"id": "a1", "status": "FORMUJĄCA SIĘ"}])
    pres1["symbols"]["us500"] = [{"id": "b1", "status": "FORMUJĄCA SIĘ"}]
    save_presentation({"4H": pres1})

    pres2 = _make_presentation("w20", "4H", [{"id": "a2", "status": "POTWIERDZONA"}])
    save_presentation({"4H": pres2})

    data = _load(classic_path)
    assert data["timeframes"]["4H"]["symbols"]["w20"][0]["id"] == "a2"
    assert data["timeframes"]["4H"]["symbols"]["w20"][0]["status"] == "POTWIERDZONA"
    assert data["timeframes"]["4H"]["symbols"]["us500"][0]["id"] == "b1"


def test_update_replaces_complete_list_for_symbol(tmp_path, monkeypatch):
    classic_path = tmp_path / "classic_patterns.json"
    import analysis.classic_patterns as cp
    monkeypatch.setattr(cp, "CLASSIC_PATH", classic_path)

    pres1 = _make_presentation("w20", "4H", [
        {"id": "a1", "status": "FORMUJĄCA SIĘ"},
        {"id": "a2", "status": "FORMUJĄCA SIĘ"},
    ])
    save_presentation({"4H": pres1})

    pres2 = _make_presentation("w20", "4H", [{"id": "a3", "status": "POTWIERDZONA"}])
    save_presentation({"4H": pres2})

    data = _load(classic_path)
    patterns = data["timeframes"]["4H"]["symbols"]["w20"]
    assert len(patterns) == 1
    assert patterns[0]["id"] == "a3"
    assert patterns[0]["status"] == "POTWIERDZONA"


def test_no_duplicate_ids_within_symbol_list(tmp_path, monkeypatch):
    classic_path = tmp_path / "classic_patterns.json"
    import analysis.classic_patterns as cp
    monkeypatch.setattr(cp, "CLASSIC_PATH", classic_path)

    pres = _make_presentation("w20", "4H", [{"id": "same_id", "status": "FORMUJĄCA SIĘ"}])
    pres["symbols"]["us500"] = [{"id": "same_id", "status": "FORMUJĄCA SIĘ"}]
    save_presentation({"4H": pres})

    data = _load(classic_path)
    w20_ids = [p["id"] for p in data["timeframes"]["4H"]["symbols"]["w20"]]
    us500_ids = [p["id"] for p in data["timeframes"]["4H"]["symbols"]["us500"]]
    assert len(w20_ids) == len(set(w20_ids))
    assert len(us500_ids) == len(set(us500_ids))


def test_empty_list_for_symbol_saved_as_empty(tmp_path, monkeypatch):
    classic_path = tmp_path / "classic_patterns.json"
    import analysis.classic_patterns as cp
    monkeypatch.setattr(cp, "CLASSIC_PATH", classic_path)

    pres1 = _make_presentation("w20", "4H", [{"id": "a1", "status": "FORMUJĄCA SIĘ"}])
    save_presentation({"4H": pres1})

    pres2 = _make_presentation("w20", "4H", [])
    save_presentation({"4H": pres2})

    data = _load(classic_path)
    assert data["timeframes"]["4H"]["symbols"]["w20"] == []