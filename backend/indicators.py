"""Wskaźniki EMA i detekcja przecięć.

Wszystkie obliczenia na cenach zamknięcia (close).
"""

import numpy as np
import pandas as pd


def calculate_ema(prices: pd.Series, period: int) -> pd.Series:
    """Oblicza klasyczne średnie wykładnicze EMA.

    Pierwsza wartość EMA = SMA z pierwszych `period` okresów,
    następnie rekurencyjnie: EMA_t = close_t * multiplier + EMA_{t-1} * (1 - multiplier),
    gdzie multiplier = 2 / (period + 1).

    Implementacja oparta na pandas.ewm(span=period, adjust=False).
    """
    if len(prices) < period:
        return pd.Series([np.nan] * len(prices), index=prices.index)
    return prices.ewm(span=period, adjust=False).mean()


def detect_crossover(ema_fast: pd.Series, ema_slow: pd.Series) -> dict | None:
    """Wykrywa ostatnie rzeczywiste przecięcie dwóch średnich na kolejnych zamkniętych świecach.

    Zwraca dict z kluczami:
        direction: "LONG" | "SHORT"
        date: data świecy, na której doszło do przecięcia (ISO string)
        ema_fast: wartość EMA szybkiej na tej świecy
        ema_slow: wartość EMA wolnej na tej świecy
        close: cena zamknięcia tej świecy (uzupełniane przez wywołującego)
        bar_index: pozycja świecy przecięcia w serii (0 = najstarsza)

    Zasady:
    - LONG: EMA_fast[t-1] <= EMA_slow[t-1] oraz EMA_fast[t] > EMA_slow[t]
    - SHORT: EMA_fast[t-1] >= EMA_slow[t-1] oraz EMA_fast[t] < EMA_slow[t]
    - Brak przecięcia -> None
    - Nie generuje sygnału tylko na podstawie relacji > / < bez faktycznego przecięcia.
    """
    if ema_fast is None or ema_slow is None:
        return None
    if len(ema_fast) < 2 or len(ema_slow) < 2:
        return None

    # Szukamy od końca – ostatnie potwierdzone przecięcie
    for i in range(len(ema_fast) - 1, 0, -1):
        fast_prev = ema_fast.iloc[i - 1]
        slow_prev = ema_slow.iloc[i - 1]
        fast_curr = ema_fast.iloc[i]
        slow_curr = ema_slow.iloc[i]

        # Pomiń NaN
        if pd.isna(fast_prev) or pd.isna(slow_prev) or pd.isna(fast_curr) or pd.isna(slow_curr):
            continue

        # LONG: szybka przecina wolną od dołu do góry
        if fast_prev <= slow_prev and fast_curr > slow_curr:
            return {
                "direction": "LONG",
                "date": str(ema_fast.index[i]),
                "ema_fast": round(float(fast_curr), 6),
                "ema_slow": round(float(slow_curr), 6),
                "close": None,  # zostanie uzupełnione przez wywołującego
                "bar_index": i,
            }

        # SHORT: szybka przecina wolną od góry do dołu
        if fast_prev >= slow_prev and fast_curr < slow_curr:
            return {
                "direction": "SHORT",
                "date": str(ema_fast.index[i]),
                "ema_fast": round(float(fast_curr), 6),
                "ema_slow": round(float(slow_curr), 6),
                "close": None,
                "bar_index": i,
            }

    return None