"""Główny skaner: pobiera dane z Yahoo Finance, oblicza EMA, wykrywa przecięcia.

Jedyny dostawca danych: Yahoo Finance (biblioteka yfinance).
Interwały: D1, W1, MN1.
"""

import pandas as pd
import yfinance as yf

from .config import INSTRUMENTS, TIMEFRAMES, MIN_BARS_FOR_EMA_200, SIGNAL_EXPIRATION_BARS
from .indicators import calculate_ema, detect_crossover, analyze_support_resistance_zones

# Statusy danych
STATUS_AKTUALNE = "AKTUALNE"
STATUS_ZA_MALO_HISTORII = "ZA MAŁO HISTORII"
STATUS_BRAK_DANYCH = "BRAK DANYCH"
STATUS_BLAD_POBIERANIA = "BŁĄD POBIERANIA"


def fetch_data(provider_symbol: str, timeframe: str) -> pd.DataFrame | tuple[None, str]:
    """Pobiera dane historyczne z Yahoo Finance dla danego interwału.

    Zwraca (DataFrame, None) przy sukcesie lub (None, komunikat_błędu) przy porażce.
    """
    try:
        ticker = yf.Ticker(provider_symbol)

        if timeframe == "D1":
            interval = "1d"
        elif timeframe == "W1":
            interval = "1wk"
        elif timeframe == "MN1":
            interval = "1mo"
        else:
            return None, f"Nieznany interwał: {timeframe}"

        # Pobieramy maksymalną dostępną historię
        df = ticker.history(period="max", interval=interval)

        if df is None or df.empty:
            return None, STATUS_BRAK_DANYCH

        # Zachowujemy pełne dane OHLC (potrzebne do analizy stref S/R)
        df = df[["Open", "High", "Low", "Close"]].copy()
        df.index = pd.to_datetime(df.index)

        # Usuwamy ewentualne duplikaty indeksu, sortujemy chronologicznie
        df = df[~df.index.duplicated(keep="first")]
        df = df.sort_index()

        # Usuwamy wiersze z brakującymi wartościami close
        df = df.dropna(subset=["Close"])

        if df.empty:
            return None, STATUS_BRAK_DANYCH

        return df, None
    except Exception as exc:
        return None, f"{STATUS_BLAD_POBIREANIA}: {exc}"


def analyze_instrument(instrument: dict, timeframe: str) -> dict:
    """Analizuje jeden instrument dla danego interwału.

    Zwraca słownik zgodny z kontraktem JSON.
    """
    provider_symbol = instrument["provider_symbol"]
    symbol = instrument["symbol"]

    df, error = fetch_data(provider_symbol, timeframe)

    result = {
        "symbol": symbol,
        "name": instrument["name"],
        "group": instrument["group"],
        "provider_symbol": provider_symbol,
        "last_close": None,
        "last_close_date": None,
        "data_status": STATUS_BRAK_DANYCH,
        "ema_9": None,
        "ema_107": None,
        "ema_200": None,
        "crossover_9_107": None,
        "crossover_9_200": None,
        "support_resistance_zones": [],
        "error": error,
    }

    if error is not None:
        # Określenie dokładnego statusu na podstawie komunikatu błędu
        if error.startswith(STATUS_BLAD_POBIREANIA):
            result["data_status"] = STATUS_BLAD_POBIREANIA
        else:
            result["data_status"] = STATUS_BRAK_DANYCH
        return result

    if df is None or df.empty:
        result["data_status"] = STATUS_BRAK_DANYCH
        return result

    n_bars = len(df)

    # Sprawdzenie czy jest wystarczająco historii do EMA 200
    if n_bars < MIN_BARS_FOR_EMA_200:
        result["data_status"] = STATUS_ZA_MALO_HISTORII
        # Mimo to obliczamy co się da (EMA 9 i 107 jeśli wystarczy)
        closes = df["Close"]
        result["last_close"] = round(float(closes.iloc[-1]), 6)
        result["last_close_date"] = str(df.index[-1].date())

        if n_bars >= 9:
            ema_9 = calculate_ema(closes, 9)
            result["ema_9"] = round(float(ema_9.iloc[-1]), 6)
        if n_bars >= 107:
            ema_107 = calculate_ema(closes, 107)
            result["ema_107"] = round(float(ema_107.iloc[-1]), 6)
        # EMA 200 nieobliczalna
        result["ema_200"] = None
        return result

    # Pełna analiza – wystarczająco danych
    closes = df["Close"]
    result["last_close"] = round(float(closes.iloc[-1]), 6)
    result["last_close_date"] = str(df.index[-1].date())
    result["data_status"] = STATUS_AKTUALNE

    ema_9 = calculate_ema(closes, 9)
    ema_107 = calculate_ema(closes, 107)
    ema_200 = calculate_ema(closes, 200)

    result["ema_9"] = round(float(ema_9.iloc[-1]), 6)
    result["ema_107"] = round(float(ema_107.iloc[-1]), 6)
    result["ema_200"] = round(float(ema_200.iloc[-1]), 6)

    # Detekcja przecięć EMA 9 / EMA 107
    cross_9_107 = detect_crossover(ema_9, ema_107)
    if cross_9_107 is not None:
        bar_index = cross_9_107["bar_index"]
        close_at_cross = round(float(closes.iloc[bar_index]), 6)
        cross_9_107["close"] = close_at_cross
        # Sprawdź ważność sygnału (liczona w zamkniętych świecach od daty przecięcia)
        bars_since = len(closes) - 1 - bar_index
        max_bars = SIGNAL_EXPIRATION_BARS.get(timeframe, 30)
        if bars_since >= max_bars:
            cross_9_107 = None  # sygnał wygasł – nie pokazuj starej daty ani kierunku
    # Usuń wewnętrzny klucz bar_index z wynikowego JSON
    if cross_9_107 is not None:
        cross_9_107.pop("bar_index", None)
    result["crossover_9_107"] = cross_9_107

    # Detekcja przecięć EMA 9 / EMA 200
    cross_9_200 = detect_crossover(ema_9, ema_200)
    if cross_9_200 is not None:
        bar_index = cross_9_200["bar_index"]
        close_at_cross = round(float(closes.iloc[bar_index]), 6)
        cross_9_200["close"] = close_at_cross
        # Sprawdź ważność sygnału (liczona w zamkniętych świecach od daty przecięcia)
        bars_since = len(closes) - 1 - bar_index
        max_bars = SIGNAL_EXPIRATION_BARS.get(timeframe, 30)
        if bars_since >= max_bars:
            cross_9_200 = None  # sygnał wygasł – nie pokazuj starej daty ani kierunku
    # Usuń wewnętrzny klucz bar_index z wynikowego JSON
    if cross_9_200 is not None:
        cross_9_200.pop("bar_index", None)
    result["crossover_9_200"] = cross_9_200

    # --- Strefy wsparcia, oporu, popytu i podaży ---
    try:
        zones = analyze_support_resistance_zones(
            df,
            timeframe=timeframe,
            order=5,
            tolerance_pct=0.01,
            min_touches=2,
        )
        result["support_resistance_zones"] = zones
    except Exception:
        result["support_resistance_zones"] = []

    return result


def generate_all_data() -> dict:
    """Generuje dane dla wszystkich instrumentów i wszystkich interwałów.

    Zwraca strukturę z danymi per interwał.
    """
    from datetime import datetime, timezone

    generated_at = datetime.now(timezone.utc).isoformat()

    output = {
        "generated_at": generated_at,
        "timeframes": {},
    }

    for tf in TIMEFRAMES:
        tf_data = {
            "interval": tf,
            "instruments": [],
        }
        for inst in INSTRUMENTS:
            analysis = analyze_instrument(inst, tf)
            tf_data["instruments"].append(analysis)
        output["timeframes"][tf] = tf_data

    return output