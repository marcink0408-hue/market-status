# lite/config.py
"""Konfiguracja lekkiego silnika trendu (krok 1).

Zero zaleznosci od analysis/. Wszystkie wartosci sa jawnymi zalozeniami,
nie wynikami optymalizacji.
"""

# Aktywne instrumenty (krok C0 - zawęzenie do 5). Klucze zgodne z glownym config.py.
# Wszystkie 5 odrzucone przez sito jakosci danych (lite/qualify.py, 2026-12-05) i
# przeniesione do DEFERRED - nie ma zamiennikow. SYMBOLS pozostaje puste do czasu
# naprawy danych lub luzu kryteriow.
SYMBOLS = []

# Instrumenty odroczone (nieaktywne) z powodem - nie sa pobierane ani oceniane.
DEFERRED = {
    "eu50": "mocno skorelowany z us500, zastąpiony przez uk100",
    "silver": "kontrakt terminowy z Yahoo, skoki przy zmianie kontraktu",
    "copper": "kontrakt terminowy z Yahoo, skoki przy zmianie kontraktu",
    "usdpln": "mała płynność i szerokie spready na CFD",
    "eurpln": "mała płynność i szerokie spready na CFD",
    "w20": "tylko 120 świec D1 (poniżej progu SWING_MIN_CANDLES)",
    "us500": "ODRZUCONE przez sito (lite/qualify.py): luki dni handlowych 3.82% > 2%",
    "uk100": "ODRZUCONE przez sito (lite/qualify.py): luki dni handlowych 3.33% > 2%",
    "eurusd": "ODRZUCONE przez sito (lite/qualify.py): naruszenia OHLC (high<max(open,close)/low>min): 69",
    "usdjpy": "ODRZUCONE przez sito (lite/qualify.py): naruszenia OHLC: 161",
    "gold": "ODRZUCONE przez sito (lite/qualify.py): luki dni handlowych 3.74% > 2%",
}

# Tickery Yahoo Finance dla aktywnych symboli (klucze zgodne z SYMBOLS).
# gold to kontrakt terminowy (GC=F) - cena orientacyjna względem CFD XTB.
YF_TICKERS = {
    "us500": "^GSPC",
    "uk100": "^FTSE",
    "eurusd": "EURUSD=X",
    "usdjpy": "USDJPY=X",
    "gold": "GC=F",
}

# Indykatory trendu i zmiennosci.
EMA_FAST = 50
EMA_SLOW = 200
ATR_PERIOD = 14

# Minimalna liczba zamknietych swiec wymagana do wyznaczenia trendu.
# 4H: 220 (EMA200 potrzebuje 200 + zapas). 1D: 250. 1H: 300.
MIN_CANDLES = {
    "1D": 250,
    "4H": 220,
    "1H": 300,
}

# --- Parametry stref wsparcia/oporu (S/R) -- KROK 2 ---
# Dlugosc okna fraktalnego (2*k+1 swiec). Pivot potwierdzony dopiero po k
# nastepnych zamknietych swiecach (brak lookahead).
ZONE_PIVOT_K = 5
# Tolerancja grupowania pivotow w strefe: 0.5 * ATR(14) danego interwalu.
ZONE_TOL_ATR_MULT = 0.5
# Minimalna szerokosc strefy: 0.2 * ATR(14).
ZONE_MIN_WIDTH_ATR_MULT = 0.2
# Maksymalna liczba stref pokazywanych powyzej i ponizej ceny.
ZONE_MAX_ABOVE = 4
ZONE_MAX_BELOW = 4
# Maksymalna liczba pozostalych stref na liscie (poza nearest_support/resistance).
ZONE_MAX_OTHER = 8
# Bonus za strefę 1D w rankingu scalonym.
ZONE_BONUS_1D = 2.0
# Malejacy bonus za swieznosc strefy (mnożnik na wiek w swiecach 4H).
ZONE_FRESHNESS_DECAY = 0.95

# Maksymalny wiek ostatniej swiecy. Poza tymi granicami dane sa nieaktualne
# i kierunek wychodzi BRAK, nawet gdy indykatory sie da policzyc.
# 1D: 3 dni kalendarzowe (porownanie dat ostatniej swiecy i teraz).
# 4H: 24 godziny (porownanie sygnatury czasowej).
MAX_AGE_1D_DAYS = 3
MAX_AGE_4H_HOURS = 24

# Klasyfikacja symboli do zaokraglania cen w wyjsciu (lite.json i tabela).
FX_SYMBOLS = {"eurusd"}
JPY_SYMBOLS = {"usdjpy"}

# Nazwa pliku swiec w katalogu snapshotu: <symbol>_<TF>.csv
# (np. data/snapshots/2026-12-05/w20_1D.csv).
SNAPSHOT_TFS = ("1H", "4H", "1D")

# Katalog wyjsciowy (gitignored).
OUTPUT_DIR_NAME = "lite_out"
OUTPUT_FILE_NAME = "lite.json"
SWING_OUTPUT_FILE_NAME = "swing.json"

# --- Parametry sygnalu swing D1 (krok B1) ---
# Minimalna liczba swiec D1 do oceny.
SWING_MIN_CANDLES = 250
# Maksymalny wiek ostatniej swiecy D1 (dni kalendarzowe).
SWING_MAX_AGE_DAYS = 4
# EMA na trendu D1.
SWING_EMA_FAST = 50
SWING_EMA_SLOW = 200
# EMA na filtrze W1 (resample D1 do tygodni W-FRI).
SWING_W1_EMA = 20
# Maksymalny dystans stopa w wielokrotnosciach ATR.
SWING_MAX_STOP_ATR = 3.0
# Bufor stopa za krawedzia strefy/ekstremum swiecy, w wielokrotnosciach ATR.
SWING_SL_BUFFER_ATR = 0.5
# Tolerancja wejscia (luka) w rejestrze, w wielokrotnosciach ATR.
SWING_ENTRY_TOLERANCE_ATR = 0.5
# Maksymalne odleglenie close od EMA50 (nie gon ruchu), w wielokrotnosciach ATR.
SWING_MAX_CLOSE_FROM_EMA50_ATR = 2.5
# Minimalny stosunek RR.
SWING_MIN_RR = 2.0
# Procent zakresu swiecy dla dolnego/gornego knota pin bara.
SWING_PIN_BAR_KNOT_PCT = 0.60
# Liczba kolejnych zamkniec przeciw trendowi dla wyborcia korekty.
SWING_CORRECTION_BARS = 2
# Wygasniecie sygnalu wejscia po N swiecach D1.
SWING_VALID_BARS = 3
# Wyjscie czasowe po N swiecach D1 bez TP/SL.
SWING_TIME_EXIT_BARS = 20
# Ryzyko na jednostke (1% kapitału w Kalkulatorze_XTB.html; tu abstrakcyjnie 1.0).
SWING_RISK_PER_UNIT = 1.0

# --- Grupy korelacji (ostrzezenie przy kilku sygnalach w grupie) ---
# USD: eurusd i gold rosna przy slabym dolarze, usdjpy odwrotnie.
# Ostrzegaj, gdy w grupie jest >1 sygnał.
CORRELATION_GROUPS = {
    "USD": ["eurusd", "usdjpy", "gold"],
    "INDEKSY": ["us500", "uk100"],
}


def correlation_group(symbol: str) -> str | None:
    """Zwraca nazwe grupy korelacji dla symbolu lub None."""
    sym = symbol.lower()
    for group_name, members in CORRELATION_GROUPS.items():
        if sym in members:
            return group_name
    return None


# --- Parametry planu (krok 3) ---
# Maksymalna odleglosc trigger_level od ceny w wielokrotnosciach ATR(14) 4H.
PLAN_MAX_TRIGGER_DIST_ATR = 1.5
# Bufor stopa za krawedzia strefy, w wielokrotnosciach ATR(14) 4H.
PLAN_SL_BUFFER_ATR = 0.25
# Minimalny wymagany stosunek nagroda/ryzyko.
PLAN_MIN_RR = 1.5
# Maksymalny dystans stopa w wielokrotnosciach ATR(14) 4H.
PLAN_MAX_STOP_ATR = 3.0
# ATR okresu (z lite.trend).
PLAN_ATR_PERIOD = 14
