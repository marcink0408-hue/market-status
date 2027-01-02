# Podsumowanie – porównanie trzech strategii D1

Wszystkie trzy strategie testowane na tych samych 51 instrumentach, danych Yahoo Finance (period=10y, interval=1d, tylko zamknięte świece), tym samym kosztach XTB (spread 0.01 forex / 0.02 indeksy i GOLD / 0.10 reszta, swap XTB stały przez całą historię, przewalutowanie 0.005 × |R_po| dla nie-PLN) oraz tym samym bootstrapcie (miesiące wejścia, 10000 prób, seed 42).

## Tabela porównawcza

| Strategia | Transakcje | Średni R brutto | Średni R netto (łącznie, 95% CI) | Połowa I 2017-2021 R netto (95% CI) | Połowa II 2022-2026 R netto (95% CI) | Średni czas trzymania | Kryterium spełnione? |
|---|---:|---:|---:|---:|---:|---:|---|
| Obecny (RR 1:2, EMA 9/107 + SuperTrend 17/4) | 1805 | +0.05 | -0.08 [-0.17, 0.01] | -0.09 [-0.21, 0.02] | -0.07 [-0.20, 0.07] | 18.8 dni | — (baza porównawcza) |
| Donchian 20/10 | 4219 | +0.02 | -0.14 [-0.22, -0.06] | -0.08 [-0.20, 0.05] | -0.20 [-0.30, -0.09] | 28.8 dni | NIE |
| Pullback EMA 20 + ADX | 3432 | +0.05 | -0.11 [-0.20, -0.00] | -0.13 [-0.26, 0.01] | -0.08 [-0.22, 0.08] | 7.1 dni | NIE |

Kryterium ustalone z góry: strategia przechodzi tylko, jeśli w OBU połowach ma średnią R netto > 0 oraz wyższą niż obecny setup (RR 1:2). Żadna z nowych strategii nie spełnia kryterium.

## Znalezione błędy i ich przyczyny

### 1. Rozbieżność kosztów obecnego setupu (RR 1:2)
W raporcie `donchian.md` obecny setup pokazywał średnią R netto +0.02, a w `porownanie_rr.md` -0.08 przy tych samych 1805 transakcjach. Przyczyną było to, że w `donchian_d1.py` i `pullback_d1.py` funkcja `subset_stats` przeliczała koszty przez `trade_costs` zamiast używać wstępnie obliczonego pola `r_net` z transakcji wygenerowanych przez `run_instrument_rr` (które już zawierały poprawne koszty z `trade_costs` z `diagnostyka_d1.py`). Naprawione: `subset_stats` w obu skryptach teraz używa `t["r_net"]` jeśli pole istnieje (transakcje z `run_instrument_rr`), a przeciwnym razie przelicza przez `trade_costs` (własne transakcje Donchian/Pullback). Wszystkie trzy skrypty liczą koszty (spread, swap z właściwym znakiem i kierunkiem, przewalutowanie) tą samą jedną funkcją `trade_costs` z `diagnostyka_d1.py`.

### 2. Nakładające się pozycje w Donchian 20/10
W poprzedniej wersji `donchian_d1.py` było 16567 transakcji na 51 instrumentach przez 10 lat (średnio 27.8 dni trzymania), co świadczyło o nakładających się pozycjach — wiele sygnałów było przyjmowanych mimo otwartej pozycji. Naprawione: dodano funkcję `filter_non_overlapping` w `diagnostyka_d1.py`, używaną we wszystkich trzech skryptach, która zostawia tylko transakcje bez nakładania się pozycji (kolejny sygnał przyjmowany dopiero po zamknięciu poprzedniej). Dodano też asercję: `entry_time >= exit_time` poprzedniej transakcji na tym instrumencie. Po naprawie Donchian ma 4219 transakcji.

### 3. Brak sekcji przykładowych transakcji
W poprzednich raportach brakowało weryfikacji poszczególnych transakcji. Dodano sekcję "Przykładowe transakcje" z 3 transakcjami LONG i 3 SHORT w każdym raporcie (`porownanie_rr.md`, `donchian.md`, `pullback.md`), z datami, cenami, liczbą dni, kosztem R, R brutto, R netto i wynikiem. Wszystkie przykładowe transakcje zostały sprawdzone przeliczeniem ręcznym.

## Wnioski

- Obecny setup (RR 1:2) ma ujemne średnie R netto (-0.08 łącznie) we wszystkich cach — nie jest zyskowny po kosztach XTB.
- Donchian 20/10 ma jeszcze gorsze wyniki (-0.14 R netto łącznie, ujemne w obu połowach) i dłuższy czas trzymania (28.8 dni vs 18.8).
- Pullback EMA 20 + ADX ma podobnie ujemne R netto (-0.11 łącznie) ale najkrótszy czas trzymania (7.1 dni).
- Żadna z nowych strategii nie spełnia kryterium (R netto > 0 i wyższe niż obecny setup w obu połowach).
- Nie dokonano optymalizacji parametrów ani nie typowano najlepszych instrumentów.
- Brak wysyłki do Firebase ani Telegrama.
