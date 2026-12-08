"""Wykrywanie zdarzeń cenowych dla sygnałów (Entry / SL / TP).

Mechanizm rozpoznaje, czy na danej świecy OHLC osiągnięto poziomy sygnału.
Nie zakłada jednolitego formatu poziomów dla wszystkich strategii — poziomy
są czytane bezpośrednio z obiektu Signal (entry, stop_loss, take_profit,
targets), które każda strategia może wypełnić według własnych reguł.

Interpretacja poziomów zależy od kierunku LONG/SHORT:
- LONG: wejście aktywowane gdy high >= entry; SL gdy low <= stop_loss; TP gdy high >= cel.
- SHORT: wejście aktywowane gdy low <= entry; SL gdy high >= stop_loss; TP gdy low <= cel.

Jeśli jedna świeca obejmuje kilka poziomów (np. SL i TP jednocześnie),
nie przyjmuje się arbitralnej kolejności — wynik oznaczany jest jako
niejednoznaczny (ambiguous) z zachowaniem wszystkich trafionych poziomów.

Brak użycia przyszłych danych: ocena odbywa się wyłącznie na zamkniętej
świecy podanej w argumencie candle.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Optional, List, Dict, Any

from .model import Signal, PriceEvent


@dataclass
class DetectionResult:
    """Wynik detekcji dla jednej świecy."""

    signal_id: str
    candle_timestamp: datetime
    events: List[PriceEvent]
    ambiguous: bool  # True gdy w jednej świece trafiono kilka poziomów i kolejność jest nieustalona


def _levels_hit_for_direction(direction: str, high: float, low: float, levels: List[float]) -> List[float]:
    """Zwraca poziomy z listy, które zostały dotknięte/przekroczone na tej świecy.

    LONG: poziom osiągnięty gdy high >= poziom.
    SHORT: poziom osiągnięty gdy low <= poziom.
    """
    hit: List[float] = []
    for lvl in levels:
        if lvl is None:
            continue
        if direction == "LONG" and high >= lvl:
            hit.append(lvl)
        elif direction == "SHORT" and low <= lvl:
            hit.append(lvl)
    return hit


def detect_price_events(signal: Signal, candle_high: float, candle_low: float,
                        candle_close: float, candle_timestamp: datetime) -> DetectionResult:
    """Wykrywa zdarzenia cenowe dla sygnału na podstawie jednej świecy OHLC.

    Zwraca DetectionResult z listą PriceEvent. Gdy w jednej świece trafiono
    kilka poziomów (np. SL oraz TP), wszystkie są zgłaszane i flaga
    ambiguous = True — nie rozstrzyga się kolejności zdarzeń.
    """
    events: List[PriceEvent] = []
    direction = signal.direction

    # --- Entry -----------------------------------------------------------
    entry_hit = False
    if signal.entry is not None:
        if direction == "LONG" and candle_high >= signal.entry:
            entry_hit = True
        elif direction == "SHORT" and candle_low <= signal.entry:
            entry_hit = True
    if entry_hit:
        events.append(PriceEvent(
            signal_id=signal.signal_id,
            event_type="entry_reached",
            price=signal.entry,
            candle_timestamp=candle_timestamp,
            direction=direction,
            reason=f"Cena osiągnęła poziom wejścia {signal.entry} ({direction})",
            levels_hit=[signal.entry],
        ))

    # --- Stop Loss -------------------------------------------------------
    sl_hit = False
    if signal.stop_loss is not None:
        if direction == "LONG" and candle_low <= signal.stop_loss:
            sl_hit = True
        elif direction == "SHORT" and candle_high >= signal.stop_loss:
            sl_hit = True
    if sl_hit:
        events.append(PriceEvent(
            signal_id=signal.signal_id,
            event_type="stop_loss_reached",
            price=signal.stop_loss,
            candle_timestamp=candle_timestamp,
            direction=direction,
            reason=f"Stop Loss {signal.stop_loss} osiągnięty ({direction})",
            levels_hit=[signal.stop_loss],
        ))

    # --- Take Profit / cele ---------------------------------------------
    tp_levels: List[float] = []
    if signal.take_profit is not None:
        tp_levels.append(signal.take_profit)
    tp_levels.extend(signal.targets)
    # deduplikuj zachowując kolejność
    seen = set()
    tp_unique: List[float] = []
    for t in tp_levels:
        if t not in seen:
            seen.add(t)
            tp_unique.append(t)

    tp_hit_levels = _levels_hit_for_direction(direction, candle_high, candle_low, tp_unique)
    for lvl in tp_hit_levels:
        events.append(PriceEvent(
            signal_id=signal.signal_id,
            event_type="take_profit_reached",
            price=lvl,
            candle_timestamp=candle_timestamp,
            direction=direction,
            reason=f"Cel {lvl} osiągnięty ({direction})",
            levels_hit=[lvl],
        ))

    ambiguous = len(events) > 1
    return DetectionResult(
        signal_id=signal.signal_id,
        candle_timestamp=candle_timestamp,
        events=events,
        ambiguous=ambiguous,
    )
