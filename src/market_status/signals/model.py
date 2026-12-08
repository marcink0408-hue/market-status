"""Centralny model sygnału (Signal).

Spójny model przechowujący pełny opis sygnału handlowego oraz jego cykl
życia. Rozdzielone są pojęcia:
- kierunek rynku (direction),
- jakość konfiguracji (setup_quality),
- gotowość wejścia (readiness),
- kwalifikacja transakcji (trade_qualified),
- status lifecycle (lifecycle_status).

Model nie narzuca jednolitego schematu Entry / SL / TP — pola te są
opcjonalne i mogą być wypełnione różnie w zależności od strategii.
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional, List, Dict, Any
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, field_validator


class Signal(BaseModel):
    """Pełny sygnał handlowy ze źródłowymi danymi i cyklem życia."""

    model_config = ConfigDict(validate_assignment=True)

    # --- identyfikacja ----------------------------------------------------
    signal_id: str = Field(default_factory=lambda: str(uuid4()), description="Unikalny identyfikator sygnału")
    instrument_id: str = Field(..., description="Identyfikator instrumentu z rejestru")
    strategy_id: str = Field(..., description="Identyfikator strategii źródłowej")
    strategy_version: str = Field(..., description="Wersja strategii w momencie utworzenia sygnału")
    strategy_type: Optional[str] = Field(None, description="Typ/kategoria strategii (np. TREND, BREAKOUT)")
    methodology_version: str = Field("1.0.0-rebuild", description="Wersja metodologii wyznaczania sygnału")

    # --- kierunek i klasyfikacja -----------------------------------------
    direction: str = Field("NONE", description="Kierunek: LONG / SHORT / NONE")
    setup_quality: str = Field("NONE", description="Jakość konfiguracji: NONE / WEAK / MODERATE / STRONG")
    readiness: str = Field("NO_SETUP", description="Gotowość wejścia: READY / WATCH / NO_SETUP")
    trade_qualified: bool = Field(False, description="Czy konfiguracja kwalifikuje się do transakcji")
    trade_qualification_reason: Optional[str] = Field(None, description="Uzasadnienie kwalifikacji / odrzucenia")

    # --- kontekst analizy -------------------------------------------------
    timeframes: List[str] = Field(default_factory=list, description="Interwały wykorzystane do analizy")
    d1_context: Optional[Dict[str, Any]] = Field(None, description="Kontekst D1 (kierunek rynku, ATR, régimen)")
    h4_structure: Optional[Dict[str, Any]] = Field(None, description="Struktura H4 (scenariusz, poziomy kluczowe)")
    h1_conditions: Optional[Dict[str, Any]] = Field(None, description="Warunki aktywacji H1 (trigger wejścia)")

    # --- poziomy (opcjonalne — strategia definiuje własne reguły) ---------
    entry: Optional[float] = Field(None, description="Poziom wejścia (jeśli strategia go definiuje)")
    stop_loss: Optional[float] = Field(None, description="Stop Loss")
    take_profit: Optional[float] = Field(None, description="Take Profit (pierwszy cel)")
    targets: List[float] = Field(default_factory=list, description="Lista kolejnych celów Take Profit")
    rr: Optional[float] = Field(None, description="Risk/Reward (obliczalny gdy entry, SL i co najmniej 1 cel)")
    atr: Optional[float] = Field(None, description="ATR — wartość referencyjna")
    reference_values: Dict[str, float] = Field(default_factory=dict, description="Inne wartości referencyjne")

    # --- czas -------------------------------------------------------------
    created_at: datetime = Field(default_factory=datetime.now, description="Czas utworzenia kandydata (UTC)")
    activated_at: Optional[datetime] = Field(None, description="Czas aktywacji sygnału (UTC)")
    updated_at: datetime = Field(default_factory=datetime.now, description="Czas ostatniej aktualizacji (UTC)")
    valid_until: Optional[datetime] = Field(None, description="Deterministyczny czas wygaśnięcia (5 dni od aktywacji, UTC)")

    # --- uzasadnienie i źródła -------------------------------------------
    reason: Optional[str] = Field(None, description="Uzasadnienie sygnału (pierwotne)")
    source_results: List[Dict[str, Any]] = Field(default_factory=list, description="Źródłowe wyniki strategii (StrategyExecutionResult)")

    # --- lifecycle ---------------------------------------------------------
    lifecycle_status: str = Field("CANDIDATE", description="Aktualny status lifecycle sygnału")

    @field_validator("direction")
    @classmethod
    def _validate_direction(cls, v: str) -> str:
        if v not in ("LONG", "SHORT", "NONE"):
            raise ValueError(f"Nieprawidłowy kierunek: {v}")
        return v

    @field_validator("lifecycle_status")
    @classmethod
    def _validate_status(cls, v: str) -> str:
        allowed = {
            "CANDIDATE", "ACTIVE", "ENTRY_REACHED", "TARGET_REACHED",
            "STOP_LOSS_REACHED", "INVALIDATED", "EXPIRED", "CANCELLED", "CLOSED",
        }
        if v not in allowed:
            raise ValueError(f"Nieprawidłowy status lifecycle: {v}")
        return v

    def is_active_like(self) -> bool:
        """Czy sygnał jest w statusie monitorowanym (żywy)."""
        return self.lifecycle_status in ("ACTIVE", "ENTRY_REACHED", "TARGET_REACHED")

    def is_terminal(self) -> bool:
        """Czy status jest końcowy (terminalny)."""
        return self.lifecycle_status in ("INVALIDATED", "EXPIRED", "CANCELLED", "CLOSED")

    def can_be_activated(self) -> bool:
        """Czy sygnał może zostać aktywowany (z CANDIDATE -> ACTIVE)."""
        return self.lifecycle_status == "CANDIDATE" and self.direction in ("LONG", "SHORT")

    def to_dict(self) -> dict:
        return self.model_dump(mode="json")

    @classmethod
    def from_dict(cls, data: dict) -> "Signal":
        return cls.model_validate(data)


class PriceEvent:
    """Wykryte zdarzenie cenowe dla sygnału na jednej świecy."""

    def __init__(
        self,
        signal_id: str,
        event_type: str,  # 'entry_reached', 'stop_loss_reached', 'take_profit_reached', 'ambiguous'
        price: float,
        candle_timestamp: datetime,
        direction: str,
        reason: Optional[str] = None,
        levels_hit: Optional[List[float]] = None,
        extra: Optional[Dict[str, Any]] = None,
    ):
        self.signal_id = signal_id
        self.event_type = event_type
        self.price = price
        self.candle_timestamp = candle_timestamp
        self.direction = direction
        self.reason = reason
        self.levels_hit = levels_hit or []
        self.extra = extra or {}
        self.ambiguous = event_type == "ambiguous"

    def to_dict(self) -> dict:
        return {
            "signal_id": self.signal_id,
            "event_type": self.event_type,
            "price": self.price,
            "candle_timestamp": self.candle_timestamp.isoformat(),
            "direction": self.direction,
            "reason": self.reason,
            "levels_hit": self.levels_hit,
            "ambiguous": self.ambiguous,
            "extra": self.extra,
        }


