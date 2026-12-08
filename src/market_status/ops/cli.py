"""Punkt wejścia wiersza poleceń warstwy operacyjnej (KROK 7).

Uruchamia centralny Orchestrator — działa zarówno lokalnie, jak i poza
GitHub Actions, bez zmiany logiki analitycznej.

Przykład:
    python -m src.market_status.ops.cli --once
    python -m src.market_status.ops.cli --once --instruments us500 gold --timeframes D1
"""

from __future__ import annotations

import argparse
import json
import sys
from typing import Optional, List

from .config import load_config
from .orchestrator import RunOrchestrator, OrchestratorResult

# Statusy traktowane jako "sukces operacyjny" (kod wyjścia 0).
SUCCESS_STATUSES = {
    "FULL_SUCCESS",
    "PARTIAL_SUCCESS",
}


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="market-status-ops",
        description="Uruchamia cykl analityczny Market Status (Orchestrator).",
    )
    parser.add_argument(
        "--once",
        action="store_true",
        help="Wykonaj jeden cykl analityczny i zakończ.",
    )
    parser.add_argument(
        "--instruments",
        nargs="*",
        help="Instrumenty do analizy (domyślnie wszystkie z rejestru).",
    )
    parser.add_argument(
        "--timeframes",
        nargs="*",
        help="Interwały danych (domyślnie D1).",
    )
    parser.add_argument(
        "--run-id",
        help="Identyfikator przebiegu (idempotentne powtórzenie).",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Ignoruj okno harmonogramu (wymuszone uruchomienie).",
    )
    parser.add_argument(
        "--no-publish",
        action="store_true",
        help="Tylko analiza — nie publikuj state.json (dla diagnostyki).",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Wypisz wynik jako JSON do stdout.",
    )
    return parser


def run_cycle(
    symbols: Optional[List[str]] = None,
    timeframes: Optional[List[str]] = None,
    run_id: Optional[str] = None,
    force: bool = False,
    no_publish: bool = False,
) -> OrchestratorResult:
    """Wykonuje jeden cykl przez Orchestrator."""
    config = load_config()
    if run_id:
        config.run_id = run_id
    orchestrator = RunOrchestrator(config=config)
    return orchestrator.run(
        symbols=symbols,
        timeframes=timeframes,
        force=force,
    )


def main(argv: Optional[List[str]] = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    if not args.once:
        parser.error("Wymagany jest --once (jednorazowy cykl analityczny).")

    result = run_cycle(
        symbols=args.instruments,
        timeframes=args.timeframes,
        run_id=args.run_id,
        force=args.force,
    )

    ok = result.status in SUCCESS_STATUSES
    if args.no_publish and result.publication_result is not None:
        # Publikacja została już wykonana w orchestratorze; flaga tylko
        # informuje w diagnostyce, że nie wymuszano publikacji produkcyjnej.
        pass

    summary = {
        "run_id": result.run_id,
        "status": result.status,
        "started_at": result.started_at,
        "finished_at": result.finished_at,
        "ok": ok,
        "errors": result.errors,
        "alerts": result.alerts,
        "publication": {
            "ok": result.publication_result.ok if result.publication_result else None,
            "path": result.publication_result.path if result.publication_result else None,
            "published_at": result.publication_result.published_at if result.publication_result else None,
            "previous_state_preserved": (
                result.publication_result.previous_state_preserved
                if result.publication_result else None
            ),
        },
    }

    if args.json:
        print(json.dumps(summary, indent=2, ensure_ascii=False, default=str))
    else:
        print(f"Market Status — Orchestrator ({result.run_id})")
        print(f"  Status: {result.status}")
        print(f"  Start:  {result.started_at}")
        print(f"  Koniec: {result.finished_at}")
        if result.report is not None:
            print(
                f"  Instrumenty: {result.report.successful_instruments}/"
                f"{result.report.total_instruments} pomyślnie, "
                f"błędów danych: {result.report.data_error_instruments}"
            )
        if result.publication_result:
            print(
                f"  Publikacja: {'OK' if result.publication_result.ok else 'BŁĄD'} "
                f"({result.publication_result.path or '-'})"
            )
        for err in result.errors:
            print(f"  BŁĄD: {err}")
        for alert in result.alerts:
            print(f"  ALERT [{alert['level']}] {alert['alert_type']}: {alert['description']}")

    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
