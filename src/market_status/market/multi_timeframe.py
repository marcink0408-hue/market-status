"""Analiza wielointerwałowa D1 / H4 / H1.

Łączy kontekst D1 (kierunek rynku), strukturę H4 (scenariusz, poziomy)
i opcjonalne dane H1 (warunki aktywacji). Cztery wymiary są rozdzielone:

1. kierunek rynku — wyznaczany z D1, niezależny od triggera H1;
2. jakość konfiguracji — ocena setupu na H4;
3. gotowość do wejścia — trigger/warunki wejścia (H1);
4. kwalifikacja transakcji — kierunek + konfiguracja + ryzyko.

Brak triggera H1 nie oznacza automatycznie braku kierunku rynku.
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
    """Analityk wielointerwałowy — koordynuje D1, H4, H1 w jedną analizę.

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
        h4_structure: Optional[MarketStructure] = None,
        h1_context: Optional[MarketContext] = None,
        data_quality_per_timeframe: Optional[dict[str, DataQuality]] = None,
    ) -> MultiTimeframeAnalysis:
        data_quality_per_timeframe = data_quality_per_timeframe or {}
        notes: list[str] = []

        # --------------------- 1. wystarczalność danych ---------------------
        d1_ok = d1_context is not None and d1_context.error is None
        d1_complete = True
        if d1_context is not None and d1_context.data_quality is not None:
            d1_complete = d1_context.data_quality.is_complete

        h4_ok = h4_structure is not None and getattr(h4_structure, "error", None) is None
        h1_ok = h1_context is not None and h1_context.error is None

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

        # --------------------- 3. jakość konfiguracji (H4) ------------------
        setup_quality = self._setup_quality(h4_structure, notes)
        if h4_structure is not None and getattr(h4_structure, "error", None):
            notes.append(f"Błąd struktury H4: {h4_structure.error}")
        if not h4_ok:
            notes.append("Brak danych H4 — ocena konfiguracji ograniczona.")

        # --------------------- 4. gotowość do wejścia (H1) ------------------
        entry_ready = self._entry_ready(h1_context, direction, notes)
        if direction != Direction.NONE and not entry_ready and self.policy.allow_direction_without_trigger:
            notes.append("Kierunek wyznaczony (D1), ale brak triggera wejścia (H1) — kierunek ≠ gotowość.")

        # --------------------- 5. kwalifikacja transakcji -------------------
        trade_qualified = self._trade_qualified(
            direction, setup_quality, d1_context, h4_structure, notes
        )

        return MultiTimeframeAnalysis(
            symbol=symbol,
            d1_context=d1_context,
            h4_structure=h4_structure,
            h1_context=h1_context,
            direction=direction,
            setup_quality=setup_quality,
            entry_ready=entry_ready,
            trade_qualified=trade_qualified,
            data_sufficient=data_sufficient,
            notes=notes,
        )

    # ------------------------------------------------------------------ #
    # Wewnętrzne wymiary analizy (obliczenia oddzielone od koordynacji)
    # ------------------------------------------------------------------ #

    @staticmethod
    def _setup_quality(structure: Optional[MarketStructure], notes: list[str]) -> str:
        """Jakość konfiguracji na podstawie struktury H4."""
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
    def _entry_ready(h1: Optional[MarketContext], direction: str, notes: list[str]) -> bool:
        """Gotowość do wejścia — warunki aktywacji na H1.

        W tej wersji reguły triggera H1 jeszcze nie są wdrożone, więc
        brak danych H1 oznacza entry_ready = False, co nie wpływa na kierunek.
        """
        if h1 is None:
            notes.append("Brak danych H1 — trigger wejścia nie wyznaczony.")
            return False
        if h1.error:
            notes.append(f"Błąd danych H1: {h1.error}")
            return False
        # Placeholder na przyszłe reguły triggera H1 (przyczynowe, na zamknięciu świecy).
        return False

    def _trade_qualified(
        self,
        direction: str,
        setup_quality: str,
        d1: Optional[MarketContext],
        h4: Optional[MarketStructure],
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
    h4_structure=None,
    h1_context=None,
    data_quality_per_timeframe=None,
    policy=None,
) -> MultiTimeframeAnalysis:
    """Funkcja pomocnicza — buduje analyzer i przeprowadza analizę."""
    return MultiTimeframeAnalyzer(policy=policy).analyze(
        symbol=symbol,
        d1_context=d1_context,
        h4_structure=h4_structure,
        h1_context=h1_context,
        data_quality_per_timeframe=data_quality_per_timeframe,
    )