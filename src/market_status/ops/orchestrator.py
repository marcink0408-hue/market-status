"""Centralny orchestrator cyklu analitycznego (KROK 7, punkt 2).

Koordynuje pełny przebieg:
1. rozpoczęcie przebiegu (run_id, start UTC, blokada współbieżności);
2. pobranie danych dla obsługiwanych instrumentów i interwałów;
3. ocenę świeżości i jakości danych;
4. wykonanie MarketEngine;
5. aktualizację SIGNALS (SignalManager);
6. obsługę wygasania sygnałów;
7. wygenerowanie raportu (EngineRunReport);
8. przygotowanie danych do publikacji (PublicationContract);
9. zapis stanu przebiegu (RunHistoryStore).

Wykorzystuje istniejący MarketEngine — nie reimplementuje jego logiki.
Awaria jednego instrumentu nie blokuje analizy pozostałych.
"""

from __future__ import annotations

import os
from datetime import datetime, timezone, timedelta
from typing import Optional, List, Dict, Any, Tuple

from ..contracts import (
    Candle,
    DataQuality,
    DataStatus,
    EngineRunReport,
    EngineStatus,
    MarketAnalysis,
    Timeframe,
    DataProviderError,
    LampData,
    DirectionLamps,
    SuperTrendData,
    LevelData,
)
from ..data.provider import DataProvider, FetchResult, YahooFinanceProvider
from ..data.validation import validate_candles
from ..data.quality import assess_quality
from ..data.registry import DEFAULT_REGISTRY, InstrumentRegistry
from ..indicators.calculations import add_all_indicators
from ..indicators.framework import IndicatorEngine, default_indicator_engine
from ..indicators.setup_stages import (
    compute_lamps,
    Stage,
    stage_label_pl,
    LampName,
    Direction as LampDirection,
    LampStatus as LampStatusConst,
)
from ..engine.market_engine import MarketEngine
from ..signals.manager import SignalManager
from .config import OpsConfig
from .freshness import (
    FreshnessEvaluator,
    FreshnessLevel,
    MAX_AGE_DAYS_BY_TIMEFRAME,
    MIN_BARS_BY_TIMEFRAME,
)
from .run_manager import (
    RunConcurrencyError,
    RunLock,
    RunRecord,
    RunHistoryStore,
    RUN_STATUS_STARTED,
    RUN_STATUS_FULL_SUCCESS,
    RUN_STATUS_PARTIAL_SUCCESS,
    RUN_STATUS_NO_CURRENT_DATA,
    RUN_STATUS_PROVIDER_ERROR,
    RUN_STATUS_ENGINE_ERROR,
    RUN_STATUS_SAVE_ERROR,
    RUN_STATUS_PUBLISH_ERROR,
    RUN_STATUS_FAILED,
    STAGE_STARTED,
    STAGE_OK,
    STAGE_FAILED,
    STAGE_SKIPPED,
)
from .monitoring import AlertManager, AlertType, AlertLevel
from .publish import PublicationContract, InstrumentPublication, SafePublisher

# Błędy dostawcy uznane za przejściowe — uzasadnione jest ponowienie próby.
TRANSIENT_PROVIDER_CODES = {"RATE_LIMIT", "TIMEOUT", "CONNECTION", "INCOMPLETE_RESPONSE"}


class OrchestratorResult:
    """Wynik pełnego przebiegu orchestratora."""

    def __init__(
        self,
        run_id: str,
        status: str,
        started_at: str,
        finished_at: Optional[str],
        report: Optional[EngineRunReport],
        contract: Optional[PublicationContract],
        publication_result: Optional[Any],
        run_record: Optional[RunRecord],
        alerts: List[dict],
        errors: List[str],
    ):
        self.run_id = run_id
        self.status = status
        self.started_at = started_at
        self.finished_at = finished_at
        self.report = report
        self.contract = contract
        self.publication_result = publication_result
        self.run_record = run_record
        self.alerts = alerts
        self.errors = errors

    def to_dict(self) -> dict:
        return {
            "run_id": self.run_id,
            "status": self.status,
            "started_at": self.started_at,
            "finished_at": self.finished_at,
            "report": self.report.model_dump(mode="json") if self.report else None,
            "contract": self.contract.model_dump(mode="json") if self.contract else None,
            "publication_result": {
                "ok": self.publication_result.ok,
                "path": self.publication_result.path,
                "errors": self.publication_result.errors,
                "published_at": self.publication_result.published_at,
                "run_id": self.publication_result.run_id,
                "previous_state_preserved": self.publication_result.previous_state_preserved,
            } if self.publication_result else None,
            "run_record": self.run_record.to_dict() if self.run_record else None,
            "alerts": self.alerts,
            "errors": self.errors,
        }


def _now_utc_naive() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _iso(ts: Optional[datetime]) -> Optional[str]:
    return ts.isoformat() if ts is not None else None


class RunOrchestrator:
    """Centralny orchestrator cyklu analitycznego."""

    def __init__(
        self,
        config: Optional[OpsConfig] = None,
        provider: Optional[DataProvider] = None,
        engine: Optional[MarketEngine] = None,
        signal_manager: Optional[SignalManager] = None,
        alert_manager: Optional[AlertManager] = None,
        publisher: Optional[SafePublisher] = None,
        history_store: Optional[RunHistoryStore] = None,
    ):
        self.config = config or OpsConfig()
        self.config.ensure_directories()
        self.provider = provider or YahooFinanceProvider()
        self.engine = engine
        self.signal_manager = signal_manager
        self.alert_manager = alert_manager or AlertManager()
        self.publisher = publisher or SafePublisher(output_dir=self.config.output_dir)
        self.history_store = history_store or RunHistoryStore(
            runs_dir=self.config.runs_dir,
            retention=self.config.run_history_retention,
        )
        self._run_lock = RunLock(runs_dir=self.config.runs_dir)
        self._pid = os.getpid()

    # ------------------------------------------------------------------ #
    # Pomocnicze: czas i błędy przejściowe dostawcy
    # ------------------------------------------------------------------ #

    @staticmethod
    def _is_transient_error(result: FetchResult) -> bool:
        """Błąd przejściowy dostawcy — ponowienie próby jest uzasadnione."""
        if result.error_code and result.error_code.upper() in TRANSIENT_PROVIDER_CODES:
            return True
        text = (result.error or "").upper()
        return any(token in text for token in ("TIMEOUT", "RATE LIMIT", "CONNECTION"))

    def _fetch_with_retry(
        self,
        instrument_id: str,
        timeframe: str,
        run_id: str,
    ) -> FetchResult:
        """Pobiera dane z retry tylko dla błędów przejściowych.

        Błędy trwałe (INSTRUMENT_NOT_FOUND, NO_HISTORY, PARSE_ERROR) nie są
        ponawiane bezwarunkowo.
        """
        last_result: Optional[FetchResult] = None
        for attempt in range(1, self.config.max_retries + 1):
            if self.provider is None:
                last_result = FetchResult(
                    candles=[],
                    provider="none",
                    fetched_at=_now_utc_naive(),
                    error="Brak skonfigurowanego dostawcy danych",
                    error_code="CONFIG_ERROR",
                )
                break
            try:
                result = self.provider.fetch_candles(
                    instrument_id=instrument_id,
                    timeframe=timeframe,
                )
            except DataProviderError as exc:
                last_result = FetchResult(
                    candles=[],
                    provider=getattr(self.provider, "provider_name", "unknown"),
                    fetched_at=_now_utc_naive(),
                    error=str(exc),
                    error_code=exc.code or "UNKNOWN",
                )
            except Exception as exc:  # noqa: BLE001 — niech błąd jednego dostawcy nie zabije cyklu
                last_result = FetchResult(
                    candles=[],
                    provider=getattr(self.provider, "provider_name", "unknown"),
                    fetched_at=_now_utc_naive(),
                    error=f"Wyjątek dostawcy: {exc}",
                    error_code="UNKNOWN",
                )
            else:
                last_result = result

            if last_result is None or not last_result.error:
                return last_result or FetchResult(
                    candles=[], provider="unknown", fetched_at=_now_utc_naive()
                )

            # Błąd — sprawdź czy warto powtórzyć.
            if not self._is_transient_error(last_result) or attempt >= self.config.max_retries:
                self.alert_manager.raise_alert(
                    AlertType.PROVIDER_ERROR,
                    f"{instrument_id} [{timeframe}]: {last_result.error} "
                    f"(próba {attempt}/{self.config.max_retries})",
                    instrument=instrument_id,
                    stage="fetch_data",
                    run_id=run_id,
                    dedup_key=f"PROVIDER_ERROR:{instrument_id}:{timeframe}",
                )
                return last_result

            # Błąd przejściowy — backoff i ponowna próba.
            import time as _time

            _time.sleep(min(self.config.retry_backoff_seconds * attempt, 30))

        return last_result or FetchResult(
            candles=[],
            provider="unknown",
            fetched_at=_now_utc_naive(),
            error="Brak wyniku z dostawcy",
            error_code="UNKNOWN",
        )

    # ------------------------------------------------------------------ #
    # Główne wejście: pełny cykl analityczny (1/3 — start, dane)
    # ------------------------------------------------------------------ #

    def run(
        self,
        symbols: Optional[List[str]] = None,
        timeframes: Optional[List[str]] = None,
        force: bool = False,
    ) -> OrchestratorResult:
        """Wykonuje pełny cykl analityczny i zwraca OrchestratorResult.

        Awaria jednego instrumentu nie przerywa przetwarzania pozostałych.
        """
        started_at = _now_utc_naive()
        run_id = self.config.run_id or f"run_{started_at.strftime('%Y%m%d_%H%M%S')}"
        errors: List[str] = []
        warnings: List[str] = []
        stage_statuses: Dict[str, str] = {}
        instrument_results: Dict[str, Dict[str, Any]] = {}
        freshness_summary: Dict[str, Any] = {}
        publication_result: Optional[Any] = None
        contract: Optional[PublicationContract] = None
        report: Optional[EngineRunReport] = None

        # --- Krok 1: rozpoczęcie przebiegu + blokada współbieżności -----
        stage_statuses["start"] = STAGE_STARTED
        try:
            self._run_lock.acquire(run_id=run_id, pid=self._pid, started_at=_iso(started_at))
        except RunConcurrencyError as exc:
            errors.append(str(exc))
            self.alert_manager.raise_alert(
                AlertType.RUN_FAILED,
                str(exc),
                level=AlertLevel.ERROR,
                run_id=run_id,
                stage="start",
                dedup_key="RUN_CONCURRENCY",
                force=True,
            )
            return OrchestratorResult(
                run_id=run_id,
                status=RUN_STATUS_FAILED,
                started_at=_iso(started_at),
                finished_at=_iso(_now_utc_naive()),
                report=None,
                contract=None,
                publication_result=None,
                run_record=None,
                alerts=self.alert_manager.active_alerts(),
                errors=errors,
            )

        finished_at: Optional[datetime] = None
        run_record = RunRecord(
            run_id=run_id,
            started_at=_iso(started_at),
            engine_version=MarketEngine.VERSION,
            config_report=self.config.configuration_report(),
        )
        self.history_store.save(run_record, overwrite_if_unfinished=True)

        try:
            # Okno harmonogramu — diagnostyka, nie blokuje wykonania
            # (GA może nie uruchomić się dokładnie o wskazanej godzinie).
            if not force and (self.config.expected_run_hour_utc is not None
                              or self.config.expected_run_days_utc):
                in_window = self._in_expected_window(started_at)
                if not in_window:
                    self.alert_manager.raise_alert(
                        AlertType.MISSED_RUN,
                        f"Przebieg poza oczekiwanym oknem harmonogramu "
                        f"(godzina UTC={started_at.hour}, dzień={started_at.strftime('%A')})",
                        run_id=run_id,
                        stage="start",
                        level=AlertLevel.WARNING,
                        dedup_key="MISSED_RUN",
                    )
                    warnings.append("Przebieg rozpoczęty poza oczekiwanym oknem harmonogramu")

            if not hasattr(self, "freshness_evaluator"):
                self.freshness_evaluator = FreshnessEvaluator(self.config)

            # --- Krok 2-3: pobranie danych + ocena świeżości/jakości -------
            stage_statuses["fetch_data"] = STAGE_STARTED
            symbols = symbols or self._registry().list_symbols()
            timeframes = timeframes or ["D1"]

            registry = self._registry()
            any_current = False

            for symbol in symbols:
                instrument = registry.get(symbol)
                if instrument is None:
                    instrument_results[symbol] = {
                        "status": "DATA_ERROR",
                        "error": f"Nieznany instrument w rejestrze: {symbol}",
                        "freshness": {},
                    }
                    errors.append(f"{symbol}: nieznany instrument w rejestrze")
                    stage_statuses["fetch_data"] = STAGE_FAILED
                    continue

                inst_result: Dict[str, Any] = {
                    "symbol": symbol,
                    "xtb_symbol": instrument.xtb_symbol,
                    "group": instrument.group,
                    "market_tz": instrument.market_tz,
                    "intervals": list(instrument.intervals or timeframes),
                    "freshness": {},
                    "closes": {},
                    "timestamps": {},
                    "data_errors": [],
                    "data_warnings": [],
                    "status": "OK",
                }

                for tf in (instrument.intervals or timeframes):
                    result = self._fetch_with_retry(
                        instrument_id=instrument.instrument_id,
                        timeframe=tf,
                        run_id=run_id,
                    )
                    candles = result.candles or []

                    # Zapisz ceny zamknięcia i sygnatury czasowe per interwał
                    # — potrzebne do obliczenia lampek i cen w kontrakcie.
                    inst_result["closes"][tf] = [c.close for c in candles]
                    inst_result["timestamps"][tf] = [
                        c.timestamp.isoformat() if c.timestamp else None
                        for c in candles
                    ]

                    min_bars = int(MIN_BARS_BY_TIMEFRAME.get(tf, 250))
                    max_age_days = int(MAX_AGE_DAYS_BY_TIMEFRAME.get(tf, 4))

                    validation = validate_candles(
                        candles,
                        instrument_id=symbol,
                        timeframe=tf,
                        min_bars=min_bars,
                        max_data_age_days=max_age_days,
                        market_tz=instrument.market_tz,
                        reference_now=_now_utc_naive(),
                    )

                    import pandas as pd

                    df = self._candles_to_dataframe(candles)
                    quality = assess_quality(
                        df, symbol, tf, min_bars=min_bars,
                        max_data_age_days=max_age_days,
                    )

                    # Liczba świec poprawnych (wszystkie OHLC présents, skończone,
                    # dodatnie, zachowujące relacje OHLC) — podawana w kontrakcie.
                    valid_count = sum(
                        1
                        for c in candles
                        if all(
                            v is not None and v == v and v > 0
                            for v in (c.open, c.high, c.low, c.close)
                        )
                        and c.high >= max(c.open, c.close)
                        and c.low <= min(c.open, c.close)
                        and c.high >= c.low
                    )

                    first_bar = (
                        candles[0].timestamp.isoformat() if candles else None
                    )
                    last_bar = (
                        candles[-1].timestamp.isoformat() if candles else None
                    )

                    freshness = self.freshness_evaluator.evaluate(
                        symbol=symbol,
                        timeframe=tf,
                        candles=candles,
                        instrument_market_tz=instrument.market_tz,
                        quality=quality,
                        validation_errors=list(validation.errors),
                        validation_warnings=list(validation.warnings),
                        reference_now=_now_utc_naive(),
                        source=result.provider,
                    )

                    # Przyczyna odrzucenia danych — konkretny komunikat lub None.
                    rejection_reason: Optional[str] = None
                    if result.error and not candles:
                        rejection_reason = result.error
                    elif validation.errors:
                        rejection_reason = "; ".join(validation.errors[:3])
                    elif freshness.issues:
                        rejection_reason = "; ".join(freshness.issues[:3])

                    # Wskaźniki (EMA 9/107/200, SuperTrend ATR 17) da się obliczyć
                    # wyłącznie przy wystarczającej i wiarygodnej historii.
                    indicators_calculated = bool(
                        freshness.is_complete and freshness.is_reliable
                    )

                    inst_result["freshness"][tf] = {
                        "level": freshness.level,
                        "is_fresh": freshness.is_fresh,
                        "is_reliable": freshness.is_reliable,
                        "is_complete": freshness.is_complete,
                        "bars_count": freshness.bars_count,
                        "valid_count": valid_count,
                        "required_bars": freshness.min_bars_required,
                        "first_bar_time": first_bar,
                        "last_bar_time": _iso(freshness.last_bar_time),
                        "age_days": freshness.age_days,
                        "max_age_days": freshness.max_age_days,
                        "provider_symbol": instrument.provider_symbol if instrument else symbol,
                        "provider": freshness.source,
                        "fetch_failed": bool(result.error and not candles),
                        "rejection_reason": rejection_reason,
                        "indicators_calculated": indicators_calculated,
                        "issues": freshness.issues,
                    }
                    freshness_summary[f"{symbol}:{tf}"] = freshness.level

                    if freshness.level in (FreshnessLevel.CURRENT, FreshnessLevel.DELAYED_OK):
                        any_current = True
                    if freshness.level in (FreshnessLevel.STALE, FreshnessLevel.UNRELIABLE):
                        inst_result["data_errors"].extend(freshness.issues)
                    if freshness.level == FreshnessLevel.INCOMPLETE:
                        inst_result["data_warnings"].extend(freshness.issues)

                    if result.error:
                        inst_result["data_errors"].append(result.error)
                        errors.append(f"{symbol} [{tf}]: {result.error}")

                d1 = inst_result["freshness"].get("D1", {})
                d1_level = d1.get("level")
                d1_fetch_failed = bool(d1.get("fetch_failed"))
                if d1_fetch_failed:
                    # D1 jest warunkiem koniecznym analizy — brak pobrania
                    # danych D1 oznacza BRAK DANYCH dla instrumentu.
                    inst_result["status"] = "DATA_ERROR"
                    inst_result["data_errors"].append(
                        "D1 BRAK DANYCH — " + (d1.get("rejection_reason") or "pobranie nie powiodło się")
                    )
                    stage_statuses["fetch_data"] = STAGE_FAILED
                elif d1_level == FreshnessLevel.STALE:
                    inst_result["status"] = "DATA_ERROR"
                    inst_result["data_errors"].append("D1 dane nieaktualne (STALE)")
                    stage_statuses["fetch_data"] = STAGE_FAILED
                elif d1_level == FreshnessLevel.INCOMPLETE:
                    inst_result["status"] = "DATA_ERROR"
                    inst_result["data_errors"].append("D1 dane niekompletne (INCOMPLETE)")
                    stage_statuses["fetch_data"] = STAGE_FAILED
                elif d1_level == FreshnessLevel.UNRELIABLE:
                    # Dane niewiarygodne (np. istotne naruszenia OHLC) — nie
                    # blokują całego instrumentu, ale sygnalizują brak READY.
                    inst_result["status"] = "DATA_UNRELIABLE"
                    inst_result["data_warnings"].append(
                        "D1 dane oznaczone jako niewiarygodne — wykres dostępny z ostrzeżeniem, brak sygnału READY"
                    )
                instrument_results[symbol] = inst_result

            stage_statuses["fetch_data"] = STAGE_OK

            # --- Krok 4: wykonanie MarketEngine (nie reimplementujemy logiki) -
            stage_statuses["engine"] = STAGE_STARTED
            engine = self.engine or MarketEngine(provider=self.provider)
            self.engine = engine
            report = engine.analyze_all(symbols=symbols)
            stage_statuses["engine"] = STAGE_OK

            # --- Krok 5-6: sygnały i wygasanie (SignalManager). Engine
            # wywołuje process_strategy_result i expire_signals w analyze_all;
            # orchestrator pobiera aktualny stan i wymusza wygasnięcie. -------
            stage_statuses["signals"] = STAGE_STARTED
            sm = self.signal_manager or SignalManager()
            self.signal_manager = sm
            now_utc = _now_utc_naive()
            try:
                expiry_result = sm.expire_signals(as_of=now_utc)
                if expiry_result.errors:
                    errors.extend([f"[signals expiry] {e}" for e in expiry_result.errors])
            except Exception as exc:  # noqa: BLE001
                errors.append(f"[signals expiry] {exc}")
            active_signals = sm.get_active_signals(as_of=now_utc)
            signal_diag = sm.diagnostics()
            stage_statuses["signals"] = STAGE_OK

            if not any_current:
                self.alert_manager.raise_alert(
                    AlertType.NO_FRESH_DATA,
                    "Brak aktualnych (CURRENT/DELAYED_OK) danych dla żadnego instrumentu",
                    run_id=run_id,
                    stage="fetch_data",
                    level=AlertLevel.WARNING,
                    dedup_key="NO_FRESH_DATA",
                )

            # --- Krok 7: raport przebiegu (EngineRunReport z engine) ---------
            stage_statuses["report"] = STAGE_OK

            # --- Krok 8: przygotowanie danych do publikacji ------------------
            stage_statuses["publish_prepare"] = STAGE_STARTED
            # Poprzedni opublikowany stan jest potrzebny już przy budowie
            # kontraktu (czas ostatniej poprawnej analizy) i przy publikacji.
            previous_state = self.publisher.last_good_state()
            contract = self._build_contract(
                run_id=run_id,
                report=report,
                instrument_results=instrument_results,
                freshness_summary=freshness_summary,
                active_signals=active_signals,
                signal_diag=signal_diag,
                warnings=warnings,
                previous_state=previous_state,
                any_current=any_current,
            )
            contract_errors = self.publisher.validate_contract(contract)
            if contract_errors:
                warnings.extend(contract_errors)
                self.alert_manager.raise_alert(
                    AlertType.CONTRACT_MISMATCH,
                    "; ".join(contract_errors),
                    run_id=run_id,
                    stage="publish_prepare",
                    level=AlertLevel.WARNING,
                    dedup_key="CONTRACT_MISMATCH",
                )
            stage_statuses["publish_prepare"] = STAGE_OK

            # --- Krok 9: bezpieczna publikacja -------------------------------
            stage_statuses["publish"] = STAGE_STARTED
            publication_result = self.publisher.publish(contract, previous_state=previous_state)
            stage_statuses["publish"] = STAGE_OK if publication_result.ok else STAGE_FAILED

            if not publication_result.ok:
                errors.extend(publication_result.errors)
                self.alert_manager.raise_alert(
                    AlertType.PUBLISH_ERROR,
                    "; ".join(publication_result.errors),
                    run_id=run_id,
                    stage="publish",
                    level=AlertLevel.ERROR,
                    dedup_key="PUBLISH_ERROR",
                    published_ok=False,
                )
            elif publication_result.errors:
                warnings.extend(publication_result.errors)

            # --- Krok 10: zapis stanu przebiegu ------------------------------
            stage_statuses["save"] = STAGE_STARTED
            finished_at = _now_utc_naive()
            run_status = self._determine_run_status(
                report=report,
                publication_result=publication_result,
                instrument_results=instrument_results,
                any_current=any_current,
            )
            run_record.finished_at = _iso(finished_at)
            run_record.status = run_status
            run_record.instruments = {
                sym: {k: v for k, v in res.items() if k != "freshness"}
                for sym, res in instrument_results.items()
            }
            run_record.stage_statuses = stage_statuses
            run_record.data_quality = freshness_summary
            run_record.candidates_count = len(contract.candidates) if contract else 0
            run_record.active_signals_count = len(active_signals)
            run_record.errors = list(errors)
            run_record.warnings = list(warnings)
            run_record.publish_status = (
                "OK" if publication_result and publication_result.ok else "FAILED"
            )
            run_record.published_at = publication_result.published_at if publication_result else None

            try:
                self.history_store.save(run_record)
            except Exception as exc:  # noqa: BLE001
                errors.append(f"Błąd zapisu historii przebiegu: {exc}")
                self.alert_manager.raise_alert(
                    AlertType.SAVE_ERROR,
                    f"Błąd zapisu historii przebiegu: {exc}",
                    run_id=run_id,
                    stage="save",
                    level=AlertLevel.ERROR,
                    dedup_key="SAVE_ERROR",
                )
                run_status = RUN_STATUS_SAVE_ERROR

            stage_statuses["save"] = STAGE_OK

        except Exception as exc:  # noqa: BLE001 — bezpiecznik całego cyklu
            finished_at = _now_utc_naive()
            errors.append(f"Krytyczny błąd orchestratora: {exc}")
            self.alert_manager.raise_alert(
                AlertType.RUN_FAILED,
                f"Krytyczny błąd orchestratora: {exc}",
                level=AlertLevel.CRITICAL,
                run_id=run_id,
                dedup_key="ORCHESTRATOR_CRITICAL",
                force=True,
            )
            run_record.finished_at = _iso(finished_at)
            run_record.status = RUN_STATUS_FAILED
            run_record.errors = list(errors)
            try:
                self.history_store.save(run_record, overwrite_if_unfinished=True)
            except Exception:
                pass
            return OrchestratorResult(
                run_id=run_id,
                status=RUN_STATUS_FAILED,
                started_at=_iso(started_at),
                finished_at=_iso(finished_at),
                report=report,
                contract=contract,
                publication_result=publication_result,
                run_record=run_record,
                alerts=self.alert_manager.active_alerts(),
                errors=errors,
            )
        finally:
            self._run_lock.release()

        return OrchestratorResult(
            run_id=run_id,
            status=run_status,
            started_at=_iso(started_at),
            finished_at=_iso(finished_at) if finished_at else None,
            report=report,
            contract=contract,
            publication_result=publication_result,
            run_record=run_record,
            alerts=self.alert_manager.active_alerts(),
            errors=errors,
        )

    # ------------------------------------------------------------------ #
    # Metody pomocnicze
    # ------------------------------------------------------------------ #

    def _in_expected_window(self, started_at: datetime) -> bool:
        """Czy przebieg rozpoczął się w oczekiwanym oknie harmonogramu.

        Diagnostyka tylko — GA może nie uruchomić się dokładnie o wskazanej
        godzinie, więc brak okna nie blokuje wykonania.
        """
        if self.config.expected_run_hour_utc is not None:
            if started_at.hour != self.config.expected_run_hour_utc:
                return False
        if self.config.expected_run_days_utc:
            day_name = started_at.strftime("%A")
            day_map = {
                "Monday": "1", "Tuesday": "2", "Wednesday": "3",
                "Thursday": "4", "Friday": "5", "Saturday": "6", "Sunday": "0",
            }
            day_num = day_map.get(day_name, day_name)
            if day_num not in self.config.expected_run_days_utc:
                return False
        return True

    def _registry(self) -> InstrumentRegistry:
        return self.engine.instrument_registry if self.engine and self.engine.instrument_registry else DEFAULT_REGISTRY

    def _candles_to_dataframe(self, candles: List[Candle]):
        import pandas as pd

        if not candles:
            return pd.DataFrame(columns=["open", "high", "low", "close", "volume"])
        rows = [
            {
                "timestamp": c.timestamp,
                "open": c.open,
                "high": c.high,
                "low": c.low,
                "close": c.close,
                "volume": c.volume,
            }
            for c in candles
        ]
        df = pd.DataFrame(rows)
        df = df.sort_values("timestamp")
        df = df.set_index("timestamp")
        if isinstance(df.index, pd.DatetimeIndex) and df.index.tz is not None:
            df.index = df.index.tz_convert("UTC").tz_localize(None)
        return df

    # ------------------------------------------------------------------ #
    # Agregacja statusu danych — nowy kontrakt danych (state.json)
    # ------------------------------------------------------------------ #

    _DATA_STATUS_PRIORITY: Dict[str, int] = {
        DataStatus.AKTUALNE: 0,
        DataStatus.NIEAKTUALNE: 1,
        DataStatus.ZA_MALO_HISTORII: 2,
        DataStatus.NIEWIARYGODNE: 3,
    }

    @staticmethod
    def _map_freshness_to_data_status(level: Optional[str]) -> Tuple[str, str]:
        """Mapuje poziom FreshnessEvaluator na status w kontrakcie danych.

        Zwraca krotkę (data_status, status_reason) z polskim uzasadnieniem.
        Brakujące lub nieznane dane nigdy nie są zamieniane na aktualne,
        a niewiarygodne nie są zamieniane na wiarygodne.
        """
        if level in (FreshnessLevel.CURRENT, FreshnessLevel.DELAYED_OK):
            return DataStatus.AKTUALNE, "Dane aktualne i wiarygodne"
        if level == FreshnessLevel.STALE:
            return DataStatus.NIEAKTUALNE, "Dane nieaktualne"
        if level == FreshnessLevel.INCOMPLETE:
            return DataStatus.ZA_MALO_HISTORII, "Za mało historii"
        if level == FreshnessLevel.UNRELIABLE:
            return DataStatus.NIEWIARYGODNE, "Dane niewiarygodne"
        return DataStatus.BRAK_DANYCH, "Brak danych"

    def _aggregate_data_status(self, freshness_summary: Dict[str, str]) -> str:
        """Agreguje status danych wszystkich instrumentów i interwałów (D1, W1, MN1).

        Zasada „najgorszy wynik decyduje”: dane niewiarygodne dowolnego
        instrumentu/interwału nadają całemu przebiegowi status NIEWIARYGODNE,
        potem ZA MAŁO HISTORII, potem NIEAKTUALNE. AKTUALNE tylko gdy wszystkie
        dane są aktualne (lub dopuszczalnie opóźnione). Brak jakichkolwiek danych
        → NIEAKTUALNE.
        """
        aggregated = DataStatus.AKTUALNE
        for level in freshness_summary.values():
            status, _ = self._map_freshness_to_data_status(level)
            if self._DATA_STATUS_PRIORITY[status] > self._DATA_STATUS_PRIORITY[aggregated]:
                aggregated = status
        if not freshness_summary:
            return DataStatus.NIEAKTUALNE
        return aggregated

    @staticmethod
    def _run_status_from_report(
        report: EngineRunReport,
        instrument_results: Dict[str, Dict[str, Any]],
        any_current: bool,
    ) -> str:
        """Wyznacza status przebiegu na podstawie raportu silnika i wyników per instrument.

        FULL_SUCCESS — wszystkie instrumenty przetworzone poprawnie i są
        aktualne dane; PARTIAL_SUCCESS — część instrumentów z błędami danych
        lub danych niewiarygodnych; NO_CURRENT_DATA — brak aktualnych danych
        dla żadnego instrumentu.
        """
        total = len(instrument_results)
        if total == 0 or not any_current:
            return RUN_STATUS_NO_CURRENT_DATA

        data_errors = sum(
            1 for res in instrument_results.values()
            if res.get("status") == "DATA_ERROR"
        )
        data_unreliable = sum(
            1 for res in instrument_results.values()
            if res.get("status") == "DATA_UNRELIABLE"
        )

        if data_errors == total:
            return RUN_STATUS_NO_CURRENT_DATA
        if data_errors > 0 or data_unreliable > 0:
            return RUN_STATUS_PARTIAL_SUCCESS
        if report.engine_status in (EngineStatus.PARTIAL, EngineStatus.FAILED):
            return RUN_STATUS_PARTIAL_SUCCESS
        return RUN_STATUS_FULL_SUCCESS

    def _build_contract(
        self,
        run_id: str,
        report: EngineRunReport,
        instrument_results: Dict[str, Dict[str, Any]],
        freshness_summary: Dict[str, str],
        active_signals: List[Any],
        signal_diag: Dict[str, Any],
        warnings: List[str],
        previous_state: Optional[dict] = None,
        any_current: bool = False,
    ) -> PublicationContract:
        """Buduje jeden spójny kontrakt publikacji z wyników przebiegu.

        Nie ujawnia sekretów ani niepotrzebnych szczegółów diagnostycznych.
        Pusta kolekcja lub jawne null zastępują brakujące wartości.
        Sygnał i status READY są ustawiane wyłącznie dla instrumentów, cuyas
        dane przeszły walidację wiarygodności (brak błędów krytycznych,
        kompletność i świeżość D1). Instrument z gotowym setupem, ale danymi
        niewiarygodnymi lub nieaktualnymi, otrzymuje status DATA_UNRELIABLE i
        nie ma publikowanego sygnału — nigdy READY bez potwierdzonej wiarygodności.
        """
        now_utc = _now_utc_naive()

        analyses_by_symbol = {a.symbol: a for a in (report.analyses or [])}
        data_status = self._aggregate_data_status(freshness_summary)

        # Czas ostatniej poprawnej analizy — z poprzednio opublikowanego
        # stanu; publikacja respektuje bezpiecznie opublikowany stan.
        last_good_analysis_at: Optional[str] = None
        if previous_state:
            last_good_analysis_at = previous_state.get("generated_at")

        from ..data.registry import INSTRUMENT_ORDER
        registry = self._registry()
        instruments = []

        # Najświeższa data ostatniej świecy wśród wszystkich instrumentów —
        # publikowana na poziomie top-level kontraktu.
        all_last_bars: List[str] = []

        for symbol in INSTRUMENT_ORDER:
            inst = registry.get(symbol)
            inst_res = instrument_results.get(symbol, {})
            analysis = analyses_by_symbol.get(symbol)
            fresh = inst_res.get("freshness", {})
            closes_by_tf = inst_res.get("closes", {})
            timestamps_by_tf = inst_res.get("timestamps", {})
            display_name = inst.display_name if inst else symbol
            provider_symbol = inst.provider_symbol if inst else symbol
            tf_data = {}
            for tf in ["D1", "W1", "MN1"]:
                f = fresh.get(tf, {})
                level = f.get("level")
                fetch_failed = bool(f.get("fetch_failed"))
                if fetch_failed:
                    data_status_tf = DataStatus.BRAK_DANYCH
                    reason = f.get("rejection_reason") or "Brak danych — pobranie nie powiodło się"
                else:
                    data_status_tf, reason = self._map_freshness_to_data_status(level)
                tf_last_bar = f.get("last_bar_time")
                if tf_last_bar:
                    all_last_bars.append(tf_last_bar)

                tf_close: Optional[float] = None
                tf_closes = closes_by_tf.get(tf, [])
                if tf_closes:
                    tf_close = tf_closes[-1]

                tf_ema9 = tf_ema107 = tf_ema200 = None
                tf_st_value = tf_st_color = None
                if tf == "D1" and analysis:
                    if analysis.ema9_values and len(analysis.ema9_values) > 0:
                        tf_ema9 = analysis.ema9_values[-1]
                    if analysis.ema107_values and len(analysis.ema107_values) > 0:
                        tf_ema107 = analysis.ema107_values[-1]
                    if analysis.ema200_values and len(analysis.ema200_values) > 0:
                        tf_ema200 = analysis.ema200_values[-1]
                    if analysis.supertrend_values and len(analysis.supertrend_values) > 0:
                        tf_st_value = analysis.supertrend_values[-1]
                    if analysis.supertrend_directions and len(analysis.supertrend_directions) > 0:
                        sd = analysis.supertrend_directions[-1]
                        tf_st_color = "bullish" if sd == 1 else ("bearish" if sd == -1 else None)
                long_lamps: List[dict] = []
                short_lamps: List[dict] = []
                long_stage = 0
                short_stage = 0

                if tf == "D1" and analysis and analysis.ema9_values and analysis.ema107_values:
                    closes = closes_by_tf.get("D1", [])
                    ema9_values = analysis.ema9_values or []
                    ema107_values = analysis.ema107_values or []
                    ema200_values = analysis.ema200_values or []
                    st_values = analysis.supertrend_values or []
                    st_directions = analysis.supertrend_directions or []
                    bar_count = len(ema9_values)

                    n = min(len(closes), len(ema9_values), len(ema107_values),
                            len(ema200_values), len(st_values), len(st_directions))
                    closes_n = closes[:n] if closes else [None] * n
                    ema9_n = ema9_values[:n]
                    ema107_n = ema107_values[:n]
                    ema200_n = ema200_values[:n]
                    st_n = st_values[:n]
                    st_dir_n = st_directions[:n]

                    setup_result = compute_lamps(
                        closes=closes_n,
                        ema9_values=ema9_n,
                        ema107_values=ema107_n,
                        ema200_values=ema200_n,
                        st_values=st_n,
                        st_directions=st_dir_n,
                        bar_count=bar_count,
                    )

                    long_lamps_list = []
                    for lamp in setup_result.long.lamps:
                        long_lamps_list.append({
                            "name": lamp.name,
                            "status": lamp.status,
                            "crossover_date": lamp.crossover_date,
                            "bars_since_crossover": lamp.bars_since_crossover,
                            "crossover_price": lamp.crossover_price,
                            "order": lamp.order,
                        })
                    long_stage = setup_result.long.stage

                    short_lamps_list = []
                    for lamp in setup_result.short.lamps:
                        short_lamps_list.append({
                            "name": lamp.name,
                            "status": lamp.status,
                            "crossover_date": lamp.crossover_date,
                            "bars_since_crossover": lamp.bars_since_crossover,
                            "crossover_price": lamp.crossover_price,
                            "order": lamp.order,
                        })
                    short_stage = setup_result.short.stage

                    long_lamps = long_lamps_list
                    short_lamps = short_lamps_list
                else:
                    long_lamps = [
                        {"name": "EMA 9 × EMA 107", "status": "GRAY",
                         "crossover_date": None, "bars_since_crossover": None,
                         "crossover_price": None, "order": None},
                        {"name": "EMA 9 × EMA 200", "status": "GRAY",
                         "crossover_date": None, "bars_since_crossover": None,
                         "crossover_price": None, "order": None},
                        {"name": "EMA 9 × SuperTrend", "status": "GRAY",
                         "crossover_date": None, "bars_since_crossover": None,
                         "crossover_price": None, "order": None},
                    ]
                    short_lamps = [
                        {"name": "EMA 9 × EMA 107", "status": "GRAY",
                         "crossover_date": None, "bars_since_crossover": None,
                         "crossover_price": None, "order": None},
                        {"name": "EMA 9 × EMA 200", "status": "GRAY",
                         "crossover_date": None, "bars_since_crossover": None,
                         "crossover_price": None, "order": None},
                        {"name": "EMA 9 × SuperTrend", "status": "GRAY",
                         "crossover_date": None, "bars_since_crossover": None,
                         "crossover_price": None, "order": None},
                    ]
                # active_level / breakout_level z płaskich odcinków SuperTrend.
                active_level: Optional[dict] = None
                breakout_level: Optional[dict] = None
                if tf == "D1" and analysis and analysis.supertrend_values:
                    st_vals = analysis.supertrend_values
                    st_dirs = analysis.supertrend_directions or []
                    st_timestamps = timestamps_by_tf.get("D1", [])
                    flat_segments = self._detect_supertrend_flat_segments(
                        st_vals, st_dirs, st_timestamps,
                    )
                    atr_val = analysis.atr if analysis else None
                    active_level, breakout_level = self._compute_levels(
                        flat_segments, tf_close, atr_val,
                    )

                tf_data[tf] = {
                    "data_status": data_status_tf,
                    "status_reason": reason,
                    "last_closed_bar": tf_last_bar,
                    "close": tf_close,
                    "provider_symbol": f.get("provider_symbol") or provider_symbol,
                    "fetched_candles": f.get("bars_count"),
                    "valid_candles": f.get("valid_count"),
                    "required_candles": f.get("required_bars"),
                    "first_bar_time": f.get("first_bar_time"),
                    "last_bar_time": f.get("last_bar_time"),
                    "rejection_reason": f.get("rejection_reason"),
                    "indicators_calculated": f.get("indicators_calculated", False),
                    "ema9": tf_ema9,
                    "ema107": tf_ema107,
                    "ema200": tf_ema200,
                    "supertrend": {"value": tf_st_value, "color": tf_st_color},
                    "long": {"stage": long_stage, "lamps": long_lamps},
                    "short": {"stage": short_stage, "lamps": short_lamps},
                    "active_level": active_level,
                    "breakout_level": breakout_level,
                }
            # Mapuj status instrumenta z wyników orkiestratora na pola kontraktu publikacji.
            # Rozdzielamy status całego instrumentu od statusów poszczególnych interwałów
            # (te mają własne data_status / status_reason w tf_data).
            inst_status_raw = inst_res.get("status", "OK")
            if inst_status_raw == "OK":
                contract_status = "READY"
                contract_error = None
                contract_data_reliable = True
            elif inst_status_raw == "DATA_ERROR":
                contract_status = "DATA_ERROR"
                contract_data_reliable = False
                contract_error = "; ".join(inst_res.get("data_errors", [])) or None
            elif inst_status_raw == "DATA_UNRELIABLE":
                contract_status = "DATA_UNRELIABLE"
                contract_data_reliable = False
                contract_error = "; ".join(inst_res.get("data_warnings", [])) or None
            else:
                contract_status = "READY"
                contract_error = None
                contract_data_reliable = True

            instruments.append(
                InstrumentPublication(
                    symbol=symbol, name=display_name, provider_symbol=provider_symbol,
                    price=analysis.price if analysis else None,
                    price_time=now_utc.isoformat(), timeframes=tf_data,
                    status=contract_status, error=contract_error,
                    data_reliable=contract_data_reliable,
                )
            )
        # Publikacja wymaga instrument -> timeframe -> poziom świeżości
        # (zagnieżdżony słownik), a freshness_summary jest płaski
        # (klucz "symbol:tf"). Restrukturyzacja bez utraty żadnej z 33 wartości
        # i bez zmiany znaczenia statusów (CURRENT, DELAYED_OK, INCOMPLETE itp.).
        data_freshness_nested: Dict[str, Dict[str, str]] = {}
        for key, level in freshness_summary.items():
            if ":" in key:
                symbol, tf = key.split(":", 1)
                data_freshness_nested.setdefault(symbol, {})[tf] = level

        # Najświeższa data ostatniej świecy wśród wszystkich instrumentów.
        last_bar_date: Optional[str] = None
        if all_last_bars:
            last_bar_date = max(all_last_bars)

        return PublicationContract(
            schema_version="2.0.0", engine_version="4.0.0-clean",
            run_id=run_id, generated_at=now_utc.isoformat(),
            last_good_analysis_at=previous_state.get("generated_at") if previous_state else None,
            run_status=report.engine_status if report else "FAILED",
            data_status=data_status,
            instruments=instruments, active_signals=[], candidates=[],
            events=[], lifecycle_statuses={}, diagnostics={},
            warnings=warnings, data_freshness=data_freshness_nested,
            last_bar_date=last_bar_date,
        )

    # ------------------------------------------------------------------ #
    # SuperTrend — płaskie odcinki i poziomy (active_level / breakout_level)
    # ------------------------------------------------------------------ #

    @staticmethod
    def _detect_supertrend_flat_segments(
        st_values: List[Optional[float]],
        st_directions: List[Optional[int]],
        timestamps: List[Optional[str]],
    ) -> List[dict]:
        """Wykrywa płaskie odcinki linii SuperTrend.

        Płaski odcinek = kolejne świece o tej samej wartości SuperTrend
        i tym samym kierunku. Zwraca listę odcinków z polami:
        start_idx, end_idx, start_date, end_date, value, color, bars.
        """
        segments: List[dict] = []
        n = len(st_values)
        if n == 0:
            return segments

        i = 0
        while i < n:
            val = st_values[i]
            direction = st_directions[i] if i < len(st_directions) else None
            ts = timestamps[i] if i < len(timestamps) else None
            if val is None or direction is None:
                i += 1
                continue

            color = "bullish" if direction == 1 else "bearish"
            start_idx = i
            start_date = ts

            j = i + 1
            while j < n:
                nxt_val = st_values[j]
                nxt_dir = st_directions[j] if j < len(st_directions) else None
                nxt_ts = timestamps[j] if j < len(timestamps) else None
                if (
                    nxt_val is not None
                    and nxt_dir is not None
                    and abs(nxt_val - val) < 1e-12
                    and nxt_dir == direction
                ):
                    j += 1
                else:
                    break

            end_idx = j - 1
            end_date = timestamps[end_idx] if end_idx < len(timestamps) else None
            bars = end_idx - start_idx + 1

            segments.append({
                "start_idx": start_idx,
                "end_idx": end_idx,
                "start_date": start_date,
                "end_date": end_date,
                "value": float(val),
                "color": color,
                "bars": bars,
            })
            i = j

        return segments

    @staticmethod
    def _compute_levels(
        flat_segments: List[dict],
        current_close: Optional[float],
        atr: Optional[float],
    ) -> Tuple[Optional[dict], Optional[dict]]:
        """Wyznacza active_level i breakout_level z płaskich odcinków SuperTrend.

        - active_level = bieżący (ostatni, niezmieniony) odcinek SuperTrend —
          poziom z którego cena może odbijać lub do którego może podejść.
        - breakout_level = poprzedni odcinek (przed zmianą trendu) — poziom
          wybicia z poprzedniego trendu.
        """
        if not flat_segments:
            return None, None

        active_segment = flat_segments[-1]
        breakout_segment = flat_segments[-2] if len(flat_segments) >= 2 else None

        def _build_level(seg: Optional[dict]) -> Optional[dict]:
            if seg is None:
                return None
            price = seg["value"]
            distance_pct = None
            distance_atr = None
            if current_close is not None and current_close != 0:
                distance_pct = abs(price - current_close) / current_close * 100.0
            if atr and atr > 0:
                distance_atr = abs(price - current_close) / atr

            if current_close is not None:
                if abs(price - current_close) < 1e-9:
                    status = "CENA PRZY POZIOMIE"
                else:
                    status = "CZEKAJ NA COFNIĘCIE"
            else:
                status = "BRAK POZIOMU"

            return {
                "price": round(price, 4) if price is not None else None,
                "color": seg["color"],
                "start_date": seg["start_date"],
                "end_date": seg["end_date"],
                "bars": seg["bars"],
                "is_active": seg is active_segment,
                "distance_pct": round(distance_pct, 2) if distance_pct is not None else None,
                "distance_atr": round(distance_atr, 2) if distance_atr is not None else None,
                "status": status,
            }

        return _build_level(active_segment), _build_level(breakout_segment)

    def _determine_run_status(
        self,
        report: Optional[EngineRunReport],
        publication_result: Optional[Any],
        instrument_results: Dict[str, Dict[str, Any]],
        any_current: bool,
    ) -> str:
        """Wyznacza ogólny status przebiegu.

        Rozdziela: pełny sukces, częściowy sukces, brak aktualnych danych,
        błąd dostawcy, błąd silnika, błąd zapisu, błąd publikacji.

        FULL_SUCCESS występuje wyłącznie gdy wszystkie wymagane warunki zostały
        spełnione; przy częściowym powodzeniu stosuje PARTIAL_SUCCESS.
        """
        if publication_result is not None and not publication_result.ok:
            return RUN_STATUS_PUBLISH_ERROR
        if report is None:
            return RUN_STATUS_ENGINE_ERROR
        return RunOrchestrator._run_status_from_report(
            report=report,
            instrument_results=instrument_results,
            any_current=any_current,
        )

