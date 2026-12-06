# CRITERIA_3A — Formalne kryteria akceptacyjne etapu 3A (weryfikacja silnika)

## Cel etapu 3A

Etap 3A ma potwierdzić, że reguły detekcji setupów (PULLBACK, INSIDE_BAR, BREAKOUT) zdefiniowane w `core/setups.py` oraz parametry strategii z `core/config.py` (RR=2.5, SL_MIN/MAX_ATR, VALID_BARS=3, TIME_EXIT_BARS=20, itd.) dają wyniki statystycznie lepsze od losowego wejścia w kierunku reżimu i od prostego benchmarku Donchian 55, przy zachowaniu przyczynowości (brak lookahead). Weryfikacja opiera się wyłącznie na wynikach backtestu w `docs/BACKTEST.md` (okresy A=2016-2021, B=2022-2026, razem) oraz istniejących testach jednostkowych.

## Tabela kryteriów akceptacyjnych 3A

| ID | Kryterium | Próg (mierzalny) | Źródło danych w BACKTEST.md |
|----|-----------|------------------|------------------------------|
| K1 | Minimalna liczba sygnałów w okresie razem (żeby wynik nie był przypadkiem) | >= 50 sygnałów na instrument | Sekcja "Wnioski (wyłącznie liczby)" — W0, liczba sygnałów |
| K2 | Dodatni avgR/syg w okresie razem (W0) | > 0 | Tabela zbiorcza — okres razem, kolumna W0 avgR/syg |
| K3 | Spójność znaku avgR/syg (W0) między okresami A i B | Ten sam znak (oba >= 0 lub oba <= 0) | Tabela zbiorcza — okres A i okres B, kolumna W0 avgR/syg |
| K4 | Minimalny percentyl setupów w rozkładzie baseline losowego | >= 60.0 | Tabela "Baseline losowy (500 powtórzeń...)", kolumna "percentyl setupów w rozkładzie baseline" |
| K5 | Setup W0 nie gorszy od benchmarku Donchian 55 (avgR/syg, okres razem) | W0 avgR/syg >= benchmark avgR/syg | Tabela zbiorcza — okres razem (W0) + tabela "Benchmark Donchian 55" (okres razem) |
| K6 | Brak lookahead w detekcji i symulacji | Wszystkie testy w `tests/test_baseline_benchmark.py` oraz `test_no_lookahead` w `tests/test_setups.py` przechodzą | `tests/test_baseline_benchmark.py`, `tests/test_setups.py` |
| K7 | Wybór wariantu wyjścia W0/W1/W2 z uzasadnieniem | Wariant wybrany i udokumentowany; W0 jako baza (aktualnie wdrożony w `core/`) | Sekcja "W1 vs W0 vs W2 (avgR/syg, okres razem)" |

## Tabela ocen — instrumenty (okres razem, W0)

| Instrument | K1 sygnaly>=50 | K2 avgR>0 razem | K3 znak A==B | K4 percentyl>=60 | K5 W0>=benchmark | K6 brak lookahead | Werdykt per instrument |
|------------|----------------|-----------------|--------------|------------------|------------------|-------------------|------------------------|
| us500 | ZALICZONE (171) | ZALICZONE (0.0548) | ZALICZONE (A=0.0, B=0.0548) | ZALICZONE (100.0) | ZALICZONE (0.0548 >= 0.0) | ZALICZONE | **ZALICZONE** |
| uk100 | ZALICZONE (3133) | NIEZALICZONE (-0.0002) | NIEZALICZONE (A=0.0024, B=-0.0027) | NIEZALICZONE (58.6) | NIEZALICZONE (-0.0002 < 0.0082) | ZALICZONE | **NIEZALICZONE** |
| eurusd | ZALICZONE (1741) | NIEZALICZONE (-0.0016) | ZALICZONE (oba ujemne: A=-0.0023, B=-0.0031) | NIEZALICZONE (53.4) | ZALICZONE (-0.0016 >= -0.0036) | ZALICZONE | **NIEZALICZONE** |
| usdjpy | ZALICZONE (2499) | ZALICZONE (0.0002) | NIEZALICZONE (A=0.0035, B=-0.0025) | ZALICZONE (60.0) | ZALICZONE (0.0002 >= -0.0017) | ZALICZONE | **NIEZALICZONE** |
| gold | ZALICZONE (1541) | ZALICZONE (0.0023) | NIEZALICZONE (A=0.0053, B=-0.0027) | ZALICZONE (63.6) | ZALICZONE (0.0023 >= -0.0044) | ZALICZONE | **NIEZALICZONE** |

Liczby sygnałów (K1) za `docs/BACKTEST.md`, sekcja "Wnioski (wyłącznie liczby)", W0, okres razem: us500=171, uk100=3133, eurusd=1741, usdjpy=2499, gold=1541.

## Wybór wariantu wyjścia (K7)

Z `docs/BACKTEST.md`, sekcja "W1 vs W0 vs W2 (avgR/syg, okres razem)":

| Instrument | W0 avgR/syg | W1 avgR/syg | W2 avgR/syg |
|------------|-------------|-------------|-------------|
| us500 | 0.0548 | 0.096 | 0.0914 |
| uk100 | -0.0002 | 0.002 | -0.0003 |
| eurusd | -0.0016 | 0.0017 | -0.0008 |
| usdjpy | 0.0002 | 0.0006 | 0.0011 |
| gold | 0.0023 | -0.0008 | -0.0012 |

**Decyzja:** W0 (aktualnie wdrożony w `core/setups.py` i `core/state.py`) pozostaje wariantem bazowym. W1 i W2 są udokumentowane jako alternatywy do ewentualnego wdrożenia po analizie przyczyn różnic w avgR/syg. Nie zmieniamy kodu w tym etapie.

## Ocena stanu na dziś

Wszystkie 58 testów pytest przechodzi (poprzedni wpis w `docs/PROGRESS.md`). Brak lookahead (K6) jest spełnione globalnie.

Tylko **us500** spełnia wszystkie kryteria K1-K6.

Pozostałe instrumenty mają NIEZALICZONE na co najmniej jednym kluczowym kryterium:
- uk100: K2 (avgR ujemny), K3 (zmiana znaku A->B), K4 (percentyl 58.6 < 60), K5 (gorszy od benchmarku)
- eurusd: K2 (avgR ujemny), K4 (percentyl 53.4 < 60)
- usdjpy: K3 (zmiana znaku A->B)
- gold: K3 (zmiana znaku A->B)

## Wer dykt 3A

**NIEZAKOŃCZONY**

Etap 3A nie może zostać uznany za zakończony dla wszystkich 5 instrumentów. Tylko us500 spełnia wszystkie kryteria akceptacyjne.

### Lista brakujących prac (wynikająca z werdyktu)

1. Dla uk100, eurusd, usdjpy, gold: przeanalizować przyczynę rozbieżności znaku avgR/syg między okresami A i B (K3) — czy to zmiana reżimu rynkowego, czy błąd w regułach setupów.
2. Dla uk100, eurusd: zbadać przyczynę ujemnego avgR/syg w okresie razem (K2) — czy strukturalny problem z regułami, czy okresowość.
3. Dla uk100, eurusd: zwiększyć percentyl względem baseline losowego (K4) — obecnie poniżej 60.0.
4. Rozważyć odrzucenie instrumentów niezaliczonych z listy startowej lub zmianę parametrów (SL_MIN_ATR, SL_MAX_ATR, RR, VALID_BARS, TIME_EXIT_BARS) i ponowny backtest.
5. Ponownie uruchomić `python -m core.backtest --years 10` po ewentualnych zmianach i zweryfikować kryteria 3A ponownie.
6. Dopiero po spełnieniu kryteriów K1-K6 dla wszystkich instrumentów (lub świadomym odrzuceniu niektórych z listy startowej) można uznać 3A za zakończony.
