"""Analiza wielointerwałowa D1 / W1 / MN1.

Łączy kontekst D1 (kierunek rynku), strukturę W1 (scenariusz, poziomy)
i kontekst MN1 (długoterminowy kierunek). Trzy wymiary są rozdzielone:

1. kierunek rynku — wyznaczany z D1, niezależny od W1/MN1;
2. jakość konfiguracji — ocena setupu na W1;
3. kontekst długoterminowy — MN1 jako potwierdzenie kierunku;
4. kwalifikacja transakcji — kierunek + konfiguracja + ryzyko.

Brak danych W1/MN1 nie oznacza automatycznie braku kierunku rynku.
Polityka decyzyjna (DecisionPolicy) jest konfigurowalna i może zostać
zastąpiona w kolejnych krokach bez przebudowy silnika.
"""

from __future__ import annotations

from typing import Optional

from ..contracts import (
    DataQuality,
    Direction,
    MarketContext,
    MarketStructure,
    MultiTimeframeAnalysis,
    Timeframe,
    TimeframeRole,
)


class MultiTimeframeAnalyzer:
    """Analityk wielointerwałowy — koordynuje D1, W1, MN1 w jedną analizę.

    Obliczenia (kontekst, struktura) wykonują moduły MARKET; ten analyzer
    tylko łączy wyniki i stosuje politykę decyzyjną.
    """

    _QUALITY_ORDER = {"NONE": 0, "WEAK": 1, "MODERATE": 2, "STRONG": 3}

    def __init__(self, policy=None):
        from ..contracts import DecisionPolicy

        self.policy = policy or DecisionPolicy()

    def analyze(
        self,
        symbol: str,
        d1_context: Optional[MarketContext] = None,
        w1_structure: Optional[MarketStructure] = None,
        mn1_context: Optional[MarketContext] = None,
        data_quality_per_timeframe: Optional[dict[str, DataQuality]] = None,
    ) -> MultiTimeframeAnalysis:
        data_quality_per_timeframe = data_quality_per_timeframe or {}
        notes: list[str] = []

        # --------------------- 1. wystarczalność danych ---------------------
        d1_ok = d1_context is not None and d1_context.error is None
        d1_complete = True
        if d1_context is not None and d1_context.data_quality is not None:
            d1_complete = d1_context.data_quality.is_complete

        w1_ok = w1_structure is not None and getattr(w1_structure, "error", None) is None
        mn1_ok = mn1_context is not None and mn1_context.error is None

        required_ok = d1_ok and d1_complete
        data_sufficient = bool(required_ok)
        if not data_sufficient:
            notes.append("Niewystarczające dane do oceny (brak kompletnych danych D1).")

        # --------------------- 2. kierunek rynku (D1) -----------------------
        direction = Direction.NONE
        if d1_ok and d1_context.trend_direction in (Direction.LONG, Direction.SHORT):
            direction = d1_context.trend_direction
        elif d1_ok:
            notes.append("Brak wiarygodnego kierunku rynku na D1 (regime RANGE / brak danych).")

        # --------------------- 3. jakość konfiguracji (W1) ------------------
        setup_quality = self._setup_quality(w1_structure, notes)
        if w1_structure is not None and getattr(w1_structure, "error", None):
            notes.append(f"Błąd struktury W1: {w1_structure.error}")
        if not w1_ok:
            notes.append("Brak danych W1 — ocena konfiguracji ograniczona.")

        # --------------------- 4. kontekst długoterminowy (MN1) -------------
        mn1_direction = Direction.NONE
        if mn1_ok and mn1_context.trend_direction in (Direction.LONG, Direction.SHORT):
            mn1_direction = mn1_context.trend_direction
        elif mn1_ok:
            notes.append("Brak wiarygodnego kierunku długoterminowego na MN1.")

        # Ocena zgodności trendów MN1/W1/D1
        trend_alignment = self._assess_trend_alignment(direction, mn1_direction, notes)

        # --------------------- 5. kwalifikacja transakcji -------------------
        trade_qualified = self._trade_qualified(
            direction, setup_quality, d1_context, w1_structure, notes
        )

        return MultiTimeframeAnalysis(
            symbol=symbol,
            d1_context=d1_context,
            w1_structure=w1_structure,
            mn1_context=mn1_context,
            direction=direction,
            setup_quality=setup_quality,
            entry_ready=trade_qualified,
            trade_qualified=trade_qualified,
            data_sufficient=data_sufficient,
            notes=notes,
        )

    # ------------------------------------------------------------------ #
    # Wewnętrzne wymiary analizy (obliczenia oddzielone od koordynacji)
    # ------------------------------------------------------------------ #

    @staticmethod
    def _setup_quality(structure: Optional[MarketStructure], notes: list[str]) -> str:
        """Jakość konfiguracji na podstawie struktury W1."""
        if structure is None:
            return "NONE"
        if getattr(structure, "error", None):
            return "NONE"
        if structure.structure_type in ("TREND_UP", "TREND_DOWN"):
            if structure.key_support is not None or structure.key_resistance is not None:
                return "STRONG"
            return "MODERATE"
        if structure.structure_type == "RANGE":
            notes.append("Struktura H4 w zakresie (RANGE) — jakość konfiguracji ograniczona.")
            return "WEAK"
        if structure.structure_type == "BREAKOUT":
            return "STRONG"
        return "NONE"

    @staticmethod
    def _assess_trend_alignment(
        d1_direction: str, mn1_direction: str, notes: list[str]
    ) -> str:
        """Ocenia zgodność trendu D1 z kontekstem MN1.

        Zwraca: 'ALIGNED', 'CONFLICT', 'NEUTRAL'.
        Nie blokuje automatycznie sygnału D1 przy konflikcie — tylko oznaczają
        go jako słabszego / niepotwierdzonego.
        """
        if d1_direction == Direction.NONE:
            return "NEUTRAL"
        if mn1_direction == Direction.NONE:
            notes.append("Brak kierunku długoterminowego (MN1) — sygnał D1 bez kontekstu MN1.")
            return "NEUTRAL"
        if d1_direction == mn1_direction:
            return "ALIGNED"
        notes.append(
            f"Konflikt trendów: D1={d1_direction}, MN1={mn1_direction} — "
            "sygnał D1 oznaczony jako niepotwierdzony długoterminowo."
        )
        return "CONFLICT"

    def _trade_qualified(
        self,
        direction: str,
        setup_quality: str,
        d1: Optional[MarketContext],
        w1: Optional[MarketStructure],
        notes: list[str],
    ) -> bool:
        """Kwalifikacja transakcji: kierunek + konfiguracja + dane do ryzyka."""
        if direction == Direction.NONE:
            return False
        if self._quality_rank(setup_quality) < self._quality_rank(self.policy.min_setup_quality):
            notes.append(
                f"Konfiguracja ({setup_quality}) poniżej wymaganej ({self.policy.min_setup_quality}) — transakcja niekwalifikowana."
            )
            return False
        if d1 is None or d1.atr is None:
            notes.append("Brak ATR (D1) — nie można skwalifikować ryzyka transakcji.")
            return False
        return True

    @classmethod
    def _quality_rank(cls, quality: str) -> int:
        return cls._QUALITY_ORDER.get(quality, 0)


def analyze_multi_timeframe(
    symbol: str,
    d1_context=None,
    w1_structure=None,
    mn1_context=None,
    data_quality_per_timeframe=None,
    policy=None,
) -> MultiTimeframeAnalysis:
    """Funkcja pomocnicza — buduje analyzer i przeprowadza analizę."""
    return MultiTimeframeAnalyzer(policy=policy).analyze(
        symbol=symbol,
        d1_context=d1_context,
        w1_structure=w1_structure,
        mn1_context=mn1_context,
        data_quality_per_timeframe=data_quality_per_timeframe,
    )