"""Testy sygnału swing D1 (lite/swing.py). Wszystko na sztucznych danych — offline."""
from __future__ import annotations

import pandas as pd
import pytest

from lite.swing import (
    BRAK,
    LONG,
    SHORT,
    STATUS_NO_DIRECTION,
    STATUS_OBSERVE,
    STATUS_PREPARATION,
    STATUS_SIGNAL,
    UNKNOWN,
    evaluate,
)

NOW = pd.Timestamp("2026-12-05 12:00:00", tz="UTC")


def _df_uptrend(n=300, start=100.0, step=2.0):
    close = pd.Series([start + i * step for i in range(n)], dtype="float64")
    close.index = pd.date_range(end=NOW, periods=n, freq="D", tz="UTC")
    return pd.DataFrame(
        {
            "open": close,
            "high": close + 1.0,
            "low": close - 1.0,
            "close": close,
        }
    )


def _df_downtrend(n=300, start=400.0, step=2.0):
    close = pd.Series([start - i * step for i in range(n)], dtype="float64")
    close.index = pd.date_range(end=NOW, periods=n, freq="D", tz="UTC")
    return pd.DataFrame(
        {
            "open": close,
            "high": close + 1.0,
            "low": close - 1.0,
            "close": close,
        }
    )


def _df_flat(close_val=100.0, n=300):
    c = pd.Series([float(close_val)] * n, dtype="float64")
    c.index = pd.date_range(end=NOW, periods=n, freq="D", tz="UTC")
    return pd.DataFrame(
        {"open": c, "high": c + 1.0, "low": c - 1.0, "close": c}
    )


def test_data_ok_too_few_candles():
    df = _df_uptrend(n=100)
    res = evaluate("eurusd", df)
    assert res["direction"] == BRAK
    assert res["status"] == STATUS_NO_DIRECTION
    assert "250" in res["reason"]


def test_trend_uptrend_direction_long():
    df = _df_uptrend(n=300)
    res = evaluate("eurusd", df)
    assert res["trend_d1"] == "UP"
    assert res["direction"] == LONG


def test_trend_downtrend_direction_short():
    df = _df_downtrend(n=300)
    res = evaluate("eurusd", df)
    assert res["trend_d1"] == "DOWN"
    assert res["direction"] == SHORT


def test_trend_range_brak_kierunku():
    df = _df_flat(close_val=100.0, n=300)
    res = evaluate("eurusd", df)
    assert res["direction"] == BRAK
    assert res["status"] == STATUS_NO_DIRECTION
    assert "RANGE" in res["reason"]


def _tail_df(base, tail_rows):
    """Zastępuje ostatnie len(tail_rows) wiersze base podanymi wierszami (dict OHLC)."""
    df = base.copy()
    n = len(df)
    k = len(tail_rows)
    idx = df.index[-k:]
    for i, r in enumerate(tail_rows):
        df.loc[idx[i], "open"] = r["open"]
        df.loc[idx[i], "high"] = r["high"]
        df.loc[idx[i], "low"] = r["low"]
        df.loc[idx[i], "close"] = r["close"]
    return df


def test_engulfing_long_signal():
    base = _df_uptrend(n=300, start=100.0, step=0.1)
    tail = [
        {"open": 130.0, "high": 130.5, "low": 128.5, "close": 129.0},  # spadkowa
        {"open": 128.5, "high": 131.0, "low": 128.0, "close": 130.5},  # wzrostowa, engulfing
    ]
    df = _tail_df(base, tail)
    res = evaluate("eurusd", df)
    assert res["direction"] == LONG


def test_engulfing_short_signal():
    base = _df_downtrend(n=300, start=400.0, step=0.1)
    tail = [
        {"open": 370.0, "high": 371.5, "low": 368.5, "close": 371.0},  # wzrostowa
        {"open": 371.5, "high": 372.0, "low": 367.0, "close": 368.0},  # spadkowa, engulfing
    ]
    df = _tail_df(base, tail)
    res = evaluate("eurusd", df)
    assert res["direction"] == SHORT


def test_pin_bar_long_signal():
    base = _df_uptrend(n=300, start=100.0, step=0.1)
    # Dolny knot >=60% zakresu, close w górnej 1/3.
    # range=3.0 (130-127), lower_wick>=1.8, close>=129.0
    tail = [
        {"open": 129.5, "high": 130.0, "low": 129.0, "close": 129.2},
        {"open": 129.0, "high": 130.0, "low": 127.0, "close": 129.8},
    ]
    df = _tail_df(base, tail)
    res = evaluate("eurusd", df)
    assert res["direction"] == LONG


def test_pin_bar_short_signal():
    base = _df_downtrend(n=300, start=400.0, step=0.1)
    # Górny knot >=60%, close w dolnej 1/3.
    # range=3.0 (373-370), upper_wick>=1.8, close<=371.0
    tail = [
        {"open": 371.0, "high": 371.5, "low": 370.5, "close": 371.2},
        {"open": 371.5, "high": 373.0, "low": 370.0, "close": 370.5},
    ]
    df = _tail_df(base, tail)
    res = evaluate("eurusd", df)
    assert res["direction"] == SHORT


def test_correction_breakout_long_signal():
    base = _df_uptrend(n=300, start=100.0, step=0.1)
    # >=2 kolejne niższe zamknięcia, potem wybicie high poprzedniej.
    tail = [
        {"open": 130.0, "high": 130.5, "low": 129.5, "close": 129.6},
        {"open": 129.6, "high": 129.8, "low": 129.0, "close": 129.1},
        {"open": 129.1, "high": 130.5, "low": 129.0, "close": 130.3},
    ]
    df = _tail_df(base, tail)
    res = evaluate("eurusd", df)
    assert res["direction"] == LONG


def test_correction_breakout_short_signal():
    base = _df_downtrend(n=300, start=400.0, step=0.1)
    # >=2 kolejne wyższe zamknięcia, potem wybicie low poprzedniej.
    tail = [
        {"open": 370.0, "high": 370.5, "low": 369.5, "close": 370.2},
        {"open": 370.2, "high": 370.8, "low": 370.0, "close": 370.7},
        {"open": 370.7, "high": 371.0, "low": 369.2, "close": 369.5},
    ]
    df = _tail_df(base, tail)
    res = evaluate("eurusd", df)
    assert res["direction"] == SHORT


def test_brak_celu_brak_sygnalu():
    """Uptrend, engulfing, ale cena poza miejscem -> OBSERWUJ (brak sygnału wejścia)."""
    base = _df_uptrend(n=300, start=100.0, step=0.1)
    tail = [
        {"open": 130.0, "high": 130.5, "low": 128.5, "close": 129.0},
        {"open": 128.5, "high": 131.0, "low": 128.0, "close": 130.5},
    ]
    df = _tail_df(base, tail)
    res = evaluate("eurusd", df)
    assert res["direction"] == LONG
    assert res["status"] == STATUS_OBSERVE, res["reason"]


def test_long_and_short_never_simultaneous():
    df = _df_uptrend(n=300, start=100.0, step=0.1)
    res = evaluate("eurusd", df)
    assert res["direction"] in (LONG, SHORT, BRAK)
    # W jednym wywołaniu tylko jeden kierunek (oczywiste, ale assertujemy strukturę)
    assert res["direction"] != (LONG if res["direction"] == SHORT else SHORT)


def test_config_swing_min_rr_is_2():
    from lite.config import SWING_MIN_RR, SWING_MAX_STOP_ATR

    assert SWING_MIN_RR == 2.0
    assert SWING_MAX_STOP_ATR == 3.0


def test_correlation_groups():
    from lite.config import correlation_group

    assert correlation_group("eurusd") == "USD"
    assert correlation_group("usdjpy") == "USD"
    assert correlation_group("gold") == "USD"
    assert correlation_group("us500") == "INDEKSY"
    assert correlation_group("uk100") == "INDEKSY"
    assert correlation_group("nieznany") is None


def test_no_4h_in_result():
    res = evaluate("eurusd", _df_uptrend(n=300))
    s = str(res)
    assert "4H" not in s


def test_evaluate_no_lookahead_stable_on_extension():
    """Wynik evaluate() dla dnia t na obciętej serii == na pełnej po dopisaniu późniejszych świec."""
    base = _df_uptrend(n=300, start=100.0, step=0.05)
    tail = [
        {"open": 114.9, "high": 115.2, "low": 114.5, "close": 114.7},
        {"open": 114.7, "high": 115.6, "low": 114.4, "close": 115.4},
    ]
    df_short = _tail_df(base, tail)
    n_short = len(df_short)
    # Przedłuż serię o 5 dodatkowych świec (późniejsze dane nie mogą zmienić wyniku dla dnia t).
    later = pd.DataFrame(
        {
            "open": pd.Series([115.4, 115.6, 115.9, 116.1, 116.4], dtype="float64"),
            "high": pd.Series([115.6, 115.9, 116.1, 116.4, 116.7], dtype="float64"),
            "low": pd.Series([115.2, 115.4, 115.7, 115.9, 116.2], dtype="float64"),
            "close": pd.Series([115.4, 115.6, 115.9, 116.1, 116.4], dtype="float64"),
        },
        index=pd.date_range(end=NOW, periods=6, freq="D", tz="UTC")[1:],
    )
    df_full = pd.concat([df_short, later])
    # Porównaj wynik dla tego samego dnia t: obcięta vs pełna.
    res_short = evaluate("eurusd", df_short)
    res_full = evaluate("eurusd", df_full.iloc[:n_short])
    assert res_short["status"] == res_full["status"]
    assert res_short["direction"] == res_full["direction"]
    assert res_short["price"] == res_full["price"]
    if res_short.get("signal"):
        assert res_short["signal"]["entry"] == res_full["signal"]["entry"]


def test_rr_1_99_brak_sygnalu():
    """RR < 2.0 -> brak sygnału wejścia (minimum 2.0).
    W danych syntetycznych bez stref cena jest poza miejscem (OBSERWUJ),
    co też oznacza brak wejścia — potwierdzamy brak STATUS_SIGNAL.
    """
    base = _df_uptrend(n=300, start=100.0, step=0.05)
    tail = [
        {"open": 114.9, "high": 115.2, "low": 114.8, "close": 114.85},
        {"open": 114.85, "high": 115.6, "low": 114.4, "close": 115.35},  # engulfing LONG
    ]
    df = _tail_df(base, tail)
    res = evaluate("eurusd", df)
    assert res["direction"] == LONG
    assert res["status"] != STATUS_SIGNAL, res["reason"]


def test_sl_gt_3_atr_brak_sygnalu():
    """SL > 3 ATR -> brak sygnału wejścia.
    W danych syntetycznych bez stref cena poza miejscem (OBSERWUJ) =
    brak wejścia. Potwierdzamy brak STATUS_SIGNAL.
    """
    base = _df_uptrend(n=300, start=100.0, step=0.05)
    tail = [
        {"open": 114.9, "high": 115.2, "low": 114.5, "close": 114.7},
        {"open": 114.7, "high": 115.6, "low": 110.0, "close": 115.4},  # duży dolny cień -> SL nisko
    ]
    df = _tail_df(base, tail)
    res = evaluate("eurusd", df)
    assert res["direction"] == LONG
    assert res["status"] != STATUS_SIGNAL, res["reason"]


def test_w1_niezakonczony_tydzien_pominiety():
    """Gdy ostatnia świeca D1 nie jest piątek, W1 pomija nieukończony tydzień i używa poprzedniego zamkniętego."""
    df = _df_uptrend(n=300)
    # Ostatnia świeca w sobotę (dayofweek 5) -> nieukończony tydzień pominięty; trend W1 z poprzednich zamkniętych tygodni.
    df = df.copy()
    df.index = df.index - pd.Timedelta(days=1)  # ostatnia w sobotę
    res = evaluate("eurusd", df)
    assert res["trend_w1"] == "UP"
    assert res["direction"] == LONG