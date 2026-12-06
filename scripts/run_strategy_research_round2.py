"""Runda 2 badań strategii: (A) nowa reguła oceny holdoutu, (B) S4 turn_of_month,
(C) test szerokości NR7 (S3) na nowych rynkach. Wszystkie liczby pochodzą z
uruchomienia tego skryptu. Wektorowo pandas/numpy.

Uruchomienie: python scripts/run_strategy_research_round2.py
Zapisuje: output/strategy_research_round2.json
"""

from __future__ import annotations

import json
import math
import os
from datetime import date

import pandas as pd
import numpy as np

from core.config import INSTRUMENTS
from core import data_loader
from core import indicators
from core.strategy_backtest import simulate_s3, _stats, _period_years

COST_R = 0.05
ATR_MULT_S4 = 3.0

D_END = "2015-12-31"
V_START = "2016-01-01"
V_END = "2021-12-31"
H_START = "2022-01-01"

QUAL_N_D = 100
QUAL_N_V = 30
H_N_MIN = 30
H_T_STAT_MIN = 2.0

# Nowe instrumenty do testu szerokości NR7 (symbol yahoo -> nazwa wewnetrzna)
NEW_INSTRUMENTS = [
    ("SI=F", "silver"),
    ("HG=F", "copper"),
    ("PL=F", "platinum"),
    ("^GDAXI", "dax"),
    ("^NDX", "nasdaq"),
    ("^N225", "nikkei"),
    ("GBPUSD=X", "gbpusd"),
    ("AUDUSD=X", "audusd"),
]

S4_INSTRUMENTS = [("^GSPC", "us500"), ("^FTSE", "uk100")]

RESULTS_PATH = "output/strategy_research_round2.json"
PREV_PATH = "output/strategy_research.json"
MAP_PATH = "core/strategy_map.json"


# ---------------------------------------------------------------- helpers


def _load_df_yahoo(symbol: str, use_cache: bool) -> pd.DataFrame:
    df, err = data_loader.fetch_d1(symbol, period="max", use_cache=use_cache)
    if err is not None or df is None:
        raise RuntimeError(f"Brak danych dla {symbol}: {err}")
    df = indicators.add_indicators(df)
    df["sma200"] = indicators.sma(df["close"], 200)
    df["rsi2"] = indicators.rsi_wilder(df["close"], 2)
    df["sma5"] = indicators.sma(df["close"], 5)
    return df


def _period_years_from_index(df: pd.DataFrame, start: str | None, end: str | None) -> float:
    return _period_years(start, end, df)


def _compute_stats(trades: list[dict]) -> dict:
    return _stats(trades)


def _t_stat(avg_r_values: list[float]) -> float | None:
    """t = mean / (std / sqrt(k)) po instrumentach (odchylenie std zwischen instrumentami)."""
    vals = [v for v in avg_r_values if v is not None]
    k = len(vals)
    if k == 0:
        return None
    mean = sum(vals) / k
    if k < 2:
        return None
    var = sum((v - mean) ** 2 for v in vals) / (k - 1)
    std = var ** 0.5
    if std <= 0:
        return None
    return mean / (std / math.sqrt(k))


# ---------------------------------------------------------------- S4: turn_of_month (tylko us500, uk100, tylko LONG)


def simulate_s4(df: pd.DataFrame, symbol: str,
                start_date: str | None, end_date: str | None) -> list[dict]:
    """S4 turn_of_month, tylko LONG.

    Sygnał na zamknięciu przedostatniej sesji miesiąca (kalendarz sesji instrumentu).
    Wejście po Open następnej sesji (ostatnia sesja miesiąca).
    Wyjście na Close trzeciej sesji następnego miesiąca.
    SL = 3.0*ATR(14)[t] od ceny wejścia (R = odległość SL), bez TP.
    SL może zostać trafione przed wyjściem czasowym (wtedy wynik -1R - koszt).
    Transakcje przypisane do okresu wg daty sygnału (przedostatnia sesja).
    """
    cutoff_start = pd.Timestamp(start_date) if start_date else None
    cutoff_end = pd.Timestamp(end_date) if end_date else None

    df = df.copy()
    df["month"] = df.index.to_period("M")

    trades: list[dict] = []
    n = len(df)
    open_ = df["open"]
    high = df["high"]
    low = df["low"]
    close = df["close"]
    atr14 = df["atr14"]
    months = df["month"]

    # Grupy po miesiącach: indeksy sesji w każdym miesiącu
    month_groups: dict = {}
    for i in range(n):
        m = months.iloc[i]
        month_groups.setdefault(m, []).append(i)

    sorted_months = sorted(month_groups.keys())

    for mi, m in enumerate(sorted_months):
        idxs = month_groups[m]
        if len(idxs) < 2:
            continue  # brak przedostatniej sesji
        t_idx = idxs[-2]  # przedostatnia sesja miesiąca (sygnał na zamknięciu)
        entry_idx = idxs[-1]  # ostatnia sesja miesiąca (wejście po open)

        sd = df.index[t_idx]
        if cutoff_start is not None and sd < cutoff_start:
            continue
        if cutoff_end is not None and sd > cutoff_end:
            continue

        # trzecia sesja następnego miesiąca
        if mi + 1 >= len(sorted_months):
            continue
        next_idxs = month_groups[sorted_months[mi + 1]]
        if len(next_idxs) < 3:
            continue
        exit_idx = next_idxs[2]  # trzecia sesja następnego miesiąca

        entry_price = float(open_.iloc[entry_idx])
        atr_t = float(atr14.iloc[t_idx])
        if pd.isna(atr_t) or atr_t <= 0:
            continue
        risk = ATR_MULT_S4 * atr_t
        stop = entry_price - risk  # LONG

        # wyjście: close trzeciej sesji następnego miesiąca, chyba że SL wcześniej
        exit_price = None
        exit_reason = "TIME_EXIT"
        for j in range(entry_idx + 1, exit_idx + 1):
            lj = float(low.iloc[j])
            if lj <= stop:
                exit_price = stop
                exit_reason = "SL"
                break
        if exit_price is None:
            exit_price = float(close.iloc[exit_idx])

        risk_abs = abs(entry_price - stop)
        if risk_abs <= 0:
            continue
        gross_r = (exit_price - entry_price) / risk_abs
        result_r = gross_r - COST_R

        trades.append({
            "symbol": symbol, "strategy": "S4", "type": "TURN_OF_MONTH",
            "direction": "LONG",
            "entry": round(entry_price, 4),
            "stop": round(stop, 4),
            "target": None,
            "exit_price": round(exit_price, 4),
            "result_r": round(result_r, 4),
            "exit_reason": exit_reason,
            "signal_date": str(sd.date()),
            "signal_entry": round(entry_price, 4),
            "entry_date": str(df.index[entry_idx].date()),
            "exit_date": str(df.index[exit_idx].date()),
        })
    return trades


def _run_periods_s4(df: pd.DataFrame, symbol: str) -> dict:
    d_trades = simulate_s4(df, symbol, None, D_END)
    v_trades = simulate_s4(df, symbol, V_START, V_END)
    h_trades = simulate_s4(df, symbol, H_START, None)
    return {
        "D": _stats(d_trades),
        "V": _stats(v_trades),
        "H": _stats(h_trades),
        "trades": {"D": d_trades, "V": v_trades, "H": h_trades},
    }


# ---------------------------------------------------------------- S3 per instrument (D, V, H)


def _run_periods_s3(df: pd.DataFrame, symbol: str,
                    start: str | None, end: str | None) -> list[dict]:
    return simulate_s3(df, symbol, start, end)


# ---------------------------------------------------------------- helpers oceny


def _qualifies(dv: dict) -> bool:
    return (dv["D"]["n"] >= QUAL_N_D and dv["D"]["avgR"] > 0 and
            dv["V"]["n"] >= QUAL_N_V and dv["V"]["avgR"] > 0)


def _new_holdout_verdict(hs: dict | None) -> str | None:
    """Nowa reguła oceny H (punkt A). Zwraca 'KANDYDAT' / 'ODRZUCONA' / None."""
    if hs is None:
        return None
    n = hs["n"]; avg = hs["avgR"]; se = hs["SE"]
    if avg > 0 and n >= H_N_MIN and se > 0 and (avg / se) >= H_T_STAT_MIN:
        return "KANDYDAT"
    return "ODRZUCONA"


def _weekly_stats(entry_dates: list[str]) -> dict:
    if not entry_dates:
        return {"total_trades": 0, "total_weeks": 0, "weeks_with_trade": 0,
                "avg_trades_per_week": 0.0, "pct_weeks_with_trade": 0.0}
    s = pd.to_datetime(pd.Series(entry_dates))
    weekly = s.groupby(s.dt.to_period("W")).size()
    total_weeks = int((weekly.index[-1] - weekly.index[0]).n) + 1
    weeks_with = int((weekly > 0).sum())
    return {
        "total_trades": len(entry_dates),
        "total_weeks": total_weeks,
        "weeks_with_trade": weeks_with,
        "avg_trades_per_week": round(len(entry_dates) / total_weeks, 4),
        "pct_weeks_with_trade": round(weeks_with / total_weeks, 4),
    }


def _vh_entry_dates(trades_v: list[dict], trades_h: list[dict]) -> list[str]:
    dates = []
    for t in trades_v + trades_h:
        ed = t.get("entry_date")
        if ed and ed >= V_START:
            dates.append(ed)
    return dates


# ---------------------------------------------------------------- main


def main() -> None:
    os.makedirs("output", exist_ok=True)

    # ---- wczytaj poprzednie wyniki (część A: bez ponownej symulacji) ----
    with open(PREV_PATH, "r", encoding="utf-8") as f:
        prev = json.load(f)
    prev_selection = prev.get("selection", {})

    part_a = []
    candidates: list[tuple[str, str]] = []  # (symbol, strategia) ze statusem KANDYDAT

    for sym, sel in prev_selection.items():
        strat = sel.get("strategy")
        hs = sel.get("holdout_stats")
        new_verdict = _new_holdout_verdict(hs)
        old_verdict = sel.get("holdout")
        part_a.append({
            "instrument": sym,
            "strategy": strat,
            "old_verdict": old_verdict,
            "new_verdict": new_verdict,
            "n_H": hs["n"] if hs else None,
            "avgR_H": hs["avgR"] if hs else None,
            "SE_H": hs["SE"] if hs else None,
            "t_stat_H": round((hs["avgR"] / hs["SE"]), 4) if hs and hs.get("SE") else None,
        })
        if new_verdict == "KANDYDAT" and strat is not None:
            candidates.append((sym, strat))

    print("[CZĘŚĆ A] Ponowna ocena holdoutu (nowa reguła):")
    for row in part_a:
        print(f"  {row['instrument']} {row['strategy']}: stary={row['old_verdict']} -> nowy={row['new_verdict']} "
              f"(n_H={row['n_H']}, avgR_H={row['avgR_H']}, SE_H={row['SE_H']}, t={row['t_stat_H']})")

    # ---- Część B: S4 turn_of_month na us500, uk100 ----
    part_b = []
    s4_trades_vh: dict[str, list[dict]] = {}
    for yahoo, sym in S4_INSTRUMENTS:
        df = _load_df_yahoo(yahoo, use_cache=True)
        periods = _run_periods_s4(df, sym)
        d_ok = _qualifies(periods)
        v_ok = _qualifies(periods)
        qualified = d_ok and v_ok
        h_verdict = None
        h_stats = None
        if qualified:
            h_stats = periods["H"]
            h_verdict = _new_holdout_verdict(h_stats)
            if h_verdict == "KANDYDAT":
                candidates.append((sym, "S4"))
                s4_trades_vh[sym] = periods["trades"]["V"] + periods["trades"]["H"]
        part_b.append({
            "instrument": sym,
            "yahoo": yahoo,
            "D": periods["D"],
            "V": periods["V"],
            "qualified": qualified,
            "H": h_stats,
            "holdout_verdict": h_verdict,
        })
        print(f"[S4] {sym}: D n={periods['D']['n']} avgR={periods['D']['avgR']} | "
              f"V n={periods['V']['n']} avgR={periods['V']['avgR']} | "
              f"qualified={qualified} | H verdict={h_verdict}")

    # ---- Część C: S3 NR7 na nowych rynkach ----
    part_c_instruments: list[dict] = []
    c_trades_vh: dict[str, list[dict]] = {}
    for yahoo, sym in NEW_INSTRUMENTS:
        try:
            df = _load_df_yahoo(yahoo, use_cache=False)
        except RuntimeError as exc:
            part_c_instruments.append({
                "instrument": sym, "yahoo": yahoo, "skipped": True,
                "error": str(exc),
            })
            print(f"[SKIP] {sym} ({yahoo}): {exc}")
            continue
        data_range = {"start": str(df.index.min().date()), "end": str(df.index.max().date())}
        d_trades = _run_periods_s3(df, sym, None, D_END)
        v_trades = _run_periods_s3(df, sym, V_START, V_END)
        h_trades = _run_periods_s3(df, sym, H_START, None)
        d_stats = _stats(d_trades); v_stats = _stats(v_trades); h_stats = _stats(h_trades)
        part_c_instruments.append({
            "instrument": sym, "yahoo": yahoo, "skipped": False,
            "data_range": data_range,
            "D": {"n": d_stats["n"], "avgR": d_stats["avgR"]},
            "V": {"n": v_stats["n"], "avgR": v_stats["avgR"]},
            "H": {"n": h_stats["n"], "avgR": h_stats["avgR"]},
        })
        c_trades_vh[sym] = v_trades + h_trades
        print(f"[S3] {sym}: D n={d_stats['n']} avgR={d_stats['avgR']} | "
              f"V n={v_stats['n']} avgR={v_stats['avgR']} | "
              f"H n={h_stats['n']} avgR={h_stats['avgR']}")

    def _breadth(period_key: str) -> dict:
        avgs = [it[period_key]["avgR"] for it in part_c_instruments
                if not it.get("skipped") and it[period_key]["n"] > 0]
        k = len(avgs)
        n_pos = sum(1 for v in avgs if v > 0)
        mean = sum(avgs) / k if k else 0.0
        return {
            "k": k,
            "n_avgR_gt_0": n_pos,
            "mean_avgR": round(mean, 4),
            "t_stat": round(_t_stat(avgs), 4) if k >= 2 else None,
        }

    breadth_D = _breadth("D")
    breadth_V = _breadth("V")
    breadth_H = _breadth("H")
    verdict_C = ("NR7 DZIALA SZEROKO" if (breadth_D["mean_avgR"] > 0 and
                                          breadth_V["mean_avgR"] > 0 and
                                          breadth_H["mean_avgR"] > 0 and
                                          breadth_H["t_stat"] is not None and
                                          breadth_H["t_stat"] >= H_T_STAT_MIN)
                 else "NIE POTWIERDZONO")

    print(f"\n[NR7 breadth] D mean={breadth_D['mean_avgR']} t={breadth_D['t_stat']} | "
          f"V mean={breadth_V['mean_avgR']} | H mean={breadth_H['mean_avgR']} t={breadth_H['t_stat']}")
    print(f"[NR7 breadth] werdykt: {verdict_C}")

    # ---- statystyki tygodniowe (V+H, 2016-obecnie) ----
    # (a) zbiór KANDYDATI z części A i B
    cand_entry_dates: list[str] = []
    cand_total_trades = 0
    for sym, strat in candidates:
        if strat == "S4":
            cand_entry_dates.extend([t["entry_date"] for t in s4_trades_vh.get(sym, [])])
            cand_total_trades += len(s4_trades_vh.get(sym, []))
            continue
        # S1-S3: przelicz sygnały w V i H, aby zebrać daty wejść (statystyka wykonania,
        # nie przeliczenie statusu holdoutu — ten pochodzi z poprzedniego JSON).
        yahoo = INSTRUMENTS[sym]["yahoo"]
        df = _load_df_yahoo(yahoo, use_cache=True)
        v_trades = simulate_s3(df, sym, V_START, V_END) if strat == "S3" else []
        h_trades = simulate_s3(df, sym, H_START, None) if strat == "S3" else []
        cand_entry_dates.extend([t["entry_date"] for t in v_trades + h_trades if t.get("entry_date") and t["entry_date"] >= V_START])
        cand_total_trades += len(v_trades) + len(h_trades)

    weekly_cand = _weekly_stats(cand_entry_dates) if cand_entry_dates else {
        "total_trades": cand_total_trades, "total_weeks": 0, "weeks_with_trade": 0,
        "avg_trades_per_week": 0.0, "pct_weeks_with_trade": 0.0,
    }

    # (b) KANDYDATI + instrumenty z punktu C (jeśli werdykt DZIAŁA SZEROKO)
    cand_c_entry_dates = list(cand_entry_dates)
    cand_c_total_trades = cand_total_trades
    if verdict_C == "NR7 DZIALA SZEROKO":
        for sym, trades_list in c_trades_vh.items():
            cand_c_entry_dates.extend([t["entry_date"] for t in trades_list])
            cand_c_total_trades += len(trades_list)
    weekly_cand_c = _weekly_stats(cand_c_entry_dates) if cand_c_entry_dates else {
        "total_trades": cand_c_total_trades, "total_weeks": 0, "weeks_with_trade": 0,
        "avg_trades_per_week": 0.0, "pct_weeks_with_trade": 0.0,
    }

    # ---- łączna liczba przetestowanych kombinacji (strategia x instrument) ----
    prev_combos = 0
    for sym, instr in prev.get("instruments", {}).items():
        prev_combos += len(instr.get("combinations", []))
    new_s3_count = sum(1 for it in part_c_instruments if not it.get("skipped"))
    total_combinations = prev_combos + len(S4_INSTRUMENTS) + new_s3_count

    # ---- zakres dat per instrument (wszystkie) ----
    data_ranges = {}
    for sym, instr in prev.get("instruments", {}).items():
        data_ranges[sym] = instr.get("data_range", {})
    for it in part_c_instruments:
        if not it.get("skipped"):
            data_ranges[it["instrument"]] = it["data_range"]

    # ---- zapis JSON ----
    out = {
        "periods": {"D": [None, D_END], "V": [V_START, V_END], "H": [H_START, None]},
        "part_a_holdout_revaluation": part_a,
        "part_b_s4_turn_of_month": part_b,
        "part_c_nr7_breadth": {
            "instruments": part_c_instruments,
            "breadth_D": breadth_D,
            "breadth_V": breadth_V,
            "breadth_H": breadth_H,
            "verdict": verdict_C,
        },
        "weekly_stats": {
            "candidates_only": weekly_cand,
            "candidates_plus_new_instruments": weekly_cand_c,
        },
        "summary": {
            "candidates": [{"instrument": s, "strategy": st} for s, st in candidates],
            "total_combinations_tested": total_combinations,
            "prev_combinations": prev_combos,
            "new_s4_combinations": len(S4_INSTRUMENTS),
            "new_s3_instruments": new_s3_count,
            "nr7_verdict": verdict_C,
        },
        "data_ranges": data_ranges,
    }
    with open(RESULTS_PATH, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2, ensure_ascii=False)
    print(f"\nZapisano {RESULTS_PATH}")
    print(f"Łącznie przetestowanych kombinacji (strategia x instrument): {total_combinations}")

    # ---- aktualizacja core/strategy_map.json: KANDYDAT / null ----
    map_out = {}
    for sym in INSTRUMENTS:
        status = None
        for s, st in candidates:
            if s == sym:
                status = "KANDYDAT"
                break
        map_out[sym] = {
            "strategy": prev_selection.get(sym, {}).get("strategy"),
            "holdout": status,
        }
    with open(MAP_PATH, "w", encoding="utf-8") as f:
        json.dump(map_out, f, indent=2, ensure_ascii=False)
    print(f"Zaktualizowano {MAP_PATH}")


if __name__ == "__main__":
    main()