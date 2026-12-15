"""Wspólny interfejs strategii — wszystkie strategie implementują ten protokół.

Strategie są niezależne: każda ma własne warunki, własny typ zlecenia,
własne parametry cyklu życia. Brak narzuconego jednolitego zachowania.
Interfejs nie narzuca jednorazowego sposobu generowania wejścia — każda
strategia deklaruje jakich danych i wskaźników wymaga, a silnik dostarcza
je przez StrategyInput.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from time import perf_counter
from typing import Optional

from ..contracts import (
    Direction,
    IndicatorResult,
    MarketContext,
    MarketStructure,
    StrategyConfig,
    StrategyExecutionStatus,
    StrategyInput,
    StrategyResult,
    Timeframe,
)


class Strategy(ABC):
    """Bazowy interfejs dla każdej strategii handlowej.

    Każda strategia deklaruje:
    - unikalny identyfikator, nazwę i wersję,
    - typ (trend, wybicie, odwrócenie, kontynuacja, poziomy, formacje),
    - obsługiwane instrumenty lub klasy instrumentów,
    - wymagane interwały, dane i wskaźniki,
    - własne reguły i parametry.
    """

    @property
    @abstractmethod
    def strategy_id(self) -> str:
        """Unikalny identyfikator strategii (np. 'trend_d1', 'breakout_donchian')."""
        ...

    @property
    @abstractmethod
    def strategy_name(self) -> str:
        """Czytelna nazwa strategii wyświetlana w UI."""
        ...

    @property
    @abstractmethod
    def version(self) -> str:
        """Wersja strategii (semantyczna, np. '1.0.0')."""
        ...

    @property
    @abstractmethod
    def strategy_type(self) -> str:
        """Typ strategii z rodziny StrategyType (TREND / BREAKOUT / REVERSAL / CONTINUATION / LEVELS / PATTERN)."""
        ...

    @property
    @abstractmethod
    def evidence_status(self) -> str:
        """Status dowodowy: KANDYDAT lub OBSERWACJA."""
        ...

    @property
    @abstractmethod
    def supported_instruments(self) -> Optional[list[str]]:
        """Obsługiwane instrumenty (None = wszystkie z rejestru)."""
        ...

    @property
    @abstractmethod
    def supported_classes(self) -> Optional[list[str]]:
        """Obsługiwane klasy instrumentów (None = wszystkie)."""
        ...

    @property
    @abstractmethod
    def required_timeframes(self) -> list[str]:
        """Wymagane interwały danych (np. ['D1', 'W1', 'MN1'])."""
        ...

    @property
    @abstractmethod
    def required_indicators(self) -> list[str]:
        """Wymagane wskaźniki techniczne (nazwy, np. ['EMA20', 'ATR14'])."""
        ...

    @property
    @abstractmethod
    def required_data(self) -> list[str]:
        """Wymagane źródła/zbiory danych (np. ['ohlc_d1'])."""
        ...

    @property
    @abstractmethod
    def params(self) -> dict:
        """Własne parametry i reguły strategii."""
        ...

    @property
    @abstractmethod
    def enabled(self) -> bool:
        """Czy strategia jest aktywna i brana pod uwagę przez silnik."""
        ...

    def config(self) -> StrategyConfig:
        """Buduje konfigurację strategii na podstawie deklaracji interfejsu."""
        return StrategyConfig(
            strategy_id=self.strategy_id,
            strategy_name=self.strategy_name,
            version=self.version,
            strategy_type=self.strategy_type,
            enabled=self.enabled,
            supported_instruments=self.supported_instruments,
            supported_classes=self.supported_classes,
            required_timeframes=list(self.required_timeframes),
            required_indicators=list(self.required_indicators),
            required_data=list(self.required_data),
            params=dict(self.params),
        )

    def is_applicable(self, symbol: str) -> bool:
        """Czy strategia może być stosowana dla danego instrumentu.

        Domyślna implementacja sprawdza supported_instruments i supported_classes.
        """
        if not self.enabled:
            return False
        if self.supported_instruments is not None and symbol not in self.supported_instruments:
            return False
        # Klasy sprawdzane są przez rejestr/silnik przy connaissances instrumentu;
        # tutaj zwracamy True gdy nie ma ograniczenia na poziomie symbolu.
        return True

    def check_requirements(
        self,
        available_timeframes: list[str],
        available_indicators: list[str],
    ) -> list[str]:
        """Zwraca listę brakujących wymagań (interwały/wskaźniki) lub pustą listę."""
        missing: list[str] = []
        available_tf = {tf.upper() for tf in available_timeframes}
        available_ind = {ind.lower() for ind in available_indicators}
        for tf in self.required_timeframes:
            if tf.upper() not in available_tf:
                missing.append(f"timeframe:{tf}")
        for ind in self.required_indicators:
            if ind.lower() not in available_ind:
                missing.append(f"indicator:{ind}")
        return missing

    @abstractmethod
    def evaluate(self, inputs: StrategyInput) -> StrategyResult:
        """Ocena strategii dla danego instrumentu i danych wejściowych.

        Zwraca StrategyResult z kierunkiem, zgodnością warunków i opcjonalnym sygnałem.
        Nie modyfikuje obiektu wejściowego. W przypadku błędu technicznego strategia
        powinna rzucić wyjątek — silnik sam nada status STRATEGY_ERROR.
        """
        ...

    def timed_evaluate(self, inputs: StrategyInput) -> tuple[StrategyResult, float]:
        """Wykonuje evaluate() mierząc czas (ms). Domyślna implementacja."""
        start = perf_counter()
        result = self.evaluate(inputs)
        elapsed_ms = (perf_counter() - start) * 1000.0
        return result, elapsed_ms


class StrategyCondition:
    """Pojedynczy warunek strategii z wagą i opisem."""

    def __init__(
        self,
        name: str,
        met: bool,
        weight: float,
        direction: Optional[str] = None,
        description: Optional[str] = None,
    ):
        self.name = name
        self.met = met
        self.weight = weight
        self.direction = direction
        self.description = description

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "met": self.met,
            "weight": self.weight,
            "direction": self.direction,
            "description": self.description,
        }


def calculate_conformity(conditions: list[StrategyCondition]) -> dict:
    """Oblicza zgodność % z warunków stratetgii podzielonych po kierunku.

    Zwraca słownik: {'LONG': pct, 'SHORT': pct, 'best_direction': ..., 'best_pct': ..., 'missing': ...}
    """
    long_conditions = [c for c in conditions if c.direction in (None, "LONG")]
    short_conditions = [c for c in conditions if c.direction in (None, "SHORT")]

    long_met_weight = sum(c.weight for c in long_conditions if c.met)
    long_total_weight = sum(c.weight for c in long_conditions)
    short_met_weight = sum(c.weight for c in short_conditions if c.met)
    short_total_weight = sum(c.weight for c in short_conditions)

    long_pct = (long_met_weight / long_total_weight * 100.0) if long_total_weight > 0 else 0.0
    short_pct = (short_met_weight / short_total_weight * 100.0) if short_total_weight > 0 else 0.0

    missing: Optional[str] = None
    if long_pct >= short_pct:
        best_direction = "LONG"
        best_pct = long_pct
        unmet = [c for c in long_conditions if not c.met]
        missing = unmet[0].name if unmet else None
    else:
        best_direction = "SHORT"
        best_pct = short_pct
        unmet = [c for c in short_conditions if not c.met]
        missing = unmet[0].name if unmet else None

    return {
        "LONG": round(long_pct, 2),
        "SHORT": round(short_pct, 2),
        "best_direction": best_direction,
        "best_pct": round(best_pct, 2),
        "missing": missing,
    }