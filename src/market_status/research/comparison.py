"""Porównywanie wersji strategii — warstwa RESEARCH.

Umożliwia porównanie:
- różnych strategii,
- różnych wersji tej samej strategii,
- różnych parametrów,
- różnych instrumentów,
- różnych interwałów,
- różnych okresów,
- różnych metod walidacji.

Porównanie uwzględnia identyczność/różnice zbiorów danych, okresu, metodologii,
kosztów, wielkości próby i istotne ograniczenia. Nie przedstawia dwóch wyników
jako bezpośrednio porównywalnych, jeśli różnią się warunkami badania.

Wskazuje, która zmiana w strategii spowodowała zmianę wyniku, o ile eksperyment
pozwala to ustalić (różni się tylko jeden parametr / wersja).

Opiera się na ResearchRegistry (compare_experiments) — nie duplikuje logiki.
"""

from __future__ import annotations

from typing import Optional, List, Dict, Any
from dataclasses import dataclass

from .contracts_research import Experiment, ExperimentResult, PerformanceMetrics
from .registry import ResearchRegistry


@dataclass
class ComparisonResult:
    """Wynik porównania dwóch lub więcej eksperymentów."""

    experiment_ids: List[str]
    rows: List[Dict[str, Any]]
    comparable: bool
    comparability_notes: List[str]
    key_differences: List[str]
    impact_on_result: Optional[str]
    best_by_evidence: Optional[str]
    best_by_metric: Optional[str]


class StrategyComparison:
    """Porównuje eksperymenty badawcze."""

    def __init__(self, registry: Optional[ResearchRegistry] = None):
        self.registry = registry or ResearchRegistry()

    def compare(self, experiment_ids: List[str]) -> ComparisonResult:
        """Porównuje wyniki wybranych eksperymentów.

        Ocena comparability: eksperymenty są bezpośrednio porównywalne gdy
        mają takie same instrumenty, interwały, zakres danych, metodę walidacji
        i konfigurację kosztów — różnią się co najwyżej jednym parametrem
        (wersją strategii lub params_version).
        """
        rows = self.registry.compare_experiments(experiment_ids)
        experiments: List[Optional[Experiment]] = [
            self.registry.get_experiment(eid) for eid in experiment_ids
        ]

        comparability_notes: List[str] = []
        comparable = True
        key_differences: List[str] = []

        configs = [e.config if e is not None else None for e in experiments]

        if len(configs) >= 2:
            first = configs[0]
            for c in configs[1:]:
                if c is None or first is None:
                    continue
                if c.instruments != first.instruments:
                    comparable = False
                    comparability_notes.append(
                        f"Różne instrumenty: {first.instruments} vs {c.instruments}"
                    )
                    key_differences.append("instrumenty")
                if c.timeframes != first.timeframes:
                    comparable = False
                    comparability_notes.append(
                        f"Różne interwały: {first.timeframes} vs {c.timeframes}"
                    )
                    key_differences.append("interwały")
                if (c.data_start, c.data_end) != (first.data_start, first.data_end):
                    comparable = False
                    comparability_notes.append(
                        f"Różny zakres danych: {first.data_start}-{first.data_end} vs "
                        f"{c.data_start}-{c.data_end}"
                    )
                    key_differences.append("zakres danych")
                if c.validation_method != first.validation_method:
                    comparable = False
                    comparability_notes.append(
                        f"Różna metoda walidacji: {first.validation_method} vs "
                        f"{c.validation_method}"
                    )
                    key_differences.append("metoda walidacji")
                if c.cost_config != first.cost_config:
                    comparable = False
                    comparability_notes.append(
                        "Różna konfiguracja kosztów transakcyjnych"
                    )
                    key_differences.append("koszty transakcyjne")

            # Różnice w strategii / parametrach (dozwolone — przedmiot porównania).
            if any(c.strategy_id != first.strategy_id for c in configs if c):
                key_differences.append("strategia (strategy_id)")
            if any(c.strategy_version != first.strategy_version for c in configs if c):
                key_differences.append("wersja strategii")
            if any(c.params_version != first.params_version for c in configs if c):
                key_differences.append("wersja parametrów")
            if any(c.methodology_version != first.methodology_version for c in configs if c):
                key_differences.append("wersja metodologii")

        # Wniosek co spowodowało zmianę wyniku: tylko gdy różni się jedno i
        # eksperymenty są porównywalne.
        impact_on_result: Optional[str] = None
        if comparable and key_differences:
            if len(key_differences) == 1:
                impact_on_result = (
                    f"Zmiana {key_differences[0]} jest jedyną różnicą między "
                    f"eksperymentami — można przypisać zmianę wyniku tej zmianie."
                )
            else:
                impact_on_result = (
                    f"Różnią się następujące elementy: {', '.join(key_differences)}. "
                    f"Nie można jednoznacznie przypisać zmiany wyniku jednej zmianie."
                )
        elif not comparable:
            impact_on_result = (
                "Eksperymenty nie są bezpośrednio porównywalne (różne warunki badania) — "
                "różnice w wyniku mogą wynikać z warunków, a nie ze zmiany strategii."
            )

        # Najlepszy wg klasy dowodów i wg metryki (o ile porównywalne).
        best_by_evidence = None
        best_by_metric = None
        best_evidence_rank = -1
        best_metric: Optional[float] = None
        evidence_rank = {
            "REJECTED": 0, "INSUFFICIENT_DATA": 1, "RESEARCH_REQUIRED": 2,
            "UNSTABLE": 3, "PROMISING": 4, "ROBUST": 5,
        }
        for row in rows:
            if row.get("error"):
                continue
            eid = row["experiment_id"]
            ev = row.get("evidence_class")
            rank = evidence_rank.get(ev, -1)
            if rank > best_evidence_rank:
                best_evidence_rank = rank
                best_by_evidence = eid
            if comparable and row.get("expectancy_r") is not None:
                if best_metric is None or row["expectancy_r"] > best_metric:
                    best_metric = row["expectancy_r"]
                    best_by_metric = eid

        return ComparisonResult(
            experiment_ids=experiment_ids,
            rows=rows,
            comparable=comparable,
            comparability_notes=comparability_notes,
            key_differences=list(dict.fromkeys(key_differences)),
            impact_on_result=impact_on_result,
            best_by_evidence=best_by_evidence,
            best_by_metric=best_by_metric if comparable else None,
        )
