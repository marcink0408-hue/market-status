"""Jednorazowy eksperyment per instrument: 3 strategie x 5 instrumentów,
podział discovery / validation / holdout. Zasady sztywne, bez optymalizacji.

Uruchomienie: python scripts/run_strategy_research.py
Dane wyłącznie z data_cache/ (use_cache=True), bez sieci.
Zapisuje: output/strategy_research.json i core/strategy_map.json
"""

from __future__ import annotations

import json
import os
from datetime import date

import pandas as pd

from core.config import INSTRUMENTS
from core import data_loader
from core import indicators
from core.strategy_backtest import run_strategy, _stats


# ---------------------------------------------------------------- okresy

D_END = "2015-12-31"
V_START = "2016-01-01"
V_END = "2021-12-31"
H_START = "2022-01-01"

STRATEGIES = ["S1", "S2", "S3"]
INSTRUMENT_ORDER = ["us500", "uk100", "eurusd", "usdjpy", "gold"]

QUAL_N_D = 100
QUAL_N_V = 30
H_N_MIN = 30


def _load_df(symbol: str) -> pd.DataFrame:
    cfg = INSTRUMENTS[symbol]
    df, err = data_loader.fetch_d1(cfg["yahoo"], period="max", use_cache=True)
    if err is not None or df is None:
        raise RuntimeError(f"Brak danych dla {symbol}: {err}")
    df = indicators.add_indicators(df)
    df["sma200"] = indicators.sma(df["close"], 200)
    df["rsi2"] = indicators.rsi_wilder(df["close"], 2)
    df["sma5"] = indicators.sma(df["close"], 5)
    return df


def _run(df: pd.DataFrame, symbol: str, strategy: str,
         start: str | None, end: str | None) -> tuple[list[dict], dict]:
    trades = run_strategy(symbol, strategy, df, start, end)
    stats = _stats(trades)
    stats["trades"] = trades
    return trades, stats


# ---------------------------------------------------------------- main

def main() -> None:
    os.makedirs("output", exist_ok=True)
    os.makedirs(os.path.dirname("core/strategy_map.json"), exist_ok=True)

    dfs: dict[str, pd.DataFrame] = {}
    data_range: dict[str, dict] = {}
    for sym in INSTRUMENT_ORDER:
        df = _load_df(sym)
        dfs[sym] = df
        data_range[sym] = {
            "start": str(df.index.min().date()),
            "end": str(df.index.max().date()),
        }

    results: dict[str, dict] = {}  # symbol -> {combos: [...], data_range}
    selection: dict[str, dict] = {}
    selected_trades: dict[str, dict] = {}  # symbol -> {"V": [...], "H": [...]}

    for sym in INSTRUMENT_ORDER:
        df = dfs[sym]
        combos = []
        qualified = []
        strat_trades: dict[str, dict] = {}
        for strat in STRATEGIES:
            d_trades, d_stats = _run(df, sym, strat, None, D_END)
            v_trades_full, v_stats = _run(df, sym, strat, V_START, V_END)
            strat_trades[strat] = {"D": d_trades, "V": v_trades_full}
            combo = {
                "strategy": strat,
                "D": {k: d_stats[k] for k in ("n", "avgR", "SE", "win_rate")},
                "V": {k: v_stats[k] for k in ("n", "avgR", "SE", "win_rate")},
                "signals_per_year_D": round(d_stats["n"] / _period_years_range(df, None, D_END), 4),
                "signals_per_year_V": round(v_stats["n"] / _period_years_range(df, V_START, V_END), 4),
            }
            combos.append(combo)

            nD = d_stats["n"]; avgD = d_stats["avgR"]
            nV = v_stats["n"]; avgV = v_stats["avgR"]
            ok = (nD >= QUAL_N_D and avgD > 0) and (nV >= QUAL_N_V and avgV > 0)
            if ok:
                qualified.append((strat, avgD))

        chosen = None
        if qualified:
            qualified.sort(key=lambda x: x[1], reverse=True)
            chosen = qualified[0][0]

        h_eval = None
        h_stats = None
        if chosen is not None:
            selected_trades[sym] = {"V": strat_trades[chosen]["V"]}
            h_trades = run_strategy(sym, chosen, df, H_START, None)
            h_stats_full = _stats(h_trades)
            h_stats = {k: h_stats_full[k] for k in ("n", "avgR", "SE", "win_rate")}
            selected_trades[sym]["H"] = h_trades
            if h_stats["n"] >= H_N_MIN and h_stats["avgR"] > 0:
                h_eval = "POTWIERDZONA"
            else:
                h_eval = "ODRZUCONA"
            if chosen is not None:
                selected_trades[sym]["V"] = strat_trades[chosen]["V"]

        selection[sym] = {
            "strategy": chosen,
            "holdout": h_eval,
            "holdout_stats": h_stats,
        }

        results[sym] = {
            "yahoo": INSTRUMENTS[sym]["yahoo"],
            "data_range": data_range[sym],
            "combinations": combos,
            "chosen": chosen,
        }

        print(f"[OK] {sym}: chosen={chosen}, holdout={h_eval}")

    # ---- rozbicie LONG/SHORT per wybrany (H) + statystyki tygodniowe (V+H, 2016-obecnie) ----
    all_selected_symbols = [s for s in INSTRUMENT_ORDER if selection[s]["strategy"] is not None]
    vh_entry_dates: list[str] = []
    for sym in all_selected_symbols:
        st = selected_trades.get(sym, {})
        h_trades = st.get("H", [])
        long_n = sum(1 for t in h_trades if t.get("direction") == "LONG")
        short_n = sum(1 for t in h_trades if t.get("direction") == "SHORT")
        selection[sym]["holdout_long_short"] = {"LONG": long_n, "SHORT": short_n}
        for t in st.get("V", []):
            vh_entry_dates.append(t["entry_date"])
        for t in st.get("H", []):
            vh_entry_dates.append(t["entry_date"])

    if vh_entry_dates:
        s = pd.to_datetime(pd.Series(vh_entry_dates))
        weekly = s.groupby(s.dt.to_period("W")).size()
        total_weeks = int((weekly.index[-1] - weekly.index[0]).n) + 1
        weeks_with = int((weekly > 0).sum())
        avg_per_week = round(len(vh_entry_dates) / total_weeks, 4)
        pct_weeks = round(weeks_with / total_weeks, 4)
    else:
        total_weeks = 0
        weeks_with = 0
        avg_per_week = 0.0
        pct_weeks = 0.0

    weekly_stats = {
        "selected_instruments": all_selected_symbols,
        "period_start": V_START,
        "period_end": str(max(pd.Timestamp(dfs[s].index.max()) for s in INSTRUMENT_ORDER).date()),
        "total_trades_VH": len(vh_entry_dates),
        "total_weeks": total_weeks,
        "weeks_with_trade": weeks_with,
        "avg_trades_per_week": avg_per_week,
        "pct_weeks_with_trade": pct_weeks,
    }

    # ---- zapis JSON ----
    out = {
        "periods": {"D": [None, D_END], "V": [V_START, V_END], "H": [H_START, None]},
        "weekly_stats": weekly_stats,
        "instruments": results,
        "selection": selection,
    }
    with open("output/strategy_research.json", "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2, ensure_ascii=False)

    map_out = {}
    for sym in INSTRUMENT_ORDER:
        map_out[sym] = {
            "strategy": selection[sym]["strategy"],
            "holdout": selection[sym]["holdout"],
        }
    with open("core/strategy_map.json", "w", encoding="utf-8") as f:
        json.dump(map_out, f, indent=2, ensure_ascii=False)

    print("\nZapisano output/strategy_research.json i core/strategy_map.json")
    print(f"Wybrali: {all_selected_symbols}")
    print(f"Tygodnie 2016-obecnie: {total_weeks}, z >=1 transakcja: {weeks_with}, "
          f"avg trans/tydzien: {avg_per_week}, odsetek tygodni: {pct_weeks}")


def _period_years_range(df: pd.DataFrame, start: str | None, end: str | None) -> float:
    if start is None:
        start = str(df.index.min().date())
    if end is None:
        end = str(df.index.max().date())
    days = (pd.Timestamp(end) - pd.Timestamp(start)).days
    return max(days / 365.25, 1e-9)


if __name__ == "__main__":
    main()
