# lite/qualify.py
# pylint: disable=import-error
"""Sito jakości danych D1 (krok 1.2).

Kryteria (ustalone z góry, nie zmieniane po wynikach):
  - >= 2000 swiec D1
  - ostatnia swieca nie starsza niz 4 dni kalendarzowe vs data snapshotu
  - brak NaN/zer w OHLC
  - high >= max(open, close) i low <= min(open, close)
  - luki w dniach handlowych <= 2%
  - liczba dziennych skokow |close/close_prev - 1| > 12% <= 3 (daty wypisywane)
  - ATR(14)/cena > 0.05%

Wynik: beslut OK / ODRZUCONY z powodem. Odrzucone instrumenty trafia do DEFERRED.
Zero zaleznosci od analysis/. Dziala offline na ramkach OHLC.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Any

import pandas as pd
import numpy as np

from lite.config import ATR_PERIOD, SYMBOLS  # noqa: E402
from lite.trend import atr  # noqa: E402

MIN_CANDLES = 2000
MAX_LAST_AGE_DAYS = 4
MAX_JUMPS = 3
JUMP_THRESHOLD = 0.12
MAX_GAP_PCT = 2.0
MIN_ATR_RATIO = 0.0005  # 0.05%


@dataclass
class QualResult:
    symbol: str
    years: float = 0.0
    candles: int = 0
    first: str = ""
    last: str = ""
    gap_pct: float = 0.0
    gap_events: int = 0
    jumps: list[str] = field(default_factory=list)
    jumps_count: int = 0
    atr_ratio: float | None = None
    ohlc_violations: int = 0
    nan_count: int = 0
    zero_count: int = 0
    last_age_days: int | None = None
    decision: str = "ODRZUCONY"
    reasons: list[str] = field(default_factory=list)

    def as_row(self) -> dict[str, Any]:
        return {
            "symbol": self.symbol,
            "lata": round(self.years, 1),
            "swiece": self.candles,
            "pierwsza": self.first,
            "ostatnia": self.last,
            "luki_pct": round(self.gap_pct, 2),
            "skoki_daty": ", ".join(self.jumps) if self.jumps else "-",
            "skoki": self.jumps_count,
            "atr_ratio": round(self.atr_ratio, 6) if self.atr_ratio is not None else None,
            "decyzja": self.decision,
            "powod": "; ".join(self.reasons) if self.reasons else "OK",
        }


def _atr_wilder(df: pd.DataFrame, period: int = ATR_PERIOD) -> pd.Series:
    high = df["high"].astype("float64")
    low = df["low"].astype("float64")
    close = df["close"].astype("float64")
    prev = close.shift(1)
    tr = pd.concat([high - low, (high - prev).abs(), (low - prev).abs()], axis=1).max(axis=1)
    out = pd.Series(np.nan, index=tr.index, dtype="float64")
    n = len(tr)
    if n > period:
        seed = tr.iloc[1 : period + 1].mean()
        out.iloc[period] = seed
        for i in range(period + 1, n):
            out.iloc[i] = (out.iloc[i - 1] * (period - 1) + tr.iloc[i]) / period
    return out


def qualify_symbol(symbol: str, df: pd.DataFrame, snapshot_date: date) -> QualResult:
    res = QualResult(symbol=symbol)
    df = df.copy()
    df.index = pd.to_datetime(df.index, utc=True)
    if df.index.tz is not None:
        df.index = df.index.tz_convert("UTC").tz_localize(None)
    df = df.sort_index()[~df.index.duplicated(keep="last")]

    n = len(df)
    res.candles = n
    if n == 0:
        res.decision = "ODRZUCONY"
        res.reasons.append("brak swiec")
        return res

    first = df.index[0]
    last = df.index[-1]
    res.first = str(first.date())
    res.last = str(last.date())
    res.years = (last - first).days / 365.25

    res.last_age_days = (snapshot_date - last.date()).days

    res.nan_count = int(df[["open", "high", "low", "close"]].isna().any(axis=1).sum())
    res.zero_count = int(((df[["open", "high", "low", "close"]] == 0).any(axis=1)).sum())

    bad = (df["high"] < df[["open", "close"]].max(axis=1)) | (
        df["low"] > df[["open", "close"]].min(axis=1)
    )
    res.ohlc_violations = int(bad.sum())

    missing_bus = 0
    for i in range(1, n):
        g = int(np.busday_count(df.index[i - 1].date(), df.index[i].date()))
        if g > 1:
            missing_bus += g - 1
    res.gap_pct = round(missing_bus / max(n - 1, 1) * 100.0, 2)

    rets = df["close"].pct_change().abs()
    jumps = rets[rets > JUMP_THRESHOLD]
    res.jumps = [str(d.date()) for d in jumps.index]
    res.jumps_count = len(jumps)

    atr_series = _atr_wilder(df)
    last_atr = float(atr_series.iloc[-1]) if not pd.isna(atr_series.iloc[-1]) else None
    last_close = float(df["close"].iloc[-1])
    res.atr_ratio = (last_atr / last_close) if (last_atr and last_close) else None

    reasons: list[str] = []
    if n < MIN_CANDLES:
        reasons.append(f"swiece {n} < {MIN_CANDLES}")
    if res.last_age_days is None or res.last_age_days > MAX_LAST_AGE_DAYS:
        reasons.append(f"ostatnia swieca starsza niz {MAX_LAST_AGE_DAYS} dni (wiek={res.last_age_days})")
    if res.nan_count > 0:
        reasons.append(f"NaN: {res.nan_count}")
    if res.zero_count > 0:
        reasons.append(f"zerowe OHLC: {res.zero_count}")
    if res.ohlc_violations > 0:
        reasons.append(f"naruszenia OHLC: {res.ohlc_violations}")
    if res.gap_pct > MAX_GAP_PCT:
        reasons.append(f"luki {res.gap_pct}% > {MAX_GAP_PCT}%")
    if res.jumps_count > MAX_JUMPS:
        reasons.append(f"skoki >12%: {res.jumps_count} > {MAX_JUMPS} ({', '.join(res.jumps)})")
    if res.atr_ratio is None or res.atr_ratio <= MIN_ATR_RATIO:
        reasons.append(f"ATR(14)/cena {res.atr_ratio} <= {MIN_ATR_RATIO}")

    res.reasons = reasons
    res.decision = "OK" if not reasons else "ODRZUCONY"
    return res


def run_qualify(symbols: list[str], dfs: dict[str, pd.DataFrame], snapshot_date: date) -> list[QualResult]:
    return [qualify_symbol(s, dfs.get(s, pd.DataFrame()), snapshot_date) for s in symbols]


def print_table(results: list[QualResult]) -> None:
    header = (
        f"{'symbol':<8} | {'lata':>5} | {'swiece':>7} | {'pierwsza':<12} | {'ostatnia':<12} | "
        f"{'luki%':>6} | {'skoki (daty)':<22} | {'decyzja':<10} | powod"
    )
    print(header)
    print("-" * len(header))
    for r in results:
        print(
            f"{r.symbol:<8} | {r.years:>5.1f} | {r.candles:>7} | {r.first:<12} | {r.last:<12} | "
            f"{r.gap_pct:>6.2f} | {(', '.join(r.jumps) if r.jumps else '-'):<22} | "
            f"{r.decision:<10} | {'; '.join(r.reasons) if r.reasons else 'OK'}"
        )
