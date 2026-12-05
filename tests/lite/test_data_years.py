"""Testy jednostkowe lite/data.py:fetch_daily_years (offline, bez sieci).

yfinance.download jest zastapiane (monkeypatch) ramkami:
(a) zwykla ramka OHLC,
(b) ramka z MultiIndex kolumnami (Price, Ticker),
(c) pusta ramka,
(d) ramka z niezakonczona swieca dzisiejsza (do odrzucenia),
(e) ramka z ostatnia swieza o zerowym zakresie high==low (do odrzucenia),
oraz symulacja błędu pobierania.

Sprawdzane jest rowniez zachowanie CLI lite.snapshot.main --daily-long:
kod wyjścia != 0 gdy jakikolwiek symbol zawiedzie, 0 gdy wszystkie sie powiodly,
oraz wypis sumarycznego rozmiaru plikow.
"""

import sys

import pandas as pd
import pytest

import yfinance as yf

from lite.data import fetch_daily_years

SYMBOL = "eurusd"
TODAY = pd.Timestamp.now(tz="UTC").normalize()
YESTERDAY = TODAY - pd.Timedelta(days=1)


def _plain_frame(n: int = 40, tz_aware: bool = True, end: pd.Timestamp | None = None) -> pd.DataFrame:
    if end is None:
        end = pd.Timestamp("2015-01-01") + pd.Timedelta(days=n - 1)
    idx = pd.date_range(end=end, periods=n, freq="D", tz="UTC" if tz_aware else None)
    return pd.DataFrame(
        {
            "open": [100.0 + i for i in range(n)],
            "high": [101.0 + i for i in range(n)],
            "low": [99.0 + i for i in range(n)],
            "close": [100.5 + i for i in range(n)],
        },
        index=idx,
    )


def _frame_zero_range_last(n: int = 40) -> pd.DataFrame:
    df = _plain_frame(n=n)
    df.iloc[-1] = {"open": 139.0, "high": 139.0, "low": 139.0, "close": 139.0}
    return df


def _monkeypatch_download(monkeypatch, frame: pd.DataFrame) -> None:
    monkeypatch.setattr(yf, "download", lambda *args, **kwargs: frame)


def test_fetch_daily_years_plain_ohlc_tz_aware(monkeypatch):
    _monkeypatch_download(monkeypatch, _plain_frame(tz_aware=True))
    df = fetch_daily_years(SYMBOL, years=10)
    assert df is not None
    assert not df.empty
    assert list(df.columns) == ["open", "high", "low", "close"]
    assert len(df) == 40
    # Indeks UTC bez strefy czasowej lokalnej (tz-naive, wartosci w UTC).
    assert df.index.tz is None
    assert df.index.name == "datetime"
    assert df.index.is_monotonic_increasing
    assert not df.index.has_duplicates
    assert not df[["open", "high", "low", "close"]].isna().any().any()


def test_fetch_daily_years_plain_ohlc_tz_naive(monkeypatch):
    _monkeypatch_download(monkeypatch, _plain_frame(tz_aware=False))
    df = fetch_daily_years(SYMBOL, years=10)
    assert df is not None and not df.empty
    assert list(df.columns) == ["open", "high", "low", "close"]
    assert df.index.tz is None
    assert df.index.is_monotonic_increasing


def test_fetch_daily_years_multiindex_columns(monkeypatch):
    # Kolumny yfinance dla jednego tickera: MultiIndex (Price, Ticker).
    n = 30
    idx = pd.date_range("2016-03-01", periods=n, freq="D", tz="UTC")
    midx = pd.MultiIndex.from_tuples(
        [("Open", "WIG20.WA"), ("High", "WIG20.WA"), ("Low", "WIG20.WA"), ("Close", "WIG20.WA")],
        names=["Price", "Ticker"],
    )
    import numpy as np

    base = 100.0
    values = np.column_stack(
        [
            base + np.arange(n),
            base + 1.0 + np.arange(n),
            base - 1.0 + np.arange(n),
            base + 0.5 + np.arange(n),
        ]
    )
    frame = pd.DataFrame(values, index=idx, columns=midx)
    _monkeypatch_download(monkeypatch, frame)
    df = fetch_daily_years(SYMBOL, years=10)
    assert df is not None and not df.empty
    assert list(df.columns) == ["open", "high", "low", "close"]
    assert len(df) == n
    assert df.index.tz is None
    assert df.index.is_monotonic_increasing


def test_fetch_daily_years_empty_frame(monkeypatch):
    _monkeypatch_download(monkeypatch, pd.DataFrame())
    df = fetch_daily_years(SYMBOL, years=10)
    assert df is None


def test_fetch_daily_years_download_error(monkeypatch, capsys):
    def _boom(*args, **kwargs):
        raise RuntimeError("połączenie odrzucone")

    monkeypatch.setattr(yf, "download", _boom)
    df = fetch_daily_years(SYMBOL, years=10)
    assert df is None
    captured = capsys.readouterr()
    assert "Error fetching" in captured.out
    assert SYMBOL in captured.out or "EURUSD=X" in captured.out


def test_fetch_daily_years_missing_ohlc_columns(monkeypatch, capsys):
    _monkeypatch_download(
        monkeypatch,
        pd.DataFrame({"foo": [1, 2, 3]}, index=pd.date_range("2015-01-01", periods=3)),
    )
    df = fetch_daily_years(SYMBOL, years=10)
    assert df is None
    captured = capsys.readouterr()
    assert "Error fetching" in captured.out


def _patch_main_download(monkeypatch, frame_or_none):
    monkeypatch.setattr(
        "lite.snapshot.fetch_daily_years", lambda symbol, years: frame_or_none
    )


def test_main_daily_long_exit_ok(monkeypatch, capsys, tmp_path):
    _patch_main_download(monkeypatch, _plain_frame())
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "lite/snapshot.py",
            "--daily-long",
            "--years",
            "10",
            "--symbol",
            SYMBOL,
            "--out",
            str(tmp_path),
        ],
    )
    with pytest.raises(SystemExit) as exc:
        from lite.snapshot import main

        main()
    assert exc.value.code == 0
    out = capsys.readouterr().out
    assert "Podsumowanie --daily-long:" in out
    assert SYMBOL in out
    assert "| OK |" in out


def test_main_daily_long_summary_size(monkeypatch, capsys, tmp_path):
    _patch_main_download(monkeypatch, _plain_frame())
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "lite/snapshot.py",
            "--daily-long",
            "--years",
            "10",
            "--symbol",
            SYMBOL,
            "--out",
            str(tmp_path),
        ],
    )
    with pytest.raises(SystemExit) as exc:
        from lite.snapshot import main

        main()
    assert exc.value.code == 0
    out = capsys.readouterr().out
    assert "Podsumowanie --daily-long:" in out
    assert "Sumaryczny rozmiar plikow:" in out
    assert "KB" in out


def test_main_daily_long_exit_error(monkeypatch, capsys, tmp_path):
    _patch_main_download(monkeypatch, None)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "lite/snapshot.py",
            "--daily-long",
            "--years",
            "10",
            "--symbol",
            SYMBOL,
            "--out",
            str(tmp_path),
        ],
    )
    with pytest.raises(SystemExit) as exc:
        from lite.snapshot import main

        main()
    assert exc.value.code != 0
    out = capsys.readouterr().out
    assert "Podsumowanie --daily-long:" in out
    assert "| ERROR |" in out


def test_fetch_daily_years_drops_today_candle(monkeypatch):
    # Ostatnia swieca ma date dzisiejsza -> ma zostac odrzucona.
    df_today = _plain_frame(n=40, end=TODAY)
    _monkeypatch_download(monkeypatch, df_today)
    df = fetch_daily_years(SYMBOL, years=10)
    assert df is not None and not df.empty
    assert len(df) == 39
    last = df.index[-1]
    if last.tzinfo is None:
        last = last.tz_localize("UTC")
    assert last < TODAY


def test_fetch_daily_years_keeps_without_today(monkeypatch):
    # Ostatnia swieca sprzed dziś -> ramka niezmieniona.
    df_yesterday = _plain_frame(n=40, end=YESTERDAY)
    _monkeypatch_download(monkeypatch, df_yesterday)
    df = fetch_daily_years(SYMBOL, years=10)
    assert df is not None and not df.empty
    assert len(df) == 40
    last = df.index[-1]
    if last.tzinfo is None:
        last = last.tz_localize("UTC")
    assert last == YESTERDAY


def test_fetch_daily_years_drops_zero_range_last(monkeypatch):
    # Ostatnia swieca ma high == low -> ma zostac odrzucona.
    df_zr = _frame_zero_range_last(n=40)
    _monkeypatch_download(monkeypatch, df_zr)
    df = fetch_daily_years(SYMBOL, years=10)
    assert df is not None and not df.empty
    assert len(df) == 39
    assert not (df["high"] == df["low"]).any()
    last = df.index[-1]
    if last.tzinfo is None:
        last = last.tz_localize("UTC")
    assert last < TODAY
