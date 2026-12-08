"""Warstwa DATA — rejestr instrumentów, dostawcy danych, pobieranie OHLC,
cache, walidacja, jakość i świeżość danych, diagnostyka.

Publiczny API:
- InstrumentRegistry, DEFAULT_REGISTRY, DEFAULT_INSTRUMENTS   (rejestr)
- DataProvider, FetchResult, ProviderErrorCategory             (interfejs)
- YahooFinanceProvider                                         (dostawca Yahoo)
- normalize_dedup_candles, sort_candles                        (normalizacja)
- validate_candles, ValidationResult, ValidationIssue          (walidacja)
- OHLCCache, CacheEntry, FileCacheBackend                      (cache)
- InstrumentDiagnostic, DataDiagnostics                        (diagnostyka)
"""

from .registry import (
    InstrumentRegistry,
    DEFAULT_REGISTRY,
    DEFAULT_INSTRUMENTS,
    Instrument,
)
from .interfaces import DataProvider, FetchResult, ProviderErrorCategory
from .provider import YahooFinanceProvider
from .ohlc import normalize_dataframe, deduplicate_candles, sort_candles
from .validation import (
    validate_candles,
    ValidationResult,
    ValidationIssue,
)
from .cache import OHLCCache, CacheEntry, FileCacheBackend
from .diagnostics import InstrumentDiagnostic, DataDiagnostics

__all__ = [
    "InstrumentRegistry",
    "DEFAULT_REGISTRY",
    "DEFAULT_INSTRUMENTS",
    "Instrument",
    "DataProvider",
    "FetchResult",
    "ProviderErrorCategory",
    "YahooFinanceProvider",
    "normalize_dataframe",
    "deduplicate_candles",
    "sort_candles",
    "validate_candles",
    "ValidationResult",
    "ValidationIssue",
    "OHLCCache",
    "CacheEntry",
    "FileCacheBackend",
    "InstrumentDiagnostic",
    "DataDiagnostics",
]