"""Obliczanie wskaźników: EMA9, EMA107, SuperTrend(17, 4.0), ATR."""
import pandas as pd
import pandas_ta as ta

from config import (
    EMA_FAST, EMA_SLOW,
    SUPERTREND_LENGTH, SUPERTREND_MULT, ATR_LENGTH,
)


def add_indicators(df: pd.DataFrame) -> pd.DataFrame:
    """Dodaje: EMA9, EMA107, SuperTrend, ST_Direction, ATR. (BEZ EMA200)"""
    df = df.copy()

    df["EMA9"] = ta.ema(df["Close"], length=EMA_FAST)
    df["EMA107"] = ta.ema(df["Close"], length=EMA_SLOW)

    st = ta.supertrend(
        df["High"], df["Low"], df["Close"],
        length=SUPERTREND_LENGTH, multiplier=SUPERTREND_MULT,
    )
    # pandas_ta -> nazwy kolumn: SUPERT_17_4.0, SUPERTd_17_4.0, SUPERTl_17_4.0, SUPERTs_17_4.0
    df["SuperTrend"] = st[f"SUPERT_{SUPERTREND_LENGTH}_{SUPERTREND_MULT}"]
    df["ST_Direction"] = st[f"SUPERTd_{SUPERTREND_LENGTH}_{SUPERTREND_MULT}"]  # 1 = bullish, -1 = bearish

    df["ATR"] = ta.atr(df["High"], df["Low"], df["Close"], length=ATR_LENGTH)

    df = df.dropna().copy()
    return df