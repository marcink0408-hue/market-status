# analysis/candle_patterns.py
# ETAP 13F-1: rejestr 33 formacji świecowych, helpery geometrii, publiczne API.
#
# Zakres tego etapu:
# - PATTERN_REGISTRY z dokładnie 33 rodzinami (8 delegatorów + 25 placeholderów)
# - wspólny schemat danych zgodny z PartialPattern (analysis/candle_partial.py)
# - ogólne helpery geometrii świec (nie modyfikują wejściowego DataFrame)
# - publiczna funkcja detect_candle_patterns(df, symbol, timeframe)
#
# Nie implementuje jeszcze detektorów 25 nowych formacji (range 13F-2..13F-4).
# Placeholdery jawnie zwracają pusty wynik — brak fałszywych wykryć.

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Callable, Optional

import pandas as pd

from analysis.candle_partial import (
    PATTERN_FALLING_THREE_METHODS,
    PATTERN_EVENING_DOJI_STAR,
    PATTERN_EVENING_STAR,
    PATTERN_MORNING_DOJI_STAR,
    PATTERN_MORNING_STAR,
    PATTERN_RISING_THREE_METHODS,
    PATTERN_THREE_BLACK_CROWS,
    PATTERN_THREE_WHITE_SOLDIERS,
    detect_partial_patterns,
)

from analysis.candles import (
    DOJI_BODY_PCT_MAX,
    BODY_SMALL_MAX,
    BODY_MEDIUM_MAX,
    WICK_SHORT_MAX,
)

from config import CANDLE_DETECT_WINDOW, CANDLE_DETECT_MARGIN

DIRECTION_BULLISH = "bullish"
DIRECTION_BEARISH = "bearish"
DIRECTION_NEUTRAL = "neutral"

KIND_SINGLE = "single"
KIND_DOUBLE = "double"
KIND_MULTI = "multi"

MODE_BULLISH = "bullish"
MODE_BEARISH = "bearish"
MODE_BOTH = "both"
MODE_NEUTRAL = "neutral"

STATUS_CANDIDATE = "CANDIDATE"
STATUS_FORMING = "FORMING"
STATUS_CONFIRMED = "CONFIRMED"
STATUS_INVALIDATED = "INVALIDATED"
STATUS_EXPIRED = "EXPIRED"

_REQUIRED_ENTRY_FIELDS = (
    "pattern_id",
    "name",
    "direction_mode",
    "candle_count",
    "kind",
    "detect_fn",
    "partial_stages",
    "requires_gap",
    "atr_sensitive",
)


def _finite(value: Any) -> Optional[float]:
    """Bezpieczna konwersja na float; zwraca None dla NaN / inf / błędnych danych."""
    try:
        v = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(v):
        return None
    return v


def candle_range(high: Any, low: Any) -> Optional[float]:
    """Zakres świecy high - low (None dla błędnych/zerowych danych)."""
    h = _finite(high)
    l = _finite(low)
    if h is None or l is None:
        return None
    if h < l:
        return None
    return h - l


def candle_body(open_: Any, close: Any) -> Optional[float]:
    """Korpus świecy abs(close - open) (None dla błędnych danych)."""
    o = _finite(open_)
    c = _finite(close)
    if o is None or c is None:
        return None
    return abs(c - o)


def candle_body_pct(open_: Any, close: Any, high: Any, low: Any) -> Optional[float]:
    """Proporcja korpusu do zakresu (None przy zakresie zerowym lub błędnych danych)."""
    rng = candle_range(high, low)
    body = candle_body(open_, close)
    if rng is None or body is None or rng == 0:
        return None
    return body / rng


def candle_upper_wick(open_: Any, close: Any, high: Any) -> Optional[float]:
    """Górny cień: high - max(open, close)."""
    o = _finite(open_)
    c = _finite(close)
    h = _finite(high)
    if o is None or c is None or h is None:
        return None
    return h - max(o, c)


def candle_lower_wick(open_: Any, close: Any, low: Any) -> Optional[float]:
    """Dolny cień: min(open, close) - low."""
    o = _finite(open_)
    c = _finite(close)
    l = _finite(low)
    if o is None or c is None or l is None:
        return None
    return min(o, c) - l


def candle_direction(open_: Any, close: Any) -> str:
    """Kierunek świecy: bullish / bearish / neutral."""
    o = _finite(open_)
    c = _finite(close)
    if o is None or c is None:
        return DIRECTION_NEUTRAL
    if c > o:
        return DIRECTION_BULLISH
    if c < o:
        return DIRECTION_BEARISH
    return DIRECTION_NEUTRAL


def levels_close(a: Any, b: Any, atr: Optional[float] = None, abs_tol: float = 1e-9) -> bool:
    """Porównanie poziomów z tolerancją.

    ATR używane wyłącznie do tolerancji relacji cenowych / zbliżonych poziomów / luk,
    nigdy do proporcji geometrycznych.
    """
    x = _finite(a)
    y = _finite(b)
    if x is None or y is None:
        return False
    if x == y:
        return True
    tol = abs_tol
    if atr is not None:
        atr_val = _finite(atr)
        if atr_val is not None and atr_val > 0:
            tol = max(tol, 0.5 * atr_val)
    return abs(x - y) <= tol


def is_valid_ohlc(open_: Any, high: Any, low: Any, close: Any) -> bool:
    """Czy dane OHLC są poprawne (finite, high>=low, high>=open/close, low<=open/close)."""
    o = _finite(open_)
    h = _finite(high)
    l = _finite(low)
    c = _finite(close)
    if o is None or h is None or l is None or c is None:
        return False
    if h < l:
        return False
    if h < o or h < c:
        return False
    if l > o or l > c:
        return False
    return True


def is_doji_by_body_pct(open_: Any, close: Any, high: Any, low: Any) -> bool:
    """Doji zgodnie z DOJI_BODY_PCT_MAX z candles.py (brak konkurencyjnej definicji)."""
    pct = candle_body_pct(open_, close, high, low)
    if pct is None:
        return False
    return pct < DOJI_BODY_PCT_MAX


# ---------------------------------------------------------------------------
# Progi geometryczne dla formacji jednoświecowych (ETAP 13F-2)
# ---------------------------------------------------------------------------

HAMMER_BODY_MAX_PCT = BODY_SMALL_MAX
HAMMER_LOWER_WICK_MIN_MULT = 2.0
HAMMER_UPPER_WICK_MAX_MULT = 0.5

SHOOTING_STAR_BODY_MAX_PCT = BODY_SMALL_MAX
SHOOTING_STAR_UPPER_WICK_MIN_MULT = 2.0
SHOOTING_STAR_LOWER_WICK_MAX_MULT = 0.5

DOJI_BODY_MAX_PCT = DOJI_BODY_PCT_MAX

DOJI_WICK_NEAR_ZERO_MAX_PCT = WICK_SHORT_MAX

SPINNING_TOP_BODY_MAX_PCT = BODY_SMALL_MAX
SPINNING_TOP_WICK_MIN_PCT = WICK_SHORT_MAX

MARUBOZU_BODY_MIN_PCT = BODY_MEDIUM_MAX
MARUBOZU_WICK_MAX_PCT = WICK_SHORT_MAX


# ---------------------------------------------------------------------------
# Progi geometryczne dla formacji dwuświecowych (ETAP 13F-3)
# ---------------------------------------------------------------------------

# Tolerancja ATR dla podobieństwa poziomów (Tweezer Bottom/Top, Matching Low)
DOUBLE_ATR_TOLERANCE_MULT = 0.5

# Minimalny udział korpusu w range dla Piercing Line / Dark Cloud Cover
DOUBLE_BODY_MIN_PCT = 0.33


# ---------------------------------------------------------------------------
# Progi geometryczne dla formacji wieloświecowych (ETAP 13F-4)
# ---------------------------------------------------------------------------

# "Wyraźna" świeca (Abandoned Baby C1/C3): korpus co najmniej 33% zakresu.
MULTI_STRONG_BODY_MIN_PCT = DOUBLE_BODY_MIN_PCT

# Three Line Strike: minimalna różnica zamknięć między kolejnymi świecami trendu
# wewnątrz wzorca, aby uznano ruch za kontynuację (unika płaskich sekwencji).
THREE_LINE_STRIKE_MIN_STEP_PCT = 0.0


# ---------------------------------------------------------------------------
# Helpery geometryczne dla detektorów jednoświecowych (ETAP 13F-2)
# ---------------------------------------------------------------------------

def _single_candle_row(df: pd.DataFrame, i: int) -> Optional[dict]:
    try:
        o = float(df["open"].iloc[i])
        h = float(df["high"].iloc[i])
        l = float(df["low"].iloc[i])
        c = float(df["close"].iloc[i])
    except (TypeError, ValueError, IndexError):
        return None
    if not all(v == v and abs(v) != float("inf") for v in (o, h, l, c)):
        return None
    if h < l or h < o or h < c or l > o or l > c:
        return None
    if "is_closed" in df.columns and not bool(df["is_closed"].iloc[i]):
        return None
    return {
        "open": o, "high": h, "low": l, "close": c,
        "index": i, "time": str(df.index[i]),
    }


def _close_position(o: float, c: float, h: float, l: float) -> Optional[str]:
    rng = h - l
    if rng <= 0:
        return None
    pos = (c - l) / rng
    if pos >= 0.66:
        return "upper"
    if pos <= 0.33:
        return "lower"
    return "middle"


def _prior_trend(df: pd.DataFrame, i: int, lookback: int = 3) -> Optional[str]:
    if i < lookback:
        return None
    up = down = 0
    for j in range(i - lookback, i):
        row = _single_candle_row(df, j)
        if not row:
            continue
        if row["close"] > row["open"]:
            up += 1
        elif row["close"] < row["open"]:
            down += 1
    if up >= lookback - 1:
        return "bullish"
    if down >= lookback - 1:
        return "bearish"
    return None


def _build_single_result(
    pattern_id: str, name: str, direction: str,
    symbol: str, timeframe: str, row: dict, description: str,
) -> dict[str, Any]:
    pid = f"{pattern_id}_{symbol}_{timeframe}_{row['time']}"
    candle = {
        "time": str(row.get("time", "")),
        "bar": int(row.get("index", -1)),
        "open": round(float(row["open"]), 5),
        "high": round(float(row["high"]), 5),
        "low": round(float(row["low"]), 5),
        "close": round(float(row["close"]), 5),
        "role": 1,
    }
    return {
        "pattern_id": pattern_id, "id": pid, "pattern": pattern_id, "name": name,
        "symbol": symbol, "timeframe": timeframe,
        "direction_mode": direction, "candle_count": 1, "kind": KIND_SINGLE,
        "direction": direction, "progress": "1/1", "recognized": 1,
        "total": 1, "status": STATUS_CONFIRMED, "candles": [candle],
        "detected_at": _utc_now_iso(), "bar_index": int(row["index"]),
        "missing_element": "Formacja jednoświecowa kompletna.",
        "expected_next": {}, "description": description,
        "confirmation_conditions": [], "invalidation_conditions": [],
        "invalidation_level": None, "next_check_on": "",
        "signal": False, "prediction": {},
    }


def _detect_hammer(
    df: pd.DataFrame, symbol: str = "", timeframe: str = "4H"
) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    for i in range(len(df)):
        row = _single_candle_row(df, i)
        if not row:
            continue
        o, h, l, c = row["open"], row["high"], row["low"], row["close"]
        rng = h - l
        if rng <= 0:
            continue
        body = abs(c - o)
        body_pct = body / rng
        upper_wick = h - max(o, c)
        lower_wick = min(o, c) - l
        upper_wick_pct = upper_wick / rng
        close_pos = _close_position(o, c, h, l)
        if body_pct >= HAMMER_BODY_MAX_PCT:
            continue
        if close_pos != "upper":
            continue
        if lower_wick < body * HAMMER_LOWER_WICK_MIN_MULT:
            continue
        if upper_wick > body * HAMMER_UPPER_WICK_MAX_MULT:
            continue
        trend = _prior_trend(df, i)
        if trend != DIRECTION_BEARISH:
            continue
        results.append(_build_single_result(
            "hammer", "Hammer", DIRECTION_BULLISH, symbol, timeframe, row,
            "Hammer: mały korpus w górnej części, długi dolny cień (≥2× korpus), krótki górny cień. Wymagany wcześniejszy trend: bearish.",
        ))
    return results


def _detect_shooting_star(
    df: pd.DataFrame, symbol: str = "", timeframe: str = "4H"
) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    for i in range(len(df)):
        row = _single_candle_row(df, i)
        if not row:
            continue
        o, h, l, c = row["open"], row["high"], row["low"], row["close"]
        rng = h - l
        if rng <= 0:
            continue
        body = abs(c - o)
        body_pct = body / rng
        upper_wick = h - max(o, c)
        lower_wick = min(o, c) - l
        close_pos = _close_position(o, c, h, l)
        if body_pct >= SHOOTING_STAR_BODY_MAX_PCT:
            continue
        if close_pos != "lower":
            continue
        if upper_wick < body * SHOOTING_STAR_UPPER_WICK_MIN_MULT:
            continue
        if lower_wick > body * SHOOTING_STAR_LOWER_WICK_MAX_MULT:
            continue
        trend = _prior_trend(df, i)
        if trend != DIRECTION_BULLISH:
            continue
        results.append(_build_single_result(
            "shooting_star", "Shooting Star", DIRECTION_BEARISH, symbol, timeframe, row,
            "Shooting Star: mały korpus w dolnej części, długi górny cień (≥2× korpus), krótki dolny cień. Wymagany wcześniejszy trend: bullish.",
        ))
    return results


def _detect_doji(
    df: pd.DataFrame, symbol: str = "", timeframe: str = "4H"
) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    for i in range(len(df)):
        row = _single_candle_row(df, i)
        if not row:
            continue
        o, h, l, c = row["open"], row["high"], row["low"], row["close"]
        rng = h - l
        if rng <= 0:
            continue
        body_pct = candle_body_pct(o, c, h, l)
        if body_pct is None or body_pct >= DOJI_BODY_MAX_PCT:
            continue
        results.append(_build_single_result(
            "doji", "Doji", DIRECTION_NEUTRAL, symbol, timeframe, row,
            "Doji: korpus < 5% zakresu (DOJI_BODY_PCT_MAX).",
        ))
    return results


def _detect_inverted_hammer(
    df: pd.DataFrame, symbol: str = "", timeframe: str = "4H"
) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    for i in range(len(df)):
        row = _single_candle_row(df, i)
        if not row:
            continue
        o, h, l, c = row["open"], row["high"], row["low"], row["close"]
        rng = h - l
        if rng <= 0:
            continue
        body = abs(c - o)
        body_pct = body / rng
        upper_wick = h - max(o, c)
        lower_wick = min(o, c) - l
        close_pos = _close_position(o, c, h, l)
        if body_pct >= SHOOTING_STAR_BODY_MAX_PCT:
            continue
        if close_pos != "lower":
            continue
        if upper_wick < body * SHOOTING_STAR_UPPER_WICK_MIN_MULT:
            continue
        if lower_wick > body * SHOOTING_STAR_LOWER_WICK_MAX_MULT:
            continue
        trend = _prior_trend(df, i)
        if trend != DIRECTION_BEARISH:
            continue
        results.append(_build_single_result(
            "inverted_hammer", "Inverted Hammer", DIRECTION_BULLISH, symbol, timeframe, row,
            "Inverted Hammer: geometria identyczna z Shooting Star. Wymagany wcześniejszy trend: bearish.",
        ))
    return results


def _detect_hanging_man(
    df: pd.DataFrame, symbol: str = "", timeframe: str = "4H"
) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    for i in range(len(df)):
        row = _single_candle_row(df, i)
        if not row:
            continue
        o, h, l, c = row["open"], row["high"], row["low"], row["close"]
        rng = h - l
        if rng <= 0:
            continue
        body = abs(c - o)
        body_pct = body / rng
        upper_wick = h - max(o, c)
        lower_wick = min(o, c) - l
        upper_wick_pct = upper_wick / rng
        close_pos = _close_position(o, c, h, l)
        if body_pct >= HAMMER_BODY_MAX_PCT:
            continue
        if close_pos != "upper":
            continue
        if lower_wick < body * HAMMER_LOWER_WICK_MIN_MULT:
            continue
        if upper_wick > body * HAMMER_UPPER_WICK_MAX_MULT:
            continue
        trend = _prior_trend(df, i)
        if trend != DIRECTION_BULLISH:
            continue
        results.append(_build_single_result(
            "hanging_man", "Hanging Man", DIRECTION_BEARISH, symbol, timeframe, row,
            "Hanging Man: geometria identyczna z Hammerem. Wymagany wcześniejszy trend: bullish.",
        ))
    return results


def _detect_dragonfly_doji(
    df: pd.DataFrame, symbol: str = "", timeframe: str = "4H"
) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    for i in range(len(df)):
        row = _single_candle_row(df, i)
        if not row:
            continue
        o, h, l, c = row["open"], row["high"], row["low"], row["close"]
        rng = h - l
        if rng <= 0:
            continue
        body_pct = candle_body_pct(o, c, h, l)
        if body_pct is None or body_pct >= DOJI_BODY_MAX_PCT:
            continue
        close_pos = _close_position(o, c, h, l)
        upper_wick = h - max(o, c)
        lower_wick = min(o, c) - l
        upper_wick_pct = upper_wick / rng
        lower_wick_pct = lower_wick / rng
        if close_pos != "upper":
            continue
        if upper_wick_pct > DOJI_WICK_NEAR_ZERO_MAX_PCT:
            continue
        if lower_wick_pct <= DOJI_WICK_NEAR_ZERO_MAX_PCT:
            continue
        results.append(_build_single_result(
            "dragonfly_doji", "Dragonfly Doji", DIRECTION_BULLISH, symbol, timeframe, row,
            "Dragonfly Doji: Doji z korpusem blisko góry, długim dolnym cieniem i praktycznie bez górnego cienia.",
        ))
    return results


def _detect_gravestone_doji(
    df: pd.DataFrame, symbol: str = "", timeframe: str = "4H"
) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    for i in range(len(df)):
        row = _single_candle_row(df, i)
        if not row:
            continue
        o, h, l, c = row["open"], row["high"], row["low"], row["close"]
        rng = h - l
        if rng <= 0:
            continue
        body_pct = candle_body_pct(o, c, h, l)
        if body_pct is None or body_pct >= DOJI_BODY_MAX_PCT:
            continue
        close_pos = _close_position(o, c, h, l)
        upper_wick = h - max(o, c)
        lower_wick = min(o, c) - l
        upper_wick_pct = upper_wick / rng
        lower_wick_pct = lower_wick / rng
        if close_pos != "lower":
            continue
        if lower_wick_pct > DOJI_WICK_NEAR_ZERO_MAX_PCT:
            continue
        if upper_wick_pct <= DOJI_WICK_NEAR_ZERO_MAX_PCT:
            continue
        results.append(_build_single_result(
            "gravestone_doji", "Gravestone Doji", DIRECTION_BEARISH, symbol, timeframe, row,
            "Gravestone Doji: Doji z korpusem blisko dołu, długim górnym cieniem i praktycznie bez dolnego cienia.",
        ))
    return results


def _detect_spinning_top(
    df: pd.DataFrame, symbol: str = "", timeframe: str = "4H"
) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    for i in range(len(df)):
        row = _single_candle_row(df, i)
        if not row:
            continue
        o, h, l, c = row["open"], row["high"], row["low"], row["close"]
        rng = h - l
        if rng <= 0:
            continue
        body = abs(c - o)
        body_pct = body / rng
        upper_wick = h - max(o, c)
        lower_wick = min(o, c) - l
        upper_wick_pct = upper_wick / rng
        lower_wick_pct = lower_wick / rng
        if body_pct >= SPINNING_TOP_BODY_MAX_PCT:
            continue
        if body_pct < DOJI_BODY_MAX_PCT:
            continue
        if upper_wick_pct <= SPINNING_TOP_WICK_MIN_PCT:
            continue
        if lower_wick_pct <= SPINNING_TOP_WICK_MIN_PCT:
            continue
        results.append(_build_single_result(
            "spinning_top", "Spinning Top", DIRECTION_NEUTRAL, symbol, timeframe, row,
            "Spinning Top: mały korpus (nie Doji), dwa wyraźne cienie po obu stronach.",
        ))
    return results


def _detect_marubozu(
    df: pd.DataFrame, symbol: str = "", timeframe: str = "4H"
) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    for i in range(len(df)):
        row = _single_candle_row(df, i)
        if not row:
            continue
        o, h, l, c = row["open"], row["high"], row["low"], row["close"]
        rng = h - l
        if rng <= 0:
            continue
        body = abs(c - o)
        body_pct = body / rng
        upper_wick = h - max(o, c)
        lower_wick = min(o, c) - l
        upper_wick_pct = upper_wick / rng
        lower_wick_pct = lower_wick / rng
        if body_pct < MARUBOZU_BODY_MIN_PCT:
            continue
        if upper_wick_pct > MARUBOZU_WICK_MAX_PCT:
            continue
        if lower_wick_pct > MARUBOZU_WICK_MAX_PCT:
            continue
        direction = DIRECTION_BULLISH if c > o else DIRECTION_BEARISH
        results.append(_build_single_result(
            "marubozu", "Marubozu", direction, symbol, timeframe, row,
            f"Marubozu: korpus ≥ 66% zakresu, cienie < 15% każdy. Kierunek: {direction}.",
        ))
    return results


# ---------------------------------------------------------------------------
# Helpery dla detektorów dwuświecowych (ETAP 13F-3)
# ---------------------------------------------------------------------------

def _double_candle_row(df: pd.DataFrame, i: int) -> Optional[dict]:
    """Pobiera parę kolejnych zamkniętych świec (i-1, i) lub None."""
    if i < 1:
        return None
    r1 = _single_candle_row(df, i - 1)
    r2 = _single_candle_row(df, i)
    if not r1 or not r2:
        return None
    return {"c1": r1, "c2": r2}


def _atr(df: pd.DataFrame, i: int, period: int = 14) -> Optional[float]:
    """Określa ATR (średni True Range) do świecy i włącznie.

    Zwraca None przy braku danych, zerowym, NaN lub nieskończonym ATR.
    """
    try:
        start = max(0, i - period + 1)
        trs: list[float] = []
        for j in range(start, i + 1):
            row = _single_candle_row(df, j)
            if not row:
                continue
            h = row["high"]
            l = row["low"]
            c = row["close"]
            prev_c = float(df["close"].iloc[j - 1]) if j > 0 else c
            tr = max(h - l, abs(h - prev_c), abs(l - prev_c))
            trs.append(tr)
        if not trs:
            return None
        atr = sum(trs) / len(trs)
        if not math.isfinite(atr) or atr <= 0:
            return None
        return atr
    except Exception:
        return None


def _build_double_result(
    pattern_id: str, name: str, direction: str,
    symbol: str, timeframe: str, c1: dict, c2: dict, description: str,
) -> dict[str, Any]:
    """Buduje wynik zgodny z PartialPattern dla formacji dwuświecowej."""
    pid = f"{pattern_id}_{symbol}_{timeframe}_{c1['time']}"
    candles = [
        {
            "time": str(c1.get("time", "")),
            "bar": int(c1.get("index", -1)),
            "open": round(float(c1["open"]), 5),
            "high": round(float(c1["high"]), 5),
            "low": round(float(c1["low"]), 5),
            "close": round(float(c1["close"]), 5),
            "role": 1,
        },
        {
            "time": str(c2.get("time", "")),
            "bar": int(c2.get("index", -1)),
            "open": round(float(c2["open"]), 5),
            "high": round(float(c2["high"]), 5),
            "low": round(float(c2["low"]), 5),
            "close": round(float(c2["close"]), 5),
            "role": 2,
        },
    ]
    return {
        "pattern_id": pattern_id, "id": pid, "pattern": pattern_id, "name": name,
        "symbol": symbol, "timeframe": timeframe,
        "direction_mode": direction, "candle_count": 2, "kind": KIND_DOUBLE,
        "direction": direction, "progress": "2/2", "recognized": 2,
        "total": 2, "status": STATUS_CONFIRMED, "candles": candles,
        "detected_at": _utc_now_iso(), "bar_index": int(c2["index"]),
        "missing_element": "Formacja dwuświecowa kompletna.",
        "expected_next": {}, "description": description,
        "confirmation_conditions": [], "invalidation_conditions": [],
        "invalidation_level": None, "next_check_on": "",
        "signal": False, "prediction": {},
    }


def _build_multi_result(
    pattern_id: str,
    name: str,
    direction: str,
    symbol: str,
    timeframe: str,
    candles: list[dict],
    description: str,
) -> dict[str, Any]:
    """Buduje wynik zgodny z PartialPattern dla formacji wieloświecowej.

    Liczba świec wynika z listy candles (3 lub 4). bar_index to ostatnia
    świeca wzorca (potwierdzenie). pid opiera się na czasie pierwszej świecy.
    """
    count = len(candles)
    pid = f"{pattern_id}_{symbol}_{timeframe}_{candles[0]['time']}"
    candle_list = [
        {
            "time": str(c.get("time", "")),
            "bar": int(c.get("index", -1)),
            "open": round(float(c["open"]), 5),
            "high": round(float(c["high"]), 5),
            "low": round(float(c["low"]), 5),
            "close": round(float(c["close"]), 5),
            "role": idx + 1,
        }
        for idx, c in enumerate(candles)
    ]
    return {
        "pattern_id": pattern_id,
        "id": pid,
        "pattern": pattern_id,
        "name": name,
        "symbol": symbol,
        "timeframe": timeframe,
        "direction_mode": direction,
        "candle_count": count,
        "kind": KIND_MULTI,
        "direction": direction,
        "progress": f"{count}/{count}",
        "recognized": count,
        "total": count,
        "status": STATUS_CONFIRMED,
        "candles": candle_list,
        "detected_at": _utc_now_iso(),
        "bar_index": int(candles[-1]["index"]),
        "missing_element": "Formacja wieloświecowa kompletna.",
        "expected_next": {},
        "description": description,
        "confirmation_conditions": [],
        "invalidation_conditions": [],
        "invalidation_level": None,
        "next_check_on": "",
        "signal": False,
        "prediction": {},
    }


# ---------------------------------------------------------------------------
# Detektory formacji dwuświecowych (ETAP 13F-3)
# ---------------------------------------------------------------------------

def _detect_bullish_engulfing(
    df: pd.DataFrame, symbol: str = "", timeframe: str = "4H"
) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    for i in range(1, len(df)):
        rows = _double_candle_row(df, i)
        if not rows:
            continue
        c1, c2 = rows["c1"], rows["c2"]
        o1, c1_ = c1["open"], c1["close"]
        o2, c2_ = c2["open"], c2["close"]
        if c1_ >= o1 or c2_ <= o2:
            continue
        if o2 <= c1_ and c2_ >= o1:
            results.append(_build_double_result(
                "bullish_engulfing", "Bullish Engulfing", DIRECTION_BULLISH,
                symbol, timeframe, c1, c2,
                "Bullish Engulfing: pierwsza świeca spadkowa, druga wzrostowa, korpus drugiej obejmuje korpus pierwszej.",
            ))
    return results


def _detect_bearish_engulfing(
    df: pd.DataFrame, symbol: str = "", timeframe: str = "4H"
) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    for i in range(1, len(df)):
        rows = _double_candle_row(df, i)
        if not rows:
            continue
        c1, c2 = rows["c1"], rows["c2"]
        o1, c1_ = c1["open"], c1["close"]
        o2, c2_ = c2["open"], c2["close"]
        if c1_ <= o1 or c2_ >= o2:
            continue
        if o2 >= c1_ and c2_ <= o1:
            results.append(_build_double_result(
                "bearish_engulfing", "Bearish Engulfing", DIRECTION_BEARISH,
                symbol, timeframe, c1, c2,
                "Bearish Engulfing: pierwsza świeca wzrostowa, druga spadkowa, korpus drugiej obejmuje korpus pierwszej.",
            ))
    return results


def _detect_piercing_line(
    df: pd.DataFrame, symbol: str = "", timeframe: str = "4H"
) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    for i in range(1, len(df)):
        rows = _double_candle_row(df, i)
        if not rows:
            continue
        c1, c2 = rows["c1"], rows["c2"]
        o1, h1, l1, c1_ = c1["open"], c1["high"], c1["low"], c1["close"]
        o2, c2_ = c2["open"], c2["close"]
        if c1_ >= o1:
            continue
        rng1 = h1 - l1
        if rng1 <= 0 or (o1 - c1_) / rng1 < DOUBLE_BODY_MIN_PCT:
            continue
        if c2_ <= o2:
            continue
        if o2 >= c1_:
            continue
        mid1 = (o1 + c1_) / 2.0
        if not (c2_ > mid1 and c2_ < o1):
            continue
        results.append(_build_double_result(
            "piercing_line", "Piercing Line", DIRECTION_BULLISH,
            symbol, timeframe, c1, c2,
            "Piercing Line: pierwsza spadkowa z dużym korpusem, druga wzrostowa otwierająca się poniżej zamknięcia C1 i zamykająca powyżej środka korpusu C1, ale poniżej otwarcia C1.",
        ))
    return results


def _detect_dark_cloud_cover(
    df: pd.DataFrame, symbol: str = "", timeframe: str = "4H"
) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    for i in range(1, len(df)):
        rows = _double_candle_row(df, i)
        if not rows:
            continue
        c1, c2 = rows["c1"], rows["c2"]
        o1, h1, l1, c1_ = c1["open"], c1["high"], c1["low"], c1["close"]
        o2, c2_ = c2["open"], c2["close"]
        if c1_ <= o1:
            continue
        rng1 = h1 - l1
        if rng1 <= 0 or (c1_ - o1) / rng1 < DOUBLE_BODY_MIN_PCT:
            continue
        if c2_ >= o2:
            continue
        if o2 <= c1_:
            continue
        mid1 = (o1 + c1_) / 2.0
        if not (c2_ < mid1 and c2_ > o1):
            continue
        results.append(_build_double_result(
            "dark_cloud_cover", "Dark Cloud Cover", DIRECTION_BEARISH,
            symbol, timeframe, c1, c2,
            "Dark Cloud Cover: pierwsza wzrostowa z dużym korpusem, druga spadkowa otwierająca się powyżej zamknięcia C1 i zamykająca poniżej środka korpusu C1, ale powyżej otwarcia C1.",
        ))
    return results


def _detect_bullish_harami(
    df: pd.DataFrame, symbol: str = "", timeframe: str = "4H"
) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    for i in range(1, len(df)):
        rows = _double_candle_row(df, i)
        if not rows:
            continue
        c1, c2 = rows["c1"], rows["c2"]
        o1, h1, l1, c1_ = c1["open"], c1["high"], c1["low"], c1["close"]
        o2, c2_ = c2["open"], c2["close"]
        if c1_ >= o1:
            continue
        rng1 = h1 - l1
        if rng1 <= 0 or (o1 - c1_) / rng1 < DOUBLE_BODY_MIN_PCT:
            continue
        lo2, hi2 = min(o2, c2_), max(o2, c2_)
        if lo2 < c1_ or hi2 > o1:
            continue
        results.append(_build_double_result(
            "bullish_harami", "Bullish Harami", DIRECTION_BULLISH,
            symbol, timeframe, c1, c2,
            "Bullish Harami: pierwsza świeca spadkowa z dużym korpusem, korpus drugiej świecy mieści się w całości wewnątrz korpusu pierwszej.",
        ))
    return results


def _detect_bearish_harami(
    df: pd.DataFrame, symbol: str = "", timeframe: str = "4H"
) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    for i in range(1, len(df)):
        rows = _double_candle_row(df, i)
        if not rows:
            continue
        c1, c2 = rows["c1"], rows["c2"]
        o1, h1, l1, c1_ = c1["open"], c1["high"], c1["low"], c1["close"]
        o2, c2_ = c2["open"], c2["close"]
        if c1_ <= o1:
            continue
        rng1 = h1 - l1
        if rng1 <= 0 or (c1_ - o1) / rng1 < DOUBLE_BODY_MIN_PCT:
            continue
        lo2, hi2 = min(o2, c2_), max(o2, c2_)
        if lo2 < o1 or hi2 > c1_:
            continue
        results.append(_build_double_result(
            "bearish_harami", "Bearish Harami", DIRECTION_BEARISH,
            symbol, timeframe, c1, c2,
            "Bearish Harami: pierwsza świeca wzrostowa z dużym korpusem, korpus drugiej świecy mieści się w całości wewnątrz korpusu pierwszej.",
        ))
    return results


def _detect_tweezer_bottom(
    df: pd.DataFrame, symbol: str = "", timeframe: str = "4H"
) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    for i in range(1, len(df)):
        rows = _double_candle_row(df, i)
        if not rows:
            continue
        c1, c2 = rows["c1"], rows["c2"]
        o1, l1, c1_ = c1["open"], c1["low"], c1["close"]
        o2, l2, c2_ = c2["open"], c2["low"], c2["close"]
        if c1_ >= o1 or c2_ <= o2:
            continue
        atr = _atr(df, i)
        if atr is None:
            continue
        if not levels_close(l1, l2, atr=atr, abs_tol=DOUBLE_ATR_TOLERANCE_MULT * atr):
            continue
        results.append(_build_double_result(
            "tweezer_bottom", "Tweezer Bottom", DIRECTION_BULLISH,
            symbol, timeframe, c1, c2,
            "Tweezer Bottom: pierwsza spadkowa, druga wzrostowa, minima zbliżone w ramach tolerancji ATR.",
        ))
    return results


def _detect_tweezer_top(
    df: pd.DataFrame, symbol: str = "", timeframe: str = "4H"
) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    for i in range(1, len(df)):
        rows = _double_candle_row(df, i)
        if not rows:
            continue
        c1, c2 = rows["c1"], rows["c2"]
        o1, h1, c1_ = c1["open"], c1["high"], c1["close"]
        o2, h2, c2_ = c2["open"], c2["high"], c2["close"]
        if c1_ <= o1 or c2_ >= o2:
            continue
        atr = _atr(df, i)
        if atr is None:
            continue
        if not levels_close(h1, h2, atr=atr, abs_tol=DOUBLE_ATR_TOLERANCE_MULT * atr):
            continue
        results.append(_build_double_result(
            "tweezer_top", "Tweezer Top", DIRECTION_BEARISH,
            symbol, timeframe, c1, c2,
            "Tweezer Top: pierwsza wzrostowa, druga spadkowa, maxima zbliżone w ramach tolerancji ATR.",
        ))
    return results


def _detect_matching_low(
    df: pd.DataFrame, symbol: str = "", timeframe: str = "4H"
) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    for i in range(1, len(df)):
        rows = _double_candle_row(df, i)
        if not rows:
            continue
        c1, c2 = rows["c1"], rows["c2"]
        o1, c1_ = c1["open"], c1["close"]
        o2, c2_ = c2["open"], c2["close"]
        if c1_ >= o1 or c2_ >= o2:
            continue
        atr = _atr(df, i)
        if atr is None:
            continue
        if not levels_close(c1_, c2_, atr=atr, abs_tol=DOUBLE_ATR_TOLERANCE_MULT * atr):
            continue
        results.append(_build_double_result(
            "matching_low", "Matching Low", DIRECTION_BULLISH,
            symbol, timeframe, c1, c2,
            "Matching Low: dwie kolejne świece spadkowe, zamknięcia zbliżone w ramach tolerancji ATR.",
        ))
    return results


def _detect_kicking(
    df: pd.DataFrame, symbol: str = "", timeframe: str = "4H"
) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    for i in range(1, len(df)):
        rows = _double_candle_row(df, i)
        if not rows:
            continue
        c1, c2 = rows["c1"], rows["c2"]
        o1, h1, l1, c1_ = c1["open"], c1["high"], c1["low"], c1["close"]
        o2, h2, l2, c2_ = c2["open"], c2["high"], c2["low"], c2["close"]

        rng1 = h1 - l1
        rng2 = h2 - l2
        if rng1 <= 0 or rng2 <= 0:
            continue

        body1 = abs(c1_ - o1)
        body2 = abs(c2_ - o2)
        body1_pct = body1 / rng1
        body2_pct = body2 / rng2
        upper_wick1_pct = (h1 - max(o1, c1_)) / rng1
        lower_wick1_pct = (min(o1, c1_) - l1) / rng1
        upper_wick2_pct = (h2 - max(o2, c2_)) / rng2
        lower_wick2_pct = (min(o2, c2_) - l2) / rng2

        if body1_pct < MARUBOZU_BODY_MIN_PCT:
            continue
        if upper_wick1_pct > MARUBOZU_WICK_MAX_PCT or lower_wick1_pct > MARUBOZU_WICK_MAX_PCT:
            continue
        if body2_pct < MARUBOZU_BODY_MIN_PCT:
            continue
        if upper_wick2_pct > MARUBOZU_WICK_MAX_PCT or lower_wick2_pct > MARUBOZU_WICK_MAX_PCT:
            continue

        dir1 = DIRECTION_BULLISH if c1_ > o1 else DIRECTION_BEARISH
        dir2 = DIRECTION_BULLISH if c2_ > o2 else DIRECTION_BEARISH
        if dir1 == dir2:
            continue

        if dir1 == DIRECTION_BEARISH and dir2 == DIRECTION_BULLISH:
            if o2 <= h1:
                continue
            direction = DIRECTION_BULLISH
        else:
            if o2 >= l1:
                continue
            direction = DIRECTION_BEARISH

        results.append(_build_double_result(
            "kicking", "Kicking", direction,
            symbol, timeframe, c1, c2,
            f"Kicking: dwie świece Marubozu o przeciwnych kierunkach z rzeczywistą luką cenową między korpusami. Kierunek: {direction}.",
        ))
    return results


# ---------------------------------------------------------------------------
# Detektory formacji wieloświecowych (ETAP 13F-4)
# ---------------------------------------------------------------------------

def _three_rows(df: pd.DataFrame, i: int) -> Optional[list[dict]]:
    """Pobiera trzy kolejne zamknięte świece (i-2, i-1, i) lub None."""
    if i < 2:
        return None
    rows = [_single_candle_row(df, j) for j in (i - 2, i - 1, i)]
    if any(r is None for r in rows):
        return None
    return rows


def _four_rows(df: pd.DataFrame, i: int) -> Optional[list[dict]]:
    """Pobiera cztery kolejne zamknięte świece (i-3, i-2, i-1, i) lub None."""
    if i < 3:
        return None
    rows = [_single_candle_row(df, j) for j in (i - 3, i - 2, i - 1, i)]
    if any(r is None for r in rows):
        return None
    return rows


def _strong_body(o: float, c: float, h: float, l: float) -> bool:
    """Czy świeca ma wyraźny (duży) korpus względem zakresu."""
    rng = h - l
    if rng <= 0:
        return False
    return abs(c - o) / rng >= MULTI_STRONG_BODY_MIN_PCT


def _body_inside(o1: float, c1: float, o2: float, c2: float) -> bool:
    """Czy korpus świecy 2 mieści się w całości w korpusie świecy 1."""
    lo1, hi1 = min(o1, c1), max(o1, c1)
    lo2, hi2 = min(o2, c2), max(o2, c2)
    return lo2 >= lo1 and hi2 <= hi1


def _body_engulfs(o1: float, c1: float, o2: float, c2: float) -> bool:
    """Czy korpus świecy 2 obejmuje w całości korpus świecy 1."""
    lo1, hi1 = min(o1, c1), max(o1, c1)
    lo2, hi2 = min(o2, c2), max(o2, c2)
    return lo2 <= lo1 and hi2 >= hi1


def _gap_up(c1: dict, c2: dict) -> bool:
    """Rzeczywista luka: pełny zakres c2 poniżej pełnego zakresu c1."""
    return c2["high"] < c1["low"]


def _gap_down(c1: dict, c2: dict) -> bool:
    """Rzeczywista luka: pełny zakres c2 powyżej pełnego zakresu c1."""
    return c2["low"] > c1["high"]


def _detect_three_inside_up(
    df: pd.DataFrame, symbol: str = "", timeframe: str = "4H"
) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    for i in range(2, len(df)):
        rows = _three_rows(df, i)
        if not rows:
            continue
        c1, c2, c3 = rows
        o1, c1_ = c1["open"], c1["close"]
        o2, c2_ = c2["open"], c2["close"]
        o3, c3_ = c3["open"], c3["close"]
        if c1_ >= o1:
            continue
        if not _body_inside(o1, c1_, o2, c2_):
            continue
        if c3_ <= o3 or c3_ <= o1:
            continue
        results.append(_build_multi_result(
            "three_inside_up", "Three Inside Up", DIRECTION_BULLISH,
            symbol, timeframe, [c1, c2, c3],
            "Three Inside Up: spadkowa C1, Inside Bar C2 wewnątrz korpusu C1, wzrostowa C3 zamykająca się powyżej otwarcia C1.",
        ))
    return results


def _detect_three_inside_down(
    df: pd.DataFrame, symbol: str = "", timeframe: str = "4H"
) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    for i in range(2, len(df)):
        rows = _three_rows(df, i)
        if not rows:
            continue
        c1, c2, c3 = rows
        o1, c1_ = c1["open"], c1["close"]
        o2, c2_ = c2["open"], c2["close"]
        o3, c3_ = c3["open"], c3["close"]
        if c1_ <= o1:
            continue
        if not _body_inside(o1, c1_, o2, c2_):
            continue
        if c3_ >= o3 or c3_ >= o1:
            continue
        results.append(_build_multi_result(
            "three_inside_down", "Three Inside Down", DIRECTION_BEARISH,
            symbol, timeframe, [c1, c2, c3],
            "Three Inside Down: wzrostowa C1, Inside Bar C2 wewnątrz korpusu C1, spadkowa C3 zamykająca się poniżej otwarcia C1.",
        ))
    return results


def _detect_three_outside_up(
    df: pd.DataFrame, symbol: str = "", timeframe: str = "4H"
) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    for i in range(2, len(df)):
        rows = _three_rows(df, i)
        if not rows:
            continue
        c1, c2, c3 = rows
        o1, c1_ = c1["open"], c1["close"]
        o2, c2_ = c2["open"], c2["close"]
        o3, c3_ = c3["open"], c3["close"]
        if c1_ >= o1:
            continue
        if c2_ <= o2 or not _body_engulfs(o1, c1_, o2, c2_):
            continue
        if c3_ <= o3 or c3_ <= c2_:
            continue
        results.append(_build_multi_result(
            "three_outside_up", "Three Outside Up", DIRECTION_BULLISH,
            symbol, timeframe, [c1, c2, c3],
            "Three Outside Up: spadkowa C1, wzrostowa C2 obejmująca korpus C1, wzrostowa C3 zamykająca się powyżej zamknięcia C2.",
        ))
    return results


def _detect_three_outside_down(
    df: pd.DataFrame, symbol: str = "", timeframe: str = "4H"
) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    for i in range(2, len(df)):
        rows = _three_rows(df, i)
        if not rows:
            continue
        c1, c2, c3 = rows
        o1, c1_ = c1["open"], c1["close"]
        o2, c2_ = c2["open"], c2["close"]
        o3, c3_ = c3["open"], c3["close"]
        if c1_ <= o1:
            continue
        if c2_ >= o2 or not _body_engulfs(o1, c1_, o2, c2_):
            continue
        if c3_ >= o3 or c3_ >= c2_:
            continue
        results.append(_build_multi_result(
            "three_outside_down", "Three Outside Down", DIRECTION_BEARISH,
            symbol, timeframe, [c1, c2, c3],
            "Three Outside Down: wzrostowa C1, spadkowa C2 obejmująca korpus C1, spadkowa C3 zamykająca się poniżej zamknięcia C2.",
        ))
    return results


def _detect_three_line_strike(
    df: pd.DataFrame, symbol: str = "", timeframe: str = "4H"
) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    for i in range(3, len(df)):
        rows = _four_rows(df, i)
        if not rows:
            continue
        c1, c2, c3, c4 = rows
        o1, c1_ = c1["open"], c1["close"]
        o2, c2_ = c2["open"], c2["close"]
        o3, c3_ = c3["open"], c3["close"]
        o4, c4_ = c4["open"], c4["close"]

        # Wcześniejszy trend na świecach PRZED wzorcem (przed C1).
        prior = _prior_trend(df, i - 3)
        if prior is None:
            continue

        # Wariant wzrostowy: trend spadkowy przed wzorcem, 3× wzrostowe z
        # rosnącymi zamknięciami, cuarta spadkowa objęła trzy korpusy.
        if prior == DIRECTION_BEARISH:
            if not (c1_ > o1 and c2_ > o2 and c3_ > o3):
                continue
            if not (c1_ < c2_ < c3_):
                continue
            if c4_ >= o4:
                continue
            if not (o4 > c3_ and c4_ < o1):
                continue
            results.append(_build_multi_result(
                "three_line_strike", "Three Line Strike", DIRECTION_BULLISH,
                symbol, timeframe, [c1, c2, c3, c4],
                "Three Line Strike (bullish): wcześniejszy trend spadkowy, 3 wzrostowe z rosnącymi zamknięciami, cuarta spadkowa objęła trzy korpusy.",
            ))
            continue

        # Wariant spadkowy: trend wzrostowy przed wzorcem, 3× spadkowe z
        # malejącymi zamknięciami, cuarta wzrostowa objęła trzy korpusy.
        if prior == DIRECTION_BULLISH:
            if not (c1_ < o1 and c2_ < o2 and c3_ < o3):
                continue
            if not (c1_ > c2_ > c3_):
                continue
            if c4_ <= o4:
                continue
            if not (o4 < c3_ and c4_ > o1):
                continue
            results.append(_build_multi_result(
                "three_line_strike", "Three Line Strike", DIRECTION_BEARISH,
                symbol, timeframe, [c1, c2, c3, c4],
                "Three Line Strike (bearish): wcześniejszy trend wzrostowy, 3 spadkowe z malejącymi zamknięciami, cuarta wzrostowa objęła trzy korpusy.",
            ))
    return results


def _detect_abandoned_baby(
    df: pd.DataFrame, symbol: str = "", timeframe: str = "4H"
) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    for i in range(2, len(df)):
        rows = _three_rows(df, i)
        if not rows:
            continue
        c1, c2, c3 = rows
        o1, h1, l1, c1_ = c1["open"], c1["high"], c1["low"], c1["close"]
        o2, h2, l2, c2_ = c2["open"], c2["high"], c2["low"], c2["close"]
        o3, h3, l3, c3_ = c3["open"], c3["high"], c3["low"], c3["close"]

        # C2 musi być Doji zgodnie z definicją projektu.
        if not is_doji_by_body_pct(o2, c2_, h2, l2):
            continue

        # Wariant wzrostowy: C1 spadkowa wyraźna, luka C2 poniżej C1,
        # C3 wzrostowa wyraźna, luka C3 powyżej C2.
        if (c1_ < o1 and _strong_body(o1, c1_, h1, l1)
                and _gap_up(c1, c2)
                and c3_ > o3 and _strong_body(o3, c3_, h3, l3)
                and _gap_down(c2, c3)):
            results.append(_build_multi_result(
                "abandoned_baby", "Abandoned Baby", DIRECTION_BULLISH,
                symbol, timeframe, [c1, c2, c3],
                "Abandoned Baby (bullish): spadkowa C1, Doji C2 z luką poniżej C1, wzrostowa C3 z luką powyżej C2.",
            ))
            continue

        # Wariant spadkowy: C1 wzrostowa wyraźna, luka C2 powyżej C1,
        # C3 spadkowa wyraźna, luka C3 poniżej C2.
        if (c1_ > o1 and _strong_body(o1, c1_, h1, l1)
                and _gap_down(c1, c2)
                and c3_ < o3 and _strong_body(o3, c3_, h3, l3)
                and _gap_up(c2, c3)):
            results.append(_build_multi_result(
                "abandoned_baby", "Abandoned Baby", DIRECTION_BEARISH,
                symbol, timeframe, [c1, c2, c3],
                "Abandoned Baby (bearish): wzrostowa C1, Doji C2 z luką powyżej C1, spadkowa C3 z luką poniżej C2.",
            ))
    return results


@dataclass
class PatternEntry:
    pattern_id: str
    name: str
    direction_mode: str
    candle_count: int
    kind: str
    detect_fn: Callable[[pd.DataFrame, str, str], list[dict[str, Any]]]
    partial_stages: list[str]
    requires_gap: bool
    atr_sensitive: bool


def _placeholder_detect(
    df: pd.DataFrame, symbol: str = "", timeframe: str = "4H"
) -> list[dict[str, Any]]:
    """Placeholder detektora niezaimplementowanej formacji.

    Jawnie nieaktywny — zwraca pusty wynik, brak fałszywych wykryć.
    Implementacja właściwa w kolejnych podetapach (13F-2..13F-4).
    """
    return []


def _delegate_partial_detect(
    pattern_id: str,
) -> Callable[[pd.DataFrame, str, str], list[dict[str, Any]]]:
    """Tworzy delegatora do istniejącej logiki candle_partial.py dla 8 rodzin.

    Nie kopiuje ani nie duplikuje detekcji — wywołuje detect_partial_patterns
    i filtruje wyniki po pattern_id. Zachowuje dotychczasowe id i pola bez utraty.
    Nie wprowadza ABANDONED do lifecycle tych ośmiu rodzin.
    """

    def detect(
        df: pd.DataFrame, symbol: str = "", timeframe: str = "4H"
    ) -> list[dict[str, Any]]:
        results = detect_partial_patterns(df, symbol=symbol, timeframe=timeframe)
        out: list[dict[str, Any]] = []
        for r in results:
            if r.get("pattern") == pattern_id:
                r = dict(r)  # kopia — nie mutuj źródła
                r["pattern_id"] = pattern_id
                out.append(r)
        return out

    return detect


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _make_entry(
    pattern_id: str,
    name: str,
    direction_mode: str,
    candle_count: int,
    kind: str,
    detect_fn: Callable[[pd.DataFrame, str, str], list[dict[str, Any]]],
    partial_stages: list[str],
    requires_gap: bool,
    atr_sensitive: bool,
) -> PatternEntry:
    return PatternEntry(
        pattern_id=pattern_id,
        name=name,
        direction_mode=direction_mode,
        candle_count=candle_count,
        kind=kind,
        detect_fn=detect_fn,
        partial_stages=list(partial_stages),
        requires_gap=bool(requires_gap),
        atr_sensitive=bool(atr_sensitive),
    )


# Osiem istniejących rodzin — delegatorzy do candle_partial.py (bez regresji).
_DELEGATED = {
    PATTERN_THREE_WHITE_SOLDIERS: "Three White Soldiers",
    PATTERN_THREE_BLACK_CROWS: "Three Black Crows",
    PATTERN_MORNING_STAR: "Morning Star",
    PATTERN_MORNING_DOJI_STAR: "Morning Doji Star",
    PATTERN_EVENING_STAR: "Evening Star",
    PATTERN_EVENING_DOJI_STAR: "Evening Doji Star",
    PATTERN_RISING_THREE_METHODS: "Rising Three Methods",
    PATTERN_FALLING_THREE_METHODS: "Falling Three Methods",
}

_DELEGATED_STAGES = {
    PATTERN_THREE_WHITE_SOLDIERS: ["1/3", "2/3", "3/3"],
    PATTERN_THREE_BLACK_CROWS: ["1/3", "2/3", "3/3"],
    PATTERN_MORNING_STAR: ["1/3", "2/3", "3/3"],
    PATTERN_MORNING_DOJI_STAR: ["1/3", "2/3", "3/3"],
    PATTERN_EVENING_STAR: ["1/3", "2/3", "3/3"],
    PATTERN_EVENING_DOJI_STAR: ["1/3", "2/3", "3/3"],
    PATTERN_RISING_THREE_METHODS: ["1/5", "2/5", "3/5", "4/5", "5/5"],
    PATTERN_FALLING_THREE_METHODS: ["1/5", "2/5", "3/5", "4/5", "5/5"],
}

_PATTERN_COUNT = 33

PATTERN_REGISTRY: dict[str, PatternEntry] = {}

# Jednoświecowe — 9 (rejestr z detektorami z 13F-2)
_SINGLE = [
    ("hammer", "Hammer", MODE_BULLISH, 1, KIND_SINGLE, [], False, False, _detect_hammer),
    ("shooting_star", "Shooting Star", MODE_BEARISH, 1, KIND_SINGLE, [], False, False, _detect_shooting_star),
    ("doji", "Doji", MODE_NEUTRAL, 1, KIND_SINGLE, [], False, True, _detect_doji),
    ("inverted_hammer", "Inverted Hammer", MODE_BULLISH, 1, KIND_SINGLE, [], False, False, _detect_inverted_hammer),
    ("hanging_man", "Hanging Man", MODE_BEARISH, 1, KIND_SINGLE, [], False, False, _detect_hanging_man),
    ("dragonfly_doji", "Dragonfly Doji", MODE_BULLISH, 1, KIND_SINGLE, [], False, True, _detect_dragonfly_doji),
    ("gravestone_doji", "Gravestone Doji", MODE_BEARISH, 1, KIND_SINGLE, [], False, True, _detect_gravestone_doji),
    ("spinning_top", "Spinning Top", MODE_NEUTRAL, 1, KIND_SINGLE, [], False, False, _detect_spinning_top),
    ("marubozu", "Marubozu", MODE_BOTH, 1, KIND_SINGLE, [], False, False, _detect_marubozu),
]
for pid, name, mode, count, kind, stages, gap, atr, detect_fn in _SINGLE:
    PATTERN_REGISTRY[pid] = _make_entry(
        pid, name, mode, count, kind, detect_fn, stages, gap, atr
    )

# Dwświecowe — 10 (rzeczywiste detektory, ETAP 13F-3)
_DOUBLE_DETECTORS = {
    "bullish_engulfing": _detect_bullish_engulfing,
    "bearish_engulfing": _detect_bearish_engulfing,
    "piercing_line": _detect_piercing_line,
    "dark_cloud_cover": _detect_dark_cloud_cover,
    "bullish_harami": _detect_bullish_harami,
    "bearish_harami": _detect_bearish_harami,
    "tweezer_bottom": _detect_tweezer_bottom,
    "tweezer_top": _detect_tweezer_top,
    "matching_low": _detect_matching_low,
    "kicking": _detect_kicking,
}

_DOUBLE = [
    ("bullish_engulfing", "Bullish Engulfing", MODE_BULLISH, 2, KIND_DOUBLE, [], False, False),
    ("bearish_engulfing", "Bearish Engulfing", MODE_BEARISH, 2, KIND_DOUBLE, [], False, False),
    ("piercing_line", "Piercing Line", MODE_BULLISH, 2, KIND_DOUBLE, [], False, False),
    ("dark_cloud_cover", "Dark Cloud Cover", MODE_BEARISH, 2, KIND_DOUBLE, [], False, False),
    ("bullish_harami", "Bullish Harami", MODE_BULLISH, 2, KIND_DOUBLE, [], False, False),
    ("bearish_harami", "Bearish Harami", MODE_BEARISH, 2, KIND_DOUBLE, [], False, False),
    ("tweezer_bottom", "Tweezer Bottom", MODE_BULLISH, 2, KIND_DOUBLE, [], True, False),
    ("tweezer_top", "Tweezer Top", MODE_BEARISH, 2, KIND_DOUBLE, [], True, False),
    ("matching_low", "Matching Low", MODE_BULLISH, 2, KIND_DOUBLE, [], True, False),
    ("kicking", "Kicking", MODE_BOTH, 2, KIND_DOUBLE, [], True, False),
]
for pid, name, mode, count, kind, stages, gap, atr in _DOUBLE:
    detect_fn = _DOUBLE_DETECTORS.get(pid, _placeholder_detect)
    PATTERN_REGISTRY[pid] = _make_entry(
        pid, name, mode, count, kind, detect_fn, stages, gap, atr
    )

# Trzy- i wieloświecowe — 14 (8 delegatorów + 6 placeholderów)
_MULTI = [
    ("morning_star", "Morning Star", MODE_BULLISH, 3, KIND_MULTI, ["1/3", "2/3", "3/3"], False, False),
    ("evening_star", "Evening Star", MODE_BEARISH, 3, KIND_MULTI, ["1/3", "2/3", "3/3"], False, False),
    ("morning_doji_star", "Morning Doji Star", MODE_BULLISH, 3, KIND_MULTI, ["1/3", "2/3", "3/3"], False, True),
    ("evening_doji_star", "Evening Doji Star", MODE_BEARISH, 3, KIND_MULTI, ["1/3", "2/3", "3/3"], False, True),
    ("three_white_soldiers", "Three White Soldiers", MODE_BULLISH, 3, KIND_MULTI, ["1/3", "2/3", "3/3"], False, False),
    ("three_black_crows", "Three Black Crows", MODE_BEARISH, 3, KIND_MULTI, ["1/3", "2/3", "3/3"], False, False),
    ("three_inside_up", "Three Inside Up", MODE_BULLISH, 3, KIND_MULTI, [], False, False),
    ("three_inside_down", "Three Inside Down", MODE_BEARISH, 3, KIND_MULTI, [], False, False),
    ("three_outside_up", "Three Outside Up", MODE_BULLISH, 3, KIND_MULTI, [], False, False),
    ("three_outside_down", "Three Outside Down", MODE_BEARISH, 3, KIND_MULTI, [], False, False),
    ("rising_three_methods", "Rising Three Methods", MODE_BULLISH, 5, KIND_MULTI, ["1/5", "2/5", "3/5", "4/5", "5/5"], False, False),
    ("falling_three_methods", "Falling Three Methods", MODE_BEARISH, 5, KIND_MULTI, ["1/5", "2/5", "3/5", "4/5", "5/5"], False, False),
    ("three_line_strike", "Three Line Strike", MODE_BOTH, 4, KIND_MULTI, [], False, False),
    ("abandoned_baby", "Abandoned Baby", MODE_BOTH, 3, KIND_MULTI, [], True, True),
]
_MULTI_DETECTORS = {
    "three_inside_up": _detect_three_inside_up,
    "three_inside_down": _detect_three_inside_down,
    "three_outside_up": _detect_three_outside_up,
    "three_outside_down": _detect_three_outside_down,
    "three_line_strike": _detect_three_line_strike,
    "abandoned_baby": _detect_abandoned_baby,
}

for pid, name, mode, count, kind, stages, gap, atr in _MULTI:
    if pid in _DELEGATED:
        detect_fn = _delegate_partial_detect(pid)
        name = _DELEGATED[pid]
    else:
        detect_fn = _MULTI_DETECTORS.get(pid, _placeholder_detect)
    PATTERN_REGISTRY[pid] = _make_entry(
        pid, name, mode, count, kind, detect_fn, stages, gap, atr
    )

if len(PATTERN_REGISTRY) != _PATTERN_COUNT:
    raise RuntimeError(f"PATTERN_REGISTRY ma {len(PATTERN_REGISTRY)} wpisów, oczekiwano {_PATTERN_COUNT}")


# ---------------------------------------------------------------------------
# Publiczne API
# ---------------------------------------------------------------------------

def detect_candle_patterns(
    df: pd.DataFrame,
    symbol: str = "",
    timeframe: str = "4H",
    window: int | None = None,
    margin: int | None = None,
) -> list[dict[str, Any]]:
    """Wykrywa formacje świecowe zgodnie z PATTERN_REGISTRY.

    Na tym etapie:
    - 8 istniejących rodzin delegowane do candle_partial.py (bez regresji)
    - 25 nowych rodzin jako placeholdery — zwracają pusty wynik (brak wykryć)
    - nie używa otwartej świecy do potwierdzania formacji
    - brak lookahead; niezależność instrumentów i interwałów
    - nie modyfikuje wejściowego DataFrame

    `window` ogranicza analizę do ostatnich `window + margin` świec (optymalizacja).
    Gdy nie podano, używa wartości z config (CANDLE_DETECT_WINDOW /
    CANDLE_DETECT_MARGIN). Gdy podano, indeksy wyników (bar, bar_index)
    są przesuwane o offset, aby pozostać zgodne z pełną serią.
    Znaczniki czasu (time) są niezmienione.
    """
    if window is None:
        window = CANDLE_DETECT_WINDOW
    if margin is None:
        margin = CANDLE_DETECT_MARGIN

    if df is None or not isinstance(df, pd.DataFrame) or df.empty:
        return []

    offset = 0
    if window is not None and margin >= 0 and len(df) > window + margin:
        start = len(df) - window - margin
        df = df.iloc[start:].copy()
        offset = start

    results: list[dict[str, Any]] = []
    for entry in PATTERN_REGISTRY.values():
        try:
            detected = entry.detect_fn(df, symbol=symbol, timeframe=timeframe)
        except Exception:
            # Błąd w detektorze nie może psuć całego wykrywania.
            continue
        if detected:
            results.extend(detected)

    # Przesuń indeksy o offset, by wyniki były zgodne z pełną serią.
    if offset:
        for r in results:
            if r.get("bar") is not None:
                r["bar"] = int(r["bar"]) + offset
            if r.get("bar_index") is not None:
                r["bar_index"] = int(r["bar_index"]) + offset
            for c in r.get("candles") or []:
                if c.get("bar") is not None:
                    c["bar"] = int(c["bar"]) + offset
    return results


def get_pattern_entry(pattern_id: str) -> Optional[PatternEntry]:
    """Zwraca wpis rejestru dla danego pattern_id lub None."""
    return PATTERN_REGISTRY.get(pattern_id)


def list_pattern_ids() -> list[str]:
    """Zwraca listę wszystkich pattern_id w rejestrze."""
    return list(PATTERN_REGISTRY.keys())





