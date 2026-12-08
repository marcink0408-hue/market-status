"""Ocena jakości strategii — nadawanie statusu KANDYDAT / OBSERWACJA
na podstawie statystyk z okresów D (discovery), V (validation), H (holdout).
"""

from __future__ import annotations

from ..contracts import EvidenceStatus
from .statistics import StrategyStats, is_kandydat


class StrategyQualityAssessor:
    """Ocenia jakość strategii na podstawie statystyk z trzech okresów."""

    def assess(
        self,
        stats_d: StrategyStats,
        stats_v: StrategyStats,
        stats_h: Optional[StrategyStats] = None,
    ) -> tuple[str, str]:
        """Zwraca (status, uzasadnienie).

        Zasady:
        - KANDYDAT: n_D>=100, avgR_D>0, n_V>=30, avgR_V>0, oraz (jeśli H dostępne) avgR_H>0, t_H>=2.0
        - OBSERWACJA: w przeciwnym razie
        """
        reasons: list[str] = []

        if stats_d.n < 100:
            reasons.append(f"n_D={stats_d.n} < 100")
        if stats_d.avg_r <= 0:
            reasons.append(f"avgR_D={stats_d.avg_r} <= 0")
        if stats_v.n < 30:
            reasons.append(f"n_V={stats_v.n} < 30")
        if stats_v.avg_r <= 0:
            reasons.append(f"avgR_V={stats_v.avg_r} <= 0")

        if stats_h is not None:
            if stats_h.avg_r <= 0:
                reasons.append(f"avgR_H={stats_h.avg_r} <= 0")
            if stats_h.t_stat is not None and stats_h.t_stat < 2.0:
                reasons.append(f"t_H={stats_h.t_stat} < 2.0")

        if not reasons:
            return EvidenceStatus.KANDYDAT, "Spełnione kryteria KANDYDAT (D/V/H)"

        return EvidenceStatus.OBSERWACJA, "; ".join(reasons)