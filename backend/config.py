"""Konfiguracja instrumentów i wskaźników dla strategii EMA 9/107 + SuperTrend 17/4 (D1)."""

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

# Interwał i zakres danych (Yahoo Finance)
TIMEFRAME = "D1"
INTERVAL = "1d"
PERIOD = "5y"
MIN_CANDLES = 300  # minimalna liczba świec wymagana

# Wskaźniki
EMA_FAST = 9
EMA_SLOW = 107
ATR_PERIOD = 14
SUPER_TREND_PERIOD = 17
SUPER_TREND_MULT = 4.0
ST_FLIP_BUFFER_ATR = 0.1

# Poziomy zlecenia
SL_ATR_MULT = 1.5
TP_RR = 2.0  # TP = 2 × odległość SL

# Okno sygnału (świec) po powstaniu układu
SIGNAL_WINDOW = 5

# Filtry
BODY_MULT = 2.0   # korpus <= 2.0 × ATR
GAP_MULT = 0.1    # |EMA9 - EMA107| > 0.1 × ATR

# Firebase Realtime Database (REST, bez kluczy API / firebase-admin)
FIREBASE_DATABASE_URL = "https://marcin-dom-default-rtdb.europe-west1.firebasedatabase.app"
FIREBASE_NODE = "marketStatus"

# Tylko zapis w tym węźle jest dozwolony (walidacja w engine.py)
FIREBASE_WRITE_PREFIX = FIREBASE_NODE + "/"

# Stan D1 (osobny węzeł)
FIREBASE_STATE_PREFIX = FIREBASE_NODE + "/state_d1/"

# Historia (dni)
HISTORY_DAYS = 30

# Strefa czasowa wyświetlania
DISPLAY_TIMEZONE = "Europe/Warsaw"

# Godziny wysyłki Telegrama (Europe/Warsaw)
TELEGRAM_START_HOUR = 7
TELEGRAM_END_HOUR = 22