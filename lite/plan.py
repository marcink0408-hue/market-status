#!/usr/bin/env python3
# lite/plan.py
# pylint: disable=import-error
"""Plan warunkowy (krok 3) dla lekkiego silnika trendu.

Dla kazdego symbolu z direction LONG lub SHORT buduje plan wejsciowy
(ODBIECIE lub WYBICIE) lub zwraca plan=None ze statusem KIERUNEK i powodu
w polu missing. Dla BRAK zwraca plan=None i status BRAK KIERUNKU.

Silnik nie ocenia swiec 1H — podaje poziomy i warunek; o zamknieciu swiecy
decyduje uzytkownik (lub przyszly alert). Wszystkie obliczenia sa wsteczne
(brak lookahead): strefy pochodza wyłącznie z danych zamknietych.

Zero zaleznosci od analysis/.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pandas as pd  # noqa: E402

from lite.config import (  # noqa: E402
    FX_SYMBOLS,
    JPY_SYMBOLS,
    OUTPUT_DIR_NAME,
    OUTPUT_FILE_NAME,
    PLAN_ATR_PERIOD,
    PLAN_MAX_STOP_ATR,
    PLAN_MAX_TRIGGER_DIST_ATR,
    PLAN_MIN_RR,
    PLAN_SL_BUFFER_ATR,
    SYMBOLS,
)
from lite.run import (  # noqa: E402
    FIXTURES_DIR,
    _default_snapshot_dir,
    _round_price,
    process_symbol,
    write_json,
)
from lite.trend import BRAK, LONG, SHORT  # noqa: E402

ODBIECIE = "ODBIECIE"
WYBICIE = "WYBICIE"

STATUS_BRAK = "BRAK KIERUNKU"
STATUS_KIERUNEK = "KIERUNEK"
STATUS_GOTOWY = "GOTOWY"

PULLBACK_NOTE = "trend 1D, korekta na 4H – obserwuj"


def _round(symbol: str, price) -> float | None:
    return _round_price(symbol, price)


def _zone_distance(price: float, zone: dict | None) -> float | None:
    """Odleglosc ceny od krawedzi strefy (0 gdy wewnatrz strefy)."""
    if zone is None:
        return None
    low = float(zone["low"])
    high = float(zone["high"])
    if low <= price <= high:
        return 0.0
    if price > high:
        return price - high
    return low - price


def _all_zones(entry: dict) -> list[dict]:
    """Wszystkie dostepne strefy (nearest + other), bez duplikatow po (low,high)."""
    zones: list[dict] = []
    seen = set()
    for z in (
        [entry.get("nearest_support"), entry.get("nearest_resistance")]
        + list(entry.get("other_zones") or [])
    ):
        if z is None:
            continue
        key = (float(z["low"]), float(z["high"]))
        if key in seen:
            continue
        seen.add(key)
        zones.append(z)
    return zones


def _zone_above(zones: list[dict], price: float) -> dict | None:
    """Najblizsza strefa calkowicie powyzej ceny (low > price)."""
    above = [z for z in zones if float(z["low"]) > price]
    if not above:
        return None
    return min(above, key=lambda z: float(z["low"]))


def _zone_below(zones: list[dict], price: float) -> dict | None:
    """Najblizsza strefa calkowicie ponizej ceny (high < price)."""
    below = [z for z in zones if float(z["high"]) < price]
    if not below:
        return None
    return max(below, key=lambda z: float(z["high"]))


def _zone_label(zone: dict | None) -> str:
    if zone is None:
        return "brak strefy"
    return f'{zone.get("tf","?")} t={zone.get("touches","?")}'


def _validate(
    symbol: str,
    atr: float | None,
    direction: str,
    entry: float | None,
    stop: float | None,
    target: float | None,
    trigger: float | None,
    cena: float,
) -> tuple[dict | None, str | None]:
    """Walidacja planu. Zwraca (plan_dict lub None, powod lub None)."""
    if atr is None or atr <= 0:
        return None, "brak ATR(14) 4H"
    if entry is None or stop is None or target is None or trigger is None:
        return None, "brak pelnego zestawu poziomow (entry/stop/target/trigger)"
    if direction == LONG:
        if not (stop < entry < target):
            return None, "strony planu niepoprawne (stop < entry < target)"
    else:
        if not (target < entry < stop):
            return None, "strony planu niepoprawne (target < entry < stop)"
    risk = abs(entry - stop)
    reward = abs(target - entry)
    if risk <= 0 or reward <= 0:
        return None, "ryzyko i nagroda musza byc wieksze od 0"
    rr = reward / risk
    stop_atr = risk / atr
    trigger_dist = abs(cena - trigger) / atr
    if rr < PLAN_MIN_RR:
        return None, f"RR {rr:.2f} < {PLAN_MIN_RR}"
    if stop_atr > PLAN_MAX_STOP_ATR:
        return None, f"dystans stopa {stop_atr:.2f} ATR > {PLAN_MAX_STOP_ATR}"
    if trigger_dist > PLAN_MAX_TRIGGER_DIST_ATR:
        return (
            None,
            f"trigger dalej niz {PLAN_MAX_TRIGGER_DIST_ATR} ATR od ceny",
        )
    if direction == LONG:
        side_txt = "powyzej"
        arrow = "-> LONG"
    else:
        side_txt = "ponizej"
        arrow = "-> SHORT"
    trig = _round(symbol, trigger)
    sl = _round(symbol, stop)
    tp = _round(symbol, target)
    entry_r = _round(symbol, entry)
    rr_txt = round(rr, 1)
    condition_text = (
        f"Jesli swieca 1H zamknie sie {side_txt} {trig} {arrow}, "
        f"SL {sl}, TP {tp}, RR {rr_txt}"
    )
    plan = {
        "entry": entry_r,
        "stop": sl,
        "target": tp,
        "trigger_level": trig,
        "rr": round(rr, 2),
        "stop_atr": round(stop_atr, 2),
        "invalidation": sl,
        "condition_text": condition_text,
    }
    return plan, None




def _try_odbicie(
    symbol: str,
    cena: float,
    atr: float | None,
    direction: str,
    zones: list[dict],
) -> tuple[dict | None, dict | None, str | None]:
    """Probuj zbudowac plan ODBICIE. Zwraca (plan, zone_used, missing)."""
    if direction == LONG:
        zone = None
        for z in zones:
            if float(z["high"]) <= cena + 1e-9 and float(z["low"]) <= cena:
                zone = z
                break
        if zone is None:
            zone = _zone_below(zones, cena)
        if zone is None:
            return None, None, "brak strefy wsparcia do odbicia"
        dist = _zone_distance(cena, zone)
        if dist is None or dist > 0.5 * atr:
            lo = _round(symbol, float(zone["low"]))
            hi = _round(symbol, float(zone["high"]))
            return (
                None,
                None,
                f"cena daleko od strefy wsparcia, czekaj na zbliżenie do {lo}-{hi}",
            )
        trigger = float(zone["high"])
        stop = float(zone["low"]) - PLAN_SL_BUFFER_ATR * atr
        target_zone = _zone_above(zones, trigger)
        if target_zone is None:
            return None, None, "brak strefy oporu jako celu"
        target = float(target_zone["low"])
        entry = trigger
        plan, missing = _validate(
            symbol, atr, direction, entry, stop, target, trigger, cena
        )
        if plan is None:
            return None, None, missing
        plan["type"] = ODBIECIE
        plan["direction"] = direction
        plan["zone_used"] = f"SUPPORT {_zone_label(zone)}"
        return plan, zone, None
    else:  # SHORT
        zone = None
        for z in zones:
            if float(z["low"]) >= cena - 1e-9 and float(z["high"]) >= cena:
                zone = z
                break
        if zone is None:
            zone = _zone_above(zones, cena)
        if zone is None:
            return None, None, "brak strefy oporu do odbicia"
        dist = _zone_distance(cena, zone)
        if dist is None or dist > 0.5 * atr:
            lo = _round(symbol, float(zone["low"]))
            hi = _round(symbol, float(zone["high"]))
            return (
                None,
                None,
                f"cena daleko od strefy oporu, czekaj na zbliżenie do {lo}-{hi}",
            )
        trigger = float(zone["low"])
        stop = float(zone["high"]) + PLAN_SL_BUFFER_ATR * atr
        target_zone = _zone_below(zones, trigger)
        if target_zone is None:
            return None, None, "brak strefy wsparcia jako celu"
        target = float(target_zone["high"])
        entry = trigger
        plan, missing = _validate(
            symbol, atr, direction, entry, stop, target, trigger, cena
        )
        if plan is None:
            return None, None, missing
        plan["type"] = ODBIECIE
        plan["direction"] = direction
        plan["zone_used"] = f"RESISTANCE {_zone_label(zone)}"
        return plan, zone, None


def _try_wybicie(
    symbol: str,
    cena: float,
    atr: float | None,
    direction: str,
    zones: list[dict],
) -> tuple[dict | None, str | None]:
    """Probuj zbudowac plan WYBICIE. Zwraca (plan, missing)."""
    if direction == LONG:
        resistance = _zone_above(zones, cena)
        if resistance is None:
            return None, "brak strefy oporu powyzej ceny"
        dist = (float(resistance["low"]) - cena) / atr if atr else float("inf")
        if dist > PLAN_MAX_TRIGGER_DIST_ATR:
            return None, "trigger dalej niz 1.5 ATR od ceny"
        trigger = float(resistance["high"])
        support = _zone_below(zones, cena)
        if support is None:
            return None, "brak strefy wsparcia ponizej ceny dla stopa"
        stop = float(support["low"]) - PLAN_SL_BUFFER_ATR * atr
        target_zone = _zone_above(zones, float(resistance["high"]))
        if target_zone is None:
            return None, "brak kolejnej strefy oporu jako celu"
        target = float(target_zone["low"])
        entry = trigger
    else:  # SHORT
        support = _zone_below(zones, cena)
        if support is None:
            return None, "brak strefy wsparcia ponizej ceny"
        dist = (cena - float(support["high"])) / atr if atr else float("inf")
        if dist > PLAN_MAX_TRIGGER_DIST_ATR:
            return None, "trigger dalej niz 1.5 ATR od ceny"
        trigger = float(support["low"])
        resistance = _zone_above(zones, cena)
        if resistance is None:
            return None, "brak strefy oporu powyzej ceny dla stopa"
        stop = float(resistance["high"]) + PLAN_SL_BUFFER_ATR * atr
        target_zone = _zone_below(zones, float(support["high"]))
        if target_zone is None:
            return None, "brak kolejnej strefy wsparcia jako celu"
        target = float(target_zone["high"])
        entry = trigger

    plan, missing = _validate(
        symbol, atr, direction, entry, stop, target, trigger, cena
    )
    if plan is None:
        return None, missing
    plan["type"] = WYBICIE
    plan["direction"] = direction
    if direction == LONG:
        plan["zone_used"] = f"RESISTANCE {_zone_label(resistance)}"
    else:
        plan["zone_used"] = f"SUPPORT {_zone_label(support)}"
    return plan, None


def build_plan(entry: dict) -> dict:
    """Buduje plan dla jednego symbolu z entry (wyjscie z lite/run.py).

    Zwraca slownik: {"plan": dict|None, "missing": str|None, "status_v2": str}.
    """
    symbol = entry["symbol"]
    direction = entry.get("direction", BRAK)
    cena = entry.get("cena")
    atr = entry.get("atr_4h")
    pullback = bool(entry.get("pullback", False))

    if direction == BRAK:
        missing = PULLBACK_NOTE if pullback else None
        return {"plan": None, "missing": missing, "status_v2": STATUS_BRAK}

    if cena is None or atr is None or atr <= 0:
        return {
            "plan": None,
            "missing": "brak ceny lub ATR(14) 4H",
            "status_v2": STATUS_KIERUNEK,
        }

    zones = _all_zones(entry)

    # ODBICIE ma pierwszeństwo (gdy oba mozliwe).
    plan, _zone, missing = _try_odbicie(symbol, cena, atr, direction, zones)
    if plan is not None:
        return {
            "plan": plan,
            "missing": None,
            "status_v2": STATUS_GOTOWY,
        }

    # Wersja wyborcze WYBICIE.
    plan2, missing2 = _try_wybicie(symbol, cena, atr, direction, zones)
    if plan2 is not None:
        return {
            "plan": plan2,
            "missing": None,
            "status_v2": STATUS_GOTOWY,
        }

    final_missing = missing2 if missing2 else missing
    return {
        "plan": None,
        "missing": final_missing,
        "status_v2": STATUS_KIERUNEK,
    }



def apply_plans(results: list[dict]) -> list[dict]:
    """Dodaje klucze plan / missing / status_v2 do kazdego entry."""
    for entry in results:
        res = build_plan(entry)
        entry["plan"] = res["plan"]
        entry["missing"] = res["missing"]
        entry["status_v2"] = res["status_v2"]
    return results


def print_table(results: list[dict]) -> None:
    header = (
        f"{'symbol':<7} | {'cena':>10} | {'kierunek':<8} | "
        f"{'status_v2':<15} | {'condition_text / missing'}"
    )
    print(header)
    print("-" * len(header))
    for entry in results:
        cena = entry.get("cena")
        cena_str = str(cena) if cena is not None else "-"
        plan = entry.get("plan") or {}
        condition = plan.get("condition_text") or entry.get("missing") or "-"
        print(
            f"{entry['symbol']:<7} | {cena_str:>10} | "
            f"{entry.get('direction',''):<8} | "
            f"{entry.get('status_v2',''):<15} | {condition}"
        )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Plan warunkowy dla symboli z lite/run.py (offline, snapshot)."
    )
    source = parser.add_mutually_exclusive_group(required=False)
    source.add_argument(
        "--snapshot",
        help="katalog ze snapshotem CSV (domyslnie lite/fixtures/<najnowsza data>)",
    )
    source.add_argument(
        "--live",
        action="store_true",
        help="ladowanie na zywo przez data.fetcher.fetch_ohlc (wymaga sieci)",
    )
    parser.add_argument("--symbol", help="opcjonalnie tylko jeden symbol")
    args = parser.parse_args(argv)

    if args.live:
        snapshot_dir = None
        live = True
    elif args.snapshot:
        snapshot_dir = args.snapshot
        live = False
    else:
        snapshot_dir = _default_snapshot_dir()
        live = False
        if snapshot_dir is None:
            parser.error(
                "nie znaleziono domyslnego katalogu lite/fixtures/<data>; "
                "podaj --snapshot lub --live"
            )

    symbols = [args.symbol] if args.symbol else list(SYMBOLS)
    results = [
        process_symbol(s, snapshot_dir=snapshot_dir, live=live) for s in symbols
    ]
    apply_plans(results)
    out_file = write_json(results)
    print_table(results)

    gotowy = sum(1 for r in results if r.get("status_v2") == STATUS_GOTOWY)
    kierunek = sum(1 for r in results if r.get("status_v2") == STATUS_KIERUNEK)
    brak = sum(1 for r in results if r.get("status_v2") == STATUS_BRAK)
    print(
        f"\nZapisano: {out_file} ({len(results)} symboli)"
        f"\nPodsumowanie: GOTOWY={gotowy}, KIERUNEK={kierunek}, BRAK={brak}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

