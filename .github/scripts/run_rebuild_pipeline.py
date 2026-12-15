"""Uruchamia pipeline analityczny Market Status (rebuild) dla GitHub Actions.

Wire-up: YahooFinanceProvider → RunOrchestrator → SafePublisher → state.json.
Wyjście: JSON podsumowania do stdout; kod wyjścia 0 przy sukcesie/częściowym sukcesie,
1 przy błędzie krytycznym lub braku publikacji.
"""

from __future__ import annotations

import glob
import json
import os
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

# Upewnij się, że katalog repozytorium jest na ścieżce importów.
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from src.market_status.data.provider import YahooFinanceProvider
from src.market_status.data.registry import DEFAULT_REGISTRY
from src.market_status.ops.orchestrator import RunOrchestrator
from src.market_status.ops.cli import SUCCESS_STATUSES


def main() -> int:
    provider = YahooFinanceProvider()
    orchestrator = RunOrchestrator(provider=provider)
    result = orchestrator.run(force=True)

    summary = {
        "run_id": result.run_id,
        "status": result.status,
        "started_at": result.started_at,
        "finished_at": result.finished_at,
        "errors": result.errors,
        "alerts": result.alerts,
        "publication": {
            "ok": result.publication_result.ok if result.publication_result else None,
            "path": result.publication_result.path if result.publication_result else None,
            "published_at": result.publication_result.published_at if result.publication_result else None,
            "previous_state_preserved": (
                result.publication_result.previous_state_preserved
                if result.publication_result
                else None
            ),
        },
    }
    print(json.dumps(summary, indent=2, ensure_ascii=False, default=str))

    if result.status not in SUCCESS_STATUSES:
        print(
            f"BŁĄD: pipeline zakończył się statusem {result.status}",
            file=sys.stderr,
        )
        return 1
    if result.publication_result is None or not result.publication_result.ok:
        print(
            "BŁĄD: publikacja state.json nie powiodła się",
            file=sys.stderr,
        )
        return 1
    print(
        f"Pipeline OK: status={result.status}, "
        f"publication={result.publication_result.path}"
    )

    # Publikacja wykresów D1 (istniejące pliki output/*_chart.json -> output/chart/<XTB>.json).
    _publish_charts(output_dir="output")

    # Uruchomienie badań RESEARCH i zapis output/research_summary.json.
    _run_research(output_dir="output")

    return 0


def _publish_charts(output_dir: str = "output") -> list[str]:
    """Kopiuje istniejące pliki wykresów D1 z output/ do output/chart/<XTB_SYMBOL>.json.

    Wykorzystuje wyłącznie istniejące pliki *_chart.json (generowane przez backend).
    Nie pobiera nowych danych ani nie tworzy syntetycznych świec.
    Nazwy plików dopasowane do oczekiwań frontendu (data/chart/<XTB_SYMBOL>.json).
    """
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


def _run_research(output_dir: str = "output") -> None:
    """Uruchamia badania RESEARCH i zapisuje output/research_summary.json."""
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

    instruments = [s for s in DEFAULT_REGISTRY.list_symbols()]
    end = datetime.now(timezone.utc).replace(tzinfo=None)
    start = datetime(end.year - 5, end.month, end.day)

    data: dict = {}
    for symbol in instruments:
        inst = DEFAULT_REGISTRY.get(symbol)
        provider_symbol = inst.provider_symbol if inst else symbol.upper()
        try:
            df = yf.download(provider_symbol, interval="1d", start=start.strftime("%Y-%m-%d"),
                             end=end.strftime("%Y-%m-%d"), auto_adjust=False, progress=False)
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
    else:
        strategies = strategy_registry.get_active()
        runner = ExperimentRunner()
        results = []
        for strategy in strategies:
            config = ExperimentConfig(
                strategy_id=strategy.strategy_id,
                strategy_version=strategy.version,
                params_version="1.0.0",
                methodology_version="1.0.0",
                instruments=list(data.keys()),
                timeframes=["D1"],
                data_start=start,
                data_end=end,
                validation_method=ValidationMethod.OUT_OF_SAMPLE,
                validation_config={
                    "train_start": start.isoformat(),
                    "train_end": datetime(end.year - 1, end.month, end.day).isoformat(),
                    "validation_start": datetime(end.year - 1, end.month, end.day).isoformat(),
                    "validation_end": datetime(end.year - 2, end.month, end.day).isoformat(),
                    "holdout_start": datetime(end.year - 2, end.month, end.day).isoformat(),
                    "holdout_end": end.isoformat(),
                },
            )
            experiment = Experiment(
                name=f"Research {strategy.strategy_id}",
                description=f"Badanie strategii {strategy.strategy_id} na danych D1 (Yahoo Finance).",
                config=config,
                status=ExperimentStatus.RUNNING,
            )
            try:
                result = runner.run_experiment(experiment, data)
                experiment.status = ExperimentStatus.COMPLETED
                experiment.result = result
            except Exception as exc:
                experiment.status = ExperimentStatus.FAILED
                result = None
                print(f"      Research: błąd strategii {strategy.strategy_id}: {exc}")
            results.append({
                "strategy_id": strategy.strategy_id,
                "strategy_name": strategy.strategy_name,
                "version": strategy.version,
                "status": experiment.status,
                "evidence_class": (result.evidence_quality.evidence_class if result and result.evidence_quality else None),
                "performance": (result.performance_metrics.model_dump(mode="json") if result and result.performance_metrics else None),
                "validation": (result.validation.model_dump(mode="json") if result and result.validation else None),
                "multiple_testing": (result.multiple_testing.model_dump(mode="json") if result and result.multiple_testing else None),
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
        }

    summary_path = os.path.join(output_dir, "research_summary.json")
    with open(summary_path, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False, default=str)
    print(f"      Research summary: {summary_path}")


if __name__ == "__main__":
    sys.exit(main())