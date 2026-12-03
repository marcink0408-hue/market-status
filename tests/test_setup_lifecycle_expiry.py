"""ETAP A1 — testy ważności setupu: 5 dni od momentu aktywacji.

Testy nie wymagają pandas/yfinance — ejercitują logikę wygasania bezpośrednio
oraz przez `update()` z sztucznymi (bez pandas) ramkami danych, więc można je
uruchomić w każdym środowisku z Pythonem stdlib.
"""
import os
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from analysis.setup_lifecycle import (
    STATE_PATH,
    SetupLifecycle,
    STATUS_AKTYWNY,
    STATUS_OCZEKUJĄCY,
    STATUS_POTWIERDZONY,
    STATUS_UNIEWAŻNIONY,
    STATUS_WYGASŁY,
)

SYMBOL = "TEST_EXPIRY"
_STATE_PATH = Path("/tmp/market_status_setup_lifecycle_expiry_state.json")


def _iso(when: datetime) -> str:
    return when.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _full_state(status: str, activated_at: str) -> dict:
    return {
        "symbol": SYMBOL,
        "setup_id": "s1",
        "direction": "LONG",
        "main_timeframe": "4H",
        "created_at": activated_at,
        "updated_at": activated_at,
        "trigger_level": 100.0,
        "invalidation_level": 90.0,
        "status": status,
        "conditions_met": [],
        "conditions_missing": [],
        "next_check_time": None,
        "expires_at": None,
        "activated_at": activated_at,
        "last_setup_bar_index": -1,
        "setup_confirmed_at": None,
        "status_history": [],
    }


class _FakeStamp:
    """Minimalna imitacja tz-aware pandas Timestamp dla potrzeb setup_lifecycle."""

    def __init__(self, value):
        if isinstance(value, datetime):
            self._dt = value
        else:
            self._dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))

    @property
    def tzinfo(self):
        return timezone.utc

    def tz_convert(self, tz):
        return self

    def tz_localize(self, tz):
        return self

    def __add__(self, delta):
        return _FakeStamp(self._dt + delta)

    def __gt__(self, other):
        if isinstance(other, _FakeStamp):
            return self._dt > other._dt
        return self._dt > other

    def strftime(self, fmt):
        return self._dt.strftime(fmt)


class _FakeDF:
    def __init__(self, isos):
        self.index = [_FakeStamp(iso) for iso in isos]

    def __len__(self):
        return len(self.index)

    @property
    def empty(self):
        return len(self.index) == 0


def _past_df(count=25, base="2026-06-01T00:00:00Z"):
    """Ramka z przeszłymi, zamkniętymi świecami 4H."""
    base_dt = datetime.fromisoformat(base.replace("Z", "+00:00"))
    isos = [(base_dt + timedelta(hours=4 * i)).strftime("%Y-%m-%dT%H:%M:%SZ") for i in range(count)]
    return _FakeDF(isos)


def _base_update(lifecycle, df, now_utc, direction="LONG", readiness_pct=40,
                 trigger_confirmed=False, blockers=None, invalidation_level=90.0,
                 entry=100.0, stop=95.0, target=110.0):
    if blockers is None:
        blockers = []
    return lifecycle.update(
        direction=direction, readiness_pct=readiness_pct,
        trigger_confirmed=trigger_confirmed, blockers=blockers,
        invalidation_level=invalidation_level, entry=entry, stop=stop, target=target,
        df_4h=df, current_bar_index=len(df) - 1, data_fresh=True, now_utc=now_utc,
    )


class SetupExpiryDirectTests(unittest.TestCase):
    """Wywołania bezpośrednie `_check_expiry` ze sterowanym czasem zegara."""

    def setUp(self):
        if os.path.exists(STATE_PATH):
            os.remove(STATE_PATH)
        if _STATE_PATH.exists():
            _STATE_PATH.unlink()

    def test_setup_aktywny_krocej_niz_5_dni_nie_wygasly(self):
        now = datetime.now(timezone.utc)
        lc = SetupLifecycle(SYMBOL, state_path=_STATE_PATH)
        lc.state = _full_state(STATUS_AKTYWNY, _iso(now - timedelta(days=4)))
        self.assertIsNone(lc._check_expiry(STATUS_AKTYWNY, now))
        self.assertTrue(lc.is_active_setup())

    def test_setup_dokladnie_5_dni_od_aktywacji_wygasly(self):
        now = datetime.now(timezone.utc)
        lc = SetupLifecycle(SYMBOL, state_path=_STATE_PATH)
        lc.state = _full_state(STATUS_OCZEKUJĄCY, _iso(now - timedelta(days=5)))
        reason = lc._check_expiry(STATUS_OCZEKUJĄCY, now)
        self.assertIsNotNone(reason)
        self.assertIn("5 dni", reason)
        self.assertEqual(reason, "Setup wygasł po 5 dniach od aktywacji")

    def test_setup_starszy_niz_5_dni_wygasly(self):
        now = datetime.now(timezone.utc)
        lc = SetupLifecycle(SYMBOL, state_path=_STATE_PATH)
        lc.state = _full_state(STATUS_POTWIERDZONY, _iso(now - timedelta(days=6)))
        reason = lc._check_expiry(STATUS_POTWIERDZONY, now)
        self.assertIsNotNone(reason)

    def test_setup_po_osiagnieciu_entry_nie_resetuje_czasu_aktywacji(self):
        now = datetime.now(timezone.utc)
        activated_at = _iso(now - timedelta(days=6))
        lc = SetupLifecycle(SYMBOL, state_path=_STATE_PATH)
        lc.state = _full_state(STATUS_AKTYWNY, activated_at)
        # Osiągnięcie Entry / potwierdzenie setupu nie może przesuwać activated_at.
        lc._set_status(STATUS_POTWIERDZONY, "Wyzwalacz potwierdzony (Entry)", activated_at)
        self.assertEqual(lc.state["activated_at"], activated_at)
        self.assertEqual(lc.state["setup_confirmed_at"], activated_at)
        reason = lc._check_expiry(STATUS_POTWIERDZONY, now)
        self.assertIsNotNone(reason)
        self.assertIn("5 dni", reason)

    def test_uniezważniony_setup_terminalny_nie_staje_sie_wygasly(self):
        now = datetime.now(timezone.utc)
        lc = SetupLifecycle(SYMBOL, state_path=_STATE_PATH)
        lc.state = _full_state(STATUS_UNIEWAŻNIONY, _iso(now - timedelta(days=6)))
        self.assertIsNone(lc._check_expiry(STATUS_UNIEWAŻNIONY, now))
        self.assertTrue(lc.is_terminal())
        self.assertFalse(lc.is_active_setup())


class SetupExpiryEndToEndTests(unittest.TestCase):
    """Pełny cykl przez `update()` z wstrzykniętym czasem zegara (bez pandas)."""

    def setUp(self):
        if os.path.exists(STATE_PATH):
            os.remove(STATE_PATH)
        if _STATE_PATH.exists():
            _STATE_PATH.unlink()

    def _now(self):
        # Czas zgodny z danymi testowymi (ostatnia świeca jest zamknięta).
        return datetime(2026, 6, 5, 10, 0, 0, tzinfo=timezone.utc)

    def test_setup_wygasa_po_6_dniach_od_aktywacji(self):
        lifecycle = SetupLifecycle(SYMBOL, state_path=_STATE_PATH)
        df = _past_df()
        now = self._now()
        r1 = _base_update(lifecycle, df, now, readiness_pct=40, trigger_confirmed=False)
        self.assertEqual(r1["status"], STATUS_AKTYWNY)
        self.assertEqual(r1["activated_at"], "2026-06-05T00:00:00Z")
        # Sześć dni po aktywacji — setup wygasa.
        r2 = _base_update(lifecycle, df, now + timedelta(days=6), direction=None)
        self.assertEqual(r2["status"], STATUS_WYGASŁY)
        self.assertIn("Setup wygasł po 5 dniach od aktywacji", r2["conditions_missing"][0])
        self.assertFalse(lifecycle.is_active_setup())

    def test_setup_nadal_aktywny_po_4_dniach(self):
        lifecycle = SetupLifecycle(SYMBOL, state_path=_STATE_PATH)
        df = _past_df()
        now = self._now()
        _base_update(lifecycle, df, now, readiness_pct=40, trigger_confirmed=False)
        r = _base_update(lifecycle, df, now + timedelta(days=4), direction=None)
        self.assertEqual(r["status"], STATUS_AKTYWNY)
        self.assertTrue(lifecycle.is_active_setup())

    def test_entry_nie_resetuje_okresu_waznosci(self):
        lifecycle = SetupLifecycle(SYMBOL, state_path=_STATE_PATH)
        df = _past_df()
        now = self._now()
        r1 = _base_update(lifecycle, df, now, readiness_pct=40, trigger_confirmed=False)
        self.assertEqual(r1["status"], STATUS_AKTYWNY)
        activated_at = r1["activated_at"]
        self.assertEqual(activated_at, "2026-06-05T00:00:00Z")
        # Osiągnięcie Entry (POTWIERDZONY) w tej samej sesji.
        r2 = _base_update(lifecycle, df, now, readiness_pct=85, trigger_confirmed=True)
        self.assertEqual(r2["status"], STATUS_POTWIERDZONY)
        self.assertEqual(r2["activated_at"], activated_at)  # bez resetu czasu
        self.assertEqual(r2["setup_confirmed_at"], "2026-06-05T00:00:00Z")
        # Sześć dni po oryginalnej aktywacji (nie po Entry) — wciąż wygasły.
        r3 = _base_update(lifecycle, df, now + timedelta(days=6), direction=None)
        self.assertEqual(r3["status"], STATUS_WYGASŁY)

    def test_setup_aktywowany_po_wygasnieciu_dostaje_nowy_okres(self):
        lifecycle = SetupLifecycle(SYMBOL, state_path=_STATE_PATH)
        now = self._now()  # 2026-06-05 10:00 UTC
        df1 = _past_df(25)  # ostatnia świeca 2026-06-05 00:00, zamknięta o 04:00
        _base_update(lifecycle, df1, now, readiness_pct=40, trigger_confirmed=False)
        self.assertEqual(lifecycle.state["status"], STATUS_AKTYWNY)
        self.assertEqual(lifecycle.state["activated_at"], "2026-06-05T00:00:00Z")
        # Wygaśnięcie po 6 dniach od aktywacji.
        _base_update(lifecycle, df1, now + timedelta(days=6), direction=None)  # 2026-06-11 10:00
        self.assertEqual(lifecycle.state["status"], STATUS_WYGASŁY)
        # Nowy setup wymaga nowszej zamkniętej świecy (reguła next_bar_allowed).
        df2 = _past_df(26)  # ostatnia świeca 2026-06-05 04:00, zamknięta o 08:00
        r = _base_update(lifecycle, df2, now + timedelta(days=6), readiness_pct=40, trigger_confirmed=False)  # 2026-06-11 10:00
        self.assertEqual(r["status"], STATUS_AKTYWNY)
        self.assertEqual(r["activated_at"], "2026-06-05T04:00:00Z")  # nowy okres ważności
        # Sześć dni po nowej aktywacji — ponownie wygasły.
        r2 = _base_update(lifecycle, df2, now + timedelta(days=12), direction=None)  # 2026-06-17 10:00
        self.assertEqual(r2["status"], STATUS_WYGASŁY)


if __name__ == "__main__":
    unittest.main()