"""Testy core/data_loader.py — bez sieci.

fetch_d1 jest monkeypatchowane (yfinance.download zwraca ramke syntetyczna).
_clean_ohlc testowane na ramkach syntetycznych.
"""

from __future__ import annotations

import pandas as pd
import pytest

from core import data_loader
from core.config import MIN_BARS


def _ohlc_frame(n: int, end_minus_days: int = 1) -> pd.DataFrame:
    """Ramka OHLC z `n` swiecami kończącymi się `end_minus_days` dni temu."""
    end = pd.Timestamp.now().normalize() - pd.Timedelta(days=end_minus_days)
    dates = pd.date_range(end=end, periods=n, freq="D")
    # UWAGA: .values wymuszamy, bo pd.Series(range(n)) ma RangeIndex 0..n-1,
    # a DataFrame z DatetimeIndex dopasowuje po etykietach (niepozycjonalnie) ->
    # bez .values wszystkie wartosci stalyby sie NaN.
    idx = pd.RangeIndex(n)
    close = (100.0 + pd.Series(range(n), index=idx) * 0.5 + (pd.Series(range(n), index=idx) % 7) * 0.3).values
    open_ = close - 0.2
    high = close + 1.0
    low = close - 1.0
    return pd.DataFrame(
        {"open": open_, "high": high, "low": low, "close": close}, index=dates
    )


def _multiindex_frame(n: int = 260) -> pd.DataFrame:
    df = _ohlc_frame(n)
    df.columns = pd.MultiIndex.from_tuples([("^GSPC", c.title()) for c in df.columns])
    return df


def test_clean_ohlc_multiindex_columns():
    df = _multiindex_frame()
    out = data_loader._clean_ohlc(df)
    assert out is not None
    assert not isinstance(out.columns, pd.MultiIndex)
    assert list(out.columns) == ["open", "high", "low", "close"]
    assert len(out) == 260


def test_clean_ohlc_minor_violation_repaired():
    df = _ohlc_frame(60)
    i = 30
    o = float(df["open"].iloc[i])
    c = float(df["close"].iloc[i])
    # Naruszenie mniejsze niz 0.1*ATR: high nieco poniżej max(open, close)
    df.iloc[i, df.columns.get_loc("high")] = c - 0.05
    out = data_loader._clean_ohlc(df)
    # Wiersz zostaje, high naprawione do max(open, close)
    assert len(out) == 60
    assert float(out["high"].iloc[i]) == max(o, c)


def test_clean_ohlc_major_violation_removed():
    df = _ohlc_frame(60)
    i = 30
    c = float(df["close"].iloc[i])
    # Naruszenie wieksze niz 0.1*ATR (ATR ok. 1-2, wiec 0.1*ATR ok. 0.1-0.2);
    # ustawiamy high daleko ponizej close.
    df.iloc[i, df.columns.get_loc("high")] = c - 5.0
    out = data_loader._clean_ohlc(df)
    assert len(out) == 59
    assert i not in out.index


def test_clean_ohlc_duplicate_dates():
    df = _ohlc_frame(50)
    # Duplikat ostatniej daty z innymi wartosciami (keep="last" -> wygrywa nowszy wiersz)
    dup = df.iloc[[-1]].copy()
    dup.index = [df.index[-1]]
    df2 = pd.concat([df, dup])
    out = data_loader._clean_ohlc(df2)
    assert len(out) == 50
    assert not out.index.duplicated().any()


def test_clean_ohlc_nan_removed():
    df = _ohlc_frame(50)
    df.iloc[10, df.columns.get_loc("close")] = float("nan")
    out = data_loader._clean_ohlc(df)
    assert len(out) == 49
    assert out["close"].notna().all()


def test_clean_ohlc_high_equals_low_removed():
    df = _ohlc_frame(50)
    df.iloc[20, df.columns.get_loc("high")] = 100.0
    df.iloc[20, df.columns.get_loc("low")] = 100.0
    out = data_loader._clean_ohlc(df)
    assert len(out) == 49
    assert not ((out["high"] == out["low"])).any()


def _monkeypatch_download(monkeypatch, frame: pd.DataFrame | None):
    def fake_download(symbol, period="10y", interval="1d", auto_adjust=False, progress=False):
        return frame

    monkeypatch.setattr(data_loader.yf, "download", fake_download)


def test_fetch_d1_normal_frame(monkeypatch):
    frame = _ohlc_frame(260)
    _monkeypatch_download(monkeypatch, frame)
    df, err = data_loader.fetch_d1("^GSPC")
    assert err is None
    assert df is not None and not df.empty
    assert len(df) >= MIN_BARS
    assert list(df.columns) == ["open", "high", "low", "close"]


def test_fetch_d1_multiindex_frame(monkeypatch):
    frame = _multiindex_frame(260)
    _monkeypatch_download(monkeypatch, frame)
    df, err = data_loader.fetch_d1("^GSPC")
    assert err is None
    assert df is not None and not df.empty
    assert not isinstance(df.columns, pd.MultiIndex)
    assert list(df.columns) == ["open", "high", "low", "close"]


def test_fetch_d1_empty_frame(monkeypatch):
    _monkeypatch_download(monkeypatch, pd.DataFrame())
    df, err = data_loader.fetch_d1("^GSPC")
    assert df is None
    assert err is not None and "Brak danych" in err


def test_fetch_d1_today_candle_removed(monkeypatch):
    # 260 swiec historycznych + jedna dzisiejsza (niezakonczona) -> usuwana
    hist = _ohlc_frame(260)
    today_naive = pd.Timestamp.now().normalize()
    today = today_naive + pd.Timedelta(days=1)  # "jutro" -> zawsze >= today_utc (oba tz-naive)
    today_row = pd.DataFrame(
        {"open": [200.0], "high": [201.0], "low": [199.0], "close": [200.5]},
        index=[today],
    )
    frame = pd.concat([hist, today_row])
    _monkeypatch_download(monkeypatch, frame)
    df, err = data_loader.fetch_d1("^GSPC")
    assert err is None
    assert df is not None and not df.empty
    assert (df.index < today_naive).all()  # oba tz-naive, porównanie poprawne
    assert len(df) == 260
