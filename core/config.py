"""Konfiguracja silnika skanera EOD D1.

Specyfikacje instrumentow (zrzuty xStation 2026-12-06). value_per_point i min_lot
zweryfikowane (verified=True). lot_step zakladany rowny min_lot z lot_step_verified=False
(poza US500 - zweryfikowane w xStation). Kapitał uzytkownika nie trafia
do repozytorium ani do state.json; loty liczona jest w przegladarce (localStorage)
lub przez core/risk.lots_for_risk na podstawie podanego przez uzytkownika ryzyka.
"""

# Kolejnosc instrumentow: us500, uk100, eurusd, usdjpy, gold
# ---------------------------------------------------------------- ICHI_ST (Ichimoku Kijun + Chikou + EMA 65 + SuperTrend)
# Jedna sekcja konfiguracyjna — można nadpisać per instrument w INSTRUMENTS["symbol"]["ichi_st"].
ICHI_ST_CONFIG = {
    "kijun_period": 26,
    "ema_period": 65,
    "st_period": 17,
    "st_multiplier": 4.0,
    "atr_period": 14,
    "max_bars": 15,
    "atr_entry_threshold": 1.5,
    "invalidate_ema_bars": 2,
    "valid_bars": 5,
    "sl_atr_buffer": 0.25,
    "rr": 2.0,
}

INSTRUMENTS = {
    "us500": {
        "yahoo": "^GSPC",
        "xtb_symbol": "US500",
        "group": "INDEKSY",
        "decimals": 2,
        "spec": {
            "contract_size_text": "50 USD za punkt",
            "value_per_point": 50.0,
            "value_per_point_verified": True,
            "quote_ccy": "USD",
            "min_lot": 0.005,
            "min_lot_verified": True,
            "lot_step": 0.005,
            "lot_step_verified": True,
            "pip_size": 1.0,
            "pip_size_verified": False,
            "verified": True,
            "source": "panel xStation 2026-12-06 (wolumen 0.005 -> 0.010 skaluje depozyt, pips i spread liniowo)",
        },
        "ichi_st": ICHI_ST_CONFIG.copy(),
    },
    "uk100": {
        "yahoo": "^FTSE",
        "xtb_symbol": "UK100",
        "group": "INDEKSY",
        "decimals": 2,
        "spec": {
            "contract_size_text": "10 GBP za punkt",
            "value_per_point": 10.0,
            "value_per_point_verified": True,
            "quote_ccy": "GBP",
            "min_lot": 0.01,
            "min_lot_verified": True,
            "lot_step": 0.01,
            "lot_step_verified": False,
            "pip_size": 1.0,
            "pip_size_verified": False,
            "verified": True,
            "source": "panel xStation 2026-12-06",
        },
        "ichi_st": ICHI_ST_CONFIG.copy(),
    },
    "eurusd": {
        "yahoo": "EURUSD=X",
        "xtb_symbol": "EURUSD",
        "group": "USD",
        "decimals": 5,
        "spec": {
            "contract_size_text": "100 000 EUR",
            "value_per_point": 100000.0,
            "value_per_point_verified": True,
            "quote_ccy": "USD",
            "min_lot": 0.01,
            "min_lot_verified": True,
            "lot_step": 0.01,
            "lot_step_verified": False,
            "pip_size": 0.0001,
            "pip_size_verified": False,
            "verified": True,
            "source": "panel xStation 2026-12-06",
        },
        "ichi_st": ICHI_ST_CONFIG.copy(),
    },
    "usdjpy": {
        "yahoo": "USDJPY=X",
        "xtb_symbol": "USDJPY",
        "group": "USD",
        "decimals": 3,
        "spec": {
            "contract_size_text": "100 000 USD",
            "value_per_point": 100000.0,
            "value_per_point_verified": True,
            "quote_ccy": "JPY",
            "min_lot": 0.01,
            "min_lot_verified": True,
            "lot_step": 0.01,
            "lot_step_verified": False,
            "pip_size": 0.01,
            "pip_size_verified": False,
            "verified": True,
            "source": "panel xStation 2026-12-06",
        },
        "ichi_st": ICHI_ST_CONFIG.copy(),
    },
    "gold": {
        "yahoo": "GC=F",
        "xtb_symbol": "GOLD",
        "group": "USD",
        "decimals": 3,
        "spec": {
            "contract_size_text": "100 USD nominalnej wartosci",
            "value_per_point": 100.0,
            "value_per_point_verified": True,
            "quote_ccy": "USD",
            "min_lot": 0.001,
            "min_lot_verified": True,
            "lot_step": 0.001,
            "lot_step_verified": False,
            "pip_size": 1.0,
            "pip_size_verified": False,
            "verified": True,
            "source": "panel xStation 2026-12-06",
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
SMA_FAST = 50
SMA_SLOW = 200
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

# W3 wariant wejścia: "level" = obecne zachowanie W0 (zlecenie stop oczekujące
# na poziomie entry przez VALID_BARS świec); "next_open" = wejście po open
# następnej świecy po sygnale (każdy sygnał wypełniony, brak lookahead –
# decyzja na zamknięciu świecy sygnałowej, wykonanie przy otwarciu kolejnej).
# Domyślnie "level" zachowuje obecne zachowanie silnika na żywo (W0).
ENTRY_MODE = "level"

# Liczba świec ważności zlecenia dla trybu "level" (W0). Dla "next_open"
# wejście następuje natychmiast przy open następnej świecy, więc VALID_BARS nie
# ogranicza wejścia (tylko wygaśnięcie sygnału, którego nie ma w trybie next_open).
VALID_BARS_W3 = 3

# Kursy walut kwotowanych na PLN (pobierane do state.json fx_rates; bez sieci = puste).
FX_PAIRS_FOR_CONVERSION = ["USDPLN=X", "GBPPLN=X", "JPYPLN=X", "EURPLN=X"]

# Adres xStation (używany przez przycisk "WEJDŹ W POZYCJĘ" w frontendzie).
# Ustaw zgodnie z oficjalna strona XTB — DO POTWIERDZENIA przez uzytkownika.
XSTATION_URL = "https://xstation5.com/"