"""Silnik backtestu — realistyczna symulacja transakcji na danych historycznych.

Używa tych samych strategii co produkcja (brak duplikacji logiki).
Kontroluje lookahead bias — detekcja sygnału na zamknięciu świecy t,
wykonanie na danych znanych w momencie t+1.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import pandas as pd

from ..contracts import SignalStatus
from ..indicators.calculations import add_all_indicators


@dataclass
class BacktestTrade:
    """Pojedyncza transakcja w backtecście."""

    entry_bar_idx: int
    entry_bar_time: object
    direction: str
    entry_price: float
    stop_loss: float
    take_profit: float
    exit_bar_idx: Optional[int] = None
    exit_bar_time: Optional[object] = None
    exit_price: Optional[float] = None
    result_r: Optional[float] = None
    exit_reason: Optional[str] = None


class BacktestEngine:
    """Realistyczny silnik backtestowy bez lookahead bias."""

    def __init__(self, cost_r: float = 0.05, sl_priority_over_tp: bool = True):
        self.cost_r = cost_r
        self.sl_priority_over_tp = sl_priority_over_tp

    def run(
        self,
        df: pd.DataFrame,
        signal_levels: list[dict],
        valid_bars: int = 3,
        time_exit_bars: int = 20,
        entry_mode: str = "level",
    ) -> list[BacktestTrade]:
        df_ind = add_all_indicators(df)
        trades: list[BacktestTrade] = []
        n = len(df_ind)
        for sig in signal_levels:
            i = sig["signal_idx"]
            direction = sig["direction"]
            entry_level = sig["entry"]
            stop_loss = sig["stop_loss"]
            take_profit = sig["take_profit"]

            entry_idx: Optional[int] = None
            entry_price: Optional[float] = None

            if entry_mode == "next_open":
                if i + 1 < n:
                    entry_idx = i + 1
                    entry_price = float(df_ind["open"].iloc[entry_idx])
                else:
                    continue
            else:
                for j in range(i + 1, min(i + 1 + valid_bars, n)):
                    high_j = float(df_ind["high"].iloc[j])
                    low_j = float(df_ind["low"].iloc[j])
                    open_j = float(df_ind["open"].iloc[j])
                    if direction == "LONG":
                        if low_j <= entry_level:
                            entry_idx = j
                            entry_price = max(open_j, entry_level)
                            break
                    else:
                        if high_j >= entry_level:
                            entry_idx = j
                            entry_price = min(open_j, entry_level)
                            break
                if entry_idx is None:
                    continue
            exit_idx: Optional[int] = None
            exit_price: Optional[float] = None
            exit_reason: Optional[str] = None

            for j in range(entry_idx + 1, min(entry_idx + 1 + time_exit_bars, n)):
                high_j = float(df_ind["high"].iloc[j])
                low_j = float(df_ind["low"].iloc[j])
                close_j = float(df_ind["close"].iloc[j])
                open_j = float(df_ind["open"].iloc[j])
                if direction == "LONG":
                    sl_hit = low_j <= stop_loss
                    tp_hit = high_j >= take_profit
                    gap_sl = open_j <= stop_loss
                    gap_tp = open_j >= take_profit
                    if self.sl_priority_over_tp:
                        if sl_hit or gap_sl:
                            exit_idx = j
                            exit_price = (
                                open_j if gap_sl and open_j < stop_loss else stop_loss
                            )
                            exit_reason = SignalStatus.SL
                            break
                        if tp_hit or gap_tp:
                            exit_idx = j
                            exit_price = (
                                open_j if gap_tp and open_j > take_profit else take_profit
                            )
                            exit_reason = SignalStatus.TP
                            break
                    else:
                        if tp_hit or gap_tp:
                            exit_idx = j
                            exit_price = (
                                open_j if gap_tp and open_j > take_profit else take_profit
                            )
                            exit_reason = SignalStatus.TP
                            break
                        if sl_hit or gap_sl:
                            exit_idx = j
                            exit_price = (
                                open_j if gap_sl and open_j < stop_loss else stop_loss
                            )
                            exit_reason = SignalStatus.SL
                            break
                else:
                    sl_hit = high_j >= stop_loss
                    tp_hit = low_j <= take_profit
                    gap_sl = open_j >= stop_loss
                    gap_tp = open_j <= take_profit
                    if self.sl_priority_over_tp:
                        if sl_hit or gap_sl:
                            exit_idx = j
                            exit_price = (
                                open_j if gap_sl and open_j > stop_loss else stop_loss
                            )
                            exit_reason = SignalStatus.SL
                            break
                        if tp_hit or gap_tp:
                            exit_idx = j
                            exit_price = (
                                open_j if gap_tp and open_j < take_profit else take_profit
                            )
                            exit_reason = SignalStatus.TP
                            break
                    else:
                        if tp_hit or gap_tp:
                            exit_idx = j
                            exit_price = (
                                open_j if gap_tp and open_j < take_profit else take_profit
                            )
                            exit_reason = SignalStatus.TP
                            break
                        if sl_hit or gap_sl:
                            exit_idx = j
                            exit_price = (
                                open_j if gap_sl and open_j > stop_loss else stop_loss
                            )
                            exit_reason = SignalStatus.SL
                            break
            if exit_idx is None:
                time_exit_idx = min(entry_idx + time_exit_bars, n - 1)
                exit_idx = time_exit_idx
                exit_price = float(df_ind["close"].iloc[exit_idx])
                exit_reason = SignalStatus.TIME_EXIT

            risk = abs(entry_price - stop_loss)
            if risk == 0:
                continue

            if direction == "LONG":
                gross_r = (exit_price - entry_price) / risk
            else:
                gross_r = (entry_price - exit_price) / risk

            result_r = gross_r - self.cost_r

            trades.append(
                BacktestTrade(
                    entry_bar_idx=entry_idx,
                    entry_bar_time=df_ind.index[entry_idx],
                    direction=direction,
                    entry_price=entry_price,
                    stop_loss=stop_loss,
                    take_profit=take_profit,
                    exit_bar_idx=exit_idx,
                    exit_bar_time=df_ind.index[exit_idx],
                    exit_price=exit_price,
                    result_r=round(result_r, 4),
                    exit_reason=exit_reason,
                )
            )

        return trades