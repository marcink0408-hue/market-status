"""Potok analizy: dla każdego instrumentu data_loader -> indicators -> setups -> risk -> correlation.

Błąd jednego instrumentu nie zatrzymuje reszty (status DATA_ERROR z powodem).
Dane niespełniające MIN_BARS lub MAX_DATA_AGE_DAYS -> DATA_ERROR.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Optional

import pandas as pd

from .config import (
    DONCHIAN,
    FX_PAIRS_FOR_CONVERSION,
    GROUPS,
    INSTRUMENTS,
    MIN_BARS,
    MAX_DATA_AGE_DAYS,
    RR,
    TIME_EXIT_BARS,
    VALID_BARS,
)
from . import data_loader
from . import indicators
from . import setups
from . import risk as risk_mod
from . import correlation as corr_mod
from . import live_strategies as live_mod
import json
import os

ROOT = os.path.dirname(os.path.dirname(__file__))
STRATEGY_MAP_PATH = os.path.join(ROOT, "core", "strategy_map.json")


def _load_strategy_map() -> dict:
    """Wczytuje core/strategy_map.json. Zwraca {} gdy plik nieczytelny/brak klucza live."""
    try:
        with open(STRATEGY_MAP_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, json.JSONDecodeError):
        return {}


def _live_strategies_for_symbol(strategy_map: dict, symbol: str) -> list[dict]:
    """Zwraca listę strategii live dla symbolu z mapy.

    Gdy klucz 'live' brakuje lub plik jest nieczytelny -> fallback:
    [{"strategy": "legacy_setups", "status": "OBSERWACJA"}] dla każdego instrumentu.
    """
    live = strategy_map.get(symbol, {}).get("live")
    if not live:
        return [{"strategy": "legacy_setups", "status": "OBSERWACJA"}]
    return live


@dataclass
class InstrumentResult:
    symbol: str
    xtb_symbol: str
    group: str
    price: Optional[float] = None
    atr: Optional[float] = None
    atr_pct: Optional[float] = None
    regime: str = "RANGE"
    status: str = "DATA_ERROR"  # READY | WATCH | NO_SETUP | DATA_ERROR
    signal: Optional[dict] = None
    correlation_warning: Optional[list[str]] = None
    watch_text: Optional[str] = None
    reason: Optional[str] = None
    lot_info: Optional[dict] = None
    error: Optional[str] = None
    strategy: Optional[str] = None
    evidence_status: Optional[str] = None
    ichi_state: Optional[str] = None
    ichi_direction: Optional[str] = None
    ichi_watch_text: Optional[str] = None
    ichi: Optional[dict] = None


def run(symbols: Optional[list[str]] = None, fx_rates: Optional[dict] = None) -> dict:
    """Uruchamia potok dla listy symboli (domyślnie wszystkie z INSTRUMENTS).

    Zwraca słownik z wynikami per instrument oraz metadane.
    """
    if symbols is None:
        symbols = list(INSTRUMENTS.keys())

    if fx_rates is None:
        fx_rates = {}

    strategy_map = _load_strategy_map()

    group_lookup = corr_mod.build_group_lookup()
    group_signal_symbols: dict[str, list[str]] = {
        group_name: [] for group_name in GROUPS
    }

    results: list[InstrumentResult] = []
    dataframes: dict[str, pd.DataFrame] = {}

    for symbol in symbols:
        cfg = INSTRUMENTS[symbol]
        result = InstrumentResult(
            symbol=symbol,
            xtb_symbol=cfg["xtb_symbol"],
            group=cfg["group"],
        )

        try:
            # 1. data_loader (jedno pobranie na instrument)
            df, err = data_loader.fetch_d1(cfg["yahoo"])
            if err is not None or df is None:
                result.status = "DATA_ERROR"
                result.error = err or f"Brak danych dla {symbol}"
                results.append(result)
                continue

            # Sprawdź MIN_BARS i aktualność (już w data_loader, ale potwierdzamy)
            if len(df) < MIN_BARS:
                result.status = "DATA_ERROR"
                result.error = f"Za mało swieczek ({len(df)} < {MIN_BARS})"
                results.append(result)
                continue

            # 2. indicators
            df = indicators.add_indicators(df)
            dataframes[symbol] = df

            # Ostatnia zamknięta świeca
            i = len(df) - 1
            last_close = float(df["close"].iloc[i])
            last_atr = float(df["atr14"].iloc[i])
            result.price = round(last_close, 4)
            result.atr = round(last_atr, 4) if last_atr == last_atr else None  # NaN check
            if result.atr is not None and last_close > 0:
                result.atr_pct = round(last_atr / last_close * 100.0, 2)

            result.regime = setups._regime(df, i)

            # 3. live strategies (na ostatniej zamkniętej świecy).
            # ICHI_ST zawsze przetwarzany (zapisuje result.ichi), nawet gdy inna strategia
            # już zwróciła sygnał — ichi jest niezależny od głównego sygnału.
            live_strategies = _live_strategies_for_symbol(strategy_map, symbol)
            sig = None
            used_strategy = None
            used_status = None
            ichi_processed = False
            for ls in live_strategies:
                strategy_name = ls.get("strategy", "legacy_setups")
                evidence_status = ls.get("status", "OBSERWACJA")
                candidate = live_mod.detect_live(strategy_name, df, cfg)
                if candidate is None:
                    continue
                # ICHI_ST: zawsze zapisuj obiekt ichi, nie przerywaj pętli na samym ichi.
                if strategy_name == "ICHI_ST" and isinstance(candidate, dict):
                    result.ichi = candidate.get("ichi")
                    if candidate.get("ichi", {}).get("watch_text"):
                        result.watch_text = candidate.get("ichi", {}).get("watch_text")
                    ichi_processed = True
                    if candidate.get("signal") is not None and sig is None:
                        sig = candidate["signal"]
                        used_strategy = strategy_name
                        used_status = evidence_status
                    continue
                # Inne strategie: pierwszy sygnał wygrywa.
                if sig is None:
                    sig = candidate
                    used_strategy = strategy_name
                    used_status = evidence_status
                if sig is not None and ichi_processed:
                    break

            # Zawsze ustaw strategy/evidence_status z mapy (nawet bez sygnału)
            if live_strategies:
                result.strategy = live_strategies[0].get("strategy", "legacy_setups")
                result.evidence_status = live_strategies[0].get("status", "OBSERWACJA")

            # ICHI_ST w stanie obserwacji (WATCH/WARN_1/WARN_2) bez ENTRY -> status WATCH.
            if result.ichi_state in ("WATCH", "WARN_1", "WARN_2") and result.status != "READY":
                result.status = "WATCH"

            if sig is not None:
                result.status = "READY"
                # Dodaj pola strategii i statusu dowodowego
                sig["strategy"] = used_strategy
                sig["evidence_status"] = used_status
                # Parametry cyklu życia
                if used_strategy == "legacy_setups":
                    sig["valid_bars"] = VALID_BARS
                    sig["time_exit_bars"] = TIME_EXIT_BARS
                    sig["rr"] = RR
                else:
                    # Dla S3 i innych strategii niestandardowych wartości z detect_live
                    sig.setdefault("valid_bars", 1)
                    sig.setdefault("time_exit_bars", TIME_EXIT_BARS)
                # Konwersja datetime na string dla JSON
                if sig.get("valid_until") is not None:
                    sig["valid_until"] = sig["valid_until"].isoformat()
                if sig.get("signal_bar_date") is not None:
                    sig["signal_bar_date"] = sig["signal_bar_date"].isoformat()
                result.signal = sig
                group_signal_symbols[result.group].append(symbol)
            else:
                watch = setups.watch_status(df, i)
                result.status = watch.status
                if not result.watch_text:
                    result.watch_text = watch.text
                result.reason = watch.text

            # 4. risk / lot_info
            spec = cfg["spec"]
            quote_ccy = spec.get("quote_ccy")
            fx_to_account = risk_mod.fx_rate_to_account(quote_ccy, fx_rates)
            result.lot_info = risk_mod.lot_info(spec, fx_to_account=fx_to_account)

        except Exception as exc:  # noqa: BLE001
            result.status = "DATA_ERROR"
            result.error = f"Wyjątek: {exc}"

        results.append(result)

    # 5. correlation — ustaw ostrzeżenia po zebraniu wszystkich sygnałów
    for result in results:
        if result.status == "READY" and result.signal is not None:
            group_name = result.group
            others_in_group = group_signal_symbols.get(group_name, [])
            result.correlation_warning = corr_mod.correlation_warning(
                symbol=result.symbol,
                group_symbols_with_signal=others_in_group,
            )

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "instruments": [asdict(r) for r in results],
        "dataframes": dataframes,
    }