"""Testy lite/run.py: zaokraglanie cen, pole pullback, struktura wyjścia.

Wszystkie testy dzialaja offline na zestawie fixtures (bez sieci).
"""

from pathlib import Path

import pytest

from lite.run import FIXTURES_DIR, _round_price, process_symbol
from lite.trend import BRAK, DOWN, RANGE, UP, direction, trend_tf

SNAPSHOT = FIXTURES_DIR / "2026-12-05"


def _make_df(closes, tf):
    import pandas as pd

    close = pd.Series(closes, dtype="float64")
    return pd.DataFrame(
        {"open": close, "high": close + 1.0, "low": close - 1.0, "close": close}
    )


def test_round_price_jpy_3_places():
    assert _round_price("usdjpy", 149.123456) == 149.123
    assert _round_price("usdjpy", 149.1235) == 149.124


def test_round_price_fx_4_places():
    assert _round_price("eurusd", 1.0854321) == 1.0854
    assert _round_price("eurpln", 4.32109) == 4.3211
    assert _round_price("usdpln", 3.99999) == 4.0


def test_round_price_other_2_places():
    assert _round_price("w20", 2123.456) == 2123.46
    assert _round_price("gold", 3301.5) == 3301.5
    assert _round_price("us500", 5432.1) == 5432.1


def test_round_price_none():
    assert _round_price("eurusd", None) is None


def test_pullback_rule_1d_up_4h_range():
    # 1D trendowy UP, 4H w RANGE -> kierunek BRAK, pullback=True, reason bez zmian.
    df_1d = _make_df([100.0 + i * 2.0 for i in range(260)], "1D")
    df_4h = _make_df([100.0] * 230, "4H")
    t1 = trend_tf(df_1d, "1D")
    t4 = trend_tf(df_4h, "4H")
    assert t1["trend"] == UP
    assert t4["trend"] == RANGE
    d, c, r = direction(t1["trend"], t4["trend"], True)
    assert d == BRAK
    assert "brak potwierdzenia kierunku na 4H" in r
    pullback = (t1["trend"] in (UP, DOWN)) and (t4["trend"] == RANGE)
    assert pullback is True


def test_pullback_rule_1d_down_4h_range():
    df_1d = _make_df([400.0 - i * 2.0 for i in range(260)], "1D")
    df_4h = _make_df([100.0] * 230, "4H")
    t1 = trend_tf(df_1d, "1D")
    t4 = trend_tf(df_4h, "4H")
    assert t1["trend"] == DOWN
    assert t4["trend"] == RANGE
    pullback = (t1["trend"] in (UP, DOWN)) and (t4["trend"] == RANGE)
    assert pullback is True


def test_no_pullback_when_4h_not_range():
    df_1d = _make_df([100.0 + i * 2.0 for i in range(260)], "1D")
    df_4h = _make_df([100.0 + i * 1.0 for i in range(230)], "4H")
    t1 = trend_tf(df_1d, "1D")
    t4 = trend_tf(df_4h, "4H")
    pullback = (t1["trend"] in (UP, DOWN)) and (t4["trend"] == RANGE)
    assert pullback is False


@pytest.mark.skipif(not SNAPSHOT.is_dir(), reason="brak katalogu fixtures/2026-12-05")
def test_process_symbol_structure_offline():
    """Każdy symbol z fixtures daje entry z polami, pullback jest bool,
    cena zaokraglona wedlug klasy symbolu, kierunek BRAk gdy pullback."""
    for symbol in ["w20", "us500", "gold", "eurusd", "usdjpy"]:
        entry = process_symbol(symbol, snapshot_dir=SNAPSHOT)
        assert set(entry.keys()) >= {
            "symbol", "cena", "atr_4h", "trend_1d", "trend_4h",
            "direction", "conviction", "reason", "pullback", "data_ok",
        }
        assert entry["symbol"] == symbol
        assert isinstance(entry["pullback"], bool)
        if entry["pullback"]:
            assert entry["direction"] == BRAK
            assert entry["conviction"] == "brak"
        if entry["cena"] is not None:
            sym = symbol.lower()
            if sym in {"usdjpy"}:
                assert entry["cena"] == round(entry["cena"], 3)
            elif sym in {"eurusd", "eurpln", "usdpln", "usdjpy"}:
                assert entry["cena"] == round(entry["cena"], 4)
            else:
                assert entry["cena"] == round(entry["cena"], 2)
