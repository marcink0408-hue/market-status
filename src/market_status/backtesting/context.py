"""Kontekst historyczny dla backtestingu (rebuild 3.0).

Udostępnia strategii wyłącznie dane znane w danym historycznym momencie t
(zamknięta świeca t i starsze). Wszystkie obliczenia są przyczynowe — brak
dostępu do przyszłych świec, brak używania niezamkniętej świecy w detekcji,
brak przesuwania sygnałów w czasie.

Strategia nie posiada osobnej implementacji reguł dla backtestu — używa
tych samych klas `Strategy` i tego samego `StrategyInput` co produkcja.
"""

from __future__ import annotations

from typing import Optional

import pandas as pd

from ..contracts import (
    Candle,
    IndicatorResult,
    MarketContext,
    MarketStructure,
    StrategyInput,
)
from ..indicators.calculations import add_all_indicators
from ..indicators.framework import IndicatorEngine, default_indicator_engine
from ..backtesting.lookahead import is_causal_index_access


class HistoricalDataContext:
    """Dostęp do danych historycznych ograniczony do momentu t (przyczynowo).

    index = pozycja ostatniej znanej (zamkniętej) świecy.
    """

    def __init__(
        self,
        df: pd.DataFrame,
        indicator_engine: Optional[IndicatorEngine] = None,
    ):
        self._df = df.sort_index()
        self._indicator_engine = indicator_engine or default_indicator_engine()

    def data_available_at(self, index: int) -> pd.DataFrame:
        """Zwraca kopię ramki z danymi znanymi w momencie zamknięcia świecy index.

        Świeca index+1 i późniejsze są niedostępne (guard lookahead).
        """
        if not is_causal_index_access(self._df, index, len(self._df) - 1):
            raise IndexError(
                f"Indeks {index} wykracza poza znane dane (max {len(self._df) - 1})"
            )
        return self._df.iloc[: index + 1].copy()

    def last_bar(self, index: int) -> Optional[dict]:
        """Ostatnia znana świeca jako słownik (bez wartości z przyszłości)."""
        df = self.data_available_at(index)
        if df.empty:
            return None
        row = df.iloc[-1]
        return {
            "timestamp": row.name,
            "open": float(row["open"]),
            "high": float(row["high"]),
            "low": float(row["low"]),
            "close": float(row["close"]),
            "volume": float(row["volume"]) if "volume" in df.columns and pd.notna(row["volume"]) else None,
        }

    def build_strategy_input_at(
        self,
        index: int,
        symbol: str,
        market_context: MarketContext,
        market_structure: MarketStructure,
        timeframes_available: Optional[list[str]] = None,
    ) -> StrategyInput:
        """Buduje StrategyInput wyłącznie z danych dostępnych w momencie t.

        Wskaźniki liczony są na przyciętej ramce (dane do index włącznie),
        co gwarantuje brak lookahead bias.
        """
        timeframes_available = timeframes_available or ["D1"]
        df_t = self.data_available_at(index)
        df_ind = add_all_indicators(df_t)

        indicator_results: list[IndicatorResult] = []
        for col in ("ema20", "ema50", "sma50", "sma200", "atr14", "rsi2"):
            if col in df_ind.columns:
                val = df_ind[col].iloc[-1]
                if pd.notna(val):
                    indicator_results.append(
                        IndicatorResult(name=col, timeframe="D1", value=float(val), is_valid=True)
                    )

        candles: list[Candle] = []
        for ts, row in df_t.iterrows():
            candles.append(
                Candle(
                    instrument_id=symbol,
                    timeframe="D1",
                    timestamp=ts.to_pydatetime() if hasattr(ts, "to_pydatetime") else pd.Timestamp(ts).to_pydatetime(),
                    open=float(row["open"]),
                    high=float(row["high"]),
                    low=float(row["low"]),
                    close=float(row["close"]),
                    volume=float(row["volume"]) if "volume" in df_t.columns and pd.notna(row["volume"]) else None,
                    source="backtest",
                )
            )

        return StrategyInput(
            symbol=symbol,
            market_context=market_context,
            market_structure=market_structure,
            indicators=indicator_results,
            candles_d1=candles,
            candles_w1=[],
            candles_mn1=[],
        )