"""Wskaźniki EMA, detekcja przecięć oraz strefy wsparcia/oporu/popytu/podaży.

Wszystkie obliczenia na cenach zamknięcia (close).
Strefy S/R obliczane na danych OHLC bez look-ahead bias.
"""

import numpy as np
import pandas as pd


def calculate_ema(prices: pd.Series, period: int) -> pd.Series:
    """Oblicza klasyczne średnie wykładnicze EMA.

    Pierwsza wartość EMA = SMA z pierwszych `period` okresów,
    następnie rekurencyjnie: EMA_t = close_t * multiplier + EMA_{t-1} * (1 - multiplier),
    gdzie multiplier = 2 / (period + 1).

    Implementacja oparta na pandas.ewm(span=period, adjust=False).
    """
    if len(prices) < period:
        return pd.Series([np.nan] * len(prices), index=prices.index)
    return prices.ewm(span=period, adjust=False).mean()


def detect_crossover(ema_fast: pd.Series, ema_slow: pd.Series) -> dict | None:
    """Wykrywa ostatnie rzeczywiste przecięcie dwóch średnich na kolejnych zamkniętych świecach.

    Zwraca dict z kluczami:
        direction: "LONG" | "SHORT"
        date: data świecy, na której doszło do przecięcia (ISO string)
        ema_fast: wartość EMA szybkiej na tej świecy
        ema_slow: wartość EMA wolnej na tej świecy
        close: cena zamknięcia tej świecy (uzupełniane przez wywołującego)
        bar_index: pozycja świecy przecięcia w serii (0 = najstarsza)

    Zasady:
    - LONG: EMA_fast[t-1] <= EMA_slow[t-1] oraz EMA_fast[t] > EMA_slow[t]
    - SHORT: EMA_fast[t-1] >= EMA_slow[t-1] oraz EMA_fast[t] < EMA_slow[t]
    - Brak przecięcia -> None
    - Nie generuje sygnału tylko na podstawie relacji > / < bez faktycznego przecięcia.
    """
    if ema_fast is None or ema_slow is None:
        return None
    if len(ema_fast) < 2 or len(ema_slow) < 2:
        return None

    # Szukamy od końca – ostatnie potwierdzone przecięcie
    for i in range(len(ema_fast) - 1, 0, -1):
        fast_prev = ema_fast.iloc[i - 1]
        slow_prev = ema_slow.iloc[i - 1]
        fast_curr = ema_fast.iloc[i]
        slow_curr = ema_slow.iloc[i]

        # Pomiń NaN
        if pd.isna(fast_prev) or pd.isna(slow_prev) or pd.isna(fast_curr) or pd.isna(slow_curr):
            continue

        # LONG: szybka przecina wolną od dołu do góry
        if fast_prev <= slow_prev and fast_curr > slow_curr:
            return {
                "direction": "LONG",
                "date": str(ema_fast.index[i]),
                "ema_fast": round(float(fast_curr), 6),
                "ema_slow": round(float(slow_curr), 6),
                "close": None,  # zostanie uzupełnione przez wywołującego
                "bar_index": i,
            }

        # SHORT: szybka przecina wolną od góry do dołu
        if fast_prev >= slow_prev and fast_curr < slow_curr:
            return {
                "direction": "SHORT",
                "date": str(ema_fast.index[i]),
                "ema_fast": round(float(fast_curr), 6),
                "ema_slow": round(float(slow_curr), 6),
                "close": None,
                "bar_index": i,
            }

    return None


# ---------------------------------------------------------------------------
# Strefy wsparcia, oporu, popytu i podaży
# ---------------------------------------------------------------------------
# Przeniesiona i dostosowana matematyka z analiza.py
# (repozytorium wsparcie_opor_xtb):
# - wykrywanie lokalnych szczytów/dołków przez argrelextrema (order)
# - grupowanie bliskich poziomów w strefy przez klasteryzację tolerancyjną
# - rozpoznawanie stref popytu/podaży na podstawie reakcji ceny
# Wszystkie obliczenia są deterministyczne i wolne od look-ahead bias.
# ---------------------------------------------------------------------------


def _reaction_strength(
    df: pd.DataFrame,
    pivot_idx: int,
    pivot_price: float,
    is_low: bool,
    look_ahead: int = 3,
) -> float:
    """Ocenia jakość reakcji ceny na punkcie zwrotnym.

    Dla swing low (is_low=True): patrzy czy cena po dołku wzrosła
    (reakcja popytowa). Dla swing high: czy cena spadła (reakcja podażowa).

    Zwraca wartość 0.0–1.0 – im wyższa, tym wyraźniejsza reakcja.
    Obliczane tylko na świecach historycznych.
    """
    n = len(df)
    if pivot_idx >= n - 1:
        return 0.0

    end_idx = min(pivot_idx + look_ahead + 1, n)
    future = df.iloc[pivot_idx + 1 : end_idx]
    if future.empty:
        return 0.0

    if is_low:
        max_high = float(future["High"].max())
        move = (max_high - pivot_price) / pivot_price if pivot_price > 0 else 0.0
    else:
        min_low = float(future["Low"].min())
        move = (pivot_price - min_low) / pivot_price if pivot_price > 0 else 0.0

    return min(max(move * 50.0, 0.0), 1.0)


def analyze_support_resistance_zones(
    df: pd.DataFrame,
    timeframe: str = "D1",
) -> list[dict]:
    """Wyznacza strefy wsparcia, oporu, popytu i podaży na podstawie danych OHLC.

    Algorytm (wszystko na cenach High/Low, nie na pikselach):

    1. Okno: ostatnie 400 zamkniętych świec.
    2. k1 = max(3, round(N*0.012)), k3 = 3*k1.
    3. Ekstrema: szczyt = High będący maksimum w promieniu k świec;
       dołek = Low będącym minimum. Skanuj dla k1 i k3.
       Każde ekstremum z k1 dostaje m=1, jeśli w odległości <= k1 świec
       jest ekstremum tego samego typu z k3, inaczej m=0.
    4. tol = (max High okna - min Low okna) * 0.022.
    5. Grupowanie (szczyty i dołki razem): dopóki są nieprzypisane punkty,
       znajdź punkt, którego sąsiedztwo |cena - p| <= tol ma największą wagę
       w = suma(1 + 0.5*m). Policz środek c tego sąsiedztwa, zbierz wszystkie
       punkty |cena - c| <= tol i usuń je z puli. Zachowaj grupę, jeśli ma >= 2
       punkty lub zawiera punkt z m=1.
    6. center = średnia cen grupy. half = min(tol*1.1, max(tol*0.5,
       (max-min grupy)/2)). lower = center - half, upper = center + half.
    7. strength = 100 * (0.55*min(1, w/6) + 0.25*świeżość + 0.20*rozpiętość),
       gdzie świeżość = średni indeks świecy / (N-1), rozpiętość =
       (max indeks - min indeks) / N.
    8. Typ względem ostatniego Close: strefa poniżej ceny = SUPPORT,
       powyżej = RESISTANCE. Jeśli średnia reakcja punktów >= 0.4, to
       odpowiednio DEMAND / SUPPLY. Cena wewnątrz strefy: typ według tego,
       czy Close >= center (SUPPORT) czy nie (RESISTANCE).
    9. status: "TESTOWANA" gdy ostatni Close w [lower, upper], inaczej
       "AKTUALNE".
    10. last_test = data ostatniej świecy, której zakres High-Low nachodzi
        na strefę.
    11. Zwraca max 8 najsilniejszych stref ze środkiem powyżej ceny i 8
        poniżej, posortowane malejąco po sile.
    """
    if df is None or df.empty:
        return []

    required = ["Open", "High", "Low", "Close"]
    if not all(c in df.columns for c in required):
        return []

    n_full = len(df)
    n_win = min(400, n_full)
    df_win = df.iloc[-n_win:].copy()

    current_price = float(df_win["Close"].iloc[-1])
    N = len(df_win)

    if N < 3:
        return []

    k1 = max(3, round(N * 0.012))
    k3 = 3 * k1

    highs = df_win["High"].values
    lows = df_win["Low"].values
    closes = df_win["Close"].values

    def scan_extrema(k: int):
        extrema = []
        n = len(highs)
        for i in range(k, n - k):
            is_high = True
            for j in range(i - k, i + k + 1):
                if highs[j] > highs[i]:
                    is_high = False
                    break
            if is_high:
                extrema.append((i, float(highs[i]), "H"))

            is_low = True
            for j in range(i - k, i + k + 1):
                if lows[j] < lows[i]:
                    is_low = False
                    break
            if is_low:
                extrema.append((i, float(lows[i]), "L"))
        return extrema

    extrema_k1 = scan_extrema(k1)
    extrema_k3 = scan_extrema(k3)

    k3_highs = set(idx for idx, _, typ in extrema_k3 if typ == "H")
    k3_lows = set(idx for idx, _, typ in extrema_k3 if typ == "L")

    points = []
    for idx, cena, typ in extrema_k1:
        m = 0
        if typ == "H":
            for k3_idx in k3_highs:
                if abs(idx - k3_idx) <= k1:
                    m = 1
                    break
        else:
            for k3_idx in k3_lows:
                if abs(idx - k3_idx) <= k1:
                    m = 1
                    break
        points.append((idx, cena, typ, m))

    win_high_max = float(np.max(highs))
    win_low_min = float(np.min(lows))
    tol = (win_high_max - win_low_min) * 0.022

    groups = []
    remaining = list(points)

    while remaining:
        best_idx_in_remaining = -1
        best_weight = -1.0

        for pi, (p_idx, p_cena, p_typ, p_m) in enumerate(remaining):
            weight = 0.0
            for _, cena, _, m in remaining:
                if abs(cena - p_cena) <= tol:
                    weight += 1.0 + 0.5 * m

            if weight > best_weight:
                best_weight = weight
                best_idx_in_remaining = pi

        p_idx, p_cena, p_typ, p_m = remaining[best_idx_in_remaining]

        neighborhood = [pt for pt in remaining if abs(pt[1] - p_cena) <= tol]
        c = sum(pt[1] for pt in neighborhood) / len(neighborhood)

        group = [pt for pt in remaining if abs(pt[1] - c) <= tol]
        remaining = [pt for pt in remaining if pt not in group]

        if len(group) >= 2 or any(pt[3] == 1 for pt in group):
            groups.append(group)

    zone_candidates = []

    for group in groups:
        prices = [pt[1] for pt in group]
        indices = [pt[0] for pt in group]
        weights = [1.0 + 0.5 * pt[3] for pt in group]
        w_sum = sum(weights)

        center = sum(prices) / len(prices)
        p_min = min(prices)
        p_max = max(prices)
        half = min(tol * 1.1, max(tol * 0.5, (p_max - p_min) / 2))
        lower = center - half
        upper = center + half

        N_minus_1 = max(N - 1, 1)
        freshness = sum(indices) / len(indices) / N_minus_1
        spread = (max(indices) - min(indices)) / N
        strength = 100.0 * (
            0.55 * min(1.0, w_sum / 6.0)
            + 0.25 * freshness
            + 0.20 * spread
        )

        reaction_vals = []
        for idx, cena, typ, m in group:
            is_low = (typ == "L")
            reaction_vals.append(
                _reaction_strength(df_win, idx, cena, is_low=is_low, look_ahead=3)
            )
        avg_reaction = sum(reaction_vals) / len(reaction_vals) if reaction_vals else 0.0

        if current_price >= center:
            base_type = "SUPPORT"
            demand_type = "DEMAND"
        else:
            base_type = "RESISTANCE"
            demand_type = "SUPPLY"

        zone_type = demand_type if avg_reaction >= 0.4 else base_type

        if lower <= current_price <= upper:
            if current_price >= center:
                zone_type = "SUPPORT"
            else:
                zone_type = "RESISTANCE"

        if lower <= current_price <= upper:
            status = "TESTOWANA"
        else:
            status = "AKTUALNE"

        last_test = None
        for i in range(len(df_win) - 1, -1, -1):
            rh = float(df_win["High"].iloc[i])
            rl = float(df_win["Low"].iloc[i])
            if rh >= lower and rl <= upper:
                last_test = str(df_win.index[i].date())
                break

        touches = len(group)

        zone_candidates.append({
            "type": zone_type,
            "lower_price": round(lower, 6),
            "upper_price": round(upper, 6),
            "center_price": round(center, 6),
            "strength": round(strength, 2),
            "touches": touches,
            "timeframe": timeframe,
            "last_test": last_test,
            "status": status,
            "source": "zone",
        })

    above = [z for z in zone_candidates if z["center_price"] > current_price]
    below = [z for z in zone_candidates if z["center_price"] <= current_price]

    above.sort(key=lambda z: z["strength"], reverse=True)
    below.sort(key=lambda z: z["strength"], reverse=True)

    result = above[:8] + below[:8]
    result.sort(key=lambda z: z["strength"], reverse=True)

    return result


# ---------------------------------------------------------------------------
# Wskaźnik SuperTrend (oparty na ATR)
# ---------------------------------------------------------------------------

def _true_range(df: pd.DataFrame) -> pd.Series:
    """True Range dla każdej świecy."""
    high = df["High"]
    low = df["Low"]
    close = df["Close"]
    prev_close = close.shift(1)
    tr1 = high - low
    tr2 = (high - prev_close).abs()
    tr3 = (low - prev_close).abs()
    tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
    return tr


def _atr(df: pd.DataFrame, period: int = 10) -> pd.Series:
    """Average True Range (Wilder's smoothing / EMA-like)."""
    tr = _true_range(df)
    return tr.ewm(alpha=1.0 / period, adjust=False).mean()


def supertrend(
    df: pd.DataFrame,
    period: int = 10,
    multiplier: float = 3.0,
) -> dict:
    """Oblicza wskaźnik SuperTrend.

    Zwraca słownik z kluczami:
        value:  lista wartości SuperTrend wyrównana do indeksu df (float lub None)
        trend:  lista kierunków (1 = wzrostowy/LONG, -1 = spadkowy/SHORT)
        upper:  lista górnej linii bazowej
        lower:  lista dolnej linii bazowej
    """
    n = len(df)
    if n == 0 or not all(c in df.columns for c in ("High", "Low", "Close")):
        empty = [None] * n
        return {"value": empty, "trend": [0] * n, "upper": empty, "lower": empty}

    atr = _atr(df, period)
    hl2 = (df["High"] + df["Low"]) / 2.0

    upper_raw = hl2 + multiplier * atr
    lower_raw = hl2 - multiplier * atr

    upper = [None] * n
    lower = [None] * n
    trend = [0] * n
    value = [None] * n

    for i in range(n):
        if i == 0:
            upper[i] = float(upper_raw.iloc[i])
            lower[i] = float(lower_raw.iloc[i])
            trend[i] = 1
            value[i] = lower[i]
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
        if prev_trend == 1:
            if curr_close <= prev_lower:
                trend[i] = -1
                value[i] = upper[i]
            else:
                trend[i] = 1
                value[i] = lower[i]
        else:
            if curr_close >= prev_upper:
                trend[i] = 1
                value[i] = lower[i]
            else:
                trend[i] = -1
                value[i] = upper[i]

    def _clean(arr):
        out = []
        for v in arr:
            if v is None or (isinstance(v, float) and pd.isna(v)):
                out.append(None)
            else:
                out.append(round(float(v), 6))
        return out

    return {
        "value": _clean(value),
        "trend": trend,
        "upper": _clean(upper),
        "lower": _clean(lower),
    }


# ---------------------------------------------------------------------------
# Poziomy Entry / Stop Loss / Take Profit
# ---------------------------------------------------------------------------

def compute_entry_sl_tp(
    df: pd.DataFrame,
    zones: list[dict],
    crossover: dict | None,
    current_price: float,
) -> dict:
    """Wyznacza poziomy Entry, Stop Loss i Take Profit na podstawie rzeczywistych danych.

    Logika:
    - Kierunek z sygnału przecięcia EMA (crossover.direction: LONG/SHORT).
    - Entry: cena zamknięcia ostatniej świecy (jeśli brak sygnału -> None).
    - SL:
        * LONG: lower_price najbliższego wsparcia/popytu (SUPPORT/DEMAND) poniżej ceny
          minus 0.25 × ATR(14). Fallback: min Low z 20 świec minus 0.25 × ATR(14).
        * SHORT: upper_price najbliższego oporu/podaży (RESISTANCE/SUPPLY) powyżej ceny
          plus 0.25 × ATR(14). Fallback: max High z 20 świec plus 0.25 × ATR(14).
    - TP:
        * LONG: bliższa krawędź (lower_price) pierwszej strefy RESISTANCE/SUPPLY powyżej
          ceny dającej RR >= 1.5. Brak takiej: entry + 2 × ryzyko.
        * SHORT: bliższa krawędź (upper_price) pierwszej strefy SUPPORT/DEMAND poniżej
          ceny dającej RR >= 1.5. Brak takiej: entry - 2 × ryzyko.
    - rr_ratio = zysk / ryzyko.

    Zwraca dict: {direction, entry, sl, tp, risk_pct, rr_ratio} lub
    {direction: None, entry: None, sl: None, tp: None} przy braku sygnału/danych.
    """
    result = {
        "direction": None,
        "entry": None,
        "sl": None,
        "tp": None,
        "risk_pct": None,
        "rr_ratio": None,
    }

    if crossover is None or current_price is None or current_price <= 0:
        return result

    direction = crossover.get("direction")
    if direction not in ("LONG", "SHORT"):
        return result

    entry = round(float(current_price), 6)

    # ATR(14) dla korekty SL
    atr_series = _atr(df, period=14)
    atr_val = float(atr_series.iloc[-1]) if len(atr_series) > 0 else 0.0
    atr_adj = 0.25 * atr_val

    supports = [
        z for z in zones
        if z.get("type") in ("SUPPORT", "DEMAND")
        and z.get("status") == "AKTUALNE"
        and z.get("upper_price", 0) < current_price
    ]
    resistances = [
        z for z in zones
        if z.get("type") in ("RESISTANCE", "SUPPLY")
        and z.get("status") == "AKTUALNE"
        and z.get("lower_price", 0) > current_price
    ]

    if direction == "LONG":
        # SL: lower_price najbliższego wsparcia/popytu poniżej ceny minus 0.25*ATR
        if supports:
            sl_zone = max(supports, key=lambda z: z["upper_price"])
            sl = round(float(sl_zone["lower_price"]) - atr_adj, 6)
        else:
            recent = df.tail(20)
            sl = round(float(recent["Low"].min()) - atr_adj, 6)

        risk = entry - sl
        if risk <= 0:
            sl = round(entry * 0.98 - atr_adj, 6)
            risk = entry - sl

        # TP: bliższa krawędź pierwszej strefy RESISTANCE/SUPPLY powyżej ceny dającej RR >= 1.5
        tp_found = None
        for zone in sorted(resistances, key=lambda z: z["lower_price"]):
            tp_candidate = float(zone["lower_price"])
            profit = tp_candidate - entry
            if profit / risk >= 1.5:
                tp_found = tp_candidate
                break

        if tp_found is not None:
            tp = round(tp_found, 6)
        else:
            tp = round(entry + 2.0 * risk, 6)

        rr_ratio = round((tp - entry) / risk, 4) if tp > entry else None
        risk_pct = round(risk / entry * 100.0, 4)

    else:  # SHORT
        # SL: upper_price najbliższego oporu/podaży powyżej ceny plus 0.25*ATR
        if resistances:
            sl_zone = min(resistances, key=lambda z: z["lower_price"])
            sl = round(float(sl_zone["upper_price"]) + atr_adj, 6)
        else:
            recent = df.tail(20)
            sl = round(float(recent["High"].max()) + atr_adj, 6)

        risk = sl - entry
        if risk <= 0:
            sl = round(entry * 1.02 + atr_adj, 6)
            risk = sl - entry

        # TP: bliższa krawędź pierwszej strefy SUPPORT/DEMAND poniżej ceny dającej RR >= 1.5
        tp_found = None
        for zone in sorted(supports, key=lambda z: z["upper_price"], reverse=True):
            tp_candidate = float(zone["upper_price"])
            profit = entry - tp_candidate
            if profit / risk >= 1.5:
                tp_found = tp_candidate
                break

        if tp_found is not None:
            tp = round(tp_found, 6)
        else:
            tp = round(entry - 2.0 * risk, 6)

        rr_ratio = round((entry - tp) / risk, 4) if entry > tp else None
        risk_pct = round(risk / entry * 100.0, 4)

    result.update({
        "direction": direction,
        "entry": entry,
        "sl": sl,
        "tp": tp,
        "risk_pct": risk_pct,
        "rr_ratio": rr_ratio,
    })
    return result
