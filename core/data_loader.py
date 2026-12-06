"""Pobieranie i czyszczenie danych D1 z yfinance.

Wszystkie operacje na ramce pandas sa zgodne z pandas 2.x i 3.x:
brak wycofanych argumentow (fillna(method=...), inplace=True, itp.).
"""

from __future__ import annotations

import os
import warnings
from datetime import datetime, timezone
from typing import Optional, Tuple

import pandas as pd
import yfinance as yf

from .config import MIN_BARS, MAX_DATA_AGE_DAYS

# Wycisz ostrzezenia yfinance/pandas (FutureWarning, Pandas4Warning) przy pobieraniu D1.
warnings.filterwarnings("ignore", category=FutureWarning, module="yfinance")
warnings.filterwarnings("ignore", category=FutureWarning, module="pandas")

CACHE_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data_cache")


def _cache_path(symbol: str) -> str:
    os.makedirs(CACHE_DIR, exist_ok=True)
    return os.path.join(CACHE_DIR, f"{symbol}_D1.csv")


def _clean_ohlc(df: pd.DataFrame) -> pd.DataFrame:
    """Spłaszcza MultiIndex, normalizuje kolumny, indeks UTC bez strefy,
    sortuje, deduplikuje, usuwa NaN, naprawia drobne naruszenia high/low."""
    if df is None or df.empty:
        return df

    # Spłaszcz MultiIndex kolumn (yfinance zwraca (ticker, pole) lub (pole, ticker) dla jednego tickera)
    if isinstance(df.columns, pd.MultiIndex):
        # Wybierz poziom, którego wartości zawierają open/high/low/close (bez względu na wielkość liter)
        ohlc_level = None
        for level in range(df.columns.nlevels):
            vals = [str(v).lower() for v in df.columns.get_level_values(level)]
            if any(v in ("open", "high", "low", "close", "adj close", "adj_close") for v in vals):
                ohlc_level = level
                break
        if ohlc_level is not None:
            df.columns = df.columns.get_level_values(ohlc_level)
        else:
            df.columns = df.columns.get_level_values(0)

    # Normalizuj nazwy kolumn do lowercase
    col_map = {}
    for c in df.columns:
        cl = str(c).lower()
        if cl in ("open", "high", "low", "close", "adj close", "adj_close"):
            col_map[c] = cl.replace(" ", "_")
    df = df.rename(columns=col_map)

    required = {"open", "high", "low", "close"}
    missing = required - set(df.columns)
    if missing:
        return df

    df = df[["open", "high", "low", "close"]].copy()

    # Indeks UTC bez strefy
    if isinstance(df.index, pd.DatetimeIndex):
        if df.index.tz is not None:
            df.index = df.index.tz_convert("UTC").tz_localize(None)
    else:
        df.index = pd.to_datetime(df.index).tz_localize(None)

    # Sortowanie, deduplikacja, usuniecie NaN
    df = df.sort_index()
    df = df[~df.index.duplicated(keep="last")]
    df = df.dropna(subset=["open", "high", "low", "close"])

    if df.empty:
        return df

    # Napraw drobne naruszenia high/low (<= 0.1 * ATR)
    atr = _wilder_atr(df, 14)
    atr_series = atr.reindex(df.index).ffill().bfill()

    mask_minor = (df["high"] < df[["open", "close"]].max(axis=1)) & (
        (df[["open", "close"]].max(axis=1) - df["high"]) <= 0.1 * atr_series
    )
    mask_minor |= (df["low"] > df[["open", "close"]].min(axis=1)) & (
        (df["low"] - df[["open", "close"]].min(axis=1)) <= 0.1 * atr_series
    )
    df.loc[mask_minor, "high"] = df.loc[mask_minor, ["high", "open", "close"]].max(axis=1)
    df.loc[mask_minor, "low"] = df.loc[mask_minor, ["low", "open", "close"]].min(axis=1)

    # Usun wiersze z wiekszym naruszeniem (high < max(open,close) lub low > min(open,close)
    # po uwzglednieniu bufora, lub high <= low)
    max_oc = df[["open", "close"]].max(axis=1)
    min_oc = df[["open", "close"]].min(axis=1)
    bad = (df["high"] < max_oc) | (df["low"] > min_oc) | (df["high"] <= df["low"])
    df = df[~bad]

    return df


def _wilder_atr(df: pd.DataFrame, period: int = 14) -> pd.Series:
    high = df["high"]
    low = df["low"]
    close = df["close"]
    prev_close = close.shift(1)
    tr = pd.concat(
        [high - low, (high - prev_close).abs(), (low - prev_close).abs()], axis=1
    ).max(axis=1)
    atr = tr.ewm(alpha=1 / period, adjust=False).mean()
    return atr


def fetch_d1(symbol: str, period: str = "10y", use_cache: bool = False) -> Tuple[Optional[pd.DataFrame], Optional[str]]:
    """Pobiera dane D1 dla symbolu z yfinance i zwraca (ramka, komunikat_bledu_lub_None).

    Domyślnie (use_cache=False) zawsze pobiera świeże dane z yfinance — ścieżka
    produkcyjna (pipeline, run_daily). Cache CSV jest używany WYŁĄCZNIE gdy
    wywołujący (backtest) przekaże jawnie use_cache=True.
    """
    # Odczyt z cache CSV tylko gdy jawnie żądany (backtest); nigdy domyślnie.
    if use_cache:
        cache_file = _cache_path(symbol)
        if os.path.exists(cache_file):
            try:
                df = pd.read_csv(cache_file, index_col=0, parse_dates=True)
                if df is not None and not df.empty:
                    # Indeks UTC bez strefy
                    if isinstance(df.index, pd.DatetimeIndex) and df.index.tz is not None:
                        df.index = df.index.tz_convert("UTC").tz_localize(None)
                    df = df.sort_index()
                    df = df[~df.index.duplicated(keep="last")]
                    required = {"open", "high", "low", "close"}
                    if required.issubset(set(df.columns)):
                        df = df[["open", "high", "low", "close"]].copy()
                        df = df.dropna(subset=["open", "high", "low", "close"])
                        if not df.empty:
                            return df, None
            except Exception:  # noqa: BLE001
                pass  # Fall through to download

    try:
        df = yf.download(
            symbol,
            period=period,
            interval="1d",
            auto_adjust=False,
            progress=False,
        )
        if df is None or df.empty:
            return None, f"Brak danych dla {symbol}"
    except Exception as exc:  # noqa: BLE001
        return None, f"Blad pobierania {symbol}: {exc}"

    df = _clean_ohlc(df)
    if df is None or df.empty:
        return None, f"Brak poprawnych danych OHLC dla {symbol} po czyszczeniu"

    # Sprawdz minimalna liczbe swiec
    if len(df) < MIN_BARS:
        return None, f"Za malo swiec ({len(df)} < {MIN_BARS}) dla {symbol}"

    # Odrzuć niezakonczona swiece (data >= dzis UTC)
    today_utc = datetime.now(timezone.utc).replace(tzinfo=None)
    df = df[df.index < today_utc]
    if df.empty:
        return None, f"Wszystkie swieczki sa niezakonczone dla {symbol}"

    # Usun ostatnia swiece jezeli high == low (nieuzupelniona / artefakt)
    if len(df) > 1 and df.iloc[-1]["high"] == df.iloc[-1]["low"]:
        df = df.iloc[:-1]
        if df.empty:
            return None, f"Ostatnia swieczka ma high==low dla {symbol}"

    # Sprawdz aktualnosc danych (ostatnia swieczka nie starsza niz MAX_DATA_AGE_DAYS)
    last_bar = df.index[-1]
    age_days = (today_utc - last_bar).days
    if age_days > MAX_DATA_AGE_DAYS:
        return None, (
            f"Dane nieaktualne dla {symbol}: ostatnia swieczka {last_bar.date()}, "
            f"wiek {age_days} dni > {MAX_DATA_AGE_DAYS}"
        )

    # Zapisz do cache CSV
    try:
        cache_file = _cache_path(symbol)
        df.to_csv(cache_file)
    except Exception:  # noqa: BLE001
        pass  # Cache nie jest krytyczny

    return df, None