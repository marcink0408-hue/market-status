"""Diagnostyka warstwy DATA — raporty per instrument i całego systemu.

Dla każdego instrumentu umożliwia uzyskanie:
- statusu pobrania, źródła danych, ostatniej świecy, liczby świec,
- jakości danych, liczby anomalii, liczby brakujących świec,
- informacji o wykorzystaniu cache, przyczyny odrzucenia danych.

Raport jest zgodny z EngineRunReport (reports.py) — nie tworzy drugiego
modelu o tej samej odpowiedzialności.
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional, List, Dict, Any

from ..contracts import (
    Candle,
    DataQuality,
    DataQualityLevel,
    EngineRunReport,
    EngineStatus,
    Timeframe,
)
from .validation import ValidationResult


class InstrumentDiagnostic:
    """Diagnostyka dla jednego instrumentu i interwału."""

    def __init__(
        self,
        instrument_id: str,
        symbol: str,
        timeframe: str,
    ):
        self.instrument_id = instrument_id
        self.symbol = symbol
        self.timeframe = timeframe

        self.provider: Optional[str] = None
        self.provider_error: Optional[str] = None
        self.provider_error_code: Optional[str] = None
        self.fetched_at: Optional[datetime] = None

        self.candles: List[Candle] = []
        self.bars_count: int = 0
        self.last_bar_time: Optional[datetime] = None
        self.first_bar_time: Optional[datetime] = None

        self.quality_level: str = DataQualityLevel.ERROR
        self.validation: Optional[ValidationResult] = None
        self.data_quality: Optional[DataQuality] = None

        self.cache_used: bool = False
        self.cache_hit: bool = False
        self.cache_key: Optional[str] = None

        self.rejected: bool = False
        self.rejection_reason: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        anomalies = 0
        missing = 0
        duplicates = 0
        if self.validation:
            anomalies = (
                self.validation.suspicious_jump_count
                + self.validation.ohlc_violations_count
                + self.validation.negative_price_count
            )
            missing = self.validation.missing_candles_count
            duplicates = self.validation.duplicate_count

        return {
            "instrument_id": self.instrument_id,
            "symbol": self.symbol,
            "timeframe": self.timeframe,
            "provider": self.provider,
            "provider_error": self.provider_error,
            "provider_error_code": self.provider_error_code,
            "fetched_at": self.fetched_at.isoformat() if self.fetched_at else None,
            "bars_count": self.bars_count,
            "last_bar_time": self.last_bar_time.isoformat() if self.last_bar_time else None,
            "first_bar_time": self.first_bar_time.isoformat() if self.first_bar_time else None,
            "quality_level": self.quality_level,
            "anomalies_count": anomalies,
            "missing_candles_count": missing,
            "duplicate_count": duplicates,
            "cache_used": self.cache_used,
            "cache_hit": self.cache_hit,
            "cache_key": self.cache_key,
            "rejected": self.rejected,
            "rejection_reason": self.rejection_reason,
            "is_valid": self.validation.is_valid if self.validation else False,
        }


class DataDiagnostics:
    """Agregowana diagnostyka warstwy DATA dla wszystkich instrumentów.

    Tworzy raport zgodny z EngineRunReport — silnik może go wykorzystać
    do ustalenia ogólnego statusu przebiegu.
    """

    def __init__(self):
        self.instruments: Dict[str, InstrumentDiagnostic] = {}
        self.run_id: Optional[str] = None
        self.started_at: Optional[datetime] = None
        self.finished_at: Optional[datetime] = None

    def add(self, diag: InstrumentDiagnostic) -> None:
        self.instruments[diag.instrument_id] = diag

    def get(self, instrument_id: str) -> Optional[InstrumentDiagnostic]:
        return self.instruments.get(instrument_id)

    def summary(self) -> Dict[str, Any]:
        total = len(self.instruments)
        valid = sum(1 for d in self.instruments.values() if d.validation and d.validation.is_valid)
        rejected = sum(1 for d in self.instruments.values() if d.rejected)
        cache_hits = sum(1 for d in self.instruments.values() if d.cache_hit)
        errors = [
            d.symbol for d in self.instruments.values()
            if d.provider_error or (d.validation and d.validation.has_errors)
        ]

        return {
            "run_id": self.run_id,
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "finished_at": self.finished_at.isoformat() if self.finished_at else None,
            "total_instruments": total,
            "valid_instruments": valid,
            "rejected_instruments": rejected,
            "cache_hits": cache_hits,
            "all_valid": valid == total and total > 0,
            "data_error_instruments": errors,
            "instruments": [d.to_dict() for d in self.instruments.values()],
        }

    def to_engine_run_report(self) -> EngineRunReport:
        """Konwertuje diagnostykę na EngineRunReport (zgodność z istniejącym modelem)."""
        total = len(self.instruments)
        successful = sum(1 for d in self.instruments.values()
                        if d.validation and d.validation.is_valid and not d.rejected)
        data_errors = sum(1 for d in self.instruments.values() if d.rejected)

        engine_status = EngineStatus.OK
        if data_errors == total and total > 0:
            engine_status = EngineStatus.FAILED
        elif data_errors > 0:
            engine_status = EngineStatus.PARTIAL

        return EngineRunReport(
            run_id=self.run_id or "",
            total_instruments=total,
            successful_instruments=successful,
            data_error_instruments=data_errors,
            engine_status=engine_status,
            errors=[
                f"{d.symbol}: {d.provider_error or d.rejection_reason or 'błąd danych'}"
                for d in self.instruments.values()
                if d.provider_error or d.rejected
            ],
        )