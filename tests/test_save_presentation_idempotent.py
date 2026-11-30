import json
from unittest.mock import patch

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


class TestSavePresentationIdempotent:
    def test_idempotent_double_save_same_records(self, tmp_path):
        _redirect_paths(tmp_path)
        path = tmp_path / "classic_patterns.json"
        pats = [_make_pat("pid-1", STATUS_FORMING), _make_pat("pid-2", STATUS_FORMING)]
        pres = _presentation("w20", pats)

        save_presentation({"4H": pres})
        data1 = json.loads(path.read_text(encoding="utf-8"))
        assert len(data1["symbols"]["w20"]) == 2

        save_presentation({"4H": pres})
        data2 = json.loads(path.read_text(encoding="utf-8"))
        assert len(data2["symbols"]["w20"]) == 2
        ids = [r["id"] for r in data2["symbols"]["w20"]]
        assert ids.count("pid-1") == 1
        assert ids.count("pid-2") == 1

    def test_update_status_forming_to_confirmed(self, tmp_path):
        _redirect_paths(tmp_path)
        path = tmp_path / "classic_patterns.json"
        _write_initial(path, {
            "schema_version": 2, "timeframe": "4H", "updated": "2026-01-01T10:00:00Z",
            "timeframes": {}, "symbols": {"w20": [_make_pat("pid-1", STATUS_FORMING)]},
        })

        pres = _presentation("w20", [_make_pat("pid-1", STATUS_CONFIRMED)])
        save_presentation({"4H": pres})
        data = json.loads(path.read_text(encoding="utf-8"))
        recs = data["symbols"]["w20"]
        assert len(recs) == 1
        assert recs[0]["id"] == "pid-1"
        assert recs[0]["status"] == STATUS_CONFIRMED

    def test_history_kept_when_absent_from_pats(self, tmp_path):
        _redirect_paths(tmp_path)
        path = tmp_path / "classic_patterns.json"
        _write_initial(path, {
            "schema_version": 2, "timeframe": "4H", "updated": "2026-01-01T10:00:00Z",
            "timeframes": {}, "symbols": {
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
        assert len(recs) == 2
        ids = [r["id"] for r in recs]
        assert "pid-1" in ids
        assert "pid-2" in ids

    def test_new_record_appended(self, tmp_path):
        _redirect_paths(tmp_path)
        path = tmp_path / "classic_patterns.json"
        _write_initial(path, {
            "schema_version": 2, "timeframe": "4H", "updated": "2026-01-01T10:00:00Z",
            "timeframes": {}, "symbols": {
                "w20": [_make_pat("pid-1", STATUS_FORMING)],
            },
        })
        pres = _presentation("w20", [
            _make_pat("pid-1", STATUS_CONFIRMED),
            _make_pat("pid-3", STATUS_FORMING),
        ])
        save_presentation({"4H": pres})
        data = json.loads(path.read_text(encoding="utf-8"))
        recs = data["symbols"]["w20"]
        assert len(recs) == 2
        ids = [r["id"] for r in recs]
        assert ids == ["pid-1", "pid-3"]
        assert recs[0]["status"] == STATUS_CONFIRMED

    def test_symbol_isolation(self, tmp_path):
        _redirect_paths(tmp_path)
        path = tmp_path / "classic_patterns.json"
        _write_initial(path, {
            "schema_version": 2, "timeframe": "4H", "updated": "2026-01-01T10:00:00Z",
            "timeframes": {}, "symbols": {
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

    def test_timeframe_isolation(self, tmp_path):
        _redirect_paths(tmp_path)
        path = tmp_path / "classic_patterns.json"
        _write_initial(path, {
            "schema_version": 2, "timeframe": "4H", "updated": "2026-01-01T10:00:00Z",
            "timeframes": {
                "1H": {"schema_version": 2, "timeframe": "1H", "updated": "2026-01-01T10:00:00Z",
                       "symbols": {"w20": [_make_pat("pid-1h", STATUS_FORMING, timeframe="1H")]}},
            },
            "symbols": {"w20": [_make_pat("pid-4h", STATUS_FORMING, timeframe="4H")]},
        })
        pres_4h = _presentation("w20", [_make_pat("pid-4h", STATUS_CONFIRMED, timeframe="4H")])
        save_presentation({"4H": pres_4h})
        data = json.loads(path.read_text(encoding="utf-8"))
        assert data["timeframes"]["1H"]["symbols"]["w20"][0]["id"] == "pid-1h"
        assert data["symbols"]["w20"][0]["id"] == "pid-4h"
        assert data["symbols"]["w20"][0]["status"] == STATUS_CONFIRMED

    def test_historical_duplicates_merged(self, tmp_path):
        _redirect_paths(tmp_path)
        path = tmp_path / "classic_patterns.json"
        _write_initial(path, {
            "schema_version": 2, "timeframe": "4H", "updated": "2026-01-01T10:00:00Z",
            "timeframes": {}, "symbols": {
                "w20": [
                    _make_pat("pid-dup", STATUS_FORMING, price=100.0),
                    _make_pat("pid-dup", STATUS_CONFIRMED, price=101.0),
                ],
            },
        })
        pres = _presentation("w20", [_make_pat("pid-dup", STATUS_CONFIRMED, price=102.0)])
        save_presentation({"4H": pres})
        data = json.loads(path.read_text(encoding="utf-8"))
        recs = data["symbols"]["w20"]
        assert len(recs) == 1
        assert recs[0]["id"] == "pid-dup"
        assert recs[0]["status"] == STATUS_CONFIRMED
        assert recs[0]["price"] == 102.0

    def test_record_without_id_kept(self, tmp_path):
        _redirect_paths(tmp_path)
        path = tmp_path / "classic_patterns.json"
        no_id_rec = {"type": "double_top", "direction": "bearish", "status": STATUS_FORMING, "price": 99.0}
        _write_initial(path, {
            "schema_version": 2, "timeframe": "4H", "updated": "2026-01-01T10:00:00Z",
            "timeframes": {}, "symbols": {
                "w20": [_make_pat("pid-1", STATUS_FORMING), dict(no_id_rec)],
            },
        })
        pres = _presentation("w20", [_make_pat("pid-1", STATUS_CONFIRMED)])
        save_presentation({"4H": pres})
        data = json.loads(path.read_text(encoding="utf-8"))
        recs = data["symbols"]["w20"]
        assert len(recs) == 2
        assert any(r.get("id") is None and r.get("price") == 99.0 for r in recs)
        assert any(r.get("id") == "pid-1" and r["status"] == STATUS_CONFIRMED for r in recs)

    def test_empty_pats_does_not_remove_existing(self, tmp_path):
        _redirect_paths(tmp_path)
        path = tmp_path / "classic_patterns.json"
        _write_initial(path, {
            "schema_version": 2, "timeframe": "4H", "updated": "2026-01-01T10:00:00Z",
            "timeframes": {}, "symbols": {
                "w20": [_make_pat("pid-1", STATUS_FORMING), _make_pat("pid-2", STATUS_CONFIRMED)],
            },
        })
        pres = _presentation("w20", [])
        save_presentation({"4H": pres})
        data = json.loads(path.read_text(encoding="utf-8"))
        recs = data["symbols"]["w20"]
        assert len(recs) == 2
        ids = [r["id"] for r in recs]
        assert "pid-1" in ids
        assert "pid-2" in ids

    def test_duplicate_id_different_statuses_keeps_current(self, tmp_path):
        _redirect_paths(tmp_path)
        path = tmp_path / "classic_patterns.json"
        _write_initial(path, {
            "schema_version": 2, "timeframe": "4H", "updated": "2026-01-01T10:00:00Z",
            "timeframes": {}, "symbols": {
                "w20": [
                    _make_pat("pid-same", STATUS_FORMING, price=100.0),
                    _make_pat("pid-same", "WYBITA", price=101.0),
                ],
            },
        })
        pres = _presentation("w20", [_make_pat("pid-same", STATUS_CONFIRMED, price=102.0)])
        save_presentation({"4H": pres})
        data = json.loads(path.read_text(encoding="utf-8"))
        recs = data["symbols"]["w20"]
        assert len(recs) == 1
        assert recs[0]["id"] == "pid-same"
        assert recs[0]["status"] == STATUS_CONFIRMED
        assert recs[0]["price"] == 102.0

    def test_uses_atomic_write(self, tmp_path):
        _redirect_paths(tmp_path)
        path = tmp_path / "classic_patterns.json"
        assert not path.exists()
        pres = _presentation("w20", [_make_pat("pid-1", STATUS_FORMING)])
        with patch("analysis.classic_patterns._atomic_write") as mock_aw:
            save_presentation({"4H": pres})
            mock_aw.assert_called_once()
            args, _ = mock_aw.call_args
            assert args[0] == path
            assert isinstance(args[1], dict)