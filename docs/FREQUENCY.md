# FREQUENCY — Analiza częstotliwości wypełnień transakcji (W0 vs W3)

Opracowane na podstawie backtestu uruchomionego wyłącznie na danych z `data_cache/` (brak sieci). Okresy: A = 2016-2021, B = 2022-2026, razem = 2016-2026. Instrumenty: us500, uk100, eurusd, usdjpy, gold. Koszt transakcji: 0.05R. Reguła jednej pozycji na instrument. RR = 2.5, SL = 1.0-3.0 ATR.

Wariant W3 został zweryfikowany i naprawiony (patrz `docs/AUDIT_W3.md`): SL i TP są liczone od faktycznej ceny wejścia (open następnej świecy), a nie od poziomu zlecenia oczekującego. Po poprawce W3 nie wykazuje istotnej statystycznie przewagi nad zerem.

## (a) Liczba sygnałów, wypełnień i wypełnienia na rok/tydzień — per instrument i wariant

### Okres A (2016-2021)

| Instrument | W0 sygnały | W0 wypełnione | W0 % | W0 na rok | W0 na tydzień | W3 sygnały | W3 wypełnione | W3 % | W3 na rok | W3 na tydzień |
|------------|------------|---------------|------|-----------|---------------|------------|---------------|------|-----------|---------------|
| us500 | 109 | 74 | 67.89% | 12.3 | 0.24 | 96 | 96 | 100.0% | 16.0 | 0.31 |
| uk100 | 134 | 83 | 61.94% | 13.8 | 0.26 | 111 | 111 | 100.0% | 18.5 | 0.35 |
| eurusd | 143 | 70 | 48.95% | 11.7 | 0.22 | 109 | 109 | 100.0% | 18.2 | 0.35 |
| usdjpy | 129 | 74 | 57.36% | 12.3 | 0.24 | 110 | 110 | 100.0% | 18.3 | 0.35 |
| gold | 134 | 72 | 53.73% | 12.0 | 0.23 | 107 | 107 | 100.0% | 17.8 | 0.34 |
| **Suma** | **649** | **373** | **57.47%** | **62.2** | **1.19** | **533** | **533** | **100.0%** | **88.8** | **1.70** |

### Okres B (2022-2026)

| Instrument | W0 sygnały | W0 wypełnione | W0 % | W0 na rok | W0 na tydzień | W3 sygnały | W3 wypełnione | W3 % | W3 na rok | W3 na tydzień |
|------------|------------|---------------|------|-----------|---------------|------------|---------------|------|-----------|---------------|
| us500 | 117 | 74 | 63.25% | 14.8 | 0.28 | 92 | 92 | 100.0% | 18.4 | 0.35 |
| uk100 | 110 | 66 | 60.00% | 13.2 | 0.25 | 91 | 91 | 100.0% | 18.2 | 0.35 |
| eurusd | 107 | 57 | 53.27% | 11.4 | 0.22 | 92 | 92 | 100.0% | 18.4 | 0.35 |
| usdjpy | 123 | 54 | 43.90% | 10.8 | 0.21 | 85 | 85 | 100.0% | 17.0 | 0.33 |
| gold | 118 | 68 | 57.63% | 13.6 | 0.26 | 89 | 89 | 100.0% | 17.8 | 0.34 |
| **Suma** | **575** | **319** | **55.48%** | **63.8** | **1.22** | **449** | **449** | **100.0%** | **89.8** | **1.72** |

### Okres razem (2016-2026)

| Instrument | W0 sygnały | W0 wypełnione | W0 % | W0 na rok | W0 na tydzień | W3 sygnały | W3 wypełnione | W3 % | W3 na rok | W3 na tydzień |
|------------|------------|---------------|------|-----------|---------------|------------|---------------|------|-----------|---------------|
| us500 | 225 | 147 | 65.33% | 13.4 | 0.26 | 187 | 187 | 100.0% | 17.0 | 0.33 |
| uk100 | 243 | 149 | 61.32% | 13.5 | 0.26 | 202 | 202 | 100.0% | 18.4 | 0.35 |
| eurusd | 250 | 127 | 50.80% | 11.5 | 0.22 | 201 | 201 | 100.0% | 18.3 | 0.35 |
| usdjpy | 254 | 127 | 50.00% | 11.5 | 0.22 | 194 | 194 | 100.0% | 17.6 | 0.34 |
| gold | 251 | 139 | 55.38% | 12.6 | 0.24 | 196 | 196 | 100.0% | 17.8 | 0.34 |
| **Suma** | **1223** | **689** | **56.34%** | **62.6** | **1.20** | **980** | **980** | **100.0%** | **89.1** | **1.71** |

## (b) Suma po 5 instrumentach — wypełnione na tydzień i odsetek tygodni z ≥1 wypełnioną

| Okres | Wariant | Wypełnione | Tygodnie | Wypełnione/tydzień | Tygodnie z ≥1 fill | % tygodni z ≥1 fill |
|-------|---------|------------|----------|-------------------|-------------------|---------------------|
| A | W0 | 373 | 314 | 1.19 | 232 | 73.9% |
| A | W3 | 533 | 314 | 1.70 | 268 | 85.4% |
| B | W0 | 319 | 261 | 1.22 | 197 | 75.5% |
| B | W3 | 449 | 261 | 1.72 | 219 | 83.9% |
| Razem | W0 | 689 | 574 | 1.20 | 428 | 74.6% |
| Razem | W3 | 980 | 574 | 1.71 | 487 | 84.8% |

## (c) avgR na wypełnioną, SE, ±2SE, liczba transakcji n

| Okres | Wariant | avgR/wypełnioną | SE | ±2SE | n | Istotne statystycznie? |
|-------|---------|-----------------|-----|-------|----|------------------------|
| A | W0 | 0.008 | 0.0695 | 0.1391 | 373 | NIE |
| A | W3 | -0.0 | 0.0527 | 0.1054 | 533 | NIE |
| B | W0 | 0.137 | 0.0771 | 0.1542 | 319 | NIE |
| B | W3 | 0.0975 | 0.0605 | 0.1209 | 449 | NIE |
| Razem | W0 | 0.0726 | 0.0518 | 0.1036 | 689 | NIE |
| Razem | W3 | 0.0468 | 0.0399 | 0.0797 | 980 | NIE |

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
| us500 | 0.143 | 187 |
| uk100 | -0.189 | 202 |
| eurusd | 0.025 | 201 |
| usdjpy | 0.069 | 194 |
| gold | 0.199 | 196 |

## (d) Zakres dat danych per instrument

| Instrument | Liczba świec D1 | Pierwsza data | Ostatnia data |
|------------|-----------------|---------------|---------------|
| us500 | 16303 | 1962-01-02 | 2026-12-04 |
| uk100 | 10840 | 1984-01-03 | 2026-12-04 |
| eurusd | 5953 | 2003-12-01 | 2026-12-06 |
| usdjpy | 7778 | 1996-10-30 | 2026-12-04 |
| gold | 5510 | 2000-08-31 | 2026-12-04 |

## Przyczyna niskiej liczby wypełnień

W wariancie W0 (obecne zachowanie) sygnał generuje zlecenie oczekujące typu BUY_STOP/SELL_STOP na poziomie `entry` (`core/setups.py`). Zlecenie jest ważne tylko przez `VALID_BARS = 3` świece po sygnale (`core/config.py`). Cena musi trafić przez poziom entry w ciągu tych 3 świec, w przeciwnym razie sygnał wygasa (EXPIRED). Ponieważ poziom entry jest ustawiony powyżej high (LONG) lub poniżej low (SHORT) świecy sygnałowej z buforem 0.1 ATR (`ENTRY_BUFFER_ATR = 0.1`), większość sygnałów nie jest wypełniana. Zmiana `data_cache/` (uzupełnienie pełnej historii, np. us500 od 1962) zwiększyła liczbę sygnałów i wypełnień W0, ale nie zmieniła logiki (patrz `docs/AUDIT_W3.md`).

## Werdykt

**Czy W3 daje średnio >=1 wypełnioną transakcję tygodniowo łącznie (suma 5 instrumentów)?**
- TAK. W3 daje 1.71 wypełnione transakcje na tydzień (okres razem), co przekracza wymóg 1 na tydzień. W okresach A i B: 1.70 i 1.72 odpowiednio.

**Czy avgR jest statystycznie odróżnialny od zera (|avgR| > 2SE i n >= 100 i percentyl vs baseline >= 95)?**
- W3 (razem): NIE — avgR = 0.0468, 2SE = 0.0797 (|0.0468| < 0.0797), n = 980 ≥ 100, ale percentyl vs baseline = 56.4 < 95.
- W3 (okres B): NIE — avgR = 0.0975, 2SE = 0.1209.
- W3 (okres A): NIE — avgR ≈ -0.0, 2SE = 0.1054.
- W0 (razem): NIE — avgR = 0.0726, 2SE = 0.1036.

Wszystkie liczby pochodzą z uruchomionego backtestu (dane wyłącznie z `data_cache/`, bez sieci). Wynik backtestu to hipoteza, nie gwarancja przyszłych zysków.

