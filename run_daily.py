# run_daily.py
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from analysis.analyzer import analyze_all
from analysis.alerts import check_and_alert
from analysis.decision_log import append_decisions
from analysis.signal_history import append_signal_history
from analysis.classic_patterns import append_classic_patterns
import json

def _update_ohlc_history(chart_data, out_dir):
    """Archiwizuje świece OHLC w output/ohlc_history.json (Etap B, instrukcja)."""
    hist_path = out_dir / "ohlc_history.json"
    history = {"schema_version": 1, "timeframe": "4H", "symbols": {}}
    if hist_path.exists():
        try:
            history = json.loads(hist_path.read_text(encoding="utf-8"))
        except Exception:
            history = {"schema_version": 1, "timeframe": "4H", "symbols": {}}

    for symbol, payload in (chart_data.get("symbols") or {}).items():
        new_candles = payload.get("candles") or []
        old_candles = (history.get("symbols") or {}).get(symbol) or []

        # 3. Połącz stare i nowe świece
        merged = list(old_candles) + list(new_candles)

        # 4. Usuń duplikaty po czasie świecy (zostaje ostatnia wersja)
        by_time = {}
        for c in merged:
            t = c.get("time")
            if t is None:
                continue
            by_time[t] = c

        # 5. Posortuj chronologicznie
        history.setdefault("symbols", {})[symbol] = sorted(
            by_time.values(), key=lambda x: x["time"]
        )

    # 6. Zapisz archiwum atomowo
    tmp_hist = hist_path.with_suffix(".json.tmp")
    tmp_hist.write_text(
        json.dumps(history, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )
    tmp_hist.replace(hist_path)

def main():
    print("=== Market Status – codzienna analiza ===")
    results = analyze_all()
    out_dir = ROOT / "output"
    out_dir.mkdir(exist_ok=True)
    chart_data = {
        "schema_version": 2,
        "generated_at": __import__("datetime").datetime.now(__import__("datetime").timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "timeframe": "4H", "timeframes": ["1H", "4H", "1D"], "symbols": {}
    }
    public_results = []
    for item in results:
        clean = dict(item)
        payloads = clean.pop("_charts", None)
        legacy_payload = clean.pop("_chart", None)
        if payloads:
            default_payload = payloads.get("4H") or legacy_payload
            if default_payload is not None:
                chart_data["symbols"][item.get("symbol")] = {
                    **default_payload, "timeframes": payloads,
                }
        elif legacy_payload is not None:
            chart_data["symbols"][item.get("symbol")] = legacy_payload
        public_results.append(clean)
    chart_path = out_dir / "ohlc.json"
    tmp_chart = chart_path.with_suffix(".json.tmp")
    tmp_chart.write_text(json.dumps(chart_data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    tmp_chart.replace(chart_path)
    out = out_dir / "status.json"
    tmp = out.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(public_results, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(out)
    print(f"Zapisano status i dane wykresów w {out_dir}")

    # --- ETAP 13C: częściowe formacje świecowe ---
    _write_candle_partials(results, out_dir)
    _write_candle_patterns(results, out_dir)

    # --- Etap B: archiwizacja OHLC ---
    _update_ohlc_history(chart_data, out_dir)
    print(f"Zapisano archiwum OHLC w {out_dir / 'ohlc_history.json'}")

    print("\n=== Log decyzji ===")
    append_decisions(results)

    print("\n=== Log sygnalow (Etap C) ===")
    append_signal_history(results)

    print("\n=== Klasyczne formacje (Etap D) ===")
    append_classic_patterns(results)

    print("\n=== Sprawdzanie alertow ===")
    check_and_alert()
    print("\nGotowe.")

def _write_candle_partials(results: list, out_dir) -> None:
    """Zbiera częściowe formacje ze wszystkich wyników i zapisuje do candle_partials.json."""
    from datetime import datetime, timezone

    payload = {
        "schema_version": 1,
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "timeframes": ["1H", "4H", "1D"],
        "symbols": {},
    }

    for item in results:
        symbol = item.get("symbol")
        if not symbol:
            continue
        timeframes = item.get("timeframes") or {}
        sym_data = {}
        for raw_tf, frame in timeframes.items():
            canonical = "1D" if raw_tf == "Daily" else raw_tf
            partials = frame.get("candles_partial") or []
            if partials:
                sym_data[canonical] = partials
        if sym_data:
            payload["symbols"][symbol] = sym_data

    if not payload["symbols"]:
        # Nic do zapisania — nie tworzymy pustego pliku, aby nie nadpisać starego bez potrzeby.
        return

    out_path = out_dir / "candle_partials.json"
    tmp_path = out_path.with_suffix(".json.tmp")
    try:
        tmp_path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        tmp_path.replace(out_path)
        print(f"Zapisano częściowe formacje świecowe w {out_path}")
    except Exception as e:
        print(f"[BŁĄD] Zapis candle_partials.json: {e}")


def _write_candle_patterns(results: list, out_dir) -> None:
    """Zapisuje pełne wyniki detekcji 33 rodzin do output/candle_patterns.json.

    Odczytuje już obliczone pole 'candle_patterns' z wyników analizy — nie
    uruchamia ponownie detektorów. Grupuje dane według symbols[symbol][timeframe],
    deduplikuje po pełnym 'id' i zapisuje atomowo przez plik tymczasowy.
    """
    from datetime import datetime, timezone

    payload = {
        "schema_version": 1,
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "timeframes": ["1H", "4H", "1D"],
        "symbols": {},
    }

    for item in results:
        symbol = item.get("symbol")
        if not symbol:
            continue
        timeframes = item.get("timeframes") or {}
        sym_data = {}
        for raw_tf, frame in timeframes.items():
            canonical = "1D" if raw_tf == "Daily" else raw_tf
            patterns = frame.get("candle_patterns") or []
            if patterns:
                seen_ids = set()
                deduped = []
                for r in patterns:
                    rid = r.get("id")
                    if rid is None or rid in seen_ids:
                        continue
                    seen_ids.add(rid)
                    deduped.append(r)
                if deduped:
                    sym_data[canonical] = deduped
        if sym_data:
            payload["symbols"][symbol] = sym_data

    out_path = out_dir / "candle_patterns.json"
    out_dir.mkdir(parents=True, exist_ok=True)
    tmp_path = out_path.with_suffix(".json.tmp")
    try:
        tmp_path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        tmp_path.replace(out_path)
        print(f"Zapisano wzorce świecowe w {out_path}")
    except Exception as e:
        print(f"[BŁĄD] Zapis candle_patterns.json: {e}")


if __name__ == "__main__":
    main()