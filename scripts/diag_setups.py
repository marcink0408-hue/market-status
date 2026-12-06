"""Diagnostyka setupow (nie test): na syntetycznym wieloletnim ruchu z korektami
wypisuje, ile sygnałow kazdego typu wykrywa (do porównania z backtestem).

Uruchom: python scripts/diag_setups.py
"""

from __future__ import annotations

import pandas as pd

from core.config import INSTRUMENTS, MIN_BARS
from core import data_loader
from core import indicators
from core import setups


def _synthetic_multi_year(n_years: int = 10, symbol: str = "SYN") -> pd.DataFrame:
    """Syntetyczny ruch wieloletni: trendy, korekty, konsolidacje (bez sieci)."""
    n = 252 * n_years
    dates = pd.date_range("2015-01-01", periods=n, freq="B")
    rng = pd.Series(range(n))
    close = 100.0 + 0.05 * rng + 20.0 * pd.Series(
        __import__("numpy").sin(rng / 50.0)
    ).values
    open_ = close - 0.15
    high = close + 0.90
    low = close - 0.90
    # Korekty: okresowo odwroc kierunek na 20-40 swiec
    for start in range(500, n, 1500):
        seg = slice(start, min(start + 30, n))
        close[seg] = close[start] - 0.1 * pd.Series(range(len(close[seg])))
    df = pd.DataFrame(
        {"open": open_, "high": high, "low": low, "close": close}, index=dates
    )
    return add_indicators(df)


def main() -> None:
    df = _synthetic_multi_year()
    n = len(df)
    counts: dict[str, int] = {}
    examples: dict[str, str] = {}
    i = 200  # zaczyna po wyznaczeniu wskaznikow
    while i < n:
        sig = setups.detect(df, i)
        if sig is not None:
            key = f"{sig.type} {sig.direction}"
            counts[key] = counts.get(key, 0) + 1
            if key not in examples:
                examples[key] = (
                    f"{df.index[i].date()} entry={sig.entry} stop={sig.stop} "
                    f"target={sig.target} rr={sig.rr}"
                )
            i += setups.VALID_BARS if hasattr(setups, "VALID_BARS") else 3
        else:
            i += 1
    print(f"Sygnały wykryte na {n} swiecach (syntetyczny ruch {df.index[0].date()}-{df.index[-1].date()}):")
    for key in sorted(counts):
        print(f"  {key:<16} {counts[key]:4d}  przyklad: {examples[key]}")
    print("Razem:", sum(counts.values()))


if __name__ == "__main__":
    main()
