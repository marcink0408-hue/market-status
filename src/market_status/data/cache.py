"""Lokalny cache danych OHLCV.

Wymagania:
- klucz oparty na instrument_id i timeframe (nie na symbolu dostawcy)
- jednoznaczne zakresy czasowe
- możliwość aktualizacji danych
- brak mieszania symboli różnych instrumentów
- kontrola świeżości
- ponowne wykorzystanie historii
- bezpieczny zapis (atomowy: .tmp + replace)
- wykrywanie uszkodzonego cache
- możliwość późniejszego dodania kolejnego backendu (abstrakcja)

Nie przechowuje wszystkich instrumentów w jednym pliku — każdy instrument+timeframe
ma własny plik cache.
Nie nadpisuje poprawnego cache niepełnymi lub uszkodzonymi danymi.
"""

from __future__ import annotations

import json
import os
import tempfile
from abc import ABC, abstractmethod
from datetime import datetime, timezone, timedelta
from typing import Optional, List, Dict

from ..contracts import Candle


class CacheEntry:
    """Pojedynczy wpis cache: metadane + lista świec."""

    def __init__(
        self,
        instrument_id: str,
        timeframe: str,
        source: str,
        candles: List[Candle],
        fetched_at: datetime,
        expires_at: Optional[datetime] = None,
    ):
        self.instrument_id = instrument_id
        self.timeframe = timeframe
        self.source = source
        self.candles = candles
        self.fetched_at = fetched_at
        self.expires_at = expires_at

    @property
    def is_fresh(self) -> bool:
        if self.expires_at is None:
            return True
        return datetime.now(timezone.utc).replace(tzinfo=None) < self.expires_at

    @property
    def key(self) -> str:
        return f"{self.instrument_id}_{self.timeframe}"

    def to_dict(self) -> dict:
        return {
            "instrument_id": self.instrument_id,
            "timeframe": self.timeframe,
            "source": self.source,
            "fetched_at": self.fetched_at.isoformat(),
            "expires_at": self.expires_at.isoformat() if self.expires_at else None,
            "candles": [
                {
                    "timestamp": c.timestamp.isoformat(),
                    "open": c.open,
                    "high": c.high,
                    "low": c.low,
                    "close": c.close,
                    "volume": c.volume,
                    "quality": c.quality,
                    "quality_note": c.quality_note,
                }
                for c in self.candles
            ],
        }

    @classmethod
    def from_dict(cls, data: dict) -> "CacheEntry":
        candles = []
        for c in data.get("candles", []):
            candles.append(Candle(
                instrument_id=data["instrument_id"],
                timeframe=data["timeframe"],
                timestamp=datetime.fromisoformat(c["timestamp"]),
                open=c["open"],
                high=c["high"],
                low=c["low"],
                close=c["close"],
                volume=c.get("volume"),
                source=data.get("source", "cache"),
                quality=c.get("quality", "OK"),
                quality_note=c.get("quality_note"),
            ))
        return cls(
            instrument_id=data["instrument_id"],
            timeframe=data["timeframe"],
            source=data.get("source", "cache"),
            candles=candles,
            fetched_at=datetime.fromisoformat(data["fetched_at"]),
            expires_at=datetime.fromisoformat(data["expires_at"]) if data.get("expires_at") else None,
        )


class CacheBackend(ABC):
    """Abstrakcja backendu cache — pozwala na późniejsze dodanie innych backendów."""

    @abstractmethod
    def load(self, key: str) -> Optional[dict]:
        ...

    @abstractmethod
    def save(self, key: str, data: dict) -> bool:
        ...

    @abstractmethod
    def exists(self, key: str) -> bool:
        ...

    @abstractmethod
    def delete(self, key: str) -> bool:
        ...


class FileCacheBackend(CacheBackend):
    """Plikowy backend cache — jeden plik JSON na instrument+timeframe."""

    def __init__(self, cache_dir: str = "data_cache"):
        self.cache_dir = cache_dir
        os.makedirs(cache_dir, exist_ok=True)

    def _path(self, key: str) -> str:
        safe = "".join(ch if ch.isalnum() or ch in ("_", "-") else "_" for ch in key)
        return os.path.join(self.cache_dir, f"{safe}.json")

    def load(self, key: str) -> Optional[dict]:
        path = self._path(key)
        if not os.path.exists(path):
            return None
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, OSError, ValueError):
            return None  # uszkodzony cache

    def save(self, key: str, data: dict) -> bool:
        path = self._path(key)
        tmp = path + ".tmp"
        try:
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False, default=str)
            os.replace(tmp, path)
            return True
        except (OSError, ValueError):
            try:
                os.remove(tmp)
            except OSError:
                pass
            return False

    def exists(self, key: str) -> bool:
        return os.path.exists(self._path(key))

    def delete(self, key: str) -> bool:
        path = self._path(key)
        if os.path.exists(path):
            try:
                os.remove(path)
                return True
            except OSError:
                return False
        return True


class OHLCCache:
    """Lokalny cache danych OHLCV — klucz: instrument_id + timeframe.

    Używa FileCacheBackend domyślnie, ale można podać inny backend.
    """

    def __init__(self, backend: Optional[CacheBackend] = None, default_ttl_seconds: int = 3600):
        self.backend = backend or FileCacheBackend()
        self.default_ttl_seconds = default_ttl_seconds

    def _key(self, instrument_id: str, timeframe: str) -> str:
        return f"{instrument_id}_{timeframe}"

    def save(
        self,
        instrument_id: str,
        timeframe: str,
        candles: List[Candle],
        source: str = "cache",
        ttl_seconds: Optional[int] = None,
    ) -> bool:
        """Zapisuje świece do cache (atomowo, nie nadpisuje uszkodzonymi danymi)."""
        if not candles:
            return False

        fetched_at = datetime.now(timezone.utc).replace(tzinfo=None)
        expires_at = None
        if ttl_seconds is None:
            ttl_seconds = self.default_ttl_seconds
        if ttl_seconds > 0:
            expires_at = fetched_at + timedelta(seconds=ttl_seconds)

        entry = CacheEntry(
            instrument_id=instrument_id,
            timeframe=timeframe,
            source=source,
            candles=candles,
            fetched_at=fetched_at,
            expires_at=expires_at,
        )
        return self.backend.save(self._key(instrument_id, timeframe), entry.to_dict())

    def load(
        self,
        instrument_id: str,
        timeframe: str,
        require_fresh: bool = True,
    ) -> Optional[List[Candle]]:
        """Wczytuje świece z cache lub None gdy brak/uszkodzone/nieświeże."""
        data = self.backend.load(self._key(instrument_id, timeframe))
        if data is None:
            return None

        if data.get("instrument_id") != instrument_id or data.get("timeframe") != timeframe:
            return None

        try:
            entry = CacheEntry.from_dict(data)
        except (KeyError, ValueError, TypeError):
            return None

        if require_fresh and not entry.is_fresh:
            return None

        return entry.candles

    def exists(self, instrument_id: str, timeframe: str) -> bool:
        return self.backend.exists(self._key(instrument_id, timeframe))

    def is_fresh(self, instrument_id: str, timeframe: str) -> bool:
        data = self.backend.load(self._key(instrument_id, timeframe))
        if data is None:
            return False
        try:
            entry = CacheEntry.from_dict(data)
            return entry.is_fresh
        except (KeyError, ValueError, TypeError):
            return False

    def delete(self, instrument_id: str, timeframe: str) -> bool:
        return self.backend.delete(self._key(instrument_id, timeframe))

    def clear(self) -> int:
        """Usuwa wszystkie pliki cache. Zwraca liczbę usuniętych."""
        removed = 0
        for fname in os.listdir(self.backend.cache_dir):
            if fname.endswith(".json"):
                try:
                    os.remove(os.path.join(self.backend.cache_dir, fname))
                    removed += 1
                except OSError:
                    pass
        return removed