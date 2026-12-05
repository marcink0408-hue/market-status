# lite/config.py
"""Konfiguracja lekkiego silnika trendu (krok 1).

Zero zaleznosci od analysis/. Wszystkie wartosci sa jawnymi zalozeniami,
nie wynikami optymalizacji.
"""

# 11 symboli (klucze zgodne z glownym config.py).
SYMBOLS = [
    "w20",
    "us500",
    "gold",
    "silver",
    "eurpln",
    "eurusd",
    "usdpln",
    "usdjpy",
    "copper",
    "eu50",
    "uk100",
]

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
FX_SYMBOLS = {"eurpln", "eurusd", "usdpln", "usdjpy"}
JPY_SYMBOLS = {"usdjpy"}

# Nazwa pliku swiec w katalogu snapshotu: <symbol>_<TF>.csv
# (np. data/snapshots/2026-12-05/w20_1D.csv).
SNAPSHOT_TFS = ("1H", "4H", "1D")

# Katalog wyjsciowy (gitignored).
OUTPUT_DIR_NAME = "lite_out"
OUTPUT_FILE_NAME = "lite.json"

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
