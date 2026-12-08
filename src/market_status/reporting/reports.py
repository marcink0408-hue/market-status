"""Raporty — wygenerowanie plików wynikowych (JSON) dla frontendu i integracji.

JSON jest kontraktem publikacji wyników. Pliki są zapisywane w output/
(gitignored) i mogą być pobierane przez frontend lub integracje.
"""

from __future__ import annotations

import json
import os
from datetime import datetime

from ..contracts import EngineRunReport, MarketAnalysis


class JSONReportPublisher:
    """Publikuje wyniki analizy jako pliki JSON."""

    def __init__(self, output_dir: str = "output"):
        self.output_dir = output_dir
        os.makedirs(output_dir, exist_ok=True)

    def publish_state(
        self,
        report: EngineRunReport,
        filename: str = "state.json",
    ) -> str:
        """Zapisuje state.json z analizami per instrument."""
        state = {
            "generated_at": report.generated_at.isoformat(),
            "engine_status": report.engine_status,
            "total_instruments": report.total_instruments,
            "successful_instruments": report.successful_instruments,
            "data_error_instruments": report.data_error_instruments,
            "signals_ready": report.signals_ready,
            "errors": report.errors,
            "instruments": [
                {
                    "symbol": a.symbol,
                    "xtb_symbol": a.xtb_symbol,
                    "group": a.group,
                    "price": a.price,
                    "atr": a.atr,
                    "atr_pct": a.atr_pct,
                    "regime": a.market_context.regime,
                    "trend_direction": a.market_context.trend_direction,
                    "engine_status": a.engine_status,
                    "error": a.error,
                    "strategies": [
                        {
                            "strategy_id": s.strategy_id,
                            "strategy_name": s.strategy_name,
                            "direction": s.direction,
                            "conformity_pct": s.conformity_pct,
                            "evidence_status": s.evidence_status,
                            "is_ready": s.is_ready,
                            "conditions_met": s.conditions_met,
                            "conditions_missing": s.conditions_missing,
                        }
                        for s in a.strategy_results
                    ],
                    "best_strategy_id": a.best_strategy_id,
                    "correlation_warning": a.correlation_warning,
                }
                for a in report.analyses
            ],
        }
        path = os.path.join(self.output_dir, filename)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(state, f, indent=2, ensure_ascii=False, default=str)
        os.replace(tmp, path)
        return path

    def publish_analysis(
        self,
        analysis: MarketAnalysis,
        filename: Optional[str] = None,
    ) -> str:
        """Zapisuje pojedynczą analizę instrumentu jako JSON."""
        if filename is None:
            filename = f"{analysis.symbol}.json"
        path = os.path.join(self.output_dir, filename)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(analysis.model_dump(), f, indent=2, ensure_ascii=False, default=str)
        os.replace(tmp, path)
        return path


