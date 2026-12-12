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

import pandas as pd

from .config import INSTRUMENTS, TIME_EXIT_BARS, VALID_BARS

ROOT = os.path.dirname(os.path.dirname(__file__))
STATE_DIR = os.path.join(ROOT, "output")
STATE_FILE = os.path.join(STATE_DIR, "state.json")

COST_R = 0.05  # koszt transakcji w R, zgodnie z core/strategy_backtest.py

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
    last_bar_date: str | None = None,
    fx_rates: dict | None = None,
) -> dict:
    """Aktualizuje state.json na podstawie wyników potoku.

    state zawiera: generated_at, last_bar_date, fx_rates, instruments[].
    Dla instrumentu ze statusem READY każdy wiersz instruments[] zawiera
    dodatkowo pole order_ticket (patrz docs/CONTRACT.md).
    """
    now = datetime.now(timezone.utc).isoformat()
    if fx_rates is None:
        fx_rates = {}

    instruments_out = []
    for res in instrument_results:
        signal = res.get("signal")
        instr_out = {
            "symbol": res.get("symbol"),
            "xtb_symbol": res.get("xtb_symbol"),
            "group": res.get("group"),
            "price": res.get("price"),
            "atr": res.get("atr"),
            "atr_pct": res.get("atr_pct"),
            "regime": res.get("regime"),
            "status": res.get("status", "DATA_ERROR"),
            "strategy": res.get("strategy"),
            "evidence_status": res.get("evidence_status"),
            "signal": signal,
            "ichi": res.get("ichi"),
            "correlation_warning": res.get("correlation_warning"),
            "watch_text": res.get("watch_text"),
            "reason": res.get("reason"),
            "lot_info": res.get("lot_info"),
            "order_ticket": _build_order_ticket(res, signal),
            "strategies": res.get("strategies"),
            "najlepsza": res.get("najlepsza"),
        }
        if res.get("error"):
            instr_out["error"] = res["error"]
        instruments_out.append(instr_out)

    new_state = {
        "generated_at": now,
        "last_bar_date": last_bar_date,
        "fx_rates": fx_rates,
        "instruments": instruments_out,
    }

    _atomic_write_json(STATE_FILE, new_state)
    return new_state


def _find_bar_index(df: pd.DataFrame, bar_date) -> int | None:
    """Zwraca indeks pozycjny bar_date w df, lub None gdy nie znaleziono."""
    try:
        ts = pd.Timestamp(bar_date)
        if ts not in df.index:
            return None
        return int(df.index.get_loc(ts))
    except Exception:  # noqa: BLE001
        return None


def _lifecycle_params(signal: dict) -> tuple[int, int]:
    """Zwraca (valid_bars, time_exit_bars) — z sygnału lub wartości globalne."""
    valid_bars = int(signal.get("valid_bars") or VALID_BARS)
    time_exit_bars = int(signal.get("time_exit_bars") or TIME_EXIT_BARS)
    return valid_bars, time_exit_bars


def _simulate_signal(
    signal: dict,
    df: pd.DataFrame,
    valid_bars: int,
    time_exit_bars: int,
    now: str,
) -> dict:
    """Symuluje cykl życia sygnału (PENDING -> OPEN -> TP/SL/TIME_EXIT/EXPIRED).

    Semantyka zgodna z core/strategy_backtest.py:
    - W jednej świecy SL przed TP.
    - Gap poza SL/TP -> wypełnienie po cenie open tej świecy.
    - Koszt 0.05R doliczany do wyniku.
    - Idempotentnie: sygnały już zamknięte (nie PENDING/OPEN) nie są ruszane.
    """
    status = signal.get("status", "PENDING")
    if status not in ("PENDING", "OPEN"):
        return signal

    bar_date = signal.get("signal_bar_date")
    i = _find_bar_index(df, bar_date)
    if i is None:
        return signal

    direction = signal.get("direction")
    entry = signal.get("entry")
    stop = signal.get("stop")
    target = signal.get("target")
    n = len(df)

    if status == "PENDING":
        entry_idx = None
        entry_price = None
        entry_date = None
        for k in range(1, valid_bars + 1):
            j = i + k
            if j >= n:
                break
            # Brak kolumn OHLC -> nie można wyznaczyć wejścia, sygnał wygaśnie
            if "open" not in df.columns or "high" not in df.columns or "low" not in df.columns:
                break
            o = float(df["open"].iloc[j])
            h = float(df["high"].iloc[j])
            l = float(df["low"].iloc[j])
            if direction == "LONG":
                if h >= entry:
                    entry_price = max(o, entry)
                    entry_idx = j
                    entry_date = df.index[j]
                    break
            else:
                if l <= entry:
                    entry_price = min(o, entry)
                    entry_idx = j
                    entry_date = df.index[j]
                    break

        if entry_idx is None:
            if n - 1 > i + valid_bars:
                signal["status"] = "EXPIRED"
                signal["exit_reason"] = "EXPIRED"
                signal["exit_date"] = None
                signal["result_r"] = None
                signal["updated_at"] = now
            return signal

        signal["status"] = "OPEN"
        signal["entry_price"] = round(entry_price, 6)
        signal["entry_idx"] = entry_idx
        signal["entry_date"] = str(entry_date)
        signal["updated_at"] = now
        return signal

    entry_idx = signal.get("entry_idx")
    entry_price = signal.get("entry_price")
    if entry_idx is None or entry_price is None:
        return signal

    risk = abs(entry_price - stop)
    if risk <= 0:
        return signal

    exit_price = None
    exit_reason = "TIME_EXIT"
    exit_idx = min(entry_idx + time_exit_bars, n - 1)

    for j in range(entry_idx + 1, min(entry_idx + time_exit_bars, n - 1) + 1):
        o = float(df["open"].iloc[j])
        h = float(df["high"].iloc[j])
        l = float(df["low"].iloc[j])

        if direction == "LONG":
            if l <= stop:
                exit_price = o if o < stop else stop
                exit_reason = "SL"
                exit_idx = j
                break
            if h >= target:
                exit_price = o if o > target else target
                exit_reason = "TP"
                exit_idx = j
                break
        else:
            if h >= stop:
                exit_price = o if o > stop else stop
                exit_reason = "SL"
                exit_idx = j
                break
            if l <= target:
                exit_price = o if o < target else target
                exit_reason = "TP"
                exit_idx = j
                break

    if exit_price is None:
        exit_price = float(df["close"].iloc[exit_idx])
        exit_reason = "TIME_EXIT"

    gross = (
        (exit_price - entry_price) / risk if direction == "LONG"
        else (entry_price - exit_price) / risk
    )
    result_r = gross - COST_R

    signal["status"] = exit_reason
    signal["exit_price"] = round(exit_price, 6)
    signal["exit_reason"] = exit_reason
    signal["exit_date"] = str(df.index[exit_idx])
    signal["result_r"] = round(result_r, 4)
    signal["updated_at"] = now
    return signal


def update_history(
    history: dict,
    instrument_results: list[dict],
    df_by_symbol: dict | None = None,
) -> dict:
    """Aktualizuje output/history.json.

    Każdy sygnał (klucz symbol+signal_bar_date, idempotentnie) ze statusem
    PENDING -> OPEN -> TP / SL / TIME_EXIT / EXPIRED.

    Używa parametrów cyklu życia z sygnału (valid_bars, time_exit_bars);
    gdy ich brak, stosuje wartości globalne z config.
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

        # Idempotencja: jeśli klucz już istnieje, zachowaj status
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
                "strategy": signal.get("strategy"),
                "evidence_status": signal.get("evidence_status"),
                "valid_bars": signal.get("valid_bars"),
                "time_exit_bars": signal.get("time_exit_bars"),
                "rr": signal.get("rr"),
                "status": "PENDING",
                "result_r": None,
                "exit_reason": None,
                "exit_date": None,
                "created_at": now,
                "updated_at": now,
            }
        else:
            existing["updated_at"] = now

    # Symuluj cykl życia każdego sygnału (PENDING/OPEN -> zamknięty).
    for s in signals.values():
        symbol = s.get("symbol")
        bar_date = s.get("signal_bar_date")
        df = (df_by_symbol or {}).get(symbol) if df_by_symbol else None
        if df is None or bar_date is None:
            continue
        valid_bars, time_exit_bars = _lifecycle_params(s)
        s = _simulate_signal(s, df, valid_bars, time_exit_bars, now)
        signals[s["symbol"] + "+" + s["signal_bar_date"]] = s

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

    # by_strategy: dla każdej pary instrument + strategia
    by_strategy_raw: dict[str, dict] = {}
    for s in signals.values():
        strat = s.get("strategy")
        sym = s.get("symbol")
        if strat is None or sym is None:
            continue
        key = f"{sym}+{strat}"
        if key not in by_strategy_raw:
            by_strategy_raw[key] = {"symbol": sym, "strategy": strat, "rs": []}
        if s.get("status") in ("TP", "SL", "TIME_EXIT") and s.get("result_r") is not None:
            by_strategy_raw[key]["rs"].append(s["result_r"])

    by_strategy_out: dict[str, dict] = {}
    for key, data in by_strategy_raw.items():
        rs = data["rs"]
        n = len(rs)
        if n == 0:
            continue
        avg_r_s = sum(rs) / n
        if n > 1:
            mean = avg_r_s
            var = sum((r - mean) ** 2 for r in rs) / (n - 1)
            se = (var ** 0.5) / (n ** 0.5)
        else:
            se = 0.0
        t_val = round(avg_r_s / se, 4) if (se > 0 and n >= 10) else None
        by_strategy_out[key] = {
            "symbol": data["symbol"],
            "strategy": data["strategy"],
            "n": n,
            "avgR": round(avg_r_s, 4),
            "SE": round(se, 4),
            "t": t_val,
        }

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
        "by_strategy": by_strategy_out,
        "updated_at": now,
    }

    _atomic_write_json(HISTORY_FILE, history)
    return history


def _round_price(value: float | None, decimals: int) -> float | None:
    if value is None:
        return None
    return round(float(value), int(decimals))


def _build_order_ticket(res: dict, signal: dict | None) -> dict | None:
    """Buduje pole order_ticket dla instrumentu ze statusem READY.

    Kontrakt (docs/CONTRACT.md):
    {xtb_symbol, tab: "STOP_LIMIT", side: "BUY"|"SELL", entry, sl, tp
     (zaokrąglone do decimals instrumentu), sl_distance, tp_distance,
     sl_pips, tp_pips (odległość / pip_size), sl_pct, tp_pct (% ceny wejścia),
     expiry_date (ISO = valid_until), expiry_time: "23:00", setup, reason,
     signal_bar_date, rr}.
    """
    if signal is None:
        return None
    cfg = INSTRUMENTS.get(res.get("symbol"), {})
    decimals = int(cfg.get("decimals", 2))
    pip_size = (cfg.get("spec") or {}).get("pip_size")
    entry = _round_price(signal.get("entry"), decimals)
    stop = _round_price(signal.get("stop"), decimals)
    target = _round_price(signal.get("target"), decimals)
    sl_distance = (
        round(abs(entry - stop), decimals) if entry is not None and stop is not None else None
    )
    tp_distance = (
        round(abs(target - entry), decimals) if target is not None and entry is not None else None
    )
    sl_pips = round(sl_distance / float(pip_size), 4) if (sl_distance is not None and pip_size) else None
    tp_pips = round(tp_distance / float(pip_size), 4) if (tp_distance is not None and pip_size) else None
    sl_pct = round(sl_distance / entry * 100.0, 4) if (sl_distance is not None and entry) else None
    tp_pct = round(tp_distance / entry * 100.0, 4) if (tp_distance is not None and entry) else None
    valid_until = signal.get("valid_until")
    expiry_date = valid_until[:10] if isinstance(valid_until, str) else None
    side = "BUY" if signal.get("direction") == "LONG" else "SELL"
    return {
        "xtb_symbol": res.get("xtb_symbol"),
        "tab": "STOP_LIMIT",
        "side": side,
        "entry": entry,
        "sl": stop,
        "tp": target,
        "sl_distance": sl_distance,
        "tp_distance": tp_distance,
        "sl_pips": sl_pips,
        "tp_pips": tp_pips,
        "sl_pct": sl_pct,
        "tp_pct": tp_pct,
        "expiry_date": expiry_date,
        "expiry_time": "23:00",
        "setup": signal.get("type"),
        "reason": signal.get("reason"),
        "signal_bar_date": signal.get("signal_bar_date"),
        "rr": signal.get("rr"),
    }