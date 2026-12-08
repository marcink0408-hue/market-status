"""Agregacja wyników — łączy wyniki strategii, sygnałów i kontekstu
w końcowe MarketAnalysis oraz EngineRunReport.
"""

from __future__ import annotations

from ..contracts import (
    EngineRunReport,
    EngineStatus,
    MarketAnalysis,
)


def aggregate_report(
    analyses: list[MarketAnalysis],
) -> EngineRunReport:
    """Agreguje listę MarketAnalysis w EngineRunReport."""
    total = len(analyses)
    successful = sum(1 for a in analyses if a.engine_status == EngineStatus.OK)
    data_errors = sum(1 for a in analyses if a.engine_status == EngineStatus.DATA_ERROR)
    failed = sum(1 for a in analyses if a.engine_status == EngineStatus.FAILED)

    signals_ready = sum(1 for a in analyses for s in a.strategy_results if s.is_ready)
    errors: list[str] = []
    for a in analyses:
        if a.error:
            errors.append(f"{a.symbol}: {a.error}")

    # Określ ogólny status silnika
    if total == 0:
        overall_status = EngineStatus.FAILED
    elif data_errors == total:
        overall_status = EngineStatus.DATA_ERROR
    elif failed > 0 or data_errors > 0:
        overall_status = EngineStatus.PARTIAL
    else:
        overall_status = EngineStatus.OK

    return EngineRunReport(
        total_instruments=total,
        successful_instruments=successful,
        data_error_instruments=data_errors,
        signals_ready=signals_ready,
        signals_watch=0,
        signals_no_setup=0,
        analyses=analyses,
        errors=errors,
        engine_status=overall_status,
    )