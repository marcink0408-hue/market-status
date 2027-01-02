"""Silnik przecięć EMA 10/20 na D1 (Market Status).

Pobiera dane z Yahoo Finance (interval 1d, period 1y), liczy EMA 10 i EMA 20,
wykrywa przecięcia LONG/SHORT i określa, czy są świeże (max 3 dni wstecz,
w strefie danego rynku). Jeden instrument = jeden wynik; błąd pobrania =
"BRAK DANYCH" dla tego instrumentu, reszta działa niezależnie.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pandas as pd
import yfinance as yf

INTERVAL = "1d"
PERIOD = "1y"
EMA_FAST = 10
EMA_SLOW = 20
FRESH_DAYS = 3
MAX_FETCH_ATTEMPTS = 3
STATUS_BRAK_DANYCH = "BRAK DANYCH"

WARSAW_TZ = ZoneInfo("Europe/Warsaw")

DIRECTION_LONG = "LONG"
DIRECTION_SHORT = "SHORT"

TREND_WZROSTOWY = "WZROSTOWY"
TREND_SPADKOWY = "SPADKOWY"


def _clean_tz_naive(idx) -> pd.DatetimeIndex:
    """Zwraca indeks pozbawiony informacji o strefie czasowej (UTC naive)."""
    if idx.tz is not None:
        return idx.tz_convert("UTC").tz_localize(None)
    return idx


def fetch_daily(provider_symbol: str) -> pd.DataFrame | None:
    """Pobiera dzienne dane OHLC z Yahoo Finance (max 3 próby).

    Zwraca DataFrame z kolumnami Open, High, Low, Close, indeksem DatetimeIndex
    UTC-naive, zawierającym tylko zamknięte świece (data wcześniejsza niż
    dzisiaj w Europe/Warsaw). Zwraca None przy błędzie / braku danych.
    """
    now_utc = datetime.now(WARSAW_TZ).astimezone(ZoneInfo("UTC"))
    today_warsaw = now_utc.astimezone(WARSAW_TZ).date()

    for _ in range(MAX_FETCH_ATTEMPTS):
        try:
            ticker = yf.Ticker(provider_symbol)
            df = ticker.history(interval=INTERVAL, period=PERIOD)
            if df is None or df.empty:
                continue

            df = df[["Open", "High", "Low", "Close"]].copy()
            df.index = pd.to_datetime(df.index)
            df = df[~df.index.duplicated(keep="first")]
            df = df.sort_index()
            df = df.dropna(subset=["Open", "High", "Low", "Close"])
            df = df[(df["Open"] > 0) & (df["High"] > 0) & (df["Low"] > 0) & (df["Close"] > 0)]
            df = df[df["High"] >= df["Low"]]

            # Tylko zamknięte świece: data świecy wcześniejsza niż dzisiaj w Warszawie.
            if df.index.tz is not None:
                idx = df.index.tz_convert(WARSAW_TZ)
            else:
                idx = df.index.tz_localize("UTC").tz_convert(WARSAW_TZ)
            df = df[idx.date < today_warsaw]

            if len(df) < EMA_SLOW + 2:
                continue

            df.index = _clean_tz_naive(df.index)
            return df

        except Exception:
            continue

    return None


def compute_ema(df: pd.DataFrame) -> tuple[pd.Series, pd.Series]:
    """Liczy EMA 10 i EMA 20 (ewm span=N, adjust=False) z ceny zamknięcia."""
    closes = df["Close"]
    ema_fast = closes.ewm(span=EMA_FAST, adjust=False).mean()
    ema_slow = closes.ewm(span=EMA_SLOW, adjust=False).mean()
    return ema_fast, ema_slow


def analyze_instrument(provider_symbol: str) -> dict:
    """Zwraca słownik z analizą dla jednego instrumentu.

    Klucze:
      - status: "OK" lub "BRAK DANYCH"
      - trend: "WZROSTOWY" / "SPADKOWY" / None
      - cross: "LONG" / "SHORT" / None (przecięcie na ostatniej świecy)
      - cross_date: data przecięcia (datetime) lub None
      - cross_fresh: czy przecięcie jest świeże (<= 3 dni) czy None
      - last_candle: data ostatniej świecy (datetime)
      - close: cena zamknięcia ostatniej świecy
    """
    result = {
        "status": STATUS_BRAK_DANYCH,
        "trend": None,
        "cross": None,
        "cross_date": None,
        "cross_fresh": None,
        "last_candle": None,
        "close": None,
    }

    df = fetch_daily(provider_symbol)
    if df is None or len(df) < EMA_SLOW + 2:
        return result

    ema_fast, ema_slow = compute_ema(df)
    closes = df["Close"]

    last_ema_fast = float(ema_fast.iloc[-1])
    last_ema_slow = float(ema_slow.iloc[-1])
    prev_ema_fast = float(ema_fast.iloc[-2])
    prev_ema_slow = float(ema_slow.iloc[-2])

    trend = TREND_WZROSTOWY if last_ema_fast > last_ema_slow else TREND_SPADKOWY
    result["trend"] = trend
    result["last_candle"] = df.index[-1]
    result["close"] = float(closes.iloc[-1])

    # Przecięcie na ostatniej zamkniętej świecy.
    cross = None
    if last_ema_fast > last_ema_slow and prev_ema_fast <= prev_ema_slow:
        cross = DIRECTION_LONG
    elif last_ema_fast < last_ema_slow and prev_ema_fast >= prev_ema_slow:
        cross = DIRECTION_SHORT

    if cross is not None:
        cross_date = df.index[-1]
        today_warsaw = datetime.now(WARSAW_TZ).date()
        candle_warsaw = cross_date.astimezone(WARSAW_TZ).date() if cross_date.tzinfo else cross_date
        fresh = (today_warsaw - candle_warsaw).days <= FRESH_DAYS
        result["cross"] = cross
        result["cross_date"] = cross_date
        result["cross_fresh"] = fresh
        result["status"] = "OK"
    else:
        result["status"] = "OK"

    return result