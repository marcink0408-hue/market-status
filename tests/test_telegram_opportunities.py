"""Testy dla scripts/telegram_message.py: lista okazji (opportunities) i format cen.

Pokrywa punkt 4 zadania: wiadomość Telegram zawiera KAŻDĄ okazję z listy
opportunities, liczby wg formatPrice (2 miejsca dla us500/uk100/gold/usdjpy,
4 miejsca dla eurusd, przecinek, bez separatora tysięcy).
"""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))

from telegram_message import build_message, build_opportunities, format_price, PRICE_DECIMALS  # noqa: E402


def _ready_instrument(symbol, direction, entry, sl, tp, evidence="OBSERWACJA", strategy="PULLBACK", expiry="2026-12-10"):
    return {
        "symbol": symbol,
        "xtb_symbol": symbol.upper(),
        "group": "USD",
        "status": "READY",
        "order_ticket": {
            "xtb_symbol": symbol.upper(),
            "side": "SELL" if direction == "SHORT" else "BUY",
            "entry": entry,
            "sl": sl,
            "tp": tp,
            "expiry_date": expiry,
            "expiry_time": "23:00",
        },
        "signal": {
            "direction": direction,
            "evidence_status": evidence,
            "type": strategy,
            "valid_until": f"{expiry}T00:00:00",
        },
    }


def state_with_three_ready():
    """3 READY: gold SELL (KANDYDAT), us500 SELL (OBSERWACJA), uk100 BUY (OBSERWACJA)."""
    return {
        "generated_at": "2026-12-07T20:00:00+00:00",
        "last_bar_date": "2026-12-07",
        "instruments": [
            _ready_instrument("gold", "SHORT", 3771.6, 3943.778, 3427.244, evidence="KANDYDAT", strategy="NR7", expiry="2026-12-08"),
            _ready_instrument("us500", "SHORT", 7188.43, 7447.41, 6540.98),
            _ready_instrument("uk100", "LONG", 11032.98, 10862.28, 11459.74),
        ],
    }


def test_build_opportunities_order():
    state = state_with_three_ready()
    opps = build_opportunities(state["instruments"])
    names = [o["instrument"] for o in opps]
    # KANDYDAT (gold) przed OBSERWACJA; w obrębie OBSERWACJA alfabetycznie: uk100, us500
    assert names == ["gold", "uk100", "us500"]
    assert opps[0]["kierunek"] == "SHORT"
    assert opps[1]["kierunek"] == "LONG"
    assert opps[2]["kierunek"] == "SHORT"


def test_telegram_message_contains_all_three_in_order():
    state = state_with_three_ready()
    text = build_message(state)
    gold = text.find("GOLD SPRZEDAJ")
    uk100 = text.find("UK100 KUP")
    us500 = text.find("US500 SPRZEDAJ")
    assert gold != -1 and uk100 != -1 and us500 != -1
    assert gold < uk100 < us500, f"kolejność w wiadomości: gold={gold}, uk100={uk100}, us500={us500}"


def test_telegram_message_format_price():
    """Ceny wg formatPrice: 2 miejsca, przecinek, bez separatora tysięcy."""
    state = state_with_three_ready()
    text = build_message(state)
    assert "3771,60" in text      # gold, 2 miejsca
    assert "3943,78" in text
    assert "3427,24" in text
    assert "7188,43" in text      # us500, 2 miejsca, bez separatora tysięcy
    assert "11032,98" in text     # uk100, 2 miejsca
    assert "10862,28" in text
    assert "11459,74" in text
    assert "KUP" in text and "SPRZEDAJ" in text
    assert "KUPNO" not in text    # kierunek to KUP/SPRZEDAJ, nie KUPNO


def test_format_price_rule():
    assert PRICE_DECIMALS == {"us500": 2, "uk100": 2, "gold": 2, "usdjpy": 2, "eurusd": 4}
    assert format_price("us500", 7188.427473) == "7188,43"
    assert format_price("uk100", 11032.98) == "11032,98"
    assert format_price("gold", 3771.6) == "3771,60"
    assert format_price("usdjpy", 160.334) == "160,33"
    assert format_price("eurusd", 1.0872) == "1,0872"          # 4 miejsca
    assert format_price("eurusd", 1.087234) == "1,0872"
    assert format_price("us500", None) == "-"