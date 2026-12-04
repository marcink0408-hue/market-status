# scripts/offline_run.py — dry run analizy na zapisanych świecach (bez sieci, bez ruszania output/).
# Używa output/ohlc.json jako źródła OHLC (1H, 4H, 1D), mockuje fetch_all,
# zapisuje wyłącznie do katalogu tymczasowego.
from __future__ import annotations

import argparse
import json
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeout
from pathlib import Path

import pandas as pd

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

import analysis.analyzer as analyzer_mod  # noqa: E402
import analysis.setup_lifecycle as sl  # noqa: E402
import analysis.classic_patterns as cp  # noqa: E402
from analysis.analyzer import analyze_symbol  # noqa: E402
from config import SYMBOLS  # noqa: E402

SYMBOL_TIMEOUT_S = 120
RESULT_PATH = REPO / "offline_result.json"


def _load_ohlc() -> dict:
    path = REPO / "output" / "ohlc.json"
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _mock_fetch_all(symbol_key: str) -> dict:
    """Zwraca dane OHLC z output/ohlc.json (1H, 4H, 1D) jako dict tf -> DataFrame.

    Brak połączeń sieciowych — wyłącznie zapisane świece.
    """
    ohlc = _load_ohlc()
    sym = ohlc.get("symbols", {}).get(symbol_key)
    if not sym:
        return {}
    data: dict[str, pd.DataFrame] = {}
    for raw_tf, tf_name in (("1H", "1H"), ("4H", "4H"), ("1D", "Daily")):
        tf = (sym.get("timeframes") or {}).get(raw_tf)
        candles = (tf or {}).get("candles") or []
        if not candles:
            continue
        df = pd.DataFrame(candles)
        df["time"] = pd.to_datetime(df["time"], unit="s", utc=True)
        df = df.set_index("time").sort_index()
        df = df[["open", "high", "low", "close"]].astype(float)
        data[tf_name] = df
    return data


def _setup_mocks(skip_presentation: bool) -> None:
    # Mock sieciowego fetch_all — dane wyłącznie z zapisanych świec.
    analyzer_mod.fetch_all = _mock_fetch_all
    if skip_presentation:
        # Wyłącz moduły wyłącznie prezentacyjne w ścieżce decyzyjnej offline.
        analyzer_mod.build_chart_payload = lambda *a, **k: {}
        analyzer_mod.load_state = lambda: {"schema_version": 2, "symbols": {}}
        analyzer_mod.save_state = lambda *a, **k: None
        analyzer_mod.save_presentation = lambda *a, **k: None
        analyzer_mod.detect_for_symbol_tf = lambda *a, **k: []
        analyzer_mod.update_patterns_for_symbol_tf = lambda *a, **k: ([], {}, {})


def _empty_row(symbol_key: str, status: str, elapsed: float, reason: str = "") -> dict:
    return {
        "symbol": symbol_key,
        "decision": None,
        "direction_v2": None,
        "conviction_v2": None,
        "trend_1d": None,
        "trend_4h": None,
        "reason": reason,
        "elapsed_s": round(elapsed, 3),
        "status": status,
    }


def _analyze_one(symbol_key: str, skip_presentation: bool) -> dict:
    t0 = time.perf_counter()
    try:
        res = analyze_symbol(symbol_key)
        elapsed = time.perf_counter() - t0
        return {
            "symbol": symbol_key,
            "decision": res.get("decision"),
            "direction_v2": res.get("direction_v2"),
            "conviction_v2": res.get("conviction_v2"),
            "trend_1d": res.get("trend_1d"),
            "trend_4h": res.get("trend_4h"),
            "reason": res.get("direction_v2_reason"),
            "elapsed_s": round(elapsed, 3),
            "status": "OK",
        }
    except FuturesTimeout:
        elapsed = time.perf_counter() - t0
        return _empty_row(symbol_key, "TIMEOUT", elapsed, "Przekroczono limit czasu per symbol")
    except Exception as e:
        elapsed = time.perf_counter() - t0
        return _empty_row(symbol_key, "ERROR", elapsed, f"BŁĄD: {e}")


def _save_rows(rows: list[dict]) -> None:
    with open(RESULT_PATH, "w", encoding="utf-8") as f:
        json.dump(rows, f, ensure_ascii=False, indent=2)

def main() -> None:
    parser = argparse.ArgumentParser(description="Offline dry run analizy (bez sieci, bez output/).")
    parser.add_argument("--symbol", help="Analizuj tylko jeden symbol (np. eurusd).")
    parser.add_argument(
        "--skip-presentation",
        action="store_true",
        help="Pomiń moduły wyłącznie prezentacyjne (classic_patterns, chart_png, candle_partial).",
    )
    args = parser.parse_args()

    # Przekieruj wszystkie zapisy do katalogu tymczasowego (nie ruszaj output/).
    tmp = Path(tempfile.mkdtemp(prefix="market-status-offline-"))
    sl.OUTPUT_DIR = tmp
    analyzer_mod.OUTPUT_DIR = tmp
    cp.OUTPUT = tmp
    cp.CLASSIC_PATH = tmp / cp.CLASSIC_OUTPUT_FILE
    cp.CLASSIC_STATE_PATH = tmp / cp.CLASSIC_STATE_FILE

    _setup_mocks(args.skip_presentation)

    symbols = [args.symbol] if args.symbol else list(SYMBOLS)
    # Allow subset via env var for batch processing
    import os
    if os.environ.get("OFFLINE_SYMBOLS"):
        symbols = [s for s in symbols if s in os.environ["OFFLINE_SYMBOLS"].split(",")]
    rows: list[dict] = []

    print(f"Tryb: {'skip-presentation' if args.skip_presentation else 'pełny'} | symboli: {len(symbols)} | limit {SYMBOL_TIMEOUT_S}s/symbol")
    print("-" * 100)

    ex = ThreadPoolExecutor(max_workers=1)
    try:
        for key in symbols:
            fut = ex.submit(_analyze_one, key, args.skip_presentation)
            try:
                row = fut.result(timeout=SYMBOL_TIMEOUT_S)
            except FuturesTimeout:
                fut.cancel()
                row = _empty_row(key, "TIMEOUT", SYMBOL_TIMEOUT_S, "Przekroczono limit czasu per symbol")
            rows.append(row)
            _save_rows(rows)
            print(
                f"{key:8} | {row['status']:7} | {row.get('elapsed_s','?')}s | "
                f"decision={row.get('decision')} direction_v2={row.get('direction_v2')} | {row.get('reason','')}"
            )
    finally:
        ex.shutdown(wait=False)

    # Tabela podsumowująca
    print("\n" + "=" * 100)
    print(f"{'symbol':8} | {'decision':9} | {'direction_v2':13} | {'trend_1d':8} | {'trend_4h':8} | {'conviction':10} | reason")
    print("-" * 100)
    for r in rows:
        print(f"{r['symbol']:8} | {str(r['decision']):9} | {str(r['direction_v2']):13} | "
              f"{str(r['trend_1d']):8} | {str(r['trend_4h']):8} | {str(r['conviction_v2']):10} | {r.get('reason','')}")

    diffs = [r for r in rows if str(r.get("decision")) != str(r.get("direction_v2"))]
    print(f"\nRóżnice (stary decision != direction_v2): {len(diffs)} z {len(rows)} symboli")
    for r in diffs[:5]:
        print(f"  {r['symbol']}: decision={r['decision']} -> direction_v2={r['direction_v2']} "
              f"(1D={r['trend_1d']}, 4H={r['trend_4h']}) — {r.get('reason','')}")
    print(f"\nWynik zapisany do {RESULT_PATH}")


if __name__ == "__main__":
    main()