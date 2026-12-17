"""Centralne kontrakty danych systemu Market Status (rebuild 1.0).

Wszystkie modele korzystają z Pydantic v2. Dostarczają jednoznaczne typy,
wymagane pola, spójne nazewnictwo, obsługę błędów, możliwość wersjonowania
oraz rozszerzania. Nie ma tutaj dwóch różnych modeli opisujących ten sam obiekt.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional, List
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, PositiveInt


class DataProviderError(Exception):
    """Błąd dostawcy danych — identyfikowalny w raporcie przebiegu."""

    def __init__(self, message: str, provider: str = "", code: Optional[str] = None):
        super().__init__(message)
        self.provider = provider
        self.code = code


class DataQualityLevel:
    OK = "OK"
    WARNING = "WARNING"
    QUARANTINE = "QUARANTINE"
    ERROR = "ERROR"


class InstrumentClass:
    INDEX = "INDEX"
    FOREX = "FOREX"
    COMMODITY = "COMMODITY"
    CRYPTO = "CRYPTO"
    STOCK = "STOCK"


class ProviderType:
    YAHOO = "yahoo"
    STOOQ = "stooq"


class Direction:
    LONG = "LONG"
    SHORT = "SHORT"
    FLAT = "FLAT"
    NONE = "NONE"


class SignalStatus:
    PENDING = "PENDING"
    READY = "READY"
    OPEN = "OPEN"
    TP = "TP"
    SL = "SL"
    TP1 = "TP1"
    TP2 = "TP2"
    TIME_EXIT = "TIME_EXIT"
    EXPIRED = "EXPIRED"
    INVALIDATED = "INVALIDATED"
    CLOSED = "CLOSED"


class EngineStatus:
    OK = "OK"
    DATA_ERROR = "DATA_ERROR"
    PARTIAL = "PARTIAL"
    FAILED = "FAILED"


class EvidenceStatus:
    KANDYDAT = "KANDYDAT"
    OBSERWACJA = "OBSERWACJA"


class InstrumentGroup:
    INDEKSY = "INDEKSY"
    USD = "USD"


class Timeframe:
    D1 = "D1"
    W1 = "W1"
    MN1 = "MN1"


class LampStatus:
    GREEN = "GREEN"
    RED = "RED"
    GRAY = "GRAY"


class DataStatus:
    AKTUALNE = "AKTUALNE"
    NIEAKTUALNE = "NIEAKTUALNE"
    NIEWIARYGODNE = "NIEWIARYGODNE"
    ZA_MALO_HISTORII = "ZA MAŁO HISTORII"
    BRAK_DANYCH = "BRAK DANYCH"


class StrategyType:
    """Typ strategii — określa rodzinę reguł, nie narzuca konkretnej implementacji."""
    TREND = "TREND"            # strategia trendowa (kierunek D1)
    BREAKOUT = "BREAKOUT"      # strategia wybicia (poziomy, kanał)
    REVERSAL = "REVERSAL"      # strategia odwrócenia (przeciw trendowi / na końcu ruchu)
    CONTINUATION = "CONTINUATION"  # strategia kontynuacji ruchu (w kierunku trendu)
    LEVELS = "LEVELS"          # strategia oparta na poziomach technicznych
    PATTERN = "PATTERN"        # strategia oparta na formacjach i świecach


class StrategyExecutionStatus:
    """Niezależny status wykonania strategii — rozróżnia brak okazji od błędu technicznego."""
    SUCCESS = "SUCCESS"            # strategia wykonana poprawnie (wynik może być NONE/brak sygnału)
    MISSING_DATA = "MISSING_DATA"  # brak wymaganych danych (interwał, wskaźnik, historia)
    DATA_REJECTED = "DATA_REJECTED"  # dane odrzucone (kwarantanna, walidacja nieudana)
    STRATEGY_ERROR = "STRATEGY_ERROR"  # błąd wykonania strategii (wyjątek, nie NO_SIGNAL)
    CONFIG_SKIPPED = "CONFIG_SKIPPED"  # pominięta z powodu konfiguracji (wyłączona, nie dotyczy instrumentu)
    NO_SIGNAL = "NO_SIGNAL"        # wykonana poprawnie, brak sygnału handlowego


class IndicatorFamily:
    """Rodziny wskaźników obsługiwane przez ramę obliczeń."""
    MOVING_AVERAGE = "MOVING_AVERAGE"  # SMA, EMA, WMA itp.
    RSI = "RSI"                        # Relative Strength Index
    ATR = "ATR"                        # Average True Range
    MACD = "MACD"                      # Moving Average Convergence Divergence
    BOLLINGER_BANDS = "BOLLINGER_BANDS"  # Pasy Bollingera
    VOLUME = "VOLUME"                  # Wskaźniki wolumenu


class TimeframeRole:
    """Rola interwiatu w analizie wielointerwałowej."""
    D1_CONTEXT = "D1_CONTEXT"   # nadrzędny kontekst i kierunek rynku
    W1_CONTEXT = "W1_CONTEXT"   # potwierdzenie trendu średnioterminowego
    MN1_CONTEXT = "MN1_CONTEXT"  # kontekst długoterminowy, główny kierunek


# ---------------------------------------------------------------------------
# Instrument — rejestr instrumentów
# ---------------------------------------------------------------------------


class InstrumentSpec(BaseModel):
    """Specyfikacja instrumentu XTB (źródło: xStation, do weryfikacji)."""

    model_config = ConfigDict(frozen=True)

    contract_size_text: str = Field(..., description="Tekst opisujący wielkość kontraktu")
    value_per_point: float = Field(..., description="Wartość zmiany ceny o 1.0 dla 1 lota w walucie kwotowania")
    value_per_point_verified: bool = Field(False, description="Czy value_per_point zweryfikowane w xStation")
    quote_ccy: str = Field(..., description="Waluta kwotowania instrumentu")
    min_lot: float = Field(..., gt=0, description="Minimalny wolumen")
    min_lot_verified: bool = Field(False, description="Czy min_lot zweryfikowane")
    lot_step: float = Field(..., gt=0, description="Krok zmiany wolumenu")
    lot_step_verified: bool = Field(False, description="Czy lot_step zweryfikowane")
    pip_size: float = Field(..., gt=0, description="Wielkość pipsa w jednostkach ceny")
    pip_size_verified: bool = Field(False, description="Czy pip_size zweryfikowane")
    verified: bool = Field(False, description="Czy cały spec zweryfikowany")
    source: Optional[str] = Field(None, description="Źródło specyfikacji (np. data xStation)")
    note: Optional[str] = Field(None, description="Dodatkowe uwagi")


class Instrument(BaseModel):
    """Rejestr instrumentów — jeden wiersz na instrument, source of truth."""

    model_config = ConfigDict(frozen=True)

    instrument_id: str = Field(..., description="Stabilny identyfikator wewnętrzny instrumentu")
    display_name: str = Field(..., description="Nazwa wyświetlana instrumentu")
    symbol: str = Field(..., description="Klucz configu: us500, uk100, eurusd, usdjpy, gold")
    instrument_class: str = Field(..., description="Klasa instrumentu: INDEX / FOREX / COMMODITY / CRYPTO / STOCK")
    provider_symbol: str = Field(..., description="Symbol dostawcy danych (np. ^GSPC, EURUSD=X, GC=F)")
    yahoo: Optional[str] = Field(None, description="Ticker Yahoo Finance (zachowane dla kompatybilności wstecznej)")
    xtb_symbol: str = Field(..., description="Symbol XTB (np. US500, UK100, EURUSD, GOLD)")
    group: str = Field(..., description="Grupa instrumentu: INDEKSY lub USD")
    intervals: List[str] = Field(default_factory=lambda: ["D1", "W1", "MN1"], description="Dostępne interwały")
    quote_ccy: Optional[str] = Field(None, description="Waluta kwotowania instrumentu")
    market_tz: str = Field("UTC", description="Strefa czasowa rynku instrumentu")
    params: dict = Field(default_factory=dict, description="Parametry specyficzne dla instrumentu")
    is_active: bool = Field(True, description="Czy instrument jest aktywny")
    is_default: bool = Field(False, description="Czy instrument jest domyślnie aktywny/wyróżniany")
    decimals: int = Field(..., ge=0, description="Liczba miejsc dziesiętnych do wyświetlania ceny")
    spec: InstrumentSpec = Field(..., description="Specyfikacja instrumentu XTB")


# ---------------------------------------------------------------------------
# Candle — pojedyncza świeca OHLC
# ---------------------------------------------------------------------------


class Candle(BaseModel):
    """Pojedyncza świeca OHLCV — jednolity standard wewnętrzny systemu.

    Przyczynowa (tylko dane znane w momencie zamknięcia).
    Wszystkie dostawcy muszą zwracać dane w tym formacie.
    """

    model_config = ConfigDict(frozen=True)

    instrument_id: str = Field(..., description="Identyfikator wewnętrzny instrumentu z rejestru")
    timeframe: str = Field(..., description="Interwał czasowy: D1 / W1 / MN1")
    timestamp: datetime = Field(..., description="Czas otwarcia świecy (UTC, bez strefy)")
    open: float = Field(..., description="Cena otwarcia")
    high: float = Field(..., description="Cena najwyższa w okresie świecy")
    low: float = Field(..., description="Cena najniższa w okresie świecy")
    close: float = Field(..., description="Cena zamknięcia")
    volume: Optional[float] = Field(None, description="Wolumen (opcjonalny, jeśli dostępny)")
    source: str = Field(..., description="Źródło danych (np. yahoo, stooq, cache)")
    quality: str = Field(DataQualityLevel.OK, description="Jakość danych: OK / WARNING / QUARANTINE / ERROR")
    quality_note: Optional[str] = Field(None, description="Uzasadnienie oceny jakości (anomalie, braki)")


# ---------------------------------------------------------------------------
# DataQuality — jakość i świeżość danych
# ---------------------------------------------------------------------------


class DataQuality(BaseModel):
    """Diagnostyka jakości danych dla jednego instrumentu i interwału."""

    model_config = ConfigDict(frozen=True)

    symbol: str = Field(..., description="Symbol instrumentu")
    timeframe: str = Field(..., description="Interwał czasowy (D1, W1, MN1)")
    bars_count: int = Field(..., ge=0, description="Liczba pobranych świec")
    min_bars_required: int = Field(..., gt=0, description="Minimalna wymagana liczba świec")
    last_bar_time: Optional[datetime] = Field(None, description="Czas ostatniej dostępnej świecy")
    data_age_days: Optional[float] = Field(None, description="Wiek ostatniej świecy w dniach")
    is_fresh: bool = Field(False, description="Czy dane są wystarczająco świeże (wiek <= MAX_DATA_AGE_DAYS)")
    has_gaps: bool = Field(False, description="Czy wykryto luki w danych")
    high_equals_low_count: int = Field(0, ge=0, description="Liczba świec z high == low (artefakty)")
    ohlc_violations_count: int = Field(0, ge=0, description="Liczba naruszeń spójności OHLC")
    is_complete: bool = Field(False, description="Czy dane przechodzą pełną walidację jakości")
    error: Optional[str] = Field(None, description="Komunikat błędu, jeśli dane są nieprawidłowe")


# ---------------------------------------------------------------------------
# MarketContext — kontekst rynku (D1, nadrzędny)
# ---------------------------------------------------------------------------


class MarketContext(BaseModel):
    """Kontekst rynku na interwale D1 — nadrzędny kontekst dla analizy."""

    model_config = ConfigDict(frozen=True)

    symbol: str = Field(..., description="Symbol instrumentu")
    timeframe: str = Field(Timeframe.D1, description="Interwał: zawsze D1 dla kontekstu")
    last_close: Optional[float] = Field(None, description="Ostatnie zamknięcie")
    atr: Optional[float] = Field(None, description="ATR14 na ostatniej zamkniętej świecy")
    atr_pct: Optional[float] = Field(None, description="ATR w procentach ceny")
    regime: str = Field("RANGE", description="Reżim rynku: UP / DOWN / RANGE")
    trend_direction: str = Field(Direction.NONE, description="Kierunek trendu: LONG / SHORT / NONE")
    trend_strength: Optional[float] = Field(None, ge=0.0, le=1.0, description="Siła trendu 0.0-1.0")
    sma50: Optional[float] = Field(None, description="SMA 50 na ostatniej świecy")
    sma200: Optional[float] = Field(None, description="SMA 200 na ostatniej świecy")
    ema20: Optional[float] = Field(None, description="EMA 20 na ostatniej świecy")
    ema50: Optional[float] = Field(None, description="EMA 50 na ostatniej świecy")
    donchian_upper: Optional[float] = Field(None, description="Góra kanału Donchiana 20")
    donchian_lower: Optional[float] = Field(None, description="Dół kanału Donchiana 20")
    data_quality: Optional[DataQuality] = Field(None, description="Jakość danych dla tego kontekstu")
    error: Optional[str] = Field(None, description="Błąd przy budowie kontekstu")


# ---------------------------------------------------------------------------
# MarketStructure — struktura rynku (H4, scenariusz)
# ---------------------------------------------------------------------------


class MarketStructure(BaseModel):
    """Struktura rynku na interwale H4 — scenariusz i poziomy kluczowe."""

    model_config = ConfigDict(frozen=True)

    symbol: str = Field(..., description="Symbol instrumentu")
    timeframe: str = Field(Timeframe.W1, description="Interwał: zawsze W1 dla struktury")
    structure_type: str = Field("UNKNOWN", description="Typ struktury: TREND_UP / TREND_DOWN / RANGE / BREAKOUT")
    swing_high: Optional[float] = Field(None, description="Ostatni znaczący swing high")
    swing_low: Optional[float] = Field(None, description="Ostatni znaczący swing low")
    key_support: Optional[float] = Field(None, description="Kluczowy poziom wsparcia")
    key_resistance: Optional[float] = Field(None, description="Kluczowy poziom oporu")
    pivot_pp: Optional[float] = Field(None, description="Pivot Punkt (PP) z poprzedniego tygodnia")
    pivot_r1: Optional[float] = Field(None, description="Poziom R1")
    pivot_r2: Optional[float] = Field(None, description="Poziom R2")
    pivot_s1: Optional[float] = Field(None, description="Poziom S1")
    pivot_s2: Optional[float] = Field(None, description="Poziom S2")
    nr7_detected: bool = Field(False, description="Czy wykryto NR7 (najmniejszy zakres z 7 świec)")
    scenario: str = Field("NEUTRAL", description="Scenariusz rynku: BULLISH / BEARISH / NEUTRAL")
    error: Optional[str] = Field(None, description="Błąd przy budowie struktury")


# ---------------------------------------------------------------------------
# IndicatorResult — wynik obliczeń wskaźnika
# ---------------------------------------------------------------------------


class IndicatorResult(BaseModel):
    """Wynik obliczenia jednego wskaźnika technicznego."""

    model_config = ConfigDict(frozen=True)

    name: str = Field(..., description="Nazwa wskaźnika (np. EMA20, ATR14, SMA50)")
    timeframe: str = Field(..., description="Interwał, na którym liczony")
    value: Optional[float] = Field(None, description="Wartość wskaźnika na ostatniej świecy")
    values: Optional[list[float | None] | dict[str, list[float | None]] | dict[str, float | None]] = Field(None, description="Pełna seria wartości (opcjonalnie; dla wskaźników wieloliniowych mapa nazw do serii lub pojedyncze wartości)")
    is_valid: bool = Field(True, description="Czy wynik jest poprawny (brak NaN)")
    error: Optional[str] = Field(None, description="Błąd obliczeń")


# ---------------------------------------------------------------------------
# StrategyInput — dane wejściowe dla strategii
# ---------------------------------------------------------------------------


class StrategyInput(BaseModel):
    """Dane wejściowe dla strategii — kontekst + struktura + wskaźniki."""

    model_config = ConfigDict(frozen=True)

    symbol: str = Field(..., description="Symbol instrumentu")
    market_context: MarketContext = Field(..., description="Kontekst rynku (D1)")
    market_structure: MarketStructure = Field(..., description="Struktura rynku (H4)")
    indicators: list[IndicatorResult] = Field(default_factory=list, description="Wskaźniki techniczne")
    candles_d1: list[Candle] = Field(default_factory=list, description="Świece D1 (do N ostatnich)")
    candles_w1: list[Candle] = Field(default_factory=list, description="Świece W1 (do N ostatnich)")
    candles_mn1: list[Candle] = Field(default_factory=list, description="Świece MN1 (do N ostatnich)")


# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# MarketAnalysis — agregowana analiza rynku dla instrumentu
# ---------------------------------------------------------------------------


class MarketAnalysis(BaseModel):
    """Końcowa analiza rynku dla jednego instrumentu — agregacja wszystkich warstw."""

    model_config = ConfigDict(frozen=True)

    symbol: str = Field(..., description="Symbol instrumentu")
    xtb_symbol: str = Field(..., description="Symbol XTB")
    group: str = Field(..., description="Grupa instrumentu")
    price: Optional[float] = Field(None, description="Ostatnia cena zamknięcia")
    atr: Optional[float] = Field(None, description="ATR14")
    atr_pct: Optional[float] = Field(None, description="ATR w % ceny")
    market_context: MarketContext = Field(..., description="Kontekst rynku D1")
    market_structure: MarketStructure = Field(..., description="Struktura rynku W1")
    strategy_results: list[StrategyResult] = Field(default_factory=list, description="Wyniki wszystkich strategii")
    execution_results: list[StrategyExecutionResult] = Field(default_factory=list, description="Szczegółowe wyniki wykonania strategii ze statusami")
    best_strategy_id: Optional[str] = Field(None, description="Id strategii z najwyższą zgodnością")
    correlation_warning: Optional[list[str]] = Field(None, description="Inne symbole grupy z sygnałem tego dnia")
    engine_status: str = Field(EngineStatus.OK, description="Status przebiegu silnika")
    error: Optional[str] = Field(None, description="Błąd analizy dla tego instrumentu")
    multi_timeframe: Optional["MultiTimeframeAnalysis"] = Field(None, description="Wynik analizy wielointerwałowej D1/H4/H1")
    data_quality_per_timeframe: dict[str, DataQuality] = Field(default_factory=dict, description="Jakość danych per interwał")
    # Wskaźniki D1 — serie wartości dla wszystkich świec (używane przez maszynę stanów setupu i wykres)
    ema200_values: Optional[list[float | None]] = Field(None, description="Seria EMA 200 per świeca D1")
    ema9_values: Optional[list[float | None]] = Field(None, description="Seria EMA 9 per świeca D1")
    ema107_values: Optional[list[float | None]] = Field(None, description="Seria EMA 107 per świeca D1")
    supertrend_values: Optional[list[float | None]] = Field(None, description="Seria SuperTrend per świeca D1")
    supertrend_directions: Optional[list[int | None]] = Field(None, description="Seria kierunków SuperTrend (1=bullish, -1=bearish) per świeca D1")
    # Stan setupu LONG/SHORT — światła drogowe (obliczone w silniku)
    long_stage: Optional[int] = Field(None, description="Etap setupu LONG: 0-3")
    short_stage: Optional[int] = Field(None, description="Etap setupu SHORT: 0-3")
    long_direction: Optional[str] = Field(None, description="Kierunek setupu LONG")
    short_direction: Optional[str] = Field(None, description="Kierunek setupu SHORT")
    long_checklist: Optional[list[dict]] = Field(None, description="Checklista warunków LONG")
    short_checklist: Optional[list[dict]] = Field(None, description="Checklista warunków SHORT")
    long_missing: Optional[list[str]] = Field(None, description="Czego brakuje do następnego etapu LONG")
    short_missing: Optional[list[str]] = Field(None, description="Czego brakuje do następnego etapu SHORT")
    long_insufficient_data: Optional[bool] = Field(None, description="Brak danych dla LONG")
    short_insufficient_data: Optional[bool] = Field(None, description="Brak danych dla SHORT")
    long_next_condition: Optional[str] = Field(None, description="Opis następnego wymaganego warunku LONG")
    short_next_condition: Optional[str] = Field(None, description="Opis następnego wymaganego warunku SHORT")


# ---------------------------------------------------------------------------
# TradingSignal — sygnał handlowy (Entry, SL, TP1, TP2, unieważnienie)
# ---------------------------------------------------------------------------


class TradingSignal(BaseModel):
    """Pełny sygnał handlowy z wszystkimi poziomami i lifecycle."""

    model_config = ConfigDict(frozen=True)

    signal_id: str = Field(default_factory=lambda: str(uuid4()), description="Unikalny identyfikator sygnału")
    symbol: str = Field(..., description="Symbol instrumentu")
    strategy_id: str = Field(..., description="Id strategii, która wygenerowała sygnał")
    direction: str = Field(..., description="Kierunek: LONG / SHORT")
    entry: float = Field(..., description="Poziom wejścia")
    stop_loss: float = Field(..., description="Poziom Stop Loss")
    tp1: Optional[float] = Field(None, description="Take Profit 1 (pierwszy cel)")
    tp2: Optional[float] = Field(None, description="Take Profit 2 (drugi cel)")
    rr: Optional[float] = Field(None, description="Stosunek zysku do ryzyka")
    valid_bars: int = Field(..., gt=0, description="Liczba świec ważności zlecenia")
    time_exit_bars: int = Field(..., gt=0, description="Liczba świec do wyjścia czasowego")
    signal_bar_time: datetime = Field(..., description="Czas świecy sygnałowej")
    invalidation_condition: Optional[str] = Field(None, description="Warunek unieważnienia sygnału")
    reason: Optional[str] = Field(None, description="Opis sygnału / uzasadnienie")
    status: str = Field(SignalStatus.PENDING, description="Status lifecycle sygnału")


# ---------------------------------------------------------------------------
# SignalLifecycle — cykl życia sygnału
# ---------------------------------------------------------------------------


class SignalLifecycle(BaseModel):
    """Śledzenie cyklu życia sygnału od PENDING do zamknięcia."""

    model_config = ConfigDict(frozen=True)

    signal_id: str = Field(..., description="Identyfikator sygnału")
    symbol: str = Field(..., description="Symbol instrumentu")
    current_status: str = Field(SignalStatus.PENDING, description="Bieżący status lifecycle")
    previous_status: Optional[str] = Field(None, description="Poprzedni status")
    status_changed_at: Optional[datetime] = Field(None, description="Czas ostatniej zmiany statusu")
    created_at: datetime = Field(default_factory=datetime.now, description="Czas utworzenia sygnału")
    updated_at: datetime = Field(default_factory=datetime.now, description="Czas ostatniej aktualizacji")
    entry_price: Optional[float] = Field(None, description="Rzeczywista cena wejścia (po wypełnieniu)")
    exit_price: Optional[float] = Field(None, description="Rzeczywista cena wyjścia")
    result_r: Optional[float] = Field(None, description="Wynik transakcji w R")
    exit_reason: Optional[str] = Field(None, description="Przyczyna wyjścia (TP / SL / TIME_EXIT / EXPIRED)")
    valid_until: Optional[datetime] = Field(None, description="Data wygaśnięcia zlecenia")


# ---------------------------------------------------------------------------
# EngineRunReport — raport z przebiegu silnika
# ---------------------------------------------------------------------------


class EngineRunReport(BaseModel):
    """Raport z jednego przebiegu silnika analizy — diagnostyka i wyniki."""

    model_config = ConfigDict(frozen=True)

    run_id: str = Field(default_factory=lambda: str(uuid4()), description="Unikalny ID przebiegu")
    generated_at: datetime = Field(default_factory=datetime.now, description="Czas wygenerowania raportu")
    total_instruments: int = Field(0, ge=0, description="Liczba przetworzonych instrumentów")
    successful_instruments: int = Field(0, ge=0, description="Liczba instrumentów przetworzonych pomyślnie")
    data_error_instruments: int = Field(0, ge=0, description="Liczba instrumentów z błędem danych")
    engine_version: str = Field("3.0.0-clean", description="Wersja silnika w momencie przebiegu")
    started_at: Optional[datetime] = Field(None, description="Czas rozpoczęcia przebiegu")
    finished_at: Optional[datetime] = Field(None, description="Czas zakończenia przebiegu")
    signals_ready: int = Field(0, ge=0, description="Liczba sygnałów READY")
    signals_watch: int = Field(0, ge=0, description="Liczba sygnałów WATCH")
    signals_no_setup: int = Field(0, ge=0, description="Liczba sygnałów NO_SETUP")
    analyses: list[MarketAnalysis] = Field(default_factory=list, description="Analizy per instrument")
    per_strategy_results: dict[str, list[StrategyExecutionResult]] = Field(default_factory=dict, description="Wyniki wykonania strategii per instrument (symbol -> wyniki)")
    errors: list[str] = Field(default_factory=list, description="Lista komunikatów błędów")
    engine_status: str = Field(EngineStatus.OK, description="Ogólny status przebiegu silnika")
    data_quality_summary: dict[str, str] = Field(default_factory=dict, description="Podsumowanie jakości danych per instrument i interwał")
    signal_summary: dict = Field(default_factory=dict, description="Diagnostyka warstwy sygnałów (liczby per status, błędy)")
# StrategyResult — wynik oceny strategii
# ---------------------------------------------------------------------------


class StrategyResult(BaseModel):
    """Wynik oceny jednej strategii dla jednego instrumentu."""

    model_config = ConfigDict(frozen=True)

    strategy_id: str = Field(..., description="Identyfikator strategii")
    strategy_name: str = Field(..., description="Czytelna nazwa strategii")
    version: Optional[str] = Field(None, description="Wersja strategii w momencie oceny")
    symbol: str = Field(..., description="Symbol instrumentu")
    direction: str = Field(Direction.NONE, description="Kierunek sygnału: LONG / SHORT / NONE")
    conformity_pct: float = Field(0.0, ge=0.0, le=100.0, description="Zgodność warunków 0-100%")
    evidence_status: str = Field(EvidenceStatus.OBSERWACJA, description="KANDYDAT lub OBSERWACJA")
    conditions_met: list[str] = Field(default_factory=list, description="Nazwy spełnionych warunków")
    conditions_missing: list[str] = Field(default_factory=list, description="Nazwy niespełnionych warunków")
    is_ready: bool = Field(False, description="Czy strategia daje sygnał READY (100% zgodności)")
    signal: Optional[dict] = Field(None, description="Opcjonalne dettag sygnału (entry, SL, TP, itp.)")
    error: Optional[str] = Field(None, description="Błąd oceny strategii (błędy techniczne, nie brak sygnału)")
    rejection_reason: Optional[str] = Field(None, description="Przyczyna odrzucenia oceny (brak danych, brak wymagań, konfiguracja)")
    execution_status: str = Field(StrategyExecutionStatus.SUCCESS, description="Status wykonania strategii")
    confidence: str = Field("NONE", description="Poziom pewności/jakość dowodów: NONE / LOW / MEDIUM / HIGH")


# ---------------------------------------------------------------------------
# StrategyConfig — konfiguracja i wersja strategii w rejestrze
# ---------------------------------------------------------------------------


class StrategyConfig(BaseModel):
    """Konfiguracja strategii przechowywana w StrategyRegistry.

    Rejestr jest niezależny od konkretnych implementacji strategii — konfiguracja
    deklaruje co strategia wymaga, a nie jak oblicza.
    """

    model_config = ConfigDict(frozen=True)

    strategy_id: str = Field(..., description="Unikalny identyfikator strategii")
    strategy_name: str = Field(..., description="Czytelna nazwa strategii")
    version: str = Field(..., description="Wersja strategii (semantyczna, np. '1.0.0')")
    strategy_type: str = Field(StrategyType.TREND, description="Typ strategii z rodziny StrategyType")
    enabled: bool = Field(True, description="Czy strategia jest aktywna i brana pod uwagę")
    supported_instruments: Optional[list[str]] = Field(None, description="Obsługiwane instrumenty (None = wszystkie)")
    supported_classes: Optional[list[str]] = Field(None, description="Obsługiwane klasy instrumentów (None = wszystkie)")
    required_timeframes: list[str] = Field(default_factory=lambda: [Timeframe.D1], description="Wymagane interwały danych")
    required_indicators: list[str] = Field(default_factory=list, description="Wymagane wskaźniki techniczne (nazwy)")
    required_data: list[str] = Field(default_factory=list, description="Wymagane źródła/zbiory danych")
    params: dict = Field(default_factory=dict, description="Własne parametry i reguły strategii")


# ---------------------------------------------------------------------------
# StrategyExecutionResult — wynik wykonania jednej strategii ze statusem
# ---------------------------------------------------------------------------


class StrategyExecutionResult(BaseModel):
    """Szczegółowy wynik wykonania strategii — rozdziela wynik merytoryczny od statusu wykonania.

    Błąd wykonania nie jest zamieniany na pozorny brak sygnału; brak sygnału
    (NO_SIGNAL) to odrębny, poprawny status.
    """

    model_config = ConfigDict(frozen=True)

    strategy_id: str = Field(..., description="Identyfikator strategii")
    strategy_name: str = Field(..., description="Czytelna nazwa strategii")
    strategy_version: str = Field(..., description="Wersja strategii w momencie wykonania")
    symbol: str = Field(..., description="Symbol instrumentu")
    execution_status: str = Field(..., description="Status wykonania z StrategyExecutionStatus")
    result: Optional[StrategyResult] = Field(None, description="Wynik merytoryczny strategii (jeśli wykonana)")
    error: Optional[str] = Field(None, description="Komunikat błędu technicznego (tylko STRATEGY_ERROR/DATA_REJECTED)")
    error_code: Optional[str] = Field(None, description="Kod błędu dostawcy/walidacji")
    missing_requirements: list[str] = Field(default_factory=list, description="Brakujące wymagania (dane/wskaźniki/interwały)")
    computation_time_ms: Optional[float] = Field(None, description="Czas wykonania strategii w ms")


# ---------------------------------------------------------------------------
# MultiTimeframeAnalysis — wynik analizy D1 / H4 / H1
# ---------------------------------------------------------------------------


class MultiTimeframeAnalysis(BaseModel):
    """Wynik analizy wielointerwałowej z rozdzieleniem czterech wymiarów.

    Kierunek rynku jest niezależny od gotowości do wejścia: brak triggera H1
    nie oznacza automatycznie braku kierunku.
    """

    model_config = ConfigDict(frozen=True)

    symbol: str = Field(..., description="Symbol instrumentu")
    d1_context: Optional[MarketContext] = Field(None, description="Kontekst D1 — nadrzędny kierunek")
    w1_structure: Optional[MarketStructure] = Field(None, description="Struktura W1 — potwierdzenie trendu")
    mn1_context: Optional[MarketContext] = Field(None, description="Kontekst MN1 — długoterminowy kierunek")
    direction: str = Field(Direction.NONE, description="Kierunek rynku (D1): LONG / SHORT / NONE")
    setup_quality: str = Field("NONE", description="Jakość konfiguracji: NONE / WEAK / MODERATE / STRONG")
    entry_ready: bool = Field(False, description="Gotowość do wejścia (warunki wejścia D1/W1)")
    trade_qualified: bool = Field(False, description="Kwalifikacja transakcji (kierunek + konfiguracja + ryzyko)")
    data_sufficient: bool = Field(False, description="Czy dane wystarczające do oceny na wymaganych interwałach")
    notes: list[str] = Field(default_factory=list, description="Uwagi i obserwacje (np. kierunek bez triggera)")


# ---------------------------------------------------------------------------
# DecisionPolicy — jawna polityka decyzyjna dla konfliktów między interwałami
# ---------------------------------------------------------------------------


class DecisionPolicy(BaseModel):
    """Konfigurowalna polityka rozstrzygania konfliktów między interwałami.

    Nie narzuca ostatecznych reguł — można ją zastąpić własną implementacją
    w kolejnych krokach bez przebudowy silnika.
    """

    model_config = ConfigDict(frozen=True)

    name: str = Field("default", description="Nazwa polityki")
    require_trend_alignment: bool = Field(True, description="Wymagać zgodności kierunku strategii z trendem D1")
    require_entry_ready_for_signal: bool = Field(True, description="Wymagać gotowości do wejścia dla sygnału sygnałowego")
    allow_direction_without_trigger: bool = Field(True, description="Kierunek może istnieć bez triggera wejścia")
    conflict_resolution: str = Field("conservative", description="Tryb rozwiązywania konfliktów: conservative / aggressive")
    min_setup_quality: str = Field("MODERATE", description="Minimalna jakość konfiguracji dla kwalifikacji transakcji")


# ---------------------------------------------------------------------------
# IndicatorSpec / IndicatorCalculation — rama obliczeń wskaźników
# ---------------------------------------------------------------------------


class IndicatorSpec(BaseModel):
    """Deklaracja wymagań wskaźnika przez warstwę INDICATORS."""

    model_config = ConfigDict(frozen=True)

    name: str = Field(..., description="Nazwa wskaźnika (np. EMA20, MACD, BB20)")
    family: str = Field(..., description="Rodzina z IndicatorFamily")
    params: dict = Field(default_factory=dict, description="Parametry obliczeń")
    required_bars: int = Field(1, ge=1, description="Minimalna liczba świec potrzebna do obliczenia")
    required_timeframes: list[str] = Field(default_factory=list, description="Interwały, na których wskaźnik jest liczony")


class IndicatorCalculation(BaseModel):
    """Wynik obliczenia jednego wskaźnika w ramach pojedynczego przebiegu."""

    model_config = ConfigDict(frozen=True)

    name: str = Field(..., description="Nazwa wskaźnika")
    timeframe: str = Field(..., description="Interwał obliczeń")
    params: dict = Field(default_factory=dict, description="Użyte parametry")
    value: Optional[float] = Field(None, description="Wartość na ostatniej zamkniętej świecy")
    values: Optional[list[float | None] | dict[str, list[float | None]] | dict[str, float | None]] = Field(None, description="Pełna seria wartości (opcjonalnie; dla wskaźników wieloliniowych mapa nazw do serii lub pojedyncze wartości)")
    is_valid: bool = Field(False, description="Czy wynik poprawny (brak NaN)")
    insufficient_history: bool = Field(False, description="Czy brakowało historii do obliczenia")
    error: Optional[str] = Field(None, description="Błąd obliczeń")
    calculated_at: datetime = Field(default_factory=datetime.now, description="Czas obliczenia")


# ---------------------------------------------------------------------------
# StrategyWeight — waga strategii w agregacji (brak zakładania jednakowej wagi)
# ---------------------------------------------------------------------------


class StrategyWeight(BaseModel):
    model_config = ConfigDict(frozen=True)

    strategy_id: str = Field(..., description="Identyfikator strategii")
    weight: float = Field(1.0, gt=0, description="Waga strategii w agregacji (domyślnie 1.0)")


# ---------------------------------------------------------------------------
# StrategyAggregationResult — wynik agregacji strategii (wyjaśnialny, bez uśredniania)
# ---------------------------------------------------------------------------


class StrategyAggregationResult(BaseModel):
    """Wyjaśnialny wynik agregacji strategii dla jednego instrumentu.

    Nie ukrywa sprzecznych wyników uśrednianiem — konflikty są rejestrowane
    osobno, a każda strategia zachowuje swój wynik, wersję i przyczyny odrzucenia.
    """

    model_config = ConfigDict(frozen=True)

    symbol: str = Field(..., description="Symbol instrumentu")
    direction: str = Field(Direction.NONE, description="Kierunek agregowany (konsensus, nie średnia)")
    confidence: str = Field("NONE", description="NONE / LOW / MEDIUM / HIGH — jakość zbiorczych dowodów")
    execution_results: list[StrategyExecutionResult] = Field(default_factory=list, description="Wynik każdej strategii z osobna")
    conflicts: list[str] = Field(default_factory=list, description="Konflikty między strategiami (np. LONG vs SHORT)")
    rejection_reasons: list[str] = Field(default_factory=list, description="Przyczyny odrzucenia poszczególnych strategii")
    missing_data: list[str] = Field(default_factory=list, description="Braki danych zgłoszone przez strategie")
    ready_strategies: list[str] = Field(default_factory=list, description="Id strategii READY")
    watch_strategies: list[str] = Field(default_factory=list, description="Id strategii w obserwacji")
    best_strategy_id: Optional[str] = Field(None, description="Id najlepszej strategii (wyjaśnione, nie ukryte)")
    notes: list[str] = Field(default_factory=list, description="Uwagi agregacji")


# ---------------------------------------------------------------------------
# Nowe modele kontraktu danych — trzy lampki LONG/SHORT, poziomy SuperTrend
# ---------------------------------------------------------------------------


class LampData(BaseModel):
    """Pojedyncza lampka z pełnymi metadanymi."""

    model_config = ConfigDict(frozen=True)

    name: str = Field(..., description="Nazwa lampki: EMA 9 × EMA 107 / EMA 9 × EMA 200 / EMA 9 × SuperTrend")
    status: str = Field(..., description="GREEN / RED / GRAY")
    crossover_date: Optional[str] = Field(None, description="Data ostatniego przejścia fałszywego→prawdziwego (ISO)")
    bars_since_crossover: Optional[int] = Field(None, description="Liczba zamkniętych świec od przecięcia")
    crossover_price: Optional[float] = Field(None, description="Cena Close świecy przecięcia")
    order: Optional[int] = Field(None, description="Numer kolejności zapalenia wśród aktualnie zielonych lampek")


class DirectionLamps(BaseModel):
    """Lampki dla jednego kierunku (LONG lub SHORT)."""

    model_config = ConfigDict(frozen=True)

    stage: int = Field(..., description="Etap: liczba zielonych lampek (0-3)")
    lamps: list[LampData] = Field(default_factory=list, description="Dokładnie trzy lampki")


class SuperTrendData(BaseModel):
    """Wartość i kierunek SuperTrend."""

    model_config = ConfigDict(frozen=True)

    value: Optional[float] = Field(None, description="Wartość linii SuperTrend na ostatniej zamkniętej świecy")
    color: Optional[str] = Field(None, description="bullish / bearish")


class LevelData(BaseModel):
    """Poziom wejścia z płaskiej linii SuperTrend (active_level / breakout_level)."""

    model_config = ConfigDict(frozen=True)

    price: Optional[float] = Field(None, description="Cena poziomu")
    color: Optional[str] = Field(None, description="Kolor SuperTrend w momencie odcinka")
    start_date: Optional[str] = Field(None, description="Data początku odcinka (ISO)")
    end_date: Optional[str] = Field(None, description="Data końca odcinka (ISO)")
    bars: Optional[int] = Field(None, description="Liczba świec w odcinku")
    is_active: Optional[bool] = Field(None, description="Czy odcinek nadal trwa")
    distance_pct: Optional[float] = Field(None, description="Odległość od aktualnej ceny w procentach")
    distance_atr: Optional[float] = Field(None, description="Odległość od aktualnej ceny w wielokrotnościach ATR")
    status: Optional[str] = Field(None, description="CENA PRZY POZIOMIE / CZEKAJ NA COFNIĘCIE / BRAK POZIOMU")


class TimeframeData(BaseModel):
    """Dane dla jednego interwału (D1 / W1 / MN1)."""

    model_config = ConfigDict(frozen=True)

    data_status: str = Field(..., description="AKTUALNE / NIEAKTUALNE / NIEWIARYGODNE / ZA MAŁO HISTORII")
    status_reason: str = Field(..., description="Krótkie wyjaśnienie statusu po polsku")
    last_closed_bar: Optional[str] = Field(None, description="Data ostatniej zamkniętej świecy (ISO)")
    close: Optional[float] = Field(None, description="Cena Close ostatniej zamkniętej świecy")
    ema9: Optional[float] = Field(None, description="Wartość EMA 9")
    ema107: Optional[float] = Field(None, description="Wartość EMA 107")
    ema200: Optional[float] = Field(None, description="Wartość EMA 200")
    supertrend: SuperTrendData = Field(default_factory=SuperTrendData)
    long: DirectionLamps = Field(default_factory=DirectionLamps)
    short: DirectionLamps = Field(default_factory=DirectionLamps)
    active_level: Optional[LevelData] = Field(None, description="Poziom aktywny z bieżącego trendu")
    breakout_level: Optional[LevelData] = Field(None, description="Poziom wybicia z poprzedniego trendu")


class InstrumentData(BaseModel):
    """Dane jednego instrumentu w state.json."""

    model_config = ConfigDict(frozen=True)

    symbol: str = Field(..., description="Symbol instrumentu (np. us500)")
    name: str = Field(..., description="Nazwa wyświetlana (np. US500 CFD)")
    provider_symbol: str = Field(..., description="Symbol Yahoo Finance (np. ^GSPC)")
    price: Optional[float] = Field(None, description="Cena bieżąca (osobne notowanie, nie wpływa na wskaźniki)")
    price_time: Optional[str] = Field(None, description="Cena czasu aktualizacji ceny (ISO)")
    timeframes: dict[str, TimeframeData] = Field(..., description="Dokładnie trzy klucze: D1, W1, MN1")


class PublicationData(BaseModel):
    """Cały opublikowany stan — state.json."""

    model_config = ConfigDict(frozen=True)

    run_id: str = Field(..., description="Identyfikator przebiegu pipeline")
    generated_at: str = Field(..., description="Czas wygenerowania (ISO)")
    instruments: list[InstrumentData] = Field(default_factory=list, description="Wszystkie instrumenty z danymi")