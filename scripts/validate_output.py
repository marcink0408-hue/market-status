"""Walidator plików wyjściowych przed publikacją przez GitHub Actions."""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

OUTPUT_DIR = Path("output")
REQUIRED_FILES = [
    "status.json",
    "ohlc.json",
    "decisions_log.json",
    "classic_patterns.json",
    "signals_history.json",
    "candle_partials.json",
    "candle_patterns.json",
]
SYMBOLS = [
    "w20", "us500", "gold", "silver", "eurpln", "eurusd",
    "usdpln", "usdjpy", "copper", "eu50", "uk100",
]
REQUIRED_TIMEFRAMES = ["1H", "4H", "1D"]
ALLOWED_STATUSES = {"CONFIRMED", "FORMING", "CANDIDATE", "INVALIDATED", "EXPIRED"}
ERRORS: list[str] = []


def error(msg: str) -> None:
    ERRORS.append(msg)
    print(f"BŁĄD: {msg}")


def load_json(path: Path):
    try:
        with path.open("r", encoding="utf-8-sig") as f:
            return json.load(f), None
    except FileNotFoundError:
        return None, f"plik nie istnieje: {path}"
    except json.JSONDecodeError as exc:
        return None, f"nieprawidłowy JSON w {path}: {exc}"
    except Exception as exc:
        return None, f"nie można odczytać {path}: {exc}"


def check_file_exists(filename: str) -> None:
    if not (OUTPUT_DIR / filename).is_file():
        error(f"brakujący plik: {filename}")


def check_valid_json(filename: str):
    data, err = load_json(OUTPUT_DIR / filename)
    if err:
        error(err)
        return None
    return data


def check_timestamp_not_future(field_name: str, value, source: str) -> None:
    if not isinstance(value, str):
        return
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (ValueError, AttributeError):
        return
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    if dt > datetime.now(timezone.utc):
        error(f"{source}: pole {field_name} w przyszłości: {value}")


def validate_status(data) -> None:
    if not isinstance(data, list):
        error("status.json: główny obiekt nie jest listą")
        return
    found_symbols = set()
    for entry in data:
        if not isinstance(entry, dict):
            error("status.json: element listy nie jest słownikiem")
            continue
        sym = entry.get("symbol")
        if sym:
            found_symbols.add(sym)
        updated = entry.get("updated")
        if updated:
            check_timestamp_not_future("updated", updated, "status.json")
        tfs = entry.get("timeframes")
        if not isinstance(tfs, dict):
            error(f"status.json: brak timeframes dla {sym}")
            continue
        for tf in REQUIRED_TIMEFRAMES:
            if tf not in tfs:
                error(f"status.json: brak interwału {tf} dla {sym}")
    missing = set(SYMBOLS) - found_symbols
    if missing:
        error(f"status.json: brakujące instrumenty: {sorted(missing)}")


def validate_ohlc(data) -> None:
    if not isinstance(data, dict):
        error("ohlc.json: główny obiekt nie jest słownikiem")
        return
    if "schema_version" not in data:
        error("ohlc.json: brak pola schema_version")
    generated_at = data.get("generated_at")
    if generated_at:
        check_timestamp_not_future("generated_at", generated_at, "ohlc.json")
    symbols = data.get("symbols")
    if not isinstance(symbols, dict):
        error("ohlc.json: brak pola symbols")
        return
    found = set(symbols.keys())
    missing = set(SYMBOLS) - found
    if missing:
        error(f"ohlc.json: brakujące instrumenty: {sorted(missing)}")
    for sym, sym_data in symbols.items():
        if not isinstance(sym_data, dict):
            error(f"ohlc.json: dane dla {sym} nie są słownikiem")
            continue
        candles = sym_data.get("candles")
        if not isinstance(candles, list):
            error(f"ohlc.json: brak candles dla {sym}")


def validate_decisions_log(data) -> None:
    if not isinstance(data, dict):
        error("decisions_log.json: główny obiekt nie jest słownikiem")
        return
    if "schema_version" not in data:
        error("decisions_log.json: brak pola schema_version")
    decisions = data.get("decisions")
    if not isinstance(decisions, list):
        error("decisions_log.json: decyzje nie są listą")


def validate_classic_patterns(data) -> None:
    if not isinstance(data, dict):
        error("classic_patterns.json: główny obiekt nie jest słownikiem")
        return
    if "schema_version" not in data:
        error("classic_patterns.json: brak pola schema_version")
    updated = data.get("updated")
    if updated:
        check_timestamp_not_future("updated", updated, "classic_patterns.json")
    symbols = data.get("symbols")
    if not isinstance(symbols, dict):
        error("classic_patterns.json: brak pola symbols")


def validate_signals_history(data) -> None:
    if not isinstance(data, dict):
        error("signals_history.json: główny obiekt nie jest słownikiem")
        return
    if "schema_version" not in data:
        error("signals_history.json: brak pola schema_version")
    signals = data.get("signals")
    if not isinstance(signals, list):
        error("signals_history.json: sygnały nie są listą")
    updated = data.get("updated")
    if updated:
        check_timestamp_not_future("updated", updated, "signals_history.json")


def validate_candle_patterns(data) -> None:
    if not isinstance(data, dict):
        error("candle_patterns.json: główny obiekt nie jest słownikiem")
        return
    if "schema_version" not in data:
        error("candle_patterns.json: brak pola schema_version")
    generated_at = data.get("generated_at")
    if generated_at:
        check_timestamp_not_future("generated_at", generated_at, "candle_patterns.json")
    timeframes = data.get("timeframes")
    if not isinstance(timeframes, list):
        error("candle_patterns.json: brak pola timeframes")
    else:
        missing_tfs = set(REQUIRED_TIMEFRAMES) - set(timeframes)
        if missing_tfs:
            error(f"candle_patterns.json: brakujące interwały: {sorted(missing_tfs)}")
    symbols = data.get("symbols")
    if not isinstance(symbols, dict):
        error("candle_patterns.json: brak pola symbols")
        return
    found = set(symbols.keys())
    missing = set(SYMBOLS) - found
    if missing:
        error(f"candle_patterns.json: brakujące instrumenty: {sorted(missing)}")
    seen_ids = set()
    for sym, sym_data in symbols.items():
        if not isinstance(sym_data, dict):
            error(f"candle_patterns.json: dane dla {sym} nie są słownikiem")
            continue
        for tf in REQUIRED_TIMEFRAMES:
            tf_data = sym_data.get(tf)
            if tf_data is None:
                continue
            if not isinstance(tf_data, list):
                error(f"candle_patterns.json: {sym}/{tf} nie jest listą")
                continue
            for record in tf_data:
                if not isinstance(record, dict):
                    error(f"candle_patterns.json: {sym}/{tf} rekord nie jest słownikiem")
                    continue
                rid = record.get("id")
                if rid:
                    if rid in seen_ids:
                        error(f"candle_patterns.json: duplikat id: {rid}")
                    seen_ids.add(rid)
                status = record.get("status")
                if status and status not in ALLOWED_STATUSES:
                    error(f"candle_patterns.json: nieznany status: {status}")


def validate_candle_partials(data) -> None:
    if not isinstance(data, dict):
        error("candle_partials.json: główny obiekt nie jest słownikiem")
        return
    if "schema_version" not in data:
        error("candle_partials.json: brak pola schema_version")
    generated_at = data.get("generated_at")
    if generated_at:
        check_timestamp_not_future("generated_at", generated_at, "candle_partials.json")
    timeframes = data.get("timeframes")
    if not isinstance(timeframes, list):
        error("candle_partials.json: brak pola timeframes")
    else:
        missing_tfs = set(REQUIRED_TIMEFRAMES) - set(timeframes)
        if missing_tfs:
            error(f"candle_partials.json: brakujące interwały: {sorted(missing_tfs)}")
    symbols = data.get("symbols")
    if not isinstance(symbols, dict):
        error("candle_partials.json: brak pola symbols")


VALIDATORS = {
    "status.json": validate_status,
    "ohlc.json": validate_ohlc,
    "decisions_log.json": validate_decisions_log,
    "classic_patterns.json": validate_classic_patterns,
    "signals_history.json": validate_signals_history,
    "candle_patterns.json": validate_candle_patterns,
    "candle_partials.json": validate_candle_partials,
}


def main() -> int:
    if not OUTPUT_DIR.is_dir():
        error(f"katalog output/ nie istnieje: {OUTPUT_DIR.resolve()}")
        return 1

    for filename in REQUIRED_FILES:
        check_file_exists(filename)

    for filename in REQUIRED_FILES:
        path = OUTPUT_DIR / filename
        if not path.is_file():
            continue
        data = check_valid_json(filename)
        if data is None:
            continue
        validator = VALIDATORS.get(filename)
        if validator:
            validator(data)

    if ERRORS:
        print(f"\nWalidacja nieudana: {len(ERRORS)} błąd(ów).")
        return 1

    print("Walidacja zakończona sukcesem: wszystkie 7 plików poprawnych.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
