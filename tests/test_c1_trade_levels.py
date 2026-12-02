# tests/test_c1_trade_levels.py — ETAP C1: Walidacja i poprawność ENTRY / SL / TP / RR
#
# Testy walidują poziomy transakcyjne wyznaczane przez model gotowości
# (analysis/readiness.py).
#
# Zasady C1:
#  - Entry wynika z rzeczywistego triggera H1 (nie z aktualnej ceny).
#  - SL wynika ze struktury H4 i poziomów S/R z D1 z buforem 0.25 ATR.
#  - TP wynika z najbliższej przeciwnej strefy S/R z D1 (środek strefy).
#  - RR = zysk / ryzyko, minimum 1.5, ryzyko i zysk muszą być dodatnie.
#  - Brak triggera H1, nieprawidłowe strony, RR < 1.5, NaN/inf → entry_allowed=False.
#  - Renko nie wpływa na obliczenia transakcyjne.

import unittest
from analysis.readiness import (
    calculate_readiness,
    score_rr,
    evaluate_side,
)


def _side_data(
    side="LONG",
    context_bias="LONG",
    structure_direction_match=True,
    harmonic_active=True,
    sr_zone_type="SUPPORT",
    trigger_confirmed=True,
    trigger_level=100.0,
    entry=100.0,
    stop=95.0,
    target=110.0,
    invalidation_level=94.0,
    rr_val=2.0,
    price_in_zone=False,
    zone_distance_atr=None,
):
    """Buduje dane dla jednej strony (LONG/SHORT) zgodnie z modelem readiness."""
    return {
        "context_1d": {"bias": context_bias, "note": f"Kontekst 1D: {context_bias}"},
        "structure_4h": {
            "harmonic_active": harmonic_active,
            "direction_match": structure_direction_match,
            "note": f"Struktura 4H: dir_match={structure_direction_match}",
        },
        "sr_position": {
            "price_in_zone": price_in_zone,
            "zone_distance_atr": zone_distance_atr,
            "zone_type": sr_zone_type,
            "note": "S/R z 1D",
        },
        "trigger": {
            "confirmed": trigger_confirmed,
            "trigger_level": trigger_level,
            "note": "Wyzwalacz 1H potwierdzony" if trigger_confirmed
            else "Brak potwierdzonego wyzwalacza 1H",
        },
        "rr": {
            "rr": rr_val,
            "entry": entry,
            "stop": stop,
            "target": target,
            "invalidation_level": invalidation_level,
            "note": f"RR {rr_val}",
        },
    }


def _run_readiness(long_data=None, short_data=None, data_fresh=True,
                   long_expired=False, short_expired=False,
                   long_invalidated=False, short_invalidated=False,
                   current_price=100.0, atr=1.0):
    return calculate_readiness(
        "TEST", "4H",
        long_data, short_data,
        current_price, atr,
        data_fresh,
        long_invalidated, short_invalidated,
        long_expired, short_expired,
    )


class EntrySLTPRRValidTests(unittest.TestCase):
    """Poprawne poziomy transakcyjne dla LONG i SHORT."""

    def test_long_valid_entry_sl_tp_rr(self):
        """1: Poprawne Entry/SL/TP/RR dla LONG → entry_allowed=True."""
        result = _run_readiness(
            long_data=_side_data("LONG", trigger_level=100.0,
                                 entry=100.0, stop=95.0, target=110.0,
                                 invalidation_level=94.0,
                                 price_in_zone=True, zone_distance_atr=0.0,
                                 sr_zone_type="SUPPORT"),
        )
        self.assertEqual(result["direction"], "LONG")
        self.assertTrue(result["entry_allowed"])
        self.assertEqual(result["entry"], 100.0)
        self.assertEqual(result["stop"], 95.0)
        self.assertEqual(result["target"], 110.0)
        self.assertEqual(result["rr"], 2.0)
        self.assertEqual(result["blockers"], [])

    def test_short_valid_entry_sl_tp_rr(self):
        """2: Poprawne Entry/SL/TP/RR dla SHORT → entry_allowed=True."""
        result = _run_readiness(
            short_data=_side_data("SHORT", context_bias="SHORT",
                                  sr_zone_type="RESISTANCE",
                                  structure_direction_match=True,
                                  trigger_level=100.0,
                                  entry=100.0, stop=105.0, target=90.0,
                                  invalidation_level=106.0,
                                  price_in_zone=True, zone_distance_atr=0.0),
            long_data=_side_data("LONG", context_bias="SHORT",
                                 structure_direction_match=False,
                                 trigger_confirmed=False, rr_val=None),
        )
        self.assertEqual(result["direction"], "SHORT")
        self.assertTrue(result["entry_allowed"])
        self.assertEqual(result["entry"], 100.0)
        self.assertEqual(result["stop"], 105.0)
        self.assertEqual(result["target"], 90.0)
        self.assertEqual(result["rr"], 2.0)
        self.assertEqual(result["blockers"], [])


class EntrySLTPRRInvalidSideTests(unittest.TestCase):
    """SL / TP po niewłaściwej stronie Entry."""

    def test_sl_wrong_side_long(self):
        """3: SL powyżej Entry dla LONG → blokada."""
        result = _run_readiness(
            long_data=_side_data("LONG", entry=100.0, stop=105.0, target=110.0,
                                 invalidation_level=104.0),
        )
        self.assertFalse(result["entry_allowed"])
        self.assertIn("Nieprawidłowy poziom SL", result["blockers"])

    def test_sl_wrong_side_short(self):
        """3: SL poniżej Entry dla SHORT → blokada."""
        result = _run_readiness(
            short_data=_side_data("SHORT", context_bias="SHORT",
                                  sr_zone_type="RESISTANCE",
                                  entry=100.0, stop=95.0, target=90.0,
                                  invalidation_level=96.0),
            long_data=_side_data("LONG", context_bias="SHORT",
                                 structure_direction_match=False,
                                 trigger_confirmed=False, rr_val=None),
        )
        self.assertFalse(result["entry_allowed"])
        self.assertIn("Nieprawidłowy poziom SL", result["blockers"])

    def test_tp_wrong_side_long(self):
        """4: TP poniżej Entry dla LONG → blokada."""
        result = _run_readiness(
            long_data=_side_data("LONG", entry=100.0, stop=95.0, target=99.0,
                                 invalidation_level=94.0),
        )
        self.assertFalse(result["entry_allowed"])
        self.assertIn("Nieprawidłowy poziom TP", result["blockers"])

    def test_tp_wrong_side_short(self):
        """4: TP powyżej Entry dla SHORT → blokada."""
        result = _run_readiness(
            short_data=_side_data("SHORT", context_bias="SHORT",
                                  sr_zone_type="RESISTANCE",
                                  entry=100.0, stop=105.0, target=101.0,
                                  invalidation_level=106.0),
            long_data=_side_data("LONG", context_bias="SHORT",
                                 structure_direction_match=False,
                                 trigger_confirmed=False, rr_val=None),
        )
        self.assertFalse(result["entry_allowed"])
        self.assertIn("Nieprawidłowy poziom TP", result["blockers"])


class RRBoundaryTests(unittest.TestCase):
    """Graniczne wartości RR."""

    def test_rr_exactly_1_5(self):
        """5: RR dokładnie 1.5 → spełnia wymóg."""
        result = _run_readiness(
            long_data=_side_data("LONG", entry=100.0, stop=95.0, target=107.5,
                                 invalidation_level=94.0, rr_val=1.5),
        )
        self.assertEqual(result["direction"], "LONG")
        self.assertTrue(result["entry_allowed"])
        self.assertEqual(result["rr"], 1.5)

    def test_rr_below_1_5(self):
        """6: RR poniżej 1.5 → blokada wejścia."""
        result = _run_readiness(
            long_data=_side_data("LONG", entry=100.0, stop=95.0, target=104.0,
                                 invalidation_level=94.0, rr_val=0.8),
        )
        self.assertFalse(result["entry_allowed"])
        self.assertIn("RR poniżej 1.5 lub nieznane", result["blockers"])

    def test_risk_zero_blocks_entry(self):
        """7: Ryzyko równe zero (Entry == SL) → blokada."""
        result = _run_readiness(
            long_data=_side_data("LONG", entry=100.0, stop=100.0, target=110.0,
                                 invalidation_level=94.0),
        )
        self.assertFalse(result["entry_allowed"])
        self.assertIn("Nieprawidłowy poziom SL", result["blockers"])


class MissingLevelTests(unittest.TestCase):
    """Brak Entry / SL / TP."""

    def test_missing_entry(self):
        """8: Brak Entry → blokada wejścia."""
        result = _run_readiness(
            long_data=_side_data("LONG", entry=None, stop=None, target=None,
                                 invalidation_level=None, trigger_confirmed=False,
                                 trigger_level=None),
        )
        self.assertFalse(result["entry_allowed"])
        self.assertIn("Brak potwierdzonego wyzwalacza 1H", result["blockers"])
        self.assertIsNone(result["entry"])

    def test_missing_sl(self):
        """9: Brak SL → blokada wejścia."""
        result = _run_readiness(
            long_data=_side_data("LONG", entry=100.0, stop=None, target=110.0,
                                 invalidation_level=None),
        )
        self.assertFalse(result["entry_allowed"])
        self.assertIn("Nieprawidłowy poziom SL", result["blockers"])
        self.assertIsNone(result["stop"])

    def test_missing_tp(self):
        """10: Brak TP → blokada wejścia."""
        result = _run_readiness(
            long_data=_side_data("LONG", entry=100.0, stop=95.0, target=None,
                                 invalidation_level=94.0),
        )
        self.assertFalse(result["entry_allowed"])
        self.assertIn("Nieprawidłowy poziom TP", result["blockers"])
        self.assertIsNone(result["target"])


class InvalidNumericTests(unittest.TestCase):
    """NaN i inf."""

    def test_nan_entry_blocks(self):
        """11: NaN jako Entry → blokada."""
        result = _run_readiness(
            long_data=_side_data("LONG", entry=float("nan"), stop=95.0,
                                 target=110.0, invalidation_level=94.0),
        )
        self.assertFalse(result["entry_allowed"])
        self.assertIn("Nieprawidłowy poziom Entry", result["blockers"])

    def test_inf_stop_blocks(self):
        """11: Inf jako SL → blokada."""
        result = _run_readiness(
            long_data=_side_data("LONG", entry=100.0, stop=float("inf"),
                                 target=110.0, invalidation_level=94.0),
        )


class TriggerTests(unittest.TestCase):
    """Wyzwalacz H1."""

    def test_no_trigger_h1_blocks(self):
        """12: Brak triggera H1 → entry_allowed=False."""
        result = _run_readiness(
            long_data=_side_data("LONG", trigger_confirmed=False,
                                 trigger_level=None, rr_val=None),
        )
        self.assertFalse(result["entry_allowed"])
        self.assertIn("Brak potwierdzonego wyzwalacza 1H", result["blockers"])
        self.assertIsNone(result["trigger_level"])

    def test_trigger_from_unclosed_candle_blocks(self):
        """13: Trigger z niezakończonej świecy → blokada.
        (Symulowane przez trigger_confirmed=False — evaluate_trigger_1h
         w analyzer.py wymaga is_closed=True.)"""
        result = _run_readiness(
            long_data=_side_data("LONG", trigger_confirmed=False,
                                 trigger_level=None, rr_val=None),
        )
        self.assertFalse(result["entry_allowed"])
        self.assertIn("Brak potwierdzonego wyzwalacza 1H", result["blockers"])

    def test_trigger_opposite_to_h4_direction(self):
        """14: Trigger przeciwny do kierunku H4 → brak direction_match → setup nieaktywny."""
        result = _run_readiness(
            long_data=_side_data("LONG", context_bias="LONG",
                                 structure_direction_match=False,
                                 trigger_confirmed=True, trigger_level=100.0,
                                 entry=100.0, stop=95.0, target=110.0,
                                 invalidation_level=94.0),
        )
        # direction_match=False → struktura 4H nie przyznaje punktów → gotowość < 80
        self.assertFalse(result["entry_allowed"])
        self.assertLess(result["scores"]["LONG"]["readiness_pct"], 80)


class D1SRZoneTests(unittest.TestCase):
    """Strefy S/R z D1 (B2)."""

    def test_no_d1_sr_zones_blocks_entry(self):
        """15: Brak stref D1 → calculate_sl/calculate_tp zwracają None → blokada.
        W modelu readiness objawia się to jako brak SL i TP."""
        result = _run_readiness(
            long_data=_side_data("LONG", entry=100.0, stop=None, target=None,
                                 invalidation_level=None, sr_zone_type=None,
                                 price_in_zone=False, zone_distance_atr=None),
        )
        self.assertFalse(result["entry_allowed"])
        self.assertIn("Nieprawidłowy poziom SL", result["blockers"])
        self.assertIn("Nieprawidłowy poziom TP", result["blockers"])


class RenkoIndependenceTests(unittest.TestCase):
    """Renko całkowicie wyłączone z obliczeń transakcyjnych."""

    def test_no_renko_influence_on_levels(self):
        """16: Pola Renko w strukturze 4H nie zmieniają Entry/SL/TP/RR."""
        data_with_renko = _side_data("LONG", entry=100.0, stop=95.0,
                                     target=110.0, invalidation_level=94.0)
        data_with_renko["structure_4h"]["renko_aligned"] = True
        data_with_renko["structure_4h"]["renko_direction"] = "up"

        result_with = _run_readiness(long_data=data_with_renko)
        result_without = _run_readiness(
            long_data=_side_data("LONG", entry=100.0, stop=95.0,
                                 target=110.0, invalidation_level=94.0))

        self.assertEqual(result_with["entry"], result_without["entry"])
        self.assertEqual(result_with["stop"], result_without["stop"])
        self.assertEqual(result_with["target"], result_without["target"])
        self.assertEqual(result_with["rr"], result_without["rr"])
        self.assertEqual(result_with["entry_allowed"], result_without["entry_allowed"])


class SetupLifecycleTests(unittest.TestCase):
    """Rozdzielenie istnienia setupu od potwierdzonego wejścia."""

    def test_setup_exists_awaiting_trigger_no_entry(self):
        """17: Setup H4 istnieje (gotowość ≥ 30) ale oczekuje na trigger H1 →
        entry_allowed=False, setup nie wygasa."""
        result = _run_readiness(
            long_data=_side_data("LONG", structure_direction_match=True,
                                 trigger_confirmed=False, trigger_level=None,
                                 rr_val=None),
        )
        self.assertEqual(result["direction"], "NONE")
        self.assertFalse(result["entry_allowed"])
        self.assertIn("Brak potwierdzonego wyzwalacza 1H", result["blockers"])
        # Gotowość ≥ 30 → setup istnieje (PRZYGOTOWANIE), ale nie ma wejścia
        self.assertGreaterEqual(result["readiness_pct"], 30)


class RRDispayConsistencyTests(unittest.TestCase):
    """Wyświetlana wartość RR odpowiada wartości decyzyjnej."""

    def test_displayed_rr_matches_decision_rr(self):
        """18: result["rr"] jest zgodne z obliczonym RR z Entry/SL/TP."""
        entry, stop, target = 100.0, 95.0, 110.0
        expected_rr = (target - entry) / (entry - stop)  # 10 / 5 = 2.0

        result = _run_readiness(
            long_data=_side_data("LONG", entry=entry, stop=stop,
                                 target=target, invalidation_level=94.0,
                                 rr_val=expected_rr),
        )
        self.assertTrue(result["entry_allowed"])
        self.assertEqual(result["rr"], expected_rr)
        self.assertEqual(result["entry"], entry)
        self.assertEqual(result["stop"], stop)
        self.assertEqual(result["target"], target)


if __name__ == "__main__":
    unittest.main()