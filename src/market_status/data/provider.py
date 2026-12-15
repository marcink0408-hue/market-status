"""Dostawca danych Yahoo Finance (yfinance) — implementacja DataProvider.

Pobiera świece OHLCV z Yahoo Finance i normalizuje je do wspólnego formatu Candle.
Nie wykonuje rzeczywistych pobrań podczas importu — pobranie następuje
wyłącznie po wywołaniu fetch_candles.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional, List

import pandas as pd

from ..contracts import (
    Candle,
    DataProviderError,
    Instrument,
    Timeframe,
    ProviderType,
    DataQualityLevel,
)
from .interfaces import DataProvider, FetchResult, ProviderErrorCategory
from .registry import DEFAULT_REGISTRY


class YahooFinanceProvider(DataProvider):
    """Dostawca danych z Yahoo Finance (yfinance)."""

    provider_name = "yahoo"
    provider_type = ProviderType.YAHOO

    _TIMEFRAME_MAP = {
        Timeframe.D1: "1d",
        Timeframe.W1: "1wk",
        Timeframe.MN1: "1mo",
    }

    def __init__(self, registry=None):
        self._registry = registry or DEFAULT_REGISTRY

    def fetch_candles(
        self,
        instrument_id: str,
        timeframe: str,
        start: Optional[datetime] = None,
        end: Optional[datetime] = None,
        limit: Optional[int] = None,
    ) -> FetchResult:
        import yfinance as yf

        fetched_at = datetime.now(timezone.utc).replace(tzinfo=None)

        try:
            instrument = self._registry.require(instrument_id)
        except DataProviderError as exc:
            return FetchResult(
                candles=[],
                provider=self.provider_name,
                fetched_at=fetched_at,
                error=str(exc),
                error_code=exc.code,
            )

        if not self.supports_timeframe(timeframe):
            return FetchResult(
                candles=[],
                provider=self.provider_name,
                fetched_at=fetched_at,
                error=f"Interwał nieobsługiwany przez {self.provider_name}: {timeframe}",
                error_code=ProviderErrorCategory.INCOMPLETE_RESPONSE,
            )

        provider_symbol = self._registry.provider_symbol_for(instrument_id)
        if not provider_symbol:
            return FetchResult(
                candles=[],
                provider=self.provider_name,
                fetched_at=fetched_at,
                error=f"Brak symbolu dostawcy dla instrumentu: {instrument_id}",
                error_code=ProviderErrorCategory.INSTRUMENT_NOT_FOUND,
            )

        yf_interval = self._TIMEFRAME_MAP.get(timeframe, "1d")

        try:
            df = yf.download(
                provider_symbol,
                interval=yf_interval,
                start=start.strftime("%Y-%m-%d") if start else None,
                end=end.strftime("%Y-%m-%d") if end else None,
                period=None if (start or end) else "10y",
                auto_adjust=False,
                progress=False,
            )
        except Exception as exc:
            return FetchResult(
                candles=[],
                provider=self.provider_name,
                fetched_at=fetched_at,
                error=f"Błąd pobierania {provider_symbol}: {exc}",
                error_code=ProviderErrorCategory.CONNECTION,
            )

        if df is None or df.empty:
            return FetchResult(
                candles=[],
                provider=self.provider_name,
                fetched_at=fetched_at,
                error=f"Brak danych dla {instrument_id} ({provider_symbol})",
                error_code=ProviderErrorCategory.NO_HISTORY,
            )

        try:
            candles = self._normalize_dataframe(df, instrument_id, timeframe)
        except Exception as exc:
            return FetchResult(
                candles=[],
                provider=self.provider_name,
                fetched_at=fetched_at,
                error=f"Błąd parsowania danych {instrument_id}: {exc}",
                error_code=ProviderErrorCategory.PARSE_ERROR,
            )

        if limit is not None and len(candles) > limit:
            candles = candles[-limit:]

        return FetchResult(
            candles=candles,
            provider=self.provider_name,
            fetched_at=fetched_at,
        )

    def supports_timeframe(self, timeframe: str) -> bool:
        return timeframe in self._TIMEFRAME_MAP

    def health_check(self) -> tuple[bool, Optional[str]]:
        import yfinance as yf

        try:
            ticker = yf.Ticker("^GSPC")
            df = ticker.history(period="1d", interval="1d", progress=False)
            if df is None or df.empty:
                return False, "Yahoo Finance zwróciło puste dane"
            return True, None
        except Exception as exc:
            return False, f"Yahoo Finance niedostępny: {exc}"

    def _normalize_dataframe(
        self,
        df: pd.DataFrame,
        instrument_id: str,
        timeframe: str,
    ) -> List[Candle]:
        candles: List[Candle] = []

        if isinstance(df.columns, pd.MultiIndex):
            ohlc_level: Optional[int] = None
            for level in range(df.columns.nlevels):
                vals = [str(v).lower() for v in df.columns.get_level_values(level)]
                if any(v in ("open", "high", "low", "close", "adj close", "adj_close") for v in vals):
                    ohlc_level = level
                    break
            if ohlc_level is not None:
                df.columns = df.columns.get_level_values(ohlc_level)
            else:
                df.columns = df.columns.get_level_values(0)

        col_map = {}
        for c in df.columns:
            cl = str(c).lower().strip()
            if cl in ("open", "high", "low", "close", "adj close", "adj_close"):
                col_map[c] = cl.replace(" ", "_")
        df = df.rename(columns=col_map)

        required = {"open", "high", "low", "close"}
        missing = required - set(df.columns)
        if missing:
            raise DataProviderError(
                f"Brakujące kolumny OHLC: {', '.join(sorted(missing))}",
                code=ProviderErrorCategory.PARSE_ERROR,
            )

        keep = ["open", "high", "low", "close"]
        if "volume" in df.columns:
            keep.append("volume")
        df = df[keep].copy()
        if "volume" in df.columns:
            df["volume"] = pd.to_numeric(df["volume"], errors="coerce")

        if isinstance(df.index, pd.DatetimeIndex):
            if df.index.tz is not None:
                df.index = df.index.tz_convert("UTC").tz_localize(None)
        else:
            df.index = pd.to_datetime(df.index).tz_localize(None)

        df = df.sort_index()
        df = df[~df.index.duplicated(keep="last")]

        for ts, row in df.iterrows():
            ts_pd = ts if isinstance(ts, datetime) else pd.Timestamp(ts).to_pydatetime()
            if ts_pd.tzinfo is not None:
                ts_pd = ts_pd.astimezone(timezone.utc).replace(tzinfo=None)

            open_val = self._to_float(row.get("open"))
            high_val = self._to_float(row.get("high"))
            low_val = self._to_float(row.get("low"))
            close_val = self._to_float(row.get("close"))
            vol_val = self._to_float(row.get("volume")) if "volume" in df.columns else None

            if open_val is None or high_val is None or low_val is None or close_val is None:
                continue

            quality = DataQualityLevel.OK
            note: Optional[str] = None

            if high_val == low_val:
                note = "high == low (pojedynczy tick lub brak ruchu)"
                quality = DataQualityLevel.WARNING

            if high_val < max(open_val, close_val) or low_val > min(open_val, close_val):
                note = (note + " ; naruszenie relacji OHLC") if note else "naruszenie relacji OHLC"
                quality = DataQualityLevel.WARNING

            candles.append(
                Candle(
                    instrument_id=instrument_id,
                    timeframe=timeframe,
                    timestamp=ts_pd,
                    open=open_val,
                    high=high_val,
                    low=low_val,
                    close=close_val,
                    volume=vol_val,
                    source=self.provider_name,
                    quality=quality,
                    quality_note=note,
                )
            )

        return candles

    @staticmethod
    def _to_float(value) -> Optional[float]:
        if value is None:
            return None
        try:
            result = float(value)
            if result != result:
                return None
            return result
        except (TypeError, ValueError):
            return None