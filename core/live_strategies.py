"""Detekcja sygnałów na żywo dla strategii z mapy live (strategy_map.json).

detect_live(strategy_name, df, cfg) zwraca dict w tym samym formacie co
asdict(setups.Signal) — czyli pola: type, direction, order_type, entry, stop,
target, rr, stop_atr, stop_pct, target_pct, valid_until, reason, signal_bar_date.

Dla S3 używana jest TA SAME funkcja detekcji co w backteście
(core.strategies.generate_s3_signals) — jedno źródło prawdy.
"""

from __future__ import annotations

from datetime import timedelta

import pandas as pd

from . import indicators
from . import setups
from . import strategies as strat_mod
from .config import (
    ATR_PERIOD,
    ENTRY_BUFFER_ATR,
    RR,
    SL_BUFFER_ATR,
    SL_MAX_ATR,
    SL_MIN_ATR,
    TIME_EXIT_BARS,
    VALID_BARS,
)
from .setups import _add_trading_days


# ---------------------------------------------------------------- helpers

def _last_idx(df: pd.DataFrame) -> int:
    return len(df) - 1


def _atr_at(df: pd.DataFrame, i: int) -> float:
    return float(df["atr14"].iloc[i])


def _ema50_at(df: pd.DataFrame, i: int) -> float:
    return float(df["ema50"].iloc[i])


def _build_signal_dict(
    setup_type: str,
    direction: str,
    df: pd.DataFrame,
    i: int,
    entry: float,
    stop: float,
    reason: str,
    valid_bars: int,
) -> dict | None:
    """Buduje dict sygnału w formacie zgodnym z asdict(setups.Signal)."""
    atr = _atr_at(df, i)
    if pd.isna(atr) or atr <= 0:
        return None

    dist = abs(entry - stop)
    if dist < SL_MIN_ATR * atr:
        if direction == "LONG":
            stop = entry - SL_MIN_ATR * atr
        else:
            stop = entry + SL_MIN_ATR * atr
    if abs(entry - stop) > SL_MAX_ATR * atr:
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
    valid_until = _add_trading_days(signal_bar_date, valid_bars)

    return {
        "type": setup_type,
        "direction": direction,
        "order_type": order_type,
        "entry": round(entry, 6),
        "stop": round(stop, 6),
        "target": round(target, 6),
        "rr": round(rr, 2),
        "stop_atr": round(stop_atr, 2),
        "stop_pct": round(stop_pct, 2),
        "target_pct": round(target_pct, 2),
        "valid_until": valid_until,
        "reason": reason,
        "signal_bar_date": signal_bar_date,
    }


# ---------------------------------------------------------------- legacy_setups

def _detect_legacy(df: pd.DataFrame, cfg: dict) -> dict | None:
    """Bieżący silnik setupów (PULLBACK / INSIDE_BAR / BREAKOUT) bez zmian."""
    i = _last_idx(df)
    if i < 20:  # DONCHIAN minimum
        return None
    sig = setups.detect(df, i)
    if sig is None:
        return None
    return {
        "type": sig.type,
        "direction": sig.direction,
        "order_type": sig.order_type,
        "entry": sig.entry,
        "stop": sig.stop,
        "target": sig.target,
        "rr": sig.rr,
        "stop_atr": sig.stop_atr,
        "stop_pct": sig.stop_pct,
        "target_pct": sig.target_pct,
        "valid_until": sig.valid_until,
        "reason": sig.reason,
        "signal_bar_date": sig.signal_bar_date,
    }


# ---------------------------------------------------------------- S3 (NR7)

def _detect_s3(df: pd.DataFrame, cfg: dict) -> dict | None:
    """S3 / NR7 — ta sama detekcja co w core.strategies.generate_s3_signals.

    Reguły (na ostatniej zamkniętej świecy t):
    - zakres High-Low najmniejszy z 7 ostatnich świec (t-6..t)
    - kierunek: Close[t] > EMA(50)[t] -> LONG, w przeciwnym razie SHORT
    - wejście: zlecenie stop na High[t] (LONG) / Low[t] (SHORT), ważne 1 świecę
    - SL = 1.5*ATR(14)[t] od poziomu wejścia, TP = 2R
    - wyjście czasowe po 20 świecach
    """
    required = {"open", "high", "low", "close", "ema50", "atr14"}
    missing = required - set(df.columns)
    if missing:
        return None

    i = _last_idx(df)
    if i < 6:  # potrzebujemy okna t-6..t
        return None

    high = df["high"]
    low = df["low"]
    close = df["close"]
    ema50 = df["ema50"]
    atr14 = df["atr14"]

    window_high = high.iloc[i - 6: i + 1]
    window_low = low.iloc[i - 6: i + 1]
    ranges = window_high - window_low
    current_range = float(high.iloc[i] - low.iloc[i])
    if current_range > float(ranges.min()) + 1e-12:
        return None

    c = float(close.iloc[i])
    e50 = float(ema50.iloc[i])
    if pd.isna(e50):
        return None

    direction = "LONG" if c > e50 else "SHORT"
    entry_level = float(high.iloc[i]) if direction == "LONG" else float(low.iloc[i])
    atr_t = float(atr14.iloc[i])
    if pd.isna(atr_t) or atr_t <= 0:
        return None

    risk = 1.5 * atr_t
    if direction == "LONG":
        stop = entry_level - risk
        target = entry_level + 2.0 * risk
    else:
        stop = entry_level + risk
        target = entry_level - 2.0 * risk

    order_type = "BUY_STOP" if direction == "LONG" else "SELL_STOP"
    setup_type = "NR7"
    reason = (
        f"NR7: zakres H-L najmniejszy z 7 ostatnich świec, "
        f"kierunek {direction} (Close {'>' if c > e50 else '<='} EMA(50)), "
        f"stop zlecenie na High[t]/Low[t], ważne 1 świecę"
    )
    signal_bar_date = pd.Timestamp(df.index[i]).to_pydatetime()
    valid_until = _add_trading_days(signal_bar_date, 1)  # ważne tylko 1 świecę

    return {
        "type": setup_type,
        "direction": direction,
        "order_type": order_type,
        "entry": round(entry_level, 6),
        "stop": round(stop, 6),
        "target": round(target, 6),
        "rr": round(2.0, 2),
        "stop_atr": round(1.5, 2),
        "stop_pct": round(abs(entry_level - stop) / entry_level * 100.0, 2),
        "target_pct": round(abs(target - entry_level) / entry_level * 100.0, 2),
        "valid_until": valid_until,
        "reason": reason,
        "signal_bar_date": signal_bar_date,
    }


# ---------------------------------------------------------------- rejestr

_STRATEGY_REGISTRY = {
    "legacy_setups": _detect_legacy,
    "S3": _detect_s3,
}


def detect_live(strategy_name: str, df: pd.DataFrame, cfg: dict) -> dict | None:
    """Wykrywa sygnał dla danej strategii na ostatniej zamkniętej świecy.

    Zwraca dict w formacie zgodnym z asdict(setups.Signal) lub None gdy brak sygnału.
    Nieznana nazwa strategii -> None (błąd nie przerywa potoku).
    """
    fn = _STRATEGY_REGISTRY.get(strategy_name)
    if fn is None:
        return None
    return fn(df, cfg)