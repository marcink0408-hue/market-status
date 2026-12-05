# lite/swing.py
# pylint: disable=import-error
"""Sygnał swing D1 — ocena ostatniej zamkniętej świecy D1.

Reguły (docs/SPEC.md): trend D1 (EMA50/EMA200), filtr W1 (resample W-FRI),
kierunek LONG/SHORT/BRAK, miejsce w strefie S/R, trigger (engulfing/pin bar/
wybicie korekty), poziomy entry/SL/TP/RR, statusy.
Wszystko wsteczne (brak lookahead).
"""

from __future__ import annotations

from datetime import timedelta

import pandas as pd

from lite.config import (  # noqa: E402
    CORRELATION_GROUPS,
    SWING_CORRECTION_BARS,
    SWING_ENTRY_TOLERANCE_ATR,
    SWING_EMA_FAST,
    SWING_EMA_SLOW,
    SWING_MAX_AGE_DAYS,
    SWING_MAX_CLOSE_FROM_EMA50_ATR,
    SWING_MAX_STOP_ATR,
    SWING_MIN_CANDLES,
    SWING_MIN_RR,
    SWING_PIN_BAR_KNOT_PCT,
    SWING_RISK_PER_UNIT,
    SWING_SL_BUFFER_ATR,
    SWING_TIME_EXIT_BARS,
    SWING_VALID_BARS,
    SWING_W1_EMA,
    correlation_group,
)
from lite.trend import atr, ema  # noqa: E402
from lite.zones import compute_zones  # noqa: E402

UP = "UP"
DOWN = "DOWN"
RANGE = "RANGE"
UNKNOWN = "UNKNOWN"
LONG = "LONG"
SHORT = "SHORT"
BRAK = "BRAK"

STATUS_NO_DIRECTION = "BRAK KIERUNKU"
STATUS_OBSERVE = "OBSERWUJ"
STATUS_PREPARATION = "PRZYGOTOWANIE"
STATUS_SIGNAL = "SYGNAŁ"


def _ema(series: pd.Series, period: int) -> pd.Series:
    return series.ewm(span=period, adjust=False, min_periods=period).mean()


def _atr(df: pd.DataFrame, period: int = 14) -> pd.Series:
    return atr(df, period=period)


def _trend_d1(df: pd.DataFrame) -> tuple[str, float, float, float]:
    """Zwraca (trend, close, ema_fast, ema_slow) dla D1."""
    close = float(df["close"].iloc[-1])
    ema_fast = float(_ema(df["close"], SWING_EMA_FAST).iloc[-1])
    ema_slow = float(_ema(df["close"], SWING_EMA_SLOW).iloc[-1])
    if close > ema_fast > ema_slow:
        trend = UP
    elif close < ema_fast < ema_slow:
        trend = DOWN
    else:
        trend = RANGE
    return trend, close, ema_fast, ema_slow


def _trend_w1(df_d1: pd.DataFrame) -> tuple[str, float | None]:
    """Resample D1 do tygodni (W-FRI). Tylko zakończone tygodnie.

    Zwraca (trend, close_w). Tydzień niezakończony na dzień t jest pominięty:
    jeśli ostatnia dostępna świeca D1 nie jest piątkiem (W-FRI), najnowszy
    niepełny tydzień zostaje usunięty przed wyznaczeniem trendu W1.
    """
    weekly = (
        df_d1.resample("W-FRI", label="left", closed="left", origin="epoch")
        .agg({"open": "first", "high": "max", "low": "min", "close": "last"})
        .dropna()
    )
    if len(weekly) == 0:
        return UNKNOWN, None
    # Pomijamy nieukończony bieżący tydzień (ostatnia świeca D1 nie jest piątkiem = dayofweek 4).
    last_day = pd.Timestamp(df_d1.index[-1])
    if int(last_day.day_of_week) != 4:
        weekly = weekly.iloc[:-1]
    if len(weekly) < SWING_W1_EMA + 1:
        return UNKNOWN, None
    close_w = float(weekly["close"].iloc[-1])
    ema_w = float(_ema(weekly["close"], SWING_W1_EMA).iloc[-1])
    if close_w > ema_w:
        return UP, close_w
    if close_w < ema_w:
        return DOWN, close_w
    return RANGE, close_w


def _direction(trend_d1: str, trend_w1: str) -> tuple[str, str]:
    """Zwraca (direction, reason po polsku)."""
    if trend_d1 == UP and trend_w1 != DOWN:
        return LONG, "Trend D1 UP, filtr W1 nie-DOWN -> LONG"
    if trend_d1 == DOWN and trend_w1 != UP:
        return SHORT, "Trend D1 DOWN, filtr W1 nie-UP -> SHORT"
    if trend_d1 == RANGE:
        return BRAK, "Trend D1 RANGE — brak kierunku"
    if trend_d1 == UP and trend_w1 == DOWN:
        return BRAK, "D1 UP ale W1 DOWN — trendy przeciwne, brak kierunku"
    if trend_d1 == DOWN and trend_w1 == UP:
        return BRAK, "D1 DOWN ale W1 UP — trendy przeciwne, brak kierunku"
    if trend_w1 == UNKNOWN:
        return BRAK, "Brak danych W1 (tydzień nie potwierdzony) — brak kierunku"
    return BRAK, "Brak warunków dla kierunku LONG lub SHORT"


def _pin_bar(row: pd.Series, direction: str) -> bool:
    lo = float(row["low"]); hi = float(row["high"])
    op = float(row["open"]); cl = float(row["close"])
    rng = hi - lo
    if rng <= 0:
        return False
    lower_wick = min(op, cl) - lo
    upper_wick = hi - max(op, cl)
    if direction == LONG:
        return lower_wick >= SWING_PIN_BAR_KNOT_PCT * rng and cl > lo + (2.0 / 3.0) * rng
    return upper_wick >= SWING_PIN_BAR_KNOT_PCT * rng and cl < hi - (2.0 / 3.0) * rng


def _engulfing(prev: pd.Series, row: pd.Series, direction: str) -> bool:
    po = float(prev["open"]); pc = float(prev["close"])
    op = float(row["open"]); cl = float(row["close"])
    if direction == LONG:
        return pc < po and cl > op and op <= pc and cl >= po
    return pc > po and cl < op and op >= pc and cl <= po


def _correction_breakout(df: pd.DataFrame, direction: str) -> bool:
    """>=2 kolejne zamknięcia przeciw trendowi, a wybicie ekstremum poprzedniej świecy."""
    n = len(df)
    if n < SWING_CORRECTION_BARS + 2:
        return False
    closes = df["close"].astype("float64")
    if direction == LONG:
        for i in range(1, SWING_CORRECTION_BARS + 1):
            if closes.iloc[-i] >= closes.iloc[-i - 1]:
                return False
        return float(closes.iloc[-1]) > float(df["high"].iloc[-2])
    for i in range(1, SWING_CORRECTION_BARS + 1):
        if closes.iloc[-i] <= closes.iloc[-i - 1]:
            return False
    return float(closes.iloc[-1]) < float(df["low"].iloc[-2])


def _trigger(df: pd.DataFrame, direction: str) -> tuple[bool, str]:
    """Sprawdza trigger na ostatniej zamkniętej świecy. Zwraca (ok, typ)."""
    if len(df) < 2:
        return False, ""
    row = df.iloc[-1]
    prev = df.iloc[-2]
    if _engulfing(prev, row, direction):
        return True, "engulfing"
    if _pin_bar(row, direction):
        return True, "pin_bar"
    if _correction_breakout(df, direction):
        return True, "wybicie_korekty"
    return False, ""


def _zones(df_1d: pd.DataFrame, price: float) -> dict:
    """Strefy wyłącznie z D1. compute_zones reçoit D1 jako obie ramki; etykieta tf wymuszona na "1D"."""
    zones = compute_zones(df_1d, df_1d, price)
    # Wymuś etykietę D1 na wszystkich strefach zwróconych z compute_zones (brak 4H w tym silniku).
    for key in ("nearest_support", "nearest_resistance"):
        z = zones.get(key)
        if z:
            z["tf"] = "1D"
    for z in zones.get("other_zones", []):
        z["tf"] = "1D"
    return zones


def _in_place(direction: str, price: float, ema50: float, zones: dict, atr_val: float) -> tuple[bool, dict | None]:
    """Cena w miejscu (w strefie zgodnej z kierunkiem lub <=0.5 ATR od niej/EMA50)."""
    bufor = SWING_SL_BUFFER_ATR * atr_val
    if direction == LONG:
        sup = zones.get("nearest_support")
        poziom = sup["high"] if sup else ema50
        return price >= poziom and price <= poziom + bufor, sup
    res = zones.get("nearest_resistance")
    poziom = res["low"] if res else ema50
    return price <= poziom and price >= poziom - bufor, res


def evaluate(symbol: str, d1: pd.DataFrame) -> dict:
    """Ocena sygnału swing dla ostatniej zamkniętej świecy D1.

    d1: ramka OHLC (open/high/low/close, indeks datetime UTC), tylko zamknięte świece,
        posortowana rosnąco. Ostatni wiersz to dzień t.
    """
    result: dict = {
        "symbol": symbol,
        "date": None,
        "price": None,
        "atr": None,
        "trend_d1": UNKNOWN,
        "trend_w1": UNKNOWN,
        "direction": BRAK,
        "status": STATUS_NO_DIRECTION,
        "reason": "",
        "watch_zone": None,
        "signal": None,
        "management": None,
        "correlation_group": correlation_group(symbol),
    }
    n = int(len(d1)) if d1 is not None else 0
    if n < SWING_MIN_CANDLES:
        result["reason"] = (
            f"Za mało świec D1: {n} < minimum {SWING_MIN_CANDLES} — brak danych do oceny."
        )
        return result

    last_ts = pd.Timestamp(d1.index[-1])
    if last_ts.tzinfo is None:
        last_ts = last_ts.tz_localize("UTC")
    now = pd.Timestamp.now(tz="UTC")
    age_days = (now.normalize().date() - last_ts.normalize().date()).days
    if age_days > SWING_MAX_AGE_DAYS:
        result["reason"] = (
            f"Ostatnia świeca D1 starsza niż {SWING_MAX_AGE_DAYS} dni ({age_days} dn) — "
            "dane nieaktualne, brak kierunku."
        )
        return result

    trend_d1, price, ema50, _ema200 = _trend_d1(d1)
    trend_w1, close_w = _trend_w1(d1)
    direction_val, dir_reason = _direction(trend_d1, trend_w1)

    atr_series = _atr(d1)
    atr_val = float(atr_series.iloc[-1]) if not pd.isna(atr_series.iloc[-1]) else None
    if atr_val is None or atr_val <= 0:
        result["reason"] = "Nie można obliczyć ATR — brak sygnału."
        result.update(
            trend_d1=trend_d1,
            trend_w1=trend_w1 if close_w is not None else UNKNOWN,
            direction=BRAK,
            status=STATUS_NO_DIRECTION,
        )
        return result

    zones = _zones(d1, price)

    # Dystanse od EMA50 i od strefy (w ATR i w %), obliczane gdy kierunek znany.
    dist_ema50_atr = abs(price - ema50) / atr_val
    dist_zone_price = 0.0
    zone_ref = None
    if direction_val == LONG:
        sup = zones.get("nearest_support")
        if sup:
            zone_ref = sup["high"]
            if price > sup["high"]:
                dist_zone_price = price - sup["high"]
    else:
        res = zones.get("nearest_resistance")
        if res:
            zone_ref = res["low"]
            if price < res["low"]:
                dist_zone_price = res["low"] - price
    dist_zone_atr = dist_zone_price / atr_val if atr_val else 0.0
    dist_zone_pct = (dist_zone_price / price * 100.0) if price else 0.0

    result.update(
        date=last_ts.tz_convert("UTC").isoformat(),
        price=round(price, 6),
        atr=round(atr_val, 6),
        ema50=round(ema50, 6),
        dist_ema50_atr=round(dist_ema50_atr, 4),
        dist_zone_atr=round(dist_zone_atr, 4),
        dist_zone_pct=round(dist_zone_pct, 4),
        trend_d1=trend_d1,
        trend_w1=trend_w1 if close_w is not None else UNKNOWN,
        direction=direction_val,
    )

    if direction_val == BRAK:
        result["status"] = STATUS_NO_DIRECTION
        result["reason"] = dir_reason
        return result

    # --- Miejsce ---
    in_place, zone = _in_place(direction_val, price, ema50, zones, atr_val)
    watch_zone = None
    if zone:
        watch_zone = {
            "low": zone["low"],
            "high": zone["high"],
            "tf": zone["tf"],
            "touches": zone["touches"],
        }
        ref = zone["high"] if direction_val == LONG else zone["low"]
        dist = abs(price - ref) / atr_val
        result["watch_zone"] = {**watch_zone, "dist_atr": round(dist, 4)}

    if not in_place:
        result["status"] = STATUS_OBSERVE
        rozciag = ""
        if dist_ema50_atr > SWING_MAX_CLOSE_FROM_EMA50_ATR:
            rozciag = (
                f" Cena rozciągnięta {dist_ema50_atr:.2f} ATR od EMA50 ({ema50:.4f}) — "
                "zbyt daleko, czekaj na korektę."
            )
        strona = "nad" if price > ema50 else "pod"
        ema_txt = f"Cena {dist_ema50_atr:.2f} ATR {strona} EMA50 ({ema50:.4f})"
        if zone:
            result["reason"] = (
                f"Kierunek {direction_val}, ale cena poza miejscem. {ema_txt} - czekaj na korektę "
                f"do ok. {ema50:.4f} lub do strefy {zone['low']:.4f}-{zone['high']:.4f} "
                f"({zone['tf']}, {zone['touches']} dotknięć); potem szukaj świecy potwierdzającej.{rozciag}"
            )
        else:
            result["reason"] = (
                f"Kierunek {direction_val}, ale cena poza miejscem (brak strefy S/R w pobliżu). "
                f"{ema_txt}{rozciag}"
            )
        return result

    # Cena w miejscu, ale brak świecy potwierdzającej -> PRZYGOTOWANIE.
    trigger_ok, trigger_type = _trigger(d1, direction_val)
    if not trigger_ok:
        opis = (
            "engulfing (poprzednia przeciwna, obecna w kierunku, otwarcie<=zamknięcie prev, "
            "zamknięcie>=otwarcie prev) "
            "lub pin bar (knot >=60% zakresu, close w extremo 1/3) "
            "lub wybicie korekty (>=2 zamknięcia przeciw trendowi, wybicie high/low poprzedniej świecy)"
        )
        lvl = zone["high"] if direction_val == LONG else zone["low"]
        rozciag = ""
        if dist_ema50_atr > SWING_MAX_CLOSE_FROM_EMA50_ATR:
            rozciag = (
                f" Uwaga: cena rozciągnięta {dist_ema50_atr:.2f} ATR od EMA50 ({ema50:.4f}) — "
                "zbyt daleko, czekaj na korektę przed wejściem."
            )
        result["status"] = STATUS_PREPARATION
        result["reason"] = (
            f"Cena w miejscu (strefa {lvl:.4f}), brak świecy potwierdzającej. "
            f"EMA50: {ema50:.4f}, cena {dist_ema50_atr:.2f} ATR od EMA50 - czekaj na korektę do ok. "
            f"{ema50:.4f} lub do strefy {zone['low']:.4f}-{zone['high']:.4f}; potem szukaj świecy potwierdzającej. "
            f"Szukaj: {opis}. Wejście przy zamknięciu powyżej {lvl:.4f} (LONG) / poniżej {lvl:.4f} (SHORT).{rozciag}"
        )
        return result

    # --- Poziomy (SYGNAŁ) ---
    lo = float(d1["low"].iloc[-1])
    hi = float(d1["high"].iloc[-1])
    if direction_val == LONG:
        sl_candidates = [lo]
        if zone:
            sl_candidates.append(zone["low"])
        sl = min(sl_candidates) - SWING_SL_BUFFER_ATR * atr_val
        target = None
        res = zones.get("nearest_resistance")
        if res and res["low"] > price:
            target = res["low"]
        else:
            for oz in zones.get("other_zones", []):
                if oz["low"] > price:
                    target = oz["low"]
                    break
        if target is None:
            result["status"] = STATUS_SIGNAL
            result["reason"] = "Trigger ale brak strefy oporu powyżej entry — brak celu."
            return result
    else:
        sl_candidates = [hi]
        if zone:
            sl_candidates.append(zone["high"])
        sl = max(sl_candidates) + SWING_SL_BUFFER_ATR * atr_val
        target = None
        sup = zones.get("nearest_support")
        if sup and sup["high"] < price:
            target = sup["high"]
        else:
            for oz in zones.get("other_zones", []):
                if oz["high"] < price:
                    target = oz["high"]
                    break
        if target is None:
            result["status"] = STATUS_SIGNAL
            result["reason"] = "Trigger ale brak strefy wsparcia poniżej entry — brak celu."
            return result

    risk = abs(price - sl)
    if risk <= 0:
        result["status"] = STATUS_SIGNAL
        result["reason"] = "Stop na cenie entry (risk=0) — brak sygnału."
        return result
    stop_atr = risk / atr_val
    if stop_atr > SWING_MAX_STOP_ATR:
        result["status"] = STATUS_SIGNAL
        result["reason"] = (
            f"Stop zbyt daleko: {stop_atr:.2f} ATR > max {SWING_MAX_STOP_ATR} ATR — brak sygnału."
        )
        return result
    rr = abs(target - price) / risk
    if rr < SWING_MIN_RR:
        result["status"] = STATUS_SIGNAL
        result["reason"] = f"RR {rr:.2f} < minimum {SWING_MIN_RR} — brak sygnału."
        return result

    valid_until = last_ts + timedelta(days=SWING_VALID_BARS)
    move_sl_to_entry_at = price + (risk if direction_val == LONG else -risk)

    result["status"] = STATUS_SIGNAL
    stop_pct = abs(entry - sl) / price * 100.0 if price else 0.0
    target_pct = abs(target - price) / price * 100.0 if price else 0.0
    result["signal"] = {
        "type": trigger_type,
        "entry": round(price, 6),
        "stop": round(sl, 6),
        "target": round(target, 6),
        "rr": round(rr, 4),
        "stop_pct": round(stop_pct, 4),
        "target_pct": round(target_pct, 4),
        "stop_atr": round(stop_atr, 4),
        "entry_to_stop_atr": round(stop_atr, 4),
        "risk_per_unit": SWING_RISK_PER_UNIT,
        "valid_until": valid_until.tz_convert("UTC").isoformat(),
    }
    result["management"] = {
        "move_sl_to_entry_at": round(move_sl_to_entry_at, 6),
        "time_exit_bars": SWING_TIME_EXIT_BARS,
    }
    result["reason"] = (
        f"SYGNAŁ {direction_val} {trigger_type}: entry={price:.4f}, SL={sl:.4f}, "
        f"TP={target:.4f}, RR={rr:.2f}."
    )
    return result