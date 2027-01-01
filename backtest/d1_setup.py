"""
d1_setup.py – Silnik sygnałów D1 (EMA 9/107 + SuperTrend 17/4.0 + ATR)
Bez pandas_ta – własne wskaźniki w pandas/numpy (stabilne na nowym numpy).

Zasady:
1. Układ zgrany (Aligned): SuperTrend(17, 4.0) i EMA 9/107 są w tym samym kierunku.
2. Sygnał może poczekać do 5 świec od momentu pierwszego zgrania (jeśli filtr
   separacji 0.1*ATR odrzucił świecę zgrania, bo EMA były jeszcze zbyt blisko).
3. Tylko ZAMKNIĘTE świece – ostatnia świeca z yfinance jest ucinana.
4. Filtry:
   - korpus świecy <= 2.0 * ATR
   - separacja |EMA9 - EMA107| > 0.1 * ATR (przy odpalaniu sygnału)
   - maksymalne opóźnienie od pierwszego zgrania: 5 świec
5. SL = 1.5 * ATR, TP = 2.0 * SL (RR 1:2).
6. Uwaga: dane Yahoo Finance różnią się od notowań brokera (np. GOLD = GC=F).
"""
import json
from pathlib import Path
import numpy as np
import pandas as pd
import yfinance as yf

# ===================== KONFIGURACJA =====================
# Wszystkie 11 instrumentów z projektu (spójne ze skanerem)
INSTRUMENTS = {
    # --- INDEKSY (10) ---
    "US500":     {"symbol": "^GSPC",       "group": "Indeksy",     "decimals": 2},
    "US30":      {"symbol": "^DJI",        "group": "Indeksy",     "decimals": 2},
    "US100":     {"symbol": "^NDX",        "group": "Indeksy",     "decimals": 2},
    "US2000":    {"symbol": "^RUT",        "group": "Indeksy",     "decimals": 2},
    "EU50":      {"symbol": "^STOXX50E",   "group": "Indeksy",     "decimals": 2},
    "DE40":      {"symbol": "^GDAXI",      "group": "Indeksy",     "decimals": 2},
    "UK100":     {"symbol": "^FTSE",       "group": "Indeksy",     "decimals": 2},
    "FR40":      {"symbol": "^FCHI",       "group": "Indeksy",     "decimals": 2},
    "JP225":     {"symbol": "^N225",       "group": "Indeksy",     "decimals": 2},
    "HK50":      {"symbol": "^HSI",        "group": "Indeksy",     "decimals": 2},

    # --- SUROWCE (10) ---
    "GOLD":      {"symbol": "GC=F",        "group": "Surowce",     "decimals": 2},
    "SILVER":    {"symbol": "SI=F",        "group": "Surowce",     "decimals": 3},
    "COPPER":    {"symbol": "HG=F",        "group": "Surowce",     "decimals": 4},
    "PLATINUM":  {"symbol": "PL=F",        "group": "Surowce",     "decimals": 2},
    "PALLADIUM": {"symbol": "PA=F",        "group": "Surowce",     "decimals": 2},
    "WTI":       {"symbol": "CL=F",        "group": "Surowce",     "decimals": 2},
    "BRENT":     {"symbol": "BZ=F",        "group": "Surowce",     "decimals": 2},
    "NATGAS":    {"symbol": "NG=F",        "group": "Surowce",     "decimals": 3},
    "CORN":      {"symbol": "ZC=F",        "group": "Surowce",     "decimals": 2},
    "WHEAT":     {"symbol": "ZW=F",        "group": "Surowce",     "decimals": 2},

    # --- KRYPTOWALUTY (tylko Bitcoin) ---
    "BITCOIN":   {"symbol": "BTC-USD",     "group": "Kryptowaluty", "decimals": 2},

    # --- FOREX (10) ---
    "EURUSD":    {"symbol": "EURUSD=X",    "group": "Forex",       "decimals": 5},
    "GBPUSD":    {"symbol": "GBPUSD=X",    "group": "Forex",       "decimals": 5},
    "USDJPY":    {"symbol": "USDJPY=X",    "group": "Forex",       "decimals": 3},
    "USDCHF":    {"symbol": "USDCHF=X",    "group": "Forex",       "decimals": 5},
    "AUDUSD":    {"symbol": "AUDUSD=X",    "group": "Forex",       "decimals": 5},
    "NZDUSD":    {"symbol": "NZDUSD=X",    "group": "Forex",       "decimals": 5},
    "USDCAD":    {"symbol": "USDCAD=X",    "group": "Forex",       "decimals": 5},
    "EURPLN":    {"symbol": "EURPLN=X",    "group": "Forex",       "decimals": 5},
    "USDPLN":    {"symbol": "USDPLN=X",    "group": "Forex",       "decimals": 5},
    "EURGBP":    {"symbol": "EURGBP=X",    "group": "Forex",       "decimals": 5},

    # --- AKCJE USA (20 blue-chipów) ---
    "APPLE":     {"symbol": "AAPL",        "group": "Akcje",       "decimals": 2},
    "MICROSOFT": {"symbol": "MSFT",        "group": "Akcje",       "decimals": 2},
    "NVIDIA":    {"symbol": "NVDA",        "group": "Akcje",       "decimals": 2},
    "AMAZON":    {"symbol": "AMZN",        "group": "Akcje",       "decimals": 2},
    "ALPHABET":  {"symbol": "GOOGL",       "group": "Akcje",       "decimals": 2},
    "META":      {"symbol": "META",        "group": "Akcje",       "decimals": 2},
    "TESLA":     {"symbol": "TSLA",        "group": "Akcje",       "decimals": 2},
    "BROADCOM":  {"symbol": "AVGO",        "group": "Akcje",       "decimals": 2},
    "JPMORGAN":  {"symbol": "JPM",         "group": "Akcje",       "decimals": 2},
    "VISA":      {"symbol": "V",           "group": "Akcje",       "decimals": 2},
    "EXXON":     {"symbol": "XOM",         "group": "Akcje",       "decimals": 2},
    "UNITEDH":   {"symbol": "UNH",         "group": "Akcje",       "decimals": 2},
    "JOHNSON":   {"symbol": "JNJ",         "group": "Akcje",       "decimals": 2},
    "WALMART":   {"symbol": "WMT",         "group": "Akcje",       "decimals": 2},
    "MASTERC":   {"symbol": "MA",          "group": "Akcje",       "decimals": 2},
    "PROCTER":   {"symbol": "PG",          "group": "Akcje",       "decimals": 2},
    "HOMEDEP":   {"symbol": "HD",          "group": "Akcje",       "decimals": 2},
    "COSTCO":    {"symbol": "COST",        "group": "Akcje",       "decimals": 2},
    "NETFLIX":   {"symbol": "NFLX",        "group": "Akcje",       "decimals": 2},
    "AMD":       {"symbol": "AMD",         "group": "Akcje",       "decimals": 2},
}

# Parametry wskaźników i setupu
EMA_FAST = 9
EMA_SLOW = 107
ST_LEN = 17
ST_MULT = 4.0
ATR_LEN = 14

ATR_MIN_SEP = 0.10       # minimalna separacja EMA w wielokrotności ATR
MAX_BODY_ATR = 2.0       # maksymalny korpus świecy sygnałowej w wielokrotności ATR
ATR_MULT_SL = 1.5        # SL = 1.5 * ATR
RR_RATIO = 2.0           # RR 1:2
MAX_WAIT_BARS = 5        # maksymalne opóźnienie sygnału od pierwszego zgrania


# ===================== WSKAŹNIKI (BEZ pandas_ta) =====================
def ema(series: pd.Series, length: int) -> pd.Series:
    """EMA liczona standardowo (adjust=False jak w TA)."""
    return series.ewm(span=length, adjust=False).mean()


def true_range(df: pd.DataFrame) -> pd.Series:
    prev_close = df["Close"].shift(1)
    tr = pd.concat([
        df["High"] - df["Low"],
        (df["High"] - prev_close).abs(),
        (df["Low"] - prev_close).abs(),
    ], axis=1).max(axis=1)
    return tr


def atr(df: pd.DataFrame, length: int = 14) -> pd.Series:
    """ATR metodą Wildera (RMA)."""
    tr = true_range(df)
    return tr.ewm(alpha=1 / length, adjust=False).mean()


def supertrend(df: pd.DataFrame, length: int = 17, multiplier: float = 4.0):
    """
    SuperTrend w czystym pandas/numpy.
    Zwraca (direction, line):
      direction: +1 = wzrost (zielony), -1 = spadek (czerwony)
      line: poziom linii SuperTrend
    """
    high = df["High"].values
    low = df["Low"].values
    close = df["Close"].values
    n = len(df)

    atr_vals = atr(df, length).values
    hl2 = (high + low) / 2.0

    upper_basic = hl2 + multiplier * atr_vals
    lower_basic = hl2 - multiplier * atr_vals

    upper = np.full(n, np.nan)
    lower = np.full(n, np.nan)
    direction = np.full(n, 1, dtype=int)
    st_line = np.full(n, np.nan)

    # inicjalizacja
    upper[0] = upper_basic[0]
    lower[0] = lower_basic[0]
    direction[0] = 1
    st_line[0] = lower[0]

    for i in range(1, n):
        # final upper
        if upper_basic[i] < upper[i - 1] or close[i - 1] > upper[i - 1]:
            upper[i] = upper_basic[i]
        else:
            upper[i] = upper[i - 1]

        # final lower
        if lower_basic[i] > lower[i - 1] or close[i - 1] < lower[i - 1]:
            lower[i] = lower_basic[i]
        else:
            lower[i] = lower[i - 1]

        # kierunek
        if direction[i - 1] == 1:
            if close[i] < lower[i]:
                direction[i] = -1
                st_line[i] = upper[i]
            else:
                direction[i] = 1
                st_line[i] = lower[i]
        else:
            if close[i] > upper[i]:
                direction[i] = 1
                st_line[i] = lower[i]
            else:
                direction[i] = -1
                st_line[i] = upper[i]

    return pd.Series(direction, index=df.index), pd.Series(st_line, index=df.index)


# ===================== DANE =====================
def fetch_d1_data(symbol: str, period: str = "5y") -> pd.DataFrame:
    """
    Pobiera dane D1 z yfinance i UCINA ostatnią (niezamkniętą) świecę.
    Uwaga: notowania Yahoo różnią się od brokera (np. GOLD = GC=F).
    """
    df = yf.Ticker(symbol).history(period=period, interval="1d")
    if df.empty:
        return df
    df = df[["Open", "High", "Low", "Close", "Volume"]].dropna()
    # Usuń ostatnią świecę, jeśli jest niezamknięta (dzisiejsza sesja w toku)
    if len(df) > 1:
        df = df.iloc[:-1]
    return df


# ===================== WSKAŹNIKI + SYGNAŁY =====================
def add_indicators(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["EMA9"] = ema(df["Close"], EMA_FAST)
    df["EMA107"] = ema(df["Close"], EMA_SLOW)
    df["ATR"] = atr(df, ATR_LEN)
    st_dir, st_line = supertrend(df, ST_LEN, ST_MULT)
    df["ST_Direction"] = st_dir
    df["ST_Line"] = st_line
    return df.dropna().copy()


def detect_setup(df: pd.DataFrame) -> pd.DataFrame:
    """
    Dodaje sygnały z oknem oczekiwania MAX_WAIT_BARS świec.
    Sygnał może poczekać do 5 świec od pierwszego zgrania ST i EMA,
    aż przejdzie filtr separacji EMA (0.1*ATR) i korpusu (2*ATR).
    """
    df = df.copy()

    df["ST_Bull"] = df["ST_Direction"] == 1
    df["ST_Bear"] = df["ST_Direction"] == -1
    df["EMA_Bull"] = df["EMA9"] > df["EMA107"]
    df["EMA_Bear"] = df["EMA9"] < df["EMA107"]

    df["Aligned_Bull"] = df["ST_Bull"] & df["EMA_Bull"]
    df["Aligned_Bear"] = df["ST_Bear"] & df["EMA_Bear"]

    # Pierwsze zgranie (zbocze narastające)
    df["Aligned_Bull_Start"] = df["Aligned_Bull"] & ~df["Aligned_Bull"].shift(1, fill_value=False)
    df["Aligned_Bear_Start"] = df["Aligned_Bear"] & ~df["Aligned_Bear"].shift(1, fill_value=False)

    body = (df["Close"] - df["Open"]).abs()
    sep = (df["EMA9"] - df["EMA107"]).abs()

    body_ok = body <= (MAX_BODY_ATR * df["ATR"])
    sep_ok = sep > (ATR_MIN_SEP * df["ATR"])

    # Kolejka oczekiwania: licznik świec od pierwszego zgrania
    wait_bull = np.full(len(df), -1, dtype=int)
    wait_bear = np.full(len(df), -1, dtype=int)

    counter_bull = -1
    counter_bear = -1

    for i in range(len(df)):
        if df["Aligned_Bull_Start"].iloc[i]:
            counter_bull = 0
        elif counter_bull >= 0:
            counter_bull += 1
            if not df["Aligned_Bull"].iloc[i] or counter_bull > MAX_WAIT_BARS:
                counter_bull = -1

        if df["Aligned_Bear_Start"].iloc[i]:
            counter_bear = 0
        elif counter_bear >= 0:
            counter_bear += 1
            if not df["Aligned_Bear"].iloc[i] or counter_bear > MAX_WAIT_BARS:
                counter_bear = -1

        wait_bull[i] = counter_bull
        wait_bear[i] = counter_bear

    df["Wait_Bull"] = wait_bull
    df["Wait_Bear"] = wait_bear

    # Sygnał odpala się, gdy w oknie oczekiwania (0..MAX_WAIT_BARS)
    # układ jest nadal zgrany i przechodzą filtry
    df["Signal_KUP"] = (
        (df["Wait_Bull"] >= 0) &
        df["Aligned_Bull"] &
        body_ok &
        sep_ok
    )
    df["Signal_SPRZEDAJ"] = (
        (df["Wait_Bear"] >= 0) &
        df["Aligned_Bear"] &
        body_ok &
        sep_ok
    )

    # Sygnał tylko raz – na pierwszej świecy, na której przechodzi filtry w oknie
    df["Signal_KUP"] = df["Signal_KUP"] & ~df["Signal_KUP"].shift(1, fill_value=False)
    df["Signal_SPRZEDAJ"] = df["Signal_SPRZEDAJ"] & ~df["Signal_SPRZEDAJ"].shift(1, fill_value=False)

    return df


def round_price(value: float, decimals: int) -> float:
    return round(float(value), decimals)


def calculate_levels(entry: float, atr_val: float, direction: str, decimals: int):
    sl_dist = ATR_MULT_SL * atr_val
    if direction == "LONG":
        sl = entry - sl_dist
        tp = entry + RR_RATIO * sl_dist
    else:
        sl = entry + sl_dist
        tp = entry - RR_RATIO * sl_dist
    return round_price(sl, decimals), round_price(tp, decimals)


def scan_symbol(name: str, cfg: dict) -> dict:
    symbol = cfg["symbol"]
    decimals = cfg["decimals"]

    df = fetch_d1_data(symbol)
    if df.empty:
        return {"instrument": name, "symbol": symbol, "signal": None, "error": "brak danych"}

    df = add_indicators(df)
    df = detect_setup(df)

    last = df.iloc[-1]

    result = {
        "instrument": name,
        "symbol": symbol,
        "group": cfg["group"],
        "date": str(last.name.date()),
        "close": round_price(last["Close"], decimals),
        "ema9": round_price(last["EMA9"], decimals),
        "ema107": round_price(last["EMA107"], decimals),
        "st_direction": int(last["ST_Direction"]),
        "atr": round_price(last["ATR"], decimals),
        "signal": None,
    }

    if bool(last["Signal_KUP"]):
        sl, tp = calculate_levels(float(last["Close"]), float(last["ATR"]), "LONG", decimals)
        result.update({
            "signal": "KUP",
            "direction": "LONG",
            "entry": result["close"],
            "sl": sl,
            "tp": tp,
            "rr": f"1:{RR_RATIO}",
            "wait_bars": int(last["Wait_Bull"]),
        })
    elif bool(last["Signal_SPRZEDAJ"]):
        sl, tp = calculate_levels(float(last["Close"]), float(last["ATR"]), "SHORT", decimals)
        result.update({
            "signal": "SPRZEDAJ",
            "direction": "SHORT",
            "entry": result["close"],
            "sl": sl,
            "tp": tp,
            "rr": f"1:{RR_RATIO}",
            "wait_bars": int(last["Wait_Bear"]),
        })

    return result


def scan_all() -> list:
    alerts = []
    for name, cfg in INSTRUMENTS.items():
        try:
            res = scan_symbol(name, cfg)
            alerts.append(res)
        except Exception as e:
            alerts.append({"instrument": name, "symbol": cfg["symbol"], "signal": None, "error": str(e)})
    return alerts


def save_alerts(alerts: list, path: str = "frontend/data/d1_signals.json"):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(alerts, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    print("Skanowanie D1 (EMA 9/107 + SuperTrend 17/4.0 + okno 5 świec)...")
    alerts = scan_all()

    for a in alerts:
        if a.get("error"):
            print(f"[BŁĄD] {a['instrument']}: {a['error']}")
        elif a["signal"]:
            print(f"\n>>> SYGNAŁ: {a['instrument']} | {a['signal']} ({a['direction']})")
            print(f"    Data: {a['date']} | Cena: {a['close']}")
            print(f"    EMA9: {a['ema9']} | EMA107: {a['ema107']} | ST: {a['st_direction']}")
            print(f"    Wejście: {a['entry']} | SL: {a['sl']} | TP: {a['tp']} | RR: {a['rr']}")
            print(f"    Opóźnienie od zgrania: {a['wait_bars']} świec")
        else:
            print(f"[--] {a['instrument']}: brak sygnału (Close: {a['close']}, ST: {a['st_direction']})")

    save_alerts(alerts)
    print("\nZapisano do frontend/data/d1_signals.json")