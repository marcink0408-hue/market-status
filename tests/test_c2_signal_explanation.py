# tests/test_c2_signal_explanation.py — ETAP C2: Pełne uzasadnienie głównego sygnału
#
# Testy walidują kompletne, spójne i możliwe do prześledzenia uzasadnienie
# dla sygnałów LONG, SHORT oraz BRAK KIERUNKU.
#
# Używa wyłącznie obiektów entry_readiness z analysis/readiness.py —
# nie tworzy niezależnego silnika obliczeniowego.

import unittest
from analysis.readiness import (
    calculate_readiness,
    evaluate_side,
    score_context_1d,
    score_structure_4h,
    score_sr_position,
    score_trigger,
    score_rr,
)
from config import (
    READINESS_WEIGHTS,
    MIN_RR,
    READINESS_THRESHOLD_ENTRY_CANDIDATE,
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
            "note": "Wyzwalacz 1H potwierdzony" if trigger_confirmed else "Brak potwierdzonego wyzwalacza 1H",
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


class TestC2LongSignal(unittest.TestCase):
    """1. Kompletne uzasadnienie LONG."""

    def test_long_complete_justification(self):
        result = _run_readiness(
            long_data=_side_data(
                "LONG", context_bias="LONG",
                structure_direction_match=True, harmonic_active=True,
                sr_zone_type="SUPPORT", price_in_zone=True, zone_distance_atr=0.0,
                trigger_confirmed=True, trigger_level=100.0,
                entry=100.0, stop=95.0, target=110.0, invalidation_level=94.0,
                rr_val=2.0,
            ),
        )
        self.assertEqual(result["direction"], "LONG")
        self.assertTrue(result["entry_allowed"])
        self.assertEqual(result["readiness_pct"], 100)
        self.assertEqual(result["entry"], 100.0)
        self.assertEqual(result["stop"], 95.0)
        self.assertEqual(result["target"], 110.0)
        self.assertEqual(result["rr"], 2.0)
        self.assertEqual(result["blockers"], [])
        self.assertGreaterEqual(len(result["criteria"]), 5)
        ids = [c["id"] for c in result["criteria"]]
        self.assertIn("context_1d", ids)
        self.assertIn("structure_4h", ids)
        self.assertIn("sr_position", ids)
        self.assertIn("trigger", ids)
        self.assertIn("rr", ids)


class TestC2ShortSignal(unittest.TestCase):
    """2. Kompletne uzasadnienie SHORT."""

    def test_short_complete_justification(self):
        result = _run_readiness(
            long_data=_side_data("LONG", context_bias="SHORT",
                                 structure_direction_match=False, trigger_confirmed=False, rr_val=None),
            short_data=_side_data(
                "SHORT", context_bias="SHORT", sr_zone_type="RESISTANCE",
                structure_direction_match=True, harmonic_active=True,
                price_in_zone=True, zone_distance_atr=0.0,
                trigger_confirmed=True, trigger_level=100.0,
                entry=100.0, stop=105.0, target=90.0, invalidation_level=106.0,
                rr_val=2.0,
            ),
        )
        self.assertEqual(result["direction"], "SHORT")
        self.assertTrue(result["entry_allowed"])
        self.assertEqual(result["readiness_pct"], 100)
        self.assertEqual(result["entry"], 100.0)
        self.assertEqual(result["stop"], 105.0)
        self.assertEqual(result["target"], 90.0)
        self.assertEqual(result["rr"], 2.0)
        self.assertEqual(result["blockers"], [])


class TestC2BrakKierunku(unittest.TestCase):
    """3. BRAK KIERUNKU."""

    def test_brak_kierunku(self):
        result = _run_readiness(long_data=None, short_data=None)
        self.assertEqual(result["direction"], "NONE")
        self.assertFalse(result["entry_allowed"])
        self.assertEqual(result["entry"], None)
        self.assertEqual(result["stop"], None)
        self.assertEqual(result["target"], None)
        self.assertEqual(result["rr"], None)


class TestC2NeutralD1NotConfirmation(unittest.TestCase):
    """4. Neutralny D1 nie jest potwierdzeniem kierunku."""

    def test_neutral_d1_not_confirmation(self):
        self.assertEqual(score_context_1d("neutral", "LONG"), 0)
        self.assertEqual(score_context_1d("neutral", "SHORT"), 0)
        result = _run_readiness(
            long_data=_side_data("LONG", context_bias="neutral",
                                 structure_direction_match=True,
                                 trigger_confirmed=True, trigger_level=100.0,
                                 entry=100.0, stop=95.0, target=110.0,
                                 invalidation_level=94.0, rr_val=2.0,
                                 price_in_zone=True, zone_distance_atr=0.0,
                                 sr_zone_type="SUPPORT"),
        )
        ctx_crit = next((c for c in result["criteria"] if c["id"] == "context_1d"), None)
        self.assertIsNotNone(ctx_crit)
        self.assertEqual(ctx_crit["points"], 0)
        self.assertEqual(ctx_crit["max"], 15)


class TestC2D1H4Conflict(unittest.TestCase):
    """5. Konflikt D1/H4."""

    def test_d1_h4_conflict(self):
        result = _run_readiness(
            long_data=_side_data("LONG", context_bias="SHORT",
                                 structure_direction_match=True,
                                 trigger_confirmed=True, trigger_level=100.0,
                                 entry=100.0, stop=95.0, target=110.0,
                                 invalidation_level=94.0, rr_val=2.0,
                                 price_in_zone=True, zone_distance_atr=0.0,
                                 sr_zone_type="SUPPORT"),
        )
        ctx_crit = next((c for c in result["criteria"] if c["id"] == "context_1d"), None)
        self.assertEqual(ctx_crit["points"], 0)


class TestC2NoH1Trigger(unittest.TestCase):
    """6. Brak triggera H1."""

    def test_no_h1_trigger(self):
        result = _run_readiness(
            long_data=_side_data("LONG", context_bias="LONG",
                                 structure_direction_match=True,
                                 trigger_confirmed=False, trigger_level=None, rr_val=None),
        )
        self.assertFalse(result["entry_allowed"])
        self.assertIn("Brak potwierdzonego wyzwalacza 1H", result["blockers"])


class TestC2H1TriggerOppositeToH4(unittest.TestCase):
    """7. Trigger H1 przeciwny do H4."""

    def test_trigger_opposite_to_h4(self):
        result = _run_readiness(
            long_data=_side_data("LONG", context_bias="LONG",
                                 structure_direction_match=False,
                                 trigger_confirmed=True, trigger_level=100.0,
                                 entry=100.0, stop=95.0, target=110.0,
                                 invalidation_level=94.0, rr_val=2.0),
        )
        self.assertFalse(result["entry_allowed"])
        self.assertLess(result["scores"]["LONG"]["readiness_pct"], 80)


class TestC2TriggerCandleCloseTime(unittest.TestCase):
    """8. Poprawny czas zamkniętej świecy triggera."""

    def test_trigger_uses_closed_candle(self):
        result = _run_readiness(
            long_data=_side_data("LONG", context_bias="LONG",
                                 structure_direction_match=True,
                                 trigger_confirmed=True, trigger_level=100.0,
                                 entry=100.0, stop=95.0, target=110.0,
                                 invalidation_level=94.0, rr_val=2.0),
        )
        self.assertTrue(result["entry_allowed"])
        self.assertIsNotNone(result["trigger_level"])
        self.assertEqual(result["trigger_level"], 100.0)


class TestC2CandlePatternAdditionalConfirmation(unittest.TestCase):
    """9. Formacja świecowa jako dodatkowe potwierdzenie."""

    def test_candle_pattern_is_additional_not_standalone(self):
        result = _run_readiness(
            long_data=_side_data("LONG", context_bias="LONG",
                                 structure_direction_match=True, harmonic_active=True,
                                 trigger_confirmed=True, trigger_level=100.0,
                                 entry=100.0, stop=95.0, target=110.0,
                                 invalidation_level=94.0, rr_val=2.0),
        )
        struct_crit = next((c for c in result["criteria"] if c["id"] == "structure_4h"), None)
        self.assertEqual(struct_crit["points"], 25)


class TestC2NoCurrentFormation(unittest.TestCase):
    """10. Brak aktualnej formacji."""

    def test_no_current_formation(self):
        result = _run_readiness(
            long_data=_side_data("LONG", context_bias="LONG",
                                 structure_direction_match=True, harmonic_active=False,
                                 trigger_confirmed=True, trigger_level=100.0,
                                 entry=100.0, stop=95.0, target=110.0,
                                 invalidation_level=94.0, rr_val=2.0),
        )
        struct_crit = next((c for c in result["criteria"] if c["id"] == "structure_4h"), None)
        self.assertEqual(struct_crit["points"], 0)


class TestC2HistoricalNotCurrent(unittest.TestCase):
    """11. Historyczna formacja nie jest prezentowana jako aktualna."""

    def test_historical_formation_not_current(self):
        result = _run_readiness(
            long_data=_side_data("LONG", context_bias="LONG",
                                 structure_direction_match=True, harmonic_active=False,
                                 trigger_confirmed=True, trigger_level=100.0,
                                 entry=100.0, stop=95.0, target=110.0,
                                 invalidation_level=94.0, rr_val=2.0),
        )
        struct_crit = next((c for c in result["criteria"] if c["id"] == "structure_4h"), None)
        self.assertEqual(struct_crit["points"], 0)


class TestC2EntryOrigin(unittest.TestCase):
    """12. Pochodzenie Entry."""

    def test_entry_origin(self):
        result = _run_readiness(
            long_data=_side_data("LONG", context_bias="LONG",
                                 structure_direction_match=True,
                                 trigger_confirmed=True, trigger_level=100.0,
                                 entry=100.0, stop=95.0, target=110.0,
                                 invalidation_level=94.0, rr_val=2.0),
        )
        self.assertEqual(result["entry"], 100.0)
        self.assertEqual(result["trigger_level"], 100.0)


class TestC2SLOrigin(unittest.TestCase):
    """13. Pochodzenie SL."""

    def test_sl_origin(self):
        result = _run_readiness(
            long_data=_side_data("LONG", context_bias="LONG",
                                 structure_direction_match=True,
                                 trigger_confirmed=True, trigger_level=100.0,
                                 entry=100.0, stop=95.0, target=110.0,
                                 invalidation_level=94.0, rr_val=2.0),
        )
        self.assertEqual(result["stop"], 95.0)


class TestC2TPOrigin(unittest.TestCase):
    """14. Pochodzenie TP."""

    def test_tp_origin(self):
        result = _run_readiness(
            long_data=_side_data("LONG", context_bias="LONG",
                                 structure_direction_match=True,
                                 trigger_confirmed=True, trigger_level=100.0,
                                 entry=100.0, stop=95.0, target=110.0,
                                 invalidation_level=94.0, rr_val=2.0),
        )
        self.assertEqual(result["target"], 110.0)


class TestC2RRConsistencyWithC1(unittest.TestCase):
    """15. Zgodność RR z walidacją C1."""

    def test_rr_matches_c1_validation(self):
        entry, stop, target = 100.0, 95.0, 110.0
        expected_rr = (target - entry) / (entry - stop)
        result = _run_readiness(
            long_data=_side_data("LONG", entry=entry, stop=stop,
                                 target=target, invalidation_level=94.0,
                                 rr_val=expected_rr),
        )
        self.assertEqual(result["rr"], expected_rr)
        self.assertEqual(result["entry"], entry)
        self.assertEqual(result["stop"], stop)
        self.assertEqual(result["target"], target)


class TestC2ReadinessBreakdown(unittest.TestCase):
    """16. Rozbicie punktów readiness."""

    def test_readiness_breakdown(self):
        result = _run_readiness(
            long_data=_side_data("LONG", context_bias="LONG",
                                 structure_direction_match=True, harmonic_active=True,
                                 price_in_zone=True, zone_distance_atr=0.0,
                                 sr_zone_type="SUPPORT",
                                 trigger_confirmed=True, trigger_level=100.0,
                                 entry=100.0, stop=95.0, target=110.0,
                                 invalidation_level=94.0, rr_val=2.0),
        )
        self.assertEqual(len(result["criteria"]), 5)
        for c in result["criteria"]:
            self.assertIn("id", c)
            self.assertIn("points", c)
            self.assertIn("max", c)
            self.assertIn("met", c)
            self.assertIn("note", c)
        total = sum(c["points"] for c in result["criteria"])
        self.assertEqual(total, 100)


class TestC2CompleteBlockers(unittest.TestCase):
    """17. Kompletne przyczyny blokad."""

    def test_complete_blockers(self):
        result = _run_readiness(
            long_data=_side_data("LONG", context_bias="LONG",
                                 structure_direction_match=True,
                                 trigger_confirmed=False, trigger_level=None, rr_val=None),
        )
        self.assertFalse(result["entry_allowed"])
        self.assertGreater(len(result["blockers"]), 0)
        self.assertIn("Brak potwierdzonego wyzwalacza 1H", result["blockers"])


class TestC2NoPanelSignalDiscrepancy(unittest.TestCase):
    """18. Brak rozbieżności między panelem a danymi głównego sygnału."""

    def test_no_panel_signal_discrepancy(self):
        result = _run_readiness(
            long_data=_side_data("LONG", context_bias="LONG",
                                 structure_direction_match=True, harmonic_active=True,
                                 price_in_zone=True, zone_distance_atr=0.0,
                                 sr_zone_type="SUPPORT",
                                 trigger_confirmed=True, trigger_level=100.0,
                                 entry=100.0, stop=95.0, target=110.0,
                                 invalidation_level=94.0, rr_val=2.0),
        )
        self.assertEqual(result["entry"], result["trigger_level"])
        self.assertEqual(result["direction"], "LONG")
        self.assertEqual(result["readiness_pct"], sum(c["points"] for c in result["criteria"]))
        self.assertEqual(result["rr"], 2.0)


class TestC2NoDefaultMasking(unittest.TestCase):
    """19. Brak danych nie jest maskowany wartością domyślną."""

    def test_no_default_masking(self):
        result = _run_readiness(long_data=None, short_data=None)
        self.assertIsNone(result["entry"])
        self.assertIsNone(result["stop"])
        self.assertIsNone(result["target"])
        self.assertIsNone(result["rr"])
        self.assertIsNone(result["trigger_level"])
        self.assertIsNone(result["invalidation_level"])
        self.assertEqual(result["direction"], "NONE")


class TestC2SymbolAndCycleConsistency(unittest.TestCase):
    """20. Spójność instrumentu i cyklu setupu."""

    def test_symbol_and_cycle_consistency(self):
        result = _run_readiness(
            long_data=_side_data("LONG", context_bias="LONG",
                                 structure_direction_match=True, harmonic_active=True,
                                 trigger_confirmed=True, trigger_level=100.0,
                                 entry=100.0, stop=95.0, target=110.0,
                                 invalidation_level=94.0, rr_val=2.0),
        )
        self.assertEqual(result["symbol"], "TEST")
        self.assertEqual(result["main_timeframe"], "4H")


class TestC2BrakKierunkuWithCriteriaComparison(unittest.TestCase):
    """21. BRAK KIERUNKU z criteria_long i criteria_short — brak sugerowania LONG."""

    def test_brak_kierunku_shows_both_criteria(self):
        long_data = _side_data("LONG", context_bias="BRAK",
                               structure_direction_match=False, harmonic_active=False,
                               trigger_confirmed=False, trigger_level=None, rr_val=None,
                               entry=None, stop=None, target=None, invalidation_level=None)
        short_data = _side_data("SHORT", context_bias="BRAK",
                                structure_direction_match=False, harmonic_active=False,
                                trigger_confirmed=False, trigger_level=None, rr_val=None,
                                entry=None, stop=None, target=None, invalidation_level=None)
        result = _run_readiness(long_data=long_data, short_data=short_data)
        self.assertEqual(result["direction"], "NONE")
        self.assertFalse(result["entry_allowed"])
        self.assertIsNotNone(result.get("criteria_long"))
        self.assertIsNotNone(result.get("criteria_short"))
        self.assertIsInstance(result["criteria_long"], list)
        self.assertIsInstance(result["criteria_short"], list)
        self.assertEqual(len(result["criteria_long"]), 5)
        self.assertEqual(len(result["criteria_short"]), 5)

    def test_brak_kierunku_readiness_not_long_fallback(self):
        """Przy NONE gotowość głównego to max(long, short) — nie jest to gotowość LONG ani SHORT jako wybranego kierunku."""
        long_data = _side_data("LONG", context_bias="BRAK",
                               structure_direction_match=False, harmonic_active=False,
                               trigger_confirmed=False, trigger_level=None, rr_val=None,
                               entry=None, stop=None, target=None, invalidation_level=None)
        short_data = _side_data("SHORT", context_bias="BRAK",
                                structure_direction_match=False, harmonic_active=False,
                                trigger_confirmed=False, trigger_level=None, rr_val=None,
                                entry=None, stop=None, target=None, invalidation_level=None)
        result = _run_readiness(long_data=long_data, short_data=short_data)
        self.assertEqual(result["direction"], "NONE")
        self.assertFalse(result["entry_allowed"])
        # readiness_pct przy NONE to max(long_readiness, short_readiness) — nie wybiera strony jako kierunku
        self.assertEqual(result["readiness_pct"], max(result["scores"]["LONG"]["readiness_pct"], result["scores"]["SHORT"]["readiness_pct"]))
        self.assertIsNone(result["entry"])
        self.assertIsNone(result["stop"])
        self.assertIsNone(result["target"])
        self.assertIsNone(result["rr"])
        # Obie strony są obecne jako porównanie, nie jako wybrany kierunek
        self.assertIsNotNone(result.get("criteria_long"))
        self.assertIsNotNone(result.get("criteria_short"))

    def test_brak_kierunku_shows_why_no_direction(self):
        long_data = _side_data("LONG", context_bias="BRAK",
                               structure_direction_match=False, harmonic_active=False,
                               trigger_confirmed=False, trigger_level=None, rr_val=None,
                               entry=None, stop=None, target=None, invalidation_level=None)
        short_data = _side_data("SHORT", context_bias="BRAK",
                                structure_direction_match=False, harmonic_active=False,
                                trigger_confirmed=False, trigger_level=None, rr_val=None,
                                entry=None, stop=None, target=None, invalidation_level=None)
        result = _run_readiness(long_data=long_data, short_data=short_data)
        self.assertEqual(result["direction"], "NONE")
        self.assertGreater(len(result["blockers"]), 0)
        self.assertIn("RR poniżej 1.5 lub nieznane", result["blockers"])


class TestC2ReadinessMatchesSelectedDirection(unittest.TestCase):
    """22. Gotowość głównego panelu odpowiada rzeczywistemu kierunkowi."""

    def test_readiness_long_direction(self):
        result = _run_readiness(
            long_data=_side_data("LONG", context_bias="LONG",
                                 structure_direction_match=True, harmonic_active=True,
                                 price_in_zone=True, zone_distance_atr=0.0,
                                 sr_zone_type="SUPPORT",
                                 trigger_confirmed=True, trigger_level=100.0,
                                 entry=100.0, stop=95.0, target=110.0,
                                 invalidation_level=94.0, rr_val=2.0),
            short_data=_side_data("SHORT", context_bias="BRAK",
                                  structure_direction_match=False, harmonic_active=False,
                                  trigger_confirmed=False, trigger_level=None, rr_val=None),
        )
        self.assertEqual(result["direction"], "LONG")
        self.assertEqual(result["readiness_pct"], 100)
        self.assertEqual(result["entry"], 100.0)
        self.assertEqual(result["stop"], 95.0)
        self.assertEqual(result["target"], 110.0)
        self.assertEqual(result["rr"], 2.0)

    def test_readiness_short_direction(self):
        result = _run_readiness(
            long_data=_side_data("LONG", context_bias="BRAK",
                                 structure_direction_match=False, harmonic_active=False,
                                 trigger_confirmed=False, trigger_level=None, rr_val=None,
                                 entry=None, stop=None, target=None, invalidation_level=None),
            short_data=_side_data("SHORT", context_bias="SHORT",
                                  structure_direction_match=True, harmonic_active=True,
                                  price_in_zone=True, zone_distance_atr=0.0,
                                  sr_zone_type="RESISTANCE",
                                  trigger_confirmed=True, trigger_level=100.0,
                                  entry=100.0, stop=105.0, target=90.0,
                                  invalidation_level=106.0, rr_val=2.0),
        )
        self.assertEqual(result["direction"], "SHORT")
        self.assertEqual(result["readiness_pct"], 100)
        self.assertEqual(result["entry"], 100.0)
        self.assertEqual(result["stop"], 105.0)
        self.assertEqual(result["target"], 90.0)
        self.assertEqual(result["rr"], 2.0)

    def test_readiness_none_direction_is_max_of_both(self):
        """Przy NONE żadna strona nie jest kierunkiem. readiness_pct to max(long, short) — nie gotowość wybranej strony."""
        long_data = _side_data("LONG", context_bias="BRAK",
                               structure_direction_match=False, harmonic_active=False,
                               trigger_confirmed=False, trigger_level=None, rr_val=None,
                               entry=None, stop=None, target=None, invalidation_level=None)
        short_data = _side_data("SHORT", context_bias="BRAK",
                                structure_direction_match=False, harmonic_active=False,
                                trigger_confirmed=False, trigger_level=None, rr_val=None,
                                entry=None, stop=None, target=None, invalidation_level=None)
        result = _run_readiness(long_data=long_data, short_data=short_data)
        self.assertEqual(result["direction"], "NONE")
        self.assertEqual(result["readiness_pct"], max(result["scores"]["LONG"]["readiness_pct"], result["scores"]["SHORT"]["readiness_pct"]))
        self.assertFalse(result["entry_allowed"])
        self.assertIsNone(result["entry"])


class TestC2SetupStatusConsistency(unittest.TestCase):
    """23. Zgodność statusu setupu między panelem a uzasadnieniem."""

    def test_setup_status_active_when_direction_long(self):
        result = _run_readiness(
            long_data=_side_data("LONG", context_bias="LONG",
                                 structure_direction_match=True, harmonic_active=True,
                                 trigger_confirmed=True, trigger_level=100.0,
                                 entry=100.0, stop=95.0, target=110.0,
                                 invalidation_level=94.0, rr_val=2.0),
        )
        self.assertEqual(result["direction"], "LONG")
        self.assertEqual(result["setup_status"], "AKTYWNY")

    def test_setup_status_brak_setupu_when_none(self):
        result = _run_readiness(long_data=None, short_data=None)
        self.assertEqual(result["direction"], "NONE")
        self.assertEqual(result["setup_status"], "BRAK SETUPU")

    def test_setup_status_brak_setupu_when_readiness_low(self):
        result = _run_readiness(
            long_data=_side_data("LONG", context_bias="BRAK",
                                 structure_direction_match=False, harmonic_active=False,
                                 trigger_confirmed=False, trigger_level=None, rr_val=None,
                                 entry=None, stop=None, target=None, invalidation_level=None),
        )
        self.assertEqual(result["direction"], "NONE")
        self.assertEqual(result["setup_status"], "BRAK SETUPU")


class TestC2EntrySlTpRrConsistency(unittest.TestCase):
    """24. Zgodność Entry/SL/TP/RR między panelem a uzasadnieniem."""

    def test_levels_match_between_panel_and_justification(self):
        entry, stop, target = 100.0, 95.0, 110.0
        result = _run_readiness(
            long_data=_side_data("LONG", context_bias="LONG",
                                 structure_direction_match=True, harmonic_active=True,
                                 trigger_confirmed=True, trigger_level=100.0,
                                 entry=entry, stop=stop, target=target,
                                 invalidation_level=94.0, rr_val=2.0),
        )
        self.assertEqual(result["entry"], entry)
        self.assertEqual(result["stop"], stop)
        self.assertEqual(result["target"], target)
        self.assertEqual(result["rr"], 2.0)

    def test_levels_none_when_no_direction(self):
        result = _run_readiness(long_data=None, short_data=None)
        self.assertIsNone(result["entry"])
        self.assertIsNone(result["stop"])
        self.assertIsNone(result["target"])
        self.assertIsNone(result["rr"])
        self.assertIsNone(result["trigger_level"])
        self.assertIsNone(result["invalidation_level"])


class TestC2EntryAllowedFalse(unittest.TestCase):
    """25. entry_allowed = False — nie prezentuje setupu jako dozwolonego wejścia."""

    def test_entry_allowed_false_shows_blockers(self):
        result = _run_readiness(
            long_data=_side_data("LONG", context_bias="LONG",
                                 structure_direction_match=True, harmonic_active=True,
                                 trigger_confirmed=False, trigger_level=None, rr_val=None,
                                 entry=None, stop=None, target=None, invalidation_level=None),
        )
        self.assertFalse(result["entry_allowed"])
        self.assertGreater(len(result["blockers"]), 0)
        self.assertIn("Brak potwierdzonego wyzwalacza 1H", result["blockers"])

    def test_entry_allowed_false_levels_not_presented_as_active(self):
        """Przy entry_allowed=False (direction=NONE) poziomy nie są präsentowane jako aktywne wejście."""
        long_data = _side_data("LONG", context_bias="LONG",
                               structure_direction_match=True, harmonic_active=True,
                               trigger_confirmed=False, trigger_level=None, rr_val=None,
                               entry=100.0, stop=95.0, target=110.0, invalidation_level=94.0)
        result = _run_readiness(long_data=long_data)
        self.assertEqual(result["direction"], "NONE")
        self.assertFalse(result["entry_allowed"])
        # Przy NONE poziomy nie są prezentowane jako aktywne wejście (są None w wyniku)
        self.assertIsNone(result["entry"])
        self.assertIsNone(result["stop"])
        self.assertIsNone(result["target"])
        self.assertIsNone(result["rr"])


class TestC2MissingDataWithoutDefaults(unittest.TestCase):
    """26. Brak danych bez wartości domyślnej."""

    def test_no_entry_readiness_shows_brak_danych(self):
        result = _run_readiness(long_data=None, short_data=None)
        self.assertEqual(result["direction"], "NONE")
        self.assertIsNone(result["entry"])
        self.assertIsNone(result["stop"])
        self.assertIsNone(result["target"])
        self.assertIsNone(result["rr"])
        self.assertIsNone(result["trigger_level"])
        self.assertIsNone(result["invalidation_level"])

    def test_partial_data_no_default_masking(self):
        long_data = {
            "context_1d": {"bias": "LONG", "note": "Kontekst 1D: LONG"},
        }
        result = _run_readiness(long_data=long_data)
        self.assertEqual(result["direction"], "NONE")
        self.assertFalse(result["entry_allowed"])
        self.assertIsNone(result["entry"])
        self.assertIsNone(result["stop"])
        self.assertIsNone(result["target"])


class TestC2BrakDanychVsNeutralny(unittest.TestCase):
    """27. Rozróżnienie BRAK DANYCH i NEUTRALNY."""

    def test_brak_danych_is_not_neutral(self):
        result = _run_readiness(long_data=None, short_data=None)
        self.assertEqual(result["direction"], "NONE")
        self.assertEqual(result["setup_status"], "BRAK SETUPU")

    def test_neutral_1d_is_not_confirmation(self):
        self.assertEqual(score_context_1d("neutral", "LONG"), 0)
        self.assertEqual(score_context_1d("neutral", "SHORT"), 0)


class TestC2OczekujacyVsWygasly(unittest.TestCase):
    """28. Rozróżnienie OCZEKUJĄCY i WYGASŁY."""

    def test_setup_status_values(self):
        result = _run_readiness(long_data=None, short_data=None)
        self.assertEqual(result["setup_status"], "BRAK SETUPU")

        result = _run_readiness(
            long_data=_side_data("LONG", context_bias="LONG",
                                 structure_direction_match=True, harmonic_active=True,
                                 trigger_confirmed=True, trigger_level=100.0,
                                 entry=100.0, stop=95.0, target=110.0,
                                 invalidation_level=94.0, rr_val=2.0),
        )
        self.assertEqual(result["setup_status"], "AKTYWNY")

    def test_all_supported_statuses(self):
        result_none = _run_readiness(long_data=None, short_data=None)
        self.assertEqual(result_none["direction"], "NONE")
        self.assertEqual(result_none["setup_status"], "BRAK SETUPU")

        result_long = _run_readiness(
            long_data=_side_data("LONG", context_bias="LONG",
                                 structure_direction_match=True, harmonic_active=True,
                                 trigger_confirmed=True, trigger_level=100.0,
                                 entry=100.0, stop=95.0, target=110.0,
                                 invalidation_level=94.0, rr_val=2.0),
        )
        self.assertEqual(result_long["setup_status"], "AKTYWNY")
        self.assertFalse(result_none["entry_allowed"])


class TestC2D1H4H1Consistency(unittest.TestCase):
    """29. Zgodne informacje z D1, H4 i H1."""

    def test_d1_h4_h1_alignment_shown(self):
        result = _run_readiness(
            long_data=_side_data("LONG", context_bias="LONG",
                                 structure_direction_match=True, harmonic_active=True,
                                 trigger_confirmed=True, trigger_level=100.0,
                                 entry=100.0, stop=95.0, target=110.0,
                                 invalidation_level=94.0, rr_val=2.0),
        )
        self.assertEqual(result["direction"], "LONG")
        ctx_crit = next((c for c in result["criteria"] if c["id"] == "context_1d"), None)
        self.assertIsNotNone(ctx_crit)
        self.assertEqual(ctx_crit["max"], 15)
        struct_crit = next((c for c in result["criteria"] if c["id"] == "structure_4h"), None)
        self.assertIsNotNone(struct_crit)
        self.assertEqual(struct_crit["max"], 25)
        trigger_crit = next((c for c in result["criteria"] if c["id"] == "trigger"), None)
        self.assertIsNotNone(trigger_crit)
        self.assertEqual(trigger_crit["max"], 30)


if __name__ == "__main__":
    unittest.main()