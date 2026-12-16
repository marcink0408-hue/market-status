"""Trwałe repozytorium sygnałów i zdarzeń.

Definiuje modularny interfejs repozytorium oraz bezpieczną implementację
plikową (JSON), umożliwiającą późniejszą zmianę backendu (np. na bazę
danych) bez zmiany kodu korzystającego z repozytorium.

Pliki przechowywane są w katalogu `state/signals/` (gitignored):
- signals.json — aktualny stan każdego sygnału (klucz = signal_id),
- events.json — historia zdarzeń (lista, dopisywana).

Zapis jest atomowy (zapis do pliku tymczasowego, potem rename), co
chroni przed uszkodzeniem danych przy awarii zapisu. Uszkodzone dane przy
odczycie nie blokują działania — zwracane jest puste结果 z diagnostyką
błędu.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime
from typing import Optional, List, Dict, Any
from pathlib import Path
import json
import os
import threading

from .model import Signal
from .lifecycle import SignalEvent


class SignalRepositoryError(Exception):
    """Błąd repozytorium sygnałów."""


class SignalRepository(ABC):
    """Interfejs repozytorium sygnałów i zdarzeń."""

    @abstractmethod
    def save_signal(self, signal: Signal) -> None:
        """Zapisuje (tworzy lub aktualizuje) aktualny stan sygnału."""
        ...

    @abstractmethod
    def get_signal(self, signal_id: str) -> Optional[Signal]:
        """Zwraca sygnał po ID lub None."""
        ...

    @abstractmethod
    def list_signals(self, instrument_id: Optional[str] = None,
                     strategy_id: Optional[str] = None,
                     status: Optional[str] = None,
                     from_date: Optional[datetime] = None,
                     to_date: Optional[datetime] = None) -> List[Signal]:
        """Lista sygnałów z opcjonalnym filtrowaniem."""
        ...

    @abstractmethod
    def get_active_signals(self) -> List[Signal]:
        """Zwraca sygnały w statusach monitorowanych (żywe)."""
        ...

    @abstractmethod
    def save_event(self, event: SignalEvent) -> None:
        """Zapisuje zdarzenie lifecycle (dopisuje do historii)."""
        ...

    @abstractmethod
    def get_events(self, signal_id: Optional[str] = None) -> List[SignalEvent]:
        """Zwraca zdarzenia, opcjonalnie dla danego sygnału."""
        ...

    @abstractmethod
    def event_exists(self, event_id: str) -> bool:
        """Czy zdarzenie o danym ID już istnieje (idempotencja)."""
        ...

    @abstractmethod
    def get_signals_due_for_expiry(self, as_of: datetime) -> List[Signal]:
        """Sygnały aktywne, których czas wygaśnięcia minął."""
        ...

    @abstractmethod
    def diagnostics(self) -> Dict[str, Any]:
        """Zwraca diagnostykę repozytorium (liczby, błędy)."""
        ...


class JsonSignalRepository(SignalRepository):
    """Bezpieczna implementacja plikowa (JSON) repozytorium sygnałów."""

    def __init__(self, base_dir: str = "state/signals"):
        self._base_dir = Path(base_dir)
        self._signals_path = self._base_dir / "signals.json"
        self._events_path = self._base_dir / "events.json"
        self._lock = threading.RLock()
        self._load_errors: List[str] = []
        self._base_dir.mkdir(parents=True, exist_ok=True)
        self._signals: Dict[str, Signal] = {}
        self._events: List[SignalEvent] = []
        self._load()

    # ------------------------------------------------------------------ #
    # Wewnętrzne IO
    # ------------------------------------------------------------------ #

    def _load(self) -> None:
        self._signals = {}
        self._events = []
        self._load_errors = []
        self._signals = self._read_json_dict(self._signals_path, Signal)
        self._events = self._read_json_list(self._events_path, SignalEvent)

    def _read_json_dict(self, path: Path, model_type: type) -> Dict[str, Any]:
        """Czyta JSON jako słownik klucz -> model. Łagodnie na uszkodzone dane."""
        result: Dict[str, Any] = {}
        if not path.exists():
            return result
        try:
            with path.open("r", encoding="utf-8") as f:
                data = json.load(f)
        except (json.JSONDecodeError, OSError) as exc:
            self._load_errors.append(f"{path.name}: nieprawidłowy JSON ({exc}) — traktowane jako puste")
            return result
        if not isinstance(data, dict):
            self._load_errors.append(f"{path.name}: oczekiwano obiektu (dict), otrzymano {type(data).__name__} — pominięto")
            return result
        for key, value in data.items():
            try:
                if model_type is Signal:
                    result[key] = Signal.from_dict(value)
                else:
                    result[key] = value
            except Exception as exc:  # noqa: BLE001 — pojedynczy uszkodzony wpis nie blokuje całości
                self._load_errors.append(f"{path.name}[{key}]: nieprawidłowy wpis ({exc}) — pominięto")
        return result

    def _read_json_list(self, path: Path, model_type: type) -> List[Any]:
        """Czyta JSON jako listę modeli. Łagodnie na uszkodzone dane."""
        result: List[Any] = []
        if not path.exists():
            return result
        try:
            with path.open("r", encoding="utf-8") as f:
                data = json.load(f)
        except (json.JSONDecodeError, OSError) as exc:
            self._load_errors.append(f"{path.name}: nieprawidłowy JSON ({exc}) — traktowane jako puste")
            return result
        if not isinstance(data, list):
            self._load_errors.append(f"{path.name}: oczekiwano listy, otrzymano {type(data).__name__} — pominięto")
            return result
        for i, item in enumerate(data):
            try:
                if model_type is SignalEvent:
                    result.append(SignalEvent.from_dict(item))
                else:
                    result.append(item)
            except Exception as exc:  # noqa: BLE001
                self._load_errors.append(f"{path.name}[{i}]: nieprawidłowy wpis ({exc}) — pominięto")
        return result

    def _atomic_write_json(self, path: Path, data: Any) -> None:
        """Zapis atomowy: tymczasowy plik, potem replace."""
        tmp_path = path.with_suffix(path.suffix + ".tmp")
        try:
            with tmp_path.open("w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2, default=str)
            os.replace(tmp_path, path)
        except OSError as exc:
            raise SignalRepositoryError(f"Błąd zapisu {path.name}: {exc}") from exc
        finally:
            if tmp_path.exists():
                try:
                    tmp_path.unlink()
                except OSError:
                    pass

    def _persist(self) -> None:
        signals_data = {sid: s.to_dict() for sid, s in self._signals.items()}
        events_data = [e.to_dict() for e in self._events]
        self._atomic_write_json(self._signals_path, signals_data)
        self._atomic_write_json(self._events_path, events_data)

    # ------------------------------------------------------------------ #
    # Sygnały
    # ------------------------------------------------------------------ #

    def save_signal(self, signal: Signal) -> None:
        with self._lock:
            signal.updated_at = datetime.now()
            self._signals[signal.signal_id] = signal
            self._persist()

    def get_signal(self, signal_id: str) -> Optional[Signal]:
        with self._lock:
            return self._signals.get(signal_id)

    def list_signals(self, instrument_id: Optional[str] = None,
                     strategy_id: Optional[str] = None,
                     status: Optional[str] = None,
                     from_date: Optional[datetime] = None,
                     to_date: Optional[datetime] = None) -> List[Signal]:
        with self._lock:
            result = list(self._signals.values())
        if instrument_id is not None:
            result = [s for s in result if s.instrument_id == instrument_id]
        if strategy_id is not None:
            result = [s for s in result if s.strategy_id == strategy_id]
        if status is not None:
            result = [s for s in result if s.lifecycle_status == status]
        if from_date is not None:
            result = [s for s in result if (s.created_at or datetime.min) >= from_date]
        if to_date is not None:
            result = [s for s in result if (s.created_at or datetime.max) <= to_date]
        result.sort(key=lambda s: s.updated_at or s.created_at)
        return result

    def get_active_signals(self, as_of: Optional[datetime] = None) -> List[Signal]:
        with self._lock:
            now = as_of or datetime.now()
            return [
                s
                for s in self._signals.values()
                if s.is_active_like()
                and not s.is_terminal()
                and (
                    s.valid_until is None
                    or s.valid_until > now
                )
            ]

    # ------------------------------------------------------------------ #
    # Zdarzenia
    # ------------------------------------------------------------------ #

    def save_event(self, event: SignalEvent) -> None:
        with self._lock:
            self._events.append(event)
            self._persist()

    def get_events(self, signal_id: Optional[str] = None) -> List[SignalEvent]:
        with self._lock:
            if signal_id is None:
                return list(self._events)
            return [e for e in self._events if e.signal_id == signal_id]

    def event_exists(self, event_id: str) -> bool:
        with self._lock:
            return any(e.event_id == event_id for e in self._events)

    def get_signals_due_for_expiry(self, as_of: datetime) -> List[Signal]:
        with self._lock:
            due: List[Signal] = []
            for s in self._signals.values():
                if not s.is_active_like():
                    continue
                if s.valid_until is None:
                    continue
                if s.valid_until <= as_of:
                    due.append(s)
            return due

    # ------------------------------------------------------------------ #
    # Diagnostyka
    # ------------------------------------------------------------------ #

    def diagnostics(self) -> Dict[str, Any]:
        with self._lock:
            counts: Dict[str, int] = {}
            for s in self._signals.values():
                counts[s.lifecycle_status] = counts.get(s.lifecycle_status, 0) + 1
            return {
                "total_signals": len(self._signals),
                "total_events": len(self._events),
                "by_status": counts,
                "load_errors": list(self._load_errors),
                "signals_path": str(self._signals_path),
                "events_path": str(self._events_path),
            }




