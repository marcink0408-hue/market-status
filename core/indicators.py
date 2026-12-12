"""Wskaźniki przyczynowe (bez lookahead): EMA, ATR14 Wilder, Donchian 20,
SMA 50/200, pivoty Fibonacciego tygodniowe, NR7."""

from __future__ import annotations

from datetime import datetime, timedelta

import pandas as pd

from .config import ATR_PERIOD, DONCHIAN, EMA_FAST, EMA_SLOW

SMA_FAST = 50
SMA_SLOW = 200

# Współczynniki Fibonacciego dla pivotów tygodniowych.
FIB_R = [0.382, 0.618, 1.000]
FIB_S = [0.382, 0.618, 1.000]


def ema(series: pd.Series, period: int) -> pd.Series:
    """EMA z pandas ewm (adjust=False) — przyczynowe."""
    return series.ewm(span=period, adjust=False).mean()


def atr14(df: pd.DataFrame, period: int = ATR_PERIOD) -> pd.Series:
    """ATR Wilder — średnia prawdziwego zakresu."""
    high = df["high"]
    low = df["low"]
    close = df["close"]
    prev_close = close.shift(1)
    tr = pd.concat(
        [high - low, (high - prev_close).abs(), (low - prev_close).abs()], axis=1
    ).max(axis=1)
    return tr.ewm(alpha=1 / period, adjust=False).mean()


def donchian(df: pd.DataFrame, period: int = DONCHIAN) -> tuple[pd.Series, pd.Series]:
    """Donchian: najwyższy high i najniższy low z `period` swiecz POPRZEDZAJĄCYCH
    swiecę bieżącą (shift(1) przed rolling, więc brak lookahead)."""
    upper = df["high"].shift(1).rolling(window=period).max()
    lower = df["low"].shift(1).rolling(window=period).min()
    return upper, lower


def sma(series: pd.Series, period: int) -> pd.Series:
    """SMA prosta (średnia krocząca) — przyczynowa."""
    return series.rolling(window=period, min_periods=period).mean()


def rsi_wilder(series: pd.Series, period: int) -> pd.Series:
    """RSI z wygładzaniem Wildera (okres `period`), przyczynowy."""
    delta = series.diff()
    gain = delta.clip(lower=0.0)
    loss = (-delta).clip(lower=0.0)
    avg_gain = gain.ewm(alpha=1 / period, adjust=False, min_periods=period).mean()
    avg_loss = loss.ewm(alpha=1 / period, adjust=False, min_periods=period).mean()
    rs = avg_gain / avg_loss
    rsi = 100.0 - (100.0 / (1.0 + rs))
    return rsi


def add_indicators(df: pd.DataFrame) -> pd.DataFrame:
    """Dodaje do ramki: ema20, ema50, atr14, donchian_upper, donchian_lower."""
    df = df.copy()
    df["ema20"] = ema(df["close"], EMA_FAST)
    df["ema50"] = ema(df["close"], EMA_SLOW)
    df["atr14"] = atr14(df, ATR_PERIOD)
    dc_up, dc_low = donchian(df, DONCHIAN)
    df["donchian_upper"] = dc_up
    df["donchian_lower"] = dc_low
    return df


# ---------------------------------------------------------------- SMA 50/200


def sma50(series: pd.Series) -> pd.Series:
    """SMA 50 — przyczynowa, null (NaN) tam gdzie brak danych."""
    return sma(series, SMA_FAST)


def sma200(series: pd.Series) -> pd.Series:
    """SMA 200 — przyczynowa, null (NaN) tam gdzie brak danych."""
    return sma(series, SMA_SLOW)


# ---------------------------------------------------------------- pivoty Fibonacciego tygodniowe


def _week_bounds(dates: pd.DatetimeIndex) -> list[tuple[pd.Timestamp, pd.Timestamp]]:
    """Zwraca listę (start_tygodnia, koniec_tygodnia) dla każdej unikalnej
    pary roku-numer_tygodnia ISO. Tydzień zaczyna się w poniedziałek."""
    bounds: dict[tuple[int, int], list[pd.Timestamp]] = {}
    for d in dates:
        iso = d.isocalendar()
        key = (int(iso.year), int(iso.week))
        bounds.setdefault(key, []).append(d)
    out: list[tuple[pd.Timestamp, pd.Timestamp]] = []
    for key in sorted(bounds):
        ds = bounds[key]
        out.append((ds[0], ds[-1]))
    return out


def weekly_fib_pivots(df: pd.DataFrame) -> dict | None:
    """Oblicza pivoty Fibonacciego z poprzedniego ZAMKNIĘTEGO tygodnia
    kalendarzowego względem ostatniej świecy df.

    PP = (H + L + C) / 3, Range = H - L
    R1 = PP + 0.382*Range, R2 = PP + 0.618*Range, R3 = PP + 1.000*Range
    S1 = PP - 0.382*Range, S2 = PP - 0.618*Range, S3 = PP - 1.000*Range

    Zwraca dict: {pp, r1, r2, r3, s1, s2, s3, week_start (ISO date str),
                  week_end} lub None gdy brak poprzedniego pełnego tygodnia.
    Wszystkie wartości zaokrąglone do 4 miejsc (dla eurusd 4, dla pozostałych 2
    — zaokrąglenie wykonuje wywołujący zgodnie z formatPrice).
    """
    if df is None or df.empty or not isinstance(df.index, pd.DatetimeIndex):
        return None
    bounds = _week_bounds(df.index)
    if len(bounds) < 2:
        return None
    # Poprzedni zamknięty tydzień = przedostatni kompletny bounds.
    prev_start, prev_end = bounds[-2]
    week_df = df.loc[prev_start:prev_end]
    if week_df.empty:
        return None
    h = float(week_df["high"].max())
    l = float(week_df["low"].min())
    # Zamknięcie ostatniej sesji tygodnia = close ostatniej świecy w tym tygodniu.
    c = float(week_df["close"].iloc[-1])
    pp = (h + l + c) / 3.0
    rng = h - l
    return {
        "pp": round(pp, 4),
        "r1": round(pp + FIB_R[0] * rng, 4),
        "r2": round(pp + FIB_R[1] * rng, 4),
        "r3": round(pp + FIB_R[2] * rng, 4),
        "s1": round(pp - FIB_S[0] * rng, 4),
        "s2": round(pp - FIB_S[1] * rng, 4),
        "s3": round(pp - FIB_S[2] * rng, 4),
        "week_start": str(prev_start.date()),
        "week_end": str(prev_end.date()),
    }


# ---------------------------------------------------------------- NR7


def nr7(df: pd.DataFrame, i: int) -> bool:
    """Czy świeca i ma najmniejszy zakres (H-L) z 7 ostatnich świec
    (w tym bieżącej). Wymaga i >= 6."""
    if i < 6:
        return False
    ranges = df["high"].iloc[i - 6 : i + 1] - df["low"].iloc[i - 6 : i + 1]
    if ranges.isna().any():
        return False
    current = float(ranges.iloc[-1])
    return bool(current == float(ranges.min()))


# ---------------------------------------------------------------- payload wykresu


def build_chart_payload(
    df: pd.DataFrame,
    symbol: str,
    xtb_symbol: str,
    decimals: int,
) -> dict:
    """Buduje plik wykresu: do 500 ostatnich świec D1 oraz tablice sma50,
    sma200 (obliczone na pełnej historii, wyrównane do świec, null tylko tam
    gdzie brak danych), lista crosses (indeks/data i typ) oraz obiekt pivots
    (poziomy i data początku tygodnia). Zachowuje zgodność wsteczną (stare
    pola pozostają)."""
    df = df.copy()
    df["sma50"] = sma50(df["close"])
    df["sma200"] = sma200(df["close"])
    crosses: list[dict] = []
    sma50_vals = df["sma50"]
    sma200_vals = df["sma200"]
    for i in range(1, len(df)):
        s50_prev = float(sma50_vals.iloc[i - 1]) if pd.notna(sma50_vals.iloc[i - 1]) else None
        s200_prev = float(sma200_vals.iloc[i - 1]) if pd.notna(sma200_vals.iloc[i - 1]) else None
        s50_cur = float(sma50_vals.iloc[i]) if pd.notna(sma50_vals.iloc[i]) else None
        s200_cur = float(sma200_vals.iloc[i]) if pd.notna(sma200_vals.iloc[i]) else None
        if s50_prev is None or s200_prev is None or s50_cur is None or s200_cur is None:
            continue
        if s50_cur > s200_cur and s50_prev <= s200_prev:
            crosses.append({"index": i, "time": str(df.index[i].date()), "typ": "złoty krzyż"})
        elif s50_cur < s200_cur and s50_prev >= s200_prev:
            crosses.append({"index": i, "time": str(df.index[i].date()), "typ": "krzyż śmierci"})

    pivots = weekly_fib_pivots(df)

    # Pivoty tygodniowe na pełnej historii: dla każdego tygodnia w (od ..., do ...)
    # poziomy liczone z poprzedniego zamkniętego tygodnia (w-1) wzorami Fibonacciego.
    bounds = _week_bounds(df.index)
    pivots_weekly: list[dict] = []
    for wi in range(1, len(bounds)):
        start_w, end_w = bounds[wi]
        prev_start, prev_end = bounds[wi - 1]
        week_df = df.loc[prev_start:prev_end]
        if week_df.empty:
            continue
        h = float(week_df["high"].max())
        l = float(week_df["low"].min())
        c = float(week_df["close"].iloc[-1])
        pp = (h + l + c) / 3.0
        rng = h - l
        pivots_weekly.append(
            {
                "od": str(start_w.date()),
                "do": str(end_w.date()),
                "PP": round(pp, 4),
                "R1": round(pp + 0.382 * rng, 4),
                "R2": round(pp + 0.618 * rng, 4),
                "R3": round(pp + 1.000 * rng, 4),
                "S1": round(pp - 0.382 * rng, 4),
                "S2": round(pp - 0.618 * rng, 4),
                "S3": round(pp - 1.000 * rng, 4),
            }
        )

    last = df.tail(500)
    offset = len(df) - len(last)
    window_start = str(last.index[0].date())
    window_end = str(last.index[-1].date())
    # Tylko tygodnie zachodzące w oknie zapisanych świec.
    pivots_weekly_in_window = [
        p
        for p in pivots_weekly
        if p["do"] >= window_start and p["od"] <= window_end
    ]

    crosses_in_window: list[dict] = []
    for cr in crosses:
        ci = cr["index"] - offset
        if ci >= 0 and ci < len(last):
            crosses_in_window.append({"index": ci, "time": cr["time"], "typ": cr["typ"]})

    candles: list[dict] = []
    for idx, row in last.iterrows():
        candles.append(
            {
                "time": str(idx.date()),
                "o": round(float(row["open"]), decimals),
                "h": round(float(row["high"]), decimals),
                "l": round(float(row["low"]), decimals),
                "c": round(float(row["close"]), decimals),
                "sma50": (
                    round(float(row["sma50"]), decimals)
                    if pd.notna(row["sma50"])
                    else None
                ),
                "sma200": (
                    round(float(row["sma200"]), decimals)
                    if pd.notna(row["sma200"])
                    else None
                ),
            }
        )

    return {
        "symbol": symbol,
        "xtb_symbol": xtb_symbol,
        "decimals": decimals,
        "last_close": round(float(df["close"].iloc[-1]), decimals),
        "last_bar_date": str(df.index[-1].date()),
        "candles": candles,
        "crosses": crosses_in_window,
        "pivots": pivots,
        "pivots_weekly": pivots_weekly_in_window,
    }


# ---------------------------------------------------------------- ICHI_ST wskaźniki


def kijun_sen(df: pd.DataFrame, period: int = 26) -> pd.Series:
    """Kijun-sen Ichimoku: (max High z `period` + min Low z `period`) / 2."""
    return (df["high"].rolling(window=period).max() + df["low"].rolling(window=period).min()) / 2.0


def chikou_span(close: pd.Series, period: int = 26) -> pd.Series:
    """
    Chikou Span bez opóźnienia: wartość Chikou przypisana do świecy t (Close[t]),
    rysowana na t-26.
    Świadomy wybór: relacja K[t] vs CH[t] używa Close[t] bezpośrednio, aby
    uniknąć opóźnienia w logice maszyny stanów.
    """
    return close


def supertrend(
    df: pd.DataFrame, period: int = 17, multiplier: float = 4.0
) -> pd.DataFrame:
    """
    SuperTrend z ATR metodą Wildera (np. atr14).
    Zwraca DataFrame z kolumnami: st (linia SuperTrend), dir
    (+1 = zielona/pod ceną, -1 = czerwona/nad ceną).
    Pierwsze świece bez pełnej rozgrzewki mają NaN.
    """
    atr_w = atr14(df, period)
    hl2 = (df["high"] + df["low"]) / 2.0
    upper = hl2 + multiplier * atr_w
    lower = hl2 - multiplier * atr_w

    st = pd.Series(index=df.index, dtype=float)
    direction = pd.Series(index=df.index, dtype=float)

    prev_st = None
    prev_dir = None
    for i in range(len(df)):
        if pd.isna(atr_w.iloc[i]) or pd.isna(hl2.iloc[i]):
            prev_st = None
            prev_dir = None
            st.iloc[i] = float("nan")
            direction.iloc[i] = float("nan")
            continue
        close = float(df["close"].iloc[i])
        up = float(upper.iloc[i])
        low_ = float(lower.iloc[i])

        if prev_st is None or prev_dir is None:
            if close <= up:
                st.iloc[i] = up
                direction.iloc[i] = -1.0
            else:
                st.iloc[i] = low_
                direction.iloc[i] = 1.0
        else:
            if prev_dir == 1.0:
                curr_st = max(low_, prev_st)
                if close <= curr_st:
                    st.iloc[i] = up
                    direction.iloc[i] = -1.0
                else:
                    st.iloc[i] = curr_st
                    direction.iloc[i] = 1.0
            else:
                curr_st = min(up, prev_st)
                if close >= curr_st:
                    st.iloc[i] = low_
                    direction.iloc[i] = 1.0
                else:
                    st.iloc[i] = curr_st
                    direction.iloc[i] = -1.0
        prev_st = st.iloc[i]
        prev_dir = direction.iloc[i]

    return pd.DataFrame({"st": st, "dir": direction}, index=df.index)