import json
from analysis.classic_patterns import (
    save_presentation,
    CLASSIC_PATH,
    STATUS_FORMING,
    STATUS_CONFIRMED,
)


def _redirect_paths(tmp_path):
    analysis_module = __import__("analysis.classic_patterns", fromlist=["x"])
    analysis_module.CLASSIC_PATH = tmp_path / "classic_patterns.json"


def _write_initial(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def _make_pat(pid, status=STATUS_FORMING, symbol="w20", timeframe="4H", **extra):
    base = {
        "id": pid,
        "symbol": symbol,
        "timeframe": timeframe,
        "type": "double_top",
        "subtype": "reversal",
        "direction": "bearish",
        "status": status,
        "name": "double_top",
        "bar": 10,
        "time": "2026-01-01T10:00:00Z",
        "price": 100.0,
        "breakout_level": None,
        "retest_level": None,
        "measured_move": None,
        "trendlines": [],
        "boundary": {},
        "pivots": [],
        "created_at": "2026-01-01T10:00:00Z",
        "confirmed_at": None,
        "breakout_at": None,
        "retest_at": None,
        "invalidated_at": None,
        "expired_at": None,
    }
    base.update(extra)
    return base


def _presentation(symbol, pats, timeframe="4H"):
    return {
        "schema_version": 2,
        "timeframe": timeframe,
        "updated": "2026-01-01T10:00:00Z",
        "symbols": {symbol: pats},
    }


class TestClassicPatternsLegacyFormat:
    def test_legacy_json_without_timeframes_key(self, tmp_path):
        _redirect_paths(tmp_path)
        path = tmp_path / "classic_patterns.json"
        _write_initial(path, {
            "schema_version": 2,
            "timeframe": "4H",
            "updated": "2026-01-01T10:00:00Z",
            "symbols": {"w20": [_make_pat("pid-1", STATUS_FORMING)]},
        })
        pres = _presentation("w20", [_make_pat("pid-1", STATUS_CONFIRMED)])
        save_presentation({"4H": pres})
        data = json.loads(path.read_text(encoding="utf-8"))
        assert "timeframes" in data
        assert isinstance(data["timeframes"], dict)
        assert len(data["symbols"]["w20"]) == 1
        assert data["symbols"]["w20"][0]["id"] == "pid-1"
        assert data["symbols"]["w20"][0]["status"] == STATUS_CONFIRMED

    def test_legacy_json_without_symbols_key(self, tmp_path):
        _redirect_paths(tmp_path)
        path = tmp_path / "classic_patterns.json"
        _write_initial(path, {
            "schema_version": 2,
            "timeframe": "4H",
            "updated": "2026-01-01T10:00:00Z",
            "timeframes": {},
        })
        pres = _presentation("w20", [_make_pat("pid-1", STATUS_FORMING)])
        save_presentation({"4H": pres})
        data = json.loads(path.read_text(encoding="utf-8"))
        assert isinstance(data["symbols"], dict)
        assert len(data["symbols"]["w20"]) == 1

    def test_preserve_existing_symbols_records(self, tmp_path):
        _redirect_paths(tmp_path)
        path = tmp_path / "classic_patterns.json"
        _write_initial(path, {
            "schema_version": 2,
            "timeframe": "4H",
            "updated": "2026-01-01T10:00:00Z",
            "timeframes": {},
            "symbols": {
                "w20": [_make_pat("pid-1", STATUS_FORMING)],
                "us500": [_make_pat("pid-9", STATUS_CONFIRMED, symbol="us500")],
            },
        })
        pres = _presentation("w20", [_make_pat("pid-1", STATUS_CONFIRMED)])
        save_presentation({"4H": pres})
        data = json.loads(path.read_text(encoding="utf-8"))
        assert len(data["symbols"]["us500"]) == 1
        assert data["symbols"]["us500"][0]["id"] == "pid-9"
        assert data["symbols"]["us500"][0]["status"] == STATUS_CONFIRMED

    def test_empty_or_invalid_json(self, tmp_path):
        _redirect_paths(tmp_path)
        path = tmp_path / "classic_patterns.json"
        path.write_text("not valid json{{{", encoding="utf-8")
        pres = _presentation("w20", [_make_pat("pid-1", STATUS_FORMING)])
        save_presentation({"4H": pres})
        data = json.loads(path.read_text(encoding="utf-8"))
        assert isinstance(data["symbols"], dict)
        assert isinstance(data["timeframes"], dict)
        assert len(data["symbols"]["w20"]) == 1

    def test_no_duplicate_ids_on_resave(self, tmp_path):
        _redirect_paths(tmp_path)
        path = tmp_path / "classic_patterns.json"
        pats = [_make_pat("pid-1", STATUS_FORMING), _make_pat("pid-2", STATUS_FORMING)]
        pres = _presentation("w20", pats)
        save_presentation({"4H": pres})
        save_presentation({"4H": pres})
        data = json.loads(path.read_text(encoding="utf-8"))
        recs = data["symbols"]["w20"]
        ids = [r["id"] for r in recs]
        assert ids.count("pid-1") == 1
        assert ids.count("pid-2") == 1
        assert len(recs) == 2

    def test_preserve_historical_records_not_in_current_set(self, tmp_path):
        _redirect_paths(tmp_path)
        path = tmp_path / "classic_patterns.json"
        _write_initial(path, {
            "schema_version": 2,
            "timeframe": "4H",
            "updated": "2026-01-01T10:00:00Z",
            "timeframes": {},
            "symbols": {
                "w20": [
                    _make_pat("pid-1", STATUS_FORMING),
                    _make_pat("pid-2", STATUS_CONFIRMED),
                ],
            },
        })
        pres = _presentation("w20", [_make_pat("pid-1", STATUS_CONFIRMED)])
        save_presentation({"4H": pres})
        data = json.loads(path.read_text(encoding="utf-8"))
        recs = data["symbols"]["w20"]
        ids = [r["id"] for r in recs]
        assert "pid-1" in ids
        assert "pid-2" in ids
        assert len(recs) == 2