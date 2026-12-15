"""Uruchamia pipeline analityczny Market Status (rebuild) dla GitHub Actions.

Wire-up: YahooFinanceProvider → RunOrchestrator → SafePublisher → state.json.
Wyjście: JSON podsumowania do stdout; kod wyjścia 0 przy sukcesie/częściowym sukcesie,
1 przy błędzie krytycznym lub braku publikacji.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

# Upewnij się, że katalog repozytorium jest na ścieżce importów.
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from src.market_status.data.provider import YahooFinanceProvider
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
    return 0


if __name__ == "__main__":
    sys.exit(main())