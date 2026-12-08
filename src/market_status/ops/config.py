"""Konfiguracja i sekrety warstwy operacyjnej.

Wszystkie wartości są czytane wyłącznie ze zmiennych środowiskowych
(GitHub Secrets w środowisku CI). Sekrety nigdy nie trafiają do repozytorium.
Opcjonalne integracje (np. Telegram) nie blokują głównego przebiegu — ich
brak jest tylko diagnozowany, nie zgłaszany jako błąd krytyczny.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Optional, List

# ---------------------------------------------------------------------------
# Zmienne środowiskowe — nazwy
# ---------------------------------------------------------------------------

ENV_DATA_DIR = "MARKET_STATUS_DATA_DIR"
ENV_OUTPUT_DIR = "MARKET_STATUS_OUTPUT_DIR"
ENV_STATE_DIR = "MARKET_STATUS_STATE_DIR"
ENV_CACHE_DIR = "MARKET_STATUS_CACHE_DIR"
ENV_RUNS_DIR = "MARKET_STATUS_RUNS_DIR"

ENV_RUN_ID = "MARKET_STATUS_RUN_ID"          # opcjonalne: idempotentne powtórzenie przebiegu
ENV_RUN_TIMEOUT_SECONDS = "MARKET_STATUS_RUN_TIMEOUT_SECONDS"
ENV_MAX_RETRIES = "MARKET_STATUS_MAX_RETRIES"
ENV_RETRY_BACKOFF_SECONDS = "MARKET_STATUS_RETRY_BACKOFF_SECONDS"

ENV_MAX_DATA_AGE_D1 = "MARKET_STATUS_MAX_DATA_AGE_DAYS_D1"
ENV_MAX_DATA_AGE_H4 = "MARKET_STATUS_MAX_DATA_AGE_DAYS_H4"
ENV_MAX_DATA_AGE_H1 = "MARKET_STATUS_MAX_DATA_AGE_DAYS_H1"
ENV_PROVIDER_DELAY_MINUTES = "MARKET_STATUS_PROVIDER_DELAY_MINUTES"

ENV_TELEGRAM_BOT_TOKEN = "TELEGRAM_BOT_TOKEN"
ENV_TELEGRAM_CHAT_ID = "TELEGRAM_CHAT_ID"

ENV_EXPECTED_RUN_HOUR_UTC = "MARKET_STATUS_EXPECTED_RUN_HOUR_UTC"
ENV_EXPECTED_RUN_DAYS_UTC = "MARKET_STATUS_EXPECTED_RUN_DAYS_UTC"  # np. "1-5"

ENV_RUN_HISTORY_RETENTION = "MARKET_STATUS_RUN_HISTORY_RETENTION"

# ---------------------------------------------------------------------------
# Domyślne wartości bezpieczne (nie są danymi uwierzytelniającymi)
# ---------------------------------------------------------------------------

DEFAULT_DATA_DIR = "data"
DEFAULT_OUTPUT_DIR = "output"
DEFAULT_STATE_DIR = "state"
DEFAULT_CACHE_DIR = "data_cache"
DEFAULT_RUNS_DIR = "state/runs"

DEFAULT_RUN_TIMEOUT_SECONDS = 900      # 15 min na cały cykl (limity GH Actions)
DEFAULT_MAX_RETRIES = 3
DEFAULT_RETRY_BACKOFF_SECONDS = 10

DEFAULT_MAX_DATA_AGE_DAYS_D1 = 4
DEFAULT_MAX_DATA_AGE_DAYS_H4 = 1
DEFAULT_MAX_DATA_AGE_DAYS_H1 = 0.25    # 6 godziny
DEFAULT_PROVIDER_DELAY_MINUTES = 60

DEFAULT_RUN_HISTORY_RETENTION = 100    # liczba przechowywanych raportów przebiegów


def _env_str(name: str, default: Optional[str] = None) -> Optional[str]:
    value = os.environ.get(name)
    if value is None or value == "":
        return default
    return value


def _env_int(name: str, default: int) -> int:
    raw = _env_str(name)
    if raw is None:
        return default
    try:
        return int(raw)
    except ValueError:
        return default


def _env_float(name: str, default: float) -> float:
    raw = _env_str(name)
    if raw is None:
        return default
    try:
        return float(raw)
    except ValueError:
        return default


def _env_bool(name: str, default: bool = False) -> bool:
    raw = _env_str(name)
    if raw is None:
        return default
    return raw.strip().lower() in ("1", "true", "yes", "on")


def _env_list(name: str) -> List[str]:
    raw = _env_str(name)
    if not raw:
        return []
    return [item.strip() for item in raw.split(",") if item.strip()]


@dataclass
class OpsConfig:
    """Konfiguracja operacyjna odczytana ze zmiennych środowiskowych.

    Nie zawiera żadnych domyślnych fikcyjnych tokenów ani haseł.
    Brak opcjonalnych sekretów (Telegram) jest sygnalizowany przez
    diagnostykę, ale nie przerywa działania.
    """

    # Katalogi
    data_dir: str = DEFAULT_DATA_DIR
    output_dir: str = DEFAULT_OUTPUT_DIR
    state_dir: str = DEFAULT_STATE_DIR
    cache_dir: str = DEFAULT_CACHE_DIR
    runs_dir: str = DEFAULT_RUNS_DIR

    # Idempotencja i timeouty
    run_id: Optional[str] = None
    run_timeout_seconds: int = DEFAULT_RUN_TIMEOUT_SECONDS
    max_retries: int = DEFAULT_MAX_RETRIES
    retry_backoff_seconds: int = DEFAULT_RETRY_BACKOFF_SECONDS

    # Świeżość danych (per interwał, nie jedna sztywna granica)
    max_data_age_days_d1: int = DEFAULT_MAX_DATA_AGE_DAYS_D1
    max_data_age_days_h4: int = DEFAULT_MAX_DATA_AGE_DAYS_H4
    max_data_age_days_h1: float = DEFAULT_MAX_DATA_AGE_DAYS_H1
    provider_delay_minutes: int = DEFAULT_PROVIDER_DELAY_MINUTES

    # Telegram — opcjonalny kanał powiadomień (brak nie blokuje systemu)
    telegram_bot_token: Optional[str] = None
    telegram_chat_id: Optional[str] = None

    # Okno harmonogramu (diagnostyka "brak uruchomienia w oczekiwanym oknie")
    expected_run_hour_utc: Optional[int] = None
    expected_run_days_utc: List[str] = field(default_factory=list)

    # Retencja historii przebiegów
    run_history_retention: int = DEFAULT_RUN_HISTORY_RETENTION

    # ------------------------------------------------------------------
    # Diagnostyka konfiguracji
    # ------------------------------------------------------------------

    def missing_optional_secrets(self) -> List[str]:
        """Zwraca nazwy opcjonalnych sekretów, które nie są skonfigurowane.

        Ich brak nie blokuje działania — tylko uniemożliwia odpowiednie
        kanały powiadomień.
        """
        missing: List[str] = []
        if not self.telegram_bot_token or not self.telegram_chat_id:
            missing.append("TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID")
        return missing

    def configuration_report(self) -> dict:
        """Czytelna diagnostyka konfiguracji (bez ujawniania sekretów)."""
        return {
            "data_dir": self.data_dir,
            "output_dir": self.output_dir,
            "state_dir": self.state_dir,
            "cache_dir": self.cache_dir,
            "runs_dir": self.runs_dir,
            "run_id": self.run_id,
            "run_timeout_seconds": self.run_timeout_seconds,
            "max_retries": self.max_retries,
            "retry_backoff_seconds": self.retry_backoff_seconds,
            "max_data_age_days": {
                "D1": self.max_data_age_days_d1,
                "H4": self.max_data_age_days_h4,
                "H1": self.max_data_age_days_h1,
            },
            "provider_delay_minutes": self.provider_delay_minutes,
            "telegram_configured": bool(self.telegram_bot_token and self.telegram_chat_id),
            "expected_run_window": {
                "hour_utc": self.expected_run_hour_utc,
                "days_utc": self.expected_run_days_utc,
            },
            "run_history_retention": self.run_history_retention,
            "missing_optional_secrets": self.missing_optional_secrets(),
        }

    def ensure_directories(self) -> List[str]:
        """Tworzy katalogi robocze jeśli nie istnieją. Zwraca listę utworzonych."""
        created: List[str] = []
        for path in (self.output_dir, self.state_dir, self.cache_dir, self.runs_dir):
            try:
                os.makedirs(path, exist_ok=True)
                created.append(path)
            except OSError:
                pass  # katalog już istnieje lub brak uprawnień — obsłużone wyżej
        return created


def load_config() -> OpsConfig:
    """Wczytuje konfigurację ze zmiennych środowiskowych z bezpiecznymi domyślnymi."""
    return OpsConfig(
        data_dir=_env_str(ENV_DATA_DIR, DEFAULT_DATA_DIR),
        output_dir=_env_str(ENV_OUTPUT_DIR, DEFAULT_OUTPUT_DIR),
        state_dir=_env_str(ENV_STATE_DIR, DEFAULT_STATE_DIR),
        cache_dir=_env_str(ENV_CACHE_DIR, DEFAULT_CACHE_DIR),
        runs_dir=_env_str(ENV_RUNS_DIR, DEFAULT_RUNS_DIR),
        run_id=_env_str(ENV_RUN_ID),
        run_timeout_seconds=_env_int(ENV_RUN_TIMEOUT_SECONDS, DEFAULT_RUN_TIMEOUT_SECONDS),
        max_retries=_env_int(ENV_MAX_RETRIES, DEFAULT_MAX_RETRIES),
        retry_backoff_seconds=_env_int(ENV_RETRY_BACKOFF_SECONDS, DEFAULT_RETRY_BACKOFF_SECONDS),
        max_data_age_days_d1=_env_int(ENV_MAX_DATA_AGE_D1, DEFAULT_MAX_DATA_AGE_DAYS_D1),
        max_data_age_days_h4=_env_int(ENV_MAX_DATA_AGE_H4, DEFAULT_MAX_DATA_AGE_DAYS_H4),
        max_data_age_days_h1=_env_float(ENV_MAX_DATA_AGE_H1, DEFAULT_MAX_DATA_AGE_DAYS_H1),
        provider_delay_minutes=_env_int(ENV_PROVIDER_DELAY_MINUTES, DEFAULT_PROVIDER_DELAY_MINUTES),
        telegram_bot_token=_env_str(ENV_TELEGRAM_BOT_TOKEN),
        telegram_chat_id=_env_str(ENV_TELEGRAM_CHAT_ID),
        expected_run_hour_utc=_env_int(ENV_EXPECTED_RUN_HOUR_UTC, -1)
        if _env_str(ENV_EXPECTED_RUN_HOUR_UTC) is not None
        else None,
        expected_run_days_utc=_env_list(ENV_EXPECTED_RUN_DAYS_UTC),
        run_history_retention=_env_int(ENV_RUN_HISTORY_RETENTION, DEFAULT_RUN_HISTORY_RETENTION),
    )
