"""Obliczanie wskaźników technicznych — centralne miejsce wszystkich obliczeń.

Wszystkie funkcje są przyczynowe (brak lookahead). Zwracają pandas Series
lub pojedyncze wartości. Każdy wskaźnik liczony raz na ramkę danych.
"""

from __future__ import annotations

import pandas as pd

from ..market.volatility import atr as atr_series


def ema(df: pd.DataFrame, period: int, column: str = "close") -> pd.Series:
    """EMA (wykładnicza średnia krocząca) — przyczynowa."""
    return df[column].ewm(span=period, adjust=False).mean()


def sma(df: pd.DataFrame, period: int, column: str = "close") -> pd.Series:
    """SMA (prosta średnia krocząca) — przyczynowa."""
    return df[column].rolling(window=period, min_periods=period).mean()


def rsi(df: pd.DataFrame, period: int = 14, column: str = "close") -> pd.Series:
    """RSI (Relative Strength Index) — Wilder, przyczynowy."""
    delta = df[column].diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.ewm(alpha=1 / period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1 / period, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0, pd.NA)
    return 100 - (100 / (1 + rs))


def atr14(df: pd.DataFrame) -> pd.Series:
    """ATR14 — alias dla zgodności z istniejącym kodem."""
    return atr_series(df, period=14)


def add_all_indicators(df: pd.DataFrame) -> pd.DataFrame:
    """Dodaje wszystkie standardowe wskaźniki do ramki danych.

    Dodaje kolumny: ema20, ema50, sma50, sma200, atr14, rsi2, rsi14,
    donchian_upper, donchian_lower. Ramka wejściowa nie jest modyfikowana.
    """
    result = df.copy()

    result["ema20"] = ema(result, 20)
    result["ema50"] = ema(result, 50)
    result["sma50"] = sma(result, 50)
    result["sma200"] = sma(result, 200)
    result["atr14"] = atr14(result)

    # RSI(2) — używany przez strategię S2
    result["rsi2"] = rsi(result, period=2)

    # Kanał Donchiana 20 (przyczynowy, shift=1)
    from ..market.levels import donchian_channel

    upper, lower = donchian_channel(result, period=20, shift=1)
    result["donchian_upper"] = upper
    result["donchian_lower"] = lower

    return result


def get_indicator_value(df: pd.DataFrame, column: str, index: int = -1) -> float | None:
    """Bezpiecznie pobiera wartość wskaźnika z ramki.

    Zwraca None gdy kolumna nie istnieje, indeks poza zakresem lub wartość NaN.
    """
    if column not in df.columns:
        return None
    if abs(index) >= len(df):
        return None
    val = df[column].iloc[index]
    if pd.isna(val):
        return None
    return float(val)