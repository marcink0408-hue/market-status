"""Testy tabeli kierunku (lite/trend.py: direction).

Wszystkie wiersze tabeli: (1D, 4H, data_ok) -> kierunek, conviction, reason.
"""

import pytest

from lite.trend import BRAK, DOWN, LONG, RANGE, SHORT, UNKNOWN, UP, direction


@pytest.mark.parametrize(
    "t1, t4, data_ok, exp_dir, exp_conv, exp_contains",
    [
        (UP, UP, True, LONG, "wysoka", "1D UP i 4H UP"),
        (DOWN, DOWN, True, SHORT, "wysoka", "1D DOWN i 4H DOWN"),
        (RANGE, UP, True, LONG, "niska", "1D RANGE, 4H UP"),
        (RANGE, DOWN, True, SHORT, "niska", "1D RANGE, 4H DOWN"),
        (UP, DOWN, True, BRAK, "brak", "Trendy przeciwne"),
        (DOWN, UP, True, BRAK, "brak", "Trendy przeciwne"),
        (UP, RANGE, True, BRAK, "brak", "brak potwierdzenia kierunku na 4H"),
        (DOWN, RANGE, True, BRAK, "brak", "brak potwierdzenia kierunku na 4H"),
        (RANGE, RANGE, True, BRAK, "brak", "brak wyraźnego trendu"),
        (UNKNOWN, UP, True, BRAK, "brak", "UNKNOWN"),
        (UP, UNKNOWN, True, BRAK, "brak", "UNKNOWN"),
        (UNKNOWN, UNKNOWN, True, BRAK, "brak", "UNKNOWN"),
        (UP, UP, False, BRAK, "brak", "Dane nieaktualne"),
        (DOWN, DOWN, False, BRAK, "brak", "Dane nieaktualne"),
        (RANGE, RANGE, False, BRAK, "brak", "Dane nieaktualne"),
    ],
)
def test_direction_table(t1, t4, data_ok, exp_dir, exp_conv, exp_contains):
    d, c, r = direction(t1, t4, data_ok)
    assert d == exp_dir
    assert c == exp_conv
    assert isinstance(r, str) and len(r) > 0
    assert exp_contains in r, f"reason '{r}' nie zawiera '{exp_contains}'"


def test_direction_reasons_are_polish():
    """Reason jest niepustym stringiem po polsku (znaki diakrytyczne)."""
    _, _, r = direction(RANGE, RANGE, True)
    assert isinstance(r, str) and len(r) > 0
    assert any(ch in r for ch in "ąęłńóśźż"), r


def test_direction_unknown_combinations_exhaustive():
    for t1 in (UP, DOWN, RANGE, UNKNOWN):
        for t4 in (UP, DOWN, RANGE, UNKNOWN):
            d, c, r = direction(t1, t4, True)
            assert d in (LONG, SHORT, BRAK)
            assert c in ("wysoka", "niska", "brak")
            assert isinstance(r, str) and r
