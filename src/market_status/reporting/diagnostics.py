"""Diagnostyka przebiegu — raportowanie błędów, ostrzeżeń i statystyk
przebiegu silnika. Używane do monitorowania i debugowania.
"""

from __future__ import annotations

from ..contracts import EngineRunReport


def diagnostic_summary(report: EngineRunReport) -> dict:
    """Zwraca krótkie podsumowanie diagnostyczne przebiegu."""
    return {
        "run_id": report.run_id,
        "generated_at": report.generated_at.isoformat(),
        "engine_status": report.engine_status,
        "total_instruments": report.total_instruments,
        "successful_instruments": report.successful_instruments,
        "data_error_instruments": report.data_error_instruments,
        "signals_ready": report.signals_ready,
        "error_count": len(report.errors),
        "errors": report.errors,
        "all_ok": report.engine_status == "OK" and report.data_error_instruments == 0,
    }


def format_diagnostic_text(report: EngineRunReport) -> str:
    """Zwraca diagnostykę jako czytelny tekst (do logów lub konsoli)."""
    lines = [
        f"Market Status — Raport przebiegu ({report.run_id})",
        f"Czas: {report.generated_at.isoformat()}",
        f"Status silnika: {report.engine_status}",
        f"Instrumenty: {report.successful_instruments}/{report.total_instruments} pomyślnie",
        f"Błędy danych: {report.data_error_instruments}",
        f"Sygnały READY: {report.signals_ready}",
        f"Błędy: {len(report.errors)}",
    ]
    for err in report.errors:
        lines.append(f"  - {err}")
    return "\n".join(lines)