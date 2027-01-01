"""Diagnostyka backtestu D1 (EMA 9/107 + SuperTrend 17/4, okno 5 świec).

Uzywa TEJ SAMEJ funkcji sygnalow co silnik (backend/strategy.py: find_all_signals)
i tych samych parametrow (SL_ATR_MULT=1.5, TP_RR=2.0, ST_FLIP_BUFFER_ATR=0.1,
SIGNAL_WINDOW=5, BODY_MULT=2.0, GAP_MULT=0.1). BEZ optymalizacji, bez zmian w
silniku, bez wysylania do Firebase/Telegrama.

Wejscie: otwarcie nastepnej swiecy po swiecy sygnalu.
SL i TP w jednej swiecy = SL. Luka za SL (otwarcie za poziomem SL) = wyjscie po
otwarciu. Wyniki w R przed i po kosztach.
"""
from __future__ import annotations

import importlib.util
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import yfinance as yf

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
OUT_DIR = ROOT / "backtest_results"
OUT_DIR.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------------------
# Laduje backend/strategy.py (i config.py) jako pakiet 'backend' w pamieci,
# bez modyfikowania plikow repozytorium.
# ---------------------------------------------------------------------------
def _load_strategy():
    spec_c = importlib.util.spec_from_file_location("backend.config", str(BACKEND / "config.py"))
    mod_c = importlib.util.module_from_spec(spec_c)
    sys.modules["backend.config"] = mod_c
    spec_c.loader.exec_module(mod_c)

    spec_s = importlib.util.spec_from_file_location("backend.strategy", str(BACKEND / "strategy.py"))
    mod_s = importlib.util.module_from_spec(spec_s)
    mod_s.__package__ = "backend"
    sys.modules["backend.strategy"] = mod_s
    spec_s.loader.exec_module(mod_s)
    return mod_s, mod_c


strategy, bcfg = _load_strategy()
find_all_signals = strategy.find_all_signals
fetch_data = strategy.fetch_data
INSTRUMENTS = bcfg.INSTRUMENTS
SL_ATR_MULT = bcfg.SL_ATR_MULT
TP_RR = bcfg.TP_RR

# ---------------------------------------------------------------------------
# Slowniki kosztow (do edycji). Wartosci w % ceny.
# spread: koszt na transakcję (raz za otwarcie+zamkniecie w ramach jednej transakcji)
# swap: koszt za kazdy rozpoczeta dzien trzymania pozycji
# ---------------------------------------------------------------------------
SPREAD_PCT = {
    "forex": 0.01,      # waluty
    "indeksy": 0.02,    # indeksy
    "zloto": 0.02,      # GOLD
    "pozostale": 0.10,  # srebro, miedz, krypto
}
SWAP_PCT_DAILY = {
    "forex": 0.005,   # waluty
    "default": 0.015, # reszta
}


def spread_pct_for(group: str, name: str) -> float:
    g = (group or "").upper()
    n = (name or "").upper()
    if g == "WALUTY":
        return SPREAD_PCT["forex"]
    if g == "INDEKSY":
        return SPREAD_PCT["indeksy"]
    if g == "SUROWCE" and n == "GOLD":
        return SPREAD_PCT["zloto"]
    return SPREAD_PCT["pozostale"]


def swap_pct_daily_for(group: str) -> float:
    return SWAP_PCT_DAILY["forex"] if (group or "").upper() == "WALUTY" else SWAP_PCT_DAILY["default"]


# ---------------------------------------------------------------------------
# Bootstrap 95% CI sredniej R po miesiacach wejścia
# ---------------------------------------------------------------------------
def bootstrap_ci_rs(rs: list[float], entry_dates: list[pd.Timestamp], n_boot: int = 2000, seed: int = 42):
    """95% percentile CI sredniej R, resamplowanie miesiecy wejścia z zwracaniem."""
    if not rs:
        return (float("nan"), float("nan"), float("nan"))
    rs = np.asarray(rs, dtype=float)
    dates = pd.to_datetime(entry_dates, utc=True)
    months = dates.to_period("M")
    uniq = months.unique()
    mean_per_month = {m: rs[months == m].mean() for m in uniq}
    rng = np.random.default_rng(seed)
    boots = np.empty(n_boot)
    for b in range(n_boot):
        draw = rng.choice(uniq, size=len(uniq), replace=True)
        boots[b] = np.mean([mean_per_month[m] for m in draw])
    lo = np.percentile(boots, 2.5)
    hi = np.percentile(boots, 97.5)
    return float(rs.mean()), float(lo), float(hi)


# ---------------------------------------------------------------------------
# Symulacja jednej transakcji D1 na podstawie sygnalu z silnika
# ---------------------------------------------------------------------------
def simulate_trade(df: pd.DataFrame, sig: dict, sp_pct: float, swap_pct: float) -> dict | None:
    """Wejscie na otwarciu nastepnej swiecy po swiecy sygnalu.

    Zwraca dict z kluczami: type, entry, exit, entry_time, exit_time,
    R_gross (przed kosztami), R_net (po kosztach), result, days, entry_price_signal.
    """
    sig_time = pd.Timestamp(sig["candle_time"])
    if sig_time not in df.index:
        return None
    pos = df.index.get_loc(sig_time)
    if isinstance(pos, slice):
        pos = pos.start
    entry_idx = pos + 1
    if entry_idx >= len(df):
        return None  # brak nastepnej swiecy

    entry_time = df.index[entry_idx]
    entry = float(df["Open"].iloc[entry_idx])  # wejscie na otwarciu nastepnej swiecy

    direction = sig["direction"]  # "LONG" / "SHORT"
    sl = float(sig["sl"])
    tp = float(sig["tp"])
    risk = abs(entry - sl)
    if risk <= 0:
        return None

    long = direction == "LONG"
    exit_price = None
    exit_time = None
    result = None

    # Obserwuj od swiecy wejścia (w tej samej swiezy moze trafic SL/TP).
    for j in range(entry_idx, len(df)):
        row = df.iloc[j]
        o = float(row["Open"])
        h = float(row["High"])
        l = float(row["Low"])
        c = float(row["Close"])

        if long:
            touch_tp = h >= tp
            touch_sl = l <= sl
            if touch_tp and touch_sl:
                # SL i TP w jednej swiecy = SL
                exit_price, exit_time, result = sl, df.index[j], "SL"
                break
            if touch_tp:
                exit_price, exit_time, result = tp, df.index[j], "TP"
                break
            if touch_sl:
                # luka za SL: otwarcie juz za poziomem SL -> wyjscie po otwarciu
                if o < sl:
                    exit_price, exit_time, result = o, df.index[j], "SL-gap"
                else:
                    exit_price, exit_time, result = sl, df.index[j], "SL"
                break
        else:
            touch_tp = l <= tp
            touch_sl = h >= sl
            if touch_tp and touch_sl:
                exit_price, exit_time, result = sl, df.index[j], "SL"
                break
            if touch_tp:
                exit_price, exit_time, result = tp, df.index[j], "TP"
                break
            if touch_sl:
                if o > sl:
                    exit_price, exit_time, result = o, df.index[j], "SL-gap"
                else:
                    exit_price, exit_time, result = sl, df.index[j], "SL"
                break

    # Pozycja nie zamknieta do konca danych -> wyjscie przy ostatnim zamknieciu
    if exit_price is None:
        exit_price = float(df["Close"].iloc[-1])
        exit_time = df.index[-1]
        result = "open-end"

    # R przed kosztami
    if long:
        R_gross = (exit_price - entry) / risk
    else:
        R_gross = (entry - exit_price) / risk

    # Koszty
    days = max((pd.Timestamp(exit_time) - pd.Timestamp(entry_time)).days, 0)
    cost_pct = sp_pct + swap_pct * days
    risk_pct = risk / entry * 100.0
    cost_R = cost_pct / risk_pct if risk_pct > 0 else 0.0
    R_net = R_gross - cost_R

    return {
        "type": "long" if long else "short",
        "entry": entry,
        "exit": exit_price,
        "entry_time": entry_time,
        "exit_time": exit_time,
        "entry_price_signal": float(sig["entry"]),
        "sl": sl,
        "tp": tp,
        "risk": risk,
        "R_gross": R_gross,
        "R_net": R_net,
        "result": result,
        "days": days,
        "cost_pct": cost_pct,
        "cost_R": cost_R,
        "group": sig.get("group", ""),
        "name": sig.get("name", ""),
        "symbol": sig.get("symbol", ""),
    }


def run_instrument(instr: dict) -> list[dict]:
    provider = instr["provider_symbol"]
    df = fetch_data(provider)
    if df is None or len(df) < 100:
        print(f"  [pomijam {instr['symbol']}] brak danych")
        return []
    signals = find_all_signals(df)
    for s in signals:
        s["group"] = instr.get("group", "")
        s["name"] = instr.get("name", "")
        s["symbol"] = instr.get("symbol", "")
    sp = spread_pct_for(instr.get("group", ""), instr.get("name", ""))
    sw = swap_pct_daily_for(instr.get("group", ""))
    trades = []
    for s in signals:
        t = simulate_trade(df, s, sp, sw)
        if t is not None:
            trades.append(t)
    print(f"  {instr['symbol']:8s} ({instr.get('group',''):7s}) sygnaly={len(signals):3d} transakcje={len(trades):3d}")
    return trades


# ---------------------------------------------------------------------------
# Statystyki per podzbior
# ---------------------------------------------------------------------------
def subset_stats(trades: list[dict]) -> dict | None:
    if not trades:
        return None
    rg = np.array([t["R_gross"] for t in trades], dtype=float)
    rn = np.array([t["R_net"] for t in trades], dtype=float)
    dates = [t["entry_time"] for t in trades]
    wins = int((rg > 0).sum())
    wr = wins / len(rg)
    gross_pos = float(rg[rg > 0].sum())
    gross_neg = float(-rg[rg < 0].sum())
    pf = gross_pos / gross_neg if gross_neg > 0 else float("inf")
    mean_g, lo_g, hi_g = bootstrap_ci_rs(rg.tolist(), dates)
    mean_n, lo_n, hi_n = bootstrap_ci_rs(rn.tolist(), dates)
    return {
        "n": int(len(rg)),
        "wr": wr,
        "pf": pf,
        "mean_g": mean_g, "ci_g": (lo_g, hi_g),
        "mean_n": mean_n, "ci_n": (lo_n, hi_n),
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


# ---------------------------------------------------------------------------
# Okresy: pierwsze 5 lat / ostatnie 5 lat
# ---------------------------------------------------------------------------
def split_periods(trades: list[dict]):
    if not trades:
        return trades, trades
    dates = [pd.Timestamp(t["entry_time"]) for t in trades]
    t0, t1 = min(dates), max(dates)
    cut1 = t0 + pd.Timedelta(days=5 * 365.25)
    cut2 = t1 - pd.Timedelta(days=5 * 365.25)
    first = [t for t in trades if pd.Timestamp(t["entry_time"]) <= cut1]
    last = [t for t in trades if pd.Timestamp(t["entry_time"]) >= cut2]
    return first, last


# ---------------------------------------------------------------------------
# Raport markdown
# ---------------------------------------------------------------------------
def fmt_group_key(g: str) -> str:
    return (g or "?").upper()


def build_report_part1(all_trades: list[dict]) -> list[str]:
    lines = []
    lines.append("# Diagnostyka backtestu D1 – EMA 9/107 + SuperTrend 17/4 (okno 5 swiec)")
    lines.append("")
    lines.append("Silnik: `backend/strategy.py` (`find_all_signals`, bufor 0.1 x ATR, okno 5 swiec).")
    lines.append("Parametry niezmienione: SL = 1.5 x ATR(14), TP = 2 x SL (RR 1:2), EMA 9/107, SuperTrend 17/4.")
    lines.append("Instrumenty: z `backend/config.py` (10 symboli, D1, 5y).")
    lines.append("Wejscie: otwarcie nastepnej swiecy po swiecy sygnalu. SL i TP w jednej swiecy = SL.")
    lines.append("Luka za SL (otwarcie juz poza poziomem SL) = wyjscie po otwarciu.")
    lines.append("Wyniki w R (jednostka ryzyka = odleglosc wejscie->SL).")
    lines.append("")
    lines.append("## Zaklady kosztowe (slowniki do edycji w kodzie)")
    lines.append("- Spread w % ceny na transakcję: forex 0.01, indeksy 0.02, zloto 0.02, pozostale 0.10.")
    lines.append("- Swap w % ceny za dzien trzymania: forex 0.005, domyslnie 0.015.")
    lines.append("- Koszt transakcji (R) = (spread + swap x dni) / ryzyko w % ceny.")
    lines.append("  To zalozenia (nie koszty rzeczywiste brokera), opisane w raporcie.")
    lines.append("")
    lines.append("Legenda: n = liczba transakcji, WR = win rate (R brutto > 0), PF = profit factor,")
    lines.append("  mean R gross / net = srednia R przed i po kosztach, CI 95% = bootstrap po miesiacach wejścia.")
    lines.append("")
    if not all_trades:
        lines.append("Brak transakcji.")
        return lines
    st = subset_stats(all_trades)
    lines.append("## Ogolnie (wszystkie instrumenty)")
    lines.append(f"- n = {st['n']}, WR = {st['wr']*100:.1f}%, PF = {pf_str(st['pf'])}")
    lines.append(f"- sredni R (brutto/przed kosztami) = {st['mean_g']:+.2f}  95% CI = {ci_str(st['ci_g'])}")
    lines.append(f"- sredni R (netto/po kosztach)   = {st['mean_n']:+.2f}  95% CI = {ci_str(st['ci_n'])}")
    lines.append("")
    lines.append("## Rozbicie na grupy aktywow")
    groups = {}
    for t in all_trades:
        groups.setdefault(fmt_group_key(t["group"]), []).append(t)
    lines.append("| Grupa | n | WR % | PF | sredni R brutto | CI 95% brutto | sredni R netto | CI 95% netto |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|---:|")
    for g in sorted(groups):
        s = subset_stats(groups[g])
        lines.append(f"| {g} | {s['n']} | {s['wr']*100:.1f} | {pf_str(s['pf'])} | {s['mean_g']:+.2f} | {ci_str(s['ci_g'])} | {s['mean_n']:+.2f} | {ci_str(s['ci_n'])} |")
    lines.append("")
    return lines


def build_report_part2(lines: list[str], all_trades: list[dict]) -> list[str]:
    if not all_trades:
        return lines
    lines.append("## Rozbicie na kierunek (LONG / SHORT)")
    for direction in ["long", "short"]:
        sub = [t for t in all_trades if t["type"] == direction]
        s = subset_stats(sub)
        label = "LONG" if direction == "long" else "SHORT"
        lines.append(f"### {label}")
        lines.append(f"- n = {s['n']}, WR = {s['wr']*100:.1f}%, PF = {pf_str(s['pf'])}")
        lines.append(f"- sredni R brutto = {s['mean_g']:+.2f}  CI 95% = {ci_str(s['ci_g'])}")
        lines.append(f"- sredni R netto  = {s['mean_n']:+.2f}  CI 95% = {ci_str(s['ci_n'])}")
        lines.append("")

    lines.append("## Okresy: pierwsze 5 lat vs ostatnie 5 lat")
    t0 = min(pd.Timestamp(t["entry_time"]) for t in all_trades)
    t1 = max(pd.Timestamp(t["entry_time"]) for t in all_trades)
    lines.append(f"- Zakres danych: {t0.date()} -> {t1.date()}")
    lines.append(f"- Pierwsze 5 lat: do { (t0+pd.Timedelta(days=5*365.25)).date() }")
    lines.append(f"- Ostatnie 5 lat: od { (t1-pd.Timedelta(days=5*365.25)).date() }")
    lines.append("")

    def okres_block(tytul: str, sub: list[dict]):
        lines.append(f"### {tytul}")
        if not sub:
            lines.append("Brak transakcji w tym okresie.")
            lines.append("")
            return None
        s = subset_stats(sub)
        lines.append(f"- n = {s['n']}, WR = {s['wr']*100:.1f}%, PF = {pf_str(s['pf'])}")
        lines.append(f"- sredni R brutto = {s['mean_g']:+.2f}  CI 95% = {ci_str(s['ci_g'])}")
        lines.append(f"- sredni R netto  = {s['mean_n']:+.2f}  CI 95% = {ci_str(s['ci_n'])}")
        lines.append("")
        return s

    first, last = split_periods(all_trades)
    s_first = okres_block("Pierwsze 5 lat", first)
    s_last = okres_block("Ostatnie 5 lat", last)

    lines.append("## Różnice utrzymujące się w obu okresach")
    if s_first and s_last:
        dg = s_first['mean_g'] - s_last['mean_g']
        lines.append("- Sredni R brutto: ")
        lines.append(f"  {'podobny w obu okresach' if abs(dg) < 0.05 else 'roznicuje sie o ' + f'{abs(dg):.2f} R'} miedzy okresami.")
        lines.append("- Win rate: ")
        if abs(s_first['wr'] - s_last['wr']) < 0.03:
            lines.append("  podobny w obu okresach (roznica < 3 pp).")
        else:
            lines.append(f"  roznica {abs(s_first['wr']-s_last['wr'])*100:.1f} pp.")
        lines.append("- Profit factor: ")
        if s_first['pf'] != float('inf') and s_last['pf'] != float('inf'):
            dpf = abs(s_first['pf'] - s_last['pf'])
            lines.append(f"  {'porownywalny' if dpf < 0.3 else 'rozny'} miedzy okresami.")
        else:
            lines.append("  nieobliczalny (brak strat w jednym z okresow).")
    else:
        lines.append("Za mało danych do wiarygodnego porównania obu okresów (dane pokrywają około 5 lat).")
    lines.append("")
    lines.append("Uwaga: to diagnostyka, nie optymalizacja. Parametry i lista instrumentow nie zostaly zmienione.")
    lines.append("Brak wysyłki do Firebase ani Telegrama.")
    return lines


def build_report(all_trades: list[dict]) -> str:
    lines = build_report_part1(all_trades)
    lines = build_report_part2(lines, all_trades)
    lines.append("")
    lines.append("## Warunki ATR w silniku (backend/strategy.py)")
    lines.append("- Bufor SuperTrend (ST_FLIP_BUFFER_ATR = 0.1): JUŻ BYŁ W KODZIE — kierunek zmienia się na wzrostowy dopiero gdy close > górna wstęga + 0.1 × ATR, a na spadkowy gdy close < dolna wstęga - 0.1 × ATR (ATR okresu 17, ten sam co SuperTrend). Sama linia bez przesunięcia.")
    lines.append("- Filtr separacji (GAP_MULT = 0.1, |EMA9 - EMA107| > 0.1 × ATR(14)): JUŻ BYŁ W KODZIE — osobna reguła niż bufor, stosowana w `find_all_signals`.")
    lines.append("Diagnostyka korzysta z tych samych funkcji ze `strategy.py` (`find_all_signals`); nie duplikuje logiki.")
    return "\n".join(lines)


def main():
    all_trades = []
    for instr in INSTRUMENTS:
        try:
            trades = run_instrument(instr)
            all_trades.extend(trades)
        except Exception as e:
            print(f"  [blad {instr['symbol']}: {e}]")

    report = build_report(all_trades)
    out_path = OUT_DIR / "diagnostyka.md"
    out_path.write_text(report, encoding="utf-8")
    print(f"\nRaport zapisany: {out_path}")


if __name__ == "__main__":
    main()

