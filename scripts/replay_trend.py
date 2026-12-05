# scripts/replay_trend.py — replay wariantów trendu na migawce (Faza 2g, pkt 4).
# Bez zapisu do output/, bez sieci. Kod dla dnia t widzi tylko świece zamknięte
# do t włącznie (brak lookahead).
#
# Warianty:
#   A: domyślny zigzag 2.0
#   B: A + use_break_override=True
#   C: robust (analyze_trend_robust, UNSTABLE -> BRAK)
#   D: EMA 50/200 (1D: close>EMA50>EMA200 -> UP, close<EMA50<EMA200 -> DOWN, inaczej RANGE)
#
# Część I: 1D samodzielnie (cała historia ~2 lata, 11 symboli)
# Część II: 1D+4H wg tabeli direction_v2 (tylok okres pokryty przez 4H, ok. 100-120 dni)
#
# Metryki: pokrycie, zmiany kierunku na 100 dni, dla h=5 i h=10: odsetek dni po
# stronie kierunku, średni zwrot w kierunku w jednostkach ATR(14) 1D z dnia t.
# Linia odniesienia: odsetek dni wzrostowych bez żadnego kierunku.
#
# Uwaga: próbka jest krótka — wynik ma charakter orientacyjny (porównanie
# wariantów, nie dowód skuteczności).
from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from analysis.trend import (  # noqa: E402
    analyze_trend,
    analyze_trend_robust,
    direction_v2,
)
from config import (  # noqa: E402
    SYMBOLS,
    TREND_MIN_BARS_1D,
    TREND_MIN_BARS_4H,
    TREND_MAX_AGE_DAYS_1D,
    TREND_MAX_AGE_HOURS_4H,
    TREND_ZIGZAG_ATR,
)

SNAPSHOT_ROOT = REPO / "data" / "snapshots"


def _latest_snapshot() -> Path:
    dirs = [d for d in SNAPSHOT_ROOT.iterdir() if d.is_dir()]
    if not dirs:
        raise SystemExit(f"Brak migawek w {SNAPSHOT_ROOT}")
    return max(dirs, key=lambda d: d.name)


def _load(snapshot_dir: Path, symbol: str, tf: str) -> pd.DataFrame | None:
    path = snapshot_dir / f"{symbol}_{tf}.csv"
    if not path.exists():
        return None
    df = pd.read_csv(path)
    df["datetime_utc"] = pd.to_datetime(df["datetime_utc"], utc=True)
    df = df.set_index("datetime_utc").sort_index()[["open", "high", "low", "close"]].astype(float)
    return df


def _ema(close: pd.Series, span: int) -> pd.Series:
    return close.ewm(span=span, adjust=False).mean()


def _atr14(df: pd.DataFrame) -> pd.Series:
    high, low, close = df["high"], df["low"], df["close"]
    tr = pd.concat([
        high - low,
        (high - close.shift()).abs(),
        (low - close.shift()).abs(),
    ], axis=1).max(axis=1)
    return tr.rolling(14).mean()


# ---------------------------------------------------------------------------
# Kierunek 1D samodzielnie (dla danego wariantu i dnia t)
# ---------------------------------------------------------------------------

def _direction_1d_variant_a(df_1d_upto_t: pd.DataFrame, symbol: str) -> str:
    """Wariant A: domyślny zigzag 2.0."""
    res = analyze_trend(df_1d_upto_t, symbol, "1D",
                        min_bars=TREND_MIN_BARS_1D,
                        max_age_hours=float(TREND_MAX_AGE_DAYS_1D * 24),
                        zz_atr_mult=TREND_ZIGZAG_ATR)
    if res["trend"] == "UP":
        return "LONG"
    if res["trend"] == "DOWN":
        return "SHORT"
    return "BRAK"


def _direction_1d_variant_b(df_1d_upto_t: pd.DataFrame, symbol: str) -> str:
    """Wariant B: A + use_break_override."""
    res = analyze_trend(df_1d_upto_t, symbol, "1D",
                        min_bars=TREND_MIN_BARS_1D,
                        max_age_hours=float(TREND_MAX_AGE_DAYS_1D * 24),
                        zz_atr_mult=TREND_ZIGZAG_ATR,
                        use_break_override=True)
    if res["trend"] == "UP":
        return "LONG"
    if res["trend"] == "DOWN":
        return "SHORT"
    return "BRAK"


def _direction_1d_variant_c(df_1d_upto_t: pd.DataFrame, symbol: str) -> str:
    """Wariant C: robust (UNSTABLE -> BRAK)."""
    res = analyze_trend_robust(df_1d_upto_t, symbol, "1D",
                               min_bars=TREND_MIN_BARS_1D,
                               max_age_hours=float(TREND_MAX_AGE_DAYS_1D * 24))
    if res["trend"] == "UP":
        return "LONG"
    if res["trend"] == "DOWN":
        return "SHORT"
    return "BRAK"


def _direction_1d_variant_d(df_1d_upto_t: pd.DataFrame, symbol: str) -> str:
    """Wariant D: EMA 50/200. UP gdy close>EMA50>EMA200, DOWN gdy close<EMA50<EMA200."""
    if len(df_1d_upto_t) < 200:
        return "BRAK"
    close = df_1d_upto_t["close"].iloc[-1]
    ema50 = _ema(df_1d_upto_t["close"], 50).iloc[-1]
    ema200 = _ema(df_1d_upto_t["close"], 200).iloc[-1]
    if pd.isna(ema50) or pd.isna(ema200):
        return "BRAK"
    if close > ema50 > ema200:
        return "LONG"
    if close < ema50 < ema200:
        return "SHORT"
    return "BRAK"


_VARIANTS_1D = {
    "A": _direction_1d_variant_a,
    "B": _direction_1d_variant_b,
    "C": _direction_1d_variant_c,
    "D": _direction_1d_variant_d,
}


# ---------------------------------------------------------------------------
# Kierunek 1D+4H (wg tabeli direction_v2)
# ---------------------------------------------------------------------------

def _direction_1d_4h_variant(df_1d_upto_t: pd.DataFrame, df_4h_upto_t: pd.DataFrame,
                             symbol: str, variant: str) -> str:
    """Kierunek 1D+4H wg direction_v2 dla danego wariantu."""
    if variant == "C":
        r1d = analyze_trend_robust(df_1d_upto_t, symbol, "1D",
                                   min_bars=TREND_MIN_BARS_1D,
                                   max_age_hours=float(TREND_MAX_AGE_DAYS_1D * 24))
        r4h = analyze_trend_robust(df_4h_upto_t, symbol, "4H",
                                   min_bars=TREND_MIN_BARS_4H,
                                   max_age_hours=float(TREND_MAX_AGE_HOURS_4H))
    elif variant == "B":
        r1d = analyze_trend(df_1d_upto_t, symbol, "1D",
                            min_bars=TREND_MIN_BARS_1D,
                            max_age_hours=float(TREND_MAX_AGE_DAYS_1D * 24),
                            zz_atr_mult=TREND_ZIGZAG_ATR,
                            use_break_override=True)
        r4h = analyze_trend(df_4h_upto_t, symbol, "4H",
                            min_bars=TREND_MIN_BARS_4H,
                            max_age_hours=float(TREND_MAX_AGE_HOURS_4H),
                            zz_atr_mult=TREND_ZIGZAG_ATR,
                            use_break_override=True)
    elif variant == "D":
        def ema_trend(df_upto_t, tf):
            if len(df_upto_t) < 200:
                return "UNKNOWN"
            close = df_upto_t["close"].iloc[-1]
            ema50 = _ema(df_upto_t["close"], 50).iloc[-1]
            ema200 = _ema(df_upto_t["close"], 200).iloc[-1]
            if pd.isna(ema50) or pd.isna(ema200):
                return "UNKNOWN"
            if close > ema50 > ema200:
                return "UP"
            if close < ema50 < ema200:
                return "DOWN"
            return "RANGE"
        t1d = ema_trend(df_1d_upto_t, "1D")
        t4h = ema_trend(df_4h_upto_t, "4H")
        d, _, _ = direction_v2(t1d, t4h, t1d != "UNKNOWN", t4h != "UNKNOWN")
        return d
    else:  # A
        r1d = analyze_trend(df_1d_upto_t, symbol, "1D",
                            min_bars=TREND_MIN_BARS_1D,
                            max_age_hours=float(TREND_MAX_AGE_DAYS_1D * 24),
                            zz_atr_mult=TREND_ZIGZAG_ATR)
        r4h = analyze_trend(df_4h_upto_t, symbol, "4H",
                            min_bars=TREND_MIN_BARS_4H,
                            max_age_hours=float(TREND_MAX_AGE_HOURS_4H),
                            zz_atr_mult=TREND_ZIGZAG_ATR)

    d, _, _ = direction_v2(r1d["trend"], r4h["trend"], r1d["data_ok"], r4h["data_ok"])
    return d


# ---------------------------------------------------------------------------
# Metryki
# ---------------------------------------------------------------------------

def _compute_metrics_1d(close_series: pd.Series, atr_series: pd.Series,
                        directions: list[str]) -> dict:
    """Oblicza metryki dla listy kierunków (1 per dzień, aligned z close_series)."""
    n = len(directions)
    n_dir = sum(1 for d in directions if d != "BRAK")
    coverage = n_dir / n if n else 0.0

    changes = 0
    prev_dir = None
    for d in directions:
        if d != "BRAK" and prev_dir is not None and prev_dir != "BRAK" and d != prev_dir:
            changes += 1
        if d != "BRAK":
            prev_dir = d
    changes_per_100 = changes / n_dir * 100 if n_dir else 0.0

    horizon_metrics = {}
    for h in (5, 10):
        hits = 0
        total = 0
        ret_sum = 0.0
        ret_count = 0
        for i in range(n - h):
            d = directions[i]
            if d == "BRAK":
                continue
            entry = float(close_series.iloc[i])
            exit_ = float(close_series.iloc[i + h])
            atr = float(atr_series.iloc[i])
            if pd.isna(atr) or atr <= 0:
                continue
            total += 1
            if d == "LONG" and exit_ > entry:
                hits += 1
            elif d == "SHORT" and exit_ < entry:
                hits += 1
            if d == "LONG":
                ret_sum += (exit_ - entry) / atr
            else:
                ret_sum += (entry - exit_) / atr
            ret_count += 1
        hit_rate = hits / total if total else 0.0
        avg_ret = ret_sum / ret_count if ret_count else 0.0
        horizon_metrics[h] = {
            "hit_rate": hit_rate,
            "avg_return_atr": avg_ret,
            "n": total,
        }

    base_up = 0
    base_total = 0
    for i in range(n - 1):
        if float(close_series.iloc[i + 1]) > float(close_series.iloc[i]):
            base_up += 1
        base_total += 1
    base_rate = base_up / base_total if base_total else 0.0

    return {
        "n": n,
        "n_dir": n_dir,
        "coverage": coverage,
        "changes_per_100": changes_per_100,
        "horizons": horizon_metrics,
        "base_up_rate": base_rate,
    }


def _run_part1(snapshot_dir: Path) -> dict:
    """Część I: 1D samodzielnie, cała historia."""
    results: dict[str, dict] = {v: {} for v in _VARIANTS_1D}

    for symbol in sorted(SYMBOLS):
        df_1d = _load(snapshot_dir, symbol, "1D")
        if df_1d is None or len(df_1d) < TREND_MIN_BARS_1D:
            continue
        close = df_1d["close"]
        atr = _atr14(df_1d)

        for variant, fn in _VARIANTS_1D.items():
            directions: list[str] = []
            for i in range(len(df_1d)):
                df_upto = df_1d.iloc[:i + 1]
                d = fn(df_upto, symbol)
                directions.append(d)
            metrics = _compute_metrics_1d(close, atr, directions)
            results[variant][symbol] = metrics

    return results


def _run_part2(snapshot_dir: Path) -> dict:
    """Część II: 1D+4H, tylko okres pokryty przez 4H."""
    results: dict[str, dict] = {v: {} for v in ("A", "B", "C", "D")}

    for symbol in sorted(SYMBOLS):
        df_1d = _load(snapshot_dir, symbol, "1D")
        df_4h = _load(snapshot_dir, symbol, "4H")
        if df_1d is None or df_4h is None:
            continue
        if len(df_1d) < TREND_MIN_BARS_1D or len(df_4h) < TREND_MIN_BARS_4H:
            continue

        close = df_1d["close"]
        atr = _atr14(df_1d)

        for variant in ("A", "B", "C", "D"):
            directions: list[str] = []
            for i in range(len(df_1d)):
                t1d = df_1d.index[i]
                df_1d_upto = df_1d.iloc[:i + 1]
                mask_4h = df_4h.index <= t1d
                if not mask_4h.any():
                    directions.append("BRAK")
                    continue
                df_4h_upto = df_4h.loc[mask_4h]
                if len(df_4h_upto) < TREND_MIN_BARS_4H:
                    directions.append("BRAK")
                    continue
                d = _direction_1d_4h_variant(df_1d_upto, df_4h_upto, symbol, variant)
                directions.append(d)
            metrics = _compute_metrics_1d(close, atr, directions)
            results[variant][symbol] = metrics

    return results


def _fmt(pct: float) -> str:
    return f"{pct * 100:5.1f}%"


def _print_part1_table(part1: dict) -> None:
    print("\n" + "=" * 110)
    print("CZĘŚĆ I — 1D samodzielnie (cała historia ~2 lata, 11 symboli)")
    print("=" * 110)
    print(
        f"{'Symbol':7} | {'Wariant':7} | {'Pokrycie':9} | {'Zmian/100d':10} | "
        f"{'H5 traf':8} | {'H5 zwrot':9} | {'H10 traf':9} | {'H10 zwrot':10} | {'Baza wzrost':10}"
    )
    print("-" * 110)

    totals: dict[str, dict] = {v: {"n_dir": 0, "n": 0} for v in part1}
    for variant in ("A", "B", "C", "D"):
        if variant not in part1:
            continue
        for symbol in sorted(part1[variant]):
            m = part1[variant][symbol]
            h5 = m["horizons"][5]
            h10 = m["horizons"][10]
            print(
                f"{symbol:7} | {variant:7} | {_fmt(m['coverage'])} | "
                f"{m['changes_per_100']:9.1f} | {_fmt(h5['hit_rate'])} | "
                f"{h5['avg_return_atr']:8.2f} | {_fmt(h10['hit_rate'])} | "
                f"{h10['avg_return_atr']:9.2f} | {_fmt(m['base_up_rate'])}"
            )
            totals[variant]["n_dir"] += m["n_dir"]
            totals[variant]["n"] += m["n"]

    print("-" * 110)
    for variant in ("A", "B", "C", "D"):
        if variant not in part1:
            continue
        t = totals[variant]
        cov = t["n_dir"] / t["n"] if t["n"] else 0
        print(f"{'RAZEM':7} | {variant:7} | {_fmt(cov)} | {'—':9} | {'—':8} | {'—':9} | {'—':9} | {'—':10} | {'—':10}")
    print()
    print("Uwaga: próbka jest krótka — wynik ma charakter orientacyjny "
          "(porównanie wariantów, nie dowód skuteczności).")


def _print_part2_table(part2: dict) -> None:
    print("\n" + "=" * 110)
    print("CZĘŚĆ II — 1D+4H wg tabeli direction_v2 (tylko okres pokryty przez 4H)")
    print("=" * 110)
    print(
        f"{'Symbol':7} | {'Wariant':7} | {'Pokrycie':9} | {'Zmian/100d':10} | "
        f"{'H5 traf':8} | {'H5 zwrot':9} | {'H10 traf':9} | {'H10 zwrot':10} | {'Baza wzrost':10}"
    )
    print("-" * 110)

    for variant in ("A", "B", "C", "D"):
        if variant not in part2:
            continue
        for symbol in sorted(part2[variant]):
            m = part2[variant][symbol]
            h5 = m["horizons"][5]
            h10 = m["horizons"][10]
            print(
                f"{symbol:7} | {variant:7} | {_fmt(m['coverage'])} | "
                f"{m['changes_per_100']:9.1f} | {_fmt(h5['hit_rate'])} | "
                f"{h5['avg_return_atr']:8.2f} | {_fmt(h10['hit_rate'])} | "
                f"{h10['avg_return_atr']:9.2f} | {_fmt(m['base_up_rate'])}"
            )
        print("-" * 110)
    print()
    print("Uwaga: próbka jest krótka (ok. 100-120 dni) — wynik ma charakter "
          "orientacyjny (porównanie wariantów, nie dowód skuteczności).")


def main() -> None:
    snapshot_dir = _latest_snapshot()
    print(f"Migawka: {snapshot_dir.name}")

    print("\n--- Część I: 1D samodzielnie ---")
    part1 = _run_part1(snapshot_dir)
    _print_part1_table(part1)

    print("\n--- Część II: 1D+4H ---")
    part2 = _run_part2(snapshot_dir)
    _print_part2_table(part2)


if __name__ == "__main__":
    main()
