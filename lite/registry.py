# lite/registry.py
# pylint: disable=import-error
"""Rejestr sygnałów swing — stan trwały w signals_history.json.

Jeden aktywny sygnał na symbol. Aktualizacja codzienna po nowej zamkniętej D1:
  nowy sygnał -> "oczekuje" (wejście następnego dnia po open, |open-entry|<=0.5 ATR,
  inaczej "pominięty (luka)");
  po wejściu: SL/TP po high/low kolejnych D1 (SL i TP tego samego dnia -> SL);
  wyjście czasowe po 20 D1 po close; sygnał nierealizowany w 3 D1 -> "wygasły".
Wynik w R: TP=+RR, SL=-1, czasowe=(close-entry)/risk po stronie kierunku.
Zapis atomowy (.tmp + replace); ścieżka konfigurowalna.
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from lite.config import (  # noqa: E402
    SWING_ENTRY_TOLERANCE_ATR,
    SWING_TIME_EXIT_BARS,
)
from lite.trend import LONG, SHORT  # noqa: E402

DEFAULT_STATE_DIR = "state"
DEFAULT_FILE_NAME = "signals_history.json"

STATUS_OCZEKUJE = "oczekuje"
STATUS_W_TOKU = "w toku"
STATUS_ZAKONCZONY = "zakończony"

WYNIK_TP = "TP"
WYNIK_SL = "SL"
WYNIK_CZAS = "czas"
WYNIK_WYGASLY = "wygasły"
WYNIK_POMINIETY = "pominięty"
WYNIK_OTWARTY = "otwarty"


def _now_utc() -> datetime:
    return datetime.now(timezone.utc)


class SignalRegistry:
    def __init__(self, state_dir: str | Path = DEFAULT_STATE_DIR) -> None:
        self.state_dir = Path(state_dir)
        self.state_dir.mkdir(parents=True, exist_ok=True)
        self.path = self.state_dir / DEFAULT_FILE_NAME
        self._data: dict[str, Any] = self._load()

    def _load(self) -> dict[str, Any]:
        if not self.path.is_file():
            return {"signals": [], "version": 1}
        try:
            return json.loads(self.path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return {"signals": [], "version": 1}

    def save(self) -> None:
        tmp = self.path.with_suffix(self.path.suffix + ".tmp")
        tmp.write_text(
            json.dumps(self._data, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        os.replace(tmp, self.path)

    def _active(self, symbol: str) -> dict | None:
        for s in self._data.get("signals", []):
            if s.get("symbol") == symbol and s.get("status") in (
                STATUS_OCZEKUJE,
                STATUS_W_TOKU,
            ):
                return s
        return None

    def add_signal(self, symbol: str, swing: dict, atr: float) -> dict:
        """Dodaje nowy sygnał (status oczekuje) lub zwraca istniejący aktywny."""
        existing = self._active(symbol)
        if existing is not None:
            return existing

        sig = swing.get("signal")
        if not sig:
            return {"symbol": symbol, "status": "brak_sygnalu", "reason": "brak sygnału wejścia"}

        entry = float(sig["entry"])
        stop = float(sig["stop"])
        target = float(sig["target"])
        rr = float(sig["rr"])
        direction = swing["direction"]
        date = swing.get("date", _now_utc().isoformat())
        valid_until = sig.get("valid_until", date)

        record = {
            "symbol": symbol,
            "direction": direction,
            "entry": entry,
            "stop": stop,
            "target": target,
            "rr": rr,
            "atr": atr,
            "date": date,
            "valid_until": valid_until,
            "status": STATUS_OCZEKUJE,
            "wynik": WYNIK_OTWARTY,
            "wynik_R": None,
            "cena_wejscia": None,
            "data_wejscia": None,
            "data_zamkniecia": None,
            "trigger": sig.get("type"),
            "management": swing.get("management"),
        }
        self._data.setdefault("signals", []).append(record)
        self.save()
        return record

    def update_daily(self, symbol: str, d1_row: dict, atr: float) -> list[dict]:
        """Aktualizuje rejestr po jednej zamkniętej świecy D1 (symbol, row, atr).

        d1_row musi zawierać: open, high, low, close, date (ISO).
        Zwraca listę zaktualizowanych rekordów dla tego symbolu.
        """
        updated: list[dict] = []
        for rec in self._data.get("signals", []):
            if rec.get("symbol") != symbol:
                continue
            rec = self._process_one(rec, d1_row, atr)
            updated.append(rec)
        self.save()
        return updated

    def _process_one(self, rec: dict, row: dict, atr: float) -> dict:
        status = rec.get("status")
        high = float(row["high"])
        low = float(row["low"])
        close = float(row["close"])
        date = row.get("date", _now_utc().isoformat())

        if status == STATUS_OCZEKUJE:
            entry = float(rec["entry"])
            tol = SWING_ENTRY_TOLERANCE_ATR * atr if atr else 0.0
            if abs(float(row["open"]) - entry) <= tol:
                rec["status"] = STATUS_W_TOKU
                rec["cena_wejscia"] = entry
                rec["data_wejscia"] = date
            else:
                rec["status"] = STATUS_ZAKONCZONY
                rec["wynik"] = WYNIK_POMINIETY
                rec["wynik_R"] = 0.0
                rec["data_zamkniecia"] = date
            return rec

        if status == STATUS_W_TOKU:
            return self._process_in_progress(rec, row, atr, date)

        return rec

    def _process_in_progress(self, rec: dict, row: dict, atr: float, date: str) -> dict:
        direction = rec["direction"]
        entry = float(rec["cena_wejscia"] or rec["entry"])
        stop = float(rec["stop"])
        target = float(rec["target"])
        risk = abs(entry - stop)
        high = float(row["high"])
        low = float(row["low"])
        close = float(row["close"])

        hit_sl = (low <= stop) if direction == LONG else (high >= stop)
        hit_tp = (high >= target) if direction == LONG else (low <= target)

        if hit_sl and hit_tp:
            rec["status"] = STATUS_ZAKONCZONY
            rec["wynik"] = WYNIK_SL
            rec["wynik_R"] = -1.0
            rec["data_zamkniecia"] = date
            return rec
        if hit_tp:
            rec["status"] = STATUS_ZAKONCZONY
            rec["wynik"] = WYNIK_TP
            rec["wynik_R"] = float(rec["rr"])
            rec["data_zamkniecia"] = date
            return rec
        if hit_sl:
            rec["status"] = STATUS_ZAKONCZONY
            rec["wynik"] = WYNIK_SL
            rec["wynik_R"] = -1.0
            rec["data_zamkniecia"] = date
            return rec

        # Wyjście czasowe po 20 świecach D1.
        try:
            started = datetime.fromisoformat(rec["data_wejscia"] or rec["date"])
        except (ValueError, TypeError):
            started = _now_utc()
        if (datetime.fromisoformat(date) - started).days >= SWING_TIME_EXIT_BARS:
            rec["status"] = STATUS_ZAKONCZONY
            rec["wynik"] = WYNIK_CZAS
            if direction == LONG:
                wynik_R = (close - entry) / risk if risk else 0.0
            else:
                wynik_R = (entry - close) / risk if risk else 0.0
            rec["wynik_R"] = round(wynik_R, 4)
            rec["data_zamkniecia"] = date
            return rec

        return rec

    def get_all(self) -> list[dict]:
        return list(self._data.get("signals", []))

    def get_active(self, symbol: str) -> dict | None:
        return self._active(symbol)