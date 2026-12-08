"""Normalizacja danych OHLCV do jednolitego standardu Candle.

Wszystkie dane z różnych źródeł (yfinance, cache, inne dostawcy)
są konwertowane do listy obiektów Candle z contracts.py.
Nie modyfikuje wartości źródłowych cicho — anomalie są oznaczane,
a nie korygowane.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional, List

import pandas as pd

from ..contracts import Candle, DataQualityLevel, DataProviderError


def normalize_dataframe(
    df: pd.DataFrame,
    instrument_id: str,
    timeframe: str,
    source: str = "unknown",
) -> List[Candle]:
    """Normalizuje ramkę pandas OHLCV do listy Candle.

    Argumenty:
        df: ramka z kolumnami open/high/low/close (opcjonalnie volume),
            indeks DatetimeIndex (UTC)
        instrument_id: identyfikator wewnętrzny z rejestru
        timeframe: D1 / H4 / H1
        source: nazwa źródła danych

    Zwraca listę Candle posortowaną rosnąco po czasie, z deduplikacją
    indeksu i usunięciem wierszy z brakującymi wartościami OHLC.

    Nie zmienia wartości źródłowych — anomalie (high==low, naruszenia OHLC)
    są oznaczane w quality/quality_note, nie korygowane.
    """
    if df is None or df.empty:
        return []

    df = df.copy()

    # Spłaszcz MultiIndex kolumn (yfinance zwraca (ticker, pole) lub (pole, ticker))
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

    # Normalizuj nazwy kolumn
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
            code="PARSE_ERROR",
        )

    keep = ["open", "high", "low", "close"]
    if "volume" in df.columns:
        keep.append("volume")
    df = df[keep].copy()
    if "volume" in df.columns:
        df["volume"] = pd.to_numeric(df["volume"], errors="coerce")

    # Indeks UTC bez strefy
    if isinstance(df.index, pd.DatetimeIndex):
        if df.index.tz is not None:
            df.index = df.index.tz_convert("UTC").tz_localize(None)
    else:
        df.index = pd.to_datetime(df.index).tz_localize(None)

    # Sortowanie rosnąco, deduplikacja indeksu (keep last)
    df = df.sort_index()
    df = df[~df.index.duplicated(keep="last")]

    candles: List[Candle] = []
    for ts, row in df.iterrows():
        ts_pd = ts if isinstance(ts, datetime) else pd.Timestamp(ts).to_pydatetime()
        if ts_pd.tzinfo is not None:
            ts_pd = ts_pd.astimezone(timezone.utc).replace(tzinfo=None)

        open_val = _to_float(row.get("open"))
        high_val = _to_float(row.get("high"))
        low_val = _to_float(row.get("low"))
        close_val = _to_float(row.get("close"))
        vol_val = _to_float(row.get("volume")) if "volume" in df.columns else None

        if open_val is None or high_val is None or low_val is None or close_val is None:
            continue

        quality = DataQualityLevel.OK
        note: Optional[str] = None

        # high == low nie oznacza automatycznie błędu — oznaczamy jako ostrzeżenie
        if high_val == low_val:
            note = "high == low (pojedynczy tick lub brak ruchu)"
            quality = DataQualityLevel.WARNING

        # Naruszenie relacji OHLC — oznaczamy, nie korygujemy źródła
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
                source=source,
                quality=quality,
                quality_note=note,
            )
        )

    return candles


def _to_float(value) -> Optional[float]:
    if value is None:
        return None
    try:
        result = float(value)
        if result != result:  # NaN
            return None
        return result
    except (TypeError, ValueError):
        return None


def deduplicate_candles(candles: List[Candle]) -> List[Candle]:
    """Usuwa duplikaty po (instrument_id, timeframe, timestamp) — zachowuje ostatni."""
    seen: dict = {}
    for c in candles:
        key = (c.instrument_id, c.timeframe, c.timestamp)
        seen[key] = c
    return sorted(seen.values(), key=lambda c: c.timestamp)


def sort_candles(candles: List[Candle]) -> List[Candle]:
    """Sortuje świece rosnąco po timestamp (deterministyczne)."""
    return sorted(candles, key=lambda c: c.timestamp)
