"""Niezależna walidacja jakości danych OHLCV.

Sprawdza: brakujące świece, duplikaty, niepoprawne wartości liczbowe,
ujemne ceny, naruszenia relacji OHLC, nieprawidłowe znaczniki czasu,
nieaktualne dane, podejrzane skoki cen, anomalie wolumenu,
niewystarczającą historię.

Zasady:
- high == low nie oznacza automatycznie błędu świecy.
- Nietypowe świece nie są automatycznie poprawiane — oryginał zachowany.
- Nie zmienia się źródłowych cen w celu ukrycia anomalii.
- Dane podejrzane są oznaczane i kierowane do kwarantanny.
- Rozróżniane są błędy krytyczne, ostrzeżenia i informacje diagnostyczne.
- Nie każda przerwa w notowaniach to brak danych (weekendy, święta giełdowe).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional, List

import pandas as pd

from ..contracts import Candle, DataQualityLevel, Timeframe


@dataclass
class ValidationIssue:
    """Pojedynczy problem wykryty podczas walidacji."""

    severity: str
    code: str
    message: str
    timestamp: Optional[datetime] = None
    candle_index: Optional[int] = None


@dataclass
class ValidationResult:
    """Wynik walidacji — silnik decyduje, czy dane nadają się do analizy."""

    is_valid: bool
    quality_level: str
    issues: List[ValidationIssue] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    infos: List[str] = field(default_factory=list)

    bars_count: int = 0
    missing_candles_count: int = 0
    duplicate_count: int = 0
    high_equals_low_count: int = 0
    ohlc_violations_count: int = 0
    negative_price_count: int = 0
    invalid_timestamp_count: int = 0
    suspicious_jump_count: int = 0
    volume_anomaly_count: int = 0
    ohlc_significant_count: int = 0
    first_timestamp: Optional[datetime] = None
    last_timestamp: Optional[datetime] = None

    @property
    def has_errors(self) -> bool:
        return len(self.errors) > 0

    @property
    def has_warnings(self) -> bool:
        return len(self.warnings) > 0


def _expected_interval_minutes(timeframe: str) -> int:
    mapping = {
        Timeframe.D1: 24 * 60,
        Timeframe.W1: 7 * 24 * 60,
        Timeframe.MN1: 30 * 24 * 60,
    }
    return mapping.get(timeframe, 24 * 60)


def _is_weekend(ts: datetime) -> bool:
    return ts.weekday() >= 5


def validate_candles(
    candles: List[Candle],
    instrument_id: str,
    timeframe: str = Timeframe.D1,
    min_bars: int = 250,
    max_data_age_days: int = 4,
    market_tz: str = "UTC",
    reference_now: Optional[datetime] = None,
    ohlc_tolerance_pct: float = 0.005,
) -> ValidationResult:
    now = reference_now or datetime.now(timezone.utc).replace(tzinfo=None)

    errors: List[str] = []
    warnings: List[str] = []
    infos: List[str] = []
    issues: List[ValidationIssue] = []

    if not candles:
        errors.append("Brak danych OHLCV do walidacji")
        return ValidationResult(
            is_valid=False,
            quality_level=DataQualityLevel.ERROR,
            errors=errors,
            issues=issues,
        )

    sorted_candles = sorted(candles, key=lambda c: c.timestamp)

    result = ValidationResult(
        is_valid=True,
        quality_level=DataQualityLevel.OK,
        bars_count=len(sorted_candles),
        first_timestamp=sorted_candles[0].timestamp,
        last_timestamp=sorted_candles[-1].timestamp,
    )

    if len(sorted_candles) < min_bars:
        msg = f"Niewystarczająca historia ({len(sorted_candles)} < {min_bars} świec)"
        errors.append(msg)
        result.errors.append(msg)
        issues.append(ValidationIssue("error", "INSUFFICIENT_HISTORY", msg))

    prev_ts: Optional[datetime] = None
    prev_close: Optional[float] = None

    for i, c in enumerate(sorted_candles):
        if c.timestamp.tzinfo is not None:
            msg = f"Świeca {i}: timestamp ze strefą czasową (powinien być UTC naive)"
            warnings.append(msg)
            result.warnings.append(msg)
            issues.append(ValidationIssue("warning", "INVALID_TIMESTAMP", msg, c.timestamp, i))
            result.invalid_timestamp_count += 1

        for price_name, price_val in (("open", c.open), ("high", c.high),
                                       ("low", c.low), ("close", c.close)):
            if price_val is not None and price_val < 0:
                msg = f"Świeca {i}: ujemna cena {price_name}={price_val}"
                errors.append(msg)
                result.errors.append(msg)
                issues.append(ValidationIssue("error", "NEGATIVE_PRICE", msg, c.timestamp, i))
                result.negative_price_count += 1

        if c.high < max(c.open, c.close) or c.low > min(c.open, c.close):
            msg = f"Świeca {i}: naruszenie relacji OHLC (h={c.high}, l={c.low}, o={c.open}, c={c.close})"
            # Naruszenia w ramach tolerancji (artefakty float/sesyjne dostawcy) to ostrzeżenie;
            # istotne odchylenia (> progu) to błąd danych obniżający wiarygodność.
            ref_price = max(abs(c.open), abs(c.high), abs(c.low), abs(c.close)) or 1.0
            worst_rel = max(
                (max(c.open, c.close) - c.high) / ref_price if c.high < max(c.open, c.close) else 0.0,
                (c.low - min(c.open, c.close)) / ref_price if c.low > min(c.open, c.close) else 0.0,
            )
            if worst_rel > ohlc_tolerance_pct:
                errors.append(msg)
                result.errors.append(msg)
                issues.append(ValidationIssue("error", "OHLC_VIOLATION", msg, c.timestamp, i))
                result.ohlc_significant_count += 1
            else:
                warnings.append(msg)
                result.warnings.append(msg)
                issues.append(ValidationIssue("warning", "OHLC_VIOLATION", msg, c.timestamp, i))
            result.ohlc_violations_count += 1

        if c.high == c.low:
            result.high_equals_low_count += 1
            infos.append(f"Świeca {i}: high == low (brak ruchu ceny)")
            issues.append(ValidationIssue("info", "HIGH_EQUALS_LOW",
                                          "high == low", c.timestamp, i))

        if c.volume is not None:
            if c.volume < 0:
                msg = f"Świeca {i}: ujemny wolumen={c.volume}"
                warnings.append(msg)
                result.warnings.append(msg)
                result.volume_anomaly_count += 1
                issues.append(ValidationIssue("warning", "VOLUME_ANOMALY", msg, c.timestamp, i))

        if c.open is None or c.high is None or c.low is None or c.close is None:
            msg = f"Świeca {i}: brakujące wartości OHLC"
            errors.append(msg)
            result.errors.append(msg)
            issues.append(ValidationIssue("error", "MISSING_OHLC", msg, c.timestamp, i))

        if prev_ts is not None:
            expected_minutes = _expected_interval_minutes(timeframe)
            gap_minutes = (c.timestamp - prev_ts).total_seconds() / 60.0
            tolerance_minutes = expected_minutes * 1.5
            if timeframe == Timeframe.D1 and _is_weekend(prev_ts):
                tolerance_minutes = expected_minutes * 4.5

            if gap_minutes > tolerance_minutes:
                missing_count = int(gap_minutes / expected_minutes) - 1
                msg = f"Luka w danych między {prev_ts} a {c.timestamp} (~{missing_count} brakujących świec)"
                warnings.append(msg)
                result.warnings.append(msg)
                result.missing_candles_count += max(0, missing_count)
                issues.append(ValidationIssue("warning", "GAP_DETECTED", msg,
                                              c.timestamp, i))

        if prev_close is not None and prev_close > 0 and c.close is not None:
            pct_change = abs(c.close - prev_close) / prev_close
            if pct_change > 0.10:
                msg = f"Świeca {i}: podejrzany skok ceny {pct_change*100:.1f}% (prev_close={prev_close}, close={c.close})"
                warnings.append(msg)
                result.warnings.append(msg)
                result.suspicious_jump_count += 1
                issues.append(ValidationIssue("warning", "SUSPICIOUS_JUMP", msg,
                                              c.timestamp, i))

        prev_ts = c.timestamp
        if c.close is not None:
            prev_close = c.close

    seen_keys = set()
    for i, c in enumerate(sorted_candles):
        key = (c.instrument_id, c.timeframe, c.timestamp)
        if key in seen_keys:
            msg = f"Duplikat świecy: instrument={c.instrument_id}, tf={c.timeframe}, time={c.timestamp}"
            warnings.append(msg)
            result.warnings.append(msg)
            result.duplicate_count += 1
            issues.append(ValidationIssue("warning", "DUPLICATE_CANDLE", msg, c.timestamp, i))
        seen_keys.add(key)

    last_ts = sorted_candles[-1].timestamp
    age_days = (now - last_ts).days
    if age_days > max_data_age_days:
        msg = f"Dane nieaktualne: wiek ostatniej świecy {age_days} dni > {max_data_age_days}"
        errors.append(msg)
        result.errors.append(msg)
        issues.append(ValidationIssue("error", "STALE_DATA", msg, last_ts))

    result.is_valid = len(errors) == 0

    if result.quality_level == DataQualityLevel.OK:
        if errors:
            result.quality_level = DataQualityLevel.ERROR
        elif result.ohlc_violations_count > 0 or result.suspicious_jump_count > 0:
            result.quality_level = DataQualityLevel.WARNING
        elif result.high_equals_low_count > len(sorted_candles) * 0.1:
            result.quality_level = DataQualityLevel.WARNING
        elif result.missing_candles_count > 0:
            result.quality_level = DataQualityLevel.WARNING

    if result.quality_level == DataQualityLevel.ERROR:
        result.quality_level = DataQualityLevel.QUARANTINE

    return result


class _OhlcCheckResult:
    """Lekki wynik walidacji OHLC używany przez assess_quality (data/quality.py)."""

    def __init__(self, is_valid: bool, high_equals_low_count: int = 0, ohlc_violations_count: int = 0):
        self.is_valid = is_valid
        self.high_equals_low_count = high_equals_low_count
        self.ohlc_violations_count = ohlc_violations_count


def validate_ohlc(df: "pd.DataFrame", min_bars: int = 250) -> _OhlcCheckResult:
    """Lekka walidacja ramki OHLC — spójność kolumn, liczba świec, relacje OHLC.

    Nie modyfikuje danych źródłowych; anomalie są tylko zliczane.
    """
    if df is None or df.empty:
        return _OhlcCheckResult(is_valid=False)

    required = {"open", "high", "low", "close"}
    missing = required - set(df.columns)
    if missing:
        return _OhlcCheckResult(is_valid=False)

    if len(df) < min_bars:
        return _OhlcCheckResult(is_valid=False)

    high_equals_low_count = int((df["high"] == df["low"]).sum())
    price_max = df[["open", "close"]].max(axis=1)
    price_min = df[["open", "close"]].min(axis=1)
    ohlc_violations_count = int(
        ((df["high"] < price_max) | (df["low"] > price_min)).sum()
    )

    return _OhlcCheckResult(
        is_valid=len(df) >= min_bars,
        high_equals_low_count=high_equals_low_count,
        ohlc_violations_count=ohlc_violations_count,
    )


def validate_freshness(
    df: "pd.DataFrame", max_data_age_days: int = 4
) -> tuple[bool, Optional[str], Optional[float]]:
    """Sprawdza świeżość ostatniej świecy względem teraz.

    Zwraca (is_fresh, komunikat_błędu_lub_None, wiek_w_dniach).
    """
    if df is None or df.empty or not isinstance(df.index, pd.DatetimeIndex):
        return False, "Brak danych lub brak indeksu czasu", None

    last = df.index[-1]
    if getattr(last, "tzinfo", None) is not None:
        last = last.tz_convert("UTC").tz_localize(None)

    now = datetime.now(timezone.utc).replace(tzinfo=None)
    age_days = float((now - last).days)

    if age_days > max_data_age_days:
        return (
            False,
            f"Dane nieaktualne: wiek ostatniej świecy {int(age_days)} dni > {max_data_age_days}",
            age_days,
        )
    return True, None, age_days