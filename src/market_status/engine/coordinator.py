"""Koordynator analizy — orchestrator całego przepływu danych przez warstwy.

Łączy DATA → MARKET → INDICATORS → STRATEGIES → SIGNALS w jeden proces.
Każdy instrument jest przetwarzany niezależnie; błąd jednego nie przerywa reszty.
"""

from __future__ import annotations

from typing import Optional

import pandas as pd

from ..contracts import (
    Candle,
    EngineStatus,
    IndicatorResult,
    MarketAnalysis,
    StrategyInput,
)
from ..data.provider import DataProvider, FetchResult
from ..data.quality import assess_quality
from ..data.registry import get_instrument, list_symbols
from ..indicators.calculations import add_all_indicators
from ..market.context import build_market_context
from ..market.structure import build_market_structure
from ..strategies.registry import registry as strategy_registry


class AnalysisCoordinator:
    """Koordynuje analizę dla listy instrumentów.

    Przepływ dla każdego instrumentu:
    1. DATA: pobranie OHLC + ocena jakości
    2. INDICATORS: obliczenie wskaźników
    3. MARKET: kontekst (D1) + struktura (H4)
    4. STRATEGIES: ocena wszystkich zarejestrowanych strategii
    5. Agregacja: MarketAnalysis per instrument
    """

    def __init__(self, provider: DataProvider, symbols: Optional[list[str]] = None):
        self.provider = provider
        self.symbols = symbols or list_symbols()

    def _candles_to_dataframe(self, candles: list[Candle]):
        import pandas as pd

        if not candles:
            return pd.DataFrame(columns=["open", "high", "low", "close", "volume"])
        rows = [
            {
                "timestamp": c.timestamp,
                "open": c.open,
                "high": c.high,
                "low": c.low,
                "close": c.close,
                "volume": c.volume,
            }
            for c in candles
        ]
        df = pd.DataFrame(rows)
        df = df.sort_values("timestamp")
        df = df.set_index("timestamp")
        if isinstance(df.index, pd.DatetimeIndex) and df.index.tz is not None:
            df.index = df.index.tz_convert("UTC").tz_localize(None)
        return df

    def analyze_symbol(self, symbol: str) -> MarketAnalysis:
        """Przeprowadza pełną analizę dla jednego instrumentu."""
        instrument = get_instrument(symbol)
        if instrument is None:
            return MarketAnalysis(
                symbol=symbol,
                xtb_symbol=symbol,
                group="",
                engine_status="DATA_ERROR",
                error=f"Nieznany instrument: {symbol}",
            )

        # Krok 1: DATA — pobranie OHLC (D1) i ocena jakości
        result: FetchResult = self.provider.fetch_candles(
            instrument.instrument_id, "D1"
        )
        if result.error or not result.candles:
            return MarketAnalysis(
                symbol=symbol,
                xtb_symbol=instrument.xtb_symbol,
                group=instrument.group,
                engine_status=EngineStatus.DATA_ERROR,
                error=result.error or "Brak danych D1",
            )
        df = self._candles_to_dataframe(result.candles)
        quality = assess_quality(df, symbol, timeframe="D1")
        if not quality.is_complete:
            return MarketAnalysis(
                symbol=symbol,
                xtb_symbol=instrument.xtb_symbol,
                group=instrument.group,
                engine_status=EngineStatus.DATA_ERROR,
                error=quality.error or "Dane D1 niekompletne",
            )

        # Krok 2: INDICATORS — obliczenie wskaźników
        df_ind = add_all_indicators(df)

        # Krok 3: MARKET — kontekst D1 i struktura W1 (W1 jako struktura większego interwału)
        market_context = build_market_context(symbol, df_ind, data_quality=quality)
        market_structure = build_market_structure(symbol, df_ind)

        # Krok 4: STRATEGIES — ocena wszystkich strategii
        from ..contracts import IndicatorResult, StrategyInput

        indicator_results: list[IndicatorResult] = []
        for col in ("ema20", "ema50", "sma50", "sma200", "atr14", "rsi2"):
            if col in df_ind.columns:
                val = df_ind[col].iloc[-1]
                import math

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

        execution_results = strategy_registry.evaluate_all(
            symbol,
            strategy_input,
            available_timeframes=["D1"],
            available_indicators=[ir.name for ir in indicator_results],
        )
        strategy_results = [
            er.result
            for er in execution_results
            if er.execution_status == "SUCCESS" and er.result is not None
        ]
        best = strategy_registry.best_strategy(strategy_results)

        # Krok 5: Agregacja do MarketAnalysis
        last_close = market_context.last_close or 0.0
        atr_val = market_context.atr
        atr_pct = market_context.atr_pct

        return MarketAnalysis(
            symbol=symbol,
            xtb_symbol=instrument.xtb_symbol,
            group=instrument.group,
            price=last_close,
            atr=atr_val,
            atr_pct=atr_pct,
            market_context=market_context,
            market_structure=market_structure,
            strategy_results=strategy_results,
            best_strategy_id=best.strategy_id if best else None,
            engine_status=EngineStatus.OK,
        )

    def analyze_all(self) -> list[MarketAnalysis]:
        """Przeprowadza analizę dla wszystkich symboli.

        Błąd jednego instrumentu nie przerywa pozostałych.
        """
        results: list[MarketAnalysis] = []
        for symbol in self.symbols:
            try:
                result = self.analyze_symbol(symbol)
                results.append(result)
            except Exception as exc:  # noqa: BLE001
                results.append(
                    MarketAnalysis(
                        symbol=symbol,
                        xtb_symbol=symbol,
                        group="",
                        engine_status=EngineStatus.FAILED,
                        error=f"Wyjątek: {exc}",
                    )
                )
        return results