"""Rejestr strategii — centralny katalog wszystkich zarejestrowanych strategii.

Umożliwia rejestrację, usuwanie, pobieranie po ID, filtrowanie po instrumencie
i interwale oraz sprawdzanie wymaganych danych. Nie ma powielania rejestrów.
Rejestr jest niezależny od konkretnych implementacji strategii — operuje na
interfejsie Strategy i przechowuje konfiguracje (StrategyConfig).
"""

from __future__ import annotations

from time import perf_counter
from typing import Optional

from ..contracts import (
    Instrument,
    StrategyConfig,
    StrategyExecutionResult,
    StrategyExecutionStatus,
    StrategyResult,
    Timeframe,
)
from .interface import Strategy


class StrategyRegistry:
    """Rejestr strategii — centralny katalog z konfiguracjami i wersjami."""

    def __init__(self, instrument_registry=None):
        self._strategies: dict[str, Strategy] = {}
        self._configs: dict[str, StrategyConfig] = {}
        # Opcjonalny rejestr instrumentów — używany do weryfikacji supported_classes.
        self._instrument_registry = instrument_registry

    # ------------------------------------------------------------------ #
    # Rejestracja i konfiguracja
    # ------------------------------------------------------------------ #

    def register(self, strategy: Strategy) -> None:
        """Rejestruje strategię w rejestrze.

        Wykrywa powielone identyfikatory i odrzuca je błędem — rejestr
        nigdy cicho nie nadpisuje istniejącej strategii.
        """
        if strategy.strategy_id in self._strategies:
            raise ValueError(
                f"Strategia o identyfikatorze już zarejestrowana: {strategy.strategy_id}"
            )
        self._strategies[strategy.strategy_id] = strategy
        self._configs[strategy.strategy_id] = strategy.config()

    def unregister(self, strategy_id: str) -> bool:
        """Usuwa strategię z rejestru. Zwraca True gdy usunięta."""
        if strategy_id not in self._strategies:
            return False
        del self._strategies[strategy_id]
        self._configs.pop(strategy_id, None)
        return True

    def get(self, strategy_id: str) -> Optional[Strategy]:
        """Zwraca strategię po ID lub None."""
        return self._strategies.get(strategy_id)

    def get_config(self, strategy_id: str) -> Optional[StrategyConfig]:
        """Zwraca konfigurację strategii po ID lub None."""
        return self._configs.get(strategy_id)

    def list(self) -> list[Strategy]:
        """Zwraca listę wszystkich zarejestrowanych strategii."""
        return list(self._strategies.values())

    def get_active(self) -> list[Strategy]:
        """Zwraca listę aktywnych (enabled) strategii."""
        return [s for s in self._strategies.values() if s.enabled]

    # ------------------------------------------------------------------ #
    # Filtrowanie
    # ------------------------------------------------------------------ #

    def _instrument_class(self, symbol: str) -> Optional[str]:
        if self._instrument_registry is None:
            return None
        inst: Optional[Instrument] = self._instrument_registry.get(symbol)
        return inst.instrument_class if inst else None

    def filter_by_instrument(self, symbol: str) -> list[Strategy]:
        """Strategie適用ne dla danego instrumentu (aktywne i dopasowane)."""
        instrument_class = self._instrument_class(symbol)
        result: list[Strategy] = []
        for strategy in self.get_active():
            if not strategy.is_applicable(symbol):
                continue
            if (
                instrument_class is not None
                and strategy.supported_classes is not None
                and instrument_class not in strategy.supported_classes
            ):
                continue
            result.append(strategy)
        return result

    def filter_by_timeframe(self, timeframe: str) -> list[Strategy]:
        """Strategie wymagające danego interwału."""
        return [s for s in self.get_active() if timeframe in s.required_timeframes]

    def check_requirements(
        self,
        strategy_id: str,
        available_timeframes: list[str],
        available_indicators: list[str],
    ) -> list[str]:
        """Zwraca brakujące wymagania strategii lub pustą listę."""
        strategy = self.get(strategy_id)
        if strategy is None:
            return [f"strategy:{strategy_id} nie zarejestrowana"]
        return strategy.check_requirements(available_timeframes, available_indicators)

    # ------------------------------------------------------------------ #
    # Wykonanie strategii (z izolacją błędów per strategia)
    # ------------------------------------------------------------------ #

    def evaluate_all(
        self,
        symbol: str,
        inputs,
        available_timeframes: Optional[list[str]] = None,
        available_indicators: Optional[list[str]] = None,
    ) -> list[StrategyExecutionResult]:
        """Uruchamia wszystkie適用ne strategie dla danego instrumentu.

        Każda strategia ma osobny status wykonania:
        - CONFIG_SKIPPED — nie dotyczy instrumentu / wyłączona,
        - MISSING_DATA — brakujące wymagania (dane / wskaźniki / interwały),
        - STRATEGY_ERROR — błąd wykonania (wyjątek), nie zamieniany na NO_SIGNAL,
        - SUCCESS — wykonana poprawnie; wynik merytoryczny może sygnalizować NO_SIGNAL.

        Błąd jednej strategii nie przerywa pozostałych.
        """
        available_timeframes = available_timeframes or []
        available_indicators = available_indicators or []
        results: list[StrategyExecutionResult] = []

        for strategy in self.filter_by_instrument(symbol):
            start = perf_counter()

            if not strategy.enabled:
                results.append(
                    StrategyExecutionResult(
                        strategy_id=strategy.strategy_id,
                        strategy_name=strategy.strategy_name,
                        strategy_version=strategy.version,
                        symbol=symbol,
                        execution_status=StrategyExecutionStatus.CONFIG_SKIPPED,
                        error="Strategia wyłączona lub nie dotyczy instrumentu",
                        computation_time_ms=(perf_counter() - start) * 1000.0,
                    )
                )
                continue

            missing = strategy.check_requirements(available_timeframes, available_indicators)
            if missing:
                results.append(
                    StrategyExecutionResult(
                        strategy_id=strategy.strategy_id,
                        strategy_name=strategy.strategy_name,
                        strategy_version=strategy.version,
                        symbol=symbol,
                        execution_status=StrategyExecutionStatus.MISSING_DATA,
                        missing_requirements=missing,
                        error="Brak wymaganych danych lub wskaźników: " + ", ".join(missing),
                        computation_time_ms=(perf_counter() - start) * 1000.0,
                    )
                )
                continue

            try:
                result, elapsed_ms = strategy.timed_evaluate(inputs)
                results.append(
                    StrategyExecutionResult(
                        strategy_id=strategy.strategy_id,
                        strategy_name=strategy.strategy_name,
                        strategy_version=strategy.version,
                        symbol=symbol,
                        execution_status=StrategyExecutionStatus.SUCCESS,
                        result=result,
                        computation_time_ms=elapsed_ms,
                    )
                )
            except Exception as exc:  # noqa: BLE001 — błąd jednej strategii nie zatrzymuje silnika
                results.append(
                    StrategyExecutionResult(
                        strategy_id=strategy.strategy_id,
                        strategy_name=strategy.strategy_name,
                        strategy_version=strategy.version,
                        symbol=symbol,
                        execution_status=StrategyExecutionStatus.STRATEGY_ERROR,
                        error=f"Błąd wykonania strategii: {exc}",
                        computation_time_ms=(perf_counter() - start) * 1000.0,
                    )
                )

        return results

    def best_strategy(self, results: list[StrategyResult]) -> Optional[StrategyResult]:
        """Zwraca strategię z najwyższą zgodnością (remis: KANDYDAT przed OBSERWACJA)."""
        if not results:
            return None

        def sort_key(r: StrategyResult):
            evidence_rank = 0 if r.evidence_status == "KANDYDAT" else 1
            return (-r.conformity_pct, evidence_rank)

        return sorted(results, key=sort_key)[0]


# Globalna instancja rejestru — używana przez warstwę ENGINE
registry = StrategyRegistry()