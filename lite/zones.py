# lite/zones.py
# Strefy wsparcia/oporu (S/R) -- KROK 2.
#
# Zero zaleznosci od analysis/. Dziala wyłącznie na ramkach OHLC
# (1D i 4H) dostarczonych przez wywolujacego (z lite/data.py lub z testow).
#
# Algorytm:
#   1. Pivoty fraktalne: high = najwyższa z 2k+1 swiec, low analogicznie (k=ZONE_PIVOT_K=5).
#      Pivot jest zwracany tylko gdy potwierdzony po k nastepnych zamknietych swiecach
#      (brak lookahead: pivot przy i wymaga swiec do i+k włącznie).
#   2. Klastrowanie: pivoty bliższe niż ZONE_TOL_ATR_MULT * ATR(14) tego interwału
#      trafiają do jednej strefy [najniższy pivot, najwyższy pivot]; szerokość min
#      ZONE_MIN_WIDTH_ATR_MULT * ATR(14). Strefa: low, high, tf, touches, wiek
#      ostatniego dotknięcia (w swiecach tego interwału).
#   3. Scalanie 1D+4H: strefa 4H ma pierwszeństwo; nakładająca się strefa 1D
#      tego samego rodzaju (support/resistance) jest dołączana (rozszerza zasięg,
#      dodaje punkt do score) zamiast duplikatu.
#   4. Rodzaj: SUPPORT (poniżej ceny), RESISTANCE (powyżej ceny), IN_ZONE (cena w strefie).
#   5. Ranking: score = touches + bonus za 1D + malejący bonus za świeżość.
#      Max ZONE_MAX_ABOVE stref powyżej ceny i ZONE_MAX_BELOW poniżej.
from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd

from lite.config import (  # noqa: E402
    ZONE_BONUS_1D,
    ZONE_FRESHNESS_DECAY,
    ZONE_MAX_ABOVE,
    ZONE_MAX_BELOW,
    ZONE_MAX_OTHER,
    ZONE_MIN_WIDTH_ATR_MULT,
    ZONE_PIVOT_K,
    ZONE_TOL_ATR_MULT,
)
from lite.trend import atr  # noqa: E402

SUPPORT = "SUPPORT"
RESISTANCE = "RESISTANCE"
IN_ZONE = "IN_ZONE"


@dataclass
class Pivot:
    idx: int
    confirm_idx: int
    kind: str  # "high" | "low"
    price: float


@dataclass
class Zone:
    low: float
    high: float
    tf: str
    touches: int = 0
    last_touch_idx: int = 0
    source: str = "4H"  # "4H" | "1D" | "4H+1D"
    members: list[Pivot] = field(default_factory=list)

    def touches_price(self, price: float) -> bool:
        return self.low <= price <= self.high

    def kind(self, price: float) -> str:
        if self.touches_price(price):
            return IN_ZONE
        if self.high < price:
            return SUPPORT
        return RESISTANCE

    def overlap(self, other: "Zone") -> bool:
        return self.low <= other.high and other.low <= self.high


def _pivots(df: pd.DataFrame, k: int) -> list[Pivot]:
    """Pivoty fraktalne potwierdzone po k swiecach (brak lookahead)."""
    n = int(len(df))
    out: list[Pivot] = []
    if n < 2 * k + 1:
        return out
    high = df["high"].to_numpy(dtype="float64")
    low = df["low"].to_numpy(dtype="float64")
    for i in range(k, n - k):
        hi = float(high[i])
        lo = float(low[i])
        win_h = high[i - k : i + k + 1]
        win_l = low[i - k : i + k + 1]
        if hi == float(win_h.max()) and int((win_h == hi).sum()) == 1:
            out.append(Pivot(i, i + k, "high", hi))
        if lo == float(win_l.min()) and int((win_l == lo).sum()) == 1:
            out.append(Pivot(i, i + k, "low", lo))
    return out


def _cluster(pivots: list[Pivot], tol: float, min_width: float, tf: str) -> list[Zone]:
    """Grupuje pivoty w strefy."""
    zones: list[Zone] = []
    for p in pivots:
        placed = False
        for z in zones:
            center = (z.low + z.high) / 2.0
            if abs(p.price - center) < tol:
                z.members.append(p)
                z.touches += 1
                z.low = min(z.low, p.price)
                z.high = max(z.high, p.price)
                z.last_touch_idx = max(z.last_touch_idx, p.idx)
                placed = True
                break
        if not placed:
            zones.append(
                Zone(
                    low=p.price,
                    high=p.price,
                    tf=tf,
                    touches=1,
                    last_touch_idx=p.idx,
                    source="4H" if tf == "4H" else "1D",
                    members=[p],
                )
            )
    # Szerokość minimalna: 0.2 * ATR.
    for z in zones:
        width = z.high - z.low
        if width < min_width:
            mid = (z.high + z.low) / 2.0
            half = min_width / 2.0
            z.low = mid - half
            z.high = mid + half
    return zones


def _merge_tf(
    zones_4h: list[Zone], zones_1d: list[Zone], price: float
) -> list[Zone]:
    """Scalanie 1D i 4H. 4H pierwszeństwo; 1D tego samego rodzaju dołączana."""
    merged: list[Zone] = []
    used_1d = [False] * len(zones_1d)

    def kind_of(z: Zone) -> str:
        return z.kind(price)

    for z4 in zones_4h:
        z = Zone(
            low=z4.low,
            high=z4.high,
            tf="4H",
            touches=z4.touches,
            last_touch_idx=z4.last_touch_idx,
            source="4H",
            members=list(z4.members),
        )
        k4 = kind_of(z)
        for i, z1 in enumerate(zones_1d):
            if used_1d[i]:
                continue
            if kind_of(z1) != k4:
                continue
            if not z.overlap(z1):
                continue
            # Dołącz strefę 1D: rozszerz zasięg, dodaj punkt do score.
            used_1d[i] = True
            z.low = min(z.low, z1.low)
            z.high = max(z.high, z1.high)
            z.touches += 1
            z.source = "4H+1D"
            z.last_touch_idx = max(z.last_touch_idx, z1.last_touch_idx)
            z.members.extend(z1.members)
        merged.append(z)

    # Strefy 1D niezakryte przez 4H — własne wpisy.
    for i, z1 in enumerate(zones_1d):
        if used_1d[i]:
            continue
        merged.append(
            Zone(
                low=z1.low,
                high=z1.high,
                tf="1D",
                touches=z1.touches,
                last_touch_idx=z1.last_touch_idx,
                source="1D",
                members=list(z1.members),
            )
        )
    return merged


def _age(n: int, last_touch_idx: int) -> int:
    return max(0, (n - 1) - last_touch_idx)


def _score(z: Zone, n_tf: int) -> float:
    fresh = ZONE_FRESHNESS_DECAY ** _age(n_tf, z.last_touch_idx)
    bonus = ZONE_BONUS_1D if z.source != "4H" else 0.0
    return float(z.touches) + bonus + fresh


def _atr_last(df: pd.DataFrame) -> float | None:
    a = atr(df)
    if a is None or len(a) == 0:
        return None
    v = float(a.iloc[-1])
    return v if v == v and v > 0 else None  # NaN -> None


def compute_zones(
    df_1d: pd.DataFrame,
    df_4h: pd.DataFrame,
    price: float,
) -> dict:
    """Oblicza strefy S/R dla symbolu.

    Zwraca slownik z kluczami:
      nearest_support, nearest_resistance (dict low/high/tf/touches lub None),
      dist_support_atr, dist_resistance_atr (odległość od granicy w ATR 4H, lub None),
      in_zone (bool), other_zones (lista, maks. ZONE_MAX_OTHER).
    """
    result = {
        "nearest_support": None,
        "nearest_resistance": None,
        "dist_support_atr": None,
        "dist_resistance_atr": None,
        "in_zone": False,
        "other_zones": [],
    }

    atr_4h = _atr_last(df_4h)
    n_4h = int(len(df_4h))
    n_1d = int(len(df_1d))

    if n_4h < 2 * ZONE_PIVOT_K + 1 or atr_4h is None:
        return result

    tol_4h = ZONE_TOL_ATR_MULT * atr_4h
    min_width_4h = ZONE_MIN_WIDTH_ATR_MULT * atr_4h

    # Strefy 4H (tolerancja 1D liczona na ATR(14) 1D; strefy porównywalne w unitàch ceny).
    pivots_4h = _pivots(df_4h, ZONE_PIVOT_K)
    zones_4h = _cluster(pivots_4h, tol_4h, min_width_4h, "4H")

    # Strefy 1D.
    zones_1d: list[Zone] = []
    atr_1d = _atr_last(df_1d)
    if n_1d >= 2 * ZONE_PIVOT_K + 1 and atr_1d is not None and atr_1d > 0:
        pivots_1d = _pivots(df_1d, ZONE_PIVOT_K)
        tol_1d = ZONE_TOL_ATR_MULT * atr_1d
        min_width_1d = ZONE_MIN_WIDTH_ATR_MULT * atr_1d
        zones_1d = _cluster(pivots_1d, tol_1d, min_width_1d, "1D")

    zones = _merge_tf(zones_4h, zones_1d, price)

    # Oblicz score i rodzaj względem ceny.
    scored = []
    for z in zones:
        n_tf = n_4h if z.tf == "4H" else n_1d
        scored.append((_score(z, n_tf), z))
    scored.sort(key=lambda t: t[0], reverse=True)

    supports: list[Zone] = []
    resistances: list[Zone] = []
    in_zone = False
    for _, z in scored:
        k = z.kind(price)
        if k == IN_ZONE:
            in_zone = True
        elif k == SUPPORT:
            supports.append(z)
        else:
            resistances.append(z)

    result["in_zone"] = bool(in_zone)

    def zone_dict(z: Zone) -> dict:
        return {
            "low": round(z.low, 6),
            "high": round(z.high, 6),
            "tf": z.tf,
            "touches": z.touches,
            "source": z.source,
        }

    if supports:
        result["nearest_support"] = zone_dict(supports[0])
        result["dist_support_atr"] = round((price - supports[0].high) / atr_4h, 4)
    if resistances:
        result["nearest_resistance"] = zone_dict(resistances[0])
        result["dist_resistance_atr"] = round((resistances[0].low - price) / atr_4h, 4)

    other: list[dict] = []
    seen = {
        (supports[0].low, supports[0].high) if supports else None,
        (resistances[0].low, resistances[0].high) if resistances else None,
    } - {None}
    for _, z in scored:
        key = (z.low, z.high)
        if key in seen:
            continue
        if z.kind(price) == IN_ZONE:
            continue
        other.append(zone_dict(z))
        seen.add(key)
        if len(other) >= ZONE_MAX_OTHER:
            break
    result["other_zones"] = other
    return result


def zones_table_row(symbol: str, price: float, direction: str, zones: dict) -> dict:
    """Pojedynczy wiersz do tabeli KROK 2."""

    def fmt(z):
        if not z:
            return "-"
        return f"{z['low']:.4f}-{z['high']:.4f} {z['tf']} t={z['touches']}"

    return {
        "symbol": symbol,
        "price": price,
        "direction": direction,
        "nearest_support": fmt(zones.get("nearest_support")),
        "nearest_resistance": fmt(zones.get("nearest_resistance")),
        "dist_atr": zones.get("dist_support_atr")
        if zones.get("dist_support_atr") is not None
        else zones.get("dist_resistance_atr"),
        "in_zone": zones.get("in_zone", False),
    }