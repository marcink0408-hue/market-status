"""Nowa logika trzech niezależnych lampek LONG/SHORT.

Każdy instrument i każdy interwał ma osobny stan LONG i SHORT.
Lampki są od siebie niezależne — nie obowiązuje kolejność zapalania.
SuperTrend nie blokuje ani nie zeruje lampek EMA.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional, List, Dict, Any


class LampStatus:
    GREEN = "GREEN"
    RED = "RED"
    GRAY = "GRAY"


class LampName:
    EMA_107 = "EMA 9 × EMA 107"
    EMA_200 = "EMA 9 × EMA 200"
    SUPER_TREND = "EMA 9 × SuperTrend"


class Direction:
    LONG = "LONG"
    SHORT = "SHORT"


class Stage:
    BRAK = 0
    OBSERWACJA = 1
    POTWIERDZENIE = 2
    PELNY_SYGNAL = 3


@dataclass
class Lamp:
    name: str
    status: str = LampStatus.GRAY
    crossover_date: Optional[str] = None
    bars_since_crossover: Optional[int] = None
    crossover_price: Optional[float] = None
    order: Optional[int] = None


@dataclass
class DirectionState:
    direction: str
    lamps: List[Lamp] = field(default_factory=list)
    stage: int = Stage.BRAK
    green_count: int = 0


@dataclass
class SetupResult:
    long: DirectionState
    short: DirectionState


def _is_number(value: Optional[float]) -> bool:
    return value is not None and value == value


def _became_true(prev_ok: bool, curr_ok: bool) -> bool:
    return curr_ok and not prev_ok


def compute_lamps(
    closes: List[Optional[float]],
    ema9_values: List[Optional[float]],
    ema107_values: List[Optional[float]],
    ema200_values: List[Optional[float]],
    st_values: List[Optional[float]],
    st_directions: List[Optional[int]],
    bar_count: int,
) -> SetupResult:
    """Oblicza stany lampek LONG i SHORT dla serii zamkniętych świec."""
    n = len(closes)
    has_enough_history = bar_count >= 200

    prev_long_lamps: List[Lamp] = []
    prev_short_lamps: List[Lamp] = []

    long_result = DirectionState(direction=Direction.LONG)
    short_result = DirectionState(direction=Direction.SHORT)

    for i in range(n):
        close = closes[i]
        ema9 = ema9_values[i] if i < len(ema9_values) else None
        ema107 = ema107_values[i] if i < len(ema107_values) else None
        ema200 = ema200_values[i] if i < len(ema200_values) else None
        st_val = st_values[i] if i < len(st_values) else None
        st_dir = st_directions[i] if i < len(st_directions) else None

        # ---------- LONG lampki ----------
        long_lamps: List[Lamp] = []

        # Lampka 1: EMA 9 × EMA 107 — LONG: zielona gdy EMA9 > EMA107
        l1_ok = _is_number(ema9) and _is_number(ema107) and ema9 > ema107
        l1_prev_ok = prev_long_lamps and len(prev_long_lamps) >= 1 and prev_long_lamps[0].status == LampStatus.GREEN
        l1_status = LampStatus.GRAY
        if _is_number(ema9) and _is_number(ema107):
            l1_status = LampStatus.GREEN if l1_ok else LampStatus.RED
        long_lamps.append(Lamp(name=LampName.EMA_107, status=l1_status))

        # Lampka 2: EMA 9 × EMA 200 — LONG: zielona gdy EMA9 > EMA200 (szara jeśli < 200 świec)
        l2_ok = False
        l2_status = LampStatus.GRAY
        if _is_number(ema9) and _is_number(ema200):
            if has_enough_history:
                l2_ok = ema9 > ema200
                l2_status = LampStatus.GREEN if l2_ok else LampStatus.RED
        long_lamps.append(Lamp(name=LampName.EMA_200, status=l2_status))

        # Lampka 3: EMA 9 × SuperTrend — LONG: zielona gdy EMA9 > ST i kierunek bullish
        l3_ok = False
        l3_status = LampStatus.GRAY
        if _is_number(ema9) and _is_number(st_val) and st_dir is not None:
            if st_dir == 1 and ema9 > st_val:
                l3_ok = True
                l3_status = LampStatus.GREEN
            elif st_dir == -1 and ema9 < st_val:
                l3_ok = True
                l3_status = LampStatus.GREEN
            else:
                l3_status = LampStatus.RED
        long_lamps.append(Lamp(name=LampName.SUPER_TREND, status=l3_status))

        # ---------- SHORT lampki ----------
        short_lamps: List[Lamp] = []

        # Lampka 1: EMA 9 × EMA 107 — SHORT: zielona gdy EMA9 < EMA107
        s1_ok = _is_number(ema9) and _is_number(ema107) and ema9 < ema107
        s1_status = LampStatus.GRAY
        if _is_number(ema9) and _is_number(ema107):
            s1_status = LampStatus.GREEN if s1_ok else LampStatus.RED
        short_lamps.append(Lamp(name=LampName.EMA_107, status=s1_status))

        # Lampka 2: EMA 9 × EMA 200 — SHORT: zielona gdy EMA9 < EMA200 (szara jeśli < 200 świec)
        s2_ok = False
        s2_status = LampStatus.GRAY
        if _is_number(ema9) and _is_number(ema200):
            if has_enough_history:
                s2_ok = ema9 < ema200
                s2_status = LampStatus.GREEN if s2_ok else LampStatus.RED
        short_lamps.append(Lamp(name=LampName.EMA_200, status=s2_status))

        # Lampka 3: EMA 9 × SuperTrend — SHORT: zielona gdy EMA9 < ST i kierunek bearish
        s3_ok = False
        s3_status = LampStatus.GRAY
        if _is_number(ema9) and _is_number(st_val) and st_dir is not None:
            if st_dir == -1 and ema9 < st_val:
                s3_ok = True
                s3_status = LampStatus.GREEN
            elif st_dir == 1 and ema9 > st_val:
                s3_ok = True
                s3_status = LampStatus.GREEN
            else:
                s3_status = LampStatus.RED
        short_lamps.append(Lamp(name=LampName.SUPER_TREND, status=s3_status))

        long_result = _finalize_direction(Direction.LONG, long_lamps, prev_long_lamps, i, close)
        short_result = _finalize_direction(Direction.SHORT, short_lamps, prev_short_lamps, i, close)

        prev_long_lamps = long_lamps
        prev_short_lamps = short_lamps

    return SetupResult(long=long_result, short=short_result)


def _finalize_direction(
    direction: str,
    lamps: List[Lamp],
    prev_lamps: List[Lamp],
    index: int,
    close: Optional[float],
) -> DirectionState:
    """Ustawia crossover_date, bars_since_crossover, crossover_price, order i etap."""
    green_count = 0
    green_dates: List[Optional[str]] = []

    for lamp in lamps:
        if lamp.status == LampStatus.GREEN:
            green_count += 1
            prev_was_green = False
            for pl in prev_lamps:
                if pl.name == lamp.name and pl.status == LampStatus.GREEN:
                    prev_was_green = True
                    break
            if not prev_was_green:
                lamp.crossover_date = str(index)
                lamp.bars_since_crossover = 0
                lamp.crossover_price = close
        else:
            lamp.crossover_date = None
            lamp.bars_since_crossover = None
            lamp.crossover_price = None

        if lamp.status == LampStatus.GREEN:
            green_dates.append(lamp.crossover_date)

    order_map: Dict[Optional[str], int] = {}
    sorted_dates = sorted(set(d for d in green_dates if d is not None))
    for rank, d in enumerate(sorted_dates, start=1):
        order_map[d] = rank

    for lamp in lamps:
        if lamp.status == LampStatus.GREEN and lamp.crossover_date is not None:
            lamp.order = order_map.get(lamp.crossover_date)

    stage = green_count
    return DirectionState(direction=direction, lamps=list(lamps), stage=stage, green_count=green_count)


def stage_label_pl(stage: int) -> str:
    labels = {
        Stage.BRAK: 'BRAK',
        Stage.OBSERWACJA: 'OBSERWACJA',
        Stage.POTWIERDZENIE: 'POTWIERDZENIE',
        Stage.PELNY_SYGNAL: 'PEŁNY SYGNAŁ',
    }
    return labels.get(stage, 'NIEZNANY')


def stage_color(stage: int) -> str:
    colors = {
        Stage.BRAK: '#ef4444',
        Stage.OBSERWACJA: '#f59e0b',
        Stage.POTWIERDZENIE: '#f59e0b',
        Stage.PELNY_SYGNAL: '#22c55e',
    }
    return colors.get(stage, '#9ca3af')
