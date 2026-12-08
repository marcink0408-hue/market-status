"""Kontekst rynku (D1) — nadrzędny kontekst dla całej analizy instrumentu.

Buduje MarketContext na podstawie danych D1: cena, ATR, régimen trendu,
wskaźniki podstawowe (SMA/EMA, Donchian).
"""

from __future__ import annotations

from typing import Optional

import pandas as pd

from ..contracts import DataQuality, Direction, MarketContext, Timeframe


def build_market_context(
    symbol: str,
    df: pd.DataFrame,
    data_quality: Optional[DataQuality] = None,
) -> MarketContext:
    """Buduje MarketContext z ramki danych D1 (ostatnia zamknięta świeca).

    Wszystkie wartości są obliczane przyczynowo — tylko dane znane
    w momencie zamknięcia ostatniej świecy.
    """
    last_close: Optional[float] = None
    atr: Optional[float] = None
    atr_pct: Optional[float] = None
    regime = "RANGE"
    trend_direction = Direction.NONE
    trend_strength: Optional[float] = None
    sma50: Optional[float] = None
    sma200: Optional[float] = None
    ema20: Optional[float] = None
    ema50: Optional[float] = None
    donchian_upper: Optional[float] = None
    donchian_lower: Optional[float] = None
    error: Optional[str] = None

    try:
        if df is None or df.empty:
            error = "Brak danych D1 do budowy kontekstu"
        else:
            i = len(df) - 1
            last_close = float(df["close"].iloc[i])

            if "atr14" in df.columns:
                atr_val = df["atr14"].iloc[i]
                atr = float(atr_val) if pd.notna(atr_val) else None
            if atr is not None and last_close > 0:
                atr_pct = round(atr / last_close * 100.0, 4)

            if "sma50" in df.columns:
                sma50_val = df["sma50"].iloc[i]
                sma50 = float(sma50_val) if pd.notna(sma50_val) else None
            if "sma200" in df.columns:
                sma200_val = df["sma200"].iloc[i]
                sma200 = float(sma200_val) if pd.notna(sma200_val) else None
            if "ema20" in df.columns:
                ema20_val = df["ema20"].iloc[i]
                ema20 = float(ema20_val) if pd.notna(ema20_val) else None
            if "ema50" in df.columns:
                ema50_val = df["ema50"].iloc[i]
                ema50 = float(ema50_val) if pd.notna(ema50_val) else None
            if "donchian_upper" in df.columns:
                du = df["donchian_upper"].iloc[i]
                donchian_upper = float(du) if pd.notna(du) else None
            if "donchian_lower" in df.columns:
                dl = df["donchian_lower"].iloc[i]
                donchian_lower = float(dl) if pd.notna(dl) else None

            # Reżim trendu na podstawie SMA50 vs SMA200
            if sma50 is not None and sma200 is not None:
                if sma50 > sma200:
                    regime = "UP"
                    trend_direction = Direction.LONG
                    trend_strength = min(1.0, (sma50 - sma200) / sma200 * 100)
                elif sma50 < sma200:
                    regime = "DOWN"
                    trend_direction = Direction.SHORT
                    trend_strength = min(1.0, (sma200 - sma50) / sma200 * 100)
                else:
                    regime = "RANGE"
                    trend_direction = Direction.NONE
                    trend_strength = 0.0
            elif sma50 is not None and last_close is not None:
                # Fallback: cena vs SMA50
                if last_close > sma50:
                    regime = "UP"
                    trend_direction = Direction.LONG
                elif last_close < sma50:
                    regime = "DOWN"
                    trend_direction = Direction.SHORT

    except Exception as exc:  # noqa: BLE001
        error = f"Błąd budowy kontekstu rynku: {exc}"

    return MarketContext(
        symbol=symbol,
        timeframe=Timeframe.D1,
        last_close=last_close,
        atr=atr,
        atr_pct=atr_pct,
        regime=regime,
        trend_direction=trend_direction,
        trend_strength=trend_strength,
        sma50=sma50,
        sma200=sma200,
        ema20=ema20,
        ema50=ema50,
        donchian_upper=donchian_upper,
        donchian_lower=donchian_lower,
        data_quality=data_quality,
        error=error,
    )