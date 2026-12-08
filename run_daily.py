"""Skrypt dziennego skanowania: python run_daily.py [--symbol X]

Generuje:
- output/state.json — kontrakt stanu (wygenerowane przez pipeline)
- output/chart/<XTB_SYMBOL>.json — ostatnie 300 świec dla wykresu (time,o,h,l,c, ema20, ema50, donchian_upper, donchian_lower; bez linii wejścia/SL/TP)
- history/signals.json — historia sygnałów (idempotentnie, przechodzi między komputerami)

Kod wyjścia:
- 0 gdy conajmniej jeden instrument ma dane gotowe (status != DATA_ERROR)
- 1 gdy WSZYSTKIE instrumenty mają DATA_ERROR
Błąd jednego instrumentu lub wykresu nie przerywa reszty.
"""

from __future__ import annotations

import warnings
warnings.filterwarnings("ignore", message=r".*inplace.*")
warnings.filterwarnings("ignore", module=r"yfinance.*")

import argparse
import json
import os
import sys
import warnings
from datetime import datetime, timezone

from core.pipeline import run
from core.state import update_state, update_history, HISTORY_FILE
from core.config import INSTRUMENTS
from core import indicators
from core.strategy_registry import REGISTRY, get as registry_get
import json as _json

# Wycisz ostrzezenia yfinance/pandas (FutureWarning, Pandas4Warning) na calym skanie.
warnings.filterwarnings("ignore", category=FutureWarning)
warnings.filterwarnings("ignore", category=UserWarning, module="yfinance")

CHART_DIR = os.path.join("output", "chart")
STATE_FILE = os.path.join("output", "state.json")

ROOT = os.path.dirname(os.path.abspath(__file__))


def _write_json(path: str, data: dict) -> None:
    """Atomowy zapis JSON: utf-8, ensure_ascii=False, zapis do .tmp poi replace."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False, default=str)
    os.replace(tmp, path)


def _build_chart(symbol: str, df, decimals: int) -> dict | None:
    """Buduje dane wykresu z RAMKI Z WSKĄZNIKAMI (pobrane raz przez pipeline).

    Ostatnie 500 świec + sma50/sma200 (na pełnej historii), crosses i pivots.
    Nie pobiera danych ponownie. Zachowuje zgodność wsteczną (stare pola
    candle'ów pozostają).
    """
    try:
        if df is None or df.empty:
            return None
        return indicators.build_chart_payload(df, symbol, INSTRUMENTS[symbol]["xtb_symbol"], decimals)
    except Exception:  # noqa: BLE001
        # Blad wykresu jednego symbolu nie przerywa reszty.
        return None


def _format_signal_line(sig: dict | None) -> str:
    if sig is None:
        return "-"
    direction = sig.get("direction", "-")
    entry = sig.get("entry")
    stop = sig.get("stop")
    target = sig.get("target")
    e = f"{entry:.4f}" if isinstance(entry, (int, float)) else "-"
    s = f"{stop:.4f}" if isinstance(stop, (int, float)) else "-"
    t = f"{target:.4f}" if isinstance(target, (int, float)) else "-"
    return f"{direction} {e}/{s}/{t}"


def _fmt_col(value: float | None) -> str:
    """Wartość kolumny tabeli: liczba sformatowana lub '-' brak danych."""
    return f"{value:.4f}" if isinstance(value, (int, float)) else "-"


def main() -> int:
    parser = argparse.ArgumentParser(description="Skaner EOD D1 — dzienne generowanie danych")
    parser.add_argument("--symbol", type=str, default=None, help="Tylko jeden symbol (opcjonalnie)")
    args = parser.parse_args()

    symbols = [args.symbol] if args.symbol else None

    # Uruchom pipeline (pobiera dane raz na instrument, liczy wskaźniki i setupy).
    result = run(symbols=symbols)
    instruments = result.get("instruments", [])
    dataframes = result.get("dataframes", {})

    # Data ostatniej świecy i kursy FX do state.json (wiek danych dla frontendu).
    last_bar_dates = []
    for sym, df in dataframes.items():
        if df is not None and not df.empty:
            last_bar_dates.append(df.index[-1])
    last_bar_date = max(last_bar_dates).date().isoformat() if last_bar_dates else None
    fx_rates = {}  # bez sieci w cronie; frontendu brakujące kursy obsługuje (brak ryzyka w PLN)

    # Strategie per instrument: zgodność %, status z mapy, najlepsza.
    try:
        with open(os.path.join(ROOT, "core", "strategy_map.json"), "r", encoding="utf-8") as f:
            strategy_map = _json.load(f)
    except (OSError, _json.JSONDecodeError):
        strategy_map = {}

    def _status_for(symbol: str, strat_id: str) -> str:
        live = strategy_map.get(symbol, {}).get("live", [])
        for x in live:
            if x.get("strategy") == strat_id:
                return x.get("status", "OBSERWACJA")
        return "OBSERWACJA"

    for instr in instruments:
        sym = instr["symbol"]
        df = dataframes.get(sym)
        strat_list = []
        if df is not None and not df.empty:
            for strat_id, strat in REGISTRY.items():
                res = strat.evaluate(df, {})
                pct = float(res.get("zgodnosc_pct", 0.0) or 0.0)
                strat_list.append({
                    "id": strat_id,
                    "nazwa": strat.name,
                    "status": _status_for(sym, strat_id),
                    "zgodnosc_pct": pct,
                    "brakuje": res.get("brakuje"),
                    "gotowa": bool(pct == 100.0),
                })
        # Najlepsza: najwyższa zgodność; remis: KANDYDAT przed OBSERWACJA.
        rank_status = {"KANDYDAT": 0, "OBSERWACJA": 1}
        strat_list.sort(key=lambda s: (-s["zgodnosc_pct"], rank_status.get(s["status"], 9)))
        instr["strategies"] = strat_list
        instr["najlepsza"] = strat_list[0]["id"] if strat_list else None

    # Zapisz state.json (atomowo, utf-8, ensure_ascii=False).
    state = update_state({}, instruments, last_bar_date=last_bar_date, fx_rates=fx_rates)
    # Jedno źródło prawdy dla listy okazji (baner frontendu + Telegram).
    try:
        sys.path.insert(0, os.path.join(ROOT, "scripts"))
        from telegram_message import build_opportunities
        state["opportunities"] = build_opportunities(state.get("instruments", []))
    except Exception:  # noqa: BLE001
        state["opportunities"] = []
    _write_json(STATE_FILE, state)

    # Zbuduj i zapisz charty z ramki z wskaźnikami (bez ponownego pobierania).
    # Plik nazwany symbolem XTB (np. US500.json) — spójne z demo i z frontendem.
    for instr in instruments:
        sym = instr["symbol"]
        cfg = INSTRUMENTS.get(sym)
        if cfg is None:
            continue
        chart = _build_chart(sym, dataframes.get(sym), cfg["decimals"])
        if chart is not None:
            chart_path = os.path.join(CHART_DIR, f"{cfg['xtb_symbol']}.json")
            _write_json(chart_path, chart)

    # Historia sygnałów (idempotentna) w history/signals.json.
    history = {}
    if os.path.exists(HISTORY_FILE):
        try:
            with open(HISTORY_FILE, "r", encoding="utf-8") as f:
                history = json.load(f)
        except (json.JSONDecodeError, OSError):
            history = {}
    update_history(history, instruments, df_by_symbol=dataframes)

    # Tabela w konsoli: symbol | status | cena | reżim | setup/kierunek | entry | SL | TP | powód lub błąd
    print("\n=== SKANER EOD D1 — wynik ===")
    print(f"{'symbol':<8} | {'status':<11} | {'cena':>8} | {'regim':<6} | {'setup/kierunek':<14} | {'entry':>8} | {'SL':>8} | {'TP':>8} | {'ważny do':>10} | powod / blad")
    print("-" * 120)
    all_data_error = True
    for instr in instruments:
        sym = instr["symbol"]
        status = instr.get("status", "DATA_ERROR")
        price = instr.get("price")
        regime = instr.get("regime", "-")
        signal = instr.get("signal")
        lot_info = instr.get("lot_info") or {}
        p = f"{price:.4f}" if isinstance(price, (int, float)) else "-"
        sig_line = _format_signal_line(signal)
        reason = instr.get("error") or instr.get("watch_text") or instr.get("reason") or "-"
        if len(reason) > 38:
            reason = reason[:35] + "..."
        li_status = lot_info.get("status")
        if li_status == "UNVERIFIED_NO_LOTS":
            reason = reason + " | loty: UNVERIFIED"
        e = _fmt_col(signal.get("entry")) if signal else "-"
        s = _fmt_col(signal.get("stop")) if signal else "-"
        t = _fmt_col(signal.get("target")) if signal else "-"
        v = signal.get("valid_until", "")[:10] if signal else "-"
        print(f"{sym:<8} | {status:<11} | {p:>8} | {regime:<6} | {sig_line:<14} | {e:>8} | {s:>8} | {t:>8} | {v:>10} | {reason}")
        if status != "DATA_ERROR":
            all_data_error = False

    # Entry / SL / TP z signalu (dodatkowa kolumna gdy jest sygnał)
    print("\nSzczegóły sygnałów (entry / SL / TP):")
    for instr in instruments:
        signal = instr.get("signal")
        if signal is None:
            continue
        print(f"  {instr['symbol']:<8} {signal.get('type'):<10} {signal.get('direction'):<5} "
              f"entry={signal.get('entry')} stop={signal.get('stop')} target={signal.get('target')} "
              f"RR={signal.get('rr')} valid_until={signal.get('valid_until')} -> {signal.get('reason')}")

    print(f"\nHistoria sygnałów: {HISTORY_FILE}")
    if all_data_error and instruments:
        print("BLAD: wszystkie instrumenty maja DATA_ERROR.")
        return 1
    print("Zakonczono pomyslnie.")
    return 0


if __name__ == "__main__":
    sys.exit(main())