"""Silnik sygnałów EMA 9/107 + SuperTrend 17/4 (D1): dane, baza Firebase, Telegram."""

from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
import os
import sys

import pandas as pd
import requests

from .config import (
    FIREBASE_DATABASE_URL,
    FIREBASE_NODE,
    FIREBASE_STATE_PREFIX,
    FIREBASE_WRITE_PREFIX,
    HISTORY_DAYS,
    INSTRUMENTS,
    SL_ATR_MULT,
    SUPER_TREND_PERIOD,
    TELEGRAM_END_HOUR,
    TELEGRAM_START_HOUR,
    TP_RR,
)

from .strategy import (
    STATUS_BRAK_DANYCH,
    _supertrend,
    _wilder_atr,
    compute_indicators,
    compute_signal,
    fetch_data,
    find_all_signals,
    format_price,
)

FIREBASE_ROOT = FIREBASE_DATABASE_URL.rstrip("/")
TELEGRAM_API = "https://api.telegram.org/bot{token}/sendMessage"
WARSAW_TZ = ZoneInfo("Europe/Warsaw")

# Instrumenty z 4 miejscami po przecinku
PRICE_4_NAMES = {"EURUSD", "EURPLN", "USDPLN"}

# --- Firebase REST helpers ---

def _firebase_url(path: str) -> str:
    return f"{FIREBASE_ROOT}/{path}.json"


def require_market_status_path(path: str) -> None:
    """Rzuca wyjątek jeśli ścieżka zapisu nie zaczyna się od marketStatus/."""
    if not path.startswith(FIREBASE_WRITE_PREFIX):
        raise ValueError(f"Niedozwolona ścieżka zapisu: {path} (dozwolone tylko {FIREBASE_WRITE_PREFIX}*)")


def firebase_get(path: str, raise_on_error: bool = False):
    """GET z Firebase Realtime Database. Zwraca dict lub None."""
    url = _firebase_url(path)
    try:
        resp = requests.get(url, timeout=20)
        if resp.status_code == 401:
            print("Brak dostępu do Firebase, sprawdź reguły dla marketStatus")
            return None
        if resp.status_code == 404:
            return None
        resp.raise_for_status()
        data = resp.json()
        return data if data is not None else None
    except requests.exceptions.HTTPError as exc:
        if exc.response is not None and exc.response.status_code == 401:
            print("Brak dostępu do Firebase, sprawdź reguły dla marketStatus")
        if raise_on_error:
            raise
        return None
    except Exception as exc:
        print(f"Błąd odczytu Firebase {path}: {exc}")
        if raise_on_error:
            raise
        return None


def firebase_put(path: str, data) -> bool:
    """PUT do Firebase. Ścieżka musi zaczynać się od marketStatus/. Nic w korzeniu."""
    require_market_status_path(path)
    url = _firebase_url(path)
    try:
        resp = requests.put(url, json=data, timeout=20)
        if resp.status_code == 401:
            print("Brak dostępu do Firebase, sprawdź reguły dla marketStatus")
            return False
        resp.raise_for_status()
        return True
    except requests.exceptions.HTTPError as exc:
        if exc.response is not None and exc.response.status_code == 401:
            print("Brak dostępu do Firebase, sprawdź reguły dla marketStatus")
        print(f"Błąd zapisu Firebase {path}: {exc}")
        return False
    except Exception as exc:
        print(f"Błąd zapisu Firebase {path}: {exc}")
        return False


def telegram_send(token: str, chat_id: str, text: str) -> bool:
    """Wysyła wiadomość przez Telegrama. Zwraca True przy sukcesie."""
    url = TELEGRAM_API.format(token=token)
    payload = {"chat_id": chat_id, "text": text, "parse_mode": "HTML"}
    try:
        resp = requests.post(url, json=payload, timeout=20)
        if resp.status_code == 401:
            print("Błąd Telegrama: nieprawidłowy token bota")
            return False
        resp.raise_for_status()
        return True
    except Exception as exc:
        print(f"Błąd wysyłki Telegrama: {exc}")
        return False


def telegram_message(signal: dict, instrument: dict) -> str:
    """Buduje treść wiadomości Telegrama po polsku (D1)."""
    direction_pl = "KUPNA" if signal["direction"] == "LONG" else "SPRZEDAŻY"
    emoji = "🟢" if signal["direction"] == "LONG" else "🔴"
    name = instrument["name"]
    # czas świecy UTC -> Europe/Warsaw do wyświetlenia (tylko data)
    candle_time = signal["candle_time"]
    if candle_time.tzinfo is None:
        candle_time = candle_time.replace(tzinfo=timezone.utc)
    candle_warsaw = candle_time.astimezone(WARSAW_TZ)
    candle_str = candle_warsaw.strftime("%Y-%m-%d")
    price_name = name
    entry_txt = format_price(signal["entry"], price_name)
    sl_txt = format_price(signal["sl"], price_name)
    tp_txt = format_price(signal["tp"], price_name)
    return (
        f"{emoji} SYGNAŁ {direction_pl}\n"
        f"{name}, D1\n"
        f"Cena: {entry_txt}\n"
        f"SL: {sl_txt}\n"
        f"TP: {tp_txt}\n"
        f"RR 1:2\n"
        f"Data świecy: {candle_str}"
    )


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(dt: datetime) -> str:
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    else:
        dt = dt.astimezone(timezone.utc)
    return dt.isoformat()


def _parse_iso(s: str | None) -> datetime | None:
    if not s:
        return None
    try:
        dt = datetime.fromisoformat(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except Exception:
        return None


def compute_trend(df: pd.DataFrame) -> str:
    """Zwraca 'UKŁAD LONG', 'UKŁAD SHORT' lub 'BRAK UKŁADU' dla ostatniej świecy."""
    from .strategy import _setup_direction

    ind = compute_indicators(df)
    last = ind["last"]
    direction = _setup_direction(
        last["close"], last["ema_fast"], last["ema_slow"],
        last["st_trend"], last["st_value"],
    )
    if direction == "LONG":
        return "UKŁAD LONG"
    if direction == "SHORT":
        return "UKŁAD SHORT"
    return "BRAK UKŁADU"



def run() -> None:
    """Główny punkt wejścia silnika (D1)."""
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "")
    chat_id = os.environ.get("TELEGRAM_CHAT_ID", "")
    have_telegram = bool(token and chat_id)

    now = _utc_now()
    warsaw = ZoneInfo("Europe/Warsaw")
    now_warsaw = now.astimezone(warsaw)
    in_telegram_window = TELEGRAM_START_HOUR <= now_warsaw.hour < TELEGRAM_END_HOUR

    # Pobierz dane i wyznacz sygnały dla wszystkich instrumentów
    instrument_data = {}
    for inst in INSTRUMENTS:
        symbol = inst["symbol"]
        df = fetch_data(inst["provider_symbol"])
        if df is None:
            instrument_data[symbol] = {
                "name": inst["name"],
                "group": inst["group"],
                "error": True,
                "df": None,
                "signal": None,
                "trend": "BRAK UKŁADU",
            }
            continue

        signal = compute_signal(df)
        trend = compute_trend(df)
        instrument_data[symbol] = {
            "name": inst["name"],
            "group": inst["group"],
            "error": False,
            "df": df,
            "signal": signal,
            "trend": trend,
            "last_candle_time": df.index[-1],
        }

    # --- Odczyt stanu z Firebase (marketStatus/state_d1) ---
    try:
        state_raw = firebase_get(f"{FIREBASE_STATE_PREFIX}", raise_on_error=True)
    except Exception:
        print("BŁĄD: Nie można odczytać stanu z Firebase (marketStatus/state_d1).")
        sys.exit(1)
    state = state_raw if isinstance(state_raw, dict) else {}
    first_run = state_raw is None

    # --- Historia 30 dni ---
    history_entries = []
    cutoff = now - timedelta(days=HISTORY_DAYS)

    for symbol, data in instrument_data.items():
        if data["error"]:
            continue
        df = data["df"]
        signals = find_all_signals(df)
        for sig in signals:
            ct = sig["candle_time"]
            if ct.tzinfo is None:
                ct = ct.replace(tzinfo=timezone.utc)
            if ct < cutoff:
                continue
            history_entries.append({
                "instrument": data["name"],
                "type": "KUPUJ" if sig["direction"] == "LONG" else "SPRZEDAJ",
                "candle_time": _iso(ct),
                "entry": sig["entry"],
                "sl": sig["sl"],
                "tp": sig["tp"],
            })

    # Usuń duplikaty
    seen = set()
    unique_history = []
    for h in history_entries:
        key = (h["instrument"], h["candle_time"], h["type"])
        if key not in seen:
            seen.add(key)
            unique_history.append(h)


    # --- Przetwarzanie sygnałów na Telegram ---
    telegram_messages = []

    for symbol, data in instrument_data.items():
        if data["error"]:
            continue

        inst_state = state.get(symbol, {}) if isinstance(state, dict) else {}
        last_candle_state = _parse_iso(inst_state.get("last_candle_time")) if isinstance(inst_state, dict) else None
        last_signal_state = _parse_iso(inst_state.get("last_signal_time")) if isinstance(inst_state, dict) else None

        df = data["df"]
        signal = data["signal"]

        if first_run:
            # Pierwsze uruchomienie: brak węzła, bez wysyłki, tylko zapis stanu
            new_state = {
                "last_candle_time": _iso(df.index[-1]),
                "last_signal_time": _iso(signal["candle_time"]) if signal else None,
                "last_signal_direction": signal["direction"] if signal else None,
            }
            firebase_put(f"{FIREBASE_STATE_PREFIX}{symbol}", new_state)
            continue

        if signal is None:
            new_state = {
                "last_candle_time": _iso(df.index[-1]),
                "last_signal_time": _iso(last_signal_state) if last_signal_state else None,
                "last_signal_direction": inst_state.get("last_signal_direction") if isinstance(inst_state, dict) else None,
            }
            firebase_put(f"{FIREBASE_STATE_PREFIX}{symbol}", new_state)
            continue

        sig_time = signal["candle_time"]
        if sig_time.tzinfo is None:
            sig_time = sig_time.replace(tzinfo=timezone.utc)

        is_new_candle = last_candle_state is None or sig_time > last_candle_state

        if is_new_candle:
            # Sygnał tylko z ostatniej zamkniętej świecy, raz, w oknie 07:00-22:00 Warsaw
            if in_telegram_window:
                if last_signal_state is None or sig_time > last_signal_state:
                    telegram_messages.append((symbol, data, signal))

            new_state = {
                "last_candle_time": _iso(df.index[-1]),
                "last_signal_time": _iso(sig_time),
                "last_signal_direction": signal["direction"],
            }
            firebase_put(f"{FIREBASE_STATE_PREFIX}{symbol}", new_state)
        else:
            new_state = {
                "last_candle_time": _iso(df.index[-1]) if last_candle_state is None else _iso(last_candle_state),
                "last_signal_time": _iso(last_signal_state) if last_signal_state else None,
                "last_signal_direction": inst_state.get("last_signal_direction") if isinstance(inst_state, dict) else None,
            }
            firebase_put(f"{FIREBASE_STATE_PREFIX}{symbol}", new_state)

    # --- Wysyłka Telegrama ---
    if have_telegram:
        for symbol, data, signal in telegram_messages:
            text = telegram_message(signal, data)
            ok = False
            for attempt in range(3):
                ok = telegram_send(token, chat_id, text)
                if ok:
                    break
            if not ok:
                print(f"Nie udało się wysłać sygnału Telegrama dla {symbol} po 3 próbach")

    # --- Zapis do Firebase (public) ---
    from .strategy import compute_indicators

    public_instruments = {}
    for symbol, data in instrument_data.items():
        if data["error"]:
            public_instruments[symbol] = {
                "name": data["name"],
                "group": data["group"],
                "error": True,
                "status": STATUS_BRAK_DANYCH,
                "trend": "BRAK UKŁADU",
            }
            continue

        public_instruments[symbol] = {
            "name": data["name"],
            "group": data["group"],
            "price": None,
            "ema_fast": None,
            "ema_slow": None,
            "st_value": None,
            "st_trend": None,
            "signal": data["signal"]["direction"] if data["signal"] else None,
            "signal_entry": data["signal"]["entry"] if data["signal"] else None,
            "signal_sl": data["signal"]["sl"] if data["signal"] else None,
            "signal_tp": data["signal"]["tp"] if data["signal"] else None,
            "signal_candle_time": _iso(data["signal"]["candle_time"]) if data["signal"] else None,
            "signal_age": data["signal"]["signal_age"] if data["signal"] else None,
            "trend": data["trend"],
            "error": False,
            "status": "OK",
        }

    # Wypełnij wskaźniki z compute_indicators (bez zaokrąglania w bazie)
    for symbol, data in instrument_data.items():
        if data["error"]:
            continue
        ind = compute_indicators(data["df"])
        last_ind = ind["last"]
        public_instruments[symbol]["price"] = last_ind["close"]
        public_instruments[symbol]["ema_fast"] = last_ind["ema_fast"]
        public_instruments[symbol]["ema_slow"] = last_ind["ema_slow"]
        public_instruments[symbol]["st_value"] = last_ind["st_value"]
        public_instruments[symbol]["st_trend"] = last_ind["st_trend"]

    public_payload = {
        "updated_at": _iso(now),
        "instruments": public_instruments,
        "history": unique_history,
    }
    ok = firebase_put(f"{FIREBASE_WRITE_PREFIX}public", public_payload)

    # Policz instrumenty z danymi i z błędami
    ok_count = sum(1 for d in instrument_data.values() if not d["error"])
    err_count = sum(1 for d in instrument_data.values() if d["error"])

    if not ok:
        print("BŁĄD: Nie udało się zapisać danych do Firebase (marketStatus/public)")
        sys.exit(1)

    if ok_count == 0:
        print("BŁĄD: Brak danych dla wszystkich instrumentów")
        sys.exit(1)

    print(
        f"Engine zakończono o {_iso(now)}. "
        f"Instrumenty z danymi: {ok_count}, z błędami: {err_count}, "
        f"sygnały w historii: {len(unique_history)}, "
        f"sygnały Telegram: {len(telegram_messages)}. "
        f"Zapisano do marketStatus/public."
    )


if __name__ == "__main__":
    run()