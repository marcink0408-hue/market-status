# Runda 2 badań strategii — raport

Wygenerowane skryptem `scripts/run_strategy_research_round2.py` (uruchomiony dokładnie raz).
Wszystkie liczby pochodzą z pliku `output/strategy_research_round2.json`; niczego nie wymyślono.

## Założenia (bez zmian względem rundy 1)

- Podział danych: D do 2015-12-31, V 2016-01-01 do 2021-12-31, H od 2022-01-01.
- Koszt 0.05R na transakcję, jedna pozycja na instrument i strategię, brak lookahead,
  wypełnienie po cenie open przy gapie poza SL, w jednej świecy SL przed TP,
  R = odległość SL od ceny wejścia.
- Reguła kwalifikacji D/V: n_D ≥ 100 i avgR_D > 0 oraz n_V ≥ 30 i avgR_V > 0.
- Strategie S1-S3 i ich implementacja zostały pozostawione bez zmian.

---

## A) Nowa reguła oceny holdoutu (przeliczona bez ponownej symulacji)

Strategia dostaje status **KANDYDAT** tylko gdy: avgR_H > 0, n_H ≥ 30 oraz avgR_H / SE_H ≥ 2.0.
W przeciwnym razie ODRZUCONA. KANDYDAT nie oznacza "sprawdzona" — prawdziwym
potwierdzeniem jest dopiero śledzenie na żywo.

### Tabela ponownej oceny

| Instrument | Strategia | Stary werdykt | Nowy werdykt | n_H | avgR_H | SE_H | t = avgR_H/SE_H |
|------------|-----------|---------------|--------------|-----|--------|------|-----------------|
| us500 | S3 | ODRZUCONA | ODRZUCONA | 117 | -0.0761 | 0.1198 | -0.6352 |
| uk100 | S2 | ODRZUCONA | ODRZUCONA | 106 | -0.2447 | 0.0822 | -2.9769 |
| eurusd | — | None | None | — | — | — | — |
| usdjpy | — | None | None | — | — | — | — |
| gold | S3 | POTWIERDZONA | KANDYDAT | 127 | 0.3418 | 0.1226 | 2.7879 |

W einzigen spełniającym nową regułę jest **gold ze strategią S3 (nr7)** → status **KANDYDAT**.
us500 (S3) i uk100 (S2) mają avgR_H < 0 → ODRZUCONE. eurusd i usdjpy nie miały wybranej
strategii (brak kwalifikującego w D/V).

---

## B) S4 turn_of_month (tylko us500 i uk100, tylko LONG)

Sygnał na zamknięciu przedostatniej sesji miesiąca; wejście po Open ostatniej sesji miesiąca;
wyjście na Close trzeciej sesji następnego miesiąca; SL = 3.0×ATR(14)[t], bez TP.
Kwalifikacja D/V tak jak wcześniej; H uruchomiony tylko dla kwalifikujących się, oceniony
nową regułą z punktu A.

| Instrument | Yahoo | D: n | D: avgR | V: n | V: avgR | Kwalifikuje D/V | H: n | H: avgR | Werdykt H (nowa reguła) |
|------------|-------|------|---------|------|---------|-----------------|------|---------|-------------------------|
| us500 | ^GSPC | 648 | 0.0445 | 72 | 0.0492 | TAK | 59 | 0.0156 | ODRZUCONA |
| uk100 | ^FTSE | 384 | 0.0737 | 72 | 0.0138 | TAK | 59 | -0.0012 | ODRZUCONA |

Oba instrumenty kwalifikują się w D i V, ale w H nie spełniają nowej reguły (avgR_H nie
przekracza progu t ≥ 2.0 / avgR_H > 0 wystarczająco) → **żaden nie otrzymuje statusu KANDYDAT**.

---

## C) Test szerokości NR7 (S3 bez zmian parametrów)

NR7 uruchomiono na 8 nowych rynkach: srebro (SI=F), miedź (HG=F), platyna (PL=F), DAX (^GDAXI),
Nasdaq 100 (^NDX), Nikkei (^N225), GBPUSD=X, AUDUSD=X. Każdy instrument w D, V i H,
bez wyboru instrumentów po wyniku (jedna hipoteza: "NR7 ma dodatnią wartość oczekiwaną
na wielu rynkach"). Instrumenty, których nie da się pobrać, pominięte (żadne nie zostało pominięte).

### Wyniki per instrument (n = liczba transakcji, avgR = średni wynik w R)

| Instrument | Yahoo | D: n | D: avgR | V: n | V: avgR | H: n | H: avgR |
|------------|-------|------|---------|------|---------|------|---------|
| silver | SI=F | 242 | 0.0232 | 118 | -0.1866 | 100 | 0.1986 |
| copper | HG=F | 371 | 0.0203 | 147 | -0.0353 | 109 | -0.1255 |
| platinum | PL=F | 243 | 0.0313 | 46 | -0.0065 | 39 | 0.0269 |
| dax | ^GDAXI | 547 | 0.0263 | 140 | -0.2051 | 116 | 0.0400 |
| nasdaq | ^NDX | 723 | 0.1508 | 161 | 0.2283 | 118 | 0.0025 |
| nikkei | ^N225 | 625 | 0.1189 | 147 | -0.3314 | 109 | -0.2584 |
| gbpusd | GBPUSD=X | 290 | -0.0320 | 133 | 0.0423 | 111 | 0.0120 |
| audusd | AUDUSD=X | 210 | -0.1142 | 153 | -0.0117 | 111 | -0.2015 |

### Statystyka szerokości per okres

t = średnia avgR między instrumentami / (odch. std. avgR między instrumentami / sqrt(k)),
gdzie k = liczba instrumentów.

| Okres | k | Liczba instr. z avgR > 0 | Średnia avgR | t |
|-------|---|--------------------------|--------------|------|
| D (discovery) | 8 | 6 | 0.0281 | 0.9664 |
| V (validation) | 8 | 2 | -0.0633 | -1.0328 |
| H (holdout) | 8 | 5 | -0.0382 | -0.7299 |

### Werdykt

**NR7 NIE POTWIERDZONO jako działający szeroko.**

Warunek "NR7 DZIAŁA SZEROKO" wymaga średniej avgR > 0 w D, V i H oraz t ≥ 2.0 w H.
Średnia avgR jest ujemna w V (-0.0633) i H (-0.0382), a t w H wynosi -0.7299 (< 2.0).
Werdykt: **NIE POTWIERDZONO**.

---

## Zakres danych per instrument

| Instrument | Yahoo | Początek danych | Koniec danych |
|------------|-------|-----------------|---------------|
| us500 | ^GSPC | 1962-01-02 | 2026-12-04 |
| uk100 | ^FTSE | 1984-01-03 | 2026-12-04 |
| eurusd | EURUSD=X | 2003-12-01 | 2026-12-06 |
| usdjpy | USDJPY=X | 1996-10-30 | 2026-12-04 |
| gold | GC=F | 2000-08-31 | 2026-12-04 |
| silver | SI=F | 2000-08-30 | 2026-12-06 |
| copper | HG=F | 2000-08-30 | 2026-12-06 |
| platinum | PL=F | 1997-10-29 | 2026-12-06 |
| dax | ^GDAXI | 1993-12-14 | 2026-12-04 |
| nasdaq | ^NDX | 1985-10-01 | 2026-12-04 |
| nikkei | ^N225 | 1988-04-08 | 2026-12-04 |
| gbpusd | GBPUSD=X | 2003-12-01 | 2026-12-06 |
| audusd | AUDUSD=X | 2006-05-16 | 2026-12-06 |

## Łączna liczba przetestowanych kombinacji (strategia × instrument)

Łącznie dotychczas przetestowanych kombinacji: **25** (15 z rundy 1: 3 strategie × 5 instrumentów
+ 2 nowe z punktu B: S4 na us500 i uk100 + 8 nowe z punktu C: S3 na 8 nowych rynkach).

**Uwaga o wielokrotnym testowaniu:** przy 25 kombinacjach i progu oceny 2SE (t ≥ 2.0) bez korekty
wielokrotnej, oczekiwana liczba wyników uznanych za "istotne" przez przypadek wynosi ok. 25 × 0,05 ≈ 1,25.
Wyniki należy traktować jako hipotezy wymagające weryfikacji na nowych danych (śledzenie na żywo),
a nie jako potwierdzone przewagi.

## Statystyki wykonania — okres 2016–obecnie (V + H)

### (a) Zbiór KANDYDACI (zgodnie z nową regułą z punktu A)

Kandydaci: **gold ze strategią S3 (nr7)**.

| Metryka | Wartość |
|---------|---------|
| Łączna liczba wypełnionych transakcji (V+H) | 262 |
| Liczba tygodni (2016-01-01 → koniec danych) | 568 |
| Tygodnie z co najmniej 1 transakcją | 225 |
| Średnia liczba wypełnionych transakcji tygodniowo | 0.4613 |
| Odsetek tygodni z min. 1 transakcją | 0.3961 (39,61%) |

### (b) KANDYDACI plus instrumenty z punktu C

Werdykt z punktu C to **NIE POTWIERDZONO**, więc sekcja (b) nie dotyczy (dodawanie instrumentów
z punktu C wymagałoby werdyktu "NR7 DZIAŁA SZEROKO"). Zestaw pozostaje wyłącznie zbiorem KANDYDACI
z punktu A (gold/S3).

---

## Uwagi dotyczące danych

- `GC=F`, `SI=F`, `HG=F`, `PL=F` to kontrakty terminowe z możliwymi lukami przy zmianie kontraktu
  (roll-over); wyniki dla tych instrumentów mogą być obarczone dodatkowym szumem związanym z przejściem
  między seriami kontraktowymi.
- Wszystkie dane pochodzą z **Yahoo Finance**, a nie z XTB. Ceny są orientacyjne względem CFD XTB.
- Koszt transakcji: 0.05R na transakcję (wliczony w wynik w R). Swap pominięty.
- Wynik backtestu to hipoteza, nie gwarancja przyszłych zysków. Brak korekty wielokrotnej.

---
