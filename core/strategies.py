"""Generowanie sygnałów dla strategii S2 (RSI(2) mean reversion) i S3 (NR7).

Wszystkie obliczenia są przyczynowe (brak lookahead). Sygnał jest wykrywany na
zamknięciu świecy t; wykonanie następuje zgodnie z regułą danej strategii.
Nie zawiera logiki symulacji — ta znajduje się w core/strategy_backtest.py.
"""

from __future__ import annotations

import pandas as pd

from . import indicators


# ---------------------------------------------------------------- S2: RSI(2) mean reversion

def generate_s2_signals(df: pd.DataFrame) -> list[dict]:
    """Sygnały S2 rsi2_meanrev.

    LONG gdy Close[t] > SMA(200)[t] i RSI(2)[t] < 10.
    SHORT gdy Close[t] < SMA(200)[t] i RSI(2)[t] > 90.
    Wejście po Open[t+1]. SL = 2.0*ATR(14)[t] od ceny wejścia.
    Wyjście: zamknięcie pierwszej świecy, na której Close > SMA(5) (LONG)
    lub Close < SMA(5) (SHORT), albo po 10 świecach.
    """
    required = {"open", "high", "low", "close", "sma200", "rsi2", "atr14", "sma5"}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"Brakujące kolumny dla S2: {missing}")

    signals: list[dict] = []
    n = len(df)
    close = df["close"]
    sma200 = df["sma200"]
    rsi2 = df["rsi2"]
    atr14 = df["atr14"]
    sma5 = df["sma5"]

    for i in range(1, n):  # wejście na t+1 musi istnieć
        c = float(close.iloc[i])
        s200 = float(sma200.iloc[i])
        r2 = float(rsi2.iloc[i])
        if pd.isna(s200) or pd.isna(r2):
            continue
        direction = None
        if c > s200 and r2 < 10:
            direction = "LONG"
        elif c < s200 and r2 > 90:
            direction = "SHORT"
        if direction is None:
            continue
        signals.append({
            "strategy": "S2",
            "signal_idx": i,
            "signal_date": df.index[i],
            "direction": direction,
            "atr_t": float(atr14.iloc[i]),
            "sma5_t": float(sma5.iloc[i]),
            "close_t": c,
        })
    return signals


# ---------------------------------------------------------------- S3: NR7

def generate_s3_signals(df: pd.DataFrame) -> list[dict]:
    """Sygnały S3 nr7.

    Świeca t ma najmniejszy zakres High-Low z 7 ostatnich świec (t-6..t).
    Kierunek: Close[t] > EMA(50)[t] -> LONG, w przeciwnym razie SHORT.
    Wejście: zlecenie stop na High[t] (LONG) / Low[t] (SHORT), ważne tylko na
    świecę t+1 (przy gapie wypełnienie po open). SL = 1.5*ATR(14)[t] od
    wejścia, TP = 2R, wyjście czasowe po 20 świecach.
    """
    required = {"open", "high", "low", "close", "ema50", "atr14"}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"Brakujące kolumny dla S3: {missing}")

    signals: list[dict] = []
    n = len(df)
    high = df["high"]
    low = df["low"]
    close = df["close"]
    ema50 = df["ema50"]
    atr14 = df["atr14"]

    for i in range(6, n):  # potrzebujemy okna t-6..t (7 świec)
        window_high = high.iloc[i - 6: i + 1]
        window_low = low.iloc[i - 6: i + 1]
        ranges = window_high - window_low
        current_range = float(high.iloc[i] - low.iloc[i])
        if current_range > float(ranges.min()) + 1e-12:
            continue
        c = float(close.iloc[i])
        e50 = float(ema50.iloc[i])
        if pd.isna(e50):
            continue
        direction = "LONG" if c > e50 else "SHORT"
        entry_level = float(high.iloc[i]) if direction == "LONG" else float(low.iloc[i])
        signals.append({
            "strategy": "S3",
            "signal_idx": i,
            "signal_date": df.index[i],
            "direction": direction,
            "entry_level": entry_level,
            "atr_t": float(atr14.iloc[i]),
        })
    return signals
