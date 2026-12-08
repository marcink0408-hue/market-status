"""Agregacja wyników strategii — osobny moduł (rebuild 3.0).

Zasady:
- nie zakłada jednakowej wagi wszystkich strategii (wagi konfigurowalne);
- nie tworzy arbitralnego scoringu 0–100 — conformity_pct pozostaje per strategia;
- zachowuje wynik każdej strategii z osobna, wersję, kierunek, poziom pewności;
- konflikty między strategiami są rejestrowane jawne, nie ukrywane uśrednianiem;
- braki danych, odrzucenia i błędy wykonania są rozdzielone;
- wynik jest wyjaśnialny (noty + gotowe pola decyzyjne).
"""

from __future__ import annotations

from typing import Optional

from ..contracts import (
    Direction,
    StrategyAggregationResult,
    StrategyExecutionResult,
    StrategyExecutionStatus,
    StrategyResult,
)


class StrategyAggregator:
    """Agreguje wyniki wykonania strategii dla jednego instrumentu."""

    def __init__(
        self,
        weights: Optional[dict[str, float]] = None,
    ):
        self.weights: dict[str, float] = dict(weights or {})

    def weight_for(self, strategy_id: str) -> float:
        return float(self.weights.get(strategy_id, 1.0))

    def aggregate(
        self,
        symbol: str,
        execution_results: list[StrategyExecutionResult],
        multi_timeframe_direction: Optional[str] = None,
        data_sufficient: bool = False,
    ) -> StrategyAggregationResult:
        """Łączy wyniki strategii w wyjaśnialny wynik agregacji."""

        successful: list[tuple[StrategyExecutionResult, StrategyResult]] = []
        errors: list[StrategyExecutionResult] = []
        missing: list[StrategyExecutionResult] = []
        skipped: list[StrategyExecutionResult] = []

        for er in execution_results:
            if er.execution_status == StrategyExecutionStatus.SUCCESS and er.result is not None:
                successful.append((er, er.result))
            elif er.execution_status == StrategyExecutionStatus.STRATEGY_ERROR:
                errors.append(er)
            elif er.execution_status == StrategyExecutionStatus.MISSING_DATA:
                missing.append(er)
            else:
                skipped.append(er)

        # ----- kierunek: konsensus, nie średnia -----
        long_strategies = [
            (er, r) for er, r in successful if r.direction == Direction.LONG
        ]
        short_strategies = [
            (er, r) for er, r in successful if r.direction == Direction.SHORT
        ]
        none_strategies = [
            (er, r) for er, r in successful if r.direction == Direction.NONE
        ]

        conflicts: list[str] = []
        direction = Direction.NONE
        if long_strategies and short_strategies:
            best_long = max(long_strategies, key=lambda t: t[1].conformity_pct)
            best_short = max(short_strategies, key=lambda t: t[1].conformity_pct)
            conflicts.append(
                f"Konflikt kierunku: {best_long[1].strategy_id} LONG "
                f"({best_long[1].conformity_pct}%) vs "
                f"{best_short[1].strategy_id} SHORT ({best_short[1].conformity_pct}%)"
            )
            direction = Direction.NONE
        elif long_strategies:
            direction = Direction.LONG
        elif short_strategies:
            direction = Direction.SHORT
        elif multi_timeframe_direction in (Direction.LONG, Direction.SHORT):
            direction = multi_timeframe_direction

        # ----- rejection reasons / missing data -----
        rejection_reasons: list[str] = []
        missing_data: list[str] = []
        for er in errors:
            rejection_reasons.append(f"{er.strategy_id}: błąd wykonania ({er.error})")
        for er in skipped:
            rejection_reasons.append(
                f"{er.strategy_id}: pominięta ({er.execution_status}) — {er.error or ''}".strip()
            )
        for er in missing:
            missing_data.extend(er.missing_requirements)
            rejection_reasons.append(
                f"{er.strategy_id}: brakujące dane ({', '.join(er.missing_requirements)})"
            )
        for er, r in successful:
            if r.rejection_reason:
                rejection_reasons.append(f"{r.strategy_id}: {r.rejection_reason}")

        # ----- gotowość / obserwacja -----
        ready_strategies = [r.strategy_id for _, r in successful if r.is_ready]
        watch_strategies = [
            r.strategy_id
            for _, r in successful
            if not r.is_ready and r.conformity_pct >= 60.0
        ]

        # ----- najlepsza strategia (wyjaśniona, nie ukryta) -----
        best_strategy_id: Optional[str] = None
        if successful:
            best = max(successful, key=lambda t: t[1].conformity_pct)
            best_strategy_id = best[1].strategy_id

        # ----- poziom pewności (jakościowy, wyjaśnialny) -----
        confidence = self._confidence(
            successful, long_strategies, short_strategies,
            errors, missing, skipped, data_sufficient, conflicts,
        )

        notes: list[str] = []
        if direction != Direction.NONE:
            n = len(long_strategies) if direction == Direction.LONG else len(short_strategies)
            notes.append(f"Kierunek {direction} poparty przez {n} strategię(ie/je).")
        if conflicts:
            notes.append("Konflikt między strategiami — brak jednostronnego kierunku.")
        if not data_sufficient:
            notes.append("Dane niewystarczające — wynik agregacji ograniczony.")
        if errors:
            notes.append(f"{len(errors)} strategia(ie) z błędem technicznym (nie NO_SIGNAL).")
        if missing:
            notes.append(f"{len(missing)} strategia(ie) z brakiem wymaganych danych.")
        if ready_strategies:
            notes.append(f"READY: {', '.join(ready_strategies)}.")

        return StrategyAggregationResult(
            symbol=symbol,
            direction=direction,
            confidence=confidence,
            execution_results=list(execution_results),
            conflicts=conflicts,
            rejection_reasons=rejection_reasons,
            missing_data=list(dict.fromkeys(missing_data)),
            ready_strategies=ready_strategies,
            watch_strategies=watch_strategies,
            best_strategy_id=best_strategy_id,
            notes=notes,
        )

    @staticmethod
    def _confidence(
        successful, long_strategies, short_strategies,
        errors, missing, skipped, data_sufficient, conflicts,
    ) -> str:
        """Jakościowy poziom pewności zbiorczych dowodów (NONE/LOW/MEDIUM/HIGH)."""
        if conflicts:
            return "LOW"
        if not data_sufficient:
            return "LOW"
        if not successful:
            return "NONE"
        ready = [r for _, r in successful if r.is_ready]
        strong = [
            r for _, r in successful
            if r.conformity_pct >= 80.0 and r.evidence_status == "KANDYDAT"
        ]
        agreeing = long_strategies if long_strategies else short_strategies
        if ready and len(agreeing) >= 1:
            return "HIGH"
        if strong:
            return "HIGH"
        if len(agreeing) >= 2:
            return "MEDIUM"
        if agreeing and agreeing[0][1].conformity_pct >= 60.0:
            return "MEDIUM"
        if errors or missing:
            return "LOW"
        return "LOW"