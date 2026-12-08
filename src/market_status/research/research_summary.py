"""Osobny kontrakt publikacyjny dla podsumowań RESEARCH.

Definiuje lekki model danych (ResearchSummary) przeznaczony wyłącznie dla
frontendu, zapis podsumowania w osobnym pliku, walidację kontraktu przed
zapisem, bezpieczny zapis atomowy i wersjonowanie schematu.

Zasady bezpieczeństwa interpretacji wyników:
- Kontrakt zawiera tylko informacje potrzebne frontendowi — nie kopiuje całej
  bazy eksperymentów ani nie duplikuje obliczeń metryk.
- Rozróżnia klasy jakości dowodów: INSUFFICIENT_DATA, RESEARCH_REQUIRED,
  UNSTABLE, PROMISING, ROBUST, REJECTED. Frontend nie może sam zmienić
  statusu ani przyznać ROBUST bez spełnienia warunków metodologicznych backendu.
- Brak raportu nie jest prezentowany jako strategia odrzucona ani jako brak
  wyników — jest to osobny, czytelny komunikat o braku badania.
"""

from __future__ import annotations

import json
import os
import shutil
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from .contracts_research import EvidenceQualityClass


SCHEMA_VERSION = "1.0.0"
ENGINE_VERSION = "3.0.0-rebuild"
BACKUP_EXT = ".bak"


class ResearchSummary(BaseModel):
    """Podsumowanie RESEARCH przeznaczone dla frontendu (osobny kontrakt).

    Pola ograniczono do tego, co frontend potrzebuje do prezentacji. Wyniki
    metryk i klasyfikacja pochodzą wyłącznie z backendu — frontend ich nie
    przelicza.
    """

    model_config = ConfigDict(frozen=True)

    schema_version: str = Field(SCHEMA_VERSION, description="Wersja schematu kontraktu RESEARCH")
    generated_at: str = Field(..., description="Czas wygenerowania podsumowania (ISO UTC)")
    engine_version: str = Field(ENGINE_VERSION, description="Wersja silnika analitycznego")
    run_id: str = Field(..., description="Identyfikator przebiegu analitycznego")
    report_id: str = Field(..., description="Identyfikator raportu / podsumowania RESEARCH")

    strategy_ids: List[str] = Field(default_factory=list, description="Identyfikatory strategii objętych badaniem")
    status: str = Field(..., description="Status badania: INSUFFICIENT_DATA / RESEARCH_REQUIRED / UNSTABLE / PROMISING / ROBUST / REJECTED")
    evidence_quality: str = Field(..., description="Klasa jakości dowodów (EvidenceQualityClass)")

    sample_size: Dict[str, Any] = Field(default_factory=dict, description="Liczebność próby (n transakcji, obserwacji)")
    period: Dict[str, Any] = Field(default_factory=dict, description="Okres badania (data_start, data_end, walidacja)")
    train_validation_holdout: Dict[str, Any] = Field(default_factory=dict, description="Podział train / validation / holdout")
    walk_forward: bool = Field(False, description="Czy zastosowano walidację walk-forward")

    metrics: Dict[str, Any] = Field(default_factory=dict, description="Podstawowe metryki wydajności (z backendu)")
    data_limitations: List[str] = Field(default_factory=list, description="Informacja o ograniczeniach danych")
    methodological_warnings: List[str] = Field(default_factory=list, description="Ostrzeżenia metodologiczne")


class ResearchSummaryErrorCategory:
    FILE_NOT_FOUND = "FILE_NOT_FOUND"
    INVALID_JSON = "INVALID_JSON"
    INVALID_SCHEMA = "INVALID_SCHEMA"
    UNKNOWN_SCHEMA_VERSION = "UNKNOWN_SCHEMA_VERSION"
    STALE_REPORT = "STALE_REPORT"
    WRITE_ERROR = "WRITE_ERROR"


class ResearchSummaryResult(BaseModel):
    """Wynik odczytu podsumowania RESEARCH przez adapter."""

    model_config = ConfigDict(frozen=True)

    available: bool = Field(False, description="Czy podsumowanie jest dostępne i poprawne")
    summary: Optional[ResearchSummary] = Field(None, description="Sparsowane podsumowanie (gdy available=True)")
    error: Optional[str] = Field(None, description="Komunikat błędu dla użytkownika")
    error_code: Optional[str] = Field(None, description="Kategoria błędu")
    source: Optional[str] = Field(None, description="Źródło danych (plik / brak)")


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(tzinfo=None).isoformat()


def _atomic_save(path: str, data: str) -> None:
    """Zapis atomowy: plik tymczasowy + os.replace, z kopią zapasową poprzedniej wersji."""
    directory = os.path.dirname(os.path.abspath(path))
    if directory:
        os.makedirs(directory, exist_ok=True)
    tmp = path + ".tmp"
    backup = path + BACKUP_EXT
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    if os.path.exists(path):
        if os.path.exists(backup):
            os.remove(backup)
        shutil.copy2(path, backup)
    os.replace(tmp, path)


def _safe_load_json(path: str) -> Optional[Any]:
    if not os.path.exists(path):
        return None
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError, UnicodeDecodeError):
        backup = path + BACKUP_EXT
        if os.path.exists(backup):
            try:
                with open(backup, "r", encoding="utf-8") as f:
                    return json.load(f)
            except (json.JSONDecodeError, OSError, UnicodeDecodeError):
                pass
        return None


def validate_research_summary(raw: dict) -> List[str]:
    """Waliduje surowy słownik podsumowania RESEARCH przed zapisem.

    Zwraca listę komunikatów błędów (pusta gdy poprawne). Sprawdza wersję
    schematu i wymagane pola, nie dopuszczając nieznanej wersji.
    """
    errors: List[str] = []
    if not isinstance(raw, dict):
        errors.append("Podsumowanie RESEARCH musi być obiektem JSON")
        return errors

    version = raw.get("schema_version")
    if version is None:
        errors.append("Brak pola schema_version w podsumowaniu RESEARCH")
    elif version != SCHEMA_VERSION:
        errors.append(
            f"Nieznana wersja schematu RESEARCH: {version} (oczekiwano {SCHEMA_VERSION})"
        )

    for field in ("generated_at", "engine_version", "run_id", "report_id", "status", "evidence_quality"):
        if raw.get(field) in (None, ""):
            errors.append(f"Brak wymaganego pola: {field}")

    valid_statuses = {
        EvidenceQualityClass.INSUFFICIENT_DATA,
        EvidenceQualityClass.RESEARCH_REQUIRED,
        EvidenceQualityClass.UNSTABLE,
        EvidenceQualityClass.PROMISING,
        EvidenceQualityClass.ROBUST,
        EvidenceQualityClass.REJECTED,
    }
    if raw.get("status") and raw["status"] not in valid_statuses:
        errors.append(
            f"Nieprawidłowy status badania: {raw.get('status')} "
            f"(dozwolone: {', '.join(sorted(valid_statuses))})"
        )

    return errors


def publish_research_summary(
    summary: ResearchSummary,
    output_dir: str = "output",
    filename: str = "research_summary.json",
) -> dict:
    """Zapisuje podsumowanie RESEARCH w osobnym pliku (zapis atomowy, walidacja).

    Zwraca dict: {"ok": bool, "path": str|None, "error": str|None}.
    Zapis jest atomowy i odporny na przerwanie.
    """
    result = {"ok": False, "path": None, "error": None}
    try:
        raw = summary.model_dump(mode="json")
    except ValidationError as exc:
        result["error"] = f"Błąd walidacji modelu RESEARCH: {exc}"
        return result

    validation_errors = validate_research_summary(raw)
    if validation_errors:
        result["error"] = "Walidacja kontraktu RESEARCH nieudana: " + "; ".join(validation_errors)
        return result

    path = os.path.join(output_dir, filename)
    try:
        _atomic_save(path, json.dumps(raw, indent=2, ensure_ascii=False))
        result["ok"] = True
        result["path"] = path
    except OSError as exc:
        result["error"] = f"Błąd zapisu podsumowania RESEARCH: {exc}"
        result["path"] = path
    return result


def load_research_summary(
    output_dir: str = "output",
    filename: str = "research_summary.json",
    max_age_days: Optional[float] = None,
) -> ResearchSummaryResult:
    """Wczytuje i waliduje podsumowanie RESEARCH.

    Obsługuje: brak pliku, uszkodzony JSON, nieznaną wersję schematu,
    nieaktualny raport (max_age_days), poprawny raport.
    """
    path = os.path.join(output_dir, filename)

    if not os.path.exists(path):
        return ResearchSummaryResult(
            source=path,
            available=False,
            error="Nie wykonano jeszcze badania RESEARCH — brak raportu podsumowującego.",
            error_code=ResearchSummaryErrorCategory.FILE_NOT_FOUND,
        )

    raw = _safe_load_json(path)
    if raw is None:
        return ResearchSummaryResult(
            source=path,
            available=False,
            error="Plik podsumowania RESEARCH jest uszkodzony i nie można go odczytać.",
            error_code=ResearchSummaryErrorCategory.INVALID_JSON,
        )

    version = raw.get("schema_version")
    if version is None:
        return ResearchSummaryResult(
            source=path,
            available=False,
            error="Podsumowanie RESEARCH nie zawiera wersji schematu.",
            error_code=ResearchSummaryErrorCategory.INVALID_SCHEMA,
        )
    if version != SCHEMA_VERSION:
        return ResearchSummaryResult(
            source=path,
            available=False,
            error=(
                f"Nieobsługiwana wersja schematu RESEARCH: {version} "
                f"(oczekiwano {SCHEMA_VERSION})."
            ),
            error_code=ResearchSummaryErrorCategory.UNKNOWN_SCHEMA_VERSION,
        )

    validation_errors = validate_research_summary(raw)
    if validation_errors:
        return ResearchSummaryResult(
            source=path,
            available=False,
            error="Kontrakt RESEARCH nie przeszedł walidacji: " + "; ".join(validation_errors),
            error_code=ResearchSummaryErrorCategory.INVALID_SCHEMA,
        )

    if max_age_days is not None:
        generated_at = raw.get("generated_at")
        if generated_at:
            try:
                gen_dt = datetime.fromisoformat(str(generated_at))
                age = (
                    datetime.now(timezone.utc).replace(tzinfo=None) - gen_dt.replace(tzinfo=None)
                ).total_seconds() / 86400.0
                if age > max_age_days:
                    return ResearchSummaryResult(
                        source=path,
                        available=False,
                        error=(
                            f"Raport RESEARCH jest nieaktualny (wygenerowany {generated_at}, "
                            f"wiek {age:.1f} dni > limit {max_age_days} dni)."
                        ),
                        error_code=ResearchSummaryErrorCategory.STALE_REPORT,
                    )
            except ValueError:
                pass

    try:
        summary = ResearchSummary(**raw)
    except ValidationError as exc:
        return ResearchSummaryResult(
            source=path,
            available=False,
            error=f"Błąd parsowania podsumowania RESEARCH: {exc}",
            error_code=ResearchSummaryErrorCategory.INVALID_SCHEMA,
        )

    return ResearchSummaryResult(
        source=path,
        available=True,
        summary=summary,
        error=None,
        error_code=None,
    )