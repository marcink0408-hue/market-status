"""Obliczenia ryzyka i informacje o lotach dla frontendu.

NIE liczy kapitału użytkownika — kapitał zostaje w przeglądarce (localStorage).
"""

from __future__ import annotations

from typing import Optional


def sl_distance_price(entry: float, stop: float) -> float:
    """Odległość SL w jednostkach ceny (absolutna)."""
    return abs(entry - stop)


def point_value_per_lot(contract_size: Optional[float]) -> Optional[float]:
    """Wartość 1 punktu ceny na 1 lot = contract_size (dla instrumentów nie-FX).
    Dla FX 계약_size to zazwyczaj 100000 jednostek waluty bazowej.
    Zwraca None gdy contract_size nieznany."""
    if contract_size is None:
        return None
    return float(contract_size)


def lot_info(spec: dict, fx_to_pln: Optional[float] = None) -> dict:
    """Buduje słownik lot_info dla frontendu z danych spec instrumentu."""
    return {
        "contract_size": spec.get("contract_size"),
        "quote_ccy": spec.get("quote_ccy"),
        "min_lot": spec.get("min_lot"),
        "lot_step": spec.get("lot_step"),
        "verified": spec.get("verified", False),
        "fx_to_pln": fx_to_pln,
    }


def fx_rate_to_pln(quote_ccy: Optional[str], fx_rates: dict) -> Optional[float]:
    """Zwraca kurs waluty kwotowanej na PLN lub 1.0 dla PLN, lub None gdy nieznany."""
    if quote_ccy is None:
        return None
    if quote_ccy == "PLN":
        return 1.0
    key = f"{quote_ccy}PLN=X"
    if key in fx_rates:
        return fx_rates[key]
    # Dla JPY: kurs JPYPLN -> PLN za 1 JPY
    return None