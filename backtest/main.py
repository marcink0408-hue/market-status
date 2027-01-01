"""
Backtest – EMA 9/107 + SuperTrend(17, 4.0) – US500 H1
Wszystko w jednym pliku. BEZ EMA200.
"""
import yfinance as yf
import pandas as pd
import numpy as np
import pandas_ta as ta

TICKER = "^GSPC"
PERIOD = "2y"
INTERVAL = "1h"

EMA_FAST = 9
EMA_SLOW = 107
SUPERTREND_LENGTH = 17
SUPERTREND_MULT = 4.0
ATR_LENGTH = 14

RISK_PER_TRADE = 0.01
RR_RATIO = 2.0
ATR_MULT_SL = 1.5
INITIAL_CAPITAL = 10_000.0


def load_data():
    print("Pobieranie danych US500 (S&P 500) H1...")
    t = yf.Ticker(TICKER)
    df = t.history(period=PERIOD, interval=INTERVAL)
    df = df[["Open", "High", "Low", "Close", "Volume"]].copy()
    df = df.dropna()
    print(f"Dane: {len(df)} świec H1 | {df.index.min().date()} → {df.index.max().date()}")
    return df


def add_indicators(df):
    df = df.copy()
    df["EMA9"] = ta.ema(df["Close"], length=EMA_FAST)
    df["EMA107"] = ta.ema(df["Close"], length=EMA_SLOW)

    st = ta.supertrend(
        df["High"], df["Low"], df["Close"],
        length=SUPERTREND_LENGTH, multiplier=SUPERTREND_MULT,
    )
    df["SuperTrend"] = st[f"SUPERT_{SUPERTREND_LENGTH}_{SUPERTREND_MULT}"]
    df["ST_Direction"] = st[f"SUPERTd_{SUPERTREND_LENGTH}_{SUPERTREND_MULT}"]

    df["ATR"] = ta.atr(df["High"], df["Low"], df["Close"], length=ATR_LENGTH)
    df = df.dropna().copy()
    return df


def add_signals(df):
    df = df.copy()
    df["EMA9_prev"] = df["EMA9"].shift(1)
    df["EMA107_prev"] = df["EMA107"].shift(1)

    df["Bullish_Cross"] = (df["EMA9"] > df["EMA107"]) & (df["EMA9_prev"] <= df["EMA107_prev"])
    df["Bearish_Cross"] = (df["EMA9"] < df["EMA107"]) & (df["EMA9_prev"] >= df["EMA107_prev"])

    df["Long_Filter"] = (df["ST_Direction"] == 1)
    df["Short_Filter"] = (df["ST_Direction"] == -1)

    df["Long_Signal"] = df["Bullish_Cross"] & df["Long_Filter"]
    df["Short_Signal"] = df["Bearish_Cross"] & df["Short_Filter"]
    return df


class Backtest:
    def __init__(self):
        self.risk = RISK_PER_TRADE
        self.rr = RR_RATIO
        self.capital = INITIAL_CAPITAL
        self.initial_capital = INITIAL_CAPITAL
        self.atr_mult = ATR_MULT_SL
        self.trades = []
        self.equity = [INITIAL_CAPITAL]

    def run(self, df):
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
        pnl_pct = -self.risk if result == "SL" else self.rr * self.risk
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


def print_stats(trades, equity, df, capital_final, initial_capital=10_000):
    trades_df = pd.DataFrame(trades)
    print("\n" + "=" * 65)
    print("WYNIKI BACKTESTU – EMA 9/107 Cross + SuperTrend(17, 4.0)")
    print("=" * 65)
    print(f"Instrument:     US500 (S&P 500)")
    print(f"Interwał:       H1")
    print(f"Okres:          {df.index.min().date()} → {df.index.max().date()}")
    print(f"Liczba świec:   {len(df)}")
    print(f"Kapitał start:  {initial_capital:,.0f} USD")
    print(f"Ryzyko/trade:   1%")
    print(f"RR:             1:2")
    print(f"SL:             1.5 × ATR(14)")
    print(f"Filtr:          SuperTrend(17, 4.0) – BEZ EMA200")
    print("-" * 65)

    if len(trades_df) == 0:
        print("Brak transakcji.")
        print("=" * 65)
        return

    wins = trades_df[trades_df["result"] == "TP"]
    losses = trades_df[trades_df["result"] == "SL"]

    winrate = len(wins) / len(trades_df) * 100
    avg_win = wins["pnl_pct"].mean() if len(wins) else 0
    avg_loss = losses["pnl_pct"].mean() if len(losses) else 0
    total_return = (capital_final - initial_capital) / initial_capital * 100
    gross_profit = wins["pnl_pct"].sum() if len(wins) else 0
    gross_loss = abs(losses["pnl_pct"].sum()) if len(losses) else 0
    profit_factor = gross_profit / gross_loss if gross_loss > 0 else float("inf")

    equity_s = pd.Series(equity)
    peak = equity_s.cummax()
    dd = (equity_s - peak) / peak * 100
    max_dd = dd.min()

    print(f"Liczba transakcji:      {len(trades_df)}")
    print(f"  Long:                 {len(trades_df[trades_df['type'] == 'long'])}")
    print(f"  Short:                {len(trades_df[trades_df['type'] == 'short'])}")
    print(f"Wygrane (TP):           {len(wins)}  ({winrate:.1f}%)")
    print(f"Przegrane (SL):         {len(losses)}")
    print(f"Średni zysk przy TP:    +{avg_win:.2f}%")
    print(f"Średnia strata przy SL: {avg_loss:.2f}%")
    print(f"Profit Factor:          {profit_factor:.2f}")
    print(f"Końcowy kapitał:        {capital_final:,.2f} USD")
    print(f"Całkowity zwrot:        {total_return:+.2f}%")
    print(f"Max Drawdown:           {max_dd:.2f}%")
    avg_bars = trades_df["bars"].mean()
    print(f"Średni czas w pozycji:  {avg_bars:.1f} świec H1 ({avg_bars:.1f} godzin)")

    print("\n--- Ostatnie 8 transakcji ---")
    cols = ["type", "entry_time", "exit_time", "entry", "exit", "pnl_pct", "result", "bars"]
    print(trades_df[cols].tail(8).to_string())

    print("\n--- Rozkład wyników ---")
    print(trades_df.groupby(["type", "result"]).size().unstack(fill_value=0))
    print("=" * 65)


def main():
    df = load_data()
    df = add_indicators(df)
    df = add_signals(df)

    print(f"\nSurowe przecięcia long:  {df['Bullish_Cross'].sum()}")
    print(f"Surowe przecięcia short: {df['Bearish_Cross'].sum()}")
    print(f"Sygnały long (po filtrach ST 17/4):  {df['Long_Signal'].sum()}")
    print(f"Sygnały short (po filtrach ST 17/4): {df['Short_Signal'].sum()}")

    bt = Backtest()
    trades, equity = bt.run(df)
    print_stats(trades, equity, df, bt.capital, bt.initial_capital)


def grid_search(df_base):
    """Testuje kilka kombinacji SuperTrend i RR."""
    results = []
    for st_len in [10, 14, 17, 20]:
        for st_mult in [2.0, 3.0, 4.0]:
            for rr in [1.5, 2.0, 2.5]:
                df = df_base.copy()
                st = ta.supertrend(df["High"], df["Low"], df["Close"],
                                   length=st_len, multiplier=st_mult)
                df["ST_Direction"] = st[f"SUPERTd_{st_len}_{st_mult}"]
                df["Long_Signal"] = df["Bullish_Cross"] & (df["ST_Direction"] == 1)
                df["Short_Signal"] = df["Bearish_Cross"] & (df["ST_Direction"] == -1)

                bt = Backtest()
                bt.rr = rr
                trades, _ = bt.run(df)
                if len(trades) == 0:
                    continue
                tdf = pd.DataFrame(trades)
                wins = tdf[tdf["result"] == "TP"]
                wr = len(wins) / len(tdf) * 100
                ret = (bt.capital - 10_000) / 10_000 * 100
                results.append({
                    "st_len": st_len, "st_mult": st_mult, "rr": rr,
                    "trades": len(tdf), "winrate": round(wr, 1), "return": round(ret, 2),
                })
    res_df = pd.DataFrame(results).sort_values("return", ascending=False)
    print(res_df.head(15).to_string(index=False))

if __name__ == "__main__":
    main()