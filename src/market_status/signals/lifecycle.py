"""Statusy sygnałów i legalne przejścia między nimi (cykl życia).

Rozdzielone są pojęcia:
- kierunek rynku (LONG / SHORT / NONE) — wyznaczany przez D1,
- jakość konfiguracji (NONE / WEAK / MODERATE / STRONG) — ocena setupu W1,
- gotowość wejścia (READY / WATCH / NO_SETUP) — warunki wejścia D1/W1,
- kwalifikacja transakcji (kierunek + konfiguracja + ryzyko),
- status lifecycle (CANDIDATE -> ACTIVE -> ... -> CLOSED / EXPIRED / ...).

Wysoka gotowość (READY) nie utożsamiana jest z prawdopodobieństwem zysku.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Optional

# ---------------------------------------------------------------------------
# Statusy lifecycle sygnału
# ---------------------------------------------------------------------------

class SignalStatus:
    """Stałe statusów cyklu życia sygnału."""

    CANDIDATE = "CANDIDATE"
    ACTIVE = "ACTIVE"
    ENTRY_REACHED = "ENTRY_REACHED"
    TARGET_REACHED = "TARGET_REACHED"
    STOP_LOSS_REACHED = "STOP_LOSS_REACHED"
    INVALIDATED = "INVALIDATED"
    EXPIRED = "EXPIRED"
    CANCELLED = "CANCELLED"
    CLOSED = "CLOSED"

    # Wszystkie statusy w kolejności logicznej (dla diagnostyki / sortowania)
    ALL = [
        CANDIDATE,
        ACTIVE,
        ENTRY_REACHED,
        TARGET_REACHED,
        STOP_LOSS_REACHED,
        INVALIDATED,
        EXPIRED,
        CLOSED,
        CANCELLED,
    ]

    # Statusy końcowe (terminalne) — sygnał nie opuszcza tych stanów.
    TERMINAL = {INVALIDATED, EXPIRED, CANCELLED, CLOSED}

    # Statusy, w których sygnał jest uznawany za "żywy" i monitorowany.
    MONITORABLE = {ACTIVE, ENTRY_REACHED, TARGET_REACHED}


# ---------------------------------------------------------------------------
# Legalne przejścia
# ---------------------------------------------------------------------------

# mapa: źródło -> zbiór dozwolonych celów
_LEGAL_TRANSITIONS: dict[str, set[str]] = {
    SignalStatus.CANDIDATE: {
        SignalStatus.ACTIVE,
        SignalStatus.INVALIDATED,
        SignalStatus.EXPIRED,
        SignalStatus.CANCELLED,
    },
    SignalStatus.ACTIVE: {
        SignalStatus.ENTRY_REACHED,
        SignalStatus.INVALIDATED,
        SignalStatus.EXPIRED,
        SignalStatus.CANCELLED,
    },
    SignalStatus.ENTRY_REACHED: {
        SignalStatus.TARGET_REACHED,
        SignalStatus.STOP_LOSS_REACHED,
        SignalStatus.INVALIDATED,
        SignalStatus.EXPIRED,
        SignalStatus.CANCELLED,
    },
    SignalStatus.TARGET_REACHED: {
        SignalStatus.CLOSED,
        SignalStatus.INVALIDATED,
        SignalStatus.EXPIRED,
        SignalStatus.CANCELLED,
    },
    SignalStatus.STOP_LOSS_REACHED: {
        SignalStatus.CLOSED,
        SignalStatus.INVALIDATED,
        SignalStatus.EXPIRED,
        SignalStatus.CANCELLED,
    },
    # Statusy terminalne — brak wychodzących przejść.
    SignalStatus.INVALIDATED: set(),
    SignalStatus.EXPIRED: set(),
    SignalStatus.CANCELLED: set(),
    SignalStatus.CLOSED: set(),
}


def is_legal_transition(from_status: str, to_status: str) -> bool:
    """Czy przejście z from_status do to_status jest dozwolone."""
    if from_status == to_status:
        # Pozostanie w tym samym statusie nie jest traktowane jako przejście.
        return True
    allowed = _LEGAL_TRANSITIONS.get(from_status, set())
    return to_status in allowed


def is_terminal(status: str) -> bool:
    """Czy status jest stanem końcowym (terminalnym)."""
    return status in SignalStatus.TERMINAL


def is_monitorable(status: str) -> bool:
    """Czy sygnał w tym statusie jest nadal monitorowany (żywy)."""
    return status in SignalStatus.MONITORABLE


# ---------------------------------------------------------------------------
# Zdarzenia lifecycle
# ---------------------------------------------------------------------------


@dataclass
class SignalEvent:
    """Zdarzenie zmiany statusu sygnału.

    Każda zmiana statusu generuje zdarzenie, które jest trwale zapisywane
    w repozytorium i pozwala odtworzyć pełną historię sygnału.
    """

    event_id: str
    signal_id: str
    event_type: str  # np. 'status_changed', 'price_event', 'expiry'
    from_status: Optional[str]
    to_status: str
    timestamp: datetime
    price: Optional[float] = None
    reason: Optional[str] = None
    extra: Optional[dict] = None

    def to_dict(self) -> dict:
        return {
            "event_id": self.event_id,
            "signal_id": self.signal_id,
            "event_type": self.event_type,
            "from_status": self.from_status,
            "to_status": self.to_status,
            "timestamp": self.timestamp.isoformat(),
            "price": self.price,
            "reason": self.reason,
            "extra": self.extra or {},
        }

    @classmethod
    def from_dict(cls, data: dict) -> "SignalEvent":
        ts = data["timestamp"]
        if isinstance(ts, str):
            ts = datetime.fromisoformat(ts)
        return cls(
            event_id=data["event_id"],
            signal_id=data["signal_id"],
            event_type=data["event_type"],
            from_status=data.get("from_status"),
            to_status=data["to_status"],
            timestamp=ts,
            price=data.get("price"),
            reason=data.get("reason"),
            extra=data.get("extra") or {},
        )


def event_id_for(signal_id: str, timestamp: datetime, seq: int = 0) -> str:
    """Generuje deterministyczny identyfikator zdarzenia."""
    base = f"{signal_id}|{timestamp.isoformat()}|{seq}"
    return base
