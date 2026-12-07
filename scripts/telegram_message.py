"""Wysyła komunikat okazań na Telegrama (tylko biblioteka standardowa).

Czyta output/state.json i buduje wiadomość po polsku, zwykły tekst (bez parse_mode),
maksymalnie 4000 znaków. Wysyła przez API Telegrama (urllib).

Wywołanie:
  python scripts/telegram_message.py               # wyśle wiadomość
  python scripts/telegram_message.py --dry-run     # tylko wypisuje treść (kod 0)

Kody wyjścia:
  0 — sukces / tryb --dry-run
  1 — brak sekretów lub błąd API Telegrama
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

# Liczba miejsc po przecinku według kontekstu "order" (tak jak w frontendzie
# formatPrice(symbol, value, "order")).
DECIMALS_ORDER = {
    "us500": 0,
    "uk100": 0,
    "gold": 0,
    "usdjpy": 2,
    "eurusd": 4,
}

# Pełne nazwy instrumentów tak jak na kartach frontendu.
DISPLAY_NAMES = {
    "us500": "US500",
    "uk100": "UK100",
    "eurusd": "EUR/USD",
    "usdjpy": "USD/JPY",
    "gold": "GOLD",
}

DIRECTION_PL = {"SHORT": "SPRZEDAJ", "LONG": "KUPNO"}


def fmt_price(symbol: str, value: Optional[float]) -> str:
    """Formatuje cenę według reguł kontekstu 'order'."""
    if value is None:
        return "—"
    d = DECIMALS_ORDER.get(str(symbol).lower(), 2)
    rounded = round(float(value), d)
    s = f"{rounded:,.{d}f}"
    s = s.replace(",", "\x01").replace(".", ",").replace("\x01", " ")
    return s


def valid_until_pl(valid_until: Optional[str]) -> str:
    if not valid_until:
        return "—"
    try:
        dt = datetime.fromisoformat(str(valid_until))
        return dt.strftime("%Y-%m-%d %H:%M")
    except ValueError:
        return str(valid_until)[:16]


def build_message(state: dict) -> str:
    instruments = state.get("instruments", []) or []
    last_bar_date = state.get("last_bar_date") or ""
    generated_at = state.get("generated_at") or ""
    data_date = last_bar_date or (generated_at[:10] if generated_at else "—")

    lines = [f"Rynek XTB — dane z {data_date}"]
    ready_present = False

    for instr in instruments:
        signal = instr.get("signal")
        if not signal or instr.get("status") != "READY":
            continue
        ready_present = True
        name = DISPLAY_NAMES.get(
            str(instr.get("symbol")).lower(), str(instr.get("symbol")).upper()
        )
        direction = DIRECTION_PL.get(
            str(signal.get("direction")).upper(), str(signal.get("direction"))
        )
        evidence = str(signal.get("evidence_status") or "")
        entry = fmt_price(instr.get("symbol"), signal.get("entry"))
        sl = fmt_price(instr.get("symbol"), signal.get("stop"))
        tp = fmt_price(instr.get("symbol"), signal.get("target"))
        valid = valid_until_pl(signal.get("valid_until"))
        lines.append(
            f"OKAZJA: {name} {direction} ({evidence}): "
            f"wejście {entry}, SL {sl}, TP {tp}, ważne do {valid}"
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

    if not ready_present:
        lines.append("Brak okazji.")

    text = "\n".join(lines)
    if len(text) > MAX_CHARS:
        text = text[: MAX_CHARS - 20] + "\n... (skrócono)"
    return text


def send_message(token: str, chat_id: str, text: str) -> None:
    url = TELEGRAM_API.format(token=token)
    data = urllib.parse.urlencode({"chat_id": chat_id, "text": text}).encode("utf-8")
    req = urllib.request.Request(url, data=data, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            body = resp.read().decode("utf-8", errors="replace")
            if resp.status >= 400:
                print(f"BŁĄD API Telegrama: HTTP {resp.status} {body}")
                sys.exit(1)
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        print(f"BŁĄD API Telegrama: HTTP {exc.code} {body}")
        sys.exit(1)
    except Exception as exc:  # noqa: BLE001
        print(f"BŁĄD wysyłki na Telegrama: {exc}")
        sys.exit(1)


def main() -> int:
    parser = argparse.ArgumentParser(description="Wysyła komunikat okazań na Telegrama.")
    parser.add_argument("--state", default=STATE_PATH, help="Ścieżka do output/state.json")
    parser.add_argument("--dry-run", action="store_true", help="Tylko wypisz treść, nie wysyłaj")
    args = parser.parse_args()

    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    chat_id = os.environ.get("TELEGRAM_CHAT_ID")

    try:
        with open(args.state, "r", encoding="utf-8") as f:
            state = json.load(f)
    except (OSError, json.JSONDecodeError) as exc:
        print(f"BŁĄD odczytu {args.state}: {exc}")
        return 1

    text = build_message(state)

    if args.dry_run:
        print(text)
        return 0

    if not token or not chat_id:
        print(
            "BRAK SEKRETÓW: ustaw TELEGRAM_BOT_TOKEN i TELEGRAM_CHAT_ID w "
            "Settings -> Secrets and variables -> Actions"
        )
        return 1

    send_message(token, chat_id, text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
