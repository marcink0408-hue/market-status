"""Raport backtestu: W0/W1/W2, baseline losowy, benchmark Donchian 55.
Okresy: A = 2016-2021, B = 2022-2026, razem. Dane wyłącznie z data_cache/.
Brak sieci. Nie zmienia parametrów setups.py/config.
"""

from __future__ import annotations

import json
import math
import os
import statistics
from collections import defaultdict
from datetime import datetime

import numpy as np
import pandas as pd

from core import indicators, setups
from core.config import (
    ATR_PERIOD,
    BREAKOUT_SL_ATR,
    DONCHIAN,
    ENTRY_BUFFER_ATR,
    INSTRUMENTS,
    RR,
    SL_BUFFER_ATR,
    SL_MAX_ATR,
    SL_MIN_ATR,
    TIME_EXIT_BARS,
    VALID_BARS,
)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE_DIR = os.path.join(ROOT, "data_cache")
REPORT_DIR = os.path.join(ROOT, "output")
REPORT_FILE = os.path.join(REPORT_DIR, "backtest_report.json")

COST_R = 0.05
SEED = 42
N_REPS = 500

PERIODS = {
    "A": ("2016-01-01", "2021-12-31"),
    "B": ("2022-01-01", "2026-12-31"),
}

VARIANTS = ["W0", "W1", "W2", "baseline", "benchmark"]

YAHOO = {s: cfg["yahoo"] for s, cfg in INSTRUMENTS.items()}
CACHE_NAME = {s: f"{y}_D1.csv" for s, y in YAHOO.items()}


def load_cache(symbol: str) -> pd.DataFrame:
    path = os.path.join(CACHE_DIR, CACHE_NAME[symbol])
    if not os.path.exists(path):
        raise FileNotFoundError(f"Brak cache dla {symbol}: {path}")
    df = pd.read_csv(path, index_col=0, parse_dates=True)
    df.index = pd.to_datetime(df.index)
    df.columns = [str(c).strip().lower() for c in df.columns]
    keep = [c for c in ("open", "high", "low", "close") if c in df.columns]
    if len(keep) < 4:
        raise ValueError(f"{symbol}: brak kolumn OHLC w cache")
    df = df[keep].dropna().sort_index()
    df = df[~df.index.duplicated(keep="last")]
    return df


def add_indicators_cached(symbol: str) -> pd.DataFrame:
    df = load_cache(symbol)
    return indicators.add_indicators(df)


# ---------------------------------------------------------------- detekcja sygnałów setupów (W0/W1/W2)

def detect_signals(symbol: str, df: pd.DataFrame | None = None) -> list[dict]:
    """Wszystkie sygnały setupów (PULLBACK/BREAKOUT/INSIDE_BAR) na pełnej serii."""
    if df is None:
        df = add_indicators_cached(symbol)
    n = len(df)
    signals = []
    for i in range(DONCHIAN, n):
        sig = setups.detect(df, i)
        if sig is None:
            continue
        signals.append({
            "symbol": symbol,
            "type": sig.type,
            "direction": sig.direction,
            "entry": sig.entry,
            "stop": sig.stop,
            "target": sig.target,
            "signal_idx": i,
            "signal_date": df.index[i],
            "atr": float(df["atr14"].iloc[i]),
        })
    return signals


def regime_at(df: pd.DataFrame, i: int) -> str:
    return setups._regime(df, i)


# ---------------------------------------------------------------- symulacja wspólna (setup signals)

def simulate_signal_trades(
    df: pd.DataFrame,
    symbol: str,
    signals: list[dict],
    variant: str,
    start: str | None = None,
    end: str | None = None,
) -> list[dict]:
    """Symuluje transakcje dla sygnałów setupów w podanym przedziale (po signal_date).
    variant: W0 | W1 | W2. Jedna pozycja na instrument (nie nakładające się).
    """
    n = len(df)
    trades = []
    start_ts = pd.Timestamp(start) if start else None
    end_ts = pd.Timestamp(end) if end else None

    i = 0
    while i < len(signals):
        s = signals[i]
        sd = s["signal_date"]
        if start_ts is not None and sd < start_ts:
            i += 1
            continue
        if end_ts is not None and sd > end_ts:
            i += 1
            continue

        direction = s["direction"]
        entry = s["entry"]
        stop = s["stop"]
        target = s["target"]
        sig_idx = s["signal_idx"]

        # wypełnienie w ciągu kolejnych VALID_BARS świec (jak oryginalny backtest)
        entry_idx = -1
        entry_price = 0.0
        for j in range(sig_idx + 1, min(sig_idx + VALID_BARS + 1, n)):
            o = float(df["open"].iloc[j])
            if direction == "LONG":
                if float(df["high"].iloc[j]) >= entry:
                    entry_idx = j
                    entry_price = max(o, entry)
                    break
            else:
                if float(df["low"].iloc[j]) <= entry:
                    entry_idx = j
                    entry_price = min(o, entry)
                    break
        if entry_idx < 0:
            i += 1
            continue  # EXPIRED (0R w avg_r_signal przez n_signals)

        if variant == "W0":
            res = _exit_w0(df, entry_idx, entry_price, stop, target, direction, TIME_EXIT_BARS)
        elif variant == "W1":
            res = _exit_w1(df, entry_idx, entry_price, stop, target, direction, 40)
        elif variant == "W2":
            res = _exit_w2(df, entry_idx, entry_price, stop, target, direction, 60, 10)
        else:
            raise ValueError(variant)

        exit_price, reason, exit_idx = res
        risk = abs(entry_price - stop)
        if risk <= 0:
            result_r = 0.0
        else:
            gross = (
                (exit_price - entry_price) / risk
                if direction == "LONG"
                else (entry_price - exit_price) / risk
            )
            result_r = gross - COST_R

        trades.append({
            "symbol": symbol,
            "type": s["type"],
            "direction": direction,
            "entry": round(entry_price, 6),
            "stop": round(stop, 6),
            "target": round(target, 6),
            "exit_price": round(exit_price, 6),
            "result_r": round(result_r, 4),
            "exit_reason": reason,
            "signal_date": sd.isoformat(),
            "entry_date": df.index[entry_idx].isoformat(),
            "exit_date": df.index[exit_idx].isoformat(),
        })

        i = exit_idx + 1

    return trades


def _exit_w0(df, entry_idx, entry_price, stop, target, direction, time_bars):
    n = len(df)
    time_exit_idx = min(entry_idx + time_bars, n - 1)
    for j in range(entry_idx + 1, time_exit_idx + 1):
        h = float(df["high"].iloc[j])
        l = float(df["low"].iloc[j])
        if direction == "LONG":
            if l <= stop:
                return stop, "SL", j
            if h >= target:
                return target, "TP", j
        else:
            if h >= stop:
                return stop, "SL", j
            if l <= target:
                return target, "TP", j
    return float(df["close"].iloc[time_exit_idx]), "TIME_EXIT", time_exit_idx


def _exit_w1(df, entry_idx, entry_price, stop, target, direction, time_bars):
    n = len(df)
    time_exit_idx = min(entry_idx + time_bars, n - 1)
    for j in range(entry_idx + 1, time_exit_idx + 1):
        h = float(df["high"].iloc[j])
        l = float(df["low"].iloc[j])
        if direction == "LONG":
            if l <= stop:
                return stop, "SL", j
        else:
            if h >= stop:
                return stop, "SL", j
    return float(df["close"].iloc[time_exit_idx]), "TIME_EXIT", time_exit_idx


def _exit_w2(df, entry_idx, entry_price, stop, target, direction, max_bars, trail_window):
    n = len(df)
    time_exit_idx = min(entry_idx + max_bars, n - 1)
    trailing_stop = stop
    for j in range(entry_idx + 1, time_exit_idx + 1):
        h = float(df["high"].iloc[j])
        l = float(df["low"].iloc[j])
        win_start = max(entry_idx, j - trail_window)
        if direction == "LONG":
            trail_low = float(df["low"].iloc[win_start:j].min())
            trailing_stop = max(trailing_stop, trail_low)
            if l <= trailing_stop:
                return trailing_stop, "SL", j
        else:
            trail_high = float(df["high"].iloc[win_start:j].max())
            trailing_stop = min(trailing_stop, trail_high)
            if h >= trailing_stop:
                return trailing_stop, "SL", j
    return float(df["close"].iloc[time_exit_idx]), "TIME_EXIT", time_exit_idx


# ---------------------------------------------------------------- baseline losowy

def baseline_entry_days(df: pd.DataFrame) -> list[int]:
    """Indeksy dni z reżimem UP/DOWN, które mogą być dniem sygnału baseline (wejście na open następnej świecy)."""
    days = []
    for i in range(DONCHIAN, len(df) - 1):
        if regime_at(df, i) in ("UP", "DOWN"):
            days.append(i)
    return days


def simulate_baseline_one(df: pd.DataFrame, symbol: str, available: list[int], k: int,
                          start_ts: pd.Timestamp | None, end_ts: pd.Timestamp | None,
                          rng: np.random.Generator) -> list[dict]:
    """Jedna powtórzenie baseline: losuje (bez zwracania) k dni wejścia spośród dostępnych indeksów
    (już przefiltrowanych po okresie), symuluje każdą transakcję. Zwraca listę transakcji wypełnionych."""
    n = len(df)
    if not available or k <= 0:
        return []

    kk = min(k, len(available))
    chosen = rng.choice(available, size=kk, replace=False)

    trades = []
    for sig_idx in sorted(chosen):
        direction = regime_at(df, sig_idx)
        atr = float(df["atr14"].iloc[sig_idx])
        entry_idx = sig_idx + 1
        if entry_idx >= n:
            continue
        o = float(df["open"].iloc[entry_idx])
        entry_price = o  # wejście po open następnej świecy
        stop_dist = 1.5 * atr
        if direction == "UP":
            stop = entry_price - stop_dist
            target = entry_price + 2.5 * stop_dist
        else:
            stop = entry_price + stop_dist
            target = entry_price - 2.5 * stop_dist

        res = _exit_baseline(df, entry_idx, entry_price, stop, target, direction, TIME_EXIT_BARS)
        exit_price, reason, exit_idx = res
        risk = abs(entry_price - stop)
        if risk <= 0:
            result_r = 0.0
        else:
            gross = (
                (exit_price - entry_price) / risk
                if direction == "LONG"
                else (entry_price - exit_price) / risk
            )
            result_r = gross - COST_R

        trades.append({
            "symbol": symbol,
            "type": "BASELINE",
            "direction": "LONG" if direction == "UP" else "SHORT",
            "entry": round(entry_price, 6),
            "stop": round(stop, 6),
            "target": round(target, 6),
            "exit_price": round(exit_price, 6),
            "result_r": round(result_r, 4),
            "exit_reason": reason,
            "signal_date": df.index[sig_idx].isoformat(),
            "entry_date": df.index[entry_idx].isoformat(),
            "exit_date": df.index[exit_idx].isoformat(),
        })

    return trades


def _exit_baseline(df, entry_idx, entry_price, stop, target, direction, time_bars):
    n = len(df)
    time_exit_idx = min(entry_idx + time_bars, n - 1)
    for j in range(entry_idx + 1, time_exit_idx + 1):
        h = float(df["high"].iloc[j])
        l = float(df["low"].iloc[j])
        if direction == "UP":
            if l <= stop:
                return stop, "SL", j
            if h >= target:
                return target, "TP", j
        else:
            if h >= stop:
                return stop, "SL", j
            if l <= target:
                return target, "TP", j
    return float(df["close"].iloc[time_exit_idx]), "TIME_EXIT", time_exit_idx


# ---------------------------------------------------------------- benchmark Donchian 55

def _donchian_channels(df: pd.DataFrame, period: int) -> tuple[pd.Series, pd.Series]:
    upper = df["high"].shift(1).rolling(window=period).max()
    lower = df["low"].shift(1).rolling(window=period).min()
    return upper, lower


def detect_benchmark_signals(symbol: str, df: pd.DataFrame | None = None) -> list[dict]:
    """Sygnały benchmarku Donchian 55: wybicie 55-dniowego max/min po close sygnałowej."""
    if df is None:
        df = add_indicators_cached(symbol)
    n = len(df)
    up55, lo55 = _donchian_channels(df, 55)
    signals = []
    for i in range(55, n):
        c = float(df["close"].iloc[i])
        u = float(up55.iloc[i])
        l = float(lo55.iloc[i])
        if pd.isna(u) or pd.isna(l):
            continue
        if c > u:
            signals.append({
                "symbol": symbol,
                "type": "BENCHMARK",
                "direction": "LONG",
                "entry": u,
                "stop": None,  # obliczone przy wejściu (2*ATR)
                "target": None,
                "signal_idx": i,
                "signal_date": df.index[i],
                "atr": float(df["atr14"].iloc[i]),
            })
        elif c < l:
            signals.append({
                "symbol": symbol,
                "type": "BENCHMARK",
                "direction": "SHORT",
                "entry": l,
                "stop": None,
                "target": None,
                "signal_idx": i,
                "signal_date": df.index[i],
                "atr": float(df["atr14"].iloc[i]),
            })
    return signals


def simulate_benchmark_trades(df: pd.DataFrame, symbol: str, signals: list[dict],
                              start: str | None = None, end: str | None = None) -> list[dict]:
    n = len(df)
    up20, lo20 = _donchian_channels(df, 20)
    trades = []
    start_ts = pd.Timestamp(start) if start else None
    end_ts = pd.Timestamp(end) if end else None

    i = 0
    while i < len(signals):
        s = signals[i]
        sd = s["signal_date"]
        if start_ts is not None and sd < start_ts:
            i += 1
            continue
        if end_ts is not None and sd > end_ts:
            i += 1
            continue

        direction = s["direction"]
        entry_level = s["entry"]
        atr = s["atr"]
        sig_idx = s["signal_idx"]
        entry_idx = sig_idx + 1
        if entry_idx >= n:
            i += 1
            continue
        o = float(df["open"].iloc[entry_idx])
        entry_price = o  # po open następnej świecy

        stop_dist = 2.0 * atr
        if direction == "LONG":
            stop = entry_price - stop_dist
        else:
            stop = entry_price + stop_dist

        exit_price = None
        reason = "END_OF_DATA"
        exit_idx = n - 1
        for j in range(entry_idx + 1, n):
            h = float(df["high"].iloc[j])
            l = float(df["low"].iloc[j])
            u20 = float(up20.iloc[j])
            l20 = float(lo20.iloc[j])
            if direction == "LONG":
                if l <= stop:
                    exit_price = stop
                    reason = "SL"
                    exit_idx = j
                    break
                if pd.notna(l20) and l <= l20:
                    exit_price = l20
                    reason = "CHANNEL_EXIT"
                    exit_idx = j
                    break
            else:
                if h >= stop:
                    exit_price = stop
                    reason = "SL"
                    exit_idx = j
                    break
                if pd.notna(u20) and h >= u20:
                    exit_price = u20
                    reason = "CHANNEL_EXIT"
                    exit_idx = j
                    break
        if exit_price is None:
            exit_price = float(df["close"].iloc[n - 1])
            exit_idx = n - 1

        risk = abs(entry_price - stop)
        if risk <= 0:
            result_r = 0.0
        else:
            gross = (
                (exit_price - entry_price) / risk
                if direction == "LONG"
                else (entry_price - exit_price) / risk
            )
            result_r = gross - COST_R

        trades.append({
            "symbol": symbol,
            "type": "BENCHMARK",
            "direction": direction,
            "entry": round(entry_price, 6),
            "stop": round(stop, 6),
            "target": None,
            "exit_price": round(exit_price, 6),
            "result_r": round(result_r, 4),
            "exit_reason": reason,
            "signal_date": sd.isoformat(),
            "entry_date": df.index[entry_idx].isoformat(),
            "exit_date": df.index[exit_idx].isoformat(),
        })

        i = exit_idx + 1

    return trades


# ---------------------------------------------------------------- statystyki

def _year_of(date_str: str) -> str:
    return date_str[:4]


def compute_stats(trades: list[dict], n_signals: int) -> dict:
    """Statystyki zbiorcze (pkt 2). n_signals = wszystkie sygnały w okresie (w tym wygasłe=0R)."""
    filled = [t for t in trades if t["result_r"] is not None]
    n_filled = len(filled)
    tp = [t for t in filled if t["exit_reason"] == "TP"]
    sl = [t for t in filled if t["exit_reason"] == "SL"]
    tex = [t for t in filled if t["exit_reason"] == "TIME_EXIT"]

    rs = [t["result_r"] for t in filled]
    rs_signal = rs + [0.0] * (n_signals - n_filled)  # wygasłe = 0R

    avg_r_filled = (sum(rs) / n_filled) if n_filled else 0.0
    avg_r_signal = (sum(rs_signal) / n_signals) if n_signals else 0.0
    avg_r_time = (sum(t["result_r"] for t in tex) / len(tex)) if tex else 0.0

    if n_filled > 1:
        sd = statistics.pstdev(rs)  # popolazione SD
        se = sd / math.sqrt(n_filled)
    else:
        sd = 0.0
        se = 0.0
    se_signal = (statistics.pstdev(rs_signal) / math.sqrt(n_signals)) if n_signals > 1 else 0.0

    # maks. obsunięcie w R (kuumulowane po entradach wypełnionych, kolejność po exit_date)
    ordered = sorted(filled, key=lambda t: t["exit_date"])
    cum = 0.0
    peak = 0.0
    max_dd = 0.0
    for t in ordered:
        cum += t["result_r"]
        if cum > peak:
            peak = cum
        dd = peak - cum
        if dd > max_dd:
            max_dd = dd

    # najdłuższa seria strat (kolejne wypełnione z result_r < 0, po exit_date)
    longest_loss_streak = 0
    cur = 0
    for t in ordered:
        if t["result_r"] < 0:
            cur += 1
            if cur > longest_loss_streak:
                longest_loss_streak = cur
        else:
            cur = 0

    return {
        "n_signals": n_signals,
        "n_filled": n_filled,
        "filled_pct": round(n_filled / n_signals * 100, 1) if n_signals else 0.0,
        "tp": len(tp),
        "sl": len(sl),
        "time_exit": len(tex),
        "tp_pct": round(len(tp) / n_signals * 100, 1) if n_signals else 0.0,
        "sl_pct": round(len(sl) / n_signals * 100, 1) if n_signals else 0.0,
        "time_pct": round(len(tex) / n_signals * 100, 1) if n_signals else 0.0,
        "avg_r_filled": round(avg_r_filled, 4),
        "avg_r_signal": round(avg_r_signal, 4),
        "avg_r_time_exit": round(avg_r_time, 4),
        "sd_r": round(sd, 4),
        "se": round(se, 4),
        "se_pm2": round(2 * se, 4),
        "se_signal": round(se_signal, 4),
        "se_signal_pm2": round(2 * se_signal, 4),
        "avg_r_signal_ci": [round(avg_r_signal - 2 * se_signal, 4), round(avg_r_signal + 2 * se_signal, 4)],
        "max_drawdown_r": round(max_dd, 4),
        "longest_loss_streak": longest_loss_streak,
    }


def count_signals(signals: list[dict], start: str | None, end: str | None) -> int:
    start_ts = pd.Timestamp(start) if start else None
    end_ts = pd.Timestamp(end) if end else None
    cnt = 0
    for s in signals:
        sd = s["signal_date"]
        if start_ts is not None and sd < start_ts:
            continue
        if end_ts is not None and sd > end_ts:
            continue
        cnt += 1
    return cnt


# ---------------------------------------------------------------- raport główny

def _empty_stats() -> dict:
    return compute_stats([], 0)


def generate_report(symbols: list[str] | None = None) -> dict:
    report = {"periods": PERIODS, "variants": VARIANTS, "instruments": {}}

    for symbol in (symbols or list(INSTRUMENTS)):
        df = add_indicators_cached(symbol)
        sig_setup = detect_signals(symbol, df)
        sig_bench = detect_benchmark_signals(symbol, df)
        instr = {"symbol": symbol, "variants": {}}

        for variant in ["W0", "W1", "W2"]:
            vres = {}
            for period, (start, end) in PERIODS.items():
                trades = simulate_signal_trades(df, symbol, sig_setup, variant, start, end)
                n_sig = count_signals(sig_setup, start, end)
                vres[period] = {
                    "stats": compute_stats(trades, n_sig),
                    "trades": trades,
                    "setups": _group_stats(trades, sig_setup, "type", start, end),
                    "by_year": _group_stats(trades, sig_setup, "signal_date", start, end),
                }
            # razem
            trades_all = simulate_signal_trades(df, symbol, sig_setup, variant)
            n_sig_all = count_signals(sig_setup, None, None)
            vres["razem"] = {
                "stats": compute_stats(trades_all, n_sig_all),
                "trades": trades_all,
                "setups": _group_stats(trades_all, sig_setup, "type", None, None),
                "by_year": _group_stats(trades_all, sig_setup, "signal_date", None, None),
            }
            instr["variants"][variant] = vres

        # baseline: 500 powtórzeń, tyle wejść ile wypełnionych w W0, per instrument i okres
        n_filled_w0 = instr["variants"]["W0"]["razem"]["stats"]["n_filled"]
        setup_avg_r = {p: instr["variants"]["W0"][p]["stats"]["avg_r_signal"] for p in PERIODS}
        setup_avg_r["razem"] = instr["variants"]["W0"]["razem"]["stats"]["avg_r_signal"]
        baseline_reps = _run_baseline_reps(df, symbol, sig_setup, n_filled_w0, setup_avg_r)
        instr["variants"]["baseline"] = baseline_reps

        # benchmark
        bres = {}
        for period, (start, end) in PERIODS.items():
            trades = simulate_benchmark_trades(df, symbol, sig_bench, start, end)
            n_sig = count_signals(sig_bench, start, end)
            bres[period] = {
                "stats": compute_stats(trades, n_sig),
                "trades": trades,
                "setups": _group_stats(trades, sig_bench, "type", start, end),
                "by_year": _group_stats(trades, sig_bench, "signal_date", start, end),
            }
        trades_all = simulate_benchmark_trades(df, symbol, sig_bench)
        n_sig_all = count_signals(sig_bench, None, None)
        bres["razem"] = {
            "stats": compute_stats(trades_all, n_sig_all),
            "trades": trades_all,
            "setups": _group_stats(trades_all, sig_bench, "type", None, None),
            "by_year": _group_stats(trades_all, sig_bench, "signal_date", None, None),
        }
        instr["variants"]["benchmark"] = bres

        report["instruments"][symbol] = instr

    return report


def _available_for_period(df: pd.DataFrame, start: str | None, end: str | None) -> tuple[list[int], pd.Timestamp | None, pd.Timestamp | None]:
    start_ts = pd.Timestamp(start) if start else None
    end_ts = pd.Timestamp(end) if end else None
    avail = [i for i in baseline_entry_days(df)
             if (start_ts is None or df.index[i] >= start_ts)
             and (end_ts is None or df.index[i] <= end_ts)]
    return avail, start_ts, end_ts


def _run_baseline_reps(df: pd.DataFrame, symbol: str, sig_setup: list[dict],
                       n_filled_w0: int, setup_avg_r: dict) -> dict:
    """500 powtórzeń baseline per okres. Zwraca medianę i percentyle 5-95 średniego R
    oraz pozycję (percentyl) wyniku setupów (W0) w rozkładzie baseline."""
    rng = np.random.default_rng(SEED)
    results = {}
    for period, (start, end) in [*PERIODS.items(), ("razem", (None, None))]:
        avail, start_ts, end_ts = _available_for_period(df, start, end)
        mean_rs = []
        for _ in range(N_REPS):
            trades = simulate_baseline_one(df, symbol, avail, n_filled_w0, start_ts, end_ts, rng)
            if trades:
                mean_rs.append(sum(t["result_r"] for t in trades) / len(trades))
            else:
                mean_rs.append(0.0)
        mean_rs_sorted = sorted(mean_rs)
        n = len(mean_rs_sorted)

        def pct(px):
            if n == 0:
                return 0.0
            rank = px / 100.0 * (n - 1)
            lo = int(math.floor(rank))
            hi = int(math.ceil(rank))
            if lo == hi:
                return mean_rs_sorted[lo]
            frac = rank - lo
            return mean_rs_sorted[lo] + frac * (mean_rs_sorted[hi] - mean_rs_sorted[lo])

        med = pct(50)
        p5 = pct(5)
        p95 = pct(95)

        setup_val = setup_avg_r.get(period, 0.0)
        rank = sum(1 for v in mean_rs if v <= setup_val) / n * 100 if n else 0.0

        results[period] = {
            "n_filled_w0": n_filled_w0,
            "mean_r_median": round(med, 4),
            "mean_r_p5": round(p5, 4),
            "mean_r_p95": round(p95, 4),
            "setup_avg_r": round(setup_val, 4),
            "setup_percentile_in_baseline": round(rank, 1),
            "distribution": [round(v, 4) for v in mean_rs],
        }
    return results


# ---------------------------------------------------------------- per setup / per rok

def _subset_signals(signals: list[dict], key: str, start: str | None, end: str | None) -> dict:
    """Grupuje sygnały po kluczu (typ lub rok) w przedziale czasowym. Zwraca {klucz: n_signals}."""
    start_ts = pd.Timestamp(start) if start else None
    end_ts = pd.Timestamp(end) if end else None
    out = defaultdict(int)
    for s in signals:
        sd = s["signal_date"]
        if start_ts is not None and sd < start_ts:
            continue
        if end_ts is not None and sd > end_ts:
            continue
        if key in ("signal_date", "entry_date"):
            k = _year_of(s[key].isoformat())
        else:
            k = s[key]
        out[k] += 1
    return dict(out)


def _subset_trades(trades: list[dict], key: str) -> dict:
    out = defaultdict(list)
    for t in trades:
        if key in ("signal_date", "entry_date"):
            k = _year_of(t["entry_date"])
        else:
            k = t[key]
        out[k].append(t)
    return dict(out)


def _group_stats(trades: list[dict], signals: list[dict], key: str,
                 start: str | None, end: str | None) -> dict:
    n_sig = _subset_signals(signals, key, start, end)
    tr = _subset_trades(trades, key)
    return {k: compute_stats(tr.get(k, []), n_sig.get(k, 0)) for k in sorted(set(n_sig) | set(tr))}


# ---------------------------------------------------------------- main

def _strip_trades(obj):
    if isinstance(obj, dict):
        return {k: (_strip_trades(v) if k != "trades" else None) for k, v in obj.items()}
    return obj


def save_symbol_report(symbol: str) -> dict:
    os.makedirs(REPORT_DIR, exist_ok=True)
    report = generate_report([symbol])
    path = os.path.join(REPORT_DIR, f"backtest_report_{symbol}.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(_strip_trades(report), f, indent=2, ensure_ascii=False)
    print(f"Zapisano: {path}")
    return report


def main() -> None:
    os.makedirs(REPORT_DIR, exist_ok=True)
    for symbol in INSTRUMENTS:
        save_symbol_report(symbol)
    print("Wszystkie raporty zapisane w", REPORT_DIR)


if __name__ == "__main__":
    main()


