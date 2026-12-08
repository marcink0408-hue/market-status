"""Rejestr strategii handlowych.

Każda strategia ma id, polską nazwę wyświetlaną i funkcję
evaluate(df, cfg) zwracającą:
    {"direction": "LONG"|"SHORT"|None,
     "conditions": [{"nazwa": str, "spełniony": bool, "waga": float}],
     "signal": dict | None}
Zgodność % = suma wag spełnionych / suma wag dla lepszego kierunku (0-100).
Sygnał READY tylko przy 100%.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Callable

import pandas as pd

from .config import ATR_PERIOD, SMA_FAST, SMA_SLOW
from .indicators import atr14, nr7, sma50, sma200, weekly_fib_pivots


@dataclass
class Strategy:
    id: str
    name: str
    evaluate: Callable[[pd.DataFrame, dict], dict]


REGISTRY: dict[str, Strategy] = {}


def register(strategy: Strategy) -> None:
    REGISTRY[strategy.id] = strategy


def get(strategy_id: str) -> Strategy | None:
    return REGISTRY.get(strategy_id)


def all_strategies() -> list[Strategy]:
    return list(REGISTRY.values())


# ---------------------------------------------------------------- helpers


def _conformity(conditions: list[dict]) -> tuple[float, str | None]:
    by_dir: dict[str, list[dict]] = {"LONG": [], "SHORT": []}
    for cond in conditions:
        d = cond.get("direction")
        if d in by_dir:
            by_dir[d].append(cond)
    best_dir = None
    best_pct = 0.0
    best_missing: str | None = None
    for d, conds in by_dir.items():
        total_w = sum(float(c.get("waga", 0)) for c in conds)
        if total_w <= 0:
            continue
        fulfilled_w = sum(float(c.get("waga", 0)) for c in conds if bool(c.get("spełniony")))
        pct = fulfilled_w / total_w * 100.0
        missing = None
        for c in conds:
            if not bool(c.get("spełniony")):
                missing = c.get("nazwa")
                break
        if pct > best_pct:
            best_pct = pct
            best_dir = d
            best_missing = missing
    if best_dir is None:
        return 0.0, None
    return round(best_pct, 2), best_missing


def _atr_value(df: pd.DataFrame, i: int) -> float:
    atr = atr14(df, ATR_PERIOD)
    v = float(atr.iloc[i]) if i < len(atr) else float("nan")
    return v if v == v and v > 0 else 0.0


# ---------------------------------------------------------------- legacy_setups


def _evaluate_legacy(df: pd.DataFrame, cfg: dict) -> dict:
    from .setups import detect, watch_status

    n = len(df)
    if n == 0:
        return {"direction": None, "conditions": [], "signal": None, "zgodnosc_pct": 0.0, "brakuje": None}

    i = n - 1
    sig = detect(df, i)
    conditions: list[dict] = []

    if sig is not None:
        conditions.append({"nazwa": "Reżim zgodny z kierunkiem", "spełniony": True, "waga": 1.0, "direction": sig.direction})
        conditions.append({"nazwa": "Setup spełniony (READY)", "spełniony": True, "waga": 2.0, "direction": sig.direction})
        signal = {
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
            "valid_until": sig.valid_until.isoformat(),
            "reason": sig.reason,
            "signal_bar_date": sig.signal_bar_date.isoformat(),
            "strategy": "legacy_setups",
        }
    else:
        watch = watch_status(df, i)
        regime = watch.status
        direction = "LONG" if regime == "UP" else ("SHORT" if regime == "DOWN" else None)
        if direction:
            conditions.append({"nazwa": "Reżim zgodny z kierunkiem", "spełniony": True, "waga": 1.0, "direction": direction})
        conditions.append({"nazwa": "Setup spełniony (READY)", "spełniony": False, "waga": 2.0, "direction": direction or "LONG"})
        signal = None

    conformity, missing = _conformity(conditions)
    return {
        "direction": (conditions[0]["direction"] if conditions else None),
        "conditions": conditions,
        "signal": signal,
        "zgodnosc_pct": conformity,
        "brakuje": missing,
    }


# ---------------------------------------------------------------- S3 NR7


def _evaluate_nr7(df: pd.DataFrame, cfg: dict) -> dict:
    n = len(df)
    if n < 7:
        return {"direction": None, "conditions": [], "signal": None, "zgodnosc_pct": 0.0, "brakuje": None}

    i = n - 1
    atr = _atr_value(df, i)
    close = float(df["close"].iloc[i])
    ema50_vals = sma50(df["close"])
    ema50 = float(ema50_vals.iloc[i]) if pd.notna(ema50_vals.iloc[i]) else None

    ranges = (df["high"].iloc[i - 6 : i + 1] - df["low"].iloc[i - 6 : i + 1]).reset_index(drop=True)
    current_range = float(ranges.iloc[-1])
    sorted_ranges = sorted(float(r) for r in ranges)
    rank = sorted_ranges.index(current_range) + 1

    is_nr7 = rank == 1
    direction = None
    conditions: list[dict] = []
    if is_nr7:
        direction = "SHORT" if (ema50 is not None and close <= ema50) else "LONG"
        conditions.append({"nazwa": "NR7 (zakres najmniejszy z 7)", "spełniony": True, "waga": 1.0, "direction": direction})
        conformity = 100.0
        missing = None
    else:
        if rank == 2:
            conformity = 80.0
        elif rank == 3:
            conformity = 60.0
        else:
            conformity = 0.0
        direction = "SHORT" if (ema50 is not None and close <= ema50) else ("LONG" if ema50 is not None else "SHORT")
        conditions.append({"nazwa": "NR7 (zakres najmniejszy z 7)", "spełniony": False, "waga": 1.0, "direction": direction})
        missing = "NR7 (zakres najmniejszy z 7)"

    signal = None
    if is_nr7 and atr > 0:
        if direction == "SHORT":
            entry = float(df["low"].iloc[i])
            stop = float(df["high"].iloc[i])
        else:
            entry = float(df["high"].iloc[i])
            stop = float(df["low"].iloc[i])
        dist = abs(entry - stop)
        target = entry - 2.0 * dist if direction == "SHORT" else entry + 2.0 * dist
        signal_bar_date = pd.Timestamp(df.index[i]).to_pydatetime()
        valid_until = _add_trading_days(signal_bar_date, 1)
        signal = {
            "type": "NR7",
            "direction": direction,
            "order_type": "SELL_STOP" if direction == "SHORT" else "BUY_STOP",
            "entry": round(entry, 6),
            "stop": round(stop, 6),
            "target": round(target, 6),
            "rr": 2.0,
            "stop_atr": round(dist / atr, 2) if atr > 0 else 0.0,
            "valid_until": valid_until.isoformat(),
            "reason": f"NR7: zakres H-L najmniejszy z 7 ostatnich świec, kierunek {direction}, stop zlecenie na High[t]/Low[t], ważne 1 świecę",
            "signal_bar_date": signal_bar_date.isoformat(),
            "strategy": "S3",
        }

    return {
        "direction": direction,
        "conditions": conditions,
        "signal": signal,
        "zgodnosc_pct": round(conformity, 2),
        "brakuje": missing,
        "rank": rank,
    }


def _add_trading_days(start: datetime, n: int) -> datetime:
    day = start
    added = 0
    while added < n:
        day += timedelta(days=1)
        if day.weekday() < 5:
            added += 1
    return day


# ---------------------------------------------------------------- S4 Trend 50/200 + Pivot


def _evaluate_s4(df: pd.DataFrame, cfg: dict) -> dict:
    n = len(df)
    if n < max(SMA_SLOW, 7):
        return {"direction": None, "conditions": [], "signal": None, "zgodnosc_pct": 0.0, "brakuje": None}

    i = n - 1
    s50 = float(sma50(df["close"]).iloc[i])
    s200 = float(sma200(df["close"]).iloc[i])
    atr = _atr_value(df, i)
    pivots = weekly_fib_pivots(df)
    c = float(df["close"].iloc[i])
    h = float(df["high"].iloc[i])
    l = float(df["low"].iloc[i])

    conditions: list[dict] = []
    direction: str | None = None
    signal_level: str | None = None
    level_price: float | None = None

    if pivots is None:
        return {
            "direction": None,
            "conditions": [],
            "signal": None,
            "zgodnosc_pct": 0.0,
            "brakuje": "Brak pivotów tygodniowych",
        }

    if s50 > s200:
        regime_dir = "LONG"
        regime_ok = True
    elif s50 < s200:
        regime_dir = "SHORT"
        regime_ok = True
    else:
        regime_dir = None
        regime_ok = False

    trigger: str | None = None
    if regime_dir == "LONG":
        for lvl_name in ("s1", "s2"):
            lvl = pivots.get(lvl_name)
            if lvl is None:
                continue
            if l <= lvl and c > lvl:
                trigger = "LONG"
                signal_level = lvl_name.upper()
                level_price = lvl
                break
    elif regime_dir == "SHORT":
        for lvl_name in ("r1", "r2"):
            lvl = pivots.get(lvl_name)
            if lvl is None:
                continue
            if h >= lvl and c < lvl:
                trigger = "SHORT"
                signal_level = lvl_name.upper()
                level_price = lvl
                break

    direction = trigger or regime_dir

    conditions.append({"nazwa": "Reżim zgodny z kierunkiem (SMA50 vs SMA200)", "spełniony": bool(regime_ok and direction == regime_dir), "waga": 1.0, "direction": direction or regime_dir or "LONG"})

    blisko = False
    if level_price is not None and atr > 0:
        if direction == "LONG":
            blisko = (l - level_price) <= 0.5 * atr and l <= level_price
        else:
            blisko = (level_price - h) <= 0.5 * atr and h >= level_price
    conditions.append({"nazwa": "Cena blisko poziomu pivot (≤ 0,5 ATR)", "spełniony": blisko, "waga": 1.0, "direction": direction or "LONG"})

    dotkniecie = False
    if level_price is not None:
        dotkniecie = (l <= level_price) if direction == "LONG" else (h >= level_price)
    conditions.append({"nazwa": "Dotknięcie poziomu pivot", "spełniony": dotkniecie, "waga": 1.0, "direction": direction or "LONG"})

    zamkniecie = False
    if level_price is not None:
        zamkniecie = (c > level_price) if direction == "LONG" else (c < level_price)
    conditions.append({"nazwa": "Zamknięcie po właściwej stronie poziomu", "spełniony": zamkniecie, "waga": 1.0, "direction": direction or "LONG"})

    conformity, missing = _conformity(conditions)

    signal = None
    if conformity == 100.0 and level_price is not None and atr > 0 and direction:
        sl_dist = 1.5 * atr
        if direction == "LONG":
            entry = level_price
            stop = entry - sl_dist
        else:
            entry = level_price
            stop = entry + sl_dist
        target = entry + 2 * sl_dist if direction == "LONG" else entry - 2 * sl_dist
        signal_bar_date = pd.Timestamp(df.index[i]).to_pydatetime()
        valid_until = _add_trading_days(signal_bar_date, 1)
        signal = {
            "type": "S4",
            "direction": direction,
            "order_type": "BUY_STOP" if direction == "LONG" else "SELL_STOP",
            "entry": round(entry, 6),
            "stop": round(stop, 6),
            "target": round(target, 6),
            "rr": 2.0,
            "stop_atr": 1.5,
            "stop_pct": round(sl_dist / entry * 100.0, 2),
            "target_pct": round(2 * sl_dist / entry * 100.0, 2),
            "valid_until": valid_until.isoformat(),
            "reason": f"S4 Trend 50/200 + Pivot: {direction} na poziomie {signal_level} {level_price}, stop 1.5*ATR, TP 2R, ważne 1 sesję, wyjście czasowe po 15 świecach",
            "signal_bar_date": signal_bar_date.isoformat(),
            "strategy": "S4",
            "pivot_level": signal_level,
            "pivot_price": level_price,
            "time_exit_bars": 15,
        }

    return {
        "direction": direction,
        "conditions": conditions,
        "signal": signal,
        "zgodnosc_pct": round(conformity, 2),
        "brakuje": missing,
        "regime": regime_dir,
    }


# ---------------------------------------------------------------- rejestracja


def _init_default_strategies() -> None:
    register(Strategy(id="legacy_setups", name="Setupy klasyczne", evaluate=_evaluate_legacy))
    register(Strategy(id="S3", name="NR7", evaluate=_evaluate_nr7))
    register(Strategy(id="S4", name="Trend 50/200 + Pivot", evaluate=_evaluate_s4))


_init_default_strategies()