# Raport Backtest — W0/W1/W2, baseline losowy, benchmark Donchian 55

Okresy: A = 2016-2021, B = 2022-2026, razem = 2016-2026. Dane wyłącznie z `data_cache/`. Brak sieci.
Koszt transakcji: 0.05R. Jedna pozycja na instrument. Sygnały setupów: PULLBACK / INSIDE_BAR / BREAKOUT.

## Tabela zbiorcza — okres A

| Instrument | W0 avgR/syg | W1 avgR/syg | W2 avgR/syg | Baseline medianR | Benchmark avgR/syg |
|------------|-------------|-------------|-------------|------------------|--------------------|
| us500 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| uk100 | 0.0024 | -0.001 | 0.0007 | -0.05 | -0.0088 |
| eurusd | -0.0023 | -0.0023 | -0.0003 | -0.1728 | -0.021 |
| usdjpy | 0.0035 | -0.0023 | 0.001 | -0.0663 | -0.0198 |
| gold | 0.0053 | 0.0117 | -0.0002 | -0.1255 | 0.0276 |

## Tabela zbiorcza — okres B

| Instrument | W0 avgR/syg | W1 avgR/syg | W2 avgR/syg | Baseline medianR | Benchmark avgR/syg |
|------------|-------------|-------------|-------------|------------------|--------------------|
| us500 | 0.0548 | 0.096 | 0.0914 | -2.55 | 0.0 |
| uk100 | -0.0027 | -0.0027 | -0.0008 | -0.1619 | -0.0127 |
| eurusd | -0.0031 | -0.0031 | -0.0012 | 0.0989 | -0.0309 |
| usdjpy | -0.0025 | -0.0025 | -0.0002 | -0.2464 | 0.0939 |
| gold | -0.0027 | -0.0027 | -0.0012 | -0.425 | 0.0039 |

## Tabela zbiorcza — okres razem

| Instrument | W0 avgR/syg | W1 avgR/syg | W2 avgR/syg | Baseline medianR | Benchmark avgR/syg |
|------------|-------------|-------------|-------------|------------------|--------------------|
| us500 | 0.0548 | 0.096 | 0.0914 | -2.55 | 0.0 |
| uk100 | -0.0002 | 0.002 | -0.0003 | -0.1021 | 0.0082 |
| eurusd | -0.0016 | 0.0017 | -0.0008 | -0.05 | -0.0036 |
| usdjpy | 0.0002 | 0.0006 | 0.0011 | -0.1926 | -0.0017 |
| gold | 0.0023 | -0.0008 | -0.0012 | -0.3461 | -0.0044 |

## Per setup — W0 (średnie R na sygnał)

### Okres A

| Instrument | PULLBACK avgR/syg | BREAKOUT avgR/syg | INSIDE_BAR avgR/syg |
|------------|-------------------|-------------------|---------------------|
| us500 | 0.0 | 0.0 | 0.0 |
| uk100 | 0.0 | 0.0 | 0.0098 |
| eurusd | 0.0 | -0.0035 | 0.0 |
| usdjpy | 0.0 | 0.0054 | 0.0 |
| gold | 0.0 | 0.0135 | 0.0 |

### Okres B

| Instrument | PULLBACK avgR/syg | BREAKOUT avgR/syg | INSIDE_BAR avgR/syg |
|------------|-------------------|-------------------|---------------------|
| us500 | 0.0 | 0.0548 | 0.0 |
| uk100 | 0.0 | 0.0 | -0.0096 |
| eurusd | -0.0553 | 0.0 | 0.0 |
| usdjpy | 0.0 | -0.0032 | 0.0 |
| gold | -0.0077 | 0.0 | 0.0 |

### Okres razem

| Instrument | PULLBACK avgR/syg | BREAKOUT avgR/syg | INSIDE_BAR avgR/syg |
|------------|-------------------|-------------------|---------------------|
| us500 | 0.0 | 0.0548 | 0.0 |
| uk100 | 0.0003 | -0.0008 | 0.0 |
| eurusd | 0.0013 | -0.003 | 0.0 |
| usdjpy | -0.0014 | 0.001 | 0.0 |
| gold | -0.0007 | 0.0064 | 0.0 |

## Per rok — W0 (średnie R na sygnał, liczba sygnałów)

| Instrument | 1984 | 1985 | 1986 | 1987 | 1988 | 1989 | 1990 | 1991 | 1992 | 1993 | 1994 | 1995 | 1996 | 1997 | 1998 | 1999 | 2000 | 2001 | 2002 | 2003 | 2004 | 2005 | 2006 | 2007 | 2008 | 2009 | 2010 | 2011 | 2012 | 2013 | 2014 | 2015 | 2016 | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 |
|------------|-----------|-----------|-----------|-----------|-----------|-----------|-----------|-----------|-----------|-----------|-----------|-----------|-----------|-----------|-----------|-----------|-----------|-----------|-----------|-----------|-----------|-----------|-----------|-----------|-----------|-----------|-----------|-----------|-----------|-----------|-----------|-----------|-----------|-----------|-----------|-----------|-----------|-----------|-----------|-----------|-----------|-----------|-----------|
| us500 | 0 (n=0) | 0 (n=0) | 0 (n=0) | 0 (n=0) | 0 (n=0) | 0 (n=0) | 0 (n=0) | 0 (n=0) | 0 (n=0) | 0 (n=0) | 0 (n=0) | 0 (n=0) | 0 (n=0) | 0 (n=0) | 0 (n=0) | 0 (n=0) | 0 (n=0) | 0 (n=0) | 0 (n=0) | 0 (n=0) | 0 (n=0) | 0 (n=0) | 0 (n=0) | 0 (n=0) | 0 (n=0) | 0 (n=0) | 0 (n=0) | 0 (n=0) | 0 (n=0) | 0 (n=0) | 0 (n=0) | 0 (n=0) | 0 (n=0) | 0 (n=0) | 0 (n=0) | 0 (n=0) | 0 (n=0) | 0 (n=0) | 0 (n=0) | 0 (n=0) | 0 (n=0) | 0 (n=0) | 0.0548 (n=171) |
| uk100 | 0.028 (n=50) | 0.0 (n=63) | 0.0 (n=63) | 0.0 (n=44) | -0.0198 (n=53) | 0.0 (n=60) | 0.0 (n=55) | 0.0 (n=70) | 0.0 (n=72) | 0.0 (n=49) | 0.0 (n=66) | 0.0 (n=74) | 0.0 (n=67) | 0.0 (n=65) | 0.0 (n=76) | 0.0 (n=91) | 0.0 (n=75) | -0.0138 (n=76) | 0.0 (n=72) | 0.0 (n=87) | 0.0 (n=81) | 0.0 (n=81) | 0.0 (n=90) | 0.0 (n=79) | 0.0 (n=82) | 0.0 (n=83) | 0.0 (n=79) | 0.0 (n=74) | 0.0 (n=89) | 0.0 (n=81) | 0.0 (n=66) | 0.0 (n=69) | 0.0 (n=84) | 0.0 (n=79) | 0.0 (n=83) | 0.0 (n=56) | 0.0 (n=73) | 0.0 (n=87) | 0.0 (n=87) | 0.0 (n=77) | 0.0 (n=70) | 0.0 (n=86) | 0.0 (n=69) |
| eurusd | 0 (n=0) | 0 (n=0) | 0 (n=0) | 0 (n=0) | 0 (n=0) | 0 (n=0) | 0 (n=0) | 0 (n=0) | 0 (n=0) | 0 (n=0) | 0 (n=0) | 0 (n=0) | 0 (n=0) | 0 (n=0) | 0 (n=0) | 0 (n=0) | 0 (n=0) | 0 (n=0) | 0 (n=0) | 0 (n=0) | -0.0073 (n=84) | 0.0 (n=82) | -0.015 (n=70) | 0.0 (n=85) | 0.0 (n=62) | 0.0 (n=71) | 0.0 (n=81) | -0.0133 (n=79) | 0.0 (n=70) | 0.0 (n=89) | 0.0 (n=94) | 0.0 (n=73) | 0.0 (n=76) | 0.0 (n=68) | 0.0 (n=77) | 0.0 (n=67) | 0.0 (n=84) | 0.0 (n=87) | 0.0 (n=74) | 0.0 (n=74) | 0.0 (n=65) | 0.0 (n=63) | 0.0 (n=66) |
| usdjpy | 0 (n=0) | 0 (n=0) | 0 (n=0) | 0 (n=0) | 0 (n=0) | 0 (n=0) | 0 (n=0) | 0 (n=0) | 0 (n=0) | 0 (n=0) | 0 (n=0) | 0 (n=0) | 0.8167 (n=3) | -0.0104 (n=101) | -0.0133 (n=79) | 0.0 (n=89) | 0.0 (n=79) | 0.0 (n=74) | 0.0172 (n=77) | 0.0 (n=92) | 0.0 (n=100) | 0.0 (n=87) | 0.0 (n=91) | 0.0 (n=100) | 0.0 (n=71) | 0.0 (n=81) | 0.0 (n=83) | 0.0 (n=89) | 0.0 (n=83) | -0.0125 (n=84) | 0.0 (n=87) | 0.0 (n=74) | 0.0 (n=78) | 0.0 (n=54) | 0.0 (n=67) | 0.0 (n=93) | 0.0 (n=79) | 0.0 (n=77) | 0.0 (n=75) | 0.0 (n=85) | 0.0 (n=108) | 0.0 (n=80) | 0.0 (n=79) |
| gold | 0 (n=0) | 0 (n=0) | 0 (n=0) | 0 (n=0) | 0 (n=0) | 0 (n=0) | 0 (n=0) | 0 (n=0) | 0 (n=0) | 0 (n=0) | 0 (n=0) | 0 (n=0) | 0 (n=0) | 0 (n=0) | 0 (n=0) | 0 (n=0) | -0.2625 (n=4) | 0.0 (n=25) | 0.019 (n=37) | 0.0 (n=34) | 0.0 (n=32) | 0.0 (n=26) | 0.0 (n=27) | 0.0598 (n=41) | 0.0 (n=52) | 0.0 (n=68) | 0.0 (n=59) | 0.0 (n=60) | 0.0 (n=71) | 0.0 (n=82) | 0.0 (n=63) | 0.0 (n=78) | 0.0 (n=76) | 0.0 (n=57) | 0.022 (n=65) | 0.0 (n=54) | 0.0 (n=61) | 0.0 (n=78) | 0.0 (n=87) | 0.0 (n=74) | 0.0 (n=79) | 0.0 (n=82) | 0.0 (n=69) |

## Baseline losowy (500 powtórzeń, stałe ziarno)

Wejście w kierunku reżimu (UP/DOWN) po open następnej świecy; SL = 1.5 ATR; TP = 2.5 x odległość SL; wyjście czasowe po 20 świec; koszt 0.05R; liczba wylosowanych wejść = liczba wypełnionych w W0.

| Instrument | Okres | mediana R | p5 | p95 | avgR setupów (W0) | percentyl setupów w rozkładzie baseline |
|------------|-------|-----------|----|-----|-------------------|-----------------------------------------|
| us500 | A | 0.0 | 0.0 | 0.0 | 0.0 | 100.0 |
| us500 | B | -2.55 | -2.55 | -1.9005 | 0.0548 | 100.0 |
| us500 | razem | -2.55 | -2.55 | -1.9414 | 0.0548 | 100.0 |
| uk100 | A | -0.05 | -1.0619 | 1.0316 | 0.0024 | 53.0 |
| uk100 | B | -0.1619 | -1.3673 | 0.95 | -0.0027 | 61.2 |
| uk100 | razem | -0.1021 | -1.3005 | 0.95 | -0.0002 | 58.6 |
| eurusd | A | -0.1728 | -1.1776 | 0.7996 | -0.0023 | 64.8 |
| eurusd | B | 0.0989 | -1.0638 | 1.2013 | -0.0031 | 44.8 |
| eurusd | razem | -0.05 | -1.0726 | 0.9845 | -0.0016 | 53.4 |
| usdjpy | A | -0.0663 | -1.0043 | 0.913 | 0.0035 | 54.6 |
| usdjpy | B | -0.2464 | -1.2897 | 0.5793 | -0.0025 | 68.2 |
| usdjpy | razem | -0.1926 | -1.1811 | 0.8914 | 0.0002 | 60.0 |
| gold | A | -0.1255 | -1.425 | 1.0189 | 0.0053 | 59.4 |
| gold | B | -0.425 | -1.7279 | 0.825 | -0.0027 | 69.0 |
| gold | razem | -0.3461 | -1.675 | 0.95 | 0.0023 | 63.6 |

## Benchmark Donchian 55 (średnie R na sygnał)

Long na wybiciu 55-dniowego maximum po open następnej świecy; short na minimum; stop 2 ATR; wyjście na przeciwnym kanale 20-dniowym; bez TP; koszt 0.05R.

| Instrument | Okres | sygnały | wypełnione | % wypełnionych | avgR/syg | maxDD w R | seria strat |
|------------|-------|---------|------------|----------------|----------|-----------|-------------|
| us500 | A | 0 | 0 | 0.0 | 0.0 | 0.0 | 0 |
| us500 | B | 0 | 0 | 0.0 | 0.0 | 0.0 | 0 |
| us500 | razem | 0 | 0 | 0.0 | 0.0 | 0.0 | 0 |
| uk100 | A | 120 | 1 | 0.8 | -0.0088 | 1.05 | 1 |
| uk100 | B | 83 | 1 | 1.2 | -0.0127 | 1.05 | 1 |
| uk100 | razem | 948 | 3 | 0.3 | 0.0082 | 1.05 | 1 |
| eurusd | A | 50 | 1 | 2.0 | -0.021 | 1.05 | 1 |
| eurusd | B | 34 | 1 | 2.9 | -0.0309 | 1.05 | 1 |
| eurusd | razem | 287 | 2 | 0.7 | -0.0036 | 1.05 | 1 |
| usdjpy | A | 53 | 1 | 1.9 | -0.0198 | 1.05 | 1 |
| usdjpy | B | 56 | 1 | 1.8 | 0.0939 | 0.0 | 0 |
| usdjpy | razem | 420 | 2 | 0.5 | -0.0017 | 1.05 | 1 |
| gold | A | 111 | 1 | 0.9 | 0.0276 | 0.0 | 0 |
| gold | B | 108 | 1 | 0.9 | 0.0039 | 0.0 | 0 |
| gold | razem | 478 | 2 | 0.4 | -0.0044 | 2.1 | 2 |

## Weryfikacja (3A) — baseline losowy vs setupy

Dla każdego instrumentu i okresu wylosowano (stałe ziarno) tyle wejść w kierunku reżimu, ile wypełnionych transakcji ma W0, powtórzono 500 razy. Tabela pokazuje rozkład średniego R z losowych wejść oraz gdzie plasuje się wynik setupów (W0) w tym rozkładzie.

| Instrument | Okres | mediana losowa R | p5 | p95 | avgR setupów | percentyl setupów |
|------------|-------|------------------|----|-----|--------------|-------------------|
| us500 | A | 0.0 | 0.0 | 0.0 | 0.0 | 100.0 |
| us500 | B | -2.55 | -2.55 | -1.9005 | 0.0548 | 100.0 |
| us500 | razem | -2.55 | -2.55 | -1.9414 | 0.0548 | 100.0 |
| uk100 | A | -0.05 | -1.0619 | 1.0316 | 0.0024 | 53.0 |
| uk100 | B | -0.1619 | -1.3673 | 0.95 | -0.0027 | 61.2 |
| uk100 | razem | -0.1021 | -1.3005 | 0.95 | -0.0002 | 58.6 |
| eurusd | A | -0.1728 | -1.1776 | 0.7996 | -0.0023 | 64.8 |
| eurusd | B | 0.0989 | -1.0638 | 1.2013 | -0.0031 | 44.8 |
| eurusd | razem | -0.05 | -1.0726 | 0.9845 | -0.0016 | 53.4 |
| usdjpy | A | -0.0663 | -1.0043 | 0.913 | 0.0035 | 54.6 |
| usdjpy | B | -0.2464 | -1.2897 | 0.5793 | -0.0025 | 68.2 |
| usdjpy | razem | -0.1926 | -1.1811 | 0.8914 | 0.0002 | 60.0 |
| gold | A | -0.1255 | -1.425 | 1.0189 | 0.0053 | 59.4 |
| gold | B | -0.425 | -1.7279 | 0.825 | -0.0027 | 69.0 |
| gold | razem | -0.3461 | -1.675 | 0.95 | 0.0023 | 63.6 |

## Wnioski (wyłącznie liczby)

### W0 (obecne reguły)
- us500 A: sygnały=0, wypełnione=0 (0.0%), TP=0 (0.0%), SL=0 (0.0%), czas=0 (0.0%), avgR/syg=0.0, avgR/wypełnioną=0.0, avgR/czasowy=0.0, SE=0.0, ±2SE=0.0, maxDD=0.0, seria strat=0.
- us500 B: sygnały=171, wypełnione=4 (2.3%), TP=4 (2.3%), SL=0 (0.0%), czas=0 (0.0%), avgR/syg=0.0548, avgR/wypełnioną=2.3446, avgR/czasowy=0.0, SE=0.0527, ±2SE=0.1054, maxDD=0.0, seria strat=0.
- us500 razem: sygnały=171, wypełnione=4 (2.3%), TP=4 (2.3%), SL=0 (0.0%), czas=0 (0.0%), avgR/syg=0.0548, avgR/wypełnioną=2.3446, avgR/czasowy=0.0, SE=0.0527, ±2SE=0.1054, maxDD=0.0, seria strat=0.
- uk100 A: sygnały=462, wypełnione=1 (0.2%), TP=0 (0.0%), SL=0 (0.0%), czas=1 (0.2%), avgR/syg=0.0024, avgR/wypełnioną=1.093, avgR/czasowy=1.093, SE=0.0, ±2SE=0.0, maxDD=0.0, seria strat=0.
- uk100 B: sygnały=389, wypełnione=1 (0.3%), TP=0 (0.0%), SL=1 (0.3%), czas=0 (0.0%), avgR/syg=-0.0027, avgR/wypełnioną=-1.05, avgR/czasowy=0.0, SE=0.0, ±2SE=0.0, maxDD=1.05, seria strat=1.
- uk100 razem: sygnały=3133, wypełnione=4 (0.1%), TP=1 (0.0%), SL=3 (0.1%), czas=0 (0.0%), avgR/syg=-0.0002, avgR/wypełnioną=-0.175, avgR/czasowy=0.0, SE=0.7578, ±2SE=1.5155, maxDD=3.15, seria strat=3.
- eurusd A: sygnały=459, wypełnione=1 (0.2%), TP=0 (0.0%), SL=1 (0.2%), czas=0 (0.0%), avgR/syg=-0.0023, avgR/wypełnioną=-1.05, avgR/czasowy=0.0, SE=0.0, ±2SE=0.0, maxDD=1.05, seria strat=1.
- eurusd B: sygnały=342, wypełnione=1 (0.3%), TP=0 (0.0%), SL=1 (0.3%), czas=0 (0.0%), avgR/syg=-0.0031, avgR/wypełnioną=-1.05, avgR/czasowy=0.0, SE=0.0, ±2SE=0.0, maxDD=1.05, seria strat=1.
- eurusd razem: sygnały=1741, wypełnione=4 (0.2%), TP=0 (0.0%), SL=3 (0.2%), czas=1 (0.1%), avgR/syg=-0.0016, avgR/wypełnioną=-0.6779, avgR/czasowy=0.4385, SE=0.3223, ±2SE=0.6445, maxDD=2.7115, seria strat=2.
- usdjpy A: sygnały=448, wypełnione=1 (0.2%), TP=1 (0.2%), SL=0 (0.0%), czas=0 (0.0%), avgR/syg=0.0035, avgR/wypełnioną=1.5584, avgR/czasowy=0.0, SE=0.0, ±2SE=0.0, maxDD=0.0, seria strat=0.
- usdjpy B: sygnały=427, wypełnione=1 (0.2%), TP=0 (0.0%), SL=1 (0.2%), czas=0 (0.0%), avgR/syg=-0.0025, avgR/wypełnioną=-1.05, avgR/czasowy=0.0, SE=0.0, ±2SE=0.0, maxDD=1.05, seria strat=1.
- usdjpy razem: sygnały=2499, wypełnione=5 (0.2%), TP=1 (0.0%), SL=3 (0.1%), czas=1 (0.0%), avgR/syg=0.0002, avgR/wypełnioną=0.1247, avgR/czasowy=1.3237, SE=0.6629, ±2SE=1.3257, maxDD=2.1, seria strat=2.
- gold A: sygnały=391, wypełnione=1 (0.3%), TP=1 (0.3%), SL=0 (0.0%), czas=0 (0.0%), avgR/syg=0.0053, avgR/wypełnioną=2.0623, avgR/czasowy=0.0, SE=0.0, ±2SE=0.0, maxDD=0.0, seria strat=0.
- gold B: sygnały=391, wypełnione=1 (0.3%), TP=0 (0.0%), SL=1 (0.3%), czas=0 (0.0%), avgR/syg=-0.0027, avgR/wypełnioną=-1.05, avgR/czasowy=0.0, SE=0.0, ±2SE=0.0, maxDD=1.05, seria strat=1.
- gold razem: sygnały=1541, wypełnione=4 (0.3%), TP=2 (0.1%), SL=1 (0.1%), czas=1 (0.1%), avgR/syg=0.0023, avgR/wypełnioną=0.8836, avgR/czasowy=0.7033, SE=0.6386, ±2SE=1.2772, maxDD=1.05, seria strat=1.

### W1 vs W0 vs W2 (avgR/syg, okres razem)
- us500: W0=0.0548, W1=0.096, W2=0.0914.
- uk100: W0=-0.0002, W1=0.002, W2=-0.0003.
- eurusd: W0=-0.0016, W1=0.0017, W2=-0.0008.
- usdjpy: W0=0.0002, W1=0.0006, W2=0.0011.
- gold: W0=0.0023, W1=-0.0008, W2=-0.0012.

### Baseline vs setupy (okres razem, avgR setupów vs mediana losowa R)
- us500: setupów=0.0548, mediana losowa=-2.55, p5=-2.55, p95=-1.9414, percentyl setupów=100.0.
- uk100: setupów=-0.0002, mediana losowa=-0.1021, p5=-1.3005, p95=0.95, percentyl setupów=58.6.
- eurusd: setupów=-0.0016, mediana losowa=-0.05, p5=-1.0726, p95=0.9845, percentyl setupów=53.4.
- usdjpy: setupów=0.0002, mediana losowa=-0.1926, p5=-1.1811, p95=0.8914, percentyl setupów=60.0.
- gold: setupów=0.0023, mediana losowa=-0.3461, p5=-1.675, p95=0.95, percentyl setupów=63.6.

### Benchmark Donchian 55 vs setupy W0 (okres razem, avgR/syg)
- us500: benchmark=0.0, W0=0.0548.
- uk100: benchmark=0.0082, W0=-0.0002.
- eurusd: benchmark=-0.0036, W0=-0.0016.
- usdjpy: benchmark=-0.0017, W0=0.0002.
- gold: benchmark=-0.0044, W0=0.0023.
