"""Kontrolowany czas — obsługa czasu systemowego i historycznego (as_of).

Umożliwia deterministyczne podejmowanie decyzji o wygaśnięciu sygnałów
bez zależności od aktualnego czasu systemowego. W produkcji używany jest
SystemClock (zwraca utcnow). W backtestingu lub testach można podać
FixedClock z ustalonym momentem, co gwarantuje point-in-time i brak
lookahead bias.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime, timezone


class Clock(ABC):
    """Interfejs zegara — źródło czasu bieżącego (UTC, bez strefy czasowej)."""

    @abstractmethod
    def now(self) -> datetime:
        """Zwraca aktualny czas w UTC (naive datetime)."""
        ...


class SystemClock(Clock):
    """Zegar systemowy — zwraca prawdziwy czas UTC."""

    def now(self) -> datetime:
        return datetime.now(timezone.utc).replace(tzinfo=None)


class FixedClock(Clock):
    """Zegar stały — zwraca zawsze ten sam moment czasu.

    Przeznaczony do backtestingu i testów, gdzie czas wykonania musi być
    kontrolowany i deterministyczny.
    """

    def __init__(self, moment: datetime):
        if moment.tzinfo is not None:
            moment = moment.astimezone(timezone.utc).replace(tzinfo=None)
        self._moment = moment

    def now(self) -> datetime:
        return self._moment


def utc_now() -> datetime:
    """Pomocnicza funkcja zwracająca bieżący czas UTC (naive)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)
