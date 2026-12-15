"""Experiment Runner — koordynator eksperymentów RESEARCH.

Uruchamia badanie strategii na danych historycznych, wykorzystując istniejące
warstwy:
- STRATEGIES (Strategy, StrategyRegistry, StrategyInput) — reguły strategii,
- BACKTESTING (BacktestEngine, HistoricalDataContext) — symulacja transakcji
  bez lookahead bias,
- RESEARCH metryki (PerformanceCalculator), walidację (ChronologicalValidation),
  multiple testing (MultipleTestingCorrector) i ocenę jakości dowodów
  (EvidenceQualityAssessor).

Rozdziela:
- wykonanie eksperymentu (runner),
- ocenę wyników (metryki),
- klasyfikację wiarygodności (evidence),
- decyzję o dopuszczeniu do dalszych badań (registry zwraca klasę; nie podejmuje
  automatycznej decyzji inwestycyjnej).

Błąd techniczny na jednym instrumencie nie jest interpretowany jako negatywny
wynik strategii — jest rejestrowany jako ostrzeżenie i instrument pomijany w
metrykach.

Nie tworzy drugiego backtestingu ani symulatora transakcji — używa
BacktestEngine z warstwy BACKTESTING. Nie pobiera danych z sieci — dane
przekazywane są jako argumenty (ramki OHLC).
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional, List, Dict, Any, Tuple
import pandas as pd

from ..strategies.interface import Strategy
from ..strategies import registry as default_strategy_registry
from ..strategies.registry import StrategyRegistry
from ..backtesting.engine import BacktestEngine, BacktestTrade
from ..backtesting.context import HistoricalDataContext
from ..contracts import (
    StrategyInput, MarketContext, MarketStructure, Candle, Timeframe,
    Direction, IndicatorResult,
)
from ..indicators.calculations import add_all_indicators
from ..market.context import build_market_context
from ..market.structure import build_market_structure
from ..data.quality import assess_quality

from .contracts_research import (
    Experiment, ExperimentConfig, ExperimentResult, ExperimentStatus,
    PerformanceMetrics, ValidationResult, ValidationSplit, MultipleTestingInfo,
    EvidenceQuality, _utc_now,
)
from .metrics import PerformanceCalculator
from .validation import ChronologicalValidation
from .multiple_testing import MultipleTestingCorrector
from .evidence import EvidenceQualityAssessor
from .registry import ResearchRegistry


class ExperimentRunner:
    """Koordynator eksperymentów badawczych."""

    def __init__(
        self,
        strategy_registry: Optional[StrategyRegistry] = None,
        research_registry: Optional[ResearchRegistry] = None,
        backtest_engine: Optional[BacktestEngine] = None,
        cost_r_per_trade: float = 0.05,
        costs_available: bool = False,
    ):
        self.strategy_registry = strategy_registry or default_strategy_registry
        self.research_registry = research_registry or ResearchRegistry()
        self.backtest_engine = backtest_engine or BacktestEngine(cost_r=cost_r_per_trade)
        self.calculator = PerformanceCalculator(
            cost_r_per_trade=cost_r_per_trade, costs_available=costs_available
        )
        self.validation = ChronologicalValidation()
        self.multiple_testing = MultipleTestingCorrector()
        self.evidence = EvidenceQualityAssessor()
        self.cost_r_per_trade = cost_r_per_trade
        self.costs_available = costs_available

    # ------------------------------------------------------------------ #
    # Główne wejście: uruchomienie eksperymentu
    # ------------------------------------------------------------------ #

    def run_experiment(
        self,
        experiment: Experiment,
        data: Dict[str, pd.DataFrame],
    ) -> ExperimentResult:
        """Uruchamia eksperyment na wszystkich instrumentach z jego konfiguracji.

        Parametry:
        - experiment: eksperyment (DRAFT lub RUNNING);
        - data: mapa symbol -> ramka OHLCV z indeksem czasowym (D1).

        Zwraca ExperimentResult. Eksperyment nie jest tu zapisywany w rejestrze
        (robí to warstwa wyżej) — runner zwraca wynik do zapisu.

        Błąd techniczny na instrumencie jest rejestrowany jako ostrzeżenie i
        pomijany w metrykach — nie jest interpretowany jako negatywny wynik
        strategii.
        """
        config = experiment.config
        instrument_errors: List[str] = []
        per_instrument: Dict[str, Any] = {}
        all_trades: List[BacktestTrade] = []
        total_tests = 0

        strategy = self.strategy_registry.get(config.strategy_id)
        if strategy is None:
            raise ValueError(f"Strategia {config.strategy_id} nie jest zarejestrowana.")

        for instrument in config.instruments:
            df = data.get(instrument)
            if df is None or df.empty:
                instrument_errors.append(f"{instrument}: brak danych w wejściu")
                continue
            try:
                result = self._run_instrument(
                    instrument=instrument,
                    df=df,
                    strategy=strategy,
                    config=config,
                )
            except Exception as exc:  # noqa: BLE001 — błąd techniczny, nie wynik strategii
                instrument_errors.append(f"{instrument}: błąd techniczny ({exc})")
                continue

            per_instrument[instrument] = result
            all_trades.extend(result["trades"])
            total_tests += result.get("n_tests", 0)

        # Agregacja metryk z wszystkich transakcji (wszystkie instrumenty).
        agg_metrics = self.calculator.compute(
            all_trades, n_observations=sum(len(v) for v in data.values())
        )

        # Walidacja historyczna (out-of-sample / walk-forward) na całym zbiorze.
        validation = self._validate(config, data, strategy)

        # Multiple testing.
        mt_info = self.multiple_testing.build_info(
            n_strategy_variants_tested=1,
            n_parameter_configs_tested=1,
            n_instruments_tested=len(config.instruments),
            n_timeframes_tested=len(config.timeframes),
            n_hypotheses_analyzed=len(config.hypothesis_ids),
            n_variants_rejected=0,
            n_variants_selected=0,
            total_tests=total_tests,
        )

        # PBO na podstawie Sharpe per instrument (jeśli dostępne).
        sharpe_per_inst = [
            v["metrics"].sharpe_ratio
            for v in per_instrument.values()
            if v.get("metrics") and v["metrics"].sharpe_ratio is not None
        ]
        if sharpe_per_inst:
            pbo_res = self.multiple_testing.pbo(sharpe_per_inst, threshold=0.0, min_backtests=30)
            mt_info.pbo = pbo_res.get("pbo")
            mt_info.pbo_requirements_met = pbo_res.get("pbo_requirements_met", False)

        # Ocena jakości dowodów.
        eq = self.evidence.assess(
            performance=agg_metrics,
            validation=validation,
            multiple_testing=mt_info,
            data_bars=sum(len(v) for v in data.values()),
            data_complete=all(
                assess_quality(df, instrument, "D1").is_complete
                for instrument, df in data.items()
                if instrument in config.instruments
            ),
            hypothesis_confirmed=None,
            cost_impact_known=self.costs_available,
        )

        return ExperimentResult(
            experiment_id=experiment.experiment_id,
            performance_metrics=agg_metrics,
            validation=validation,
            multiple_testing=mt_info,
            evidence_quality=eq,
            per_instrument={
                k: {
                    "n_trades": v["n_trades"],
                    "expectancy_r": v["metrics"].expectancy_r if v.get("metrics") else None,
                    "net_profit_r": v["metrics"].net_profit_r if v.get("metrics") else None,
                    "errors": v.get("errors", []),
                }
                for k, v in per_instrument.items()
            },
            per_period={
                "validation": validation.to_dict() if validation else {}
            },
            warnings=list(instrument_errors),
            notes=[
                f"Błąd techniczny na instrumencie (nie wynik strategii): {e}"
                for e in instrument_errors
            ],
        )

    # ------------------------------------------------------------------ #
    # Jeden instrument — przyczynowa detekcja sygnałów + backtest
    # ------------------------------------------------------------------ #

    def _run_instrument(
        self,
        instrument: str,
        df: pd.DataFrame,
        strategy: Strategy,
        config: ExperimentConfig,
    ) -> Dict[str, Any]:
        """Uruchamia strategię na jednym instrumencie w sposób przyczynowy.

        Dla każdego historycznego momentu t buduje StrategyInput wyłącznie z
        danych znanych do t (point-in-time), uruchamia strategię i zbiera
        sygnały wejścia/SL/TP. Następnie BacktestEngine symuluje transakcje
        na tych sygnałach bez lookahead bias.

        Zwraca dict: trades, n_trades, metrics, errors, n_tests.
        """
        errors: List[str] = []
        df = df.sort_index()
        if not isinstance(df.index, pd.DatetimeIndex):
            if "timestamp" in df.columns:
                df = df.set_index(pd.to_datetime(df["timestamp"]))
        if df.index.tz is not None:
            df.index = df.index.tz_convert("UTC").tz_localize(None)

        start = config.data_start
        end = config.data_end
        if start is not None:
            df = df[df.index >= pd.Timestamp(start)]
        if end is not None:
            df = df[df.index <= pd.Timestamp(end)]
        if df.empty:
            errors.append(f"{instrument}: brak danych w zakresie {start} - {end}")
            return {"trades": [], "n_trades": 0, "metrics": None, "errors": errors, "n_tests": 0}

        missing = strategy.check_requirements(
            strategy.required_timeframes,
            strategy.required_indicators,
        )
        if missing:
            errors.append(f"{instrument}: brakujące wymagania strategii ({', '.join(missing)})")
            return {"trades": [], "n_trades": 0, "metrics": None, "errors": errors, "n_tests": 0}

        context = HistoricalDataContext(df)
        n = len(df)
        min_bars = 250
        signal_levels: List[Dict[str, Any]] = []
        n_tests = 0

        for t in range(min_bars, n - 1):
            df_t = context.data_available_at(t)
            df_t_ind = add_all_indicators(df_t)
            market_context = build_market_context(instrument, df_t_ind)
            market_structure = build_market_structure(instrument, df_t_ind)
            indicator_results: List[IndicatorResult] = []
            for col in ("ema20", "ema50", "sma50", "sma200", "atr14", "rsi2"):
                if col in df_t_ind.columns:
                    val = df_t_ind[col].iloc[-1]
                    if pd.notna(val):
                        indicator_results.append(
                            IndicatorResult(name=col, timeframe="D1", value=float(val), is_valid=True)
                        )
            candles: List[Candle] = []
            for ts, row in df_t.iterrows():
                candles.append(
                    Candle(
                        instrument_id=instrument,
                        timeframe=Timeframe.D1,
                        timestamp=ts.to_pydatetime() if hasattr(ts, "to_pydatetime") else pd.Timestamp(ts).to_pydatetime(),
                        open=float(row["open"]),
                        high=float(row["high"]),
                        low=float(row["low"]),
                        close=float(row["close"]),
                        volume=float(row["volume"]) if "volume" in df_t.columns and pd.notna(row["volume"]) else None,
                        source="backtest",
                    )
                )
            inputs = StrategyInput(
                symbol=instrument,
                market_context=market_context,
                market_structure=market_structure,
                indicators=indicator_results,
                candles_d1=candles,
                candles_w1=[],
                candles_mn1=[],
            )
            try:
                result = strategy.evaluate(inputs)
                n_tests += 1
            except Exception as exc:  # noqa: BLE001
                errors.append(f"{instrument} bar {t}: błąd strategii ({exc})")
                continue
            sig = result.signal or {}
            direction = result.direction
            entry = sig.get("entry")
            stop_loss = sig.get("stop_loss")
            take_profit = sig.get("take_profit")
            if direction in (Direction.LONG, Direction.SHORT) and entry is not None and stop_loss is not None and take_profit is not None:
                signal_levels.append({
                    "signal_idx": t,
                    "direction": direction,
                    "entry": float(entry),
                    "stop_loss": float(stop_loss),
                    "take_profit": float(take_profit),
                })

        trades = self.backtest_engine.run(
            df=add_all_indicators(df),
            signal_levels=signal_levels,
        )
        metrics = self.calculator.compute(
            trades,
            n_observations=len(df),
            data_source="yahoo_reference",
        )
        return {
            "trades": trades,
            "n_trades": len([t for t in trades if t.result_r is not None]),
            "metrics": metrics,
            "errors": errors,
            "n_tests": n_tests,
            "data_start": df.index.min().isoformat(),
            "data_end": df.index.max().isoformat(),
        }

    # ------------------------------------------------------------------ #
    # Walidacja historyczna (out-of-sample / chronologiczna)
    # ------------------------------------------------------------------ #

    def _validate(
        self,
        config: ExperimentConfig,
        data: Dict[str, pd.DataFrame],
        strategy: Strategy,
    ) -> Optional[ValidationResult]:
        vc = config.validation_config or {}
        train_start = vc.get("train_start")
        train_end = vc.get("train_end")
        val_start = vc.get("validation_start")
        val_end = vc.get("validation_end")
        ho_start = vc.get("holdout_start")
        ho_end = vc.get("holdout_end")

        def _parse(v):
            if v is None:
                return None
            return v if isinstance(v, datetime) else datetime.fromisoformat(v)

        train_start = _parse(train_start)
        train_end = _parse(train_end)
        val_start = _parse(val_start)
        val_end = _parse(val_end)
        ho_start = _parse(ho_start)
        ho_end = _parse(ho_end)

        if train_start is None or train_end is None:
            return None

        split = ValidationSplit(
            name=f"validation_{config.strategy_id}",
            method=config.validation_method or "OUT_OF_SAMPLE",
            train_start=train_start,
            train_end=train_end,
            validation_start=val_start,
            validation_end=val_end,
            holdout_start=ho_start,
            holdout_end=ho_end,
            is_point_in_time=True,
            description="Walidacja chronologiczna z konfiguracji eksperymentu",
        )

        representative = config.instruments[0] if config.instruments else None
        if representative is None or representative not in data:
            return ValidationResult(
                split=split, method=split.method, is_causal=True,
                notes=["Brak danych reprezentatywnych dla walidacji"],
            )

        df = data[representative].sort_index()
        parts = self.validation.split_dataframe(df, split)
        violations = self.validation.validate_point_in_time(df, split)
        oos = self.validation.out_of_sample_check(df, split)

        train_metrics = None
        holdout_metrics = None
        validation_metrics = None

        if "train" in parts and not parts["train"].empty:
            train_trades = self._run_backtest_on_df(parts["train"], strategy, representative)
            train_metrics = self.calculator.compute(train_trades, n_observations=len(parts["train"]))
        if "holdout" in parts and not parts["holdout"].empty:
            holdout_trades = self._run_backtest_on_df(parts["holdout"], strategy, representative)
            holdout_metrics = self.calculator.compute(holdout_trades, n_observations=len(parts["holdout"]))
        elif "validation" in parts and not parts["validation"].empty:
            validation_trades = self._run_backtest_on_df(parts["validation"], strategy, representative)
            validation_metrics = self.calculator.compute(validation_trades, n_observations=len(parts["validation"]))

        return ValidationResult(
            split=split,
            method=split.method,
            train_metrics=train_metrics,
            validation_metrics=validation_metrics,
            holdout_metrics=holdout_metrics,
            parameter_stability={},
            regime_performance={},
            is_causal=(len(violations) == 0),
            lookahead_violations=list(violations),
            notes=[f"out_of_sample: {oos}"],
        )

    def _run_backtest_on_df(
        self,
        df: pd.DataFrame,
        strategy: Strategy,
        instrument: str,
    ) -> List[BacktestTrade]:
        """Uruchamia backtest na podanej ramce (okresy walidacyjne)."""
        if df is None or df.empty:
            return []
        df = df.sort_index()
        if not isinstance(df.index, pd.DatetimeIndex):
            if "timestamp" in df.columns:
                df = df.set_index(pd.to_datetime(df["timestamp"]))
        context = HistoricalDataContext(df)
        n = len(df)
        min_bars = 250
        signal_levels: List[Dict[str, Any]] = []
        for t in range(min_bars, n - 1):
            df_t = context.data_available_at(t)
            df_t_ind = add_all_indicators(df_t)
            market_context = build_market_context(instrument, df_t_ind)
            market_structure = build_market_structure(instrument, df_t_ind)
            indicator_results: List[IndicatorResult] = []
            for col in ("ema20", "ema50", "sma50", "sma200", "atr14", "rsi2"):
                if col in df_t_ind.columns:
                    val = df_t_ind[col].iloc[-1]
                    if pd.notna(val):
                        indicator_results.append(
                            IndicatorResult(name=col, timeframe="D1", value=float(val), is_valid=True)
                        )
            candles: List[Candle] = []
            for ts, row in df_t.iterrows():
                candles.append(
                    Candle(
                        instrument_id=instrument,
                        timeframe=Timeframe.D1,
                        timestamp=ts.to_pydatetime() if hasattr(ts, "to_pydatetime") else pd.Timestamp(ts).to_pydatetime(),
                        open=float(row["open"]),
                        high=float(row["high"]),
                        low=float(row["low"]),
                        close=float(row["close"]),
                        volume=float(row["volume"]) if "volume" in df_t.columns and pd.notna(row["volume"]) else None,
                        source="backtest",
                    )
                )
            inputs = StrategyInput(
                symbol=instrument,
                market_context=market_context,
                market_structure=market_structure,
                indicators=indicator_results,
                candles_d1=candles,
                candles_w1=[],
                candles_mn1=[],
            )
            try:
                result = strategy.evaluate(inputs)
            except Exception:
                continue
            sig = result.signal or {}
            direction = result.direction
            entry = sig.get("entry")
            stop_loss = sig.get("stop_loss")
            take_profit = sig.get("take_profit")
            if direction in (Direction.LONG, Direction.SHORT) and entry is not None and stop_loss is not None and take_profit is not None:
                signal_levels.append({
                    "signal_idx": t,
                    "direction": direction,
                    "entry": float(entry),
                    "stop_loss": float(stop_loss),
                    "take_profit": float(take_profit),
                })
        return self.backtest_engine.run(df=add_all_indicators(df), signal_levels=signal_levels)



