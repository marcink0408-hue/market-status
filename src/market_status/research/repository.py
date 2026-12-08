"""Trwałe przechowywanie badań RESEARCH — repozytorium hipotez i eksperymentów.

Wzorzec repozytorium zgodny z resztą projektu (np. signals.repository).
Oddziela interfejs od implementacji plikowej, aby można było później zmienić backend.

Zasady:
- bezpieczny zapis atomowy (plik tymczasowy + os.replace),
- obsługa uszkodzonych danych (powrót do stanu sprzed zapisu / pusta baza),
- stabilne identyfikatory (UUID),
- wersjonowanie schematów (pole schema_version),
- możliwość migracji,
- brak nadpisywania historycznych eksperymentów (konfiguracja i wynik zakończonego
  eksperymentu są niezmienne),
- odporność na przerwanie zapisu.
"""

from __future__ import annotations

import json
import os
import shutil
from abc import ABC, abstractmethod
from datetime import datetime
from typing import Optional, List, Dict, Any
from uuid import uuid4

from .contracts_research import (
    Hypothesis,
    Experiment,
    ExperimentResult,
    ValidationSplit,
    EvidenceQualityClass,
    ExperimentStatus,
    HypothesisStatus,
    _utc_now,
    _new_id,
)

SCHEMA_VERSION = 1
BACKUP_EXT = ".bak"


def _iso(dt: Optional[datetime]) -> Optional[str]:
    return dt.isoformat() if dt is not None else None


def _parse_iso(value: Optional[str]) -> Optional[datetime]:
    if value is None:
        return None
    return datetime.fromisoformat(value)


def _atomic_save(path: str, data: str) -> None:
    """Zapis atomowy: zapis do pliku tymczasowego, poi os.replace.

    Tworzy kopię zapasową poprzedniego pliku przed nadpisaniem (odporność na
    przerwanie zapisu i uszkodzone dane).
    """
    directory = os.path.dirname(os.path.abspath(path))
    if directory:
        os.makedirs(directory, exist_ok=True)
    tmp = path + ".tmp"
    backup = path + BACKUP_EXT
    # Zapisz tymczasowo.
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    # Zrób kopię zapasową poprzedniej wersji jeśli istnieje.
    if os.path.exists(path):
        if os.path.exists(backup):
            os.remove(backup)
        shutil.copy2(path, backup)
    os.replace(tmp, path)


def _safe_load_json(path: str, default: Any) -> Any:
    """Wczytuje JSON z obsługą uszkodzonych danych — zwraca default przy błędzie.

    Jeśli plik jest uszkodzony, próbuje odzyskać dane z kopii zapasowej.
    """
    if not os.path.exists(path):
        return default
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError, UnicodeDecodeError):
        # Próbuj odzyskać z kopii zapasowej.
        backup = path + BACKUP_EXT
        if os.path.exists(backup):
            try:
                with open(backup, "r", encoding="utf-8") as f:
                    return json.load(f)
            except (json.JSONDecodeError, OSError, UnicodeDecodeError):
                pass
        return default


# ---------------------------------------------------------------------------
# Interfejs repozytorium
# ---------------------------------------------------------------------------


class ResearchRepository(ABC):
    """Interfejs trwałego przechowywania danych RESEARCH.

    Implementacje mogą korzystać z JSON, bazy danych itp. Interfejs jest
    stabilny i niezależny od technologii backendowej.
    """

    # -- hipotezy --
    @abstractmethod
    def save_hypothesis(self, hypothesis: Hypothesis) -> None:
        ...

    @abstractmethod
    def get_hypothesis(self, hypothesis_id: str) -> Optional[Hypothesis]:
        ...

    @abstractmethod
    def list_hypotheses(
        self,
        status: Optional[str] = None,
        area: Optional[str] = None,
        tag: Optional[str] = None,
    ) -> List[Hypothesis]:
        ...

    @abstractmethod
    def delete_hypothesis(self, hypothesis_id: str) -> bool:
        ...

    # -- eksperymenty --
    @abstractmethod
    def save_experiment(self, experiment: Experiment) -> None:
        ...

    @abstractmethod
    def get_experiment(self, experiment_id: str) -> Optional[Experiment]:
        ...

    @abstractmethod
    def list_experiments(
        self,
        strategy_id: Optional[str] = None,
        instrument: Optional[str] = None,
        status: Optional[str] = None,
        hypothesis_id: Optional[str] = None,
    ) -> List[Experiment]:
        ...

    @abstractmethod
    def delete_experiment(self, experiment_id: str) -> bool:
        ...

    # -- wyniki eksperymentów --
    @abstractmethod
    def save_experiment_result(self, experiment_id: str, result: ExperimentResult) -> None:
        ...

    @abstractmethod
    def get_experiment_result(self, experiment_id: str) -> Optional[ExperimentResult]:
        ...

    # -- podziały danych walidacyjnych --
    @abstractmethod
    def save_validation_split(self, split: ValidationSplit) -> None:
        ...

    @abstractmethod
    def get_validation_split(self, split_id: str) -> Optional[ValidationSplit]:
        ...

    @abstractmethod
    def list_validation_splits(self) -> List[ValidationSplit]:
        ...

    # -- diagnostyka --
    @abstractmethod
    def diagnostics(self) -> Dict[str, Any]:
        ...


# ---------------------------------------------------------------------------
# Implementacja plikowa (JSON)
# ---------------------------------------------------------------------------


class JsonResearchRepository(ResearchRepository):
    """Implementacja repozytorium RESEARCH w pliku JSON.

    Wszystkie dane przechowywane są w jednym pliku JSON z sekcjami per typ
    obiektu. Zapis jest atomowy i odporny na przerwanie.
    """

    def __init__(self, path: str = "data/research/research.json"):
        self.path = path
        self._data: Dict[str, Any] = {
            "schema_version": SCHEMA_VERSION,
            "hypotheses": {},
            "experiments": {},
            "experiment_results": {},
            "validation_splits": {},
        }
        self._loaded = False
        self._load()

    # -- wewnętrzne --

    def _load(self) -> None:
        raw = _safe_load_json(self.path, None)
        if raw is None:
            self._data = {
                "schema_version": SCHEMA_VERSION,
                "hypotheses": {},
                "experiments": {},
                "experiment_results": {},
                "validation_splits": {},
            }
            return
        if raw.get("schema_version") != SCHEMA_VERSION:
            raw["schema_version"] = SCHEMA_VERSION
        for key in ("hypotheses", "experiments", "experiment_results", "validation_splits"):
            if key not in raw or not isinstance(raw[key], dict):
                raw[key] = {}
        self._data = raw
        self._loaded = True

    def _persist(self) -> None:
        _atomic_save(self.path, json.dumps(self._data, indent=2, ensure_ascii=False, default=str))

    def _experiment_is_locked(self, experiment: Experiment) -> bool:
        """Eksperyment zakończony (COMPLETED/FAILED) nie może być nadpisywany."""
        return experiment.status in (ExperimentStatus.COMPLETED, ExperimentStatus.FAILED)

    def _load_if_needed(self) -> None:
        if not self._loaded:
            self._load()

    # -- hipotezy --

    def save_hypothesis(self, hypothesis: Hypothesis) -> None:
        self._load_if_needed()
        self._data["hypotheses"][hypothesis.hypothesis_id] = hypothesis.to_dict()
        self._persist()

    def get_hypothesis(self, hypothesis_id: str) -> Optional[Hypothesis]:
        self._load_if_needed()
        item = self._data["hypotheses"].get(hypothesis_id)
        if item is None:
            return None
        return Hypothesis(**item)

    def list_hypotheses(
        self,
        status: Optional[str] = None,
        area: Optional[str] = None,
        tag: Optional[str] = None,
    ) -> List[Hypothesis]:
        self._load_if_needed()
        result: List[Hypothesis] = []
        for item in self._data["hypotheses"].values():
            h = Hypothesis(**item)
            if status is not None and h.status != status:
                continue
            if area is not None and h.area != area:
                continue
            if tag is not None and tag not in (h.tags or []):
                continue
            result.append(h)
        return sorted(result, key=lambda h: h.created_at or "")

    def delete_hypothesis(self, hypothesis_id: str) -> bool:
        self._load_if_needed()
        if hypothesis_id not in self._data["hypotheses"]:
            return False
        del self._data["hypotheses"][hypothesis_id]
        self._persist()
        return True

    # -- eksperymenty --

    def save_experiment(self, experiment: Experiment) -> None:
        self._load_if_needed()
        existing = self._data["experiments"].get(experiment.experiment_id)
        if existing is not None:
            existing_obj = Experiment(**existing)
            if self._experiment_is_locked(existing_obj):
                raise ValueError(
                    f"Eksperyment {experiment.experiment_id} jest zakończony "
                    f"({existing_obj.status}) — konfiguracja jest niezmienna."
                )
        self._data["experiments"][experiment.experiment_id] = experiment.to_dict()
        self._persist()

    def get_experiment(self, experiment_id: str) -> Optional[Experiment]:
        self._load_if_needed()
        item = self._data["experiments"].get(experiment_id)
        if item is None:
            return None
        return Experiment(**item)

    def list_experiments(
        self,
        strategy_id: Optional[str] = None,
        instrument: Optional[str] = None,
        status: Optional[str] = None,
        hypothesis_id: Optional[str] = None,
    ) -> List[Experiment]:
        self._load_if_needed()
        result: List[Experiment] = []
        for item in self._data["experiments"].values():
            e = Experiment(**item)
            if strategy_id is not None and e.config.strategy_id != strategy_id:
                continue
            if instrument is not None and instrument not in (e.config.instruments or []):
                continue
            if status is not None and e.status != status:
                continue
            if hypothesis_id is not None and e.hypothesis_id != hypothesis_id:
                continue
            result.append(e)
        return sorted(result, key=lambda e: e.created_at or "")

    def delete_experiment(self, experiment_id: str) -> bool:
        self._load_if_needed()
        item = self._data["experiments"].get(experiment_id)
        if item is None:
            return False
        existing = Experiment(**item)
        if self._experiment_is_locked(existing):
            raise ValueError(
                f"Eksperyment {experiment_id} jest zakończony ({existing.status}) — "
                f"nie można go usunąć."
            )
        del self._data["experiments"][experiment_id]
        self._data["experiment_results"].pop(experiment_id, None)
        self._persist()
        return True

    # -- wyniki eksperymentów --

    def save_experiment_result(self, experiment_id: str, result: ExperimentResult) -> None:
        self._load_if_needed()
        if experiment_id in self._data["experiment_results"]:
            raise ValueError(
                f"Wynik eksperymentu {experiment_id} jest już zapisany i "
                f"niezmienny."
            )
        self._data["experiment_results"][experiment_id] = result.to_dict()
        self._persist()

    def get_experiment_result(self, experiment_id: str) -> Optional[ExperimentResult]:
        self._load_if_needed()
        item = self._data["experiment_results"].get(experiment_id)
        if item is None:
            return None
        return ExperimentResult(**item)

    # -- podziały danych walidacyjnych --

    def save_validation_split(self, split: ValidationSplit) -> None:
        self._load_if_needed()
        self._data["validation_splits"][split.split_id] = split.to_dict()
        self._persist()

    def get_validation_split(self, split_id: str) -> Optional[ValidationSplit]:
        self._load_if_needed()
        item = self._data["validation_splits"].get(split_id)
        if item is None:
            return None
        return ValidationSplit(**item)

    def list_validation_splits(self) -> List[ValidationSplit]:
        self._load_if_needed()
        return [ValidationSplit(**item) for item in self._data["validation_splits"].values()]

    # -- diagnostyka --

    def diagnostics(self) -> Dict[str, Any]:
        self._load_if_needed()
        statuses: Dict[str, int] = {}
        for item in self._data["experiments"].values():
            try:
                e = Experiment(**item)
                statuses[e.status] = statuses.get(e.status, 0) + 1
            except Exception:
                statuses["_parse_error"] = statuses.get("_parse_error", 0) + 1
        return {
            "repository": "JsonResearchRepository",
            "path": self.path,
            "schema_version": self._data.get("schema_version"),
            "hypotheses_count": len(self._data.get("hypotheses", {})),
            "experiments_count": len(self._data.get("experiments", {})),
            "experiment_results_count": len(self._data.get("experiment_results", {})),
            "validation_splits_count": len(self._data.get("validation_splits", {})),
            "experiment_statuses": statuses,
            "loaded": self._loaded,
        }




