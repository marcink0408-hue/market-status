import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from src.market_status.data.provider import YahooFinanceProvider
from src.market_status.ops.orchestrator import RunOrchestrator


def main() -> int:
    provider = YahooFinanceProvider()
    orchestrator = RunOrchestrator(provider=provider)
    result = orchestrator.run(force=True)

    generated_at = (
        result.contract.generated_at
        if result.contract
        else (result.started_at or datetime.now(timezone.utc).replace(tzinfo=None).isoformat())
    )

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

    pipeline_ok = result.status in ("FULL_SUCCESS", "PARTIAL_SUCCESS")
    if result.publication_result and not result.publication_result.ok:
        pipeline_ok = False

    if not pipeline_ok:
        print(
            f"BLAD: pipeline zakonczyl sie statusem {result.status}",
            file=sys.stderr,
        )
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
