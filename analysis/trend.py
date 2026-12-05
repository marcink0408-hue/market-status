# analysis/trend.py — kierunek trendu (Faza 2c, specyfikacja F3-LITE pkt 2-3).
# Detekcja pivotów ZigZag bez lookahead (domyślnie). Stary detektor swingów
# (detect_swings + filtr TREND_MIN_SWING_ATR) zachowany jako opcja use_zigzag=False.
# Nie zmienia opublikowanego `decision` (tryb SHADOW — decision nadal z make_decision).
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import pandas as pd

from analysis.sr_zones import detect_swings
from config import (
    TREND_MIN_BARS,
    TREND_MIN_BARS_1D,
    TREND_MIN_BARS_4H,
    TREND_MIN_SWING_ATR,
    TREND_MAX_AGE_DAYS_1D,
    TREND_MAX_AGE_HOURS_4H,
    TREND_ZIGZAG_ATR,
)

EMA_FAST = 50
EMA_SLOW = 200
ZIGZAG_ATR_PERIOD = 14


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


def _atr_series(df: pd.DataFrame, period: int = ZIGZAG_ATR_PERIOD) -> pd.Series:
    """Seria ATR(period) po jednej wartości na świecę (używana jako próg ZigZag)."""
    high, low, close = df["high"], df["low"], df["close"]
    tr = pd.concat([
        high - low,
        (high - close.shift()).abs(),
        (low - close.shift()).abs(),
    ], axis=1).max(axis=1)
    return tr.rolling(period).mean()


def _ema(close: pd.Series, span: int) -> float | None:
    if close is None or len(close) < span:
        return None
    val = close.ewm(span=span, adjust=False).mean().iloc[-1]
    return float(val) if not pd.isna(val) else None


def detect_pivots_zigzag(
    df: pd.DataFrame,
    zz_atr_mult: float = TREND_ZIGZAG_ATR,
    atr_period: int = ZIGZAG_ATR_PERIOD,
) -> list[dict]:
    """Pivoty ZigZag bez lookahead.

    Ekstremum staje się pivotem (potwierdzonym) dopiero po odwróceniu ceny o
    `zz_atr_mult × ATR(14)` względem tego ekstremum. Ostatni, niepotwierdzony
    odcinek nie jest pivotem. Zwraca listę pivotów posortowanych po czasie:
    {type, price, time, bar_index, confirmed}.
    """
    n = len(df)
    pivots: list[dict] = []
    if n < 2:
        return pivots

    atr = _atr_series(df, atr_period)
    high = df["high"].to_numpy(dtype=float)
    low = df["low"].to_numpy(dtype=float)
    close = df["close"].to_numpy(dtype=float)
    times = df.index

    start = atr_period
    if start >= n:
        return pivots

    # Kierunek początkowej nogi z pierwszej zmiany ceny zamknięcia względem
    # ceny sprzed początku skanu (brak lookahead — tylko dane do bar j).
    ref = close[start - 1]
    i = start
    while i < n and close[i] == ref:
        i += 1
    if i >= n:
        return pivots
    if close[i] > ref:
        leg_type = "HIGH"
        leg_ext_price = high[i]
        leg_ext_idx = i
    else:
        leg_type = "LOW"
        leg_ext_price = low[i]
        leg_ext_idx = i

    for j in range(i + 1, n):
        thr = atr.iloc[j]
        if pd.isna(thr) or thr <= 0:
            thr = 0.0
        thr *= zz_atr_mult
        if leg_type == "HIGH":
            if high[j] > leg_ext_price:
                leg_ext_price = high[j]
                leg_ext_idx = j
            elif close[j] < leg_ext_price - thr:
                # Odwrócenie w dół potwierdzone — ekstremum to pivot HIGH.
                pivots.append({
                    "type": "HIGH",
                    "price": float(leg_ext_price),
                    "time": str(times[leg_ext_idx]),
                    "bar_index": int(leg_ext_idx),
                    "confirmed": True,
                })
                leg_type = "LOW"
                leg_ext_price = low[j]
                leg_ext_idx = j
        else:  # leg_type == "LOW"
            if low[j] < leg_ext_price:
                leg_ext_price = low[j]
                leg_ext_idx = j
            elif close[j] > leg_ext_price + thr:
                # Odwrócenie w górę potwierdzone — ekstremum to pivot LOW.
                pivots.append({
                    "type": "LOW",
                    "price": float(leg_ext_price),
                    "time": str(times[leg_ext_idx]),
                    "bar_index": int(leg_ext_idx),
                    "confirmed": True,
                })
                leg_type = "HIGH"
                leg_ext_price = high[j]
                leg_ext_idx = j
    # Ostatni, niepotwierdzony odcinek nie jest pivotem (brak lookahead).
    return pivots


def _trend_from_pivots(highs: list[float], lows: list[float], timeframe: str) -> tuple[str, str]:
    """HH/HL → UP, LH/LL → DOWN, w przeciwnym razie RANGE/UNKNOWN."""
    if len(highs) >= 2 and len(lows) >= 2:
        h1, h2 = highs[-2], highs[-1]
        l1, l2 = lows[-2], lows[-1]
        hh = h2 > h1
        hl = l2 > l1
        lh = h2 < h1
        ll = l2 < l1
        if hh and hl:
            return "UP", "Wyższe szczyty i wyższe dołki"
        if lh and ll:
            return "DOWN", "Niższe szczyty i niższe dołki"
        return "RANGE", "Brak jasnej sekwencji HH/HL lub LH/LL"
    return "UNKNOWN", f"Za mało pivotów {timeframe} (H={len(highs)}, L={len(lows)})"


def _min_bars_for_tf(timeframe: str, min_bars: int | None) -> int:
    if min_bars is not None:
        return min_bars
    # Domyślnie 50 (testy syntetyczne). Kod produkcyjny (analyzer.py,
    # offline_run.py) podaje jawnie TREND_MIN_BARS_1D/TREND_MIN_BARS_4H.
    return TREND_MIN_BARS


def _max_age_hours_for_tf(timeframe: str, max_age_hours: float | None) -> float | None:
    if max_age_hours is not None:
        return max_age_hours
    # None = brak limitu wieku (testy syntetyczne). Kod produkcyjny
    # (analyzer.py, offline_run.py) przekazuje jawnie TREND_MAX_AGE_*.
    return None


def _data_age_ok(df: pd.DataFrame, timeframe: str, max_age_hours: float | None,
                 reference_time: datetime | None) -> tuple[bool, str]:
    """Sprawdza czy ostatnia świeca nie jest nieaktualna (tolerując weekend).

    Wieku liczymy względem ostatniego dnia sesji — dla 1D porównujemy daty
    kalendarzowe (weekend nie liczy się jako opóźnienie), dla 4H porównujemy
    godziny UTC.
    """
    if max_age_hours is None or df is None or df.empty:
        return True, ""
    last_bar = df.index[-1]
    if hasattr(last_bar, "tz_convert"):
        last_bar = last_bar.tz_convert("UTC")
    else:
        last_bar = last_bar.tz_localize("UTC")
    now = reference_time or datetime.now(timezone.utc)

    if timeframe == "1D":
        # Wieku w dniach kalendarzowych — weekend nie jest dniem sesji, więc
        # porównujemy same daty (ignorujemy godzinę).
        last_day = last_bar.date()
        now_day = now.date()
        age_days = (now_day - last_day).days
        if age_days > TREND_MAX_AGE_DAYS_1D:
            return False, f"nieaktualne dane 1D (ostatnia sesja {last_bar.date()}, wiek {age_days} dni)"
        return True, ""
    else:
        age_hours = (now - last_bar).total_seconds() / 3600.0
        if age_hours > max_age_hours:
            return False, f"nieaktualne dane {timeframe} (ostatnia świeca {last_bar.isoformat()}, wiek {age_hours:.1f} godz.)"
        return True, ""


def analyze_trend(
    df: pd.DataFrame | None,
    symbol: str,
    timeframe: str,
    atr: float | None = None,
    use_zigzag: bool = True,
    zz_atr_mult: float | None = None,
    use_break_override: bool = False,
    min_bars: int | None = None,
    max_age_hours: float | None = None,
    reference_time: datetime | None = None,
) -> dict[str, Any]:
    """Ocenia trend dla jednego interwału (brak lookahead).

    Domyślnie używa pivotów ZigZag (detect_pivots_zigzag, próg
    TREND_ZIGZAG_ATR × ATR(14)). Przy use_zigzag=False używa starego detektora
    swingów (detect_swings + filtr TREND_MIN_SWING_ATR) do porównań.

    Bramka jakości danych: jeśli za mało świec (min_bars) lub dane są
    nieaktualne (max_age_hours względem reference_time), ustawia data_ok=False
    i reason po polsku ("za mało danych X", "nieaktualne dane").

    Gdy use_break_override=True: jeśli ostatnie zamknięcie < ostatni
    potwierdzony pivot LOW -> trend nie może być UP (RANGE/DOWN wg sekwencji);
    jeśli > ostatni potwierdzony pivot HIGH -> trend nie może być DOWN.
    Dodatkowo zwracane są trend_age (świec od ostatniego potwierdzonego pivota)
    i price_vs_last_pivot (różnica ceny zamknięcia do ceny ostatniego pivota).

    Zwraca dict: trend, data_ok, last_swing_high, last_swing_low, bos,
    swing_count/pivot_count, pivots, ema50, ema200, reason, timeframe, symbol,
    trend_age, price_vs_last_pivot.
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
        "pivot_count": 0,
        "pivots": [],
        "ema50": None,
        "ema200": None,
        "reason": "",
        "trend_age": None,
        "price_vs_last_pivot": None,
    }
    if df is None or df.empty:
        result["reason"] = f"Brak danych {timeframe}"
        return result

    needed_bars = _min_bars_for_tf(timeframe, min_bars)
    if len(df) < needed_bars:
        result["reason"] = (
            f"za mało danych {timeframe} ({len(df)} < {needed_bars})"
        )
        return result

    max_age = _max_age_hours_for_tf(timeframe, max_age_hours)
    age_ok, age_reason = _data_age_ok(df, timeframe, max_age, reference_time)
    if not age_ok:
        result["reason"] = age_reason
        return result

    close = df["close"]
    result["ema50"] = _ema(close, EMA_FAST)
    result["ema200"] = _ema(close, EMA_SLOW) if len(df) >= EMA_SLOW else None

    last_close = float(close.iloc[-1])
    trend = "UNKNOWN"
    reason = ""

    if use_zigzag:
        # Nowa ścieżka: pivoty ZigZag bez lookahead.
        zz_mult = TREND_ZIGZAG_ATR if zz_atr_mult is None else zz_atr_mult
        pivots = detect_pivots_zigzag(df, zz_mult)
        result["pivots"] = pivots
        result["pivot_count"] = len(pivots)
        result["swing_count"] = len(pivots)
        highs = [p["price"] for p in pivots if p["type"] == "HIGH"]
        lows = [p["price"] for p in pivots if p["type"] == "LOW"]
        trend, reason = _trend_from_pivots(highs, lows, timeframe)
        result["last_swing_high"] = highs[-1] if highs else None
        result["last_swing_low"] = lows[-1] if lows else None
    else:
        # Stara ścieżka: detect_swings + filtr szumu TREND_MIN_SWING_ATR
        # (zachowana do porównań, nie zmieniana).
        atr_value = atr if atr is not None else _atr(df)
        min_swing = TREND_MIN_SWING_ATR * atr_value if (atr_value and atr_value > 0) else 0.0

        swings = detect_swings(df, timeframe, symbol)  # potwierdzone, posortowane po czasie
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
        result["pivot_count"] = len(significant)
        result["pivots"] = significant

        def _distinct_levels(swings_list: list[dict]) -> list[float]:
            levels: list[float] = []
            for s in swings_list:
                p = s["price"]
                if not levels or abs(p - levels[-1]) > 1e-9:
                    levels.append(p)
            return levels

        high_levels = _distinct_levels(highs)
        low_levels = _distinct_levels(lows)
        trend, reason = _trend_from_pivots(high_levels, low_levels, timeframe)
        result["last_swing_high"] = high_levels[-1] if high_levels else None
        result["last_swing_low"] = low_levels[-1] if low_levels else None

    n = len(df)

    # --- pola pomocnicze zawsze obliczane (gdy są pivots/swingi) ---
    if result["pivots"]:
        _last_pivot = result["pivots"][-1]
        result["trend_age"] = (n - 1) - int(_last_pivot["bar_index"])
        result["price_vs_last_pivot"] = last_close - float(_last_pivot["price"])

    # --- opcjonalny override odporności trendu na próg ---
    if use_break_override and result["pivots"]:
        pivots = result["pivots"]
        highs = [float(p["price"]) for p in pivots if p["type"] == "HIGH"]
        lows = [float(p["price"]) for p in pivots if p["type"] == "LOW"]
        last_high = highs[-1] if highs else None
        last_low = lows[-1] if lows else None

        if trend == "UP" and last_low is not None and last_close < last_low:
            # cena zamknięcia poniżej ostatniego pivotu LOW -> nie może być UP
            if len(highs) >= 2 and len(lows) >= 2:
                h1, h2 = highs[-2], highs[-1]
                l1, l2 = lows[-2], lows[-1]
                if h2 < h1 and l2 < l1:
                    trend = "DOWN"
                    reason = "Override: close < ostatni pivot LOW, sekwencja LH/LL -> DOWN"
                else:
                    trend = "RANGE"
                    reason = "Override: close < ostatni pivot LOW -> RANGE"
            else:
                trend = "RANGE"
                reason = "Override: close < ostatni pivot LOW -> RANGE"
        elif trend == "DOWN" and last_high is not None and last_close > last_high:
            # cena zamknięcia powyżej ostatniego pivotu HIGH -> nie może być DOWN
            if len(highs) >= 2 and len(lows) >= 2:
                h1, h2 = highs[-2], highs[-1]
                l1, l2 = lows[-2], lows[-1]
                if h2 > h1 and l2 > l1:
                    trend = "UP"
                    reason = "Override: close > ostatni pivot HIGH, sekwencja HH/HL -> UP"
                else:
                    trend = "RANGE"
                    reason = "Override: close > ostatni pivot HIGH -> RANGE"
            else:
                trend = "RANGE"
                reason = "Override: close > ostatni pivot HIGH -> RANGE"

    result["trend"] = trend
    result["data_ok"] = trend != "UNKNOWN"

    # BOS = zamknięcie (nie knot) poza ostatnim potwierdzonym pivotem/swingiem w kierunku trendu.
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
    # Kierunek z niestabilnego 1D lub 4H = BRAK (nigdy kierunek, też przez
    # regułę "1D RANGE + 4H" — UNSTABLE traktowane jak brak kierunku).
    if trend_1d in ("UNSTABLE", "UNKNOWN") or trend_4h in ("UNSTABLE", "UNKNOWN"):
        return "BRAK", None, "Trend niestabilny lub nieznany — brak kierunku"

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


def analyze_trend_robust(
    df: pd.DataFrame | None,
    symbol: str,
    timeframe: str,
    atr: float | None = None,
    min_bars: int | None = None,
    max_age_hours: float | None = None,
    reference_time: datetime | None = None,
) -> dict[str, Any]:
    """Ocena trendu z opcją stabilności (nie domyślna).

    Uruchamia `analyze_trend` dla dwóch sąsiednich progów ZigZag:
      - 1D: 2.0 i 3.0
      - 4H: 1.5 i 2.0
    Gdy oba dają identyczny trend -> zwraca ten trend, unstable=False.
    W przeciwnym razie -> trend='UNSTABLE', unstable=True (kierunek = BRAK).
    Bez lookahead (`analyze_trend` jest wolna od lookahead).
    Domyślne działanie `analyze_trend` pozostaje bez zmian.
    """
    if timeframe == "1D":
        mults = (2.0, 3.0)
    elif timeframe == "4H":
        mults = (1.5, 2.0)
    else:
        m = float(TREND_ZIGZAG_ATR)
        mults = (m, m)

    per_threshold: dict[str, dict[str, Any]] = {}
    trends: list[str] = []
    for m in mults:
        res = analyze_trend(
            df, symbol, timeframe, atr=atr, use_zigzag=True, zz_atr_mult=m,
            min_bars=min_bars, max_age_hours=max_age_hours,
            reference_time=reference_time,
        )
        per_threshold[str(m)] = {
            "trend": res["trend"],
            "pivot_count": res["pivot_count"],
            "bos": res["bos"],
            "trend_age": res["trend_age"],
            "price_vs_last_pivot": res["price_vs_last_pivot"],
        }
        trends.append(res["trend"])

    base = analyze_trend(
        df, symbol, timeframe, atr=atr, use_zigzag=True,
        min_bars=min_bars, max_age_hours=max_age_hours,
        reference_time=reference_time,
    )
    out: dict[str, Any] = {
        "symbol": symbol,
        "timeframe": timeframe,
        "thresholds": per_threshold,
        "stable_thresholds": [str(m) for m in mults],
        "ema50": base["ema50"],
        "ema200": base["ema200"],
        "last_swing_high": base["last_swing_high"],
        "last_swing_low": base["last_swing_low"],
        "pivots": base["pivots"],
        "pivot_count": base["pivot_count"],
        "bos": base["bos"],
        "reason": "",
    }
    if trends[0] == trends[1]:
        out["trend"] = trends[0]
        out["unstable"] = False
        out["data_ok"] = trends[0] != "UNKNOWN"
        out["reason"] = (
            f"Stabilny trend {trends[0]} dla progów {mults[0]} i {mults[1]}"
        )
    else:
        out["trend"] = "UNSTABLE"
        out["unstable"] = True
        out["data_ok"] = out["trend"] != "UNKNOWN"
        out["reason"] = (
            f"Niestabilny trend między progami {mults[0]} ({trends[0]}) "
            f"i {mults[1]} -> UNSTABLE, kierunek BRAK"
        )
    return out
