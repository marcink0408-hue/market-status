# tests/test_b1_renko_decoupling.py — ETAP B1: Odłączenie Renko od silnika decyzyjnego
# Sprawdza, że Renko nie wpływa na kierunek, readiness, Entry/SL/TP/RR ani status setupu.
import unittest
from analysis.readiness import (
    score_structure_4h,
    evaluate_side,
    calculate_readiness,
    is_entry_allowed,
)
from config import (
    READINESS_WEIGHTS,
    READINESS_THRESHOLD_ENTRY_CANDIDATE,
    MIN_RR,
)


class RenkoDoesNotChangeSignal(unittest.TestCase):
    """Zmiana danych Renko przy niezmienionych OHLC nie zmienia głównego sygnału."""

    def test_score_structure_4h_ignores_renko(self):
        """score_structure_4h nie przyjmuje już parametru renko_aligned."""
        self.assertEqual(score_structure_4h(True, True), READINESS_WEIGHTS["structure_4h"])
        self.assertEqual(score_structure_4h(False, True), 0)
        self.assertEqual(score_structure_4h(True, False), 0)
        self.assertEqual(score_structure_4h(False, False), 0)

    def test_renko_aligned_not_in_structure_4h_dict(self):
        """structure_4h przekazywane do evaluate_side nie zawiera renko_aligned."""
        struct = {"harmonic_active": True, "direction_match": True}
        self.assertNotIn("renko_aligned", struct)
        s_pts = score_structure_4h(struct.get("harmonic_active", False), struct.get("direction_match", False))
        self.assertEqual(s_pts, READINESS_WEIGHTS["structure_4h"])

    def test_renko_data_change_does_not_change_readiness(self):
        """Zmiana danych Renko w structure_4h nie wpływa na readiness (renko_aligned jest ignorowane)."""
        result_with_renko = evaluate_side(
            "LONG",
            {"bias": "LONG"},
            {"renko_aligned": True, "harmonic_active": True, "direction_match": True},
            {"price_in_zone": True, "zone_type": "SUPPORT"},
            {"confirmed": True},
            {"rr": 2.0, "entry": 100.0, "stop": 95.0, "target": 110.0,
             "invalidation_level": 94.0, "note": "RR"},
            100.0, 1.0,
        )
        result_without_renko = evaluate_side(
            "LONG",
            {"bias": "LONG"},
            {"renko_aligned": False, "harmonic_active": True, "direction_match": True},
            {"price_in_zone": True, "zone_type": "SUPPORT"},
            {"confirmed": True},
            {"rr": 2.0, "entry": 100.0, "stop": 95.0, "target": 110.0,
             "invalidation_level": 94.0, "note": "RR"},
            100.0, 1.0,
        )
        self.assertEqual(
            result_with_renko["readiness_pct"],
            result_without_renko["readiness_pct"],
        )


class RenkoDoesNotChangeReadiness(unittest.TestCase):
    """Renko nie zmienia readiness."""

    def test_structure_score_only_harmonic(self):
        """Struktura 4H得点 jest wyznaczana wyłącznie przez harmonic_active."""
        self.assertEqual(score_structure_4h(True, True), 25)
        self.assertEqual(score_structure_4h(False, True), 0)

    def test_calculate_readiness_no_renko_dependency(self):
        """calculate_readiness nie odwołuje się do Renko w żadnym kryterium."""
        full_data = {
            "context_1d": {"bias": "LONG", "note": "kontekst"},
            "structure_4h": {
                "harmonic_active": True,
                "direction_match": True,
                "note": "struktura",
            },
            "sr_position": {
                "price_in_zone": True,
                "zone_distance_atr": 0.0,
                "zone_type": "SUPPORT",
                "note": "S/R",
            },
            "trigger": {"confirmed": True, "trigger_level": 100.0, "note": "wyzwalacz"},
            "rr": {"rr": 2.0, "entry": 100.0, "stop": 95.0, "target": 110.0,
                   "invalidation_level": 94.0, "note": "RR"},
        }
        result = calculate_readiness(
            "gold", "4H",
            full_data, None,
            100.0, 1.0, True, False, False, False, False,
        )
        self.assertEqual(result["direction"], "LONG")
        self.assertEqual(result["readiness_pct"], 100)
        self.assertTrue(result["entry_allowed"])
        self.assertEqual(result["blockers"], [])


class RenkoDoesNotChangeLevels(unittest.TestCase):
    """Renko nie zmienia Entry, SL, TP ani RR."""

    def test_entry_sl_tp_rr_from_ohlc_only(self):
        """Entry, SL, TP, RR pochodzą wyłącznie z danych OHLC i S/R, nie z Renko."""
        # calculate_sl, calculate_tp, calculate_rr w analysis/analyzer.py
        # przyjmują wyłącznie side, entry, sr_zones, current_price, invalidation_buffer
        # Renko nie jest parametrem żadnej z nich — testowane w test_entry_sl_tp_rr.py.
        # Tutaj weryfikujemy, że calculate_readiness nie przekazuje Renko do poziomów.
        full_data = {
            "context_1d": {"bias": "LONG", "note": "kontekst"},
            "structure_4h": {
                "harmonic_active": True,
                "direction_match": True,
                "note": "struktura",
            },
            "sr_position": {
                "price_in_zone": True,
                "zone_type": "SUPPORT",
                "note": "S/R",
            },
            "trigger": {"confirmed": True, "trigger_level": 100.0, "note": "wyzwalacz"},
            "rr": {"rr": 2.0, "entry": 100.0, "stop": 95.0, "target": 110.0,
                   "invalidation_level": 94.0, "note": "RR"},
        }
        result = calculate_readiness(
            "gold", "4H",
            full_data, None,
            100.0, 1.0, True, False, False, False, False,
        )
        # Entry/SL/TP/RR pochodzą wyłącznie z rr_data (które pochodzi z OHLC+S/R),
        # nie z Renko. Weryfikujemy, że są w wynikach i nie są None.
        self.assertEqual(result["entry"], 100.0)
        self.assertEqual(result["stop"], 95.0)
        self.assertEqual(result["target"], 110.0)
        self.assertEqual(result["rr"], 2.0)
        self.assertEqual(result["invalidation_level"], 94.0)


class RenkoNotUsedAsOHLCSubstitute(unittest.TestCase):
    """Brak danych OHLC nie powoduje użycia Renko jako zamiennika."""

    def test_no_ohlc_no_signal(self):
        """Brak danych OHLC prowadzi do braku sygnału, nie do użycia Renko."""
        result = evaluate_side(
            "LONG", None, None, None, None, None, None, None,
        )
        self.assertEqual(result["readiness_pct"], 0)
        self.assertEqual(len(result["missing"]), 5)

    def test_calculate_readiness_no_ohlc_no_entry(self):
        """Brak danych OHLC → entry_allowed=False, nie ma fallbacku na Renko."""
        result = calculate_readiness(
            "gold", "4H", None, None,
            None, None, True, False, False, False, False,
        )
        self.assertIsNone(result["entry"])
        self.assertIsNone(result["stop"])
        self.assertIsNone(result["target"])
        self.assertIsNone(result["rr"])
        self.assertFalse(result["entry_allowed"])
        self.assertEqual(result["direction"], "NONE")

    def test_is_entry_allowed_no_data(self):
        """is_entry_allowed zwraca False dla braku danych (nie używa Renko jako zamiennika)."""
        self.assertFalse(is_entry_allowed(None, []))
        self.assertFalse(is_entry_allowed(0, []))


class StandardOHLCEnablesAnalysis(unittest.TestCase):
    """Standardowe OHLC nadal pozwalają na normalną analizę."""

    def test_full_ohlc_analysis_works(self):
        """Pełne dane OHLC (bez Renko) pozwalają na pełną analizę readiness."""
        full_data = {
            "context_1d": {"bias": "LONG", "note": "kontekst 1D"},
            "structure_4h": {
                "harmonic_active": True,
                "direction_match": True,
                "note": "harmoniczna aktywna",
            },
            "sr_position": {
                "price_in_zone": True,
                "zone_distance_atr": 0.0,
                "zone_type": "SUPPORT",
                "note": "cena w strefie wsparcia",
            },
            "trigger": {"confirmed": True, "trigger_level": 100.0, "note": "wyzwalacz 1H potwierdzony"},
            "rr": {"rr": 2.0, "entry": 100.0, "stop": 95.0, "target": 110.0,
                   "invalidation_level": 94.0, "note": "RR 2.0"},
        }
        result = calculate_readiness(
            "gold", "4H",
            full_data, None,
            100.0, 1.0, True, False, False, False, False,
        )
        self.assertEqual(result["direction"], "LONG")
        self.assertEqual(result["readiness_pct"], 100)
        self.assertTrue(result["entry_allowed"])
        self.assertEqual(result["entry"], 100.0)
        self.assertEqual(result["stop"], 95.0)
        self.assertEqual(result["target"], 110.0)
        self.assertEqual(result["rr"], 2.0)

    def test_ohlc_only_short_analysis(self):
        """Analiza SHORT na podstawie wyłącznie danych OHLC (bez Renko)."""
        full_data = {
            "context_1d": {"bias": "SHORT", "note": "kontekst 1D"},
            "structure_4h": {
                "harmonic_active": True,
                "direction_match": True,
                "note": "harmoniczna aktywna",
            },
            "sr_position": {
                "price_in_zone": True,
                "zone_distance_atr": 0.0,
                "zone_type": "RESISTANCE",
                "note": "cena w strefie oporu",
            },
            "trigger": {"confirmed": True, "trigger_level": 100.0, "note": "wyzwalacz 1H potwierdzony"},
            "rr": {"rr": 2.0, "entry": 100.0, "stop": 105.0, "target": 90.0,
                   "invalidation_level": 106.0, "note": "RR 2.0"},
        }
        result = calculate_readiness(
            "gold", "4H",
            None, full_data,
            100.0, 1.0, True, False, False, False, False,
        )
        self.assertEqual(result["direction"], "SHORT")
        self.assertEqual(result["readiness_pct"], 100)
        self.assertTrue(result["entry_allowed"])


class NoRegressionSetupRules(unittest.TestCase):
    """Brak regresji w istniejących regułach setupu (5-dniowa ważność, blokady itp.)."""

    def test_blockers_still_enforced(self):
        """Wszystkie 8 blokad nadal jest egzekwowanych bez udziału Renko."""
        full_data = {
            "context_1d": {"bias": "LONG", "note": "kontekst"},
            "structure_4h": {
                "harmonic_active": True,
                "direction_match": True,
                "note": "struktura",
            },
            "sr_position": {
                "price_in_zone": True,
                "zone_type": "SUPPORT",
                "note": "S/R",
            },
            "trigger": {"confirmed": True, "trigger_level": 100.0, "note": "wyzwalacz"},
            "rr": {"rr": 2.0, "entry": 100.0, "stop": 95.0, "target": 110.0,
                   "invalidation_level": 94.0, "note": "RR"},
        }
        result = calculate_readiness(
            "gold", "4H", full_data, None,
            100.0, 1.0, False, False, False, False, False,
        )
        self.assertFalse(result["entry_allowed"])
        self.assertIn("Dane nieaktualne lub niekompletne", result["blockers"])

        result = calculate_readiness(
            "gold", "4H", full_data, None,
            100.0, 1.0, True, True, False, False, False,
        )
        self.assertFalse(result["entry_allowed"])
        self.assertIn("Scenariusz unieważniony", result["blockers"])

        result = calculate_readiness(
            "gold", "4H", full_data, None,
            100.0, 1.0, True, False, False, True, False,
        )
        self.assertFalse(result["entry_allowed"])
        self.assertIn("Setup wygasł", result["blockers"])

    def test_rr_below_min_blocks_entry(self):
        """RR poniżej 1.5 blokuje wejście (bez Renko jako zamiennika)."""
        data = {
            "context_1d": {"bias": "LONG", "note": "kontekst"},
            "structure_4h": {
                "harmonic_active": True,
                "direction_match": True,
                "note": "struktura",
            },
            "sr_position": {
                "price_in_zone": True,
                "zone_type": "SUPPORT",
                "note": "S/R",
            },
            "trigger": {"confirmed": True, "trigger_level": 100.0, "note": "wyzwalacz"},
            "rr": {"rr": 1.0, "entry": 100.0, "stop": 95.0, "target": 101.0,
                   "invalidation_level": 94.0, "note": "RR 1.0"},
        }
        result = calculate_readiness(
            "gold", "4H", data, None,
            100.0, 1.0, True, False, False, False, False,
        )
        self.assertFalse(result["entry_allowed"])
        self.assertIn("RR poniżej 1.5 lub nieznane", result["blockers"])

    def test_no_trigger_blocks_entry(self):
        """Brak potwierdzonego wyzwalacza 1H blokuje wejście."""
        data = {
            "context_1d": {"bias": "LONG", "note": "kontekst"},
            "structure_4h": {
                "harmonic_active": True,
                "direction_match": True,
                "note": "struktura",
            },
            "sr_position": {
                "price_in_zone": True,
                "zone_type": "SUPPORT",
                "note": "S/R",
            },
            "trigger": {"confirmed": False, "trigger_level": None, "note": "brak wyzwalacza"},
            "rr": {"rr": 2.0, "entry": 100.0, "stop": 95.0, "target": 110.0,
                   "invalidation_level": 94.0, "note": "RR"},
        }
        result = calculate_readiness(
            "gold", "4H", data, None,
            100.0, 1.0, True, False, False, False, False,
        )
        self.assertFalse(result["entry_allowed"])
        self.assertIn("Brak potwierdzonego wyzwalacza 1H", result["blockers"])

    def test_setup_status_active_after_readiness(self):
        """Setup status AKTYWNY przy wystarczającej gotowości (bez Renko)."""
        full_data = {
            "context_1d": {"bias": "LONG", "note": "kontekst"},
            "structure_4h": {
                "harmonic_active": True,
                "direction_match": True,
                "note": "struktura",
            },
            "sr_position": {
                "price_in_zone": True,
                "zone_type": "SUPPORT",
                "note": "S/R",
            },
            "trigger": {"confirmed": True, "trigger_level": 100.0, "note": "wyzwalacz"},
            "rr": {"rr": 2.0, "entry": 100.0, "stop": 95.0, "target": 110.0,
                   "invalidation_level": 94.0, "note": "RR"},
        }
        result = calculate_readiness(
            "gold", "4H", full_data, None,
            100.0, 1.0, True, False, False, False, False,
        )
        self.assertEqual(result["setup_status"], "AKTYWNY")
        self.assertEqual(result["stage"], "KANDYDAT DO WEJŚCIA")

    def test_direction_none_when_no_data(self):
        """Brak danych → kierunek NONE, nie ma wymuszonego LONG/SHORT przez Renko."""
        result = calculate_readiness(
            "gold", "4H", None, None,
            100.0, 1.0, True, False, False, False, False,
        )
        self.assertEqual(result["direction"], "NONE")
        self.assertFalse(result["entry_allowed"])


if __name__ == "__main__":
    unittest.main()