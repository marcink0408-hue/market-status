#!/usr/bin/env python3
# lite/run.py
# pylint: disable=import-error
"""Runner dzienny sygnałów swing D1 (krok B3).

Dla kazdego symbolu laduje D1 ze snapshotu, ocenia sygnal (lite.swing.evaluate),
zapisuje karte do lite_out/swing.json (atomowo, gitignored) oraz opcjonalnie
aktualizuje rejestr sygnalow (lite.registry) gdy podano --update-registry.

Domyślnie dry run — brak zapisu rejestru.

Argumenty:
  --snapshot <katalog>  katalog ze snapshotem CSV (domyslnie lite/fixtures/<najnowsza data>)
  --symbol              opcjonalnie tylko jeden symbol (np. w20)
  --update-registry     wlacz aktualizację rejestru state/signals_history.json
  --state-dir           katalog rejestru (domyslnie state/)
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pandas as pd  # noqa: E402

from lite.config import (  # noqa: E402
    FX_SYMBOLS,
    JPY_SYMBOLS,
    OUTPUT_DIR_NAME,
    SWING_OUTPUT_FILE_NAME,
    SYMBOLS,
)
from lite.data import load_candles  # noqa: E402
from lite.registry import SignalRegistry  # noqa: E402
from lite.swing import (  # noqa: E402
    BRAK,
    LONG,
    SHORT,
    STATUS_NO_DIRECTION,
    STATUS_OBSERVE,
    STATUS_PREPARATION,
    STATUS_SIGNAL,
    UNKNOWN,
    evaluate,
)

FIXTURES_DIR = ROOT / "lite" / "fixtures"

HEADER = (
    f"{'symbol':<7} | {'cena':>10} | {'trend D1':<8} | {'W1':<6} "
    f"| {'kierunek':<8} | {'status':<16} | {'powód / poziomy'}"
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


def _iso(ts) -> str | None:
    if ts is None or pd.isna(ts):
        return None
    ts = pd.Timestamp(ts)
    if ts.tzinfo is None:
        ts = ts.tz_localize("UTC")
    return ts.tz_convert("UTC").isoformat()


def _status_label(status: str) -> str:
    return {
        STATUS_NO_DIRECTION: "BRAK KIERUNKU",
        STATUS_OBSERVE: "OBSERWUJ",
        STATUS_PREPARATION: "PRZYGOTOWANIE",
        STATUS_SIGNAL: "SYGNAŁ",
    }.get(status, status)


def process_symbol(
    symbol: str,
    *,
    snapshot_dir: str | Path | None = None,
    now: pd.Timestamp | None = None,
) -> dict:
    """Ocena sygnału swing dla jednego symbolu (brak lookahead)."""
    result: dict = {
        "symbol": symbol,
        "cena": None,
        "data": None,
        "atr": None,
        "trend_d1": UNKNOWN,
        "trend_w1": UNKNOWN,
        "direction": BRAK,
        "status": STATUS_NO_DIRECTION,
        "reason": "",
        "watch_zone": None,
        "signal": None,
        "management": None,
        "correlation_group": None,
    }
    try:
        df_1d = load_candles(symbol, "1D", snapshot_dir=snapshot_dir)
    except Exception as exc:  # błąd jednego symbolu nie przerywa reszty
        result["reason"] = f"Błąd ładowania danych: {exc}"
        return result

    swing = evaluate(symbol, df_1d)
    result.update(
        cena=swing.get("price"),
        data=_iso(swing.get("date")) if swing.get("date") else None,
        atr=swing.get("atr"),
        trend_d1=swing.get("trend_d1"),
        trend_w1=swing.get("trend_w1"),
        direction=swing.get("direction"),
        status=swing.get("status"),
        reason=swing.get("reason"),
        watch_zone=swing.get("watch_zone"),
        signal=swing.get("signal"),
        management=swing.get("management"),
        correlation_group=swing.get("correlation_group"),
    )
    return result


def run(
    symbols: list[str],
    *,
    snapshot_dir: str | Path | None = None,
    now: pd.Timestamp | None = None,
) -> list[dict]:
    results = []
    for symbol in symbols:
        results.append(process_symbol(symbol, snapshot_dir=snapshot_dir, now=now))
    return results


def write_swing_json(
    results: list[dict],
    instruments_status: list[dict] | None = None,
    output_dir: str | Path = OUTPUT_DIR_NAME,
) -> Path:
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_dir / SWING_OUTPUT_FILE_NAME
    tmp_file = out_dir / f"{SWING_OUTPUT_FILE_NAME}.tmp"
    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "instruments_status": instruments_status or [],
        "results": results,
    }
    tmp_file.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    os.replace(tmp_file, out_file)
    return out_file


def _signal_str(entry: dict) -> str:
    sig = entry.get("signal")
    if not sig:
        return ""
    return (
        f"entry={sig['entry']} SL={sig['stop']} TP={sig['target']} RR={sig['rr']}"
    )


def print_table(results: list[dict]) -> None:
    print(HEADER)
    print("-" * len(HEADER))
    for entry in results:
        wz = entry.get("watch_zone") or {}
        wz_str = ""
        if wz:
            wz_str = f"strefa {wz.get('low','-')}-{wz.get('high','-')} ({wz.get('tf','')}, d={wz.get('dist_atr','-')} ATR)"
        sig_str = _signal_str(entry)
        reason = entry.get("reason", "")
        detail = sig_str or wz_str or reason
        print(
            f"{entry['symbol']:<7} | "
            f"{str(entry['cena']):>10} | "
            f"{entry['trend_d1']:<8} | "
            f"{entry['trend_w1']:<6} | "
            f"{entry['direction']:<8} | "
            f"{_status_label(entry['status']):<16} | "
            f"{detail}"
        )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Runner dzienny sygnałów swing D1."
    )
    source = parser.add_mutually_exclusive_group(required=False)
    source.add_argument(
        "--snapshot",
        help="katalog ze snapshotem CSV (domyślnie lite/fixtures/<najnowsza data>)",
    )
    parser.add_argument("--symbol", help="opcjonalnie tylko jeden symbol")
    parser.add_argument(
        "--update-registry",
        action="store_true",
        help="włącz aktualizację rejestru state/signals_history.json",
    )
    parser.add_argument(
        "--state-dir", default="state", help="katalog rejestru (domyślnie state/)"
    )
    args = parser.parse_args(argv)

    snapshot_dir = args.snapshot or _default_snapshot_dir()
    if snapshot_dir is None:
        parser.error(
            "nie znaleziono domyślnego katalogu lite/fixtures/<data>; "
            "podaj --snapshot"
        )

    symbols = [args.symbol] if args.symbol else list(SYMBOLS)
    t0 = time.perf_counter()
    results = run(symbols, snapshot_dir=snapshot_dir)
    out_file = write_swing_json(results)

    registry = None
    if args.update_registry:
        registry = SignalRegistry(args.state_dir)
        now = pd.Timestamp.now(tz="UTC")
        for entry in results:
            if entry.get("signal") and entry.get("status") == STATUS_SIGNAL:
                df = load_candles(entry["symbol"], "1D", snapshot_dir=snapshot_dir)
                last_row = df.iloc[-1]
                row = {
                    "open": float(last_row["open"]),
                    "high": float(last_row["high"]),
                    "low": float(last_row["low"]),
                    "close": float(last_row["close"]),
                    "date": _iso(df.index[-1]),
                }
                atr = entry.get("atr") or 0.0
                registry.add_signal(entry["symbol"], entry, atr)
                registry.update_daily(entry["symbol"], row, atr)

    elapsed = time.perf_counter() - t0
    print_table(results)
    print(f"\nZapisano: {out_file} ({len(results)} symboli)")
    if registry is not None:
        print(f"Rejestr: {registry.path} ({len(registry.get_all())} rekordów)")
    print(f"Łączny czas: {elapsed:.3f} s dla {len(results)} symboli")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
