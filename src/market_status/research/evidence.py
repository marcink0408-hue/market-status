"""Ocena jakości dowodów RESEARCH.

Rozdziela wynik historyczny, stabilność, jakość danych, wielkość próby,
zgodność między okresami, wyniki out-of-sample, podatność na zmianę parametrów,
wpływ kosztów transakcyjnych, ryzyko overfittingu i kompletność badania.

Nie jest to arbitralny scoring 0–100. Każda klasa ma jasno zdefiniowane warunki.
Status ROBUST nie może zostać przyznany ręcznie bez spełnienia warunków
metodologicznych. PROMISING nie utożsamia się z gotowością do handlu.

Moduł dostarcza dowodów i diagnostyki, a nie podejmuje automatycznych decyzji
inwestycyjnych.
"""

from __future__ import annotations

from typing import Optional, Dict, Any, List

from .contracts_research import (
    EvidenceQuality,
    PerformanceMetrics,
    ValidationResult,
    MultipleTestingInfo,
    EvidenceQualityClass,
)


class EvidenceQualityAssessor:
    """Ocenia jakość dowodów na podstawie wyników badania."""

    MIN_TRADES_ROBUST = 100
    MIN_TRADES_PROMISING = 30
    MIN_TRADES_INSUFFICIENT = 10

    def assess(
        self,
        *,
        performance: PerformanceMetrics,
        validation: Optional[ValidationResult] = None,
        multiple_testing: Optional[MultipleTestingInfo] = None,
        data_bars: int = 0,
        data_complete: bool = False,
        hypothesis_confirmed: Optional[bool] = None,
        cost_impact_known: bool = False,
    ) -> EvidenceQuality:
        """Zwraca EvidenceQuality z klasą końcową i uzasadnieniem."""
        dims = self._evaluate_dimensions(
            performance=performance,
            validation=validation,
            multiple_testing=multiple_testing,
            data_bars=data_bars,
            data_complete=data_complete,
            hypothesis_confirmed=hypothesis_confirmed,
            cost_impact_known=cost_impact_known,
        )
        evidence_class, justification, robust_reason = self._classify(dims)

        return EvidenceQuality(
            historical_performance=dims["historical_performance"],
            stability=dims["stability"],
            data_quality=dims["data_quality"],
            sample_size=dims["sample_size"],
            cross_period_agreement=dims["cross_period_agreement"],
            out_of_sample=dims["out_of_sample"],
            parameter_sensitivity=dims["parameter_sensitivity"],
            transaction_costs_impact=dims["transaction_costs_impact"],
            overfitting_risk=dims["overfitting_risk"],
            completeness=dims["completeness"],
            evidence_class=evidence_class,
            justification=justification,
            cannot_be_robust_reason=robust_reason,
        )

    def _evaluate_dimensions(
        self,
        *,
        performance: PerformanceMetrics,
        validation: Optional[ValidationResult],
        multiple_testing: Optional[MultipleTestingInfo],
        data_bars: int,
        data_complete: bool,
        hypothesis_confirmed: Optional[bool],
        cost_impact_known: bool,
    ) -> Dict[str, str]:
        p = performance
        n = p.n_trades

        if n == 0 or p.net_profit_r is None:
            historical = "brak_danych"
        elif p.net_profit_r > 0 and p.expectancy_r is not None and p.expectancy_r > 0:
            historical = "dodatni_netto"
        elif p.net_profit_r <= 0:
            historical = "ujemny_netto"
        else:
            historical = "nieokreślony"

        if n < self.MIN_TRADES_INSUFFICIENT:
            sample = "niewystarczająca"
        elif n < self.MIN_TRADES_PROMISING:
            sample = "niska"
        elif n < self.MIN_TRADES_ROBUST:
            sample = "umiarkowana"
        else:
            sample = "duża"

        if data_bars == 0 or not data_complete:
            dq = "niska_brak_danych"
        elif data_complete:
            dq = "dobra"
        else:
            dq = "nieznana"

        stability = self._assess_stability(p, validation)
        cross = self._assess_cross_period(p, validation)
        oos = self._assess_out_of_sample(validation, hypothesis_confirmed)
        param_sens = self._assess_parameter_sensitivity(validation)
        overfit = self._assess_overfitting(multiple_testing, validation)
        costs = self._assess_costs(p, cost_impact_known)
        completeness = self._assess_completeness(validation, multiple_testing, n)

        return {
            "historical_performance": historical,
            "sample_size": sample,
            "data_quality": dq,
            "stability": stability,
            "cross_period_agreement": cross,
            "out_of_sample": oos,
            "parameter_sensitivity": param_sens,
            "transaction_costs_impact": costs,
            "overfitting_risk": overfit,
            "completeness": completeness,
        }

    def _assess_stability(
        self, p: PerformanceMetrics, validation: Optional[ValidationResult]
    ) -> str:
        if validation is None or not validation.parameter_stability:
            return "niebadana"
        ps = validation.parameter_stability
        if ps.get("stable") is False:
            return "wysoka"
        return "niska"

    def _assess_cross_period(
        self, p: PerformanceMetrics, validation: Optional[ValidationResult]
    ) -> str:
        if validation is None:
            return "brak_danych_walidacyjnych"
        tm = validation.train_metrics
        ref = validation.holdout_metrics or validation.validation_metrics
        if tm is None or ref is None or tm.expectancy_r is None or ref.expectancy_r is None:
            return "niepełne"
        if tm.expectancy_r == 0:
            return "nieokreślone"
        degradation = abs(tm.expectancy_r - ref.expectancy_r) / abs(tm.expectancy_r)
        if degradation < 0.1:
            return "zbieżne"
        elif degradation < 0.25:
            return "umiarkowana_roznica"
        else:
            return "rozbieżne"

    def _assess_out_of_sample(
        self, validation: Optional[ValidationResult],
        hypothesis_confirmed: Optional[bool],
    ) -> str:
        if validation is None:
            return "brak_walidacji"
        hm = validation.holdout_metrics or validation.validation_metrics
        if hm is None or hm.net_profit_r is None:
            return "brak_wyniku"
        if hm.net_profit_r > 0:
            return "potwierdzone" if hypothesis_confirmed is not False else "częściowo_potwierdzone"
        return "niepotwierdzone"

    def _assess_parameter_sensitivity(
        self, validation: Optional[ValidationResult]
    ) -> str:
        if validation is None or not validation.parameter_stability:
            return "niebadana"
        if validation.parameter_stability.get("sensitive") is True:
            return "wysoka"
        return "niska"

    def _assess_overfitting(
        self,
        multiple_testing: Optional[MultipleTestingInfo],
        validation: Optional[ValidationResult],
    ) -> str:
        if multiple_testing is None:
            return "nieustalone"
        if multiple_testing.pbo is not None:
            if multiple_testing.pbo > 0.5:
                return "wysokie"
            elif multiple_testing.pbo > 0.2:
                return "umiarkowane"
            else:
                return "niskie"
        if multiple_testing.total_tests > 50 and multiple_testing.correction_method is None:
            return "niezbadane_wiele_testow"
        return "nieustalone"

    def _assess_costs(
        self, p: PerformanceMetrics, cost_impact_known: bool
    ) -> str:
        if not p.costs_available:
            return "nieznane_brak_danych_kosztow"
        if p.total_costs_r is not None and p.net_profit_r is not None and p.gross_profit_r is not None:
            if p.gross_profit_r != 0:
                share = abs(p.total_costs_r / p.gross_profit_r)
                if share > 0.5:
                    return "krytyczny"
                elif share > 0.2:
                    return "istotny"
            return "nieistotny"
        return "częściowe"

    def _assess_completeness(
        self,
        validation: Optional[ValidationResult],
        multiple_testing: Optional[MultipleTestingInfo],
        n: int,
    ) -> str:
        parts = 0
        total = 0
        if validation is not None:
            total += 1
            parts += 1
        if multiple_testing is not None:
            total += 1
            parts += 1
        total += 1  # wielkosc proby zawsze brana pod uwage
        if n >= self.MIN_TRADES_PROMISING:
            parts += 1
        ratio = parts / total if total else 0
        if ratio >= 0.8:
            return "pełne"
        elif ratio >= 0.5:
            return "częściowe"
        else:
            return "niekompletne"

    def _classify(
        self, dims: Dict[str, str]
    ) -> tuple[str, str, Optional[str]]:
        h = dims["historical_performance"]
        s = dims["sample_size"]
        dq = dims["data_quality"]
        stab = dims["stability"]
        cross = dims["cross_period_agreement"]
        oos = dims["out_of_sample"]
        ps = dims["parameter_sensitivity"]
        costs = dims["transaction_costs_impact"]
        overfit = dims["overfitting_risk"]
        comp = dims["completeness"]
        reasons: List[str] = []

        def add(msg: str) -> None:
            reasons.append(msg)

        if h == "ujemny_netto":
            return (
                EvidenceQualityClass.REJECTED,
                "Wynik historyczny netto ujemny/zerowy — hipoteza falsyfikowana.",
                None,
            )
        if overfit == "wysokie":
            return (
                EvidenceQualityClass.REJECTED,
                "Wysokie ryzyko overfittingu (PBO > 0.5) — wynik efektem dopasowania.",
                None,
            )
        if h == "brak_danych":
            return (
                EvidenceQualityClass.INSUFFICIENT_DATA,
                "Brak zamkniętych transakcji — nie można ocenić skuteczności.",
                "Brak danych wynikowych.",
            )
        if s == "niewystarczająca" or dq == "niska_brak_danych":
            return (
                EvidenceQualityClass.INSUFFICIENT_DATA,
                f"Za mała próba ({s}) lub niska jakość danych ({dq}).",
                "Niewystarczająca liczba transakcji lub dane niekompletne.",
            )
        if oos in ("brak_walidacji", "niedostępne", "brak_wyniku") or cross == "brak_danych_walidacyjnych":
            return (
                EvidenceQualityClass.RESEARCH_REQUIRED,
                "Brak walidacji / out-of-sample — wymagane dalsze badania.",
                "Brak walidacji out-of-sample.",
            )
        if cross == "rozbieżne" or stab == "wysoka" or ps == "wysoka":
            return (
                EvidenceQualityClass.UNSTABLE,
                f"Niestabilne wyniki między okresami ({cross}) lub wysoka czułość na parametry ({ps}).",
                "Niestabilność lub wysoka czułość na parametry.",
            )
        if h == "dodatni_netto" and oos in ("potwierdzone", "częściowo_potwierdzone"):
            robust_ok = (
                s == "duża" and dq == "dobra" and cross == "zbieżne"
                and oos == "potwierdzone" and ps == "niska"
                and overfit in ("niskie", "nieustalone")
                and costs in ("nieistotny", "częściowe") and comp == "pełne"
            )
            if overfit == "niezbadane_wiele_testow":
                add("Wiele testów bez korekty wielokrotnych porównań")
            if overfit == "umiarkowane":
                add("Umiarkowane ryzyko overfittingu")
            if costs == "istotny":
                add("Istotny wpływ kosztów transakcyjnych")
            if s != "duża":
                add(f"Za mała próba ({s}, wymagana duża >= {self.MIN_TRADES_ROBUST})")
            if dq != "dobra":
                add("Dane nie kompletne / niska jakość")
            if cross != "zbieżne":
                add("Brak zbieżności między okresami")
            if oos != "potwierdzone":
                add("Out-of-sample nie w pełni potwierdzone")
            if ps != "niska":
                add("Wyższa czułość na parametry")
            if overfit not in ("niskie", "nieustalone"):
                add("Ryzyko overfittingu nie niskie")
            if costs not in ("nieistotny", "częściowe"):
                add("Koszty transakcyjne nieznane lub krytyczne")
            if comp != "pełne":
                add("Badanie niekompletne")
            if robust_ok and not reasons:
                return (
                    EvidenceQualityClass.ROBUST,
                    "Wynik dodatni i stabilny, OOS potwierdzone, duża próba, dobre dane, "
                    "niskie overfitting, koszty uwzględnione, badanie kompletne.",
                    None,
                )
            return (
                EvidenceQualityClass.PROMISING,
                "Wynik dodatni i OOS potwierdzone — obiecujące, ale nie wszystkie warunki ROBUST spełnione. "
                "Nie oznacza gotowości do handlu.",
                "; ".join(reasons) if reasons else "Niespełnione warunki ROBUST.",
            )
        return (
            EvidenceQualityClass.RESEARCH_REQUIRED,
            "Wynik niejednoznaczny — wymagane dalsze badania i walidacja.",
            "Brak wystarczających dowodów na klasyfikację wyższą niż RESEARCH_REQUIRED.",
        )

