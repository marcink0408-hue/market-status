"""Generowanie raportów badawczych — warstwa RESEARCH.

Przygotowuje struktury danych raportów na podstawie eksperymentu i jego wyniku.
Raport jasno odróżnia wynik historyczny od dowodu przewagi statystycznej.

Nie tworzy interfejsu frontendowego ani rozbudowanego raportu wizualnego —
tylko struktury danych i mechanizm generowania. Prezentacja należy do
warstwy REPORTING, która nie podejmuje decyzji badawczych.
"""

from __future__ import annotations

from typing import Optional, Dict, Any, List

from .contracts_research import (
    Experiment,
    ExperimentResult,
    ResearchReport,
    EvidenceQualityClass,
    Hypothesis,
)


class ResearchReportGenerator:
    """Generator raportów badawczych."""

    def generate_report(
        self,
        experiment: Experiment,
        result: ExperimentResult,
        hypothesis: Optional[Hypothesis] = None,
        strategy_info: Optional[Dict[str, Any]] = None,
    ) -> ResearchReport:
        """Generuje raport badawczy z eksperymentu i jego wyniku.

        Pola raportu pokrywają wymagania punktu 12 (hipoteza, konfiguracja,
        strategia, instrumenty, okres, próba, wyniki, metryki, walidacja,
        OOS, stabilność, ostrzeżenia, ograniczenia, liczba wariantów,
        klasyfikacja, odróżnienie historycznego od statystycznego).
        """
        config = experiment.config
        pm = result.performance_metrics
        eq = result.evidence_quality

        hist_vs_stat = self._historical_vs_statistical(pm, eq, result.multiple_testing)

        return ResearchReport(
            experiment_id=experiment.experiment_id,
            hypothesis=hypothesis.to_dict() if hypothesis else None,
            experiment_config=config.to_dict(),
            strategy=strategy_info or {
                "strategy_id": config.strategy_id,
                "strategy_version": config.strategy_version,
                "params_version": config.params_version,
                "methodology_version": config.methodology_version,
            },
            instruments=list(config.instruments or []),
            period={
                "data_start": config.data_start.isoformat() if config.data_start else None,
                "data_end": config.data_end.isoformat() if config.data_end else None,
                "validation_method": config.validation_method,
            },
            sample_size={
                "n_trades": pm.n_trades,
                "n_observations": pm.n_observations,
                "n_open": pm.n_open,
            },
            basic_results={
                "win_rate": pm.win_rate,
                "expectancy_r": pm.expectancy_r,
                "profit_factor": pm.profit_factor,
                "net_profit_r": pm.net_profit_r,
                "max_drawdown_r": pm.max_drawdown_r,
            },
            metrics=pm.to_dict(),
            validation_results=result.validation.to_dict() if result.validation else None,
            out_of_sample_results=self._oos_summary(result.validation),
            stability=self._stability_summary(result.validation, result.performance_metrics),
            warnings=list(result.warnings or []),
            data_limitations=self._data_limitations(pm, result.multiple_testing),
            n_tested_variants=result.multiple_testing.total_tests,
            final_classification=eq.evidence_class,
            historical_vs_statistical=hist_vs_stat,
            notes=list(result.notes or []),
        )

    def _historical_vs_statistical(
        self,
        pm: Any,
        eq: Any,
        mt: Any,
    ) -> str:
        """Odróżnia wynik historyczny od dowodu przewagi statystycznej.

        Wynik historyczny (dodatni netto) nie jest równoważny z dowodem
        statystycznym. Dowód wymaga m.in. potwierdzenia out-of-sample,
        wystarczającej próby, niskiego overfittingu (PBO/DSR) i korekty
        wielokrotnych porównań.
        """
        historical = (
            "Wynik historyczny: "
            + (f"net_profit_r={pm.net_profit_r}, win_rate={pm.win_rate}%"
               if pm.net_profit_r is not None else "brak danych")
        )
        statistical = (
            "Dowód statystyczny: "
            + ("nieuzasadniony (brak potwierdzenia OOS / za mała próba / wysokie overfitting)"
               if eq.evidence_class not in (EvidenceQualityClass.ROBUST,)
               else "potwierdzony (klasa ROBUST)")
        )
        multiple = (
            f"Liczba przetestowanych wariantów: {mt.total_tests} — "
            f"najlepszy wynik z dużej liczby prób nie jest niezależnym dowodem skuteczności."
        )
        return f"{historical}. {statistical}. {multiple}"

    def _oos_summary(self, validation: Any) -> Optional[Dict[str, Any]]:
        if validation is None:
            return None
        hm = validation.holdout_metrics or validation.validation_metrics
        return {
            "method": validation.method,
            "is_causal": validation.is_causal,
            "lookahead_violations": validation.lookahead_violations,
            "holdout_net_profit_r": hm.net_profit_r if hm else None,
            "holdout_expectancy_r": hm.expectancy_r if hm else None,
            "notes": list(validation.notes or []),
        }

    def _stability_summary(self, validation: Any, pm: Any) -> Optional[Dict[str, Any]]:
        if validation is None:
            return None
        ref = validation.holdout_metrics or validation.validation_metrics
        return {
            "parameter_stability": validation.parameter_stability or {},
            "train_expectancy_r": (
                validation.train_metrics.expectancy_r if validation.train_metrics else None
            ),
            "validation_expectancy_r": ref.expectancy_r if ref else None,
            "pm_std_r": pm.std_r,
        }

    def _data_limitations(self, pm: Any, mt: Any) -> List[str]:
        limitations: List[str] = []
        if not pm.costs_available:
            limitations.append(
                "Brak wiarygodnych danych o kosztach transakcyjnych CFD XTB "
                "(spread, swap, prowizja, poślizg). Wynik netto to szacunek, "
                "nie rzeczywista rentowność handlu na XTB."
            )
        if pm.data_source == "yahoo_reference":
            limitations.append(
                "Dane Yahoo Finance traktowane jako dane referencyjne, nie "
                "automatycznie jako rzeczywiste ceny wykonania CFD."
            )
        if pm.n_trades < 30:
            limitations.append(
                f"Mała próba transakcji (n={pm.n_trades}) — metryki statystyczne "
                f"(Sharpe, Sortino, Calmar) mogą być niewiarygodne."
            )
        if mt.total_tests > 0 and mt.correction_method is None:
            limitations.append(
                "Przeprowadzono wiele testów bez korekty wielokrotnych porównań — "
                "ryzyko dopasowania do danych (overfitting)."
            )
        if pm.insufficient_data_reason:
            limitations.append(pm.insufficient_data_reason)
        return limitations

