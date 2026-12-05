#!/usr/bin/env python3
# lite/run.py
# pylint: disable=import-error
"""Lekki silnik trendu — uruchomienie dla wszystkich symboli (krok 1).

Dla kazdego symbolu zapisuje lite_out/lite.json (gitignored):
symbol, cena, data ostatniej swiecy, ATR 4H, trend_1d, trend_4h,
direction, conviction, reason, data_ok.

Argumenty:
  --snapshot <katalog>  ladowanie z katalogu snapshotu CSV
  --live                ladowanie na zywo przez data.fetcher.fetch_ohlc (wymaga sieci/yfinance)
  --symbol              opcjonalnie tylko jeden symbol (np. w20)

Blad jednego symbolu nie przerywa reszty. Zapis atomowy (.tmp + replace).
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pandas as pd  # noqa: E402

from lite.config import (  # noqa: E402
    FX_SYMBOLS,
    JPY_SYMBOLS,
    OUTPUT_DIR_NAME,
    OUTPUT_FILE_NAME,
    SYMBOLS,
)
from lite.data import assess_data_ok, load_candles  # noqa: E402
from lite.trend import (  # noqa: E402
    BRAK,
    DOWN,
    RANGE,
    UNKNOWN,
    UP,
    direction,
    trend_tf,
)
from lite.zones import compute_zones, zones_table_row  # noqa: E402

FIXTURES_DIR = ROOT / "lite" / "fixtures"

HEADER = (
    f"{'symbol':<7} | {'cena':>10} | {'kierunek':<7} "
    f"| {'najblizsze wsparcie (low-high, tf, t)':<28} "
    f"| {'najblizszy opor (low-high, tf, t)':<28} "
    f"| {'odleglosc ATR':>9} | {'in_zone':<7}"
)


def _round_price(symbol: str, price) -> float | None:
    """Zaokragla cene: FX 4 miejsca, JPY 3, reszta 2."""
    if price is None or (isinstance(price, float) and pd.isna(price)):
        return None
    sym = symbol.lower()
    if sym in JPY_SYMBOLS:
        return round(float(price), 3)
    if sym in FX_SYMBOLS:
        return round(float(price), 4)
    return round(float(price), 2)


def _default_snapshot_dir() -> Path | None:
    """Domyślny katalog snapshotu: lite/fixtures/<najnowsza data>."""
    if not FIXTURES_DIR.is_dir():
        return None
    dirs = [d for d in FIXTURES_DIR.iterdir() if d.is_dir()]
    if not dirs:
        return None
    return sorted(dirs, key=lambda p: p.name, reverse=True)[0]


def _build_entry(symbol: str) -> dict:
    return {
        "symbol": symbol,
        "cena": None,
        "data_ostatniej_swiecy": None,
        "atr_4h": None,
        "trend_1d": UNKNOWN,
        "trend_4h": UNKNOWN,
        "direction": BRAK,
        "conviction": "brak",
        "reason": "",
        "pullback": False,
        "data_ok": False,
    }


def _iso(ts) -> str | None:
    if ts is None or pd.isna(ts):
        return None
    ts = pd.Timestamp(ts)
    if ts.tzinfo is None:
        ts = ts.tz_localize("UTC")
    return ts.tz_convert("UTC").isoformat()


def process_symbol(
    symbol: str,
    *,
    snapshot_dir: str | Path | None = None,
    live: bool = False,
    now: pd.Timestamp | None = None,
) -> dict:
    """Przetwarza jeden symbol; zaden wyjatek nie wyplywa na zewnatrz."""
    entry = _build_entry(symbol)
    try:
        df_1d = load_candles(symbol, "1D", snapshot_dir=snapshot_dir, live=live)
        df_4h = load_candles(symbol, "4H", snapshot_dir=snapshot_dir, live=live)
    except Exception as exc:  # blad jednego symbolu nie przerywa reszty
        entry["reason"] = f"Blad ladowania danych: {exc}"
        return entry

    t1 = trend_tf(df_1d, "1D")
    t4 = trend_tf(df_4h, "4H")

    data_ok, info = assess_data_ok(df_1d, df_4h, now=now)

    direction_value, conviction, reason = direction(
        t1["trend"], t4["trend"], data_ok
    )

    last_4h = df_4h.index[-1] if len(df_4h) else None
    last_1d = df_1d.index[-1] if len(df_1d) else None
    last_ts = last_4h if last_4h is not None else last_1d

    raw_cena = float(t4["close"]) if t4["close"] is not None else t1["close"]
    # Pullback: 1D trendowy (UP/DOWN) a 4H w RANGE -> kierunek nadal BRAK.
    pullback = (t1["trend"] in (UP, DOWN)) and (t4["trend"] == RANGE)

    zones = compute_zones(df_1d, df_4h, raw_cena)

    entry.update(
        cena=_round_price(symbol, raw_cena),
        data_ostatniej_swiecy=_iso(last_ts),
        atr_4h=t4["atr"],
        trend_1d=t1["trend"],
        trend_4h=t4["trend"],
        direction=direction_value,
        conviction=conviction,
        reason=reason,
        pullback=bool(pullback),
        nearest_support=zones["nearest_support"],
        nearest_resistance=zones["nearest_resistance"],
        dist_support_atr=zones["dist_support_atr"],
        dist_resistance_atr=zones["dist_resistance_atr"],
        in_zone=bool(zones["in_zone"]),
        other_zones=zones["other_zones"],
        data_ok=bool(data_ok),
        _info=info,  # pomocnicze, nie ladowane do JSON domyslnie
    )
    return entry


def run(
    symbols: list[str],
    *,
    snapshot_dir: str | Path | None = None,
    live: bool = False,
    now: pd.Timestamp | None = None,
) -> list[dict]:
    results = []
    for symbol in symbols:
        results.append(
            process_symbol(
                symbol, snapshot_dir=snapshot_dir, live=live, now=now
            )
        )
    return results


def write_json(results: list[dict], output_dir: str | Path = OUTPUT_DIR_NAME) -> Path:
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_dir / OUTPUT_FILE_NAME
    tmp_file = out_dir / f"{OUTPUT_FILE_NAME}.tmp"

    payload = [
        {k: v for k, v in entry.items() if k != "_info"} for entry in results
    ]
    tmp_file.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    os.replace(tmp_file, out_file)
    return out_file


def print_table(results: list[dict]) -> None:
    print(HEADER)
    print("-" * len(HEADER))
    for entry in results:
        zrow = zones_table_row(
            entry["symbol"],
            entry["cena"] if entry["cena"] is not None else 0.0,
            entry["direction"],
            {
                "nearest_support": entry.get("nearest_support"),
                "nearest_resistance": entry.get("nearest_resistance"),
                "dist_support_atr": entry.get("dist_support_atr"),
                "dist_resistance_atr": entry.get("dist_resistance_atr"),
                "in_zone": entry.get("in_zone", False),
            },
        )
        dist = zrow["dist_atr"]
        dist_str = f"{dist:.4f}" if isinstance(dist, (int, float)) else "-"
        print(
            f"{entry['symbol']:<7} | "
            f"{str(entry['cena']):>10} | "
            f"{entry['direction']:<7} | "
            f"{zrow['nearest_support']:<28} | "
            f"{zrow['nearest_resistance']:<28} | "
            f"{dist_str:>9} | "
            f"{str(zrow['in_zone']):<7}"
        )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Lekki silnik trendu: LONG/SHORT/BRAK z EMA50/EMA200 i ATR14."
    )
    source = parser.add_mutually_exclusive_group(required=False)
    source.add_argument("--snapshot", help="katalog ze snapshotem CSV (domyslnie lite/fixtures/<najnowsza data>)")
    source.add_argument("--live", action="store_true", help="dane na zywo przez data.fetcher.fetch_ohlc")
    parser.add_argument("--symbol", help="opcjonalnie tylko jeden symbol")
    args = parser.parse_args(argv)

    if args.live:
        snapshot_dir = None
    elif args.snapshot:
        snapshot_dir = args.snapshot
    else:
        snapshot_dir = _default_snapshot_dir()
        if snapshot_dir is None:
            parser.error(
                "nie znaleziono domyslnego katalogu lite/fixtures/<data>; "
                "podaj --snapshot lub --live"
            )

    symbols = [args.symbol] if args.symbol else list(SYMBOLS)
    t0 = time.perf_counter()
    results = run(
        symbols,
        snapshot_dir=snapshot_dir,
        live=args.live,
    )
    elapsed = time.perf_counter() - t0
    out_file = write_json(results)
    print_table(results)
    print(f"\nZapisano: {out_file} ({len(results)} symboli)")
    print(f"Łączny czas: {elapsed:.3f} s dla {len(results)} symboli")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
