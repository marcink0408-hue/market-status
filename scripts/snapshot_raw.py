# scripts/snapshot_raw.py — migawka surowych ramek OHLC z data.fetcher.fetch_all
# (te same ramki co produkcja, po drop_incomplete_bar). Zapis wyłącznie do
# data/snapshots/<YYYY-MM-DD>/<symbol>_<1H|4H|1D>.csv — nigdy do output/.
# Uruchamia użytkownik lokalnie; skrypt sam nie uruchamia yfinance w tym środowisku.
from __future__ import annotations

import argparse
import sys
import time
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeout
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

import pandas as pd  # noqa: E402

from data.fetcher import fetch_all  # noqa: E402
from config import SYMBOLS  # noqa: E402

SYMBOL_TIMEOUT_S = 60


def _save_tf(df: pd.DataFrame, path: Path) -> tuple[int, str, str]:
    if df is None or df.empty:
        return 0, "", ""
    df = df.copy()
    if df.index.tzinfo is None:
        df.index = df.index.tz_localize("UTC")
    else:
        df.index = df.index.tz_convert("UTC")
    df.index.name = "datetime_utc"
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=True)
    n = len(df)
    first = str(df.index[0])
    last = str(df.index[-1])
    return n, first, last


def _snapshot_one(symbol: str, out_dir: Path) -> dict:
    t0 = time.perf_counter()
    row = {"symbol": symbol, "status": "ERROR", "elapsed_s": 0.0, "reason": "", "details": {}}
    try:
        data = fetch_all(symbol)
        if not data:
            row["reason"] = "Brak danych z fetch_all"
            return row
        for tf_key in ("1H", "4H", "Daily"):
            df = data.get(tf_key)
            label = {"1H": "1H", "4H": "4H", "Daily": "1D"}[tf_key]
            if df is None or df.empty:
                row["details"][label] = {"candles": 0, "first": "", "last": "", "saved": False}
                continue
            n, first, last = _save_tf(df, out_dir / f"{symbol}_{label}.csv")
            row["details"][label] = {"candles": n, "first": first, "last": last, "saved": n > 0}
        row["status"] = "OK"
    except FuturesTimeout:
        row["reason"] = f"Przekroczono limit {SYMBOL_TIMEOUT_S}s"
    except Exception as e:  # noqa: BLE001
        row["reason"] = f"BŁĄD: {e}"
    row["elapsed_s"] = round(time.perf_counter() - t0, 3)
    return row


def main() -> None:
    parser = argparse.ArgumentParser(description="Migawka surowych ramek OHLC (fetch_all, bez output/).")
    parser.add_argument("--symbol", help="Tylko jeden symbol (np. eurusd).")
    parser.add_argument("--timeout", type=int, default=SYMBOL_TIMEOUT_S, help="Limit sekund per symbol.")
    args = parser.parse_args()

    symbols = [args.symbol] if args.symbol else list(SYMBOLS.keys())
    date_dir = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    out_dir = REPO / "data" / "snapshots" / date_dir

    ex = ThreadPoolExecutor(max_workers=1)
    try:
        for symbol in symbols:
            fut = ex.submit(_snapshot_one, symbol, out_dir)
            try:
                row = fut.result(timeout=args.timeout)
            except FuturesTimeout:
                row = {"symbol": symbol, "status": "TIMEOUT", "elapsed_s": float(args.timeout),
                       "reason": f"Przekroczono limit {args.timeout}s", "details": {}}
            print(
                f"{symbol:8} | {row['status']:7} | {row.get('elapsed_s','?')}s | {row.get('reason','')}"
            )
            for label, d in row.get("details", {}).items():
                print(
                    f"    {label}: candles={d['candles']} first={d['first']} last={d['last']} saved={d['saved']}"
                )
    finally:
        ex.shutdown(wait=False)

    print(f"\nZapisano do: {out_dir}")


if __name__ == "__main__":
    main()