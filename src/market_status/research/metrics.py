"""Centralny moduł obliczania metryk wydajności RESEARCH.

Oblicza PerformanceMetrics na bazie transakcji backtestowych
(BacktestTrade z warstwy BACKTESTING). Każda metryka ma jasno określoną
definicję, wymagane dane wejściowe i obsługuje brak danych (zwraca None z
opisem ograniczenia zamiast pozornie poprawnego wyniku).

Nie oblicza Sharpe / Sortino / Calmar gdy dane nie pozwalają na ich poprawne
wyznaczenie (n zbyt mała lub zerowe odchylenie standardowe).

Rozróżnia wynik brutto i netto, jeśli koszty transakcyjne są dostępne.
Dane Yahoo Finance traktuje jako dane referencyjne — nie ceny wykonania CFD XTB.

Nie tworzy drugiego backtestingu ani symulatora transakcji — używa wyłącznie
BacktestTrade dostarczonego przez warstwę BACKTESTING.
"""

from __future__ import annotations

from typing import Optional, List, Dict, Any
import math

from ..backtesting.engine import BacktestTrade
from .contracts_research import PerformanceMetrics

MIN_TRADES_FOR_RATIOS = 10
MIN_TRADES_FOR_RELIABLE = 30


class PerformanceCalculator:
    """Kalkulator centralnych metryk wydajności."""

    def __init__(self, cost_r_per_trade: float = 0.05, costs_available: bool = False):
        self.cost_r_per_trade = float(cost_r_per_trade)
        self.costs_available = bool(costs_available)

    def compute(
        self,
        trades: List[BacktestTrade],
        n_observations: int = 0,
        *,
        data_source: str = "yahoo_reference",
    ) -> PerformanceMetrics:
        closed = [t for t in trades if t.result_r is not None]
        open_trades = [t for t in trades if t.result_r is None]
        n_trades = len(closed)
        n_open = len(open_trades)

        m = PerformanceMetrics(
            n_observations=int(n_observations),
            n_trades=n_trades,
            n_open=n_open,
            data_source=data_source,
            costs_available=self.costs_available,
        )

        if n_trades == 0:
            m.insufficient_data_reason = (
                "Brak zamkniętych transakcji — nie można obliczyć metryk wynikowych."
            )
            return m

        # --- wyniki brutto per transakcja (z poziomów cenowych, bez kosztów) ---
        gross_r_list: List[float] = []
        for t in closed:
            risk = abs(t.entry_price - t.stop_loss)
            if risk == 0:
                continue
            if t.direction == "LONG":
                gross = (t.exit_price - t.entry_price) / risk
            elif t.direction == "SHORT":
                gross = (t.entry_price - t.exit_price) / risk
            else:
                gross = 0.0
            gross_r_list.append(round(gross, 6))

        # Jeśli nie udało się wyznaczyć gross_r (brak poziomów), użyj result_r jako brutto.
        if len(gross_r_list) != n_trades:
            gross_r_list = [t.result_r for t in closed]

        # --- koszty ---
        total_costs_r = self.cost_r_per_trade * n_trades if self.costs_available else 0.0
        net_r_list = [g - (self.cost_r_per_trade if self.costs_available else 0.0) for g in gross_r_list]

        # --- brutto / netto sumy ---
        wins_g = [g for g in gross_r_list if g > 0]
        losses_g = [g for g in gross_r_list if g < 0]
        m.gross_profit_r = round(sum(wins_g), 4) if wins_g else None
        m.gross_loss_r = round(sum(losses_g), 4) if losses_g else None
        m.total_costs_r = round(total_costs_r, 4) if self.costs_available else None
        m.net_profit_r = round(sum(net_r_list), 4)

        # --- win / loss rate ---
        n_wins = sum(1 for r in net_r_list if r > 0)
        n_losses = sum(1 for r in net_r_list if r < 0)
        m.win_rate = round(n_wins / n_trades * 100.0, 2)
        m.loss_rate = round(n_losses / n_trades * 100.0, 2)

        # --- średnie ---
        m.avg_win_r = round(sum(wins_g) / len(wins_g), 4) if wins_g else None
        m.avg_loss_r = round(abs(sum(losses_g) / len(losses_g)), 4) if losses_g else None

        # --- expectancy (netto) ---
        m.expectancy_r = round(sum(net_r_list) / n_trades, 4)

        # --- profit factor (brutto) ---
        if m.gross_loss_r is not None and m.gross_loss_r != 0:
            m.profit_factor = round(abs(m.gross_profit_r / m.gross_loss_r), 4) if m.gross_profit_r is not None else None
        elif m.gross_profit_r is not None and m.gross_profit_r > 0 and not losses_g:
            m.profit_factor = float("inf")

        # --- obsunięcie (max drawdown) na krzywej kapitału netto (w R) ---
        equity: List[float] = []
        running = 0.0
        for r in net_r_list:
            running += r
            equity.append(running)
        peak = equity[0]
        max_dd = 0.0
        for val in equity:
            if val > peak:
                peak = val
            dd = peak - val
            if dd > max_dd:
                max_dd = dd
        m.max_drawdown_r = round(max_dd, 4) if max_dd > 0 else 0.0
        m.max_drawdown_pct = None  # wymaga kapitału początkowego — niedostępne

        # --- czas trwania ---
        durations = [
            (t.exit_bar_time - t.entry_bar_time).total_seconds() / 86400.0
            for t in closed
            if t.exit_bar_time is not None and t.entry_bar_time is not None
        ]
        if durations:
            m.avg_duration_bars = round(sum(durations) / len(durations), 2)
            m.max_duration_bars = int(max(durations))

        # --- wynik w R: mediana, odchylenie std ---
        sorted_r = sorted(net_r_list)
        mid = n_trades // 2
        if n_trades % 2 == 1:
            m.median_r = round(sorted_r[mid], 4)
        else:
            m.median_r = round((sorted_r[mid - 1] + sorted_r[mid]) / 2.0, 4)

        if n_trades > 1:
            mean_r = sum(net_r_list) / n_trades
            variance = sum((r - mean_r) ** 2 for r in net_r_list) / (n_trades - 1)
            m.std_r = round(math.sqrt(variance), 6)
        else:
            m.std_r = 0.0

        # --- serie zysków / strat ---
        m.consecutive_wins_max = self._max_consecutive(net_r_list, positive=True)
        m.consecutive_losses_max = self._max_consecutive(net_r_list, positive=False)

        # --- LONG / SHORT oddzielnie ---
        long_net = [r for t, r in zip(closed, net_r_list) if t.direction == "LONG"]
        short_net = [r for t, r in zip(closed, net_r_list) if t.direction == "SHORT"]
        m.long_trades = len(long_net)
        m.short_trades = len(short_net)
        if long_net:
            m.long_win_rate = round(sum(1 for r in long_net if r > 0) / len(long_net) * 100.0, 2)
            m.long_avg_r = round(sum(long_net) / len(long_net), 4)
        if short_net:
            m.short_win_rate = round(sum(1 for r in short_net if r > 0) / len(short_net) * 100.0, 2)
            m.short_avg_r = round(sum(short_net) / len(short_net), 4)

        # --- Sharpe / Sortino / Calmar (tylko przy wystarczającej próbie) ---
        if n_trades < MIN_TRADES_FOR_RATIOS or m.std_r is None or m.std_r == 0:
            m.insufficient_data_reason = (
                f"Za mało transakcji ({n_trades} < {MIN_TRADES_FOR_RATIOS}) lub "
                f"zerowe odchylenie standardowe — Sharpe/Sortino/Calmar nieobliczalne."
            )
        else:
            mean_r = sum(net_r_list) / n_trades
            m.sharpe_ratio = round((mean_r / m.std_r) * math.sqrt(n_trades), 4)
            downside = [r for r in net_r_list if r < mean_r]
            if downside:
                dvar = sum((r - mean_r) ** 2 for r in downside) / max(1, len(downside) - 1)
                dstd = math.sqrt(dvar)
                if dstd > 0:
                    m.sortino_ratio = round((mean_r / dstd) * math.sqrt(n_trades), 4)
            if m.max_drawdown_r and m.max_drawdown_r > 0:
                m.calmar_ratio = round(mean_r / m.max_drawdown_r, 4)

        # Oznacz niewystarczającą próbę dla wiarygodnej oceny ogólnej.
        if n_trades < MIN_TRADES_FOR_RELIABLE:
            suffix = (
                f" Dodatkowo: n={n_trades} < {MIN_TRADES_FOR_RELIABLE}, "
                f"wyniki mogą być nieprzedstawicielne."
            )
            m.insufficient_data_reason = (
                (m.insufficient_data_reason + " " if m.insufficient_data_reason else "")
                + suffix
            )

        if not self.costs_available:
            suffix = (
                "Brak wiarygodnych danych o kosztach transakcyjnych CFD XTB "
                "(spread, swap, prowizja, poślizg) — wynik netto to szacunek, "
                "nie rzeczywista rentowność handlu na XTB."
            )
            m.insufficient_data_reason = (
                (m.insufficient_data_reason + " " if m.insufficient_data_reason else "")
                + suffix
            )

        return m

    # ------------------------------------------------------------------ #
    # Pomocnicze
    # ------------------------------------------------------------------ #

    @staticmethod
    def _max_consecutive(values: List[float], positive: bool) -> int:
        best = 0
        cur = 0
        for v in values:
            if (v > 0) == positive:
                cur += 1
                if cur > best:
                    best = cur
            else:
                cur = 0
        return best

