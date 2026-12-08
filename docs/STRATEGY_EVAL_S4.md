# Ocena strategii S4 (Trend 50/200 + Pivot)

Okresy: D (do 2015-12-31), V (2016-01-01 .. 2021-12-31), H (od 2022-01-01).
Koszt transakcji: 0.05 R. Jedna pozycja na instrument. SL przed TP. Gap = wypełnienie po open.

Kryteria KANDYDAT: n_D >= 100, avgR_D > 0, n_V >= 30, avgR_V > 0,
oraz w H: avgR_H > 0, n_H >= 30, avgR_H / SE_H >= 2.0. W przeciwnym razie OBSERWACJA.

Uwaga o wielokrotnym testowaniu: ocena przeprowadzona na tych samych danych
historycznych dla wszystkich instrumentów i trzech okresów podnosi ryzyko
doboru do danych (data mining). Wyniki wymagają weryfikacji out-of-sample.

| Instrument | n_D | avgR_D | n_V | avgR_V | n_H | avgR_H | SE_H | status |
|------------|-----|--------|-----|--------|-----|--------|------|--------|
| us500 | 810 | 0.0314 | 79 | 0.0334 | 75 | 0.0785 | 0.1553 | OBSERWACJA |
| uk100 | 447 | 0.0534 | 92 | -0.0786 | 72 | 0.0898 | 0.159 | OBSERWACJA |
| eurusd | 150 | 0.0457 | 83 | 0.0275 | 69 | 0.0832 | 0.1503 | OBSERWACJA |
| usdjpy | 266 | -0.0806 | 82 | -0.0101 | 67 | -0.1081 | 0.1478 | OBSERWACJA |
| gold | 175 | 0.1232 | 79 | -0.1055 | 72 | 0.1008 | 0.1501 | OBSERWACJA |

Zapisano: core\strategy_map.json i docs\STRATEGY_EVAL_S4.md

## Przyczyna n_D = 0 i naprawa

Przyczyną braku transakcji w okresie D (n_D = 0 dla wszystkich instrumentów) nie był brak przewagi strategii, lecz źródło danych w `scripts/evaluate_strategy.py`.

Funkcja `_load_df` wywoływała `data_loader.fetch_d1(cfg["yahoo"], ...)` — tzn. cache CSV pod kluczem tickra Yahoo (np. `^GSPC_D1.csv`). Pipeline (`run_daily.py`) nadpisuje te pliki danymi 10-letnimi (ok. 2016–2026), przez co w okresie D (do 2015-12-31) nie było świec i symulacja zwracała 0 transakcji. Pełna historia (us500 od 1928, uk100 od 1984, eurusd od 2003, usdjpy od 1996, gold od 2000) znajduje się pod nazwami instrumentów (`us500_D1.csv` itp.).

Naprawa: `_load_df` najpierw wczytuje pełną historię z cache pod nazwą instrumentu (`fetch_d1(symbol, period="max", use_cache=True)`), a dopiero przy braku cache fallbackuje na tickr Yahoo. Dodano też kontrolę: jeśli w danym okresie są świece, a liczba transakcji wynosi 0, skrypt wypisuje `BŁĄD <symbol>: okres <D|V|H> ma <n> świec ale 0 transakcji S4` i kończy się kodem 1.

Wynik po naprawie: każdy instrument ma transakcje we wszystkich okresach (D: us500 810, uk100 447, eurusd 150, usdjpy 266, gold 175; V: 79–92; H: 67–75). Żaden instrument nie spełnia kryteriów KANDYDAT (głównie `avgR_H / SE_H < 2.0`), więc wszystkie pozostają na statusie OBSERWACJA — zgodnie z dotychczasowymi zasadami w `core/strategy_map.json`.
