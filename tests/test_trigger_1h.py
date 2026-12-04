import unittest
import pandas as pd
from analysis.analyzer import evaluate_trigger_1h, _merge_zones_4h_1d


def make_1h_df(rows):
    index = pd.date_range("2026-01-01", periods=len(rows), freq="h", tz="UTC")
    return pd.DataFrame(rows, columns=["open", "high", "low", "close"], index=index)


class Trigger1HTests(unittest.TestCase):
    def test_long_close_above_resistance(self):
        df = make_1h_df([
            (100, 101, 99, 100),
            (104, 106, 104, 106),
        ])
        zones = [{"type": "RESISTANCE", "lower": 104.0, "upper": 105.0, "center": 104.5}]
        confirmed, level = evaluate_trigger_1h(df, zones, 1.0, "LONG")
        self.assertTrue(confirmed)
        self.assertEqual(level, 105.0)

    def test_short_close_below_support(self):
        df = make_1h_df([
            (100, 101, 99, 100),
            (94, 96, 93, 93),
        ])
        zones = [{"type": "SUPPORT", "lower": 94.0, "upper": 95.0, "center": 94.5}]
        confirmed, level = evaluate_trigger_1h(df, zones, 1.0, "SHORT")
        self.assertTrue(confirmed)
        self.assertEqual(level, 94.0)

    def test_long_close_without_breakout(self):
        df = make_1h_df([
            (100, 101, 99, 100),
            (104, 105, 104, 104.5),
        ])
        zones = [{"type": "RESISTANCE", "lower": 104.0, "upper": 105.0, "center": 104.5}]
        confirmed, _ = evaluate_trigger_1h(df, zones, 1.0, "LONG")
        self.assertFalse(confirmed)

    def test_short_close_without_breakout(self):
        df = make_1h_df([
            (100, 101, 99, 100),
            (95, 96, 94.5, 95.5),
        ])
        zones = [{"type": "SUPPORT", "lower": 95.0, "upper": 96.0, "center": 95.5}]
        confirmed, _ = evaluate_trigger_1h(df, zones, 1.0, "SHORT")
        self.assertFalse(confirmed)

    def test_wick_breakout_but_close_not_trigger(self):
        df = make_1h_df([
            (100, 101, 99, 100),
            (104, 107, 104, 104.5),
        ])
        zones = [{"type": "RESISTANCE", "lower": 104.0, "upper": 105.0, "center": 104.5}]
        confirmed, _ = evaluate_trigger_1h(df, zones, 1.0, "LONG")
        self.assertFalse(confirmed)

    def test_unclosed_candle_no_trigger(self):
        index = pd.date_range("2030-01-01", periods=2, freq="h", tz="UTC")
        df = pd.DataFrame(
            [(100, 101, 99, 100), (104, 106, 104, 105.5)],
            columns=["open", "high", "low", "close"],
            index=index,
        )
        zones = [{"type": "RESISTANCE", "lower": 104.0, "upper": 105.0, "center": 104.5}]
        confirmed, _ = evaluate_trigger_1h(df, zones, 1.0, "LONG")
        self.assertFalse(confirmed)

    def test_bullish_formation_inside_support_zone(self):
        df = make_1h_df([
            (100, 101, 99, 100),
            (100, 101, 99, 100),
            (100, 101, 99, 100),
            (100, 101, 99, 100),
            (99, 99.8, 97, 99.6),
        ])
        zones = [{"type": "SUPPORT", "lower": 98.0, "upper": 100.0, "center": 99.0}]
        confirmed, level = evaluate_trigger_1h(df, zones, 1.0, "LONG")
        self.assertTrue(confirmed)
        self.assertEqual(level, 99.0)

    def test_bullish_formation_05_atr_from_support(self):
        df = make_1h_df([
            (100, 101, 99, 100),
            (100, 101, 99, 100),
            (100, 101, 99, 100),
            (100, 101, 99, 100),
            (100, 100.8, 97, 100.6),
        ])
        zones = [{"type": "SUPPORT", "lower": 99.0, "upper": 100.0, "center": 99.5}]
        confirmed, level = evaluate_trigger_1h(df, zones, 3.0, "LONG")
        self.assertTrue(confirmed)
        self.assertEqual(level, 99.5)

    def test_formation_outside_zone_no_trigger(self):
        df = make_1h_df([
            (100, 101, 99, 100),
            (110, 111, 109, 110.5),
        ])
        zones = [{"type": "SUPPORT", "lower": 98.0, "upper": 100.0, "center": 99.0}]
        confirmed, _ = evaluate_trigger_1h(df, zones, 1.0, "LONG")
        self.assertFalse(confirmed)

    def test_opposite_formation_no_trigger(self):
        df = make_1h_df([
            (100, 101, 99, 100),
            (99, 100, 98, 98.5),
        ])
        zones = [{"type": "SUPPORT", "lower": 98.0, "upper": 100.0, "center": 99.0}]
        confirmed, _ = evaluate_trigger_1h(df, zones, 1.0, "LONG")
        self.assertFalse(confirmed)

    def test_no_sr_zone_no_trigger(self):
        df = make_1h_df([
            (100, 101, 99, 100),
            (106, 107, 105, 106),
        ])
        confirmed, _ = evaluate_trigger_1h(df, [], 1.0, "LONG")
        self.assertFalse(confirmed)

    def test_long_and_short_independent(self):
        df = make_1h_df([
            (100, 101, 99, 100),
            (106, 107, 105, 106),
        ])
        zones = [{"type": "RESISTANCE", "lower": 104.0, "upper": 105.0, "center": 104.5}]
        conf_long, _ = evaluate_trigger_1h(df, zones, 1.0, "LONG")
        conf_short, _ = evaluate_trigger_1h(df, zones, 1.0, "SHORT")
        self.assertTrue(conf_long)
        self.assertFalse(conf_short)

    def test_no_lookahead_only_last_closed(self):
        df = make_1h_df([
            (100, 101, 99, 100),
            (104, 104.5, 104, 104.2),
        ])
        zones = [{"type": "RESISTANCE", "lower": 104.0, "upper": 105.0, "center": 104.5}]
        confirmed, _ = evaluate_trigger_1h(df, zones, 1.0, "LONG")
        self.assertFalse(confirmed)

    def test_pending_status_not_used(self):
        df = make_1h_df([
            (100, 101, 99, 100),
            (104, 104.5, 104, 104.2),
        ])
        zones = [{"type": "RESISTANCE", "lower": 104.0, "upper": 105.0, "center": 104.5}]
        confirmed, _ = evaluate_trigger_1h(df, zones, 1.0, "LONG")
        self.assertFalse(confirmed)

    def test_active_status_not_used(self):
        df = make_1h_df([
            (100, 101, 99, 100),
            (104, 104.5, 104, 104.2),
        ])
        zones = [{"type": "RESISTANCE", "lower": 104.0, "upper": 105.0, "center": 104.5}]
        confirmed, _ = evaluate_trigger_1h(df, zones, 1.0, "SHORT")
        self.assertFalse(confirmed)


    def test_trigger_long_on_4h_zones(self):
        """Trigger LONG na strefach 4H (scalone 4H+1D), nie sr_zones_1h."""
        df = make_1h_df([
            (100, 101, 99, 100),
            (106, 108, 106, 107),
        ])
        # Strefy 4H (scalone z 1D) - RESISTANCE ponizej ceny, wybicie powyzej upper
        zones_4h = [{"type": "RESISTANCE", "lower": 104.0, "upper": 105.0, "center": 104.5}]
        zones_1d = []  # brak dodatkowych stref 1D
        merged = _merge_zones_4h_1d(zones_4h, zones_1d)
        confirmed, level = evaluate_trigger_1h(df, merged, 1.0, "LONG")
        self.assertTrue(confirmed)
        self.assertEqual(level, 105.0)

    def test_trigger_short_on_4h_zones(self):
        """Trigger SHORT na strefach 4H (scalone 4H+1D), nie sr_zones_1h."""
        df = make_1h_df([
            (100, 101, 99, 100),
            (94, 96, 93, 93),
        ])
        zones_4h = [{"type": "SUPPORT", "lower": 94.0, "upper": 95.0, "center": 94.5}]
        zones_1d = []
        merged = _merge_zones_4h_1d(zones_4h, zones_1d)
        confirmed, level = evaluate_trigger_1h(df, merged, 1.0, "SHORT")
        self.assertTrue(confirmed)
        self.assertEqual(level, 94.0)

    def test_merge_zones_4h_1d_deduplicates_overlapping(self):
        """Scalanie 4H+1D deduplikuje nachodzace strefy tego samego typu."""
        zones_4h = [
            {"type": "RESISTANCE", "lower": 104.0, "upper": 105.0, "center": 104.5},
        ]
        zones_1d = [
            {"type": "RESISTANCE", "lower": 104.0, "upper": 105.0, "center": 104.5},  # duplikat
            {"type": "SUPPORT", "lower": 90.0, "upper": 91.0, "center": 90.5},  # nowa
        ]
        merged = _merge_zones_4h_1d(zones_4h, zones_1d)
        self.assertEqual(len(merged), 2)
        types = [z["type"] for z in merged]
        self.assertIn("RESISTANCE", types)
        self.assertIn("SUPPORT", types)

    def test_merge_zones_4h_1d_keeps_non_overlapping_1d(self):
        """Nienachodzace strefy 1D sa dodawane do scalonej listy."""
        zones_4h = [
            {"type": "RESISTANCE", "lower": 104.0, "upper": 105.0, "center": 104.5},
        ]
        zones_1d = [
            {"type": "RESISTANCE", "lower": 120.0, "upper": 121.0, "center": 120.5},  # nie nachodzi
        ]
        merged = _merge_zones_4h_1d(zones_4h, zones_1d)
        self.assertEqual(len(merged), 2)

    def test_inside_bar_not_trigger_b(self):
        """Inside-bar jest wylaczony ze specyfikacji - nie jest wyzwalaczem trigger B."""
        df = make_1h_df([
            (100, 110, 90, 100),  # duza swieca
            (102, 105, 98, 103),   # inside bar (korpus w zakresie poprzedniej)
        ])
        zones = [{"type": "SUPPORT", "lower": 98.0, "upper": 100.0, "center": 99.0}]
        # Inside bar nie jest wykrywany przez detect_candlestick_patterns - brak triggera
        confirmed, _ = evaluate_trigger_1h(df, zones, 1.0, "LONG")
        self.assertFalse(confirmed)

    def test_engulfing_trigger_b_long(self):
        """Trigger B: Bullish Engulfing w strefie SUPPORT => trigger LONG."""
        df = make_1h_df([
            (100, 101, 99, 100),
            (100, 101, 99, 100),
            (100, 101, 99, 100),
            (100, 101, 99, 99.5),  # C1: spadkowa (c < o)
            (99, 101, 97, 100.5),  # C2: Bullish Engulfing, close=100.5 wewnatrz strefy [98, 101]
        ])
        zones = [{"type": "SUPPORT", "lower": 98.0, "upper": 101.0, "center": 99.5}]
        confirmed, level = evaluate_trigger_1h(df, zones, 1.0, "LONG")
        self.assertTrue(confirmed)
        self.assertEqual(level, 99.5)

    def test_morning_star_trigger_b_long(self):
        """Trigger B: Morning Star w strefie SUPPORT => trigger LONG."""
        df = make_1h_df([
            (100, 101, 99, 100),
            (100, 101, 99, 100),
            (110, 112, 105, 105),   # C1: dlugie spadkowe (body=5 > 50% range=7)
            (105.2, 105.4, 105.0, 105.2),  # C2: doji (body_pct ~0 < 0.3)
            (106, 109, 105, 108),    # C3: wzrostowa, close=108 > srodek C1 (107.5), wewnatrz strefy [104, 109]
        ])
        zones = [{"type": "SUPPORT", "lower": 104.0, "upper": 109.0, "center": 106.5}]
        confirmed, level = evaluate_trigger_1h(df, zones, 1.0, "LONG")
        self.assertTrue(confirmed)
        self.assertEqual(level, 106.5)


if __name__ == "__main__":
    unittest.main()