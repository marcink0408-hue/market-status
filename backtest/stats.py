"""Statystyki backtestu."""
import pandas as pd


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
        print("Brak transakcji spełniających wszystkie warunki filtrów.")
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