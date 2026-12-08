"""Testy osobnego kontraktu publikacyjnego RESEARCH (research_summary.py).

Sprawdzają: walidację kontraktu, zapis atomowy, odczyt z obsługą braku /
uszkodzenia pliku / nieznanej wersji schematu / nieaktualnego raportu oraz
integrację z generatorem raportu (ResearchReportGenerator).
Nie wykonują produkcyjnej publikacji ani transakcji.
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone, timedelta

import pytest

from src.market_status.research.contracts_research import EvidenceQualityClass
from src.market_status.research.reporting import ResearchReportGenerator
from src.market_status.research.research_summary import (
    SCHEMA_VERSION,
    ENGINE_VERSION,
    ResearchSummary,
    ResearchSummaryErrorCategory,
    publish_research_summary,
    load_research_summary,
    validate_research_summary,
)


def _utc_now_iso():
    return datetime.now(timezone.utc).replace(tzinfo=None).isoformat()


def _valid_summary(overrides=None):
    data = {
        "schema_version": SCHEMA_VERSION,
        "generated_at": _utc_now_iso(),
        "engine_version": ENGINE_VERSION,
        "run_id": "run_1",
        "report_id": "report_1",
        "strategy_ids": ["strat_trend_1"],
        "status": EvidenceQualityClass.PROMISING,
        "evidence_quality": EvidenceQualityClass.PROMISING,
        "sample_size": {"n_trades": 45, "n_observations": 500},
        "period": {"data_start": "2026-01-01", "data_end": "2026-12-01"},
        "train_validation_holdout": {"train": "2026-01-01..2026-09-01", "holdout": "2026-09-01..2026-12-01"},
        "walk_forward": True,
        "metrics": {"net_profit_r": 1.5, "expectancy_r": 0.05, "win_rate": 55.0},
        "data_limitations": ["Brak kosztów transakcyjnych XTB"],
        "methodological_warnings": ["Wynik historyczny nie jest gwarancją przyszłych wyników"],
    }
    if overrides:
        data.update(overrides)
    return ResearchSummary(**data)


# --------------------------------------------------------------------------- #
# Walidacja kontraktu
# --------------------------------------------------------------------------- #


def test_validate_contract_accepts_valid():
    s = _valid_summary()
    errors = validate_research_summary(s.model_dump(mode="json"))
    assert errors == []


def test_validate_contract_rejects_unknown_schema():
    raw = _valid_summary().model_dump(mode="json")
    raw["schema_version"] = "9.9.9"
    errors = validate_research_summary(raw)
    assert any("Nieznana wersja schematu" in e for e in errors)


def test_validate_contract_rejects_invalid_status():
    raw = _valid_summary().model_dump(mode="json")
    raw["status"] = "SUPER_ROBUST"
    errors = validate_research_summary(raw)
    assert any("Nieprawidłowy status" in e for e in errors)


def test_validate_contract_missing_required_field():
    raw = _valid_summary().model_dump(mode="json")
    del raw["run_id"]
    errors = validate_research_summary(raw)
    assert any("run_id" in e for e in errors)


# --------------------------------------------------------------------------- #
# Publikacja atomowa i odczyt
# --------------------------------------------------------------------------- #


def test_publish_and_load_roundtrip(tmp_path):
    s = _valid_summary()
    result = publish_research_summary(s, output_dir=str(tmp_path))
    assert result["ok"] is True
    assert result["path"] is not None
    assert os.path.exists(result["path"])

    loaded = load_research_summary(output_dir=str(tmp_path))
    assert loaded.available is True
    assert loaded.summary is not None
    assert loaded.summary.report_id == "report_1"
    assert loaded.summary.status == EvidenceQualityClass.PROMISING
    assert loaded.error is None


def test_publish_atomic_creates_backup_and_replaces(tmp_path):
    s1 = _valid_summary(overrides={"report_id": "report_1"})
    r1 = publish_research_summary(s1, output_dir=str(tmp_path))
    assert r1["ok"] is True

    s2 = _valid_summary(overrides={"report_id": "report_2"})
    r2 = publish_research_summary(s2, output_dir=str(tmp_path))
    assert r2["ok"] is True

    loaded = load_research_summary(output_dir=str(tmp_path))
    assert loaded.available is True
    assert loaded.summary.report_id == "report_2"  # nadpisano atomowo
    assert os.path.exists(r1["path"] + ".bak")


def test_load_missing_file(tmp_path):
    loaded = load_research_summary(output_dir=str(tmp_path))
    assert loaded.available is False
    assert loaded.summary is None
    assert loaded.error_code == ResearchSummaryErrorCategory.FILE_NOT_FOUND
    assert "brak" in loaded.error.lower()


def test_load_corrupted_json(tmp_path):
    path = os.path.join(str(tmp_path), "research_summary.json")
    with open(path, "w", encoding="utf-8") as f:
        f.write("{uszkodzony json")

    loaded = load_research_summary(output_dir=str(tmp_path))
    assert loaded.available is False
    assert loaded.error_code == ResearchSummaryErrorCategory.INVALID_JSON
    assert "uszkodzony" in loaded.error.lower()


def test_load_unknown_schema_version(tmp_path):
    raw = _valid_summary().model_dump(mode="json")
    raw["schema_version"] = "2.0.0"
    path = os.path.join(str(tmp_path), "research_summary.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(raw, f)

    loaded = load_research_summary(output_dir=str(tmp_path))
    assert loaded.available is False
    assert loaded.error_code == ResearchSummaryErrorCategory.UNKNOWN_SCHEMA_VERSION
    assert "2.0.0" in loaded.error


def test_load_stale_report(tmp_path):
    old = (datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(days=10)).isoformat()
    raw = _valid_summary(overrides={"generated_at": old}).model_dump(mode="json")
    path = os.path.join(str(tmp_path), "research_summary.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(raw, f)

    loaded = load_research_summary(output_dir=str(tmp_path), max_age_days=5)
    assert loaded.available is False
    assert loaded.error_code == ResearchSummaryErrorCategory.STALE_REPORT
    assert "nieaktualny" in loaded.error.lower()


def test_load_fresh_report_passes_max_age(tmp_path):
    s = _valid_summary()
    path = os.path.join(str(tmp_path), "research_summary.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(s.model_dump(mode="json"), f)

    loaded = load_research_summary(output_dir=str(tmp_path), max_age_days=30)
    assert loaded.available is True


# --------------------------------------------------------------------------- #
# Generator raportu (ResearchReportGenerator) -> ResearchSummary
# --------------------------------------------------------------------------- #


def test_generator_creates_report_with_classification():
    from src.market_status.research.contracts_research import (
        Experiment,
        ExperimentConfig,
        ExperimentResult,
        PerformanceMetrics,
        MultipleTestingInfo,
        EvidenceQuality,
        ValidationMethod,
    )

    config = ExperimentConfig(
        strategy_id="strat_trend_1",
        strategy_version="1.0.0",
        params_version="p1",
        methodology_version="m1",
        instruments=["us500", "gold"],
        timeframes=["D1"],
        data_start=datetime(2026, 1, 1),
        data_end=datetime(2026, 12, 1),
        validation_method=ValidationMethod.OUT_OF_SAMPLE,
    )
    experiment = Experiment(
        name="Test trend",
        description="Eksperyment testowy",
        config=config,
    )

    pm = PerformanceMetrics(
        n_trades=45,
        n_open=0,
        n_observations=500,
        net_profit_r=1.5,
        expectancy_r=0.05,
        win_rate=55.0,
        profit_factor=1.4,
        max_drawdown_r=0.8,
        costs_available=False,
        data_source="yahoo_reference",
    )
    mt = MultipleTestingInfo(total_tests=3, correction_method="Bonferroni")
    eq = EvidenceQuality(
        historical_performance="dodatni_netto",
        stability="niska",
        data_quality="dobra",
        sample_size="umiarkowana",
        cross_period_agreement="zbieżne",
        out_of_sample="częściowo_potwierdzone",
        parameter_sensitivity="niska",
        transaction_costs_impact="nieznane_brak_danych_kosztow",
        overfitting_risk="niskie",
        completeness="częściowe",
        evidence_class=EvidenceQualityClass.PROMISING,
        justification="Wynik dodatni, OOS częściowo potwierdzone.",
    )
    result = ExperimentResult(
        experiment_id=experiment.experiment_id,
        performance_metrics=pm,
        multiple_testing=mt,
        evidence_quality=eq,
    )

    gen = ResearchReportGenerator()
    report = gen.generate_report(experiment, result)

    assert report.experiment_id == experiment.experiment_id
    assert report.final_classification == EvidenceQualityClass.PROMISING
    assert report.sample_size["n_trades"] == 45
    assert report.instruments == ["us500", "gold"]
    assert "Brak wiarygodnych danych o kosztach" in "\n".join(report.data_limitations)
    # Klasyfikacja nie jest ROBUST bez pełnych warunków OOS / dużej próby.
    assert report.final_classification != EvidenceQualityClass.ROBUST


def test_summary_from_report_fields_map_correctly():
    """Sprawdza, że pola ResearchSummary mogą być wypełnione z ResearchReport."""
    report_like = {
        "report_id": "rep_x",
        "generated_at": _utc_now_iso(),
        "experiment_id": "exp_x",
        "strategy": {"strategy_id": "strat_1", "strategy_version": "1.0.0"},
        "instruments": ["us500"],
        "period": {"data_start": "2026-01-01", "data_end": "2026-12-01"},
        "sample_size": {"n_trades": 12, "n_observations": 200},
        "basic_results": {"net_profit_r": 0.5, "expectancy_r": 0.02},
        "final_classification": EvidenceQualityClass.INSUFFICIENT_DATA,
        "data_limitations": ["Mała próba transakcji"],
        "warnings": ["Brak walidacji out-of-sample"],
    }
    summary = ResearchSummary(
        schema_version=SCHEMA_VERSION,
        generated_at=_utc_now_iso(),
        engine_version=ENGINE_VERSION,
        run_id="run_x",
        report_id=report_like["report_id"],
        strategy_ids=[report_like["strategy"]["strategy_id"]],
        status=report_like["final_classification"],
        evidence_quality=report_like["final_classification"],
        sample_size=report_like["sample_size"],
        period=report_like["period"],
        metrics=report_like["basic_results"],
        data_limitations=report_like["data_limitations"],
        methodological_warnings=list(report_like["warnings"]),
    )
    assert summary.status == EvidenceQualityClass.INSUFFICIENT_DATA
    assert summary.sample_size["n_trades"] == 12
    assert summary.strategy_ids == ["strat_1"]