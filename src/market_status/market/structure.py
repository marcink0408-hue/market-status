"""Struktura rynku (H4) — scenariusz i poziomy kluczowe.

Buduje MarketStructure na podstawie danych H4: swing high/low, poziomy
wsparcia/oporu, pivoty Fibonacciego, detekcja NR7.
"""

from __future__ import annotations

from typing import Optional

import pandas as pd

from ..contracts import MarketStructure, Timeframe


def build_market_structure(
    symbol: str,
    df_h4: pd.DataFrame,
    pivot_levels: Optional[dict[str, float]] = None,
) -> MarketStructure:
    """Buduje MarketStructure z ramki danych H4 i opcjonalnych pivotów.

    pivot_levels może zawierać klucze: PP, R1, R2, S1, S2.
    """
    structure_type = "UNKNOWN"
    swing_high: Optional[float] = None
    swing_low: Optional[float] = None
    key_support: Optional[float] = None
    key_resistance: Optional[float] = None
    scenario = "NEUTRAL"
    nr7_detected = False
    error: Optional[str] = None

    try:
        if df_h4 is None or df_h4.empty:
            error = "Brak danych H4 do budowy struktury"
        else:
            i = len(df_h4) - 1

            # Swing high/low — najwyższy high i najniższy low z ostatnich 20 świec
            window = df_h4.iloc[max(0, i - 19): i + 1]
            swing_high = float(window["high"].max())
            swing_low = float(window["low"].min())

            last_close = float(df_h4["close"].iloc[i])
            last_high = float(df_h4["high"].iloc[i])
            last_low = float(df_h4["low"].iloc[i])

            # Typ struktury na podstawie położenia ceny względem swingów
            range_hl = swing_high - swing_low
            if range_hl > 0:
                position = (last_close - swing_low) / range_hl
                if position > 0.7:
                    structure_type = "TREND_UP"
                    scenario = "BULLISH"
                elif position < 0.3:
                    structure_type = "TREND_DOWN"
                    scenario = "BEARISH"
                else:
                    structure_type = "RANGE"
                    scenario = "NEUTRAL"

            # Kluczowe poziomy
            key_resistance = swing_high
            key_support = swing_low

            # Detekcja NR7 — najnowsza świeca ma najmniejszy zakres z 7 ostatnich
            if len(df_h4) >= 7:
                recent = df_h4.iloc[i - 6: i + 1]
                ranges = recent["high"] - recent["low"]
                current_range = float(last_high - last_low)
                nr7_detected = bool(current_range <= float(ranges.min()) + 1e-12)

    except Exception as exc:  # noqa: BLE001
        error = f"Błąd budowy struktury rynku: {exc}"

    # Pivoty z opcjonalnego słownika
    pivot_pp = pivot_r1 = pivot_r2 = pivot_s1 = pivot_s2 = None
    if pivot_levels:
        pivot_pp = pivot_levels.get("PP")
        pivot_r1 = pivot_levels.get("R1")
        pivot_r2 = pivot_levels.get("R2")
        pivot_s1 = pivot_levels.get("S1")
        pivot_s2 = pivot_levels.get("S2")

    return MarketStructure(
        symbol=symbol,
        timeframe=Timeframe.H4,
        structure_type=structure_type,
        swing_high=swing_high,
        swing_low=swing_low,
        key_support=key_support,
        key_resistance=key_resistance,
        pivot_pp=pivot_pp,
        pivot_r1=pivot_r1,
        pivot_r2=pivot_r2,
        pivot_s1=pivot_s1,
        pivot_s2=pivot_s2,
        nr7_detected=nr7_detected,
        scenario=scenario,
        error=error,
    )