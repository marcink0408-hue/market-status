"""Obliczenia ryzyka i informacje o lotach dla frontendu i potoku.

NIE liczy kapitału użytkownika — kapitał zostaje w przeglądarce (localStorage)
lub jest podawany przez użytkownika do lots_for_risk(). Nigdy nie trafia do repo.
"""

from __future__ import annotations

import math
from typing import Optional


def sl_distance_price(entry: float, stop: float) -> float:
    """Odległość SL w jednostkach ceny (absolutna)."""
    return abs(entry - stop)


def fx_rate_to_account(quote_ccy: Optional[str], fx_rates: dict) -> Optional[float]:
    """Zwraca kurs waluty kwotowanej na walutę konta (PLN) lub 1.0 dla PLN,
    lub None gdy nieznany. Klucze w fx_rates: USDPLN=X, GBPPLN=X, JPYPLN=X, EURPLN=X."""
    if quote_ccy is None:
        return None
    if quote_ccy == "PLN":
        return 1.0
    key = f"{quote_ccy}PLN=X"
    if key in fx_rates:
        val = fx_rates[key]
        try:
            return float(val)
        except (TypeError, ValueError):
            return None
    return None


def lot_info(spec: dict, fx_to_account: Optional[float] = None) -> dict:
    """Buduje słownik lot_info dla frontendu z danych spec instrumentu.

    Dla instrumentow z value_per_point=None (np. GOLD) status to
    UNVERIFIED_NO_LOTS — nie liczyc lotow.
    """
    value_per_point = spec.get("value_per_point")
    status = "UNVERIFIED_NO_LOTS" if value_per_point is None else "OK"
    return {
        "contract_size_text": spec.get("contract_size_text"),
        "value_per_point": value_per_point,
        "value_per_point_verified": spec.get("value_per_point_verified", False),
        "quote_ccy": spec.get("quote_ccy"),
        "min_lot": spec.get("min_lot"),
        "min_lot_verified": spec.get("min_lot_verified", False),
        "lot_step": spec.get("lot_step"),
        "lot_step_verified": spec.get("lot_step_verified", False),
        "pip_size": spec.get("pip_size"),
        "pip_size_verified": spec.get("pip_size_verified", False),
        "verified": bool(spec.get("verified", False)),
        "source": spec.get("source"),
        "note": spec.get("note"),
        "fx_to_account": fx_to_account,
        "status": status,
    }


def lots_for_risk(
    risk_amount_account: float,
    stop_distance_price: float,
    value_per_point: Optional[float],
    fx_to_account: Optional[float],
    min_lot: float,
    lot_step: float,
) -> tuple[float, str]:
    """Oblicza liczbe lotów dla podanego ryzyka w walucie konta.

    Zasady:
    - value_per_point is None -> 0 lotow, powod UNVERIFIED_NO_LOTS
    - brak kursu FX (fx_to_account None lub <= 0) -> 0 lotow, powod BRAK_KURSU_FX
    - wartosc SL na 1 lot = stop_distance_price * value_per_point * fx_to_account (waluta konta)
    - surowa liczba lotow = risk_amount_account / wartosc SL na 1 lot
    - zaokraglenie W DOL do lot_step (math.floor)
    - jesli wynik < min_lot -> 0 lotow, powod PONIZEJ_MIN_LOT
    - zwraca (loty, powod) gdzie powod = "OK" gdy udalo sie otworzyc pozycje
    """
    if value_per_point is None:
        return 0.0, "UNVERIFIED_NO_LOTS"

    if fx_to_account is None or fx_to_account <= 0:
        return 0.0, "BRAK_KURSU_FX"

    if stop_distance_price <= 0:
        return 0.0, "NIEPOPRAWNY_SL"

    sl_value_per_lot = stop_distance_price * float(value_per_point) * float(fx_to_account)
    if sl_value_per_lot <= 0:
        return 0.0, "NIEPOPRAWNY_SL"

    lots_raw = float(risk_amount_account) / sl_value_per_lot
    if lots_raw <= 0:
        return 0.0, "RYZYKO_ZEROWE"

    # Zaokraglenie W DOL do lot_step
    steps = math.floor(lots_raw / float(lot_step) + 1e-12)
    lots = round(steps * float(lot_step), 10)

    if lots < float(min_lot) - 1e-12:
        return 0.0, "PONIZEJ_MIN_LOT"

    return lots, "OK"
