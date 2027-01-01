"""Pobieranie danych, wskaźniki i sygnał EMA 9/107 + SuperTrend 17/4 (D1).

Logika sygnału (alignment):
- Układ LONG: SuperTrend wzrostowy (trend==1) i EMA9 > EMA107.
- Układ SHORT: SuperTrend spadkowy (trend==-1) i EMA9 < EMA107.
- Setup zaczyna się na pierwszej świecy, na której układ powstał po raz pierwszy
  (na poprzedniej go nie było). Kolejność przecięcia EMA i zmiany SuperTrend nie ma znaczenia.
- Filtry na świecę sygnału: |Close - Open| <= 2.0 × ATR oraz |EMA9 - EMA107| > 0.1 × ATR.
- Sygnał zapala się na pierwszej świecy spełniającej filtry: na świecy powstania układu
  lub jednej z 5 następnych, o ile układ trwa bez przerwy. Potem setup przepada.
- Jeden układ = najwyżej jeden sygnał.
- Wejście = close świecy sygnału, SL = 1.5 × ATR, TP = 2 × odległość SL.
"""

from datetime import datetime, timedelta, timezone

import pandas as pd
import yfinance as yf

from .config import (
    ATR_PERIOD,
    BODY_MULT,
    EMA_FAST,
    EMA_SLOW,
    GAP_MULT,
    INTERVAL,
    MIN_CANDLES,
    PERIOD,
    SIGNAL_WINDOW,
    SL_ATR_MULT,
    ST_FLIP_BUFFER_ATR,
    SUPER_TREND_MULT,
    SUPER_TREND_PERIOD,
    TP_RR,
)

STATUS_BRAK_DANYCH = "BRAK DANYCH"
MAX_FETCH_ATTEMPTS = 3

PRICE_4_DECIMALS = {"EURUSD", "EURPLN", "USDPLN"}


def fetch_data(provider_symbol: str) -> pd.DataFrame | None:
    now = datetime.now(timezone.utc)
    warsaw = None

    for attempt in range(MAX_FETCH_ATTEMPTS):
        try:
            ticker = yf.Ticker(provider_symbol)
            df = ticker.history(interval=INTERVAL, period=PERIOD)

            if df is None or df.empty:
                continue

            if len(df) < MIN_CANDLES:
                end = now
                start = end - timedelta(days=180)
                df2 = ticker.history(interval=INTERVAL, start=start, end=end)
                if df2 is not None and not df2.empty and len(df2) > len(df):
                    df = df2

            if df is None or df.empty or len(df) < MIN_CANDLES:
                continue

            df = df[["Open", "High", "Low", "Close"]].copy()
            df.index = pd.to_datetime(df.index)
            df = df[~df.index.duplicated(keep="first")]
            df = df.sort_index()
            df = df.dropna(subset=["Open", "High", "Low", "Close"])
            df = df[(df["Open"] > 0) & (df["High"] > 0) & (df["Low"] > 0) & (df["Close"] > 0)]
            df = df[df["High"] >= df["Low"]]

            # Tylko zamknięte świece: data świecy wcześniejsza niż dzisiejsza data w strefie rynku.
            if warsaw is None:
                from zoneinfo import ZoneInfo
                warsaw = ZoneInfo("Europe/Warsaw")
            today_warsaw = now.astimezone(warsaw).date()
            if df.index.tz is None:
                idx = df.index.tz_localize("UTC").tz_convert(warsaw)
            else:
                idx = df.index.tz_convert(warsaw)
            df = df[idx.date < today_warsaw]

            if len(df) < MIN_CANDLES:
                continue

            return df

        except Exception:
            pass

    return None


def _wilder_atr(df: pd.DataFrame, period: int = ATR_PERIOD) -> pd.Series:
    high = df["High"]
    low = df["Low"]
    close = df["Close"]
    prev_close = close.shift(1)
    tr = pd.concat(
        [high - low, (high - prev_close).abs(), (low - prev_close).abs()], axis=1
    ).max(axis=1)
    return tr.ewm(alpha=1.0 / period, adjust=False).mean()


def _supertrend(df: pd.DataFrame, period: int = SUPER_TREND_PERIOD, mult: float = SUPER_TREND_MULT):
    atr = _wilder_atr(df, period)
    hl2 = (df["High"] + df["Low"]) / 2.0
    upper_raw = hl2 + mult * atr
    lower_raw = hl2 - mult * atr

    n = len(df)
    upper = [0.0] * n
    lower = [0.0] * n
    trend = [0] * n
    st = [0.0] * n

    for i in range(n):
        if i == 0:
            upper[i] = float(upper_raw.iloc[i])
            lower[i] = float(lower_raw.iloc[i])
            trend[i] = 1
            st[i] = lower[i]
            continue

        prev_close = float(df["Close"].iloc[i - 1])
        prev_upper = upper[i - 1]
        prev_lower = lower[i - 1]
        prev_trend = trend[i - 1]

        curr_upper = float(upper_raw.iloc[i])
        curr_lower = float(lower_raw.iloc[i])

        if prev_close > prev_upper:
            upper[i] = curr_upper
        else:
            upper[i] = min(curr_upper, prev_upper)

        if prev_close < prev_lower:
            lower[i] = curr_lower
        else:
            lower[i] = max(curr_lower, prev_lower)

        curr_close = float(df["Close"].iloc[i])
        atr_v = float(atr.iloc[i])
        buffer = ST_FLIP_BUFFER_ATR * atr_v

        if prev_trend == 1:
            # Wzrostowy -> spadkowy dopiero gdy close < dolna - bufor * ATR
            if curr_close < prev_lower - buffer:
                trend[i] = -1
                st[i] = upper[i]
            else:
                trend[i] = 1
                st[i] = lower[i]
        else:
            # Spadkowy -> wzrostowy dopiero gdy close > górna + bufor * ATR
            if curr_close > prev_upper + buffer:
                trend[i] = 1
                st[i] = lower[i]
            else:
                trend[i] = -1
                st[i] = upper[i]

    return (
        pd.Series(st, index=df.index),
        pd.Series(trend, index=df.index),
        pd.Series(st, index=df.index),
    )


def compute_indicators(df: pd.DataFrame) -> dict:
    closes = df["Close"]
    ema_fast = closes.ewm(span=EMA_FAST, adjust=False).mean()
    ema_slow = closes.ewm(span=EMA_SLOW, adjust=False).mean()
    atr = _wilder_atr(df, ATR_PERIOD)
    st_value, st_trend, st_line = _supertrend(df)

    last = {
        "close": float(closes.iloc[-1]),
        "open": float(df["Open"].iloc[-1]),
        "ema_fast": float(ema_fast.iloc[-1]),
        "ema_slow": float(ema_slow.iloc[-1]),
        "atr": float(atr.iloc[-1]),
        "st_value": float(st_value.iloc[-1]),
        "st_trend": int(st_trend.iloc[-1]),
        "candle_time": df.index[-1],
    }
    prev = {
        "ema_fast": float(ema_fast.iloc[-2]),
        "ema_slow": float(ema_slow.iloc[-2]),
        "st_trend": int(st_trend.iloc[-2]),
    }
    return {"last": last, "prev": prev}


def _setup_direction(close, fast, slow, st_trend, st_line) -> str | None:
    """Kierunek układu na danej świecy: LONG, SHORT lub None."""
    if st_trend == 1 and fast > slow and close > st_line:
        return "LONG"
    if st_trend == -1 and fast < slow and close < st_line:
        return "SHORT"
    return None


def _scan_setups(df, ema_fast, ema_slow, atr, st_value, st_trend):
    """Etykietuje każdą świecę kierunkiem trwającego układu i indeksem jego początku."""
    n = len(df)
    active = [None] * n
    setup_start = [None] * n
    current_setup_dir = None
    setup_start_idx = None
    closes = df["Close"]

    for i in range(n):
        fast_curr = float(ema_fast.iloc[i])
        slow_curr = float(ema_slow.iloc[i])
        close_curr = float(closes.iloc[i])
        st_t = int(st_trend.iloc[i])
        st_l = float(st_value.iloc[i])
        atr_v = float(atr.iloc[i])

        if pd.isna(fast_curr) or pd.isna(slow_curr) or pd.isna(close_curr) or pd.isna(atr_v) or pd.isna(st_l):
            active[i] = None
            continue

        dir_now = _setup_direction(close_curr, fast_curr, slow_curr, st_t, st_l)

        if dir_now is None:
            current_setup_dir = None
            setup_start_idx = None
            active[i] = None
            continue

        if current_setup_dir is None:
            current_setup_dir = dir_now
            setup_start_idx = i
            setup_start[i] = i
        elif current_setup_dir != dir_now:
            current_setup_dir = dir_now
            setup_start_idx = i
            setup_start[i] = i

        active[i] = current_setup_dir

    return active, setup_start


def compute_signal(df: pd.DataFrame) -> dict | None:
    """Zwraca sygnał dla ostatniej zamkniętej świecy (lub None).

    Sygnał może wynikać wyłącznie z setupu (nowy układ + filtry),
    nigdy z samego położenia EMA ani kierunku SuperTrend.
    Warunki:
    - układ musi być aktywny na ostatniej zamkniętej świecy (bez przerwy),
    - sygnał powstał na jednej z ostatnich SIGNAL_WINDOW zamkniętych świec,
    - filtry (body, gap) muszą przejść na świecy sygnału.
    Zwraca pole signal_age (wiek w świecach, 0 = ostatnia zamknięta).
    """
    if len(df) < max(EMA_SLOW, ATR_PERIOD, SUPER_TREND_PERIOD) + 2:
        return None

    closes = df["Close"]
    opens = df["Open"]
    ema_fast = closes.ewm(span=EMA_FAST, adjust=False).mean()
    ema_slow = closes.ewm(span=EMA_SLOW, adjust=False).mean()
    atr = _wilder_atr(df, ATR_PERIOD)
    st_value, st_trend, _ = _supertrend(df)

    active, setup_start = _scan_setups(df, ema_fast, ema_slow, atr, st_value, st_trend)

    n = len(df)

    # Układ musi trwać nadal na ostatniej zamkniętej świecy.
    last_dir = active[n - 1]
    if last_dir is None:
        return None
    last_sidx = setup_start[n - 1]
    if last_sidx is None:
        return None

    # Szukaj najnowszej świecy sygnału w oknie SIGNAL_WINDOW od końca.
    for i in range(n - 1, max(n - 1 - SIGNAL_WINDOW, last_sidx) - 1, -1):
        if active[i] != last_dir:
            continue
        if setup_start[i] != last_sidx:
            continue
        if i - last_sidx > SIGNAL_WINDOW:
            continue
        body = abs(float(closes.iloc[i]) - float(opens.iloc[i]))
        atr_v = float(atr.iloc[i])
        gap = abs(float(ema_fast.iloc[i]) - float(ema_slow.iloc[i]))
        if body > BODY_MULT * atr_v:
            continue
        if gap <= GAP_MULT * atr_v:
            continue
        entry = float(closes.iloc[i])
        risk = SL_ATR_MULT * atr_v
        if last_dir == "LONG":
            sl = entry - risk
            tp = entry + TP_RR * risk
        else:
            sl = entry + risk
            tp = entry - TP_RR * risk
        signal_age = (n - 1) - i  # 0 = ostatnia zamknięta świeca
        return {
            "direction": last_dir,
            "entry": round(entry, 6),
            "sl": round(sl, 6),
            "tp": round(tp, 6),
            "rr": TP_RR,
            "candle_time": df.index[i],
            "ema_fast": round(float(ema_fast.iloc[i]), 6),
            "ema_slow": round(float(ema_slow.iloc[i]), 6),
            "st_trend": int(st_trend.iloc[i]),
            "st_line": round(float(st_value.iloc[i]), 6),
            "atr": round(atr_v, 6),
            "setup_start": df.index[last_sidx],
            "signal_age": signal_age,
        }

    return None


def find_all_signals(df: pd.DataFrame) -> list[dict]:
    """Zwraca sygnały historyczne (do budowy historii 30 dni).

    Jeden sygnał na setup — pierwszy który przechodzi filtry w oknie SIGNAL_WINDOW.
    """
    if len(df) < max(EMA_SLOW, ATR_PERIOD, SUPER_TREND_PERIOD) + 2:
        return []

    closes = df["Close"]
    opens = df["Open"]
    ema_fast = closes.ewm(span=EMA_FAST, adjust=False).mean()
    ema_slow = closes.ewm(span=EMA_SLOW, adjust=False).mean()
    atr = _wilder_atr(df, ATR_PERIOD)
    st_value, st_trend, _ = _supertrend(df)

    active, setup_start = _scan_setups(df, ema_fast, ema_slow, atr, st_value, st_trend)

    signals = []
    n = len(df)
    last_setup_key = None  # (direction, setup_start_idx) już obsłużony

    for i in range(n):
        dir_now = active[i]
        if dir_now is None:
            last_setup_key = None
            continue
        sidx = setup_start[i]
        if sidx is None:
            last_setup_key = None
            continue
        if i - sidx > SIGNAL_WINDOW:
            continue

        setup_key = (dir_now, sidx)
        if setup_key == last_setup_key:
            # Jeden układ = najwyżej jeden sygnał.
            continue

        body = abs(float(closes.iloc[i]) - float(opens.iloc[i]))
        atr_v = float(atr.iloc[i])
        gap = abs(float(ema_fast.iloc[i]) - float(ema_slow.iloc[i]))
        if body > BODY_MULT * atr_v:
            continue
        if gap <= GAP_MULT * atr_v:
            continue

        # Sygnał zapala się na tej świecy.
        last_setup_key = setup_key
        entry = float(closes.iloc[i])
        risk = SL_ATR_MULT * atr_v
        if dir_now == "LONG":
            sl = entry - risk
            tp = entry + TP_RR * risk
        else:
            sl = entry + risk
            tp = entry - TP_RR * risk
        signals.append({
            "direction": dir_now,
            "entry": round(entry, 6),
            "sl": round(sl, 6),
            "tp": round(tp, 6),
            "rr": TP_RR,
            "candle_time": df.index[i],
            "ema_fast": round(float(ema_fast.iloc[i]), 6),
            "ema_slow": round(float(ema_slow.iloc[i]), 6),
            "st_trend": int(st_trend.iloc[i]),
            "st_line": round(float(st_value.iloc[i]), 6),
            "atr": round(atr_v, 6),
            "setup_start": df.index[sidx],
        })

    return signals


def format_price(value: float | None, instrument_name: str) -> str:
    if value is None:
        return "—"
    if instrument_name in PRICE_4_DECIMALS:
        return f"{value:.4f}"
    return f"{value:.2f}"