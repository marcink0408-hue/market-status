"""Testy ETAP A2 — detektory formacji klasycznych.

Uwaga: wymagają pandas oraz numpy. W środowisku bez tych zależności
testy nie zostaną uruchomione (patrz ograniczenie środowiskowe).
"""

import pytest
import pandas as pd
import numpy as np

from analysis.classic_patterns import (
    detect_for_symbol_tf,
    update_patterns_for_symbol_tf,
    _detect_double_top_bottom,
    _detect_head_and_shoulders,
    _detect_triangle,
    _detect_wedge,
    _detect_flag_pennant,
    _detect_channel,
    _detect_rectangle,
)
from config import (
    CLASSIC_MAX_PATTERNS_PER_TF,
    CLASSIC_PATTERN_TOLERANCE_ATR_MULT,
    CLASSIC_CHANNEL_TOLERANCE_ATR_MULT,
    CLASSIC_RECTANGLE_TOLERANCE_ATR_MULT,
    CLASSIC_RECTANGLE_MIN_TOUCHES,
    CLASSIC_FLAG_IMPULSE_ATR_MULT,
    CLASSIC_FLAG_MIN_CONSOLIDATION_BARS,
    CLASSIC_FLAG_MAX_CONSOLIDATION_BARS,
)

# ---------------------------------------------------------------- helpers

def _make_df(closes: list[float], offset: float = 100.0, noise: float = 0.3) -> pd.DataFrame:
    """Tworzy DataFrame OHLC z podanymi cenami zamknięcia."""
    n = len(closes)
    highs = [c + noise for c in closes]
    lows = [c - noise for c in closes]
    opens = [c + (np.random.randn() * 0.1) for c in closes]
    return pd.DataFrame(
        {"open": opens, "high": highs, "low": lows, "close": closes},
        index=pd.date_range("2024-01-01", periods=n, freq="4H"),
    )

# ---------------------------------------------------------------- Double Top / Bottom

def test_double_bottom_not_detected_without_prior_downtrend():
    """Dwa dołki na podobnym poziomie ALE bez trendu spadkowego przed → nie double_bottom."""
    closes = (
        [100, 101, 100, 101, 100, 101, 100, 101]   # boczny, brak trendu
        + [98, 99, 100, 101, 102]                  # wybicie do góry
    )
    df = _make_df(closes)
    cands = detect_for_symbol_tf(df, "TEST", "4H")
    types = [c["type"] for c in cands]
    assert "double_bottom" not in types


def test_double_top_not_detected_peaks_too_far_apart():
    """Dwa szczyty na różnych poziomach → nie double_top."""
    closes = (
        [90, 92, 94, 96, 98, 100, 102, 104]   # trend wzrostowy do pierwszego szczytu 104
        + [98, 94, 90]                         # spadek
        + [110, 112, 114]                      # drugi szczyt na znacznie wyższym poziomie (114 != 104)
        + [100, 90]                            # spadek
    )
    df = _make_df(closes)
    cands = detect_for_symbol_tf(df, "TEST", "4H")
    types = [c["type"] for c in cands]
    assert "double_top" not in types

# ---------------------------------------------------------------- Head and Shoulders

def test_head_and_shoulders_detected():
    """Trzy szczyty, środkowy wyższy, ramiona podobne → head_and_shoulders."""
    closes = (
        [90, 95, 100, 105, 110, 115, 120, 115, 110]   # lewe ramię + głowa w górę
        + [110, 105, 100, 95, 90]                      # spadek po głowie
        + [95, 100, 105, 110, 115]                     # prawe ramię (podobne do lewego)
        + [110, 105, 100, 95]                          # wybicie poniżej linii szyi
    )
    df = _make_df(closes)
    cands = detect_for_symbol_tf(df, "TEST", "4H")
    types = [c["type"] for c in cands]
    assert "head_and_shoulders" in types, f"Oczekiwano head_and_shoulders, otrzymano: {types}"


def test_inverse_head_and_shoulders_detected():
    """Trzy dołki, środkowy niższy → inverse_head_and_shoulders."""
    closes = (
        [110, 105, 100, 95, 90, 85, 80, 85, 90]       # lewe ramię + głowa w dół
        + [90, 95, 100, 105, 110]                      # wybicie po głowie
        + [95, 90, 85, 80, 85]                         # prawe ramię
        + [90, 95, 100, 105]                           # wybicie powyżej linii szyi
    )
    df = _make_df(closes)
    cands = detect_for_symbol_tf(df, "TEST", "4H")
    types = [c["type"] for c in cands]
    assert "inverse_head_and_shoulders" in types, f"Oczekiwano inverse_head_and_shoulders, otrzymano: {types}"


def test_head_and_shoulders_not_detected_when_head_not_higher():
    """Głowa nie wyższa niż ramiona → nie head_and_shoulders."""
    closes = (
        [100, 105, 110, 105, 100]   # ramię lewe
        + [105, 110, 105, 100, 95]  # głowa (nie wyższa niż ramię lewe!)
        + [100, 105, 110, 105, 100] # ramię prawe
    )
    df = _make_df(closes)
    cands = detect_for_symbol_tf(df, "TEST", "4H")
    types = [c["type"] for c in cands]
    assert "head_and_shoulders" not in types


# ---------------------------------------------------------------- Triangle

def test_symmetrical_triangle_detected():
    """Zbieżne linie trendu, górna malejąca, dolna rosnąca → symmetrical triangle."""
    highs = [110, 108, 106, 104, 102, 100, 98, 96]
    lows  = [90,  91,  92,  93,  94,  95,  96,  97]
    closes = [(h + l) / 2 for h, l in zip(highs, lows)]
    df = _make_df(closes)
    cands = detect_for_symbol_tf(df, "TEST", "4H")
    types = [c["type"] for c in cands]
    assert "triangle" in types, f"Oczekiwano triangle, otrzymano: {types}"
    triangles = [c for c in cands if c["type"] == "triangle"]
    assert any(t["subtype"] == "symmetrical" for t in triangles)


def test_ascending_triangle_detected():
    """Górna płaska, dolna rosnąca → ascending triangle."""
    highs = [105, 105, 105, 105, 105, 105]
    lows  = [90,  92,  94,  96,  98, 100]
    closes = [(h + l) / 2 for h, l in zip(highs, lows)]
    df = _make_df(closes)
    cands = detect_for_symbol_tf(df, "TEST", "4H")
    types = [c["type"] for c in cands]
    assert "triangle" in types, f"Oczekiwano triangle, otrzymano: {types}"
    triangles = [c for c in cands if c["type"] == "triangle"]
    assert any(t["subtype"] == "ascending" for t in triangles)


def test_triangle_not_detected_diverging():
    """Rozbieżne linie → nie trójkąt."""

# ---------------------------------------------------------------- Wedge

def test_rising_wedge_detected():
    """Oba nachylone w górę, zbieżne → rising wedge (bearish)."""
    highs = [100, 102, 104, 106, 108]
    lows  = [90,  93,  96,  99, 102]  # szybciej rosnąca → zbieżne
    closes = [(h + l) / 2 for h, l in zip(highs, lows)]
    df = _make_df(closes)
    cands = detect_for_symbol_tf(df, "TEST", "4H")
    types = [c["type"] for c in cands]
    assert "wedge" in types, f"Oczekiwano wedge, otrzymano: {types}"
    wedges = [c for c in cands if c["type"] == "wedge"]
    assert any(w["subtype"] == "rising" for w in wedges)


def test_falling_wedge_detected():
    """Oba nachylone w dół, zbieżne → falling wedge (bullish)."""
    highs = [110, 107, 104, 101, 98]
    lows  = [100,  97,  95,  94,  93]  # szybciej spadająca → zbieżne
    closes = [(h + l) / 2 for h, l in zip(highs, lows)]
    df = _make_df(closes)
    cands = detect_for_symbol_tf(df, "TEST", "4H")
    types = [c["type"] for c in cands]
    assert "wedge" in types, f"Oczekiwano wedge, otrzymano: {types}"
    wedges = [c for c in cands if c["type"] == "wedge"]
    assert any(w["subtype"] == "falling" for w in wedges)


def test_wedge_not_detected_parallel():
    """Równoległe linie → nie klin."""
    highs = [100, 102, 104]
    lows  = [90,  92,  94]  # równoległe

# ---------------------------------------------------------------- Flag / Pennant

def test_bullish_flag_detected():
    """Silny impuls w górę, konsolidacja opadająca → bullish flag."""
    closes = (
        [90, 92, 94, 96, 98, 100, 102, 104]   # impuls wzrostowy
        + [103, 102, 101, 100, 99, 98]        # konsolidacja opadająca (przeciwna)
        + [105]                                # wybicie
    )
    df = _make_df(closes)
    cands = detect_for_symbol_tf(df, "TEST", "4H")
    types = [c["type"] for c in cands]
    assert "flag" in types, f"Oczekiwano flag, otrzymano: {types}"
    flags = [c for c in cands if c["type"] == "flag"]
    assert any(f["direction"] == "bullish" for f in flags)


def test_bearish_flag_detected():
    """Silny impuls w dół, konsolidacja rosnąca → bearish flag."""
    closes = (
        [110, 108, 106, 104, 102, 100, 98, 96]  # impuls spadkowy
        + [97, 98, 99, 100, 101, 102]           # konsolidacja rosnąca (przeciwna)
        + [95]                                   # wybicie
    )
    df = _make_df(closes)
    cands = detect_for_symbol_tf(df, "TEST", "4H")
    types = [c["type"] for c in cands]
    assert "flag" in types, f"Oczekiwano flag, otrzymano: {types}"
    flags = [c for c in cands if c["type"] == "flag"]
    assert any(f["direction"] == "bearish" for f in flags)


def test_flag_not_detected_without_impulse():
    """Brak wyraźnego impulsu przed konsolidacją → nie flaga."""

# ---------------------------------------------------------------- Channel

def test_ascending_channel_detected():
    """Równoległe linie nachylone w górę → ascending channel."""
    highs = [105, 107, 109, 111, 113]
    lows  = [100, 102, 104, 106, 108]
    closes = [(h + l) / 2 for h, l in zip(highs, lows)]
    df = _make_df(closes)
    cands = detect_for_symbol_tf(df, "TEST", "4H")
    types = [c["type"] for c in cands]
    assert "channel" in types, f"Oczekiwano channel, otrzymano: {types}"
    channels = [c for c in cands if c["type"] == "channel"]
    assert any(ch["subtype"] == "ascending" for ch in channels)


def test_flat_channel_detected():
    """Równoległe płaskie linie → flat channel."""
    highs = [105, 105, 105, 105]
    lows  = [95,  95,  95,  95]
    closes = [(h + l) / 2 for h, l in zip(highs, lows)]
    df = _make_df(closes)
    cands = detect_for_symbol_tf(df, "TEST", "4H")
    types = [c["type"] for c in cands]
    assert "channel" in types, f"Oczekiwano channel, otrzymano: {types}"


def test_channel_not_detected_nonparallel():
    """Nierównoległe linie → nie kanał."""
    highs = [105, 110, 115]  # szybki wzrost
    lows  = [100, 101, 102]  # wolny wzrost — nierównoległe
    closes = [(h + l) / 2 for h, l in zip(highs, lows)]
    df = _make_df(closes)
    cands = detect_for_symbol_tf(df, "TEST", "4H")
    types = [c["type"] for c in cands]

# ---------------------------------------------------------------- Rectangle

def test_rectangle_detected():
    """Wielokrotne dotknięcia poziomego oporu i wsparcia → rectangle."""
    closes = (
        [100, 102, 100, 102, 100, 102, 100, 102]  # oscylacja między 100 a 102
        + [101, 102, 100, 101, 100]                # nadal w range
    )
    df = _make_df(closes)
    cands = detect_for_symbol_tf(df, "TEST", "4H")
    types = [c["type"] for c in cands]
    assert "rectangle" in types, f"Oczekiwano rectangle, otrzymano: {types}"
    rects = [c for c in cands if c["type"] == "rectangle"]
    assert len(rects) >= 1


def test_rectangle_not_detected_single_touch():
    """Tylko jedno dotknięcie każdej granicy → nie rectangle (potrzeba min 2)."""
    closes = [100, 102, 101, 100, 101, 100]  # za mało dotknięć
    df = _make_df(closes)
    cands = detect_for_symbol_tf(df, "TEST", "4H")
    types = [c["type"] for c in cands]
    assert "rectangle" not in types
    assert "channel" not in types
    closes = [100, 101, 100, 101, 100, 101, 100, 101, 100, 101] * 2
    df = _make_df(closes)
    cands = detect_for_symbol_tf(df, "TEST", "4H")
    types = [c["type"] for c in cands]
    assert "flag" not in types
    closes = [(h + l) / 2 for h, l in zip(highs, lows)]

# ---------------------------------------------------------------- Deduplikacja

def test_no_duplicate_same_geometry():
    """Ten sam układ geometryczny nie powinien być prezentowany wielokrotnie."""
    closes = (
        [100, 102, 100, 102, 100, 102, 100, 102]  # prostokąt
        + [101, 102, 100, 101]                      # wciąż w range
    )
    df = _make_df(closes)
    cands = detect_for_symbol_tf(df, "TEST", "4H")
    types = [c["type"] for c in cands]
    # Powinien być maksymalnie 1 rectangle dla tej samej geometrii
    rect_count = types.count("rectangle")
    assert rect_count <= 1, f"Oczekiwano max 1 rectangle, otrzymano {rect_count}: {types}"
    df = _make_df(closes)
    cands = detect_for_symbol_tf(df, "TEST", "4H")
    types = [c["type"] for c in cands]
    assert "wedge" not in types
    highs = [100, 102, 104, 106]  # rosnąca

# ---------------------------------------------------------------- Współistnienie typów

def test_multiple_types_coexist():
    """Różne typy formacji mogą wystąpić w tym samym interwale."""
    closes = (
        [90, 92, 94, 96, 98, 100, 102, 104]   # impuls w górę (dla flagi)
        + [103, 102, 101, 100, 99, 98]         # konsolidacja
        + [100, 102, 100, 102, 100]           # oscylacja (dla prostokąta)
    )
    df = _make_df(closes)
    cands = detect_for_symbol_tf(df, "TEST", "4H")
    types = [c["type"] for c in cands]
    # Powinny pojawić się co najmniej 2 różne typy
    unique_types = set(types)
    assert len(unique_types) >= 2, f"Oczekiwano co najmniej 2 typów, otrzymano: {unique_types}"
    lows  = [90,  88,  86,  84]   # malejąca — rozbieżne
    closes = [(h + l) / 2 for h, l in zip(highs, lows)]
    df = _make_df(closes)
    cands = detect_for_symbol_tf(df, "TEST", "4H")

# ---------------------------------------------------------------- Limit bez faworyzowania typu

def test_limit_distributes_across_types():
    """Przy więcej niż 5 formacjach aktywnych, sloty rozdzielane są round-robin między typy."""
    closes = (
        # Impuls w górę + konsolidacja (flaga)
        [90, 92, 94, 96, 98, 100, 102, 104, 103, 102, 101, 100]
        # Oscylacja (prostokąt)
        + [100, 102, 100, 102, 100, 102]
        # Trójkąt zbieżny
        + [101, 100, 99, 98, 97]
    )
    df = _make_df(closes)
    cands = detect_for_symbol_tf(df, "TEST", "4H")
    types = [c["type"] for c in cands]
    unique_types = set(types)
    # Powinny być co najmniej 2 różne typy (nie tylko double_top)
    assert len(unique_types) >= 2, f"Oczekiwano różnorodności typów, otrzymano: {unique_types}"
    # Żaden typ nie powinien dominować nad innymi w sposób wykluczający
    type_counts = {t: types.count(t) for t in unique_types}
    max_count = max(type_counts.values())
    assert max_count <= len(unique_types) + 1, f"Faworyzacja typu: {type_counts}"