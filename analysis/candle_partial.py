# analysis/candle_partial.py
# ETAP 13C: rozpoznawanie nieukończonych (częściowych) formacji świecowych.
#
# Wykrywa częściowe struktury (1/3, 2/3, 1/5-4/5) wyłącznie na zamkniętych świecach.
# Nie generuje sygnałów LONG/SHORT. Nie wymaga osobnego pliku stanu — statusy są
# odtwarzane deterministycznie z dostępnych danych OHLC przy każdym uruchomieniu.
#
# Brak lookahead: otwarta ostatnia świeca nigdy nie jest elementem formacji.
# Elementy formacji muszą wystąpić na kolejnych zamkniętych świecach bez przerw.

from __future__ import annotations

from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from typing import Any, Optional

import pandas as pd

from analysis.candles import (
    classify_body,
    classify_wick,
    DOJI_BODY_PCT_MAX,
    BODY_VERY_SMALL_MAX,
    BODY_SMALL_MAX,
    BODY_MEDIUM_MAX,
)

TF_SECONDS = {"1H": 3600, "4H": 4 * 3600, "1D": 24 * 3600}

STATUS_CANDIDATE = "CANDIDATE"
STATUS_FORMING = "FORMING"
STATUS_CONFIRMED = "CONFIRMED"
STATUS_INVALIDATED = "INVALIDATED"
STATUS_EXPIRED = "EXPIRED"

DIRECTION_BULLISH = "bullish"
DIRECTION_BEARISH = "bearish"
DIRECTION_NEUTRAL = "neutral"

PATTERN_THREE_WHITE_SOLDIERS = "three_white_soldiers"
PATTERN_THREE_BLACK_CROWS = "three_black_crows"
PATTERN_MORNING_STAR = "morning_star"
PATTERN_MORNING_DOJI_STAR = "morning_doji_star"
PATTERN_EVENING_STAR = "evening_star"
PATTERN_EVENING_DOJI_STAR = "evening_doji_star"
PATTERN_RISING_THREE_METHODS = "rising_three_methods"
PATTERN_FALLING_THREE_METHODS = "falling_three_methods"

PATTERN_NAMES = {
    PATTERN_THREE_WHITE_SOLDIERS: "Three White Soldiers",
    PATTERN_THREE_BLACK_CROWS: "Three Black Crows",
    PATTERN_MORNING_STAR: "Morning Star",
    PATTERN_MORNING_DOJI_STAR: "Morning Doji Star",
    PATTERN_EVENING_STAR: "Evening Star",
    PATTERN_EVENING_DOJI_STAR: "Evening Doji Star",
    PATTERN_RISING_THREE_METHODS: "Rising Three Methods",
    PATTERN_FALLING_THREE_METHODS: "Falling Three Methods",
}

PATTERN_TOTAL = {
    PATTERN_THREE_WHITE_SOLDIERS: 3,
    PATTERN_THREE_BLACK_CROWS: 3,
    PATTERN_MORNING_STAR: 3,
    PATTERN_MORNING_DOJI_STAR: 3,
    PATTERN_EVENING_STAR: 3,
    PATTERN_EVENING_DOJI_STAR: 3,
    PATTERN_RISING_THREE_METHODS: 5,
    PATTERN_FALLING_THREE_METHODS: 5,
}

MIN_HISTORY_BARS = 30
MAX_AGE_THREE_METHODS = 10


@dataclass
class PartialPattern:
    id: str
    pattern: str
    name: str
    symbol: str
    timeframe: str
    direction: str
    progress: str
    recognized: int
    total: int
    status: str
    candles: list[dict] = field(default_factory=list)
    detected_at: str = ""
    bar_index: int = -1
    missing_element: str = ""
    expected_next: dict = field(default_factory=dict)
    description: str = ""
    confirmation_conditions: list[str] = field(default_factory=list)
    invalidation_conditions: list[str] = field(default_factory=list)
    invalidation_level: Optional[float] = None
    next_check_on: str = ""
    signal: bool = False

    def to_dict(self) -> dict:
        d = asdict(self)
        if d.get("invalidation_level") is not None:
            d["invalidation_level"] = round(float(d["invalidation_level"]), 5)
        return d


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _next_check_on(bar_time: str, timeframe: str) -> str:
    try:
        stamp = pd.Timestamp(bar_time)
        if stamp.tzinfo is None:
            stamp = stamp.tz_localize("UTC")
        else:
            stamp = stamp.tz_convert("UTC")
        end_time = stamp + pd.Timedelta(seconds=TF_SECONDS.get(timeframe, 3600))
        return end_time.strftime("%Y-%m-%dT%H:%M:%SZ")
    except Exception:
        return _utc_now_iso()


def _body_ratio(c: float, o: float, h: float, l: float) -> float:
    rng = h - l
    if rng <= 0:
        return 0.0
    return abs(c - o) / rng


def _is_bullish(c: float, o: float) -> bool:
    return c > o


def _is_bearish(c: float, o: float) -> bool:
    return c < o


def _is_doji(o: float, c: float, h: float, l: float) -> bool:
    rng = h - l
    if rng <= 0:
        return False
    return abs(c - o) / rng < DOJI_BODY_PCT_MAX


def _close_location(c: float, o: float, h: float, l: float) -> Optional[str]:
    rng = h - l
    if rng <= 0:
        return None
    pos = (c - l) / rng
    if pos >= 0.66:
        return "upper"
    if pos <= 0.33:
        return "lower"
    return "middle"


def _candle_row(df: pd.DataFrame, i: int) -> Optional[dict]:
    try:
        o = float(df["open"].iloc[i])
        h = float(df["high"].iloc[i])
        l = float(df["low"].iloc[i])
        c = float(df["close"].iloc[i])
    except (TypeError, ValueError, IndexError):
        return None
    if not all(v == v and abs(v) != float("inf") for v in (o, h, l, c)):
        return None
    return {"open": o, "high": h, "low": l, "close": c, "index": i, "time": str(df.index[i])}


def _pattern_id(pattern: str, symbol: str, timeframe: str, first_candle_time: str) -> str:
    return f"{pattern}_{symbol}_{timeframe}_{first_candle_time}"


def _detect_three_soldiers_crows(df, symbol, timeframe, bullish):
    results = []
    n = len(df)
    if n < 3:
        return results
    pattern = PATTERN_THREE_WHITE_SOLDIERS if bullish else PATTERN_THREE_BLACK_CROWS
    direction = DIRECTION_BULLISH if bullish else DIRECTION_BEARISH
    for end in range(2, n):
        r1 = _candle_row(df, end - 2)
        r2 = _candle_row(df, end - 1)
        r3 = _candle_row(df, end)
        if not r1 or not r2 or not r3:
            continue
        if "is_closed" in df.columns:
            if not bool(df["is_closed"].iloc[end - 2]) or not bool(df["is_closed"].iloc[end - 1]) or not bool(df["is_closed"].iloc[end]):
                continue
        o1, h1, l1, c1 = r1["open"], r1["high"], r1["low"], r1["close"]
        o2, h2, l2, c2 = r2["open"], r2["high"], r2["low"], r2["close"]
        o3, h3, l3, c3 = r3["open"], r3["high"], r3["low"], r3["close"]
        rng1 = h1 - l1
        if rng1 <= 0:
            continue
        br1 = _body_ratio(c1, o1, h1, l1)
        br2 = _body_ratio(c2, o2, h2, l2)
        br3 = _body_ratio(c3, o3, h3, l3)
        dir_ok1 = _is_bullish(c1, o1) if bullish else _is_bearish(c1, o1)
        dir_ok2 = _is_bullish(c2, o2) if bullish else _is_bearish(c2, o2)
        dir_ok3 = _is_bullish(c3, o3) if bullish else _is_bearish(c3, o3)
        if not (dir_ok1 and br1 >= 0.5):
            continue
        open_in_body_2 = (min(o1, c1) <= o2 <= max(o1, c1))
        close_up_2 = (c2 > c1) if bullish else (c2 < c1)
        if dir_ok2 and br2 >= 0.5 and open_in_body_2 and close_up_2:
            open_in_body_3 = (min(o2, c2) <= o3 <= max(o2, c2))
            close_up_3 = (c3 > c2) if bullish else (c3 < c2)
            if dir_ok3 and br3 >= 0.5 and open_in_body_3 and close_up_3:
                results.append(_build_confirmed_3(pattern, symbol, timeframe, direction,
                    [r1, r2, r3], end, o1, h1, l1, c1, bullish))
            else:
                _emit_partial_3(results, pattern, symbol, timeframe, direction, 2, 3,
                    [r1, r2, r3], end, o1, h1, l1, c1, [r1, r2], bullish)
        else:
            _emit_partial_3(results, pattern, symbol, timeframe, direction, 1, 3,
                [r1, r2, r3], end, o1, h1, l1, c1, [r1], bullish)
    return results


def _emit_partial_3(results, pattern, symbol, timeframe, direction, recognized, total,
                    all_rows, end_index, o1, h1, l1, c1, recognized_candles, bullish):
    first_bar_time = str(recognized_candles[0].get("time", ""))
    pid = _pattern_id(pattern, symbol, timeframe, first_bar_time)
    progress = f"{recognized}/{total}"
    status = STATUS_FORMING if recognized < total else STATUS_CONFIRMED
    results.append(PartialPattern(
        id=pid,
        pattern=pattern,
        name=PATTERN_NAMES[pattern],
        symbol=symbol,
        timeframe=timeframe,
        direction=direction,
        progress=progress,
        recognized=recognized,
        total=total,
        status=status,
        candles=[{
            "time": str(r.get("time", "")),
            "bar": int(r.get("index", -1)),
            "open": round(float(r["open"]), 5),
            "high": round(float(r["high"]), 5),
            "low": round(float(r["low"]), 5),
            "close": round(float(r["close"]), 5),
            "role": idx + 1,
        } for idx, r in enumerate(recognized_candles)],
        detected_at=_utc_now_iso(),
        bar_index=end_index,
        missing_element=_missing_desc_3(pattern, recognized, bullish),
        expected_next=_expected_next_3(pattern, recognized, bullish),
        description=_desc_3(pattern, recognized, direction),
        confirmation_conditions=_confirm_cond_3(pattern, recognized, bullish),
        invalidation_conditions=[], invalidation_level=None,
        next_check_on=_next_check_on(first_bar_time, timeframe) if first_bar_time else "",
        signal=False,
    ))


def _build_confirmed_3(pattern, symbol, timeframe, direction, rows, end_index,
                       o1, h1, l1, c1, bullish):
    first_bar_time = str(rows[0].get("time", ""))
    pid = _pattern_id(pattern, symbol, timeframe, first_bar_time)
    return PartialPattern(
        id=pid,
        pattern=pattern,
        name=PATTERN_NAMES[pattern],
        symbol=symbol,
        timeframe=timeframe,
        direction=direction,
        progress="3/3",
        recognized=3,
        total=3,
        status=STATUS_CONFIRMED,
        candles=[{
            "time": str(r.get("time", "")),
            "bar": int(r.get("index", -1)),
            "open": round(float(r["open"]), 5),
            "high": round(float(r["high"]), 5),
            "low": round(float(r["low"]), 5),
            "close": round(float(r["close"]), 5),
            "role": idx + 1,
        } for idx, r in enumerate(rows)],
        detected_at=_utc_now_iso(),
        bar_index=end_index,
        missing_element="Formacja kompletna — wszystkie 3 świece rozpoznane.",
        expected_next={},
        description=_desc_3(pattern, 3, direction),
        confirmation_conditions=_confirm_cond_3(pattern, 3, bullish),
        invalidation_conditions=[], invalidation_level=None,
        next_check_on="",
        signal=False,
    )


def _missing_desc_3(pattern, recognized, bullish):
    if pattern == PATTERN_THREE_WHITE_SOLDIERS:
        if recognized == 1:
            return "2. świeca wzrostowa — otwiera się w korpusie 1. świecy, zamyka wyżej niż 1., duży korpus (≥50% range)."
        if recognized == 2:
            return "3. świeca wzrostowa — otwiera się w korpusie 2. świecy, zamyka wyżej niż 2., duży korpus (≥50% range)."
        return "Formacja kompletna."
    if pattern == PATTERN_THREE_BLACK_CROWS:
        if recognized == 1:
            return "2. świeca spadkowa — otwiera się w korpusie 1. świecy, zamyka niżej niż 1., duży korpus (≥50% range)."
        if recognized == 2:
            return "3. świeca spadkowa — otwiera się w korpusie 2. świecy, zamyka niżej niż 2., duży korpus (≥50% range)."
        return "Formacja kompletna."
    return ""


def _expected_next_3(pattern, recognized, bullish):
    if pattern == PATTERN_THREE_WHITE_SOLDIERS:
        if recognized in (1, 2):
            return {"direction": "bullish", "body": "large", "open_within_prev_body": True, "close_above_previous_close": True}
        return {}
    if pattern == PATTERN_THREE_BLACK_CROWS:
        if recognized in (1, 2):
            return {"direction": "bearish", "body": "large", "open_within_prev_body": True, "close_below_previous_close": True}
        return {}
    return {}


def _desc_3(pattern, recognized, direction):
    dir_pl = "wzrostowa" if direction == "bullish" else "spadkowa"
    if recognized == 1:
        return f"Rozpoznano 1 z 3 świec {PATTERN_NAMES.get(pattern, pattern)} — pierwsza świeca {dir_pl} z dużym korpusem."
    if recognized == 2:
        return f"Rozpoznano 2 z 3 świec {PATTERN_NAMES.get(pattern, pattern)} — dwie kolejne świece {dir_pl} z rosnącymi/malejącymi zamknięciami."
    return f"Formacja {PATTERN_NAMES.get(pattern, pattern)} kompletna — 3 świece {dir_pl} spełniają wszystkie warunki geometryczne."


def _confirm_cond_3(pattern, recognized, bullish):
    if recognized == 3:
        if pattern == PATTERN_THREE_WHITE_SOLDIERS:
            return ["3. świeca zamknięta wzrostowo z dużym korpusem (≥50% range)", "otwarcie w korpusie 2. świecy", "zamknięcie powyżej zamknięcia 2. świecy"]
        if pattern == PATTERN_THREE_BLACK_CROWS:
            return ["3. świeca zamknięta spadkowo z dużym korpusem (≥50% range)", "otwarcie w korpusie 2. świecy", "zamknięcie poniżej zamknięcia 2. świecy"]
        return []
    if recognized == 2:
        if pattern == PATTERN_THREE_WHITE_SOLDIERS:
            return ["3. świeca wzrostowa z dużym korpusem", "otwarcie w korpusie 2. świecy", "zamknięcie powyżej zamknięcia 2. świecy"]
        if pattern == PATTERN_THREE_BLACK_CROWS:
            return ["3. świeca spadkowa z dużym korpusem", "otwarcie w korpusie 2. świecy", "zamknięcie poniżej zamknięcia 2. świecy"]
        return []
    if recognized == 1:
        if pattern == PATTERN_THREE_WHITE_SOLDIERS:
            return ["2. świeca wzrostowa z dużym korpusem", "otwarcie w korpusie 1. świecy", "zamknięcie powyżej zamknięcia 1. świecy"]
        if pattern == PATTERN_THREE_BLACK_CROWS:
            return ["2. świeca spadkowa z dużym korpusem", "otwarcie w korpusie 1. świecy", "zamknięcie poniżej zamknięcia 1. świecy"]
        return []
    return []


def _prior_trend_down(df, end_idx):
    if end_idx < 3:
        return False
    l1 = float(df["low"].iloc[end_idx - 1])
    l2 = float(df["low"].iloc[end_idx - 2])
    l3 = float(df["low"].iloc[end_idx - 3])
    return l2 < l3 and l1 < l2


def _prior_trend_up(df, end_idx):
    if end_idx < 3:
        return False
    h1 = float(df["high"].iloc[end_idx - 1])
    h2 = float(df["high"].iloc[end_idx - 2])
    h3 = float(df["high"].iloc[end_idx - 3])
    return h2 > h3 and h1 > h2


def _detect_star_patterns(df, symbol, timeframe, bullish):
    results = []
    n = len(df)
    if n < 3:
        return results
    pattern = PATTERN_MORNING_STAR if bullish else PATTERN_EVENING_STAR
    direction = DIRECTION_BULLISH if bullish else DIRECTION_BEARISH
    for end in range(2, n):
        r1 = _candle_row(df, end - 2)
        r2 = _candle_row(df, end - 1)
        r3 = _candle_row(df, end)
        if not r1 or not r2 or not r3:
            continue
        if "is_closed" in df.columns:
            if not bool(df["is_closed"].iloc[end - 2]) or not bool(df["is_closed"].iloc[end - 1]) or not bool(df["is_closed"].iloc[end]):
                continue
        o1, h1, l1, c1 = r1["open"], r1["high"], r1["low"], r1["close"]
        o2, h2, l2, c2 = r2["open"], r2["high"], r2["low"], r2["close"]
        o3, h3, l3, c3 = r3["open"], r3["high"], r3["low"], r3["close"]
        if bullish and not _prior_trend_down(df, end - 2):
            continue
        if not bullish and not _prior_trend_up(df, end - 2):
            continue
        rng1 = h1 - l1
        if rng1 <= 0:
            continue
        br1 = _body_ratio(c1, o1, h1, l1)
        br2 = _body_ratio(c2, o2, h2, l2)
        br3 = _body_ratio(c3, o3, h3, l3)
        dir_ok1 = _is_bearish(c1, o1) if bullish else _is_bullish(c1, o1)
        if not (dir_ok1 and br1 >= 0.5):
            continue
        star_small = br2 <= 0.33
        no_overlap = (h2 < min(o1, c1)) if bullish else (l2 > max(o1, c1))
        star_beyond = (l2 < l1) if bullish else (h2 > h1)
        if not (star_small and no_overlap and star_beyond):
            _emit_partial_3_star(results, pattern, symbol, timeframe, direction, 1, 3,
                [r1, r2, r3], end, o1, h1, l1, c1, [r1], bullish)
            continue
        mid1 = (o1 + c1) / 2.0
        close_conf = (c3 >= mid1) if bullish else (c3 <= mid1)
        dir_ok3 = _is_bullish(c3, o3) if bullish else _is_bearish(c3, o3)
        if dir_ok3 and close_conf and br3 >= 0.5:
            results.append(_build_confirmed_3_star(pattern, symbol, timeframe, direction,
                [r1, r2, r3], end, o1, h1, l1, c1, bullish))
        else:
            _emit_partial_3_star(results, pattern, symbol, timeframe, direction, 2, 3,
                [r1, r2, r3], end, o1, h1, l1, c1, [r1, r2], bullish)
    return results


def _emit_partial_3_star(results, pattern, symbol, timeframe, direction, recognized, total,
                         all_rows, end_index, o1, h1, l1, c1, recognized_candles, bullish):
    first_bar_time = str(recognized_candles[0].get("time", ""))
    pid = _pattern_id(pattern, symbol, timeframe, first_bar_time)
    progress = f"{recognized}/{total}"
    status = STATUS_FORMING if recognized < total else STATUS_CONFIRMED
    results.append(PartialPattern(
        id=pid,
        pattern=pattern,
        name=PATTERN_NAMES[pattern],
        symbol=symbol,
        timeframe=timeframe,
        direction=direction,
        progress=progress,
        recognized=recognized,
        total=total,
        status=status,
        candles=[{
            "time": str(r.get("time", "")),
            "bar": int(r.get("index", -1)),
            "open": round(float(r["open"]), 5),
            "high": round(float(r["high"]), 5),
            "low": round(float(r["low"]), 5),
            "close": round(float(r["close"]), 5),
            "role": idx + 1,
        } for idx, r in enumerate(recognized_candles)],
        detected_at=_utc_now_iso(),
        bar_index=end_index,
        missing_element=_missing_desc_star(pattern, recognized, bullish),
        expected_next=_expected_next_star(pattern, recognized, bullish),
        description=_desc_star(pattern, recognized, direction),
        confirmation_conditions=_confirm_cond_star(pattern, recognized, bullish),
        invalidation_conditions=[], invalidation_level=None,
        next_check_on=_next_check_on(first_bar_time, timeframe) if first_bar_time else "",
        signal=False,
    ))


def _build_confirmed_3_star(pattern, symbol, timeframe, direction, rows, end_index,
                            o1, h1, l1, c1, bullish):
    first_bar_time = str(rows[0].get("time", ""))
    pid = _pattern_id(pattern, symbol, timeframe, first_bar_time)
    return PartialPattern(
        id=pid,
        pattern=pattern,
        name=PATTERN_NAMES[pattern],
        symbol=symbol,
        timeframe=timeframe,
        direction=direction,
        progress="3/3",
        recognized=3,
        total=3,
        status=STATUS_CONFIRMED,
        candles=[{
            "time": str(r.get("time", "")),
            "bar": int(r.get("index", -1)),
            "open": round(float(r["open"]), 5),
            "high": round(float(r["high"]), 5),
            "low": round(float(r["low"]), 5),
            "close": round(float(r["close"]), 5),
            "role": idx + 1,
        } for idx, r in enumerate(rows)],
        detected_at=_utc_now_iso(),
        bar_index=end_index,
        missing_element="Formacja kompletna — wszystkie 3 świece rozpoznane.",
        expected_next={},
        description=_desc_star(pattern, 3, direction),
        confirmation_conditions=_confirm_cond_star(pattern, 3, bullish),
        invalidation_conditions=[], invalidation_level=None,
        next_check_on="",
        signal=False,
    )


def _missing_desc_star(pattern, recognized, bullish):
    if bullish:
        if recognized == 1:
            return "2. świeca — gwiazda (mały korpus ≤33% range), minimum poniżej minimum 1. świecy, brak overlapu ciał."
        if recognized == 2:
            return "3. świeca wzrostowa — zamknięcie w połowie lub powyżej korpusu 1. świecy, duży korpus (≥50% range)."
        return "Formacja kompletna."
    else:
        if recognized == 1:
            return "2. świeca — gwiazda (mały korpus ≤33% range), maksimum powyżej maksimum 1. świecy, brak overlapu ciał."
        if recognized == 2:
            return "3. świeca spadkowa — zamknięcie w połowie lub poniżej korpusu 1. świecy, duży korpus (≥50% range)."
        return "Formacja kompletna."


def _expected_next_star(pattern, recognized, bullish):
    if bullish:
        if recognized == 1:
            return {"direction": "neutral", "body": "small", "low_below_previous_low": True, "no_body_overlap": True}
        if recognized == 2:
            return {"direction": "bullish", "body": "large", "close_at_least_mid_prev_body": True}
        return {}
    else:
        if recognized == 1:
            return {"direction": "neutral", "body": "small", "high_above_previous_high": True, "no_body_overlap": True}
        if recognized == 2:
            return {"direction": "bearish", "body": "large", "close_at_least_mid_prev_body": True}
        return {}


def _desc_star(pattern, recognized, direction):
    dir_pl = "wzrostowa" if direction == "bullish" else "spadkowa"
    if recognized == 1:
        return f"Rozpoznano 1 z 3 świec {PATTERN_NAMES.get(pattern, pattern)} — pierwsza świeca {dir_pl} z dużym korpusem w kontekście trendu."
    if recognized == 2:
        return f"Rozpoznano 2 z 3 świec {PATTERN_NAMES.get(pattern, pattern)} — gwiazda z małym korpusem poza zakresem ciała 1. świecy."
    return f"Formacja {PATTERN_NAMES.get(pattern, pattern)} kompletna — odwrócenie trendu potwierdzone."


def _confirm_cond_star(pattern, recognized, bullish):
    if recognized == 3:
        if bullish:
            return ["3. świeca wzrostowa z dużym korpusem", "zamknięcie ≥ połowie korpusu 1. świecy"]
        return ["3. świeca spadkowa z dużym korpusem", "zamknięcie ≤ połowie korpusu 1. świecy"]
    if recognized == 2:
        if bullish:
            return ["3. świeca wzrostowa z dużym korpusem (≥50% range)", "zamknięcie ≥ połowie korpusu 1. świecy"]
        return ["3. świeca spadkowa z dużym korpusem (≥50% range)", "zamknięcie ≤ połowie korpusu 1. świecy"]
    if recognized == 1:
        if bullish:
            return ["2. świeca — gwiazda (mały korpus ≤33% range)", "minimum poniżej minimum 1. świecy", "brak overlapu ciał"]
        return ["2. świeca — gwiazda (mały korpus ≤33% range)", "maksimum powyżej maksimum 1. świecy", "brak overlapu ciał"]
    return []


def _detect_doji_star_patterns(df, symbol, timeframe, bullish):
    results = []
    n = len(df)
    if n < 3:
        return results
    pattern = PATTERN_MORNING_DOJI_STAR if bullish else PATTERN_EVENING_DOJI_STAR
    direction = DIRECTION_BULLISH if bullish else DIRECTION_BEARISH
    for end in range(2, n):
        r1 = _candle_row(df, end - 2)
        r2 = _candle_row(df, end - 1)
        r3 = _candle_row(df, end)
        if not r1 or not r2 or not r3:
            continue
        if "is_closed" in df.columns:
            if not bool(df["is_closed"].iloc[end - 2]) or not bool(df["is_closed"].iloc[end - 1]) or not bool(df["is_closed"].iloc[end]):
                continue
        o1, h1, l1, c1 = r1["open"], r1["high"], r1["low"], r1["close"]
        o2, h2, l2, c2 = r2["open"], r2["high"], r2["low"], r2["close"]
        o3, h3, l3, c3 = r3["open"], r3["high"], r3["low"], r3["close"]
        if bullish and not _prior_trend_down(df, end - 2):
            continue
        if not bullish and not _prior_trend_up(df, end - 2):
            continue
        rng1 = h1 - l1
        if rng1 <= 0:
            continue
        br1 = _body_ratio(c1, o1, h1, l1)
        br2 = _body_ratio(c2, o2, h2, l2)
        br3 = _body_ratio(c3, o3, h3, l3)
        dir_ok1 = _is_bearish(c1, o1) if bullish else _is_bullish(c1, o1)
        if not (dir_ok1 and br1 >= 0.5):
            continue
        star_doji = _is_doji(o2, c2, h2, l2)
        no_overlap = (h2 < min(o1, c1)) if bullish else (l2 > max(o1, c1))
        star_beyond = (l2 < l1) if bullish else (h2 > h1)
        if not (star_doji and no_overlap and star_beyond):
            _emit_partial_3_doji(results, pattern, symbol, timeframe, direction, 1, 3,
                [r1, r2, r3], end, o1, h1, l1, c1, [r1], bullish)
            continue
        mid1 = (o1 + c1) / 2.0
        close_conf = (c3 >= mid1) if bullish else (c3 <= mid1)
        dir_ok3 = _is_bullish(c3, o3) if bullish else _is_bearish(c3, o3)
        if dir_ok3 and close_conf and br3 >= 0.5:
            results.append(_build_confirmed_3_doji(pattern, symbol, timeframe, direction,
                [r1, r2, r3], end, o1, h1, l1, c1, bullish))
        else:
            _emit_partial_3_doji(results, pattern, symbol, timeframe, direction, 2, 3,
                [r1, r2, r3], end, o1, h1, l1, c1, [r1, r2], bullish)
    return results


def _emit_partial_3_doji(results, pattern, symbol, timeframe, direction, recognized, total,
                         all_rows, end_index, o1, h1, l1, c1, recognized_candles, bullish):
    first_bar_time = str(recognized_candles[0].get("time", ""))
    pid = _pattern_id(pattern, symbol, timeframe, first_bar_time)
    progress = f"{recognized}/{total}"
    status = STATUS_FORMING if recognized < total else STATUS_CONFIRMED
    results.append(PartialPattern(
        id=pid,
        pattern=pattern,
        name=PATTERN_NAMES[pattern],
        symbol=symbol,
        timeframe=timeframe,
        direction=direction,
        progress=progress,
        recognized=recognized,
        total=total,
        status=status,
        candles=[{
            "time": str(r.get("time", "")),
            "bar": int(r.get("index", -1)),
            "open": round(float(r["open"]), 5),
            "high": round(float(r["high"]), 5),
            "low": round(float(r["low"]), 5),
            "close": round(float(r["close"]), 5),
            "role": idx + 1,
        } for idx, r in enumerate(recognized_candles)],
        detected_at=_utc_now_iso(),
        bar_index=end_index,
        missing_element=_missing_desc_doji(pattern, recognized, bullish),
        expected_next=_expected_next_doji(pattern, recognized, bullish),
        description=_desc_doji(pattern, recognized, direction),
        confirmation_conditions=_confirm_cond_doji(pattern, recognized, bullish),
        invalidation_conditions=[], invalidation_level=None,
        next_check_on=_next_check_on(first_bar_time, timeframe) if first_bar_time else "",
        signal=False,
    ))


def _build_confirmed_3_doji(pattern, symbol, timeframe, direction, rows, end_index,
                            o1, h1, l1, c1, bullish):
    first_bar_time = str(rows[0].get("time", ""))
    pid = _pattern_id(pattern, symbol, timeframe, first_bar_time)
    return PartialPattern(
        id=pid,
        pattern=pattern,
        name=PATTERN_NAMES[pattern],
        symbol=symbol,
        timeframe=timeframe,
        direction=direction,
        progress="3/3",
        recognized=3,
        total=3,
        status=STATUS_CONFIRMED,
        candles=[{
            "time": str(r.get("time", "")),
            "bar": int(r.get("index", -1)),
            "open": round(float(r["open"]), 5),
            "high": round(float(r["high"]), 5),
            "low": round(float(r["low"]), 5),
            "close": round(float(r["close"]), 5),
            "role": idx + 1,
        } for idx, r in enumerate(rows)],
        detected_at=_utc_now_iso(),
        bar_index=end_index,
        missing_element="Formacja kompletna — wszystkie 3 świece rozpoznane.",
        expected_next={},
        description=_desc_doji(pattern, 3, direction),
        confirmation_conditions=_confirm_cond_doji(pattern, 3, bullish),
        invalidation_conditions=[], invalidation_level=None,
        next_check_on="",
        signal=False,
    )


def _missing_desc_doji(pattern, recognized, bullish):
    if bullish:
        if recognized == 1:
            return "2. świeca — Doji (korpus < 5% range), minimum poniżej minimum 1. świecy, brak overlapu ciał."
        if recognized == 2:
            return "3. świeca wzrostowa — zamknięcie w połowie lub powyżej korpusu 1. świecy, duży korpus (≥50% range)."
        return "Formacja kompletna."
    else:
        if recognized == 1:
            return "2. świeca — Doji (korpus < 5% range), maksimum powyżej maksimum 1. świecy, brak overlapu ciał."
        if recognized == 2:
            return "3. świeca spadkowa — zamknięcie w połowie lub poniżej korpusu 1. świecy, duży korpus (≥50% range)."
        return "Formacja kompletna."


def _expected_next_doji(pattern, recognized, bullish):
    if bullish:
        if recognized == 1:
            return {"direction": "neutral", "body": "doji", "low_below_previous_low": True, "no_body_overlap": True}
        if recognized == 2:
            return {"direction": "bullish", "body": "large", "close_at_least_mid_prev_body": True}
        return {}
    else:
        if recognized == 1:
            return {"direction": "neutral", "body": "doji", "high_above_previous_high": True, "no_body_overlap": True}
        if recognized == 2:
            return {"direction": "bearish", "body": "large", "close_at_least_mid_prev_body": True}
        return {}


def _desc_doji(pattern, recognized, direction):
    dir_pl = "wzrostowa" if direction == "bullish" else "spadkowa"
    if recognized == 1:
        return f"Rozpoznano 1 z 3 świec {PATTERN_NAMES.get(pattern, pattern)} — pierwsza świeca {dir_pl} z dużym korpusem w kontekście trendu."
    if recognized == 2:
        return f"Rozpoznano 2 z 3 świec {PATTERN_NAMES.get(pattern, pattern)} — środkowa świeca to Doji poza zakresem ciała 1. świecy."
    return f"Formacja {PATTERN_NAMES.get(pattern, pattern)} kompletna — odwrócenie trendu potwierdzone."


def _confirm_cond_doji(pattern, recognized, bullish):
    if recognized == 3:
        if bullish:
            return ["3. świeca wzrostowa z dużym korpusem", "zamknięcie ≥ połowie korpusu 1. świecy"]
        return ["3. świeca spadkowa z dużym korpusem", "zamknięcie ≤ połowie korpusu 1. świecy"]
    if recognized == 2:
        if bullish:
            return ["3. świeca wzrostowa z dużym korpusem (≥50% range)", "zamknięcie ≥ połowie korpusu 1. świecy"]
        return ["3. świeca spadkowa z dużym korpusem (≥50% range)", "zamknięcie ≤ połowie korpusu 1. świecy"]
    if recognized == 1:
        if bullish:
            return ["2. świeca — Doji (korpus < 5% range)", "minimum poniżej minimum 1. świecy", "brak overlapu ciał"]
        return ["2. świeca — Doji (korpus < 5% range)", "maksimum powyżej maksimum 1. świecy", "brak overlapu ciał"]
    return []


def _detect_three_methods(df, symbol, timeframe, bullish):
    results = []
    n = len(df)
    if n < 5:
        return results
    pattern = PATTERN_RISING_THREE_METHODS if bullish else PATTERN_FALLING_THREE_METHODS
    direction = DIRECTION_BULLISH if bullish else DIRECTION_BEARISH
    for end in range(4, n):
        rows = [_candle_row(df, end - i) for i in range(4, -1, -1)]
        if any(r is None for r in rows):
            continue
        if "is_closed" in df.columns:
            idxs = [end - 4, end - 3, end - 2, end - 1, end]
            if not all(bool(df["is_closed"].iloc[i]) for i in idxs):
                continue
        r1, r2, r3, r4, r5 = rows
        o1, h1, l1, c1 = r1["open"], r1["high"], r1["low"], r1["close"]
        o2, h2, l2, c2 = r2["open"], r2["high"], r2["low"], r2["close"]
        o3, h3, l3, c3 = r3["open"], r3["high"], r3["low"], r3["close"]
        o4, h4, l4, c4 = r4["open"], r4["high"], r4["low"], r4["close"]
        o5, h5, l5, c5 = r5["open"], r5["high"], r5["low"], r5["close"]
        rng1 = h1 - l1
        if rng1 <= 0:
            continue
        br1 = _body_ratio(c1, o1, h1, l1)
        dir_ok1 = _is_bullish(c1, o1) if bullish else _is_bearish(c1, o1)
        if not (dir_ok1 and br1 >= 0.5):
            continue
        _emit_partial_5(results, pattern, symbol, timeframe, direction, 1, 5,
            rows, end, [r1], bullish, o1, h1, l1, c1)
        cons_ok = []
        for r in (r2, r3, r4):
            br = _body_ratio(r["close"], r["open"], r["high"], r["low"])
            within_range = (r["high"] <= h1) and (r["low"] >= l1)
            not_break = (r["close"] >= l1) if bullish else (r["close"] <= h1)
            cons_ok.append(br <= 0.33 and within_range and not_break)
        if cons_ok[0]:
            _emit_partial_5(results, pattern, symbol, timeframe, direction, 2, 5,
                rows, end, [r1, r2], bullish, o1, h1, l1, c1)
        else:
            continue
        if cons_ok[1]:
            _emit_partial_5(results, pattern, symbol, timeframe, direction, 3, 5,
                rows, end, [r1, r2, r3], bullish, o1, h1, l1, c1)
        else:
            continue
        if cons_ok[2]:
            _emit_partial_5(results, pattern, symbol, timeframe, direction, 4, 5,
                rows, end, [r1, r2, r3, r4], bullish, o1, h1, l1, c1)
        else:
            continue
        br5 = _body_ratio(c5, o5, h5, l5)
        dir_ok5 = _is_bullish(c5, o5) if bullish else _is_bearish(c5, o5)
        breakout = (c5 > h1) if bullish else (c5 < l1)
        if dir_ok5 and br5 >= 0.5 and breakout:
            results.append(_build_confirmed_5(pattern, symbol, timeframe, direction,
                rows, end, o1, h1, l1, c1, bullish))
    return results


def _emit_partial_5(results, pattern, symbol, timeframe, direction, recognized, total,
                    rows, end_index, recognized_candles, bullish, o1, h1, l1, c1):
    first_bar_time = str(recognized_candles[0].get("time", ""))
    pid = _pattern_id(pattern, symbol, timeframe, first_bar_time)
    progress = f"{recognized}/{total}"
    status = STATUS_FORMING if recognized < total else STATUS_CONFIRMED
    results.append(PartialPattern(
        id=pid,
        pattern=pattern,
        name=PATTERN_NAMES[pattern],
        symbol=symbol,
        timeframe=timeframe,
        direction=direction,
        progress=progress,
        recognized=recognized,
        total=total,
        status=status,
        candles=[{
            "time": str(r.get("time", "")),
            "bar": int(r.get("index", -1)),
            "open": round(float(r["open"]), 5),
            "high": round(float(r["high"]), 5),
            "low": round(float(r["low"]), 5),
            "close": round(float(r["close"]), 5),
            "role": idx + 1,
        } for idx, r in enumerate(recognized_candles)],
        detected_at=_utc_now_iso(),
        bar_index=end_index,
        missing_element=_missing_desc_5(pattern, recognized, bullish),
        expected_next=_expected_next_5(pattern, recognized, bullish),
        description=_desc_5(pattern, recognized, direction),
        confirmation_conditions=_confirm_cond_5(pattern, recognized, bullish),
        invalidation_conditions=[], invalidation_level=None,
        next_check_on=_next_check_on(first_bar_time, timeframe) if first_bar_time else "",
        signal=False,
    ))


def _build_confirmed_5(pattern, symbol, timeframe, direction, rows, end_index,
                       o1, h1, l1, c1, bullish):
    first_bar_time = str(rows[0].get("time", ""))
    pid = _pattern_id(pattern, symbol, timeframe, first_bar_time)
    return PartialPattern(
        id=pid,
        pattern=pattern,
        name=PATTERN_NAMES[pattern],
        symbol=symbol,
        timeframe=timeframe,
        direction=direction,
        progress="5/5",
        recognized=5,
        total=5,
        status=STATUS_CONFIRMED,
        candles=[{
            "time": str(r.get("time", "")),
            "bar": int(r.get("index", -1)),
            "open": round(float(r["open"]), 5),
            "high": round(float(r["high"]), 5),
            "low": round(float(r["low"]), 5),
            "close": round(float(r["close"]), 5),
            "role": idx + 1,
        } for idx, r in enumerate(rows)],
        detected_at=_utc_now_iso(),
        bar_index=end_index,
        missing_element="Formacja kompletna — wszystkie 5 świec rozpoznane.",
        expected_next={},
        description=_desc_5(pattern, 5, direction),
        confirmation_conditions=_confirm_cond_5(pattern, 5, bullish),
        invalidation_conditions=[], invalidation_level=None,
        next_check_on="",
        signal=False,
    )


def _missing_desc_5(pattern, recognized, bullish):
    dir_word = "wzrostowa" if bullish else "spadkowa"
    if recognized == 1:
        return f"2. świeca konsolidacji — mały korpus (≤33% range), w range 1. świecy, nie wybija poza {('low' if bullish else 'high')} 1. świecy."
    if recognized == 2:
        return f"3. świeca konsolidacji — mały korpus, w range 1. świecy, nie wybija poza poziom unieważnienia."
    if recognized == 3:
        return f"4. świeca konsolidacji — mały korpus, w range 1. świecy, nie wybija poza poziom unieważnienia."
    if recognized == 4:
        return f"5. świeca {dir_word} z dużym korpusem — wybicie powyżej maximum 1. świecy" if bullish else f"5. świeca {dir_word} z dużym korpusem — wybicie poniżej minimum 1. świecy."
    return "Formacja kompletna."


def _expected_next_5(pattern, recognized, bullish):
    if recognized in (1, 2, 3):
        return {"direction": "neutral", "body": "small", "within_prev_range": True, "no_breakout": True}
    if recognized == 4:
        if bullish:
            return {"direction": "bullish", "body": "large", "close_above_prev_high": True}
        return {"direction": "bearish", "body": "large", "close_below_prev_low": True}
    return {}


def _desc_5(pattern, recognized, direction):
    dir_pl = "wzrostowa" if direction == "bullish" else "spadkowa"
    if recognized == 1:
        return f"Rozpoznano 1 z 5 świec {PATTERN_NAMES.get(pattern, pattern)} — pierwsza świeca {dir_pl} z dużym korpusem."
    if recognized in (2, 3, 4):
        return f"Rozpoznano {recognized} z 5 świec {PATTERN_NAMES.get(pattern, pattern)} — konsolidacja w range 1. świecy."
    return f"Formacja {PATTERN_NAMES.get(pattern, pattern)} kompletna — wybicie w kierunku trendu."


def _confirm_cond_5(pattern, recognized, bullish):
    if recognized == 5:
        if bullish:
            return ["5. świeca wzrostowa z dużym korpusem", "zamknięcie powyżej maximum 1. świecy"]
        return ["5. świeca spadkowa z dużym korpusem", "zamknięcie poniżej minimum 1. świecy"]
    if recognized == 4:
        if bullish:
            return ["5. świeca wzrostowa z dużym korpusem (≥50% range)", "zamknięcie powyżej maximum 1. świecy"]
        return ["5. świeca spadkowa z dużym korpusem (≥50% range)", "zamknięcie poniżej minimum 1. świecy"]
    if recognized in (1, 2, 3):
        if bullish:
            return ["Kolejna świeca konsolidacji — mały korpus, w range 1. świecy"]
        return ["Kolejna świeca konsolidacji — mały korpus, w range 1. świecy"]
    return []


# =====================================================================
# Główna funkcja detekcji wszystkich częściowych formacji
# =====================================================================

def detect_partial_patterns(df: pd.DataFrame, symbol: str = "", timeframe: str = "4H") -> list[dict]:
    """
    Wykrywa wszystkie częściowe formacje świecowe na dostępnych danych OHLC.
    Zwraca listę dictów gotowych do serializacji JSON.
    Działa wyłącznie na zamkniętych świecach — brak lookahead.
    """
    if df is None or len(df) < MIN_HISTORY_BARS:
        return []

    required = {"open", "high", "low", "close"}
    if not required.issubset(set(df.columns)):
        return []

    results: list[PartialPattern] = []

    # Three White Soldiers / Three Black Crows
    results.extend(_detect_three_soldiers_crows(df, symbol, timeframe, bullish=True))
    results.extend(_detect_three_soldiers_crows(df, symbol, timeframe, bullish=False))

    # Morning Star / Evening Star
    results.extend(_detect_star_patterns(df, symbol, timeframe, bullish=True))
    results.extend(_detect_star_patterns(df, symbol, timeframe, bullish=False))

    # Morning Doji Star / Evening Doji Star
    results.extend(_detect_doji_star_patterns(df, symbol, timeframe, bullish=True))
    results.extend(_detect_doji_star_patterns(df, symbol, timeframe, bullish=False))

    # Rising Three Methods / Falling Three Methods
    results.extend(_detect_three_methods(df, symbol, timeframe, bullish=True))
    results.extend(_detect_three_methods(df, symbol, timeframe, bullish=False))

    # Deduplikacja po (id, progress) — ten sam ID dla różnych etapów (1/3, 2/3, 3/3)
    # reprezentuje różne stany tej samej formacji w jednym wywołaniu.
    seen = set()
    unique = []
    for p in results:
        key = (p.id, p.progress)
        if key not in seen:
            seen.add(key)
            unique.append(p)

    return [p.to_dict() for p in unique]
