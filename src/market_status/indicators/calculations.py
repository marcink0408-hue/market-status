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

def _wilder_rma(tr: pd.Series, period: int) -> pd.Series:
    """Wilder's RMA (Moving Average) — rekurencyjna średnia ATR.

    Pierwsza wartość = SMA z pierwszych `period` wartości TR.
    Kolejne: ATR = (ATR_poprzedni * (period - 1) + TR_bieżący) / period.
    """
    n = len(tr)
    result = pd.Series(index=tr.index, dtype=float)

    if n < period:
        return result

    # Pierwsza wartość ATR = SMA z pierwszych `period` wartości TR
    first_sma = tr.iloc[:period].mean()
    result.iloc[period - 1] = first_sma

    # Kolejne wartości metodą Wildera
    for i in range(period, n):
        prev_atr = result.iloc[i - 1]
        curr_tr = tr.iloc[i]
        if pd.notna(prev_atr) and pd.notna(curr_tr):
            result.iloc[i] = (prev_atr * (period - 1) + curr_tr) / period
        else:
            result.iloc[i] = prev_atr if pd.notna(prev_atr) else float("nan")

    return result


def supertrend(
    df: pd.DataFrame,
    atr_period: int = 17,
    multiplier: float = 4.0,
) -> dict[str, pd.Series]:
    """Oblicza SuperTrend zgodnie ze standardem TradingView (Wilder's RMA).

    Rekurencja:
      1. True Range z uwzględnieniem poprzedniego zamknięcia.
      2. Pierwsza ATR = SMA z pierwszych `atr_period` wartości TR.
      3. Kolejne ATR: (ATR_poprzedni * (atr_period - 1) + TR_bieżący) / atr_period.
      4. hl2 = (high + low) / 2.
      5. basicUpper = hl2 + multiplier * ATR.
      6. basicLower = hl2 - multiplier * ATR.
      7. finalUpper / finalLower rekurencyjnie.
      8. Kierunek: zmiana na wzrostowy gdy Close > poprzedni finalUpper;
         zmiana na spadkowy gdy Close < poprzedni finalLower.
      9. Linia SuperTrend: bullish → finalLower; bearish → finalUpper.

    Świece bez wystarczających danych (rozgrzewkowe) mają None, nie sztuczne wartości.
    """
    high = df["high"]
    low = df["low"]
    close = df["close"]

    # True Range
    prev_close = close.shift(1)
    tr1 = high - low
    tr2 = (high - prev_close).abs()
    tr3 = (low - prev_close).abs()
    tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)

    # ATR metodą Wildera (RMA)
    atr_vals = _wilder_rma(tr, atr_period)

    hl2 = (high + low) / 2.0
    basic_upper = hl2 + multiplier * atr_vals
    basic_lower = hl2 - multiplier * atr_vals

    n = len(df)

    final_upper = pd.Series(index=df.index, dtype=float)
    final_lower = pd.Series(index=df.index, dtype=float)
    direction = pd.Series(index=df.index, dtype=float)
    st = pd.Series(index=df.index, dtype=float)

    warmup = atr_period - 1  # indeksy < warmup nie mają ATR

    for i in range(n):
        if i < warmup:
            # Brak wystarczających danych do obliczenia ATR — None
            final_upper.iloc[i] = float("nan")
            final_lower.iloc[i] = float("nan")
            direction.iloc[i] = float("nan")
            st.iloc[i] = float("nan")
            continue

        curr_basic_upper = basic_upper.iloc[i]
        curr_basic_lower = basic_lower.iloc[i]
        curr_close = close.iloc[i]
        prev_close_val = close.iloc[i - 1] if i > 0 else float("nan")

        if i == warmup:
            # Pierwsza wartość z ATR — inicjalizacja
            final_upper.iloc[i] = curr_basic_upper
            final_lower.iloc[i] = curr_basic_lower
            direction.iloc[i] = 1.0  # domyślnie byczy
            st.iloc[i] = curr_basic_lower
        else:
            prev_final_upper = final_upper.iloc[i - 1]
            prev_final_lower = final_lower.iloc[i - 1]
            prev_direction = direction.iloc[i - 1]
            prev_close_val = close.iloc[i - 1]

            # finalUpper rekurencyjnie
            if pd.notna(curr_basic_upper) and pd.notna(prev_final_upper):
                if (curr_basic_upper < prev_final_upper) or (
                    pd.notna(prev_close_val) and prev_close_val > prev_final_upper
                ):
                    final_upper.iloc[i] = curr_basic_upper
                else:
                    final_upper.iloc[i] = prev_final_upper
            elif pd.notna(prev_final_upper):
                final_upper.iloc[i] = prev_final_upper
            else:
                final_upper.iloc[i] = curr_basic_upper

            # finalLower rekurencyjnie
            if pd.notna(curr_basic_lower) and pd.notna(prev_final_lower):
                if (curr_basic_lower > prev_final_lower) or (
                    pd.notna(prev_close_val) and prev_close_val < prev_final_lower
                ):
                    final_lower.iloc[i] = curr_basic_lower
                else:
                    final_lower.iloc[i] = prev_final_lower
            elif pd.notna(prev_final_lower):
                final_lower.iloc[i] = prev_final_lower
            else:
                final_lower.iloc[i] = curr_basic_lower

            # Kierunek
            if pd.notna(curr_close) and pd.notna(prev_final_upper):
                if curr_close > prev_final_upper:
                    direction.iloc[i] = 1.0  # wzrostowy
                elif pd.notna(prev_final_lower) and curr_close < prev_final_lower:
                    direction.iloc[i] = -1.0  # spadkowy
                else:
                    direction.iloc[i] = prev_direction
            else:
                direction.iloc[i] = prev_direction if pd.notna(prev_direction) else 1.0

        # Linia SuperTrend
        dir_val = direction.iloc[i]
        if pd.notna(dir_val):
            if dir_val == 1.0:
                # bullish → finalLower
                st.iloc[i] = final_lower.iloc[i] if pd.notna(final_lower.iloc[i]) else float("nan")
            else:
                # bearish → finalUpper
                st.iloc[i] = final_upper.iloc[i] if pd.notna(final_upper.iloc[i]) else float("nan")

    return {
        "supertrend": st,
        "direction": direction,
        "upper_band": final_upper,
        "lower_band": final_lower,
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