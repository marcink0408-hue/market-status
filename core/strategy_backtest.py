"""Symulacja strategii S2 i S3 oraz wspólny runner wywołujący S1 przez
core.backtest (tryb next_open).

Wspólne reguły: koszt 0.05R na transakcję, jedna pozycja na instrument i
strategię, brak lookahead, wypełnienie po cenie open przy gapie poza SL,
w jednej świecy SL sprawdzany przed TP, R = odległość SL od ceny wejścia.
Transakcje przypisuje się do okresu wg daty SYGNAŁU.
"""

from __future__ import annotations

from typing import Optional

import pandas as pd

from .backtest import _simulate
from . import strategies


COST_R = 0.05


def _stats(trades: list[dict]) -> dict:
    rs = [t["result_r"] for t in trades if t.get("result_r") is not None]
    n = len(rs)
    avg_r = sum(rs) / n if n else 0.0
    if n > 1:
        mean = avg_r
        var = sum((r - mean) ** 2 for r in rs) / (n - 1)
        se = (var ** 0.5) / (n ** 0.5)
    else:
        se = 0.0
    wins = sum(1 for r in rs if r > 0)
    win_rate = wins / n if n else 0.0
    return {
        "n": n,
        "avgR": round(avg_r, 4),
        "SE": round(se, 4),
        "win_rate": round(win_rate, 4),
        "sumR": round(sum(rs), 4),
    }


def _period_years(start_date: Optional[str], end_date: Optional[str],
                  df: pd.DataFrame) -> float:
    if start_date is None:
        start_date = str(df.index.min().date())
    if end_date is None:
        end_date = str(df.index.max().date())
    days = (pd.Timestamp(end_date) - pd.Timestamp(start_date)).days
    return max(days / 365.25, 1e-9)


# ---------------------------------------------------------------- S2 symulacja

def simulate_s2(df: pd.DataFrame, symbol: str,
                start_date: Optional[str], end_date: Optional[str]) -> list[dict]:
    cutoff_start = pd.Timestamp(start_date) if start_date else None
    cutoff_end = pd.Timestamp(end_date) if end_date else None
    signals = strategies.generate_s2_signals(df)
    trades: list[dict] = []
    n = len(df)
    open_ = df["open"]
    close = df["close"]
    low = df["low"]
    high = df["high"]

    for sig in signals:
        sd = sig["signal_date"]
        if cutoff_start is not None and sd < cutoff_start:
            continue
        if cutoff_end is not None and sd > cutoff_end:
            continue
        i = sig["signal_idx"]
        entry_idx = i + 1
        if entry_idx >= n:
            continue
        entry_price = float(open_.iloc[entry_idx])
        risk = 2.0 * sig["atr_t"]
        if risk <= 0:
            continue
        sma5 = sig["sma5_t"]
        direction = sig["direction"]
        if direction == "LONG":
            stop = entry_price - risk
            target = None
        else:
            stop = entry_price + risk
            target = None

        exit_price = None
        exit_reason = "TIME_EXIT"
        exit_idx = min(entry_idx + 10, n - 1)
        for j in range(entry_idx + 1, min(entry_idx + 10, n - 1) + 1):
            if direction == "LONG":
                if float(low.iloc[j]) <= stop:
                    exit_price = stop
                    exit_reason = "SL"
                    exit_idx = j
                    break
                if float(close.iloc[j]) > sma5:
                    exit_price = float(close.iloc[j])
                    exit_reason = "SMA5"
                    exit_idx = j
                    break
            else:
                if float(high.iloc[j]) >= stop:
                    exit_price = stop
                    exit_reason = "SL"
                    exit_idx = j
                    break
                if float(close.iloc[j]) < sma5:
                    exit_price = float(close.iloc[j])
                    exit_reason = "SMA5"
                    exit_idx = j
                    break
        if exit_price is None:
            exit_price = float(close.iloc[exit_idx])

        gross = ((exit_price - entry_price) / risk if direction == "LONG"
                 else (entry_price - exit_price) / risk)
        result_r = gross - COST_R

        trades.append({
            "symbol": symbol, "strategy": "S2", "type": "RSI2_MEANREV",
            "direction": direction,
            "entry": round(entry_price, 4),
            "stop": round(stop, 4),
            "target": round(target, 4) if target is not None else None,
            "exit_price": round(exit_price, 4),
            "result_r": round(result_r, 4),
            "exit_reason": exit_reason,
            "signal_date": str(sd.date()),
            "signal_entry": round(entry_price, 4),
            "entry_date": str(df.index[entry_idx].date()),
            "exit_date": str(df.index[exit_idx].date()),
        })
    return trades


# ---------------------------------------------------------------- S3 symulacja

def simulate_s3(df: pd.DataFrame, symbol: str,
                start_date: Optional[str], end_date: Optional[str]) -> list[dict]:
    cutoff_start = pd.Timestamp(start_date) if start_date else None
    cutoff_end = pd.Timestamp(end_date) if end_date else None
    signals = strategies.generate_s3_signals(df)
    trades: list[dict] = []
    n = len(df)
    open_ = df["open"]
    close = df["close"]
    low = df["low"]
    high = df["high"]

    for sig in signals:
        sd = sig["signal_date"]
        if cutoff_start is not None and sd < cutoff_start:
            continue
        if cutoff_end is not None and sd > cutoff_end:
            continue
        i = sig["signal_idx"]
        entry_idx = i + 1  # zlecenie ważne tylko na świecę t+1
        if entry_idx >= n:
            continue
        o = float(open_.iloc[entry_idx])
        h = float(high.iloc[entry_idx])
        l = float(low.iloc[entry_idx])
        entry_level = sig["entry_level"]
        direction = sig["direction"]

        # Wypełnienie tylko na t+1; przy gapie poza poziomem -> open.
        if direction == "LONG":
            if h < entry_level:
                continue  # wygasł, brak transakcji
            entry_price = max(o, entry_level)
        else:
            if l > entry_level:
                continue
            entry_price = min(o, entry_level)

        risk = 1.5 * sig["atr_t"]
        if risk <= 0:
            continue
        if direction == "LONG":
            stop = entry_price - risk
            target = entry_price + 2.0 * risk
        else:
            stop = entry_price + risk
            target = entry_price - 2.0 * risk

        exit_price = None
        exit_reason = "TIME_EXIT"
        exit_idx = min(entry_idx + 20, n - 1)
        for j in range(entry_idx + 1, min(entry_idx + 20, n - 1) + 1):
            hh = float(high.iloc[j])
            ll = float(low.iloc[j])
            if direction == "LONG":
                if ll <= stop:
                    exit_price = stop
                    exit_reason = "SL"
                    exit_idx = j
                    break
                if hh >= target:
                    exit_price = target
                    exit_reason = "TP"
                    exit_idx = j
                    break
            else:
                if hh >= stop:
                    exit_price = stop
                    exit_reason = "SL"
                    exit_idx = j
                    break
                if ll <= target:
                    exit_price = target
                    exit_reason = "TP"
                    exit_idx = j
                    break
        if exit_price is None:
            exit_price = float(close.iloc[exit_idx])

        gross = ((exit_price - entry_price) / risk if direction == "LONG"
                 else (entry_price - exit_price) / risk)
        result_r = gross - COST_R

        trades.append({
            "symbol": symbol, "strategy": "S3", "type": "NR7",
            "direction": direction,
            "entry": round(entry_price, 4),
            "stop": round(stop, 4),
            "target": round(target, 4),
            "exit_price": round(exit_price, 4),
            "result_r": round(result_r, 4),
            "exit_reason": exit_reason,
            "signal_date": str(sd.date()),
            "signal_entry": round(entry_level, 4),
            "entry_date": str(df.index[entry_idx].date()),
            "exit_date": str(df.index[exit_idx].date()),
        })
    return trades


# ---------------------------------------------------------------- wspólny runner

def run_strategy(symbol: str, strategy: str, df: pd.DataFrame,
                 start_date: Optional[str], end_date: Optional[str]) -> list[dict]:
    """Uruchamia strategię dla instrumentu w zakresie dat (wg daty sygnału).

    strategy: "S1" -> core.backtest._simulate (next_open, W3).
              "S2" -> simulate_s2.
              "S3" -> simulate_s3.
    """
    if strategy == "S1":
        trades = _simulate(df, symbol, start_date=start_date,
                           end_date=end_date, entry_mode="next_open")
        for t in trades:
            t["strategy"] = "S1"
        return trades
    if strategy == "S2":
        return simulate_s2(df, symbol, start_date, end_date)
    if strategy == "S3":
        return simulate_s3(df, symbol, start_date, end_date)
    raise ValueError(f"Nieznana strategia: {strategy}")


