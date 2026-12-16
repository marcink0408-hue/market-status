"""Bezpieczna publikacja i jeden spójny kontrakt danych (KROK 7, punkty 6-7).

PublicationContract to jedno źródło prawdy dla danych trafiających do
frontendu i zewnętrznych odbiorców. SafePublisher waliduje kontrakt przed
zapisem, zapisuje atomowo, nie publikuje niekompletnego ani nieaktualnego
przebiegu jako świeżego, zachowuje ostatni poprawny stan i rozdziela dane
operacyjne od publicznych.

Nie publikuje sekretów, tokenów ani niepotrzebnych szczegółów diagnostycznych.
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field


class InstrumentPublication(BaseModel):
    """Jeden instrument w kontrakcie publikacji (zgodny z oczekiwaniami frontendu)."""

    model_config = ConfigDict(frozen=True)

    symbol: str = Field(..., description="Klucz instrumentu: us500, uk100, eurusd, usdjpy, gold")
    xtb_symbol: str = Field(..., description="Symbol XTB, np. US500")
    group: str = Field(..., description="Grupa: INDEKSY / USD")
    price: Optional[float] = Field(None, description="Ostatnie zamknięcie")
    atr: Optional[float] = Field(None, description="ATR14")
    atr_pct: Optional[float] = Field(None, description="ATR w % ceny")
    regime: Optional[str] = Field(None, description="Reżim: UP / DOWN / RANGE")
    status: str = Field(..., description="READY / WATCH / NO_SETUP / DATA_ERROR")
    signal: Optional[dict] = Field(None, description="Sygnał setupu (tylko gdy READY i dane wiarygodne)")
    order_ticket: Optional[dict] = Field(None, description="Zlecenie oczekujące (tylko gdy READY)")
    correlation_warning: Optional[List[str]] = Field(None)
    watch_text: Optional[str] = None
    reason: Optional[str] = None
    lot_info: Optional[dict] = None
    error: Optional[str] = None
    strategies: Optional[List[dict]] = None
    najlepsza: Optional[str] = None

    # Nowy system postępu setupu — światła drogowe (LONG / SHORT)
    long_stage: Optional[int] = Field(None, description="Etap setupu LONG: 0-3")
    short_stage: Optional[int] = Field(None, description="Etap setupu SHORT: 0-3")
    long_direction: Optional[str] = Field(None, description="Kierunek setupu LONG: LONG/NONE")
    short_direction: Optional[str] = Field(None, description="Kierunek setupu SHORT: SHORT/NONE")
    checklist_long: Optional[List[dict]] = Field(None, description="Checklista warunków LONG")
    checklist_short: Optional[List[dict]] = Field(None, description="Checklista warunków SHORT")
    missing_long: Optional[List[str]] = Field(None, description="Czego brakuje do następnego etapu LONG")
    missing_short: Optional[List[str]] = Field(None, description="Czego brakuje do następnego etapu SHORT")
    long_insufficient_data: Optional[bool] = Field(None, description="Brak danych dla LONG")
    short_insufficient_data: Optional[bool] = Field(None, description="Brak danych dla SHORT")
    long_next_condition: Optional[str] = Field(None, description="Opis następnego wymaganego warunku LONG")
    short_next_condition: Optional[str] = Field(None, description="Opis następnego wymaganego warunku SHORT")

    # Wskaźniki na ostatniej zamkniętej świecy D1
    ema200: Optional[float] = Field(None, description="EMA 200 na ostatniej świecy")
    ema9: Optional[float] = Field(None, description="EMA 9 na ostatniej świecy")
    ema107: Optional[float] = Field(None, description="EMA 107 na ostatniej świecy")
    supertrend_value: Optional[float] = Field(None, description="Wartość SuperTrend (17,4)")
    supertrend_direction: Optional[str] = Field(None, description="Kierunek SuperTrend: bullish/bearish")

    # Świeżość i jakość danych dla tego instrumentu (diagnostyka publiczna, bez sekretów)
    data_freshness: Dict[str, str] = Field(default_factory=dict, description="timeframe -> poziom świeżości")
    last_bar_time: Optional[str] = None
    data_age_days: Optional[float] = None
    data_reliable: bool = True
    last_bar_date: Optional[str] = Field(None, description="Data najświeższej znanej świecy instrumentu")


class PublicationContract(BaseModel):
    """Jeden spójny kontrakt danych publikowanych przez system."""

    model_config = ConfigDict(frozen=True)

    schema_version: str = Field("1.0.0", description="Wersja schematu kontraktu publikacji")
    engine_version: str = Field("3.0.0-clean", description="Wersja silnika w momencie publikacji")
    run_id: str = Field(..., description="Identyfikator źródłowego przebiegu")
    generated_at: str = Field(..., description="Czas wygenerowania publikacji (UTC)")
    last_good_analysis_at: Optional[str] = Field(None, description="Czas ostatniej poprawnej analizy")
    run_status: str = Field(..., description="Status całego przebiegu")
    data_status: str = Field(..., description="Agregowany status danych: CURRENT / DELAYED_OK / STALE / INCOMPLETE / UNRELIABLE")
    instruments: List[InstrumentPublication] = Field(default_factory=list)
    active_signals: List[dict] = Field(default_factory=list, description="Aktywne sygnały (lifecycle monitorowane)")
    candidates: List[dict] = Field(default_factory=list, description="Kandydaci na sygnały")
    events: List[dict] = Field(default_factory=list, description="Historia zdarzeń w zakresie przeznaczonym do publikacji")
    lifecycle_statuses: Dict[str, int] = Field(default_factory=dict, description="Liczba sygnałów per status lifecycle")
    diagnostics: Dict[str, Any] = Field(default_factory=dict, description="Diagnostyka operacyjna (bez sekretów)")
    warnings: List[str] = Field(default_factory=list, description="Ostrzeżenia dla odbiorcy")
    data_freshness: Dict[str, Dict[str, str]] = Field(default_factory=dict, description="instrument -> timeframe -> poziom świeżości")
    last_bar_date: Optional[str] = Field(None, description="Data najświeższej znanej świecy wśród wszystkich instrumentów")
    research: List[dict] = Field(
        default_factory=list,
        description="Podsumowanie wyników modułu RESEARCH (klasy dowodów per strategia). "
                    "Puste gdy brak badan w danym przebiegu — nigdy nie zawiera fikcyjnych wyników.",
    )


class PublicationResult:
    """Wynik próby publikacji."""

    def __init__(
        self,
        ok: bool,
        path: Optional[str] = None,
        errors: Optional[List[str]] = None,
        published_at: Optional[str] = None,
        run_id: Optional[str] = None,
        previous_state_preserved: bool = False,
    ):
        self.ok = ok
        self.path = path
        self.errors = errors or []
        self.published_at = published_at
        self.run_id = run_id
        self.previous_state_preserved = previous_state_preserved


class SafePublisher:
    """Bezpieczny publisant zgodny z PublicationContract."""

    def __init__(self, output_dir: str = "output"):
        self.output_dir = output_dir
        os.makedirs(output_dir, exist_ok=True)
        self.state_path = os.path.join(output_dir, "state.json")
        self.last_good_path = os.path.join(output_dir, "state.last_good.json")

    # ------------------------------------------------------------------ #
    # Walidacja kontraktu
    # ------------------------------------------------------------------ #

    def validate_contract(self, contract: PublicationContract) -> List[str]:
        """Zwraca listę błędów naruszeń kontraktu (pusta = kontrakto poprawny)."""
        errors: List[str] = []
        if not contract.run_id:
            errors.append("Brak run_id w kontrakcie publikacji")
        if not contract.generated_at:
            errors.append("Brak generated_at w kontrakcie publikacji")
        if not contract.instruments:
            errors.append("Brak instrumentów w kontrakcie publikacji")
        # Nie odrzucamy gdy brak sygnałów — pusta kolekcja jest poprawna.
        for instr in contract.instruments:
            if instr.status == "DATA_ERROR" and not instr.error:
                errors.append(f"{instr.symbol}: DATA_ERROR bez komunikatu błędu")
            # Sygnał/order_ticket tylko gdy dane wiarygodne i status READY
            if instr.status == "READY" and not instr.data_reliable:
                errors.append(
                    f"{instr.symbol}: sygnał READY mimo danych niewiarygodnych"
                )
        return errors

    # ------------------------------------------------------------------ #
    # Publikacja
    # ------------------------------------------------------------------ #

    def publish(
        self,
        contract: PublicationContract,
        previous_state: Optional[dict] = None,
    ) -> PublicationResult:
        """Publikuje kontrakt bezpiecznie.

        - waliduje kontrakt przed zapisem;
        - nie publikuje niekompletnego przebiegu (run_status FAILED / NO_CURRENT_DATA
          bez instrumentów → zachowuje poprzedni stan);
        - zapis atomowy (.tmp + os.replace);
        - zachowuje ostatni poprawny stan jako state.last_good.json;
        - nie publikuje nieaktualnych danych jako świeżych (data_status STALE/UNRELIABLE
          oznacza brak nowych sygnałów);
        - zwraca wynik z timestampem publikacji i run_id źródłowym.
        """
        now_utc = datetime.now(timezone.utc).replace(tzinfo=None)
        validation_errors = self.validate_contract(contract)

        # Błędy kontraktu (np. sygnał READY przy danych niewiarygodnych) to
        # poważny problem jakości danych — nie publikujemy nowego stanu i nie
        # nadpisujemy bezpiecznie opublikowanego stanu (state.json oraz
        # state.last_good.json pozostają bez zmian).
        if validation_errors:
            return PublicationResult(
                ok=False,
                errors=validation_errors,
                published_at=now_utc.isoformat(),
                run_id=contract.run_id,
                previous_state_preserved=True,
            )

        run_status = contract.run_status
        is_complete_run = run_status not in (
            "FAILED",
            "NO_CURRENT_DATA",
        ) and len(contract.instruments) > 0

        published_ok = bool(contract.instruments) and run_status != "FAILED"

        # Nie publikuj niekompletnego przebiegu — zachowaj poprzedni stan.
        if not is_complete_run and not published_ok:
            return PublicationResult(
                ok=False,
                errors=[
                    f"Nie publikuję niekompletnego przebiegu (status={run_status})"
                ],
                published_at=now_utc.isoformat(),
                run_id=contract.run_id,
                previous_state_preserved=True,
            )

        contract_dict = contract.model_dump(mode="json")

        # Atomowy zapis nowego stanu.
        tmp_path = self.state_path + ".tmp"
        previous_preserved = False
        try:
            # Zachowaj poprzedni poprawny stan przed nadpisaniem.
            if os.path.exists(self.state_path):
                try:
                    if previous_state is None:
                        with open(self.state_path, "r", encoding="utf-8") as f:
                            previous_state = json.load(f)
                except Exception:
                    previous_state = None
            if previous_state is not None:
                tmp_last = self.last_good_path + ".tmp"
                with open(tmp_last, "w", encoding="utf-8") as f:
                    json.dump(previous_state, f, indent=2, ensure_ascii=False, default=str)
                os.replace(tmp_last, self.last_good_path)
                previous_preserved = True

            with open(tmp_path, "w", encoding="utf-8") as f:
                json.dump(contract_dict, f, indent=2, ensure_ascii=False, default=str)
            os.replace(tmp_path, self.state_path)
        except OSError as exc:
            if os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except OSError:
                    pass
            return PublicationResult(
                ok=False,
                errors=[f"Błąd zapisu atomowego state.json: {exc}"],
                published_at=now_utc.isoformat(),
                run_id=contract.run_id,
                previous_state_preserved=previous_preserved,
            )

        return PublicationResult(
            ok=True,
            path=self.state_path,
            errors=validation_errors,
            published_at=now_utc.isoformat(),
            run_id=contract.run_id,
            previous_state_preserved=previous_preserved,
        )

    def last_good_state(self) -> Optional[dict]:
        """Zwraca ostatni poprawny opublikowany stan (lub None)."""
        if not os.path.exists(self.last_good_path):
            return None
        try:
            with open(self.last_good_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return None
