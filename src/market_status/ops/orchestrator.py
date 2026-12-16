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
    EngineRunReport,
    EngineStatus,
    MarketAnalysis,
    Timeframe,
    DataProviderError,
)
from ..data.provider import DataProvider, FetchResult
from ..data.validation import validate_candles
from ..data.quality import assess_quality
from ..data.registry import DEFAULT_REGISTRY, InstrumentRegistry
from ..indicators.calculations import add_all_indicators
from ..indicators.framework import IndicatorEngine, default_indicator_engine
from ..indicators.setup_stages import compute_setup_states, SetupStage
from ..engine.market_engine import MarketEngine
from ..signals.manager import SignalManager
from .config import OpsConfig
from .freshness import FreshnessEvaluator, FreshnessLevel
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
        self.provider = provider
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

                    validation = validate_candles(
                        candles,
                        instrument_id=symbol,
                        timeframe=tf,
                        min_bars=250,
                        market_tz=instrument.market_tz,
                        reference_now=_now_utc_naive(),
                    )

                    import pandas as pd

                    df = self._candles_to_dataframe(candles)
                    quality = assess_quality(df, symbol, tf, min_bars=250)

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

                    inst_result["freshness"][tf] = {
                        "level": freshness.level,
                        "is_fresh": freshness.is_fresh,
                        "is_reliable": freshness.is_reliable,
                        "is_complete": freshness.is_complete,
                        "bars_count": freshness.bars_count,
                        "last_bar_time": _iso(freshness.last_bar_time),
                        "age_days": freshness.age_days,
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
                if d1_level == FreshnessLevel.STALE:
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

        # Mapa aktywnych (niewygasłych, nie-terminalnych) sygnałów z lifecycle,
        # kluczowana po instrument_id — źródło prawdy dla sekcji "Aktywny sygnał".
        # Sygnał strategii (s.signal) nie jest wystarczającym potwierdzeniem,
        # bo może pochodzić z historii i nie być powiązany z bieżącym cyklem.
        active_by_instrument: Dict[str, Any] = {}
        for s in (active_signals or []):
            inst_id = getattr(s, "instrument_id", None)
            if not inst_id:
                continue
            existing = active_by_instrument.get(inst_id)
            if existing is None or getattr(s, "updated_at", None) > getattr(
                existing, "updated_at", None
            ):
                active_by_instrument[inst_id] = s

        instruments: List[InstrumentPublication] = []
        newest_bar_time: Optional[datetime] = None
        for symbol in self._registry().list_symbols():
            inst_res = instrument_results.get(symbol, {})
            analysis = analyses_by_symbol.get(symbol)
            fresh = inst_res.get("freshness", {})

            fresh_reliable = (
                all(f.get("is_reliable", False) for f in fresh.values())
                if fresh
                else False
            )

            # Najświeższa znana świeca spośród instrumentów (top-level last_bar_date).
            for f in fresh.values():
                lb_raw = f.get("last_bar_time")
                if not lb_raw:
                    continue
                try:
                    lb = datetime.fromisoformat(lb_raw)
                except (ValueError, TypeError):
                    continue
                if newest_bar_time is None or lb > newest_bar_time:
                    newest_bar_time = lb

            status = "DATA_ERROR"
            signal_pub = None
            strategies = None
            najlepsza = None
            if analysis is not None:
                if analysis.engine_status != EngineStatus.OK:
                    status = "DATA_ERROR"
                else:
                    has_ready = any(
                        s.is_ready for s in (analysis.strategy_results or [])
                    )
                    has_direction = (
                        analysis.market_context.trend_direction
                        not in ("NONE", None)
                        if analysis.market_context
                        else False
                    )
                    if has_ready and fresh_reliable:
                        status = "READY"
                        sig = active_by_instrument.get(symbol)
                        if sig is not None:
                            signal_pub = {
                                "direction": getattr(sig, "direction", None),
                                "entry": getattr(sig, "entry", None),
                                "stop_loss": getattr(sig, "stop_loss", None),
                                "take_profit": getattr(sig, "take_profit", None),
                                "rr": getattr(sig, "rr", None),
                                "atr": getattr(sig, "atr", None),
                                "signal_id": getattr(sig, "signal_id", None),
                                "strategy_id": getattr(sig, "strategy_id", None),
                                "lifecycle_status": getattr(
                                    sig, "lifecycle_status", None
                                ),
                                "readiness": getattr(sig, "readiness", None),
                                "trade_qualified": getattr(
                                    sig, "trade_qualified", None
                                ),
                                "created_at": _iso(getattr(sig, "created_at", None)),
                                "updated_at": _iso(getattr(sig, "updated_at", None)),
                                "valid_until": _iso(
                                    getattr(sig, "valid_until", None)
                                ),
                                "reason": getattr(sig, "reason", None),
                            }
                    elif has_ready and not fresh_reliable:
                        # Setup gotowy, ale dane niewiarygodne — brak sygnału READY.
                        status = "DATA_UNRELIABLE"
                    elif has_direction:
                        status = "WATCH"
                    else:
                        status = "NO_SETUP"

                    strategies = [
                        {
                            "strategy_id": s.strategy_id,
                            "strategy_name": s.strategy_name,
                            "direction": s.direction,
                            "conformity_pct": s.conformity_pct,
                            "evidence_status": s.evidence_status,
                            "is_ready": s.is_ready,
                            "conditions_met": s.conditions_met,
                            "conditions_missing": s.conditions_missing,
                        }
                        for s in (analysis.strategy_results or [])
                    ]
                    najlepsza = analysis.best_strategy_id
            elif inst_res.get("status") == "DATA_UNRELIABLE":
                status = "DATA_UNRELIABLE"
            elif inst_res.get("status") == "DATA_ERROR":
                status = "DATA_ERROR"
            else:
                status = "NO_SETUP"

            failure_reason = (
                analysis.error
                if analysis is not None
                else (
                    inst_res.get("error")
                    or (inst_res.get("data_errors") or [None])[0]
                    or "Brak danych instrumentu"
                )
            )

            instruments.append(
                InstrumentPublication(
                    symbol=symbol,
                    xtb_symbol=inst_res.get(
                        "xtb_symbol", analysis.xtb_symbol if analysis else symbol
                    ),
                    group=inst_res.get("group", analysis.group if analysis else ""),
                    price=analysis.price if analysis else None,
                    atr=analysis.atr if analysis else None,
                    atr_pct=analysis.atr_pct if analysis else None,
                    regime=analysis.market_context.regime if analysis else None,
                    status=status,
                    signal=signal_pub,
                    order_ticket=None,
                    correlation_warning=analysis.correlation_warning if analysis else None,
                    watch_text=None,
                    reason=failure_reason,
                    error=failure_reason if status == "DATA_ERROR" else None,
                    lot_info=None,
                    strategies=strategies,
                    najlepsza=najlepsza,
                    # Nowy system postępu setupu — światła drogowe
                    long_stage=analysis.long_stage if analysis else None,
                    short_stage=analysis.short_stage if analysis else None,
                    long_direction=analysis.long_direction if analysis else None,
                    short_direction=analysis.short_direction if analysis else None,
                    checklist_long=analysis.long_checklist if analysis else None,
                    checklist_short=analysis.short_checklist if analysis else None,
                    missing_long=analysis.long_missing if analysis else None,
                    missing_short=analysis.short_missing if analysis else None,
                    long_insufficient_data=(
                        analysis.long_insufficient_data if analysis else None
                    ),
                    short_insufficient_data=(
                        analysis.short_insufficient_data if analysis else None
                    ),
                    long_next_condition=(
                        analysis.long_next_condition if analysis else None
                    ),
                    short_next_condition=(
                        analysis.short_next_condition if analysis else None
                    ),
                    # Wskaźniki na ostatniej zamkniętej świecy D1
                    ema200=(
                        analysis.ema200_values[-1]
                        if analysis and analysis.ema200_values
                        else None
                    ),
                    ema9=(
                        analysis.ema9_values[-1]
                        if analysis and analysis.ema9_values
                        else None
                    ),
                    ema107=(
                        analysis.ema107_values[-1]
                        if analysis and analysis.ema107_values
                        else None
                    ),
                    supertrend_value=(
                        analysis.supertrend_values[-1]
                        if analysis and analysis.supertrend_values
                        else None
                    ),
                    supertrend_direction=(
                        "bullish"
                        if analysis
                        and analysis.supertrend_directions
                        and analysis.supertrend_directions[-1] == 1
                        else (
                            "bearish"
                            if analysis
                            and analysis.supertrend_directions
                            and analysis.supertrend_directions[-1] == -1
                            else None
                        )
                    ),
                    data_freshness={tf: v.get("level", "") for tf, v in fresh.items()},
                    last_bar_time=_iso(
                        analysis.market_context.data_quality.last_bar_time
                    ) if analysis and analysis.market_context and analysis.market_context.data_quality else None,
                    data_age_days=analysis.market_context.data_quality.data_age_days
                    if analysis and analysis.market_context and analysis.market_context.data_quality
                    else None,
                    data_reliable=fresh_reliable,
                )
            )

        # Aktywne sygnały (lifecycle monitorowane) — z repozytorium przez manager.
        active_signals_pub = []
        for s in (active_signals or []):
            try:
                d = s.to_dict() if hasattr(s, "to_dict") else {}
            except Exception:
                d = {}
            active_signals_pub.append({
                "signal_id": getattr(s, "signal_id", None),
                "instrument_id": getattr(s, "instrument_id", None),
                "strategy_id": getattr(s, "strategy_id", None),
                "direction": getattr(s, "direction", None),
                "lifecycle_status": getattr(s, "lifecycle_status", None),
                "readiness": getattr(s, "readiness", None),
                "trade_qualified": getattr(s, "trade_qualified", None),
                "entry": getattr(s, "entry", None),
                "stop_loss": getattr(s, "stop_loss", None),
                "take_profit": getattr(s, "take_profit", None),
                "valid_until": _iso(getattr(s, "valid_until", None)),
                "created_at": _iso(getattr(s, "created_at", None)),
                **d,
            })

        # Kandydaci — strategie z konfiguracją powyżej progu, ale nie aktywne.
        candidates_pub = []
        for a in (report.analyses or []):
            for s in (a.strategy_results or []):
                if s.conformity_pct >= 60.0 and not s.is_ready:
                    candidates_pub.append({
                        "symbol": a.symbol,
                        "strategy_id": s.strategy_id,
                        "direction": s.direction,
                        "conformity_pct": s.conformity_pct,
                        "evidence_status": s.evidence_status,
                    })

        # Zdarzenia w zakresie przeznaczonym do publikacji (ostatnie zdarzenia).
        events_pub = []
        try:
            sm = self.signal_manager or SignalManager()
            for e in sm.get_events()[:50]:
                events_pub.append(e.to_dict() if hasattr(e, "to_dict") else {})
        except Exception:
            pass

        data_freshness_contract: Dict[str, Dict[str, str]] = {}
        for symbol, inst_res in instrument_results.items():
            fresh = inst_res.get("freshness", {})
            data_freshness_contract[symbol] = {
                tf: v.get("level", "") for tf, v in fresh.items()
            }

        # Liczba instrumentów z danymi niewiarygodnymi (engine_status OK,
        # ale data_reliable == false) — rozdzielona od data_error_instruments
        # (które liczy tylko DATA_ERROR z silnika).
        unreliable_instruments = sum(
            1 for inst in instruments if not inst.data_reliable
        )

        last_bar_date: Optional[str] = (
            newest_bar_time.date().isoformat() if newest_bar_time else None
        )

        # Próbuj wczytać research_summary.json jeśli istnieje (generowane
        # osobno przez pipeline CLEAN — nie jest częścią EngineRunReport).
        research_pub: List[dict] = []
        try:
            research_path = os.path.join(
                self.config.output_dir, "research_summary.json"
            )
            if os.path.exists(research_path):
                with open(research_path, "r", encoding="utf-8") as f:
                    research_raw = json.load(f)
                if isinstance(research_raw, dict):
                    research_pub = [
                        {
                            "schema_version": research_raw.get("schema_version"),
                            "generated_at": research_raw.get("generated_at"),
                            "engine_version": research_raw.get("engine_version"),
                            "run_id": research_raw.get("run_id"),
                            "report_id": research_raw.get("report_id"),
                            "status": research_raw.get("status"),
                            "evidence_quality": research_raw.get("evidence_quality"),
                            "strategy_ids": research_raw.get("strategy_ids", []),
                            "sample_size": research_raw.get("sample_size", {}),
                            "period": research_raw.get("period", {}),
                            "walk_forward": research_raw.get("walk_forward", False),
                            "metrics": research_raw.get("metrics", {}),
                            "data_limitations": research_raw.get(
                                "data_limitations", []
                            ),
                            "methodological_warnings": research_raw.get(
                                "methodological_warnings", []
                            ),
                            "strategies": research_raw.get("strategies", []),
                        }
                    ]
        except Exception:
            # Brak pliku research_summary.json lub błąd odczytu — research
            # pozostaje pusty, frontend pokaże czytelny komunikat.
            research_pub = []

        return PublicationContract(
            run_id=run_id,
            generated_at=_iso(now_utc),
            engine_version=MarketEngine.VERSION,
            last_good_analysis_at=last_good_analysis_at,
            run_status=self._run_status_from_report(
                report=report,
                instrument_results=instrument_results,
                any_current=any_current,
            ),
            data_status=data_status,
            instruments=instruments,
            active_signals=active_signals_pub,
            candidates=candidates_pub,
            events=events_pub,
            lifecycle_statuses=(signal_diag or {}).get("by_status", {}) or {},
            diagnostics={
                "engine_status": report.engine_status,
                "total_instruments": report.total_instruments,
                "successful_instruments": report.successful_instruments,
                "data_error_instruments": report.data_error_instruments,
                "unreliable_instruments": unreliable_instruments,
                "signals_ready": report.signals_ready,
                "signal_summary": signal_diag or {},
                "config": self.config.configuration_report(),
            },
            warnings=list(warnings),
            data_freshness=data_freshness_contract,
            last_bar_date=last_bar_date,
            research=research_pub,
        )

    @staticmethod
    def _aggregate_data_status(freshness_summary: Dict[str, str]) -> str:
        if not freshness_summary:
            return FreshnessLevel.INCOMPLETE
        levels = set(freshness_summary.values())
        if FreshnessLevel.UNRELIABLE in levels:
            return FreshnessLevel.UNRELIABLE
        if FreshnessLevel.STALE in levels:
            return FreshnessLevel.STALE
        if FreshnessLevel.INCOMPLETE in levels:
            return FreshnessLevel.INCOMPLETE
        if FreshnessLevel.DELAYED_OK in levels:
            return FreshnessLevel.DELAYED_OK
        return FreshnessLevel.CURRENT

    @staticmethod
    def _run_status_from_report(
        report: EngineRunReport,
        instrument_results: Dict[str, Dict[str, Any]],
        any_current: bool,
    ) -> str:
        """Status przebiegu wyliczony z raportu silnika i danych per instrument.

        FULL_SUCCESS wyłącznie gdy wszystkie instrumenty zostały przetworzone
        poprawnie z wiarygodnymi danymi. Każdy instrument z błędem danych lub
        danymi niewiarygodnymi oznacza częściowy sukces (PARTIAL_SUCCESS).
        """
        if report.engine_status == EngineStatus.FAILED:
            return RUN_STATUS_FAILED
        if report.engine_status == EngineStatus.DATA_ERROR:
            return RUN_STATUS_NO_CURRENT_DATA
        if not any_current and all(
            res.get("status") == "DATA_ERROR" for res in instrument_results.values()
        ):
            return RUN_STATUS_NO_CURRENT_DATA
        if report.engine_status == EngineStatus.PARTIAL:
            return RUN_STATUS_PARTIAL_SUCCESS
        # EngineStatus.OK — pełny sukces wymaga poprawnych danych u każdego
        # instrumentu (brak DATA_ERROR i DATA_UNRELIABLE).
        if any(
            res.get("status") in ("DATA_ERROR", "DATA_UNRELIABLE")
            for res in instrument_results.values()
        ):
            return RUN_STATUS_PARTIAL_SUCCESS
        return RUN_STATUS_FULL_SUCCESS

    @staticmethod
    def _determine_run_status(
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

