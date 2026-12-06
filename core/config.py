"""Konfiguracja silnika skanera EOD D1.

Wszystkie specyfikacje instrumentow wyczytane z Kalkulator_XTB.html.
Pola niedostepne w HTML: contract_size=None, quote_ccy=None, lot_step=None, verified=False.
Uzytkownik musi potwierdzic te wartosci w xStation przed handlem na prawdziwe pieniadze.
"""

# Kolejnosc instrumentow: us500, uk100, eurusd, usdjpy, gold
INSTRUMENTS = {
    "us500": {
        "yahoo": "^GSPC",
        "xtb_symbol": "US500",
        "group": "INDEKSY",
        "decimals": 2,
        "spec": {
            "contract_size": None,
            "quote_ccy": None,
            "min_lot": 0.01,
            "lot_step": None,
            "verified": False,
        },
    },
    "uk100": {
        "yahoo": "^FTSE",
        "xtb_symbol": "UK100",
        "group": "INDEKSY",
        "decimals": 2,
        "spec": {
            "contract_size": None,
            "quote_ccy": None,
            "min_lot": 0.01,
            "lot_step": None,
            "verified": False,
        },
    },
    "eurusd": {
        "yahoo": "EURUSD=X",
        "xtb_symbol": "EURUSD",
        "group": "USD",
        "decimals": 5,
        "spec": {
            "contract_size": None,
            "quote_ccy": None,
            "min_lot": 0.01,
            "lot_step": None,
            "verified": False,
        },
    },
    "usdjpy": {
        "yahoo": "USDJPY=X",
        "xtb_symbol": "USDJPY",
        "group": "USD",
        "decimals": 3,
        "spec": {
            "contract_size": None,
            "quote_ccy": None,
            "min_lot": 0.01,
            "lot_step": None,
            "verified": False,
        },
    },
    "gold": {
        "yahoo": "GC=F",
        "xtb_symbol": "GOLD",
        "group": "USD",
        "decimals": 3,
        "spec": {
            "contract_size": None,
            "quote_ccy": None,
            "min_lot": 0.001,
            "lot_step": None,
            "verified": False,
        },
    },
}

GROUPS = {
    "USD": ["eurusd", "usdjpy", "gold"],
    "INDEKSY": ["us500", "uk100"],
}

# Parametry strategii
EMA_FAST = 20
EMA_SLOW = 50
ATR_PERIOD = 14
DONCHIAN = 20
MIN_BARS = 250
MAX_DATA_AGE_DAYS = 4
ENTRY_BUFFER_ATR = 0.1
SL_BUFFER_ATR = 0.2
SL_MIN_ATR = 1.0
SL_MAX_ATR = 3.0
BREAKOUT_SL_ATR = 1.5
RR = 2.5
VALID_BARS = 3
TIME_EXIT_BARS = 20
WATCH_PULLBACK_ATR = 1.0
WATCH_BREAKOUT_ATR = 1.5

FX_PAIRS_FOR_CONVERSION = ["USDPLN=X", "EURPLN=X", "JPYPLN=X"]