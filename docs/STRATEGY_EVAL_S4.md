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
| us500 | 0 | 0.0 | 0 | 0.0 | 0 | 0.0 | 0.0 | OBSERWACJA |
| uk100 | 0 | 0.0 | 68 | -0.1911 | 72 | 0.0898 | 0.159 | OBSERWACJA |
| eurusd | 0 | 0.0 | 60 | -0.0492 | 69 | 0.0793 | 0.1507 | OBSERWACJA |
| usdjpy | 0 | 0.0 | 60 | -0.0474 | 67 | -0.1081 | 0.1478 | OBSERWACJA |
| gold | 0 | 0.0 | 55 | -0.1325 | 72 | 0.0976 | 0.1504 | OBSERWACJA |

Zapisano: core\strategy_map.json i docs\STRATEGY_EVAL_S4.md
