"""Testy ladowania ze snapshotu CSV (offline, bez sieci).

Uzywa jednego, commitowanego snapshotu: data/snapshots/2026-12-05/.
"""

from pathlib import Path

import pytest

from lite.data import load_candles

ROOT = Path(__file__).resolve().parents[2]
SNAPSHOT = ROOT / "data" / "snapshots" / "2026-12-05"


def _snapshot_exists():
    return SNAPSHOT.is_dir()


@pytest.mark.skipif(not _snapshot_exists(), reason="brak katalogu snapshotu 2026-12-05")
def test_load_w20_1d_from_snapshot():
    df = load_candles("w20", "1D", snapshot_dir=SNAPSHOT)
    assert list(df.columns) == ["open", "high", "low", "close"]
    assert len(df) >= 1  # snapshot ma 120 swiec 1D (< progu 250 -> silnik zwroci UNKNOWN)
    assert df.index.tz is not None
    assert df.index.is_monotonic_increasing


@pytest.mark.skipif(not _snapshot_exists(), reason="brak katalogu snapshotu 2026-12-05")
@pytest.mark.parametrize(
    "symbol,tf",
    [
        ("w20", "1D"),
        ("w20", "4H"),
        ("us500", "1D"),
        ("gold", "4H"),
        ("copper", "1D"),
        ("uk100", "4H"),
    ],
)
def test_load_all_symbols_tfs(symbol, tf):
    df = load_candles(symbol, tf, snapshot_dir=SNAPSHOT)
    assert len(df) >= 1, f"{symbol}_{tf}: pusty snapshot"
    assert list(df.columns) == ["open", "high", "low", "close"]
    assert not df[["open", "high", "low", "close"]].isna().any().any()
    assert (df["high"] >= df[["open", "close", "low"]].max(axis=1)).all()
    assert (df["low"] <= df[["open", "close", "high"]].min(axis=1)).all()
