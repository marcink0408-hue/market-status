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
    ICHI_ST_CONFIG,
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


# ---------------------------------------------------------------- ICHI_ST (Ichimoku Kijun + Chikou + EMA 65 + SuperTrend)


def _ichi_watch_text(direction: str, state: str) -> str | None:
    if direction == "LONG":
        return {"WATCH": "Obserwacja LONG", "WARN_1": "1. ostrzeżenie LONG", "WARN_2": "2. ostrzeżenie LONG"}.get(state)
    if direction == "SHORT":
        return {"WATCH": "Obserwacja SHORT", "WARN_1": "1. ostrzeżenie SHORT", "WARN_2": "2. ostrzeżenie SHORT"}.get(state)
    return None


def _build_ichi_signal(
    direction: str,
    df: pd.DataFrame,
    i: int,
    entry: float,
    stop: float,
    atr: float,
    reason: str,
    cfg: dict,
) -> dict | None:
    dist = abs(entry - stop)
    if dist <= 0 or atr <= 0:
        return None
    target = entry + 2.0 * dist if direction == "LONG" else entry - 2.0 * dist
    rr = 2.0
    stop_atr = dist / atr
    stop_pct = dist / entry * 100.0
    target_pct = abs(target - entry) / entry * 100.0
    order_type = "BUY_STOP" if direction == "LONG" else "SELL_STOP"
    signal_bar_date = pd.Timestamp(df.index[i]).to_pydatetime()
    valid_bars = int(cfg.get("valid_bars", 5))
    valid_until = _add_trading_days(signal_bar_date, valid_bars)
    return {
        "type": "ICHI_ST",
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


def _detect_ichi_st(df: pd.DataFrame, cfg: dict) -> dict | None:
    ic = cfg.get("ichi_st") or ICHI_ST_CONFIG
    kijun_period = int(ic.get("kijun_period", 26))
    ema_period = int(ic.get("ema_period", 65))
    st_period = int(ic.get("st_period", 17))
    st_multiplier = float(ic.get("st_multiplier", 4.0))
    max_bars = int(ic.get("max_bars", 15))
    atr_threshold = float(ic.get("atr_entry_threshold", 1.5))
    invalidate_ema_bars = int(ic.get("invalidate_ema_bars", 2))
    sl_atr_buffer = float(ic.get("sl_atr_buffer", 0.25))

    n = len(df)
    need = max(kijun_period, ema_period, st_period, 14) + 1
    if n < need:
        return None

    close = df["close"]
    kijun = indicators.kijun_sen(df, kijun_period)
    ema65 = indicators.ema(close, ema_period)
    st_df = indicators.supertrend(df, st_period, st_multiplier)
    atr14 = indicators.atr14(df, 14)
    ch = indicators.chikou_span(close)

    state = "NEUTRAL"
    direction: str | None = None
    bars_since_watch = 0
    warn1 = False
    warn2 = False
    consec_ema = 0
    entry_given = False
    prev_st_dir = None
    result_signal = None

    for i in range(n):
        c = float(close.iloc[i])
        k = float(kijun.iloc[i]) if pd.notna(kijun.iloc[i]) else None
        e = float(ema65.iloc[i]) if pd.notna(ema65.iloc[i]) else None
        st_val = float(st_df["st"].iloc[i]) if pd.notna(st_df["st"].iloc[i]) else None
        st_dir = float(st_df["dir"].iloc[i]) if pd.notna(st_df["dir"].iloc[i]) else None
        atr = float(atr14.iloc[i]) if pd.notna(atr14.iloc[i]) else None

        if k is None or e is None or st_val is None or st_dir is None or atr is None or atr <= 0:
            prev_st_dir = st_dir
            continue

        invalidated = False
        ch_val = float(ch.iloc[i])

        if state == "NEUTRAL":
            long_watch = c > k and c < e and st_dir == -1
            short_watch = c < k and c > e and st_dir == 1
            if long_watch:
                state, direction = "WATCH", "LONG"
            elif short_watch:
                state, direction = "WATCH", "SHORT"
            if state == "WATCH":
                bars_since_watch = 0
                warn1 = warn2 = False
                consec_ema = 0
                entry_given = False
        elif state in ("WATCH", "WARN_1", "WARN_2"):
            bars_since_watch += 1

            if direction == "LONG":
                cond_warn1 = k > ch_val
                cond_warn2 = (prev_st_dir is not None and prev_st_dir != 1.0 and st_dir == 1.0) and e > st_val
                entry_cond = (
                    warn1 and warn2 and (not entry_given) and k > e and k > st_val and c > k
                )
                invalid_cond = (c < st_val) or ((not entry_given) and c < e)
            else:
                cond_warn1 = k < ch_val
                cond_warn2 = (prev_st_dir is not None and prev_st_dir != -1.0 and st_dir == -1.0) and e < st_val
                entry_cond = (
                    warn1 and warn2 and (not entry_given) and k < e and k < st_val and c < k
                )
                invalid_cond = (c > st_val) or ((not entry_given) and c > e)

            if cond_warn1:
                warn1 = True
            if cond_warn2:
                warn2 = True

            if state == "WATCH":
                if warn1 and warn2:
                    state = "WARN_2"
                elif warn1:
                    state = "WARN_1"
                elif warn2:
                    state = "WARN_2"

            if entry_cond:
                state = "ENTRY"
                entry_given = True
                late_entry = abs(c - k) > atr_threshold * atr
                entry_price = k if late_entry else c
                if direction == "LONG":
                    stop = min(st_val, k) - sl_atr_buffer * atr
                else:
                    stop = max(st_val, k) + sl_atr_buffer * atr
                label = "CZEKAJ NA KOREKTĘ" if late_entry else "WEJŚCIE"
                reason = (
                    f"ICHI_ST {label} {direction}: Kijun {k:.4f}, E65 {e:.4f}, "
                    f"ST {st_val:.4f}, ATR14 {atr:.4f}, Close {c:.4f}"
                )
                result_signal = _build_ichi_signal(direction, df, i, entry_price, stop, atr, reason, cfg)

            if direction == "LONG":
                if not entry_given and c < e:
                    consec_ema += 1
                elif entry_given:
                    consec_ema = 0
                if c < st_val:
                    invalidated = True
                if (not entry_given) and consec_ema >= invalidate_ema_bars:
                    invalidated = True
            else:
                if not entry_given and c > e:
                    consec_ema += 1
                elif entry_given:
                    consec_ema = 0
                if c > st_val:
                    invalidated = True
                if (not entry_given) and consec_ema >= invalidate_ema_bars:
                    invalidated = True

            if bars_since_watch > max_bars:
                invalidated = True

        elif state == "ENTRY":
            if direction == "LONG":
                if st_dir == -1.0 or c < st_val:
                    invalidated = True
            else:
                if st_dir == 1.0 or c > st_val:
                    invalidated = True

        if invalidated:
            state = "NEUTRAL"
            direction = None
            bars_since_watch = 0
            warn1 = warn2 = False
            consec_ema = 0
            entry_given = False
            result_signal = None

        prev_st_dir = st_dir

    return {
        "signal": result_signal,
        "ichi_state": state,
        "ichi_direction": direction,
        "ichi_watch_text": _ichi_watch_text(direction, state) if direction else None,
    }


# ---------------------------------------------------------------- rejestr


# ---------------------------------------------------------------- rejestr

_STRATEGY_REGISTRY = {
    "legacy_setups": _detect_legacy,
    "S3": _detect_s3,
    "ICHI_ST": _detect_ichi_st,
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