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

# Domyślny zestaw instrumentów (12 instrumentów CFD XTB).
# Kolejność odpowiada liście wymagań. US500 jest domyślnie aktywny (is_default=True).
#
# UWAGA dotycząca symboli Yahoo Finance:
# Symbole CFD XTB nie są identyczne z tickerkami Yahoo Finance. Poniższe mapowanie
# wykorzystuje najbardziej wiarygodne darmowe instrumenty bazowe (proxy) z Yahoo Finance.
# Cena z Yahoo Finance to cena instrumentu bazowego, NIE gwarantowana cena CFD XTB.
# Nie stosuje się płatnych dostawców danych ani integracji z rachunkiem XTB.
#
DEFAULT_INSTRUMENTS: Dict[str, Instrument] = {
    "w20": Instrument(
        instrument_id="w20",
        display_name="W20 CFD",
        symbol="w20",
        instrument_class=InstrumentClass.INDEX,
        provider_symbol="^WIG20",
        yahoo="^WIG20",
        xtb_symbol="W20",
        group="INDEKSY",
        intervals=["D1", "W1", "MN1"],
        quote_ccy="PLN",
        market_tz="Europe/Warsaw",
        params={},
        is_active=True,
        is_default=False,
        decimals=2,
        spec=InstrumentSpec(
            contract_size_text="10 PLN za punkt",
            value_per_point=10.0,
            value_per_point_verified=False,
            quote_ccy="PLN",
            min_lot=0.01,
            min_lot_verified=False,
            lot_step=0.01,
            lot_step_verified=False,
            pip_size=1.0,
            pip_size_verified=False,
            verified=False,
            source="mapowanie Yahoo Finance (proxy: ^WIG20)",
            note="Yahoo ^WIG20 to indeks WIG20 (rakieta). Cena może różnić się od CFD XTB W20.",
        ),
    ),
    "us500": Instrument(
        instrument_id="us500",
        display_name="US500 CFD",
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
        is_default=True,
        decimals=2,
        spec=InstrumentSpec(
            contract_size_text="50 USD za punkt",
            value_per_point=50.0,
            value_per_point_verified=False,
            quote_ccy="USD",
            min_lot=0.005,
            min_lot_verified=False,
            lot_step=0.005,
            lot_step_verified=False,
            pip_size=1.0,
            pip_size_verified=False,
            verified=False,
            source="mapowanie Yahoo Finance (proxy: ^GSPC)",
            note="Yahoo ^GSPC to S&P 500. Cena może różnić się od CFD XTB US500.",
        ),
    ),
    "gold": Instrument(
        instrument_id="gold",
        display_name="GOLD CFD",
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
        is_default=False,
        decimals=3,
        spec=InstrumentSpec(
            contract_size_text="100 USD nominalnej wartości",
            value_per_point=100.0,
            value_per_point_verified=False,
            quote_ccy="USD",
            min_lot=0.001,
            min_lot_verified=False,
            lot_step=0.001,
            lot_step_verified=False,
            pip_size=1.0,
            pip_size_verified=False,
            verified=False,
            source="mapowanie Yahoo Finance (proxy: GC=F)",
            note="Yahoo GC=F to kontrakt terminowy na złoto (COMEX). Cena może różnić się od CFD XTB GOLD.",
        ),
    ),
    "europln": Instrument(
        instrument_id="europln",
        display_name="EURPLN CFD",
        symbol="europln",
        instrument_class=InstrumentClass.FOREX,
        provider_symbol="EURPLN=X",
        yahoo="EURPLN=X",
        xtb_symbol="EURPLN",
        group="USD",
        intervals=["D1", "W1", "MN1"],
        quote_ccy="PLN",
        market_tz="UTC",
        params={},
        is_active=True,
        is_default=False,
        decimals=5,
        spec=InstrumentSpec(
            contract_size_text="100 000 EUR",
            value_per_point=100000.0,
            value_per_point_verified=False,
            quote_ccy="PLN",
            min_lot=0.01,
            min_lot_verified=False,
            lot_step=0.01,
            lot_step_verified=False,
            pip_size=0.0001,
            pip_size_verified=False,
            verified=False,
            source="mapowanie Yahoo Finance (proxy: EURPLN=X)",
            note="Yahoo EURPLN=X to para EUR/PLN. Cena może różnić się od CFD XTB EURPLN.",
        ),
    ),
    "silver": Instrument(
        instrument_id="silver",
        display_name="SILVER CFD",
        symbol="silver",
        instrument_class=InstrumentClass.COMMODITY,
        provider_symbol="SI=F",
        yahoo="SI=F",
        xtb_symbol="SILVER",
        group="USD",
        intervals=["D1", "W1", "MN1"],
        quote_ccy="USD",
        market_tz="America/New_York",
        params={},
        is_active=True,
        is_default=False,
        decimals=4,
        spec=InstrumentSpec(
            contract_size_text="5 000 USD nominalnej wartości",
            value_per_point=5000.0,
            value_per_point_verified=False,
            quote_ccy="USD",
            min_lot=0.001,
            min_lot_verified=False,
            lot_step=0.001,
            lot_step_verified=False,
            pip_size=0.01,
            pip_size_verified=False,
            verified=False,
            source="mapowanie Yahoo Finance (proxy: SI=F)",
            note="Yahoo SI=F to kontrakt terminowy na srebro (COMEX). Cena może różnić się od CFD XTB SILVER.",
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
        is_default=False,
        decimals=5,
        spec=InstrumentSpec(
            contract_size_text="100 000 EUR",
            value_per_point=100000.0,
            value_per_point_verified=False,
            quote_ccy="USD",
            min_lot=0.01,
            min_lot_verified=False,
            lot_step=0.01,
            lot_step_verified=False,
            pip_size=0.0001,
            pip_size_verified=False,
            verified=False,
            source="mapowanie Yahoo Finance (proxy: EURUSD=X)",
            note="Yahoo EURUSD=X to para EUR/USD. Cena może różnić się od CFD XTB EURUSD.",
        ),
    ),
    "usdpln": Instrument(
        instrument_id="usdpln",
        display_name="USDPLN CFD",
        symbol="usdpln",
        instrument_class=InstrumentClass.FOREX,
        provider_symbol="USDPLN=X",
        yahoo="USDPLN=X",
        xtb_symbol="USDPLN",
        group="USD",
        intervals=["D1", "W1", "MN1"],
        quote_ccy="PLN",
        market_tz="UTC",
        params={},
        is_active=True,
        is_default=False,
        decimals=5,
        spec=InstrumentSpec(
            contract_size_text="100 000 USD",
            value_per_point=100000.0,
            value_per_point_verified=False,
            quote_ccy="PLN",
            min_lot=0.01,
            min_lot_verified=False,
            lot_step=0.01,
            lot_step_verified=False,
            pip_size=0.0001,
            pip_size_verified=False,
            verified=False,
            source="mapowanie Yahoo Finance (proxy: USDPLN=X)",
            note="Yahoo USDPLN=X to para USD/PLN. Cena może różnić się od CFD XTB USDPLN.",
        ),
    ),
    "usdjpy": Instrument(
        instrument_id="usdjpy",
        display_name="USDJPY CFD",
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
        is_default=False,
        decimals=3,
        spec=InstrumentSpec(
            contract_size_text="100 000 USD",
            value_per_point=100000.0,
            value_per_point_verified=False,
            quote_ccy="JPY",
            min_lot=0.01,
            min_lot_verified=False,
            lot_step=0.01,
            lot_step_verified=False,
            pip_size=0.01,
            pip_size_verified=False,
            verified=False,
            source="mapowanie Yahoo Finance (proxy: USDJPY=X)",
            note="Yahoo USDJPY=X to para USD/JPY. Cena może różnić się od CFD XTB USDJPY.",
        ),
    ),

    "copper": Instrument(
        instrument_id="copper",
        display_name="COPPER CFD",
        symbol="copper",
        instrument_class=InstrumentClass.COMMODITY,
        provider_symbol="HG=F",
        yahoo="HG=F",
        xtb_symbol="COPPER",
        group="USD",
        intervals=["D1", "W1", "MN1"],
        quote_ccy="USD",
        market_tz="America/New_York",
        params={},
        is_active=True,
        is_default=False,
        decimals=4,
        spec=InstrumentSpec(
            contract_size_text="25 000 USD nominalnej wartości",
            value_per_point=25000.0,
            value_per_point_verified=False,
            quote_ccy="USD",
            min_lot=0.001,
            min_lot_verified=False,
            lot_step=0.001,
            lot_step_verified=False,
            pip_size=0.01,
            pip_size_verified=False,
            verified=False,
            source="mapowanie Yahoo Finance (proxy: HG=F)",
            note="Yahoo HG=F to kontrakt terminowy na miedź (COMEX). Cena może różnić się od CFD XTB COPPER.",
        ),
    ),
    "eu50": Instrument(
        instrument_id="eu50",
        display_name="EU50 CFD",
        symbol="eu50",
        instrument_class=InstrumentClass.INDEX,
        provider_symbol="^STOXX50E",
        yahoo="^STOXX50E",
        xtb_symbol="EU50",
        group="INDEKSY",
        intervals=["D1", "W1", "MN1"],
        quote_ccy="EUR",
        market_tz="Europe/Paris",
        params={},
        is_active=True,
        is_default=False,
        decimals=2,
        spec=InstrumentSpec(
            contract_size_text="10 EUR za punkt",
            value_per_point=10.0,
            value_per_point_verified=False,
            quote_ccy="EUR",
            min_lot=0.01,
            min_lot_verified=False,
            lot_step=0.01,
            lot_step_verified=False,
            pip_size=1.0,
            pip_size_verified=False,
            verified=False,
            source="mapowanie Yahoo Finance (proxy: ^STOXX50E)",
            note="Yahoo ^STOXX50E to indeks Euro Stoxx 50. Cena może różnić się od CFD XTB EU50.",
        ),
    ),
    "uk100": Instrument(
        instrument_id="uk100",
        display_name="UK100 CFD",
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
        is_default=False,
        decimals=2,
        spec=InstrumentSpec(
            contract_size_text="10 GBP za punkt",
            value_per_point=10.0,
            value_per_point_verified=False,
            quote_ccy="GBP",
            min_lot=0.01,
            min_lot_verified=False,
            lot_step=0.01,
            lot_step_verified=False,
            pip_size=1.0,
            pip_size_verified=False,
            verified=False,
            source="mapowanie Yahoo Finance (proxy: ^FTSE)",
            note="Yahoo ^FTSE to indeks FTSE 100. Cena może różnić się od CFD XTB UK100.",
        ),
    ),
    "bitcoin": Instrument(
        instrument_id="bitcoin",
        display_name="BITCOIN CFD",
        symbol="bitcoin",
        instrument_class=InstrumentClass.CRYPTO,
        provider_symbol="BTC-USD",
        yahoo="BTC-USD",
        xtb_symbol="BITCOIN",
        group="USD",
        intervals=["D1", "W1", "MN1"],
        quote_ccy="USD",
        market_tz="UTC",
        params={},
        is_active=True,
        is_default=False,
        decimals=2,
        spec=InstrumentSpec(
            contract_size_text="1 BTC",
            value_per_point=1.0,
            value_per_point_verified=False,
            quote_ccy="USD",
            min_lot=0.001,
            min_lot_verified=False,
            lot_step=0.001,
            lot_step_verified=False,
            pip_size=1.0,
            pip_size_verified=False,
            verified=False,
            source="mapowanie Yahoo Finance (proxy: BTC-USD)",
            note="Yahoo BTC-USD to Bitcoin w USD. Cena może różnić się od CFD XTB BITCOIN.",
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