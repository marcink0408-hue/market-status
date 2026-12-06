"""Detekcja setupów handlowych na zamkniętej świecy D1.

Wszystkie obliczenia są przyczynowe (brak lookahead). detect(df, i) analizuje
świecę sygnałową na indeksie i i zwraca Signal lub None.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

import pandas as pd

from .config import (
    ATR_PERIOD,
    BREAKOUT_SL_ATR,
    DONCHIAN,
    ENTRY_BUFFER_ATR,
    RR,
    SL_BUFFER_ATR,
    SL_MAX_ATR,
    SL_MIN_ATR,
    VALID_BARS,
    WATCH_BREAKOUT_ATR,
    WATCH_PULLBACK_ATR,
)

# ---------------------------------------------------------------- signal

@dataclass
class Signal:
    type: str              # "PULLBACK" | "INSIDE_BAR" | "BREAKOUT"
    direction: str         # "LONG" | "SHORT"
    order_type: str        # "BUY_STOP" | "SELL_STOP"
    entry: float
    stop: float
    target: float
    rr: float
    stop_atr: float        # odległość SL w jednostkach ATR
    stop_pct: float        # odległość SL w %
    target_pct: float      # odległość TP w %
    valid_until: datetime  # data + 3 kolejne dni handlowe po t (pomijane soboty i niedziele)
    reason: str            # opis po polsku
    signal_bar_date: datetime


@dataclass
class Watch:
    status: str            # "WATCH" | "NO_SETUP"
    text: str


# ---------------------------------------------------------------- regime

def _regime(df: pd.DataFrame, i: int) -> str:
    close = float(df["close"].iloc[i])
    ema20 = float(df["ema20"].iloc[i])
    ema50 = float(df["ema50"].iloc[i])
    if pd.isna(ema20) or pd.isna(ema50):
        return "RANGE"
    if close > ema50 and ema20 > ema50:
        return "UP"
    if close < ema50 and ema20 < ema50:
        return "DOWN"
    return "RANGE"


# ---------------------------------------------------------------- helpers

def _atr(df: pd.DataFrame, i: int) -> float:
    return float(df["atr14"].iloc[i])


def _adjust_stop(entry: float, stop: float, atr: float, direction: str) -> tuple[float, str | None]:
    dist = abs(entry - stop)
    if dist < SL_MIN_ATR * atr:
        if direction == "LONG":
            stop = entry - SL_MIN_ATR * atr
        else:
            stop = entry + SL_MIN_ATR * atr
    if abs(entry - stop) > SL_MAX_ATR * atr:
        return stop, "stop zbyt daleko"
    return stop, None


def _add_trading_days(start: datetime, n: int) -> datetime:
    """Przesuń datę o n kolejnych dni handlowych (pomija soboty i niedziele).

    Dla sygnału ze świecy z dnia t valid_until to data 3. kolejnego dnia
    handlowego po t (np. piątek 2026-12-04 -> środa 2026-12-09).
    """
    day = start
    added = 0
    while added < n:
        day += timedelta(days=1)
        if day.weekday() < 5:  # poniedziałek–piątek
            added += 1
    return day


def _build_signal(
    setup_type: str,
    direction: str,
    df: pd.DataFrame,
    i: int,
    entry: float,
    stop: float,
    reason: str,
) -> Signal | None:
    atr = _atr(df, i)
    if pd.isna(atr) or atr <= 0:
        return None

    stop, reject_reason = _adjust_stop(entry, stop, atr, direction)
    if reject_reason:
        return None

    dist = abs(entry - stop)
    if dist <= 0:
        return None

    target = entry + RR * dist if direction == "LONG" else entry - RR * dist
    rr = RR

    stop_atr = dist / atr
    stop_pct = dist / entry * 100.0
    target_pct = abs(target - entry) / entry * 100.0

    order_type = "BUY_STOP" if direction == "LONG" else "SELL_STOP"
    signal_bar_date = pd.Timestamp(df.index[i]).to_pydatetime()
    valid_until = _add_trading_days(signal_bar_date, VALID_BARS)

    return Signal(
        type=setup_type,
        direction=direction,
        order_type=order_type,
        entry=round(entry, 6),
        stop=round(stop, 6),
        target=round(target, 6),
        rr=round(rr, 2),
        stop_atr=round(stop_atr, 2),
        stop_pct=round(stop_pct, 2),
        target_pct=round(target_pct, 2),
        valid_until=valid_until,
        reason=reason,
        signal_bar_date=signal_bar_date,
    )


# ---------------------------------------------------------------- setupy

def _pullback(df: pd.DataFrame, i: int, regime: str) -> Signal | None:
    """Pullback do EMA20: ostatnie 3 swieczki (w tym sygnałowa) dotykaja EMA20,
    swieczka sygnałowa jest bullish (LONG) lub bearish (SHORT)."""
    if regime not in ("UP", "DOWN"):
        return None

    atr = _atr(df, i)
    if pd.isna(atr) or atr <= 0:
        return None

    start = max(0, i - 2)
    touched = False
    for j in range(start, i + 1):
        ema20_j = float(df["ema20"].iloc[j])
        if pd.isna(ema20_j):
            continue
        if regime == "UP":
            if float(df["low"].iloc[j]) <= ema20_j:
                touched = True
                break
        else:
            if float(df["high"].iloc[j]) >= ema20_j:
                touched = True
                break
    if not touched:
        return None

    o = float(df["open"].iloc[i])
    h = float(df["high"].iloc[i])
    l = float(df["low"].iloc[i])
    c = float(df["close"].iloc[i])
    ema20_i = float(df["ema20"].iloc[i])
    if pd.isna(ema20_i):
        return None

    if regime == "UP":
        if not (c > o and c > ema20_i and c >= l + 0.7 * (h - l)):
            return None
        entry = h + ENTRY_BUFFER_ATR * atr
        min_low_3 = float(df["low"].iloc[start:i + 1].min())
        stop = min_low_3 - SL_BUFFER_ATR * atr
        direction = "LONG"
        setup_type = "PULLBACK"
        reason = (
            f"Pullback do EMA20 (ostatnie 3 swieczki dotknely EMA20), "
            f"swieczka sygnałowa bullish, wejscie powyzej high + {ENTRY_BUFFER_ATR} ATR"
        )
    else:
        if not (c < o and c < ema20_i and c <= h - 0.7 * (h - l)):
            return None
        entry = l - ENTRY_BUFFER_ATR * atr
        max_high_3 = float(df["high"].iloc[start:i + 1].max())
        stop = max_high_3 + SL_BUFFER_ATR * atr
        direction = "SHORT"
        setup_type = "PULLBACK"
        reason = (
            f"Pullback do EMA20 (ostatnie 3 swieczki dotknely EMA20), "
            f"swieczka sygnałowa bearish, wejscie ponizej low - {ENTRY_BUFFER_ATR} ATR"
        )

    return _build_signal(setup_type, direction, df, i, entry, stop, reason)


def _inside_bar(df: pd.DataFrame, i: int, regime: str) -> Signal | None:
    """Inside Bar: swieczka i w całym zakresie wewnatrz swieczki matki (i-1),
    zakres matki >= 0.8 * ATR."""
    if i < 1:
        return None
    if regime not in ("UP", "DOWN"):
        return None

    atr = _atr(df, i)
    if pd.isna(atr) or atr <= 0:
        return None

    h_i = float(df["high"].iloc[i])
    l_i = float(df["low"].iloc[i])
    h_im1 = float(df["high"].iloc[i - 1])
    l_im1 = float(df["low"].iloc[i - 1])

    if not (h_i < h_im1 and l_i > l_im1):
        return None

    mother_range = h_im1 - l_im1
    if mother_range < 0.8 * atr:
        return None

    if regime == "UP":
        entry = h_im1 + ENTRY_BUFFER_ATR * atr
        stop = l_im1 - SL_BUFFER_ATR * atr
        direction = "LONG"
        setup_type = "INSIDE_BAR"
        reason = (
            f"Inside Bar: swieczka w zakresie matki (i-1), range matki >= 0.8*ATR, "
            f"wejscie powyzej high matki + {ENTRY_BUFFER_ATR} ATR"
        )
    else:
        entry = l_im1 - ENTRY_BUFFER_ATR * atr
        stop = h_im1 + SL_BUFFER_ATR * atr
        direction = "SHORT"
        setup_type = "INSIDE_BAR"
        reason = (
            f"Inside Bar: swieczka w zakresie matki (i-1), range matki >= 0.8*ATR, "
            f"wejscie ponizej low matki - {ENTRY_BUFFER_ATR} ATR"
        )

    return _build_signal(setup_type, direction, df, i, entry, stop, reason)


def _breakout(df: pd.DataFrame, i: int, regime: str) -> Signal | None:
    """Breakout Donchiana 20: cena w odległości <= 0.5*ATR od najwyższego high
    z 20 swieczki poprzedzających, close <= hh (dla LONG)."""
    if regime not in ("UP", "RANGE", "DOWN"):
        return None

    atr = _atr(df, i)
    if pd.isna(atr) or atr <= 0:
        return None

    hh = float(df["donchian_upper"].iloc[i])
    dl = float(df["donchian_lower"].iloc[i])
    c = float(df["close"].iloc[i])
    if pd.isna(hh):
        return None

    if regime in ("UP", "RANGE"):
        if not (c <= hh and (hh - c) <= 0.5 * atr):
            return None
        entry = hh + ENTRY_BUFFER_ATR * atr
        stop = entry - BREAKOUT_SL_ATR * atr
        direction = "LONG"
        setup_type = "BREAKOUT"
        reason = (
            f"Wybicie Donchiana {DONCHIAN}: cena <= 0.5*ATR od najwyzszego high, "
            f"wejscie powyzej hh + {ENTRY_BUFFER_ATR} ATR"
        )
    else:
        if not (c >= dl and (c - dl) <= 0.5 * atr):
            return None
        entry = dl - ENTRY_BUFFER_ATR * atr
        stop = entry + BREAKOUT_SL_ATR * atr
        direction = "SHORT"
        setup_type = "BREAKOUT"
        reason = (
            f"Wybicie Donchiana {DONCHIAN}: cena <= 0.5*ATR od najnizszego low, "
            f"wejscie ponizej dl - {ENTRY_BUFFER_ATR} ATR"
        )

    return _build_signal(setup_type, direction, df, i, entry, stop, reason)
    return _build_signal(setup_type, direction, df, i, entry, stop, reason)

# ---------------------------------------------------------------- wykrywanie

def detect(df: pd.DataFrame, i: int) -> Signal | None:
    """Wykrywa sygnał na świecy indeksie i. Priorytet: PULLBACK > BREAKOUT > INSIDE_BAR."""
    if i < DONCHIAN:
        return None

    regime = _regime(df, i)

    sig = _pullback(df, i, regime)
    if sig is not None:
        return sig

    sig = _breakout(df, i, regime)
    if sig is not None:
        return sig

    sig = _inside_bar(df, i, regime)
    if sig is not None:
        return sig

    return None


# ---------------------------------------------------------------- watch / no setup

def watch_status(df: pd.DataFrame, i: int) -> Watch:
    """Zwraca WATCH lub NO_SETUP dla świecy, na której nie ma sygnału wejścia."""
    regime = _regime(df, i)
    atr = _atr(df, i)
    c = float(df["close"].iloc[i])
    ema20 = float(df["ema20"].iloc[i])
    dc_up = float(df["donchian_upper"].iloc[i])
    dc_low = float(df["donchian_lower"].iloc[i])

    if pd.isna(atr) or atr <= 0:
        return Watch("NO_SETUP", "Brak danych ATR")

    if regime in ("UP", "DOWN") and pd.notna(ema20):
        dist_ema = abs(c - ema20)
        if dist_ema <= WATCH_PULLBACK_ATR * atr:
            return Watch(
                "WATCH",
                f"Obserwuj pullback do EMA20 ok. {ema20:.4f} (odległość {dist_ema:.2f} <= {WATCH_PULLBACK_ATR} ATR)",
            )

    if pd.notna(dc_up) and pd.notna(dc_low):
        dist_up = abs(dc_up - c)
        dist_low = abs(dc_low - c)
        if dist_up <= WATCH_BREAKOUT_ATR * atr:
            return Watch(
                "WATCH",
                f"Obserwuj wybicie Donchiana górnego ok. {dc_up:.4f} (odległość {dist_up:.2f} <= {WATCH_BREAKOUT_ATR} ATR)",
            )
        if dist_low <= WATCH_BREAKOUT_ATR * atr:
            return Watch(
                "WATCH",
                f"Obserwuj wybicie Donchiana dolnego ok. {dc_low:.4f} (odległość {dist_low:.2f} <= {WATCH_BREAKOUT_ATR} ATR)",
            )

    return Watch("NO_SETUP", "Brak warunków wejścia ani obserwacji")