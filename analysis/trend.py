# analysis/trend.py — kierunek trendu (Faza 2, specyfikacja F3-LITE pkt 2-3).
# Jedyny źródło kierunku w F3-LITE. Nie zmienia opublikowanego `decision` (tryb SHADOW).
from __future__ import annotations

from typing import Any

import pandas as pd

from analysis.sr_zones import detect_swings
from config import TREND_MIN_BARS, TREND_MIN_SWING_ATR

EMA_FAST = 50
EMA_SLOW = 200


def _atr(df: pd.DataFrame, period: int = 14) -> float | None:
    if df is None or len(df) < period + 1:
        return None
    high, low, close = df["high"], df["low"], df["close"]
    tr = pd.concat([
        high - low,
        (high - close.shift()).abs(),
        (low - close.shift()).abs(),
    ], axis=1).max(axis=1)
    val = tr.rolling(period).mean().iloc[-1]
    return float(val) if not pd.isna(val) else None


def _ema(close: pd.Series, span: int) -> float | None:
    if close is None or len(close) < span:
        return None
    val = close.ewm(span=span, adjust=False).mean().iloc[-1]
    return float(val) if not pd.isna(val) else None


def analyze_trend(
    df: pd.DataFrame | None,
    symbol: str,
    timeframe: str,
    atr: float | None = None,
) -> dict[str, Any]:
    """Ocenia trend dla jednego interwału na potwierdzonych swingach (brak lookahead).

    Zwraca dict: trend, data_ok, last_swing_high, last_swing_low, bos,
    swing_count, ema50, ema200, reason, timeframe, symbol.
    """
    result: dict[str, Any] = {
        "symbol": symbol,
        "timeframe": timeframe,
        "trend": "UNKNOWN",
        "data_ok": False,
        "last_swing_high": None,
        "last_swing_low": None,
        "bos": False,
        "swing_count": 0,
        "ema50": None,
        "ema200": None,
        "reason": "",
    }
    if df is None or df.empty:
        result["reason"] = f"Brak danych {timeframe}"
        return result
    if len(df) < TREND_MIN_BARS:
        result["reason"] = f"Za mało danych {timeframe} ({len(df)} < {TREND_MIN_BARS})"
        return result

    close = df["close"]
    result["ema50"] = _ema(close, EMA_FAST)
    result["ema200"] = _ema(close, EMA_SLOW) if len(df) >= EMA_SLOW else None

    atr_value = atr if atr is not None else _atr(df)
    min_swing = TREND_MIN_SWING_ATR * atr_value if (atr_value and atr_value > 0) else 0.0

    swings = detect_swings(df, timeframe, symbol)  # potwierdzone, posortowane po czasie
    # Filtr szumu: pomiń swingi mniejsze niż próg (różnica do poprzedniego swing opposing).
    significant: list[dict] = []
    for s in swings:
        if min_swing > 0 and significant:
            opp = [x for x in significant if x["type"] != s["type"]]
            if opp:
                last_opp = opp[-1]
                if abs(s["price"] - last_opp["price"]) < min_swing:
                    continue  # szum
        significant.append(s)

    highs = [s for s in significant if s["type"] == "HIGH"]
    lows = [s for s in significant if s["type"] == "LOW"]
    result["swing_count"] = len(significant)

    last_close = float(close.iloc[-1])
    trend = "UNKNOWN"
    reason = ""

    # Deduplicate swing levels: kolejne swingi tego samego typu w tej samej cenie
    # reprezentują jeden poziom. Porównujemy ostatnie dwa DYSTYNKTNE poziomy.
    def _distinct_levels(swings_list: list[dict]) -> list[float]:
        levels: list[float] = []
        for s in swings_list:
            p = s["price"]
            if not levels or abs(p - levels[-1]) > 1e-9:
                levels.append(p)
        return levels

    high_levels = _distinct_levels(highs)
    low_levels = _distinct_levels(lows)

    if len(high_levels) >= 2 and len(low_levels) >= 2:
        h1, h2 = high_levels[-2], high_levels[-1]
        l1, l2 = low_levels[-2], low_levels[-1]
        hh = h2 > h1
        hl = l2 > l1
        lh = h2 < h1
        ll = l2 < l1
        if hh and hl:
            trend = "UP"
            reason = "Wyższe szczyty i wyższe dołki"
        elif lh and ll:
            trend = "DOWN"
            reason = "Niższe szczyty i niższe dołki"
        else:
            trend = "RANGE"
            reason = "Brak jasnej sekwencji HH/HL lub LH/LL"
    else:
        trend = "UNKNOWN"
        reason = f"Za mało swingów {timeframe} (H={len(high_levels)}, L={len(low_levels)})"

    result["trend"] = trend
    result["data_ok"] = trend != "UNKNOWN"
    result["last_swing_high"] = high_levels[-1] if high_levels else None
    result["last_swing_low"] = low_levels[-1] if low_levels else None

    # BOS = zamknięcie (nie knot) poza ostatnim potwierdzonym swingiem w kierunku trendu.
    bos = False
    if trend == "UP" and result["last_swing_high"] is not None:
        bos = last_close > result["last_swing_high"]
    elif trend == "DOWN" and result["last_swing_low"] is not None:
        bos = last_close < result["last_swing_low"]
    result["bos"] = bos

    return result


def direction_v2(
    trend_1d: str,
    trend_4h: str,
    ok_1d: bool,
    ok_4h: bool,
) -> tuple[str, str | None, str]:
    """Kierunek handlowy wyłącznie ze struktury 1D i 4H (bez punktów).

    Zwraca (direction, conviction, reason) po polsku.
    """
    if not ok_1d or not ok_4h:
        return "BRAK", None, "Brak lub nieaktualne dane 1D/4H"

    if trend_1d == "UP" and trend_4h == "UP":
        return "LONG", "wysoka", "1D UP + 4H UP"
    if trend_1d == "DOWN" and trend_4h == "DOWN":
        return "SHORT", "wysoka", "1D DOWN + 4H DOWN"
    if trend_1d == "RANGE" and trend_4h in ("UP", "DOWN"):
        return ("LONG" if trend_4h == "UP" else "SHORT"), "niska", "1D RANGE, kierunek 4H"
    if trend_1d in ("UP", "DOWN") and trend_4h == "RANGE":
        return "BRAK", None, "1D kierunkowy, 4H w zakresie"
    if trend_1d == "RANGE" and trend_4h == "RANGE":
        return "BRAK", None, "1D i 4H w zakresie (boczne)"
    # 1D przeciwne do 4H
    return "BRAK", None, "1D i 4H przeciwnie"