# tests/test_classic_detection_single.py
# ETAP 13F-8A.5: regresja usunięcia podwójnej detekcji klasycznych formacji.
# Wszystkie testy izolują pliki stanu w tmp_path — nie modyfikują output/.

from collections import Counter
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

import pandas as pd
import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
import sys
sys.path.insert(0, str(ROOT))

from config import CLASSIC_PATTERN_TIMEFRAMES, SYMBOLS


def _make_df():
    base = pd.Timestamp("2026-01-01", tz="UTC")
    n = 100
    return pd.DataFrame(
        {
            "open": np.full(n, 100.0),
            "high": np.full(n, 101.0),
            "low": np.full(n, 99.0),
            "close": np.full(n, 100.0),
        },
        index=pd.date_range(base, periods=n, freq="h", tz="UTC"),
    )


def _get_patches(update_side_effect=None):
    """Zwraca listę obiektów patch dla zewnętrznych zależności analyzera."""
    data = {tf: _make_df().copy() for tf in ("1H", "4H", "Daily")}

    if update_side_effect is None:
        update_side_effect = lambda symbol, timeframe, df_arg, candidates, state: (
            [], {"symbols": {symbol: []}}, state
        )

    return [
        patch("analysis.analyzer.fetch_all", lambda symbol_key: data),
        patch("analysis.analyzer.update_patterns_for_symbol_tf", update_side_effect),
        patch(
            "analysis.analyzer.analyze_tf",
            lambda df, tf, symbol="": {
                "symbol": symbol,
                "timeframe": tf,
                "renko": {},
                "harmonics": [],
                "candles": [],
                "candles_partial": [],
                "candle_patterns": [],
                "market_levels": {},
                "bars": 100,
                "last_close": 100.0,
                "last_time": "2026-01-01",
                "last_closed_candle": None,
                "error": None,
            },
        ),
        patch("analysis.analyzer.compute_zones_for_symbol", lambda *a, **k: {}),
        patch("analysis.analyzer.make_decision", lambda *a, **k: {"decision": "BRAK"}),
        patch(
            "analysis.analyzer.evaluate_signal",
            lambda *a, **k: {
                "decision": "BRAK",
                "confidence": 0,
                "base_confidence": 0,
                "entry": None,
                "stop": None,
                "target": None,
                "rr": None,
                "levels_timeframe": "4H",
                "price": None,
                "pillars": 0,
                "modules": {},
                "contradiction": False,
                "daily_align": 0,
                "timeframe_alignment": {},
                "levels_basis": None,
                "levels_by_timeframe": {},
                "last_bar_time": None,
                "atr": None,
                "reasons": [],
                "harmonic": None,
                "candle": None,
                "renko_signal": None,
            },
        ),
        patch("analysis.analyzer.manage_lifecycle", lambda *a, **k: {}),
        patch(
            "analysis.analyzer.calculate_readiness",
            lambda *a, **k: {"readiness_pct": 0, "blockers": []},
        ),
        patch("analysis.analyzer.build_chart_payload", lambda *a, **k: {}),
    ]


def test_run_daily_does_not_call_append_classic_patterns():
    """run_daily.py nie importuje ani nie wywołuje append_classic_patterns."""
    import run_daily
    from run_daily import main
    import inspect

    assert not hasattr(run_daily, "append_classic_patterns")
    assert "append_classic_patterns" not in inspect.getsource(main)


def test_analyze_symbol_single_classic_detection_per_tf(tmp_path):
    """analyze_symbol() wykonuje detekcję klasyczną tylko raz dla każdego interwału."""
    from analysis import analyzer

    calls = []

    with ExitStack() as stack:
        stack.enter_context(patch("analysis.analyzer.detect_for_symbol_tf",
                                  lambda df, symbol, timeframe: calls.append((symbol, timeframe)) or []))
        stack.enter_context(patch("analysis.analyzer.save_state", lambda state: None))
        stack.enter_context(patch("analysis.analyzer.save_presentation", lambda all_pres: None))
        for p in _get_patches():
            stack.enter_context(p)
        analyzer.analyze_symbol("w20")

    expected_tfs = set(CLASSIC_PATTERN_TIMEFRAMES)
    actual_tfs = {tf for _, tf in calls}
    assert actual_tfs == expected_tfs, f"Oczekiwano {expected_tfs}, otrzymano {actual_tfs}"

    tf_counts = Counter(tf for _, tf in calls)
    for tf, count in tf_counts.items():
        assert count == 1, f"Interwał {tf} wywołany {count} razy, oczekiwano 1"


def test_classic_state_saved_once_per_symbol(tmp_path):
    """Zapis stanu klasycznych formacji odbywa się raz na symbol (nie przez adapter)."""
    from analysis import analyzer

    with ExitStack() as stack:
        stack.enter_context(patch("analysis.analyzer.detect_for_symbol_tf",
                                  lambda df, symbol, timeframe: []))
        mock_save_state = stack.enter_context(patch("analysis.analyzer.save_state"))
        mock_save_pres = stack.enter_context(patch("analysis.analyzer.save_presentation"))
        for p in _get_patches():
            stack.enter_context(p)
        analyzer.analyze_symbol("w20")

    assert mock_save_state.call_count == 1, f"save_state wywołane {mock_save_state.call_count} razy, oczekiwano 1"
    assert mock_save_pres.call_count == 1, f"save_presentation wywołane {mock_save_pres.call_count} razy, oczekiwano 1"


def test_analyze_all_presentation_contains_symbols_and_timeframes(tmp_path):
    """analyze_all() przekazuje symbole i interwały do mechanizmu zapisu prezentacji."""
    from analysis import analyzer

    with ExitStack() as stack:
        stack.enter_context(patch("analysis.analyzer.detect_for_symbol_tf",
                                  lambda df, symbol, timeframe: []))
        mock_save_pres = stack.enter_context(patch("analysis.analyzer.save_presentation"))
        for p in _get_patches():
            stack.enter_context(p)
        symbols_to_test = list(SYMBOLS.keys())[:2]
        orig_symbols = analyzer.SYMBOLS
        analyzer.SYMBOLS = {k: orig_symbols[k] for k in symbols_to_test}
        try:
            analyzer.analyze_all()
        finally:
            analyzer.SYMBOLS = orig_symbols

    assert mock_save_pres.call_count == len(symbols_to_test), (
        f"Oczekiwano {len(symbols_to_test)} wywołań save_presentation, otrzymano {mock_save_pres.call_count}"
    )
    # Zbieramy wszystkie symbole z wszystkich wywołań save_presentation (każde analyze_symbol
    # generuje presentation tylko dla swojego symbolu; save_production łączy je w pliku wyjściowym).
    seen_symbols = set()
    for call_args in mock_save_pres.call_args_list:
        all_pres = call_args[0][0]
        for tf, pres in all_pres.items():
            assert "symbols" in pres, f"Brak klucza 'symbols' w prezentacji dla {tf}"
            seen_symbols.update(pres.get("symbols", {}).keys())
    for sym in symbols_to_test:
        assert sym in seen_symbols, f"Symbol {sym} nieobecny w żadnej prezentacji"