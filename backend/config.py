"""Konfiguracja instrumentów i mapowanie symboli Yahoo Finance.

Źródło prawdy dla symboli: rejestr istniejącego projektu (src/market_status/data/registry.py)
oraz output/state.json. Symbole nie są wymyślone – pochodzą z dotychczasowej konfiguracji.
"""

INSTRUMENTS = [
    # Indeksy
    {"symbol": "us500", "name": "US500", "group": "INDEKSY", "provider_symbol": "^GSPC"},
    {"symbol": "eu50", "name": "EU50", "group": "INDEKSY", "provider_symbol": "^STOXX50E"},
    {"symbol": "uk100", "name": "UK100", "group": "INDEKSY", "provider_symbol": "^FTSE"},
    # Surowce
    {"symbol": "gold", "name": "GOLD", "group": "SUROWCE", "provider_symbol": "GC=F"},
    {"symbol": "silver", "name": "SILVER", "group": "SUROWCE", "provider_symbol": "SI=F"},
    {"symbol": "copper", "name": "COPPER", "group": "SUROWCE", "provider_symbol": "HG=F"},
    # Waluty
    {"symbol": "eurpln", "name": "EURPLN", "group": "WALUTY", "provider_symbol": "EURPLN=X"},
    {"symbol": "eurusd", "name": "EURUSD", "group": "WALUTY", "provider_symbol": "EURUSD=X"},
    {"symbol": "usdpln", "name": "USDPLN", "group": "WALUTY", "provider_symbol": "USDPLN=X"},
    {"symbol": "usdjpy", "name": "USDJPY", "group": "WALUTY", "provider_symbol": "USDJPY=X"},
    # Kryptowaluty
    {"symbol": "bitcoin", "name": "BITCOIN", "group": "KRIPTO", "provider_symbol": "BTC-USD"},
]

TIMEFRAMES = ["D1", "W1", "MN1"]

# Minimalna liczba świec wymagana do obliczenia EMA 200
MIN_BARS_FOR_EMA_200 = 200

# Liczba zamkniętych świec po której sygnał przecięcia EMA wygasa (per interwał)
# Ważność liczona od świecy, na której wystąpiło przecięcie.
SIGNAL_EXPIRATION_BARS = {
    "D1": 30,
    "W1": 12,
    "MN1": 6,
}

# Interwał domyślny
DEFAULT_TIMEFRAME = "D1"