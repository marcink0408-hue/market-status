"""Wskaźniki EMA, detekcja przecięć oraz strefy wsparcia/oporu/popytu/podaży.

Wszystkie obliczenia na cenach zamknięcia (close).
Strefy S/R obliczane na danych OHLC bez look-ahead bias.
"""

import numpy as np
import pandas as pd
from scipy.signal import argrelextrema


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


def find_swing_points(
    df: pd.DataFrame, order: int = 5
) -> tuple[list[tuple[int, float]], list[tuple[int, float]]]:
    """Wykrywa lokalne szczyty (swing highs) i dołki (swing lows).

    Algorytm z analiza.py: argrelextrema z parametrem order definiującym
    liczbę świec po obu stronach ekstremum wymaganych do potwierdzenia.

    Zwraca:
        swing_highs: lista (bar_index, cena_high) dla lokalnych maksimów
        swing_lows:  lista (bar_index, cena_low)  dla lokalnych minimów
    """
    if df is None or df.empty:
        return [], []

    required = ["High", "Low"]
    if not all(c in df.columns for c in required):
        return [], []

    high_idx = argrelextrema(df["High"].values, np.greater_equal, order=order)[0]
    low_idx = argrelextrema(df["Low"].values, np.less_equal, order=order)[0]

    swing_highs = [(int(i), float(df["High"].iloc[i])) for i in high_idx]
    swing_lows = [(int(i), float(df["Low"].iloc[i])) for i in low_idx]

    return swing_highs, swing_lows


def cluster_price_levels(
    prices: list[float], tolerance_pct: float = 0.01
) -> list[list[float]]:
    """Grupuje bliskie sobie poziomy cenowe w klastery.

    Metoda z analiza.py: kolejne ceny są dopisywane do bieżącego klastra,
    jeśli odchylają się od średniej klastra nie więcej niż tolerance_pct
    (względnie, w stosunku do ceny).

    Zwraca listę klastrów, gdzie każdy klaster to lista cen.
    """
    if not prices:
        return []

    sorted_prices = sorted(prices)
    clusters: list[list[float]] = []
    current_cluster = [sorted_prices[0]]

    for price in sorted_prices[1:]:
        cluster_mean = float(np.mean(current_cluster))
        if cluster_mean == 0:
            current_cluster.append(price)
            continue
        if abs(price - cluster_mean) / cluster_mean <= tolerance_pct:
            current_cluster.append(price)
        else:
            clusters.append(current_cluster)
            current_cluster = [price]
    clusters.append(current_cluster)

    return clusters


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


def _zone_status(
    df: pd.DataFrame,
    zone_type: str,
    lower_price: float,
    upper_price: float,
) -> str:
    """Określa czy strefa jest AKTUALNA czy PRZEBITA.

    Zasady (brak look-ahead bias – oceniamy tylko zamknięte świece):
    - SUPPORT/DEMAND: przebita jeśli Close spadł poniżej lower_price
    - RESISTANCE/SUPPLY: przebita jeśli Close wzrósł powyżej upper_price
    - W przeciwnym razie: AKTUALNE
    """
    if df is None or df.empty:
        return "AKTUALNE"

    closes = df["Close"].values
    if len(closes) == 0:
        return "AKTUALNE"

    last_close = float(closes[-1])

    if zone_type in ("SUPPORT", "DEMAND"):
        if last_close < lower_price:
            return "PRZEBITA"
    elif zone_type in ("RESISTANCE", "SUPPLY"):
        if last_close > upper_price:
            return "PRZEBITA"

    return "AKTUALNE"


def _last_test_date(
    df: pd.DataFrame,
    zone_type: str,
    lower_price: float,
    upper_price: float,
) -> str | None:
    """Znajduje datę ostatniego testu strefy.

    Test = cena dotknęła lub weszła w zakres strefy.
    Szukamy od najnowszej świecy wstecz (bez look-ahead bias).
    """
    if df is None or df.empty:
        return None

    for i in range(len(df) - 1, -1, -1):
        row_high = float(df["High"].iloc[i])
        row_low = float(df["Low"].iloc[i])

        if zone_type in ("SUPPORT", "DEMAND"):
            if row_low <= upper_price and row_high >= lower_price:
                return str(df.index[i].date())
        else:
            if row_high >= lower_price and row_low <= upper_price:
                return str(df.index[i].date())

    return None


def _calc_strength(
    touches: int,
    reaction_quality: float,
    last_test: str | None,
    total_bars: int,
    zone_type: str,
    current_price: float,
    lower_price: float,
    upper_price: float,
) -> float:
    """Oblicza siłę strefy w skali 0–100.

    Składniki:
    - Liczba dotknięć (touches) – więcej = silniejsza
    - Jakość reakcji ceny (0–1) – wyraźniejszy odbicie/odrzut = silniejsza
    - Świeżość ostatniego testu – nowszy test = silniejsza
    - Odległość od ceny bieżącej – bliższe strefy są bardziej istotne
    """
    if touches <= 0:
        return 0.0

    # Baza: liczba dotknięć (maksymalnie 40 pkt za 10+ dotknięć)
    touch_score = min(touches / 10.0, 1.0) * 40.0

    # Jakość reakcji (maksymalnie 30 pkt)
    reaction_score = reaction_quality * 30.0

    # Świeżość ostatniego testu (maksymalnie 20 pkt)
    freshness_score = 20.0 if last_test is not None else 0.0

    # Bliskość do ceny bieżącej (maksymalnie 10 pkt)
    zone_center = (lower_price + upper_price) / 2.0
    if current_price > 0:
        dist_pct = abs(current_price - zone_center) / current_price
        proximity_score = max(0.0, 10.0 * (1.0 - min(dist_pct * 10.0, 1.0)))
    else:
        proximity_score = 0.0

    strength = touch_score + reaction_score + freshness_score + proximity_score
    return min(strength, 100.0)


def _remove_duplicate_zones(zones: list[dict]) -> list[dict]:
    """Usuwa duplikaty – strefy które się niemal pokrywają (overlay > 80%)."""
    if len(zones) <= 1:
        return zones

    result: list[dict] = []
    for zone in zones:
        is_duplicate = False
        for existing in result:
            overlap_low = max(zone["lower_price"], existing["lower_price"])
            overlap_high = min(zone["upper_price"], existing["upper_price"])
            if overlap_high > overlap_low:
                overlap = overlap_high - overlap_low
                zone_range = zone["upper_price"] - zone["lower_price"]
                exist_range = existing["upper_price"] - existing["lower_price"]
                min_range = min(zone_range, exist_range)
                if min_range > 0 and overlap / min_range > 0.8:
                    is_duplicate = True
                    break
        if not is_duplicate:
            result.append(zone)

    return result


def analyze_support_resistance_zones(
    df: pd.DataFrame,
    timeframe: str = "D1",
    order: int = 5,
    tolerance_pct: float = 0.01,
    min_touches: int = 2,
    lookback_bars: int | None = None,
) -> list[dict]:
    """Wyznacza strefy wsparcia, oporu, popytu i podaży na podstawie danych OHLC.

    Algorytm oparty na sprawdzonej matematyce z analiza.py
    (repozytorium wsparcie_opor_xtb), dostosowanej do architektury market-status:

    1. Wykrywanie lokalnych szczytów i dołków (argrelextrema, order)
    2. Grupowanie bliskich poziomów w strefy (klasteryzacja tolerancyjna)
    3. Rozpoznawanie stref popytu/podaży na podstawie reakcji ceny
    4. Ocena siły strefy (dotknięcia, jakość reakcji, świeżość, bliskość ceny)
    5. Wykrywanie przebitych/unieważnionych stref
    6. Śledzenie ostatniego testu każdej strefy

    Nie modyfikuje oryginalnych danych OHLC. Nie stosuje look-ahead bias.
    Wyniki są deterministyczne: te same dane i parametry → te same strefy.

    Parametry:
        df: DataFrame z kolumnami Open, High, Low, Close (nie jest modyfikowany)
        timeframe: etykieta interwału ("D1", "W1", "MN1" itp.)
        order: odległość w świecach dla wykrywania ekstremów lokalnych (domyślnie 5)
        tolerance_pct: tolerancja cenowa dla klasteryzacji (domyślnie 0.01 = 1%)
        min_touches: minimalna liczba dotknięć dla ważnej strefy (domyślnie 2)
        lookback_bars: liczba najnowszych świec do analizy (None = wszystkie)

    Zwraca:
        Lista słowników ze strefami, posortowana malejąco po sile.
        Każdy słownik zawiera:
            type:        SUPPORT | RESISTANCE | DEMAND | SUPPLY
            lower_price: dolna granica strefy
            upper_price: górna granica strefy
            center_price: środek strefy
            strength:    siła strefy 0–100
            touches:     liczba dotknięć strefy
            timeframe:   interwał źródłowy
            last_test:   data ostatniego testu (ISO) lub None
            status:      AKTUALNE | PRZEBITA
            source:      swing_low | swing_high
    """
    if df is None or df.empty:
        return []

    required = ["Open", "High", "Low", "Close"]
    if not all(c in df.columns for c in required):
        return []

    n_bars = len(df)
    if n_bars < order * 2 + 1:
        return []

    if lookback_bars is not None and lookback_bars < n_bars:
        df_work = df.iloc[-lookback_bars:].copy()
    else:
        df_work = df.copy()

    current_price = float(df_work["Close"].iloc[-1])

    # 1. Wykrywanie swing highs i swing lows
    swing_highs, swing_lows = find_swing_points(df_work, order=order)

    zones: list[dict] = []

    # 2a. Przetwarzanie swing lows → kandydaci na SUPPORT / DEMAND
    low_prices = [p for _, p in swing_lows]
    low_clusters = cluster_price_levels(low_prices, tolerance_pct)

    low_index_map = {p: i for i, p in swing_lows}

    for cluster in low_clusters:
        if len(cluster) < min_touches:
            continue

        lower_price = min(cluster)
        upper_price = max(cluster)
        center_price = float(np.mean(cluster))
        touches = len(cluster)

        reaction_qualities = []
        for p in cluster:
            idx = low_index_map.get(p, -1)
            if idx >= 0:
                reaction_qualities.append(
                    _reaction_strength(df_work, idx, p, is_low=True)
                )
        avg_reaction = float(np.mean(reaction_qualities)) if reaction_qualities else 0.0

        zone_type = "DEMAND" if avg_reaction >= 0.4 else "SUPPORT"

        status = _zone_status(df_work, zone_type, lower_price, upper_price)

        last_test = _last_test_date(df_work, zone_type, lower_price, upper_price)

        strength = _calc_strength(
            touches, avg_reaction, last_test, n_bars,
            zone_type, current_price, lower_price, upper_price,
        )

        zones.append({
            "type": zone_type,
            "lower_price": round(lower_price, 6),
            "upper_price": round(upper_price, 6),
            "center_price": round(center_price, 6),
            "strength": round(strength, 2),
            "touches": touches,
            "timeframe": timeframe,
            "last_test": last_test,
            "status": status,
            "source": "swing_low",
        })

    # 2b. Przetwarzanie swing highs → kandydaci na RESISTANCE / SUPPLY
    high_prices = [p for _, p in swing_highs]
    high_clusters = cluster_price_levels(high_prices, tolerance_pct)

    high_index_map = {p: i for i, p in swing_highs}

    for cluster in high_clusters:
        if len(cluster) < min_touches:
            continue

        lower_price = min(cluster)
        upper_price = max(cluster)
        center_price = float(np.mean(cluster))
        touches = len(cluster)

        reaction_qualities = []
        for p in cluster:
            idx = high_index_map.get(p, -1)
            if idx >= 0:
                reaction_qualities.append(
                    _reaction_strength(df_work, idx, p, is_low=False)
                )
        avg_reaction = float(np.mean(reaction_qualities)) if reaction_qualities else 0.0

        zone_type = "SUPPLY" if avg_reaction >= 0.4 else "RESISTANCE"

        status = _zone_status(df_work, zone_type, lower_price, upper_price)

        last_test = _last_test_date(df_work, zone_type, lower_price, upper_price)

        strength = _calc_strength(
            touches, avg_reaction, last_test, n_bars,
            zone_type, current_price, lower_price, upper_price,
        )

        zones.append({
            "type": zone_type,
            "lower_price": round(lower_price, 6),
            "upper_price": round(upper_price, 6),
            "center_price": round(center_price, 6),
            "strength": round(strength, 2),
            "touches": touches,
            "timeframe": timeframe,
            "last_test": last_test,
            "status": status,
            "source": "swing_high",
        })

    # 3. Usuwanie duplikatów (strefy które się niemal pokrywają)
    zones = _remove_duplicate_zones(zones)

    # 4. Sortowanie malejąco po sile
    zones.sort(key=lambda z: z["strength"], reverse=True)

    return zones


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

    Logika (bez fikcyjnych danych):
    - Kierunek z sygnału przecięcia EMA (crossover.direction: LONG/SHORT).
    - Entry: cena zamknięcia ostatniej świecy (jeśli brak sygnału -> None).
    - SL:
        * LONG: najbliższe lower_price strefy SUPPORT/DEMAND poniżej ceny;
          fallback: najniższy Low z ostatnich 20 świec.
        * SHORT: najbliższe upper_price strefy RESISTANCE/SUPPLY powyżej ceny;
          fallback: najwyższy High z ostatnich 20 świec.
    - TP:
        * LONG: najbliższe upper_price strefy RESISTANCE/SUPPLY powyżej ceny;
          fallback: entry + 2 * ryzyko (entry - SL).
        * SHORT: najbliższe lower_price strefy SUPPORT/DEMAND poniżej ceny;
          fallback: entry - 2 * ryzyko (SL - entry).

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
        if supports:
            sl_zone = max(supports, key=lambda z: z["upper_price"])
            sl = round(float(sl_zone["upper_price"]), 6)
        else:
            recent = df.tail(20)
            sl = round(float(recent["Low"].min()), 6)

        risk = entry - sl
        if risk <= 0:
            sl = round(entry * 0.98, 6)
            risk = entry - sl

        if resistances:
            tp_zone = min(resistances, key=lambda z: z["lower_price"])
            tp = round(float(tp_zone["lower_price"]), 6)
        else:
            tp = round(entry + 2.0 * risk, 6)

        rr_ratio = round(risk / (tp - entry), 4) if tp > entry else None
        risk_pct = round(risk / entry * 100.0, 4)

    else:  # SHORT
        if resistances:
            sl_zone = min(resistances, key=lambda z: z["lower_price"])
            sl = round(float(sl_zone["lower_price"]), 6)
        else:
            recent = df.tail(20)
            sl = round(float(recent["High"].max()), 6)

        risk = sl - entry
        if risk <= 0:
            sl = round(entry * 1.02, 6)
            risk = sl - entry

        if supports:
            tp_zone = max(supports, key=lambda z: z["upper_price"])
            tp = round(float(tp_zone["upper_price"]), 6)
        else:
            tp = round(entry - 2.0 * risk, 6)

        rr_ratio = round(risk / (entry - tp), 4) if entry > tp else None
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
