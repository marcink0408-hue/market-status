# lite/qualify.py
# pylint: disable=import-error
"""Sito jakości danych D1 (krok 1.2).

Kryteria integralnosci danych (ustalone z gory, nie zmieniane po wynikach replayu):
  - >= 2000 swiec D1
  - ostatnia swieca nie starsza niz 4 dni kalendarzowe vs data snapshotu
  - brak NaN/zer w OHLC
  - OHLC: naruszenie <= 0.1 ATR(14) naprawiane (high=max(high,open,close),
    low=min(low,open,close)); naruszenie > 0.1 ATR(14) = wiersz bledny, usuwany;
    po naprawie max 3 wiersze bledne w calej historii
  - luka w danych = odstęp miedzy kolejnymi swiecami D1 > 6 dni kalendarzowych;
    max 3 takie luki w calej historii i zadna dluzsza niz 10 dni (daty wypisywane)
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
MAX_GAP_CALENDAR_DAYS = 6  # przerwa > 6 dni kalendarzowych = luka
MAX_GAP_COUNT = 3          # max liczba luk w calej historii
MAX_GAP_DAYS = 10          # zadna luka dluzsza niz 10 dni
MIN_ATR_RATIO = 0.0005     # 0.05%
OHLC_FIX_ATR_MULT = 0.10   # naruszenie <= 0.1 ATR -> naprawa; > 0.1 ATR -> wiersz bledny
MAX_BAD_ROWS_AFTER_FIX = 3 # max wierszy blednych (>0.1 ATR) po naprawie


@dataclass
class QualResult:
    symbol: str
    years: float = 0.0
    candles: int = 0
    first: str = ""
    last: str = ""
    gap_pct: float = 0.0
    gap_events: int = 0
    gap_dates: list[str] = field(default_factory=list)
    gap_max_days: int = 0
    jumps: list[str] = field(default_factory=list)
    jumps_count: int = 0
    atr_ratio: float | None = None
    ohlc_violation_rows: int = 0
    ohlc_max_violation_atr: float | None = None
    ohlc_p99_violation_atr: float | None = None
    ohlc_fixed_rows: int = 0
    ohlc_removed_rows: int = 0
    ohlc_bad_after_fix: int = 0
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
            "luki_daty": ", ".join(self.gap_dates) if self.gap_dates else "-",
            "luki_max_dni": self.gap_max_days,
            "skoki_daty": ", ".join(self.jumps) if self.jumps else "-",
            "skoki": self.jumps_count,
            "atr_ratio": round(self.atr_ratio, 6) if self.atr_ratio is not None else None,
            "ohcl_narusz_wiersze": self.ohlc_violation_rows,
            "ohcl_max_atr": round(self.ohlc_max_violation_atr, 4) if self.ohlc_max_violation_atr is not None else None,
            "ohcl_p99_atr": round(self.ohlc_p99_violation_atr, 4) if self.ohlc_p99_violation_atr is not None else None,
            "ohcl_naprawione": self.ohlc_fixed_rows,
            "ohcl_usuniete": self.ohlc_removed_rows,
            "ohcl_bledne_po_naprawie": self.ohlc_bad_after_fix,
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


def _ohlc_violation_size(df: pd.DataFrame) -> pd.Series:
    """Wielkosc naruszenia OHLC w jednostkach ceny dla kazdego wiersza (0 = OK)."""
    high_need = df[["open", "close"]].max(axis=1)
    low_need = df[["open", "close"]].min(axis=1)
    high_viol = (high_need - df["high"]).clip(lower=0.0)
    low_viol = (df["low"] - low_need).clip(lower=0.0)
    return high_viol + low_viol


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

    # ---- Naruszenia OHLC (rozkład przed naprawą) ----
    viol = _ohlc_violation_size(df)
    viol_mask = viol > 0
    res.ohlc_violation_rows = int(viol_mask.sum())
    if res.ohlc_violation_rows > 0:
        atr_series = _atr_wilder(df)
        atr_aligned = atr_series.reindex(df.index)
        viol_atr = (viol[viol_mask] / atr_aligned[viol_mask]).replace([np.inf, -np.inf], np.nan).dropna()
        res.ohlc_max_violation_atr = float(viol_atr.max()) if len(viol_atr) else None
        res.ohlc_p99_violation_atr = float(viol_atr.quantile(0.99)) if len(viol_atr) else None

    # Symulacja naprawy: <= 0.1 ATR naprawiane, > 0.1 ATR usuwane.
    if res.ohlc_violation_rows > 0:
        atr_series = _atr_wilder(df)
        atr_aligned = atr_series.reindex(df.index)
        viol_atr = viol / atr_aligned
        fix_mask = viol_mask & (viol_atr <= OHLC_FIX_ATR_MULT)
        bad_mask = viol_mask & (viol_atr > OHLC_FIX_ATR_MULT)
        res.ohlc_fixed_rows = int(fix_mask.sum())
        res.ohlc_removed_rows = int(bad_mask.sum())
        res.ohlc_bad_after_fix = res.ohlc_removed_rows
    else:
        res.ohlc_bad_after_fix = 0

    # ---- Luki: przerwa miedzy kolejnymi swiecami > 6 dni kalendarzowych ----
    gap_dates: list[str] = []
    gap_max_days = 0
    for i in range(1, n):
        d_prev = df.index[i - 1].date()
        d_cur = df.index[i].date()
        delta = (d_cur - d_prev).days
        if delta > MAX_GAP_CALENDAR_DAYS:
            gap_dates.append(f"{d_prev} -> {d_cur} ({delta} dn)")
            if delta > gap_max_days:
                gap_max_days = delta
    res.gap_dates = gap_dates
    res.gap_events = len(gap_dates)
    res.gap_max_days = int(gap_max_days)
    res.gap_pct = round(res.gap_events / max(n - 1, 1) * 100.0, 2)

    rets = df["close"].pct_change().abs()
    jumps = rets[rets > JUMP_THRESHOLD]
    res.jumps = [str(d.date()) for d in jumps.index]
    res.jumps_count = len(jumps)

    atr_series = _atr_wilder(df)
    last_atr = float(atr_series.iloc[-1]) if not pd.isna(atr_series.iloc[-1]) else None
    last_close = float(df["close"].iloc[-1])
    res.atr_ratio = (last_atr / last_close) if (last_atr and last_close) else None

    # ---- Decyzja ----
    reasons: list[str] = []
    if n < MIN_CANDLES:
        reasons.append(f"swiece {n} < {MIN_CANDLES}")
    if res.last_age_days is None or res.last_age_days > MAX_LAST_AGE_DAYS:
        reasons.append(f"ostatnia swieca starsza niz {MAX_LAST_AGE_DAYS} dni (wiek={res.last_age_days})")
    if res.nan_count > 0:
        reasons.append(f"NaN: {res.nan_count}")
    if res.zero_count > 0:
        reasons.append(f"zerowe OHLC: {res.zero_count}")
    if res.ohlc_bad_after_fix > MAX_BAD_ROWS_AFTER_FIX:
        reasons.append(f"wiersze bledne OHLC (>0.1 ATR) po naprawie: {res.ohlc_bad_after_fix} > {MAX_BAD_ROWS_AFTER_FIX}")
    if res.gap_events > MAX_GAP_COUNT:
        reasons.append(f"luki >6 dni: {res.gap_events} > {MAX_GAP_COUNT} ({'; '.join(res.gap_dates)})")
    if res.gap_max_days > MAX_GAP_DAYS:
        reasons.append(f"najdluzsza luka {res.gap_max_days} dni > {MAX_GAP_DAYS}")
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
        f"{'luki':>5} | {'luki_daty':<26} | {'skoki':>5} | {'OHCL napr/usu/bledne':>10} | {'decyzja':<10} | powod"
    )
    print(header)
    print("-" * len(header))
    for r in results:
        ohcl = f"{r.ohlc_fixed_rows}/{r.ohlc_removed_rows}/{r.ohlc_bad_after_fix}"
        print(
            f"{r.symbol:<8} | {r.years:>5.1f} | {r.candles:>7} | {r.first:<12} | {r.last:<12} | "
            f"{r.gap_events:>5} | {(', '.join(r.gap_dates) if r.gap_dates else '-'):<26} | "
            f"{r.jumps_count:>5} | {ohcl:>10} | {r.decision:<10} | {'; '.join(r.reasons) if r.reasons else 'OK'}"
        )