"""Statystyki strategii — obliczanie n, avgR, SE, t, win_rate z zamkniętych
transakcji. Używane do oceny jakości strategii (KANDYDAT / OBSERWACJA).
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class StrategyStats:
    n: int = 0
    avg_r: float = 0.0
    median_r: float = 0.0
    se: float = 0.0
    t_stat: Optional[float] = None
    win_rate: float = 0.0
    total_r: float = 0.0


def compute_stats(results_r: list[Optional[float]]) -> StrategyStats:
    """Oblicza statystyki z listy wyników w R (None dla otwartych/niezamkniętych)."""
    closed = [r for r in results_r if r is not None]
    n = len(closed)

    if n == 0:
        return StrategyStats()

    total_r = sum(closed)
    avg_r = total_r / n
    sorted_r = sorted(closed)
    median_r = sorted_r[n // 2] if n % 2 == 1 else (sorted_r[n // 2 - 1] + sorted_r[n // 2]) / 2

    # SE = odchylenie standardowe próby / sqrt(n)
    if n > 1:
        variance = sum((r - avg_r) ** 2 for r in closed) / (n - 1)
        import math

        std = math.sqrt(variance)
        se = std / math.sqrt(n)
        t_stat = avg_r / se if se > 0 else None
    else:
        se = 0.0
        t_stat = None

    wins = sum(1 for r in closed if r > 0)
    win_rate = wins / n * 100.0

    return StrategyStats(
        n=n,
        avg_r=round(avg_r, 4),
        median_r=round(median_r, 4),
        se=round(se, 6),
        t_stat=round(t_stat, 4) if t_stat is not None else None,
        win_rate=round(win_rate, 2),
        total_r=round(total_r, 4),
    )


def is_kandydat(stats: StrategyStats, min_n: int = 30, min_avg_r: float = 0.0, min_t: float = 2.0) -> bool:
    """Kryteria KANDYDAT: wystarczająca liczba transakcji, dodatni avgR, istotność statystyczna."""
    if stats.n < min_n:
        return False
    if stats.avg_r <= min_avg_r:
        return False
    if stats.t_stat is not None and stats.t_stat < min_t:
        return False
    return True