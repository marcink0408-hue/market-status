"""Kontrola lookahead bias — narzędzia do wykrywania i zapobiegania
użyciu danych z przyszłości w detekcji sygnałów i backtecście.

Zasada: detekcja sygnału może używać tylko danych znanych w momencie
zamknięcia świecy t (przyczynowo). Żadne obliczenia nie mogą sięgnąć
po indeks i+1 lub późniejsze w fazie detekcji.
"""

from __future__ import annotations

from typing import Optional

import pandas as pd


def assert_no_future_columns(df: pd.DataFrame, allowed_columns: list[str]) -> Optional[str]:
    """Sprawdza czy ramka zawiera tylko dozwolone kolumny.

    Zwraca komunikat błędu lub None gdy wszystko jest w porządku.
    Używane do wykrywania przypadkowego dodania kolumn z przyszłymi danymi.
    """
    extra = set(df.columns) - set(allowed_columns)
    if extra:
        return f"Niedozwolone kolumny (potencjalny lookahead): {', '.join(sorted(extra))}"
    return None


def check_shift_usage(code_snippet: str) -> list[str]:
    """Heurystyczna检查 użycia shift() z ujemnymi wartościami (potencjalny lookahead).

    shift(-n) odwołuje się do danych z przyszłości — zakazane w detekcji sygnałów.
    """
    warnings: list[str] = []
    if "shift(-" in code_snippet:
        warnings.append("Użyto shift z ujemną wartością — potencjalny lookahead bias")
    if "iloc[" in code_snippet and "i+1" in code_snippet:
        warnings.append("Odwołanie do i+1 — potencjalny lookahead w detekcji")
    return warnings


def is_causal_index_access(df: pd.DataFrame, index: int, max_index: int) -> bool:
    """Sprawdza czy dostęp do indeksu jest przyczynowy (nie wykracza poza znane dane).

    max_index to najwyższy indeks znany w momencie obliczeń (zazwyczaj len(df) - 1
    dla ostatniej zamkniętej świecy).
    """
    return index <= max_index