"""
d1_backtest.py – Backtest strategii D1 (EMA 9/107 + SuperTrend 17/4 + okno 5 świec)
z grupowaniem wyników według klas aktywów.
"""
import json
from pathlib import Path
import numpy as np
import pandas as pd

from .d1_setup import (
    INSTRUMENTS, ATR_MULT_SL, RR_RATIO,
    fetch_d1_data, add_indicators, detect_setup,
)


def run_backtest_for_symbol(name: str, cfg: dict, initial_capital: float = 1000.0,
                            risk_per_trade: float = 0.01) -> dict:
    symbol = cfg["symbol"]
    df = fetch_d1_data(symbol, period="10y")
    if df.empty or len(df) < 200:
        return {"instrument": name, "group": cfg["group"], "error": "za mało danych"}

    df = add_indicators(df)
    df = detect_setup(df)

    capital = initial_capital
    equity = [initial_capital]
    trades = []
    position = None
    entry_price = sl = tp = 0.0
    entry_idx = 0

    for i in range(1, len(df)):
        row = df.iloc[i]

        if position == "long":
            if row["Low"] <= sl:
                capital *= (1 - risk_per_trade)
                trades.append(_trade("long", entry_price, sl, df, entry_idx, i, "SL", -risk_per_trade))
                position = None
            elif row["High"] >= tp:
                capital *= (1 + RR_RATIO * risk_per_trade)
                trades.append(_trade("long", entry_price, tp, df, entry_idx, i, "TP", RR_RATIO * risk_per_trade))
                position = None
        elif position == "short":
            if row["High"] >= sl:
                capital *= (1 - risk_per_trade)
                trades.append(_trade("short", entry_price, sl, df, entry_idx, i, "SL", -risk_per_trade))
                position = None
            elif row["Low"] <= tp:
                capital *= (1 + RR_RATIO * risk_per_trade)
                trades.append(_trade("short", entry_price, tp, df, entry_idx, i, "TP", RR_RATIO * risk_per_trade))
                position = None

        if position is None:
            if row["Signal_KUP"]:
                entry_price = row["Close"]
                sl = entry_price - ATR_MULT_SL * row["ATR"]
                tp = entry_price + RR_RATIO * (entry_price - sl)
                entry_idx = i
                position = "long"
            elif row["Signal_SPRZEDAJ"]:
                entry_price = row["Close"]
                sl = entry_price + ATR_MULT_SL * row["ATR"]
                tp = entry_price - RR_RATIO * (sl - entry_price)
                entry_idx = i
                position = "short"

        equity.append(capital)

    return _summary(name, cfg, df, trades, equity, capital, initial_capital)


def _trade(typ, entry, exit_price, df, entry_idx, exit_idx, result, pnl):
    return {
        "type": typ,
        "entry": round(float(entry), 2),
        "exit": round(float(exit_price), 2),
        "entry_time": str(df.index[entry_idx].date()),
        "exit_time": str(df.index[exit_idx].date()),
        "pnl_pct": round(pnl * 100, 2),
        "result": result,
        "bars": exit_idx - entry_idx,
    }


def _summary(name, cfg, df, trades, equity, capital, initial_capital):
    base = {
        "instrument": name,
        "symbol": cfg["symbol"],
        "group": cfg["group"],
    }
    if not trades:
        base.update({
            "trades": 0, "long": 0, "short": 0,
            "winrate": 0.0, "profit_factor": None,
            "return_pct": 0.0, "max_dd_pct": 0.0,
            "avg_bars": 0.0, "final_capital": round(capital, 2),
            "period_start": str(df.index[0].date()),
            "period_end": str(df.index[-1].date()),
            "trades_list": [],
        })
        return base

    tdf = pd.DataFrame(trades)
    wins = tdf[tdf["result"] == "TP"]
    losses = tdf[tdf["result"] == "SL"]
    gp = wins["pnl_pct"].sum() if len(wins) else 0
    gl = abs(losses["pnl_pct"].sum()) if len(losses) else 0
    pf = round(gp / gl, 2) if gl > 0 else None

    eq = pd.Series(equity)
    dd = ((eq - eq.cummax()) / eq.cummax() * 100).min()

    base.update({
        "trades": len(tdf),
        "long": len(tdf[tdf["type"] == "long"]),
        "short": len(tdf[tdf["type"] == "short"]),
        "winrate": round(len(wins) / len(tdf) * 100, 1),
        "profit_factor": pf,
        "return_pct": round((capital - initial_capital) / initial_capital * 100, 2),
        "max_dd_pct": round(dd, 2),
        "avg_bars": round(tdf["bars"].mean(), 1),
        "final_capital": round(capital, 2),
        "period_start": str(df.index[0].date()),
        "period_end": str(df.index[-1].date()),
        "trades_list": trades,
    })
    return base


def run_all(initial_capital: float = 1000.0, risk_per_trade: float = 0.01):
    results = []
    for name, cfg in INSTRUMENTS.items():
        try:
            res = run_backtest_for_symbol(name, cfg, initial_capital, risk_per_trade)
            results.append(res)
        except Exception as e:
            results.append({
                "instrument": name, "symbol": cfg["symbol"],
                "group": cfg["group"], "error": str(e),
            })
    return results


def _group_summary(results: list) -> pd.DataFrame:
    rows = []
    groups = sorted(set(r.get("group", "?") for r in results))
    for g in groups:
        subset = [r for r in results if r.get("group") == g and "error" not in r and r.get("trades", 0) > 0]
        if not subset:
            continue
        pfs = [r["profit_factor"] for r in subset if r["profit_factor"] is not None]
        wins = [r["winrate"] for r in subset]
        rets = [r["return_pct"] for r in subset]
        dds = [r["max_dd_pct"] for r in subset]
        profitable = sum(1 for r in subset if r["return_pct"] > 0)
        rows.append({
            "group": g,
            "count": len(subset),
            "profitable": profitable,
            "avg_winrate": round(sum(wins) / len(wins), 1),
            "avg_pf": round(sum(pfs) / len(pfs), 2) if pfs else None,
            "avg_return": round(sum(rets) / len(rets), 2),
            "avg_dd": round(sum(dds) / len(dds), 2),
            "total_trades": sum(r["trades"] for r in subset),
        })
    return pd.DataFrame(rows).sort_values("avg_return", ascending=False)


def print_results(results: list):
    # 1. Szczegóły per instrument
    print("\n" + "=" * 88)
    print("WYNIKI BACKTESTU D1 – 10 LAT (per instrument)")
    print("=" * 88)
    print(f"{'Instrument':<12} {'Grupa':<14} {'Trades':>7} {'Winrate':>8} {'PF':>6} {'Return':>8} {'MaxDD':>8}")
    print("-" * 88)
    for r in results:
        if "error" in r:
            print(f"{r['instrument']:<12} {r.get('group',''):<14} BŁĄD: {r['error']}")
            continue
        pf = r['profit_factor'] if r['profit_factor'] is not None else "inf"
        print(f"{r['instrument']:<12} {r['group']:<14} {r['trades']:>7} {r['winrate']:>7.1f}% "
              f"{str(pf):>6} {r['return_pct']:>7.2f}% {r['max_dd_pct']:>7.2f}%")

    # 2. Podsumowanie grupowe
    gs = _group_summary(results)
    if not gs.empty:
        print("\n" + "=" * 88)
        print("PODSUMOWANIE GRUPOWE (średnie per klasa aktywów)")
        print("=" * 88)
        print(f"{'Grupa':<16} {'N':>3} {'Opłac.':>7} {'Avg WR':>8} {'Avg PF':>8} {'Avg Ret':>9} {'Avg DD':>8} {'Trades':>7}")
        print("-" * 88)
        for _, row in gs.iterrows():
            pf = row['avg_pf'] if row['avg_pf'] is not None else "inf"
            print(f"{row['group']:<16} {row['count']:>3} {row['profitable']:>3}/{row['count']:<3} "
                  f"{row['avg_winrate']:>7.1f}% {str(pf):>8} "
                  f"{row['avg_return']:>8.2f}% {row['avg_dd']:>7.2f}% {row['total_trades']:>7}")

    # 3. Ranking Top / Bottom
    valid = [r for r in results if "error" not in r and r.get("trades", 0) > 0]
    valid.sort(key=lambda x: x["return_pct"], reverse=True)
    if valid:
        print("\n" + "=" * 88)
        print("TOP 10 (najlepszy zwrot)")
        print("=" * 88)
        print(f"{'#':<3} {'Instrument':<12} {'Grupa':<14} {'Winrate':>8} {'PF':>6} {'Return':>8}")
        for i, r in enumerate(valid[:10], 1):
            pf = r['profit_factor'] if r['profit_factor'] is not None else "inf"
            print(f"{i:<3} {r['instrument']:<12} {r['group']:<14} "
                  f"{r['winrate']:>7.1f}% {str(pf):>6} {r['return_pct']:>7.2f}%")

        print("\n" + "=" * 88)
        print("BOTTOM 10 (najgorszy zwrot)")
        print("=" * 88)
        print(f"{'#':<3} {'Instrument':<12} {'Grupa':<14} {'Winrate':>8} {'PF':>6} {'Return':>8}")
        for i, r in enumerate(valid[-10:][::-1], 1):
            pf = r['profit_factor'] if r['profit_factor'] is not None else "inf"
            print(f"{i:<3} {r['instrument']:<12} {r['group']:<14} "
                  f"{r['winrate']:>7.1f}% {str(pf):>6} {r['return_pct']:>7.2f}%")


def save_results(results: list, path: str = "frontend/data/d1_backtest.json"):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    # Zapisujemy bez pełnej listy transakcji, żeby plik nie był gigantyczny
    slim = []
    for r in results:
        copy = dict(r)
        copy["trades_list"] = r.get("trades_list", [])[-10:]  # ostatnie 10 transakcji
        slim.append(copy)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(slim, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    print("Backtest D1 (EMA 9/107 + SuperTrend 17/4 + okno 5 świec)...")
    results = run_all()
    print_results(results)
    save_results(results)
    print("\nZapisano do frontend/data/d1_backtest.json")