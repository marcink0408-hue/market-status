"""Backtest Donchian 20/10 na D1 i porównanie z obecnym setupem (RR 1:2).

Importuje listę instrumentów, swapy, spread, trade_costs i bootstrap z
backtest/diagnostyka_d1.py (bez kopiowania kodu).
Reguły ustalone z góry, bez optymalizacji, bez zmian w backend/, bez Firebase/Telegrama.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import yfinance as yf

# Import z diagnostyka_d1.py (ten sam katalog)
_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))
from diagnostyka_d1 import (  # noqa: E402
    INSTRUMENTS, N_INSTR, spread_pct_for, trade_costs, bootstrap_ci,
    run_instrument_rr, filter_non_overlapping, OUT_DIR,
    SL_ATR_MULT as _SL_ATR_MULT,
)

# ---------------------------------------------------------------------------
# Stale strategii Donchian 20/10 (ustalone z góry)
# ---------------------------------------------------------------------------
DONCHIAN_ENTRY = 20   # wejście: close > max High z poprzednich 20 (bez bieżącej)
DONCHIAN_EXIT = 10    # wyjście: close < min Low z poprzednich 10 (bez bieżącej)
ATR_PERIOD = 14
SL_ATR_MULT = 2.0     # stop początkowy = 2 x ATR(14) ze świecy sygnału
SWAP_MULTIPLIERS = [0.0, 1.0, 2.0]  # netto przy swapie 0, 1x, 2x

# ---------------------------------------------------------------------------
# ATR (Wildera, tak jak w backend/strategy.py)
# ---------------------------------------------------------------------------
def wilder_atr(df: pd.DataFrame, period: int = ATR_PERIOD) -> pd.Series:
    high = df["High"]
    low = df["Low"]
    close = df["Close"]
    prev_close = close.shift(1)
    tr = pd.concat(
        [high - low, (high - prev_close).abs(), (low - prev_close).abs()], axis=1
    ).max(axis=1)
    return tr.ewm(alpha=1.0 / period, adjust=False).mean()


def add_donchian_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Dodaje upper_20, lower_20, upper_10, lower_10, atr14 (przed bieżącą świecą)."""
    df = df.copy()
    high = df["High"]
    low = df["Low"]
    close = df["Close"]
    df["upper_20"] = high.rolling(DONCHIAN_ENTRY).max().shift(1)
    df["lower_20"] = low.rolling(DONCHIAN_ENTRY).min().shift(1)
    df["upper_10"] = high.rolling(DONCHIAN_EXIT).max().shift(1)
    df["lower_10"] = low.rolling(DONCHIAN_EXIT).min().shift(1)
    df["atr14"] = wilder_atr(df, ATR_PERIOD)
    return df.dropna().copy()


CUT = pd.Timestamp("2022-01-01", tz="UTC")


# ---------------------------------------------------------------------------
# Sygnały Donchian 20/10
# ---------------------------------------------------------------------------
def generate_signals(df: pd.DataFrame) -> list[dict]:
    """Zwraca listę sygnałów: index, direction, entry_idx, sl, risk, atr.

    LONG: close > upper_20. SHORT: close < lower_20.
    """
    signals = []
    for i in range(len(df)):
        close = float(df["Close"].iloc[i])
        up20 = float(df["upper_20"].iloc[i])
        lo20 = float(df["lower_20"].iloc[i])
        atr = float(df["atr14"].iloc[i])

        if pd.isna(up20) or pd.isna(lo20) or pd.isna(atr) or atr <= 0:
            continue

        direction = None
        if close > up20:
            direction = "LONG"
        elif close < lo20:
            direction = "SHORT"
        if direction is None:
            continue

        signals.append({"i": i, "direction": direction, "atr": atr})
    return signals


def simulate_donchian_trade(df: pd.DataFrame, sig: dict) -> dict | None:
    """Symuluje jedną transakcję Donchian.

    Wejście na otwarciu następnej świecy po sygnale.
    Stop = 2 x ATR(14) ze świecy sygnału (intraday, luka = wyjście po otwarciu).
    Wyjście Donchian na close < lower_10 / close > upper_10, realizacja na następnym otwarciu.
    Zwraca dict lub None (brak następnej świecy).
    """
    i_sig = sig["i"]
    direction = sig["direction"]
    atr = sig["atr"]

    entry_idx = i_sig + 1
    if entry_idx >= len(df):
        return None

    entry_time = df.index[entry_idx]
    entry = float(df["Open"].iloc[entry_idx])

    long = direction == "LONG"
    sl = entry - SL_ATR_MULT * atr if long else entry + SL_ATR_MULT * atr
    risk = abs(entry - sl)
    if risk <= 0:
        return None

    exit_price = None
    exit_time = None
    result = None

    for j in range(entry_idx, len(df)):
        row = df.iloc[j]
        o = float(row["Open"])
        h = float(row["High"])
        l = float(row["Low"])
        c = float(row["Close"])

        # 1) Stop intraday (działa w trakcie świecy)
        if long:
            if l <= sl:
                if o < sl:
                    exit_price, exit_time, result = o, df.index[j], "SL-gap"
                else:
                    exit_price, exit_time, result = sl, df.index[j], "SL"
                break
        else:
            if h >= sl:
                if o > sl:
                    exit_price, exit_time, result = o, df.index[j], "SL-gap"
                else:
                    exit_price, exit_time, result = sl, df.index[j], "SL"
                break

        # 2) Wyjście Donchian na zamknięciu, realizacja na następnym otwarciu
        lower10 = float(row["lower_10"])
        upper10 = float(row["upper_10"])
        exit_next = False
        if long and not pd.isna(lower10) and c < lower10:
            exit_next = True
        elif not long and not pd.isna(upper10) and c > upper10:
            exit_next = True

        if exit_next:
            if j + 1 < len(df):
                exit_price = float(df["Open"].iloc[j + 1])
                exit_time = df.index[j + 1]
            else:
                exit_price = c
                exit_time = df.index[j]
            result = "Donchian"
            break

    # Pozycja niezamknięta do końca danych → wyjście przy ostatnim zamknięciu
    if exit_price is None:
        exit_price = float(df["Close"].iloc[-1])
        exit_time = df.index[-1]
        result = "open"

    # R brutto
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
        "entry": entry,
        "exit": exit_price,
        "sl": sl,
    }


# ---------------------------------------------------------------------------
# Pobranie danych i wszystkie transakcje Donchian dla jednego instrumentu.
# Transakcje nie zawierają kosztów (zależą od swap_mult, liczona później).
# ---------------------------------------------------------------------------
def run_instrument_donchian(instr: dict) -> tuple[list[dict], dict]:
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

    dfi = add_donchian_columns(df)
    signals = generate_signals(dfi)

    trades = []
    for sig in signals:
        t = simulate_donchian_trade(dfi, sig)
        if t is None:
            continue
        t["group"] = group
        t["name"] = name
        t["symbol"] = name
        t["is_pln"] = is_pln
        # swap zależny od kierunku
        t["swap_long"] = sw_long
        t["swap_short"] = sw_short
        trades.append(t)

    # Max 1 otwarta pozycja na instrument
    trades = filter_non_overlapping(trades)

    # Asercja: entry_time >= exit_time poprzedniej transakcji
    for i in range(1, len(trades)):
        et = pd.Timestamp(trades[i]["entry_time"])
        pe = pd.Timestamp(trades[i - 1]["exit_time"])
        assert et >= pe, (
            f"Nakladanie pozycji Donchian: {trades[i]['symbol']} entry={et} "
            f"przed exit poprzedniej={pe}"
        )

    info = {"symbol": name, "candles": len(df),
            "range": f"{first_date} -> {last_date}",
            "group": group, "is_pln": is_pln, "signals": len(signals),
            "trades": len(trades)}
    print(f"  {name:8s} ({group:7s}) swiecy={info['candles']:5d} "
          f"{info['range']} sygnaly={info['signals']:3d} transakcje={info['trades']:3d}")
    return trades, info


# ---------------------------------------------------------------------------
# Statystyki podzbioru dla danego mnożnika swapu.
# ---------------------------------------------------------------------------
def subset_stats(trades: list[dict], swap_mult: float = 1.0) -> dict | None:
    if not trades:
        return None
    r_nets = []
    r_bruttos = []
    days_list = []
    for t in trades:
        # Uzyj wstępnie obliczonego r_net (z trade_costs w diagnostyka_d1) jesli dostepne,
        # w przeciwnym razie przelicz przez trade_costs (wlasne transakcje Donchian).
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
    median_n = float(np.median(rn))
    avg_cost_items = []
    for t in trades:
        if "cost_R" in t:
            avg_cost_items.append(t["cost_R"])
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
            avg_cost_items.append(trade_costs(t, swap_pct)["cost_R"])
    avg_cost = float(np.mean(avg_cost_items))
    avg_days = float(np.mean(days_list))

    # Udział 5% najlepszych transakcji w sumie R (brutto)
    if len(rg) > 0:
        k = max(1, int(np.ceil(0.05 * len(rg))))
        top_idx = np.argsort(rg)[::-1][:k]
        top5_share = float(rg[top_idx].sum() / rg.sum() * 100) if rg.sum() != 0 else float("nan")
    else:
        top5_share = float("nan")

    return {
        "n": int(len(rg)),
        "wr": wr,
        "pf": pf,
        "mean_g": mean_g, "ci_g": (lo_g, hi_g),
        "mean_n": mean_n, "ci_n": (lo_n, hi_n),
        "median_n": median_n,
        "avg_cost_R": avg_cost,
        "avg_days": avg_days,
        "top5_share": top5_share,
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
    lines.append(f"- sredni R netto (swap 1x) = {s['mean_n']:+.2f}  CI 95% = {ci_str(s['ci_n'])}")
    lines.append(f"- mediana R netto (swap 1x) = {s['median_n']:+.2f}")
    lines.append(f"- sredni koszt transakcji w R (swap 1x) = {s['avg_cost_R']:+.3f}")
    lines.append(f"- sredni czas trzymania = {s['avg_days']:.1f} dni")
    lines.append(f"- udzial 5% najlepszych w sumie R = {s['top5_share']:+.1f}%")
    lines.append("")


# ---------------------------------------------------------------------------
# Raport donchian.md
# ---------------------------------------------------------------------------
def build_donchian_section(lines: list[str], all_trades: list[dict], swap_mult: float) -> None:
    label = f"swap {swap_mult}x" if swap_mult != 1.0 else "swap 1x (biezace)"
    lines.append(f"## Donchian 20/10 — netto przy {label}")
    lines.append("")

    h1, h2 = split_halves(all_trades)

    def overall_block(title: str, trades_sub: list[dict]) -> None:
        lines.append(f"### {title}")
        s = subset_stats(trades_sub, swap_mult)
        fmt_block(f"Ogolnie ({label})", s, lines)

        lines.append("#### Po grupach aktywow")
        groups = {}
        for t in trades_sub:
            groups.setdefault(group_key(t), []).append(t)
        lines.append("| Grupa | n | WR % | PF | sredni R brutto | CI 95% brutto | sredni R netto | CI 95% netto | koszt R | sredni dni |")
        lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
        for g in sorted(groups):
            sg = subset_stats(groups[g], swap_mult)
            lines.append(f"| {g} | {sg['n']} | {sg['wr']*100:.1f} | {pf_str(sg['pf'])} | {sg['mean_g']:+.2f} | {ci_str(sg['ci_g'])} | {sg['mean_n']:+.2f} | {ci_str(sg['ci_n'])} | {sg['avg_cost_R']:+.3f} | {sg['avg_days']:.1f} |")
        lines.append("")

        lines.append("#### Po kierunku (LONG / SHORT)")
        for direction in ["long", "short"]:
            sub = [t for t in trades_sub if t["type"] == direction]
            sg = subset_stats(sub, swap_mult)
            label_d = "LONG" if direction == "long" else "SHORT"
            fmt_block(f"{label_d} ({label})", sg, lines)
        lines.append("")

    overall_block("Ogolnie (wszystkie instrumenty)", all_trades)
    overall_block("Polowa I: 2017-2021", h1)
    overall_block("Polowa II: 2022-2026", h2)

def build_swap_variants_section(lines: list[str], all_trades: list[dict]) -> None:
    lines.append("## Donchian 20/10 — R netto dla roznych swapow (ogolnie)")
    lines.append("")
    lines.append("| Swap | n | WR % | PF | sredni R netto | CI 95% netto | sredni koszt R | sredni dni |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|---:|")
    for sm in SWAP_MULTIPLIERS:
        s = subset_stats(all_trades, sm)
        label = f"{sm}x" if sm != 1.0 else "1x (bieżący)"
        lines.append(f"| {label} | {s['n']} | {s['wr']*100:.1f} | {pf_str(s['pf'])} | {s['mean_n']:+.2f} | {ci_str(s['ci_n'])} | {s['avg_cost_R']:+.3f} | {s['avg_days']:.1f} |")
    lines.append("")


def build_comparison_section(lines: list[str], donchian_trades: list[dict], current_trades: list[dict]) -> None:
    lines.append("## Porównanie z obecnym setupem (RR 1:2, EMA 9/107 + SuperTrend 17/4)")
    lines.append("")
    lines.append("Oba na tych samych danych (10y, D1), te same koszty (swap 1x).")
    lines.append("")

    h1_d, h2_d = split_halves(donchian_trades)
    h1_c, h2_c = split_halves(current_trades)

    def compare_block(title: str, d_sub: list[dict], c_sub: list[dict]) -> None:
        lines.append(f"### {title}")
        sd = subset_stats(d_sub, 1.0)
        sc = subset_stats(c_sub, 1.0)
        lines.append(f"- Donchian 20/10: n = {sd['n']}, WR = {sd['wr']*100:.1f}%, PF = {pf_str(sd['pf'])},")
        lines.append(f"  sredni R brutto = {sd['mean_g']:+.2f}, sredni R netto = {sd['mean_n']:+.2f}  CI = {ci_str(sd['ci_n'])}")
        lines.append(f"- Obecny (RR 1:2): n = {sc['n']}, WR = {sc['wr']*100:.1f}%, PF = {pf_str(sc['pf'])},")
        lines.append(f"  sredni R brutto = {sc['mean_g']:+.2f}, sredni R netto = {sc['mean_n']:+.2f}  CI = {ci_str(sc['ci_n'])}")
        diff = sd['mean_n'] - sc['mean_n']
        lines.append(f"- Roznica sredniej R netto (Donchian - obecny) = {diff:+.2f} R.")
        lines.append("")

    compare_block("Ogolnie (wszystkie instrumenty)", donchian_trades, current_trades)
    compare_block("Polowa I: 2017-2021", h1_d, h1_c)
    compare_block("Polowa II: 2022-2026", h2_d, h2_c)

def build_sample_trades_section(lines: list[str], all_trades: list[dict]) -> None:
    """Wypisuje 3 transakcje LONG i 3 SHORT z datami, cenami, dniami, kosztem R i R netto."""
    lines.append("## Przykladowe transakcje (Donchian 20/10, pierwsze 3 LONG i 3 SHORT)")
    lines.append("")

    longs = [t for t in all_trades if t["type"] == "long"][:3]
    shorts = [t for t in all_trades if t["type"] == "short"][:3]

    lines.append("### LONG")
    lines.append("| Instrument | Wejscie | Wyjscie | Dni | Koszt R | R brutto | R netto | Wynik |")
    lines.append("|---|---|---|---:|---:|---:|---:|---|")
    for t in longs:
        et = pd.Timestamp(t["entry_time"]).strftime("%Y-%m-%d")
        xt = pd.Timestamp(t["exit_time"]).strftime("%Y-%m-%d")
        r_net = t.get("r_net", t.get("r_net", 0.0))
        cost_R = t.get("cost_R", 0.0)
        lines.append(
            f"| {t['symbol']} | {et} | {xt} | {t['days']} | {cost_R:+.3f} | {t['R_gross']:+.2f} | {r_net:+.2f} | {t['result']} |"
        )
    lines.append("")

    lines.append("### SHORT")
    lines.append("| Instrument | Wejscie | Wyjscie | Dni | Koszt R | R brutto | R netto | Wynik |")
    lines.append("|---|---|---|---:|---:|---:|---:|---|")
    for t in shorts:
        et = pd.Timestamp(t["entry_time"]).strftime("%Y-%m-%d")
        xt = pd.Timestamp(t["exit_time"]).strftime("%Y-%m-%d")
        r_net = t.get("r_net", 0.0)
        cost_R = t.get("cost_R", 0.0)
        lines.append(
            f"| {t['symbol']} | {et} | {xt} | {t['days']} | {cost_R:+.3f} | {t['R_gross']:+.2f} | {r_net:+.2f} | {t['result']} |"
        )
    lines.append("")


def build_criterion(lines: list[str], donchian_trades: list[dict], current_trades: list[dict]) -> None:
    lines.append("## Kryterium: czy Donchian 20/10 jest lepszy od obecnego setupu?")
    lines.append("")
    lines.append("Kryterium ustalone z góry: Donchian przechodzi tylko, jeśli w OBU połowach (2017-2021 i 2022-2026)")
    lines.append("ma średnią R netto > 0 oraz wyższą niż obecny setup (RR 1:2).")
    lines.append("")

    h1_d, h2_d = split_halves(donchian_trades)
    h1_c, h2_c = split_halves(current_trades)

    s_d1 = subset_stats(h1_d, 1.0)
    s_d2 = subset_stats(h2_d, 1.0)
    s_c1 = subset_stats(h1_c, 1.0)
    s_c2 = subset_stats(h2_c, 1.0)

    if s_d1 and s_d2 and s_c1 and s_c2:
        lines.append(f"- Polowa I (2017-2021): Donchian R netto = {s_d1['mean_n']:+.2f}, obecny R netto = {s_c1['mean_n']:+.2f}")
        lines.append(f"- Polowa II (2022-2026): Donchian R netto = {s_d2['mean_n']:+.2f}, obecny R netto = {s_c2['mean_n']:+.2f}")

        cond1 = s_d1['mean_n'] > 0 and s_d1['mean_n'] > s_c1['mean_n']
        cond2 = s_d2['mean_n'] > 0 and s_d2['mean_n'] > s_c2['mean_n']
        lines.append(f"- Warunek polowa I: R netto > 0 i > obecny: {'TAK' if cond1 else 'NIE'}")
        lines.append(f"- Warunek polowa II: R netto > 0 i > obecny: {'TAK' if cond2 else 'NIE'}")
        if cond1 and cond2:
            lines.append("=> **Kryterium SPEŁNIONE: Donchian 20/10 jest lepszy od obecnego setupu.**")
        else:
            lines.append("=> **Kryterium NIE SPEŁNIONE: Donchian 20/10 nie jest lepszy od obecnego setupu.**")
    else:
        lines.append("Brak wystarczających danych do oceny kryterium.")
    lines.append("")


def build_conclusion_koszty(lines: list[str]) -> None:
    lines.append("## Założenia kosztowe")
    lines.append("- Spread w % ceny na transakcję: forex 0.01, indeksy i GOLD 0.02, reszta 0.10 (założenie).")
    lines.append("- Swap: dzisiejsze swapy XTB zastosowane do całej historii (stałe przez cały okres), warianty 0x, 1x, 2x.")
    lines.append("- cost_pct = spread - swap × dni (ujemny swap zwiększa koszt, dodatni go zmniejsza).")
    lines.append("- cost_R = cost_pct / ryzyko w % ceny. R_po = R_brutto - cost_R.")
    lines.append("- Przewalutowanie (rachunek w PLN): R_netto = R_po - 0.005 × |R_po| dla instrumentów nie-PLN;")
    lines.append("  dla EURPLN i USDPLN R_netto = R_po. Opłata od wyniku, nie od wartości pozycji.")
    lines.append("")
    lines.append("Uwaga: to diagnostyka, nie optymalizacja. Reguły Donchian 20/10 ustalone z góry, bez zmiany parametrów.")
    lines.append("Brak wysyłki do Firebase ani Telegrama.")


def main():
    all_donchian = []
    all_current = []
    instrument_infos = []

    for instr in INSTRUMENTS:
        name = instr[0]
        # Donchian
        d_trades, d_info = run_instrument_donchian(instr)
        all_donchian.extend(d_trades)
        # Obecny setup (RR 1:2) na tych samych danych
        c_trades, c_info = run_instrument_rr(instr, 2.0)
        _, _, sw_long, sw_short, _, is_pln = instr
        for t in c_trades:
            t["swap_long"] = sw_long
            t["swap_short"] = sw_short
            t["is_pln"] = is_pln
        all_current.extend(c_trades)
        instrument_infos.append(d_info)

    lines = []
    lines.append("# Backtest Donchian 20/10 na D1 — porównanie z obecnym setupem (RR 1:2)")
    lines.append("")
    lines.append(f"Liczba instrumentów: {N_INSTR}")
    lines.append("Dane: Yahoo Finance, period=10y, interval=1d, tylko zamknięte świece.")
    lines.append("Reguły: LONG gdy close > max High z poprzednich 20 świec; SHORT gdy close < min Low z poprzednich 20.")
    lines.append("Wejście na otwarciu następnej świecy. Stop = 2 × ATR(14) ze świecy sygnału (1R).")
    lines.append("Wyjście: LONG gdy close < min Low z poprzednich 10; SHORT gdy close > max High z poprzednich 10.")
    lines.append("Realizacja wyjścia na następnym otwarciu. Bez TP, bez filtrów. Jedna pozycja na instrument.")
    lines.append("Wyniki w R (1R = odległość wejście → stop).")
    lines.append("")

    # Donchian dla swapu 1x (główny)
    build_donchian_section(lines, all_donchian, 1.0)

    # Warianty swapu
    build_swap_variants_section(lines, all_donchian)

    # Porównanie z obecnym setupem
    build_comparison_section(lines, all_donchian, all_current)

    # Przykladowe transakcje
    build_sample_trades_section(lines, all_donchian)

    # Kryterium
    build_criterion(lines, all_donchian, all_current)

    # Założenia
    build_conclusion_koszty(lines)

    report = "\n".join(lines)
    out_path = OUT_DIR / "donchian.md"
    out_path.write_text(report, encoding="utf-8")
    print(f"\nRaport zapisany: {out_path}")


if __name__ == "__main__":
    main()

