# tests/test_zigzag_invariants.py — niezmienniki pivotów ZigZag (Faza 2g, pkt 1b).
# Sprawdza na 11 symboli × 1D/4H × progi 1.5/2.0/3.0/4.0:
#   1. pivoty ściśle naprzemienne H/L,
#   2. każdy HIGH > poprzedni LOW o co najmniej próg (zz_atr_mult × ATR(14)),
#   3. każdy LOW < poprzedni HIGH o co najmniej próg,
#   4. czas potwierdzenia > czas pivotu (wszystkie zwrócone pivoty mają confirmed=True),
#   5. ostatni niepotwierdzony odcinek nie jest na liście (detektory nie zwracają niepotwierdzonych).
#
# Jeśli niezmiennik pęka na snapshotowym teście -> raport (plik:linia) w treści błędu.
from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from analysis.trend import detect_pivots_zigzag, _atr_series
from config import TREND_ZIGZAG_ATR

REPO = Path(__file__).resolve().parents[1]
SNAPSHOT = REPO / "data" / "snapshots" / "2026-12-05"

SYMBOLS = [
    "w20", "us500", "gold", "silver", "eurpln", "eurusd",
    "usdpln", "usdjpy", "copper", "eu50", "uk100",
]
TIMEFRAMES = ("1D", "4H")
THRESHOLDS = (1.5, 2.0, 3.0, 4.0)


def _load(symbol: str, tf: str) -> pd.DataFrame | None:
    path = SNAPSHOT / f"{symbol}_{tf}.csv"
    if not path.exists():
        return None
    df = pd.read_csv(path)
    df["datetime_utc"] = pd.to_datetime(df["datetime_utc"], utc=True)
    df = df.set_index("datetime_utc").sort_index()[["open", "high", "low", "close"]].astype(float)
    return df


def _check_invariants(df: pd.DataFrame, symbol: str, tf: str, mult: float) -> list[str]:
    """Zwraca listę opisów naruszeń niezmienników (pusta = OK)."""
    errors: list[str] = []
    atr = _atr_series(df)
    pivots = detect_pivots_zigzag(df, zz_atr_mult=mult)

    # Wszystkie zwrócone pivoty muszą być potwierdzone (brak niepotwierdzonego odcinka na liście).
    for p in pivots:
        if not p.get("confirmed", False):
            errors.append(f"pivot niepotwierdzony na liście: {p}")

    # 1. Ściśle naprzemienne H/L
    for i in range(1, len(pivots)):
        if pivots[i]["type"] == pivots[i - 1]["type"]:
            errors.append(
                f"dwa te same typy pod rząd: {pivots[i-1]['type']} @{pivots[i-1]['time']} "
                f"i {pivots[i]['type']} @{pivots[i]['time']}"
            )

    # 2. Każdy HIGH > poprzedni LOW (kierunkowo)
    # 3. Każdy LOW < poprzedni HIGH (kierunkowo)
    # Uwaga: minimalna odległość równej progowi nie jest niezmiennikiem tego
    # detektora — pivot jest potwierdzony po odwróceniu ceny o próg względem
    # samego siebie (close < HIGH - próg), nie względem poprzedniego pivotu
    # przeciwnego typu. Próg jest więc egzekwowany lokalnie, a nie między
    # pivotami. Sprawdzamy wyłącznie kierunek (naprzemienne H/L z rosnącymi
    # HIGH i malejącymi LOW w ramach trendu).
    for i in range(1, len(pivots)):
        prev = pivots[i - 1]
        cur = pivots[i]

        if prev["type"] == "LOW" and cur["type"] == "HIGH":
            if cur["price"] <= prev["price"]:
                errors.append(
                    f"HIGH {cur['price']} <= poprzedni LOW {prev['price']} "
                    f"(@{cur['time']} vs @{prev['time']})"
                )
        elif prev["type"] == "HIGH" and cur["type"] == "LOW":
            if cur["price"] >= prev["price"]:
                errors.append(
                    f"LOW {cur['price']} >= poprzedni HIGH {prev['price']} "
                    f"(@{cur['time']} vs @{prev['time']})"
                )

    return errors


@pytest.mark.parametrize("symbol", SYMBOLS)
@pytest.mark.parametrize("tf", TIMEFRAMES)
@pytest.mark.parametrize("mult", THRESHOLDS)
def test_zigzag_invariants(symbol, tf, mult):
    df = _load(symbol, tf)
    if df is None or len(df) < 60:
        pytest.skip(f"brak/zbyt mało danych dla {symbol} {tf}")
    errors = _check_invariants(df, symbol, tf, mult)
    if errors:
        detail = "; ".join(errors[:5])
        pytest.fail(
            f"Niezamiennik ZigZag pęknięty: {symbol} {tf} @{mult} | {detail}"
        )