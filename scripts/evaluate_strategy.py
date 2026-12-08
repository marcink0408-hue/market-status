"""Automatyczna ocena strategii (D / V / H) dla podanego id strategii.

Uruchamia D (do 2015-12-31), V (2016-2021) i H (od 2022) dla każdego
instrumentu z core/strategy_map.json. Reguły: koszt 0.05R, jedna pozycja
na instrument, brak lookahead, SL przed TP, gap = wypełnienie po open.
Zapisuje wynik w core/strategy_map.json oraz docs/STRATEGY_EVAL_S4.md.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Optional

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd

from core import data_loader
from core import indicators
from core.config import INSTRUMENTS
from core.strategy_backtest import run_strategy, _stats, COST_R
from core.strategy_registry import REGISTRY, get as registry_get

INSTRUMENT_ORDER = ["us500", "uk100", "eurusd", "usdjpy", "gold"]

D_END = "2015-12-31"
V_START = "2016-01-01"
V_END = "2021-12-31"
H_START = "2022-01-01"

QUAL_N_D = 100
QUAL_N_V = 30
H_N_MIN = 30
H_SE_RATIO = 2.0

STRATEGY_MAP_PATH = os.path.join("core", "strategy_map.json")
REPORT_PATH = os.path.join("docs", "STRATEGY_EVAL_S4.md")


def _candles_in_period(df: pd.DataFrame, start_date: Optional[str], end_date: Optional[str]) -> int:
    """Liczba świec instrumentu w danym okresie (granice włącznie)."""
    d = df
    if start_date is not None:
        d = d.loc[str(pd.Timestamp(start_date)):]
    if end_date is not None:
        d = d.loc[:str(pd.Timestamp(end_date))]
    return int(len(d))


def _load_df(symbol: str) -> pd.DataFrame:
    # Pełna historia z cache CSV pod nazwą instrumentu (np. us500_D1.csv).
    # Plik pod tickrem Yahoo (np. ^GSPC_D1.csv) jest nadpisywany przez pipeline
    # danymi 10-letnimi, więc okres D (≤2015-12-31) był pusty → n_D = 0.
    df, err = data_loader.fetch_d1(symbol, period="max", use_cache=True)
    if err is not None or df is None or df.empty:
        cfg = INSTRUMENTS[symbol]
        df, err = data_loader.fetch_d1(cfg["yahoo"], period="max", use_cache=True)
        if err is not None or df is None:
            raise RuntimeError(f"Brak danych dla {symbol}: {err}")
    df = indicators.add_indicators(df)
    df["sma50"] = indicators.sma50(df["close"])
    df["sma200"] = indicators.sma200(df["close"])
    return df


def _period_years(start_date: Optional[str], end_date: Optional[str],
                  df: pd.DataFrame) -> float:
    if start_date is None:
        start_date = str(df.index.min().date())
    if end_date is None:
        end_date = str(df.index.max().date())
    days = (pd.Timestamp(end_date) - pd.Timestamp(start_date)).days
    return max(days / 365.25, 1e-9)


# ---------------------------------------------------------------- symulacja S4


def simulate_s4(df: pd.DataFrame, symbol: str,
                start_date: Optional[str], end_date: Optional[str]) -> list[dict]:
    cutoff_start = pd.Timestamp(start_date) if start_date else None
    cutoff_end = pd.Timestamp(end_date) if end_date else None
    n = len(df)
    if n < 250:
        return []
    bounds = indicators._week_bounds(df.index)
    pivots_by_week: dict[tuple[int, int], dict] = {}
    for start_w, end_w in bounds:
        week_df = df.loc[start_w:end_w]
        if week_df.empty:
            continue
        h = float(week_df["high"].max())
        l = float(week_df["low"].min())
        c = float(week_df["close"].iloc[-1])
        pp = (h + l + c) / 3.0
        rng = h - l
        pivots_by_week[(int(start_w.isocalendar().year), int(start_w.isocalendar().week))] = {
            "pp": pp, "r1": pp + 0.382 * rng, "r2": pp + 0.618 * rng, "r3": pp + 1.0 * rng,
            "s1": pp - 0.382 * rng, "s2": pp - 0.618 * rng, "s3": pp - 1.0 * rng,
        }
    week_keys = sorted(pivots_by_week.keys())
    pivot_for_bar: list[Optional[dict]] = [None] * n
    wk_idx = 0
    for ti in range(n):
        d = df.index[ti]
        iso = d.isocalendar()
        key = (int(iso.year), int(iso.week))
        while wk_idx + 1 < len(week_keys) and week_keys[wk_idx + 1] <= key:
            wk_idx += 1
        prev_idx = wk_idx - 1
        if prev_idx >= 0 and week_keys[prev_idx] < key:
            pivot_for_bar[ti] = pivots_by_week[week_keys[prev_idx]]
    open_ = df["open"]
    high = df["high"]
    low = df["low"]
    close = df["close"]
    sma50 = df["sma50"]
    sma200 = df["sma200"]
    atr_s = indicators.atr14(df, 14)
    trades: list[dict] = []
    i = 0
    while i < n:
        p = pivot_for_bar[i]
        if p is None or pd.isna(sma50.iloc[i]) or pd.isna(sma200.iloc[i]):
            i += 1
            continue
        s50 = float(sma50.iloc[i])
        s200 = float(sma200.iloc[i])
        c = float(close.iloc[i])
        h = float(high.iloc[i])
        l = float(low.iloc[i])
        atr_v = float(atr_s.iloc[i])
        if atr_v <= 0:
            i += 1
            continue
        direction: Optional[str] = None
        level: Optional[float] = None
        level_name: Optional[str] = None
        if s50 > s200:
            for lvl_name in ("s1", "s2"):
                lvl = p.get(lvl_name)
                if lvl is None:
                    continue
                if l <= lvl and c > lvl:
                    direction = "LONG"
                    level = lvl
                    level_name = lvl_name.upper()
                    break
        elif s50 < s200:
            for lvl_name in ("r1", "r2"):
                lvl = p.get(lvl_name)
                if lvl is None:
                    continue
                if h >= lvl and c < lvl:
                    direction = "SHORT"
                    level = lvl
                    level_name = lvl_name.upper()
                    break
        if direction is None or level is None:
            i += 1
            continue
        sd = df.index[i]
        if cutoff_start is not None and sd < cutoff_start:
            i += 1
            continue
        if cutoff_end is not None and sd > cutoff_end:
            i += 1
            continue
        entry_idx = i + 1
        if entry_idx >= n:
            break
        o = float(open_.iloc[entry_idx])
        if direction == "LONG":
            if float(high.iloc[entry_idx]) < level:
                i = entry_idx
                continue
            entry_price = max(o, level)
        else:
            if float(low.iloc[entry_idx]) > level:
                i = entry_idx
                continue
            entry_price = min(o, level)
        sl_dist = 1.5 * atr_v
        if direction == "LONG":
            stop = entry_price - sl_dist
            target = entry_price + 2.0 * sl_dist
        else:
            stop = entry_price + sl_dist
            target = entry_price - 2.0 * sl_dist
        risk = abs(entry_price - stop)
        if risk <= 0:
            i = entry_idx
            continue
        exit_price = None
        exit_reason = "TIME_EXIT"
        exit_idx = min(entry_idx + 15, n - 1)
        for j in range(entry_idx + 1, min(entry_idx + 15, n - 1) + 1):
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
            "symbol": symbol, "strategy": "S4", "type": "S4_PIVOT",
            "direction": direction,
            "entry": round(entry_price, 4),
            "stop": round(stop, 4),
            "target": round(target, 4),
            "exit_price": round(exit_price, 4),
            "result_r": round(result_r, 4),
            "exit_reason": exit_reason,
            "signal_date": str(sd.date()),
            "signal_entry": round(level, 4),
            "entry_date": str(df.index[entry_idx].date()),
            "exit_date": str(df.index[exit_idx].date()),
            "pivot_level": level_name,
            "pivot_price": round(level, 4),
        })
        i = exit_idx + 1
    return trades


# ---------------------------------------------------------------- main


def _qualify(d_stats: dict, v_stats: dict, h_stats: dict) -> bool:
    nD = d_stats["n"]; avgD = d_stats["avgR"]
    nV = v_stats["n"]; avgV = v_stats["avgR"]
    nH = h_stats["n"]; avgH = h_stats["avgR"]; seH = h_stats["SE"]
    if not (nD >= QUAL_N_D and avgD > 0):
        return False
    if not (nV >= QUAL_N_V and avgV > 0):
        return False
    if not (avgH > 0 and nH >= H_N_MIN):
        return False
    if seH <= 0:
        return False
    return (avgH / seH) >= H_SE_RATIO


def main() -> None:
    if len(sys.argv) < 2:
        print("Użycie: python scripts/evaluate_strategy.py <id>")
        sys.exit(2)
    strat_id = sys.argv[1]
    strat = registry_get(strat_id)
    if strat is None:
        print(f"Nieznana strategia: {strat_id}. Dostępne: {list(REGISTRY.keys())}")
        sys.exit(2)

    os.makedirs("output", exist_ok=True)
    os.makedirs(os.path.dirname(REPORT_PATH), exist_ok=True)

    # Wczytaj istniejącą mapę (nie nadpisuj statusów innych strategii).
    with open(STRATEGY_MAP_PATH, "r", encoding="utf-8") as f:
        strategy_map = json.load(f)

    # Upewnij się że każdy instrument ma klucz "live".
    for sym in INSTRUMENT_ORDER:
        strategy_map.setdefault(sym, {"strategy": None, "holdout": None, "live": []})
        strategy_map[sym].setdefault("live", [])

    lines = [
        f"# Ocena strategii {strat_id} ({strat.name})",
        "",
        "Okresy: D (do 2015-12-31), V (2016-01-01 .. 2021-12-31), H (od 2022-01-01).",
        f"Koszt transakcji: {COST_R} R. Jedna pozycja na instrument. SL przed TP. Gap = wypełnienie po open.",
        "",
        "Kryteria KANDYDAT: n_D >= 100, avgR_D > 0, n_V >= 30, avgR_V > 0,",
        "oraz w H: avgR_H > 0, n_H >= 30, avgR_H / SE_H >= 2.0. W przeciwnym razie OBSERWACJA.",
        "",
        "Uwaga o wielokrotnym testowaniu: ocena przeprowadzona na tych samych danych",
        "historycznych dla wszystkich instrumentów i trzech okresów podnosi ryzyko",
        "doboru do danych (data mining). Wyniki wymagają weryfikacji out-of-sample.",
        "",
        "| Instrument | n_D | avgR_D | n_V | avgR_V | n_H | avgR_H | SE_H | status |",
        "|------------|-----|--------|-----|--------|-----|--------|------|--------|",
    ]

    dfs: dict[str, pd.DataFrame] = {}
    for sym in INSTRUMENT_ORDER:
        dfs[sym] = _load_df(sym)

    for sym in INSTRUMENT_ORDER:
        df = dfs[sym]
        d_trades = simulate_s4(df, sym, None, D_END) if strat_id == "S4" else run_strategy(sym, strat_id, df, None, D_END)
        v_trades = simulate_s4(df, sym, V_START, V_END) if strat_id == "S4" else run_strategy(sym, strat_id, df, V_START, V_END)
        h_trades = simulate_s4(df, sym, H_START, None) if strat_id == "S4" else run_strategy(sym, strat_id, df, H_START, None)

        # Kontrola: jeśli instrument ma świece w danym okresie, a transakcji 0 -> błąd.
        for period_name, trades, p_start, p_end in (
            ("D", d_trades, None, D_END),
            ("V", v_trades, V_START, V_END),
            ("H", h_trades, H_START, None),
        ):
            n_candles = _candles_in_period(df, p_start, p_end)
            if n_candles > 0 and len(trades) == 0:
                print(f"BŁĄD {sym}: okres {period_name} ma {n_candles} świec ale 0 transakcji S4")
                sys.exit(1)

        d_stats = _stats(d_trades)
        v_stats = _stats(v_trades)
        h_stats = _stats(h_trades)

        status = "KANDYDAT" if _qualify(d_stats, v_stats, h_stats) else "OBSERWACJA"

        # Zaktualizuj mapę: dodaj/zaktualizuj wpis dla strat_id w live (nie ruszaj innych).
        live = strategy_map[sym]["live"]
        existing = [x for x in live if x.get("strategy") == strat_id]
        entry = {"strategy": strat_id, "status": status}
        if existing:
            idx = live.index(existing[0])
            live[idx] = entry
        else:
            live.append(entry)

        lines.append(
            f"| {sym} | {d_stats['n']} | {d_stats['avgR']} | {v_stats['n']} | {v_stats['avgR']} | "
            f"{h_stats['n']} | {h_stats['avgR']} | {h_stats['SE']} | {status} |"
        )
        print(f"[OK] {sym}: D n={d_stats['n']} avgR={d_stats['avgR']} | "
              f"V n={v_stats['n']} avgR={v_stats['avgR']} | "
              f"H n={h_stats['n']} avgR={h_stats['avgR']} SE={h_stats['SE']} -> {status}")

    lines.append("")
    lines.append(f"Zapisano: {STRATEGY_MAP_PATH} i {REPORT_PATH}")

    with open(STRATEGY_MAP_PATH, "w", encoding="utf-8") as f:
        json.dump(strategy_map, f, indent=2, ensure_ascii=False)
    with open(REPORT_PATH, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

    print(f"\nZapisano {STRATEGY_MAP_PATH} i {REPORT_PATH}")


if __name__ == "__main__":
    main()
# Weryfikacja jobu Telegram w daily.yml (commit z frazą "telegram test").