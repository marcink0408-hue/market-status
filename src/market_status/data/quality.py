"""Ocena jakości i świeżości danych — łączy walidację z metadanymi DataQuality.

Produkuje obiekty DataQuality używane przez warstwy MARKET i ENGINE.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

import pandas as pd

from ..contracts import DataQuality
from .validation import validate_freshness, validate_ohlc


def assess_quality(
    df: Optional[pd.DataFrame],
    symbol: str,
    timeframe: str = "D1",
    min_bars: int = 250,
    max_data_age_days: int = 4,
) -> DataQuality:
    """Ocenia jakość danych i zwraca obiekt DataQuality.

    Jeśli df jest None lub pusty, zwraca DataQuality z is_complete=False i błędem.
    """
    bars_count = len(df) if df is not None and not df.empty else 0
    last_bar_time: Optional[datetime] = None
    data_age_days: Optional[float] = None
    is_fresh = False
    error: Optional[str] = None

    if df is not None and not df.empty and isinstance(df.index, pd.DatetimeIndex):
        last_bar_time = df.index[-1].to_pydatetime()
        is_fresh, error, data_age_days = validate_freshness(df, max_data_age_days)

    val_result = validate_ohlc(df, min_bars=min_bars) if df is not None else None

    is_complete = (
        bars_count >= min_bars
        and is_fresh
        and (val_result is None or val_result.is_valid)
    )

    high_equals_low_count = 0
    ohlc_violations_count = 0
    has_gaps = False

    if val_result is not None:
        high_equals_low_count = val_result.high_equals_low_count
        ohlc_violations_count = val_result.ohlc_violations_count

    if bars_count < min_bars and not error:
        error = f"Za mało świec ({bars_count} < {min_bars})"

    return DataQuality(
        symbol=symbol,
        timeframe=timeframe,
        bars_count=bars_count,
        min_bars_required=min_bars,
        last_bar_time=last_bar_time,
        data_age_days=data_age_days,
        is_fresh=is_fresh,
        has_gaps=has_gaps,
        high_equals_low_count=high_equals_low_count,
        ohlc_violations_count=ohlc_violations_count,
        is_complete=is_complete,
        error=error,
    )