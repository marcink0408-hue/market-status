# analysis/harmonics.py
import math
import numpy as np
import pandas as pd
from dataclasses import dataclass
from typing import List, Tuple


@dataclass
class PatternRatio:
    name: str
    xab: Tuple[float, float] | float
    abc: Tuple[float, float]
    bcd: Tuple[float, float] | None
    xad: Tuple[float, float] | float


PATTERNS = [
    PatternRatio("Gartley", 0.618, (0.382, 0.886), (1.13, 1.618), 0.786),
    PatternRatio("Bat", (0.382, 0.50), (0.382, 0.886), (1.618, 2.618), 0.886),
    PatternRatio("Butterfly", 0.786, (0.382, 0.886), (1.618, 2.24), (1.27, 1.618)),
    PatternRatio("Crab", (0.382, 0.618), (0.382, 0.886), (2.24, 3.618), 1.618),
    PatternRatio("Deep Crab", 0.886, (0.382, 0.886), (2.0, 3.618), 1.618),
    PatternRatio("Cypher", (0.382, 0.618), (1.272, 1.414), (1.272, 2.0), 0.786),
]


def find_pivots(df: pd.DataFrame, left: int = 3, right: int = 3) -> pd.DataFrame:
    highs = df["high"].values
    lows = df["low"].values
    n = len(df)
    is_high = np.zeros(n, dtype=bool)
    is_low = np.zeros(n, dtype=bool)
    for i in range(left, n - right):
        if highs[i] == max(highs[i - left:i + right + 1]):
            is_high[i] = True
        if lows[i] == min(lows[i - left:i + right + 1]):
            is_low[i] = True
    pivots = []
    for i in range(n):
        if is_high[i]:
            pivots.append({"idx": i, "price": highs[i], "type": "high", "time": df.index[i]})
        if is_low[i]:
            pivots.append({"idx": i, "price": lows[i], "type": "low", "time": df.index[i]})
    return pd.DataFrame(pivots)


def _in_range(val: float, target) -> bool:
    # POPRAWKA: zaostrzona tolerancja 0.08 -> 0.04 (mniej fałszywych formacji)
    if isinstance(target, (int, float)):
        return abs(val - target) / target < 0.04
    low, high = target
    return low * 0.96 <= val <= high * 1.04


def _is_valid_price(p: float) -> bool:
    try:
        v = float(p)
    except (TypeError, ValueError):
        return False
    return math.isfinite(v) and v > 0


def _pattern_key(prices) -> str:
    return "_".join(f"{p:.4f}" for p in prices)


def detect_harmonics(df: pd.DataFrame, lookback_pivots: int = 40) -> List[dict]:
    # Walidacja danych wejściowych — odrzucaj brak danych, NaN, inf.
    if df is None or len(df) < 10:
        return []
    required = {"open", "high", "low", "close"}
    if not required.issubset(set(df.columns)):
        return []

    h = df["high"].to_numpy(dtype=float)
    l = df["low"].to_numpy(dtype=float)
    c = df["close"].to_numpy(dtype=float)

    # Odrzucaj jeśli kluczowe kolumny nie zawierają żadnej poprawnej wartości.
    if len(h) == 0 or not np.any(np.isfinite(h)) or not np.any(np.isfinite(l)) or not np.any(np.isfinite(c)):
        return []

    pivots = find_pivots(df, left=2, right=2)
    if len(pivots) < 5:
        return []
    pivots = pivots.tail(lookback_pivots).reset_index(drop=True)
    results = []
    seen: set[str] = set()

    def _try_completed(i: int) -> dict | None:
        pts = pivots.iloc[i:i + 5]
        types = pts["type"].tolist()
        prices = pts["price"].values
        times = pts["time"].tolist()
        if not (types[0] != types[1] and types[1] != types[2]
                and types[2] != types[3] and types[3] != types[4]):
            return None
        if not all(_is_valid_price(p) for p in prices):
            return None
        X, A, B, C, D = prices
        bullish = types[0] == "low"
        # Geometria kierunkowa: X-A-B-C-D musi rosnąć/maleć naprzemiennie.
        if bullish:
            if not (X < A and B < A and B > X and C > B and C < A and D < C):
                return None
        else:
            if not (X > A and B > A and B < X and C < B and C > A and D > C):
                return None
        XA, AB, BC, CD, AD = abs(A - X), abs(B - A), abs(C - B), abs(D - C), abs(D - A)
        if XA == 0 or AB == 0 or BC == 0 or CD == 0:
            return None
        xab, abc, bcd, xad = AB / XA, BC / AB, CD / BC, AD / XA
        for pat in PATTERNS:
            if pat.name == "Butterfly":
                # D musi wyjść poza X (BCD rozszerza się poza XA).
                if (bullish and D >= X) or (not bullish and D <= X):
                    continue
            if pat.name == "Cypher":
                # W Cypher C przekracza A (BC jest przedłużeniem AB poza A).
                if (bullish and C <= A) or (not bullish and C >= A):
                    continue
            if not _in_range(xab, pat.xab): continue
            if not _in_range(abc, pat.abc): continue
            if pat.bcd is not None and not _in_range(bcd, pat.bcd): continue
            if not _in_range(xad, pat.xad): continue
            key = _pattern_key(prices)
            if key in seen:
                continue
            seen.add(key)
            return {
                "name": pat.name,
                "direction": "bullish" if bullish else "bearish",
                "status": "completed",
                "X": float(X), "A": float(A), "B": float(B), "C": float(C), "D": float(D),
                "time_X": str(times[0]), "time_A": str(times[1]),
                "time_B": str(times[2]), "time_C": str(times[3]), "time_D": str(times[4]),
                "error": round(
                    abs(xad - (
                        pat.xad if isinstance(pat.xad, float)
                        else sum(pat.xad) / 2
                    )), 4
                ),
            }
        return None

    def _try_forming() -> dict | None:
        pts = pivots.iloc[-4:]
        types = pts["type"].tolist()
        prices = pts["price"].values
        times = pts["time"].tolist()
        if not (types[0] != types[1] and types[1] != types[2] and types[2] != types[3]):
            return None
        if not all(_is_valid_price(p) for p in prices):
            return None
        X, A, B, C = prices
        bullish = types[0] == "low"
        XA, AB, BC = abs(A - X), abs(B - A), abs(C - B)
        if XA == 0 or AB == 0 or BC == 0:
            return None
        xab, abc = AB / XA, BC / AB
        for pat in PATTERNS:
            if not _in_range(xab, pat.xab): continue
            if not _in_range(abc, pat.abc): continue
            target_ad = XA * (pat.xad if isinstance(pat.xad, float)
                              else (pat.xad[0] + pat.xad[1]) / 2)
            d_target = A - target_ad if bullish else A + target_ad
            # Geometria formującej się: C nie może już osiągnąć strefy D.
            if bullish and C <= d_target:
                continue
            if not bullish and C >= d_target:
                continue
            key = _pattern_key((X, A, B, C, d_target))
            if key in seen:
                continue
            seen.add(key)
            return {
                "name": pat.name, "direction": "bullish" if bullish else "bearish",
                "status": "forming",
                "X": float(X), "A": float(A), "B": float(B), "C": float(C),
                "D_projected": round(d_target, 5),
                "time_X": str(times[0]), "time_A": str(times[1]),
                "time_B": str(times[2]), "time_C": str(times[3]),
            }
        return None

    for i in range(len(pivots) - 4):
        res = _try_completed(i)
        if res is not None:
            results.append(res)

    if len(pivots) >= 4:
        res = _try_forming()
        if res is not None:
            results.append(res)

    results = sorted(results, key=lambda x: 0 if x["status"] == "forming" else 1)
    return results[:5]