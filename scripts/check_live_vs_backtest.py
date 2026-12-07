"""Jednorazowe porównanie sygnałów S3 na żywo (detect_live) z backtestem (generate_s3_signals)
dla gold na ostatnich 500 świecach z data_cache/.

Dla każdej zamkniętej świecy t (od indeksu 6 do końca wycinka) wywołuje:
  - detect_live("S3", df_do_t, cfg)   — symulacja detekcji na żywo na świecy t
  - generate_s3_signals(df_do_t)      — sygnały backtestowe

Porównuje: kierunek, poziom wejścia, datę sygnału.
Wypisuje liczbę zgodnych i niezgodnych. Przy niezgodności pokazuje przyczynę.
"""
from __future__ import annotations

import os
import sys

import pandas as pd

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO_ROOT)

from core.config import INSTRUMENTS
from core.indicators import add_indicators
from core.live_strategies import detect_live
from core.strategies import generate_s3_signals


def _date_str(ts) -> str:
    ts = pd.Timestamp(ts)
    if ts.tz is not None:
        ts = ts.tz_localize(None)
    return ts.strftime("%Y-%m-%d")


def load_gold_df() -> pd.DataFrame:
    cache_file = os.path.join(REPO_ROOT, "data_cache", "GC=F_D1.csv")
    df = pd.read_csv(cache_file, index_col=0, parse_dates=True)
    df = df.sort_index()
    df = df[~df.index.duplicated(keep="last")]
    df = df[["open", "high", "low", "close"]].copy()
    df = df.dropna(subset=["open", "high", "low", "close"])
    return df


def main() -> None:
    df_full = load_gold_df()
    df = df_full.tail(500).copy()
    n = len(df)
    cfg = INSTRUMENTS["gold"]

    # Wszystkie sygnały backtestowe dla całego wycinka, indeksowane po signal_idx
    df_ind = add_indicators(df.copy())
    bt_signals = generate_s3_signals(df_ind)
    bt_by_idx = {int(s["signal_idx"]): s for s in bt_signals}

    matches = 0
    mismatches = 0
    mismatch_details: list[dict] = []

    for i in range(6, n):
        df_slice = df_ind.iloc[: i + 1]
        live_sig = detect_live("S3", df_slice, cfg)
        bt_sig = bt_by_idx.get(i)

        if live_sig is None and bt_sig is None:
            continue

        if live_sig is not None and bt_sig is not None:
            entry_match = abs(float(live_sig["entry"]) - float(bt_sig["entry_level"])) < 1e-4
            dir_match = live_sig["direction"] == bt_sig["direction"]
            date_match = _date_str(live_sig["signal_bar_date"]) == _date_str(bt_sig["signal_date"])
            if entry_match and dir_match and date_match:
                matches += 1
            else:
                mismatches += 1
                mismatch_details.append({
                    "idx": i,
                    "date": str(df.index[i]),
                    "reason": "parametry różnią się",
                    "live": {"direction": live_sig["direction"], "entry": live_sig["entry"], "stop": live_sig["stop"], "target": live_sig["target"]},
                    "backtest": {"direction": bt_sig["direction"], "entry_level": bt_sig["entry_level"], "atr_t": bt_sig["atr_t"]},
                })
        elif live_sig is not None and bt_sig is None:
            mismatches += 1
            mismatch_details.append({
                "idx": i,
                "date": str(df.index[i]),
                "reason": "live znalazł sygnał, backtest nie",
                "live": {"direction": live_sig["direction"], "entry": live_sig["entry"], "stop": live_sig["stop"], "target": live_sig["target"]},
                "backtest": None,
            })
        else:  # live_sig is None and bt_sig is not None
            mismatches += 1
            mismatch_details.append({
                "idx": i,
                "date": str(df.index[i]),
                "reason": "backtest znalazł sygnał, live nie",
                "live": None,
                "backtest": {"direction": bt_sig["direction"], "entry_level": bt_sig["entry_level"], "atr_t": bt_sig["atr_t"]},
            })

    print(f"=== Porównanie S3 live vs backtest (gold, ostatnie {n} świec) ===")
    print(f"Zgodne sygnały:  {matches}")
    print(f"Niezgodne sygnały: {mismatches}")

    if mismatches > 0:
        print(f"\n--- Szczegóły niezgodności (pierwsze 15) ---")
        for d in mismatch_details[:15]:
            print(f"\nIdx {d['idx']} ({d['date']}): {d['reason']}")
            if d.get("live"):
                print(f"  Live : dir={d['live']['direction']}, entry={d['live']['entry']:.4f}, stop={d['live']['stop']:.4f}, tp={d['live']['target']:.4f}")
            if d.get("backtest"):
                print(f"  Backtest: dir={d['backtest']['direction']}, entry={d['backtest']['entry_level']:.4f}, atr={d['backtest']['atr_t']:.4f}")

    # Zapisz wynik do pliku
    out_dir = os.path.join(REPO_ROOT, "output")
    os.makedirs(out_dir, exist_ok=True)
    result_file = os.path.join(out_dir, "check_live_vs_backtest.json")
    import json
    result = {
        "instrument": "gold",
        "n_candles": n,
        "matches": matches,
        "mismatches": mismatches,
        "details": mismatch_details,
    }
    with open(result_file, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2, ensure_ascii=False, default=str)
    print(f"\nWynik zapisany do: {result_file}")


if __name__ == "__main__":
    main()