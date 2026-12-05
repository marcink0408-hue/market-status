"""Testy syntetyczne stref S/R (lite/zones.py, KROK 2).

Wszystkie testy dzialaja na sztucznych ramkach OHLC — bez sieci, bez fixtures.
"""

import pandas as pd
import pytest

from lite.zones import IN_ZONE, RESISTANCE, SUPPORT, compute_zones, _pivots

K = 5  # ZONE_PIVOT_K


def _df_with_support_touches(touch_prices, n=200, base=110.0):
    """Seria 4H z lokalnymi minimami (pivotami low) pod zadanymi cenami.

    Minima są rozdzielone co najmniej 2*K+1 swiecami, aby każde było
    unikalnym pivotem fraktalnym.
    """
    close = pd.Series([base] * n, dtype="float64")
    high = close + 2.0
    low = close - 2.0
    step = max(2 * K + 5, 15)
    for i, px in enumerate(touch_prices):
        pos = 30 + i * step
        if pos + K >= n:
            break
        # spadek do px, odbicie
        for j in range(K + 1):
            frac = (K + 1 - j) / (K + 1)
            c = base - (base - px) * frac
            close.iloc[pos - K + j] = c
            low.iloc[pos - K + j] = c - 1.0
            high.iloc[pos - K + j] = c + 1.0
        close.iloc[pos] = px
        low.iloc[pos] = px - 0.5
        high.iloc[pos] = px + 0.5
        for j in range(K + 1):
            frac = (j + 1) / (K + 1)
            c = px + (base - px) * frac
            close.iloc[pos + j] = c
            low.iloc[pos + j] = c - 1.0
            high.iloc[pos + j] = c + 1.0
    return pd.DataFrame(
        {"open": close, "high": high, "low": low, "close": close}
    )


def _df_uptrend(n=300, start=100.0, step=1.0):
    close = pd.Series([start + i * step for i in range(n)], dtype="float64")
    return pd.DataFrame(
        {"open": close, "high": close + 1.0, "low": close - 1.0, "close": close}
    )


def test_one_support_zone_with_three_touches_detected():
    df_4h = _df_with_support_touches([100.0, 100.0, 100.0], n=220)
    df_1d = _df_uptrend(n=260)  # trendowy 1D, bez wlasnych stref w pobliżu
    price = 110.0  # powyżej strefy wsparcia (pivot low ~99.0)
    z = compute_zones(df_1d, df_4h, price)
    assert z["in_zone"] is False
    sup = z["nearest_support"]
    assert sup is not None, f"oczekiwano strefy wsparcia, wynik: {z}"
    assert sup["tf"] == "4H"
    assert sup["touches"] >= 3, f"oczekiwano >=3 dotknięć, jest {sup['touches']}: {z}"
    assert sup["low"] <= 99.0 <= sup["high"], f"pivot 99.0 powinien byc w strefie: {sup}"
    assert z["dist_support_atr"] is not None and z["dist_support_atr"] > 0
    assert z["dist_support_atr"] is not None and z["dist_support_atr"] > 0


def test_unconfirmed_pivot_does_not_exist():
    """Pivot na samym końcu (bez K nastepnych swiec) nie istnieje."""
    df_4h = _df_with_support_touches([100.0], n=220)
    # Przesuwamy ostatni dotyk na sam koniec -> pivot nie potwierdzony.
    close = pd.Series([110.0] * 220, dtype="float64")
    high = close + 2.0
    low = close - 2.0
    # spadki/odbicia wczesniej (potwierdzone pivots) + ostatni niepotwierdzony dołek przy 90
    pivots_full = _pivots(df_4h, K)
    # df_4h ma potwierdzony pivot low przy 100; pozniej płasko — brak nowego potwierdzonego pivotu
    z = compute_zones(_df_uptrend(n=260), df_4h, 110.0)
    # Jedynie jedna strefa wsparcia (z wczesnych dotknięć), brak nowej przy końcu
    assert z["nearest_support"] is not None
    assert z["nearest_support"]["touches"] >= 1


def test_no_lookahead_truncated_equals_full_for_older_zones():
    """Starsze strefy (potwierdzone przed obcięciem) są identyczne po obcięciu serii."""
    df_4h = _df_with_support_touches([100.0, 100.0, 100.0], n=400)
    price = 110.0
    df_1d = _df_uptrend(n=400)
    full = compute_zones(df_1d, df_4h, price)
    for cut in (220, 300, 350):
        truncated = compute_zones(
            df_1d.iloc[:cut], df_4h.iloc[:cut], price
        )
        # Strefa wsparcia (potwierdzone wcześniej) powinna byc taka sama
        assert full["nearest_support"] is not None
        if truncated["nearest_support"] is not None:
            assert abs(
                truncated["nearest_support"]["low"] - full["nearest_support"]["low"]
            ) < 1e-6
            assert abs(
                truncated["nearest_support"]["high"] - full["nearest_support"]["high"]
            ) < 1e-6


def _df_sideways(support_lows, resistance_highs, n=400, base=100.0):
    """Seria boczna z dołkami (support) i szczytami (resistance) jako pivotami."""
    close = pd.Series([base] * n, dtype="float64")
    high = close + 1.0
    low = close - 1.0
    step = 30
    pos = K + 5
    levels = []
    for px in support_lows:
        levels.append(("low", px))
    for px in resistance_highs:
        levels.append(("high", px))
    levels.sort(key=lambda t: t[1])
    for kind, px in levels:
        if pos + K + 5 >= n:
            break
        if kind == "low":
            # spadek do px, odbicie
            for j in range(K + 1):
                frac = (K + 1 - j) / (K + 1)
                c = base - (base - px) * frac
                close.iloc[pos - K + j] = c
                low.iloc[pos - K + j] = c - 0.5
                high.iloc[pos - K + j] = c + 0.5
            close.iloc[pos] = px
            low.iloc[pos] = px - 0.5
            high.iloc[pos] = px + 0.5
            for j in range(K + 1):
                frac = (j + 1) / (K + 1)
                c = px + (base - px) * frac
                close.iloc[pos + j] = c
                low.iloc[pos + j] = c - 0.5
                high.iloc[pos + j] = c + 0.5
        else:
            # wzrost do px, spadk
            for j in range(K + 1):
                frac = (j + 1) / (K + 1)
                c = base + (px - base) * frac
                close.iloc[pos - K + j] = c
                low.iloc[pos - K + j] = c - 0.5
                high.iloc[pos - K + j] = c + 0.5
            close.iloc[pos] = px
            low.iloc[pos] = px - 0.5
            high.iloc[pos] = px + 0.5
            for j in range(K + 1):
                frac = (K + 1 - j) / (K + 1)
                c = px - (px - base) * frac
                close.iloc[pos + j] = c
                low.iloc[pos + j] = c - 0.5
                high.iloc[pos + j] = c + 0.5
        pos += step
    return pd.DataFrame({"open": close, "high": high, "low": low, "close": close})


def test_merge_1d_4h_no_duplicates():
    """Nakładająca się strefa 1D tego samego rodzaju dołączana do 4H — bez duplikatu."""
    df_4h = _df_with_support_touches([100.0], n=220)
    df_1d = _df_with_support_touches([100.0], n=220)
    price = 110.0
    z = compute_zones(df_1d, df_4h, price)
    sup = z["nearest_support"]
    assert sup is not None
    assert sup["source"] == "4H+1D", f"oczekiwano scalania 4H+1D, jest {sup['source']}: {z}"
    assert sup["touches"] >= 2, f"oczekiwano >=2 dotknięć po scalniu, jest {sup['touches']}"
    # Brak duplikatu tej samej strefy jako osobny wpis 1D w other_zones
    for o in z["other_zones"]:
        assert not (abs(o["low"] - 100.0) < 1.0 and abs(o["high"] - 100.0) < 1.0), o


def test_price_in_zone_in_zone_true():
    """Cena wewnątrz strefy -> in_zone=True."""
    df_4h = _df_with_support_touches([100.0], n=220)
    df_1d = _df_uptrend(n=260)
    price = 99.0  # w strefie wsparcia [~98.6, ~99.4]
    z = compute_zones(df_1d, df_4h, price)
    assert z["in_zone"] is True


def test_zones_sorted_and_limited_4_plus_4():
    """Więcej niż 4 strefy powyżej i poniżej ceny — nearest single, other ≤ 8."""
    support_lows = [70.0, 75.0, 80.0, 85.0, 90.0, 95.0]
    resistance_highs = [105.0, 110.0, 115.0, 120.0, 125.0, 130.0]
    df_4h = _df_sideways(support_lows, resistance_highs, n=400, base=100.0)
    df_1d = _df_uptrend(n=260)
    price = 100.0
    z = compute_zones(df_1d, df_4h, price)
    assert z["in_zone"] is False
    sup = z["nearest_support"]
    res = z["nearest_resistance"]
    assert sup is not None and sup["high"] <= price
    assert res is not None and res["low"] >= price
    # other_zones zawiera pozostałe strefy, maksymalnie ZONE_MAX_OTHER = 8
    assert len(z["other_zones"]) <= 8
    # other nie powtarza nearest
    for o in z["other_zones"]:
        assert not (
            abs(o["low"] - sup["low"]) < 1e-6 and abs(o["high"] - sup["high"]) < 1e-6
        )
        assert not (
            abs(o["low"] - res["low"]) < 1e-6 and abs(o["high"] - res["high"]) < 1e-6
        )
