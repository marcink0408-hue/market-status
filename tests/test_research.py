"""Testy warstwy RESEARCH: ocena jakości dowodów (brak ROBUST przy
niewystarczających danych), korekta wielokrotnych porównań (Bonferroni/Holm/FDR,
PBO, DSR z wymaganiami), walidacja chronologiczna (train/validation/holdout,
walk-forward, brak lookahead)."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from src.market_status.backtesting.engine import BacktestTrade
from src.market_status.research.contracts_research import (
    EvidenceQualityClass, ExperimentStatus, ValidationMethod,
)
from src.market_status.research.evidence import EvidenceQualityAssessor
from src.market_status.research.metrics import PerformanceCalculator
from src.market_status.research.multiple_testing import MultipleTestingCorrector
from src.market_status.research.validation import ChronologicalValidation


def _utc(ts):
    if ts.tzinfo:
        ts = ts.astimezone(timezone.utc).replace(tzinfo=None)
    return ts


def _trade(direction, entry, sl, exit_price, result_r, exit_reason="TP"):
    return BacktestTrade(
        entry_bar_idx=0, entry_bar_time=_utc(datetime(2026, 1, 1)),
        direction=direction, entry_price=entry, stop_loss=sl,
        take_profit=entry + (exit_price - entry) if direction == "LONG" else entry - (entry - exit_price),
        exit_bar_idx=1, exit_bar_time=_utc(datetime(2026, 1, 2)),
        exit_price=exit_price, result_r=result_r, exit_reason=exit_reason,
    )


# ---------------------------------------------------------------------------
# PerformanceCalculator
# ---------------------------------------------------------------------------


def test_calculator_insufficient_trades_no_ratios():
    trades = [_trade("LONG", 100, 90, 110, 1.0) for _ in range(5)]
    m = PerformanceCalculator().compute(trades, n_observations=100)
    assert m.n_trades == 5
    assert m.sharpe_ratio is None
    assert m.insufficient_data_reason is not None
    assert "Za mało transakcji" in m.insufficient_data_reason


def test_calculator_enough_trades_ratios():
    trades = []
    for i in range(40):
        r = 1.0 if i % 2 == 0 else -0.5
        trades.append(_trade("LONG", 100, 90, 100 + (2 if r > 0 else -1), r))
    m = PerformanceCalculator(costs_available=True).compute(trades, n_observations=1000)
    assert m.sharpe_ratio is not None
    assert m.profit_factor is not None
    assert m.expectancy_r is not None
    assert m.long_trades + m.short_trades == m.n_trades


def test_calculator_long_short_separate():
    trades = [_trade("LONG", 100, 90, 110, 1.0),
              _trade("SHORT", 100, 110, 90, 1.0)]
    m = PerformanceCalculator().compute(trades)
    assert m.long_trades == 1 and m.short_trades == 1


# ---------------------------------------------------------------------------
# EvidenceQualityAssessor — brak ROBUST bez wystarczających danych
# ---------------------------------------------------------------------------


def _perf(n_trades, net_profit_r=1.0, expectancy_r=0.1, costs=True):
    from src.market_status.research.contracts_research import PerformanceMetrics
    return PerformanceMetrics(
        n_trades=n_trades, n_open=0,
        gross_profit_r=net_profit_r if net_profit_r > 0 else None,
        gross_loss_r=net_profit_r if net_profit_r < 0 else None,
        net_profit_r=net_profit_r,
        expectancy_r=expectancy_r,
        win_rate=50.0 if expectancy_r > 0 else 0.0,
        costs_available=costs,
        data_source="test",
    )


def test_evidence_insufficient_data_too_few_trades():
    assessor = EvidenceQualityAssessor()
    perf = _perf(5, net_profit_r=1.0)
    eq = assessor.assess(performance=perf, data_bars=1000, data_complete=True)
    assert eq.evidence_class == EvidenceQualityClass.INSUFFICIENT_DATA


def test_evidence_negative_net_rejected():
    assessor = EvidenceQualityAssessor()
    perf = _perf(200, net_profit_r=-1.0)
    eq = assessor.assess(performance=perf, data_bars=1000, data_complete=True)
    assert eq.evidence_class == EvidenceQualityClass.REJECTED


def test_evidence_no_oos_research_required():
    assessor = EvidenceQualityAssessor()
    perf = _perf(200, net_profit_r=1.0)
    eq = assessor.assess(performance=perf, data_bars=1000, data_complete=True)
    # bez walidacji -> RESEARCH_REQUIRED
    assert eq.evidence_class == EvidenceQualityClass.RESEARCH_REQUIRED


def test_evidence_high_pbo_rejected():
    assessor = EvidenceQualityAssessor()
    perf = _perf(200, net_profit_r=1.0)
    from src.market_status.research.contracts_research import MultipleTestingInfo
    mt = MultipleTestingInfo(total_tests=10, pbo=0.9, pbo_requirements_met=True)
    eq = assessor.assess(performance=perf, validation=None, multiple_testing=mt,
                         data_bars=1000, data_complete=True)
    assert eq.evidence_class == EvidenceQualityClass.REJECTED


def test_evidence_robust_requires_all_conditions():
    assessor = EvidenceQualityAssessor()
    perf = _perf(200, net_profit_r=1.0)
    eq = assessor.assess(
        performance=perf,
        validation=None, multiple_testing=None,
        data_bars=1000, data_complete=True,
    )
    # bez OOS nie może być ROBUST
    assert eq.evidence_class != EvidenceQualityClass.ROBUST

# ---------------------------------------------------------------------------
# MultipleTestingCorrector
# ---------------------------------------------------------------------------


def test_bonferroni_holm_fdr_requirements():
    mt = MultipleTestingCorrector()
    empty = mt.bonferroni([])
    assert empty["requirements_met"] is False
    res = mt.bonferroni([0.01, 0.02, 0.03], alpha=0.05)
    assert res["requirements_met"] is True
    assert res["m"] == 3
    assert res["adjusted_alpha"] == pytest.approx(0.05 / 3)
    holm = mt.holm([0.01, 0.02, 0.03], alpha=0.05)
    assert holm["requirements_met"] is True
    fdr = mt.fdr([0.01, 0.02, 0.03], q=0.05)
    assert fdr["requirements_met"] is True


def test_pbo_requires_min_backtests():
    mt = MultipleTestingCorrector()
    res = mt.pbo([1.0, 2.0, 3.0], min_backtests=30)
    assert res["pbo_requirements_met"] is False
    assert res["pbo"] is None
    assert "Za mało backtestów" in res["insufficient_data_reason"]


def test_dsr_requires_min_returns():
    mt = MultipleTestingCorrector()
    res = mt.dsr([0.01] * 10, min_returns=30)
    assert res["dsr_requirements_met"] is False
    assert res["dsr"] is None
    varied = [0.01 + ((i % 3) - 1) * 0.002 for i in range(50)]
    res2 = mt.dsr(varied, min_returns=30)
    assert res2["dsr_requirements_met"] is True


# ---------------------------------------------------------------------------
# ChronologicalValidation
# ---------------------------------------------------------------------------


def test_chronological_split_rejects_overlap():
    cv = ChronologicalValidation()
    with pytest.raises(ValueError):
        cv.make_split(
            name="x", train_start=_utc(datetime(2020, 1, 1)),
            train_end=_utc(datetime(2021, 1, 1)),
            validation_start=_utc(datetime(2020, 6, 1)),  # overlaps train
            validation_end=_utc(datetime(2021, 6, 1)),
        )


def test_chronological_split_rejects_end_before_start():
    cv = ChronologicalValidation()
    with pytest.raises(ValueError):
        cv.make_split(
            name="x", train_start=_utc(datetime(2021, 1, 1)),
            train_end=_utc(datetime(2020, 1, 1)),
        )


def test_walk_forward_generates_chronological_windows():
    cv = ChronologicalValidation()
    splits = cv.walk_forward_splits(
        base_name="wf", data_start=_utc(datetime(2020, 1, 1)),
        data_end=_utc(datetime(2023, 1, 1)), train_size_days=365,
        test_size_days=90, step_days=90,
    )
    assert len(splits) >= 1
    for s in splits:
        assert s.is_point_in_time is True
        assert s.validation_start >= s.train_end  # test zaczyna się w train_end lub później


def test_out_of_sample_detects_leakage():
    import pandas as pd
    from src.market_status.research.contracts_research import ValidationSplit
    cv = ChronologicalValidation()
    idx = pd.date_range("2020-01-01", periods=100, freq="D")
    df = pd.DataFrame({"close": range(100)}, index=idx)
    split = ValidationSplit(
        name="x",
        method=ValidationMethod.OUT_OF_SAMPLE,
        train_start=_utc(datetime(2020, 1, 1)),
        train_end=_utc(datetime(2020, 3, 1)),
        validation_start=_utc(datetime(2020, 2, 1)),  # overlaps train
        validation_end=_utc(datetime(2020, 4, 1)),
        is_point_in_time=True,
    )
    violations = cv.validate_point_in_time(df, split)
    assert len(violations) > 0

