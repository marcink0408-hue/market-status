"""Silnik backtestu: wejścia na sygnał, SL = 1.5×ATR, TP = RR × SL."""
import pandas as pd

from config import RISK_PER_TRADE, RR_RATIO, INITIAL_CAPITAL, ATR_MULT_SL


class Backtest:
    def __init__(
        self,
        risk_per_trade: float = RISK_PER_TRADE,
        rr_ratio: float = RR_RATIO,
        initial_capital: float = INITIAL_CAPITAL,
        atr_mult: float = ATR_MULT_SL,
    ):
        self.risk = risk_per_trade
        self.rr = rr_ratio
        self.capital = initial_capital
        self.initial_capital = initial_capital
        self.atr_mult = atr_mult
        self.trades: list[dict] = []
        self.equity: list[float] = [initial_capital]

    def run(self, df: pd.DataFrame):
        position = None
        entry_price = sl = tp = 0.0
        entry_idx = 0

        for i in range(1, len(df)):
            row = df.iloc[i]

            if position == "long":
                if row["Low"] <= sl:
                    self._close("long", entry_price, sl, entry_idx, i, df, "SL")
                    position = None
                elif row["High"] >= tp:
                    self._close("long", entry_price, tp, entry_idx, i, df, "TP")
                    position = None

            elif position == "short":
                if row["High"] >= sl:
                    self._close("short", entry_price, sl, entry_idx, i, df, "SL")
                    position = None
                elif row["Low"] <= tp:
                    self._close("short", entry_price, tp, entry_idx, i, df, "TP")
                    position = None

            if position is None:
                if row["Long_Signal"]:
                    entry_price = row["Close"]
                    atr_val = row["ATR"] if pd.notna(row["ATR"]) else entry_price * 0.005
                    sl = entry_price - self.atr_mult * atr_val
                    tp = entry_price + self.rr * (entry_price - sl)
                    entry_idx = i
                    position = "long"
                elif row["Short_Signal"]:
                    entry_price = row["Close"]
                    atr_val = row["ATR"] if pd.notna(row["ATR"]) else entry_price * 0.005
                    sl = entry_price + self.atr_mult * atr_val
                    tp = entry_price - self.rr * (sl - entry_price)
                    entry_idx = i
                    position = "short"

            self.equity.append(self.capital)

        return self.trades, self.equity

    def _close(self, typ, entry, exit_price, entry_idx, exit_idx, df, result):
        if result == "SL":
            pnl_pct = -self.risk
        else:
            pnl_pct = self.rr * self.risk

        self.capital *= (1 + pnl_pct)
        self.trades.append({
            "type": typ,
            "entry": round(entry, 2),
            "exit": round(exit_price, 2),
            "entry_time": df.index[entry_idx],
            "exit_time": df.index[exit_idx],
            "pnl_pct": round(pnl_pct * 100, 2),
            "result": result,
            "bars": exit_idx - entry_idx,
        })