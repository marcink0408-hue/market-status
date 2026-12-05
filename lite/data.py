# lite/data.py
# pylint: disable=import-error
"""Ladowanie ramek 1H/4H/1D dla lekkiego silnika trendu.

(a) z katalogu snapshotu CSV: <snapshot>/<symbol>_<TF>.csv
    (kolumny: datetime_utc,open,high,low,close, tak jak w skrypcie snapshotu),
(b) na zywo przez istniejace data.fetcher.fetch_ohlc.

Tylko zamkniete swiece: dane ze snapshotu sa traktowane jako zamkniete,
fetch_ohlc juz sama odrzuca niezmknieta ostatnia barra (drop_incomplete_bar).
Zaleznosc od data/fetcher.py (i wiec yfinance) jest ladunkowa (tylko w trybie
--live), zeby tryb snapshot dzialal calkowicie offline i bez yfinance.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from lite.config import SNAPSHOT_TFS  # noqa: E402

COLUMNS = ["open", "high", "low", "close"]
TF_MAP_LIVE = {"1H": "1H", "4H": "4H", "1D": "Daily"}


def _validate_tf(tf: str) -> str:
    tf = tf.upper()
    if tf not in SNAPSHOT_TFS:
        raise ValueError(f"nieobsługiwany interwal: {tf} (dostepne: {SNAPSHOT_TFS})")
    return tf


def _clean_frame(df: pd.DataFrame) -> pd.DataFrame:
    if df is None or df.empty:
        return pd.DataFrame(columns=COLUMNS)
    df = df.copy()
    for col in COLUMNS:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df = df.dropna(subset=COLUMNS)
    df = df[~df.index.duplicated(keep="last")].sort_index()
    return df[COLUMNS]


def _clean_ohlc(df: pd.DataFrame) -> pd.DataFrame:
    """Czyści ramke OHLC zwrocona przez yfinance.download (bez zaleznosci od data.fetcher).

    - spłaszcza MultiIndex kolumn (Poziom 0 = pole ceny, poziom 1 = ticker),
    - ujednolica nazwy kolumn open/high/low/close (wielkość liter nieistotna),
    - wymaga wszystkich czterech kolumn OHLC (przeciwnie -> ValueError),
    - rzutuje kolumny na liczby (bez parametru inplace),
    - indeks: pd.to_datetime(..., utc=True) -> konwersja do UTC i usuniecie etykiety strefy
      (indeks jest UTC, nie czasem lokalnym, tz-naive),
    - sortuje rosnaco, usuwa duplikaty dat (keep="last") oraz wiersze z NaN w OHLC.
    """
    if df is None or df.empty:
        return pd.DataFrame(columns=COLUMNS)
    df = df.copy()
    # Spłaszcz MultiIndex (Price, Ticker) -> sam poziom pol OHLC.
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    # Ujednolicone nazwy kolumn (case-insensitive).
    rename = {}
    for col in df.columns:
        key = str(col).strip().lower()
        if key == "adj close":
            continue  # z auto_adjust=True nie wystepuje, ale nie szkodzi zignorowac
        if key in ("open", "high", "low", "close", "volume"):
            rename[col] = key
    df = df.rename(columns=rename)
    missing = [c for c in COLUMNS if c not in df.columns]
    if missing:
        raise ValueError(
            f"brak kolumn OHLC: {missing}; dostepne: {list(df.columns)}"
        )
    df = df[COLUMNS]
    for col in COLUMNS:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    # Indeks: UTC, bez strefy czasowej lokalnej (tz-naive, wartosci w UTC).
    df.index = pd.to_datetime(df.index, utc=True)
    if df.index.tz is not None:
        df.index = df.index.tz_convert("UTC").tz_localize(None)
    df.index.name = "datetime"
    df = df[~df.index.duplicated(keep="last")].sort_index()
    df = df.dropna(subset=COLUMNS)
    return df[COLUMNS]


def _find_snapshot_file(snapshot_dir: Path, symbol: str, tf: str) -> Path:
    direct = snapshot_dir / f"{symbol}_{tf}.csv"
    if direct.is_file():
        return direct
    # Uzytekownik mial podac katalog nadrzedny data/snapshots — szukaj w
    # podkatalogach (data/snapshots/<data>/...).
    matches = []
    for child in sorted(snapshot_dir.iterdir()):
        if child.is_dir():
            cand = child / f"{symbol}_{tf}.csv"
            if cand.is_file():
                matches.append(cand)
    if len(matches) == 1:
        return matches[0]
    if len(matches) > 1:
        raise FileNotFoundError(
            f"many snapshot files for {symbol}_{tf}: {matches}"
        )
    raise FileNotFoundError(
        f"brak pliku snapshotu {symbol}_{tf}.csv w {snapshot_dir}"
        f" (ani w jego podkatalogach)"
    )


def load_snapshot(snapshot_dir: str | Path, symbol: str, tf: str) -> pd.DataFrame:
    """Wczytuje ramke z katalogu snapshotu CSV (tylko zamkniete swiece)."""
    tf = _validate_tf(tf)
    path = _find_snapshot_file(Path(snapshot_dir), symbol, tf)
    df = pd.read_csv(path)
    if "datetime_utc" not in df.columns:
        raise ValueError(f"brak kolumny datetime_utc w {path}")
    df["datetime_utc"] = pd.to_datetime(df["datetime_utc"], utc=True)
    df = df.set_index("datetime_utc")
    df.index.name = "datetime"
    return _clean_frame(df)


def load_live(symbol: str, tf: str) -> pd.DataFrame:
    """Wczytuje ramke na zywo przez data.fetcher.fetch_ohlc."""
    tf = _validate_tf(tf)
    # Import ladunkowy: yfinance/sieć potrzebne tylko w trybie --live.
    from data.fetcher import fetch_ohlc  # noqa: PLC0415

    df = fetch_ohlc(symbol, TF_MAP_LIVE[tf])
    return _clean_frame(df)


def load_candles(
    symbol: str,
    tf: str,
    snapshot_dir: str | Path | None = None,
    live: bool = False,
) -> pd.DataFrame:
    """Ramka OHLC (open/high/low/close, indeks datetime UTC) dla symbolu i TF."""
    if live:
        return load_live(symbol, tf)
    if snapshot_dir is None:
        raise ValueError("snapshot_dir jest wymagane w trybie snapshot")
    return load_snapshot(snapshot_dir, symbol, tf)


def assess_data_ok(
    df_1d: pd.DataFrame,
    df_4h: pd.DataFrame,
    now: pd.Timestamp | None = None,
) -> tuple[bool, dict]:
    """Sprawdza czy dane sa aktualne i wystarczajace (min swiecy + max wiek).

    Zwraca (data_ok, info_per_tf).
    """
    from lite.config import MAX_AGE_1D_DAYS, MAX_AGE_4H_HOURS, MIN_CANDLES  # noqa: PLC0415

    if now is None:
        now = pd.Timestamp.now(tz="UTC")

    info: dict = {}
    ok = True
    for name, df, max_age in (
        ("1D", df_1d, pd.Timedelta(days=MAX_AGE_1D_DAYS)),
        ("4H", df_4h, pd.Timedelta(hours=MAX_AGE_4H_HOURS)),
    ):
        n = int(len(df)) if df is not None else 0
        min_n = int(MIN_CANDLES[name])
        candles_ok = n >= min_n
        if n == 0 or df.index[-1] is pd.NaT:
            stale = True
            last = None
            age = None
        else:
            last = df.index[-1]
            if last.tzinfo is None:
                last = last.tz_localize("UTC")
            if name == "1D":
                # 3 dni kalendarzowe: porownanie dat.
                age_days = (now.normalize().date() - last.normalize().date()).days
                stale = age_days > MAX_AGE_1D_DAYS
                age = f"{age_days} dn"
            else:
                age = now - last
                stale = age > max_age
        tf_ok = bool(candles_ok and not stale)
        ok = ok and tf_ok
        info[name] = {
            "candles": n,
            "min_candles": min_n,
            "candles_ok": bool(candles_ok),
            "last": str(last) if last is not None else None,
            "age": str(age) if age is not None else None,
            "stale": bool(stale),
            "ok": tf_ok,
        }
    return bool(ok), info


def fetch_daily_years(symbol_key: str, years: int = 10) -> pd.DataFrame | None:
    """Pobiera samo D1 przez yfinance na podaną liczbę lat (tylko zamknięte świece).

    Używa bezpośrednio yfinance.download z period=f\"{years}y\" (fetcher.fetch_ohlc
    nie udostępnia parametru years — tylko sztywny period z configu TIMEFRAMES).
    Mapowanie tickera z config.py (pole \"yf\").
    """
    import yfinance as yf  # import ladunkowy (tylko w tym trybie)

    ROOT = Path(__file__).resolve().parents[1]
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    import config  # noqa: PLC0415

    cfg = config.SYMBOLS.get(symbol_key)
    if not cfg:
        print(f"Brak mapowania tickera dla symbolu: {symbol_key}")
        return None
    ticker = cfg["yf"]
    try:
        df = yf.download(
            ticker,
            period=f"{years}y",
            interval="1d",
            progress=False,
            auto_adjust=True,
            threads=False,
        )
        if df is None or df.empty:
            print(f"No data for {ticker}")
            return None
        df = _clean_ohlc(df)
        if df is None or df.empty:
            return None
        # Odrzuc niezakonczona swiece D1 (jej data >= dzisiejsza data UTC).
        today = pd.Timestamp.now(tz="UTC").normalize()
        last = df.index[-1]
        if last.tzinfo is None:
            last = last.tz_localize("UTC")
        if last.normalize() >= today:
            df = df.iloc[:-1]
        if df is None or df.empty:
            return None
        # Odrzuc ostatnia swiece o zerowym zakresie (high == low).
        if (df["high"] == df["low"]).iloc[-1]:
            df = df.iloc[:-1]
        if df is None or df.empty:
            return None
        return df
    except Exception as e:
        print(f"Error fetching {ticker} ({years}y): {e}")
        return None
