# tests/test_snapshot_offline.py — test opcji --snapshot w offline_run (mock, bez sieci)
from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from scripts.offline_run import _mock_fetch_all, _SNAPSHOT_DIR  # noqa: E402


def _write_csv(path: Path, rows: list[tuple[str, float, float, float, float]]) -> None:
    df = pd.DataFrame(rows, columns=["datetime_utc", "open", "high", "low", "close"])
    df["datetime_utc"] = pd.to_datetime(df["datetime_utc"], utc=True)
    df = df.set_index("datetime_utc").sort_index()
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=True)


def test_mock_fetch_all_reads_csv_snapshot(tmp_path: Path) -> None:
    """_mock_fetch_all z snapshot_dir wczytuje CSV zamiast ohlc.json."""
    sym = "test_sym"
    rows_1h = [
        ("2026-11-20 08:00:00+00", 1.0, 1.1, 0.9, 1.05),
        ("2026-11-20 09:00:00+00", 1.05, 1.15, 1.0, 1.1),
    ]
    rows_4h = [
        ("2026-11-20 08:00:00+00", 1.0, 1.2, 0.9, 1.1),
    ]
    rows_1d = [
        ("2026-11-20 00:00:00+00", 1.0, 1.25, 0.9, 1.15),
    ]
    _write_csv(tmp_path / f"{sym}_1H.csv", rows_1h)
    _write_csv(tmp_path / f"{sym}_4H.csv", rows_4h)
    _write_csv(tmp_path / f"{sym}_1D.csv", rows_1d)

    data = _mock_fetch_all(sym, snapshot_dir=tmp_path)

    assert set(data.keys()) == {"1H", "4H", "Daily"}
    assert len(data["1H"]) == 2
    assert len(data["4H"]) == 1
    assert len(data["Daily"]) == 1
    assert float(data["1H"]["close"].iloc[-1]) == 1.1
    assert float(data["4H"]["close"].iloc[0]) == 1.1
    assert float(data["Daily"]["close"].iloc[0]) == 1.15
    assert data["1H"].index.tz is not None


def test_mock_fetch_all_missing_csv_returns_empty(tmp_path: Path) -> None:
    """Brak plików CSV w katalogu snapshot -> pusty dict."""
    data = _mock_fetch_all("nonexistent", snapshot_dir=tmp_path)
    assert data == {}
