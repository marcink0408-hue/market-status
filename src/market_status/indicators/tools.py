"""Wspólne narzędzia obliczeniowe — funkcje pomocnicze używane przez wiele warstw.

Centralne miejsce dla operacji na danych szeregów czasowych, formatowania
i obliczeń poziomów. Zapobiega powielaniu obliczeń między modułami.
"""

from __future__ import annotations

import pandas as pd


def rolling_min(series: pd.Series, window: int) -> pd.Series:
    """Minimum w oknie przesuwnym (przyczynowo)."""
    return series.rolling(window=window, min_periods=window).min()


def rolling_max(series: pd.Series, window: int) -> pd.Series:
    """Maksimum w oknie przesuwnym (przyczynowo)."""
    return series.rolling(window=window, min_periods=window).max()


def is_nr7(df: pd.DataFrame, index: int = -1) -> bool:
    """Sprawdza czy świeca pod danym indeksem ma najmniejszy zakres z 7 ostatnich."""
    if len(df) < 7:
        return False
    i = len(df) - 1 if index == -1 else index
    if i < 6:
        return False
    window = df.iloc[i - 6: i + 1]
    ranges = window["high"] - window["low"]
    current_range = float(df["high"].iloc[i] - df["low"].iloc[i])
    return bool(current_range <= float(ranges.min()) + 1e-12)


def crossover(series_fast: pd.Series, series_slow: pd.Series) -> pd.Series:
    """Detekcja krzyżowania: fast przechodzi powyżej slow."""
    return (series_fast > series_slow) & (series_fast.shift(1) <= series_slow.shift(1))


def crossunder(series_fast: pd.Series, series_slow: pd.Series) -> pd.Series:
    """Detekcja krzyżowania: fast przechodzi poniżej slow."""
    return (series_fast < series_slow) & (series_fast.shift(1) >= series_slow.shift(1))


def safe_float(val, default=None):
    """Bezpieczna konwersja na float — zwraca default dla NaN/None."""
    if val is None:
        return default
    try:
        f = float(val)
        if pd.isna(f):
            return default
        return f
    except (TypeError, ValueError):
        return default