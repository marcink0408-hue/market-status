"""Wspólny interfejs dostawcy danych OHLCV.

Każdy dostawca implementuje spójny interfejs pobierania danych.
Nowych dostawców można dodawać bez modyfikacji pozostałych modułów (OTP).
Warstwa danych nie zależy bezpośrednio od biblioteki yfinance.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime
from typing import Optional, List, Tuple

from ..contracts import (
    Candle,
    DataProviderError,
    Instrument,
    Timeframe,
    ProviderType,
)


class FetchResult:
    """Wynik pobierania danych od dostawcy."""

    def __init__(
        self,
        candles: List[Candle],
        provider: str,
        fetched_at: datetime,
        error: Optional[str] = None,
        error_code: Optional[str] = None,
    ):
        self.candles = candles
        self.provider = provider
        self.fetched_at = fetched_at
        self.error = error
        self.error_code = error_code

    @property
    def ok(self) -> bool:
        return self.error is None and len(self.candles) > 0


class DataProvider(ABC):
    """Abstrakcyjny interfejs dostawcy danych OHLCV."""

    @property
    @abstractmethod
    def provider_name(self) -> str:
        """Nazwa dostawcy (np. 'yahoo', 'stooq')."""

    @property
    @abstractmethod
    def provider_type(self) -> str:
        """Typ dostawcy zgodny z ProviderType."""

    @abstractmethod
    def fetch_candles(
        self,
        instrument_id: str,
        timeframe: str,
        start: Optional[datetime] = None,
        end: Optional[datetime] = None,
        limit: Optional[int] = None,
    ) -> FetchResult:
        """Pobiera świece OHLCV dla instrumentu i interwału.

        Argumenty:
            instrument_id: identyfikator wewnętrzny z rejestru
            timeframe: D1 / H4 / H1
            start: początek zakresu (UTC)
            end: koniec zakresu (UTC)
            limit: maksymalna liczba świec (od najnowszych)

        Zwraca FetchResult z listą świec posortowanymi rosnąco po czasie
        lub komunikatem błędu.
        """
        ...

    @abstractmethod
    def supports_timeframe(self, timeframe: str) -> bool:
        """Czy dostawca obsługuje dany interwał."""

    @abstractmethod
    def health_check(self) -> Tuple[bool, Optional[str]]:
        """Diagnostyka dostawcy — czy źródło jest dostępne.

        Zwraca (True, None) gdy OK, (False, komunikat) gdy problem.
        Nie wykonuje pełnego pobierania danych.
        """
        ...


class ProviderErrorCategory:
    """Kategorie błędów dostawcy — identyfikowalne w raporcie przebiegu."""

    RATE_LIMIT = "RATE_LIMIT"
    TIMEOUT = "TIMEOUT"
    CONNECTION = "CONNECTION"
    INSTRUMENT_NOT_FOUND = "INSTRUMENT_NOT_FOUND"
    NO_HISTORY = "NO_HISTORY"
    INCOMPLETE_RESPONSE = "INCOMPLETE_RESPONSE"
    PARSE_ERROR = "PARSE_ERROR"
    UNKNOWN = "UNKNOWN"