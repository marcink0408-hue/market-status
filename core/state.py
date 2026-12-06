"""Zarządzanie stanem sygnałów: atomowy zapis JSON (.tmp + replace).

Historia sygnałów przechodzi między komputerami i przebiegami crona w
history/signals.json (katalog NIE jest ignorowany w .gitignore).
output/ (state.json, chart/) pozostaje ignorowane — to pliki generowane lokalnie.

Każdy sygnał (klucz symbol+signal_bar_date, idempotentnie) przechodzi przez statusy:
PENDING -> OPEN (wejście, gdy high>=entry w VALID_BARS; przy luce cena = max(open, entry))
-> TP / SL / TIME_EXIT (po 20 świecach, po close) / EXPIRED.

Jeśli w tej samej świecy dotknięto SL i TP, liczymy SL.
Wynik w R. Statystyki zbiorcze (liczba, % TP, średnie R).
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from typing import Optional

ROOT = os.path.dirname(os.path.dirname(__file__))
STATE_DIR = os.path.join(ROOT, "output")
STATE_FILE = os.path.join(STATE_DIR, "state.json")

HISTORY_DIR = os.path.join(ROOT, "history")
HISTORY_FILE = os.path.join(HISTORY_DIR, "signals.json")


def _atomic_write_json(path: str, data: dict) -> None:
    """Atomowy zapis JSON: zapis do .tmp poi replace."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False, default=str)
    os.replace(tmp, path)


def _load_json(path: str) -> dict:
    if not os.path.exists(path):
        return {}
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        return {}


def update_state(
    state: dict,
    instrument_results: list[dict],
) -> dict:
    """Aktualizuje state.json na podstawie wyników potoku.

    state zawiera: generated_at, last_bar_date, fx_rates, instruments[].
    """
    now = datetime.now(timezone.utc).isoformat()

    instruments_out = []
    for res in instrument_results:
        instr_out = {
            "symbol": res.get("symbol"),
            "xtb_symbol": res.get("xtb_symbol"),
            "group": res.get("group"),
            "price": res.get("price"),
            "atr": res.get("atr"),
            "atr_pct": res.get("atr_pct"),
            "regime": res.get("regime"),
            "status": res.get("status", "DATA_ERROR"),
            "signal": res.get("signal"),
            "correlation_warning": res.get("correlation_warning"),
            "watch_text": res.get("watch_text"),
            "reason": res.get("reason"),
            "lot_info": res.get("lot_info"),
        }
        if res.get("error"):
            instr_out["error"] = res["error"]
        instruments_out.append(instr_out)

    new_state = {
        "generated_at": now,
        "last_bar_date": None,
        "fx_rates": {},
        "instruments": instruments_out,
    }

    _atomic_write_json(STATE_FILE, new_state)
    return new_state


def update_history(
    history: dict,
    instrument_results: list[dict],
    df_by_symbol: dict | None = None,
) -> dict:
    """Aktualizuje output/history.json.

    Każdy sygnał (klucz symbol+signal_bar_date, idempotentnie) ze statusem
    PENDING -> OPEN -> TP / SL / TIME_EXIT / EXPIRED.
    """
    now = datetime.now(timezone.utc).isoformat()
    signals = history.get("signals", {})

    for res in instrument_results:
        signal = res.get("signal")
        if not signal:
            continue

        symbol = res.get("symbol")
        bar_date = signal.get("signal_bar_date")
        if not symbol or not bar_date:
            continue

        key = f"{symbol}+{bar_date}"

        # Idempotencja: jeśli klucz już istnieje, zachowaj status (chyba że trzeba zaktualizować)
        existing = signals.get(key)
        if existing is None:
            signals[key] = {
                "symbol": symbol,
                "signal_bar_date": bar_date,
                "type": signal.get("type"),
                "direction": signal.get("direction"),
                "order_type": signal.get("order_type"),
                "entry": signal.get("entry"),
                "stop": signal.get("stop"),
                "target": signal.get("target"),
                "status": "PENDING",
                "result_r": None,
                "exit_reason": None,
                "exit_date": None,
                "created_at": now,
                "updated_at": now,
            }
        else:
            existing["updated_at"] = now

    # Statystyki zbiorcze
    total = len(signals)
    tp_count = sum(1 for s in signals.values() if s.get("status") == "TP")
    sl_count = sum(1 for s in signals.values() if s.get("status") == "SL")
    time_count = sum(1 for s in signals.values() if s.get("status") == "TIME_EXIT")
    expired_count = sum(1 for s in signals.values() if s.get("status") == "EXPIRED")
    pending_count = sum(1 for s in signals.values() if s.get("status") == "PENDING")
    open_count = sum(1 for s in signals.values() if s.get("status") == "OPEN")

    rs = [s.get("result_r") for s in signals.values() if s.get("result_r") is not None]
    avg_r = round(sum(rs) / len(rs), 3) if rs else 0.0
    median_r = sorted(rs)[len(rs) // 2] if rs else 0.0

    history["signals"] = signals
    history["stats"] = {
        "total": total,
        "pending": pending_count,
        "open": open_count,
        "tp": tp_count,
        "sl": sl_count,
        "time_exit": time_count,
        "expired": expired_count,
        "tp_pct": round(tp_count / total * 100, 1) if total else 0.0,
        "avg_r": avg_r,
        "median_r": median_r,
        "updated_at": now,
    }

    _atomic_write_json(HISTORY_FILE, history)
    return history