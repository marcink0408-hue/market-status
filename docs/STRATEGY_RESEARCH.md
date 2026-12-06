# Strategia per instrument — odkrycie / walidacja / holdout (S1, S2, S3)

Jednorazowy, uczciwy eksperyment na 5 instrumentach (us500, uk100, eurusd, usdjpy, gold) i 3 strategiach
(S1 trend_w3, S2 rsi2_meanrev, S3 nr7), 15 kombinacji łącznie. Dane wyłącznie z `data_cache/` (`use_cache=True`),
bez sieci. Wskaźniki liczono przyczynowo na pełnej historii; transakcje przypisano do okresu wg daty sygnału.
Koszt 0.05R na transakcję, jedna pozycja na instrument i strategię, brak lookahead, wypełnienie po cenie open
przy gapie poza SL, w jednej świecy SL przed TP, R = odległość SL od ceny wejścia. Brak jakiejkolwiek optymalizacji
— reguły sztywne.

## Podział danych

| Okres | Zakres | Uwagi |
|-------|--------|-------|
| D (discovery) | początek danych instrumentu → 2015-12-31 | kwalifikacja i wybór strategii |
| V (validation) | 2016-01-01 → 2021-12-31 | kwalifikacja i wybór strategii |
| H (holdout) | 2022-01-01 → koniec danych | uruchomiony raz, tylko dla wybranej strategii per instrument |

Reguła wyboru (mechaniczna): strategia kwalifikuje się gdy n_D ≥ 100 i avgR_D > 0 oraz n_V ≥ 30 i avgR_V > 0.
Spośród kwalifikujących się wybiera się tę z najwyższym avgR_D. Brak kwalifikującego → "BEZ STRATEGII".
Holdout: POTWIERDZONA gdy avgR_H > 0 i n_H ≥ 30, w przeciwnym razie ODRZUCONA. Nie powrotu do wyboru po H.

## Zakres danych per instrument

| Instrument | Yahoo | Początek danych | Koniec danych |
|------------|-------|-----------------|---------------|
| us500 | ^GSPC | 1962-01-02 | 2026-12-04 |
| uk100 | ^FTSE | 1984-01-03 | 2026-12-04 |
| eurusd | EURUSD=X | 2003-12-01 | 2026-12-06 |
| usdjpy | USDJPY=X | 1996-10-30 | 2026-12-04 |
| gold | GC=F | 2000-08-31 | 2026-12-04 |

## Tabela 15 kombinacji — discovery (D) i validation (V)

n = liczba transakcji, avgR = średni wynik w R, SE = błąd standardowy średniej, win rate = udział transakcji z wynikiem > 0,
sygnały/rok = liczba transakcji na rok w danym okresie.

| Instrument | Strata | Okres | n | avgR | SE | Win rate | Sygnały/rok |
|------------|--------|-------|---|------|----|----------|-------------|
| us500 | S1 | D | 915 | 0.0743 | 0.0409 | 0.4765 | 16.9466 |
| us500 | S1 | V | 96 | 0.2264 | 0.1368 | 0.5000 | 16.0037 |
| us500 | S2 | D | 1365 | 0.0736 | 0.0210 | 0.6256 | 25.2810 |
| us500 | S2 | V | 106 | 0.0250 | 0.0855 | 0.5849 | 17.6707 |
| us500 | S3 | D | 1325 | 0.0789 | 0.0359 | 0.4317 | 24.5401 |
| us500 | S3 | V | 152 | 0.1270 | 0.1107 | 0.4276 | 25.3391 |
| uk100 | S1 | D | 590 | 0.0490 | 0.0523 | 0.4475 | 18.4422 |
| uk100 | S1 | V | 111 | -0.1492 | 0.1051 | 0.4144 | 18.5042 |
| uk100 | S2 | D | 671 | 0.0316 | 0.0315 | 0.5917 | 20.9741 |
| uk100 | S2 | V | 113 | 0.0932 | 0.0774 | 0.6460 | 18.8376 |
| uk100 | S3 | D | 749 | 0.0588 | 0.0503 | 0.3925 | 23.4123 |
| uk100 | S3 | V | 129 | -0.2068 | 0.1045 | 0.3566 | 21.5049 |
| eurusd | S1 | D | 233 | 0.0668 | 0.0831 | 0.4549 | 19.2847 |
| eurusd | S1 | V | 109 | -0.0206 | 0.1127 | 0.4404 | 18.1708 |
| eurusd | S2 | D | 244 | -0.0012 | 0.0495 | 0.5820 | 20.1951 |
| eurusd | S2 | V | 136 | -0.0027 | 0.0605 | 0.6324 | 22.6718 |
| eurusd | S3 | D | 301 | -0.0528 | 0.0742 | 0.3721 | 24.9128 |
| eurusd | S3 | V | 143 | 0.0542 | 0.1045 | 0.4196 | 23.8388 |
| usdjpy | S1 | D | 370 | -0.0846 | 0.0610 | 0.4135 | 19.3033 |
| usdjpy | S1 | V | 110 | -0.0226 | 0.1064 | 0.4636 | 18.3375 |
| usdjpy | S2 | D | 404 | -0.0341 | 0.0367 | 0.5668 | 21.0771 |
| usdjpy | S2 | V | 135 | -0.0063 | 0.0564 | 0.5630 | 22.5051 |
| usdjpy | S3 | D | 468 | -0.0685 | 0.0597 | 0.3697 | 24.4161 |
| usdjpy | S3 | V | 146 | -0.0065 | 0.1034 | 0.4110 | 24.3389 |
| gold | S1 | D | 229 | 0.0321 | 0.0911 | 0.4017 | 14.9361 |
| gold | S1 | V | 107 | -0.0041 | 0.1295 | 0.3925 | 17.8374 |
| gold | S2 | D | 227 | 0.0297 | 0.0599 | 0.5551 | 14.8057 |
| gold | S2 | V | 123 | 0.0555 | 0.0801 | 0.5772 | 20.5047 |
| gold | S3 | D | 291 | 0.0533 | 0.0832 | 0.3677 | 18.9800 |
| gold | S3 | V | 135 | 0.0443 | 0.1176 | 0.3926 | 22.5051 |

## Wybór per instrument i wynik holdout (H)

Wybór dokonywany mechanicznie: kwalifikuje się strategia z n_D ≥ 100, avgR_D > 0, n_V ≥ 30, avgR_V > 0;
spośród nich wybiera się najwyższy avgR_D. Holdout uruchomiony raz, tylko dla wybranej strategii.

| Instrument | Wybrana strategia | Ocena H | n_H | avgR_H | SE_H | Win rate H | LONG (H) | SHORT (H) |
|------------|-------------------|---------|-----|--------|------|------------|----------|-----------|
| us500 | S3 (nr7) | ODRZUCONA | 117 | -0.0761 | 0.1198 | 0.3761 | 91 | 26 |
| uk100 | S2 (rsi2_meanrev) | ODRZUCONA | 106 | -0.2447 | 0.0822 | 0.4340 | 81 | 25 |
| eurusd | — (BEZ STRATEGII) | — | — | — | — | — | — | — |
| usdjpy | — (BEZ STRATEGII) | — | — | — | — | — | — | — |
| gold | S3 (nr7) | POTWIERDZONA | 127 | 0.3418 | 0.1226 | 0.5039 | 86 | 41 |

Uzasadnienie wyboru (najwyższy avgR_D wśród kwalifikujących się):
- **us500:** S3 (avgR_D = 0.0789) > S1 (0.0743) > S2 (0.0736); wszystkie trzy kwalifikujące się.
- **uk100:** tylko S2 kwalifikuje się (S1 i S3 mają avgR_V < 0).
- **eurusd:** brak kwalifikującego (S1: avgR_V < 0; S2: avgR_D ≈ 0, nie > 0; S3: avgR_D < 0).
- **usdjpy:** brak kwalifikującego (wszystkie strategie mają avgR_D < 0).
- **gold:** S3 (avgR_D = 0.0533) > S2 (0.0297); S1 nie kwalifikuje się (avgR_V < 0).

## Statystyki wykonania — wybrany zestaw, okres 2016–obecnie (V + H)

- Instrumenty z wybraną strategią: us500 (S3), uk100 (S2), gold (S3).
- Liczba wypełnionych transakcji w V+H: 750.
- Okres: 2016-01-01 → 2026-12-06, liczba tygodni: 568.
- Tydzień z co najmniej 1 transakcją: 407 z 568 (0.7165 = 71,65%).
- Średnia liczba wypełnionych transakcji tygodniowo (łącznie dla wybranego zestawu): 1.3204.

## Werdykt

Tylko **gold ze strategią S3 (nr7)** został POTWIERDZONY w holdout:
avgR_H = 0.3418, n_H = 127 (≥ 30), avgR_H > 0, oraz statystycznie istotne: |0.3418| > 2 × 0.1226 = 0.2452 i n ≥ 100.

us500 (S3) i uk100 (S2) zostały ODRZUCONE w H (avgR_H < 0). eurusd i usdjpy otrzymują status
"BEZ STRATEGII" (brak strategii spełniającej regułę kwalifikacji). W discovery statystycznie istotne
(|avgR| > 2SE i n ≥ 100) było tylko us500/S3 (|0.0789| > 2 × 0.0359 = 0.0718, n = 1325), ale nie przetrwało
ono holdoutu.

## Ostrzeżenia

- Testowano 15 kombinacji raz, bez korekty wielokrotnej i bez dostrajania parametrów do wyniku. Przy progu
  2SE przypadkowo "istotny" wynik jest spodziewany ok. 0.7 razy (15 × 0,05 ≈ 0,75).
- Holdout dla starych strategii W0/W3 był już wcześniej oglądany (docs/FREQUENCY.md, docs/AUDIT_W3.md);
  dla S2 i S3 to pierwsze spotkanie z holdoutem — wynik traktować jako wstępny, wymagający weryfikacji na nowych
  danych.
- Wynik jest istotny statystycznie tylko gdy |avgR| > 2SE i n ≥ 100. Spełnione wyłącznie dla gold w H (S3).
  W D spełnione tylko dla us500/S3, które jednak nie przetrwało holdoutu.
- Dane pochodzą z Yahoo Finance (nie XTB CFD); złoto to kontrakt terminowy (GC=F). Koszt 0.05R na transakcję,
  swap pominięty. Wynik backtestu to hipoteza, nie gwarancja przyszłych zysków.
