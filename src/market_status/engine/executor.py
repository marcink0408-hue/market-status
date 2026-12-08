"""Wykonywanie strategii — uruchamianie wybranych strategii na danych rynkowych.

Oddziela wykonanie strategii od koordynacji analizy. Umożliwia
uruchomienie pojedynczej strategii lub wszystkich dla danego instrumentu.
"""

from __future__ import annotations

from typing import Optional

import pandas as pd

from ..contracts import IndicatorResult, StrategyInput, StrategyResult
from ..indicators.calculations import add_all_indicators
from ..market.context import build_market_context
from ..market.structure import build_market_structure
from ..strategies.registry import registry as strategy_registry


class StrategyExecutor:
    """Wykonuje strategie na przygotowanych danych rynkowych."""

    def __init__(self, df_d1: pd.DataFrame):
        self._df = pd.DataFrame(df_d1)
        self._df_ind = add_all_indicators(self._df)

    def execute(
        self,
        symbol: str,
        strategy_id: Optional[str] = None,
    ) -> list[StrategyResult]:
        """Wykonuje strategię (lub wszystkie) dla danego symbolu.

        Jeśli strategy_id jest None — wykonuje wszystkie zarejestrowane strategie.
        """
        # Kontekst i struktura z przygotowanych danych
        market_context = build_market_context(symbol, self._df_ind)
        market_structure = build_market_structure(symbol, self._df_ind)

        indicator_results: list[IndicatorResult] = []
        for col in ("ema20", "ema50", "sma50", "sma200", "atr14", "rsi2"):
            if col in self._df_ind.columns:
                val = self._df_ind[col].iloc[-1]
                if pd.notna(val):
                    indicator_results.append(
                        IndicatorResult(name=col, timeframe="D1", value=float(val), is_valid=True)
                    )

        strategy_input = StrategyInput(
            symbol=symbol,
            market_context=market_context,
            market_structure=market_structure,
            indicators=indicator_results,
        )

        if strategy_id is not None:
            strategy = strategy_registry.get(strategy_id)
            if strategy is None:
                return []
            return [strategy.evaluate(strategy_input)]

        return strategy_registry.evaluate_all(symbol, strategy_input)