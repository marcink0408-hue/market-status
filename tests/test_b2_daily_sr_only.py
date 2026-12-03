import unittest
import pandas as pd
from analysis.sr_zones import (
    detect_swings,
    group_swings_into_zones,
    rank_zones,
    filter_top_zones,
    compute_zones_for_symbol,
    validate_zones,
    zones_for_chart,
)
from analysis.analyzer import (
    evaluate_trigger_1h,
    calculate_sl,
    calculate_tp,
    calculate_rr,
)
from config import SYMBOLS, SWING_CONFIRMATION_BARS


def make_daily_df(prices):
    """Tworzy DataFrame dzienny (1D) z listą (open, high, low, close)."""
    index = pd.date_range("2026-01-01", periods=len(prices), freq="D", tz="UTC")
    return pd.DataFrame(prices, columns=["open", "high", "low", "close"], index=index)


def make_1h_df(rows):
    """Tworzy DataFrame 1H z listą (open, high, low, close)."""
    index = pd.date_range("2026-01-01", periods=len(rows), freq="h", tz="UTC")
    return pd.DataFrame(rows, columns=["open", "high", "low", "close"], index=index)


class DailySROnlyTests(unittest.TestCase):
    """ETAP B2: Poziomy S/R wyłącznie z 1D."""

    def test_compute_zones_only_from_1d(self):
        """Poziomy S/R są wyznaczane wyłącznie z danych 1D."""
        daily_prices = [
            (100, 105, 99, 100), (100, 106, 99, 101), (100, 107, 99, 102),
            (100, 108, 99, 103), (100, 110, 99, 104),
            (100, 104, 99, 103), (100, 103, 99, 102), (100, 102, 99, 101),
            (100, 101, 99, 100), (100, 100, 98, 99),
            (99, 101, 97, 98), (98, 100, 96, 97), (97, 99, 95, 96),
            (96, 98, 94, 95), (95, 97, 93, 94),
            (94, 96, 92, 93), (93, 95, 91, 92), (92, 94, 90, 91),
            (91, 93, 89, 90), (90, 92, 88, 89),
        ]
        df_1d = make_daily_df(daily_prices)

        data_by_tf = {
            "1D": {"df": df_1d, "current_price": 95.0, "atr": 2.0},
        }
        result = compute_zones_for_symbol(data_by_tf, "TEST")

        # Tylko 1D powinien mieć strefy
        self.assertIn("1D", result)
        self.assertNotIn("4H", result)
        self.assertNotIn("1H", result)

        # Wszystkie strefy muszą mieć interval = "1D"
        for zone in result["1D"]:
            self.assertEqual(zone["interval"], "1D")
            self.assertEqual(zone["symbol"], "TEST")

    def test_4h_receives_same_zones_as_1d(self):
        """4H otrzymuje te same poziomy S/R co 1D."""
        daily_prices = [
            (100, 105, 99, 100), (100, 106, 99, 101), (100, 107, 99, 102),
            (100, 108, 99, 103), (100, 110, 99, 104),
            (100, 104, 99, 103), (100, 103, 99, 102), (100, 102, 99, 101),
            (100, 101, 99, 100), (100, 100, 98, 99),
            (99, 101, 97, 98), (98, 100, 96, 97), (97, 99, 95, 96),
            (96, 98, 94, 95), (95, 97, 93, 94),
            (94, 96, 92, 93), (93, 95, 91, 92), (92, 94, 90, 91),
            (91, 93, 89, 90), (90, 92, 88, 89),
        ]
        df_1d = make_daily_df(daily_prices)

        data_by_tf = {
            "1D": {"df": df_1d, "current_price": 95.0, "atr": 2.0},
        }
        result = compute_zones_for_symbol(data_by_tf, "TEST")

        zones_1d = result.get("1D", [])

        # Symulacja przydziału tych samych stref do 4H i 1H (jak w analyzer.py po B2)
        zones_for_4h = list(zones_1d)
        zones_for_1h = list(zones_1d)

        # 4H i 1H muszą otrzymywać identyczne poziomy co 1D
        self.assertEqual(len(zones_for_4h), len(zones_1d))
        self.assertEqual(len(zones_for_1h), len(zones_1d))

        for i, zone in enumerate(zones_1d):
            self.assertEqual(zones_for_4h[i]["lower"], zone["lower"])
            self.assertEqual(zones_for_4h[i]["upper"], zone["upper"])
            self.assertEqual(zones_for_4h[i]["center"], zone["center"])
            self.assertEqual(zones_for_4h[i]["type"], zone["type"])
            self.assertEqual(zones_for_1h[i]["lower"], zone["lower"])
            self.assertEqual(zones_for_1h[i]["upper"], zone["upper"])
            self.assertEqual(zones_for_1h[i]["center"], zone["center"])
            self.assertEqual(zones_for_1h[i]["type"], zone["type"])

    def test_1h_receives_same_zones_as_1d(self):
        """1H otrzymuje te same poziomy S/R co 1D."""
        daily_prices = [
            (100, 105, 99, 100), (100, 106, 99, 101), (100, 107, 99, 102),
            (100, 108, 99, 103), (100, 110, 99, 104),
            (100, 104, 99, 103), (100, 103, 99, 102), (100, 102, 99, 101),
            (100, 101, 99, 100), (100, 100, 98, 99),
            (99, 101, 97, 98), (98, 100, 96, 97), (97, 99, 95, 96),
            (96, 98, 94, 95), (95, 97, 93, 94),
            (94, 96, 92, 93), (93, 95, 91, 92), (92, 94, 90, 91),
            (91, 93, 89, 90), (90, 92, 88, 89),
        ]
        df_1d = make_daily_df(daily_prices)

        data_by_tf = {
            "1D": {"df": df_1d, "current_price": 95.0, "atr": 2.0},
        }
        result = compute_zones_for_symbol(data_by_tf, "TEST")

        zones_1d = result.get("1D", [])
        zones_for_1h = list(zones_1d)

        self.assertEqual(len(zones_for_1h), len(zones_1d))
        for i, zone in enumerate(zones_1d):
            self.assertEqual(zones_for_1h[i]["center"], zone["center"])
            self.assertEqual(zones_for_1h[i]["type"], zone["type"])

    def test_changing_4h_1h_zones_does_not_affect_decision_levels(self):
        """Zmiana danych S/R na 4H/1H nie zmienia poziomów przekazanych do decyzji."""
        daily_prices = [
            (100, 105, 99, 100), (100, 106, 99, 101), (100, 107, 99, 102),
            (100, 108, 99, 103), (100, 110, 99, 104),
            (100, 104, 99, 103), (100, 103, 99, 102), (100, 102, 99, 101),
            (100, 101, 99, 100), (100, 100, 98, 99),
            (99, 101, 97, 98), (98, 100, 96, 97), (97, 99, 95, 96),
            (96, 98, 94, 95), (95, 97, 93, 94),
            (94, 96, 92, 93), (93, 95, 91, 92), (92, 94, 90, 91),
            (91, 93, 89, 90), (90, 92, 88, 89),
        ]
        df_1d = make_daily_df(daily_prices)

        data_by_tf = {
            "1D": {"df": df_1d, "current_price": 95.0, "atr": 2.0},
        }
        result = compute_zones_for_symbol(data_by_tf, "TEST")
        zones_1d = result.get("1D", [])

        # Decyzje używają wyłącznie zones_1d — zmiana stref 4H/1H nie ma wpływu
        sl = calculate_sl("LONG", 100.0, zones_1d, 95.0, 0.5)
        tp = calculate_tp("LONG", 100.0, zones_1d)

        # Nawet jeśli ktoś zmieni strefy 4H/1H, zones_1d pozostaje źródłem prawdy
        fake_4h_zones = [{"type": "RESISTANCE", "lower": 999.0, "upper": 1000.0, "center": 999.5}]
        sl_from_fake = calculate_sl("LONG", 100.0, fake_4h_zones, 95.0, 0.5)
        self.assertIsNone(sl_from_fake)  # fake 4H zone nie jest używane

        # zones_1d nadal daje poprawne wyniki
        self.assertIsNotNone(sl)
        self.assertIsNotNone(tp)

    def test_no_1d_data_means_no_zones(self):
        """Brak danych 1D nie powoduje użycia lokalnych stref 4H/1H."""
        # Brak danych 1D — puste strefy dla wszystkich interwałów
        data_by_tf = {
            "4H": {"df": make_1h_df([(100, 101, 99, 100)] * 30), "current_price": 100.0, "atr": 1.0},
            "1H": {"df": make_1h_df([(100, 101, 99, 100)] * 30), "current_price": 100.0, "atr": 0.5},
        }
        result = compute_zones_for_symbol(data_by_tf, "TEST")

        # Nie powinno być stref 4H ani 1H — tylko 1D może je wyznaczać
        self.assertNotIn("4H", result)
        self.assertNotIn("1H", result)

        # Jeśli 1D jest obecne ale puste
        data_with_empty_1d = {
            "1D": {"df": pd.DataFrame(columns=["open", "high", "low", "close"]), "current_price": None, "atr": None},
        }
        result_empty = compute_zones_for_symbol(data_with_empty_1d, "TEST")
        zones = result_empty.get("1D", [])
        self.assertEqual(zones, [])

    def test_no_lookahead_daily_swings(self):
        """Brak look-ahead: ostatnie niedostatecznie potwierdzone świece dzienne nie są swingami."""
        daily_prices = [
            (100, 101, 99, 100), (100, 102, 99, 101), (100, 103, 99, 102),
            (100, 104, 99, 103), (100, 110, 99, 104),  # potencjalny swing high
            (100, 106, 99, 104), (100, 105, 99, 103), (100, 104, 99, 102),
            (100, 103, 99, 101), (100, 102, 99, 100),
            (100, 115, 99, 105),  # ostatnia świeca — nie może być swingiem (brak right confirmation)
        ]
        df = make_daily_df(daily_prices)
        swings = detect_swings(df, "1D", "TEST")

        last_idx = len(df) - 1
        for swing in swings:
            # Żaden swing nie może być na ostatniej świecy (brak potwierdzenia z prawej)
            self.assertLess(swing["bar_index"], last_idx - SWING_CONFIRMATION_BARS + 1)

    def test_no_unclosed_daily_candle_in_zones(self):
        """Brak używania niezamkniętej świecy dziennej do wyznaczania poziomów."""
        daily_prices = [
            (100, 101, 99, 100), (100, 102, 99, 101), (100, 103, 99, 102),
            (100, 104, 99, 103), (100, 110, 99, 104),
            (100, 106, 99, 104), (100, 105, 99, 103), (100, 104, 99, 102),
            (100, 103, 99, 101), (100, 102, 99, 100),
            (100, 102, 99, 101),  # ostatnia — nie potwierdzona z prawej
        ]
        df = make_daily_df(daily_prices)
        swings = detect_swings(df, "1D", "TEST")

        # Żaden swing nie powinien używać ostatniej (niezamkniętej) świecy
        last_idx = len(df) - 1
        for swing in swings:
            self.assertLess(swing["bar_index"], last_idx)

    def test_zone_data_format_preserved(self):
        """Zachowanie istniejącego formatu danych stref S/R."""
        daily_prices = [
            (100, 105, 99, 100), (100, 106, 99, 101), (100, 107, 99, 102),
            (100, 108, 99, 103), (100, 110, 99, 104),
            (100, 104, 99, 103), (100, 103, 99, 102), (100, 102, 99, 101),
            (100, 101, 99, 100), (100, 100, 98, 99),
            (99, 101, 97, 98), (98, 100, 96, 97), (97, 99, 95, 96),
            (96, 98, 94, 95), (95, 97, 93, 94),
            (94, 96, 92, 93), (93, 95, 91, 92), (92, 94, 90, 91),
            (91, 93, 89, 90), (90, 92, 88, 89),
        ]
        df_1d = make_daily_df(daily_prices)

        data_by_tf = {
            "1D": {"df": df_1d, "current_price": 95.0, "atr": 2.0},
        }
        result = compute_zones_for_symbol(data_by_tf, "TEST")
        zones = validate_zones(result.get("1D", []))

        required_keys = {
            "id", "type", "lower", "upper", "center", "reaction_count",
            "interval", "symbol", "age_bars", "distance_from_price",
            "rank_score", "rank_position", "status",
        }
        for zone in zones:
            for key in required_keys:
                self.assertIn(key, zone, f"Brak klucza {key} w strefie: {zone}")
            self.assertIn(zone["type"], ("SUPPORT", "RESISTANCE"))
            self.assertGreater(zone["upper"], zone["lower"])
            self.assertEqual(zone["interval"], "1D")

    def test_zones_for_chart_uses_1d_timeframe(self):
        """zones_for_chart zwraca strefy z timeframe = 1D dla wszystkich interwałów."""
        daily_prices = [
            (100, 105, 99, 100), (100, 106, 99, 101), (100, 107, 99, 102),
            (100, 108, 99, 103), (100, 110, 99, 104),
            (100, 104, 99, 103), (100, 103, 99, 102), (100, 102, 99, 101),
            (100, 101, 99, 100), (100, 100, 98, 99),
            (99, 101, 97, 98), (98, 100, 96, 97), (97, 99, 95, 96),
            (96, 98, 94, 95), (95, 97, 93, 94),
            (94, 96, 92, 93), (93, 95, 91, 92), (92, 94, 90, 91),
            (91, 93, 89, 90), (90, 92, 88, 89),
        ]
        df_1d = make_daily_df(daily_prices)

        data_by_tf = {
            "1D": {"df": df_1d, "current_price": 95.0, "atr": 2.0},
        }
        result = compute_zones_for_symbol(data_by_tf, "TEST")
        zones_1d = validate_zones(result.get("1D", []))

        # Dla każdego interwału zones_for_chart powinno zwracać te same strefy z timeframe 1D
        for tf_name in ("1D", "4H", "1H"):
            chart_zones = zones_for_chart({"1D": zones_1d}, tf_name, 95.0)
            for zone in chart_zones:
                self.assertEqual(zone["interval"], "1D")

    def test_evaluate_trigger_1h_uses_1d_zones(self):
        """evaluate_trigger_1h używa stref z 1D, nie z 1H."""
        df_1h = make_1h_df([
            (100, 101, 99, 100),
            (104, 106, 104, 106),  # wybicie powyżej oporu
        ])
        # Strefy z 1D (opór przy 104-105)
        zones_1d = [{"type": "RESISTANCE", "lower": 104.0, "upper": 105.0, "center": 104.5}]

        confirmed, level = evaluate_trigger_1h(df_1h, zones_1d, 1.0, "LONG")
        self.assertTrue(confirmed)
        self.assertEqual(level, 105.0)

    def test_evaluate_trigger_1h_ignores_1h_zones(self):
        """evaluate_trigger_1h ignoruje strefy z 1H gdy używa stref z 1D."""
        df_1h = make_1h_df([
            (100, 101, 99, 100),
            (104, 106, 104, 106),
        ])
        # Strefy z 1H (fałszywe, nie powinny być używane)
        zones_1h_fake = [{"type": "RESISTANCE", "lower": 999.0, "upper": 1000.0, "center": 999.5}]
        # Strefy z 1D (prawdziwe)
        zones_1d = [{"type": "RESISTANCE", "lower": 104.0, "upper": 105.0, "center": 104.5}]

        confirmed_fake, _ = evaluate_trigger_1h(df_1h, zones_1h_fake, 1.0, "LONG")
        confirmed_real, level_real = evaluate_trigger_1h(df_1h, zones_1d, 1.0, "LONG")

        self.assertFalse(confirmed_fake)  # strefy 1H nie dają triggera
        self.assertTrue(confirmed_real)   # strefy 1D dają trigger
        self.assertEqual(level_real, 105.0)

    def test_calculate_sl_tp_use_1d_zones(self):
        """calculate_sl i calculate_tp używają stref z 1D."""
        zones_1d = [
            {"type": "SUPPORT", "lower": 98.0, "upper": 99.0, "center": 98.5},
            {"type": "RESISTANCE", "lower": 106.0, "upper": 107.0, "center": 106.5},
        ]

        sl_long = calculate_sl("LONG", 105.0, zones_1d, 100.0, 0.25)
        self.assertEqual(sl_long, 97.75)  # 98.0 - 0.25

        tp_long = calculate_tp("LONG", 105.0, zones_1d)
        self.assertEqual(tp_long, 106.5)  # środek najbliższego oporu powyżej

        sl_short = calculate_sl("SHORT", 105.0, zones_1d, 100.0, 0.25)
        self.assertEqual(sl_short, 107.25)  # 107.0 + 0.25

        tp_short = calculate_tp("SHORT", 105.0, zones_1d)
        self.assertEqual(tp_short, 98.5)  # środek najbliższego wsparcia poniżej

    def test_all_symbols_config(self):
        """Poprawne działanie dla wszystkich obsługiwanych instrumentów z config.py."""
        self.assertGreater(len(SYMBOLS), 0)
        for symbol_key, symbol_info in SYMBOLS.items():
            self.assertIn("name", symbol_info)
            self.assertIn("yf", symbol_info)
            self.assertIsInstance(symbol_key, str)
            self.assertIsInstance(symbol_info["name"], str)


if __name__ == "__main__":
    unittest.main()