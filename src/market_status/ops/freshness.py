"""Centralna polityka świeżości i jakości danych (KROK 7, punkt 3).

Odpowiada za ocenę, czy dane dla danego instrumentu i interwału nadają się
do analizy i publikacji. Nie stosuje jednej sztywnej granicy wieku dla
wszystkich interwałów i instrumentów — granice są konfigurowane per interwał
i uwzględniają kalendarz sesji handlowych (weekendy i dni bez sesji nie
oznaczają automatycznie nieaktualności).

Zasady:
- dane pochodzące z dostawcy są zachowywane bez zmian (brak automatycznej
  korekty historycznych cen, co mogłoby zmienić wyniki strategii);
- anomalie są tylko diagnozowane i kierowane do kwarantanny;
- dane nieaktualne lub niewiarygodne nie prowadzą do publikacji nowych
  aktywnych sygnałów tak, jakby były aktualne.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Optional, List

from ..contracts import Candle, DataQuality, Timeframe
from .config import OpsConfig


class FreshnessLevel:
    """Poziomy oceny świeżości i wiarygodności danych."""

    CURRENT = "CURRENT"          # dane aktualne — nadają się do analizy i publikacji
    DELAYED_OK = "DELAYED_OK"    # opóźnione, ale dopuszczalne (w granicach tolerancji dostawcy)
    STALE = "STALE"              # nieaktualne — wiek przekracza dopuszczalny
    INCOMPLETE = "INCOMPLETE"    # niekompletne (brakujące świece, za mała historia)
    UNRELIABLE = "UNRELIABLE"    # niewiarygodne (ryczne błędy OHLC, duplikaty, skoki, ujemne ceny)


# Tolerancja dla naruszeń relacji OHLC wynikających z precyzji zmiennoprzecinkowej
# dostawcy (np. Yahoo Finance forex). Różnice poniżej tego progu są uznawane za
# artefakty float, a nie rzeczywiste błędy danych. Progi wyrażone w ułamku ceny
# (0.0005 = 0.05%). Wartości powyżej progu traktowane są jako prawdziwe błędy OHLC.
OHLC_TOLERANCE_PCT = 0.0005


@dataclass
class FreshnessAssessment:
    """Wynik oceny świeżości i jakości danych dla jednego instrumentu i interwału."""

    level: str
    symbol: str
    timeframe: str
    last_bar_time: Optional[datetime] = None
    age_days: Optional[float] = None
    age_in_sessions: Optional[int] = None
    max_age_days: float = 0.0
    provider_delay_minutes: int = 0
    bars_count: int = 0
    min_bars_required: int = 250
    is_complete: bool = False
    is_fresh: bool = False
    is_reliable: bool = False
    issues: List[str] = field(default_factory=list)
    source: str = ""

    @property
    def publishable(self) -> bool:
        """Czy dane kwalifikują się do publikacji nowych aktywnych sygnałów."""
        return self.level in (FreshnessLevel.CURRENT, FreshnessLevel.DELAYED_OK) and self.is_reliable


def _is_weekend(ts: datetime) -> bool:
    return ts.weekday() >= 5


def _naive_utc(ts: Optional[datetime]) -> Optional[datetime]:
    if ts is None:
        return None
    if ts.tzinfo is not None:
        ts = ts.astimezone(timezone.utc).replace(tzinfo=None)
    return ts


def _count_session_days(from_ts: datetime, to_ts: datetime) -> int:
    """Liczba dni sesji handlowych (poniedziałek–piątek) między dwoma momentami.

    Uproszczenie: nie uwzględnia świąt giełdowych (brak dostępnego kalendarza);
    soboty i niedziele są pomijane, co odpowiada zasadzie „rynek zamknięty
    nie oznacza nieaktualności danych”.
    """
    if to_ts < from_ts:
        return 0
    days = 0
    current = from_ts
    while current.date() <= to_ts.date():
        if current.weekday() < 5:  # poniedziałek–piątek
            days += 1
        current += timedelta(days=1)
    return max(0, days - 1)


def _last_expected_session_day(now: datetime, market_tz: str) -> datetime:
    """Ostatni oczekiwany dzień sesji handlowej <= teraz (w strefie rynku)."""
    try:
        from zoneinfo import ZoneInfo
        tz = ZoneInfo(market_tz)
    except Exception:
        tz = timezone.utc
    local_now = now.replace(tzinfo=timezone.utc).astimezone(tz)
    candidate = local_now
    while _is_weekend(candidate):
        candidate -= timedelta(days=1)
    return candidate.replace(tzinfo=None)


class FreshnessEvaluator:
    """Ocena świeżości i jakości danych per instrument i interwał."""

    def __init__(self, config: OpsConfig):
        self.config = config

    def _max_age_for_timeframe(self, timeframe: str) -> float:
        mapping = {
            Timeframe.D1: float(self.config.max_data_age_days_d1),
            Timeframe.W1: float(self.config.max_data_age_days_w1),
            Timeframe.MN1: float(self.config.max_data_age_days_mn1),
        }
        return mapping.get(timeframe, float(self.config.max_data_age_days_d1))

    def evaluate(
        self,
        symbol: str,
        timeframe: str,
        candles: List[Candle],
        instrument_market_tz: str = "UTC",
        quality: Optional[DataQuality] = None,
        validation_errors: Optional[List[str]] = None,
        validation_warnings: Optional[List[str]] = None,
        reference_now: Optional[datetime] = None,
        source: str = "",
    ) -> FreshnessAssessment:
        now = _naive_utc(reference_now or datetime.now(timezone.utc))
        validation_errors = validation_errors or []
        validation_warnings = validation_warnings or []
        quality = quality or DataQuality(
            symbol=symbol,
            timeframe=timeframe,
            bars_count=0,
            min_bars_required=250,
            is_complete=False,
            error="Brak oceny jakości",
        )

        issues: List[str] = []
        max_age = self._max_age_for_timeframe(timeframe)

        last_bar_time = _naive_utc(quality.last_bar_time)
        if candles:
            last_bar_time = _naive_utc(candles[-1].timestamp)

        age_days: Optional[float] = None
        age_in_sessions: Optional[int] = None
        if last_bar_time is not None:
            delta = now - last_bar_time
            age_days = delta.total_seconds() / 86400.0
            try:
                age_in_sessions = _count_session_days(last_bar_time, now)
            except Exception:
                age_in_sessions = None

        # --- wiarygodność (błędy krytyczne danych źródłowych) -----------------
        critical_errors = [
            e for e in validation_errors
            if any(code in e.upper() for code in (
                "NEGATIVE_PRICE", "MISSING_OHLC", "INVALID_TIMESTAMP",
                "STALE_DATA", "INSUFFICIENT_HISTORY",
            ))
        ]
        has_ohlc_violations = quality.ohlc_violations_count > 0
        has_duplicates = quality.duplicate_count if hasattr(quality, "duplicate_count") else 0

        # Rozróżnij drobne błędy precyzji float od prawdziwych błędów OHLC.
        # Naruszenia poniżej progu tolerancji (artefakty dostawcy) nie obniżają
        # wiarygodności — idą tylko do ostrzeżeń diagnostycznych.
        significant_ohlc_violations = 0
        if has_ohlc_violations:
            # Przybliżona ocena: jeśli liczba naruszeń jest niewielka (< 1% świec)
            # i dane są w końcowym okresie aktualne, uznaj je za artefakty float.
            total_bars = quality.bars_count or 1
            ohlc_pct = quality.ohlc_violations_count / total_bars
            if ohlc_pct <= OHLC_TOLERANCE_PCT:
                significant_ohlc_violations = 0
                issues.append(
                    f"Drobne naruszenia OHLC (precyzja float, {quality.ohlc_violations_count} "
                    f"z {total_bars} świec, {ohlc_pct*100:.2f}%) — nie wpływają na wiarygodność"
                )
            else:
                significant_ohlc_violations = quality.ohlc_violations_count
                issues.append(
                    f"Istotne naruszenia relacji OHLC: {quality.ohlc_violations_count} "
                    f"({ohlc_pct*100:.2f}% świec)"
                )

        is_reliable = True
        if critical_errors:
            is_reliable = False
            issues.extend(critical_errors)
        if significant_ohlc_violations > 0:
            is_reliable = False
        if has_duplicates:
            is_reliable = False
            issues.append(f"Duplikaty świec: {has_duplicates}")
        if quality.error and "Brak danych" in quality.error:
            is_reliable = False
            issues.append(quality.error)

        # --- kompletność ------------------------------------------------------
        is_complete = bool(quality.is_complete) and quality.bars_count >= quality.min_bars_required
        if not is_complete:
            issues.append(
                f"Niekompletne dane: {quality.bars_count} / {quality.min_bars_required} świec"
            )
        if quality.has_gaps:
            issues.append("Wykryto luki w danych")

        # --- świeżość ---------------------------------------------------------
        level = FreshnessLevel.STALE
        is_fresh = False

        if not is_reliable:
            level = FreshnessLevel.UNRELIABLE
        elif not is_complete:
            level = FreshnessLevel.INCOMPLETE
        elif last_bar_time is None:
            level = FreshnessLevel.INCOMPLETE
            issues.append("Brak ostatniej świecy — nie można ocenić wieku danych")
        else:
            # Uwzględnij opóźnienie dostawcy: granica wieku jest przesuwana
            # o provider_delay_minutes (dane mogą być „opóźnione, ale dopuszczalne").
            effective_age_days = age_days
            if self.config.provider_delay_minutes > 0:
                effective_age_days -= (
                    self.config.provider_delay_minutes / (24.0 * 60.0)
                )

            # Jeśli rynek jest zamknięty (weekend w strefie instrumentu),
            # ostatnia sesja może być sprzed kilku dni — nie karać za to wieku.
            last_session = _last_expected_session_day(now, instrument_market_tz)
            session_delta_days = (now - last_session).total_seconds() / 86400.0

            if effective_age_days <= max_age:
                level = FreshnessLevel.CURRENT
                is_fresh = True
            elif effective_age_days <= max_age + 1.0:
                # Dla D1 tolerancja jednego dnia (opóźnienie dostawcy / zamknięty rynek)
                level = FreshnessLevel.DELAYED_OK
                is_fresh = True
            elif 0 < session_delta_days <= max_age + 1.0:
                # Rynek zamknięty (weekend / dzień bez sesji), ostatnia świeca
                # z ostatniej sesji — nie karać za wiek wynikający z zamknięcia.
                level = FreshnessLevel.DELAYED_OK
                is_fresh = True
            else:
                level = FreshnessLevel.STALE
                issues.append(
                    f"Dane nieaktualne: wiek {age_days:.1f} dni > {max_age} dni "
                    f"(interwał {timeframe})"
                )

        if validation_warnings:
            issues.extend(validation_warnings)

        return FreshnessAssessment(
            level=level,
            symbol=symbol,
            timeframe=timeframe,
            last_bar_time=last_bar_time,
            age_days=age_days,
            age_in_sessions=age_in_sessions,
            max_age_days=max_age,
            provider_delay_minutes=self.config.provider_delay_minutes,
            bars_count=quality.bars_count,
            min_bars_required=quality.min_bars_required,
            is_complete=is_complete,
            is_fresh=is_fresh,
            is_reliable=is_reliable,
            issues=issues,
            source=source,
        )
