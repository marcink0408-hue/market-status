"""Diagnostyka backtestu D1 (EMA 9/107 + SuperTrend 17/4, okno 5 swiec).

Uzywa TEJ SAMEJ funkcji sygnalow co silnik (backend/strategy.py: find_all_signals)
i tych samych parametrow (SL_ATR_MULT=1.5, TP_RR=2.0, ST_FLIP_BUFFER_ATR=0.1,
SIGNAL_WINDOW=5, BODY_MULT=2.0, GAP_MULT=0.1). BEZ optymalizacji, bez zmian w
silniku, bez wysylania do Firebase/Telegrama.

Diagnostyka pobiera dane samodzielnie: period="10y", interval="1d" (silnik zostaje
przy swoim okresie z backend/config.py).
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
INSTRUMENTS = bcfg.INSTRUMENTS
SL_ATR_MULT = bcfg.SL_ATR_MULT
TP_RR = bcfg.TP_RR

# ---------------------------------------------------------------------------
# Slowniki kosztow (do edycji). Wartosci w % ceny.
# spread: koszt na transakcję (raz za otwarcie+zamkniecie w ramach jednej transakcji)
# swap: koszt za kazdy rozpoczeta dzien trzymania pozycji
# To zalozenia (nie koszty rzeczywiste brokera), opisane w raporcie.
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
# Bootstrap 95% CI sredniej R po miesiacach wejścia.
# Losuje ze zwracaniem cale miesiace; w kazdej probie licz srednia R ze
# WSZYSTKICH transakcji z wylosowanych miesiecy (nie srednia ze srednich).
# n_boot=10000, staly seed.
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

    # Obserwuj od swiecy wejścia (w tej samej swiecy moze trafic SL/TP).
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
        "spread_R": sp_pct / risk_pct if risk_pct > 0 else 0.0,
        "swap_R": (swap_pct * days) / risk_pct if risk_pct > 0 else 0.0,
        "group": sig.get("group", ""),
        "name": sig.get("name", ""),
        "symbol": sig.get("symbol", ""),
    }


def run_instrument(instr: dict) -> tuple[list[dict], dict]:
    provider = instr["provider_symbol"]
    symbol = instr["symbol"]
    try:
        ticker = yf.Ticker(provider)
        df = ticker.history(period="10y", interval="1d")
    except Exception as e:
        print(f"  [blad pobrania {symbol}: {e}]")
        return [], {"symbol": symbol, "candles": 0, "range": "brak danych", "trades": 0, "error": str(e)}

    if df is None or df.empty or len(df) < 100:
        print(f"  [pomijam {symbol}] brak danych ({0 if df is None else len(df)} swiec)")
        return [], {"symbol": symbol, "candles": int(len(df)) if df is not None else 0,
                    "range": "brak danych", "trades": 0}

    df = df[["Open", "High", "Low", "Close"]].dropna()
    df = df[~df.index.duplicated(keep="first")].sort_index()

    first_date = df.index.min().date()
    last_date = df.index.max().date()
    n_candles = len(df)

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

    print(f"  {symbol:8s} ({instr.get('group',''):7s}) swiecy={n_candles:5d} "
          f"{first_date} -> {last_date} sygnaly={len(signals):3d} transakcje={len(trades):3d}")
    info = {"symbol": symbol, "group": instr.get("group", ""), "candles": n_candles,
            "range": f"{first_date} -> {last_date}", "trades": len(trades)}
    return trades, info


# ---------------------------------------------------------------------------
# Statystyki per podzbior (ogolnie, grupa, kierunek, okres)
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
    mean_g, lo_g, hi_g = bootstrap_ci(rg.tolist(), dates)
    mean_n, lo_n, hi_n = bootstrap_ci(rn.tolist(), dates)
    avg_spread = float(np.mean([t["spread_R"] for t in trades]))
    avg_swap = float(np.mean([t["swap_R"] for t in trades]))
    avg_days = float(np.mean([t["days"] for t in trades]))
    return {
        "n": int(len(rg)),
        "wr": wr,
        "pf": pf,
        "mean_g": mean_g, "ci_g": (lo_g, hi_g),
        "mean_n": mean_n, "ci_n": (lo_n, hi_n),
        "avg_spread_R": avg_spread,
        "avg_swap_R": avg_swap,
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
    lines.append(f"- sredni koszt transakcji w R = {s['avg_spread_R']+s['avg_swap_R']:+.3f}  "
                 f"(spread {s['avg_spread_R']:+.3f} + swap {s['avg_swap_R']:+.3f})")
    lines.append(f"- sredni czas trzymania = {s['avg_days']:.1f} dni")
    lines.append("")


# ---------------------------------------------------------------------------
# Raport markdown
# ---------------------------------------------------------------------------
def build_report_head(all_trades: list[dict], instrument_infos: list[dict]) -> list[str]:
    lines = []
    lines.append("# Diagnostyka backtestu D1 – EMA 9/107 + SuperTrend 17/4 (okno 5 swiec)")
    lines.append("")
    lines.append("Silnik: `backend/strategy.py` (`find_all_signals`, bufor 0.1 x ATR, okno 5 swiec).")
    lines.append("Parametry niezmienione: SL = 1.5 x ATR(14), TP = 2 x SL (RR 1:2), EMA 9/107, SuperTrend 17/4.")
    lines.append("Instrumenty: z `backend/config.py` (11 symboli, D1, pobrane period=10y, interval=1d).")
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
    lines.append("  mean R brutto/netto = srednia R przed i po kosztach, CI 95% = bootstrap po miesiacach wejścia,")
    lines.append("  bootstrap: resamplowanie miesięcy ze zwracaniem, srednia ze WSZYSTKICH transakcji w miesiącach,")
    lines.append("  n_boot=10000, seed=42.")
    lines.append("")
    lines.append("## Dane pobrane na instrument (11 symboli)")
    lines.append("| Instrument | Grupa | Swiecy | Zakres dat | Transakcje |")
    lines.append("|---|---|---:|---|---:|")
    missing = []
    for info in instrument_infos:
        if info.get("candles", 0) < 100:
            missing.append(info["symbol"])
        lines.append(f"| {info['symbol']} | {info.get('group','')} | {info['candles']} | {info['range']} | {info['trades']} |")
    if missing:
        lines.append("")
        lines.append("**Uwaga – brakujace/niewystarczajace dane:** " + ", ".join(missing) + ".")
    else:
        lines.append("")
        lines.append("**Uwaga:** wszystkie 11 instrumentów ma dane — żaden nie brakuje. Wcześniejsze 10 wynikało zapewne z filtra okresu 5y / MIN_CANDLES=300 w `fetch_data` silnika; diagnostyka pobiera okres 10y bez tego filtra.")
    lines.append("")
    return lines, missing

def build_report_body(lines: list[str], all_trades: list[dict]) -> list[str]:
    if not all_trades:
        lines.append("Brak transakcji.")
        return lines

    h1, h2 = split_halves(all_trades)

    def overall_block(title: str, trades_sub: list[dict]) -> None:
        lines.append(f"## {title}")
        s = subset_stats(trades_sub)
        fmt_block("Ogolnie", s, lines)

        # Grupy
        lines.append("#### Po grupach aktywow")
        groups = {}
        for t in trades_sub:
            groups.setdefault(group_key(t), []).append(t)
        lines.append("| Grupa | n | WR % | PF | sredni R brutto | CI 95% brutto | sredni R netto | CI 95% netto | koszt R (spr+swap) | sredni dni |")
        lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
        for g in sorted(groups):
            sg = subset_stats(groups[g])
            lines.append(f"| {g} | {sg['n']} | {sg['wr']*100:.1f} | {pf_str(sg['pf'])} | {sg['mean_g']:+.2f} | {ci_str(sg['ci_g'])} | {sg['mean_n']:+.2f} | {ci_str(sg['ci_n'])} | {sg['avg_spread_R']+sg['avg_swap_R']:+.3f} | {sg['avg_days']:.1f} |")
        lines.append("")

        # Kierunek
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

    # Wnioski
    lines.append("## Wnioski z obu polow")
    s1 = subset_stats(h1)
    s2 = subset_stats(h2)
    if s1 and s2:
        dg = s1['mean_g'] - s2['mean_g']
        dwr = (s1['wr'] - s2['wr']) * 100
        dpf = None
        if s1['pf'] != float('inf') and s2['pf'] != float('inf'):
            dpf = s1['pf'] - s2['pf']
        lines.append(f"- Sredni R brutto: polowa I = {s1['mean_g']:+.2f}, polowa II = {s2['mean_g']:+.2f} (roznica {dg:+.2f} R).")
        lines.append(f"- Win rate: polowa I = {s1['wr']*100:.1f}%, polowa II = {s2['wr']*100:.1f}% (roznica {dwr:+.1f} pp).")
        if dpf is not None:
            lines.append(f"- Profit factor: polowa I = {pf_str(s1['pf'])}, polowa II = {pf_str(s2['pf'])} (roznica {dpf:+.2f}).")
        else:
            lines.append("- Profit factor: nieobliczalny w jednej z polow (brak strat).")
        lines.append(f"- Liczba transakcji: polowa I = {s1['n']}, polowa II = {s2['n']}.")
        lines.append("")
        lines.append("Interpretacja: wnioskujemy z powyzszych liczb; nie ma tu gotowych formułek.")
        lines.append("Różnice między polowami i cechy utrzymujące się sa oceniane na podstawie faktycznych wartosci.")
    else:
        lines.append("Za mało danych do wiarygodnego porównania obu polow.")
    lines.append("")
    lines.append("Uwaga: to diagnostyka, nie optymalizacja. Parametry i lista instrumentow nie zostaly zmienione.")
    lines.append("Brak wysyłki do Firebase ani Telegrama.")
    return lines


def main():
    all_trades = []
    instrument_infos = []
    for instr in INSTRUMENTS:
        try:
            trades, info = run_instrument(instr)
            all_trades.extend(trades)
            instrument_infos.append(info)
        except Exception as e:
            print(f"  [blad {instr['symbol']}: {e}]")
            instrument_infos.append({"symbol": instr["symbol"], "candles": 0,
                                     "range": "blad", "trades": 0, "group": instr.get("group","")})

    lines, missing = build_report_head(all_trades, instrument_infos)
    lines = build_report_body(lines, all_trades)
    report = "\n".join(lines)
    out_path = OUT_DIR / "diagnostyka.md"
    out_path.write_text(report, encoding="utf-8")
    print(f"\nRaport zapisany: {out_path}")


if __name__ == "__main__":
    main()

