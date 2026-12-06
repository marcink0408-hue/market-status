"""Skrypt dziennego skanowania: python run_daily.py [--symbol X]

Generuje:
- output/state.json — kontrakt stanu (wygenerowane przez pipeline)
- output/chart/<symbol>.json — ostatnie 300 świec dla wykresu (time,o,h,l,c, ema20, ema50, linie planu)
- output/history.json — historia sygnałów (idempotentnie)
"""

from __future__ import annotations

import argparse
import json
import os
from datetime import datetime, timezone

from core.pipeline import run
from core.state import update_state, update_history
from core import data_loader
from core import indicators


CHART_DIR = os.path.join("output", "chart")
STATE_FILE = os.path.join("output", "state.json")


def _write_json(path: str, data: dict) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False, default=str)
    os.replace(tmp, path)


def _build_chart(symbol: str, yahoo: str, signal: dict | None) -> dict | None:
    """Buduje dane wykresu: ostatnie 300 świec + wskaźniki + linie planu."""
    df, err = data_loader.fetch_d1(yahoo, period="10y")
    if err is not None or df is None:
        return None

    df = indicators.add_indicators(df)
    df = df.tail(300)

    candles = []
    for idx, row in df.iterrows():
        candles.append({
            "time": idx.strftime("%Y-%m-%d"),
            "o": round(float(row["open"]), 4),
            "h": round(float(row["high"]), 4),
            "l": round(float(row["low"]), 4),
            "c": round(float(row["close"]), 4),
            "ema20": round(float(row["ema20"]), 4) if row["ema20"] == row["ema20"] else None,
            "ema50": round(float(row["ema50"]), 4) if row["ema50"] == row["ema50"] else None,
        })

    plan_lines = []
    if signal is not None:
        plan_lines.append({
            "type": signal.get("type"),
            "direction": signal.get("direction"),
            "entry": signal.get("entry"),
            "stop": signal.get("stop"),
            "target": signal.get("target"),
        })

    return {
        "symbol": symbol,
        "candles": candles,
        "plan_lines": plan_lines,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Skaner EOD D1 — dzienne generowanie danych")
    parser.add_argument("--symbol", type=str, default=None, help="Tylko jeden symbol (opcjonalnie)")
    args = parser.parse_args()

    symbols = [args.symbol] if args.symbol else None

    # Uruchom pipeline
    result = run(symbols=symbols)

    # Zapisz state.json
    state = update_state(result, result.get("instruments", []))
    _write_json(STATE_FILE, state)

    # Zbuduj i zapisz charty
    from core.config import INSTRUMENTS
    for instr in result.get("instruments", []):
        sym = instr["symbol"]
        cfg = INSTRUMENTS.get(sym)
        if cfg is None:
            continue
        chart = _build_chart(sym, cfg["yahoo"], instr.get("signal"))
        if chart is not None:
            chart_path = os.path.join(CHART_DIR, f"{sym}.json")
            _write_json(chart_path, chart)

    # Historia (idempotentna)
    history_path = os.path.join("output", "history.json")
    history = {}
    if os.path.exists(history_path):
        try:
            with open(history_path, "r", encoding="utf-8") as f:
                history = json.load(f)
        except (json.JSONDecodeError, OSError):
            history = {}

    update_history(history, result.get("instruments", []))

    print(f"Wygenerowano {STATE_FILE} i wykresy w {CHART_DIR}/")


if __name__ == "__main__":
    main()