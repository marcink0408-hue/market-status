"""Briefing — codzienne zestawienie sygnałów i okazji dla tradera.

Brak własnej logiki decyzyjnej — tylko formatowanie i prezentacja
wyników z EngineRunReport i MarketAnalysis.
"""

from __future__ import annotations

from ..contracts import EngineRunReport, MarketAnalysis


def build_briefing(report: EngineRunReport) -> dict:
    """Buduje słownik briefingu z raportu silnika.

    Zwraca dane gotowe do publikacji jako JSON lub wyświetlenia w frontendzie.
    """
    ready_signals = []
    watch_signals = []
    errors = []

    for a in report.analyses:
        if a.engine_status != "OK":
            errors.append({"symbol": a.symbol, "error": a.error})
            continue

        for s in a.strategy_results:
            if s.is_ready:
                ready_signals.append({
                    "symbol": a.symbol,
                    "xtb_symbol": a.xtb_symbol,
                    "direction": s.direction,
                    "strategy": s.strategy_id,
                    "conformity_pct": s.conformity_pct,
                    "evidence_status": s.evidence_status,
                })
            elif s.conformity_pct >= 60.0:
                watch_signals.append({
                    "symbol": a.symbol,
                    "direction": s.direction,
                    "strategy": s.strategy_id,
                    "conformity_pct": s.conformity_pct,
                })

    return {
        "generated_at": report.generated_at.isoformat(),
        "total_instruments": report.total_instruments,
        "successful": report.successful_instruments,
        "data_errors": report.data_error_instruments,
        "signals_ready": report.signals_ready,
        "ready_signals": ready_signals,
        "watch_signals": watch_signals,
        "errors": errors,
        "engine_status": report.engine_status,
    }


def briefing_to_json(report: EngineRunReport) -> str:
    """Zwraca briefing jako ciąg JSON."""
    import json

    return json.dumps(build_briefing(report), indent=2, ensure_ascii=False, default=str)