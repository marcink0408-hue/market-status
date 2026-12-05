# tests/test_trend_us500_1d_no_low_pivot.py — regresja dla us500 1D (faza 2e, pkt 2).
# Syntetyczny odpowiednik sytuacji: daily LOW 6882.66 z 2026-11-20 nie zostaje
# potwierdzonym pivotem LOW, bo żadne późniejsze close nie przewyższa
# 6882.66 + 2×ATR(14). Domyślne zachowanie analyze_trend nie ulega zmianie.
from __future__ import annotations

import pandas as pd
import pytest

from analysis.trend import analyze_trend, detect_pivots_zigzag  # noqa: E402


def _build_df() -> pd.DataFrame:
    """Dane zbliżone do us500 1D wokół 2026-11-10..2026-11-25.

    - Pivot HIGH ~7652.76
    - Spadek do daily LOW 6882.66
    - Odbicie: close 7237.17 — poniżej 6882.66 + 2×ATR (przy dużym ATR z dużej zmienności)
    - Następne zamknięcia nigdy nie przewyższają 6882.66 + 2×ATR → brak potwierdzenia pivotu LOW.
    """
    # Część A: dużo zmiennych świec (wysoki ATR) przed spadkiem — wystarczająco do TREND_MIN_BARS=50
    part_a = []
    base_date = pd.Timestamp("2026-10-01", tz="UTC")
    price = 7600.0
    for k in range(40):
        rng = 120.0 + (k % 7) * 30.0  # duże range -> wysoki ATR
        o = price
        h = o + rng * 0.6
        l = o - rng * 0.5
        c = o + (rng * 0.2 if k % 3 == 0 else -rng * 0.2)
        part_a.append((base_date + pd.Timedelta(days=k), o, h, l, c))
        price = c

    # Część B: pivot HIGH, spadek do LOW 6882.66, odbicie poniżej progu
    part_b = [
        # data, open, high, low, close
        (pd.Timestamp("2026-11-10", tz="UTC"), 7513.09, 7543.92, 7470.43, 7520.93),
        (pd.Timestamp("2026-11-11", tz="UTC"), 7586.65, 7647.20, 7571.88, 7619.38),
        (pd.Timestamp("2026-11-12", tz="UTC"), 7550.84, 7652.76, 7550.84, 7592.40),  # pivot HIGH kandydat
        (pd.Timestamp("2026-11-13", tz="UTC"), 7616.85, 7621.78, 7499.40, 7561.67),
        (pd.Timestamp("2026-11-16", tz="UTC"), 7513.98, 7515.60, 7400.15, 7416.59),
        (pd.Timestamp("2026-11-17", tz="UTC"), 7411.02, 7415.37, 7288.34, 7340.53),
        (pd.Timestamp("2026-11-18", tz="UTC"), 7355.69, 7367.68, 7285.76, 7323.63),
        (pd.Timestamp("2026-11-19", tz="UTC"), 7389.26, 7415.64, 7173.63, 7175.83),
        (pd.Timestamp("2026-11-20", tz="UTC"), 7150.39, 7198.67, 6882.66, 6910.39),  # daily LOW 6882.66
        (pd.Timestamp("2026-11-23", tz="UTC"), 7227.41, 7295.60, 7152.66, 7237.17),  # odbicie < próg
        (pd.Timestamp("2026-11-24", tz="UTC"), 7172.33, 7223.95, 7138.93, 7201.09),
        (pd.Timestamp("2026-11-25", tz="UTC"), 7060.33, 7199.31, 6970.11, 7182.78),
        (pd.Timestamp("2026-11-26", tz="UTC"), 7182.78, 7200.00, 7100.00, 7120.00),
        (pd.Timestamp("2026-11-27", tz="UTC"), 7120.00, 7130.00, 7050.00, 7060.00),
        (pd.Timestamp("2026-11-30", tz="UTC"), 7060.00, 7080.00, 7000.00, 7010.00),
    ]
    all_rows = part_a + part_b
    df = pd.DataFrame(all_rows, columns=["date", "open", "high", "low", "close"])
    df = df.set_index("date").sort_index()[["open", "high", "low", "close"]].astype(float)
    return df


def test_us500_1d_low_6882_66_not_confirmed() -> None:
    df = _build_df()
    assert len(df) >= 50
    res = analyze_trend(df, "us500", "1D", use_zigzag=True, zz_atr_mult=2.0)
    pivots = res["pivots"]

    # 6882.66 nie może być potwierdzonym pivotem LOW
    low_pivots = [p for p in pivots if p["type"] == "LOW" and abs(p["price"] - 6882.66) < 1.0]
    assert len(low_pivots) == 0, f"6882.66 nie powinien być potwierdzonym pivotem LOW: {low_pivots}"

    # ostatni potwierdzony pivot powinien być HIGH (spadek nie został odwrócony)
    assert pivots, "powinny istnieć jakieś pivoty"
    assert pivots[-1]["type"] == "HIGH", f"ostatni pivot powinien być HIGH, jest {pivots[-1]}"


def test_us500_1d_zigzag_direct_no_low_6882_66() -> None:
    """Detekcja bezpośrednia: 6882.66 nie jest pivotem LOW."""
    df = _build_df()
    pivots = detect_pivots_zigzag(df, zz_atr_mult=2.0)
    low_prices = [p["price"] for p in pivots if p["type"] == "LOW"]
    assert not any(abs(p - 6882.66) < 1.0 for p in low_prices), (
        f"6882.66 nie powinien apparaître jako pivot LOW: {low_prices}"
    )
