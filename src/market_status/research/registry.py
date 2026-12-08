"""Research Registry — centralny rejestr hipotez i eksperymentów badawczych.

Koordynuje rejestrowanie hipotez, tworzenie i cykl życia eksperymentów,
wyszukiwanie i filtrowanie, porównywanie eksperymentów, grupowanie według
strategii i instrumentu, śledzenie zmian parametrów oraz odtwarzanie
konfiguracji historycznej.

Opiera się na ResearchRepository (interfejs odłączony od backend). Nie
duplikuje modeli z契 STRATEGIES / BACKTESTING / SIGNALS — odnosi się do
nich po identyfikatorach.
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional, List, Dict, Any

from .contracts_research import (
    Hypothesis,
    Experiment,
    ExperimentConfig,
    ExperimentResult,
    ExperimentStatus,
    HypothesisStatus,
    EvidenceQualityClass,
    _utc_now,
)
from .repository import ResearchRepository, JsonResearchRepository


def _require_not_locked(experiment: Experiment) -> None:
    if experiment.status in (ExperimentStatus.COMPLETED, ExperimentStatus.FAILED):
        raise ValueError(
            f"Eksperyment {experiment.experiment_id} jest zakończony "
            f"({experiment.status}) — nie można go modyfikować."
        )


class ResearchRegistry:
    """Centralny rejestr hipotez i eksperymentów RESEARCH."""

    def __init__(self, repository: Optional[ResearchRepository] = None):
        self._repo: ResearchRepository = repository or JsonResearchRepository()

    # ------------------------------------------------------------------ #
    # Hipotezy
    # ------------------------------------------------------------------ #

    def register_hypothesis(
        self,
        *,
        name: str,
        description: str,
        confirmation_criterion: str,
        falsification_criterion: str,
        area: str,
        required_data: Optional[List[str]] = None,
        limitations: Optional[List[str]] = None,
        tags: Optional[List[str]] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Hypothesis:
        """Rejestruje nową hipotezę badawczą.

        Nie tworzy automatycznie hipotez o dodatniej skuteczności — wynik
        negatywny lub nierozstrzygający jest pełnoprawnym wynikiem badania.
        """
        hypothesis = Hypothesis(
            name=name,
            description=description,
            confirmation_criterion=confirmation_criterion,
            falsification_criterion=falsification_criterion,
            required_data=required_data or [],
            limitations=limitations or [],
            area=area,
            status=HypothesisStatus.REGISTERED,
            tags=tags or [],
            metadata=metadata or {},
        )
        self._repo.save_hypothesis(hypothesis)
        return hypothesis

    def get_hypothesis(self, hypothesis_id: str) -> Optional[Hypothesis]:
        return self._repo.get_hypothesis(hypothesis_id)

    def list_hypotheses(
        self,
        status: Optional[str] = None,
        area: Optional[str] = None,
        tag: Optional[str] = None,
    ) -> List[Hypothesis]:
        return self._repo.list_hypotheses(status=status, area=area, tag=tag)

    def update_hypothesis_status(
        self, hypothesis_id: str, status: str
    ) -> Optional[Hypothesis]:
        h = self.get_hypothesis(hypothesis_id)
        if h is None:
            return None
        updated = Hypothesis(
            hypothesis_id=h.hypothesis_id,
            name=h.name,
            description=h.description,
            confirmation_criterion=h.confirmation_criterion,
            falsification_criterion=h.falsification_criterion,
            required_data=list(h.required_data or []),
            limitations=list(h.limitations or []),
            area=h.area,
            status=status,
            created_at=h.created_at,
            tags=list(h.tags or []),
            metadata=dict(h.metadata or {}),
        )
        self._repo.save_hypothesis(updated)
        return updated

    # ------------------------------------------------------------------ #
    # Eksperymenty — tworzenie i cykl życia
    # ------------------------------------------------------------------ #

    def create_experiment(
        self,
        *,
        name: str,
        description: str,
        config: ExperimentConfig,
        hypothesis_id: Optional[str] = None,
    ) -> Experiment:
        """Tworzy nowy eksperyment w statusie DRAFT.

        Nowy wariant strategii musi być identyfikowalny jako osobny eksperyment
        (różny config_id / params_version / strategy_version).
        """
        experiment = Experiment(
            name=name,
            description=description,
            status=ExperimentStatus.DRAFT,
            config=config,
            hypothesis_id=hypothesis_id,
        )
        self._repo.save_experiment(experiment)
        return experiment

    def get_experiment(self, experiment_id: str) -> Optional[Experiment]:
        return self._repo.get_experiment(experiment_id)

    def list_experiments(
        self,
        strategy_id: Optional[str] = None,
        instrument: Optional[str] = None,
        status: Optional[str] = None,
        hypothesis_id: Optional[str] = None,
    ) -> List[Experiment]:
        return self._repo.list_experiments(
            strategy_id=strategy_id,
            instrument=instrument,
            status=status,
            hypothesis_id=hypothesis_id,
        )

    def group_experiments_by_strategy(self) -> Dict[str, List[Experiment]]:
        """Grupuje eksperymenty według strategii (strategy_id -> eksperymenty)."""
        groups: Dict[str, List[Experiment]] = {}
        for e in self._repo.list_experiments():
            groups.setdefault(e.config.strategy_id, []).append(e)
        for sid in groups:
            groups[sid] = sorted(groups[sid], key=lambda e: e.created_at or "")
        return groups

    def group_experiments_by_instrument(self) -> Dict[str, List[Experiment]]:
        """Grupuje eksperymenty według instrumentu."""
        groups: Dict[str, List[Experiment]] = {}
        for e in self._repo.list_experiments():
            for inst in e.config.instruments:
                groups.setdefault(inst, []).append(e)
        for inst in groups:
            groups[inst] = sorted(groups[inst], key=lambda e: e.created_at or "")
        return groups

    def start_experiment(self, experiment_id: str) -> Optional[Experiment]:
        exp = self.get_experiment(experiment_id)
        if exp is None:
            return None
        _require_not_locked(exp)
        if exp.status != ExperimentStatus.DRAFT:
            raise ValueError(
                f"Eksperyment {experiment_id} ma status {exp.status}, oczekiwano DRAFT."
            )
        updated = Experiment(
            experiment_id=exp.experiment_id,
            name=exp.name,
            description=exp.description,
            status=ExperimentStatus.RUNNING,
            config=exp.config,
            hypothesis_id=exp.hypothesis_id,
            created_at=exp.created_at,
            executed_at=_utc_now(),
            result=exp.result,
            warnings=list(exp.warnings or []),
            notes=list(exp.notes or []),
        )
        self._repo.save_experiment(updated)
        return updated

    def complete_experiment(
        self, experiment_id: str, result: ExperimentResult
    ) -> Optional[Experiment]:
        exp = self.get_experiment(experiment_id)
        if exp is None:
            return None
        _require_not_locked(exp)
        updated = Experiment(
            experiment_id=exp.experiment_id,
            name=exp.name,
            description=exp.description,
            status=ExperimentStatus.COMPLETED,
            config=exp.config,
            hypothesis_id=exp.hypothesis_id,
            created_at=exp.created_at,
            executed_at=exp.executed_at or _utc_now(),
            result=None,
            warnings=list(exp.warnings or []),
            notes=list(exp.notes or []),
        )
        self._repo.save_experiment(updated)
        self._repo.save_experiment_result(experiment_id, result)
        # Zwracany obiekt ma wynik dołączony dla wygody wywołującego
        # (wynik jest już trwale zapisany przez save_experiment_result).
        return Experiment(
            experiment_id=exp.experiment_id,
            name=exp.name,
            description=exp.description,
            status=ExperimentStatus.COMPLETED,
            config=exp.config,
            hypothesis_id=exp.hypothesis_id,
            created_at=exp.created_at,
            executed_at=exp.executed_at or _utc_now(),
            result=result,
            warnings=list(exp.warnings or []),
            notes=list(exp.notes or []),
        )

    def fail_experiment(self, experiment_id: str, error_note: str) -> Optional[Experiment]:
        exp = self.get_experiment(experiment_id)
        if exp is None:
            return None
        _require_not_locked(exp)
        notes = list(exp.notes or [])
        notes.append(f"BŁĄD TECHNICZNY: {error_note}")
        updated = Experiment(
            experiment_id=exp.experiment_id,
            name=exp.name,
            description=exp.description,
            status=ExperimentStatus.FAILED,
            config=exp.config,
            hypothesis_id=exp.hypothesis_id,
            created_at=exp.created_at,
            executed_at=exp.executed_at or _utc_now(),
            result=exp.result,
            warnings=list(exp.warnings or []),
            notes=notes,
        )
        self._repo.save_experiment(updated)
        return updated

    def cancel_experiment(self, experiment_id: str) -> Optional[Experiment]:
        exp = self.get_experiment(experiment_id)
        if exp is None:
            return None
        _require_not_locked(exp)
        updated = Experiment(
            experiment_id=exp.experiment_id,
            name=exp.name,
            description=exp.description,
            status=ExperimentStatus.CANCELLED,
            config=exp.config,
            hypothesis_id=exp.hypothesis_id,
            created_at=exp.created_at,
            executed_at=exp.executed_at,
            result=exp.result,
            warnings=list(exp.warnings or []),
            notes=list(exp.notes or []),
        )
        self._repo.save_experiment(updated)
        return updated

    def compare_experiments(self, experiment_ids: List[str]) -> List[Dict[str, Any]]:
        rows: List[Dict[str, Any]] = []
        for eid in experiment_ids:
            e = self.get_experiment(eid)
            if e is None:
                rows.append({"experiment_id": eid, "error": "nie znaleziono"})
                continue
            r = self._repo.get_experiment_result(eid)
            row: Dict[str, Any] = {
                "experiment_id": eid,
                "name": e.name,
                "status": e.status,
                "strategy_id": e.config.strategy_id,
                "strategy_version": e.config.strategy_version,
                "params_version": e.config.params_version,
                "methodology_version": e.config.methodology_version,
                "instruments": e.config.instruments,
                "timeframes": e.config.timeframes,
                "data_start": e.config.data_start.isoformat() if e.config.data_start else None,
                "data_end": e.config.data_end.isoformat() if e.config.data_end else None,
                "validation_method": e.config.validation_method,
                "executed_at": e.executed_at.isoformat() if e.executed_at else None,
                "evidence_class": (
                    r.evidence_quality.evidence_class if r and r.evidence_quality else None
                ),
            }
            if r and r.performance_metrics:
                pm = r.performance_metrics
                row.update(
                    {
                        "n_trades": pm.n_trades,
                        "win_rate": pm.win_rate,
                        "expectancy_r": pm.expectancy_r,
                        "profit_factor": pm.profit_factor,
                        "max_drawdown_r": pm.max_drawdown_r,
                        "sharpe_ratio": pm.sharpe_ratio,
                        "net_profit_r": pm.net_profit_r,
                        "data_source": pm.data_source,
                    }
                )
            if r and r.multiple_testing:
                mt = r.multiple_testing
                row.update(
                    {
                        "total_tests": mt.total_tests,
                        "correction_method": mt.correction_method,
                        "pbo": mt.pbo,
                        "dsr": mt.dsr,
                    }
                )
            rows.append(row)
        return rows

    def get_historical_config(self, experiment_id: str) -> Optional[ExperimentConfig]:
        e = self.get_experiment(experiment_id)
        if e is None:
            return None
        return e.config



