"""Adapter danych wykresowych (OHLC) — warstwa DATA.

Czyta pliki wykresowe wygenerowane przez backend (output/chart/<XTB>.json),
waliduje je i udostępnia świece OHLCV w formacie Candle oraz metadane
potrzebne przez wykres frontendu (lightweight-charts).

Zasady:
- Nie pobiera danych z sieci — dane pochodzą wyłącznie z lokalnego pliku
  wygenerowanego przez cykl analityczny backendu.
- Nie tworzy fikcyjnych świec ani nie interpoluje brakujących danych.
- Nie udostępnia surowych danych OHLC do redystrybucji publicznej — plik
  output/chart/ jest wyłączony z wersjonowania (gitignored) i służy tylko
  lokalnemu podglądowi. Brak prawa do redystrybucji danych Yahoo Finance
  przez publiczne GitHub Pages oznacza, że wykres pozostaje lokalny.
- Gdy plik jest niedostępny, uszkodzony lub pusty, zwraca
  ChartDataResult z available=False i czytelnym komunikatem błędu
  (uczciwy stan niedostępności, bez pozornego działania).
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field

from ..contracts import Candle, DataQualityLevel


class ChartDataErrorCategory:
    """Kategorie błędów adaptera wykresowego (nie mylić z ProviderErrorCategory)."""
    FILE_NOT_FOUND = "FILE_NOT_FOUND"
    FILE_EMPTY = "FILE_EMPTY"
    INVALID_JSON = "INVALID_JSON"
    INVALID_FORMAT = "INVALID_FORMAT"
    NO_CANDLES = "NO_CANDLES"
    UNSUPPORTED_TIMEFRAME = "UNSUPPORTED_TIMEFRAME"


class ChartDataResult(BaseModel):
    """Wynik pobrania danych wykresowych dla jednego instrumentu i interwału.

    available=False oznacza uczciwy stan niedostępności — frontend powinien
    pokazać komunikat, a nie pozorny wykres.
    """

    model_config = ConfigDict(frozen=True)

    symbol: str = Field(..., description="Identyfikator instrumentu (np. us500)")
    xtb_symbol: str = Field(..., description="Symbol XTB (np. US500)")
    timeframe: str = Field(..., description="Interwał: D1 / H4 / H1")
    available: bool = Field(False, description="Czy dane wykresowe są dostępne")
    source: str = Field("yahoo_chart_cache", description="Źródło danych wykresowych")
    last_bar_date: Optional[str] = Field(None, description="Data ostatniej dostępnej świecy (ISO)")
    last_close: Optional[float] = Field(None, description="Ostatnie zamknięcie")
    decimals: int = Field(2, ge=0, description="Liczba miejsc dziesiętnych do wyświetlania")
    candles: List[Candle] = Field(default_factory=list, description="Świece OHLCV")
    error: Optional[str] = Field(None, description="Komunikat błędu (gdy available=False)")
    error_code: Optional[str] = Field(None, description="Kategoria błędu")
    fetched_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).replace(tzinfo=None).isoformat(), description="Czas pobrania (UTC)")


class ChartDataAdapter:
    """Adapter odczytujący pliki wykresowe OHLC z katalogu output/chart/.

    Nie wykonuje żadnych obliczeń analitycznych — tylko odczyt, walidacja i
    mapowanie na model Candle. Wszystkie dane pochodzą z pliku wygenerowanego
    przez backend; adapter nie sięga do sieci.
    """

    def __init__(self, charts_dir: str = "output/chart"):
        self.charts_dir = charts_dir

    # ------------------------------------------------------------------ #
    # Publiczne API
    # ------------------------------------------------------------------ #

    def get_chart_data(self, symbol: str, timeframe: str = "D1") -> ChartDataResult:
        """Pobiera dane wykresowe dla instrumentu i interwału.

        Zwraca ChartDataResult z available=False gdy plik nie istnieje, jest
        uszkodzony, pusty lub nie zawiera świec — bez tworzenia danych
        zastępczych.
        """
        fetched_at = datetime.now(timezone.utc).replace(tzinfo=None).isoformat()
        symbol_key = symbol.lower()

        if timeframe not in ("D1", "H4", "H1"):
            return ChartDataResult(
                symbol=symbol_key,
                xtb_symbol=symbol_key.upper(),
                timeframe=timeframe,
                available=False,
                error=f"Interwał nieobsługiwany przez wykres: {timeframe}",
                error_code=ChartDataErrorCategory.UNSUPPORTED_TIMEFRAME,
                fetched_at=fetched_at,
            )

        file_path = self._chart_path(symbol_key)
        if not os.path.exists(file_path):
            return ChartDataResult(
                symbol=symbol_key,
                xtb_symbol=symbol_key.upper(),
                timeframe=timeframe,
                available=False,
                error=f"Brak pliku danych wykresu dla instrumentu: {symbol}",
                error_code=ChartDataErrorCategory.FILE_NOT_FOUND,
                fetched_at=fetched_at,
            )

        try:
            with open(file_path, "r", encoding="utf-8") as f:
                raw = json.load(f)
        except json.JSONDecodeError as exc:
            return ChartDataResult(
                symbol=symbol_key,
                xtb_symbol=symbol_key.upper(),
                timeframe=timeframe,
                available=False,
                error=f"Uszkodzony plik danych wykresu dla {symbol}: nieprawidłowy JSON ({exc})",
                error_code=ChartDataErrorCategory.INVALID_JSON,
                fetched_at=fetched_at,
            )
        except OSError as exc:
            return ChartDataResult(
                symbol=symbol_key,
                xtb_symbol=symbol_key.upper(),
                timeframe=timeframe,
                available=False,
                error=f"Brak dostępu do pliku danych wykresu dla {symbol}: {exc}",
                error_code=ChartDataErrorCategory.FILE_NOT_FOUND,
                fetched_at=fetched_at,
            )

        return self._parse_chart_payload(
            symbol_key=symbol_key,
            timeframe=timeframe,
            raw=raw,
            fetched_at=fetched_at,
        )

    def available_symbols(self) -> List[str]:
        """Zwraca listę symboli, dla których istnieją pliki wykresowe."""
        if not os.path.isdir(self.charts_dir):
            return []
        symbols: List[str] = []
        for name in os.listdir(self.charts_dir):
            if name.lower().endswith(".json"):
                symbols.append(name[:-5].lower())
        return sorted(symbols)

    # ------------------------------------------------------------------ #
    # Wewnętrzne — parsowanie i walidacja ładunku pliku wykresu
    # ------------------------------------------------------------------ #

    def _chart_path(self, symbol: str) -> str:
        return os.path.join(self.charts_dir, f"{symbol.upper()}.json")

    def _parse_chart_payload(
        self,
        symbol_key: str,
        timeframe: str,
        raw: dict,
        fetched_at: str,
    ) -> ChartDataResult:
        if not isinstance(raw, dict):
            return ChartDataResult(
                symbol=symbol_key,
                xtb_symbol=symbol_key.upper(),
                timeframe=timeframe,
                available=False,
                error="Nieprawidłowy format pliku wykresu: oczekiwano obiektu JSON",
                error_code=ChartDataErrorCategory.INVALID_FORMAT,
                fetched_at=fetched_at,
            )

        xtb_symbol = str(raw.get("xtb_symbol") or symbol_key.upper())
        decimals = int(raw.get("decimals") or 2)
        last_bar_date = raw.get("last_bar_date")
        last_close = raw.get("last_close")
        candles_raw = raw.get("candles")

        if not isinstance(candles_raw, list) or len(candles_raw) == 0:
            return ChartDataResult(
                symbol=symbol_key,
                xtb_symbol=xtb_symbol,
                timeframe=timeframe,
                available=False,
                error=f"Brak świec wykresu dla instrumentu: {symbol_key}",
                error_code=ChartDataErrorCategory.NO_CANDLES,
                fetched_at=fetched_at,
            )

        candles: List[Candle] = []
        for entry in candles_raw:
            candle = self._candle_from_entry(symbol_key, timeframe, entry)
            if candle is not None:
                candles.append(candle)

        if len(candles) == 0:
            return ChartDataResult(
                symbol=symbol_key,
                xtb_symbol=xtb_symbol,
                timeframe=timeframe,
                available=False,
                error=f"Plik wykresu dla {symbol_key} nie zawiera poprawnych świec OHLC",
                error_code=ChartDataErrorCategory.NO_CANDLES,
                fetched_at=fetched_at,
            )

        return ChartDataResult(
            symbol=symbol_key,
            xtb_symbol=xtb_symbol,
            timeframe=timeframe,
            available=True,
            last_bar_date=str(last_bar_date) if last_bar_date is not None else None,
            last_close=float(last_close) if last_close is not None else None,
            decimals=decimals,
            candles=candles,
            error=None,
            error_code=None,
            fetched_at=fetched_at,
        )

    @staticmethod
    def _candle_from_entry(symbol_key: str, timeframe: str, entry: dict) -> Optional[Candle]:
        """Tworzy Candle z jednego wpisu pliku wykresu. Zwraca None przy błędzie."""
        if not isinstance(entry, dict):
            return None
        try:
            timestamp = entry.get("time")
            open_v = entry.get("o")
            high_v = entry.get("h")
            low_v = entry.get("l")
            close_v = entry.get("c")
            volume_v = entry.get("volume")

            if timestamp is None or open_v is None or high_v is None or low_v is None or close_v is None:
                return None

            ts = _parse_chart_timestamp(timestamp)
            if ts is None:
                return None

            open_f = float(open_v)
            high_f = float(high_v)
            low_f = float(low_v)
            close_f = float(close_v)
            vol_f = float(volume_v) if volume_v is not None else None

            if open_f != open_f or high_f != high_f or low_f != low_f or close_f != close_f:
                return None  # NaN

            return Candle(
                instrument_id=symbol_key,
                timeframe=timeframe,
                timestamp=ts,
                open=open_f,
                high=high_f,
                low=low_f,
                close=close_f,
                volume=vol_f,
                source="yahoo_chart_cache",
                quality=DataQualityLevel.OK,
                quality_note=None,
            )
        except (TypeError, ValueError, OverflowError):
            return None


def _parse_chart_timestamp(value) -> Optional[datetime]:
    """Parsuje datę świeki z pliku wykresu (format YYYY-MM-DD). Zwraca datetime UTC bez strefy."""
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    try:
        if "T" in text:
            dt = datetime.fromisoformat(text)
        else:
            dt = datetime.strptime(text, "%Y-%m-%d")
        if dt.tzinfo is not None:
            dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
        return dt
    except ValueError:
        return None

