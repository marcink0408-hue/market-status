"""Sygnały: przecięcie EMA9/EMA107 + kierunek SuperTrend. BEZ EMA200."""
import pandas as pd


def add_signals(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()

    df["EMA9_prev"] = df["EMA9"].shift(1)
    df["EMA107_prev"] = df["EMA107"].shift(1)

    df["Bullish_Cross"] = (df["EMA9"] > df["EMA107"]) & (df["EMA9_prev"] <= df["EMA107_prev"])
    df["Bearish_Cross"] = (df["EMA9"] < df["EMA107"]) & (df["EMA9_prev"] >= df["EMA107_prev"])

    # Jedyne filtry: kierunek SuperTrend (17, 4.0)
    df["Long_Filter"] = (df["ST_Direction"] == 1)
    df["Short_Filter"] = (df["ST_Direction"] == -1)

    df["Long_Signal"] = df["Bullish_Cross"] & df["Long_Filter"]
    df["Short_Signal"] = df["Bearish_Cross"] & df["Short_Filter"]

    return df