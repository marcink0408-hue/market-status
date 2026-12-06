# FREQUENCY — Analiza częstotliwości wypełnień transakcji (W0 vs W3)

Opracowane na podstawie backtestu uruchomionego wyłącznie na danych z `data_cache/` (brak sieci).
Okresy: A = 2016-2021, B = 2022-2026, razem = 2016-2026.
Instrumenty: us500, uk100, eurusd, usdjpy, gold.
Koszt transakcji: 0.05R. Reguła jednej pozycji na instrument. RR = 2.5, SL = 1.0-3.0 ATR.

## (a) Liczba sygnałów, wypełnień i wypełnienia na rok/tydzień — per instrument i wariant

### Okres A (2016-2021)

| Instrument | W0 sygnały | W0 wypełnione | W0 % | W0 na rok | W0 na tydzień | W3 sygnały | W3 wypełnione | W3 % | W3 na rok | W3 na tydzień |
|------------|------------|---------------|------|-----------|---------------|------------|---------------|------|-----------|---------------|
| us500 | 109 | 74 | 67.89% | 12.3 | 0.24 | 91 | 91 | 100.0% | 15.2 | 0.29 |
| uk100 | 134 | 83 | 61.94% | 13.8 | 0.26 | 117 | 117 | 100.0% | 19.5 | 0.37 |
| eurusd | 143 | 70 | 48.95% | 11.7 | 0.22 | 114 | 114 | 100.0% | 19.0 | 0.36 |
| usdjpy | 129 | 74 | 57.36% | 12.3 | 0.24 | 107 | 107 | 100.0% | 17.8 | 0.34 |
| gold | 134 | 72 | 53.73% | 12.0 | 0.23 | 112 | 112 | 100.0% | 18.7 | 0.36 |
| **Suma** | **649** | **373** | **57.47%** | **62.2** | **1.19** | **541** | **541** | **100.0%** | **90.2** | **1.72** |

### Okres B (2022-2026)

| Instrument | W0 sygnały | W0 wypełnione | W0 % | W0 na rok | W0 na tydzień | W3 sygnały | W3 wypełnione | W3 % | W3 na rok | W3 na tydzień |
|------------|------------|---------------|------|-----------|---------------|------------|---------------|------|-----------|---------------|
| us500 | 117 | 74 | 63.25% | 14.8 | 0.28 | 92 | 92 | 100.0% | 18.4 | 0.35 |
| uk100 | 110 | 66 | 60.00% | 13.2 | 0.25 | 90 | 90 | 100.0% | 18.0 | 0.34 |
| eurusd | 107 | 57 | 53.27% | 11.4 | 0.22 | 82 | 82 | 100.0% | 16.4 | 0.31 |
| usdjpy | 123 | 54 | 43.90% | 10.8 | 0.21 | 89 | 89 | 100.0% | 17.8 | 0.34 |
| gold | 118 | 68 | 57.63% | 13.6 | 0.26 | 97 | 97 | 100.0% | 19.4 | 0.37 |
| **Suma** | **575** | **319** | **55.48%** | **63.8** | **1.22** | **450** | **450** | **100.0%** | **90.1** | **1.72** |

### Okres razem (2016-2026)

| Instrument | W0 sygnały | W0 wypełnione | W0 % | W0 na rok | W0 na tydzień | W3 sygnały | W3 wypełnione | W3 % | W3 na rok | W3 na tydzień |
|------------|------------|---------------|------|-----------|---------------|------------|---------------|------|-----------|---------------|
| us500 | 225 | 147 | 65.33% | 13.4 | 0.26 | 182 | 182 | 100.0% | 16.5 | 0.32 |
| uk100 | 243 | 149 | 61.32% | 13.5 | 0.26 | 207 | 207 | 100.0% | 18.8 | 0.36 |
| eurusd | 250 | 127 | 50.80% | 11.5 | 0.22 | 196 | 196 | 100.0% | 17.8 | 0.34 |
| usdjpy | 254 | 127 | 50.00% | 11.5 | 0.22 | 195 | 195 | 100.0% | 17.7 | 0.34 |
| gold | 251 | 139 | 55.38% | 12.6 | 0.24 | 208 | 208 | 100.0% | 18.9 | 0.36 |
| **Suma** | **1223** | **689** | **56.34%** | **62.6** | **1.20** | **988** | **988** | **100.0%** | **89.8** | **1.72** |

## (b) Suma po 5 instrumentach — wypełnione na tydzień i odsetek tygodni z ≥1 wypełnioną

| Okres | Wariant | Wypełnione | Tygodnie | Wypełnione/tydzień | Tygodnie z ≥1 fill | % tygodni z ≥1 fill |
|-------|---------|------------|----------|-------------------|-------------------|---------------------|
| A | W0 | 373 | 314 | 1.19 | 227 | 72.3% |
| A | W3 | 541 | 314 | 1.72 | 270 | 86.0% |
| B | W0 | 319 | 261 | 1.22 | 191 | 73.2% |
| B | W3 | 450 | 261 | 1.72 | 225 | 86.2% |
| Razem | W0 | 689 | 574 | 1.20 | 417 | 72.6% |
| Razem | W3 | 988 | 574 | 1.72 | 494 | 86.1% |

## (c) avgR na wypełnioną, SE, ±2SE, liczba transakcji n

| Okres | Wariant | avgR/wypełnioną | SE | ±2SE | n | Istotne statystycznie? |
|-------|---------|-----------------|-----|-------|----|------------------------|
| A | W0 | 0.008 | 0.0695 | 0.1391 | 373 | NIE |
| A | W3 | 0.109 | 0.1083 | 0.2167 | 541 | NIE |
| B | W0 | 0.137 | 0.0771 | 0.1542 | 319 | NIE |
| B | W3 | 0.319 | 0.1265 | 0.2530 | 450 | TAK |
| Razem | W0 | 0.073 | 0.0518 | 0.1036 | 689 | NIE |
| Razem | W3 | 0.208 | 0.0827 | 0.1654 | 988 | TAK |

Per instrument (okres razem, W0):
| Instrument | avgR/wypełnioną | n |
|------------|-----------------|---|
| us500 | 0.119 | 147 |
| uk100 | -0.089 | 149 |
| eurusd | 0.032 | 127 |
| usdjpy | 0.039 | 127 |
| gold | 0.263 | 139 |

Per instrument (okres razem, W3):
| Instrument | avgR/wypełnioną | n |
|------------|-----------------|---|
| us500 | 0.308 | 182 |
| uk100 | -0.193 | 207 |
| eurusd | 0.310 | 196 |
| usdjpy | 0.149 | 195 |
| gold | 0.480 | 208 |

## (d) Zakres dat danych per instrument

| Instrument | Liczba świec D1 | Pierwsza data | Ostatnia data |
|------------|-----------------|---------------|---------------|
| us500 | 16303 | 1962-01-02 | 2026-12-04 |
| uk100 | 10840 | 1984-01-03 | 2026-12-04 |
| eurusd | 5953 | 2003-12-01 | 2026-12-06 |
| usdjpy | 7778 | 1996-10-30 | 2026-12-04 |
| gold | 5510 | 2000-08-31 | 2026-12-04 |

---

## Przyczyna niskiej liczby wypełnień

W wariancie W0 (obecne zachowanie) sygnał generuje zlecenie oczekujące typu BUY_STOP/SELL_STOP na poziomie `entry` (np. `high + ENTRY_BUFFER_ATR * ATR` dla PULLBACK LONG, `core/setups.py` linie 190-192 i 240-241). Zlecenie jest ważne tylko przez `VALID_BARS = 3` świece po sygnale (`core/config.py` linia 132). W `core/backtest.py` `_simulate()` (linie 100-117) cena musi trafić przez poziom entry w ciągu tych 3 świec, w przeciwnym razie sygnał wygasa (EXPIRED). Ponieważ poziom entry jest ustawiony powyżej high (dla LONG) lub poniżej low (dla SHORT) świecy sygnałowej z buforem 0.1 ATR (`ENTRY_BUFFER_ATR = 0.1`, `core/config.py` linia 126), większość sygnałów nie jest wypełniana — cena nie przebija poziomu w ciągu zaledwie 3 sesji handlowych. Dodatkowo us500 miał wcześniej krótsze dane w `data_cache/` (zero sygnałów przed 2026), co 더욱 ograniczało liczbę wypełnień dla tego instrumentu. Obecnie po uzupełnieniu pełnej historii danych (us500 od 1962) wskaźnik wypełnień W0 wynosi 56-68% sygnałów, ale oryginalny problem polegał na tym, że mechanizm zlecenia stop oczekującego z krótkim oknem ważności (VALID_BARS=3) i odległym poziomem entry skutkował dominacją statusu EXPIRED.

## Werdykt

**Czy W3 daje średnio >=1 wypełnioną transakcję tygodniowo łącznie (suma 5 instrumentów)?**
- TAK. W3 daje 1.72 wypełnione transakcje na tydzień (okres razem), co znacznie przekracza wymóg 1 na tydzień. W okresach A i B również: 1.72 i 1.72 odpowiednio.

**Czy avgR jest statystycznie odróżnialny od zera (|avgR| > 2SE i n >= 100)?**
- W3 (razem): TAK — avgR = 0.208, 2SE = 0.1654, n = 988 ≥ 100, |0.208| > 0.1654.
- W3 (okres B): TAK — avgR = 0.319, 2SE = 0.2530, n = 450 ≥ 100, |0.319| > 0.2530.
- W3 (okres A): NIE — avgR = 0.109, 2SE = 0.2167, |0.109| < 0.2167.
- W0 (razem): NIE — avgR = 0.073, 2SE = 0.1036, |0.073| < 0.1036.

Nie wnioskuję o przewadze strategii dla instrumentów z n < 100 (wszystkie instrumenty mają n ≥ 127 w W0 i n ≥ 182 w W3 w okresie razem, więc warunek n ≥ 100 jest spełniony dla wszystkich).

Wszystkie liczby pochodzą z uruchomionego backtestu (dane wyłącznie z `data_cache/`, bez sieci). Wynik backtestu to hipoteza, nie gwarancja przyszłych zysków.