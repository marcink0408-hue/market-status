"""Kontrakty danych warstwy RESEARCH (rebuild 3.0).

Modele opisujące hipotezy, eksperymenty, wyniki, walidację, metryki,
multiple testing, ocenę jakości dowodów i raporty badawcze.

Wszystkie modele korzystają z Pydantic v2. Modele "zamrożone" (frozen=True)
po zapisaniu eksperymentu nie mogą być nadpisane — zapewnia to niezmienność
historii badawczej.

Warstwa RESEARCH nie duplikuje modeli z契 DATA / STRATEGIES / BACKTESTING /
SIGNALS — odnosi się do nich po identyfikatorach.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional, List, Dict, Any
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, PositiveInt


class ExperimentStatus:
    DRAFT = "DRAFT"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


class HypothesisStatus:
    REGISTERED = "REGISTERED"
    TESTED = "TESTED"
    REJECTED = "REJECTED"
    INCONCLUSIVE = "INCONCLUSIVE"


class EvidenceQualityClass:
    INSUFFICIENT_DATA = "INSUFFICIENT_DATA"
    RESEARCH_REQUIRED = "RESEARCH_REQUIRED"
    UNSTABLE = "UNSTABLE"
    PROMISING = "PROMISING"
    ROBUST = "ROBUST"
    REJECTED = "REJECTED"


class ValidationMethod:
    OUT_OF_SAMPLE = "OUT_OF_SAMPLE"
    WALK_FORWARD = "WALK_FORWARD"
    CHRONOLOGICAL = "CHRONOLOGICAL"
    HOLD_OUT = "HOLD_OUT"


class _Base(BaseModel):
    model_config = ConfigDict(frozen=True)

    def to_dict(self) -> Dict[str, Any]:
        return self.model_dump(mode="json")


def _utc_now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _new_id() -> str:
    return str(uuid4())


# ---------------------------------------------------------------------------
# Hipoteza badawcza
# ---------------------------------------------------------------------------


class Hypothesis(_Base):
    """Zarejestrowana hipoteza badawcza dotycząca strategii.

    Hipoteza określa co badamy, co uznamy za potwierdzenie, co za przeczenie,
    jakie dane są wymagane i jakie ograniczenia mogą wpłynąć na interpretację.
    Wynik negatywny lub nierozstrzygający jest pełnoprawnym wynikiem badania.
    """

    hypothesis_id: str = Field(default_factory=_new_id, description="Unikalny identyfikator hipotezy")
    name: str = Field(..., description="Nazwa hipotezy")
    description: str = Field(..., description="Opis tego, co dokładnie badamy")
    confirmation_criterion: str = Field(..., description="Jaki wynik uznamy za potwierdzenie hipotezy")
    falsification_criterion: str = Field(..., description="Jaki wynik będzie przeczył hipotezie")
    required_data: List[str] = Field(default_factory=list, description="Wymagane źródła i zakres danych")
    limitations: List[str] = Field(default_factory=list, description="Ograniczenia interpretacji")
    area: str = Field(..., description="Obszar badawczy (np. trend, wybicie, ATR, zmienność, struktura D1/W1/MN1)")
    status: str = Field(HypothesisStatus.REGISTERED, description="REGISTERED / TESTED / REJECTED / INCONCLUSIVE")
    created_at: datetime = Field(default_factory=_utc_now, description="Data utworzenia hipotezy")
    tags: List[str] = Field(default_factory=list, description="Tagi ułatwiające wyszukiwanie i grupowanie")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Dodatkowe metadane hipotezy")


# ---------------------------------------------------------------------------
# Konfiguracja eksperymentu
# ---------------------------------------------------------------------------


class ExperimentConfig(_Base):
    """Konfiguracja jednego eksperymentu — niezmienna po zakończeniu eksperymentu.

    Określa strategię, wersję, parametrów, instrumenty, interwały, zakres
    danych i metodę walidacji. Służy do odtwarzania konfiguracji historycznej.
    """

    config_id: str = Field(default_factory=_new_id, description="Unikalny identyfikator konfiguracji")
    strategy_id: str = Field(..., description="Identyfikator strategii badanej w eksperymencie")
    strategy_version: str = Field(..., description="Wersja strategii w momencie eksperymentu")
    params_version: str = Field(..., description="Wersja parametrów strategii")
    methodology_version: str = Field(..., description="Wersja metodologii badania")
    instruments: List[str] = Field(..., description="Instrumenty objęte eksperymentem")
    timeframes: List[str] = Field(..., description="Interwały objęte eksperymentem")
    data_start: datetime = Field(..., description="Początek zakresu danych historycznych (point-in-time)")
    data_end: datetime = Field(..., description="Koniec zakresu danych historycznych (point-in-time)")
    data_fingerprint: Optional[str] = Field(None, description="Fingerprint / identyfikator zbioru danych użytego w eksperymencie")
    validation_method: str = Field(ValidationMethod.OUT_OF_SAMPLE, description="Metoda walidacji (OUT_OF_SAMPLE / WALK_FORWARD / CHRONOLOGICAL / HOLD_OUT)")
    validation_config: Dict[str, Any] = Field(default_factory=dict, description="Szczegółowa konfiguracja podziału danych (granice okresów, okna walk-forward itp.)")
    hypothesis_ids: List[str] = Field(default_factory=list, description="Identyfikatory hipotez badanych w tym eksperymencie")
    cost_config: Dict[str, Any] = Field(default_factory=dict, description="Konfiguracja kosztów transakcyjnych (spread, swap, prowizja, poślizg) lub pusty jeśli niedostępne")
    created_at: datetime = Field(default_factory=_utc_now, description="Data utworzenia konfiguracji")


# ---------------------------------------------------------------------------
# Eksperyment
# ---------------------------------------------------------------------------


class Experiment(_Base):
    """Jeden eksperyment badawczy — centralny obiekt rejestru RESEARCH.

    Stan eksperymentu jest maszyną stanów: DRAFT -> RUNNING -> COMPLETED/FAILED/CANCELLED.
    Po przejściu do COMPLETED konfiguracja i wynik są niezmienne.
    """

    experiment_id: str = Field(default_factory=_new_id, description="Unikalny identyfikator eksperymentu")
    name: str = Field(..., description="Nazwa eksperymentu")
    description: str = Field(..., description="Opis hipotezy i celu eksperymentu")
    status: str = Field(ExperimentStatus.DRAFT, description="DRAFT / RUNNING / COMPLETED / FAILED / CANCELLED")
    config: ExperimentConfig = Field(..., description="Konfiguracja eksperymentu (niezmienna po zakończeniu)")
    hypothesis_id: Optional[str] = Field(None, description="Identyfikator głównej hipotezy badanej w eksperymencie")
    created_at: datetime = Field(default_factory=_utc_now, description="Data utworzenia eksperymentu")
    executed_at: Optional[datetime] = Field(None, description="Data wykonania eksperymentu")
    result: Optional["ExperimentResult"] = Field(None, description="Wynik eksperymentu (ustawiany po zakończeniu)")
    warnings: List[str] = Field(default_factory=list, description="Ograniczenia i ostrzeżenia eksperymentu")
    notes: List[str] = Field(default_factory=list, description="Notatki badacza")


# ---------------------------------------------------------------------------
# Wynik eksperymentu
# ---------------------------------------------------------------------------


class ExperimentResult(_Base):
    """Wynik zakończonego eksperymentu — metryki, walidacja, klasyfikacja."""

    experiment_id: str = Field(..., description="Identyfikator eksperymentu")
    computed_at: datetime = Field(default_factory=_utc_now, description="Data obliczenia wyniku")
    performance_metrics: "PerformanceMetrics" = Field(..., description="Centralne metryki wydajności")
    validation: Optional["ValidationResult"] = Field(None, description="Wynik walidacji historycznej (out-of-sample, walk-forward itp.) — opcjonalne")
    multiple_testing: "MultipleTestingInfo" = Field(..., description="Informacja o liczbie prób i korekcie wielokrotnych porównań")
    evidence_quality: "EvidenceQuality" = Field(..., description="Ocena jakości dowodów i klasa wyniku")
    per_instrument: Dict[str, Any] = Field(default_factory=dict, description="Wyniki rozbite per instrument")
    per_period: Dict[str, Any] = Field(default_factory=dict, description="Wyniki rozbite per okres")
    warnings: List[str] = Field(default_factory=list, description="Ostrzeżenia wynikowe (np. niewystarczająca próba)")
    notes: List[str] = Field(default_factory=list, description="Notatki diagnostyczne")


# ---------------------------------------------------------------------------
# Podział danych walidacyjnych
# ---------------------------------------------------------------------------


class ValidationSplit(_Base):
    """Jeden podział danych na okresy — chronologicznie, bez przyszłych danych."""

    split_id: str = Field(default_factory=_new_id, description="Identyfikator podziału")
    name: str = Field(..., description="Nazwa podziału (np. 'D2020-2022 / V2022-2023 / H2023-2024')")
    method: str = Field(..., description="Metoda podziału (OUT_OF_SAMPLE / WALK_FORWARD / CHRONOLOGICAL / HOLD_OUT)")
    train_start: datetime = Field(..., description="Początek okresu rozwoju (train)")
    train_end: datetime = Field(..., description="Koniec okresu rozwoju (train)")
    validation_start: Optional[datetime] = Field(None, description="Początek okresu walidacji (validation)")
    validation_end: Optional[datetime] = Field(None, description="Koniec okresu walidacji (validation)")
    holdout_start: Optional[datetime] = Field(None, description="Początek okresu holdout/out-of-sample")
    holdout_end: Optional[datetime] = Field(None, description="Koniec okresu holdout/out-of-sample")
    is_point_in_time: bool = Field(True, description="Czy podział zachowuje point-in-time (brak przyszłych danych)")
    description: str = Field("", description="Opis podziału i uzasadnienie")


# ---------------------------------------------------------------------------
# Wynik walidacji historycznej
# ---------------------------------------------------------------------------


class ValidationResult(_Base):
    """Wynik walidacji chronologicznej / out-of-sample / walk-forward."""

    split: ValidationSplit = Field(..., description="Użyty podział danych")
    method: str = Field(..., description="Metoda walidacji zastosowana w tym wyniku")
    train_metrics: Optional["PerformanceMetrics"] = Field(None, description="Metryki na okresie rozwoju (train)")
    validation_metrics: Optional["PerformanceMetrics"] = Field(None, description="Metryki na okresie walidacji (validation)")
    holdout_metrics: Optional["PerformanceMetrics"] = Field(None, description="Metryki na okresie holdout/out-of-sample")
    parameter_stability: Dict[str, Any] = Field(default_factory=dict, description="Ocena stabilności parametrów między okresami")
    regime_performance: Dict[str, Any] = Field(default_factory=dict, description="Wyniki w różnych warunkach rynkowych")
    is_causal: bool = Field(True, description="Czy walidacja zachowuje przyczynowość (brak lookahead)")
    lookahead_violations: List[str] = Field(default_factory=list, description="Wykryte naruszenia lookahead bias (puste jeśli brak)")
    notes: List[str] = Field(default_factory=list, description="Uwagi walidacyjne")


# ---------------------------------------------------------------------------
# Metryki wydajności
# ---------------------------------------------------------------------------


class PerformanceMetrics(_Base):
    """Centralne metryki wydajności obliczane na bazie transakcji backtestowych.

    Każda metryka ma jasno określoną definicję i wymagane dane wejściowe.
    Przy niewystarczających danych metryka zwraca None z informacją o ograniczeniu.

    Uwaga: model nie jest zamrożony (frozen=False), ponieważ kalkulator buduje
    go stopniowo pole po polu. Zapisany wynik eksperymentu (ExperimentResult)
    pozostaje niezmienny dzięki frozen ExperimentResult.
    """
    model_config = ConfigDict(frozen=False)

    # --- liczba obserwacji i transakcji ---
    n_observations: int = Field(0, ge=0, description="Liczba obserwacji (świec) w zbiorze")
    n_trades: int = Field(0, ge=0, description="Liczba zamkniętych transakcji")
    n_open: int = Field(0, ge=0, description="Liczba transakcji otwartych (niezamkniętych)")

    # --- wyniki brutto i netto ---
    gross_profit_r: Optional[float] = Field(None, description="Suma zysków transakcji wygranych w R (brutto)")
    gross_loss_r: Optional[float] = Field(None, description="Suma strat transakcji przegranych w R (brutto)")
    net_profit_r: Optional[float] = Field(None, description="Wynik netto w R (po kosztach transakcyjnych)")
    total_costs_r: Optional[float] = Field(None, description="Łączne koszty transakcyjne w R")

    # --- win rate, średnie ---
    win_rate: Optional[float] = Field(None, description="Odsetek transakcji zyskownych (0-100)")
    loss_rate: Optional[float] = Field(None, description="Odsetek transakcji stratnych (0-100)")
    avg_win_r: Optional[float] = Field(None, description="Średni zysk na transakcję wygraną w R")
    avg_loss_r: Optional[float] = Field(None, description="Średnia strata na transakcję przegraną w R (wartość bezwzględna)")
    expectancy_r: Optional[float] = Field(None, description="Oczekiwany wynik na transakcję w R")

    # --- profit factor ---
    profit_factor: Optional[float] = Field(None, description="Profit factor = suma zysków / suma strat (brutto)")

    # --- obsunięcia ---
    max_drawdown_r: Optional[float] = Field(None, description="Maksymalne obsunięcie kapitału w R")
    max_drawdown_pct: Optional[float] = Field(None, description="Maksymalne obsunięcie w % kapitału")

    # --- czas trwania ---
    avg_duration_bars: Optional[float] = Field(None, description="Średni czas trwania pozycji w świecach")
    max_duration_bars: Optional[int] = Field(None, description="Maksymalny czas trwania pozycji w świecach")

    # --- wynik w R ---
    median_r: Optional[float] = Field(None, description="Mediana wyniku w R")
    std_r: Optional[float] = Field(None, description="Odchylenie standardowe wyniku w R")

    # --- Sharpe / Sortino / Calmar (tylko przy wystarczającej próbie) ---
    sharpe_ratio: Optional[float] = Field(None, description="Sharpe ratio (wymaga szeregu zwrotów, n>=2)")
    sortino_ratio: Optional[float] = Field(None, description="Sortino ratio (wymaga szeregu zwrotów, n>=2)")
    calmar_ratio: Optional[float] = Field(None, description="Calmar ratio = avg_return / max_drawdown")

    # --- serie zysków i strat ---
    consecutive_wins_max: int = Field(0, ge=0, description="Maksymalna liczba kolejnych zysków")
    consecutive_losses_max: int = Field(0, ge=0, description="Maksymalna liczba kolejnych strat")

    # --- wyniki LONG / SHORT oddzielnie ---
    long_trades: int = Field(0, ge=0, description="Liczba transakcji LONG")
    long_win_rate: Optional[float] = Field(None, description="Win rate transakcji LONG")
    long_avg_r: Optional[float] = Field(None, description="Średni wynik w R dla LONG")
    short_trades: int = Field(0, ge=0, description="Liczba transakcji SHORT")
    short_win_rate: Optional[float] = Field(None, description="Win rate transakcji SHORT")
    short_avg_r: Optional[float] = Field(None, description="Średni wynik w R dla SHORT")

    # --- ograniczenia interpretacji ---
    insufficient_data_reason: Optional[str] = Field(None, description="Powód braku wiarygodnych danych (np. za mało transakcji dla Sharpe)")
    costs_available: bool = Field(False, description="Czy dostępne są wiarygodne dane o kosztach transakcyjnych (spread, swap, prowizja, poślizg)")
    data_source: str = Field("yahoo_reference", description="Źródło danych (yahoo_reference = dane referencyjne, nie ceny wykonania CFD XTB)")


# ---------------------------------------------------------------------------
# Multiple testing — informacja o próbach badawczych
# ---------------------------------------------------------------------------


class MultipleTestingInfo(_Base):
    """Rejestr liczby przeprowadzonych prób badawczych i korekty wielokrotnych porównań.

    Zapobiega prezentowaniu najlepszego wyniku z dużej liczby prób jako
    niezależnego dowodu skuteczności.

    Uwaga: model nie jest zamrożony (frozen=False), ponieważ runner uzupełnia
    pbo / dsr po utworzeniu. Zapisany wynik eksperymentu (ExperimentResult)
    pozostaje niezmienny dzięki frozen ExperimentResult.
    """
    model_config = ConfigDict(frozen=False)

    n_strategy_variants_tested: int = Field(0, ge=0, description="Liczba wariantów strategii sprawdzonych")
    n_parameter_configs_tested: int = Field(0, ge=0, description="Liczba konfiguracji parametrów przetestowanych")
    n_instruments_tested: int = Field(0, ge=0, description="Liczba instrumentów uwzględnionych")
    n_timeframes_tested: int = Field(0, ge=0, description="Liczba interwałów uwzględnionych")
    n_hypotheses_analyzed: int = Field(0, ge=0, description="Liczba hipotez badawczych analizowanych")
    n_variants_rejected: int = Field(0, ge=0, description="Liczba wariantów odrzuconych")
    n_variants_selected: int = Field(0, ge=0, description="Liczba wyników wybranych do dalszej analizy")
    total_tests: int = Field(0, ge=0, description="Łączna liczba testów badawczych (suma powyżej)")
    correction_method: Optional[str] = Field(None, description="Zastosowana metoda korekty (Bonferroni / Holm / FDR / brak)")
    adjusted_alpha: Optional[float] = Field(None, description="Skorygowany poziom istotności alpha")
    pbo: Optional[float] = Field(None, description="Probability of Backtest Overfitting (PBO) — jeśli obliczalne")
    dsr: Optional[float] = Field(None, description="Deflated Sharpe Ratio (DSR) — jeśli obliczalne")
    pbo_requirements_met: bool = Field(False, description="Czy spełnione wymagania wejściowe dla obliczenia PBO")
    dsr_requirements_met: bool = Field(False, description="Czy spełnione wymagania wejściowe dla obliczenia DSR")
    insufficient_data_warning: Optional[str] = Field(None, description="Ostrzeżenie gdy danych za mało na wiarygodną ocenę statystyczną")
    notes: List[str] = Field(default_factory=list, description="Uwagi dotyczące multiple testing")


# ---------------------------------------------------------------------------
# Ocena jakości dowodów
# ---------------------------------------------------------------------------


class EvidenceQuality(_Base):
    """Model oceny jakości dowodów — rozdzielony na wymiary, nie scoring 0-100."""

    historical_performance: str = Field(..., description="Ocena wyniku historycznego (np. dodatni / ujemny / brak danych)")
    stability: str = Field(..., description="Ocena stabilności wyników między okresami")
    data_quality: str = Field(..., description="Ocena jakości danych wejściowych")
    sample_size: str = Field(..., description="Ocena wielkości próby (n transakcji)")
    cross_period_agreement: str = Field(..., description="Zgodność wyników między okresami (train / validation / holdout)")
    out_of_sample: str = Field(..., description="Wyniki out-of-sample (potwierdzone / niepotwierdzone / niedostępne)")
    parameter_sensitivity: str = Field(..., description="Podatność na zmianę parametrów (niska / średnia / wysoka / niebadana)")
    transaction_costs_impact: str = Field(..., description="Wpływ kosztów transakcyjnych na wynik (brak danych / nieistotny / istotny / krytyczny)")
    overfitting_risk: str = Field(..., description="Ryzyko overfittingu (nisko / średnie / wysokie / nieustalone)")
    completeness: str = Field(..., description="Kompletność badania (pełne / częściowe / niekompletne)")
    evidence_class: str = Field(..., description="Klasa końcowa: INSUFFICIENT_DATA / RESEARCH_REQUIRED / UNSTABLE / PROMISING / ROBUST / REJECTED")
    justification: str = Field(..., description="Uzasadnienie przyznanej klasy jakości dowodów")
    cannot_be_robust_reason: Optional[str] = Field(None, description="Dlaczego nie przyznano statusu ROBUST (jeśli nie przyznano)")


# ---------------------------------------------------------------------------
# Sygnał — integracja z warstwą SIGNALS
# ---------------------------------------------------------------------------


class SignalInfo(_Base):
    """Informacja o sygnale z warstwy SIGNALS — rozdzielona od transakcji użytkownika."""

    signal_id: str = Field(..., description="Identyfikator sygnału z warstwy SIGNALS")
    instrument_id: str = Field(..., description="Instrument sygnału")
    strategy_id: str = Field(..., description="Strategia, która wygenerowała sygnał")
    strategy_version: str = Field(..., description="Wersja strategii")
    direction: str = Field(..., description="Kierunek: LONG / SHORT / NONE")
    entry: Optional[float] = Field(None, description="Poziom wejścia sygnału")
    stop_loss: Optional[float] = Field(None, description="Poziom Stop Loss sygnału")
    take_profit: Optional[float] = Field(None, description="Take Profit sygnału")
    created_at: datetime = Field(..., description="Moment utworzenia sygnału")
    activated_at: Optional[datetime] = Field(None, description="Moment aktywacji sygnału")
    lifecycle_status: str = Field(..., description="Status lifecycle sygnału (CANDIDATE / ACTIVE / CLOSED / EXPIRED / ...)")
    exit_reason: Optional[str] = Field(None, description="Przyczyna zakończenia sygnału")
    result_r: Optional[float] = Field(None, description="Hipotetyczny wynik w R (nie wynik rzeczywisty użytkownika)")
    is_executed_by_user: bool = Field(False, description="Czy sygnał został wykonany na rachunku użytkownika (nie zakładamy True)")
    is_hypothetical_strategy_outcome: bool = Field(True, description="Czy wynik to hipotetyczny wynik strategii, a nie rzeczywista transakcja")


# ---------------------------------------------------------------------------
# Raport badawczy
# ---------------------------------------------------------------------------


class ResearchReport(_Base):
    """Raport badawczy z jednego eksperymentu.

    Jasno odróżnia wynik historyczny od dowodu przewagi statystycznej.
    Nie tworzy interfejsu frontendowego — tylko struktury danych.
    """

    report_id: str = Field(default_factory=_new_id, description="Unikalny identyfikator raportu")
    generated_at: datetime = Field(default_factory=_utc_now, description="Data wygenerowania raportu")
    experiment_id: str = Field(..., description="Identyfikator eksperymentu")
    hypothesis: Optional[Dict[str, Any]] = Field(None, description="Hipoteza badana w eksperymencie")
    experiment_config: Optional[Dict[str, Any]] = Field(None, description="Konfiguracja eksperymentu")
    strategy: Optional[Dict[str, Any]] = Field(None, description="Strategia i wersja (id, nazwa, wersja, typ)")
    instruments: List[str] = Field(default_factory=list, description="Instrumenty objęte raportem")
    period: Optional[Dict[str, Any]] = Field(None, description="Okres badania (data_start, data_end)")
    sample_size: Optional[Dict[str, Any]] = Field(None, description="Wielkość próby (n transakcji, n obserwacji)")
    basic_results: Dict[str, Any] = Field(default_factory=dict, description="Wyniki podstawowe (win rate, expectancy, profit factor, itp.)")
    metrics: Optional[Dict[str, Any]] = Field(None, description="Pełne metryki wydajności")
    validation_results: Optional[Dict[str, Any]] = Field(None, description="Wyniki walidacji (train / validation / holdout)")
    out_of_sample_results: Optional[Dict[str, Any]] = Field(None, description="Wyniki out-of-sample")
    stability: Optional[Dict[str, Any]] = Field(None, description="Ocena stabilności parametrów i między okresami")
    warnings: List[str] = Field(default_factory=list, description="Ostrzeżenia (np. niewystarczająca próba)")
    data_limitations: List[str] = Field(default_factory=list, description="Ograniczenia danych (jakość, brak kosztów CFD, itp.)")
    n_tested_variants: int = Field(0, ge=0, description="Liczba przetestowanych wariantów (multiple testing)")
    final_classification: str = Field(..., description="Klasa końcowa jakości dowodów (EvidenceQualityClass)")
    historical_vs_statistical: str = Field(..., description="Odróżnienie wyniku historycznego od dowodu przewagi statystycznej")
    notes: List[str] = Field(default_factory=list, description="Notatki diagnostyczne")


# Aktualizacja referencji w przód dla modeli powiązanych ze sobą.
ExperimentResult.model_rebuild()
PerformanceMetrics.model_rebuild()
ValidationResult.model_rebuild()
EvidenceQuality.model_rebuild()
ResearchReport.model_rebuild()





