"""Jednorazowy backtest: python -m core.backtest [--years 10]

Raport w konsoli i docs/BACKTEST.md. Dane przez data_loader; wskaźniki liczone RAZ
na całej serii (przyczynowe); detect(df,i) dla każdej świecy; symulacja jak w state.py
(3 świece ważności, SL przed TP w jednej świecy, wyjście czasowe po 20); koszt 0.05R na transakcję.

NIE URUCHAMIAĆ bez danych (brak sieci w tym etapie).
"""

from __future__ import annotations

import warnings
warnings.filterwarnings("ignore", message=r".*inplace.*")
warnings.filterwarnings("ignore", module=r"yfinance.*")

import argparse
import os
from datetime import datetime, timezone

import pandas as pd

from .config import (
    DONCHIAN,
    ENTRY_MODE,
    INSTRUMENTS,
    MIN_BARS,
    RR,
    TIME_EXIT_BARS,
    VALID_BARS,
    VALID_BARS_W3,
)
from . import data_loader
from . import indicators
from . import setups


def _simulate(
    df: pd.DataFrame,
    symbol: str,
    years: int | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    entry_mode: str = "level",
) -> list[dict]:
    """Symulacja na całej serii D1 dla jednego instrumentu.

    entry_mode:
      - "level"  (W0): zlecenie stop oczekujące na poziomie entry przez VALID_BARS świec.
      - "next_open" (W3): wejście po open następnej świecy po sygnale (każdy sygnał wypełniony,
        brak lookahead – decyzja na zamknięciu świecy sygnałowej, wykonanie przy otwarciu kolejnej).
    """
    trades: list[dict] = []
    n = len(df)

    # Okres obcinania danych
    cutoff_start = None
    cutoff_end = None
    if start_date is not None:
        cutoff_start = pd.Timestamp(start_date)
    if end_date is not None:
        cutoff_end = pd.Timestamp(end_date)
    if years is not None and cutoff_start is None:
        cutoff_start = pd.Timestamp.now(tz=None) - pd.Timedelta(days=365 * years)

    i = DONCHIAN
    while i < n:
        sig = setups.detect(df, i)
        if sig is None:
            i += 1
            continue

        signal_date = pd.Timestamp(df.index[i])
        if cutoff_start is not None and signal_date < cutoff_start:
            i += 1
            continue
        if cutoff_end is not None and signal_date > cutoff_end:
            i += 1
            continue

        entry = sig.entry
        stop = sig.stop
        target = sig.target
        direction = sig.direction

        entered = False
        entry_price = entry
        entry_idx = -1

        if entry_mode == "next_open":
            # W3: wejście przy open następnej świecy (i+1). Brak lookahead – decyzja
            # na zamknięciu świecy i, wykonanie przy otwarciu i+1 (ceny znane wstecznie w backteście,
            # ale w tradingu zlecenie rynkowe na otwarcie kolejnej sesji jest dostępne bez wiedzy o przyszłości).
            # SL i TP liczone są od FAKTYCZNEJ ceny wejścia (open i+1), a nie od poziomu zlecenia
            # oczekującego (sig.entry/sig.stop), aby zachować RR = 2.5 oraz limity SL [1.0, 3.0] ATR.
            if i + 1 < n:
                atr_i = float(df["atr14"].iloc[i])
                entry_price = float(df["open"].iloc[i + 1])
                entry_idx = i + 1
                risk = sig.stop_atr * atr_i  # stop_atr już ahałowany do [SL_MIN_ATR, SL_MAX_ATR] w setups._adjust_stop
                if risk <= 0:
                    entered = False
                else:
                    if direction == "LONG":
                        stop = entry_price - risk
                        target = entry_price + RR * risk
                    else:
                        stop = entry_price + risk
                        target = entry_price - risk
                    entered = True
            # Jeśli nie ma następnej świecy, sygnał pozostaje nienierealizowany (brak transakcji)
        else:
            # W0 (level): zlecenie stop oczekujące na poziomie entry przez VALID_BARS świec
            valid_until = min(i + VALID_BARS, n - 1)
            for j in range(i + 1, valid_until + 1):
                o = float(df["open"].iloc[j])
                h = float(df["high"].iloc[j])
                l = float(df["low"].iloc[j])

                if direction == "LONG":
                    if h >= entry:
                        entry_price = max(o, entry)
                        entered = True
                        entry_idx = j
                        break
                else:
                    if l <= entry:
                        entry_price = min(o, entry)
                        entered = True
                        entry_idx = j
                        break

        if not entered:
            trades.append({
                "symbol": symbol,
                "type": sig.type,
                "direction": direction,
                "entry": entry,
                "stop": stop,
                "target": target,
                "result_r": None,
                "exit_reason": "EXPIRED",
                "signal_date": df.index[i].isoformat(),
                "signal_entry": entry,
                "entry_date": df.index[i].isoformat(),
                "exit_date": None,
            })
            i += 1
            continue

        signal_date_str = df.index[i].isoformat()
        i = _finish_trade(
            trades, symbol, sig, direction, entry_price, entry_idx, df, stop, target, signal_date_str
        )

    return trades


# ---------------------------------------------------------------- wyjście z transakcji

def _simulate_exit(
    df: pd.DataFrame,
    entry_idx: int,
    entry_price: float,
    stop: float,
    target: float,
    direction: str,
) -> tuple[float | None, str, int]:
    """Symuluje wyjście z otwartej pozycji. Zwraca (exit_price, exit_reason, exit_idx)."""
    n = len(df)
    time_exit_idx = min(entry_idx + TIME_EXIT_BARS, n - 1)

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

    exit_price = float(df["close"].iloc[time_exit_idx])
    return exit_price, "TIME_EXIT", time_exit_idx


# ---------------------------------------------------------------- kontynuacja _simulate (wynik w R)

def _finish_trade(
    trades: list[dict],
    symbol: str,
    sig: dict,
    direction: str,
    entry_price: float,
    entry_idx: int,
    df: pd.DataFrame,
    stop: float,
    target: float,
    signal_date_str: str,
) -> int:
    """Zamyka transakcję, oblicza wynik w R, dodaje do listy i zwraca następny indeks i."""
    exit_price, exit_reason, exit_idx = _simulate_exit(
        df, entry_idx, entry_price, stop, target, direction
    )

    risk = abs(entry_price - stop)
    if risk <= 0:
        result_r = 0.0
    else:
        gross_r = (
            (exit_price - entry_price) / risk
            if direction == "LONG"
            else (entry_price - exit_price) / risk
        )
        result_r = gross_r - 0.05  # koszt 0.05R na transakcję

    trades.append({
        "symbol": symbol,
        "type": sig.type,
        "direction": direction,
        "entry": round(entry_price, 4),
        "stop": round(stop, 4),
        "target": round(target, 4),
        "exit_price": round(exit_price, 4),
        "result_r": round(result_r, 3),
        "exit_reason": exit_reason,
        "signal_date": signal_date_str,
        "signal_entry": sig.entry,
        "entry_date": df.index[entry_idx].isoformat(),
        "exit_date": df.index[exit_idx].isoformat(),
    })

    return exit_idx + 1


# ---------------------------------------------------------------- run_backtest

def _avg_r(rs: list) -> float:
    vals = [r for r in rs if r is not None]
    return round(sum(vals) / len(vals), 3) if vals else 0.0


def run_backtest(
    years: int | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    entry_mode: str = "level",
) -> dict:
    all_trades: list[dict] = []

    for symbol in INSTRUMENTS:
        cfg = INSTRUMENTS[symbol]
        df, err = data_loader.fetch_d1(cfg["yahoo"], period="max", use_cache=True)
        if err is not None or df is None:
            print(f"[SKIP] {symbol}: {err}")
            continue

        if len(df) < MIN_BARS:
            print(f"[SKIP] {symbol}: za malo danych ({len(df)} swieczek)")
            continue

        df = indicators.add_indicators(df)
        trades = _simulate(df, symbol, years=years, start_date=start_date, end_date=end_date, entry_mode=entry_mode)
        all_trades.extend(trades)
        print(f"[OK] {symbol}: {len(trades)} transakcji (entry_mode={entry_mode})")

    total = len(all_trades)
    if total == 0:
        print("Brak transakcji do raportu.")
        return {"trades": [], "stats": {}}

    tp = [t for t in all_trades if t["exit_reason"] == "TP"]
    sl = [t for t in all_trades if t["exit_reason"] == "SL"]
    tex = [t for t in all_trades if t["exit_reason"] == "TIME_EXIT"]
    exp = [t for t in all_trades if t["exit_reason"] == "EXPIRED"]

    rs = [t["result_r"] for t in all_trades if t["result_r"] is not None]
    avg_r = sum(rs) / len(rs) if rs else 0.0
    median_r = sorted(rs)[len(rs) // 2] if rs else 0.0
    expectancy = avg_r

    cum_r = 0.0
    peak = 0.0
    max_dd = 0.0
    for r in rs:
        cum_r += r
        if cum_r > peak:
            peak = cum_r
        dd = peak - cum_r
        if dd > max_dd:
            max_dd = dd

    setups_stats: dict[str, dict] = {}
    for t in all_trades:
        st = t["type"]
        if st not in setups_stats:
            setups_stats[st] = {"count": 0, "tp": 0, "sl": 0, "time": 0, "rs": []}
        setups_stats[st]["count"] += 1
        setups_stats[st]["rs"].append(t["result_r"])
        if t["exit_reason"] == "TP":
            setups_stats[st]["tp"] += 1
        elif t["exit_reason"] == "SL":
            setups_stats[st]["sl"] += 1
        elif t["exit_reason"] == "TIME_EXIT":
            setups_stats[st]["time"] += 1

    instr_stats: dict[str, dict] = {}
    for t in all_trades:
        sy = t["symbol"]
        if sy not in instr_stats:
            instr_stats[sy] = {"count": 0, "tp": 0, "sl": 0, "time": 0, "rs": []}
        instr_stats[sy]["count"] += 1
        instr_stats[sy]["rs"].append(t["result_r"])
        if t["exit_reason"] == "TP":
            instr_stats[sy]["tp"] += 1
        elif t["exit_reason"] == "SL":
            instr_stats[sy]["sl"] += 1
        elif t["exit_reason"] == "TIME_EXIT":
            instr_stats[sy]["time"] += 1

    year_stats: dict[str, dict] = {}
    for t in all_trades:
        y = t["entry_date"][:4] if t["entry_date"] else "?"
        if y not in year_stats:
            year_stats[y] = {"count": 0, "rs": [], "tp": 0, "sl": 0, "time": 0}
        year_stats[y]["count"] += 1
        if t["result_r"] is not None:
            year_stats[y]["rs"].append(t["result_r"])
        if t["exit_reason"] == "TP":
            year_stats[y]["tp"] += 1
        elif t["exit_reason"] == "SL":
            year_stats[y]["sl"] += 1
        elif t["exit_reason"] == "TIME_EXIT":
            year_stats[y]["time"] += 1

    report = {
        "years": years,
        "total_signals": total,
        "tp_count": len(tp),
        "sl_count": len(sl),
        "time_exit_count": len(tex),
        "expired_count": len(exp),
        "tp_pct": round(len(tp) / total * 100, 1),
        "sl_pct": round(len(sl) / total * 100, 1),
        "time_pct": round(len(tex) / total * 100, 1),
        "expired_pct": round(len(exp) / total * 100, 1),
        "avg_r": round(avg_r, 3),
        "median_r": round(median_r, 3),
        "expectancy": round(expectancy, 3),
        "max_drawdown_r": round(max_dd, 3),
        "setups": {k: {
            "count": v["count"],
            "tp": v["tp"],
            "sl": v["sl"],
            "time_exit": v["time"],
            "avg_r": _avg_r(v["rs"]),
        } for k, v in setups_stats.items()},
        "instruments": {k: {
            "count": v["count"],
            "tp": v["tp"],
            "sl": v["sl"],
            "time_exit": v["time"],
            "avg_r": _avg_r(v["rs"]),
        } for k, v in instr_stats.items()},
        "by_year": {k: {
            "count": v["count"],
            "tp": v["tp"],
            "sl": v["sl"],
            "time_exit": v["time"],
            "avg_r": _avg_r(v["rs"]),
        } for k, v in sorted(year_stats.items())},
        "trades": all_trades,
    }

    print("\n" + "=" * 60)
    print("BACKTEST RAPORT")
    print("=" * 60)
    print(f"Okres: {years} lat")
    print(f"Laczna liczba sygnałów: {total}")
    print(f"TP: {len(tp)} ({report['tp_pct']}%)")
    print(f"SL: {len(sl)} ({report['sl_pct']}%)")
    print(f"Czasowy wyjscie: {len(tex)} ({report['time_pct']}%)")
    print(f"Wygasly: {len(exp)} ({report['expired_pct']}%)")
    print(f"Srednie R: {report['avg_r']}")
    print(f"Mediana R: {report['median_r']}")
    print(f"Expectancy: {report['expectancy']} R")
    print(f"Maks. obsluniecie w R: {report['max_drawdown_r']}")
    print("\nPer setup:")
    for st, v in report["setups"].items():
        print(f"  {st}: {v['count']} sygnalow, TP={v['tp']}, SL={v['sl']}, Czas={v['time_exit']}, avgR={v['avg_r']}")
    print("\nPer instrument:")
    for st, v in report["instruments"].items():
        print(f"  {st}: {v['count']} sygnalow, TP={v['tp']}, SL={v['sl']}, Czas={v['time_exit']}, avgR={v['avg_r']}")
    print("\nPer rok:")
    for y, v in report["by_year"].items():
        print(f"  {y}: {v['count']} sygnalow, TP={v['tp']}, SL={v['sl']}, Czas={v['time_exit']}, avgR={v['avg_r']}")

    _write_backtest_md(report)
    return report


def _write_backtest_md(report: dict) -> None:
    docs_dir = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "docs"
    )
    os.makedirs(docs_dir, exist_ok=True)
    path = os.path.join(docs_dir, "BACKTEST.md")

    lines = [
        "# Raport Backtest",
        "",
        f"Okres: {report['years']} lat",
        f"Wygenerowano: {datetime.now(timezone.utc).isoformat()}",
        "",
        "## Podsumowanie",
        f"- Laczna liczba sygnałów: {report['total_signals']}",
        f"- TP: {report['tp_count']} ({report['tp_pct']}%)",
        f"- SL: {report['sl_count']} ({report['sl_pct']}%)",
        f"- Wyjscie czasowe: {report['time_exit_count']} ({report['time_pct']}%)",
        f"- Wygasle: {report['expired_count']} ({report['expired_pct']}%)",
        f"- Srednie R: {report['avg_r']}",
        f"- Mediana R: {report['median_r']}",
        f"- Expectancy: {report['expectancy']} R",
        f"- Maks. obsluniecie w R: {report['max_drawdown_r']}",
        "",
        "## Per setup",
        "| Setup | Sygnały | TP | SL | Czas | avg R |",
        "|-------|---------|----|----|------|-------|",
    ]
    for st, v in report["setups"].items():
        lines.append(f"| {st} | {v['count']} | {v['tp']} | {v['sl']} | {v['time_exit']} | {v['avg_r']} |")

    lines += [
        "",
        "## Per instrument",
        "| Instrument | Sygnały | TP | SL | Czas | avg R |",
        "|------------|---------|----|----|------|-------|",
    ]
    for st, v in report["instruments"].items():
        lines.append(f"| {st} | {v['count']} | {v['tp']} | {v['sl']} | {v['time_exit']} | {v['avg_r']} |")

    lines += [
        "",
        "## Per rok kalendarzowy",
        "| Rok | Sygnały | TP | SL | Czas | avg R |",
        "|-----|---------|----|----|------|-------|",
    ]
    for y, v in report["by_year"].items():
        lines.append(f"| {y} | {v['count']} | {v['tp']} | {v['sl']} | {v['time_exit']} | {v['avg_r']} |")

    lines += [
        "",
        "## Uwagi",
        "- Wynik backtestu to hipoteza, nie gwarancja przyszłych zysków.",
        "- Koszt transakcji: 0.05R.",
        "- SL ma priorytet nad TP w tej samej świecy.",
        "- Wyjście czasowe po 20 świecach na close.",
    ]

    lines += [
        "",
        "## Założenia i ograniczenia",
        "- Dane: Yahoo Finance (nie XTB); złoto to kontrakt terminowy (GC=F).",
        "- Koszt transakcji: 0.05R na transakcję (wliczony w wynik w R).",
        "- Swap pominięty.",
        "- Wypełnienie zlecenia stop: po cenie otwarcia kolejnej świecy lub po cenie entry (lukę poza entry wypełnia open).",
        "- W jednej świecy, jeśli dotknięto i SL, i TP, liczony jest SL.",
        "- Próbka: ~10 lat na 5 instrumentach (us500, uk100, eurusd, usdjpy, gold).",
        "- Wynik backtestu nie jest gwarancją przyszłych zysków.",
    ]

    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    print(f"\nRaport zapisany do: {path}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Backtest skanera EOD D1")
    parser.add_argument("--years", type=int, default=10, help="Liczba lat do analizy (domyślnie 10)")
    args = parser.parse_args()
    run_backtest(years=args.years)


if __name__ == "__main__":
    main()