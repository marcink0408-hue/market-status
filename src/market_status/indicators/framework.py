"""Wspólna warstwa obliczania wskaźników — rebuild 3.0.

Umożliwia deklarowanie wymaganych danych, jednolite wywoływanie obliczeń,
przechowywanie wyników, parametryzację, obsługę niewystarczającej historii
oraz unikanie wielokrotnego obliczania tych samych wartości w jednym przebiegu
(cache per przebieg kluczowany nazwą wskaźnika, interwałem i parametrami).

Implementacje wskaźników są przyczynowe (tylko dane znane w momencie
zamknięcia ostatniej świecy) i nie znają szczegółów publikacji.
"""

from __future__ import annotations

import hashlib
import json
from abc import ABC, abstractmethod
from typing import Optional

import pandas as pd

from ..contracts import (
    IndicatorCalculation,
    IndicatorFamily,
    IndicatorSpec,
    Timeframe,
)
from .calculations import atr14, ema, get_indicator_value, rsi, sma
from ..market.levels import donchian_channel


class IndicatorCalculator(ABC):
    """Bazowy interfejs kalkulatora wskaźnika.

    Każda implementacja deklaruje spec (nazwę, rodzinę, parametry, wymagania)
    oraz metodę calculate() działającą na ramce danych.
    """

    @property
    @abstractmethod
    def spec(self) -> IndicatorSpec:
        """Deklaracja wskaźnika (nazwa, rodzina, parametry, wymagane dane)."""
        ...

    @abstractmethod
    def calculate(self, df: pd.DataFrame, timeframe: str) -> IndicatorCalculation:
        """Oblicza wskaźnik przyczynowo na ramce df (najstarsza → najnowsza).

        Przy niewystarczającej historii zwraca IndicatorCalculation z
        insufficient_history=True i is_valid=False.
        """
        ...


def _params_hash(params: dict) -> str:
    payload = json.dumps(params, sort_keys=True, default=str)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]


class IndicatorEngine:
    """Silnik obliczeń wskaźników z cachem per przebieg.

    Unika wielokrotnego obliczania tych samych wartości w jednym przebiegu:
    kluczem cache jest (nazwa, interwał, hash parametrów).
    """

    def __init__(self):
        self._calculators: dict[str, IndicatorCalculator] = {}
        self._cache: dict[str, IndicatorCalculation] = {}

    def register(self, calculator: IndicatorCalculator) -> None:
        """Rejestruje kalkulator pod nazwą ze spec.name."""
        self._calculators[calculator.spec.name] = calculator

    def has(self, name: str) -> bool:
        return name in self._calculators

    def calculators_for_timeframe(self, timeframe: str) -> list[IndicatorCalculator]:
        """Kalkulatory dichiarujące dany interwał w required_timeframes."""
        return [
            c for c in self._calculators.values() if timeframe in c.spec.required_timeframes
        ]

    def clear_run_cache(self) -> None:
        """Czyści cache — wywoływane na początek każdego przebiegu silnika."""
        self._cache.clear()

    def _cache_key(self, name: str, timeframe: str, params: dict) -> str:
        return f"{name}:{timeframe}:{_params_hash(params)}"

    def calculate(
        self, name: str, df: pd.DataFrame, timeframe: str, force: bool = False
    ) -> IndicatorCalculation:
        """Oblicza (lub zwraca z cache) wskaźnik o podanej nazwie."""
        calculator = self._calculators.get(name)
        if calculator is None:
            return IndicatorCalculation(
                name=name,
                timeframe=timeframe,
                params={},
                is_valid=False,
                insufficient_history=True,
                error=f"Wskaźnik niezarejestrowany: {name}",
            )

        key = self._cache_key(name, timeframe, calculator.spec.params)
        if not force and key in self._cache:
            return self._cache[key]

        calculation = calculator.calculate(df, timeframe)
        if calculation.params != dict(calculator.spec.params):
            calculation = calculation.model_copy(
                update={"params": dict(calculator.spec.params)}
            )
        self._cache[key] = calculation
        return calculation

    def calculate_many(
        self, specs: list[IndicatorSpec], df: pd.DataFrame, timeframe: str
    ) -> list[IndicatorCalculation]:
        """Oblicza wiele wskaźników, używając cache per przebieg."""
        results: list[IndicatorCalculation] = []
        for spec in specs:
            if spec.name in self._calculators:
                results.append(self.calculate(spec.name, df, timeframe))
            else:
                results.append(
                    IndicatorCalculation(
                        name=spec.name,
                        timeframe=timeframe,
                        params=dict(spec.params),
                        is_valid=False,
                        insufficient_history=True,
                        error=f"Wskaźnik niezarejestrowany: {spec.name}",
                    )
                )
        return results

    def last_values(self, names: list[str], timeframe: str) -> dict[str, Optional[float]]:
        """Ostatnie ważne wartości wskazanych wskaźników (z cache)."""
        out: dict[str, Optional[float]] = {}
        for key, calc in self._cache.items():
            if calc.name in names and calc.timeframe == timeframe and calc.is_valid:
                out[calc.name] = calc.value
        return out


class _BaseCalculator(IndicatorCalculator):
    def __init__(self, spec: IndicatorSpec):
        self._spec = spec

    @property
    def spec(self) -> IndicatorSpec:
        return self._spec

    def _check_history(self, df: pd.DataFrame) -> bool:
        return df is not None and len(df) >= self._spec.required_bars


class EmaCalculator(_BaseCalculator):
    """EMA — rodzina MOVING_AVERAGE."""

    def calculate(self, df: pd.DataFrame, timeframe: str) -> IndicatorCalculation:
        if not self._check_history(df):
            return IndicatorCalculation(
                name=self._spec.name, timeframe=timeframe, params={},
                is_valid=False, insufficient_history=True,
                error=f"Niewystarczająca historia (wymagane {self._spec.required_bars} świec)",
            )
        period = int(self._spec.params.get("period", 20))
        column = self._spec.params.get("column", "close")
        series = ema(df, period, column)
        val = float(series.iloc[-1]) if len(series) and pd.notna(series.iloc[-1]) else None
        return IndicatorCalculation(
            name=self._spec.name, timeframe=timeframe, params={},
            value=val, is_valid=val is not None,
        )


class SmaCalculator(_BaseCalculator):
    """SMA — rodzina MOVING_AVERAGE."""

    def calculate(self, df: pd.DataFrame, timeframe: str) -> IndicatorCalculation:
        if not self._check_history(df):
            return IndicatorCalculation(
                name=self._spec.name, timeframe=timeframe, params={},
                is_valid=False, insufficient_history=True,
                error=f"Niewystarczająca historia (wymagane {self._spec.required_bars} świec)",
            )
        period = int(self._spec.params.get("period", 50))
        column = self._spec.params.get("column", "close")
        series = sma(df, period, column)
        val = float(series.iloc[-1]) if len(series) and pd.notna(series.iloc[-1]) else None
        return IndicatorCalculation(
            name=self._spec.name, timeframe=timeframe, params={},
            value=val, is_valid=val is not None,
        )


class RsiCalculator(_BaseCalculator):
    """RSI — rodzina RSI."""

    def calculate(self, df: pd.DataFrame, timeframe: str) -> IndicatorCalculation:
        if not self._check_history(df):
            return IndicatorCalculation(
                name=self._spec.name, timeframe=timeframe, params={},
                is_valid=False, insufficient_history=True,
                error=f"Niewystarczająca historia (wymagane {self._spec.required_bars} świec)",
            )
        period = int(self._spec.params.get("period", 14))
        column = self._spec.params.get("column", "close")
        series = rsi(df, period, column)
        val = float(series.iloc[-1]) if len(series) and pd.notna(series.iloc[-1]) else None
        return IndicatorCalculation(
            name=self._spec.name, timeframe=timeframe, params={},
            value=val, is_valid=val is not None,
        )


class AtrCalculator(_BaseCalculator):
    """ATR — rodzina ATR."""

    def calculate(self, df: pd.DataFrame, timeframe: str) -> IndicatorCalculation:
        if not self._check_history(df):
            return IndicatorCalculation(
                name=self._spec.name, timeframe=timeframe, params={},
                is_valid=False, insufficient_history=True,
                error=f"Niewystarczająca historia (wymagane {self._spec.required_bars} świec)",
            )
        period = int(self._spec.params.get("period", 14))
        series = atr14(df) if period == 14 else None
        if series is None:
            from ..market.volatility import atr as atr_fn
            series = atr_fn(df, period)
        val = float(series.iloc[-1]) if len(series) and pd.notna(series.iloc[-1]) else None
        return IndicatorCalculation(
            name=self._spec.name, timeframe=timeframe, params={},
            value=val, is_valid=val is not None,
        )


class MacdCalculator(_BaseCalculator):
    """MACD — rodzina MACD (linie MACD, sygnał, histogram)."""

    def calculate(self, df: pd.DataFrame, timeframe: str) -> IndicatorCalculation:
        if not self._check_history(df):
            return IndicatorCalculation(
                name=self._spec.name, timeframe=timeframe, params={},
                is_valid=False, insufficient_history=True,
                error=f"Niewystarczająca historia (wymagane {self._spec.required_bars} świec)",
            )
        fast = int(self._spec.params.get("fast", 12))
        slow = int(self._spec.params.get("slow", 26))
        signal_period = int(self._spec.params.get("signal", 9))
        column = self._spec.params.get("column", "close")

        ema_fast = ema(df, fast, column)
        ema_slow = ema(df, slow, column)
        macd_line = ema_fast - ema_slow
        signal_line = macd_line.ewm(span=signal_period, adjust=False).mean()
        histogram = macd_line - signal_line

        val = float(macd_line.iloc[-1]) if pd.notna(macd_line.iloc[-1]) else None
        return IndicatorCalculation(
            name=self._spec.name, timeframe=timeframe, params={},
            value=val,
            values=[float(x) if pd.notna(x) else None for x in histogram.tolist()],
            is_valid=val is not None,
        )


class BollingerBandsCalculator(_BaseCalculator):
    """Pasy Bollingera — rodzina BOLLINGER_BANDS (środek, górna, dolna)."""

    def calculate(self, df: pd.DataFrame, timeframe: str) -> IndicatorCalculation:
        if not self._check_history(df):
            return IndicatorCalculation(
                name=self._spec.name, timeframe=timeframe, params={},
                is_valid=False, insufficient_history=True,
                error=f"Niewystarczająca historia (wymagane {self._spec.required_bars} świec)",
            )
        period = int(self._spec.params.get("period", 20))
        mult = float(self._spec.params.get("mult", 2.0))
        column = self._spec.params.get("column", "close")

        middle = sma(df, period, column)
        std = df[column].rolling(window=period, min_periods=period).std()
        upper = middle + mult * std
        lower = middle - mult * std

        val = float(middle.iloc[-1]) if pd.notna(middle.iloc[-1]) else None
        return IndicatorCalculation(
            name=self._spec.name, timeframe=timeframe, params={},
            value=val,
            values={
                "middle": [float(x) if pd.notna(x) else None for x in middle.tolist()],
                "upper": [float(x) if pd.notna(x) else None for x in upper.tolist()],
                "lower": [float(x) if pd.notna(x) else None for x in lower.tolist()],
            },
            is_valid=val is not None,
        )


class DonchianChannelCalculator(_BaseCalculator):
    """Kanał Donchiana — górna lub dolna granica (przyczynowo, shift=1).

    Jeden kalkulator obsługuje oba wskaźniki ('donchian_upper' / 'donchian_lower')
    rozróżniane przez parametr 'which' w spec. Wartość obliczana jest przyczynowo
    (tylko dane znane w momencie zamknięcia bieżącej świecy).
    """

    def calculate(self, df: pd.DataFrame, timeframe: str) -> IndicatorCalculation:
        if not self._check_history(df):
            return IndicatorCalculation(
                name=self._spec.name,
                timeframe=timeframe,
                params={},
                is_valid=False,
                insufficient_history=True,
                error=f"Niewystarczająca historia (wymagane {self._spec.required_bars} świec)",
            )
        period = int(self._spec.params.get("period", 20))
        shift = int(self._spec.params.get("shift", 1))
        which = str(self._spec.params.get("which", "upper"))
        upper, lower = donchian_channel(df, period=period, shift=shift)
        series = upper if which == "upper" else lower
        val = float(series.iloc[-1]) if len(series) and pd.notna(series.iloc[-1]) else None
        return IndicatorCalculation(
            name=self._spec.name,
            timeframe=timeframe,
            params={},
            value=val,
            is_valid=val is not None,
        )


class VolumeCalculator(_BaseCalculator):
    """Wolumen — rodzina VOLUME (wolumen, średnia, wolumen relatywny)."""

    def calculate(self, df: pd.DataFrame, timeframe: str) -> IndicatorCalculation:
        if "volume" not in df.columns or df["volume"].isna().all():
            return IndicatorCalculation(
                name=self._spec.name, timeframe=timeframe, params={},
                is_valid=False, error="Brak danych wolumenu",
            )
        if not self._check_history(df):
            return IndicatorCalculation(
                name=self._spec.name, timeframe=timeframe, params={},
                is_valid=False, insufficient_history=True,
                error=f"Niewystarczająca historia (wymagane {self._spec.required_bars} świec)",
            )
        period = int(self._spec.params.get("period", 20))
        volume_sma = sma(df.assign(close=df["volume"]), period, "volume")
        last_vol = float(df["volume"].iloc[-1]) if pd.notna(df["volume"].iloc[-1]) else None
        last_sma = float(volume_sma.iloc[-1]) if pd.notna(volume_sma.iloc[-1]) else None
        rel = (last_vol / last_sma) if (last_vol is not None and last_sma) else None
        return IndicatorCalculation(
            name=self._spec.name, timeframe=timeframe, params={},
            value=rel,
            values=[float(x) if pd.notna(x) else None for x in df["volume"].tolist()],
            is_valid=last_vol is not None,
        )


def default_indicator_engine() -> IndicatorEngine:
    """Silnik z wbudowanymi wskaźnikami najważniejszych rodzin."""
    engine = IndicatorEngine()
    engine.register(EmaCalculator(IndicatorSpec(
        name="EMA20", family=IndicatorFamily.MOVING_AVERAGE,
        params={"period": 20, "column": "close"}, required_bars=20,
        required_timeframes=[Timeframe.D1, Timeframe.H4, Timeframe.H1],
    )))
    engine.register(EmaCalculator(IndicatorSpec(
        name="EMA50", family=IndicatorFamily.MOVING_AVERAGE,
        params={"period": 50, "column": "close"}, required_bars=50,
        required_timeframes=[Timeframe.D1],
    )))
    engine.register(SmaCalculator(IndicatorSpec(
        name="SMA50", family=IndicatorFamily.MOVING_AVERAGE,
        params={"period": 50, "column": "close"}, required_bars=50,
        required_timeframes=[Timeframe.D1],
    )))
    engine.register(SmaCalculator(IndicatorSpec(
        name="SMA200", family=IndicatorFamily.MOVING_AVERAGE,
        params={"period": 200, "column": "close"}, required_bars=200,
        required_timeframes=[Timeframe.D1],
    )))
    engine.register(RsiCalculator(IndicatorSpec(
        name="RSI14", family=IndicatorFamily.RSI,
        params={"period": 14, "column": "close"}, required_bars=14,
        required_timeframes=[Timeframe.D1],
    )))
    engine.register(RsiCalculator(IndicatorSpec(
        name="RSI2", family=IndicatorFamily.RSI,
        params={"period": 2, "column": "close"}, required_bars=2,
        required_timeframes=[Timeframe.D1],
    )))
    engine.register(AtrCalculator(IndicatorSpec(
        name="ATR14", family=IndicatorFamily.ATR,
        params={"period": 14}, required_bars=14,
        required_timeframes=[Timeframe.D1, Timeframe.H4, Timeframe.H1],
    )))
    engine.register(MacdCalculator(IndicatorSpec(
        name="MACD", family=IndicatorFamily.MACD,
        params={"fast": 12, "slow": 26, "signal": 9, "column": "close"},
        required_bars=35, required_timeframes=[Timeframe.D1],
    )))
    engine.register(BollingerBandsCalculator(IndicatorSpec(
        name="BB20", family=IndicatorFamily.BOLLINGER_BANDS,
        params={"period": 20, "mult": 2.0, "column": "close"},
        required_bars=20, required_timeframes=[Timeframe.D1],
    )))
    engine.register(DonchianChannelCalculator(IndicatorSpec(
        name="donchian_upper", family=IndicatorFamily.BOLLINGER_BANDS,
        params={"period": 20, "shift": 1, "which": "upper"},
        required_bars=20, required_timeframes=[Timeframe.D1, Timeframe.H4, Timeframe.H1],
    )))
    engine.register(DonchianChannelCalculator(IndicatorSpec(
        name="donchian_lower", family=IndicatorFamily.BOLLINGER_BANDS,
        params={"period": 20, "shift": 1, "which": "lower"},
        required_bars=20, required_timeframes=[Timeframe.D1, Timeframe.H4, Timeframe.H1],
    )))
    engine.register(VolumeCalculator(IndicatorSpec(
        name="VOLUME", family=IndicatorFamily.VOLUME,
        params={"period": 20}, required_bars=20,
        required_timeframes=[Timeframe.D1],
    )))
    return engine