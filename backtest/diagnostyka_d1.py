"""Backtest D1 na 51 instrumentach: RR 1:2 kontra RR 1:1.5, koszty XTB.

Sygnały z backend/strategy.py (find_all_signals). Dane: Yahoo period=10y, interval=1d.
Wejscie: otwarcie nastepnej swiecy. SL = 1.5 x ATR(14). SL i TP w jednej swiecy = SL.
Luka za SL = wyjscie po otwarciu. Warianty TP: 2.0 x SL i 1.5 x SL.
BEZ optymalizacji, bez zmian w silniku, bez Firebase/Telegrama.
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import yfinance as yf

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
OUT_DIR = ROOT / "backtest_results"
OUT_DIR.mkdir(parents=True, exist_ok=True)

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


strategy, _bcfg = _load_strategy()
find_all_signals = strategy.find_all_signals
SL_ATR_MULT = 1.5

INSTRUMENTS = [
    # INDEKSY
    ("US500", "^GSPC", "INDEKSY", -0.022694, 0.000000, False),
    ("US30", "^DJI", "INDEKSY", -0.022694, 0.000000, False),
    ("US100", "^NDX", "INDEKSY", -0.022694, 0.000000, False),
    ("US2000", "^RUT", "INDEKSY", -0.022694, 0.000000, False),
    ("EU50", "^STOXX50E", "INDEKSY", -0.019992, -0.005008, False),
    ("FR40", "^FCHI", "INDEKSY", -0.019992, -0.005008, False),
    ("DE40", "^GDAXI", "INDEKSY", -0.018603, -0.003619, False),
    ("UK100", "^FTSE", "INDEKSY", -0.023569, -0.001431, False),
    ("JP225", "^N225", "INDEKSY", -0.016603, -0.008397, False),
    ("HK50", "^HSI", "INDEKSY", -0.024075, -0.000917, False),
    # SUROWCE
    ("GOLD", "GC=F", "SUROWCE", -0.035194, -0.012028, False),
    ("SILVER", "SI=F", "SUROWCE", -0.039361, -0.016194, False),
    ("PLATINUM", "PL=F", "SUROWCE", -0.039361, -0.016194, False),
    ("PALLADIUM", "PA=F", "SUROWCE", -0.039361, -0.016194, False),
    ("COPPER", "HG=F", "SUROWCE", -0.024083, -0.000917, False),
    ("CORN", "ZC=F", "SUROWCE", -0.024083, -0.000917, False),
    ("WHEAT", "ZW=F", "SUROWCE", -0.024083, -0.000917, False),
    ("WTI", "CL=F", "SUROWCE", -0.043528, -0.020361, False),
    ("BRENT", "BZ=F", "SUROWCE", -0.043528, -0.020361, False),
    ("NATGAS", "NG=F", "SUROWCE", -0.043528, -0.020361, False),
    # KRYPTO
    ("BITCOIN", "BTC-USD", "KRIPTO", -0.097222, -0.027778, False),
    # FOREX (ticker = NAZWA=X)
    ("EURUSD", "EURUSD=X", "WALUTY", -0.008255, -0.000075, False),
    ("GBPUSD", "GBPUSD=X", "WALUTY", -0.004801, -0.003469, False),
    ("USDJPY", "USDJPY=X", "WALUTY", +0.001924, -0.013024, False),
    ("USDCHF", "USDCHF=X", "WALUTY", +0.007547, -0.015871, False),
    ("AUDUSD", "AUDUSD=X", "WALUTY", -0.004308, -0.006698, False),
    ("NZDUSD", "NZDUSD=X", "WALUTY", -0.010664, -0.000349, False),
    ("USDCAD", "USDCAD=X", "WALUTY", -0.000144, -0.008125, False),
    ("EURPLN", "EURPLN=X", "WALUTY", -0.009492, -0.004257, True),
    ("USDPLN", "USDPLN=X", "WALUTY", -0.005401, -0.008344, True),
    ("EURGBP", "EURGBP=X", "WALUTY", -0.007561, -0.000712, False),
    # AKCJE CFD
    ("AAPL", "AAPL", "AKCJE", -0.024080, -0.000920, False),
    ("MSFT", "MSFT", "AKCJE", -0.024080, -0.000920, False),
    ("NVDA", "NVDA", "AKCJE", -0.024080, -0.000920, False),
    ("AMZN", "AMZN", "AKCJE", -0.024080, -0.000920, False),
    ("GOOGL", "GOOGL", "AKCJE", -0.024080, -0.000920, False),
    ("META", "META", "AKCJE", -0.024080, -0.000920, False),
    ("TSLA", "TSLA", "AKCJE", -0.024080, -0.000920, False),
    ("AVGO", "AVGO", "AKCJE", -0.024080, -0.000920, False),
    ("JPM", "JPM", "AKCJE", -0.024080, -0.000920, False),
    ("V", "V", "AKCJE", -0.024080, -0.000920, False),
    ("XOM", "XOM", "AKCJE", -0.024080, -0.000920, False),
    ("UNH", "UNH", "AKCJE", -0.024080, -0.000920, False),
    ("JNJ", "JNJ", "AKCJE", -0.024080, -0.000920, False),
    ("WMT", "WMT", "AKCJE", -0.024080, -0.000920, False),
    ("MA", "MA", "AKCJE", -0.024080, -0.000920, False),
    ("PG", "PG", "AKCJE", -0.024080, -0.000920, False),
    ("HD", "HD", "AKCJE", -0.024080, -0.000920, False),
    ("COST", "COST", "AKCJE", -0.024080, -0.000920, False),
    ("NFLX", "NFLX", "AKCJE", -0.024080, -0.000920, False),
    ("AMD", "AMD", "AKCJE", -0.024080, -0.000920, False),
]

N_INSTR = len(INSTRUMENTS)

# ---------------------------------------------------------------------------
# Koszty (założenia, nie koszty rzeczywiste brokera).
# spread: w % ceny na transakcję (raz za otwarcie+zamknięcie w ramach jednej transakcji)
# ---------------------------------------------------------------------------
def spread_pct_for(group: str, name: str) -> float:
    g = (group or "").upper()
    n = (name or "").upper()
    if g == "WALUTY":
        return 0.01   # forex
    if g == "INDEKSY":
        return 0.02   # indeksy
    if g == "SUROWCE" and n == "GOLD":
        return 0.02   # zloto
    return 0.10       # reszta


# ---------------------------------------------------------------------------
# Symulacja jednej transakcji D1. Zwraca R_brutto oraz dane do kosztow.
# ---------------------------------------------------------------------------
def simulate_trade(df: pd.DataFrame, sig: dict, tp_rr: float) -> dict | None:
    sig_time = pd.Timestamp(sig["candle_time"])
    if sig_time not in df.index:
        return None
    pos = df.index.get_loc(sig_time)
    if isinstance(pos, slice):
        pos = pos.start
    entry_idx = pos + 1
    if entry_idx >= len(df):
        return None

    entry_time = df.index[entry_idx]
    entry = float(df["Open"].iloc[entry_idx])

    direction = sig["direction"]
    sl = float(sig["sl"])
    risk = abs(entry - sl)
    if risk <= 0:
        return None

    tp = entry + tp_rr * risk if direction == "LONG" else entry - tp_rr * risk

    long = direction == "LONG"
    exit_price = None
    exit_time = None
    result = None

    for j in range(entry_idx, len(df)):
        row = df.iloc[j]
        o = float(row["Open"])
        h = float(row["High"])
        l = float(row["Low"])

        if long:
            touch_tp = h >= tp
            touch_sl = l <= sl
            if touch_tp and touch_sl:
                exit_price, exit_time, result = sl, df.index[j], "SL"; break
            if touch_tp:
                exit_price, exit_time, result = tp, df.index[j], "TP"; break
            if touch_sl:
                if o < sl:
                    exit_price, exit_time, result = o, df.index[j], "SL-gap"
                else:
                    exit_price, exit_time, result = sl, df.index[j], "SL"
                break
        else:
            touch_tp = l <= tp
            touch_sl = h >= sl
            if touch_tp and touch_sl:
                exit_price, exit_time, result = sl, df.index[j], "SL"; break
            if touch_tp:
                exit_price, exit_time, result = tp, df.index[j], "TP"; break
            if touch_sl:
                if o > sl:
                    exit_price, exit_time, result = o, df.index[j], "SL-gap"
                else:
                    exit_price, exit_time, result = sl, df.index[j], "SL"
                break

    if exit_price is None:
        exit_price = float(df["Close"].iloc[-1])
        exit_time = df.index[-1]
        result = "open-end"

    if long:
        R_gross = (exit_price - entry) / risk
    else:
        R_gross = (entry - exit_price) / risk

    days = max((pd.Timestamp(exit_time) - pd.Timestamp(entry_time)).days, 0)
    risk_pct = risk / entry * 100.0

    return {
        "type": "long" if long else "short",
        "entry_time": entry_time,
        "exit_time": exit_time,
        "R_gross": R_gross,
        "result": result,
        "days": days,
        "risk_pct": risk_pct,
        "group": sig.get("group", ""),
        "name": sig.get("name", ""),
        "symbol": sig.get("symbol", ""),
        "is_pln": bool(sig.get("is_pln", False)),
        "direction": direction,
    }


# ---------------------------------------------------------------------------
# Koszty transakcji w R, dla danego swapu (pct/dzien).
# cost_pct = spread - swap * dni   (ujemny swap zwieksza koszt, dodatni zmniejsza)
# cost_R   = cost_pct / risk_pct
# R_po     = R_brutto - cost_R
# Przewalutowanie PLN: R_netto = R_po - 0.005 * |R_po| dla nie-PLN; EURPLN/USDPLN: R_netto = R_po
# ---------------------------------------------------------------------------
def trade_costs(trade: dict, swap_pct: float) -> dict:
    sp = spread_pct_for(trade["group"], trade["name"])
    cost_pct = sp - swap_pct * trade["days"]
    rp = trade["risk_pct"]
    cost_R = cost_pct / rp if rp > 0 else 0.0
    r_po = trade["R_gross"] - cost_R
    if trade["is_pln"]:
        r_net = r_po
    else:
        r_net = r_po - 0.005 * abs(r_po)
    return {
        "spread_pct": sp,
        "swap_pct": swap_pct,
        "cost_pct": cost_pct,
        "cost_R": cost_R,
        "r_po": r_po,
        "r_net": r_net,
    }


# ---------------------------------------------------------------------------
# Bootstrap 95% CI sredniej R po miesiacach wejścia.
# Losuje ze zwracaniem cale miesiace; srednia ze WSZYSTKICH transakcji w miesiącach.
# n_boot=10000, seed=42.
# ---------------------------------------------------------------------------
def bootstrap_ci(rs: list[float], entry_dates: list[pd.Timestamp], n_boot: int = 10000, seed: int = 42):
    if not rs:
        return (float("nan"), float("nan"), float("nan"))
    rs = np.asarray(rs, dtype=float)
    dates = pd.to_datetime(entry_dates, utc=True).tz_convert(None)
    months = dates.to_period("M")
    dfm = pd.DataFrame({"R": rs, "M": months})
    uniq = dfm["M"].unique().tolist()
    trades_by_month = {m: dfm.loc[dfm["M"] == m, "R"].to_numpy() for m in uniq}
    rng = np.random.default_rng(seed)
    boots = np.empty(n_boot)
    for b in range(n_boot):
        draw = rng.choice(uniq, size=len(uniq), replace=True)
        all_r = np.concatenate([trades_by_month[m] for m in draw]) if len(draw) else np.array([0.0])
        boots[b] = all_r.mean()
    lo = np.percentile(boots, 2.5)
    hi = np.percentile(boots, 97.5)
    return float(rs.mean()), float(lo), float(hi)


# ---------------------------------------------------------------------------
# Pobranie danych i sygnały dla jednego instrumentu (raz na RR).
# ---------------------------------------------------------------------------
def fetch_and_signals(instr: dict) -> tuple[list[dict], pd.DataFrame | None, dict]:
    name, ticker, group, sw_long, sw_short, is_pln = instr
    try:
        df = yf.Ticker(ticker).history(period="10y", interval="1d")
    except Exception as e:
        return [], None, {"symbol": name, "candles": 0, "range": "blad", "error": str(e),
                          "group": group, "is_pln": is_pln}
    if df is None or df.empty or len(df) < 100:
        return [], None, {"symbol": name, "candles": int(len(df)) if df is not None else 0,
                          "range": "brak danych", "group": group, "is_pln": is_pln}

    df = df[["Open", "High", "Low", "Close"]].dropna()
    df = df[~df.index.duplicated(keep="first")].sort_index()
    first_date = df.index.min().date()
    last_date = df.index.max().date()

    signals = find_all_signals(df)
    for s in signals:
        s["group"] = group
        s["name"] = name
        s["symbol"] = name
        s["is_pln"] = is_pln
        s["swap_long"] = sw_long
        s["swap_short"] = sw_short

    info = {"symbol": name, "candles": len(df),
            "range": f"{first_date} -> {last_date}",
            "group": group, "is_pln": is_pln, "signals": len(signals)}
    return signals, df, info


# ---------------------------------------------------------------------------
# Symulacja wszystkich transakcji jednego instrumentu dla danego tp_rr.
# Każda transakcja dostaje obliczone koszty dla swapu LONG lub SHORT.
# ---------------------------------------------------------------------------
def run_instrument_rr(instr: dict, tp_rr: float) -> tuple[list[dict], dict]:
    name, ticker, group, sw_long, sw_short, is_pln = instr
    signals, df, info = fetch_and_signals(instr)
    if df is None:
        return [], info

    trades = []
    for s in signals:
        swap_pct = sw_long if s["direction"] == "LONG" else sw_short
        t = simulate_trade(df, s, tp_rr)
        if t is None:
            continue
        c = trade_costs(t, swap_pct)
        t.update(c)
        trades.append(t)

    # Max 1 otwarta pozycja na instrument: usuń nakładające się
    trades = filter_non_overlapping(trades)

    # Asercja: entry_time >= exit_time poprzedniej transakcji
    for i in range(1, len(trades)):
        et = pd.Timestamp(trades[i]["entry_time"])
        pe = pd.Timestamp(trades[i - 1]["exit_time"])
        assert et >= pe, (
            f"Nakladanie pozycji: {trades[i]['symbol']} entry={et} "
            f"przed exit poprzedniej={pe}"
        )

    info["trades"] = len(trades)
    print(f"  {name:8s} ({group:7s}) tp={tp_rr} swiecy={info['candles']:5d} "
          f"{info['range']} sygnaly={info['signals']:3d} transakcje={len(trades):3d}")
    return trades, info


# ---------------------------------------------------------------------------
# Statystyki per podzbior (ogolnie, grupa, kierunek, okres).
# ---------------------------------------------------------------------------
def subset_stats(trades: list[dict]) -> dict | None:
    if not trades:
        return None
    rg = np.array([t["R_gross"] for t in trades], dtype=float)
    rn = np.array([t["r_net"] for t in trades], dtype=float)
    dates = [t["entry_time"] for t in trades]
    wins = int((rg > 0).sum())
    wr = wins / len(rg)
    gross_pos = float(rg[rg > 0].sum())
    gross_neg = float(-rg[rg < 0].sum())
    pf = gross_pos / gross_neg if gross_neg > 0 else float("inf")
    mean_g, lo_g, hi_g = bootstrap_ci(rg.tolist(), dates)
    mean_n, lo_n, hi_n = bootstrap_ci(rn.tolist(), dates)
    avg_cost = float(np.mean([t["cost_R"] for t in trades]))
    avg_days = float(np.mean([t["days"] for t in trades]))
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


# ---------------------------------------------------------------------------
# Podzial na dwie rozne polowy po dacie wejścia: 2017-2021 i 2022-2026
# ---------------------------------------------------------------------------
CUT = pd.Timestamp("2022-01-01", tz="UTC")


def split_halves(trades: list[dict]):
    h1 = [t for t in trades if pd.Timestamp(t["entry_time"]) < CUT]
    h2 = [t for t in trades if pd.Timestamp(t["entry_time"]) >= CUT]
    return h1, h2


def filter_non_overlapping(trades: list[dict]) -> list[dict]:
    """Zostaw tylko transakcje bez nakładania się pozycji (max 1 otwarta na instrument).

    Kolejny sygnał przyjmowany dopiero na świecy zamkniętej po wyjściu poprzedniej.
    """
    trades_sorted = sorted(trades, key=lambda t: t["entry_time"])
    result = []
    last_exit = None
    for t in trades_sorted:
        et = pd.Timestamp(t["entry_time"])
        if last_exit is None or et >= last_exit:
            result.append(t)
            last_exit = pd.Timestamp(t["exit_time"])
    return result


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


# ---------------------------------------------------------------------------
# Raport porownanie_rr.md
# ---------------------------------------------------------------------------
def rr_label(tp_rr: float) -> str:
    return "RR 1:2 (TP = 2.0 x SL)" if tp_rr == 2.0 else "RR 1:1.5 (TP = 1.5 x SL)"


def build_rr_section(lines: list[str], all_trades: list[dict], tp_rr: float, instrument_infos: list[dict]) -> None:
    lines.append(f"## {rr_label(tp_rr)}")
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
            label = "LONG" if direction == "long" else "SHORT"
            fmt_block(label, sg, lines)
        lines.append("")

    overall_block("Ogolnie (wszystkie instrumenty)", all_trades)
    overall_block("Polowa I: 2017-2021", h1)
    overall_block("Polowa II: 2022-2026", h2)

def build_per_instrument_table(lines: list[str], per_instrument: dict) -> None:
    lines.append("## Wyniki per instrument (obie RR)")
    lines.append("")
    lines.append("| Instrument | Grupa | Zakres dat | Transakcje RR2 | WR RR2 % | R netto RR2 | Transakcje RR1.5 | WR RR1.5 % | R netto RR1.5 |")
    lines.append("|---|---|---|---:|---:|---:|---:|---:|---:|")
    for name, ticker, group, sw_long, sw_short, is_pln in INSTRUMENTS:
        d = per_instrument.get(name, {})
        if d.get("candles", 0) < 100:
            lines.append(f"| {name} | {group} | brak/niewystarczajace dane | - | - | - | - | - | - |")
            continue
        r2 = d.get("rr20", {})
        r15 = d.get("rr15", {})
        lines.append(f"| {name} | {group} | {d.get('range','?')} | {r2.get('n',0)} | {r2.get('wr',0)*100:.1f} | {r2.get('mean_n',0.0):+.2f} | {r15.get('n',0)} | {r15.get('wr',0)*100:.1f} | {r15.get('mean_n',0.0):+.2f} |")
    lines.append("")

def build_sample_trades_section(lines: list[str], all_trades: list[dict]) -> None:
    """Wypisuje 3 transakcje LONG i 3 SHORT z datami, cenami, dniami, kosztem R i R netto."""
    lines.append("## Przykladowe transakcje (RR 1:2, pierwsze 3 LONG i 3 SHORT)")
    lines.append("")

    longs = [t for t in all_trades if t["type"] == "long"][:3]
    shorts = [t for t in all_trades if t["type"] == "short"][:3]

    lines.append("### LONG")
    lines.append("| Instrument | Wejscie | Wyjscie | Dni | Koszt R | R brutto | R netto | Wynik |")
    lines.append("|---|---|---|---:|---:|---:|---:|---|")
    for t in longs:
        et = pd.Timestamp(t["entry_time"]).strftime("%Y-%m-%d")
        xt = pd.Timestamp(t["exit_time"]).strftime("%Y-%m-%d")
        lines.append(
            f"| {t['symbol']} | {et} | {xt} | {t['days']} | {t['cost_R']:+.3f} | {t['R_gross']:+.2f} | {t['r_net']:+.2f} | {t['result']} |"
        )
    lines.append("")

    lines.append("### SHORT")
    lines.append("| Instrument | Wejscie | Wyjscie | Dni | Koszt R | R brutto | R netto | Wynik |")
    lines.append("|---|---|---|---:|---:|---:|---:|---|")
    for t in shorts:
        et = pd.Timestamp(t["entry_time"]).strftime("%Y-%m-%d")
        xt = pd.Timestamp(t["exit_time"]).strftime("%Y-%m-%d")
        lines.append(
            f"| {t['symbol']} | {et} | {xt} | {t['days']} | {t['cost_R']:+.3f} | {t['R_gross']:+.2f} | {t['r_net']:+.2f} | {t['result']} |"
        )
    lines.append("")


def build_conclusion(lines: list[str], stats_r2: dict, stats_r15: dict) -> None:
    lines.append("## Kryterium: czy RR 1.5 jest lepsze od RR 2.0?")
    lines.append("")
    lines.append("Kryterium ustalone z góry: RR 1.5 jest lepsze tylko, jesli w OBU polowach (2017-2021 i 2022-2026)")
    lines.append("ma srednia R netto > 0 oraz wyksza niz RR 2.0.")
    lines.append("")

    s2_1 = stats_r2.get("h1")
    s2_2 = stats_r2.get("h2")
    s15_1 = stats_r15.get("h1")
    s15_2 = stats_r15.get("h2")

    if s2_1 and s2_2 and s15_1 and s15_2:
        lines.append(f"- Polowa I (2017-2021): RR 1:2 R netto = {s2_1['mean_n']:+.2f}, RR 1.5 R netto = {s15_1['mean_n']:+.2f}")
        lines.append(f"- Polowa II (2022-2026): RR 1:2 R netto = {s2_2['mean_n']:+.2f}, RR 1.5 R netto = {s15_2['mean_n']:+.2f}")
        cond1 = s15_1['mean_n'] > 0 and s15_1['mean_n'] > s2_1['mean_n']
        cond2 = s15_2['mean_n'] > 0 and s15_2['mean_n'] > s2_2['mean_n']
        lines.append(f"- Warunek polowa I: R netto RR1.5 > 0 i > RR2: {'TAK' if cond1 else 'NIE'}")
        lines.append(f"- Warunek polowa II: R netto RR1.5 > 0 i > RR2: {'TAK' if cond2 else 'NIE'}")
        if cond1 and cond2:
            lines.append("=> **Kryterium SPELNIONE: RR 1.5 jest lepsze.**")
        else:
            lines.append("=> **Kryterium NIESPELNIONE: RR 1.5 nie jest lepsze od RR 1:2.**")
    else:
        lines.append("Brak wystarczajacych danych do oceny kryterium.")
    lines.append("")

    lines.append("## Zalozenia kosztowe")
    lines.append("- Spread w % ceny na transakcję: forex 0.01, indeksy i GOLD 0.02, reszta 0.10 (założenie).")
    lines.append("- Swap: dzisiejsze swapy XTB zastosowane do całej historii (stałe przez cały okres).")
    lines.append("- cost_pct = spread - swap × dni (ujemny swap zwiększa koszt, dodatni go zmniejsza).")
    lines.append("- cost_R = cost_pct / ryzyko w % ceny. R_po = R_brutto - cost_R.")
    lines.append("- Przewalutowanie (rachunek w PLN): R_netto = R_po - 0.005 × |R_po| dla instrumentów nie-PLN;")
    lines.append("  dla EURPLN i USDPLN R_netto = R_po. Opłata od wyniku, nie od wartości pozycji.")
    lines.append("")
    lines.append("Uwaga: to diagnostyka, nie optymalizacja. Nie dobierano parametrów ani nie typowano najlepszych instrumentów.")
    lines.append("Brak wysyłki do Firebase ani Telegrama.")

def main():
    tp_variants = [2.0, 1.5]
    all_trades_by_rr = {2.0: [], 1.5: []}
    per_instrument = {}

    for instr in INSTRUMENTS:
        name = instr[0]
        d = {"symbol": name}
        candles = 0
        date_range = "?"
        for tp_rr in tp_variants:
            trades, info = run_instrument_rr(instr, tp_rr)
            all_trades_by_rr[tp_rr].extend(trades)
            if tp_rr == 2.0:
                candles = info.get("candles", 0)
                date_range = info.get("range", "?")
            key = f"rr{int(tp_rr*10)}"
            d[key] = {
                "n": info.get("trades", 0),
                "candles": info.get("candles", 0),
                "range": info.get("range", "?"),
            }
            if trades:
                rg = np.array([t["R_gross"] for t in trades], dtype=float)
                wins = int((rg > 0).sum())
                rn = np.array([t["r_net"] for t in trades], dtype=float)
                d[key]["wr"] = wins / len(rg)
                d[key]["mean_n"] = float(rn.mean())
            else:
                d[key]["wr"] = 0.0
                d[key]["mean_n"] = 0.0
        d["candles"] = candles
        d["range"] = date_range
        per_instrument[name] = d

    lines = []
    lines.append("# Backtest D1 na 51 instrumentach: RR 1:2 kontra RR 1:1.5, koszty XTB")
    lines.append("")
    lines.append("Silnik sygnałów: `backend/strategy.py` (`find_all_signals`, bufor 0.1 x ATR, okno 5 swiec, filtr |EMA9-EMA107| > 0.1 x ATR(14)).")
    lines.append("Parametry: SL = 1.5 x ATR(14), EMA 9/107, SuperTrend 17/4, okno sygnału = 5 swiec.")
    lines.append("Dane: Yahoo Finance, period=10y, interval=1d, tylko zamkniete swiece.")
    lines.append("Wejscie: otwarcie nastepnej swiecy po swiecy sygnalu. SL i TP w jednej swiecy = SL.")
    lines.append("Luka za SL (otwarcie juz poza poziomem SL) = wyjscie po otwarciu.")
    lines.append("Wyniki w R (jednostka ryzyka = odleglosc wejscie -> SL).")
    lines.append("")
    lines.append(f"Liczba instrumentow: {N_INSTR}")
    lines.append("")

    for tp_rr in tp_variants:
        build_rr_section(lines, all_trades_by_rr[tp_rr], tp_rr, None)

    build_per_instrument_table(lines, per_instrument)

    build_sample_trades_section(lines, all_trades_by_rr[2.0])

    h1_r2, h2_r2 = split_halves(all_trades_by_rr[2.0])
    h1_r15, h2_r15 = split_halves(all_trades_by_rr[1.5])
    stats_r2 = {"h1": subset_stats(h1_r2), "h2": subset_stats(h2_r2)}
    stats_r15 = {"h1": subset_stats(h1_r15), "h2": subset_stats(h2_r15)}
    build_conclusion(lines, stats_r2, stats_r15)

    report = "\n".join(lines)
    out_path = OUT_DIR / "porownanie_rr.md"
    out_path.write_text(report, encoding="utf-8")
    print(f"\nRaport zapisany: {out_path}")


if __name__ == "__main__":
    main()

