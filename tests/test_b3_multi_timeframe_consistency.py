# tests/test_b3_multi_timeframe_consistency.py — ETAP B3: Spójność D1 / H4 / H1
#
# Testy modelu decyzyjnego wielointerwałowego:
#   D1 — kontekst (kierunek rynku, S/R), nie generuje sygnału wejścia
#   H4 — główna struktura setupu (kierunek LONG/SHORT), poziomy S/R wyłącznie z D1
#   H1 — potwierdzenie i trigger (zamknięte świece, formacje świecowe)
#
# Uwaga: testy nie wymagają pandas — testują wyłącznie moduł analysis.readiness
# oraz obliczanie poziomów (SL/TP/RR) które nie zależą od pandas.
import unittest
from analysis.readiness import (
    score_context_1d,
    score_structure_4h,
    score_sr_position,
    score_trigger,
    score_rr,
    evaluate_side,
    calculate_readiness,
    readiness_stage_label,
    is_entry_allowed,
)
from config import (
    READINESS_WEIGHTS,
    READINESS_THRESHOLD_ENTRY_CANDIDATE,
    MIN_RR,
)


def _full_side_data(
    side="LONG",
    context_bias="LONG",
    structure_full=True,
    structure_direction_match=True,
    sr_in_zone=True,
    sr_zone_type="SUPPORT",
    trigger_confirmed=True,
    rr_val=2.0,
    entry=100.0,
    stop=95.0,
    target=110.0,
    invalidation_level=94.0,
):
    """Pełny zestaw danych dla jednej strony (LONG/SHORT)."""
    return {
        "context_1d": {"bias": context_bias, "note": f"Kontekst 1D: {context_bias}"},
        "structure_4h": {
            "harmonic_active": structure_full,
            "direction_match": structure_direction_match,
            "note": f"Struktura 4H: harmonic_active={structure_full}, dir_match={structure_direction_match}",
        },
        "sr_position": {
            "price_in_zone": sr_in_zone,
            "zone_distance_atr": 0.0,
            "zone_type": sr_zone_type,
            "note": "S/R z 1D",
        },
        "trigger": {"confirmed": trigger_confirmed, "trigger_level": entry if trigger_confirmed else None,
                    "note": "Wyzwalacz 1H potwierdzony" if trigger_confirmed
                    else "Brak potwierdzonego wyzwalacza 1H"},
        "rr": {"rr": rr_val, "entry": entry, "stop": stop, "target": target,
               "invalidation_level": invalidation_level, "note": f"RR {rr_val}"},
    }


class Context1DTests(unittest.TestCase):
    """D1 — kontekst: zgodność wzmacnia, brak sprzeczności nie jest potwierdzeniem."""

    def test_context_1d_aligned_long(self):
        self.assertEqual(score_context_1d("LONG", "LONG"), READINESS_WEIGHTS["context_1d"])

    def test_context_1d_aligned_short(self):
        self.assertEqual(score_context_1d("SHORT", "SHORT"), READINESS_WEIGHTS["context_1d"])

    def test_context_1d_conflict_long_vs_short(self):
        self.assertEqual(score_context_1d("SHORT", "LONG"), 0)
        self.assertEqual(score_context_1d("LONG", "SHORT"), 0)

    def test_context_1d_neutral_is_not_positive(self):
        self.assertEqual(score_context_1d("neutral", "LONG"), 0)
        self.assertEqual(score_context_1d("neutral", "SHORT"), 0)

    def test_context_1d_none_and_brak(self):
        self.assertEqual(score_context_1d(None, "LONG"), 0)
        self.assertEqual(score_context_1d("BRAK", "LONG"), 0)
        self.assertEqual(score_context_1d(None, "SHORT"), 0)
        self.assertEqual(score_context_1d("BRAK", "SHORT"), 0)


class Structure4HTests(unittest.TestCase):
    """H4 — struktura setupu: direction_match musi być zgodna ze stroną."""

    def test_structure_long_match(self):
        self.assertEqual(score_structure_4h(True, True), READINESS_WEIGHTS["structure_4h"])

    def test_structure_long_direction_mismatch(self):
        self.assertEqual(score_structure_4h(True, False), 0)

    def test_structure_no_harmonic(self):
        self.assertEqual(score_structure_4h(False, True), 0)


class MultiTimeframeReadinessTests(unittest.TestCase):
    """Pełny model gotowości z rozdzieleniem ról D1 / H4 / H1."""

    def _run_readiness(self, long_data=None, short_data=None, data_fresh=True,
                       long_expired=False, short_expired=False,
                       long_invalidated=False, short_invalidated=False):
        return calculate_readiness(
            "TEST", "4H",
            long_data, short_data,
            100.0, 1.0,
            data_fresh,
            long_invalidated, short_invalidated,
            long_expired, short_expired,
        )

    def test_d1_long_h4_long_h1_long_with_trigger(self):
        """D1 LONG + H4 LONG + H1 LONG z triggerem → gotowość 100, wejście dozwolone."""
        result = self._run_readiness(
            long_data=_full_side_data("LONG", context_bias="LONG",
                                      structure_direction_match=True,
                                      sr_zone_type="SUPPORT",
                                      trigger_confirmed=True, rr_val=2.0),
            short_data=_full_side_data("SHORT", context_bias="LONG",
                                       structure_direction_match=False,
                                       sr_zone_type="RESISTANCE",
                                       trigger_confirmed=False, rr_val=None),
        )
        self.assertEqual(result["direction"], "LONG")
        self.assertEqual(result["readiness_pct"], 100)
        self.assertTrue(result["entry_allowed"])
        self.assertEqual(result["blockers"], [])
        self.assertEqual(result["entry"], 100.0)
        self.assertEqual(result["stop"], 95.0)
        self.assertEqual(result["target"], 110.0)
        self.assertEqual(result["rr"], 2.0)

    def test_d1_short_h4_short_h1_short_with_trigger(self):
        """D1 SHORT + H4 SHORT + H1 SHORT z triggerem → gotowość 100, wejście dozwolone."""
        result = self._run_readiness(
            long_data=_full_side_data("LONG", context_bias="SHORT",
                                      structure_direction_match=False,
                                      sr_zone_type="SUPPORT",
                                      trigger_confirmed=False, rr_val=None),
            short_data=_full_side_data("SHORT", context_bias="SHORT",
                                       structure_direction_match=True,
                                       sr_zone_type="RESISTANCE",
                                       trigger_confirmed=True, rr_val=2.0,
                                       entry=100.0, stop=105.0, target=90.0,
                                       invalidation_level=106.0),
        )
        self.assertEqual(result["direction"], "SHORT")
        self.assertEqual(result["readiness_pct"], 100)
        self.assertTrue(result["entry_allowed"])
        self.assertEqual(result["blockers"], [])

    def test_d1_opposite_to_h4(self):
        """D1 przeciwny do H4: kontekst nie przyznaje punktów, gotowość obniżona."""
        result = self._run_readiness(
            long_data=_full_side_data("LONG", context_bias="SHORT",
                                      structure_direction_match=True,
                                      sr_zone_type="SUPPORT",
                                      trigger_confirmed=True, rr_val=2.0),
        )
        self.assertEqual(result["direction"], "LONG")
        ctx_crit = next(c for c in result["criteria"] if c["id"] == "context_1d")
        self.assertEqual(ctx_crit["points"], 0)
        self.assertFalse(ctx_crit["met"])
        self.assertLess(result["readiness_pct"], 100)

    def test_h1_opposite_to_h4_trigger_not_confirmed(self):
        """H1 sprzeciwia się kierunkowi H4: trigger nie jest potwierdzony → blokada wejścia."""
        result = self._run_readiness(
            long_data=_full_side_data("LONG", context_bias="LONG",
                                      structure_direction_match=True,
                                      sr_zone_type="SUPPORT",
                                      trigger_confirmed=False, rr_val=None),
        )
        self.assertEqual(result["direction"], "NONE")
        self.assertFalse(result["entry_allowed"])
        self.assertIn("Brak potwierdzonego wyzwalacza 1H", result["blockers"])

    def test_missing_d1_data(self):
        """Brak danych D1 → brak wiarygodnego kontekstu, gotowość obniżona."""
        result = self._run_readiness(
            long_data=_full_side_data("LONG", context_bias="BRAK",
                                      structure_direction_match=True,
                                      sr_zone_type="SUPPORT",
                                      trigger_confirmed=True, rr_val=2.0),
        )
        ctx_crit = next(c for c in result["criteria"] if c["id"] == "context_1d")
        self.assertEqual(ctx_crit["points"], 0)
        self.assertLess(result["readiness_pct"], 100)

    def test_missing_h4_data(self):
        """Brak danych H4 → brak setupu (brak struktury 4H)."""
        result = self._run_readiness(
            long_data=_full_side_data("LONG", context_bias="LONG",
                                      structure_direction_match=False,
                                      sr_zone_type="SUPPORT",
                                      trigger_confirmed=True, rr_val=2.0),
        )
        # Gdy brak kierunku (direction_match=False), struktura 4H nie przyznaje punktów.
        # Gotowość LONG: 15 (ctx) + 0 (struct) + 20 (SR) + 30 (trigger) + 10 (rr) = 75
        self.assertEqual(result["scores"]["LONG"]["readiness_pct"], 75)
        # Direction = NONE bo entry wymaga ≥ 80
        self.assertEqual(result["direction"], "NONE")
        self.assertFalse(result["entry_allowed"])

    def test_missing_h1_data(self):
        """Brak danych H1 → brak potwierdzonego wejścia."""
        result = self._run_readiness(
            long_data=_full_side_data("LONG", context_bias="LONG",
                                      structure_direction_match=True,
                                      sr_zone_type="SUPPORT",
                                      trigger_confirmed=False, rr_val=None),
        )
        self.assertFalse(result["entry_allowed"])
        self.assertIn("Brak potwierdzonego wyzwalacza 1H", result["blockers"])

    def test_missing_h1_trigger(self):
        """Brak triggera H1 → brak potwierdzonego wejścia (trigger niepotwierdzony)."""
        data = _full_side_data("LONG", context_bias="LONG",
                               structure_direction_match=True,
                               sr_zone_type="SUPPORT",
                               trigger_confirmed=False, rr_val=None)
        result = self._run_readiness(long_data=data)
        self.assertIsNone(result["trigger_level"])
        self.assertFalse(result["entry_allowed"])
        self.assertIn("Brak potwierdzonego wyzwalacza 1H", result["blockers"])

    def test_no_confirmation_on_closed_candle(self):
        """Brak potwierdzenia na zamkniętej świecy → trigger nieaktywny → blokada."""
        data = _full_side_data("LONG", context_bias="LONG",
                               structure_direction_match=True,
                               sr_zone_type="SUPPORT",
                               trigger_confirmed=False, rr_val=None)
        result = self._run_readiness(long_data=data)
        self.assertFalse(result["entry_allowed"])
        self.assertIn("Brak potwierdzonego wyzwalacza 1H", result["blockers"])

    def test_no_forced_direction(self):
        """Brak wymuszania kierunku: gdy warunki nie są spełnione → kierunek NONE."""
        result = self._run_readiness(long_data=None, short_data=None)
        self.assertEqual(result["direction"], "NONE")
        self.assertFalse(result["entry_allowed"])

    def test_setup_exists_but_entry_not_confirmed(self):
        """Rozdzielenie istniejącego setupu od potwierdzonego wejścia:
        setup może istnieć (gotowość ≥ 30) ale oczekiwać na trigger H1 (entry_allowed=False)."""
        result = self._run_readiness(
            long_data=_full_side_data("LONG", context_bias="LONG",
                                      structure_direction_match=True,
                                      sr_zone_type="SUPPORT",
                                      trigger_confirmed=False, rr_val=None),
        )
        self.assertEqual(result["readiness_pct"], 60)
        self.assertEqual(result["stage"], "PRZYGOTOWANIE")
        self.assertFalse(result["entry_allowed"])
        self.assertIn("Brak potwierdzonego wyzwalacza 1H", result["blockers"])

    def test_rr_below_1_5_blocks_entry(self):
        """RR poniżej 1.5 → blokada wejścia."""
        result = self._run_readiness(
            long_data=_full_side_data("LONG", context_bias="LONG",
                                      structure_direction_match=True,
                                      sr_zone_type="SUPPORT",
                                      trigger_confirmed=True, rr_val=1.2,
                                      entry=100.0, stop=95.0, target=106.0),
        )
        self.assertFalse(result["entry_allowed"])
        self.assertIn("RR poniżej 1.5 lub nieznane", result["blockers"])

    def test_rr_exactly_1_5_passes(self):
        """RR dokładnie 1.5 → spełnia wymóg minimalny."""
        result = self._run_readiness(
            long_data=_full_side_data("LONG", context_bias="LONG",
                                      structure_direction_match=True,
                                      sr_zone_type="SUPPORT",
                                      trigger_confirmed=True, rr_val=1.5,
                                      entry=100.0, stop=95.0, target=107.5),
        )
        rr_crit = next(c for c in result["criteria"] if c["id"] == "rr")
        self.assertTrue(rr_crit["met"])

    def test_no_renko_influence(self):
        """Brak wpływu Renko: readiness nie przyjmuje żadnych danych Renko."""
        data_with_renko_field = _full_side_data("LONG", context_bias="LONG",
                                                 structure_direction_match=True,
                                                 sr_zone_type="SUPPORT",
                                                 trigger_confirmed=True, rr_val=2.0)
        data_with_renko_field["structure_4h"]["renko_aligned"] = True
        data_with_renko_field["structure_4h"]["renko_direction"] = "up"

        result_with = self._run_readiness(long_data=data_with_renko_field)
        result_without = self._run_readiness(long_data=_full_side_data("LONG", context_bias="LONG",
                                                                        structure_direction_match=True,
                                                                        sr_zone_type="SUPPORT",
                                                                        trigger_confirmed=True, rr_val=2.0))

        self.assertEqual(result_with["readiness_pct"], result_without["readiness_pct"])
        self.assertEqual(result_with["direction"], result_without["direction"])
        self.assertEqual(result_with["entry_allowed"], result_without["entry_allowed"])

    def test_setup_status_active_when_readiness_ge_30(self):
        """setup_status = AKTYWNY gdy gotowość ≥ 30 i kierunek nie jest NONE."""
        result = self._run_readiness(
            long_data=_full_side_data("LONG", context_bias="LONG",
                                      structure_direction_match=True,
                                      sr_zone_type="SUPPORT",
                                      trigger_confirmed=True, rr_val=2.0),
        )
        self.assertEqual(result["readiness_pct"], 100)
        self.assertEqual(result["direction"], "LONG")
        self.assertEqual(result["setup_status"], "AKTYWNY")

    def test_setup_status_brak_setupu_when_direction_none(self):
        """setup_status = BRAK SETUPU gdy kierunek jest NONE (gotowość 30-79 bez wejścia)."""
        result = self._run_readiness(
            long_data=_full_side_data("LONG", context_bias="LONG",
                                      structure_direction_match=False,
                                      sr_zone_type="SUPPORT",
                                      trigger_confirmed=True, rr_val=2.0),
        )
        self.assertGreaterEqual(result["readiness_pct"], 30)
        self.assertEqual(result["direction"], "NONE")
        self.assertEqual(result["setup_status"], "BRAK SETUPU")

    def test_setup_status_brak_setupu_when_readiness_below_30(self):
        """setup_status = BRAK SETUPU gdy gotowość < 30."""
        result = self._run_readiness(
            long_data=_full_side_data("LONG", context_bias="BRAK",
                                      structure_direction_match=False,
                                      sr_zone_type=None,
                                      trigger_confirmed=False, rr_val=None),
        )
        self.assertLess(result["readiness_pct"], 30)
        self.assertEqual(result["setup_status"], "BRAK SETUPU")

    def test_entry_allowed_requires_no_blockers(self):
        """entry_allowed wymaga gotowości ≥ 80 i braku blokad."""
        result = self._run_readiness(
            long_data=_full_side_data("LONG", context_bias="LONG",
                                      structure_direction_match=True,
                                      sr_zone_type="SUPPORT",
                                      trigger_confirmed=True, rr_val=2.0),
        )
        self.assertTrue(result["entry_allowed"])
        self.assertEqual(result["blockers"], [])

    def test_entry_blocked_when_readiness_below_threshold(self):
        """Gotowość poniżej 80 → entry_allowed=False nawet bez blokad."""
        result = self._run_readiness(
            long_data=_full_side_data("LONG", context_bias="LONG",
                                      structure_direction_match=False,
                                      sr_zone_type="SUPPORT",
                                      trigger_confirmed=True, rr_val=2.0),
        )
        self.assertEqual(result["readiness_pct"], 75)
        self.assertFalse(result["entry_allowed"])

    def test_d1_conflict_blocks_high_readiness(self):
        """D1 w konflikcie z H4: nawet przy pełnych pozostałych danych, gotowość obniżona."""
        result = self._run_readiness(
            long_data=_full_side_data("LONG", context_bias="SHORT",
                                      structure_direction_match=True,
                                      sr_zone_type="SUPPORT",
                                      trigger_confirmed=True, rr_val=2.0),
        )
        self.assertEqual(result["readiness_pct"], 85)
        ctx_crit = next(c for c in result["criteria"] if c["id"] == "context_1d")
        self.assertEqual(ctx_crit["points"], 0)


class ReadinessScoringTests(unittest.TestCase):
    """Poszczególne kryteria gotowości."""

    def test_score_trigger_confirmed(self):
        self.assertEqual(score_trigger(True), READINESS_WEIGHTS["trigger"])
        self.assertEqual(score_trigger(False), 0)

    def test_score_rr_at_least_1_5(self):
        self.assertEqual(score_rr(1.5), READINESS_WEIGHTS["rr"])
        self.assertEqual(score_rr(2.0), READINESS_WEIGHTS["rr"])

    def test_score_rr_below_1_5(self):
        self.assertEqual(score_rr(1.4), 0)
        self.assertEqual(score_rr(1.0), 0)

    def test_score_rr_none(self):
        self.assertEqual(score_rr(None), 0)

    def test_score_sr_position_long_support(self):
        self.assertEqual(score_sr_position(True, 0.0, "LONG", "SUPPORT", 100.0, 1.0),
                         READINESS_WEIGHTS["sr_position"])

    def test_score_sr_position_short_resistance(self):
        self.assertEqual(score_sr_position(True, 0.0, "SHORT", "RESISTANCE", 100.0, 1.0),
                         READINESS_WEIGHTS["sr_position"])

    def test_score_sr_position_wrong_zone(self):
        self.assertEqual(score_sr_position(True, 0.0, "LONG", "RESISTANCE", 100.0, 1.0), 0)
        self.assertEqual(score_sr_position(True, 0.0, "SHORT", "SUPPORT", 100.0, 1.0), 0)


class EntryAllowedTests(unittest.TestCase):
    """is_entry_allowed — graniczne przypadki."""

    def test_entry_allowed_high_no_blockers(self):
        self.assertTrue(is_entry_allowed(85, []))

    def test_entry_allowed_below_threshold(self):
        self.assertFalse(is_entry_allowed(79, []))

    def test_entry_allowed_with_blockers(self):
        self.assertFalse(is_entry_allowed(90, ["Brak potwierdzonego wyzwalacza 1H"]))

    def test_entry_allowed_none(self):
        self.assertFalse(is_entry_allowed(None, []))


class ReadinessStageTests(unittest.TestCase):
    """Etyapy gotowości."""

    def test_stage_brak_kierunku(self):
        self.assertEqual(readiness_stage_label(0), "BRAK KIERUNKU")
        self.assertEqual(readiness_stage_label(29), "BRAK KIERUNKU")

    def test_stage_obserwuj(self):
        self.assertEqual(readiness_stage_label(30), "OBSERWUJ")
        self.assertEqual(readiness_stage_label(54), "OBSERWUJ")

    def test_stage_przygotowanie(self):
        self.assertEqual(readiness_stage_label(55), "PRZYGOTOWANIE")
        self.assertEqual(readiness_stage_label(79), "PRZYGOTOWANIE")

    def test_stage_kandydat(self):
        self.assertEqual(readiness_stage_label(80), "KANDYDAT DO WEJŚCIA")
        self.assertEqual(readiness_stage_label(100), "KANDYDAT DO WEJŚCIA")

    def test_stage_none(self):
        self.assertEqual(readiness_stage_label(None), "BRAK DANYCH")


if __name__ == "__main__":
    unittest.main()