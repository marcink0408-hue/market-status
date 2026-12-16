"""
Maszyna stanów setupu LONG/SHORT — wyłącznie na trzech wskaźnikach:

1. EMA 200 (źródło: Close, okres 200)
2. Przecięcie EMA 9 z EMA 107 (źródło: Close, okresy 9 i 107)
3. SuperTrend (ATR 17, mnożnik 4.0)

Wszystkie obliczenia są przyczynowe (tylko dane znane w momencie zamknięcia
świecy). Nie ma look-ahead bias.

Maszyna pamięta kolejność zdarzeń: po potwierdzonym przecięciu EMA 9/107
etap 2 pozostaje spełniony dopóki setup nie zostanie unieważniony (odwrócenie
SuperTrend lub przeciwne przecięcie EMA).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional, List, Dict, Any


class SetupDirection:
    LONG = "LONG"
    SHORT = "SHORT"
    NONE = "NONE"


class SetupStage:
    NEUTRAL = 0
    RADAR = 1
    CONFIRMATION = 2
    FULL_ALIGNMENT = 3


@dataclass
class CrossoverEvent:
    timestamp: str
    crossover_type: str
    ema9: float
    ema107: float
    close: float


@dataclass
class SetupState:
    direction: str
    stage: int = SetupStage.NEUTRAL
    supertrend_direction: str = "NONE"
    supertrend_changed: bool = False
    ema9_above_ema107: bool = False
    crossover_confirmed: bool = False
    close_vs_ema200_ok: bool = False
    last_crossover: Optional[CrossoverEvent] = None
    missing: List[str] = field(default_factory=list)
    insufficient_data: bool = False
    next_condition: Optional[str] = None


def _detect_crossover(
    prev_ema9: Optional[float],
    prev_ema107: Optional[float],
    curr_ema9: Optional[float],
    curr_ema107: Optional[float],
) -> Optional[str]:
    if prev_ema9 is None or prev_ema107 is None or curr_ema9 is None or curr_ema107 is None:
        return None
    if prev_ema9 <= prev_ema107 and curr_ema9 > curr_ema107:
        return "bullish"
    if prev_ema9 >= prev_ema107 and curr_ema9 < curr_ema107:
        return "bearish"
    return None


def compute_long_stage(
    close: Optional[float],
    ema200: Optional[float],
    ema9: Optional[float],
    ema107: Optional[float],
    prev_ema9: Optional[float],
    prev_ema107: Optional[float],
    supertrend_direction: str,
    prev_supertrend_direction: str,
    crossover_confirmed: bool,
    crossover_invalidated: bool,
) -> SetupState:
    state = SetupState(direction=SetupDirection.LONG)

    if close is None or ema200 is None or ema9 is None or ema107 is None:
        state.insufficient_data = True
        state.stage = SetupStage.NEUTRAL
        state.missing = ["Brak wystarczających danych do obliczenia wskaźników"]
        state.next_condition = "Brak wystarczających danych do obliczenia wskaźników"
        return state

    state.supertrend_direction = supertrend_direction
    state.ema9_above_ema107 = ema9 > ema107
    state.close_vs_ema200_ok = close > ema200

    new_crossover = _detect_crossover(prev_ema9, prev_ema107, ema9, ema107)

    if new_crossover == "bullish":
        crossover_confirmed = True
        state.last_crossover = CrossoverEvent(
            timestamp="", crossover_type="bullish", ema9=ema9, ema107=ema107, close=close,
        )
    elif new_crossover == "bearish":
        if state.stage < SetupStage.FULL_ALIGNMENT:
            crossover_confirmed = False
            crossover_invalidated = True

    state.crossover_confirmed = crossover_confirmed

    if supertrend_direction != "bullish":
        state.stage = SetupStage.NEUTRAL
        state.missing = ["SuperTrend musi zmienić kierunek na bullish"]
        state.next_condition = "SuperTrend musi zmienić kierunek na wzrostowy"
        return state

    if prev_supertrend_direction != "bullish" and supertrend_direction == "bullish":
        state.supertrend_changed = True

    if supertrend_direction == "bullish":
        # Etap jest zawsze równy liczbie spełnionych warunków (0-3):
        # 1. SuperTrend bullish (juz potwierdzony tu), 2. crossover EMA,
        # 3. Close powyzej EMA 200. Dzieki temu liczba zielonych lampek
        # zawsze odpowiada etapowi.
        crossover_ok = crossover_confirmed and not crossover_invalidated
        close_ok = close > ema200
        state.stage = 1 + int(crossover_ok) + int(close_ok)

        # Buduj listę brakujących warunków na podstawie rzeczywistych stanów,
        # niezależnie od numeru etapu. Spełniony warunek nie może być w missing.
        missing = []
        if not crossover_ok:
            missing.append("Przecięcie EMA 9 nad EMA 107 w górę: oczekiwanie")
        if not close_ok:
            missing.append("Zamknięcie świecy powyżej EMA 200")
        state.missing = missing

        # Opis następnego wymaganego warunku na podstawie aktualnego etapu.
        if state.stage >= SetupStage.FULL_ALIGNMENT:
            state.next_condition = "Wszystkie warunki LONG spełnione (3/3)"
        elif state.stage >= SetupStage.CONFIRMATION:
            state.next_condition = "Cena musi znaleźć się powyżej EMA 200"
        else:
            state.next_condition = "EMA 9 musi przeciąć EMA 107 w górę"
    else:
        # SuperTrend nie wspiera kierunku LONG — setup unieważniony,
        # żaden warunek nie jest traktowany jako spełniony (etap 0).
        state.stage = SetupStage.NEUTRAL
        state.crossover_confirmed = False
        state.close_vs_ema200_ok = False
        state.missing = ["SuperTrend musi zmienić kierunek na bullish"]
        state.next_condition = "SuperTrend musi zmienić kierunek na wzrostowy"

    return state


def compute_short_stage(
    close: Optional[float],
    ema200: Optional[float],
    ema9: Optional[float],
    ema107: Optional[float],
    prev_ema9: Optional[float],
    prev_ema107: Optional[float],
    supertrend_direction: str,
    prev_supertrend_direction: str,
    crossover_confirmed: bool,
    crossover_invalidated: bool,
) -> SetupState:
    state = SetupState(direction=SetupDirection.SHORT)

    if close is None or ema200 is None or ema9 is None or ema107 is None:
        state.insufficient_data = True
        state.stage = SetupStage.NEUTRAL
        state.missing = ["Brak wystarczających danych do obliczenia wskaźników"]
        state.next_condition = "Brak wystarczających danych do obliczenia wskaźników"
        return state

    state.supertrend_direction = supertrend_direction
    state.ema9_above_ema107 = ema9 > ema107
    state.close_vs_ema200_ok = close < ema200

    new_crossover = _detect_crossover(prev_ema9, prev_ema107, ema9, ema107)

    if new_crossover == "bearish":
        crossover_confirmed = True
        state.last_crossover = CrossoverEvent(
            timestamp="", crossover_type="bearish", ema9=ema9, ema107=ema107, close=close,
        )
    elif new_crossover == "bullish":
        if state.stage < SetupStage.FULL_ALIGNMENT:
            crossover_confirmed = False
            crossover_invalidated = True

    state.crossover_confirmed = crossover_confirmed

    if supertrend_direction != "bearish":
        state.stage = SetupStage.NEUTRAL
        state.missing = ["SuperTrend musi zmienić kierunek na bearish"]
        state.next_condition = "SuperTrend musi zmienić kierunek na spadkowy"
        return state

    if prev_supertrend_direction != "bearish" and supertrend_direction == "bearish":
        state.supertrend_changed = True

    if supertrend_direction == "bearish":
        # Etap jest zawsze równy liczbie spełnionych warunków (0-3):
        # 1. SuperTrend bearish (juz potwierdzony tu), 2. crossover EMA,
        # 3. Close ponizej EMA 200. Dzieki temu liczba zielonych lampek
        # zawsze odpowiada etapowi.
        crossover_ok = crossover_confirmed and not crossover_invalidated
        close_ok = close < ema200
        state.stage = 1 + int(crossover_ok) + int(close_ok)

        missing = []
        if not crossover_ok:
            missing.append("Przecięcie EMA 9 pod EMA 107 w dół: oczekiwanie")
        if not close_ok:
            missing.append("Zamknięcie świecy poniżej EMA 200")
        state.missing = missing

        # Opis następnego wymaganego warunku na podstawie aktualnego etapu.
        if state.stage >= SetupStage.FULL_ALIGNMENT:
            state.next_condition = "Wszystkie warunki SHORT spełnione (3/3)"
        elif state.stage >= SetupStage.CONFIRMATION:
            state.next_condition = "Cena musi znaleźć się poniżej EMA 200"
        else:
            state.next_condition = "EMA 9 musi przeciąć EMA 107 w dół"
    else:
        # SuperTrend nie wspiera kierunku SHORT — setup unieważniony,
        # żaden warunek nie jest traktowany jako spełniony (etap 0).
        state.stage = SetupStage.NEUTRAL
        state.crossover_confirmed = False
        state.close_vs_ema200_ok = False
        state.missing = ["SuperTrend musi zmienić kierunek na bearish"]
        state.next_condition = "SuperTrend musi zmienić kierunek na spadkowy"

    return state


def compute_setup_states(
    candles: List[Dict[str, Any]],
    ema200_values: List[Optional[float]],
    ema9_values: List[Optional[float]],
    ema107_values: List[Optional[float]],
    supertrend_values: List[Optional[float]],
    supertrend_directions: List[Optional[int]],
) -> Dict[str, Any]:
    n = len(candles)
    if n == 0:
        return {
            "long": SetupState(direction=SetupDirection.LONG, insufficient_data=True),
            "short": SetupState(direction=SetupDirection.SHORT, insufficient_data=True),
            "long_history": [],
            "short_history": [],
            "ema_crossovers": [],
        }

    long_history: List[SetupState] = []
    short_history: List[SetupState] = []
    crossovers: List[CrossoverEvent] = []

    long_crossover_confirmed = False
    long_crossover_invalidated = False
    short_crossover_confirmed = False
    short_crossover_invalidated = False

    prev_supertrend_dir: Optional[str] = None

    for i in range(n):
        candle = candles[i]
        close = candle.get("close") if isinstance(candle, dict) else None
        if close is None and isinstance(candle, dict):
            close = candle.get("c")

        ema200 = ema200_values[i] if i < len(ema200_values) else None
        ema9 = ema9_values[i] if i < len(ema9_values) else None
        ema107 = ema107_values[i] if i < len(ema107_values) else None

        prev_ema9 = ema9_values[i - 1] if i > 0 and i - 1 < len(ema9_values) else None
        prev_ema107 = ema107_values[i - 1] if i > 0 and i - 1 < len(ema107_values) else None

        st_val = supertrend_values[i] if i < len(supertrend_values) else None
        st_dir_raw = supertrend_directions[i] if i < len(supertrend_directions) else None
        st_direction = "bullish" if st_dir_raw == 1 else ("bearish" if st_dir_raw == -1 else "NONE")

        long_state = compute_long_stage(
            close=close,
            ema200=ema200,
            ema9=ema9,
            ema107=ema107,
            prev_ema9=prev_ema9,
            prev_ema107=prev_ema107,
            supertrend_direction=st_direction,
            prev_supertrend_direction=prev_supertrend_dir or "NONE",
            crossover_confirmed=long_crossover_confirmed,
            crossover_invalidated=long_crossover_invalidated,
        )
        short_state = compute_short_stage(
            close=close,
            ema200=ema200,
            ema9=ema9,
            ema107=ema107,
            prev_ema9=prev_ema9,
            prev_ema107=prev_ema107,
            supertrend_direction=st_direction,
            prev_supertrend_direction=prev_supertrend_dir or "NONE",
            crossover_confirmed=short_crossover_confirmed,
            crossover_invalidated=short_crossover_invalidated,
        )

        # Reset setupu gdy SuperTrend nie jest w wymaganym kierunku —
        # unieważnia potwierdzone przecięcie EMA dla kierunku, którego
        # kierunek SuperTrend nie wspiera. Bez tego crossover_confirmed
        # zachowuje wartość ze wcześniejszej iteracji mimo braku wsparcia
        # trendu, co powoduje niespójność etapu i lampek (np. 0/3 z zieloną
        # lampką środkową). Gdy setup jest unieważniony, żaden z trzech
        # warunków nie jest traktowany jako spełniony, więc liczba zielonych
        # lampek zawsze równa się etapowi.
        if st_direction != "bullish":
            long_crossover_confirmed = False
            long_state.crossover_confirmed = False
            long_state.close_vs_ema200_ok = False
        if st_direction != "bearish":
            short_crossover_confirmed = False
            short_state.crossover_confirmed = False
            short_state.close_vs_ema200_ok = False

        if long_state.last_crossover:
            crossovers.append(long_state.last_crossover)
            long_crossover_confirmed = long_state.crossover_confirmed
            long_crossover_invalidated = True
        if short_state.last_crossover:
            crossovers.append(short_state.last_crossover)
            short_crossover_confirmed = short_state.crossover_confirmed
            short_crossover_invalidated = True

        long_history.append(long_state)
        short_history.append(short_state)
        prev_supertrend_dir = st_direction

    return {
        "long": long_history[-1] if long_history else SetupState(direction=SetupDirection.LONG, insufficient_data=True),
        "short": short_history[-1] if short_history else SetupState(direction=SetupDirection.SHORT, insufficient_data=True),
        "long_history": long_history,
        "short_history": short_history,
        "ema_crossovers": crossovers,
    }


def stage_label_pl(stage: int) -> str:
    labels = {
        SetupStage.NEUTRAL: "BRAK SETUPU",
        SetupStage.RADAR: "RADAR / IMPULS",
        SetupStage.CONFIRMATION: "POTWIERDZENIE",
        SetupStage.FULL_ALIGNMENT: "PEŁNE WYRÓWNANIE",
    }
    return labels.get(stage, "NIEZNANY")


def stage_color(stage: int) -> str:
    colors = {
        SetupStage.NEUTRAL: "#ef4444",
        SetupStage.RADAR: "#f59e0b",
        SetupStage.CONFIRMATION: "#f59e0b",
        SetupStage.FULL_ALIGNMENT: "#22c55e",
    }
    return colors.get(stage, "#9ca3af")