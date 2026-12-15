"""Strategia ICHI_SUPER TREND — Ichimoku Kinko Hyo + SuperTrend + EMA 65.

Łączy chmurę Ichimoku (9/26/52/26), SuperTrend (ATR 17, mult 4) oraz EMA 65
w jednolitą strategię z wyraźnymi etapami rozwoju setupu.
"""

from __future__ import annotations

from typing import Optional

from ..contracts import (
    Direction,
    EvidenceStatus,
    IndicatorResult,
    MarketContext,
    MarketStructure,
    StrategyInput,
    StrategyResult,
    StrategyType,
    Timeframe,
)
from .interface import Strategy, StrategyCondition, calculate_conformity


def _get_indicator(indicators: list[IndicatorResult], name: str, timeframe: str) -> Optional[float]:
    for ind in indicators:
        if ind.name == name and ind.timeframe == timeframe and ind.is_valid:
            return ind.value
    return None


def _get_candle_field(candles: list, field: str, index: int = -1) -> Optional[float]:
    if not candles or index >= len(candles) or index < -len(candles):
        return None
    try:
        val = getattr(candles[index], field)
        return float(val) if val is not None else None
    except Exception:
        return None


class IchiSuperTrendStrategy(Strategy):
    """ICHI · Ichimoku + SuperTrend — strategia trendu z wyraźnymi etapami."""

    def __init__(
        self,
        strategy_id: str = "ichi_supertrend",
        strategy_name: str = "ICHI SuperTrend",
        version: str = "1.0.0",
        evidence_status: str = EvidenceStatus.OBSERWACJA,
    ):
        self._id = strategy_id
        self._name = strategy_name
        self._version = version
        self._evidence = evidence_status

    @property
    def strategy_id(self) -> str:
        return self._id

    @property
    def strategy_name(self) -> str:
        return self._name

    @property
    def version(self) -> str:
        return self._version

    @property
    def strategy_type(self) -> str:
        return StrategyType.TREND

    @property
    def evidence_status(self) -> str:
        return self._evidence

    @property
    def supported_instruments(self):
        return None

    @property
    def supported_classes(self):
        return None

    @property
    def required_timeframes(self) -> list[str]:
        return [Timeframe.D1, Timeframe.W1, Timeframe.MN1]

    @property
    def required_indicators(self) -> list[str]:
        return ["ichimoku", "supertrend", "EMA65", "ATR14"]

    @property
    def required_data(self) -> list[str]:
        return ["ohlc_d1", "ohlc_w1", "ohlc_mn1"]

    @property
    def params(self) -> dict:
        return {
            "ichimoku_tenkan": 9,
            "ichimoku_kijun": 26,
            "ichimoku_senkou_b": 52,
            "ichimoku_senkou_shift": 26,
            "ichimoku_chikou": 26,
            "supertrend_atr_period": 17,
            "supertrend_multiplier": 4.0,
            "ema_period": 65,
            "atr_period": 14,
            "pullback_max_atr": 2.0,
            "sl_buffer_atr": 0.5,
            "sl_min_atr": 1.0,
            "sl_max_atr": 4.0,
            "rr": 2.0,
        }

    @property
    def enabled(self) -> bool:
        return True

    def is_applicable(self, symbol: str) -> bool:
        return True

    # ------------------------------------------------------------------
    # Etapy strategii (dla UI i diagnostyki)
    # ------------------------------------------------------------------

    def _stage_name(self, stage: int) -> str:
        names = {
            0: "BRAK POTWIERDZONEGO TRENDU",
            1: "ROZPOZNANIE TRENDU",
            2: "POTWIERDZENIE SUPERTREND",
            3: "OCZEKIWANIE NA COFNIĘCIE / RETEST",
            4: "POTWIERDZENIE SETUPU",
            5: "SETUP GOTOWY",
            6: "SYGNAŁ AKTYWNY",
            7: "SETUP UNIEWAŻNIONY",
        }
        return names.get(stage, "NIEZNANY")

    def _stage_desc(self, stage: int) -> str:
        descs = {
            0: "Warunki kierunkowe nie są spełnione",
            1: "Ichimoku wskazuje kierunek, pozostałe warunki niekompletne",
            2: "Kierunek SuperTrend zgodny z analizą Ichimoku",
            3: "Czekanie na powrót ceny do strefy wejścia (EMA 65 / Kijun)",
            4: "Wszystkie warunki wejścia spełnione",
            5: "Wyznaczone poziomy ENTRY / SL / TP",
            6: "Setup przekazany do cyklu życia sygnału",
            7: "Warunki przestały obowiązywać — setup unieważniony",
        }
        return descs.get(stage, "")

    # ------------------------------------------------------------------
    # Główna ocena
    # ------------------------------------------------------------------

    def evaluate(self, inputs: StrategyInput) -> StrategyResult:
        ctx = inputs.market_context
        structure = inputs.market_structure
        indicators = inputs.indicators
        candles_d1 = inputs.candles_d1
        candles_w1 = inputs.candles_w1
        candles_mn1 = inputs.candles_mn1

        p = self.params
        direction = Direction.NONE
        conditions: list[StrategyCondition] = []
        rejection_reason: Optional[str] = None
        current_stage = 0
        completed_stages: list[int] = []
        pending_stages: list[int] = [1, 2, 3, 4, 5]
        blocking_conditions: list[str] = []

        # Pobierz wskaźniki
        atr_d1 = _get_indicator(indicators, "ATR14", Timeframe.D1)
        ema65_d1 = _get_indicator(indicators, "EMA65", Timeframe.D1)

        # Ichimoku i SuperTrend z values (dict)
        ichi_values: Optional[dict] = None
        st_values: Optional[dict] = None
        for ind in indicators:
            if ind.name == "ichimoku" and ind.timeframe == Timeframe.D1 and ind.values:
                ichi_values = ind.values if isinstance(ind.values, dict) else None
            if ind.name == "supertrend" and ind.timeframe == Timeframe.D1 and ind.values:
                st_values = ind.values if isinstance(ind.values, dict) else None

        # Wartości Ichimoku
        tenkan = ichi_values.get("tenkan") if ichi_values else None
        kijun = ichi_values.get("kijun") if ichi_values else None
        senkou_a = ichi_values.get("senkou_span_a") if ichi_values else None
        senkou_b = ichi_values.get("senkou_span_b") if ichi_values else None

        # Wartości SuperTrend
        st_value = st_values.get("supertrend") if st_values else None
        st_direction = st_values.get("direction") if st_values else None

        # Cena bieżąca
        last_close = ctx.last_close

        # ---- Kontekst wielointerwałowy: W1 (potwierdzenie) i MN1 (długoterminowy) ----
        ichi_w1: Optional[dict] = None
        st_w1: Optional[dict] = None
        ichi_mn1: Optional[dict] = None
        st_mn1: Optional[dict] = None
        for ind in indicators:
            if ind.name == "ichimoku" and ind.timeframe == Timeframe.W1 and ind.values:
                ichi_w1 = ind.values if isinstance(ind.values, dict) else None
            if ind.name == "supertrend" and ind.timeframe == Timeframe.W1 and ind.values:
                st_w1 = ind.values if isinstance(ind.values, dict) else None
            if ind.name == "ichimoku" and ind.timeframe == Timeframe.MN1 and ind.values:
                ichi_mn1 = ind.values if isinstance(ind.values, dict) else None
            if ind.name == "supertrend" and ind.timeframe == Timeframe.MN1 and ind.values:
                st_mn1 = ind.values if isinstance(ind.values, dict) else None

        # Kierunek długoterminowy z MN1 (chmura Ichimoku + SuperTrend)
        mn1_direction = Direction.NONE
        if ichi_mn1 and st_mn1:
            mn1_senkou_a = ichi_mn1.get("senkou_span_a")
            mn1_senkou_b = ichi_mn1.get("senkou_span_b")
            mn1_st_dir = st_mn1.get("direction")
            if mn1_senkou_a is not None and mn1_senkou_b is not None and mn1_st_dir is not None:
                if mn1_senkou_a > mn1_senkou_b and mn1_st_dir == 1:
                    mn1_direction = Direction.LONG
                elif mn1_senkou_a < mn1_senkou_b and mn1_st_dir == -1:
                    mn1_direction = Direction.SHORT

        # Kierunek średnioterminowy z W1 (potwierdzenie)
        w1_direction = Direction.NONE
        if ichi_w1 and st_w1:
            w1_senkou_a = ichi_w1.get("senkou_span_a")
            w1_senkou_b = ichi_w1.get("senkou_span_b")
            w1_st_dir = st_w1.get("direction")
            if w1_senkou_a is not None and w1_senkou_b is not None and w1_st_dir is not None:
                if w1_senkou_a > w1_senkou_b and w1_st_dir == 1:
                    w1_direction = Direction.LONG
                elif w1_senkou_a < w1_senkou_b and w1_st_dir == -1:
                    w1_direction = Direction.SHORT

        # Ocena zgodności trendów (MN1 → W1 → D1)
        mn1_aligned = mn1_direction == Direction.NONE or mn1_direction == direction
        w1_aligned = w1_direction == Direction.NONE or w1_direction == direction

        # ================================================================
        # ETAP 0: BRAK POTWIERDZONEGO TRENDU — sprawdź dostępność danych
        # ================================================================
        current_stage = 0

        has_ichi = tenkan is not None and kijun is not None and senkou_a is not None and senkou_b is not None
        has_st = st_value is not None and st_direction is not None
        has_ema65 = ema65_d1 is not None
        has_atr = atr_d1 is not None and atr_d1 > 0

        if not has_ichi:
            blocking_conditions.append("Brak danych Ichimoku (za mało historii)")
        if not has_st:
            blocking_conditions.append("Brak danych SuperTrend (za mało historii)")
        if not has_ema65:
            blocking_conditions.append("Brak EMA 65")
        if not has_atr:
            blocking_conditions.append("Brak ATR14(D1)")

        if not has_ichi or not has_st or not has_ema65 or not has_atr:
            conformity = calculate_conformity(conditions)
            return StrategyResult(
                strategy_id=self.strategy_id, strategy_name=self.strategy_name,
                version=self._version, symbol=inputs.symbol,
                direction=Direction.NONE, conformity_pct=0.0,
                evidence_status=self._evidence, is_ready=False,
                rejection_reason="; ".join(blocking_conditions) or "Brak wymaganych danych",
                confidence="NONE",
            )

        completed_stages.append(0)

        # ================================================================
        # ETAP 1: ROZPOZNANIE TRENDU — chmura + Tenkan vs Kijun
        # ================================================================
        current_stage = 1
        cloud_bullish = senkou_a is not None and senkou_b is not None and senkou_a > senkou_b
        cloud_bearish = senkou_a is not None and senkou_b is not None and senkou_a < senkou_b

        tenkan_above_kijun = tenkan is not None and kijun is not None and tenkan > kijun
        tenkan_below_kijun = tenkan is not None and kijun is not None and tenkan < kijun

        long_bias = cloud_bullish and tenkan_above_kijun
        short_bias = cloud_bearish and tenkan_below_kijun

        cond_trend = long_bias or short_bias
        conditions.append(StrategyCondition(
            name="Cena względem chmury Ichimoku (kierunek)",
            met=cond_trend, weight=2.0,
            direction=Direction.LONG if long_bias else (Direction.SHORT if short_bias else None),
            description=f"close={last_close}, senkou_a={senkou_a}, senkou_b={senkou_b}, "
                       f"tenkan={tenkan}, kijun={kijun}",
        ))
        if not cond_trend:
            rejection_reason = "Brak potwierdzonego kierunku trendu (chmura / Tenkan-Kijun)"
            pending_stages = [2, 3, 4, 5]
        else:
            completed_stages.append(1)
            direction = Direction.LONG if long_bias else Direction.SHORT

        # ================================================================
        # ETAP 2: POTWIERDZENIE SUPERTREND
        # ================================================================
        current_stage = 2
        st_aligned = False
        if cond_trend:
            st_aligned = (
                (direction == Direction.LONG and st_direction == 1) or
                (direction == Direction.SHORT and st_direction == -1)
            )
            conditions.append(StrategyCondition(
                name="SuperTrend zgodny z kierunkiem",
                met=st_aligned, weight=2.0,
                direction=direction,
                description=f"ST_direction={st_direction}, strategia={direction}",
            ))
            if not st_aligned:
                rejection_reason = rejection_reason or "SuperTrend nie potwierdza kierunku Ichimoku"
                pending_stages = [3, 4, 5]
            else:
                completed_stages.append(2)
        else:
            conditions.append(StrategyCondition(
                name="SuperTrend zgodny z kierunkiem",
                met=False, weight=2.0,
                direction=None,
                description="Brak kierunku trendu — SuperTrend nieosiągalny",
            ))

        # ================================================================
        # ETAP 2b: ZGODNOŚĆ TRENDU WIELOINTERWAŁOWY (MN1 → W1 → D1)
        # ================================================================
        current_stage = 2
        cond_w1_aligned = w1_aligned
        cond_mn1_aligned = mn1_aligned
        conditions.append(StrategyCondition(
            name="W1 zgodny z kierunkiem D1 (potwierdzenie średnioterminowe)",
            met=cond_w1_aligned, weight=1.0,
            direction=direction,
            description=f"W1_direction={w1_direction}, D1_direction={direction}",
        ))
        conditions.append(StrategyCondition(
            name="MN1 zgodny z kierunkiem D1 (kontekst długoterminowy)",
            met=cond_mn1_aligned, weight=1.0,
            direction=direction,
            description=f"MN1_direction={mn1_direction}, D1_direction={direction}",
        ))
        if not cond_w1_aligned or not cond_mn1_aligned:
            missing = []
            if not cond_w1_aligned:
                missing.append("W1")
            if not cond_mn1_aligned:
                missing.append("MN1")
            rejection_reason = rejection_reason or f"Brak zgodności trendu na: {', '.join(missing)}"

        # ================================================================
        # ETAP 3: OCZEKIWANIE NA COFNIĘCIE / RETEST — strefa EMA 65
        # ================================================================
        current_stage = 3
        cond_pullback = False
        if cond_trend and st_aligned and last_close is not None and ema65_d1 is not None and atr_d1:
            if direction == Direction.LONG:
                cond_pullback = last_close >= ema65_d1 * 0.995
            else:
                cond_pullback = last_close <= ema65_d1 * 1.005

            conditions.append(StrategyCondition(
                name="Cena w strefie EMA 65 (pullback/retest)",
                met=cond_pullback, weight=1.5,
                direction=direction,
                description=f"close={last_close:.4f}, ema65={ema65_d1:.4f}",
            ))
            if not cond_pullback:
                rejection_reason = rejection_reason or "Cena poza strefą EMA 65 — czekanie na cofnięcie"
                pending_stages = [4, 5]
            else:
                completed_stages.append(3)
        else:
            conditions.append(StrategyCondition(
                name="Cena w strefie EMA 65 (pullback/retest)",
                met=False, weight=1.5,
                direction=None,
                description="Brak potwierdzonego trendu lub brak EMA 65",
            ))

        # ================================================================
        # ETAP 4: POTWIERDZENIE SETUPU — wszystkie warunki spełnione
        # ================================================================
        current_stage = 4
        all_conditions_met = cond_trend and st_aligned and cond_pullback

        conditions.append(StrategyCondition(
            name="Wszystkie warunki setupu spełnione",
            met=all_conditions_met, weight=2.0,
            direction=direction,
            description="Trend + SuperTrend + EMA strefa",
        ))

        is_ready = False
        entry: Optional[float] = None
        stop_loss: Optional[float] = None
        take_profit: Optional[float] = None
        signal: Optional[dict] = None

        if all_conditions_met and direction != Direction.NONE and atr_d1 and last_close:
            completed_stages.append(4)
            current_stage = 5

            # ================================================================
            # ETAP 5: SETUP GOTOWY — wyznacz ENTRY, SL, TP
            # ================================================================
            if direction == Direction.LONG:
                entry_base = max(tenkan or 0, kijun or 0, ema65_d1 or 0)
                entry = entry_base + p["sl_buffer_atr"] * atr_d1
                sl_base = min(senkou_b or float('inf'), kijun or float('inf'))
                if sl_base == float('inf'):
                    sl_base = last_close - p["sl_min_atr"] * atr_d1
                stop_loss = sl_base - p["sl_buffer_atr"] * atr_d1
            else:
                entry_base = min(tenkan or float('inf'), kijun or float('inf'), ema65_d1 or float('inf'))
                if entry_base == float('inf'):
                    entry_base = last_close
                entry = entry_base - p["sl_buffer_atr"] * atr_d1
                sl_base = max(senkou_b or 0, kijun or 0)
                stop_loss = sl_base + p["sl_buffer_atr"] * atr_d1

            min_dist = p["sl_min_atr"] * atr_d1
            max_dist = p["sl_max_atr"] * atr_d1
            dist = abs(entry - stop_loss)
            if dist < min_dist:
                if direction == Direction.LONG:
                    stop_loss = entry - min_dist
                else:
                    stop_loss = entry + min_dist
            elif dist > max_dist:
                if direction == Direction.LONG:
                    stop_loss = entry - max_dist
                else:
                    stop_loss = entry + max_dist

            risk = abs(entry - stop_loss)
            if direction == Direction.LONG:
                take_profit = entry + p["rr"] * risk if risk > 0 else None
            else:
                take_profit = entry - p["rr"] * risk if risk > 0 else None

            is_ready = entry is not None and stop_loss is not None and take_profit is not None

            if is_ready:
                completed_stages.append(5)
                current_stage = 6
                signal = {
                    "entry": round(entry, 5),
                    "stop_loss": round(stop_loss, 5),
                    "take_profit": round(take_profit, 5),
                    "atr": round(atr_d1, 5) if atr_d1 else None,
                    "rr": p["rr"],
                    "direction": direction,
                    "stage": current_stage,
                    "stage_name": self._stage_name(current_stage),
                }
            else:
                rejection_reason = rejection_reason or "Nie można wyznaczyć poziomów ENTRY/SL/TP"

        # ================================================================
        # Wynik końcowy
        # ================================================================
        conformity = calculate_conformity(conditions)
        best_pct = conformity["best_pct"]

        if not all_conditions_met:
            current_stage = 0 if direction == Direction.NONE else current_stage

        confidence = "HIGH" if is_ready else ("MEDIUM" if best_pct >= 60.0 else "LOW")

        return StrategyResult(
            strategy_id=self.strategy_id, strategy_name=self.strategy_name,
            version=self._version, symbol=inputs.symbol,
            direction=direction, conformity_pct=best_pct,
            evidence_status=self._evidence, is_ready=is_ready,
            conditions_met=[c.name for c in conditions if c.met],
            conditions_missing=[c.name for c in conditions if not c.met],
            signal=signal,
            rejection_reason=rejection_reason if not is_ready else None,
            confidence=confidence,
        )