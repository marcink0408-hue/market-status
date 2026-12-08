"""Wygodny punkt wejścia do warstwy operacyjnej Market Status.

Uruchamia centralny Orchestrator (src/market_status/ops/orchestrator.py) —
działa zarówno pod GitHub Actions, jak i lokalnie poza CI, bez zmiany
logiki analitycznej. Konfiguracja wyłącznie ze zmiennych środowiskowych.

Użycie:
    python run_ops.py                       # jeden cykl, publikacja
    MARKET_STATUS_RUN_ID=run_20260101 python run_ops.py  # idempotentne powtórzenie
    python run_ops.py --instruments us500 gold --timeframes D1
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# Upewnij się, że katalog repozytorium jest na ścieżce importów
# (uruchomienie spoza katalogu głównego lub jako skrypt).
sys.path.insert(0, str(Path(__file__).resolve().parent))

from src.market_status.ops.cli import run_cycle, SUCCESS_STATUSES


def main() -> int:
    parser = argparse.ArgumentParser(
        prog="run_ops",
        description="Uruchamia cykl analityczny Market Status (Orchestrator).",
    )
    parser.add_argument("--once", action="store_true", help="Wykonaj jeden cykl.")
    parser.add_argument("--instruments", nargs="*", help="Instrumenty (domyślnie wszystkie).")
    parser.add_argument("--timeframes", nargs="*", help="Interwały (domyślnie D1).")
    parser.add_argument("--run-id", help="Identyfikator przebiegu (idempotencja).")
    parser.add_argument("--force", action="store_true", help="Ignoruj okno harmonogramu.")
    parser.add_argument("--json", action="store_true", help="Wynik jako JSON.")
    args = parser.parse_args()

    if not args.once:
        parser.error("Wymagany jest --once.")

    result = run_cycle(
        symbols=args.instruments,
        timeframes=args.timeframes,
        run_id=args.run_id,
        force=args.force,
    )

    ok = result.status in SUCCESS_STATUSES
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
        print(f"[run_ops] run_id={result.run_id} status={result.status} ok={ok}")
        if result.publication_result:
            print(
                f"[run_ops] publication={'OK' if result.publication_result.ok else 'FAILED'} "
                f"path={result.publication_result.path or '-'} "
                f"published_at={result.publication_result.published_at}"
            )
        for err in result.errors:
            print(f"[run_ops] BŁĄD: {err}")
        for alert in result.alerts:
            print(
                f"[run_ops] ALERT [{alert['level']}] {alert['alert_type']}: "
                f"{alert['description']}"
            )

    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
