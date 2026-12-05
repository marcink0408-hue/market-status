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
MIN_CANDLES = {
    "1D": 250,
    "4H": 300,
    "1H": 300,
}

# Maksymalny wiek ostatniej swiecy. Poza tymi granicami dane sa nieaktualne
# i kierunek wychodzi BRAK, nawet gdy indykatory sie da policzyc.
# 1D: 3 dni kalendarzowe (porownanie dat ostatniej swiecy i teraz).
# 4H: 24 godziny (porownanie sygnatury czasowej).
MAX_AGE_1D_DAYS = 3
MAX_AGE_4H_HOURS = 24

# Nazwa pliku swiec w katalogu snapshotu: <symbol>_<TF>.csv
# (np. data/snapshots/2026-12-05/w20_1D.csv).
SNAPSHOT_TFS = ("1H", "4H", "1D")

# Katalog wyjsciowy (gitignored).
OUTPUT_DIR_NAME = "lite_out"
OUTPUT_FILE_NAME = "lite.json"
