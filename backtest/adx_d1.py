"""Backtest obecnego setupu D1 (EMA 9/107 + SuperTrend 17/4, RR 1:2) z filtrem ADX(14) > 20."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import yfinance as yf

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))
from diagnostyka_d1 import (  # noqa: E402
    INSTRUMENTS, N_INSTR, spread_pct_for, trade_costs, bootstrap_ci,
    run_instrument_rr, filter_non_overlapping, OUT_DIR,
    find_all_signals, simulate_trade,
)

ADX_PERIOD = 14
ADX_THRESHOLD = 20
TP_RR = 2.0
CUT = pd.Timestamp("2022-01-01", tz="UTC")

def wilder_atr(df: pd.DataFrame, period: int = ADX_PERIOD) -> pd.Series:
    high = df["High"]
    low = df["Low"]
    close = df["Close"]
    prev_close = close.shift(1)
    tr = pd.concat(
        [high - low, (high - prev_close).abs(), (low - prev_close).abs()], axis=1
    ).max(axis=1)
    return tr.ewm(alpha=1.0 / period, adjust=False).mean()


def adx(df: pd.DataFrame, period: int = ADX_PERIOD) -> pd.Series:
    high = df["High"]
    low = df["Low"]
    close = df["Close"]
    up_move = high - high.shift(1)
    down_move = low.shift(1) - low
    plus_dm = np.where((up_move > down_move) & (up_move > 0), up_move, 0.0)
    minus_dm = np.where((down_move > up_move) & (down_move > 0), down_move, 0.0)
    tr = wilder_atr(df, period)
    atr_s = tr.replace(0, np.nan)
    plus_di = 100 * pd.Series(plus_dm, index=df.index).ewm(alpha=1.0 / period, adjust=False).mean() / atr_s
    minus_di = 100 * pd.Series(minus_dm, index=df.index).ewm(alpha=1.0 / period, adjust=False).mean() / atr_s
    dx = 100 * (plus_di - minus_di).abs() / (plus_di + minus_di).replace(0, np.nan)
    return dx.ewm(alpha=1.0 / period, adjust=False).mean()


def add_adx_column(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["atr14"] = wilder_atr(df, ADX_PERIOD)
    df["adx14"] = adx(df, ADX_PERIOD)
    return df.dropna().copy()


def generate_signals_adx(df: pd.DataFrame) -> list[dict]:
    """Zwraca sygnały z find_all_signals przefiltrowane ADX(14) > 20.

    Filtr stosowany przed usuwaniem nakładających się pozycji.
    """
    dfi = add_adx_column(df)
    signals = find_all_signals(dfi)
    filtered = []
    for s in signals:
        sig_time = pd.Timestamp(s["candle_time"])
        if sig_time not in dfi.index:
            continue
        adx_v = float(dfi.loc[sig_time, "adx14"])
        if pd.isna(adx_v) or adx_v <= ADX_THRESHOLD:
            continue
        s["adx14"] = adx_v
        filtered.append(s)
    return filtered


def run_instrument_adx(instr: dict) -> tuple[list[dict], dict]:
    name, ticker, group, sw_long, sw_short, is_pln = instr
    try:
        df = yf.Ticker(ticker).history(period="10y", interval="1d")
    except Exception as e:
        return [], {"symbol": name, "candles": 0, "range": "blad", "error": str(e),
                    "group": group, "is_pln": is_pln}

    if df is None or df.empty or len(df) < 100:
        return [], {"symbol": name, "candles": int(len(df)) if df is not None else 0,
                    "range": "brak danych", "group": group, "is_pln": is_pln}

    df = df[["Open", "High", "Low", "Close"]].dropna()
    df = df[~df.index.duplicated(keep="first")].sort_index()
    first_date = df.index.min().date()
    last_date = df.index.max().date()

    signals = generate_signals_adx(df)

    trades = []
    for s in signals:
        swap_pct = sw_long if s["direction"] == "LONG" else sw_short
        t = simulate_trade(df, s, TP_RR)
        if t is None:
            continue
        c = trade_costs(t, swap_pct)
        t.update(c)
        t["group"] = group
        t["name"] = name
        t["symbol"] = name
        t["is_pln"] = is_pln
        trades.append(t)

    trades = filter_non_overlapping(trades)

    for i in range(1, len(trades)):
        et = pd.Timestamp(trades[i]["entry_time"])
        pe = pd.Timestamp(trades[i - 1]["exit_time"])
        assert et >= pe, (
            f"Nakladanie pozycji ADX: {trades[i]['symbol']} entry={et} "
            f"przed exit poprzedniej={pe}"
        )

    info = {"symbol": name, "candles": len(df),
            "range": f"{first_date} -> {last_date}",
            "group": group, "is_pln": is_pln, "signals": len(signals),
            "trades": len(trades)}
    print(f"  {name:8s} ({group:7s}) swiecy={info['candles']:5d} "
          f"{info['range']} sygnaly_ADX={info['signals']:3d} transakcje={info['trades']:3d}")
    return trades, info


def subset_stats(trades: list[dict], swap_mult: float = 1.0) -> dict | None:
    if not trades:
        return None
    r_nets = []
    r_bruttos = []
    days_list = []
    for t in trades:
        if "r_net" in t:
            r_nets.append(t["r_net"])
        else:
            swl = t.get("swap_long", 0.015)
            sws = t.get("swap_short", 0.015)
            try:
                swl = float(swl)
            except (TypeError, ValueError):
                swl = 0.015
            try:
                sws = float(sws)
            except (TypeError, ValueError):
                sws = 0.015
            swap_pct = (swl if t["type"] == "long" else sws) * swap_mult
            c = trade_costs(t, swap_pct)
            r_nets.append(c["r_net"])
        r_bruttos.append(t["R_gross"])
        days_list.append(t["days"])

    rn = np.array(r_nets, dtype=float)
    rg = np.array(r_bruttos, dtype=float)
    dates = [t["entry_time"] for t in trades]
    wins = int((rg > 0).sum())
    wr = wins / len(rg)
    gross_pos = float(rg[rg > 0].sum())
    gross_neg = float(-rg[rg < 0].sum())
    pf = gross_pos / gross_neg if gross_neg > 0 else float("inf")
    mean_n, lo_n, hi_n = bootstrap_ci(rn.tolist(), dates)
    mean_g, lo_g, hi_g = bootstrap_ci(rg.tolist(), dates)
    avg_cost = float(np.mean([t["cost_R"] for t in trades]))
    avg_days = float(np.mean(days_list))
    return {
        "n": int(len(rg)),
        "wr": wr,
        "pf": pf,
        "mean_g": mean_g, "ci_g": (lo_g, hi_g),
        "mean_n": mean_n, "ci_n": (lo_n, hi_n),
        "avg_cost_R": avg_cost,
        "avg_days": avg_days,
    }


def pf_str(pf: float) -> str:
    return "inf" if pf == float("inf") else f"{pf:.2f}"


def ci_str(ci) -> str:
    if ci is None:
        return "n/a"
    try:
        vals = [float(x) for x in ci]
    except (TypeError, ValueError):
        return "n/a"
    if any(pd.isna(v) for v in vals):
        return "n/a"
    return f"[{vals[0]:.2f}, {vals[1]:.2f}]"


def split_halves(trades: list[dict]):
    h1 = [t for t in trades if pd.Timestamp(t["entry_time"]) < CUT]
    h2 = [t for t in trades if pd.Timestamp(t["entry_time"]) >= CUT]
    return h1, h2


def group_key(t: dict) -> str:
    return (t.get("group") or "?").upper()


def fmt_block(title: str, s: dict | None, lines: list[str]) -> None:
    lines.append(f"### {title}")
    if s is None:
        lines.append("Brak transakcji.")
        lines.append("")
        return
    lines.append(f"- n = {s['n']}, WR = {s['wr']*100:.1f}%, PF = {pf_str(s['pf'])}")
    lines.append(f"- sredni R brutto = {s['mean_g']:+.2f}  CI 95% = {ci_str(s['ci_g'])}")
    lines.append(f"- sredni R netto  = {s['mean_n']:+.2f}  CI 95% = {ci_str(s['ci_n'])}")
    lines.append(f"- sredni koszt transakcji w R = {s['avg_cost_R']:+.3f}")
    lines.append(f"- sredni czas trzymania = {s['avg_days']:.1f} dni")
    lines.append("")


def build_section(lines: list[str], all_trades: list[dict], label: str) -> None:
    lines.append(f"## {label}")
    lines.append("")

    h1, h2 = split_halves(all_trades)

    def overall_block(title: str, trades_sub: list[dict]) -> None:
        lines.append(f"### {title}")
        s = subset_stats(trades_sub)
        fmt_block("Ogolnie", s, lines)

        lines.append("#### Po grupach aktywow")
        groups = {}
        for t in trades_sub:
            groups.setdefault(group_key(t), []).append(t)
        lines.append("| Grupa | n | WR % | PF | sredni R brutto | CI 95% brutto | sredni R netto | CI 95% netto | koszt R | sredni dni |")
        lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
        for g in sorted(groups):
            sg = subset_stats(groups[g])
            lines.append(f"| {g} | {sg['n']} | {sg['wr']*100:.1f} | {pf_str(sg['pf'])} | {sg['mean_g']:+.2f} | {ci_str(sg['ci_g'])} | {sg['mean_n']:+.2f} | {ci_str(sg['ci_n'])} | {sg['avg_cost_R']:+.3f} | {sg['avg_days']:.1f} |")
        lines.append("")

        lines.append("#### Po kierunku (LONG / SHORT)")
        for direction in ["long", "short"]:
            sub = [t for t in trades_sub if t["type"] == direction]
            sg = subset_stats(sub)
            label_d = "LONG" if direction == "long" else "SHORT"
            fmt_block(label_d, sg, lines)
        lines.append("")

    overall_block("Ogolnie (wszystkie instrumenty)", all_trades)
    overall_block("Polowa I: 2017-2021", h1)
    overall_block("Polowa II: 2022-2026", h2)


def build_comparison_section(lines: list[str], no_filter_trades: list[dict], adx_trades: list[dict]) -> None:
    lines.append("## Porównanie: z filtrem ADX(14) > 20 vs bez filtra")
    lines.append("")
    lines.append("Oba na tych samych danych (10y, D1), te same koszty (swap 1x).")
    lines.append("")

    h1_nf, h2_nf = split_halves(no_filter_trades)
    h1_adx, h2_adx = split_halves(adx_trades)

    def compare_block(title: str, nf_sub: list[dict], adx_sub: list[dict]) -> None:
        lines.append(f"### {title}")
        snf = subset_stats(nf_sub)
        sadx = subset_stats(adx_sub)
        lines.append(f"- Bez filtra ADX: n = {snf['n']}, WR = {snf['wr']*100:.1f}%, PF = {pf_str(snf['pf'])},")
        lines.append(f"  sredni R brutto = {snf['mean_g']:+.2f}, sredni R netto = {snf['mean_n']:+.2f}  CI = {ci_str(snf['ci_n'])}")
        lines.append(f"- Z filtrem ADX > 20: n = {sadx['n']}, WR = {sadx['wr']*100:.1f}%, PF = {pf_str(sadx['pf'])},")
        lines.append(f"  sredni R brutto = {sadx['mean_g']:+.2f}, sredni R netto = {sadx['mean_n']:+.2f}  CI = {ci_str(sadx['ci_n'])}")
        diff = sadx['mean_n'] - snf['mean_n']
        lines.append(f"- Roznica sredniej R netto (ADX - bez filtra) = {diff:+.2f} R.")
        lines.append("")

    compare_block("Ogolnie (wszystkie instrumenty)", no_filter_trades, adx_trades)
    compare_block("Polowa I: 2017-2021", h1_nf, h1_adx)
    compare_block("Polowa II: 2022-2026", h2_nf, h2_adx)


def build_criterion(lines: list[str], adx_trades: list[dict], no_filter_trades: list[dict]) -> None:
    lines.append("## Kryterium: czy filtr ADX(14) > 20 poprawia wyniki?")
    lines.append("")
    lines.append("Kryterium ustalone z góry: filtr przechodzi tylko, jeśli w OBU połowach (2017-2021 i 2022-2026)")
    lines.append("srednia R netto > 0 oraz jest wyzsza niż bez filtra.")
    lines.append("")

    h1_adx, h2_adx = split_halves(adx_trades)
    h1_nf, h2_nf = split_halves(no_filter_trades)

    s_a1 = subset_stats(h1_adx)
    s_a2 = subset_stats(h2_adx)
    s_n1 = subset_stats(h1_nf)
    s_n2 = subset_stats(h2_nf)

    if s_a1 and s_a2 and s_n1 and s_n2:
        lines.append(f"- Polowa I (2017-2021): ADX R netto = {s_a1['mean_n']:+.2f}, bez filtra R netto = {s_n1['mean_n']:+.2f}")
        lines.append(f"- Polowa II (2022-2026): ADX R netto = {s_a2['mean_n']:+.2f}, bez filtra R netto = {s_n2['mean_n']:+.2f}")

        cond1 = s_a1['mean_n'] > 0 and s_a1['mean_n'] > s_n1['mean_n']
        cond2 = s_a2['mean_n'] > 0 and s_a2['mean_n'] > s_n2['mean_n']
        lines.append(f"- Warunek polowa I: R netto > 0 i > bez filtra: {'TAK' if cond1 else 'NIE'}")
        lines.append(f"- Warunek polowa II: R netto > 0 i > bez filtra: {'TAK' if cond2 else 'NIE'}")
        if cond1 and cond2:
            lines.append("=> **Kryterium SPEŁNIONE: filtr ADX(14) > 20 poprawia wyniki.**")
        else:
            lines.append("=> **Kryterium NIE SPEŁNIONE: filtr ADX(14) > 20 nie poprawia wyników.**")
    else:
        lines.append("Brak wystarczających danych do oceny kryterium.")
    lines.append("")


def build_conclusion_koszty(lines: list[str]) -> None:
    lines.append("## Założenia kosztowe")
    lines.append("- Spread w % ceny na transakcję: forex 0.01, indeksy i GOLD 0.02, reszta 0.10 (założenie).")
    lines.append("- Swap: dzisiejsze swapy XTB zastosowane do całej historii (stałe przez cały okres).")
    lines.append("- cost_pct = spread - swap × dni (ujemny swap zwiększa koszt, dodatni go zmniejsza).")
    lines.append("- cost_R = cost_pct / ryzyko w % ceny. R_po = R_brutto - cost_R.")
    lines.append("- Przewalutowanie (rachunek w PLN): R_netto = R_po - 0.005 × |R_po| dla instrumentów nie-PLN;")
    lines.append("  dla EURPLN i USDPLN R_netto = R_po. Opłata od wyniku, nie od wartości pozycji.")
    lines.append("")
    lines.append("Uwaga: to diagnostyka, nie optymalizacja. Filtr ADX(14) > 20 ustalony z góry, bez testowania innych progów.")
    lines.append("Brak wysyłki do Firebase ani Telegrama.")


def main():
    all_no_filter = []
    all_adx = []

    for instr in INSTRUMENTS:
        name = instr[0]
        nf_trades, nf_info = run_instrument_rr(instr, TP_RR)
        _, _, sw_long, sw_short, _, is_pln = instr
        for t in nf_trades:
            t["swap_long"] = sw_long
            t["swap_short"] = sw_short
            t["is_pln"] = is_pln
        all_no_filter.extend(nf_trades)

        adx_trades, adx_info = run_instrument_adx(instr)
        all_adx.extend(adx_trades)

    lines = []
    lines.append("# Backtest obecnego setupu D1 z filtrem ADX(14) > 20 (RR 1:2)")
    lines.append("")
    lines.append(f"Liczba instrumentów: {N_INSTR}")
    lines.append("Dane: Yahoo Finance, period=10y, interval=1d, tylko zamknięte świece.")
    lines.append("Sygnały: find_all_signals (EMA 9/107 + SuperTrend 17/4, okno 5 swiec, bufor 0.1 x ATR).")
    lines.append("Filtr: sygnał przyjmowany tylko gdy ADX(14) na świecy sygnału > 20 (przed usuwaniem nakładających się pozycji).")
    lines.append("Parametry: SL = 1.5 x ATR(14), TP = 2.0 x SL (RR 1:2), wejście na otwarciu następnej swiecy.")
    lines.append("Wyniki w R (1R = odległość wejście → stop).")
    lines.append("")

    build_section(lines, all_no_filter, "Obecny setup (RR 1:2) — bez filtra ADX")
    build_section(lines, all_adx, "Obecny setup (RR 1:2) — z filtrem ADX(14) > 20")
    build_comparison_section(lines, all_no_filter, all_adx)
    build_criterion(lines, all_adx, all_no_filter)
    build_conclusion_koszty(lines)

    report = "\n".join(lines)
    out_path = OUT_DIR / "adx.md"
    out_path.write_text(report, encoding="utf-8")
    print(f"\nRaport zapisany: {out_path}")


if __name__ == "__main__":
    main()

