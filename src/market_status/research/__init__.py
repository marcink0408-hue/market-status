"""Warstwa RESEARCH — historia, statystyki, ocena jakości strategii,
analiza wyników. Niezależna od produkcji — służy do badań i walidacji.

Publiczny API:
- kontrakty: Hypothesis, Experiment, ExperimentConfig, ExperimentResult,
  PerformanceMetrics, ValidationResult, ValidationSplit, MultipleTestingInfo,
  EvidenceQuality, SignalInfo, ResearchReport,
  HypothesisStatus, ExperimentStatus, EvidenceQualityClass, ValidationMethod;
- repozytorium: ResearchRepository, JsonResearchRepository;
- rejestr: ResearchRegistry;
- walidacja: ChronologicalValidation;
- metryki: PerformanceCalculator;
- multiple testing: MultipleTestingCorrector;
- ocena dowodów: EvidenceQualityAssessor;
- wykonanie eksperymentu: ExperimentRunner;
- porównywanie: StrategyComparison, ComparisonResult;
- raportowanie: ResearchReportGenerator.

Warstwa RESEARCH nie duplikuje modeli z契 DATA / STRATEGIES / BACKTESTING /
SIGNALS — odnosi się do nich po identyfikatorach. Nie tworzy drugiego
backtestingu ani frontendu.
"""

from .contracts_research import (
    Hypothesis,
    Experiment,
    ExperimentConfig,
    ExperimentResult,
    PerformanceMetrics,
    ValidationResult,
    ValidationSplit,
    MultipleTestingInfo,
    EvidenceQuality,
    SignalInfo,
    ResearchReport,
    HypothesisStatus,
    ExperimentStatus,
    EvidenceQualityClass,
    ValidationMethod,
)
from .repository import ResearchRepository, JsonResearchRepository
from .registry import ResearchRegistry
from .validation import ChronologicalValidation
from .metrics import PerformanceCalculator
from .multiple_testing import MultipleTestingCorrector
from .evidence import EvidenceQualityAssessor
from .runner import ExperimentRunner
from .comparison import StrategyComparison, ComparisonResult
from .reporting import ResearchReportGenerator

__all__ = [
    "Hypothesis",
    "Experiment",
    "ExperimentConfig",
    "ExperimentResult",
    "PerformanceMetrics",
    "ValidationResult",
    "ValidationSplit",
    "MultipleTestingInfo",
    "EvidenceQuality",
    "SignalInfo",
    "ResearchReport",
    "HypothesisStatus",
    "ExperimentStatus",
    "EvidenceQualityClass",
    "ValidationMethod",
    "ResearchRepository",
    "JsonResearchRepository",
    "ResearchRegistry",
    "ChronologicalValidation",
    "PerformanceCalculator",
    "MultipleTestingCorrector",
    "EvidenceQualityAssessor",
    "ExperimentRunner",
    "StrategyComparison",
    "ComparisonResult",
    "ResearchReportGenerator",
]
