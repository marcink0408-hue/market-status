"""Warstwa SIGNALS — centralny model sygnału, cykl życia, wykrywanie
zdarzeń cenowych, zarządzanie i trwałe repozytorium.

Rozwija istniejącą architekturę (MarketEngine, StrategyRegistry,
StrategyResult, MarketAnalysis) bez tworzenia drugiej architektury.
"""

from .clock import Clock, SystemClock, FixedClock, utc_now
from .lifecycle import (
    SignalStatus,
    SignalEvent,
    is_legal_transition,
    is_terminal,
    is_monitorable,
    event_id_for,
)
from .model import Signal, PriceEvent
from .detection import DetectionResult, detect_price_events
from .repository import SignalRepository, SignalRepositoryError, JsonSignalRepository
from .manager import SignalManager, ProcessResult

__all__ = [
    "Clock",
    "SystemClock",
    "FixedClock",
    "utc_now",
    "SignalStatus",
    "SignalEvent",
    "is_legal_transition",
    "is_terminal",
    "is_monitorable",
    "event_id_for",
    "Signal",
    "PriceEvent",
    "DetectionResult",
    "detect_price_events",
    "SignalRepository",
    "SignalRepositoryError",
    "JsonSignalRepository",
    "SignalManager",
    "ProcessResult",
]
