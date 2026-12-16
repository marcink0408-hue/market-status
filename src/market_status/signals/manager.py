"""Signal Manager — centralny zarządca sygnałów i ich cyklu życia.

Odpowiada za:
- tworzenie sygnałów z wyników strategii (StrategyResult),
- aktualizację istniejących konfiguracji,
- aktywację i kontrolę legalnych przejść statusów,
- monitorowanie poziomów (Entry / SL / TP) i wykrywanie zdarzeń cenowych,
- wygaszanie (reguła 5 dni), zamykanie,
- odczyt aktywnych sygnałów i historii,
- zapobieganie duplikatom (idempotencja).

Manager nie zawiera reguł konkretnych strategii — korzysta wyłącznie z
ich wyników i kontraktów. Wszystkie operacje trwale zapisywane są przez
SignalRepository.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Optional, List, Dict, Any, Tuple
from uuid import uuid4

from ..contracts import (
    Direction,
    StrategyResult,
    StrategyExecutionResult,
    MarketContext,
    MarketStructure,
    MultiTimeframeAnalysis,
)
from .clock import Clock, SystemClock, utc_now
from .lifecycle import (
    SignalStatus,
    SignalEvent,
    is_legal_transition,
    is_terminal,
    is_monitorable,
    event_id_for,
)
from .model import Signal
from .detection import detect_price_events, DetectionResult
from .repository import SignalRepository, JsonSignalRepository

EXPIRY_DAYS = 5  # reguła biznesowa: maksymalnie 5 dni od aktywacji


class ProcessResult:
    """Wynik przetworzenia jednego wyniku strategii przez SignalManager."""

    def __init__(
        self,
        signal_id: Optional[str] = None,
        created: bool = False,
        updated: bool = False,
        activated: bool = False,
        status_changed: bool = False,
        events: Optional[List[SignalEvent]] = None,
        errors: Optional[List[str]] = None,
    ):
        self.signal_id = signal_id
        self.created = created
        self.updated = updated
        self.activated = activated
        self.status_changed = status_changed
        self.events = events or []
        self.errors = errors or []

    def to_dict(self) -> dict:
        return {
            "signal_id": self.signal_id,
            "created": self.created,
            "updated": self.updated,
            "activated": self.activated,
            "status_changed": self.status_changed,
            "events": [e.to_dict() for e in self.events],
            "errors": self.errors,
        }


class SignalManager:
    """Centralny zarządca sygnałów i ich cyklu życia."""

    def __init__(self, repository: Optional[SignalRepository] = None,
                 clock: Optional[Clock] = None):
        self._repo: SignalRepository = repository or JsonSignalRepository()
        self._clock: Clock = clock or SystemClock()
        self._signals_by_key: Dict[str, str] = {}  # (instrument_id|strategy_id) -> signal_id

    # ------------------------------------------------------------------ #
    # Pomocnicze: klucz deduplikacji
    # ------------------------------------------------------------------ #

    @staticmethod
    def _signal_key(instrument_id: str, strategy_id: str) -> str:
        """Klucz deduplikacji: jedna aktywna konfiguracja na parę instrument+strategia."""
        return f"{instrument_id}|{strategy_id}"

    def _existing_signal_for(self, instrument_id: str, strategy_id: str) -> Optional[Signal]:
        key = self._signal_key(instrument_id, strategy_id)
        signal_id = self._signals_by_key.get(key)
        if signal_id is None:
            return None
        return self._repo.get_signal(signal_id)

    def _rebuild_index(self) -> None:
        """Odtworzy indeks deduplikacji z trwałych danych (po restarcie aplikacji)."""
        self._signals_by_key = {}
        for s in self._repo.list_signals():
            self._signals_by_key[self._signal_key(s.instrument_id, s.strategy_id)] = s.signal_id

    # ------------------------------------------------------------------ #
    # Główne wejście: przetwarzanie wyniku strategii
    # ------------------------------------------------------------------ #

    def process_strategy_result(
        self,
        symbol: str,
        strategy_id: str,
        strategy_version: str,
        strategy_type: Optional[str],
        result: StrategyResult,
        mtf: Optional[MultiTimeframeAnalysis] = None,
        execution_result: Optional[StrategyExecutionResult] = None,
    ) -> ProcessResult:
        """Przetwarza wynik strategii i zwraca ProcessResult.

        Nie każdy StrategyResult tworzy aktywny sygnał:
        - brak kierunku (NONE) → kandyduje tylko gdy jest sensowna konfiguracja,
        - brak danych / błąd techniczny → nie aktywuje (brak NO_SIGNAL z błędu),
        - kierunek bez triggera H1 → konfiguracja jako CANDIDATE (oczekujący),
        - pełna kwalifikacja → CANDIDATE gotowy do aktywacji.

        Idempotentne: wielokrotne przetworzenie tego samego wyniku nie tworzy
        duplikatów sygnałów ani zdarzeń.
        """
        errors: List[str] = []
        try:
            self._rebuild_index()
        except Exception as exc:  # noqa: BLE001 — odtwarzanie nie może zablokować silnika
            errors.append(f"Błąd odtwarzania indeksu: {exc}")

        existing = self._existing_signal_for(symbol, strategy_id)

        # Jeśli sygnał już w statusie terminalnym, nie przetwarzaj ponownie tego samego wyniku.
        if existing is not None and existing.is_terminal():
            return ProcessResult(
                signal_id=existing.signal_id,
                created=False,
                updated=False,
                errors=errors,
            )

        if existing is None:
            return self._create_candidate(
                symbol=symbol,
                strategy_id=strategy_id,
                strategy_version=strategy_version,
                strategy_type=strategy_type,
                result=result,
                mtf=mtf,
                execution_result=execution_result,
                errors=errors,
            )
        return self._update_existing(
            existing=existing,
            result=result,
            mtf=mtf,
            execution_result=execution_result,
            errors=errors,
        )

    # ------------------------------------------------------------------ #
    # Tworzenie kandydata
    # ------------------------------------------------------------------ #

    def _create_candidate(
        self,
        symbol: str,
        strategy_id: str,
        strategy_version: str,
        strategy_type: Optional[str],
        result: StrategyResult,
        mtf: Optional[MultiTimeframeAnalysis],
        execution_result: Optional[StrategyExecutionResult],
        errors: List[str],
    ) -> ProcessResult:
        """Tworzy nowy sygnał w statusie CANDIDATE."""
        now = self._clock.now()
        direction = result.direction if result.direction in (Direction.LONG, Direction.SHORT) else Direction.NONE

        # Brak kierunku nie tworzy kandydata — sygnał NONE to brak setupu,
        # nie konfiguracja do aktywacji (kandydat wymaga LONG lub SHORT).
        if direction == Direction.NONE:
            return ProcessResult(
                signal_id=None, created=False, updated=False, activated=False,
                status_changed=False, events=[], errors=errors,
            )

        setup_quality = "NONE"
        readiness = "NO_SETUP"
        trade_qualified = False
        tq_reason: Optional[str] = None
        timeframes: List[str] = []
        d1_ctx: Optional[Dict[str, Any]] = None
        w1_st: Optional[Dict[str, Any]] = None
        mn1_cond: Optional[Dict[str, Any]] = None

        if mtf is not None:
            setup_quality = mtf.setup_quality or "NONE"
            readiness = "READY" if mtf.entry_ready else ("WATCH" if direction != Direction.NONE else "NO_SETUP")
            trade_qualified = bool(mtf.trade_qualified)
            tq_reason = None if trade_qualified else "Kierunek i/lub konfiguracja niewystarczające do kwalifikacji"
            timeframes = list(dict.fromkeys(
                [tf for tf in [Timeframe.D1, Timeframe.W1, Timeframe.MN1]]
            ))
            if mtf.d1_context is not None:
                d1_ctx = {
                    "trend_direction": mtf.d1_context.trend_direction,
                    "atr": mtf.d1_context.atr,
                    "regime": mtf.d1_context.regime,
                    "last_close": mtf.d1_context.last_close,
                }
            if mtf.w1_structure is not None:
                w1_st = {
                    "structure_type": mtf.w1_structure.structure_type,
                    "key_support": mtf.w1_structure.key_support,
                    "key_resistance": mtf.w1_structure.key_resistance,
                    "scenario": mtf.w1_structure.scenario,
                }
            if mtf.mn1_context is not None:
                mn1_cond = {
                    "trend_direction": mtf.mn1_context.trend_direction,
                    "last_close": mtf.mn1_context.last_close,
                }

        entry = None
        stop_loss = None
        take_profit = None
        targets: List[float] = []
        rr = None
        atr = None
        if isinstance(result.signal, dict):
            entry = result.signal.get("entry")
            stop_loss = result.signal.get("stop_loss")
            take_profit = result.signal.get("take_profit")
            if result.signal.get("targets"):
                targets = [float(t) for t in result.signal["targets"] if t is not None]
            rr = result.signal.get("rr")
            atr = result.signal.get("atr")
        if atr is None and d1_ctx is not None:
            atr = d1_ctx.get("atr")

        source_results: List[Dict[str, Any]] = []
        if execution_result is not None:
            source_results.append({
                "strategy_id": execution_result.strategy_id,
                "strategy_name": execution_result.strategy_name,
                "strategy_version": execution_result.strategy_version,
                "symbol": execution_result.symbol,
                "execution_status": execution_result.execution_status,
                "computation_time_ms": execution_result.computation_time_ms,
                "error": execution_result.error,
                "missing_requirements": execution_result.missing_requirements,
            })
        source_results.append({
            "strategy_id": result.strategy_id,
            "strategy_name": result.strategy_name,
            "version": result.version,
            "direction": result.direction,
            "conformity_pct": result.conformity_pct,
            "evidence_status": result.evidence_status,
            "is_ready": result.is_ready,
            "confidence": result.confidence,
            "conditions_met": result.conditions_met,
            "conditions_missing": result.conditions_missing,
            "error": result.error,
            "rejection_reason": result.rejection_reason,
        })

        signal = Signal(
            instrument_id=symbol,
            strategy_id=strategy_id,
            strategy_version=strategy_version,
            strategy_type=strategy_type,
            direction=direction,
            setup_quality=setup_quality,
            readiness=readiness,
            trade_qualified=trade_qualified,
            trade_qualification_reason=tq_reason,
            timeframes=timeframes,
            d1_context=d1_ctx,
            w1_structure=w1_st,
            mn1_conditions=mn1_cond,
            entry=entry,
            stop_loss=stop_loss,
            take_profit=take_profit,
            targets=targets,
            rr=rr,
            atr=atr,
            reason=(result.rejection_reason
                    or (f"Konfiguracja {direction} wykryta przez {strategy_id}"
                        if direction != Direction.NONE else None)),
            source_results=source_results,
            lifecycle_status=SignalStatus.CANDIDATE,
            created_at=now,
            updated_at=now,
        )

        self._repo.save_signal(signal)
        self._signals_by_key[self._signal_key(symbol, strategy_id)] = signal.signal_id

        evt = SignalEvent(
            event_id=event_id_for(signal.signal_id, now, 0),
            signal_id=signal.signal_id,
            event_type="candidate_created",
            from_status=None,
            to_status=SignalStatus.CANDIDATE,
            timestamp=now,
            reason="Wykryta konfiguracja przez strategię",
            extra={"strategy_id": strategy_id, "direction": direction, "conformity_pct": result.conformity_pct},
        )
        self._repo.save_event(evt)

        return ProcessResult(
            signal_id=signal.signal_id,
            created=True,
            updated=False,
            activated=False,
            status_changed=False,
            events=[evt],
            errors=errors,
        )

    # ------------------------------------------------------------------ #
    # Aktualizacja istniejącego sygnału (brak resetowania timera wygaśnięcia)
    # ------------------------------------------------------------------ #

    def _update_existing(
        self,
        existing: Signal,
        result: StrategyResult,
        mtf: Optional[MultiTimeframeAnalysis],
        execution_result: Optional[StrategyExecutionResult],
        errors: List[str],
    ) -> ProcessResult:
        """Aktualizuje istniejący sygnał nowymi danymi z tej samej strategii.

        Nie resetuje timera wygaśnięcia (valid_until zależy wyłącznie od
        activated_at). Nie tworzy duplikatów zdarzeń — zmiana statusu jest
        rejestrowana tylko gdy przejście jest legalne i faktycznie zmienia
        status.
        """
        now = self._clock.now()
        events: List[SignalEvent] = []
        status_changed = False
        updated = False

        # Odśwież dane źródłowe (zachowaj oryginalne, dopisuj nowe).
        updated_source = list(existing.source_results or [])
        src_entry = {
            "strategy_id": result.strategy_id,
            "strategy_name": result.strategy_name,
            "version": result.version,
            "direction": result.direction,
            "conformity_pct": result.conformity_pct,
            "evidence_status": result.evidence_status,
            "is_ready": result.is_ready,
            "confidence": result.confidence,
            "conditions_met": result.conditions_met,
            "conditions_missing": result.conditions_missing,
            "error": result.error,
            "rejection_reason": result.rejection_reason,
            "updated_at": now.isoformat(),
        }
        updated_source.append(src_entry)
        if execution_result is not None:
            updated_source.append({
                "strategy_id": execution_result.strategy_id,
                "execution_status": execution_result.execution_status,
                "error": execution_result.error,
                "updated_at": now.isoformat(),
            })

        # Aktualizuj pola konfiguracyjne (nie dotykaj activated_at / valid_until).
        existing.setup_quality = mtf.setup_quality if mtf else existing.setup_quality
        existing.readiness = ("READY" if (mtf and mtf.entry_ready)
                              else ("WATCH" if existing.direction != Direction.NONE else "NO_SETUP"))
        existing.trade_qualified = bool(mtf.trade_qualified) if mtf else existing.trade_qualified
        existing.timeframes = list(dict.fromkeys(
            [tf for tf in [Timeframe.D1, Timeframe.W1, Timeframe.MN1]]
        )) if mtf else existing.timeframes
        existing.source_results = updated_source
        existing.updated_at = now

        self._repo.save_signal(existing)
        updated = True

        return ProcessResult(
            signal_id=existing.signal_id,
            created=False,
            updated=updated,
            activated=False,
            status_changed=status_changed,
            events=events,
            errors=errors,
        )

    # ------------------------------------------------------------------ #
    # Przejście statusu (kontrolowane, z zdarzeniem)
    # ------------------------------------------------------------------ #

    def _transition(
        self,
        signal: Signal,
        to_status: str,
        reason: Optional[str] = None,
        price: Optional[float] = None,
        extra: Optional[Dict[str, Any]] = None,
        seq: int = 0,
    ) -> Tuple[Signal, Optional[SignalEvent]]:
        """Wykonuje legalne przejście statusu i zapisuje zdarzenie.

        Zwraca (zaktualizowany_sygnal, zdarzenie_lub_None).
        Odrzuca nielegalne przejścia oraz próby zmiany statusu terminalnego.
        """
        now = self._clock.now()
        from_status = signal.lifecycle_status

        if from_status == to_status:
            return signal, None
        if not is_legal_transition(from_status, to_status):
            raise ValueError(
                f"Nielegalne przejście statusu sygnału {signal.signal_id}: "
                f"{from_status} -> {to_status}"
            )
        if is_terminal(from_status):
            raise ValueError(
                f"Sygnał {signal.signal_id} jest w statusie terminalnym {from_status}, "
                f"nie można przejść do {to_status}"
            )

        signal.lifecycle_status = to_status
        signal.updated_at = now
        self._repo.save_signal(signal)

        evt = SignalEvent(
            event_id=event_id_for(signal.signal_id, now, seq),
            signal_id=signal.signal_id,
            event_type="status_changed",
            from_status=from_status,
            to_status=to_status,
            timestamp=now,
            price=price,
            reason=reason,
            extra=extra or {},
        )
        self._repo.save_event(evt)
        return signal, evt

    # ------------------------------------------------------------------ #
    # Aktywacja (CANDIDATE -> ACTIVE)
    # ------------------------------------------------------------------ #

    def activate_signal(
        self,
        signal_id: str,
        reason: Optional[str] = None,
    ) -> ProcessResult:
        """Aktywuje sygnał kandydata (CANDIDATE -> ACTIVE).

        Ustawia activated_at oraz deterministyczny termin wygaśnięcia:
        valid_until = activated_at + 5 dni (UTC). Timer nie jest resetowany
        przez późniejsze aktualizacje, osiągnięcie Entry ani nowe dane.
        """
        errors: List[str] = []
        signal = self._repo.get_signal(signal_id)
        if signal is None:
            return ProcessResult(signal_id=signal_id, errors=["Sygnał nie istnieje"])

        if not signal.can_be_activated():
            return ProcessResult(
                signal_id=signal_id,
                errors=[f"Nie można aktywować sygnału w statusie {signal.lifecycle_status}"],
            )

        now = self._clock.now()
        signal.activated_at = now
        signal.valid_until = now + timedelta(days=EXPIRY_DAYS)
        try:
            _, evt = self._transition(
                signal,
                SignalStatus.ACTIVE,
                reason=reason or "Aktywacja sygnału",
                seq=1,
            )
        except ValueError as exc:
            return ProcessResult(signal_id=signal_id, errors=[str(exc)])

        return ProcessResult(
            signal_id=signal_id,
            activated=True,
            status_changed=True,
            events=[evt] if evt else [],
            errors=errors,
        )

    # ------------------------------------------------------------------ #
    # Monitorowanie świecy — wykrywanie zdarzeń cenowych
    # ------------------------------------------------------------------ #

    def monitor_candle(
        self,
        signal_id: str,
        high: float,
        low: float,
        close: float,
        candle_timestamp: datetime,
    ) -> ProcessResult:
        """Wykrywa zdarzenia cenowe dla sygnału na jednej świecy i przechodzi
        statusy zgodnie z kierunkiem i poziomami.

        Nie używa przyszłych danych — ocena wyłącznie na podanej (zamkniętej)
        świecy. Gdy jedna świeca obejmuje kilka poziomów, wynik oznaczany jest
        jako niejednoznaczny (ambiguous) z zachowaniem wszystkich poziomów.
        """
        errors: List[str] = []
        signal = self._repo.get_signal(signal_id)
        if signal is None:
            return ProcessResult(signal_id=signal_id, errors=["Sygnał nie istnieje"])

        if not signal.is_active_like():
            return ProcessResult(
                signal_id=signal_id,
                errors=[f"Sygnał nie jest monitorowany (status: {signal.lifecycle_status})"],
            )

        try:
            detection = detect_price_events(signal, high, low, close, candle_timestamp)
        except Exception as exc:  # noqa: BLE001 — błąd jednej świecy nie zatrzymuje silnika
            return ProcessResult(signal_id=signal_id, errors=[f"Błąd detekcji: {exc}"])

        if not detection.events:
            return ProcessResult(signal_id=signal_id, errors=errors)

        now = self._clock.now()
        price_events: List[SignalEvent] = []
        target_status: Optional[str] = None
        exit_price: Optional[float] = None

        # Określ docelowy status na podstawie wykrytych zdarzeń.
        # Kolejność priorytetu (konserwatywna): Entry -> SL -> TP.
        for ev in detection.events:
            price_evt = SignalEvent(
                event_id=event_id_for(signal_id, now, len(price_events)),
                signal_id=signal_id,
                event_type="price_event",
                from_status=signal.lifecycle_status,
                to_status=signal.lifecycle_status,
                timestamp=candle_timestamp,
                price=ev.price,
                reason=ev.reason,
                extra={
                    "event_type": ev.event_type,
                    "levels_hit": ev.levels_hit,
                    "ambiguous": ev.ambiguous,
                    "candle_timestamp": candle_timestamp.isoformat(),
                },
            )
            self._repo.save_event(price_evt)
            price_events.append(price_evt)

            if ev.event_type == "entry_reached" and signal.lifecycle_status == SignalStatus.ACTIVE:
                target_status = SignalStatus.ENTRY_REACHED
                exit_price = ev.price
            elif ev.event_type == "stop_loss_reached":
                target_status = SignalStatus.STOP_LOSS_REACHED
                exit_price = ev.price
            elif ev.event_type == "take_profit_reached" and target_status != SignalStatus.STOP_LOSS_REACHED:
                target_status = SignalStatus.TARGET_REACHED
                exit_price = ev.price

        # Przejście statusu (raz, po przetworzeniu wszystkich zdarzeń ze świecy).
        if target_status is not None:
            try:
                signal, status_evt = self._transition(
                    signal,
                    target_status,
                    reason=f"Zdarzenie cenowe na świecy {candle_timestamp.isoformat()}",
                    price=exit_price,
                    extra={"ambiguous": detection.ambiguous, "levels_hit": [e.price for e in price_events]},
                    seq=len(price_events),
                )
            except ValueError as exc:
                return ProcessResult(signal_id=signal_id, errors=[str(exc)], events=price_events)

            # Jeśli osiągnięto cel lub SL -> zamknij (CLOSED) w tym samym cyklu.
            if target_status in (SignalStatus.TARGET_REACHED, SignalStatus.STOP_LOSS_REACHED):
                try:
                    signal, close_evt = self._transition(
                        signal,
                        SignalStatus.CLOSED,
                        reason=f"Zakończono po osiągnięciu {target_status}",
                        price=exit_price,
                        seq=len(price_events) + 1,
                    )
                except ValueError as exc:
                    return ProcessResult(
                        signal_id=signal_id,
                        errors=[str(exc)],
                        events=price_events + ([status_evt] if status_evt else []),
                    )
                price_events.append(close_evt)
                if status_evt:
                    price_events.insert(0, status_evt)

            elif status_evt:
                price_events.insert(0, status_evt)

        return ProcessResult(
            signal_id=signal_id,
            status_changed=target_status is not None,
            events=price_events,
            errors=errors,
        )

    # ------------------------------------------------------------------ #
    # Wygaśnięcie (reguła 5 dni od aktywacji)
    # ------------------------------------------------------------------ #

    def expire_signals(self, as_of: Optional[datetime] = None) -> ProcessResult:
        """Wygasa wszystkie aktywne sygnały, których valid_minął (valid_until <= as_of).

        Działa niezależnie od nowej analizy / świecy — może być wywoływane
        nawet gdy nie pojawiły się nowe dane. Czas wygaśnięcia jest
        deterministyczny (UTC) i oparty wyłącznie na activated_at.
        """
        errors: List[str] = []
        if as_of is None:
            as_of = self._clock.now()

        due = self._repo.get_signals_due_for_expiry(as_of)
        events: List[SignalEvent] = []
        expired_count = 0

        for signal in due:
            try:
                signal, evt = self._transition(
                    signal,
                    SignalStatus.EXPIRED,
                    reason=f"Wygasł po upływie 5 dni od aktywacji (valid_until={signal.valid_until.isoformat() if signal.valid_until else None})",
                    seq=0,
                )
                if evt:
                    events.append(evt)
                    expired_count += 1
            except ValueError as exc:
                errors.append(f"Sygnał {signal.signal_id}: {exc}")

        return ProcessResult(
            signal_id=None,
            status_changed=expired_count > 0,
            events=events,
            errors=errors,
        )

    # ------------------------------------------------------------------ #
    # Anulowanie i zamknięcie ręczne
    # ------------------------------------------------------------------ #

    def cancel_signal(self, signal_id: str, reason: Optional[str] = None) -> ProcessResult:
        """Anuluje sygnał (przejście do CANCELLED z dowolnego statusu nieterminalnego)."""
        return self._force_transition(signal_id, SignalStatus.CANCELLED, reason or "Sygnał anulowany")

    def close_signal(self, signal_id: str, reason: Optional[str] = None) -> ProcessResult:
        """Zamyka sygnał (przejście do CLOSED z ENTRY_REACHED / TARGET_REACHED / STOP_LOSS_REACHED)."""
        return self._force_transition(signal_id, SignalStatus.CLOSED, reason or "Sygnał zamknięty")

    def _force_transition(self, signal_id: str, to_status: str, reason: str) -> ProcessResult:
        errors: List[str] = []
        signal = self._repo.get_signal(signal_id)
        if signal is None:
            return ProcessResult(signal_id=signal_id, errors=["Sygnał nie istnieje"])
        if is_terminal(signal.lifecycle_status):
            return ProcessResult(
                signal_id=signal_id,
                errors=[f"Sygnał już w statusie terminalnym {signal.lifecycle_status}"],
            )
        try:
            signal, evt = self._transition(signal, to_status, reason=reason)
        except ValueError as exc:
            return ProcessResult(signal_id=signal_id, errors=[str(exc)])
        return ProcessResult(
            signal_id=signal_id,
            status_changed=True,
            events=[evt] if evt else [],
            errors=errors,
        )

    # ------------------------------------------------------------------ #
    # Odczyt
    # ------------------------------------------------------------------ #

    def get_signal(self, signal_id: str) -> Optional[Signal]:
        return self._repo.get_signal(signal_id)

    def list_signals(self, instrument_id: Optional[str] = None,
                     strategy_id: Optional[str] = None,
                     status: Optional[str] = None,
                     from_date: Optional[datetime] = None,
                     to_date: Optional[datetime] = None) -> List[Signal]:
        return self._repo.list_signals(
            instrument_id=instrument_id,
            strategy_id=strategy_id,
            status=status,
            from_date=from_date,
            to_date=to_date,
        )

    def get_active_signals(self, as_of: Optional[datetime] = None) -> List[Signal]:
        return self._repo.get_active_signals(as_of=as_of)

    def get_events(self, signal_id: Optional[str] = None) -> List[SignalEvent]:
        return self._repo.get_events(signal_id=signal_id)

    def diagnostics(self) -> Dict[str, Any]:
        repo_diag = self._repo.diagnostics()
        return {
            "manager": "SignalManager",
            "expiry_days": EXPIRY_DAYS,
            **repo_diag,
        }






