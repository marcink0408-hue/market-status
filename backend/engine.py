"""Silnik sygnałów EMA 9/107 + SuperTrend 17/4 (H1): dane, baza Firebase, Telegram."""

from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
import os
import sys

import pandas as pd
import requests

from .config import (
    ATR_PERIOD,
    EMA_FAST,
    EMA_SLOW,
    FIREBASE_DATABASE_URL,
    FIREBASE_NODE,
    FIREBASE_WRITE_PREFIX,
    INSTRUMENTS,
    SL_ATR_MULT,
    SUPER_TREND_PERIOD,
    TP_RR,
)

from .strategy import (
    STATUS_BRAK_DANYCH,
    _supertrend,
    _wilder_atr,
    compute_signal,
    fetch_data,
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


def firebase_get(path: str):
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
        return None
    except Exception as exc:
        print(f"Błąd odczytu Firebase {path}: {exc}")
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
    """Buduje treść wiadomości Telegrama po polsku."""
    direction_pl = "KUPNA" if signal["direction"] == "LONG" else "SPRZEDAŻY"
    emoji = "🟢" if signal["direction"] == "LONG" else "🔴"
    name = instrument["name"]
    # czas świecy UTC -> Europe/Warsaw do wyświetlenia
    candle_time = signal["candle_time"]
    if candle_time.tzinfo is None:
        candle_time = candle_time.replace(tzinfo=timezone.utc)
    candle_warsaw = candle_time.astimezone(WARSAW_TZ)
    candle_str = candle_warsaw.strftime("%Y-%m-%d %H:%M %Z")
    price_name = name
    entry_txt = format_price(signal["entry"], price_name)
    sl_txt = format_price(signal["sl"], price_name)
    tp_txt = format_price(signal["tp"], price_name)
    return (
        f"{emoji} SYGNAŁ {direction_pl}\n"
        f"{name}, H1\n"
        f"Cena: {entry_txt}\n"
        f"SL: {sl_txt}\n"
        f"TP: {tp_txt}\n"
        f"RR 1:2\n"
        f"Czas świecy: {candle_str}"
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


def _find_all_signals(df: pd.DataFrame) -> list[dict]:
    """Skanuje wszystkie świece i zwraca sygnały LONG/SHORT z ich poziomami."""
    signals = []
    n = len(df)
    if n < max(EMA_SLOW, ATR_PERIOD, SUPER_TREND_PERIOD) + 2:
        return signals

    closes = df["Close"]
    ema_fast = closes.ewm(span=EMA_FAST, adjust=False).mean()
    ema_slow = closes.ewm(span=EMA_SLOW, adjust=False).mean()
    atr = _wilder_atr(df, ATR_PERIOD)
    st_value, st_trend, _ = _supertrend(df)

    for i in range(1, n):
        fast_curr = float(ema_fast.iloc[i])
        slow_curr = float(ema_slow.iloc[i])
        fast_prev = float(ema_fast.iloc[i - 1])
        slow_prev = float(ema_slow.iloc[i - 1])
        close = float(closes.iloc[i])
        st_t = int(st_trend.iloc[i])
        st_l = float(st_value.iloc[i])
        atr_v = float(atr.iloc[i])
        candle_time = df.index[i]

        if pd.isna(fast_curr) or pd.isna(slow_curr) or pd.isna(fast_prev) or pd.isna(slow_prev):
            continue
        if pd.isna(close) or pd.isna(atr_v) or pd.isna(st_l):
            continue

        direction = None
        if fast_curr > slow_curr and fast_prev <= slow_prev and st_t == 1 and close > st_l:
            direction = "LONG"
        elif fast_curr < slow_curr and fast_prev >= slow_prev and st_t == -1 and close < st_l:
            direction = "SHORT"

        if direction is None:
            continue

        risk = SL_ATR_MULT * atr_v
        entry = close
        if direction == "LONG":
            sl = entry - risk
            tp = entry + TP_RR * risk
        else:
            sl = entry + risk
            tp = entry - TP_RR * risk

        signals.append({
            "direction": direction,
            "entry": round(entry, 6),
            "sl": round(sl, 6),
            "tp": round(tp, 6),
            "rr": TP_RR,
            "candle_time": candle_time,
        })

    return signals
def run() -> None:
    """Główny punkt wejścia silnika."""
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "")
    chat_id = os.environ.get("TELEGRAM_CHAT_ID", "")
    have_telegram = bool(token and chat_id)

    now = _utc_now()
    three_hours_ago = now - timedelta(hours=3)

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
            }
            continue

        signal = compute_signal(df)
        instrument_data[symbol] = {
            "name": inst["name"],
            "group": inst["group"],
            "error": False,
            "df": df,
            "signal": signal,
            "last_candle_time": df.index[-1],
        }

    # --- Odczyt stanu z Firebase ---
    state_raw = firebase_get(f"{FIREBASE_WRITE_PREFIX}state")
    state = state_raw if isinstance(state_raw, dict) else {}
    first_run = not isinstance(state_raw, dict)

    # --- Historia 7 dni ---
    history_entries = []
    cutoff_7d = now - timedelta(days=7)

    for symbol, data in instrument_data.items():
        if data["error"]:
            continue
        df = data["df"]
        signals = _find_all_signals(df)
        for sig in signals:
            ct = sig["candle_time"]
            if ct.tzinfo is None:
                ct = ct.replace(tzinfo=timezone.utc)
            if ct < cutoff_7d:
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


    # --- Przetwarzanie sygnałów na Telegram (nowe świece niż stan) ---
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
            new_state = {
                "last_candle_time": _iso(df.index[-1]),
                "last_signal_time": _iso(signal["candle_time"]) if signal else None,
                "last_signal_direction": signal["direction"] if signal else None,
            }
            firebase_put(f"{FIREBASE_WRITE_PREFIX}state/{symbol}", new_state)
            continue

        if signal is None:
            new_state = {
                "last_candle_time": _iso(df.index[-1]),
                "last_signal_time": _iso(last_signal_state) if last_signal_state else None,
                "last_signal_direction": inst_state.get("last_signal_direction") if isinstance(inst_state, dict) else None,
            }
            firebase_put(f"{FIREBASE_WRITE_PREFIX}state/{symbol}", new_state)
            continue

        sig_time = signal["candle_time"]
        if sig_time.tzinfo is None:
            sig_time = sig_time.replace(tzinfo=timezone.utc)

        is_new_candle = last_candle_state is None or sig_time > last_candle_state

        if is_new_candle:
            if sig_time >= three_hours_ago:
                should_send = True
                if last_signal_state is not None and sig_time <= last_signal_state:
                    should_send = False
                if should_send:
                    telegram_messages.append((symbol, data, signal))

            new_state = {
                "last_candle_time": _iso(df.index[-1]),
                "last_signal_time": _iso(sig_time),
                "last_signal_direction": signal["direction"],
            }
            firebase_put(f"{FIREBASE_WRITE_PREFIX}state/{symbol}", new_state)
        else:
            new_state = {
                "last_candle_time": _iso(df.index[-1]) if last_candle_state is None else _iso(last_candle_state),
                "last_signal_time": _iso(last_signal_state) if last_signal_state else None,
                "last_signal_direction": inst_state.get("last_signal_direction") if isinstance(inst_state, dict) else None,
            }
            firebase_put(f"{FIREBASE_WRITE_PREFIX}state/{symbol}", new_state)

    # --- Wysyłka Telegrama (ponowienie w limicie 3 godzin) ---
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
            }
            continue

        ind = compute_indicators(data["df"])
        last_ind = ind["last"]
        sig = data["signal"]

        public_instruments[symbol] = {
            "name": data["name"],
            "group": data["group"],
            "price": last_ind["close"],
            "ema_fast": last_ind["ema_fast"],
            "ema_slow": last_ind["ema_slow"],
            "st_value": last_ind["st_value"],
            "st_trend": last_ind["st_trend"],
            "signal": sig["direction"] if sig else None,
            "signal_entry": sig["entry"] if sig else None,
            "signal_sl": sig["sl"] if sig else None,
            "signal_tp": sig["tp"] if sig else None,
            "signal_candle_time": _iso(sig["candle_time"]) if sig else None,
            "error": False,
            "status": "OK",
        }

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