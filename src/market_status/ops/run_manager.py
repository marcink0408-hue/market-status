"""Zarządzanie przebiegami i odporność (KROK 7, punkt 4).

Odpowiada za:
- ochronę przed równoczesnym uruchomieniem dwóch przebiegów (plikowa blokada);
- idempotencję uruchomień (ten sam run_id nie jest nadpisywany po zakończeniu);
- kontrolę przerwanego przebiegu (stary lock po procesie, który nie żyje,
  może zostać przejęty z ostrzeżeniem);
- trwałą historię przebiegów (jeden plik na run_id, nigdy nadpisywana po
  zakończeniu, bezpieczna retencja).
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional


class RunConcurrencyError(RuntimeError):
    """Równoczesny przebieg już trwa (aktywna blokada)."""


class RunLock:
    """Plikowa blokada wzajemnego wykluczania przebiegów.

    Plik lock zawiera: run_id, pid, started_at. Przy próbie Erweru blokady
    sprawdzane jest, czy proces zapisany w locku nadal żyje. Jeśli nie —
    lock jest traktowany jako po przerwanym przebiegu i może zostać
    przejęty (z rejestracją zdarzenia w historii).
    """

    LOCK_FILENAME = ".run.lock"

    def __init__(self, runs_dir: str):
        self.runs_dir = Path(runs_dir)
        self.lock_path = self.runs_dir / self.LOCK_FILENAME
        self._owned = False

    @staticmethod
    def _process_alive(pid: int) -> bool:
        """Czy proces o danym PID nadal żyje (cross-platform, bez zależności)."""
        if pid <= 0:
            return False
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return False
        except PermissionError:
            # Istnieje, ale brak uprawnień do sygnału — traktujemy jako żywy.
            return True
        except OSError:
            return False
        return True

    def _read_lock(self) -> Optional[dict]:
        if not self.lock_path.exists():
            return None
        try:
            with self.lock_path.open("r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, OSError):
            return {"corrupted": True}

    def acquire(self, run_id: str, pid: int, started_at: str) -> bool:
        """Próbuje Erwerać blokadę. Zwraca True jeśli udane.

        Rzuca RunConcurrencyError gdy aktywny jest inny, żywy przebieg.
        """
        self.lock_path.parent.mkdir(parents=True, exist_ok=True)
        existing = self._read_lock()

        if existing and not existing.get("corrupted"):
            existing_pid = existing.get("pid")
            if existing_pid and self._process_alive(int(existing_pid)):
                raise RunConcurrencyError(
                    f"Inny przebieg ({existing.get('run_id')}) trwa już (PID {existing_pid}). "
                    f"Rozpoczęty: {existing.get('started_at')}"
                )
            # Stary lock po procesie, który nie żyje — przerwany przebieg.
            # Przejmujemy blokadę i rejestrujemy zdarzenie.

        payload = {
            "run_id": run_id,
            "pid": pid,
            "started_at": started_at,
            "acquired_at": datetime.now(timezone.utc).replace(tzinfo=None).isoformat(),
        }
        self._atomic_write(payload)
        self._owned = True
        return True

    def release(self) -> None:
        """Usuwa blokadę, jeśli należy do tego przebiegu."""
        if not self._owned:
            return
        try:
            if self.lock_path.exists():
                self.lock_path.unlink()
        except OSError:
            pass
        self._owned = False

    def _atomic_write(self, payload: dict) -> None:
        tmp = self.lock_path.with_suffix(self.lock_path.suffix + ".tmp")
        with tmp.open("w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2, ensure_ascii=False, default=str)
        os.replace(tmp, self.lock_path)

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self.release()
        return False


# ---------------------------------------------------------------------------
# Stałe statusów przebiegu i etapów
# ---------------------------------------------------------------------------

RUN_STATUS_STARTED = "STARTED"
RUN_STATUS_FULL_SUCCESS = "FULL_SUCCESS"
RUN_STATUS_PARTIAL_SUCCESS = "PARTIAL_SUCCESS"
RUN_STATUS_NO_CURRENT_DATA = "NO_CURRENT_DATA"
RUN_STATUS_PROVIDER_ERROR = "PROVIDER_ERROR"
RUN_STATUS_ENGINE_ERROR = "ENGINE_ERROR"
RUN_STATUS_SAVE_ERROR = "SAVE_ERROR"
RUN_STATUS_PUBLISH_ERROR = "PUBLISH_ERROR"
RUN_STATUS_FAILED = "FAILED"

STAGE_STARTED = "STARTED"
STAGE_OK = "OK"
STAGE_FAILED = "FAILED"
STAGE_SKIPPED = "SKIPPED"


@dataclass
class RunRecord:
    """Trwały rekord jednego przebiegu (nie nadpisywany po zakończeniu)."""

    run_id: str
    started_at: str
    finished_at: Optional[str] = None
    status: str = RUN_STATUS_STARTED
    engine_version: str = "3.0.0-rebuild"
    config_report: Dict[str, Any] = field(default_factory=dict)
    instruments: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    stage_statuses: Dict[str, str] = field(default_factory=dict)
    data_quality: Dict[str, Any] = field(default_factory=dict)
    candidates_count: int = 0
    active_signals_count: int = 0
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    publish_status: Optional[str] = None
    published_at: Optional[str] = None
    source_run_id: Optional[str] = None  # dla idempotentnego powtórzenia

    def to_dict(self) -> dict:
        return {
            "run_id": self.run_id,
            "started_at": self.started_at,
            "finished_at": self.finished_at,
            "status": self.status,
            "engine_version": self.engine_version,
            "config_report": self.config_report,
            "instruments": self.instruments,
            "stage_statuses": self.stage_statuses,
            "data_quality": self.data_quality,
            "candidates_count": self.candidates_count,
            "active_signals_count": self.active_signals_count,
            "errors": list(self.errors),
            "warnings": list(self.warnings),
            "publish_status": self.publish_status,
            "published_at": self.published_at,
            "source_run_id": self.source_run_id,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "RunRecord":
        return cls(
            run_id=data["run_id"],
            started_at=data.get("started_at", ""),
            finished_at=data.get("finished_at"),
            status=data.get("status", RUN_STATUS_STARTED),
            engine_version=data.get("engine_version", "3.0.0-rebuild"),
            config_report=data.get("config_report", {}) or {},
            instruments=data.get("instruments", {}) or {},
            stage_statuses=data.get("stage_statuses", {}) or {},
            data_quality=data.get("data_quality", {}) or {},
            candidates_count=data.get("candidates_count", 0),
            active_signals_count=data.get("active_signals_count", 0),
            errors=data.get("errors", []) or [],
            warnings=data.get("warnings", []) or [],
            publish_status=data.get("publish_status"),
            published_at=data.get("published_at"),
            source_run_id=data.get("source_run_id"),
        )


class RunHistoryStore:
    """Trwała historia przebiegów — jeden plik JSON na run_id.

    Pliki nigdy nie są nadpisywane po zakończeniu przebiegu (idempotencja).
    Retencja ogranicza liczbę plików, ale nie usuwa danych sygnałów ani
    RESEARCH (przechowywane osobno w state/signals).
    """

    def __init__(self, runs_dir: str, retention: int = 100):
        self.runs_dir = Path(runs_dir)
        self.retention = max(1, retention)
        self.runs_dir.mkdir(parents=True, exist_ok=True)

    def _path(self, run_id: str) -> Path:
        safe = "".join(ch if ch.isalnum() or ch in ("-", "_") else "_" for ch in run_id)
        return self.runs_dir / f"{safe}.json"

    def save(self, record: RunRecord, overwrite_if_unfinished: bool = False) -> bool:
        """Zapisuje rekord przebiegu atomowo.

        Zwraca False gdy rekord o tym run_id już istnieje i został zakończony
        (idempotencja — nie nadpisuj zakończonego przebiegu).
        """
        path = self._path(record.run_id)
        if path.exists() and not overwrite_if_unfinished:
            try:
                existing = RunRecord.from_dict(json.loads(path.read_text(encoding="utf-8")))
                if existing.finished_at is not None:
                    return False  # już zakończony — nie nadpisuj
            except Exception:
                pass  # uszkodzony plik — nadpisz ostrożnie

        tmp = path.with_suffix(path.suffix + ".tmp")
        try:
            with tmp.open("w", encoding="utf-8") as f:
                json.dump(record.to_dict(), f, indent=2, ensure_ascii=False, default=str)
            os.replace(tmp, path)
        except OSError:
            if tmp.exists():
                try:
                    tmp.unlink()
                except OSError:
                    pass
            raise
        self._enforce_retention()
        return True

    def get(self, run_id: str) -> Optional[RunRecord]:
        path = self._path(run_id)
        if not path.exists():
            return None
        try:
            return RunRecord.from_dict(json.loads(path.read_text(encoding="utf-8")))
        except Exception:
            return None

    def list_runs(self) -> List[RunRecord]:
        records: List[RunRecord] = []
        for path in sorted(self.runs_dir.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True):
            try:
                records.append(RunRecord.from_dict(json.loads(path.read_text(encoding="utf-8"))))
            except Exception:
                continue
        return records

    def latest(self) -> Optional[RunRecord]:
        runs = self.list_runs()
        return runs[0] if runs else None

    def last_good(self) -> Optional[RunRecord]:
        """Najnowszy zakończony sukcesem (lub częściowym) przebieg."""
        for run in self.list_runs():
            if run.status in (
                RUN_STATUS_FULL_SUCCESS,
                RUN_STATUS_PARTIAL_SUCCESS,
            ):
                return run
        return None

    def _enforce_retention(self) -> None:
        """Usuwa najstarsze pliki przebiegów nadmiarowe nad retencję.

        Usuwa wyłącznie pliki z state/runs — nigdy dane sygnałów (state/signals)
        ani RESEARCH.
        """
        if self.retention <= 0:
            return
        files = sorted(
            self.runs_dir.glob("*.json"),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
        for old_file in files[self.retention:]:
            try:
                old_file.unlink()
            except OSError:
                pass

    def diagnostics(self) -> dict:
        runs = self.list_runs()
        statuses: Dict[str, int] = {}
        for r in runs:
            statuses[r.status] = statuses.get(r.status, 0) + 1
        return {
            "runs_dir": str(self.runs_dir),
            "total_runs": len(runs),
            "retention": self.retention,
            "by_status": statuses,
            "latest_run_id": runs[0].run_id if runs else None,
        }
