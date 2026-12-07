"""Buduje i (opcjonalnie) wysyła zwięzły komunikat poranny na Telegrama z output/state.json.

Używa wyłącznie biblioteki standardowej (brak nowych pakietów).
Wysyła tylko gdy ustawione są TELEGRAM_BOT_TOKEN i TELEGRAM_CHAT_ID;
w przeciwnym razie wypisuje treść na stdout i kończy kodem 0.
Maksymalna długość wiadomości: 4000 znaków.
"""
from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request

STATE_FILE = os.path.join("output", "state.json")
MAX_CHARS = 4000

TELEGRAM_API = "https://api.telegram.org/bot{token}/sendMessage"


def _fmt(value):
    if isinstance(value, bool):
        return str(value)
    if isinstance(value, (int, float)):
        return f"{value:g}"
    return "\u2014" if value is None else str(value)


def _valid_until(signal):
    if not signal:
        return "\u2014"
    value = signal.get("valid_until")
    if value is None:
        return "\u2014"
    return str(value)[:10]


def build_message(state):
    instruments = state.get("instruments") or []
    last_bar = state.get("last_bar_date")
    generated = state.get("generated_at")
    data_dnia = last_bar or generated or "\u2014"

    signal_instruments = [i for i in instruments if i.get("signal")]

    # Brak sygna\u0142\u00f3w = jedna linijka.
    if not signal_instruments:
        return f"Brak sygna\u0142\u00f3w EOD na dzi\u015b ({data_dnia})."

    lines = []
    lines.append(f"Market Status — sygna\u0142y EOD ({data_dnia})")
    lines.append("")

    for instr in instruments:
        sym = instr.get("symbol") or "\u2014"
        status = instr.get("status") or "\u2014"
        strategy = instr.get("strategy") or "\u2014"
        evidence = instr.get("evidence_status") or "\u2014"
        badge = f"[{evidence}]" if evidence in ("KANDYDAT", "OBSERWACJA") else f"({evidence})"
        lines.append(f"{sym}: {status} | strategia: {strategy} {badge}")

        signal = instr.get("signal")
        if instr.get("status") == "READY" and signal:
            direction = signal.get("direction") or "\u2014"
            order_type = signal.get("type") or signal.get("order_type") or "\u2014"
            entry = signal.get("entry")
            stop = signal.get("stop")
            target = signal.get("target")
            rr = signal.get("rr")
            lines.append(
                f"  kierunek: {direction} | typ zlecenia: {order_type} | entry: {_fmt(entry)} | "
                f"SL: {_fmt(stop)} | TP: {_fmt(target)} | wa\u017cny do: {_valid_until(signal)} | RR: {_fmt(rr)}"
            )

        if evidence == "OBSERWACJA":
            lines[-1] = lines[-1] + " — bez potwierdzonej przewagi"

    text = "\n".join(lines)
    if len(text) > MAX_CHARS:
        text = text[:MAX_CHARS] + "\n... (skrócono)"
    return text


def send_telegram(token, chat_id, text):
    url = TELEGRAM_API.format(token=token)
    payload = json.dumps({"chat_id": chat_id, "text": text}).encode("utf-8")
    req = urllib.request.Request(
        url, data=payload, headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        resp.read()


def main():
    try:
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            state = json.load(f)
    except FileNotFoundError:
        print(f"B\u0142\u0105D: nie znaleziono {STATE_FILE}", file=sys.stderr)
        return 1
    except json.JSONDecodeError as exc:
        print(f"B\u0142\u0105D: nieprawid\u0142owy JSON w {STATE_FILE}: {exc}", file=sys.stderr)
        return 1

    text = build_message(state)
    print(text)

    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    if token and chat_id:
        try:
            send_telegram(token, chat_id, text)
            print("\n[telegram] wiadomość wysłana.")
        except Exception as exc:  # continue-on-error w workflow
            print(f"\n[telegram] wysyłka nie powiodła się: {exc}", file=sys.stderr)
    else:
        print(
            "\n[telegram] brak TELEGRAM_BOT_TOKEN/TELEGRAM_CHAT_ID — tylko podgląd, nie wysyłano."
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())