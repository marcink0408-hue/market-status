"""Uruchamia pipeline analityczny Market Status (clean architecture).

Wire-up: YahooFinanceProvider → RunOrchestrator → SafePublisher → state.json,
a następnie badania RESEARCH (ichi_supertrend, interwały D1/W1/MN1) i generowanie wykresów.

Wyjście: JSON podsumowania do stdout; kod wyjścia 0 przy sukcesie/częściowym sukcesie,
1 przy błędzie krytycznym lub braku publikacji.

Nowa wersja jest niezależna od starego pipeline'u (run_rebuild_pipeline.py).
Uruchamia wyłącznie architekturę z gałęzi market-status-clean:
- jedna strategia: ichi_supertrend
- interwały: D1, W1, MN1
- dostawca: Yahoo Finance
"""

from __future__ import annotations

import glob
import json
import os
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from src.market_status.data.provider import YahooFinanceProvider
from src.market_status.data.registry import DEFAULT_REGISTRY
from src.market_status.data.validation import validate_candles
from src.market_status.data.quality import assess_quality
from src.market_status.ops.orchestrator import RunOrchestrator
from src.market_status.ops.cli import SUCCESS_STATUSES
import pandas as pd

from src.market_status.indicators.calculations import add_all_indicators


def _generate_charts(
    output_dir: str = "output",
    run_id: str | None = None,
    generated_at: str | None = None,
) -> list[str]:
    """Generuje pliki wykresów OHLC dla wszystkich instrumentów z rejestru.

    Pliki są zapisywane jako output/<symbol>_chart.json (źródło dla _publish_charts).
    Format zgodny z oczekiwaniami frontendu i chart_adapter.py:
    { xtb_symbol, decimals, last_bar_date, last_close, candles: [{time,o,h,l,c,volume}] }
    Nie tworzy sztucznych świec — gdy brak danych, plik nie jest generowany.
    run_id i generated_at są spójne z state.json (jeden przebieg = jeden zestaw danych).
    """
    provider = YahooFinanceProvider()
    charts: list[str] = []
    for symbol in DEFAULT_REGISTRY.list_symbols():
        instrument = DEFAULT_REGISTRY.get(symbol)
        if instrument is None:
            print(f"      Wykres: pominięto nieznany instrument {symbol}")
            continue
        try:
            result = provider.fetch_candles(
                instrument_id=instrument.instrument_id,
                timeframe="D1",
            )
        except Exception as exc:
            print(f"      Wykres: błąd pobierania {symbol}: {exc}")
            continue
        if result.error or not result.candles:
            print(f"      Wykres: brak danych D1 dla {symbol}: {result.error or 'puste'}")
            continue

        candles = result.candles
        last = candles[-1]
        xtb_symbol = instrument.xtb_symbol.upper()
        decimals = instrument.decimals
        last_update = last.timestamp.isoformat() + "Z"

        # Rzeczywista ocena wiarygodności danych (nie sztywno True).
        validation = validate_candles(
            candles,
            instrument_id=symbol,
            timeframe="D1",
            min_bars=250,
            market_tz=instrument.market_tz,
            reference_now=datetime.now(timezone.utc).replace(tzinfo=None),
        )
        df = pd.DataFrame(
            [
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
        ).sort_values("timestamp")
        if isinstance(df.index, pd.DatetimeIndex) and df.index.tz is not None:
            df.index = df.index.tz_convert("UTC").tz_localize(None)
        quality = assess_quality(df, symbol, "D1", min_bars=250)

        # Dodaj wskaźniki EMA 9, EMA 107, EMA 200, SuperTrend (te same co w maszynie stanów)
        df_ind = add_all_indicators(df)

        # data_reliable = dane są kompletne, świeże i nie mają krytycznych błędów OHLC.
        data_reliable = bool(
            quality.is_complete
            and quality.is_fresh
            and not validation.has_errors
        )

        # Wykryj przecięcia EMA 9/107 na zamkniętych świecach.
        crossover_markers: list[dict] = []
        prev_ema9 = None
        prev_ema107 = None
        for i, c in enumerate(candles):
            ema9_val = df_ind["ema9"].iloc[i] if "ema9" in df_ind.columns else None
            ema107_val = df_ind["ema107"].iloc[i] if "ema107" in df_ind.columns else None
            ema9_f = float(ema9_val) if pd.notna(ema9_val) else None
            ema107_f = float(ema107_val) if pd.notna(ema107_val) else None

            if prev_ema9 is not None and prev_ema107 is not None and ema9_f is not None and ema107_f is not None:
                if prev_ema9 <= prev_ema107 and ema9_f > ema107_f:
                    crossover_markers.append({
                        "time": c.timestamp.strftime("%Y-%m-%d"),
                        "type": "bullish",
                        "ema9": ema9_f,
                        "ema107": ema107_f,
                        "close": c.close,
                    })
                elif prev_ema9 >= prev_ema107 and ema9_f < ema107_f:
                    crossover_markers.append({
                        "time": c.timestamp.strftime("%Y-%m-%d"),
                        "type": "bearish",
                        "ema9": ema9_f,
                        "ema107": ema107_f,
                        "close": c.close,
                    })

            prev_ema9 = ema9_f
            prev_ema107 = ema107_f

        # Wartości wskaźników per świeca (dla wykresu i maszyny stanów)
        def _col_values(col: str) -> list[float | None]:
            if col not in df_ind.columns:
                return [None] * len(df_ind)
            return [float(v) if pd.notna(v) else None for v in df_ind[col].tolist()]

        def _dir_values(col: str) -> list[int | None]:
            if col not in df_ind.columns:
                return [None] * len(df_ind)
            return [int(v) if pd.notna(v) else None for v in df_ind[col].tolist()]

        ema200_series = _col_values("ema200")
        ema9_series = _col_values("ema9")
        ema107_series = _col_values("ema107")
        st_values_series = _col_values("st_supertrend")
        st_directions_series = _dir_values("st_direction")

        payload = {
            "instrument_id": symbol,
            "instrument_name": instrument.display_name,
            "xtb_symbol": xtb_symbol,
            "interval": "D1",
            "decimals": decimals,
            "last_bar_date": last.timestamp.strftime("%Y-%m-%d"),
            "last_update": last_update,
            "last_close": last.close,
            "data_reliable": data_reliable,
            "data_complete": bool(quality.is_complete),
            "error": result.error,
            "run_id": run_id,
            "generated_at": generated_at,
            # Wskaźniki per świeca (dla wykresu ECharts i maszyny stanów)
            "ema200": ema200_series,
            "ema9": ema9_series,
            "ema107": ema107_series,
            "supertrend": st_values_series,
            "supertrend_direction": st_directions_series,
            # Znaczniki przecięć EMA 9/107
            "ema_crossovers": crossover_markers,
            "candles": [
                {
                    "time": c.timestamp.strftime("%Y-%m-%d"),
                    "o": c.open,
                    "h": c.high,
                    "l": c.low,
                    "c": c.close,
                    "volume": c.volume,
                }
                for c in candles
            ],
        }
        src_path = os.path.join(output_dir, f"{symbol}_chart.json")
        tmp_path = src_path + ".tmp"
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2, ensure_ascii=False, default=str)
        os.replace(tmp_path, src_path)
        charts.append(src_path)
        print(
            f"      Wykres wygenerowany: {src_path} ({len(candles)} świec, reliable={data_reliable}, "
            f"crossovers={len(crossover_markers)})"
        )
    return charts


def main() -> int:
    provider = YahooFinanceProvider()
    orchestrator = RunOrchestrator(provider=provider)
    result = orchestrator.run(force=True)

    generated_at = (
        result.contract.generated_at
        if result.contract
        else (result.started_at or datetime.now(timezone.utc).replace(tzinfo=None).isoformat())
    )

    # --- Krok dodatkowy: generowanie wykresów OHLC -------------------------
    chart_srcs = _generate_charts(
        output_dir="output",
        run_id=result.run_id,
        generated_at=generated_at,
    )

    # --- Krok dodatkowy: publikacja wykresów do output/chart/ --------------
    published_charts = _publish_charts(output_dir="output")

    # --- Krok dodatkowy: badania RESEARCH ----------------------------------
    research_ok = _run_research(output_dir="output")

    summary = {
        "run_id": result.run_id,
        "status": result.status,
        "started_at": result.started_at,
        "finished_at": result.finished_at,
        "errors": result.errors,
        "alerts": result.alerts,
        "charts_generated": len(chart_srcs),
        "charts_published": len(published_charts),
        "research_ok": research_ok,
        "publication": {
            "ok": result.publication_result.ok if result.publication_result else None,
            "path": result.publication_result.path if result.publication_result else None,
            "published_at": (
                result.publication_result.published_at
                if result.publication_result
                else None
            ),
            "previous_state_preserved": (
                result.publication_result.previous_state_preserved
                if result.publication_result
                else None
            ),
        },
    }
    print(json.dumps(summary, indent=2, ensure_ascii=False, default=str))

    pipeline_ok = result.status in SUCCESS_STATUSES
    if result.publication_result and not result.publication_result.ok:
        pipeline_ok = False

    if not pipeline_ok:
        print(
            f"BŁĄD: pipeline zakończył się statusem {result.status}",
            file=sys.stderr,
        )
        return 1


def _publish_charts(output_dir: str = "output") -> list[str]:
    registry = DEFAULT_REGISTRY
    charts_dir = os.path.join(output_dir, "chart")
    os.makedirs(charts_dir, exist_ok=True)
    published: list[str] = []
    for src in glob.glob(os.path.join(output_dir, "*_chart.json")):
        base = os.path.basename(src)
        symbol = base.replace("_chart.json", "").lower()
        instrument = registry.get(symbol)
        xtb = instrument.xtb_symbol.upper() if instrument else symbol.upper()
        dst = os.path.join(charts_dir, f"{xtb}.json")
        shutil.copy2(src, dst)
        published.append(dst)
        print(f"      Wykres opublikowany: {dst}")
    if not published:
        print("      UWAGA: brak plików output/*_chart.json — wykresy niedostępne")
    return published


def _run_research(output_dir: str = "output") -> bool:
    import pandas as pd
    import yfinance as yf

    from src.market_status.strategies import registry as strategy_registry
    from src.market_status.research.runner import ExperimentRunner
    from src.market_status.research.contracts_research import (
        Experiment,
        ExperimentConfig,
        ExperimentStatus,
        EvidenceQualityClass,
        ValidationMethod,
        _utc_now,
    )
    from src.market_status.research.registry import ResearchRegistry

    instruments = [s for s in DEFAULT_REGISTRY.list_symbols()]
    end = datetime.now(timezone.utc).replace(tzinfo=None)
    start = datetime(end.year - 5, end.month, end.day)

    data: dict = {}
    for symbol in instruments:
        inst = DEFAULT_REGISTRY.get(symbol)
        provider_symbol = inst.provider_symbol if inst else symbol.upper()
        try:
            df = yf.download(
                provider_symbol,
                interval="1d",
                start=start.strftime("%Y-%m-%d"),
                end=end.strftime("%Y-%m-%d"),
                auto_adjust=False,
                progress=False,
            )
        except Exception as exc:
            print(f"      Research: błąd pobierania {symbol}: {exc}")
            continue
        if df is None or df.empty:
            print(f"      Research: brak danych D1 dla {symbol}")
            continue
        df = df.rename(columns=str.lower)
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
        keep = [c for c in ("open", "high", "low", "close", "volume") if c in df.columns]
        df = df[keep].copy()
        df.index = pd.to_datetime(df.index).tz_localize(None)
        data[symbol] = df

    if not data:
        summary = {
            "schema_version": "1.0.0",
            "generated_at": _utc_now().isoformat(),
            "available": False,
            "error": "Brak danych D1 z Yahoo Finance — badania RESEARCH nie mogły zostać przeprowadzone.",
            "evidence_class": EvidenceQualityClass.INSUFFICIENT_DATA,
        }
        summary_path = os.path.join(output_dir, "research_summary.json")
        with open(summary_path, "w", encoding="utf-8") as f:
            json.dump(summary, f, indent=2, ensure_ascii=False, default=str)
        print(f"      Research summary: {summary_path}")
        return True

    strategies = strategy_registry.get_active()
    if not strategies:
        print("      Research: brak aktywnych strategii w rejestrze — pominięto badania.")
        return True

    runner = ExperimentRunner()
    research_registry = ResearchRegistry()
    results = []
    all_strategies_ok = True

    for strategy in strategies:
        config = ExperimentConfig(
            strategy_id=strategy.strategy_id,
            strategy_version=strategy.version,
            params_version="1.0.0",
            methodology_version="1.0.0",
            instruments=list(data.keys()),
            timeframes=["D1", "W1", "MN1"],
            data_start=start,
            data_end=end,
            validation_method=ValidationMethod.OUT_OF_SAMPLE,
            validation_config={
                "train_start": start.isoformat(),
                "train_end": datetime(end.year - 2, end.month, end.day).isoformat(),
                "validation_start": datetime(end.year - 2, end.month, end.day).isoformat(),
                "validation_end": datetime(end.year - 1, end.month, end.day).isoformat(),
                "holdout_start": datetime(end.year - 1, end.month, end.day).isoformat(),
                "holdout_end": end.isoformat(),
            },
        )
        experiment = Experiment(
            name=f"Research {strategy.strategy_id}",
            description=f"Badanie strategii {strategy.strategy_id} na danych D1/W1/MN1 (Yahoo Finance).",
            config=config,
            status=ExperimentStatus.RUNNING,
        )
        try:
            result = runner.run_experiment(experiment, data)
            experiment = experiment.model_copy(
                update={
                    "status": ExperimentStatus.COMPLETED,
                    "result": result,
                }
            )
            research_registry.complete_experiment(experiment.experiment_id, result)
        except Exception as exc:
            experiment = experiment.model_copy(
                update={"status": ExperimentStatus.FAILED}
            )
            experiment = experiment.model_copy(
                update={
                    "notes": list(experiment.notes or [])
                    + [f"BŁĄD TECHNICZNY: {exc}"]
                }
            )
            research_registry.fail_experiment(
                experiment.experiment_id, f"Błąd techniczny: {exc}"
            )
            result = None
            print(f"      Research: błąd strategii {strategy.strategy_id}: {exc}")
            all_strategies_ok = False

        results.append({
            "strategy_id": strategy.strategy_id,
            "strategy_name": strategy.strategy_name,
            "version": strategy.version,
            "status": experiment.status,
            "evidence_class": (
                result.evidence_quality.evidence_class
                if result and result.evidence_quality
                else None
            ),
            "performance": (
                result.performance_metrics.model_dump(mode="json")
                if result and result.performance_metrics
                else None
            ),
            "validation": (
                result.validation.model_dump(mode="json")
                if result and result.validation
                else None
            ),
            "multiple_testing": (
                result.multiple_testing.model_dump(mode="json")
                if result and result.multiple_testing
                else None
            ),
            "per_instrument": (result.per_instrument if result else {}),
            "warnings": (result.warnings if result else []),
        })

    summary = {
        "schema_version": "1.0.0",
        "generated_at": _utc_now().isoformat(),
        "available": True,
        "instruments": list(data.keys()),
        "period": {"start": start.isoformat(), "end": end.isoformat()},
        "strategies": results,
        "all_strategies_ok": all_strategies_ok,
    }

    summary_path = os.path.join(output_dir, "research_summary.json")
    with open(summary_path, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False, default=str)
    print(f"      Research summary: {summary_path}")
    return all_strategies_ok


if __name__ == "__main__":
    sys.exit(main())