"""Rejestr instrumentów — centralny katalog instrumentów obsługiwanych przez system.

Źródło prawdy dla symboli, tickrów Yahoo, symboli XTB, grup i specyfikacji.
Wszystkie pozostałe warstwy korzystają z tego rejestru.
Nie rozrzuca symboli dostawców po kodzie — rejestr jest jedynym źródłem
mapowania identyfikatorów wewnętrznych na symbole zewnętrzne.
"""

from __future__ import annotations

from typing import Optional, Dict, List

from ..contracts import (
    Instrument,
    InstrumentSpec,
    InstrumentClass,
    DataProviderError,
)

# Domyślny zestaw instrumentów (5 instrumentów swing tradera XTB).
# Specyfikacje pochodzą z xStation 2026-12-06 (do weryfikacji przez użytkownika).
DEFAULT_INSTRUMENTS: Dict[str, Instrument] = {
    "us500": Instrument(
        instrument_id="us500",
        display_name="US 500",
        symbol="us500",
        instrument_class=InstrumentClass.INDEX,
        provider_symbol="^GSPC",
        yahoo="^GSPC",
        xtb_symbol="US500",
        group="INDEKSY",
        intervals=["D1", "W1", "MN1"],
        quote_ccy="USD",
        market_tz="America/New_York",
        params={},
        is_active=True,
        decimals=2,
        spec=InstrumentSpec(
            contract_size_text="50 USD za punkt",
            value_per_point=50.0,
            value_per_point_verified=True,
            quote_ccy="USD",
            min_lot=0.005,
            min_lot_verified=True,
            lot_step=0.005,
            lot_step_verified=True,
            pip_size=1.0,
            pip_size_verified=False,
            verified=True,
            source="panel xStation 2026-12-06",
        ),
    ),
    "uk100": Instrument(
        instrument_id="uk100",
        display_name="UK 100",
        symbol="uk100",
        instrument_class=InstrumentClass.INDEX,
        provider_symbol="^FTSE",
        yahoo="^FTSE",
        xtb_symbol="UK100",
        group="INDEKSY",
        intervals=["D1", "W1", "MN1"],
        quote_ccy="GBP",
        market_tz="Europe/London",
        params={},
        is_active=True,
        decimals=2,
        spec=InstrumentSpec(
            contract_size_text="10 GBP za punkt",
            value_per_point=10.0,
            value_per_point_verified=True,
            quote_ccy="GBP",
            min_lot=0.01,
            min_lot_verified=True,
            lot_step=0.01,
            lot_step_verified=False,
            pip_size=1.0,
            pip_size_verified=False,
            verified=True,
            source="panel xStation 2026-12-06",
        ),
    ),
    "eurusd": Instrument(
        instrument_id="eurusd",
        display_name="EUR/USD",
        symbol="eurusd",
        instrument_class=InstrumentClass.FOREX,
        provider_symbol="EURUSD=X",
        yahoo="EURUSD=X",
        xtb_symbol="EURUSD",
        group="USD",
        intervals=["D1", "W1", "MN1"],
        quote_ccy="USD",
        market_tz="UTC",
        params={},
        is_active=True,
        decimals=5,
        spec=InstrumentSpec(
            contract_size_text="100 000 EUR",
            value_per_point=100000.0,
            value_per_point_verified=True,
            quote_ccy="USD",
            min_lot=0.01,
            min_lot_verified=True,
            lot_step=0.01,
            lot_step_verified=False,
            pip_size=0.0001,
            pip_size_verified=False,
            verified=True,
            source="panel xStation 2026-12-06",
        ),
    ),
    "usdjpy": Instrument(
        instrument_id="usdjpy",
        display_name="USD/JPY",
        symbol="usdjpy",
        instrument_class=InstrumentClass.FOREX,
        provider_symbol="USDJPY=X",
        yahoo="USDJPY=X",
        xtb_symbol="USDJPY",
        group="USD",
        intervals=["D1", "W1", "MN1"],
        quote_ccy="JPY",
        market_tz="UTC",
        params={},
        is_active=True,
        decimals=3,
        spec=InstrumentSpec(
            contract_size_text="100 000 USD",
            value_per_point=100000.0,
            value_per_point_verified=True,
            quote_ccy="JPY",
            min_lot=0.01,
            min_lot_verified=True,
            lot_step=0.01,
            lot_step_verified=False,
            pip_size=0.01,
            pip_size_verified=False,
            verified=True,
            source="panel xStation 2026-12-06",
        ),
    ),
    "gold": Instrument(
        instrument_id="gold",
        display_name="Złoto",
        symbol="gold",
        instrument_class=InstrumentClass.COMMODITY,
        provider_symbol="GC=F",
        yahoo="GC=F",
        xtb_symbol="GOLD",
        group="USD",
        intervals=["D1", "W1", "MN1"],
        quote_ccy="USD",
        market_tz="America/New_York",
        params={},
        is_active=True,
        decimals=3,
        spec=InstrumentSpec(
            contract_size_text="100 USD nominalnej wartości",
            value_per_point=100.0,
            value_per_point_verified=True,
            quote_ccy="USD",
            min_lot=0.001,
            min_lot_verified=True,
            lot_step=0.001,
            lot_step_verified=False,
            pip_size=1.0,
            pip_size_verified=False,
            verified=True,
            source="panel xStation 2026-12-06",
        ),
    ),
}


def get_instrument(symbol: str) -> Optional[Instrument]:
    """Zwraca Instrument dla danego symbolu lub None gdy nie istnieje."""
    return DEFAULT_INSTRUMENTS.get(symbol)


def list_instruments() -> list[Instrument]:
    """Zwraca listę wszystkich zarejestrowanych instrumentów w kolejności domyślnej."""
    return list(DEFAULT_INSTRUMENTS.values())


def list_symbols() -> list[str]:
    """Zwraca listę kluczy symboli (np. ['us500', 'uk100', ...])."""
    return list(DEFAULT_INSTRUMENTS.keys())


def instruments_by_group(group: str) -> list[Instrument]:
    """Zwraca instrumenty należące do danej grupy (INDEKSY / USD)."""
    return [inst for inst in DEFAULT_INSTRUMENTS.values() if inst.group == group]


class InstrumentRegistry:
    """Centralny rejestr instrumentów — jedyne źródło mapowania id → symbole zewnętrzne."""

    def __init__(self, instruments: Optional[Dict[str, Instrument]] = None):
        self._by_id: Dict[str, Instrument] = dict(instruments or DEFAULT_INSTRUMENTS)
        self._by_symbol: Dict[str, str] = {
            inst.symbol: inst.instrument_id for inst in self._by_id.values()
        }
        self._by_provider: Dict[str, str] = {
            inst.provider_symbol: inst.instrument_id for inst in self._by_id.values()
        }

    def get(self, instrument_id: str) -> Optional[Instrument]:
        return self._by_id.get(instrument_id)

    def get_by_symbol(self, symbol: str) -> Optional[Instrument]:
        inst_id = self._by_symbol.get(symbol)
        return self._by_id.get(inst_id) if inst_id else None

    def get_by_provider_symbol(self, provider_symbol: str) -> Optional[Instrument]:
        inst_id = self._by_provider.get(provider_symbol)
        return self._by_id.get(inst_id) if inst_id else None

    def require(self, instrument_id: str) -> Instrument:
        inst = self.get(instrument_id)
        if inst is None:
            raise DataProviderError(
                f"Instrument nieznany w rejestrze: {instrument_id}",
                code="INSTRUMENT_NOT_FOUND",
            )
        return inst

    def list_instruments(self) -> List[Instrument]:
        return list(self._by_id.values())

    def list_symbols(self) -> List[str]:
        return list(self._by_symbol.keys())

    def list_active(self) -> List[Instrument]:
        return [inst for inst in self._by_id.values() if inst.is_active]

    def instruments_by_group(self, group: str) -> List[Instrument]:
        return [inst for inst in self._by_id.values() if inst.group == group]

    def instruments_by_class(self, instrument_class: str) -> List[Instrument]:
        return [
            inst for inst in self._by_id.values() if inst.instrument_class == instrument_class
        ]

    def register(self, instrument: Instrument) -> None:
        if instrument.instrument_id in self._by_id:
            raise DataProviderError(
                f"Instrument już zarejestrowany: {instrument.instrument_id}",
                code="INSTRUMENT_DUPLICATE",
            )
        self._by_id[instrument.instrument_id] = instrument
        self._by_symbol[instrument.symbol] = instrument.instrument_id
        self._by_provider[instrument.provider_symbol] = instrument.instrument_id

    def provider_symbol_for(self, instrument_id: str) -> Optional[str]:
        inst = self.get(instrument_id)
        return inst.provider_symbol if inst else None


DEFAULT_REGISTRY = InstrumentRegistry(DEFAULT_INSTRUMENTS)