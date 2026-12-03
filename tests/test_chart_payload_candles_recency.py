"""ETAP A1 — testy markera formacji świecowych na wykresie (ostatnie 5 dni).

Wymagają pandas (środowisko testowe tego zadania go nie posiada — uruchamiać w
środowisku z pełnymi zależnościami projektu). Detektory i dane źródłowe są
nietknięte; filtr dotyczy wyłącznie prezentacji na wykresie (ohlc.json).
"""
import unittest

import pandas as pd

from analysis.chart_data import build_chart_payload


def _frame(count=60, base="2026-05-01T00:00:00Z"):
    index = pd.date_range(base, periods=count, freq="4h", tz="UTC")
    close = pd.Series([100.0 + i * 0.1 for i in range(count)], index=index)
    return pd.DataFrame(
        {"open": close - 0.05, "high": close + 0.2, "low": close - 0.2, "close": close},
        index=index,
    )


def _candle(iso, name, direction="bullish"):
    return {"name": name, "direction": direction, "time": iso, "strength": "medium"}


class ChartPayloadCandlesRecencyTests(unittest.TestCase):
    def test_swiecowe_formacje_starsze_niz_5_dni_ukrywane_z_wykresu(self):
        df = _frame(60, "2026-05-01T00:00:00Z")  # ostatnia: 2026-05-10 20:00
        old = _candle("2026-05-01T00:00:00+00:00", "Stara")           # >5 dni przed ostatnią
        boundary = _candle("2026-05-05T20:00:00+00:00", "Graniczna")  # dokładnie 5 dni
        recent = _candle("2026-05-10T16:00:00+00:00", "Ostatnia")     # w oknie 5 dni
        result = build_chart_payload(
            df, [old, boundary, recent], [], {}, symbol="w20", timeframe="4H",
        )
        texts = [m["text"] for m in result["markers"]]
        self.assertFalse(any("Stara" in t for t in texts))
        self.assertTrue(any("Graniczna" in t for t in texts))
        self.assertTrue(any("Ostatnia" in t for t in texts))

    def test_pusta_lista_formacji_i_brak_danych_nie_psuje_wykresu(self):
        df = _frame(10, "2026-05-01T00:00:00Z")
        result = build_chart_payload(df, [], [], {}, symbol="w20", timeframe="4H")
        self.assertEqual(result["markers"], [])
        result = build_chart_payload(None, [], [], {}, symbol="w20", timeframe="4H")
        self.assertEqual(result["markers"], [])