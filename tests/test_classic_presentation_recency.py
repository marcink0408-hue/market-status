"""ETAP A1 — testy prezentacji formacji klasycznych (ostatnie 5 dni).

Wymagają pandas (środowisko testowe tego zadania go nie posiada — uruchamiać w
środowisku z pełnymi zależnościami projektu). Stan/historia (classic_patterns_state.json)
musi zostać nietknięta; ograniczona tylko prezentacja (classic_patterns.json).
"""
import unittest

import pandas as pd

from analysis.classic_patterns import (
    STATUS_EXPIRED,
    STATUS_FORMING,
    STATUS_INVALIDATED,
    update_patterns_for_symbol_tf,
)


def _frame(isos):
    index = pd.DatetimeIndex(pd.to_datetime(isos, utc=True))
    return pd.DataFrame(
        {"open": 100.0, "high": 101.0, "low": 99.0, "close": 100.0},
        index=index,
    )


def _pattern(created_at, status=STATUS_FORMING, pid="pid-1", time=None, ptype="double_top"):
    return {
        "id": pid,
        "symbol": "w20",
        "timeframe": "4H",
        "type": ptype,
        "subtype": "reversal",
        "direction": "bearish",
        "status": status,
        "created_at": created_at,
        "confirmed_at": None,
        "breakout_at": None,
        "retest_at": None,
        "invalidated_at": None,
        "expired_at": None,
        "pivots": [{"role": "A", "time": time or created_at, "price": 100.0, "bar": 0}],
        "trendlines": [],
        "boundary": {},
        "breakout_level": None,
        "retest_level": None,
        "measured_move": None,
        "atr_at_confirmation": None,
        "bars_since_last_update": 0,
        "report_count": 1,
    }


def _state(patterns):
    return {"symbols": {"w20": {"4H": {"patterns": patterns, "updated": None}}}}


class ClassicPresentationRecencyTests(unittest.TestCase):
    def test_formacje_starsze_niz_5_dni_ukrywane_z_prezentacji(self):
        reference = "2026-06-10T10:00:00Z"
        df = _frame([
            "2026-06-10T00:00:00Z",
            "2026-06-10T04:00:00Z",
            "2026-06-10T08:00:00Z",
        ])
        old = _pattern("2026-06-03T10:00:00Z", pid="old-1")          # 7 dni temu
        recent = _pattern("2026-06-09T10:00:00Z", pid="recent-1")    # 1 dzień temu
        boundary = _pattern("2026-06-05T10:00:00Z", pid="boundary-1")  # dokładnie 5 dni
        state = _state([old, recent, boundary])
        updated, presentation, state_out = update_patterns_for_symbol_tf(
            "w20", "4H", df, [], state, reference_time=reference
        )
        ids_state = [p["id"] for p in updated]
        ids_pres = [p["id"] for p in presentation["symbols"]["w20"]]
        # Stan/historia zachowuje wszystkie formacje (lifecycle i diagnostyka).
        self.assertIn("old-1", ids_state)
        self.assertIn("recent-1", ids_state)
        self.assertIn("boundary-1", ids_state)
        self.assertEqual(len(state_out["symbols"]["w20"]["4H"]["patterns"]), 3)
        # Prezentacja: tylko formacje z ostatnich 5 dni (granica włączona).
        self.assertNotIn("old-1", ids_pres)
        self.assertIn("recent-1", ids_pres)
        self.assertIn("boundary-1", ids_pres)

    def test_formacje_formujaca_sie_w_okresie_5_dni_zachowane(self):
        reference = "2026-06-10T10:00:00Z"
        df = _frame(["2026-06-10T00:00:00Z"])
        forming = _pattern("2026-06-09T08:00:00Z", pid="forming-1", status=STATUS_FORMING)
        state = _state([forming])
        _, presentation, _ = update_patterns_for_symbol_tf(
            "w20", "4H", df, [], state, reference_time=reference
        )
        ids = [p["id"] for p in presentation["symbols"]["w20"]]
        self.assertIn("forming-1", ids)  # FORMUJĄCA SIĘ nie jest ukrywana sama przez siebie

    def test_stara_formacja_unieważniona_też_nie_wchodzi_do_prezentacji(self):
        reference = "2026-06-10T10:00:00Z"
        df = _frame(["2026-06-10T00:00:00Z"])
        old_invalidated = _pattern(
            "2026-06-02T10:00:00Z", pid="old-inv", status=STATUS_INVALIDATED
        )
        state = _state([old_invalidated])
        _, presentation, _ = update_patterns_for_symbol_tf(
            "w20", "4H", df, [], state, reference_time=reference
        )
        self.assertEqual(presentation["symbols"]["w20"], [])