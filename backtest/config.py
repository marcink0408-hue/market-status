"""Konfiguracja strategii i backtestu."""

# --- Dane ---
TICKER = "^GSPC"
PERIOD = "2y"
INTERVAL = "1h"

# --- Wskaźniki ---
EMA_FAST = 9
EMA_SLOW = 107
SUPERTREND_LENGTH = 17      # <-- zmienione
SUPERTREND_MULT = 4.0       # <-- zmienione
ATR_LENGTH = 14

# --- Zarządzanie ryzykiem ---
RISK_PER_TRADE = 0.01
RR_RATIO = 2.0
ATR_MULT_SL = 1.5
INITIAL_CAPITAL = 10_000.0