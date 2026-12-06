"""Smoke test: syntetyczne dane D1, detect dla kazdego i, backtest, pipeline."""
from __future__ import annotations

from typing import Optional

import pandas as pd
import pytest

from core import data_loader
from core.backtest import run_backtest
from core.pipeline import run
from core.setups import detect


def _synthetic_df(seed: int, n: int = 1500) -> pd.DataFrame:
    """1500 swiec syntetycznych: trend, korekty, szum, ziarno `seed`."""
    import numpy as np

    rng = np.random.default_rng(seed)
    close = 100.0 + 0.3 * pd.Series(range(n)) + pd.Series(rng.normal(0, 0.5, n))
    # Korekty co ok. 100 swiec
    for start in range(100, n, 100):
        close.iloc[start : start + 10] *= 0.995
    open_ = close - 0.2
    high = close + 1.0
    low = close - 1.0
    dates = pd.date_range("2020-01-01", periods=n, freq="D")
    df = pd.DataFrame(
        {"open": open_, "high": high, "low": low, "close": close}, index=dates
    )
    from core.indicators import add_indicators

    return add_indicators(df)


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_smoke_detect_all_bars(seed: int) -> None:
    df = _synthetic_df(seed)
    signals_per_setup: dict[str, int] = {}
    for i in range(260, len(df)):
        sig = detect(df, i)
        if sig is not None:
            signals_per_setup[sig.type] = signals_per_setup.get(sig.type, 0) + 1
            assert sig.rr == 2.5, f"seed={seed} i={i}: RR={sig.rr}"
            assert 1.0 <= sig.stop_atr <= 3.0, (
                f"seed={seed} i={i}: stop_atr={sig.stop_atr}"
            )
            if sig.direction == "LONG":
                assert sig.stop < sig.entry < sig.target, (
                    f"seed={seed} i={i}: LONG stop={sig.stop} entry={sig.entry} target={sig.target}"
                )
            else:
                assert sig.target < sig.entry < sig.stop, (
                    f"seed={seed} i={i}: SHORT target={sig.target} entry={sig.entry} stop={sig.stop}"
                )
    print(f"\n[seed={seed}] sygnaly per setup: {signals_per_setup}")


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_smoke_backtest_and_pipeline(seed: int, monkeypatch: pytest.MonkeyPatch) -> None:
    df = _synthetic_df(seed)

    def fake_fetch_d1(symbol: str, period: str = "10y") -> tuple[Optional[pd.DataFrame], Optional[str]]:
        return df.copy(), None

    monkeypatch.setattr(data_loader, "fetch_d1", fake_fetch_d1)

    # Backtest na tej ramce (monkeypatch fetch_d1 w data_loader)
    report = run_backtest(years=1)
    assert report is not None

    # Pipeline dla jednego instrumentu: status w {READY, WATCH, NO_SETUP}, nigdy DATA_ERROR
    result = run(symbols=["us500"])
    instruments = result.get("instruments", [])
    us500 = next((x for x in instruments if x["symbol"] == "us500"), None)
    assert us500 is not None
    assert us500["status"] in ("READY", "WATCH", "NO_SETUP")
    assert us500["status"] != "DATA_ERROR"