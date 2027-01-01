# Backtest – EMA 9/107 + SuperTrend(17, 4.0) – US500 H1

## Strategia
- **Long:** przecięcie EMA9 > EMA107 + SuperTrend zielony (kierunek = 1)
- **Short:** przecięcie EMA9 < EMA107 + SuperTrend czerwony (kierunek = -1)
- **SuperTrend:** length = 17, multiplier = 4.0
- **BEZ EMA200** – cena nie musi być pod/nad żadną średnią długoterminową
- **SL:** 1.5 × ATR(14)
- **TP:** 2 × SL (RR 1:2)
- **Ryzyko:** 1% kapitału / trade
- **Kapitał startowy:** 10 000 USD

## Uruchomienie
```bash
pip install -r requirements.txt
python main.py