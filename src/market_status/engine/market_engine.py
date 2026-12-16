"""Centralny silnik analityczny Market Status (rebuild 3.0).

Koordynuje cały proces analizy instrumentu:

1. pobranie konfiguracji instrumentu (rejestr DATA),
2. pobranie danych z warstwy DATA (D1, W1, MN1),
3. ocena jakości i kompletności danych,
4. przygotowanie kontekstu rynku (MARKET),
5. obliczenie wskaźników (INDICATORS, cache per przebieg),
6. uruchomienie zarejestrowanych strategii (STRATEGIES, izolacja błędów),
7. zebranie wyników strategii,
8. ocena i agregacja wyników (osobny moduł agregacji),
9. przekazanie danych do kolejnych warstw (MarketEngine nie przejmuje ich odpowiedzialności),
10. wygenerowanie raportu przebiegu (EngineRunReport).

Silnik obsługuje pojedynczy instrument oraz serię instrumentów. Awaria analizy
jednego instrumentu nie zatrzymuje pozostałych.

Nie zawiera własnych reguł handlowych — te należą do strategii.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional
from uuid import uuid4

import pandas as pd

from ..contracts import (
    Candle,
    DataQuality,
    EngineRunReport,
    EngineStatus,
    IndicatorResult,
    MarketAnalysis,
    MarketContext,
    MarketStructure,
    StrategyInput,
    Timeframe,
)
from ..data.provider import DataProvider, FetchResult
from ..data.quality import assess_quality
from ..data.registry import DEFAULT_REGISTRY, InstrumentRegistry
from ..indicators.calculations import add_all_indicators
from ..indicators.framework import IndicatorEngine, default_indicator_engine
from ..indicators.setup_stages import compute_setup_states, SetupStage, SetupDirection, stage_label_pl, stage_color
from ..market.context import build_market_context
from ..market.multi_timeframe import MultiTimeframeAnalyzer
from ..market.structure import build_market_structure
from ..strategies.registry import StrategyRegistry, registry as default_strategy_registry
from ..signals.manager import SignalManager
from .strategy_aggregation import StrategyAggregator


def _candles_to_dataframe(candles: list[Candle]) -> pd.DataFrame:
    """Konwertuje listę Candle na ramkę pandas z indeksem czasowym (UTC)."""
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


class MarketEngine:
    """Centralny silnik analizy — koordynuje moduły, nie przejmuje ich odpowiedzialności.

    Wersja silnika jest stała dla całej klasy (engine_version w raporcie).
    """

    VERSION = "3.0.0-clean"

    def __init__(
        self,
        provider: DataProvider,
        instrument_registry: Optional[InstrumentRegistry] = None,
        strategy_registry: Optional[StrategyRegistry] = None,
        indicator_engine: Optional[IndicatorEngine] = None,
        aggregator: Optional[StrategyAggregator] = None,
        multi_timeframe_analyzer: Optional[MultiTimeframeAnalyzer] = None,
        signal_manager: Optional[SignalManager] = None,
    ):
        self.provider = provider
        self.instrument_registry = instrument_registry or DEFAULT_REGISTRY
        # Rejestr strategii otrzymuje rejestr instrumentów do weryfikacji klas.
        self.strategy_registry = strategy_registry or default_strategy_registry
        if self.strategy_registry._instrument_registry is None:
            self.strategy_registry._instrument_registry = self.instrument_registry
        self.indicator_engine = indicator_engine or default_indicator_engine()
        self.aggregator = aggregator or StrategyAggregator()
        self.multi_timeframe = multi_timeframe_analyzer or MultiTimeframeAnalyzer()
        self.signal_manager = signal_manager or SignalManager()

    # ------------------------------------------------------------------ #
    # Pojedynczy instrument
    # ------------------------------------------------------------------ #

    def analyze(self, symbol: str) -> MarketAnalysis:
        """Pełna analiza jednego instrumentu.

        Błąd na dowolnym etapie zwraca MarketAnalysis z engine_status != OK
        — nie rzuca wyjątku (awaria jednego instrumentu nie zatrzymuje silnika).
        """
        instrument = self.instrument_registry.get(symbol)
        if instrument is None:
            return MarketAnalysis(
                symbol=symbol,
                xtb_symbol=symbol,
                group="",
                market_context=MarketContext(symbol=symbol, timeframe=Timeframe.D1, error=f"Nieznany instrument: {symbol}"),
                market_structure=MarketStructure(symbol=symbol, timeframe=Timeframe.W1, error=f"Nieznany instrument: {symbol}"),
                engine_status=EngineStatus.DATA_ERROR,
                error=f"Nieznany instrument w rejestrze: {symbol}",
            )

        try:
            return self._analyze_symbol(instrument)
        except Exception as exc:  # noqa: BLE001 — awaria jednego instrumentu nie zatrzymuje silnika
            return MarketAnalysis(
                symbol=symbol,
                xtb_symbol=instrument.xtb_symbol,
                group=instrument.group,
                market_context=MarketContext(symbol=symbol, timeframe=Timeframe.D1, error=f"Wyjątek: {exc}"),
                market_structure=MarketStructure(symbol=symbol, timeframe=Timeframe.W1, error=f"Wyjątek: {exc}"),
                engine_status=EngineStatus.FAILED,
                error=f"Wyjątek podczas analizy: {exc}",
            )

    def _analyze_symbol(self, instrument) -> MarketAnalysis:
        symbol = instrument.symbol
        timeframes = list(instrument.intervals or [Timeframe.D1])

        # Krok 1-2: DATA — pobranie OHLC per interwał
        dfs: dict[str, pd.DataFrame] = {}
        candles_by_tf: dict[str, list[Candle]] = {}
        qualities: dict[str, DataQuality] = {}

        for tf in timeframes:
            result: FetchResult = self.provider.fetch_candles(
                instrument.instrument_id, tf
            )
            if result.error or not result.candles:
                qualities[tf] = DataQuality(
                    symbol=symbol,
                    timeframe=tf,
                    bars_count=0,
                    min_bars_required=250,
                    is_complete=False,
                    error=result.error or "Brak danych",
                )
                continue
            candles_by_tf[tf] = result.candles
            df = _candles_to_dataframe(result.candles)
            dfs[tf] = df
            qualities[tf] = assess_quality(df, symbol, tf)

        # Krok 3: ocena jakości — D1 jest warunkiem koniecznym
        d1_quality = qualities.get(Timeframe.D1)
        if Timeframe.D1 not in dfs or d1_quality is None or not d1_quality.is_complete:
            missing = ", ".join(
                [tf for tf in timeframes if tf not in dfs]
            ) or "D1"
            err_msg = f"Brak kompletnych danych ({missing})"
            return MarketAnalysis(
                symbol=symbol,
                xtb_symbol=instrument.xtb_symbol,
                group=instrument.group,
                market_context=MarketContext(
                    symbol=symbol, timeframe=Timeframe.D1, error=err_msg),
                market_structure=MarketStructure(
                    symbol=symbol, timeframe=Timeframe.W1, error=err_msg),
                engine_status=EngineStatus.DATA_ERROR,
                error=err_msg,
                data_quality_per_timeframe=qualities,
            )

        # Krok 5: INDICATORS — obliczenie wskaźników per interwał (cache per przebieg)
        self.indicator_engine.clear_run_cache()
        indicator_results: list[IndicatorResult] = []
        available_indicator_names: list[str] = []
        for tf, df in dfs.items():
            for calculator in self.indicator_engine.calculators_for_timeframe(tf):
                calc = self.indicator_engine.calculate(calculator.spec.name, df, tf)
                available_indicator_names.append(calc.name)
                indicator_results.append(
                    IndicatorResult(
                        name=calc.name,
                        timeframe=tf,
                        value=calc.value,
                        values=calc.values,
                        is_valid=calc.is_valid,
                        error=calc.error,
                    )
                )

        # Krok 4: MARKET — kontekst D1, struktura W1, kontekst MN1
        d1_df = add_all_indicators(dfs[Timeframe.D1])
        market_context = build_market_context(
            symbol, d1_df, data_quality=d1_quality
        )
        market_structure = MarketStructure(
            symbol=symbol, timeframe=Timeframe.W1
        )
        mn1_context = None
        if Timeframe.W1 in dfs:
            w1_df = add_all_indicators(dfs[Timeframe.W1])
            market_structure = build_market_structure(symbol, w1_df)
        if Timeframe.MN1 in dfs:
            mn1_df = add_all_indicators(dfs[Timeframe.MN1])
            mn1_context = build_market_context(symbol, mn1_df)

        # --- Serie wskaźników D1 dla maszyny stanów setupu i wykresu --------
        def _series(col: str) -> list[float | None]:
            if col not in d1_df.columns:
                return [None] * len(d1_df)
            return [float(v) if pd.notna(v) else None for v in d1_df[col].tolist()]

        def _dir_series(col: str) -> list[int | None]:
            if col not in d1_df.columns:
                return [None] * len(d1_df)
            return [int(v) if pd.notna(v) else None for v in d1_df[col].tolist()]

        ema200_series = _series("ema200")
        ema9_series = _series("ema9")
        ema107_series = _series("ema107")
        st_values_series = _series("st_supertrend")
        st_directions_series = _dir_series("st_direction")

        # Cena zamknięcia per świeca D1 (potrzebna do maszyny stanów)
        close_series = _series("close")

        # Oblicz stany setupu LONG/SHORT (światła drogowe)
        setup_result = compute_setup_states(
            candles=[
                {"close": close_series[i]} if i < len(close_series) else {"close": None}
                for i in range(len(d1_df))
            ],
            ema200_values=ema200_series,
            ema9_values=ema9_series,
            ema107_values=ema107_series,
            supertrend_values=st_values_series,
            supertrend_directions=st_directions_series,
        )
        long_state = setup_result["long"]
        short_state = setup_result["short"]

        def _checklist_items(state: SetupState) -> list[dict]:
            items = []
            if state.direction == SetupDirection.LONG:
                items.append({
                    "name": "SuperTrend bullish",
                    "met": state.supertrend_direction == "bullish",
                })
                items.append({
                    "name": "Przecięcie EMA 9 nad EMA 107 w górę",
                    "met": state.crossover_confirmed,
                })
                items.append({
                    "name": "Close powyżej EMA 200",
                    "met": state.close_vs_ema200_ok,
                })
            else:
                items.append({
                    "name": "SuperTrend bearish",
                    "met": state.supertrend_direction == "bearish",
                })
                items.append({
                    "name": "Przecięcie EMA 9 pod EMA 107 w dół",
                    "met": state.crossover_confirmed,
                })
                items.append({
                    "name": "Close poniżej EMA 200",
                    "met": state.close_vs_ema200_ok,
                })
            return items

        # Krok 4 cont.: analiza wielointerwałowa
        # (kierunek, konfiguracja, gotowość do wejścia, kwalifikacja transakcji)
        multi_timeframe = self.multi_timeframe.analyze(
            symbol=symbol,
            d1_context=market_context,
            w1_structure=market_structure,
            mn1_context=mn1_context,
            data_quality_per_timeframe=qualities,
        )

        # Krok 6-7: STRATEGIES — wykonanie ze statusami per strategia
        candles_d1 = candles_by_tf.get(Timeframe.D1, [])
        candles_w1 = candles_by_tf.get(Timeframe.W1, [])
        candles_mn1 = candles_by_tf.get(Timeframe.MN1, [])
        strategy_input = StrategyInput(
            symbol=symbol,
            market_context=market_context,
            market_structure=market_structure,
            indicators=indicator_results,
            candles_d1=candles_d1,
            candles_w1=candles_w1,
            candles_mn1=candles_mn1,
        )

        execution_results = self.strategy_registry.evaluate_all(
            symbol=symbol,
            inputs=strategy_input,
            available_timeframes=list(dfs.keys()),
            available_indicators=available_indicator_names,
        )

        # Krok 8: agregacja wyników (osobny moduł, bez uśredniania)
        aggregation = self.aggregator.aggregate(
            symbol=symbol,
            execution_results=execution_results,
            multi_timeframe_direction=multi_timeframe.direction,
            data_sufficient=multi_timeframe.data_sufficient,
        )

        strategy_results = [
            er.result
            for er in execution_results
            if er.execution_status == "SUCCESS" and er.result is not None
        ]

        # Krok 9-10: MarketAnalysis — dane do kolejnych warstw
        return MarketAnalysis(
            symbol=symbol,
            xtb_symbol=instrument.xtb_symbol,
            group=instrument.group,
            price=market_context.last_close,
            atr=market_context.atr,
            atr_pct=market_context.atr_pct,
            market_context=market_context,
            market_structure=market_structure,
            strategy_results=strategy_results,
            execution_results=execution_results,
            best_strategy_id=aggregation.best_strategy_id,
            engine_status=EngineStatus.OK,
            multi_timeframe=multi_timeframe,
            data_quality_per_timeframe=qualities,
            ema200_values=ema200_series,
            ema9_values=ema9_series,
            ema107_values=ema107_series,
            supertrend_values=st_values_series,
            supertrend_directions=st_directions_series,
            long_stage=long_state.stage,
            short_stage=short_state.stage,
            long_direction=long_state.direction if long_state.stage > SetupStage.NEUTRAL else None,
            short_direction=short_state.direction if short_state.stage > SetupStage.NEUTRAL else None,
            long_checklist=_checklist_items(long_state),
            short_checklist=_checklist_items(short_state),
            long_missing=long_state.missing,
            short_missing=short_state.missing,
            long_insufficient_data=long_state.insufficient_data,
            short_insufficient_data=short_state.insufficient_data,
            long_next_condition=long_state.next_condition,
            short_next_condition=short_state.next_condition,
        )

    # ------------------------------------------------------------------ #
    # Seria instrumentów
    # ------------------------------------------------------------------ #

    def analyze_all(self, symbols: Optional[list[str]] = None) -> EngineRunReport:
        """Analiza serii instrumentów z raportem przebiegu.

        Awaria jednego instrumentu (brak danych, wyjątek) nie zatrzymuje
        przetwarzania pozostałych — każdy przypadek jest rejestrowany osobno.
        """
        started_at = datetime.now(timezone.utc).replace(tzinfo=None)
        symbols = symbols or self.instrument_registry.list_symbols()

        analyses: list[MarketAnalysis] = []
        per_strategy: dict[str, list] = {}
        errors: list[str] = []
        quality_summary: dict[str, str] = {}
        signals_ready = signals_watch = signals_no_setup = 0
        successful = data_errors = 0

        for symbol in symbols:
            try:
                analysis = self.analyze(symbol)
            except Exception as exc:  # noqa: BLE001 — bezpiecznik na wypadek analizy
                analysis = MarketAnalysis(
                    symbol=symbol,
                    xtb_symbol=symbol,
                    group="",
                    market_context=MarketContext(symbol=symbol, timeframe=Timeframe.D1, error=f"Wyjątek: {exc}"),
                    market_structure=MarketStructure(symbol=symbol, timeframe=Timeframe.W1, error=f"Wyjątek: {exc}"),
                    engine_status=EngineStatus.FAILED,
                    error=f"Wyjątek: {exc}",
                )

            analyses.append(analysis)
            per_strategy[symbol] = list(analysis.execution_results)

            # Integracja z warstwą sygnałów — przetwarzanie wyników strategii.
            # Błąd sygnałów dla jednego instrumentu nie blokuje pozostałych.
            try:
                for er in analysis.execution_results:
                    if er.execution_status == "SUCCESS" and er.result is not None:
                        self.signal_manager.process_strategy_result(
                            symbol=symbol,
                            strategy_id=er.strategy_id,
                            strategy_version=er.strategy_version,
                            strategy_type=None,
                            result=er.result,
                            mtf=analysis.multi_timeframe,
                            execution_result=er,
                        )
            except Exception as exc:  # noqa: BLE001 — awaria sygnałów nie zatrzymuje silnika
                errors.append(f"{symbol} [signals]: {exc}")

            # Jakość danych — podsumowanie per instrument
            q_lines = []
            for tf, q in (analysis.data_quality_per_timeframe or {}).items():
                q_lines.append(
                    f"{tf}: b={q.bars_count}, complete={q.is_complete}, "
                    f"fresh={q.is_fresh}" + (f", err={q.error}" if q.error else "")
                )
            quality_summary[symbol] = " | ".join(q_lines)

            if analysis.engine_status == EngineStatus.OK:
                successful += 1
            elif analysis.engine_status == EngineStatus.DATA_ERROR:
                data_errors += 1

            if analysis.error:
                errors.append(f"{symbol}: {analysis.error}")

        finished_at = datetime.now(timezone.utc).replace(tzinfo=None)

        # Liczebniki sygnałów z repozytorium (źródło prawdy dla diagnostics)
        all_signals = self.signal_manager.list_signals()
        signals_ready = sum(1 for s in all_signals if s.readiness == 'READY')
        signals_watch = sum(1 for s in all_signals if s.readiness == 'WATCH')
        signals_no_setup = sum(1 for s in all_signals if s.readiness == 'NO_SETUP')

        # Wygaśnięcie sygnałów niezależnie od nowej analizy (reguła 5 dni).
        # Działa nawet gdy nie pojawiły się nowe świece.
        try:
            expiry_result = self.signal_manager.expire_signals(as_of=finished_at)
            if expiry_result.errors:
                errors.extend(expiry_result.errors)
        except Exception as exc:  # noqa: BLE001
            errors.append(f"[signals expiry]: {exc}")

        signal_summary = self.signal_manager.diagnostics()

        if len(analyses) == 0:
            overall_status = EngineStatus.FAILED
        elif data_errors == len(analyses):
            overall_status = EngineStatus.DATA_ERROR
        elif data_errors > 0 or any(a.engine_status == EngineStatus.FAILED for a in analyses):
            overall_status = EngineStatus.PARTIAL
        else:
            overall_status = EngineStatus.OK

        return EngineRunReport(
            run_id=str(uuid4()),
            generated_at=finished_at,
            started_at=started_at,
            finished_at=finished_at,
            engine_version=self.VERSION,
            total_instruments=len(analyses),
            successful_instruments=successful,
            data_error_instruments=data_errors,
            signals_ready=signals_ready,
            signals_watch=signals_watch,
            signals_no_setup=signals_no_setup,
            analyses=analyses,
            per_strategy_results=per_strategy,
            errors=errors,
            engine_status=overall_status,
            data_quality_summary=quality_summary,
            signal_summary=signal_summary,
        )