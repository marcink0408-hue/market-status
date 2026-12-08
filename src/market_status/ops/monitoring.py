"""Monitoring i alerty operacyjne (KROK 7, punkt 5).

Centralny monitoring przechwytywa zdarzenia operacyjne i wystawia alerty:
- brak uruchomienia w oczekiwanym oknie;
- nieudany / częściowy przebieg;
- brak świeżych danych;
- błędy dostawcy, zapisu i publikacji;
- powtarzające się błędy instrumentu;
- brak aktualizacji stanu sygnałów;
- niezgodność kontraktu publikacji.

Alerty są deduplikowane i objęte rate-limitingiem (nie wysyłamy alertu o
każdym drobnym ostrzeżeniu). Telegram jest opcjonalnym kanałem — brak jego
konfiguracji nie blokuje działania systemu. Wysyłka używa wyłącznie
biblioteki standardowej (urllib), bez nowych zależności.
"""

from __future__ import annotations

import json
import os
import threading
from dataclasses import dataclass, field
from datetime import datetime, timezone, timedelta
from typing import Optional, Dict, List
from urllib import request as urllib_request
from urllib.error import URLError, HTTPError


class AlertLevel:
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


class AlertType:
    MISSED_RUN = "MISSED_RUN"
    RUN_FAILED = "RUN_FAILED"
    RUN_PARTIAL = "RUN_PARTIAL"
    NO_FRESH_DATA = "NO_FRESH_DATA"
    PROVIDER_ERROR = "PROVIDER_ERROR"
    SAVE_ERROR = "SAVE_ERROR"
    PUBLISH_ERROR = "PUBLISH_ERROR"
    REPEATED_INSTRUMENT_ERROR = "REPEATED_INSTRUMENT_ERROR"
    NO_SIGNAL_STATE_UPDATE = "NO_SIGNAL_STATE_UPDATE"
    CONTRACT_MISMATCH = "CONTRACT_MISMATCH"


@dataclass
class Alert:
    """Pojedynczy alert operacyjny."""

    alert_id: str
    alert_type: str
    level: str
    instrument: Optional[str]
    stage: Optional[str]
    run_id: Optional[str]
    occurred_at: str
    description: str
    published_ok: bool = False
    dedup_key: str = ""

    def to_dict(self) -> dict:
        return {
            "alert_id": self.alert_id,
            "alert_type": self.alert_type,
            "level": self.level,
            "instrument": self.instrument,
            "stage": self.stage,
            "run_id": self.run_id,
            "occurred_at": self.occurred_at,
            "description": self.description,
            "published_ok": self.published_ok,
            "dedup_key": self.dedup_key,
        }


class TelegramChannel:
    """Opcjonalny kanał powiadomień przez Telegrama (Bot API, urllib).

    Nie wymaga nowych zależności. Brak tokena/czatu = kanał milcząco
    niedostępny (nie blokuje głównego przebiegu).
    """

    TELEGRAM_API = "https://api.telegram.org/bot{token}/sendMessage"

    def __init__(self, bot_token: Optional[str], chat_id: Optional[str]):
        self.bot_token = bot_token
        self.chat_id = chat_id

    @property
    def available(self) -> bool:
        return bool(self.bot_token and self.chat_id)

    def send(self, text: str) -> bool:
        if not self.available:
            return False
        url = self.TELEGRAM_API.format(token=self.bot_token)
        payload = json.dumps({
            "chat_id": self.chat_id,
            "text": text,
            "parse_mode": "HTML",
            "disable_web_page_preview": True,
        }).encode("utf-8")
        req = urllib_request.Request(
            url,
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib_request.urlopen(req, timeout=10) as resp:
                return resp.status == 200
        except (URLError, HTTPError, OSError):
            return False


class AlertManager:
    """Centralny menedżer alertów z deduplikacją i rate-limitingiem.

    Dedykacja: alert o tym samym dedup_key jest wysyłany nie rzadziej niż
    co min_interval_seconds. Aktywne alerty przechowywane są w pamięci
    (proces uruchamiany najczęściej raz na cykl; w CI można je przesłać
    dalej przez artefakty/logi).
    """

    def __init__(
        self,
        telegram_bot_token: Optional[str] = None,
        telegram_chat_id: Optional[str] = None,
        min_interval_seconds: int = 300,
        max_alerts_memory: int = 500,
    ):
        self._telegram = TelegramChannel(telegram_bot_token, telegram_chat_id)
        self._min_interval = min_interval_seconds
        self._max_alerts = max_alerts_memory
        self._lock = threading.RLock()
        self._alerts: List[Alert] = []
        self._last_sent: Dict[str, datetime] = {}  # dedup_key -> czas wysłania

    # ------------------------------------------------------------------ #
    # Główne wejście
    # ------------------------------------------------------------------ #

    def raise_alert(
        self,
        alert_type: str,
        description: str,
        level: str = AlertLevel.ERROR,
        instrument: Optional[str] = None,
        stage: Optional[str] = None,
        run_id: Optional[str] = None,
        published_ok: bool = False,
        dedup_key: Optional[str] = None,
        force: bool = False,
    ) -> Alert:
        """Zgłasza alert. Zwraca obiekt Alert (zawsze rejestrowany lokalnie).

        Gdy dedup/rate-limiting blokuje wysłanie, alert nadal jest
        rejestrowany w _alerts, ale nie jest wysyłany przez kanały.
        """
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        dedup_key = dedup_key or f"{alert_type}:{instrument or '-'}:{stage or '-'}"

        alert = Alert(
            alert_id=f"{alert_type}:{now.isoformat()}:{instrument or '-'}",
            alert_type=alert_type,
            level=level,
            instrument=instrument,
            stage=stage,
            run_id=run_id,
            occurred_at=now.isoformat(),
            description=description,
            published_ok=published_ok,
            dedup_key=dedup_key,
        )

        with self._lock:
            self._alerts.append(alert)
            if len(self._alerts) > self._max_alerts:
                self._alerts = self._alerts[-self._max_alerts:]

            should_send = force or self._may_send(dedup_key, now)
            if should_send:
                self._last_sent[dedup_key] = now
                self._emit(alert)

        return alert

    def _may_send(self, dedup_key: str, now: datetime) -> bool:
        last = self._last_sent.get(dedup_key)
        if last is None:
            return True
        return (now - last).total_seconds() >= self._min_interval

    # ------------------------------------------------------------------ #
    # Kanały wyjścia
    # ------------------------------------------------------------------ #

    def _emit(self, alert: Alert) -> None:
        """Wysyła alert przez wszystkie dostępne kanały (log + opcjonalny Telegram)."""
        self._emit_log(alert)
        self._emit_telegram(alert)

    @staticmethod
    def _emit_log(alert: Alert) -> None:
        """Wypisuje alert do stdout/stderr (łapane przez logi GitHub Actions)."""
        tag = f"[{alert.level.upper()}]"
        line = (
            f"ALERT {tag} {alert.alert_type} | "
            f"run={alert.run_id or '-'} | "
            f"instrument={alert.instrument or '-'} | "
            f"stage={alert.stage or '-'} | "
            f"published_ok={alert.published_ok} | "
            f"{alert.description} | "
            f"{alert.occurred_at}Z"
        )
        print(line, flush=True)

    def _emit_telegram(self, alert: Alert) -> None:
        """Wysyła alert na Telegrama, tylko gdy kanał skonfigurowany.

        Brak konfiguracji lub błąd wysyłki nie podnoszą wyjątku.
        """
        if not self._telegram.available:
            return
        text = (
            f"<b>Market Status — alert</b>\n"
            f"Typ: {alert.alert_type}\n"
            f"Poziom: {alert.level.upper()}\n"
            f"Czas: {alert.occurred_at} UTC\n"
            f"Przebieg: {alert.run_id or '—'}\n"
            f"Instrument: {alert.instrument or '—'}\n"
            f"Etap: {alert.stage or '—'}\n"
            f"Opublikowano poprawnie: {'tak' if alert.published_ok else 'nie'}\n"
            f"{alert.description}"
        )
        try:
            self._telegram.send(text)
        except Exception:
            # Nigdy nie pozwól, by kanał powiadomień zepsuł przebieg.
            pass

    # ------------------------------------------------------------------ #
    # Odczyt i diagnostyka
    # ------------------------------------------------------------------ #

    def active_alerts(self) -> List[dict]:
        return [a.to_dict() for a in self._alerts]

    def errors_only(self) -> List[dict]:
        return [a.to_dict() for a in self._alerts if a.level in (AlertLevel.ERROR, AlertLevel.CRITICAL)]

    def diagnostics(self) -> dict:
        with self._lock:
            by_type: Dict[str, int] = {}
            by_level: Dict[str, int] = {}
            for a in self._alerts:
                by_type[a.alert_type] = by_type.get(a.alert_type, 0) + 1
                by_level[a.level] = by_level.get(a.level, 0) + 1
            return {
                "total_alerts": len(self._alerts),
                "by_type": by_type,
                "by_level": by_level,
                "telegram_available": self._telegram.available,
                "min_interval_seconds": self._min_interval,
            }
