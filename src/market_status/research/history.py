"""Historia sygnałów — zapis i odczyt cyklu życia sygnałów z pliku JSON.

Idempotentny zapis kluczowany symbol+signal_bar_date. Używany przez RESEARCH
i ENGINE do śledzenia wyników historycznych.
"""

from __future__ import annotations

import json
import os
from datetime import datetime
from typing import Optional

from ..contracts import SignalLifecycle, SignalStatus


class SignalHistory:
    """Zarządza historią sygnałów w pliku JSON (history/signals.json)."""

    def __init__(self, path: str = "history/signals.json"):
        self.path = path
        os.makedirs(os.path.dirname(path), exist_ok=True) if os.path.dirname(path) else None

    def _load(self) -> dict:
        if not os.path.exists(self.path):
            return {"signals": {}, "stats": {"total": 0, "updated_at": None}}
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, OSError):
            return {"signals": {}, "stats": {"total": 0, "updated_at": None}}

    def _save(self, data: dict) -> None:
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False, default=str)
        os.replace(tmp, self.path)

    def add_signal(
        self,
        symbol: str,
        signal_bar_date: str,
        signal_data: dict,
    ) -> None:
        """Dodaje sygnał do historii (idempotentnie — klucz symbol+signal_bar_date)."""
        data = self._load()
        key = f"{symbol}+{signal_bar_date}"
        if key not in data["signals"]:
            signal_data["created_at"] = datetime.now().isoformat()
        signal_data["updated_at"] = datetime.now().isoformat()
        data["signals"][key] = signal_data
        data["stats"]["total"] = len(data["signals"])
        data["stats"]["updated_at"] = datetime.now().isoformat()
        self._save(data)

    def get_signal(self, symbol: str, signal_bar_date: str) -> Optional[dict]:
        """Zwraca dane sygnału lub None."""
        data = self._load()
        return data["signals"].get(f"{symbol}+{signal_bar_date}")

    def update_lifecycle(
        self,
        signal_id: str,
        lifecycle: SignalLifecycle,
    ) -> None:
        """Aktualizuje status lifecycle sygnału w historii."""
        data = self._load()
        for key, sig in data["signals"].items():
            if sig.get("signal_id") == signal_id:
                sig["status"] = lifecycle.current_status
                sig["updated_at"] = lifecycle.updated_at.isoformat()
                if lifecycle.exit_price is not None:
                    sig["exit_price"] = lifecycle.exit_price
                if lifecycle.result_r is not None:
                    sig["result_r"] = lifecycle.result_r
                if lifecycle.exit_reason is not None:
                    sig["exit_reason"] = lifecycle.exit_reason
                break
        self._save(data)