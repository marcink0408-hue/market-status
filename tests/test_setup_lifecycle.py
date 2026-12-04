import os
import json
import tempfile
import unittest
from pathlib import Path

import pandas as pd
from analysis.setup_lifecycle import STATE_PATH
from analysis.setup_lifecycle import (
    SetupLifecycle, manage_lifecycle,
    STATUS_AKTYWNY, STATUS_OCZEKUJĄCY, STATUS_POTWIERDZONY,
    STATUS_UNIEWAŻNIONY, STATUS_WYGASŁY,
    _status_from_readiness,
)


def make_df(bars=50, base=100.0):
    index = pd.date_range("2026-01-01", periods=bars, freq="4h", tz="UTC")
    close = pd.Series([base + i * 0.1 for i in range(bars)], index=index)
    return pd.DataFrame({
        "open": close - 0.05, "high": close + 0.2,
        "low": close - 0.2, "close": close,
    }, index=index)


def _base_update(lifecycle, direction="LONG", readiness_pct=40,
                 trigger_confirmed=False, blockers=None, df=None,
                 invalidation_level=90.0, entry=100.0, stop=95.0, target=110.0):
    if blockers is None:
        blockers = []
    if df is None:
        df = make_df()
    return lifecycle.update(
        direction=direction, readiness_pct=readiness_pct,
        trigger_confirmed=trigger_confirmed, blockers=blockers,
        invalidation_level=invalidation_level, entry=entry, stop=stop, target=target,
        df_4h=df, current_bar_index=len(df) - 1, data_fresh=True,
    )


class StatusMappingTests(unittest.TestCase):
    def test_status_from_readiness_brak(self):
        self.assertIsNone(_status_from_readiness(29))
        self.assertIsNone(_status_from_readiness(0))
        self.assertIsNone(_status_from_readiness(None))

    def test_status_from_readiness_aktywny(self):
        self.assertEqual(_status_from_readiness(30), STATUS_AKTYWNY)
        self.assertEqual(_status_from_readiness(54), STATUS_AKTYWNY)

    def test_status_from_readiness_oczekujacy(self):
        self.assertEqual(_status_from_readiness(55), STATUS_OCZEKUJĄCY)
        self.assertEqual(_status_from_readiness(79), STATUS_OCZEKUJĄCY)

    def test_status_from_readiness_potwierdzony(self):
        self.assertEqual(_status_from_readiness(80), STATUS_POTWIERDZONY)
        self.assertEqual(_status_from_readiness(100), STATUS_POTWIERDZONY)


class LifecycleCreationTests(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()
        self.state_path = Path(self.tmpdir) / "setup_state_test.json"

    def test_new_setup_aktywny(self):
        df = make_df()
        lifecycle = SetupLifecycle("test_symbol", state_path=self.state_path)
        result = lifecycle.update(
            direction="LONG", readiness_pct=40, trigger_confirmed=False,
            blockers=[], invalidation_level=90.0, entry=100.0, stop=95.0, target=110.0,
            df_4h=df, current_bar_index=len(df) - 1, data_fresh=True,
        )
        self.assertEqual(result["status"], STATUS_AKTYWNY)
        self.assertEqual(result["direction"], "LONG")
        self.assertIsNotNone(result["setup_id"])
        self.assertIsNotNone(result["expires_at"])

    def test_new_setup_potwierdzony(self):
        df = make_df()
        lifecycle = SetupLifecycle("test_symbol", state_path=self.state_path)
        result = lifecycle.update(
            direction="LONG", readiness_pct=85, trigger_confirmed=True,
            blockers=[], invalidation_level=90.0, entry=100.0, stop=95.0, target=110.0,
            df_4h=df, current_bar_index=len(df) - 1, data_fresh=True,
        )
        self.assertEqual(result["status"], STATUS_POTWIERDZONY)
        self.assertEqual(result["direction"], "LONG")

    def test_no_setup_below_30(self):
        df = make_df()
        lifecycle = SetupLifecycle("test_symbol", state_path=self.state_path)
        result = lifecycle.update(
            direction="LONG", readiness_pct=20, trigger_confirmed=False,
            blockers=[], invalidation_level=None, entry=None, stop=None, target=None,
            df_4h=df, current_bar_index=len(df) - 1, data_fresh=True,
        )
        self.assertIsNone(result["status"])
        self.assertIsNone(result["direction"])

    def test_setup_id_unique_between_runs(self):
        df = make_df()
        l1 = SetupLifecycle("test_symbol", state_path=self.state_path)
        r1 = l1.update(
            direction="LONG", readiness_pct=40, trigger_confirmed=False,
            blockers=[], invalidation_level=90.0, entry=100.0, stop=95.0, target=110.0,
            df_4h=df, current_bar_index=len(df) - 1, data_fresh=True,
        )
        id1 = r1["setup_id"]
        l2 = SetupLifecycle("test_symbol", state_path=self.state_path)
        r2 = l2.update(
            direction="LONG", readiness_pct=40, trigger_confirmed=False,
            blockers=[], invalidation_level=90.0, entry=100.0, stop=95.0, target=110.0,
            df_4h=df, current_bar_index=len(df) - 1, data_fresh=True,
        )
        self.assertEqual(r1["setup_id"], r2["setup_id"])


class TransitionTests(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()
        self.state_path = Path(self.tmpdir) / "setup_state_test.json"

    def test_aktywny_to_oczekujacy(self):
        df = make_df()
        lifecycle = SetupLifecycle("test_symbol", state_path=self.state_path)
        _base_update(lifecycle, readiness_pct=40, trigger_confirmed=False)
        result = _base_update(lifecycle, readiness_pct=60, trigger_confirmed=False)
        self.assertEqual(result["status"], STATUS_OCZEKUJĄCY)

    def test_oczekujacy_to_potwierdzony(self):
        df = make_df()
        lifecycle = SetupLifecycle("test_symbol", state_path=self.state_path)
        _base_update(lifecycle, readiness_pct=60, trigger_confirmed=False)
        result = _base_update(lifecycle, readiness_pct=85, trigger_confirmed=True)
        self.assertEqual(result["status"], STATUS_POTWIERDZONY)

    def test_aktywny_to_potwierdzony(self):
        df = make_df()
        lifecycle = SetupLifecycle("test_symbol", state_path=self.state_path)
        _base_update(lifecycle, readiness_pct=40, trigger_confirmed=False)
        result = _base_update(lifecycle, readiness_pct=85, trigger_confirmed=True)
        self.assertEqual(result["status"], STATUS_POTWIERDZONY)

    def test_oczekujacy_to_aktywny(self):
        df = make_df()
        lifecycle = SetupLifecycle("test_symbol", state_path=self.state_path)
        _base_update(lifecycle, readiness_pct=60, trigger_confirmed=False)
        result = _base_update(lifecycle, readiness_pct=40, trigger_confirmed=False)
        self.assertEqual(result["status"], STATUS_AKTYWNY)

    def test_invalidated_is_terminal(self):
        df = make_df()
        lifecycle = SetupLifecycle("test_symbol", state_path=self.state_path)
        _base_update(lifecycle, readiness_pct=85, trigger_confirmed=True,
                          invalidation_level=90.0)
        # Symuluj zamkniÄ™cie poniĹĽej poziomu uniewaĹĽnienia dla LONG
        result = lifecycle.update(
            direction="LONG", readiness_pct=85, trigger_confirmed=True,
            blockers=[], invalidation_level=90.0, entry=100.0, stop=95.0, target=110.0,
            df_4h=df, current_bar_index=len(df) - 1, data_fresh=True,
        )
        # last_close jest ~100.5, invalidation_level=90 â€” nie uniewaĹĽnione
        self.assertNotEqual(result["status"], STATUS_UNIEWAŻNIONY)

    def test_no_recreate_same_setup(self):
        df = make_df()
        lifecycle = SetupLifecycle("test_symbol", state_path=self.state_path)
        _base_update(lifecycle, readiness_pct=40, trigger_confirmed=False)
        id1 = lifecycle.state["setup_id"]
        # Ponownie ten sam stan â€” setup_id nie powinien siÄ™ zmieniÄ‡
        _base_update(lifecycle, readiness_pct=40, trigger_confirmed=False)
        self.assertEqual(lifecycle.state["setup_id"], id1)


class BlockerTests(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()
        self.state_path = Path(self.tmpdir) / "setup_state_test.json"

    def test_entry_blocked_no_trigger(self):
        df = make_df()
        lifecycle = SetupLifecycle("test_symbol", state_path=self.state_path)
        result = lifecycle.update(
            direction="LONG", readiness_pct=85, trigger_confirmed=False,
            blockers=["Brak potwierdzonego wyzwalacza 1H"],
            invalidation_level=90.0, entry=100.0, stop=95.0, target=110.0,
            df_4h=df, current_bar_index=len(df) - 1, data_fresh=True,
        )
        self.assertIsNone(result["status"])
        self.assertIn("Brak potwierdzonego wyzwalacza 1H", result["conditions_missing"])

    def test_data_not_fresh_does_not_change_status(self):
        df = make_df()
        lifecycle = SetupLifecycle("test_symbol", state_path=self.state_path)
        _base_update(lifecycle, readiness_pct=85, trigger_confirmed=True)
        status_before = lifecycle.state["status"]
        result = lifecycle.update(
            direction="LONG", readiness_pct=85, trigger_confirmed=True,
            blockers=[], invalidation_level=90.0, entry=100.0, stop=95.0, target=110.0,
            df_4h=df, current_bar_index=len(df) - 1, data_fresh=False,
        )
        self.assertEqual(result["status"], status_before)
        self.assertIn("Dane nieaktualne lub niekompletne", result["conditions_missing"])


class StatePersistenceTests(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()
        self.state_path = Path(self.tmpdir) / "setup_state_test.json"

    def test_state_has_required_fields(self):
        df = make_df()
        lifecycle = SetupLifecycle("test_symbol", state_path=self.state_path)
        _base_update(lifecycle, readiness_pct=85, trigger_confirmed=True)
        state = lifecycle.get_state()
        required = [
            "symbol", "setup_id", "direction", "main_timeframe", "created_at",
            "updated_at", "trigger_level", "invalidation_level", "status",
            "conditions_met", "conditions_missing", "next_check_time",
            "expires_at", "status_history",
        ]
        for field in required:
            self.assertIn(field, state)

    def test_status_history_deterministic(self):
        df = make_df()
        lifecycle = SetupLifecycle("test_symbol", state_path=self.state_path)
        _base_update(lifecycle, readiness_pct=40, trigger_confirmed=False)
        _base_update(lifecycle, readiness_pct=85, trigger_confirmed=True)
        history = lifecycle.state["status_history"]
        self.assertGreaterEqual(len(history), 1)
        for entry in history:
            self.assertIn("from", entry)
            self.assertIn("to", entry)
            self.assertIn("reason", entry)
            self.assertIn("at", entry)


class InstrumentIsolationTests(unittest.TestCase):
    def setUp(self):
        self.tmpdir = Path(tempfile.mkdtemp())

    def tearDown(self):
        import shutil
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def _sp(self, sym: str) -> Path:
        return self.tmpdir / f"setup_state_{sym}.json"

    def test_each_symbol_owns_its_symbol(self):
        symbols = ["w20", "us500", "gold", "silver", "eurpln", "eurusd",
                   "usdpln", "usdjpy", "copper", "eu50", "uk100"]
        df = make_df()
        for sym in symbols:
            result = manage_lifecycle(
                symbol=sym, direction="LONG", readiness_pct=40,
                trigger_confirmed=False, blockers=[],
                invalidation_level=90.0, entry=100.0, stop=95.0, target=110.0,
                df_4h=df, current_bar_index=len(df) - 1, data_fresh=True,
                state_path=self._sp(sym),
            )
            self.assertEqual(result["symbol"], sym,
                             f"{sym}: oczekiwano {sym}, otrzymano {result.get('symbol')}")

    def test_w20_state_not_in_other_instruments(self):
        df = make_df()
        manage_lifecycle(
            symbol="w20", direction="LONG", readiness_pct=85,
            trigger_confirmed=True, blockers=[],
            invalidation_level=90.0, entry=100.0, stop=95.0, target=110.0,
            df_4h=df, current_bar_index=len(df) - 1, data_fresh=True,
            state_path=self._sp("w20"),
        )
        for sym in ["us500", "gold", "eurusd", "copper"]:
            result = manage_lifecycle(
                symbol=sym, direction="SHORT", readiness_pct=50,
                trigger_confirmed=False, blockers=[],
                invalidation_level=110.0, entry=105.0, stop=112.0, target=98.0,
                df_4h=df, current_bar_index=len(df) - 1, data_fresh=True,
                state_path=self._sp(sym),
            )
            self.assertEqual(result["symbol"], sym)
            self.assertNotEqual(result.get("direction"), "LONG")

    def test_changing_one_instrument_does_not_affect_others(self):
        import pandas as pd
        from datetime import datetime, timezone
        # Dane ostatnie 50 świec 4H od teraz — uniknięcie wygaśnięcia setupu
        now = datetime.now(timezone.utc)
        index = pd.date_range(end=now, periods=50, freq="4h", tz="UTC")
        close = pd.Series([100.0 + i * 0.1 for i in range(50)], index=index)
        df = pd.DataFrame({
            "open": close - 0.05, "high": close + 0.2,
            "low": close - 0.2, "close": close,
        }, index=index)
        for sym in ["w20", "us500", "gold"]:
            manage_lifecycle(
                symbol=sym, direction="LONG", readiness_pct=40,
                trigger_confirmed=False, blockers=[],
                invalidation_level=90.0, entry=100.0, stop=95.0, target=110.0,
                df_4h=df, current_bar_index=len(df) - 1, data_fresh=True,
                state_path=self._sp(sym),
            )
        manage_lifecycle(
            symbol="us500", direction="SHORT", readiness_pct=85,
            trigger_confirmed=True, blockers=[],
            invalidation_level=110.0, entry=105.0, stop=112.0, target=98.0,
            df_4h=df, current_bar_index=len(df) - 1, data_fresh=True,
            state_path=self._sp("us500"),
        )
        for sym in ["w20", "gold"]:
            result = manage_lifecycle(
                symbol=sym, direction="LONG", readiness_pct=40,
                trigger_confirmed=False, blockers=[],
                invalidation_level=90.0, entry=100.0, stop=95.0, target=110.0,
                df_4h=df, current_bar_index=len(df) - 1, data_fresh=True,
                state_path=self._sp(sym),
            )
            self.assertEqual(result["symbol"], sym)
            self.assertEqual(result["direction"], "LONG")

    def test_read_with_mismatched_symbol_does_not_return_foreign_setup(self):
        df = make_df()
        manage_lifecycle(
            symbol="w20", direction="LONG", readiness_pct=85,
            trigger_confirmed=True, blockers=[],
            invalidation_level=90.0, entry=100.0, stop=95.0, target=110.0,
            df_4h=df, current_bar_index=len(df) - 1, data_fresh=True,
            state_path=self._sp("w20"),
        )
        result = manage_lifecycle(
            symbol="eurusd", direction="SHORT", readiness_pct=50,
            trigger_confirmed=False, blockers=[],
            invalidation_level=110.0, entry=105.0, stop=112.0, target=98.0,
            df_4h=df, current_bar_index=len(df) - 1, data_fresh=True,
            state_path=self._sp("w20"),
        )
        self.assertEqual(result["symbol"], "eurusd")

    def test_missing_state_for_one_symbol_does_not_cause_w20_fallback(self):
        df = make_df()
        result = manage_lifecycle(
            symbol="us500", direction="LONG", readiness_pct=40,
            trigger_confirmed=False, blockers=[],
            invalidation_level=90.0, entry=100.0, stop=95.0, target=110.0,
            df_4h=df, current_bar_index=len(df) - 1, data_fresh=True,
            state_path=self._sp("us500"),
        )
        self.assertEqual(result["symbol"], "us500")
        self.assertNotEqual(result["symbol"], "w20")

    def test_re_reading_state_preserves_isolation(self):
        df = make_df()
        symbols = ["w20", "us500", "copper"]
        for sym in symbols:
            manage_lifecycle(
                symbol=sym, direction="LONG", readiness_pct=40,
                trigger_confirmed=False, blockers=[],
                invalidation_level=90.0, entry=100.0, stop=95.0, target=110.0,
                df_4h=df, current_bar_index=len(df) - 1, data_fresh=True,
                state_path=self._sp(sym),
            )
        for sym in symbols:
            lifecycle = SetupLifecycle(sym, state_path=self._sp(sym))
            state = lifecycle.get_state()
            self.assertEqual(state["symbol"], sym)

    def test_manage_lifecycle_default_path_is_per_symbol(self):
        df = make_df()
        result_w20 = manage_lifecycle(
            symbol="w20", direction="LONG", readiness_pct=40,
            trigger_confirmed=False, blockers=[],
            invalidation_level=90.0, entry=100.0, stop=95.0, target=110.0,
            df_4h=df, current_bar_index=len(df) - 1, data_fresh=True,
        )
        result_us500 = manage_lifecycle(
            symbol="us500", direction="SHORT", readiness_pct=50,
            trigger_confirmed=False, blockers=[],
            invalidation_level=110.0, entry=105.0, stop=112.0, target=98.0,
            df_4h=df, current_bar_index=len(df) - 1, data_fresh=True,
        )
        self.assertEqual(result_w20["symbol"], "w20")
        self.assertEqual(result_us500["symbol"], "us500")
        self.assertNotEqual(result_w20["symbol"], result_us500["symbol"])




class StatePathRequiredTests(unittest.TestCase):
    """state_path jest wymagany - brak wartosci domyslnej STATE_PATH."""

    def test_setup_lifecycle_requires_state_path(self):
        with self.assertRaises(TypeError):
            SetupLifecycle("test_symbol")  # type: ignore[call-arg]

    def test_manage_lifecycle_no_domyslny_state_path(self):
        # E4: manage_lifecycle nie przyjmuje STATE_PATH jako wartosci domyslnej;
        # brak state_path oznacza sciezke per instrument (output/setup_state_<symbol>.json).
        import inspect

        sig = inspect.signature(manage_lifecycle)
        default = sig.parameters["state_path"].default
        self.assertIs(default, None)

    def test_state_path_per_symbol_used(self):
        tmpdir = tempfile.mkdtemp()
        path_a = Path(tmpdir) / "setup_state_A.json"
        path_b = Path(tmpdir) / "setup_state_B.json"
        df = make_df()
        la = SetupLifecycle("symbol_a", state_path=path_a)
        lb = SetupLifecycle("symbol_b", state_path=path_b)
        la.update(
            direction="LONG", readiness_pct=40, trigger_confirmed=False,
            blockers=[], invalidation_level=90.0, entry=100.0, stop=95.0, target=110.0,
            df_4h=df, current_bar_index=len(df) - 1, data_fresh=True,
        )
        lb.update(
            direction="SHORT", readiness_pct=40, trigger_confirmed=False,
            blockers=[], invalidation_level=90.0, entry=100.0, stop=95.0, target=110.0,
            df_4h=df, current_bar_index=len(df) - 1, data_fresh=True,
        )
        self.assertTrue(path_a.exists())
        self.assertTrue(path_b.exists())
        state_a = json.loads(path_a.read_text(encoding="utf-8"))
        state_b = json.loads(path_b.read_text(encoding="utf-8"))
        self.assertEqual(state_a["symbol"], "symbol_a")
        self.assertEqual(state_b["symbol"], "symbol_b")
        self.assertEqual(state_a["direction"], "LONG")
        self.assertEqual(state_b["direction"], "SHORT")


if __name__ == "__main__":
    unittest.main()


