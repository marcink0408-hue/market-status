"""Generowanie końcowej oceny — wyznacza status instrumentu (READY/WATCH/NO_SETUP/DATA_ERROR)

na podstawie wyników strategii i sygnałów. Brak triggera H1 nie oznacza
automatycznie braku kierunku rynku — kierunek i gotowość to osobne zagadnienia.
"""

from __future__ import annotations

from ..contracts import MarketAnalysis, SignalStatus


def determine_instrument_status(analysis: MarketAnalysis) -> str:
    """Wyznacza status instrumentu na podstawie analizy.

    Zasady:
    - Jeśli jakakolwiek strategia ma is_ready=True → READY
    - Jeśli kontekst ma kierunek (trend_direction != NONE) ale brak READY → WATCH
    - Jeśli brak kierunku i brak gotowości → NO_SETUP
    - Jeśli błąd danych → DATA_ERROR (ustawiane przez koordynator)
    """
    if analysis.engine_status != "OK":
        return analysis.engine_status

    has_ready = any(s.is_ready for s in analysis.strategy_results)
    has_direction = analysis.market_context.trend_direction not in ("NONE", None)

    if has_ready:
        return SignalStatus.READY
    if has_direction:
        return "WATCH"
    return "NO_SETUP"


def determine_signal_direction(analysis: MarketAnalysis) -> str:
    """Wyznacza kierunek sygnału — z najlepszej strategii READY lub z kontekstu.

    Kierunek rynku jest niezależny od gotowości do wejścia.
    """
    best_ready = None
    for s in analysis.strategy_results:
        if s.is_ready:
            best_ready = s
            break

    if best_ready and best_ready.direction not in ("NONE", None):
        return best_ready.direction

    return analysis.market_context.trend_direction