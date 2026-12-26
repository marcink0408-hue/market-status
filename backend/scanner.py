"""Główny skaner: pobiera dane z Yahoo Finance, oblicza EMA, wykrywa przecięcia.

Jedyny dostawca danych: Yahoo Finance (biblioteka yfinance).
Interwały: D1, W1, MN1.
"""

import pandas as pd
import yfinance as yf

from .config import INSTRUMENTS, TIMEFRAMES, MIN_BARS_FOR_EMA_200, SIGNAL_EXPIRATION_BARS
from .indicators import (
    calculate_ema,
    detect_crossover,
    analyze_support_resistance_zones,
    supertrend,
    compute_entry_sl_tp,
)
from .setup_ma import analyze_setup_ma

# Statusy danych
STATUS_AKTUALNE = "AKTUALNE"
STATUS_ZA_MALO_HISTORII = "ZA MAŁO HISTORII"
STATUS_BRAK_DANYCH = "BRAK DANYCH"
STATUS_BLAD_POBIERANIA = "BŁĄD POBIERANIA"

# Liczba najnowszych świec wysyłanych do frontendu na wykres (zachowuje wydajność JSON).
MAX_CANDLES = 400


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

        # Usuwamy wiersze, w których Open/High/Low/Close to NaN lub <= 0, oraz High < Low
        df = df.dropna(subset=["Open", "High", "Low", "Close"])
        df = df[(df["Open"] > 0) & (df["High"] > 0) & (df["Low"] > 0) & (df["Close"] > 0)]
        df = df[df["High"] >= df["Low"]]

        if df.empty:
            return None, STATUS_BRAK_DANYCH

        return df, None
    except Exception as exc:
        return None, f"{STATUS_BLAD_POBIERANIA}: {exc}"


def _clean_series(s: pd.Series) -> list:
    """Konwertuje serię Pandas na listę JSON-safe (None zamiast NaN)."""
    out = []
    for v in s:
        if pd.isna(v):
            out.append(None)
        else:
            out.append(round(float(v), 6))
    return out


def _build_candles(df: pd.DataFrame):
    """Zwraca candles dla ostatnich MAX_CANDLES świec.

    candles: lista [[time_ms, open, close, low, high], ...] – format wymagany
    przez ECharts (kolejność wartości nie zmieniana).
    """
    n = len(df)
    k = min(MAX_CANDLES, n)
    work = df.iloc[-k:]
    times = [int(work.index[i].timestamp() * 1000) for i in range(k)]
    opens = [round(float(x), 6) for x in work["Open"]]
    highs = [round(float(x), 6) for x in work["High"]]
    lows = [round(float(x), 6) for x in work["Low"]]
    closes = [round(float(x), 6) for x in work["Close"]]
    # ECharts candlestick: [time, open, close, low, high]
    return [[times[i], opens[i], closes[i], lows[i], highs[i]] for i in range(k)]


def analyze_instrument(
    instrument: dict,
    timeframe: str,
    run_id: str | None = None,
    generated_at: str | None = None,
) -> dict:
    """Analizuje jeden instrument dla danego interwału.

    Zwraca słownik zgodny z kontraktem JSON, w tym serie danych dla wykresu.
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
        "ema_65": None,
        "ema_107": None,
        "ema_200": None,
        "crossover_9_107": None,
        "crossover_9_200": None,
        "support_resistance_zones": [],
        "entry_sl_tp": {
            "direction": None,
            "entry": None,
            "sl": None,
            "tp": None,
            "risk_pct": None,
            "rr_ratio": None,
        },
        "candles": [],
        "ema_series": {"9": [], "65": [], "107": [], "200": []},
        "supertrend": {"value": [], "trend": [], "upper": [], "lower": []},
        "setup_ma": None,
        "run_id": run_id,
        "generated_at": generated_at,
        "timeframe": timeframe,
        "error": error,
    }

    if error is not None:
        # Określenie dokładnego statusu na podstawie komunikatu błędu
        if error.startswith(STATUS_BLAD_POBIERANIA):
            result["data_status"] = STATUS_BLAD_POBIERANIA
        else:
            result["data_status"] = STATUS_BRAK_DANYCH
        return result

    if df is None or df.empty:
        result["data_status"] = STATUS_BRAK_DANYCH
        return result

    n_bars = len(df)
    closes = df["Close"]
    result["last_close"] = round(float(closes.iloc[-1]), 6)
    result["last_close_date"] = str(df.index[-1].date())

    # --- Świece do wykresu (ostatnie MAX_CANDLES) ---
    result["candles"] = _build_candles(df)
    k = len(result["candles"])

    # --- EMA: 9, 65, 107, 200 (wartość ostatnia + serie per bar) ---
    ema_9 = calculate_ema(closes, 9)
    ema_65 = calculate_ema(closes, 65)
    ema_107 = calculate_ema(closes, 107)
    ema_200 = calculate_ema(closes, 200)

    result["ema_9"] = round(float(ema_9.iloc[-1]), 6) if n_bars >= 9 else None
    result["ema_65"] = round(float(ema_65.iloc[-1]), 6) if n_bars >= 65 else None
    result["ema_107"] = round(float(ema_107.iloc[-1]), 6) if n_bars >= 107 else None
    result["ema_200"] = round(float(ema_200.iloc[-1]), 6) if n_bars >= 200 else None

    result["ema_series"] = {
        "9": _clean_series(ema_9.iloc[-k:]),
        "65": _clean_series(ema_65.iloc[-k:]),
        "107": _clean_series(ema_107.iloc[-k:]),
        "200": _clean_series(ema_200.iloc[-k:]),
    }

    # --- SuperTrend ---
    st = supertrend(df, period=10, multiplier=3.0)
    result["supertrend"] = {
        "value": st["value"][-k:],
        "trend": st["trend"][-k:],
        "upper": st["upper"][-k:],
        "lower": st["lower"][-k:],
    }

    # --- Setup 3 średnich (przed wcześniejszym return dla braku EMA 200) ---
    try:
        result["setup_ma"] = analyze_setup_ma(
            df,
            timeframe=timeframe,
            zones=[],
            current_price=result["last_close"],
        )
    except Exception:
        result["setup_ma"] = None

    # Sprawdzenie czy jest wystarczająco historii do EMA 200
    if n_bars < MIN_BARS_FOR_EMA_200:
        result["data_status"] = STATUS_ZA_MALO_HISTORII
        # Mimo to obliczamy co się da (EMA 9 i 107 jeśli wystarczy)
        return result

    # Pełna analiza – wystarczająco danych
    result["data_status"] = STATUS_AKTUALNE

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
        )
        result["support_resistance_zones"] = zones
    except Exception:
        result["support_resistance_zones"] = []
    zones = result["support_resistance_zones"]

    # Aktualizuj setup_ma entry_sl_tp z rzeczywistymi strefami (jeśli sygnał LONG/SHORT)
    if result.get("setup_ma") and result["setup_ma"].get("signal") in ("LONG", "SHORT"):
        try:
            crossover = {"direction": result["setup_ma"]["signal"]}
            result["setup_ma"]["entry_sl_tp"] = compute_entry_sl_tp(
                df, zones, crossover, result["last_close"],
            )
        except Exception:
            pass

    # --- Entry / SL / TP (na podstawie sygnału EMA i rzeczywistych stref) ---
    signal = result["crossover_9_107"] or result["crossover_9_200"]
    result["entry_sl_tp"] = compute_entry_sl_tp(
        df, zones, signal, result["last_close"],
    )

    return result


def generate_all_data() -> dict:
    """Generuje dane dla wszystkich instrumentów i wszystkich interwałów.

    Zwraca strukturę z danymi per interwał.
    Każdy instrument i każdy interwał noszą identyczne run_id i generated_at,
    dzięki czemu wykres, sygnały i strefy pochodzą z tego samego przebiegu.
    """
    from datetime import datetime, timezone

    generated_at = datetime.now(timezone.utc).isoformat()
    run_id = generated_at  # jeden identyfikator całego przebiegu analizy

    output = {
        "generated_at": generated_at,
        "run_id": run_id,
        "timeframes": {},
    }

    for tf in TIMEFRAMES:
        tf_data = {
            "interval": tf,
            "run_id": run_id,
            "generated_at": generated_at,
            "instruments": [],
        }
        for inst in INSTRUMENTS:
            analysis = analyze_instrument(inst, tf, run_id=run_id, generated_at=generated_at)
            tf_data["instruments"].append(analysis)
        output["timeframes"][tf] = tf_data

    return output