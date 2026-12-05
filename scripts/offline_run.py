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
from analysis.analyzer import (  # noqa: E402
    analyze_symbol,
    _merge_zones_4h_1d,
    evaluate_trigger_1h,
    calculate_sl,
    calculate_tp,
    calculate_rr,
    fallback_tp_from_levels,
    _atr_value,
)
from analysis.trend import analyze_trend, direction_v2  # noqa: E402
from analysis.sr_zones import compute_zones_for_symbol, validate_zones  # noqa: E402
from config import (  # noqa: E402
    SYMBOLS,
    TREND_ZIGZAG_ATR,
    TREND_MIN_BARS,
    TREND_MIN_BARS_1D,
    TREND_MIN_BARS_4H,
    TREND_MAX_AGE_DAYS_1D,
    TREND_MAX_AGE_HOURS_4H,
    INVALIDATION_BUFFER_ATR_MULT,
)

SYMBOL_TIMEOUT_S = 120
RESULT_PATH = REPO / "offline_result.json"
_SNAPSHOT_DIR: Path | None = None


def _load_ohlc() -> dict:
    path = REPO / "output" / "ohlc.json"
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _mock_fetch_all(symbol_key: str, snapshot_dir: Path | None = None) -> dict:
    """Zwraca dane OHLC (1H, 4H, 1D) jako dict tf -> DataFrame.

    Gdy podano snapshot_dir, wczytuje CSV z migawki:
      <snapshot_dir>/<symbol>_1H.csv, <symbol>_4H.csv, <symbol>_1D.csv
    W przeciwnym razie używa output/ohlc.json (dotychczasowe zachowanie).
    Brak połączeń sieciowych — wyłącznie zapisane świece.
    """
    if snapshot_dir is not None:
        data: dict[str, pd.DataFrame] = {}
        for file_tf, tf_name in (("1H", "1H"), ("4H", "4H"), ("1D", "Daily")):
            csv_path = snapshot_dir / f"{symbol_key}_{file_tf}.csv"
            if not csv_path.exists():
                continue
            df = pd.read_csv(csv_path)
            if "datetime_utc" in df.columns:
                df["datetime_utc"] = pd.to_datetime(df["datetime_utc"], utc=True)
                df = df.set_index("datetime_utc").sort_index()
            else:
                df["time"] = pd.to_datetime(df["time"], unit="s", utc=True)
                df = df.set_index("time").sort_index()
            df = df[["open", "high", "low", "close"]].astype(float)
            data[tf_name] = df
        return data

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


def _setup_mocks(skip_presentation: bool, snapshot_dir: Path | None = None) -> None:
    # Mock sieciowego fetch_all — dane wyłącznie z zapisanych świec.
    analyzer_mod.fetch_all = lambda sym: _mock_fetch_all(sym, snapshot_dir=snapshot_dir)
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


def _atr1d(df_daily: pd.DataFrame) -> float | None:
    return analyzer_mod._atr(df_daily) if df_daily is not None and len(df_daily) >= 15 else None


def _sr_zones_1d(df_daily: pd.DataFrame, symbol_key: str, current_price: float) -> list[dict]:
    if df_daily is None or df_daily.empty:
        return []
    atr_val = _atr1d(df_daily)
    sr_data = {"1D": {"df": df_daily, "current_price": current_price, "atr": atr_val}}
    all_zones = compute_zones_for_symbol(sr_data, symbol_key)
    return validate_zones(all_zones.get("1D", []))


def _levels_for_side(
    side: str,
    entry: float | None,
    sr_zones: list[dict],
    current_price: float | None,
    atr_1d: float | None,
) -> dict[str, float | None]:
    atr_for_levels = _atr_value(atr_1d) if atr_1d is not None else None
    buffer = (atr_for_levels * INVALIDATION_BUFFER_ATR_MULT) if atr_for_levels else None
    stop = calculate_sl(side, entry, sr_zones, current_price, buffer)
    tp = calculate_tp(side, entry, sr_zones)
    if tp is None:
        tp = fallback_tp_from_levels(side, entry, {})
    rr, _note = calculate_rr(side, entry, stop, tp)
    return {"entry": entry, "stop": stop, "target": tp, "rr": rr}


def _analyze_one_fast(symbol_key: str) -> dict:
    """Tryb --fast: dane → trend v2 (ZigZag) → strefy S/R (1D) → trigger 1H → poziomy.

    Pomija stare detektory (świece, candle_partial, harmoniki, klasyczne, renko)
    oraz stary make_decision / gotowość / cykl życia.
    """
    t0 = time.perf_counter()
    row: dict = {
        "symbol": symbol_key,
        "mode": "fast",
        "decision": None,
        "direction_v2": None,
        "conviction_v2": None,
        "trend_1d": None,
        "trend_4h": None,
        "bos_1d": None,
        "bos_4h": None,
        "pivot_count_1d": None,
        "pivot_count_4h": None,
        "trigger_confirmed_long": False,
        "trigger_level_long": None,
        "trigger_confirmed_short": False,
        "trigger_level_short": None,
        "entry_long": None, "stop_long": None, "target_long": None, "rr_long": None,
        "entry_short": None, "stop_short": None, "target_short": None, "rr_short": None,
        "current_price": None, "atr_1d": None,
        "elapsed_s": 0.0,
        "status": "OK",
        "reason": "",
    }
    try:
        data = _mock_fetch_all(symbol_key, snapshot_dir=_SNAPSHOT_DIR)
        if not data:
            source = str(_SNAPSHOT_DIR) if _SNAPSHOT_DIR else "output/ohlc.json"
            return {**row, "status": "ERROR", "reason": f"Brak danych w {source}",
                    "elapsed_s": round(time.perf_counter() - t0, 3)}

        df_1h = data.get("1H")
        df_4h = data.get("4H")
        df_1d = data.get("Daily")

        current_price = None
        if df_4h is not None and not df_4h.empty:
            current_price = float(df_4h["close"].iloc[-1])
        elif df_1d is not None and not df_1d.empty:
            current_price = float(df_1d["close"].iloc[-1])
        row["current_price"] = round(current_price, 4) if current_price else None

        atr_1d = _atr1d(df_1d)
        row["atr_1d"] = round(atr_1d, 6) if atr_1d else None

        # --- Trend v2 (ZigZag, bez lookahead) z bramką jakości danych ---
        res_1d = (
            analyze_trend(
                df_1d, symbol_key, "1D", atr=atr_1d, use_zigzag=True,
                min_bars=TREND_MIN_BARS_1D,
                max_age_hours=float(TREND_MAX_AGE_DAYS_1D * 24),
            )
            if df_1d is not None and len(df_1d) >= TREND_MIN_BARS_1D
            else None
        )
        res_4h = (
            analyze_trend(
                df_4h, symbol_key, "4H", use_zigzag=True,
                min_bars=TREND_MIN_BARS_4H,
                max_age_hours=float(TREND_MAX_AGE_HOURS_4H),
            )
            if df_4h is not None and len(df_4h) >= TREND_MIN_BARS_4H
            else None
        )

        trend_1d = res_1d["trend"] if res_1d else "UNKNOWN"
        trend_4h = res_4h["trend"] if res_4h else "UNKNOWN"
        row["trend_1d"] = trend_1d
        row["trend_4h"] = trend_4h
        row["bos_1d"] = bool(res_1d["bos"]) if res_1d else False
        row["bos_4h"] = bool(res_4h["bos"]) if res_4h else False
        row["pivot_count_1d"] = res_1d["pivot_count"] if res_1d else 0
        row["pivot_count_4h"] = res_4h["pivot_count"] if res_4h else 0

        ok_1d = trend_1d != "UNKNOWN"
        ok_4h = trend_4h != "UNKNOWN"
        direction, conviction, reason = direction_v2(trend_1d, trend_4h, ok_1d, ok_4h)
        row["direction_v2"] = direction
        row["conviction_v2"] = conviction
        row["decision"] = direction  # w trybie fast direction_v2 zastępuje stary decision
        row["reason"] = reason

        # --- Strefy S/R wyłącznie z 1D (ETAP B2) + wyzwalacz 1H ---
        sr_zones_1d = _sr_zones_1d(df_1d, symbol_key, current_price or 0.0)
        sr_zones_trigger = _merge_zones_4h_1d(sr_zones_1d, sr_zones_1d)

        t_conf_long, t_level_long = evaluate_trigger_1h(df_1h, sr_zones_trigger, atr_1d, "LONG") if df_1h is not None else (False, None)
        t_conf_short, t_level_short = evaluate_trigger_1h(df_1h, sr_zones_trigger, atr_1d, "SHORT") if df_1h is not None else (False, None)

        row["trigger_confirmed_long"] = bool(t_conf_long)
        row["trigger_level_long"] = round(t_level_long, 4) if t_level_long else None
        row["trigger_confirmed_short"] = bool(t_conf_short)
        row["trigger_level_short"] = round(t_level_short, 4) if t_level_short else None

        # --- Poziomy wejścia / SL / TP / RR z poziomów triggera (1D S/R) ---
        if t_conf_long and t_level_long is not None:
            lv = _levels_for_side("LONG", float(t_level_long), sr_zones_1d, current_price, atr_1d)
            row.update({f"{k}_long": v for k, v in lv.items()})
        if t_conf_short and t_level_short is not None:
            lv = _levels_for_side("SHORT", float(t_level_short), sr_zones_1d, current_price, atr_1d)
            row.update({f"{k}_short": v for k, v in lv.items()})

        return row
    except Exception as e:
        row["status"] = "ERROR"
        row["reason"] = f"BŁĄD: {e}"
        row["elapsed_s"] = round(time.perf_counter() - t0, 3)
        return row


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
    parser.add_argument(
        "--fast",
        action="store_true",
        help="Tryb szybki: pomija stare detektory (świece, candle_partial, harmoniki, klasyczne, renko) "
             "oraz stary make_decision; licz tylko dane, trend v2 (ZigZag), strefy S/R, trigger i poziomy.",
    )
    parser.add_argument(
        "--snapshot",
        metavar="KATALOG",
        help="Użyj CSV z migawki (data/snapshots/<data>/<symbol>_<TF>.csv) zamiast output/ohlc.json.",
    )
    args = parser.parse_args()

    # Przekieruj wszystkie zapisy do katalogu tymczasowego (nie ruszaj output/).
    tmp = Path(tempfile.mkdtemp(prefix="market-status-offline-"))
    sl.OUTPUT_DIR = tmp
    analyzer_mod.OUTPUT_DIR = tmp
    cp.OUTPUT = tmp
    cp.CLASSIC_PATH = tmp / cp.CLASSIC_OUTPUT_FILE
    cp.CLASSIC_STATE_PATH = tmp / cp.CLASSIC_STATE_FILE

    global _SNAPSHOT_DIR
    _SNAPSHOT_DIR = Path(args.snapshot) if args.snapshot else None
    _setup_mocks(args.skip_presentation, _SNAPSHOT_DIR)

    symbols = [args.symbol] if args.symbol else list(SYMBOLS)
    # Allow subset via env var for batch processing
    import os
    if os.environ.get("OFFLINE_SYMBOLS"):
        symbols = [s for s in symbols if s in os.environ["OFFLINE_SYMBOLS"].split(",")]
    rows: list[dict] = []

    fast_mode = bool(args.fast)
    print(f"Tryb: {'fast' if fast_mode else ('skip-presentation' if args.skip_presentation else 'pełny')} | symboli: {len(symbols)} | limit {SYMBOL_TIMEOUT_S}s/symbol")
    print("-" * 100)

    ex = ThreadPoolExecutor(max_workers=1)
    try:
        for key in symbols:
            if fast_mode:
                fut = ex.submit(_analyze_one_fast, key)
            else:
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
    if fast_mode:
        print(f"{'symbol':8} | {'direction_v2':13} | {'trend_1d':8} | {'trend_4h':8} | {'conviction':10} | trig_L/S | entry_L/S | reason")
        print("-" * 100)
        for r in rows:
            tl = r.get("trigger_level_long"); ts = r.get("trigger_level_short")
            el = r.get("entry_long"); es = r.get("entry_short")
            print(f"{r['symbol']:8} | {str(r.get('direction_v2')):13} | {str(r.get('trend_1d')):8} | "
                  f"{str(r.get('trend_4h')):8} | {str(r.get('conviction_v2')):10} | "
                  f"{int(r.get('trigger_confirmed_long') or False)}/{int(r.get('trigger_confirmed_short') or False)} | "
                  f"{'-' if el is None else el}/{'-' if es is None else es} | {r.get('reason','')}")
    else:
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