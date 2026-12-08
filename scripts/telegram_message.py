"""Wysya komunikat okaza na Telegrama (tylko biblioteka standardowa).

Czyta output/state.json i buduje wiadomo po polsku, zwyky tekst (bez parse_mode),
maksymalnie 4000 znak----w. Wysya przez API Telegrama (urllib).

Wywoanie:
  python scripts/telegram_message.py               # wyle wiadomo
  python scripts/telegram_message.py --dry-run     # tylko wypisuje tre (kod 0)

Kody wyjcia:
  0 ------ sukces / tryb --dry-run
  1 ------ brak sekret----w lub bd API Telegrama
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from typing import Optional

STATE_PATH = "output/state.json"
TELEGRAM_API = "https://api.telegram.org/bot{token}/sendMessage"
MAX_CHARS = 4000

# Liczba miejsc po przecinku (regua wsp----lna z frontendem formatPrice(symbol, value)):
# us500, uk100, gold, usdjpy = dokadnie 2 miejsca po przecinku;
# eurusd = 4 miejsca (zaokrglenie EUR/USD do 2 miejsc zniszczyoby poziomy cenowe).
# Przecinek dziesitny, bez separatora tysicy (np. 3798,60).
PRICE_DECIMALS = {
    "us500": 2,
    "uk100": 2,
    "gold": 2,
    "usdjpy": 2,
    "eurusd": 4,
}

# Pene nazwy instrument----w tak jak na kartach frontendu.
DISPLAY_NAMES = {
    "us500": "US500",
    "uk100": "UK100",
    "eurusd": "EUR/USD",
    "usdjpy": "USD/JPY",
    "gold": "GOLD",
}

DIRECTION_PL = {"SHORT": "SPRZEDAJ", "LONG": "KUP"}


def format_price(symbol: str, value: Optional[float]) -> str:
    """Formatuje cen wedug reguy z punktu 1 (2 miejsca dla indeks----w/usdjpy/gold,
    4 dla eurusd, przecinek dziesitny, bez separatora tysicy)."""
    if value is None:
        return "-"
    d = PRICE_DECIMALS.get(str(symbol).lower(), 2)
    rounded = round(float(value), d)
    return f"{rounded:.{d}f}".replace(".", ",")


def valid_until_pl(valid_until: Optional[str]) -> str:
    if not valid_until:
        return "-"
    try:
        dt = datetime.fromisoformat(str(valid_until))
        return dt.strftime("%Y-%m-%d %H:%M")
    except ValueError:
        return str(valid_until)[:16]


def build_opportunities(instruments: list) -> list[dict]:
    """Buduje list okazji ------ jedno r----do prawdy dla banera i Telegrama.

    Regua:
    - tylko instrumenty ze statusem READY i kompletnym order_ticket (entry, sl, tp);
    - kolejno: KANDYDAT przed OBSERWACJA, w obrbie grupy alfabetycznie po symbolu;
    - pola: instrument, kierunek, strategia, evidence_status, entry, sl, tp, wano.
    """
    opps = []
    for instr in instruments or []:
        if instr.get("status") != "READY":
            continue
        ticket = instr.get("order_ticket") or {}
        if ticket.get("entry") is None or ticket.get("sl") is None or ticket.get("tp") is None:
            continue
        signal = instr.get("signal") or {}
        evidence = signal.get("evidence_status") or ""
        rank = 0 if evidence == "KANDYDAT" else (1 if evidence == "OBSERWACJA" else 2)
        opps.append({
            "instrument": instr.get("symbol"),
            "xtb_symbol": instr.get("xtb_symbol") or instr.get("symbol"),
            "group": instr.get("group"),
            "kierunek": signal.get("direction"),
            "strategia": signal.get("type"),
            "evidence_status": evidence,
            "entry": ticket.get("entry"),
            "sl": ticket.get("sl"),
            "tp": ticket.get("tp"),
            "wano": (ticket.get("expiry_date") + " " + (ticket.get("expiry_time") or "")).strip()
                       or (signal.get("valid_until") or "------")[:16],
            "_rank": rank,
        })
    opps.sort(key=lambda o: (o["_rank"], str(o["instrument"]).lower()))
    for o in opps:
        del o["_rank"]
    return opps


def build_message(state: dict) -> str:
    instruments = state.get("instruments", []) or []
    last_bar_date = state.get("last_bar_date") or ""
    generated_at = state.get("generated_at") or ""
    data_date = last_bar_date or (generated_at[:10] if generated_at else "------")

    # Jedno r----do prawdy: opportunities ze state.json, z fallbackem obliczanym z instruments.
    opportunities = state.get("opportunities") or build_opportunities(instruments)
    if not opportunities:
        opportunities = build_opportunities(instruments)

    lines = [f"Rynek XTB ------ dane z {data_date}"]

    for opp in opportunities:
        name = DISPLAY_NAMES.get(
            str(opp.get("instrument")).lower(), str(opp.get("instrument")).upper()
        )
        direction = DIRECTION_PL.get(
            str(opp.get("kierunek")).upper(), str(opp.get("kierunek"))
        )
        evidence = str(opp.get("evidence_status") or "")
        entry = format_price(opp.get("instrument"), opp.get("entry"))
        sl = format_price(opp.get("instrument"), opp.get("sl"))
        tp = format_price(opp.get("instrument"), opp.get("tp"))
        valid = valid_until_pl(opp.get("wano"))
        lines.append(
            f"OKAZJA: {name} {direction} ({evidence}): "
            f"wejcie {entry}, SL {sl}, TP {tp}, wane do {valid}"
        )

    wait_instruments = [
        DISPLAY_NAMES.get(str(i.get("symbol")).lower(), str(i.get("symbol")).upper())
        for i in instruments
        if i.get("status") == "WATCH"
    ]
    if wait_instruments:
        lines.append(
            "Obserwowane (bez potwierdzonej przewagi): " + ", ".join(wait_instruments)
        )

    if not any(o.get("status") == "READY" for o in instruments):
        lines.append("Brak okazji.")

    # Linia "Blisko:" — instrumenty bez sygnału READY, których najlepsza zgodność >= 60%.
    blisko = []
    for i in instruments or []:
        if i.get("status") == "READY":
            continue
        strategies = i.get("strategies") or []
        if not strategies:
            continue
        best = max(strategies, key=lambda s: s.get("zgodnosc_pct", 0) or 0)
        pct = float(best.get("zgodnosc_pct") or 0)
        if pct >= 60.0:
            name = DISPLAY_NAMES.get(str(i.get("symbol")).lower(), str(i.get("symbol")).upper())
            pct_txt = str(int(round(pct))) if abs(pct - round(pct)) < 1e-9 else f"{pct:g}"
            blisko.append(f"{name} {best.get('nazwa')} {pct_txt}%")
    if blisko:
        lines.append("Blisko: " + "; ".join(blisko))

    text = "\n".join(lines)
    if len(text) > MAX_CHARS:
        text = text[: MAX_CHARS - 20] + "\n... (skr----cono)"
    return text


def send_message(token: str, chat_id: str, text: str) -> None:
    url = TELEGRAM_API.format(token=token)
    data = urllib.parse.urlencode({"chat_id": chat_id, "text": text}).encode("utf-8")
    req = urllib.request.Request(url, data=data, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            body = resp.read().decode("utf-8", errors="replace")
            if resp.status >= 400:
                print(f"BD API Telegrama: HTTP {resp.status} {body}")
                sys.exit(1)
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        print(f"BD API Telegrama: HTTP {exc.code} {body}")
        sys.exit(1)
    except Exception as exc:  # noqa: BLE001
        print(f"BD wysyki na Telegrama: {exc}")
        sys.exit(1)


def main() -> int:
    parser = argparse.ArgumentParser(description="Wysya komunikat okaza na Telegrama.")
    parser.add_argument("--state", default=STATE_PATH, help="cieka do output/state.json")
    parser.add_argument("--dry-run", action="store_true", help="Tylko wypisz tre, nie wysyaj")
    args = parser.parse_args()

    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    chat_id = os.environ.get("TELEGRAM_CHAT_ID")

    try:
        with open(args.state, "r", encoding="utf-8") as f:
            state = json.load(f)
    except (OSError, json.JSONDecodeError) as exc:
        print(f"BD odczytu {args.state}: {exc}")
        return 1

    text = build_message(state)

    if args.dry_run:
        print(text)
        return 0

    if not token or not chat_id:
        print(
            "BRAK SEKRET-----W: ustaw TELEGRAM_BOT_TOKEN i TELEGRAM_CHAT_ID w "
            "Settings -> Secrets and variables -> Actions"
        )
        return 1

    send_message(token, chat_id, text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
# (telegram test) wyzwalacz zadania Telegram w daily.yml
