"""Analiza wyników — porównanie strategii, wykrywanie lookahead bias,
ocena stabilności wyników między okresami.
"""

from __future__ import annotations

from .statistics import StrategyStats


def compare_periods(
    stats_d: StrategyStats,
    stats_v: StrategyStats,
    stats_h: StrategyStats,
) -> dict:
    """Porównuje statystyki między okresami D, V, H.

    Zwraca słownik z analizą stabilności i wykryciem potencjalnego overfittingu.
    """
    degradation_d_v = stats_d.avg_r - stats_v.avg_r
    degradation_v_h = stats_v.avg_r - (stats_h.avg_r if stats_h.n > 0 else 0.0)

    overfitting_risk = "NISKI"
    if degradation_d_v > 0.1:
        overfitting_risk = "WYSOKI"
    elif degradation_d_v > 0.05:
        overfitting_risk = "ŚREDNI"

    return {
        "avgR_D": stats_d.avg_r,
        "avgR_V": stats_v.avg_r,
        "avgR_H": stats_h.avg_r if stats_h.n > 0 else None,
        "degradation_D_to_V": round(degradation_d_v, 4),
        "degradation_V_to_H": round(degradation_v_h, 4),
        "n_D": stats_d.n,
        "n_V": stats_v.n,
        "n_H": stats_h.n,
        "overfitting_risk": overfitting_risk,
        "stable": abs(degradation_d_v) < 0.05 and abs(degradation_v_h) < 0.05,
    }