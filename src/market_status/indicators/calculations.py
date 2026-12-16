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

    Dodaje kolumny: ema9, ema20, ema50, ema65, ema107, ema200, sma50, sma200,
    atr14, rsi2, rsi14, donchian_upper, donchian_lower, ichimoku_*,
    supertrend_*.
    Ramka wejściowa nie jest modyfikowana.
    """
    result = df.copy()

    result["ema9"] = ema(result, 9)
    result["ema20"] = ema(result, 20)
    result["ema50"] = ema(result, 50)
    result["ema65"] = ema(result, 65)
    result["ema107"] = ema(result, 107)
    result["ema200"] = ema(result, 200)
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

    # Ichimoku Kinko Hyo (9/26/52/26)
    ichi = ichimoku(result, tenkan_period=9, kijun_period=26,
                    senkou_b_period=52, senkou_shift=26, chikou_shift=26)
    result["ichi_tenkan"] = ichi["tenkan"]
    result["ichi_kijun"] = ichi["kijun"]
    result["ichi_senkou_a"] = ichi["senkou_span_a"]
    result["ichi_senkou_b"] = ichi["senkou_span_b"]
    result["ichi_chikou"] = ichi["chikou"]

    # SuperTrend (ATR 17, multiplier 4)
    st = supertrend(result, atr_period=17, multiplier=4.0)
    result["st_supertrend"] = st["supertrend"]
    result["st_direction"] = st["direction"]
    result["st_upper"] = st["upper_band"]
    result["st_lower"] = st["lower_band"]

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


# ---------------------------------------------------------------------------
# Ichimoku Kinko Hyo
# ---------------------------------------------------------------------------

def ichimoku(
    df: pd.DataFrame,
    tenkan_period: int = 9,
    kijun_period: int = 26,
    senkou_b_period: int = 52,
    senkou_shift: int = 26,
    chikou_shift: int = 26,
) -> dict[str, pd.Series]:
    """Oblicza wskaźnik Ichimoku Kinko Hyo — przyczynowo, bez lookahead."""
    high = df["high"]
    low = df["low"]
    close = df["close"]

    tenkan = (high.rolling(window=tenkan_period, min_periods=tenkan_period).max() +
              low.rolling(window=tenkan_period, min_periods=tenkan_period).min()) / 2.0

    kijun = (high.rolling(window=kijun_period, min_periods=kijun_period).max() +
             low.rolling(window=kijun_period, min_periods=kijun_period).min()) / 2.0

    senkou_span_a_raw = (tenkan + kijun) / 2.0
    senkou_span_a = senkou_span_a_raw.shift(senkou_shift)

    senkou_span_b_raw = (
        high.rolling(window=senkou_b_period, min_periods=senkou_b_period).max() +
        low.rolling(window=senkou_b_period, min_periods=senkou_b_period).min()
    ) / 2.0
    senkou_span_b = senkou_span_b_raw.shift(senkou_shift)

    chikou = close.shift(-chikou_shift)

    return {
        "tenkan": tenkan,
        "kijun": kijun,
        "senkou_span_a": senkou_span_a,
        "senkou_span_b": senkou_span_b,
        "chikou": chikou,
        "senkou_span_a_raw": senkou_span_a_raw,
        "senkou_span_b_raw": senkou_span_b_raw,
    }


def ichimoku_last(df: pd.DataFrame, **kwargs) -> dict[str, float | None]:
    """Zwraca ostatnie wartości Ichimoku dla bieżącej oceny (przyczynowo)."""
    result = ichimoku(df, **kwargs)

    def _last(series: pd.Series) -> float | None:
        if series.empty:
            return None
        val = series.iloc[-1]
        if pd.isna(val):
            return None
        return float(val)

    return {
        "tenkan": _last(result["tenkan"]),
        "kijun": _last(result["kijun"]),
        "senkou_span_a": _last(result["senkou_span_a"]),
        "senkou_span_b": _last(result["senkou_span_b"]),
        "chikou": _last(result["chikou"]),
        "senkou_span_a_raw": _last(result["senkou_span_a_raw"]),
        "senkou_span_b_raw": _last(result["senkou_span_b_raw"]),
    }


# ---------------------------------------------------------------------------
# SuperTrend
# ---------------------------------------------------------------------------

def supertrend(
    df: pd.DataFrame,
    atr_period: int = 17,
    multiplier: float = 4.0,
) -> dict[str, pd.Series]:
    """Oblicza SuperTrend — przyczynowo, bez lookahead."""
    high = df["high"]
    low = df["low"]
    close = df["close"]

    hl2 = (high + low) / 2.0
    atr_vals = atr_series(df, period=atr_period)

    upper_band = hl2 + multiplier * atr_vals
    lower_band = hl2 - multiplier * atr_vals

    n = len(df)
    direction = pd.Series(1, index=df.index, dtype=float)
    st = pd.Series(0.0, index=df.index, dtype=float)

    for i in range(n):
        if i == 0:
            direction.iloc[i] = 1
            st.iloc[i] = lower_band.iloc[i] if pd.notna(lower_band.iloc[i]) else 0.0
            continue

        prev_dir = direction.iloc[i - 1]
        prev_st = st.iloc[i - 1]
        curr_upper = upper_band.iloc[i]
        curr_lower = lower_band.iloc[i]
        curr_close = close.iloc[i]

        if prev_dir == 1:
            # W trybie byka dolny wskaźnik może tylko rosnąć (max z poprzednim ST)
            if pd.notna(curr_lower) and pd.notna(prev_st) and curr_lower < prev_st:
                curr_lower = prev_st
            if pd.notna(curr_close) and pd.notna(curr_lower) and curr_close <= curr_lower:
                direction.iloc[i] = -1
                st.iloc[i] = curr_upper if pd.notna(curr_upper) else prev_st
            else:
                direction.iloc[i] = 1
                st.iloc[i] = curr_lower if pd.notna(curr_lower) else prev_st
        else:
            # W trybie niedźwiedzia górny wskaźnik może tylko maleć (min z poprzednim ST)
            if pd.notna(curr_upper) and pd.notna(prev_st) and curr_upper > prev_st:
                curr_upper = prev_st
            if pd.notna(curr_close) and pd.notna(curr_upper) and curr_close >= curr_upper:
                direction.iloc[i] = 1
                st.iloc[i] = curr_lower if pd.notna(curr_lower) else prev_st
            else:
                direction.iloc[i] = -1
                st.iloc[i] = curr_upper if pd.notna(curr_upper) else prev_st

    return {
        "supertrend": st,
        "direction": direction,
        "upper_band": upper_band,
        "lower_band": lower_band,
    }


def supertrend_last(df: pd.DataFrame, **kwargs) -> dict[str, float | None]:
    """Zwraca ostatnie wartości SuperTrend."""
    result = supertrend(df, **kwargs)

    def _last(series: pd.Series) -> float | None:
        if series.empty:
            return None
        val = series.iloc[-1]
        if pd.isna(val):
            return None
        return float(val)

    def _last_dir(series: pd.Series) -> int | None:
        if series.empty:
            return None
        val = series.iloc[-1]
        if pd.isna(val):
            return None
        return int(val)

    return {
        "supertrend": _last(result["supertrend"]),
        "direction": _last_dir(result["direction"]),
        "upper_band": _last(result["upper_band"]),
        "lower_band": _last(result["lower_band"]),
    }