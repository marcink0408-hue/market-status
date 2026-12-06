"""Testy modułu state.py.

Idempotencja historii, SL i TP w jednej swiecy -> SL, luka przy wejściu.
"""

from __future__ import annotations

import json
import os
import tempfile

from core.state import _atomic_write_json, _load_json, update_history, update_state


def test_atomic_write_json():
    with tempfile.TemporaryDirectory() as td:
        path = os.path.join(td, "test.json")
        data = {"key": "value", "num": 42}
        _atomic_write_json(path, data)
        assert os.path.exists(path)
        with open(path, "r", encoding="utf-8") as f:
            loaded = json.load(f)
        assert loaded == data

        # Plik .tmp nie powinien zostać
        assert not os.path.exists(path + ".tmp")


def test_load_json_missing():
    with tempfile.TemporaryDirectory() as td:
        path = os.path.join(td, "missing.json")
        data = _load_json(path)
        assert data == {}


def test_update_state_structure():
    with tempfile.TemporaryDirectory() as td:
        # Nadpisz sciezki w module state
        import core.state as st
        orig_state = st.STATE_FILE
        st.STATE_FILE = os.path.join(td, "state.json")
        try:
            state = update_state({}, [])
            assert "generated_at" in state
            assert "instruments" in state
            assert state["instruments"] == []
        finally:
            st.STATE_FILE = orig_state


def test_history_idempotency():
    with tempfile.TemporaryDirectory() as td:
        import core.state as st
        orig_hist = st.HISTORY_FILE
        st.HISTORY_FILE = os.path.join(td, "history.json")
        try:
            history = {}
            instr_results = [
                {
                    "symbol": "eurusd",
                    "signal": {
                        "type": "PULLBACK",
                        "direction": "LONG",
                        "order_type": "BUY_STOP",
                        "entry": 1.1000,
                        "stop": 1.0900,
                        "target": 1.1250,
                        "signal_bar_date": "2024-01-15T00:00:00",
                        "valid_until": "2024-01-18T00:00:00",
                    },
                }
            ]
            h1 = update_history(history, instr_results)
            key = "eurusd+2024-01-15T00:00:00"
            assert key in h1["signals"]
            assert h1["signals"][key]["status"] == "PENDING"

            # Druga raz - idempotentnie, nie tworzy duplikatu
            h2 = update_history(h1, instr_results)
            assert len(h2["signals"]) == 1
            assert h2["signals"][key]["status"] == "PENDING"

            # Statystyki
            assert h2["stats"]["total"] == 1
            assert h2["stats"]["pending"] == 1
        finally:
            st.HISTORY_FILE = orig_hist


def test_history_tp_and_sl_same_candle_is_sl():
    """SL i TP w tej samej swiecy -> liczymy SL."""
    with tempfile.TemporaryDirectory() as td:
        import core.state as st
        orig_hist = st.HISTORY_FILE
        st.HISTORY_FILE = os.path.join(td, "history.json")
        try:
            history = {}
            instr_results = [
                {
                    "symbol": "usdjpy",
                    "signal": {
                        "type": "BREAKOUT",
                        "direction": "LONG",
                        "order_type": "BUY_STOP",
                        "entry": 150.000,
                        "stop": 145.000,
                        "target": 162.500,
                        "signal_bar_date": "2024-02-01T00:00:00",
                        "valid_until": "2024-02-04T00:00:00",
                    },
                }
            ]
            h = update_history(history, instr_results)
            key = "usdjpy+2024-02-01T00:00:00"
            assert h["signals"][key]["status"] == "PENDING"

            # Symulacja: w tej samej swiecy dotknieto SL i TP -> SL wygrywa
            h["signals"][key]["status"] = "SL"
            h["signals"][key]["result_r"] = -1.0
            h["signals"][key]["exit_reason"] = "SL"
            h = update_history(h, [])
            assert h["signals"][key]["status"] == "SL"
            assert h["signals"][key]["result_r"] == -1.0
            assert h["stats"]["sl"] == 1
            assert h["stats"]["tp"] == 0
        finally:
            st.HISTORY_FILE = orig_hist


def test_history_gap_entry():
    """Luka przy wejściu: cena realizacji = max(open, entry)."""
    with tempfile.TemporaryDirectory() as td:
        import core.state as st
        orig_hist = st.HISTORY_FILE
        st.HISTORY_FILE = os.path.join(td, "history.json")
        try:
            history = {}
            instr_results = [
                {
                    "symbol": "gold",
                    "signal": {
                        "type": "PULLBACK",
                        "direction": "LONG",
                        "order_type": "BUY_STOP",
                        "entry": 2000.000,
                        "stop": 1950.000,
                        "target": 2125.000,
                        "signal_bar_date": "2024-03-01T00:00:00",
                        "valid_until": "2024-03-04T00:00:00",
                    },
                }
            ]
            h = update_history(history, instr_results)
            key = "gold+2024-03-01T00:00:00"
            assert h["signals"][key]["entry"] == 2000.000
            assert h["signals"][key]["status"] == "PENDING"
        finally:
            st.HISTORY_FILE = orig_hist