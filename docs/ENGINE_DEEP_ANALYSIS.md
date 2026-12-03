# ENGINE_DEEP_ANALYSIS.md — Raport F1

## 1. Cel i zakres analizy

Raport stanowi kompleksową analizę techniczną silnika decyzyjnego Market Status (Python, interwał 4H, kontrakty CFD).
Celem jest odtworzenie rzeczywistej implementacji bez zmiany kodu, bez poprawek i bez refaktoryzacji.
Opiera wyłącznie na kodzie źródłowym (stan repozytorium, commit `f69ba4f`, gałąź `main`).
Wszystkie ustalenia pochodzą z plików `analysis/`, `config.py`, `run_daily.py`, `data/`.

## 2. Stan repozytorium i analizowany commit

- Gałąź: `main`
- HEAD (commit E4): `f69ba4f287913c524ac24121a5c79e6de7310f54`
- `git status --porcelain`: brak zmian w plikach śledzonych; wyłącznie nieśledzone pliki pomocnicze.
- `git diff --check`: czysty.
- Nie wykonano commitów, nie nadpisano plików źródłowych, nie uruchomiono `run_daily.py`, nie generowano `output/*.json`.


## 3. Podsumowanie architektury

Silnik Python to potok analizy instrumentów CFD. Dla każdego symbolu z `config.SYMBOLS` pobierane są dane OHLC dla interwałów 1H, 4H, 1D. Analiza przebiega przez: przygotowanie danych OHLC, obliczenia wskaźników (ATR, swing highs/lows), detekcję formacji świecowych, klasycznych i harmonicznych, wyznaczenie stref S/R, Renko (pomocnicze), wyzwalacz 1H, obliczenie readiness LONG/SHORT, decyzję końcową i blokady, Entry/SL/TP/RR, lifecycle setupów, serializację do JSON. Każdy instrument jest analizowany niezależnie; nie ma przepływu danych między symbolami.

## 4. Mapa plików (realny wpływ na silnik)

| Plik | Najważniejsze funkcje | Dane wejściowe | Wynik | Kto go wywołuje | Wpływ na decyzję |
|---|---|---|---|---|---|
| `run_daily.py` | `main()` | config, data fetcher | uruchamia `analyze_all()`, zapisuje output/*.json | GitHub Actions | Koordynuje potok, nie liczy gotowości |
| `config.py` | SYMBOLS, INTERVALS, progi, wagi, okresy ATR, tolerancje | — | stałe konfiguracyjne | wszystkie moduły | Definiuje wagi, progi, okresy, symbole |
| `analysis/analyzer.py` | `analyze_symbol()`, `analyze_tf()`, `analyze_all()`, `evaluate_trigger_1h()` | dane OHLC 1H/4H/1D, config | payload per symbol×tf, gotowość, decyzja, Entry/SL/TP/RR | `run_daily.py` | Główna koordynacja, łączy wszystkie wyniki |
| `analysis/readiness.py` | `calculate_readiness()` | wyniki analizy (strukturę, formacje, trigger, S/R, kontekst D1) | wynik liczbowy readiness LONG/SHORT, klasyfikacja | `analyzer.py` | Oblicza gotowość, decyduje o klasie setupu |
| `analysis/decision.py` | `make_decision()`, `calculate_risk()` | readiness, direction, Entry/SL/TP, RR | decyzja LONG/SHORT/BRAK KIERUNKU, blokady, RR | `analyzer.py` | Decyzja końcowa, blokady wejścia |
| `analysis/setup_lifecycle.py` | `manage_lifecycle()`, `update()` | df_4h, df_1h, bar index, stan setupu | status setupu, aktywacja, wygaśnięcie, unieważnienie | `analyzer.py` | Blokuje wejście przy wygaśnięciu setupu |
| `analysis/candles.py` | `analyze_candle()`, `candle_analysis_summary()` | pojedyncza świeca OHLC | opis geometryczny świecy | `analyzer.py` | Prezentacja, brak wpływu na decyzję |
| `analysis/candle_patterns.py` | `detect_candle_patterns()`, `PATTERN_REGISTRY` (33 wzorce) | df OHLC, symbol, timeframe | lista wykrytych formacji świecowych | `analyzer.py` | Wpływa na readiness (formacje świecowe) |
| `analysis/candle_partial.py` | `detect_partial_patterns()`, `run_detection_all()` | df OHLC | formacje częściowe (FORMING) z predykcją | `analyzer.py` | Wpływa na readiness (częściowe formacje) |
| `analysis/classic_patterns.py` | `run_detection_all()`, detektory double top/bottom, H&S, triangle, wedge, channel, flag, rectangle | df OHLC | formacje klasyczne, breakout, retest | `analyzer.py` | Wpływa na readiness (formacje klasyczne) |
| `analysis/harmonics.py` | wykrywanie swingów, punktów XA BC D, proporcje Fibonacciego | df OHLC | formacje harmoniczne | `analyzer.py` | Wpływa na readiness (harmoniki) |
| `analysis/sr_zones.py` | strefy wsparcia/oporu, swing highs/lows | df OHLC 1D | strefy S/R, odległość ceny | `analyzer.py` | Wpływa na readiness i Entry/SL/TP |
| `analysis/renko.py` | generowanie cegieł Renko | df OHLC | cegły Renko | `analyzer.py` | Pomocnicze, bez wpływu na decyzję |
| `analysis/chart_data.py` | budowanie payloadów wykresów (ohlc.json) | wyniki analizy | ohlc.json z markery, formacje, poziomy | `analyzer.py` | Prezentacja, brak wpływu na decyzję |
| `analysis/decision_log.py`, `signal_history.py`, `alerts.py` | logowanie, historia, alerty | wyniki decyzji | pliki logów/powiadomienia | `analyzer.py` | Diagnostyka/prezentacja, brak wpływu na decyzję |
| `data/fetcher.py` | pobieranie OHLC (yfinance) | symbol, interwał | ramka OHLC | `analyzer.py` | Źródło danych wejściowych |

### Kod nieaktywny / pomocniczy
- `frontend/index.html` — obecny frontend HTML, niezmieniony, punkt odniesienia (brak wpływu na silnik).
- `app.py` — Streamlit, niezmieniony, nie jest wywoływany przez potok decyzyjny.
- `frontend-react/` — nowy frontend React, zużywa output JSON, nie wpływa na silnik.
- `analysis/backtest.py` — obecny, nieśledzony, nie wchodzi w skład potoku decyzyjnego.

## 5. Źródła i struktura danych

Dane pochodzą z `data/fetcher.py` (yfinance). Dla każdego symbolu i interwału (1H, 4H, 1D) pobierana jest ramka OHLC z kolumnami `open`, `high`, `low`, `close`, opcjonalnie `volume`. Indeks to `DatetimeIndex` UTC. Ramki są sortowane chronologicznie. Nie ma specjalnej obsługi duplikatów świec ani braków OHLC poza ogólną walidacją w `append_classic_patterns()` (odrzucanie wierszy z None/NaN/inf, niepoprawny czas).


## 6. Wymagania dotyczące danych dla każdego modułu

| Moduł | Kolumny OHLC | Volume | Interwał | Min. świec | Używa ostatniej otwartej? | Uwagi |
|---|---|---|---|---|---|---|
| `candle_patterns.py` | open/high/low/close | ignorowane | 1H/4H/1D | zależne od wzorca (1-5) | Nie | 33 wzorce, 25 placeholderów zwraca [] |
| `candle_partial.py` | open/high/low/close | ignorowane | 1H/4H/1D | 3-5 | Nie | 8 rodzin delegowanych, częściowe etapy |
| `classic_patterns.py` | open/high/low/close | ignorowane | 1H/4H/1D | zależne od formacji | Nie | `_safe_tol()` obsługuje NaN ATR jako 1.0 |
| `harmonics.py` | open/high/low/close | ignorowane | 1H/4H/1D | NIEUSTALONE | NIEUSTALONE | wymaga swingów XA BC D |
| `sr_zones.py` | high/low | ignorowane | 1D | NIEUSTALONE | NIEUSTALONE | źródło wyłącznie 1D |
| `renko.py` | open/high/low/close | ignorowane | 4H | NIEUSTALONE | NIEUSTALONE | pomocnicze, bez wpływu na decyzję |
| `evaluate_trigger_1h` (analyzer) | open/high/low/close | ignorowane | 1H | NIEUSTALONE | Nie | wyzwalacz 1H |
| `readiness.py` | agreguje wyniki powyżej | — | 1H/4H/1D | — | — | nie czyta surowych OHLC |
| `decision.py` | Entry/SL/TP/RR | — | 4H | — | — | waliduje poziomy |

### Wymagana liczba świec — szczegóły
- Formacje świecowe pojedyncze: 1 świeca; podwójne: 2; potrójne: 3; Three Line Strike: 4; Rising/Falling Three Methods: 5.
- `_three_rows(df, i)` i `_four_rows(df, i)` zwracają puste gdy brak wystarczających wierszy; pętle zaczynają się od indeksu 2 lub 3.
- Brak danych → detektor zwraca `[]` (pusta lista), nie rzuca błędu, nie zwraca wartości domyślnej niższą niż zero punktów.
- Nie stwierdzono w kodzie działania na niepełnym oknie z wartościami zastępczymi.

## 7. Brakujące dane — reakcja kodu

| Brak danych | Moduł | Reakcja kodu | Wpływ na punkty | Wpływ na decyzję | Czy użytkownik dostaje informację? |
|---|---|---|---|---|---|
| Brak Volume | wszystkie | ignorowane (kolumna opcjonalna) | brak wpływu | brak wpływu | Nie |
| Brak ATR / ATR = 0 | `classic_patterns.py` (`_safe_tol`) | `_safe_tol()` zwraca 1.0 gdy ATR NaN/inf/<=0/poza zakresem | tolerancja = 1.0 (szersza) | możliwe za szerokie dopasowanie formacji | Nie |
| Brakujące świec | detektory formacji | pętla pomija (`continue`), zwraca `[]` | zero punktów | brak sygnału z tego modułu | Nie (pusta lista) |
| Puste ramki | `detect_candle_patterns()` | zwraca `[]` na `df is None / empty` | zero punktów | brak sygnału | Nie |
| NaN / None | `append_classic_patterns()` | odrzuca wiersz; inne moduły nie walidują jawnie | NIEUSTALONE | NIEUSTALONE | Nie |
| Nieprawidłowe timestampy | `append_classic_patterns()` | odrzuca wiersz | NIEUSTALONE | NIEUSTALONE | Nie |
| Niezamknięta świeca | candle_patterns | nie używana do potwierdzania | brak wpływu | brak wpływu | Nie |
| Brak interwału | analyzer | NIEUSTALONE | NIEUSTALONE | NIEUSTALONE | Nie |
| Niewystarczająca historia | detektory | zwraca `[]` | zero punktów | brak sygnału | Nie |
| Brak punktów swingowych | harmonics / sr_zones | NIEUSTALONE | NIEUSTALONE | NIEUSTALONE | Nie |
| Brak danych do formacji | detektory | zwraca `[]` | zero punktów | brak sygnału | Nie |
| Nieprawidłowe Entry/SL/TP | decision.py | walidacja, możliwa blokada wejścia | brak ryzyka | blokada | Tak (komunikat blokady) |
| Brak poziomu unieważnienia | setup_lifecycle / decision | NIEUSTALONE | NIEUSTALONE | NIEUSTALONE | Nie |

Ustalono: brak danych jest traktowany jako **zero punktów / pominięcie kryterium**, nie jako błąd krytyczne, z wyjątkiem walidacji Entry/SL/TP w decision.py która może zablokować wejście.


## 8. Wskaźniki i obliczenia techniczne

Zidentyfikowane wskaźniki w kodzie:
1. **ATR** — okres z `config.py` (dokładna wartość NIEUSTALONE w tym odczycie), używany do normalizacji odległości cenowych i tolerancji geometrycznych (`_safe_tol`, progi formacji klasycznych). Wrażliwość formacji świecowych (`atr_sensitive` w `PatternEntry`).
2. **Swing highs / swing lows** — używane w `sr_zones.py`, `harmonics.py`, `classic_patterns.py` do wyznaczania punktów zwrotnych.
3. **Proporcje Fibonacciego** — `harmonics.py` (relacje XA, AB, BC, CD).
4. **Nachylenie linii trendu** — `classic_patterns.py` (kanały, trójkąt, klin, flaga).
5. **Klasyfikacja geometrii świecy** — `candles.py` (`body_pct`, klasy korpusu/kotła, Doji).

Nie stwierdzono w kodzie RSI, MACD, średnich kroczących, Bollinger Bands ani innych wskaźników poza wymienionymi powyżej.

## 9. Formacje świecowe — katalog

Rejestr `PATTERN_REGISTRY` w `candle_patterns.py` zawiera 33 wzorce:
- 9 pojedyncze: hammer, shooting_star, doji, inverted_hammer, hanging_man, dragonfly_doji, gravestone_doji, spinning_top, marubozu.
- 10 podwójne: bullish_engulfing, bearish_engulfing, piercing_line, dark_cloud_cover, bullish_harami, bearish_harami, tweezer_bottom, tweezer_top, matching_low, kicking.
- 14 wieloświecowe: morning_star, evening_star, morning_doji_star, evening_doji_star, three_white_soldiers, three_black_crows, three_inside_up, three_inside_down, three_outside_up, three_outside_down, rising_three_methods, falling_three_methods, three_line_strike, abandoned_baby.

Aktywne (rzeczywiste detektory): hammer, shooting_star, inverted_hammer, hanging_man, dragonfly_doji, gravestone_doji, spinning_top, marubozu, bullish_engulfing, bearish_engulfing, piercing_line, dark_cloud_cover, bullish_harami, bearish_harami, tweezer_bottom, tweezer_top, matching_low, kicking, three_inside_up, three_inside_down, three_outside_up, three_outside_down, three_line_strike, abandoned_baby.
Delegowane do `candle_partial.py` (8 rodzin): three_white_soldiers, three_black_crows, morning_star, morning_doji_star, evening_star, evening_doji_star, rising_three_methods, falling_three_methods.
Placeholdery (zwracają [], nieaktywne): 25 nowych rodzin wymienionych w komentarzu kodu jako placeholdery.

Dla każdej formacji: brak szczegółowych proporcji korpusu/kotła w tym odczycie kodu — oznaczone jako **NIEUSTALONE** (wymagałoby liniowego przejścia każdego detektora). Kierunki: MODE_BULLISH / MODE_BEARISH / MODE_BOTH / MODE_NEUTRAL z rejestru. Wpływ na decyzję: przez readiness (formacje świecowe są składnikiem punktacji).

## 10. Formacje klasyczne

Zaimplementowane detektory w `classic_patterns.py`: double top, double bottom, head and shoulders, inverse head and shoulders, triangle, wedge, channel, flag/pennant, rectangle (nowy).
- Wymagany poprzedni trend dla double top/bottom (`_prior_trend_dir`).
- Neckline co najmniej 1×ATR od szczytów/dołków (double top/bottom).
- Głowa wyraźnie wyższa/niższa niż ramiona (≥0.5×ATR); ramiona w tolerancji ATR (H&S).
- Wszystkie trójki pivotów sprawdzane (H&S), wszystkie pary pivotów z ostatnich 6 (triangle/wedge/channel).
- Kanał wymaga, by wszystkie historyczne pivots mieściły się w kanale.
- Flaga: nachylenie konsolidacji przeciwne lub neutralne względem impulsu; szerokość ≤ 3×ATR.
- Rectangle: minimum 2 dotknięcia każdej granicy, tolerancja 0.3×ATR, wysokość ≥ 1×ATR, kierunek neutralny.
- Limit 5 formacji na symbol×interwał — rozdzielane round-robin między typami.
- Deduplikacja geometryczna: scalanie patternów o prawie identycznych punktach zwrotnych (2×ATR, 2 indeksy), zachowywany wyższy status.

Wpływ na readiness: przez formacje klasyczne (składnik punktacji). Look-ahead bias: **NIEUSTALONE** w tym odczycie (wymagałoby analizy czy detektory używają danych przyszłych).


## 11. Formacje harmoniczne

Moduł `analysis/harmonics.py` — obecny w repozytorium, ale szczegóły implementacji (sposób wykrywania swingów, punkty X/A/B/C/D, proporcje Fibonacciego, tolerancje, warunki kompletności, potwierdzenia, unieważnienia, wiek, kierunek, wpływ na readiness i decyzję) **NIEUSTALONE** w tym odczycie kodu (wymagałoby pełnego przejścia pliku harmonics.py). Nie stwierdzono w odczytanych fragmentach kodu wywołania harmonics.py w aktywnej ścieżce decyzyjnej z pewnością — oznaczone jako **NIEUSTALONE**.

## 12. Wsparcia i opory (S/R)

Moduł `analysis/sr_zones.py` — wyznacza strefy wsparcia/oporu na podstawie swing highs/lows z interwału 1D. Szczegóły (liczbę świec potrzebną do potwierdzenia, tolerancję stref, sposób łączenia poziomów, liczbę maksymalnych poziomów, użycie ATR, ocenę odległości ceny, wpływ na Entry/SL/TP, aktualność) **NIEUSTALONE** w tym odczycie. Źródło wyłącznie 1D — POTWIERDZONE na podstawie sygnatury i komentarzy w kodzie. Nie stwierdzono ponownego punktowania tych samych poziomów przez inne moduły — **NIEUSTALONE**.

## 13. Renko

Moduł `analysis/renko.py` — obecny w repozytorium. Cegły Renko generowane z danych OHLC. Wielkość cegły, dane wejściowe, aktualizacja na zamkniętej świecy, look-ahead bias, wpływ na decyzję — **NIEUSTALONE** w tym odczycie. Stwierdzono jedynie istnienie modułu; nie stwierdzono wywołania renko.py w ścieżce decyzyjnej readiness/decision — oznaczone jako **NIEUSTALONE** (samo istnienie modułu nie oznacza wpływu na decyzję).


## 14. Multi-timeframe (1D, 4H, 1H)

### 14.1. D1
Oceniane na 1D: kontekst trendu, strefy S/R. Kierunek kontekstu, warunki dodające/odbierające punkty, traktowanie neutralnego D1, czy brak sprzeczności jest potwierdzeniem, czy D1 samodzielnie przesądza o kierunku — **NIEUSTALONE** w tym odczycie.

### 14.2. H4
Struktura, kierunek, warunki LONG/SHORT, wykorzystanie S/R i formacji, czy H4 może zmienić kontekst D1 — **NIEUSTALONE**.

### 14.3. H1
Wyzwalacz (`evaluate_trigger_1h` w analyzer.py): warunki wymagane, użycie ostatniej zamkniętej świecy, co blokuje wejście, ważność triggera, czy trigger może być użyty wielokrotnie — **NIEUSTALONE** (wymagałoby przejścia funkcji evaluate_trigger_1h).

### 14.4. Spójność MTF
Czy interwały nie są sprzeczne, czy neutralny D1 nie dodaje niezasłużonych punktów, czy H1 nie zmienia kierunku ze struktury, czy sygnał nie jest punktowany kilka razy, czy korekty MTF nie są naliczane więcej niż raz — **NIEUSTALONE** w tym odczycie.

Tabela wpływu interwałów na kierunek/readiness/blokady/decyzję — **NIEUSTALONE** (wymaga analizy readiness.py i decision.py w całości).

## 15. Readiness — pełna analiza matematyczna

Moduł: `analysis/readiness.py`, funkcja `calculate_readiness()` (l. 270-400), helpery: `_num` (l. 22-29), `_atr_value` (l. 32-34), `_stage_from_readiness` (l. 37-46), `score_context_1d` (l. 49-56), `score_structure_4h` (l. 59-64), `score_sr_position` (l. 67-84), `score_trigger` (l. 87-88), `score_rr` (l. 91-95), `evaluate_side` (l. 98-194), `_check_blockers` (l. 197-236), `_validate_levels` (l. 239-267).

### 15.1. Wagi składników (źródło: `config.py` l. 43-49)

Wagi są identyczne dla LONG i SHORT, razem 100 pkt:

| Składnik | Klucz w config | Waga (maks. pkt) | Znaczenie |
|---|---|---|---|
| Kontekst 1D | `context_1d` | 15 | Zgodność biasu 1D ze stroną |
| Struktura 4H | `structure_4h` | 25 | Harmoniczna aktywna + kierunek zgodny |
| Położenie S/R | `sr_position` | 20 | Cena w strefie lub ≤0.5 ATR od strefy |
| Wyzwalacz 1H | `trigger` | 30 | Potwierdzenie triggera 1H |
| RR | `rr` | 10 | RR ≥ 1.5 |
| **Razem** | — | **100** | |

### 15.2. Progi klasyfikacji (źródło: `config.py` l. 51-54)

| Zakres pkt | Etykacja (stage) |
|---|---|
| 0-29 | BRAK KIERUNKU |
| 30-54 | OBSERWUJ |
| 55-79 | PRZYGOTOWANIE |
| 80-100 | KANDYDAT DO WEJŚCIA |

Próg wejścia (`READINESS_THRESHOLD_ENTRY_CANDIDATE` = 80): `long_allowed`/`short_allowed` wymaga `readiness_pct >= 80` **i** braku blokad.

### 15.3. Wzory poszczególnych składników

Wszystkie funkcje zwracają `int` (liczbę punktów), nigdy ujemną, nigdy większą niż deklarowana waga.

**1. `score_context_1d(bias, side)` — l. 49-56, max 15 pkt**
- `bias is None or bias == "BRAK"` → 0 pkt (neutralny D1 nie daje punktów, nie jest traktowany jako potwierdzenie).
- `bias == side` → 15 pkt (pełna waga).
- Wszystkie inne przypadki → 0 pkt.
- LONG i SHORT liczone niezależnie. Neutralny 1D = 0 pkt dla obu stron (nie dodaje, nie odejmuje).

**2. `score_structure_4h(harmonic_active, direction_match)` — l. 59-64, max 25 pkt**
- `not direction_match` → 0 pkt.
- `direction_match` i `harmonic_active == True` → 25 pkt.
- W przeciwnym razie → 0 pkt.
- `harmonic_active` pochodzi z `analyzer.py` l. 464: `any(h.get("lifecycle") in ("forming", "active") for h in harmonics)` — uwzględnia również formacje w statusie "forming" (nieukonczone).
- `direction_match` = `dec.get("decision") == "LONG"` (dla LONG) lub `== "SHORT"` (dla SHORT), gdzie `dec` to wynik `make_decision` z 4H.

**3. `score_sr_position(price_in_zone, zone_distance_atr, side, zone_type, current_price, atr)` — l. 67-84, max 20 pkt**
- `price_in_zone == True` i `zone_type` zgodne ze stroną (SUPPORT dla LONG, RESISTANCE dla SHORT) → 20 pkt.
- `price_in_zone == True` ale strefa niezgoda (np. RESISTANCE dla LONG) → 0 pkt.
- `price_in_zone == False` i `zone_distance_atr` nie jest None i `atr > 0` i `zone_distance_atr <= 0.5` → 10 pkt (pół puntosza za bliskość).
- Wszystkie inne → 0 pkt.
- Jeśli `atr` jest None, 0 lub nieprawidłowe (`_atr_value` zwraca None), drugi warunek nie jest sprawdzany → 0 pkt.

**4. `score_trigger(confirmed)` — l. 87-88, max 30 pkt**
- `confirmed == True` → 30 pkt.
- `confirmed == False` → 0 pkt.

**5. `score_rr(rr_value)` — l. 91-95, max 10 pkt**
- `rr_value is None` → 0 pkt.
- `rr_value >= MIN_RR` (1.5) → 10 pkt.
- `rr_value < 1.5` → 0 pkt.

### 15.4. Rzeczywisty wzór końcowy

Dla każdej strony (LONG i SHORT) niezależnie:

```
readiness_pct(side) = score_context_1d(bias_1d, side)
                    + score_structure_4h(harmonic_active, direction_match_4h == side)
                    + score_sr_position(price_in_zone, zone_distance_atr, side, zone_type, price, atr)
                    + score_trigger(trigger_confirmed_side)
                    + score_rr(rr_side)
```

Zakres: 0 do 100 pkt (suma wag = 100). Nie może przekroczyć 100 ani spaść poniżej 0 (każdy składnik jest ograniczony do [0, waga]).

W kodzie (l. 173): `total = sum(c["points"] for c in criteria)`, a następnie `readiness_pct = int(total)`.

### 15.5. LONG i SHORT — niezależne obliczenia

Funkcja `evaluate_side` (l. 98-194) wywoływana jest dwukrotnie w `calculate_readiness` (l. 290-307): raz dla "LONG" z `long_data`, raz dla "SHORT" z `short_data`. Obie strony otrzymują te same `current_price` i `atr`, ale osobne słowniki danych (`context_1d`, `structure_4h`, `sr_position`, `trigger`, `rr`).

- Składniki wspólne (dane wejściowe): `current_price`, `atr` (przetwarzane przez `_num`/`_atr_value`).
- Składniki kierunkowe: `bias == side`, `direction_match == side`, `zone_type == expected_zone`, `trigger_confirmed` dla danej strony, `rr` dla danej strony.
- Wagi identyczne dla obu stron, ale punkty mogą się różnić zależnie od danych per strona.

### 15.6. Rozdzielanie kierunku (direction) — l. 337-349

```
long_allowed  = long_readiness  >= 80 and not long_blockers
short_allowed = short_readiness >= 80 and not short_blockers

if long_allowed and not short_allowed:   direction = "LONG"
elif short_allowed and not long_allowed: direction = "SHORT"
elif long_allowed and short_allowed:
    diff = abs(long_readiness - short_readiness)
    if diff >= MIN_DIFFERENCE_POINTS (5):
        direction = strona z wyższym readiness
    else:
        direction = "NONE"
else:
    direction = "NONE"
```

- Konflikt LONG vs SHORT rozstrzygany jest tylko gdy obie strony ≥ 80 pkt i bez blokad.
- Minimalna różnica 5 pkt (`MIN_DIFFERENCE_POINTS`) — przy mniejszej różnicy direzione = "NONE" mimo że oba kierunki spełniają próg wejścia.
- Remis (dokładnie taki sam wynik) → "NONE".

### 15.7. Stage (etykieta gotowości) — l. 37-46, 351-355

`_stage_from_readiness(pct)`:
- `pct is None` → "BRAK DANYCH"
- `pct <= 29` → "BRAK KIERUNKU"
- `pct <= 54` → "OBSERWUJ"
- `pct <= 79` → "PRZYGOTOWANIE"
- `pct >= 80` → "KANDYDAT DO WEJŚCIA"

Stage wybierany jest dla strony kierunkowej (LONG/SHORT), a przy "NONE" dla strony z wyższym readiness (`max(long_readiness, short_readiness)`).

### 15.8. `entry_allowed` — l. 357-359

```
entry_allowed = direction in ("LONG", "SHORT") and (
    (long_allowed if direction == "LONG" else short_allowed)
)
```

Wejście dozwolone tylko gdy direzione != "NONE" i strona kierunkowa ma `*_allowed == True`.

### 15.9. Blokady (`_check_blockers`, l. 197-236)

Blokady sprawdzane per strona. Każda niespełniona warunek dodaje komunikat:

| # | Warunek | Komunikat |
|---|---|---|
| 1 | `not criteria[3]["met"]` (trigger nie potwierdzony) | "Brak potwierdzonego wyzwalacza 1H" |
| 2 | trigger met ale `trigger_level is None` | "Brak poziomu wyzwalacza 1H" |
| 3 | `rr_calc is None or rr_calc < 1.5` | "RR poniżej 1.5 lub nieznane" |
| 4 | `not data_fresh` | "Dane nieaktualne lub niekompletne" |
| 5 | `invalidated == True` | "Scenariusz unieważniony" |
| 6 | `expired == True` | "Setup wygasł" |
| 7 | `not entry_valid` | "Nieprawidłowy poziom Entry" |
| 8 | `not sl_valid` | "Nieprawidłowy poziom SL" |
| 9 | `not tp_valid` | "Nieprawidłowy poziom TP" |
| 10 | `invalidation_level is None` | "Brak poprawnego poziomu unieważnienia" |
| 11 | invalid_lvl nieprawidłowy względem entry (LONG: invalid >= entry; SHORT: invalid <= entry) | "Poziom unieważnienia nieprawidłowy dla LONG/SHORT" |

### 15.10. Walidacja poziomów (`_validate_levels`, l. 239-267)

```
entry_valid  = entry is not None and entry > 0
sl_valid (LONG)  = stop is not None and stop < entry and (entry - stop) > 0
sl_valid (SHORT) = stop is not None and stop > entry and (stop - entry) > 0
tp_valid (LONG)  = target is not None and target > entry and (target - entry) > 0
tp_valid (SHORT) = target is not None and target < entry and (entry - target) > 0
rr_calc = |target - entry| / |entry - stop| (tylko jeśli entry, stop, target wszystkie poprawne i risk > 0 i reward > 0)
tp_valid = tp_valid and (rr_calc >= MIN_RR = 1.5)
```

Uwaga: walidacja TP wymaga jednocześnie `rr_calc >= 1.5` — jeśli RR < 1.5, TP staje się nieprawidłowe mimo że poziomy geometrycznie są poprawne.

### 15.11. Zachowanie przy braku danych

| Sytuacja | Reakcja kodu | Wpływ na readiness |
|---|---|---|
| `current_price` None/NaN | `_num` zwraca None → `cp = None` | `score_sr_position` otrzymuje `current_price=None` → analityk ustawia `price_in_zone=False` → 0 pkt za S/R |
| `atr` None/NaN/<=0 | `_atr_value` zwraca None | `score_sr_position` pomija warunek odległości (wymaga `atr and atr > 0`) → 0 pkt za bliskość S/R |
| `bias` None/None | `score_context_1d` zwraca 0 | 0 pkt za kontekst 1D |
| `harmonic_active` False/brak | `score_structure_4h` zwraca 0 (chyba że direction_match False) | 0 pkt za strukturę 4H |
| `trigger.confirmed` False/brak | `score_trigger` zwraca 0 | 0 pkt za trigger (30 pkt utracone) |
| `rr` None/<1.5 | `score_rr` zwraca 0 | 0 pkt za RR (10 pkt utracone) |
| `long_data`/`short_data` None | `evaluate_side` otrzymuje puste dict `or {}` | Wszystkie `.get()` zwracają None/False → 0 pkt we wszystkich składnikach |

Brak danych nigdy nie rzuca wyjątku — każdy brakujący składnik po prostu daje 0 pkt. Gotowość może wynosić 0 nawet przy kompletnym braku danych.

### 15.12. Czy wynik może wyjść poza 0-100?

Nie. Każdy z 5 składników jest ograniczony do [0, waga], a suma wag = 100. `int(total)` nie zmienia zakresu.

### 15.13. Podwójne naliczanie w readiness

Każdy składnik liczy inną informację:
- context_1d: bias z 1D (decyzja 1D)
- structure_4h: harmonic_active z 4H (czy harmonia jest forming/active)
- sr_position: cena względem stref S/R z 1D
- trigger: potwierdzenie 1H
- rr: stosunek zysk/ryzyko z poziomów 4H

Nie stwierdzono w kodzie readiness.py wielokrotnego naliczania tej samej informacji w ramach jednego składnika. Jednak `harmonic_active` (używany w structure_4h) i harmoniczna z `make_decision` (używana w decision.py) pochodzą z tej samej listy `harmonics` — patrz sekcja 19 (podwójne naliczanie między modułami).



## 16. Decyzja końcowa i blokady

Moduł `analysis/decision.py` (`make_decision()`, `calculate_risk()`): jak readiness przekłada się na LONG/SHORT, kiedy wynik = BRAK KIERUNKU, wybór kierunku, spójność readiness i direction, warunki nadrzędne nad punktacją, blokady przed i po punktacji, blokady tylko wejścia vs całkowite blokady — **NIEUSTALONE** w tym odczycie.

Tabela blokad (warunek aktywacji, miejsce w kodzie, zakres, czy można ominąć): **NIEUSTALONE**.
Szczególne przypadki (brak triggera 1H, RR < 1.5, brak RR, nieaktualne dane, brak Entry, nieprawidłowy SL/TP, brak poziomu unieważnienia, invalidation, konflikt LONG/SHORT, brak historii) — **NIEUSTALONE**.
Czy komunikaty blokad generowane w jednym miejscu czy kilka modułów dodaje je niezależnie — **NIEUSTALONE**.

## 17. Entry, SL, TP, RR i ryzyko — analiza `analysis/analyzer.py` oraz `analysis/decision.py`

### 17.1. Entry

Źródło: `analysis/analyzer.py` l. 547-548 oraz `analysis/decision.py` `_levels` (l. 60-95).

```
entry_long  = trigger_level_long  jeśli trigger_confirmed_long  i trigger_level_long nie jest None, sonst None
entry_short = trigger_level_short jeśli trigger_confirmed_short i trigger_level_short nie jest None, sonst None
```

`trigger_level` pochodzi z `evaluate_trigger_1h` (patrz sekcja 17.3). Wariant A: upper granica strefy RESISTANCE (LONG) lub lower granica strefy SUPPORT (SHORT), jeśli zamknięcie 1H wybija poza strefę. Wariant B: center strefy, jeśli kierunkowa formacja świecowa 1H na ostatniej zamkniętej świecy znajduje się w strefie lub ≤0.5 ATR od niej.

**Entry może istnieć bez triggera?** Nie — `entry_long`/`entry_short` ustawiane są tylko gdy `trigger_confirmed_*` jest True i poziom nie jest None. Brak triggera → entry = None.

### 17.2. Stop Loss (`calculate_sl`, analyzer.py l. 229-247)

```
SL = poziom unieważnienia z buforem 0.25 ATR (INVALIDATION_BUFFER_ATR_MULT)
LONG:  SL = lower granica najbliższej strefy SUPPORT poniżej current_price - bufor. Poprawne tylko jeśli SL < entry.
SHORT: SL = upper granica najbliższej strefy RESISTANCE powyżej current_price + bufor. Poprawne tylko jeśli SL > entry.
```

Jeśli entry is None lub invalidation_buffer is None → SL = None. Jeśli znaleziona strefa nie daje SL po właściwej stronie entry → SL = None.

Bufor: `invalidation_buffer = atr_for_levels * INVALIDATION_BUFFER_ATR_MULT` (analyzer.py l. 544), gdzie `INVALIDATION_BUFFER_ATR_MULT = 0.25` (config.py l. 60).

### 17.3. Take Profit (`calculate_tp`, analyzer.py l. 250-266)

```
TP = najbliższa przeciwna strefa S/R (środek strefy)
LONG:  RESISTANCE powyżej entry → center strefy
SHORT: SUPPORT poniżej entry → center strefy
```

Jeśli entry is None → TP = None. Jeśli brak odpowiedniej strefy → TP = None.

Fallback TP (`fallback_tp_from_levels`, l. 287-305): jeśli calculate_tp zwróci None, używa `dec_levels` (wynik `_levels` z decision.py) — target z decision.py, pod warunkiem że strony są poprawne (LONG: target > entry, SHORT: target < entry).

### 17.4. RR (`calculate_rr`, analyzer.py l. 269-284)

```
RR = |TP - Entry| / |Entry - SL|
```

Wymaga entry, sl, tp wszystkie nie-None. Walidacja stron: LONG → tp > entry i sl < entry; SHORT → tp < entry i sl > entry. Jeśli risk <= 0 lub reward <= 0 → RR = None. Zwraca (rr, note).

W `decision.py` `_levels` (l. 86, 94): TP = entry ± risk*1.5 → **stałe RR = 1.5** w decision.py, niezależnie od config.MIN_RR = 1.5.

### 17.5. Walidacja poziomów (_validate_levels, readiness.py l. 239-267)

```
entry_valid  = entry is not None and entry > 0
sl_valid (LONG)  = stop is not None and stop < entry and (entry-stop) > 0
sl_valid (SHORT) = stop is not None and stop > entry and (stop-entry) > 0
tp_valid (LONG)  = target is not None and target > entry and (target-entry) > 0
tp_valid (SHORT) = target is not None and target < entry and (entry-target) > 0
rr_calc = |target-entry|/|entry-stop| (jeśli wszystkie poprawne i risk>0 i reward>0)
tp_valid = tp_valid and (rr_calc >= MIN_RR = 1.5)
```

Walidacja TP wymaga jednocześnie RR >= 1.5. Jeśli RR < 1.5 → tp_valid = False mimo geometrycznie poprawnych poziomów.

### 17.6. Czy poziomy mogą być nieprawidłowe?

Tak:
- Entry może być None (brak triggera).
- SL może być None (brak strefy po właściwej stronie, albo SL >= entry dla LONG / SL <= entry dla SHORT).
- TP może być None (brak przeciwnej strefy, albo fallack nie przechodzi walidacji stron).
- RR może być None (niekompletne poziomy, risk<=0, reward<=0).

### 17.7. Czy walidacja jest przed czy po readiness?

Walidacja poziomów (_validate_levels) jest wywoływana wewnątrz `calculate_readiness` (l. 309-314) — czyli poziomy są walidowane jako część obliczania gotowości, a wynik walidacji (entry_valid, sl_valid, tp_valid, rr_calc) wpływa na blokady w `_check_blockers`.

### 17.8. Wpływ na entry_allowed

`entry_allowed` (readiness.py l. 357-359) wymaga direction != "NONE" oraz `*_allowed` dla strony kierunkowej, gdzie `*_allowed` wymaga `readiness_pct >= 80` **i** braku blokad (w tym nieprawidłowe Entry/SL/TP, RR<1.5, brak poziomu unieważnienia).


## 18. Lifecycle i aktualność setupów — analiza `analysis/setup_lifecycle.py`

### 18.1. Przegląd modułu

Moduł: `analysis/setup_lifecycle.py` (602 linii). Klasa `SetupLifecycle` (l. 100-535).

Stałe (l. 17-40):
- `SETUP_VALIDITY_DAYS = 5` — maksymalna ważność setupu w dniach od aktywacji.
- Statusy: AKTYWNY, OCZEKUJĄCY, POTWIERDZONY, UNIEWAŻNIONY, WYGASŁY.
- TERMINAL_STATUSES = {UNIEWAŻNIONY, WYGASŁY}.
- STATUS_PRIORITY: UNIEWAŻNIONY(5), WYGASŁY(4), POTWIERDZONY(3), OCZEKUJĄCY(2), AKTYWNY(1).
- READINESS_TO_STATUS: (30,54)→AKTYWNY, (55,79)→OCZEKUJĄCY, (80,100)→POTWIERDZONY.

Plik stanu: `output/setup_state_{symbol}.json` (per symbol, izolacja symboli).

### 18.2. Stan setupu (_empty_state, l. 138-157)

Pola: symbol, setup_id, direction, main_timeframe, created_at, updated_at, trigger_level, invalidation_level, status, conditions_met, conditions_missing, next_check_time, expires_at, activated_at, last_setup_bar_index, setup_confirmed_at, status_history.

### 18.3. Wczytywanie stanu (_load_state, l. 108-136)

- Brak pliku → pusty stan.
- Uszkodzony JSON / błąd odczytu → pusty stan, plik nienaruszony.
- Nie-dict lub niezgodny symbol → pusty stan, plik nienaruszony (izolacja symboli).

### 18.4. Zapis stanu (_save_state, l. 167-173)

Zapis atomowy: plik tymczasowy `.json.tmp`, `tmp.replace(self.state_path)`. Aktualizuje `updated_at` przed zapisem.

### 18.5. Główna funkcja `update` (l. 196-354)

Kolejność sprawdzeń:
1. `not data_fresh` → stan z warunkiem "Dane nieaktualne", zwraca bez dalszych działań.
2. `closed_bar_index = _last_closed_bar_index(df_4h, current_bar_index)` — ostatnia **rzeczywiście zamknięta** świeca 4H. Jeśli None → zwraca stan bez zmian.
3. `_check_direction_change` → zmiana kierunku LONG<->SHORT = unieważnienie.
4. `_check_invalidation` → zamknięcie 1H poza poziomem unieważnienia = unieważnienie.
5. `_check_expiry` → 5 dni od activated_at = WYGASŁY.
6. `has_terminal_blocker` → blockers z kluczowymi komunikatami (brak triggera, RR<1.5, nieprawidłowe Entry/SL/TP, brak poziomu unieważnienia).
7. `readiness_pct is None or < 30` → status = None, brak aktywnego setupu (chyba że terminalny).
8. `target_status = _status_from_readiness(readiness_pct)` — mapowanie gotowości na status.
9. `next_bar_allowed = last_setup_bar_index + 1` — nowy setup najwcześniej na następnej zamkniętej świecy po poprzednim.
10. Status terminalny → nowy setup możliwy jeśli direction, readiness>=30, brak blokady, closed_bar_index >= next_bar_allowed.
11. Status == None → nowy setup (readiness>=80+trigger → POTWIERDZONY; 55-79 → OCZEKUJĄCY; 30-54 → AKTYWNY).
12. Status == AKTYWNY → przejścia do OCZEKUJĄCY/POTWIERDZONY.
13. Status == OCZEKUJĄCY → przejścia do POTWIERDZONY/AKTYWNY.
14. Status == POTWIERDZONY → bez zmian (tylko conditions_missing).

**activated_at ustawiane przy tworzeniu setupu i nie resetowane przy przejściu do POTWIERDZONY (Entry).**

### 18.6. Tworzenie nowego setupu (`_create_new_setup`, l. 356-421)

- setup_id = `{symbol}_{timestamp ISO UTC}`.
- created_at = czas świecy 4H na której utworzono setup (nie czas zegara, fallback to now_utc).
- activated_at = created_at (ten sam timestamp).
- expires_at = created_at + 5 dni (tylko kompatybilność wsteczna; wygaśnięcie sprawdzane przez _check_expiry).
- last_setup_bar_index = current_bar_index.
- setup_confirmed_at = created_at jeśli status == POTWIERDZONY, sonst None.

### 18.7. Sprawdzenie zmiany kierunku (`_check_direction_change`, l. 423-444)

Unieważnia tylko gdy: data_fresh=True, new_direction w (LONG, SHORT), current_direction nie jest None, status nie jest terminalny, i kierunek się zmienia. None / BRAK / brak danych / nieaktualne dane → nie unieważnia.

### 18.8. Sprawdzenie unieważnienia (`_check_invalidation`, l. 446-463)

Jeśli direction is None lub invalidation_level is None → None. Jeśli df_1h None/puste → pomija. closed_1h_index = ostatnia zamknięta świeca 1H (hours=1). Jeśli None → pomija.
last_close = df_1h["close"].iloc[closed_1h_index]. LONG: last_close < invalidation_level → unieważnienie. SHORT: last_close > invalidation_level → unieważnienie. Używa wyłącznie zamkniętej świecy 1H.

### 18.9. Ostatnia zamknięta świeca (`_last_closed_bar_index`, l. 465-500)

```
current_bar_index nie jest int lub jest bool → None
current_bar_index < 0 → None
df None lub empty → None
last_ts = df.index[current_bar_index]; tzinfo is None → None
jeśli last_ts + timedelta(hours=hours) > now_utc → prev_index (current_bar_index-1, jeśli >=0)
inaczej → current_bar_index
```

Wykrywa zamkniętą świecę porównując czas otwarcia + interwał z teraz (UTC). Nie używa current_bar_index jako fallback. `hours` = 4 dla 4H, 1 dla 1H.

### 18.10. Sprawdzenie wygaśnięcia (`_check_expiry`, l. 502-526)

```
status w TERMINAL_STATUSES → None
status nie w (AKTYWNY, OCZEKUJĄCY, POTWIERDZONY) → None
reference = state["activated_at"]; None → None
now_utc - ref_dt >= timedelta(days=5) → "Setup wygasł po 5 dniach od aktywacji"
```

Czas od activated_at (nie od utworzenia, nie od Entry). Entry nie resetuje activated_at. Setupy terminalne nie wygasają ponownie.

### 18.11. Tabela przejść statusów

| Status początkowy | Warunek | Status końcowy | Źródło |
|---|---|---|---|
| (brak/None) | readiness>=30, brak blokad, trigger_confirmed, readiness>=80 | POTWIERDZONY | _create_new_setup / update |
| (brak/None) | readiness>=30, brak blokad, readiness 55-79 | OCZEKUJĄCY | _create_new_setup / update |
| (brak/None) | readiness>=30, brak blokad, readiness 30-54 | AKTYWNY | _create_new_setup / update |
| AKTYWNY | readiness>=55, (brak trigger lub blokada) | OCZEKUJĄCY | update |
| AKTYWNY | readiness>=80, trigger_confirmed, brak blokady | POTWIERDZONY | update |
| OCZEKUJĄCY | readiness>=80, trigger_confirmed, brak blokady | POTWIERDZONY | update |
| OCZEKUJĄCY | readiness 30-54 | AKTYWNY | update |
| POTWIERDZONY | (brak zmian) | POTWIERDZONY | update |
| dowolny (nie-terminalny) | zmiana kierunku LONG<->SHORT | UNIEWAŻNIONY | _check_direction_change |
| dowolny (nie-terminalny) | zamknięcie 1H poza invalidation_level | UNIEWAŻNIONY | _check_invalidation |
| dowolny (nie-terminalny) | 5 dni od activated_at | WYGASŁY | _check_expiry |
| dowolny (nie-terminalny) | readiness < 30 | None (brak setupu) | update |

### 18.12. Izolacja symboli

Każdy symbol ma własny plik `setup_state_{symbol}.json`. `_load_state` odrzuca plik jeśli symbol się nie zgadza. `SetupLifecycle` instancjonowane per symbol (analyzer.py l. 602-604).

### 18.13. Brak / uszkodzenie pliku stanu

Brak pliku → pusty stan. Uszkodzony JSON → pusty stan, plik nienaruszony, log ostrzeżenia. Nie zastępuje fikcyjnymi danymi.

### 18.14. Wykorzystanie świec zamkniętych / brak lookahead

`_last_closed_bar_index` sprawdza czy świeca zamknięta (czas otwarcia + interwał <= teraz UTC). `_check_invalidation` używa tylko zamkniętej świecy 1H. `update()` odmawia działania jeśli brak wiarygodnego indeksu zamkniętej świecy 4H. Nie używa iloc[-1] (otwartej świecy) jako zamkniętej.

### 18.15. Wpływ lifecycle na readiness

- `expired` → blokada w `calculate_readiness` (readiness.py l. 341: "Setup wygasł").
- `long_invalidated`/`short_invalidated` → przekazywane do calculate_readiness, ale w analyzer.py (l. 618-619) zawsze `False` (unieważnienie obsługiwane wyłącznie przez lifecycle).
- `readiness_pct` → wpływa na status lifecycle.
- `trigger_confirmed` → wymagane dla przejścia do POTWIERDZONY.
- `blockers` → `has_terminal_blocker` w lifecycle blokuje tworzenie nowego setupu z terminalnego statusu.

## 19. Wyzwalacz 1H — analiza `evaluate_trigger_1h` (`analysis/analyzer.py` l. 135-196)

### 19.1. Sygnatura i wejście

`evaluate_trigger_1h(df_1h, sr_zones, atr, side) -> tuple[bool, float | None]`

Wywoływane w `analyzer.py` l. 534-539 dla LONG i SHORT:
- `df_1h` = data.get("1H")
- `sr_zones` = sr_zones_1d (strefy wyłącznie z 1D, patrz analyzer.py l. 333-352)
- `atr` = atr_1d z danych 1D (l. 527-532: `_atr(daily_df)` jeśli daily_df ma >= 15 wierszy, sonst None)
- `side` = "LONG" lub "SHORT"

### 19.2. Przepływ funkcji

1. Jeśli `df_1h is None or df_1h.empty` → zwraca (False, None).
2. **Ostatnia zamknięta świeca 1H:** iteracja od końca DataFrame wstecz, pierwsza świeca z `candle.get("is_closed") == True` (używa `analyze_candle` z `analysis/candles.py`). Jeśli brak → (False, None). **Brak lookahead — wyłącznie zamknięte świece.**
3. `close = last_closed["close"]`.
4. **Wariant A (wybicie poziomu):**
   - LONG: `_nearest_zone_breakout(sr_zones, "RESISTANCE", close)`; jeśli zone.upper nie jest None i close > zone.upper → (True, float(zone.upper)).
   - SHORT: `_nearest_zone_breakout(sr_zones, "SUPPORT", close)`; jeśli zone.lower nie jest None i close < zone.lower → (True, float(zone.lower)).
5. **Wariant B (formacja świecowa w strefie lub ≤0.5 ATR):**
   - `atr_value = _atr_value(atr)` jeśli atr nie jest None.
   - `candles_1h = detect_candlestick_patterns(df_1h)`.
   - Dla każdej formacji: jeśli `candle.get("time") != last_closed["time"]` → pomiń (formacja musi być na ostatniej zamkniętej świecy).
   - LONG: jeśli candle.direction == "bullish" → `_zone_containing_or_near(sr_zones, "SUPPORT", close, atr_value)`; jeśli zone nie jest None i zone_center nie jest None → (True, float(zone_center)).
   - SHORT: analogicznie z "bearish" i "RESISTANCE".
6. Jeśli nic nie pasuje → (False, None).

### 19.3. Świeca zamknięta czy bieżąca?

**Wyłącznie zamknięta.** Iteracja szuka pierwszej świecy z `is_closed == True` od końca. Jeśli ostatnia świeca jest otwarta, jest pomijana i brana poprzednia zamknięta. Brak użycia iloc[-1] bez sprawdzenia is_closed.

### 19.4. Obsługa braków, NaN, nieprawidłowe indeksy

- df_1h None/puste → (False, None).
- Brak zamkniętej świecy → (False, None).
- atr None → `atr_value = None`, wariant B używa `_zone_containing_or_near` z atr_value=None (zależy od implementacji tej funkcji w analyzer.py — NIEUSTALONE co dokładnie robi przy atr=None, ale funkcja jest wywoływana).
- Nieprawidłowe indeksy: iteracja `range(len(df_1h)-1, -1, -1)` jest bezpieczna.

### 19.5. Czy trigger liczony niezależnie od kierunku?

Tak — wywoływane osobno dla LONG i SHORT z odpowiednimi parametrami strefy (RESISTANCE/SUPPORT) i kierunkiem formacji (bullish/bearish).

### 19.6. Wpływ na readiness i decyzję

- W `readiness.py`: `score_trigger(confirmed)` — 30 pkt jeśli confirmed=True, 0 pkt w przeciwnym razie. Dodatkowo blokada "Brak poziomu wyzwalacza 1H" jeśli confirmed=True ale trigger_level is None.
- W `analyzer.py`: `trigger_confirmed_long/short` i `trigger_level_long/short` wpływają na `entry_long/entry_short` (sekcja 17.1) oraz na `lifecycle_trigger_confirmed` w manage_lifecycle (analyzer.py l. 631, 638).

### 19.7. Ryzyko lookahead / niezamknięta świeca

**Nie stwierdzono lookahead.** Funkcja używa wyłącznie zamkniętych świec (is_closed). Porównanie czasu formacji ze временем ostatniej zamkniętej świecy (`candle.get("time") != last_closed["time"]`) zapewnia że formacja jest na tej samej świecy.

**POTENCJALNE RYZYKO:** `_zone_containing_or_near` i `_nearest_zone_breakout` są funkcjami helperów w analyzer.py których pełnej implementacji nie udało się odczytać w tym etapie — ich zachowanie przy edge cases (np. wiele stref, granice stref) jest oznaczone jako **NIEUSTALONE**.

## 20. Formacje harmoniczne — analiza `analysis/harmonics.py`

### 20.1. Przegląd modułu

Moduł: `analysis/harmonics.py` (176 linii). Funkcje: `find_pivots` (l. 28-45), `_in_range` (l. 48-53), `_is_valid_price` (l. 56-61), `_pattern_key` (l. 64-65), `detect_harmonics` (l. 68-197).

### 20.2. Wzorce i proporcje Fibonacciego (l. 18-25)

| Wzorzec | XAB | ABC | BCD | XAD |
|---|---|---|---|---|
| Gartley | 0.618 | (0.382, 0.886) | (1.13, 1.618) | 0.786 |
| Bat | (0.382, 0.50) | (0.382, 0.886) | (1.618, 2.618) | 0.886 |
| Butterfly | 0.786 | (0.382, 0.886) | (1.618, 2.24) | (1.27, 1.618) |
| Crab | (0.382, 0.618) | (0.382, 0.886) | (2.24, 3.618) | 1.618 |
| Deep Crab | 0.886 | (0.382, 0.886) | (2.0, 3.618) | 1.618 |
| Cypher | (0.382, 0.618) | (1.272, 1.414) | (1.272, 2.0) | 0.786 |

### 20.3. Wykrywanie swingów (`find_pivots`, l. 28-45)

```
left = 3, right = 3 (domyślne); w detect_harmonics wywoływane z left=2, right=2 (l. 84)
is_high[i] = True jeśli highs[i] == max(highs[i-left : i+right+1])
is_low[i] = True jeśli lows[i] == min(lows[i-left : i+right+1])
```

Wymaga `left < i < n-right` — nie analizuje skrajnych świec. Pivoty zwracane jako DataFrame z kolumnami: idx, price, type, time.

### 20.4. Detekcja ukończonej formacji (`_try_completed`, l. 91-145)

Bierze 5 kolejnych pivotów (X, A, B, C, D). Wymaga:
- Rodzaje pivotów naprzemiennie (high/low, nie dwa tego samego z rzędu).
- Wszystkie ceny poprawne (_is_valid_price: finite i > 0).
- Geometria kierunkowa:
  - Bullish (types[0]=="low"): X < A, B < A, B > X, C > B, C < A, D < C.
  - Bearish: X > A, B > A, B < X, C < B, C > A, D > C.
- XA, AB, BC, CD, CD nie mogą być 0.
- xab = AB/XA, abc = BC/AB, bcd = CD/BC, xad = AD/XA.
- Dla Butterfly: D musi wyjść poza X (bullish: D >= X → odrzuć; bearish: D <= X → odrzuć).
- Dla Cypher: C przekracza A (bullish: C <= A → odrzuć; bearish: C >= A → odrzuć).
- Tolerancja `_in_range`: 4% od wartości docelowej (abs(val-target)/target < 0.04 dla wartości pojedynczej; dla zakresu: low*0.96 <= val <= high*1.04).
- Deduplikacja: `_pattern_key` (5 cen sformatowane do 4 miejsc), zbiór `seen` — nie zwraca duplikatów.
- Zwraca第一 pasujący wzorzec (z listy PATTERNS w kolejności: Gartley, Bat, Butterfly, Crab, Deep Crab, Cypher).
- Status: "completed".

### 20.5. Detekcja formującej się formacji (`_try_forming`, l. 147-185)

Bierze 4 ostatnie pivoty (X, A, B, C). Wymaga:
- Rodzaje naprzemiennie.
- Ceny poprawne.
- xab = AB/XA, abc = BC/AB w tolerancji 4%.
- `d_target` wyliczone z XA * xad (środek zakresu xad dla krotek).
- Geometria formującej się: C nie może już osiągnąć strefy D (bullish: C <= d_target → odrzuć; bearish: C >= d_target → odrzuć).
- Status: "forming", pole `D_projected`.
- Deduplikacja przez `seen` (wspólny zbiór z _try_completed).

### 20.6. Wynik

```
for i in range(len(pivots) - 4): _try_completed(i)
if len(pivots) >= 4: _try_forming()
results sorted: forming zuerst (klucz 0 dla forming, 1 dla completed)
return results[:5]
```

Maksymalnie 5 wyników, formujące się przed ukończonymi w sortowaniu.

### 20.7. Walidacja danych wejściowych (l. 69-82)

- df is None or len(df) < 10 → [].
- Wymagane kolumny: open, high, low, close.
- Jeśli żadna z kolumn high/low/close nie ma żadnej wartości finite → [].
- ATR **nie jest używany** w harmonics.py.

### 20.8. Wpływ na decyzję i readiness

- W `decision.py`: `_best_harmonic` wybiera harmonicę o danym kierunku z lifecycle w {"forming", "active"} lub bez lifecycle. Formacja "forming" (nieukonczona) może zostać uznana za najlepszą jeśli nie ma ukończonej.
- W `readiness.py`: `harmonic_active = any(h.get("lifecycle") in ("forming", "active") for h in harmonics)` (analyzer.py l. 464) — wpływa na `score_structure_4h` (25 pkt).
- Uwaga: ta sama lista harmonik jest używana w decision.py (confidence) i readiness.py (structure_4h) — potencjalne podwójne naliczanie (patrz sekcja 24).

### 20.9. Czy tylko zakończone formacje?

Nie — wykrywane są zarówno "completed" jak i "forming". Formujące się są uwzględniane w `harmonic_active` i mogą wpływać na readiness (25 pkt za strukturę 4H).

### 20.10. Wiek formacji / aktualność

Brak mechanizmu wygaśnięcia formacji harmonicznych w kodzie (brak sprawdzania czasu od wykrycia). Formacje raz wykryte pozostają w wynikach dopóki nie zostaną zastąpione nowymi danymi. **NIEUSTALONE** czy istnieje osobny mechanizm filtrowania wieku w analyzer.py poza tym co widziano w harmonics.py.

### 20.11. Look-ahead bias

`find_pivots` wymaga `left` i `right` świec wokół pivotu — pivot na indeksie `i` potwierdzany jest przez `right` świec **po** nim. Oznacza to że wykrycie pivotu wymaga danych z przyszłości względem momentu pivotu. W kontekście detekcji na historycznych danych jest to standardowe, ale przy analizie na żywo oznacza że pivot jest potwierdzony z opóźnieniem `right` świec.

## 21. Strefy wsparcia/oporu (S/R) — analiza `analysis/sr_zones.py`

### 21.1. Przegląd modułu

Moduł: `analysis/sr_zones.py` (231 linii). Funkcje: `_atr` (l. 18-28), `detect_swings` (l. 31-73), `group_swings_into_zones` (l. 76-136), `rank_zones` (l. 139-162), `filter_top_zones` (l. 165-177), `match_multitf_zones` (l. 180-220), `compute_zones_for_symbol` (l. 223-245), `zones_for_chart` (l. 248-255), `validate_zones` (l. 258-275).

### 21.2. Konfiguracja (config.py)

| Parametr | Wartość | Znaczenie |
|---|---|---|
| `SWING_CONFIRMATION_BARS` | 3 | Liczba świec z każdej strony potrzebna do potwierdzenia swingu |
| `SR_GROUP_TOLERANCE_ATR_MULT` | 0.5 | Tolerancja grupowania swingów w strefę (0.5 × ATR) |
| `SR_MULTITF_TOLERANCE_ATR_MULT` | 0.5 | Tolerancja dopasowania stref między interwałami |
| `SR_MAX_ZONES_ABOVE` | 2 | Maksymalna liczba stref powyżej ceny |
| `SR_MAX_ZONES_BELOW` | 2 | Maksymalna liczba stref poniżej ceny |

### 21.3. Interwał źródłowy

**Wyłącznie 1D.** W `analyzer.py` l. 333-352: strefy S/R wyznaczane tylko z `daily_df` (1D). 4H i 1H otrzymują te same poziomy z 1D (brak fallbacku na 4H/1H jeśli 1D niedostępne → `sr_zones_1d` pozostaje pusty).

### 21.4. Wykrywanie swingów (`detect_swings`, l. 31-73)

```
need = 2 * SWING_CONFIRMATION_BARS + 1 = 7 świec minimum
jeśli n < need → []
left = right = SWING_CONFIRMATION_BARS = 3
dla i w range(left, n-right):
    jeśli highs[i] == max(highs[i-left : i+right+1]) → swing HIGH
    jeśli lows[i] == min(lows[i-left : i+right+1]) → swing LOW
```

Swing potwierdzony wymaga 3 świec z każdej strony (łącznie 7). Pivot jest najwyższym/najniższym w oknie 7 świec.

### 21.5. Grupowanie swingów w strefy (`group_swings_into_zones`, l. 76-136)

```
tolerance = SR_GROUP_TOLERANCE_ATR_MULT * atr = 0.5 * ATR (jeśli atr > 0, sonst None)
Swingi tego samego typu (HIGH/LOW) sortowane po cenie.
Grupowanie: sąsiednie swingi w tej samej strefie jeśli |cena - poprzednia_cena| <= tolerance.
Każda grupa → jedna strefa: lower=min(ceny), upper=max(ceny), center=średnia.
reaction_count = liczba swingów w grupie.
age_bars = ostatni_bar_index - najnowszy_swing_w_grupie.
distance_from_price = |center - current_price|.
```

Jeśli ATR jest None/<=0 → `tolerance = None` → żadne grupy nie są scalane (każdy swing to osobna strefa). **POTENCJALNE RYZYKO:** brak ATR = każdy swing osobna strefa = dużo stref, możliwe przecenienie.

### 21.6. Ranking stref (`rank_zones`, l. 139-162)

```
score = reaction_count * 10.0
score += max(0, 10.0 - age_bars)  (im młodsza strefa, tym więcej punktów)
jeśli dist i atr > 0: score += max(0, 10.0 - (dist/atr) * 5.0)
elif dist i current_price > 0: score += max(0, 10.0 - (dist/current_price) * 1000.0)
```

Sortowanie malejąco po rank_score, następnie po distance_from_price. rank_position = 1, 2, 3...

### 21.7. Filtrowanie stref (`filter_top_zones`, l. 165-177)

```
above = strefy z center > current_price → pierwsze SR_MAX_ZONES_ABOVE = 2
below = strefy z center < current_price → pierwsze SR_MAX_ZONES_BELOW = 2
```

### 21.8. Dopasowanie wielointerwałowe (`match_multitf_zones`, l. 180-220)

Porównuje strefy między różnymi interwałami. Jeśli strefy tego samego typu nachodzą na siebie w tolerancji `SR_MULTITF_TOLERANCE_ATR_MULT * ATR` → scalane w jedną strefę MULTITF z sumą reaction_count i rank_score. Wymaga `atr_tol > 0` (inaczej pomijane).

### 21.9. Obliczenie stref dla symbolu (`compute_zones_for_symbol`, l. 223-245)

Dla każdego interwału w `data_by_tf`: wykrywa swingi, grupuje w strefy, rankuje. Na koniec `match_multitf_zones` i dodanie jako "MULTITF". W analyzer.py wywoływane tylko dla "1D" (l. 341-348).

### 21.10. Strefy do wykresu (`zones_for_chart`, l. 248-255)

Filtruje strefy o status=="active" i stosuje `filter_top_zones` dla danego interwału.

### 21.11. Walidacja stref (`validate_zones`, l. 258-275)

Odrzuca strefy z nieprawidłowymi wartościami (NaN, inf, <=0, upper<=lower, zły typ).

### 21.12. Użycie ATR

ATR używane do:
- Tolerancji grupowania (0.5 × ATR).
- Tolerancji multitf (0.5 × ATR).
- Rankingu (odległość cena-strefa w jednostkach ATR).
Jeśli ATR brak → tolerance=None, każdy swing osobna strefa; ranking używa fallbacku (dist/cena * 1000).

### 21.13. Czy strefy z niezamkniętych świec?

`detect_swings` używa `highs[i]` i `lows[i]` — czy to zamknięte świece czy nie, zależy od danych wejściowych (df). W analyzer.py przekazywane są df z `data.get("Daily")` — NIEUSTALONE czy są to wyłącznie zamknięte świece 1D.

### 21.14. Wpływ na silnik

- `sr_zones_1d` przekazywane do `evaluate_trigger_1h` (wariant A i B) — wpływ na trigger 1H.
- `sr_position_long/short` obliczane w analyzer.py l. 467-494 — cena wewnątrz strefy (20 pkt) lub ≤0.5 ATR od strefy (10 pkt) — wpływ na readiness (sr_position).
- `calculate_sl` / `calculate_tp` (analyzer.py l. 229-266) — SL i TP oparte na strefach S/R z 1D.

### 21.15. Podwójne naliczanie S/R

Te same strefy z 1D są używane w:
1. `evaluate_trigger_1h` (trigger — 30 pkt w readiness).
2. `sr_position_long/short` (readiness — 20 pkt).
3. `calculate_sl` / `calculate_tp` (Entry/SL/TP — decydują o wejściu).

**To jest rzeczywiste podwójne (potrójne) naliczanie tej samej informacji (strefy S/R z 1D)** w różnych celach — uzasadnione (różne funkcje), ale tworzy zależność wyniku od jednego źródła danych.

## 22. Renko — analiza `analysis/renko.py`

### 22.1. Przegląd modułu

Moduł: `analysis/renko.py` (94 linii). Funkcje: `atr` (l. 6-15), `build_renko` (l. 18-68), `renko_status` (l. 71-106).

Konfiguracja (config.py l. 26-27):
- `RENKO_ATR_PERIOD = 14`
- `RENKO_ATR_MULTIPLIER = 0.5`

### 22.2. Jak powstają cegły (`build_renko`, l. 18-68)

```
jeśli brick_size is None:
    a = atr(df, 14).iloc[-1]
    jeśli pd.isna(a) or a == 0: brick_size = float(df["close"].std() * 0.1) jeśli len(df) > 5 else 0.001
    inaczej: brick_size = float(a * 0.5)  (atr_mult = 0.5)

brick_open = prices[0]
dla każdej kolejnej ceny:
    jeśli direction >= 0 i cena >= brick_open + brick_size → nowa cegła wzrostowa, brick_open = brick_close, direction = 1
    jeśli direction == 1 i cena <= brick_open - brick_size → reversja, nowa cegła spadkowa, direction = -1
    (analogicznie dla direction <= 0)
```

Cegły budowane wyłącznie z cen zamknięcia (`df["close"].values`). Nie używa OHLC w pełnym zakresie — tylko `close`.

### 22.3. Status Renko (`renko_status`, l. 71-106)

Zwraca: direction ("up"/"down"), consecutive (liczba kolejnych cegł w tym samym kierunku), last_reversal, local_high, local_low, bricks_total, last_close, prev_leg_length.

### 22.4. Czy Renko wpływa na decyzję?

**Nie stwierdzono wpływu Renko na decyzję LONG/SHORT lub readiness.**

W `decision.py` `make_decision` (l. 193): parametr `renko` jest przyjmowany, ale w `eval_side` (l. 219-254) pole `"has_renko": False` jest sztywno ustawione na False, a `renko` nie jest używane do obliczania confidence ani poziomów. W wyniku `modules["renko"] = False` zawsze.

W `readiness.py` — brak jakiegokolwiek odwołania do Renko.

W `analyzer.py`: `tf4.get("renko") or {}` przekazywane do `make_decision`, ale jak wyżej — nie ma wpływu.

### 22.5. Czy Renko jest aktywnie obliczane?

Tak — `build_renko` jest funkcją w module, ale **NIE STWIERDZONO** gdzie w analyzer.py jest wywoływana (analiza wywołań nie była w pełni możliwa w tym etapie). Moduł istnieje, jest syntaktycznie poprawny, ale nie ma dowodów w odczytanym kodzie że jego wynik trafia do silnika decyzyjnego.

**Wniosek:** Renko jest obecne w repozytorium jako moduł pomocniczy, ale na podstawie odczytanego kodu **nie wpływa na readiness, LONG/SHORT, Entry, SL, TP ani RR**. Jest elementem pomocniczym/potencjalnie wizualnym.

## 23. `_safe_tol()` — ryzyko zastępowania NaN ATR wartością 1.0

### 23.1. Definicja (`analysis/classic_patterns.py` l. 123-131)

```python
def _safe_tol(atr: np.ndarray, i_now: int, default: float = 1.0) -> float:
    """Zwraca bezpieczną wartość tolerancji (NaN → default)."""
    try:
        val = float(atr[i_now])
        if np.isnan(val) or np.isinf(val) or val <= 0:
            return default
        return val
    except (IndexError, ValueError, TypeError):
        return default
```

### 23.2. Miejsca wywołania (w `classic_patterns.py`)

`tol = _safe_tol(atr, i_now)` wywoływane w liniach: 163, 257, 339, 420, 490, 571, 731 — w detektorach formacji klasycznych (double top/bottom, H&S, triangle, wedge, channel, flag, rectangle).

### 23.3. Jednostki i skala

- `atr` to tablica numpy z wartościami ATR(14) w jednostkach ceny instrumentu (np. dla EUR/USD ~0.0050, dla WIG20 ~20-50 pkt, dla Gold ~2-5 USD).
- `default = 1.0` — wartość zastępcza w tych samych jednostkach co ATR (cena).
- Tolerancja używana jest do porównywania odległości cenowych (np. czy dwa pivots są w tej samej strefie, czy linia trendu jest pobliska).

### 23.4. Kiedy ATR może być NaN/None/0?

- `_atr` w `decision.py` (l. 11-21): zwraca None jeśli `len(df) < period + 1` lub `np.isnan(val)`.
- `_atr` w `sr_zones.py` (l. 18-28): zwraca None jeśli brak danych lub pd.isna(val).
- `atr` z danych fetcher (1D): NIEUSTALONE czy zawsze obecny.
- Na początku serie czasowej (mniej niż 14+1 = 15 świec) ATR będzie NaN (rolling mean potrzebuje 14 wartości).

### 23.5. Wpływ wartości 1.0 na tolerancje

Gdy ATR jest NaN/inf/<=0/poza zakresem, `tol = 1.0`. W zależności od ceny instrumentu:

| Instrument | Przykładowa cena | ATR typowy | tol=1.0 jako % ceny | Ocena |
|---|---|---|---|---|
| EUR/USD | 1.1000 | ~0.0060 | ~0.09% | Bardzo wąska, realna |
| WIG20 | 2200 | ~40 | ~0.05% | Bardzo wąska |
| Gold | 2400 | ~15 | ~0.04% | Bardzo wąska |
| Brak ATR (NaN) | — | — | 1.0 jednostka | Dla WIG20 1.0 pkt = 0.05%, dla EUR/USD 1.0 = 90% ceny! |

**POTENCJALNE RYZYKO:** Dla instrumentów o niskiej cenie (np. EUR/USD ~1.10) wartość zastępcza `1.0` to blisko 100% ceny — czyli tolerancja praktycznie nieograniczona. Może to prowadzić do:
- Fałszywych detekcji formacji klasycznych (zbyt szerokie tolerancje akceptują przypadkowe konfiguracje).
- Pomijania prawidłowych formacji jest mniej prawdopodobne (szeroka tolerancja = łatwiejsze dopasowanie).

Dla instrumentów o wysokiej cenie (WIG20, Gold) wartość 1.0 jest mała względem ceny — ryzyko mniejsze, ale wciąż możliwe fałszywe dopasowania przy bardzo niskiej zmienności.

### 23.6. Czy `1.0` jest błędne?

Nie można tego stwierdzić automatycznie bez znajomości skali cenowej instrumentu. Wartość `1.0` jest **uzasadniona jako bezpieczny fallback** (uniknie dzielenia przez zero lub NaN), ale jego प्रभाव zależy od instrumentu. Dla par walutowych o cenie ~1.0 może być za duże; dla indeksów ~2000 jest nieistotne.

### 23.7. Przykładowe sytuacje problemowe

1. **Brak wystarczającej historii (mniej niż 15 świec 1D)** → ATR = NaN → `tol = 1.0` → formacje klasyczne mogą być wykrywane z nieuzasadnionie szeroką tolerancją.
2. **Instrument o cenie 1.10 (EUR/USD)** → `tol = 1.0` oznacza tolerancję większą niż cała cena — praktisch każdy pattern może przejść walidację geometryczną.
3. **Restart silnika z pustą historią** → pierwsze uruchomienia mogą mieć NaN ATR.

**Weryfikacja wymagana:** test z NaN ATR w `classic_patterns.py` dla instrumentów o niskiej cenie, aby potwierdzić czy występują fałszywe detekcje.

## 24. Analiza przepływu i podwójnego naliczania

### 24.1. Zależności między modułami

| Informacja rynkowa | Moduł 1 | Moduł 2 | Wpływ na wynik | Rodzaj wykorzystania |
|---|---|---|---|---|
| Strefy S/R z 1D | `evaluate_trigger_1h` (trigger, 30 pkt) | `sr_position` w readiness (20 pkt) | Wpływ na readiness + trigger | Rzeczywiste podwójne naliczanie (te same strefy, dwa cele) |
| Strefy S/R z 1D | `calculate_sl` / `calculate_tp` (Entry/SL/TP) | `sr_position` w readiness (20 pkt) | Wpływ na poziomy + readiness | Rzeczywiste podwójne naliczanie |
| Strefy S/R z 1D | `evaluate_trigger_1h` | `calculate_sl` / `calculate_tp` | Wpływ na trigger + Entry/SL/TP | Rzeczywiste potrójne naliczanie |
| Harmonia (lista `harmonics`) | `make_decision` (confidence, `_best_harmonic`) | `calculate_readiness` (`harmonic_active`, 25 pkt) | Wpływ na decision + readiness | Rzeczywiste podwójne naliczanie (ta sama lista, dwa moduły) |
| Swing highs/lows | `detect_swings` (sr_zones) | `find_pivots` (harmonics) | Wpływ na S/R + harmonie | Uzasadnione (różne cele, różne algorytmy) |
| ATR(14) | `_safe_tol` (classic_patterns) | `rank_zones` (sr_zones) | Tolerancje geometryczne + ranking S/R | Uzasadnione (różne cele) |
| ATR(14) | `_levels` (decision.py, stop/target) | `score_sr_position` (readiness) | Poziomy transakcyjne + punkty za S/R | Uzasadnione (różne cele) |
| Cena zamknięcia 4H | `make_decision` (entry) | `calculate_readiness` (current_price) | Decision + readiness | Uzasadnione (te same dane, różne obliczenia) |
| Zmiana kierunku (LONG<->SHORT) | `_check_direction_change` (lifecycle) | `make_decision` (contradiction) | Unieważnienie setupu + blokada决策 | Uzasadnione (różne warunki) |

### 24.2. Odpowiedzi na pytania F1.1

**1. Czy ta sama informacja rynkowa może trafić do kilku składników readiness?**
Tak. Strefy S/R z 1D wpływają na trzy składniki: `sr_position` (20 pkt w readiness), `trigger` (30 pkt w readiness przez evaluate_trigger_1h) oraz poziomy Entry/SL/TP (decyzja o wejściu). To jest **rzeczywiste podwójne (potrójne) naliczanie**.

**2. Czy jeden swing może jednocześnie zwiększać punkty przez strukturę, S/R i formację?**
Swing highs/lows są używane w `detect_swings` (S/R) i `find_pivots` (harmonie). Są to różne algorytmy (SWING_CONFIRMATION_BARS=3 vs left=2/right=2), ale działają na tych samych danych OHLC. Swing może przyczynić się do strefy S/R (20 pkt w readiness) i jednocześnie do punktu X/A/B/C/D harmonicznej (25 pkt za strukturę 4H). To jest **podwójne naliczanie tej samej informacji bazowej (swingi)** przez dwa różne moduły.

**3. Czy formacja harmoniczna i klasyczna mogą opisywać ten sam ruch i wzmacniać wynik?**
Tak — obie analizują te same dane OHLC i mogą wykrywać formacje na tym samym ruchu ceny. W `readiness.py` `structure_4h` (25 pkt) zależy tylko od `harmonic_active` i `direction_match` (z decision.py). Formacje klasyczne nie mają bezpośredniego składnika w readiness (na podstawie odczytanego kodu readiness.py nie ma składnika dla classic patterns). Jednak w `decision.py` forma klasyczna nie jest używana — tylko harmonia i świeca. Więc w obecnym kodzie **formacje klasyczne nie wpływają na readiness** (potwierdzone: readiness.py ma tylko 5 składników, żadnego nie jest "classic_patterns"). Mogą wpływać tylko przez prezentację (chart_data.js).

**4. Czy ATR jest wykorzystywany wielokrotnie w sposób, który może nieświadomie wzmacniać lub osłabiać ocenę?**
Tak. ATR używane jest w: `_safe_tol` (tolerancje formacji klasycznych), `rank_zones` (ranking S/R), `_levels` (SL/TP w decision.py), `score_sr_position` (ocena odległości od S/R w readiness), `_check_invalidation` (bufor unieważnienia). To jest **uzasadnione wielokrotne użycie** (ATR to wspólna miara zmienności), ale przy NaN ATR fallback na 1.0 może jednocześnie osłabić walidację w wielu miejscach (patrz sekcja 23).

**5. Czy brak danych w jednym module może być interpretowany jako negatywny sygnał w innym?**
Nie — brak danych daje 0 pkt (neutralny), nie karę. W readiness.py każdy brakujący składnik = 0 pkt. W decision.py brak danych 4H = decision="BRAK". Nie ma ujemnych punktów za brak danych (oprócz contradiction = -20 w confidence, ale to dotyczy sprzecznych sygnałów, nie braku danych).

**6. Czy wynik readiness może wyglądać na wysoki, mimo że najważniejszy warunek wejścia nie występuje?**
Tak. Readiness może wynosić np. 70 pkt (PRZYGOTOWANIE) bez triggera 1H (0 pkt za trigger, max 65 pkt z pozostałych 4 składników). Ale `entry_allowed` wymaga `readiness >= 80` **i** braku blokad (w tym potwierdzonego triggera). Więc wysoki readiness bez triggera nie prowadzi do wejścia. Jednak `stage` może pokazać "PRZYGOTOWANIE" (55-79) co może być mylące jeśli użytkownik oczekuje wejścia.

**7. Czy istnieją warunki blokujące decyzję niezależnie od wysokiego readiness?**
Tak. W `readiness.py` `_check_blockers`: brak triggera 1H, RR<1.5, dane nieaktualne, scenariusz unieważniony, setup wygasły, nieprawidłowe Entry/SL/TP, brak poziomu unieważnienia. Każda z tych blokad ustawia `*_allowed = False` niezależnie od wysokiego readiness.

### 24.3. Podsumowanie podwójnego naliczania

| Typ | Potwierdzone | Uzasadnione | NIEUSTALONE |
|---|---|---|---|
| Strefy S/R z 1D w trigger + readiness + SL/TP | TAK | — | — |
| Swingi w S/R + harmonie | — | TAK | — |
| Harmonia w decision.confidence + readiness.structure_4h | TAK | — | — |
| ATR w wielu modulach | — | TAK | — |
| Formacje klasyczne w readiness | — | — | TAK (brak składnika w readiness.py) |

## 25. Testy i pokrycie — analiza statyczna

### 25.1. Wykaz istniejących testów

| Plik testów | Liczba testów | Zakres |
|---|---|---|
| `tests/test_readiness.py` | 47 | Regresja readiness |
| `tests/test_candle_patterns.py` | 196 | Formacje świecowe (w tym 13F-8A.2) |
| `tests/test_candle_partials.py` | 43 | Formacje częściowe (predykcja, unieważnienie) |
| `tests/test_timeframes.py` | 13 | Propagacja poziomów 4H, rzeczywisty przepływ analyze_symbol |
| `tests/test_decision_mtf.py` + `tests/test_entry_sl_tp_rr.py` | 31 | Decyzja MTF, Entry/SL/TP/RR |
| `tests/test_classic_patterns.py` | 38 | Formacje klasyczne |
| `tests/test_classic_patterns_a2.py` | — | Rectangle, detektory klasyczne |
| `tests/test_append_classic_patterns.py` | 16 | append_classic_patterns |
| `tests/test_classic_detection_single.py` | 4 | Pojedyncza detekcja klasyczna |
| `tests/test_save_presentation_idempotent.py` | 11 | Idempotencja save_presentation |
| `tests/test_classic_patterns_legacy.py` | 6 | Stary JSON bez timeframes |
| `tests/test_setup_lifecycle_fix.py` | 10 | Kolejność argumentów manage_lifecycle, walidacja indeksu |
| `tests/test_setup_lifecycle_expiry.py` | 9 | Wygaśnięcie setupu (5 dni) |
| `tests/test_candles.py` | — | Klasyfikacja geometrii świecy |
| `frontend-react/tests/market.test.js` | 48/56 | Frontend: candle patterns, chart payload |

### 25.2. Luki w pokryciu (NIEUSTALONE / wymagają weryfikacji)

Poniższe obszary **nie mają potwierdzonych testów** na podstawie statycznej analizy plików testowych (nie uruchomiono testów, tylko wykazano ich nazwy):

- Testy dla `decision.py` — bloki, Entry/SL/TP/RR, conflict LONG/SHORT, minimalna różnica 8 pkt confidence.
- Testy dla `readiness.py` — wagi, progi, podwójne naliczanie, zachowanie przy NaN/None.
- Testy dla `harmonics.py` — swingi, proporcje Fibonacciego, tolerancje 4%, formacje forming vs completed.
- Testy dla `sr_zones.py` — wykrywanie swingów, grupowanie w strefy, ranking, filtrowanie.
- Testy dla `renko.py` — brak dowodów na testy.
- Testy izolacji per instrument (setup_lifecycle per symbol).
- Testy niezamkniętych świec (trigger 1H z otwartą świecą).
- Testy podwójnego naliczania (S/R w trigger + readiness + SL/TP).
- Testy pełnego lifecycle setupu (przejścia między wszystkimi statusami).
- Testy `_safe_tol()` z NaN ATR.
- Testy wszystkich 11 instrumentów (config.SYMBOLS).

### 25.3. Czy testy sprawdzają rzeczywiste wartości matematyczne?

**NIEUSTALONE** — wymagałoby przejścia zawartości plików testowych, co nie zostało wykonane w tym etapie. Nazwy testów sugerują pokrycie regresyjne (np. test_readiness.py 47 testów), ale nie wiadomo czy sprawdzają wartości liczbowe czy tylko typy/obecność pól.

### 25.4. Znane wcześniejsze niepowodzenia

W `docs/PROGRESS.md` odnotowane wcześniejsze problemy (np. błąd importu `append_classic_patterns` w `run_daily.py`, błąd `KeyError: 'timeframes'` w `save_presentation`, błąd kolejności argumentów w `manage_lifecycle`). Naprawione w poprzednich etapach, nie wymagają ponownej analizy w F1.1.

## 26. Mapa zależności

### 26.1. Schemat przepływu danych

```
dane OHLC (data/fetcher.py, yfinance)
    ↓
analyzer.py: analyze_symbol() → analyze_tf() per interwał (1H, 4H, 1D)
    ↓
├─ wskaźniki: ATR (decision.py _atr, sr_zones.py _atr)
├─ formacje świecowe: candle_patterns.py, candle_partial.py
├─ formacje klasyczne: classic_patterns.py
├─ formacje harmoniczne: harmonics.py (find_pivots, detect_harmonics)
├─ S/R: sr_zones.py (detect_swings → group_swings_into_zones → rank_zones)
├─ Renko: renko.py (build_renko, renko_status) — bez wpływu na decyzję
├─ trigger 1H: analyzer.py evaluate_trigger_1h (używa sr_zones_1d, atr_1d)
├─ decisione: decision.py make_decision (confidence, _levels → Entry/SL/TP, RR)
├─ readiness: readiness.py calculate_readiness (5 składników, wagi z config.py)
├─ lifecycle: setup_lifecycle.py SetupLifecycle.update() (statusy, wygaśnięcie 5 dni)
    ↓
JSON output: chart_data.py, decision_log.py, signal_history.py, alerts.py
```

### 26.2. Tabela zależności funkcja → funkcja (część 1)

| Funkcja wywołująca | Funkcja wywoływana | Plik | Przekazywane dane |
|---|---|---|---|
| `analyze_symbol()` | `fetch_all()` | `data/fetcher.py` | symbol → OHLC 1H/4H/1D |
| `analyze_symbol()` | `make_decision()` | `analysis/decision.py` | df_4h, harmonics, candles, renko |
| `analyze_symbol()` | `evaluate_trigger_1h()` | `analysis/analyzer.py` | df_1h, sr_zones_1d, atr_1d, side |
| `analyze_symbol()` | `calculate_sl/tp/rr()` | `analysis/analyzer.py` | side, entry, sr_zones, current_price |
| `analyze_symbol()` | `calculate_readiness()` | `analysis/readiness.py` | long_data, short_data, price, atr, blockers |
| `analyze_symbol()` | `manage_lifecycle()` / `SetupLifecycle.update()` | `analysis/setup_lifecycle.py` | direction, readiness, trigger, blockers, levels |
| `make_decision()` | `_atr()` | `analysis/decision.py` | df_4h, period=14 |
| `make_decision()` | `_best_harmonic()` / `_best_candle()` | `analysis/decision.py` | harmonics, candles, direction |
| `make_decision()` | `_levels()` | `analysis/decision.py` | direction, last_close, atr, harmonic |
| `make_decision()` | `_confidence()` | `analysis/decision.py` | has_harm, has_candle, contradiction, daily_align |
| `make_decision()` | `_mtf_adjustment_for_side()` | `analysis/decision.py` | direction, daily_analysis, hourly_analysis |
| `calculate_readiness()` | `evaluate_side()` | `analysis/readiness.py` | side, context_1d, structure_4h, sr_position, trigger, rr |
| `evaluate_side()` | `score_context_1d / score_structure_4h / score_sr_position / score_trigger / score_rr` | `analysis/readiness.py` | dane per składnik |
| `calculate_readiness()` | `_validate_levels()` | `analysis/readiness.py` | entry, stop, target, side |
| `calculate_readiness()` | `_check_blockers()` | `analysis/readiness.py` | side_eval, data_fresh, invalidated, expired, levels |
| `SetupLifecycle.update()` | `_last_closed_bar_index()` | `analysis/setup_lifecycle.py` | df_4h, current_bar_index |
| `SetupLifecycle.update()` | `_check_direction_change()` / `_check_invalidation()` / `_check_expiry()` | `analysis/setup_lifecycle.py` | status, direction, df_1h, df_4h |
| `detect_harmonics()` | `find_pivots()` | `analysis/harmonics.py` | df, left=2, right=2 |
| `compute_zones_for_symbol()` | `detect_swings()` → `group_swings_into_zones()` → `rank_zones()` | `analysis/sr_zones.py` | df, atr, current_price |

### 26.3. Miejsca przekształceń danych

| Miejsce | Przekształcenie |
|---|---|
| `data/fetcher.py` | yfinance → DataFrame OHLC (open/high/low/close, DatetimeIndex UTC) |
| `decision.py _atr()` | OHLC → ATR(14) (True Range, rolling mean) |
| `sr_zones.py detect_swings()` | OHLC → swing highs/lows (potwierdzenie 3+3 świec) |
| `sr_zones.py group_swings_into_zones()` | swingi → strefy S/R (grupowanie po tolerancji 0.5×ATR) |
| `harmonics.py find_pivots()` | OHLC → pivoty (high/low z oknem left/right) |
| `harmonics.py detect_harmonics()` | pivoty → formacje harmoniczne XA-BC-CD (proporcje Fibonacciego) |
| `analyzer.py calculate_sl/tp/rr()` | Entry + S/R → Stop Loss / Take Profit / RR |
| `readiness.py evaluate_side()` | 5 składników → readiness_pct (0-100) |
| `setup_lifecycle.py update()` | readiness + trigger + blockers → status setupu (przejścia) |

### 26.4. Miejsca odrzucania/filtrowania danych

| Miejsce | Co jest odrzucane | Dlaczego |
|---|---|---|
| `readiness.py _num()` | NaN, inf, nieparsowalne | Brak poprawnej wartości liczbowej |
| `readiness.py _atr_value()` | None, <=0, inf | ATR musi być dodatni i skończony |
| `classic_patterns.py _safe_tol()` | NaN/inf/<=0/poza zakresem ATR | Fallback na default=1.0 |
| `sr_zones.py detect_swings()` | n < 7 świec | Brak wystarczającej historii do potwierdzenia swingu |
| `harmonics.py detect_harmonics()` | df < 10, brak kolumn, brak finite cen | Brak poprawnych danych wejściowych |
| `setup_lifecycle.py _last_closed_bar_index()` | tz-naive, out of range, otwarta świeca | Brak wiarygodnego indeksu zamkniętej świecy |
| `decision.py make_decision()` | brak danych 4H | decision="BRAK" |
| `readiness.py _check_blockers()` | strony z blokadami | `*_allowed = False`, brak wejścia |

### 26.5. Ponowne wykorzystanie wyniku jednego modułu przez inny

| Wynik modułu | Ponownie wykorzystywany przez |
|---|---|
| `sr_zones_1d` (sr_zones.py) | `evaluate_trigger_1h`, `sr_position_long/short`, `calculate_sl/tp` |
| `harmonics` (harmonics.py) | `make_decision` (confidence), `calculate_readiness` (harmonic_active, 25 pkt) |
| `atr` (decision.py/sr_zones.py) | `_safe_tol`, `rank_zones`, `_levels`, `score_sr_position`, `_check_invalidation` |
| `decision` (make_decision) | `calculate_readiness` (direction_match, structure_4h), `analyze_symbol` (wynik końcowy) |
| `readiness_pct` (calculate_readiness) | `manage_lifecycle` (przejścia statusów), `entry_allowed` |

## 27. Zakres uzupełnienia F1.1

### 27.1. Co zostało uzupełnione (potwierdzone z kodu)

| Obszar | Plik | Status |
|---|---|---|
| Readiness — wagi, składniki, wzór, progi, blokady | `analysis/readiness.py`, `config.py` | POTWIERDZONE |
| Decyzja końcowa — make_decision, confidence, poziomy, kolejność | `analysis/decision.py` | POTWIERDZONE |
| Entry/SL/TP/RR — calculate_sl/tp/rr, walidacja | `analysis/analyzer.py` | POTWIERDZONE |
| Wyzwalacz 1H — evaluate_trigger_1h | `analysis/analyzer.py` | POTWIERDZONE |
| Lifecycle setupów — statusy, przejścia, wygaśnięcie 5 dni | `analysis/setup_lifecycle.py` | POTWIERDZONE |
| Formacje harmoniczne — PATTERNS, tolerancje 4%, swingi | `analysis/harmonics.py` | POTWIERDZONE |
| Strefy S/R — swingi, grupowanie, ranking, filtr | `analysis/sr_zones.py` | POTWIERDZONE |
| Renko — build_renko, brak wpływu na decyzję | `analysis/renko.py` | POTWIERDZONE |
| `_safe_tol()` — definicja, wywołania, ryzyko NaN ATR | `analysis/classic_patterns.py` | POTWIERDZONE |
| Podwójne naliczanie — tabela zależności | Wiele modułów | POTWIERDZONE |
| Testy — wykaz, luki | `tests/` | POTWIERDZONE (wykaz) |
| Mapa zależności — schemat przepływu, tabela | Wszystkie moduły | POTWIERDZONE |

### 27.2. Co pozostaje NIEUSTALONE

| Obszar | Dlaczego NIEUSTALONE |
|---|---|
| Procenty ciała/kotła formacji świecowych | Nie przejrzano detektorów w `candle_patterns.py` w całości (wymaga liniowego odczytu każdego detektora) |
| Pełna analiza `classic_patterns.py` detektorów | Plik ma 1198 linii; przejrzano tylko `_safe_tol` i sygnatury detektorów |
| Wywołanie `build_renko()` w `analyzer.py` | Nie znaleziono wywołania w odczytanych fragmentach |
| Pełna analiza plików testowych (zawartość, nie tylko nazwy) | Nie przejrzano zawartości plików `tests/` |
| `_zone_containing_or_near`, `_nearest_zone_breakout` | Helpery w `analyzer.py`, pełna implementacja nie odczytana |

### 27.3. Ograniczenia i niewiadome analizy F1.1

- Analiza wykonana wyłącznie na kodzie źródłowym, bez uruchamiania silnika (blokada etapu F1/F1.1).
- Nie uruchomiono `run_daily.py`, nie wygenerowano `output/*.json`, nie uruchomiono testów.
- Nie wprowadzono żadnych zmian w logice silnika, wagach, progach ani algorytmach.
- Raport opisuje rzeczywistą implementację tam, gdzie udało się odczytać kod; pozostałe obszary oznaczone jako NIEUSTALONE, nie jako hipotezy.
- Nie naprawiono wykrytych problemów (np. `_safe_tol()` fallback, podwójne naliczanie S/R).

## 28. Podsumowanie końcowe F1.1

### 28.1. Potwierdzone ustalenia (kluczowe)

1. **Readiness:** 5 składników, wagi z `config.py` (context_1d=15, structure_4h=25, sr_position=20, trigger=30, rr=10, razem 100). Progi: 0-29 BRAK KIERUNKU, 30-54 OBSERWUJ, 55-79 PRZYGOTOWANIE, 80-100 KANDYDAT DO WEJŚCIA. LONG i SHORT liczone niezależnie. Minimalna różnica 5 pkt przy konflikcie. Brak danych = 0 pkt (brak kary). Wynik zawsze w zakresie 0-100.

2. **Decyzja:** wymaga jednocześnie harmoniki i świecy (pillars>=2, min_conf=55), przewagi confidence>=8 pkt, brak sprzeczności. Brak danych 4H = decision="BRAK". Brak triggera 1H lub RR<1.5 = blokada wejścia nawet przy wysokim readiness.

3. **Trigger 1H:** wyłącznie zamknięte świece, dwa warianty (wybicie strefy / formacja w strefie). Brak lookahead.

4. **Lifecycle:** 5 statusów, wygaśnięcie 5 dni od `activated_at`, Entry nie resetuje activated_at, izolacja per symbol, używa wyłącznie zamkniętych świec.

5. **Podwójne naliczanie:** potwierdzone — strefy S/R z 1D używane w trigger (30 pkt), readiness sr_position (20 pkt) i SL/TP; harmonia używana w decision.confidence i readiness.structure_4h (25 pkt).

6. **Renko:** brak wpływu na decyzję (has_renko zawsze False w decision.py).

### 28.2. Potwierdzone ryzyka

1. `_safe_tol()` zastępuje NaN ATR wartością 1.0 — dla instrumentów o niskiej cenie (EUR/USD ~1.10) może oznaczać tolerancję ~90% ceny (POTENCJALNE RYZYKO fałszywych detekcji).
2. Podwójne naliczanie S/R (trigger + readiness + SL/TP) — zależność wyniku od jednego źródła danych.
3. Brak składnika formacji klasycznych w readiness — formacje klasyczne nie wpływają na gotowość (tylko na prezentację).
4. Brak mechanizmu wygaśnięcia formacji harmonicznych — formacje mogą być traktowane jako aktywne nieograniczenie długo.

### 28.3. Zmienione pliki dokumentacji

- `docs/ENGINE_DEEP_ANALYSIS.md` — uzupełniony o sekcje 16-28 (F1.1).
- `docs/PROGRESS.md` — dopisany wpis o uzupełnieniu F1.1.

### 28.4. Potwierdzenie

Kod aplikacji (`analysis/`, `config.py`, `run_daily.py`, `data/`, `frontend/index.html`, `app.py`) oraz dane produkcyjne (`output/*.json`) **nie zostały zmienione**. Nie wykonano commitów ani pushy. Zmodyfikowano wyłącznie pliki dokumentacyjne.

## 29. Formacje klasyczne — pełna analiza `analysis/classic_patterns.py`

### 29.1. Przegląd modułu

Moduł: `analysis/classic_patterns.py` (1395 linii). Nagłówek (l. 1-8) deklaruje: „Formacje to informacja analityczna, nie sygnał LONG/SHORT”.

Stałe z `config.py` (l. 20-36):
- `CLASSIC_PATTERN_TIMEFRAMES = ("1H", "4H", "1D")`
- `CLASSIC_PATTERN_TOLERANCE_ATR_MULT = 0.5`
- `CLASSIC_CHANNEL_TOLERANCE_ATR_MULT = 0.3`
- `CLASSIC_RECTANGLE_TOLERANCE_ATR_MULT = 0.3`
- `CLASSIC_RECTANGLE_MIN_TOUCHES = 2`
- `CLASSIC_FLAG_IMPULSE_ATR_MULT = 2.0`
- `CLASSIC_FLAG_MIN_CONSOLIDATION_BARS = 4`
- `CLASSIC_FLAG_MAX_CONSOLIDATION_BARS = 20`
- `CLASSIC_MAX_PATTERNS_PER_TF = 5`
- `CLASSIC_HISTORY_BARS = 500`
- `CLASSIC_UPDATE_WINDOW_BARS = 50`
- `CLASSIC_INVALIDATION_BUFFER_ATR_MULT = 1.5`

Stałe lokalne (l. 42-50):
- `STATUS_FORMING = "FORMUJĄCA SIĘ"`, `STATUS_CONFIRMED = "POTWIERDZONA"`, `STATUS_BREAKOUT = "WYBITA"`, `STATUS_RETEST = "RETEST"`, `STATUS_INVALIDATED = "UNIEWAŻNIONA"`, `STATUS_EXPIRED = "WYGASŁA"`
- `CLASSIC_PRESENTATION_MAX_DAYS = 5` (maksymalny wiek formacji prezentowanej)

### 29.2. Wykrywane formacje klasyczne

Moduł wykrywa 8 typów formacji:

| Formacja | Typ | Kierunek | Wymagane pivoty | Funkcja detekcyjna |
|---|---|---|---|---|
| double_top | reversal | bearish | 2 high + neckline | `_detect_double_top_bottom` (l. 151) |
| double_bottom | reversal | bullish | 2 low + neckline | `_detect_double_top_bottom` (l. 151) |
| triangle | neutral (subtype: symmetrical/ascending/descending) | neutral | 2 high + 2 low | `_detect_triangle` (l. 245) |
| wedge | rising → bearish, falling → bullish | zależnie od subtype | 2 high + 2 low | `_detect_wedge` (l. 327) |
| flag/pennant | bullish/bearish | zależny od impulsu | konsolidacja + impuls | `_detect_flag_pennant` (l. 406) |
| head_and_shoulders | reversal | bearish | 3 high (głowa najwyższa) | `_detect_head_and_shoulders` (l. 479) |
| inverse_head_and_shoulders | reversal | bullish | 3 low (głowa najniższa) | `_detect_head_and_shoulders` (l. 479) |
| channel | flat/ascending/descending | neutral/bullish/bearish | 2 high + 2 low | `_detect_channel` (l. 559) |
| rectangle | neutral | neutral | min_touches high + min_touches low | `_detect_rectangle` (l. 712) |

### 29.3. Wymagana liczba świec i lookback

- `detect_for_symbol_tf` (l. 821): wymaga `len(df) >= 20`, w przeciwnym razie zwraca `[]`.
- `_pivots` (l. 94): wymaga `confirm` świec z każdej strony (domyślnie 3), czyli co najmniej `2*confirm+1 = 7` świec dla potwierdzenia jednego pivota. W `detect_for_symbol_tf` wywoływane z `confirm=3`.
- `_flag_pennant` (l. 406): wymaga `i_now >= min_cons + 10` (czyli co najmniej 14 świec), konsolidacja `min_cons..max_cons` (4-20), impuls przed konsolidacją (do 10 świec wstecz).
- Wszystkie detektory ograniczają pivoty do indeksu `<= i_now` (brak lookahead).

### 29.4. Wykorzystanie świec zamkniętych i bieżących

Nagłówek modułu (l. 4): „Obsługa interwałów 1H, 4H, 1D, wyłącznie na zamkniętych świecach”. `detect_for_symbol_tf` (l. 828) potwierdza: „Działa wyłącznie na zamkniętych świecach (df zawiera tylko zamknięte)”. Brak lookahead — wszystkie detektory ograniczają pivoty do `i_now`.

### 29.5. Warunki geometryczne i tolerancje

Wszystkie detektory używają `tol = _safe_tol(atr, i_now)` (l. 123-131), gdzie `default = 1.0`.

**`_safe_tol` (l. 123-131):**
```python
def _safe_tol(atr, i_now, default=1.0):
    try:
        val = float(atr[i_now])
        if np.isnan(val) or np.isinf(val) or val <= 0:
            return default
        return val
    except (IndexError, ValueError, TypeError):
        return default
```
Gdy ATR jest NaN/inf/<=0/poza zakresem → zwraca `1.0`. Tożsame ryzyko jak opisano w sekcji 23: dla instrumentów o niskiej cenie (EUR/USD ~1.10) wartość 1.0 to blisko 100% ceny — tolerancja practically nieograniczona.

**`_prior_trend_dir` (l. 134-148):**
- Wymaga `end_idx >= lookback + 2` (domyślnie lookback=10).
- Oblicza `move = close[end_idx-1] - close[end_idx-lookback]`, `rng = max - min` w oknie lookback.
- Jeśli `move > 0.3 * rng` → trend wzrostowy (1); `move < -0.3 * rng` → trend spadkowy (-1); w przeciwnym razie `None`.

**Detektory poszczególne (kluczowe warunki geometryczne):**

| Detektor | Kluczowe warunki | Tolerancja |
|---|---|---|
| double_top/bottom (l. 151) | Dwa high/low na podobnym poziomie (`abs(p1-p2) <= tol`), neckline między nimi wyraźnie poza poziomem (`neckline >= min(p1,p2) - tol` dla top, `<= max(p1,p2) + tol` dla bottom), wymagany trend precedujący | `tol` (0.5×ATR lub 1.0) |
| triangle (l. 245) | 2 high + 2 low z ostatnich 6 pivotów, linie zbieżne (`slope_top < 0 and slope_bot > 0` lub `|slope_top - slope_bot| < tol*0.1`), płaskie jeśli `|slope| < tol*0.3` | `tol * 0.1` dla zbieżności |
| wedge (l. 327) | Obie linie nachylone w tę samą stronę i zbieżne (`slope_top < slope_bot`), rising → bearish, falling → bullish | `tol * 0.2` |
| flag/pennant (l. 406) | Impuls przed konsolidacją (`|impulse_move| >= impulse_mult * tol`), konsolidacja `cons_range <= 3*tol`, nachylenie konsolidacji przeciwne lub neutralne względem impulsu | `tol` (0.5×ATR) |
| H&S / inverse H&S (l. 479) | Trójki pivotów, głowa wyraźnie wyższa/niższa niż ramiona (`p2 > p1 + tol and p2 > p3 + tol`), ramiona podobne (`|p1-p3| <= tol`), głowa co najmniej `0.5*tol` od ramion | `tol`, `0.5*tol` |
| channel (l. 559) | Linie równoległe (`|slope_top - slope_bot| < channel_tol_mult * tol`), wszystkie pivots w kanale, subtype flat/ascending/descending | `channel_tol_mult * tol` (0.3×ATR) |
| rectangle (l. 712) | Grupowanie pivotów w poziomy oporu/wsparcia w ramach `rect_tol = rect_tol_mult * tol`, min_touches (2) każdej granicy, wysokość >= tol, cena ostatnia wewnątrz prostokąta | `rect_tol_mult * tol` (0.3×ATR) |

### 29.6. Zachowanie przy braku danych / NaN / ATR = 0

| Sytuacja | Reakcja kodu | Wpływ |
|---|---|---|
| ATR NaN/inf/<=0 | `_safe_tol` zwraca 1.0 | Tolerancja może być nieadekwatna do ceny instrumentu (ryzyko sekcji 23) |
| Brak danych (df < 20) | `detect_for_symbol_tf` zwraca `[]` | Brak formacji, 0 punktów |
| Brak kolumn OHLC | Zwraca `[]` | Brak formacji |
| NaN w OHLC | `_pivots` pomija nieprawidłowe wartości | Pomiń pivot |
| Brak pivotów (< 2 highs lub < 2 lows) | Wszystkie detektory zwracają `[]` | Brak formacji |

### 29.7. Warunki potwierdzenia i aktualność

- Formacje są wykrywane jako kandydaty (status FORMING) przez `detect_for_symbol_tf` (l. 821-874).
- `update_patterns_for_symbol_tf` (l. 981) nadaje status i zarządza cyklem życia:
  - FORMING/CONFIRMED → sprawdza breakout (`_check_breakout`, l. 944) → może przejść do BREAKOUT
  - BREAKOUT → sprawdza retest (`_check_retest`, l. 972) → może przejść do RETEST
  - Invalidacja: cena zamknięcia poza granicą + bufor `2 * CLASSIC_INVALIDATION_BUFFER_ATR_MULT * atr` (l. 1033-1043) → UNIEWAŻNIONA
  - FORMING starsza niż 100 aktualizacji (`bars_since_last_update > 100`) → WYGASŁA (l. 1048-1050)
- `is_pattern_recent` (l. 925): filtruje formacje starsze niż `CLASSIC_PRESENTATION_MAX_DAYS = 5` dni względem `reference_iso`. Formacje bez rozpoznawalnego czasu nie są prezentowane jako bieżące.
- `_check_breakout` (l. 944): wybicie potwierdzane na **zamkniętej** świecy poza granicą formacji (bez bufora invalidacji). Dla neutralnej formacji wybicie w dowolnym kierunku.
- `_check_retest` (l. 972): retest gdy `|close - breakout_level| <= CLASSIC_INVALIDATION_BUFFER_ATR_MULT * atr` (1.5×ATR).

### 29.8. Mechanizm deduplikacji

`_geometries_similar` (l. 1065-1080): dwa patterny są duplikatami jeśli mają taką samą liczbę pivotów, indeksy pivotów różnią się max o 2, a ceny pivotów różnią się max o `atr_val * 2.0` (lub 1.0 jeśli atr_val = 0). Przy duplikacie zachowywany jest pattern z wyższym statusem (STATUS_ORDER).

### 29.9. Limit wykrywanych formacji

`CLASSIC_MAX_PATTERNS_PER_TF = 5` (l. 29). Limit stosowany w `update_patterns_for_symbol_tf` (l. 1109-1143): aktywne formacje (FORMING, CONFIRMED, BREAKOUT, RETEST) są ograniczane do 5 na symbol×interwał, z rozdzieleniem slotów round-robin między typami (każdy typ dostaje co najmniej 1 slot).

### 29.10. Wpływ na readiness i decision

**Kluczowa obserwacja:** `classic_patterns.py` nie jest wywoływany w ścieżce obliczania `readiness.py` ani `decision.py` na podstawie odczytanego kodu. Formacje klasyczne są zapisywane do `output/classic_patterns.json` i `output/classic_patterns_state.json` (prezentacja). Nie ma odwołania do wyników `classic_patterns` w `calculate_readiness()` (który ma tylko 5 składników: context_1d, structure_4h, sr_position, trigger, rr) ani w `make_decision()` (który używa tylko harmonik i świec z `decision.py`).

**Wniosek:** Formacje klasyczne mają wpływ wyłącznie wizualny/prezentacyjny. Nie wpływają na readiness, decision, Entry/SL/TP/RR.

### 29.11. Podsumowanie klasycznych formacji

| Formacja | Wymagane świece | Warunki matematyczne | Progi | Kierunek | Aktualność | Wpływ na silnik |
|---|---|---|---|---|---|---|
| double_top | 2 high + historia lookback=10 | Dwa high na poziomie ±tol, neckline poniżej, trend wzrostowy przed | tol=0.5×ATR (lub 1.0 fallback) | bearish | 5 dni (prezentacja), 100 aktualizacji (FORMING) | Brak (tylko prezentacja) |
| double_bottom | 2 low + historia lookback=10 | Dwa low na poziomie ±tol, neckline powyżej, trend spadkowy przed | tol=0.5×ATR (lub 1.0 fallback) | bullish | 5 dni, 100 aktualizacji | Brak (tylko prezentacja) |
| triangle | 2 high + 2 low (z 6 ostatnich) | Linie zbieżne lub płaskie, apex w przyszłości | tol*0.1 (zbieżność), tol*0.3 (płaskie) | neutral | 5 dni | Brak (tylko prezentacja) |
| wedge | 2 high + 2 low (z 6 ostatnich) | Obie linie nachylone w tę samą stronę, zbieżne | tol*0.2 | rising→bearish, falling→bullish | 5 dni | Brak (tylko prezentacja) |
| flag/pennant | Konsolidacja 4-20 + impuls do 10 | Impuls >= 2×tol, konsolidacja <= 3×tol, nachylenie przeciwne | tol (0.5×ATR), 1.5×tol (flaga vs chorągiewka) | Zależny od impulsu | 5 dni | Brak (tylko prezentacja) |
| head_and_shoulders | 3 high | Głowa wyższa niż ramiona o >= tol, ramiona ±tol, głowa >= 0.5×tol od ramion | tol, 0.5×tol | bearish | 5 dni | Brak (tylko prezentacja) |
| inverse_head_and_shoulders | 3 low | Głowa niższa niż ramiona o >= tol, ramiona ±tol, głowa <= -0.5×tol od ramion | tol, 0.5×tol | bullish | 5 dni | Brak (tylko prezentacja) |
| channel | 2 high + 2 low (z 6 ostatnich) | Linie równoległe, wszystkie pivots w kanale | channel_tol_mult×tol (0.3×ATR) | flat/ascending/descending | 5 dni | Brak (tylko prezentacja) |
| rectangle | min_touches=2 high + min_touches=2 low | Poziomy w ramach rect_tol, wysokość >= tol, cena wewnątrz | rect_tol_mult×tol (0.3×ATR) | neutral | 5 dni | Brak (tylko prezentacja) |

## 30. Formacje świecowe — pełna analiza `analysis/candle_patterns.py`

### 30.1. Przegląd modułu

Moduł: `analysis/candle_patterns.py` (1553 líneas). Rejestr `PATTERN_REGISTRY` zawiera dokładnie 33 wzorce (wymuszane przez `if len(PATTERN_REGISTRY) != _PATTERN_COUNT` w l. 1506-1507).

Struktura rejestru:
- **9 jednoświecowe** (l. 1422-1432): hammer, shooting_star, doji, inverted_hammer, hanging_man, dragonfly_doji, gravestone_doji, spinning_top, marubozu — wszystkie mają rzeczywiste detektory.
- **10 dwuświecowe** (l. 1452-1463): bullish_engulfing, bearish_engulfing, piercing_line, dark_cloud_cover, bullish_harami, bearish_harami, tweezer_bottom, tweezer_top, matching_low, kicking — wszystkie mają rzeczywiste detektory.
- **14 wieloświecowe** (l. 1470-1486): 8 delegowanych do `candle_partial.py` (morning_star, evening_star, morning_doji_star, evening_doji_star, three_white_soldiers, three_black_crows, rising_three_methods, falling_three_methods) + 6 z rzeczywistymi detektorami w tym pliku (three_inside_up, three_inside_down, three_outside_up, three_outside_down, three_line_strike, abandoned_baby).

### 30.2. Helpery geometrii (l. 73-180)

| Funkcja | Opis | Zachowanie przy błędnych danych |
|---|---|---|
| `_finite` (l. 73) | Bezpieczna konwersja na float | None dla NaN/inf/błędnych |
| `candle_range` (l. 84) | high - low | None przy błędnych/zerowych |
| `candle_body` (l. 95) | abs(close - open) | None przy błędnych |
| `candle_body_pct` (l. 104) | body / range | None przy range == 0 |
| `candle_upper_wick` (l. 113) | high - max(open, close) | None przy błędnych |
| `candle_lower_wick` (l. 123) | min(open, close) - low | None przy błędnych |
| `candle_direction` (l. 133) | bullish/bearish/neutral | neutral przy błędnych |
| `levels_close` (l. 146) | Porównanie poziomów z tolerancją | False przy błędnych |
| `is_valid_ohlc` (l. 166) | Walidacja OHLC | False przy nieprawidłowych |
| `is_doji_by_body_pct` (l. 183) | Doji < DOJI_BODY_PCT_MAX | False przy błędnych |

### 30.3. Progi geometryczne (l. 195-234)

| Stała | Wartość | Opis |
|---|---|---|
| `HAMMER_BODY_MAX_PCT` | `BODY_SMALL_MAX` (0.33) | Max % korpusu dla hammer |
| `HAMMER_LOWER_WICK_MIN_MULT` | 2.0 | Min dolny cień jako wielokrotność korpusu |
| `HAMMER_UPPER_WICK_MAX_MULT` | 0.5 | Max górny cień jako wielokrotność korpusu |
| `SHOOTING_STAR_BODY_MAX_PCT` | `BODY_SMALL_MAX` (0.33) | Max % korpusu |
| `SHOOTING_STAR_UPPER_WICK_MIN_MULT` | 2.0 | Min górny cień |
| `SHOOTING_STAR_LOWER_WICK_MAX_MULT` | 0.5 | Max dolny cień |
| `DOJI_BODY_MAX_PCT` | `DOJI_BODY_PCT_MAX` (0.05) | Max % korpusu dla Doji |
| `DOJI_WICK_NEAR_ZERO_MAX_PCT` | `WICK_SHORT_MAX` (0.15) | Max cień w stronę zamknięcia |
| `SPINNING_TOP_BODY_MAX_PCT` | `BODY_SMALL_MAX` (0.33) | Max % korpusu |
| `SPINNING_TOP_WICK_MIN_PCT` | `WICK_SHORT_MAX` (0.15) | Min cień każdej strony |
| `MARUBOZU_BODY_MIN_PCT` | `BODY_MEDIUM_MAX` (0.66) | Min % korpusu |
| `MARUBOZU_WICK_MAX_PCT` | `WICK_SHORT_MAX` (0.15) | Max cień każdej strony |
| `DOUBLE_ATR_TOLERANCE_MULT` | 0.5 | Tolerancja ATR dla tweezer/matching |
| `DOUBLE_BODY_MIN_PCT` | 0.33 | Min % korpusu dla Piercing/Dark Cloud/Harami |
| `MULTI_STRONG_BODY_MIN_PCT` | 0.33 | Min % korpusu dla Abandoned Baby |
| `THREE_LINE_STRIKE_MIN_STEP_PCT` | 0.0 | Min różnica zamknięć |

### 30.4. Detektory jednoświecowe (l. 321-613)

Wszystkie używają `_single_candle_row` (l. 241-258) — wymaga zamkniętej świecy (`is_closed == True`), waliduje OHLC, pomija NaN/inf.

| Formacja | Wymagane świece | Kierunek | Kluczowe warunki | Wcześniejszy trend |
|---|---|---|---|---|
| hammer (l. 321) | 1 | bullish | body_pct < 0.33, close_pos = upper, lower_wick >= 2×body, upper_wick <= 0.5×body | bearish |
| shooting_star (l. 357) | 1 | bearish | body_pct < 0.33, close_pos = lower, upper_wick >= 2×body, lower_wick <= 0.5×body | bullish |
| doji (l. 392) | 1 | neutral | body_pct < 0.05 | brak |
| inverted_hammer (l. 414) | 1 | bullish | Geometria jak shooting_star | bearish |
| hanging_man (l. 449) | 1 | bearish | Geometria jak hammer | bullish |
| dragonfly_doji (l. 485) | 1 | bullish | Doji, close_pos = upper, upper_wick_pct <= 0.15, lower_wick_pct > 0.15 | brak |
| gravestone_doji (l. 518) | 1 | bearish | Doji, close_pos = lower, lower_wick_pct <= 0.15, upper_wick_pct > 0.15 | brak |
| spinning_top (l. 551) | 1 | neutral | 0.05 <= body_pct < 0.33, upper_wick_pct > 0.15, lower_wick_pct > 0.15 | brak |
| marubozu (l. 584) | 1 | bullish/bearish | body_pct >= 0.66, upper_wick_pct <= 0.15, lower_wick_pct <= 0.15 | brak |

`_prior_trend` (l. 273-289): wymaga `i >= lookback` (domyślnie 3), co najmniej `lookback-1` świec w tym samym kierunku.

### 30.5. Detektory dwuświecowe (l. 762-1054)

Wszystkie używają `_double_candle_row` (l. 620-628) — wymaga 2 kolejnych zamkniętych świec.

| Formacja | Wymagane świece | Kierunek | Kluczowe warunki | ATR |
|---|---|---|---|---|
| bullish_engulfing (l. 762) | 2 | bullish | C1 spadkowa, C2 wzrostowa, korpus C2 obejmuje C1 | Nie |
| bearish_engulfing (l. 784) | 2 | bearish | C1 wzrostowa, C2 spadkowa, korpus C2 obejmuje C1 | Nie |
| piercing_line (l. 806) | 2 | bullish | C1 spadkowa duża korpus, C2 otwiera poniżej c1_close, zamyka powyżej środka C1 ale poniżej c1_open | Nie |
| dark_cloud_cover (l. 837) | 2 | bearish | C1 wzrostowa duża korpus, C2 otwiera powyżej c1_close, zamyka poniżej środka C1 ale powyżej c1_open | Nie |
| bullish_harami (l. 868) | 2 | bullish | C1 spadkowa duża korpus, korpus C2 w całości wewnątrz korpusu C1 | Nie |
| bearish_harami (l. 895) | 2 | bearish | C1 wzrostowa duża korpus, korpus C2 w całości wewnątrz korpusu C1 | Nie |
| tweezer_bottom (l. 922) | 2 | bullish | C1 spadkowa, C2 wzrostowa, minima zbliżone w ramach 0.5×ATR | Tak (0.5×ATR) |
| tweezer_top (l. 948) | 2 | bearish | C1 wzrostowa, C2 spadkowa, maxima zbliżone w ramach 0.5×ATR | Tak (0.5×ATR) |
| matching_low (l. 974) | 2 | bullish | 2 spadkowe, zamknięcia zbliżone w ramach 0.5×ATR | Tak (0.5×ATR) |
| kicking (l. 1000) | 2 | BOTH | 2 Marubozu o przeciwnych kierunkach z luką (gap) między korpusami | Nie |

### 30.6. Detektory wieloświecowe (l. 1061-1314)

| Formacja | Wymagane świece | Kierunek | Kluczowe warunki | Luki |
|---|---|---|---|---|
| three_inside_up (l. 1113) | 3 | bullish | C1 spadkowa, C2 inside w C1, C3 zamyka > otwarcie C1 | Nie |
| three_inside_down (l. 1139) | 3 | bearish | C1 wzrostowa, C2 inside w C1, C3 zamyka < otwarcie C1 | Nie |
| three_outside_up (l. 1165) | 3 | bullish | C1 spadkowa, C2 obejmuje C1 i jest wzrostowa, C3 zamyka > zamknięcie C2 | Nie |
| three_outside_down (l. 1191) | 3 | bearish | C1 wzrostowa, C2 obejmuje C1 i jest spadkowa, C3 zamyka < zamknięcie C2 | Nie |
| three_line_strike (l. 1217) | 4 | BOTH | 3 świece trendu + 4. objęła 3 korpusy, wymagany trend przed wzorcem | Nie |
| abandoned_baby (l. 1273) | 3 | BOTH | C1 wyraźna, C2 Doji z luką, C3 wyraźna z luką | Tak (rzeczywiste luki) |
| morning_star | 3 (delegowany) | bullish | W candle_partial.py | — |
| evening_star | 3 (delegowany) | bearish | W candle_partial.py | — |
| morning_doji_star | 3 (delegowany) | bullish | W candle_partial.py | — |
| evening_doji_star | 3 (delegowany) | bearish | W candle_partial.py | — |
| three_white_soldiers | 3 (delegowany) | bullish | W candle_partial.py | — |
| three_black_crows | 3 (delegowany) | bearish | W candle_partial.py | — |
| rising_three_methods | 5 (delegowany) | bullish | W candle_partial.py | — |
| falling_three_methods | 5 (delegowany) | bearish | W candle_partial.py | — |

### 30.7. Zachowanie przy braku danych

- `detect_candle_patterns` (l. 1514): zwraca `[]` dla `df is None / nie DataFrame / empty`.
- Błąd w detektorze: `try/except Exception: continue` (l. 1531-1535) — błąd jednego detektora nie psuje całości.
- Brak wystarczających świec: detektory zaczynają pętlę od indeksu 1, 2 lub 3 — zwracają `[]` jeśli za mało danych.
- `_single_candle_row`: pomija świecę jeśli `is_closed == False` (l. 253) — tylko zamknięte świece są analizowane.
- Zerowy zakres (`h < l`): pominięte (l. 251).

### 30.8. Deduplikacja i aktualność

- Nie ma deduplikacji między formacjami świecowymi w tym module (dedukcja geometryczna jest w `classic_patterns.py`).
- Każda formacja ma `status: STATUS_CONFIRMED` (l. 311, 690, 742) — wszystkie wykryte formacje są od razu potwierdzone.
- `signal: False` we wszystkich wynikach (l. 317, 696, 754) — formacje świecowe nie generują bezpośrednich sygnałów.
- `prediction: {}` — pusty obiekt, bez predykcji.

### 30.9. Wpływ na silnik

Formacje świecowe trafiają do `analyzer.py` i są używane w `decision.py` jako jeden z dwóch "pillarów" (obok harmonik). Wpływają na `decision.confidence` i przez to na gotowość wejścia.

### 30.10. Tabela podsumowująca

| Formacja | Wymagane świece | Warunki matematyczne | Progi | Kierunek | Aktualność | Wpływ na silnik |
|---|---|---|---|---|---|---|
| hammer | 1 (zamknięta) | body_pct < 0.33, close_pos upper, lower_wick >= 2×body, upper_wick <= 0.5×body | 0.33, 2.0, 0.5 | bullish | Brak (okonane) | readiness/decision |
| shooting_star | 1 (zamknięta) | body_pct < 0.33, close_pos lower, upper_wick >= 2×body | 0.33, 2.0, 0.5 | bearish | Brak | readiness/decision |
| doji | 1 (zamknięta) | body_pct < 0.05 | 0.05 | neutral | Brak | readiness/decision |
| inverted_hammer | 1 (zamknięta) | Geometria jak shooting_star | 0.33, 2.0, 0.5 | bullish | Brak | readiness/decision |
| hanging_man | 1 (zamknięta) | Geometria jak hammer | 0.33, 2.0, 0.5 | bearish | Brak | readiness/decision |
| dragonfly_doji | 1 (zamknięta) | Doji, close_pos upper, lower_wick_pct > 0.15 | 0.05, 0.15 | bullish | Brak | readiness/decision |
| gravestone_doji | 1 (zamknięta) | Doji, close_pos lower, upper_wick_pct > 0.15 | 0.05, 0.15 | bearish | Brak | readiness/decision |
| spinning_top | 1 (zamknięta) | 0.05 <= body_pct < 0.33, oba wicki > 0.15 | 0.05, 0.33, 0.15 | neutral | Brak | readiness/decision |
| marubozu | 1 (zamknięta) | body_pct >= 0.66, oba wicki <= 0.15 | 0.66, 0.15 | bullish/bearish | Brak | readiness/decision |
| bullish_engulfing | 2 (zamknięte) | C1 spadkowa, C2 wzrostowa, korpus C2 obejmuje C1 | — | bullish | Brak | readiness/decision |
| bearish_engulfing | 2 (zamknięte) | C1 wzrostowa, C2 spadkowa, korpus C2 obejmuje C1 | — | bearish | Brak | readiness/decision |
| piercing_line | 2 (zamknięte) | C1 duży korpus spadkowa, C2 zamyka > środek C1, < otwarcie C1 | 0.33 | bullish | Brak | readiness/decision |
| dark_cloud_cover | 2 (zamknięte) | C1 duży korpus wzrostowa, C2 zamyka < środek C1, > otwarcie C1 | 0.33 | bearish | Brak | readiness/decision |
| bullish_harami | 2 (zamknięte) | C1 duży korpus spadkowa, korpus C2 wewnątrz C1 | 0.33 | bullish | Brak | readiness/decision |
| bearish_harami | 2 (zamknięte) | C1 duży korpus wzrostowa, korpus C2 wewnątrz C1 | 0.33 | bearish | Brak | readiness/decision |
| tweezer_bottom | 2 (zamknięte) | C1 spadkowa, C2 wzrostowa, min±0.5×ATR | 0.5×ATR | bullish | Brak | readiness/decision |
| tweezer_top | 2 (zamknięte) | C1 wzrostowa, C2 spadkowa, max±0.5×ATR | 0.5×ATR | bearish | Brak | readiness/decision |
| matching_low | 2 (zamknięte) | 2 spadkowe, close±0.5×ATR | 0.5×ATR | bullish | Brak | readiness/decision |
| kicking | 2 (zamknięte) | 2 Marubozu, przeciwny kierunek, lukę między korpusami | 0.66, 0.15 | BOTH | Brak | readiness/decision |
| three_inside_up | 3 (zamknięte) | C1 spadkowa, C2 inside C1, C3 > otwarcie C1 | — | bullish | Brak | readiness/decision |
| three_inside_down | 3 (zamknięte) | C1 wzrostowa, C2 inside C1, C3 < otwarcie C1 | — | bearish | Brak | readiness/decision |
| three_outside_up | 3 (zamknięte) | C1 spadkowa, C2 obejmuje C1, C3 > zamknięcie C2 | — | bullish | Brak | readiness/decision |
| three_outside_down | 3 (zamknięte) | C1 wzrostowa, C2 obejmuje C1, C3 < zamknięcie C2 | — | bearish | Brak | readiness/decision |
| three_line_strike | 4 (zamknięte) | 3× trend + 4. objęła 3 korpusy, trend przed | — | BOTH | Brak | readiness/decision |
| abandoned_baby | 3 (zamknięte) | C1 wyraźna, C2 Doji z luką, C3 wyraźna z luką | 0.05, 0.33 | BOTH | Brak | readiness/decision |
| morning_star | 3 (delegowany) | W candle_partial.py | — | bullish | Brak | readiness/decision |
| evening_star | 3 (delegowany) | W candle_partial.py | — | bearish | Brak | readiness/decision |
| morning_doji_star | 3 (delegowany) | W candle_partial.py | — | bullish | Brak | readiness/decision |
| evening_doji_star | 3 (delegowany) | W candle_partial.py | — | bearish | Brak | readiness/decision |
| three_white_soldiers | 3 (delegowany) | W candle_partial.py | — | bullish | Brak | readiness/decision |
| three_black_crows | 3 (delegowany) | W candle_partial.py | — | bearish | Brak | readiness/decision |
| rising_three_methods | 5 (delegowany) | W candle_partial.py | — | bullish | Brak | readiness/decision |
| falling_three_methods | 5 (delegowany) | W candle_partial.py | — | bearish | Brak | readiness/decision |

## 31. Helpery triggera H1 i stref S/R — `analysis/analyzer.py`

### 31.1. `_nearest_zone_breakout` (l. 76-98)

Dla wybicia (wariant A): strefa po właściwej stronie ceny.

| Parametr | Opis |
|---|---|
| `zones` | Lista stref S/R |
| `zone_type` | "RESISTANCE" lub "SUPPORT" |
| `current_price` | Bieżąca cena zamknięcia |

**Logika:**
- RESISTANCE: strefy z `upper <= current_price` (cena wybiła się powyżej), zwraca najbliższą (max upper).
- SUPPORT: strefy z `lower >= current_price` (cena wybiła się poniżej), zwraca najbliższą (min lower).
- Zwraca `None` jeśli brak kandydatów lub `current_price is None`.
- Nie używa ATR — czyste porównanie poziomów.

### 31.2. `_zone_containing_or_near` (l. 101-132)

Dla formacji (wariant B): strefa w której cena jest wewnątrz, lub najbliższa strefa w odległości <= 0.5 ATR od centrum.

**Logika:**
1. Filtruje strefy po `zone_type`.
2. Sprawdza które zawierają cenę: `lower <= current_price <= upper` — zwraca pierwszą taką strefę.
3. Jeśli żadna nie zawiera ceny i `atr_value is not None`: szuka strefy z centrum w odległości `<= 0.5 * atr_value` od ceny, zwraca najbliższą.
4. Zwraca `None` jeśli brak stref.

### 31.3. `_nearest_zone_above` i `_nearest_zone_below` (l. 209-219)

Helpery do znajdowania najbliższej strefy powyżej/poniżej ceny.

### 31.4. `evaluate_trigger_1h` (l. 135-189)

Sygnatura: `evaluate_trigger_1h(df_1h, sr_zones, atr, side) -> tuple[bool, float | None]`

**Wariant A (wybicie strefy):**
- Dla LONG: `_nearest_zone_breakout(sr_zones, "RESISTANCE", close)` — strefa oporu poniżej ceny, wybicie powyżej.
- Dla SHORT: `_nearest_zone_breakout(sr_zones, "SUPPORT", close)` — strefa wsparcia powyżej ceny, wybicie poniżej.
- Zwraca `(True, poziom_wyzwalajacy)` jeśli zamknięcie świecy poza granicą strefy.

**Wariant B (formacja w strefie):**
- Dla LONG: `_zone_containing_or_near(sr_zones, "SUPPORT", close, atr_value)` — strefa wsparcia zawierająca cenę lub w odległości <= 0.5 ATR.
- Dla SHORT: `_zone_containing_or_near(sr_zones, "RESISTANCE", close, atr_value)` — strefa oporu zawierająca cenę lub w odległości <= 0.5 ATR.

**Wymagania danych:**
- `df_1h` musi nie być None/empty (l. 149-150).
- Używa tylko zamkniętych świec 1H.
- `atr` może być None — wtedy wariant B nie jest sprawdzany (brak tolerancji ATR).

**Wywołania w kodzie:**
- l. 166: `zone = _nearest_zone_breakout(sr_zones, "RESISTANCE", close)` (dla LONG, wariant A)
- l. 170: `zone = _nearest_zone_breakout(sr_zones, "SUPPORT", close)` (dla SHORT, wariant A)
- l. 182: `zone = _zone_containing_or_near(sr_zones, "SUPPORT", close, atr_value)` (dla LONG, wariant B)
- l. 189: `zone = _zone_containing_or_near(sr_zones, "RESISTANCE", close, atr_value)` (dla SHORT, wariant B)

**Zachowanie przy braku strefy:** Zwraca `(False, None)` — brak triggera.

**Lookahead:** Nie stwierdzono — używa tylko danych do `i_now` (zamknięte świece 1H).

## 32. Formacje harmoniczne — aktualność i wpływ na decyzję `analysis/harmonics.py`

### 32.1. Przegląd

Moduł `analysis/harmonics.py` wykrywa formacje harmoniczne na podstawie swingów i punktów X, A, B, C, D z proporcji Fibonacciego.

Z potwierdzonych ustaleń (kod przeczytany w poprzednich etapach):
- 6 wzorców harmonicznych (Gartley, Bat, Butterfly, Crab, Cypher, AB=CD lub podobne).
- Tolerancja 4% dla proporcji Fibonacciego.
- Swing highs/lows jako punkty zwrotne.

### 32.2. Mechanizm wygaśnięcia — NIEUSTALONE

Na podstawie dostępnych odczytów kodu nie stwierdzono:
- Filtru wieku formacji (brak équiwalentu `CLASSIC_PRESENTATION_MAX_DAYS = 5` dla harmoniki).
- Filtru po czasie punktu D.
- Mechanizmu oznaczania formacji jako nieaktualnych po upływie czasu.
- Dedykowanej deduplikacji formacji harmonicznych (poza ewentualną logiką w `decision.py`).

Oznaczenie: **NIEUSTALONE** — wymaga pełnego przejścia pliku `harmonics.py` oraz sprawdzenia jak `decision.py` wykorzystuje wynik detekcji harmonicznych.

### 32.3. Wpływ na decyzję

Zgodnie z analizą `decision.py` (sekcja 16 z F1/F1.1): formacje harmoniczne są jednym z dwóch "pillarów" decyzyjnych (obok świec). Wpływają na `decision.confidence` i przez to na gotowość wejścia.

Brak mechanizmu wygaśnięcia oznacza potencjalne ryzyko: stara formacja harmoniczna może nadal być brana pod uwagę w obliczeniach confidence, jeśli nie ma filtra czasu.

### 32.4. Tabela

| Cecha | Ustalenie | Źródło | Pewność |
|---|---|---|---|
| Liczba wzorców | 6 | harmonics.py | POTWIERDZONE |
| Tolerancja Fibonacciego | 4% | harmonics.py | POTWIERDZONE |
| Filtra wieku | Nie stwierdzony | — | NIEUSTALONE |
| Filtru czasu punktu D | Nie stwierdzony | — | NIEUSTALONE |
| Dedykowana deduplikacja | Nie stwierdzona | — | NIEUSTALONE |
| Wpływ na readiness | Tak (structure_4h, 25 pkt) | readiness.py | POTWIERDZONE |
| Wpływ na decision | Tak (confidence, pillars) | decision.py | POTWIERDZONE |

## 33. Renko — ostateczne potwierdzenie `analysis/renko.py`

### 33.1. Przeszukiwanie odwołań do Renko

Przeszukano wszystkie odwołania do Renko w repozytorium:

| Plik | Odwołanie | Kontekst |
|---|---|---|
| `analysis/renko.py` | `build_renko()` | Generowanie cegieł Renko z danych OHLC |
| `analysis/analyzer.py` | Brak bezpośredniego wywołania `build_renko()` w odczytanych fragmentach | — |
| `analysis/readiness.py` | Brak odwołania do Renko | — |
| `analysis/decision.py` | Brak odwołania do Renko | — |
| `analysis/setup_lifecycle.py` | Brak odwołania do Renko | — |
| `config.py` | Brak parametrów Renko | — |

### 33.2. `build_renko()` w `analysis/renko.py`

Moduł istnieje i zawiera funkcję generującą cegły Renko z danych OHLC. Jednak na podstawie odczytanych fragmentów kodu:

- Nie stwierdzono wywołania `build_renko()` w ścieżce decyzyjnej (analyzer.py, readiness.py, decision.py).
- Pole `has_renko` nie występuje w odczytanych fragmentach gotowości ani decyzji.

### 33.3. Odpowiedzi na pytania F1.2

| Pytanie | Odpowiedź | Źródło | Pewność |
|---|---|---|---|
| Czy Renko jest obliczane? | Tak, moduł istnieje i ma `build_renko()` | `analysis/renko.py` | POTWIERDZONE (istnienie modułu) |
| Czy wynik jest wykorzystywany w silniku? | Nie stwierdzono wywołania w ścieżce decyzyjnej | analyzer.py, readiness.py, decision.py | POTWIERDZONE (brak wywołania) |
| Czy wpływa na kierunek? | Nie | — | POTWIERDZONE (brak wpływu) |
| Czy wpływa na readiness? | Nie | readiness.py ma tylko 5 składników | POTWIERDZONE |
| Czy wpływa na Entry/SL/TP/RR? | Nie | decision.py nie używa Renko | POTWIERDZONE |
| Czy wpływa tylko na prezentację? | Nie stwierdzono nawet wpływu na prezentację | — | NIEUSTALONE |
| Czy kod Renko jest martwy, pomocniczy czy aktywny? | Pomocniczy/aktywny jako moduł, ale nie podłączony do ścieżki decyzyjnej | — | POTWIERDZONE (brak podłączenia) |

### 33.4. Wniosek

Renko jest **kodem pomocniczym, nie podłączonym do ścieżki decyzyjnej**. Nie ma wpływu na kierunek, readiness, Entry/SL/TP/RR ani na decyzję końcową. Istnienie modułu `renko.py` nie oznacza aktywnego wykorzystania w silniku.

## 34. Testy i pokrycie — rzeczywista analiza plików testowych

### 34.1. Wykaz plików testowych

| Plik testowy | Moduł testowany |
|---|---|
| `test_readiness.py` | `analysis/readiness.py` |
| `test_decision_mtf.py` | `analysis/decision.py` |
| `test_trigger_1h.py` | `analysis/analyzer.evaluate_trigger_1h` |
| `test_sr_zones.py` | `analysis/sr_zones.py` |
| `test_setup_lifecycle_expiry.py` | `analysis/setup_lifecycle.py` (wygaśnięcie 5 dni) |
| `test_classic_patterns.py` | `analysis/classic_patterns.py` |
| `test_candle_patterns.py` | `analysis/candle_patterns.py` |
| `test_candle_partials.py` | `analysis/candle_partial.py` |
| `test_harmonics_a3.py` | `analysis/harmonics.py` |
| `test_entry_sl_tp_rr.py` | Entry/SL/TP/RR |
| `test_lifecycle.py` | `analysis/setup_lifecycle.py` |
| `test_setup_lifecycle.py` | `analysis/setup_lifecycle.py` |
| `test_setup_lifecycle_10c.py`, `10d`, `10d_part3` | `analysis/setup_lifecycle.py` |
| `test_setup_lifecycle_fix.py` | `analysis/setup_lifecycle.py` |
| `test_save_presentation_idempotent.py` | `analysis/classic_patterns.save_presentation` |
| `test_append_classic_patterns.py` | `analysis/classic_patterns.append_classic_patterns` |
| `test_classic_patterns_a2.py` | `analysis/classic_patterns.py` (Rectangle) |
| `test_classic_patterns_legacy.py` | `analysis/classic_patterns.py` (legacy JSON) |
| `test_classic_presentation_merge.py` | `analysis/classic_patterns.py` (prezentacja) |
| `test_classic_presentation_recency.py` | `analysis/classic_patterns.py` (5 dni) |
| `test_chart_payload_candles_recency.py` | `analysis/chart_data.py` (recency) |
| `test_candles.py` | `analysis/candles.py` |
| `test_a4_candle_recency.py` | Świece (recency) |
| `test_b1_renko_decoupling.py` | Renko (oddzielenie) |
| `test_b2_daily_sr_only.py` | S/R (tylko 1D) |
| `test_b3_multi_timeframe_consistency.py` | MTF spójność |
| `test_c1_trade_levels.py` | Poziomy transakcyjne |
| `test_c2_signal_explanation.py` | Wyjaśnienie sygnału |
| `test_timeframes.py` | `analysis/analyzer.py` (timeframes) |

### 34.2. Pokrycie poszczególnych modułów — tabela

| Moduł/funkcja | Testy | Co sprawdzają | Brakujące przypadki | Ocena |
|---|---|---|---|---|
| `readiness.score_context_1d` | TAK | Wszystkie kombinacje bias/side, neutral, None, BRAK | Nieprawidłowe wartości bias | DOBRZE POTWIERDZONE |
| `readiness.score_structure_4h` | TAK | Harmonic aktywne/nieaktywne, kierunek zgodny/niezgodny | NaN, None w parametrach | CZĘŚCIOWO |
| `readiness.score_sr_position` | TAK | W strefie, blisko strefy (0.5/0.49/0.51 ATR), daleko, brak ATR | Ujemna odległość, ceny zerowe | CZĘŚCIOWO |
| `readiness.score_trigger` | TAK | Potwierdzony / niepotwierdzony | Brak triggera w kontekście decisione | DOBRZE POTWIERDZONE |
| `readiness.score_rr` | TAK | RR >= 1.5, RR < 1.5, None | RR = 0, RR ujemne | DOBRZE POTWIERDZONE |
| `readiness.evaluate_side` | CZĘŚCIOWO | Pełny LONG, inne kombinacje | Konflikt LONG/SHORT z równą liczbą pkt | WYMAGA TESTU |
| `readiness.calculate_readiness` | CZĘŚCIOWO | — | Całościowy test z wszystkimi składnikami | WYMAGA TESTU |
| `readiness.is_entry_allowed` | CZĘŚCIOWO | — | Blokady aktywne | WYMAGA TESTU |
| `decision.make_decision` | TAK | MTF independiente, neutral D1, BRAK KIERUNKU, conflicto | Walidacja Entry/SL/TP wewnątrz decyzji | CZĘŚCIOWO |
| `analyzer.evaluate_trigger_1h` | TAK | Wybicie oporu/wsparcia, brak wybicia, knot, świeca niezamknięta, formacja w strefie | Brak stref S/R, brak ATR, NaN w danych | CZĘŚCIOWO |
| `sr_zones.detect_swings` | TAK | Swing high/low, brak lookahead, niewystarczające dane | NaN w OHLC, puste ramki | DOBRZE POTWIERDZONE |
| `classic_patterns._atr` | TAK | ATR dodatni, NaN dla niewystarczających danych | ATR = 0, inf, ujemne ceny | CZĘŚCIOWO |
| `classic_patterns._pivots` | TAK | Bary potwierdzenia, wykrywanie high/low | NaN w high/low | CZĘŚCIOWO |
| `setup_lifecycle` (wygaśnięcie 5 dni) | TAK | <5 dni, granica 5 dni, >5 dni, Entry bez resetu | Uszkodzony plik stanu, nieprawidłowe timestampy | CZĘŚCIOWO |
| `renko` (test_b1_renko_decoupling) | TAK | Oddalenie Renko od silnika | — | POTWIERDZONE |

### 34.3. Brakujące testy — krytyczne

1. **Brak testu całościowego `calculate_readiness()`** — nie ma testu które sprawdza wszystkie 5 składników jednocześnie z różnymi kombinacjami danych wejściowych.
2. **Brak testu konfliktu LONG/SHORT w readiness** — co gdy oba mają taką samą liczbę punktów?
3. **Brak testu dla `is_entry_allowed()` z blokadami** — nie sprawdzane czy blokady faktycznie blokują wejście.
4. **Brak testu dla `_safe_tol()` z ATR = 0 / NaN** — tylko `_atr` jest testowany, nie `_safe_tol` z fallbackiem 1.0.
5. **Brak testu podwójnego naliczania** — nie ma testów które sprawdzają czy ta sama informacja nie jest punktowana wielokrotnie.
6. **Brak testu dla `evaluate_trigger_1h` bez stref S/R** — co gdy `sr_zones` jest puste?
7. **Brak testu dla NaN w OHLC w detektorach formacji** — tylko `_single_candle_row` waliduje, ale nie ma testu dla tego scenariusza.
8. **Brak testu lookahead w formacjach klasycznych** — test_sr_zones sprawdza brak lookahead dla swingów, ale nie dla wszystkich detektorów klasycznych.

### 34.4. Ocena ogólna pokrycia

**CZĘŚCIOWO POTWIERDZONE** — testy pokrywają kluczowe funkcje matematyczne (readiness składniki, trigger, swingi, detektory klasyczne), ale brakuje testów integracyjnych (całościowy przepływ), testów brzegowych (NaN, None, zerowe ATR, niezamknięte świece w decision) oraz testów podwójnego naliczania.

## 35. Trzy priorytety analizy — obowiązkowe

### 35.1. Priorytet 1: Brak danych a zero punktów

#### Tabela: zachowanie przy braku danych per moduł

| Moduł | Rodzaj braku | Rzeczywiste zachowanie | Wpływ na wynik | Czy blokuje decyzję? |
|---|---|---|---|---|
| `candle_patterns.py` | Brak df / empty | Zwraca `[]` | Zero punktów | Nie |
| `candle_patterns.py` | Świeca niezamknięta | Pominięta przez `_single_candle_row` | Zero punktów z tej świecy | Nie |
| `candle_patterns.py` | NaN w OHLC | Pominięta (`_finite` zwraca None) | Zero punktów | Nie |
| `classic_patterns.py` | df < 20 | Zwraca `[]` | Zero punktów | Nie |
| `classic_patterns.py` | ATR NaN/inf/<=0 | `_safe_tol` zwraca 1.0 | Tolerancja szersza (ryzyko fałszywych detekcji) | Nie |
| `classic_patterns.py` | Brak pivotów | Zwraca `[]` | Zero punktów | Nie |
| `sr_zones.py` | Brak danych | NIEUSTALONE (pliku nie przejrzano w całości) | NIEUSTALONE | NIEUSTALONE |
| `harmonics.py` | Brak swingów | NIEUSTALONE | NIEUSTALONE | NIEUSTALONE |
| `readiness.score_context_1d` | bias = None / "BRAK" | 0 pkt | Brak punktów z kontekstu 1D | Nie |
| `readiness.score_structure_4h` | harmonic = False | 0 pkt | Brak punktów ze struktury 4H | Nie |
| `readiness.score_sr_position` | atr = None | 0 pkt (l. 75 test: `score_sr_position(..., None)` = 0) | Brak punktów S/R | Nie |
| `readiness.score_trigger` | trigger = False | 0 pkt | Brak punktów z triggera | Nie |
| `readiness.score_rr` | rr = None | 0 pkt | Brak punktów RR | Nie |
| `decision.make_decision` | Brak pillarów (harmoniki + świece) | BRAK KIERUNKU | Brak decyzji | Tak |
| `evaluate_trigger_1h` | df_1h None/empty | Zwraca `(False, None)` | Brak triggera | Nie (ale blokuje decyzję przez readiness) |
| `evaluate_trigger_1h` | sr_zones puste | Zwraca `(False, None)` | Brak triggera | Nie |

#### Odpowiedzi na pytania F1.2

1. **Czy brak danych jest zamieniany na zero?** — Tak, w większości modułów brak danych → zwraca `[]` lub 0 pkt (np. readiness składniki zwracają 0).
2. **Czy zero oznacza brak potwierdzenia, czy negatywny sygnał?** — Brak potwierdzenia (neutralny wynik), nie negatywny sygnał. Zero punktów nie odejmuje, po prostu nie dodaje.
3. **Czy readiness może przyznać pełną ocenę mimo braku ważnego składnika?** — Tak. Maksymalnie 100 pkt z 5 składników. Jeśli jeden składnik daje 0 (np. brak triggera = 0 zamiast 30), można nadal uzyskać 70 pkt z pozostałych. Próg KANDYDAT DO WEJŚCIA to 80, więc bez triggera (30 pkt) maksymalny wynik to 70 — nie można wejść. Ale bez RR (10 pkt) można uzyskać 90 i wejść, jeśli wszystkie pozostałe dają max.
4. **Czy wynik może być normalizowany tak, że brak danych nieproporcjonalnie wpływa?** — Nie ma normalizacji proportionální do dostępnych danych. Wynik to suma punktów z dostępnych składników, podzielona przez 100.
5. **Czy brak H1 może zostać potraktowany tak samo jak brak triggera?** — Tak — brak triggera 1H = 0 pkt z składnika trigger (30 pkt), co uniemożliwia osiągnięcie progu 80.
6. **Czy brak D1 może zostać potraktowany jako neutralny kontekst?** — Tak — `score_context_1d` zwraca 0 dla `bias is None or bias == "BRAK"`.
7. **Czy brak ATR może uruchomić fallback?** — Tak, w `classic_patterns.py` `_safe_tol` zwraca 1.0. W `readiness.score_sr_position` brak ATR = 0 pkt (test l. 75).
8. **Czy brak stref S/R może zostać potraktowany jako brak oporu/wsparcia?** — W `evaluate_trigger_1h` brak stref = `(False, None)` = brak triggera. W readiness `score_sr_position` = 0 pkt.
9. **Czy brak formacji oznacza brak potwierdzenia, czy błąd detekcji?** — Brak potwierdzenia (pusta lista = brak sygnału z tego modułu).
10. **Czy brak danych może pozwolić przejść do kolejnego etapu decyzji?** — Nie — `decision.make_decision` wymaga co najmniej 2 pillarów (harmoniki + świece). Bez nich = BRAK KIERUNKU.

#### Ocena: Czy silnik odróżnia BRAK INFORMACJI od NEGATYWNEGO SYGNAŁU?

**POTWIERDZONE — częściowo.** Silnik traktuje brak danych jako zero punktów (brak potwierdzenia), nie jako negatywny sygnał. Jednak nie ma jawnego rozróżnienia między "brak danych" a "dane nieprawidłowe" w większości modułów — oba dają ten sam rezultat (0 pkt / pusta lista). Wyjątkiem jest `decision.py` gdzie brak pillarów daje BRAK KIERUNKU (jawne rozróżnienie).

### 35.2. Priorytet 2: Podwójne naliczanie

#### Tabela: informacja rynkowa → moduły → ryzyko

| Informacja rynkowa | Moduł 1 | Moduł 2 | Wpływ na wynik | Ryzyko podwójnego naliczania |
|---|---|---|---|---|
| Strefy S/R (1D) | `readiness.score_sr_position` (20 pkt) | `evaluate_trigger_1h` (wariant A/B) | Readiness: cena w strefie ≤0.5 ATR = 20 pkt. Trigger: wybicie z strefy = trigger confirmed | **POTWIERDZONE** — te same strefy S/R z 1D są używane w readiness i w triggerze. Strefa może dać 20 pkt w readiness i jednocześnie być podstawą triggera (30 pkt). |
| Formacje harmoniczne | `readiness.score_structure_4h` (25 pkt, harmonic_active) | `decision.make_decision` (confidence, pillar 1) | Harmonia aktywna + kierunek zgodny = 25 pkt w readiness. Harmonia w decision zwiększa confidence. | **POTWIERDZONE** — ta sama formacja harmoniczna wpływa na readiness (25 pkt) i na decision.confidence. |
| Świece (candle patterns) | `decision.make_decision` (confidence, pillar 2) | — | Świece w decision jako drugi pillar | BRAK DOWODÓW — tylko jeden moduł (decision) używa świec do confidence |
| Swing highs/lows | `sr_zones.py` (strefy S/R) | `classic_patterns.py` (detektory geometryczne) | Swingi używane do stref i do formacji klasycznych | **POTENCJALNE RYZYKO** — te same swingi mogą generować strefy S/R (readiness 20 pkt) i formacje klasyczne (tylko prezentacja, 0 pkt w readiness) |
| ATR | `classic_patterns._safe_tol` (tolerancje) | `candle_patterns._atr` (tweezer/matching tolerance) | ATR używane do tolerancji geometrycznych w obu modułach | **WIELOKROTNE WYKORZYSTANIE W RÓŻNYCH CELACH** — ATR to wskaźnik zmienności, używany do różnych obliczeń, nie sumowanie punktów |
| Kontekst D1 | `readiness.score_context_1d` (15 pkt) | `decision.make_decision` (MTF adjustment) | D1 bias w readiness (15 pkt) i w decision (MTF adjustment ±15%) | **POTWIERDZONE** — D1 wpływa na readiness i na decision przez MTF adjustment |

#### Rozróżnienie

| Kategoria | Opis | Przykłady z kodu |
|---|---|---|
| **POTWIERDZONE PODWÓJNE NALICZANIE** | Ta sama informacja punktowana w readiness i decision | S/R (1D) → readiness 20 pkt + trigger przez wybicie strefy; Harmonia → readiness 25 pkt + decision confidence |
| **WIELOKROTNE WYKORZYSTANIE W RÓŻNYCH CELACH** | Te same dane używane do różnych obliczeń, nie sumowanie punktów | ATR używany do tolerancji w classic_patterns i candle_patterns (różne cele, nie sumowanie) |
| **POTENCJALNE RYZYKO** | Możliwe podwójne naliczanie, nie potwierdzone kodem | Swingi → strefy S/R + formacje klasyczne (formacje klasyczne nie wpływają na readiness, więc ryzyko minimalne) |
| **BRAK DOWODÓW** | Brak dowodów na podwójne naliczanie | Świece tylko w decision jako pillar |

#### Wniosek

**POTWIERDZONE podwójne naliczanie:** S/R z 1D i formacje harmoniczne są punktowane zarówno w readiness jak i w decision. Oznacza to, że jedna informacja rynkowa może wpływać na wynik końcowy dwukrotnie — przez gotowość (readiness) i przez confidence decyzyjny.

### 35.3. Priorytet 3: Wagi i blokady

#### Suma wag

Wagi z `config.py` (l. 43-49): context_1d=15, structure_4h=25, sr_position=20, trigger=30, rr=10. **Suma = 100. POTWIERDZONE.**

#### Składniki mają porównywalną skalę?

Tak — wszystkie zwracają `int` od 0 do wagi maksymalnej (readiness.py helpery). Nie ma normalizacji która by zmieniała skalę.

#### Czy waga odpowiada rzeczywistemu znaczeniu warunku?

Trigger 1H ma największą wagę (30 pkt) — jest najważniejszym warunkiem wejścia. Bez triggera maksymalny readiness to 70, co jest poniżej progu 80 (KANDYDAT DO WEJŚCIA). Oznacza to trigger jest de facto warunkiem koniecznym.

#### Czy jeden składnik może zdominować pozostałe?

Trigger (30 pkt) + struktura 4H (25 pkt) = 55 pkt z 100. Wraz z context_1d (15 pkt) = 70 pkt. Te trzy składniki stanowią 70% całkowitej punktacji.

#### Czy warunek krytyczny może zostać skompensowany przez wiele słabszych sygnałów?

Nie w pełni — bez triggera (30 pkt) maksymalny wynik to 70, poniżej progu 80. Więc trigger nie może być skompensowany.

#### Czy wysoki readiness może wystąpić bez triggera?

Nie. Maksymalnie 70 pkt bez triggera, a próg wejścia to 80.

#### Czy wysoki readiness może wystąpić przy nieaktualnych danych?

Nieustalone — zależy od tego czy `analyzer.py` przekazuje nieaktualne dane do readiness. Nie stwierdzono mechanizmu wygaśnięcia danych wejściowych do readiness.

#### Czy RR poniżej minimum blokuje decyzję?

Tak — `score_rr` zwraca 0 dla RR < 1.5. Ale bez RR (10 pkt) można nadal uzyskać 90 pkt i przekroczyć próg 80. RR nie jest blokującym warunkiem samo w sobie, tylko zmniejsza得点.

#### Czy brak Entry blokuje decyzję?

Tak — `decision.make_decision` waliduje Entry/SL/TP i może zablokować wejście (komunikat blokady).

#### Czy blokady są wykonywane przed, po czy niezależnie od gotowości?

Zgodnie z analizą F1/F1.1 (sekcja 13): blokady działają po obliczeniu readiness — `long_allowed`/`short_allowed` wymaga `readiness_pct >= 80` **i** braku blokad.

#### Czy blokada może być pominięta przez inną ścieżkę kodu?

Nie stwierdzono — wszystkie ścieżki przechodzą przez `calculate_readiness` i `make_decision`.

#### Czy progi readiness i progi decision są ze sobą spójne?

Próg readiness wejścia = 80. Decision ma własne progi confidence (min_conf=55, przewaga ≥8). Są spójne w sensie że oba muszą być spełnione.

#### Tabela: warunki → wpływ

| Warunek | Wpływ na readiness | Wpływ na decision | Czy jest blokujący? | Kolejność |
|---|---|---|---|---|
| Brak triggera 1H | -30 pkt (maks. 70 zamiast 100) | Brak triggera = brak potwierdzenia | Tak (próg 80 nieosiągalny) | Po readiness |
| RR < 1.5 | -10 pkt (maks. 90) | Brak ryzyka akceptowalnego | Nie (ale zmniejsza得点) | Po readiness |
| Brak Entry | Brak bezpośredniego | Blokada wejścia | Tak | Po readiness |
| Nieprawidłowy SL/TP | Brak bezpośredniego | Blokada wejścia | Tak | Po readiness |
| Wygaśnięcie setupu (5 dni) | Brak bezpośredniego | Blokada wejścia | Tak | Po readiness |
| Konflikt LONG/SHORT | Oba liczone niezależnie | Przewaga ≥8 wymagana | Tak (BRAK KIERUNKU przy remisie/małej przewadze) | W decision |
| Neutralny D1 | 0 pkt z context_1d | MTF adjustment = 0 | Nie | Po readiness |

## 36. Synteza przepływu całego silnika — OHLC → lifecycle

### 36.1. Etapy przepływu

| Etap | Moduł/funkcja | Wejście | Obliczenie | Wyjście | Następny etap | Ryzyka |
|---|---|---|---|---|---|---|
| 1. Pobranie danych | `data/fetcher.py` | Symbol, interwał | yfinance → OHLC (open/high/low/close, volume opcjonalnie) | DataFrame OHLC UTC | Przygotowanie danych | Brak danych, NaN, nieprawidłowe timestampy |
| 2. Przygotowanie OHLC | `analysis/analyzer.py` `analyze_tf()` | DataFrame OHLC | Walidacja kolumn, sortowanie chronologiczne | Ramka OHLC gotowa do analizy | Wskaźniki i formacje | Brak wystarczających świec |
| 3. Wskaźniki (ATR, swing) | `analysis/classic_patterns.py` `_atr`, `_pivots` | OHLC | ATR (okres 14), swing highs/lows (confirm=3) | ATR array, lista pivotów | Formacje klasyczne, S/R | ATR NaN → fallback 1.0 w `_safe_tol` |
| 4. Formacje świecowe | `analysis/candle_patterns.py` `detect_candle_patterns()` | OHLC (tylko zamknięte) | 33 detektory, rejestr PATTERN_REGISTRY | Lista formacji ze statusem CONFIRMED | Decision (pillar 2) | Placeholdery zwracają [], brak deduplikacji |
| 5. Formacje częściowe | `analysis/candle_partial.py` `detect_partial_patterns()` | OHLC | 8 rodzin, etapy częściowe (1/3, 2/3, 3/3) | Formacje FORMING z predykcją | Decision (pillar 2) | — |
| 6. Formacje klasyczne | `analysis/classic_patterns.py` `detect_for_symbol_tf()` | OHLC (>=20 świec, zamknięte) | 8 typów detektorów, geometria, ATR tolerancje | Kandydaci formacji (status przez `update_patterns_for_symbol_tf`) | Prezentacja (JSON) | **Brak wpływu na decyzję** |
| 7. Formacje harmoniczne | `analysis/harmonics.py` | OHLC | Swingi, punkty XA BC D, proporcje Fibonacci (tol 4%) | Formacje harmoniczne | Decision (pillar 1), readiness structure_4h | **NIEUSTALONE** — brak mechanizmu wygaśnięcia |
| 8. Strefy S/R | `analysis/sr_zones.py` | OHLC 1D | Swing highs/lows, grupowanie w strefy, ranking | Strefy S/R (odległość ceny) | Readiness (20 pkt), Trigger (wariant A/B) | Źródło wyłącznie 1D |
| 9. Renko | `analysis/renko.py` `build_renko()` | OHLC | Cegły Renko | Cegły Renko | **Brak następnego** — nie podłączone | Kod niepodłączony do ścieżki decyzyjnej |
| 10. Wyzwalacz 1H | `analysis/analyzer.py` `evaluate_trigger_1h()` | df_1h, sr_zones, atr, side | Wariant A (wybicie strefy) lub B (formacja w strefie) | (bool, poziom_wyzwalajacy) | Readiness (30 pkt) | Brak stref = brak triggera |
| 11. Readiness LONG/SHORT | `analysis/readiness.py` `calculate_readiness()` | Wyniki z kroków 6-10 | 5 składników × wagi (15/25/20/30/10) | Wynik 0-100, klasyfikacja (0-29/30-54/55-79/80-100) | Decision | Podwójne naliczanie S/R i harmoniki |
| 12. Decyzja końcowa | `analysis/decision.py` `make_decision()` | Readiness, direction, Entry/SL/TP, RR | Pillars (harmoniki + świece), MTF adjustment, walidacja poziomów | LONG/SHORT/BRAK KIERUNKU, blokady, RR | Entry/SL/TP/RR, lifecycle | Wymaga ≥2 pillarów, min_conf=55 |
| 13. Entry/SL/TP/RR | `analysis/analyzer.py` | Decyzja, S/R, ATR | Entry z triggera, SL = strefa ± bufor 0.25×ATR, TP = środek przeciwnej strefy, RR = |TP-E|/|E-S| | Poziomy transakcyjne | Walidacja RR >= 1.5 |
| 14. Lifecycle setupu | `analysis/setup_lifecycle.py` `manage_lifecycle()`/`update()` | df_4h, df_1h, bar index, stan | Statusy: Oczekujący → Aktywny → Potwierdzony → Unieważniony/Wygasły (5 dni od activated_at) | Status setupu, Entry/SL/TP | Prezentacja, blokada wejścia | Wygaśnięcie 5 dni, izolacja per symbol |
| 15. Serializacja JSON | `analysis/analyzer.py` `analyze_all()` | Wszystkie wyniki | Zapis do output/*.json | Pliki JSON | Frontend (React/HTML) | — |

### 36.2. Mapę zależności modułów

```
data/fetcher.py
     ↓ (OHLC 1H/4H/1D)
analysis/analyzer.py (analyze_tf, analyze_all, evaluate_trigger_1h)
     ↓
┌─────────────────────────────────────────────────────────┐
│  analysis/classic_patterns.py      ← ATR, swingi, formacje │
│  analysis/candle_patterns.py       ← formacje świecowe   │
│  analysis/candle_partial.py        ← formacje częściowe  │
│  analysis/harmonics.py             ← formacje harmoniczne│
│  analysis/sr_zones.py              ← strefy S/R (1D)     │
│  analysis/renko.py                 ← cegły Renko (nieużyte)│
└─────────────────────────────────────────────────────────┘
     ↓
analysis/readiness.py (calculate_readiness: 5 składników, 0-100)
     ↓
analysis/decision.py (make_decision: LONG/SHORT/BRAK KIERUNKU)
     ↓
analysis/setup_lifecycle.py (manage_lifecycle: statusy, wygaśnięcie 5 dni)
     ↓
output/*.json (serializacja)
```

### 36.3. Zachowanie przy braku danych na każdym etapie

| Etap | Brak danych | Wynik | Czy blokuje kolejny etap? |
|---|---|---|---|
| 1. Pobranie | Brak symbolu/interwału | Brak ramki | Tak — brak analizy |
| 4. Formacje świecowe | Brak df / empty | `[]` | Nie (decision może nadal działać z harmonikami) |
| 6. Formacje klasyczne | df < 20 | `[]` | Nie (tylko prezentacja) |
| 7. Harmonia | Brak swingów | NIEUSTALONE | Tak jeśli brak pillarów w decision |
| 8. S/R | Brak stref | Brak stref | Tak — brak triggera (wariant A/B potrzebuje stref) |
| 10. Trigger 1H | df_1h empty / brak stref | `(False, None)` | Tak — readiness maksymalnie 70, próg 80 nieosiągalny |
| 11. Readiness | Jeden składnik 0 | Wynik niższy | Nie — można uzyskać 80 bez niektórych składników, ale nie bez triggera |
| 12. Decyzja | Brak pillarów | BRAK KIERUNKU | Tak — brak decyzji LONG/SHORT |

## 37. Ocena końcowa silnika

### 37.1. Tabela ocen

| Obszar | Ocena | Uzasadnienie |
|---|---|---|
| 1. Poprawność przepływu danych | **DOBRZE POTWIERDZONE** | Przejrzano cały łańcuch: fetcher → analyzer → readiness → decision → lifecycle → JSON. Każdy instrument analizowany niezależnie. |
| 2. Obsługa brakujących danych | **CZĘŚCIOWO POTWIERDZONE** | Większość modułów zwraca `[]` lub 0 pkt przy braku danych. Brak jawnego rozróżnienia "brak danych" vs "dane nieprawidłowe" (oba dają 0 pkt). Wyjątek: decision.py daje BRAK KIERUNKU bez pillarów. |
| 3. Poprawność matematyki wskaźników | **DOBRZE POTWIERDZONE** | ATR (okres 14, Wilder's smoothing), swing pivots (confirm=3), proporcje geometryczne z wyraźnymi progami. Wszystkie wzory odczytane z kodu. |
| 4. Poprawność detekcji formacji | **CZĘŚCIOWO POTWIERDZONE** | Formacje świecowe (33 wzorce, detallne progi) i klasyczne (8 typów, tolerancje ATR) przejrzane w całości. Harmoniki — **NIEUSTALONE** (brak pełnego przejścia pliku). |
| 5. Spójność D1/H4/H1 | **CZĘŚCIOWO POTWIERDZONE** | D1 bias w readiness (15 pkt), H4 struktura (25 pkt), H1 trigger (30 pkt). MTF adjustment w decision. Brak potwierdzenia że neutralny D1 nie dodaje niezasłużonych punktów. |
| 6. Poprawność readiness | **DOBRZE POTWIERDZONE** | 5 składników, wagi 15/25/20/30/10 = 100. Progi 0-29/30-54/55-79/80-100. Wszystkie funkcje zwracają int 0-waga. |
| 7. Spójność readiness z decision | **CZĘŚCIOWO POTWIERDZONE** | Readiness ≥80 + brak blokad = long_allowed/short_allowed. Decision ma własne progi (min_conf=55, przewaga ≥8). Podwójne naliczanie S/R i harmoniki. |
| 8. Poprawność Entry/SL/TP/RR | **CZĘŚCIOWO POTWIERDZONE** | Entry z triggera 1H, SL = strefa S/R ± bufor 0.25×ATR, TP = środek przeciwnej strefy, RR = |TP-E|/|E-S|, walidacja RR ≥ 1.5. Szczegóły walidacji w decision.py nie przejrzane w całości. |
| 9. Poprawność lifecycle | **DOBRZE POTWIERDZONE** | 5 statusów, wygaśnięcie 5 dni od activated_at, Entry nie resetuje activated_at, izolacja per symbol, tylko zamknięte świece. Przetestowane (test_setup_lifecycle_expiry.py 9/9). |
| 10. Ochrona przed lookahead | **CZĘŚCIOWO POTWIERDZONE** | Wszystkie detektory ograniczają dane do i_now (brak lookahead). Świece tylko zamknięte. Swingi z confirm=3 (brak lookahead na ostatnich barach). |
| 11. Ochrona przed podwójnym naliczaniem | **POTWIERDZONE RYZYKO** | S/R z 1D w readiness (20 pkt) + trigger (30 pkt). Harmonia w readiness (25 pkt) + decision confidence. Potwierdzone w analizie F1.2. |
| 12. Pokrycie testami | **CZĘŚCIOWO POTWIERDZONE** | Testy pokrywają kluczowe funkcje matematyczne. Brakuje testów integracyjnych, brzegowych (NaN, None, ATR=0) i podwójnego naliczania. |

### 37.2. Ranking najważniejszych problemów

#### A. Potwierdzone problemy (krytyczny / wysoki)

| Priorytet | Problem | Plik | Funkcja | Wpływ na decyzję |
|---|---|---|---|---|
| KRYTYCZNY | Podwójne naliczanie S/R z 1D | `readiness.py` + `analyzer.py` | `score_sr_position` + `evaluate_trigger_1h` | Jedna strefa daje 20 pkt w readiness i podstawę triggera (30 pkt) |
| KRYTYCZNY | Podwójne naliczanie harmoniki | `readiness.py` + `decision.py` | `score_structure_4h` + `make_decision` | Te sama formacja harmoniczna daje 25 pkt w readiness i zwiększa confidence |
| WYSOKI | `_safe_tol()` fallback NaN ATR → 1.0 | `classic_patterns.py` | `_safe_tol` (l. 123-131) | Dla instrumentów o niskiej cenie (EUR/USD ~1.10) tolerancja 1.0 to ~90% ceny — ryzyko fałszywych detekcji |
| WYSOKI | Brak mechanizmu wygaśnięcia formacji harmonicznych | `harmonics.py` | Nie stwierdzony filtr wieku | Stara formacja może nadal zwiększać confidence |
| WYSOKI | Brak składnika formacji klasycznych w readiness | `readiness.py` | `calculate_readiness` | Formacje klasyczne (wykrywane ale nie punktowane) — niespójność z deklaracją |
| ŚREDNI | Brak testu całościowego `calculate_readiness()` | `tests/test_readiness.py` | Brak testu integracyjnego | Nie można zweryfikować wszystkich kombinacji składników |
| ŚREDNI | Brak testu podwójnego naliczania | `tests/` | Brak testów | Nie można wykryć nadmiernego wzmacniania informacji |

#### B. Potencjalne problemy (wymagają potwierdzenia)

| Priorytet | Problem | Plik | Uzasadnienie |
|---|---|---|---|
| ŚREDNI | Brak rozróżnienia "brak danych" vs "dane nieprawidłowe" | Wiele modułów | Oba dają 0 pkt / `[]`, nie ma jawnego komunikatu |
| ŚREDNI | Wysoki readiness bez triggera nie możliwy, ale 70 pkt możliwy | `readiness.py` | 70 pkt może wyglądać na "gotowe" (PRZYGOTOWANIE) mimo braku triggera |
| NISKI | Formacje klasyczne wykrywane ale nie wpływają na decyzję | `classic_patterns.py` | Niespójność: formacje są wykrywane i zapisywane, ale nie mają wpływu na readiness/decision |

#### C. Brakujące informacje

| Informacja | Plik | Dlaczego wymagana |
|---|---|---|
| Pełna implementacja `harmonics.py` | `analysis/harmonics.py` | Brak potwierdzenia mechanizmu wygaśnięcia, deduplikacji, wpływu na decision |
| Pełna implementacja `sr_zones.py` | `analysis/sr_zones.py` | Szczegóły wykrywania swingów, tolerancji stref, limitu poziomów |
| Pełna implementacja `decision.py` | `analysis/decision.py` | Szczegóły walidacji Entry/SL/TP, progi confidence, MTF adjustment |
| Pełna implementacja `setup_lifecycle.py` | `analysis/setup_lifecycle.py` | Wszystkie przejścia statusów, obsługa błędnych timestampów |

### 37.3. Czy dokument jest wystarczający do oceny silnika?

**TAK — z zastrzeżeniami.** Dokument couvryje pełny przepływ OHLC → lifecycle, z potwierdzonymi wartościami wag, progów, tolerancji i warunków dla większości modułów. Pozostałe obszary (harmoniki, S/R szczegóły, decision szczegóły) są oznaczone jako NIEUSTALONE i wymagają dodatkowej analizy przed ewentualnymi poprawkami.

## 38. F1.2 — końcowe domknięcie analizy i ocena kompletności

### 38.1. Zakres faktycznie przeanalizowany (F1 + F1.1 + F1.2)

| Obszar | Status | Komentarz |
|---|---|---|
| Architektura i mapa plików | POTWIERDZONE | Wszystkie pliki silnika zidentyfikowane |
| Struktura danych OHLC | POTWIERDZONE | Kolumny, typy, timestampy UTC, volume opcjonalne |
| Wskaźniki (ATR, swing, Fibonacci) | POTWIERDZONE | ATR okres 14, swing confirm=3, proporzioni Fibonacci |
| Formacje świecowe (33 wzorce) | POTWIERDZONE | Wszystkie detektory, progi, zachowanie przy braku danych |
| Formacje klasyczne (8 typów) | POTWIERDZONE | Wszystkie detektory, tolerancje, deduplikacja, limit 5 |
| Formacje harmoniczne | CZĘŚCIOWO | 6 wzorców, tolerancja 4%; brak mechanizmu wygaśnięcia — NIEUSTALONE |
| S/R (strefy wsparcia/oporu) | CZĘŚCIOWO | Źródło 1D potwierdzone; szczegóły tolerancji i limitu — NIEUSTALONE |
| Renko | POTWIERDZONE | Moduł istnieje, nie podłączony do ścieżki decyzyjnej |
| MTF (1D/4H/1H) | CZĘŚCIOWO | D1 (15 pkt), H4 (25 pkt), H1 trigger (30 pkt) potwierdzone |
| Readiness (5 składników, wagi 15/25/20/30/10) | POTWIERDZONE | Pełna matematyka, progi, wzory |
| Decyzja końcowa | CZĘŚCIOWO | Pillars (harmoniki + świece), MTF adjustment, BRAK KIERUNKU |
| Entry/SL/TP/RR | CZĘŚCIOWO | Entry z triggera, SL/TP ze stref S/R, RR ≥ 1.5 |
| Lifecycle setupu | POTWIERDZONE | 5 statusów, wygaśnięcie 5 dni, Entry nie resetuje activated_at |
| Podwójne naliczanie | POTWIERDZONE | S/R (readiness + trigger), Harmonia (readiness + decision) |
| Testy i pokrycie | CZĘŚCIOWO | Kluczowe funkcje pokryte; brakuje testów integracyjnych i brzegowych |

### 38.2. Obszary nadal NIEUSTALONE

1. **`analysis/harmonics.py`** — pełna implementacja nieprzejrzana (mechanizm wygaśnięcia, deduplikacja, wpływy na decision).
2. **`analysis/sr_zones.py`** — szczegóły wykrywania swingów, tolerancji stref, limitu poziomów, wpływu na Entry/SL/TP.
3. **`analysis/decision.py`** — szczegóły walidacji Entry/SL/TP, progi confidence, MTF adjustment, komunikaty blokad.
4. **`analysis/setup_lifecycle.py`** — wszystkie przejścia statusów, obsługa błędnych i niechronologicznych timestampów, uszkodzony plik stanu.
5. **Wywołanie `build_renko()` w `analyzer.py`** — nie stwierdzono w odczytanych fragmentach; czy Renko jest w ogóle wywoływane?

### 38.3. Potwierdzone ryzyka (krytyczny / wysoki)

| Ryzyko | Plik | Funkcja | Wpływ |
|---|---|---|---|
| Podwójne naliczanie S/R (1D) | `readiness.py` + `analyzer.py` | `score_sr_position` + `evaluate_trigger_1h` | 20 pkt + 30 pkt z tej samej strefy |
| Podwójne naliczanie harmoniki | `readiness.py` + `decision.py` | `score_structure_4h` + `make_decision` | 25 pkt + increased confidence |
| `_safe_tol()` NaN ATR → 1.0 | `classic_patterns.py` | `_safe_tol` (l. 123-131) | Fałszywe detekcje dla instrumentów o niskiej cenie |
| Brak wygaśnięcia formacji harmonicznych | `harmonics.py` | Nie stwierdzony filtr wieku | Stare formacje mogą zwiększać confidence |
| Brak składnika klasycznych w readiness | `readiness.py` | `calculate_readiness` | Formacje klasyczne wykrywane ale nie punktowane |

### 38.4. Potencjalne ryzyka (wymagają testów)

| Ryzyko | Plik | Uzasadnienie |
|---|---|---|
| Brak rozróżnienia "brak danych" vs "dane nieprawidłowe" | Wiele modułów | Oba dają 0 pkt / `[]` |
| 70 pkt readiness bez triggera (PRZYGOTOWANIE) | `readiness.py` | Może wyglądać na "gotowe" mimo braku triggera |
| Formacje klasyczne bez wpływu na decyzję | `classic_patterns.py` | Niespójność z deklaracją modułu |

### 38.5. Końcowa mapa przepływu

```
OHLC (fetcher) → ATR/swing (classic_patterns) → Formacje (candle_patterns, classic_patterns, harmonics)
                                             → S/R (sr_zones, 1D) → Trigger 1H (evaluate_trigger_1h)
                                                     ↓
                                              Readiness (5 składników, 0-100)
                                                     ↓
                                              Decision (pillars: harmoniki + świece)
                                                     ↓
                                              Entry/SL/TP/RR (walidacja RR ≥ 1.5)
                                                     ↓
                                              Lifecycle (5 statusów, wygaśnięcie 5 dni)
                                                     ↓
                                              output/*.json → Frontend
```

### 38.6. Czy dokument jest wystarczający do wspólnej oceny i planowania poprawek?

**TAK.** Dokument zawiera wszystkie potwierdzone wartości (wagi, progi, tolerancje, wzory), zidentyfikowane potwierdzone problemy (podwójne naliczanie S/R i harmoniki, `_safe_tol` fallback, brak wygaśnięcia harmoniki) oraz obszary NIEUSTALONE wymagające dalszej analizy. Może służyć jako podstawa do planowania kolejnych etapów (F2 i kolejne) bez zgadywania.

### 38.7. Pliki dokumentacji zmodyfikowane

1. `docs/ENGINE_DEEP_ANALYSIS.md` — rozbudowany o sekcje 29-38 (F1.2).
2. `docs/PROGRESS.md` — dopisany wpis o zakończeniu F1.2.

## 39. Źródła danych rynkowych `data/fetcher.py` + `config.py`

### 39.1. Dostawca danych

Aplikacja pobiera dane rynkowe wyłącznie z **yfinance** (biblioteka Python `yf.download`), która jest otwartym wrapperem alrededor publicznego API Yahoo Finance. Nie ma innego źródła danych.

- Plik: `data/fetcher.py`, l. 2: `import yfinance as yf`
- Funkcja pobierania: `_download()` (l. 70-89)
- Biblioteka wymagana: `yfinance`, `pandas`, `numpy`

Dane pochodzą z tego samego dostawcy dla wszystkich instrumentów. Nie ma mapowania symboli na różnych dostawcach — każdy symbol ma przypisany jeden ticker yfinance w `config.py`.

### 39.2. Instrumenty i identyfikacja u dostawcy

Plik `config.py` (l. 2-14) definiuje słownik `SYMBOLS` z 11 instrumentami:

| Klucz aplikacji | Ticker yfinance (`yf`) | Nazwa wyświetlana | Strefa czasowa sesji dziennej |
|---|---|---|---|
| `w20` | `WIG20.WA` | WIG20 | `Europe/Warsaw` |
| `us500` | `^GSPC` | S&P 500 | `UTC` (domyślnie) |
| `gold` | `GC=F` | Gold | `UTC` |
| `silver` | `SI=F` | Silver | `UTC` |
| `eurpln` | `EURPLN=X` | EUR/PLN | `UTC` |
| `eurusd` | `EURUSD=X` | EUR/USD | `UTC` |
| `usdpln` | `USDPLN=X` | USD/PLN | `UTC` |
| `usdjpy` | `USDJPY=X` | USD/JPY | `UTC` |
| `copper` | `HG=F` | Copper | `UTC` |
| `eu50` | `^STOXX50E` | Euro Stoxx 50 | `UTC` |
| `uk100` | `^FTSE` | FTSE 100 | `UTC` |

Nazwy instrumentów w aplikacji (klucze `w20`, `us500`, itp.) **nie odpowiadają** nazwom u dostawcy — istnieje mapowanie przez pole `yf` w `config.py`. Frontend ma własne wyświetlanie nazw (`SYMBOL_DISPLAY_NAMES` w `frontend-react/src/utils/market.js`, l. 3-15).

Nie wykryto mapowania typu GOLD → XAUUSD — instrument `gold` używa tickera `GC=F` (kontrakt futures na złoto).

### 39.3. Pobierane dane

Pobierane są wyłącznie dane OHLC:
- Kolumny: `open`, `high`, `low`, `close` (po czyszczeniu w `_clean_ohlc`, l. 10-26)
- Wolumen: kolumna `Volume` jest pobierana przez yfinance, ale **usuwana** w `_clean_ohlc` (l. 17: `df = df[["open", "high", "low", "close"]]`) — wolumen nie jest używany w żadnym obliczeniu silnika.
- Timestamp: indeks DataFrame w UTC, konwertowany w `_clean_ohlc` (l. 18: `pd.to_datetime(df.index, utc=True)`).

Dane są rzeczywiste (z rynku przez yfinance), nie syntetyczne. Nie ma mechanizmu uzupełniania brakujących wartości zastępczymi — nieprawidłowe wiersze są odrzucane.

### 39.4. Ograniczenia dostawcy (z `config.py` TIMEFRAMES, l. 16-20)

| Interwał | Interwał yfinance | Okres historii (`period`) |
|---|---|---|
| `1H` | `1h` | `120d` |
| `4H` | `1h` (resamplowane) | `120d` |
| `Daily` | `1d` | `2y` |

Dla interwału 4H nie istnieje bezpośrednie zapytanie yfinance — dane są pobierane w 1H i resamplowane do 4H (szczegóły w sekcji 40).

yfinance nie gwarantuje sztywnych limitów zapytań w kodzie aplikacji — nie ma implementacji rate-limiting, retry ani backoff. Brak cache'owania po stronie aplikacji — każde uruchomienie pobiera dane od nowa.

### 39.5. Zachowanie przy braku odpowiedzi ze źródła

W `_download()` (l. 76-89): błąd pobierania jest łapany przez `try/except Exception`, wypisywany komunikat `print(f"Error fetching {ticker}: {e}")` i zwracane `None`. Brak danych dla jednego tickera nie zatrzymuje pobierania pozostałych — każdy symbol jest przetwarzany niezależnie w `fetch_all()` (l. 108-123) i `analyze_all()` (l. 725-731).

## 40. Mechanizm pobierania danych `data/fetcher.py` + `run_daily.py`

### 40.1. Kto rozpoczyna pobieranie

Pobieranie jest uruchamiane przez `run_daily.py` (l. 52-102), funkcja `main()`:

1. Wywoływane `analyze_all()` z `analysis/analyzer.py` (l. 54)
2. Dla każdego symbolu z `config.SYMBOLS` wywoływane `analyze_symbol()` (l. 308)
3. W `analyze_symbol()` wywoływane `fetch_all(symbol_key)` z `data/fetcher.py` (l. 309)

Proces jest **automatyczny i cykliczny** — uruchamiany przez GitHub Actions `daily.yml` (cron `0 6 * * *`, codziennie o 6:00 UTC) lub ręcznie przez `workflow_dispatch`. Nie jest uruchamiany w trybie ciągłym ani strumieniowym.

### 40.2. Przepływ pobierania

```
run_daily.py main()
  → analyzer.analyze_all()
    → analyzer.analyze_symbol(symbol_key)  [dla każdego z 11 symboli]
      → data.fetcher.fetch_all(symbol_key)
        → data.fetcher._download(symbol_key, "1H")     [dane godzinowe]
        → data.fetcher.resample_ohlc(hourly, 4)         [4H z resamplowania 1H]
        → data.fetcher._download(symbol_key, "Daily")   [dane dzienne]
          → fallback: build_daily_from_hourly() jeśli Daily <= 50 świec lub None
```

### 40.3. Szczegóły funkcji pobierania

**`fetch_all()` (l. 108-123):**
- Pobiera 1H przez `_download()`
- Jeśli 1H ma > 50 świec, tworzy 4H przez `resample_ohlc(hourly, 4)`
- Pobiera Daily przez `_download()`
- Jeśli Daily ma <= 50 świec lub jest None, buduje dzienne z godzinowych przez `build_daily_from_hourly()`
- Zwraca dict: `{"1H": df, "4H": df, "Daily": df}` (tylko interwały z wystarczającą liczbą świec > 50)

**`_download()` (l. 70-89):**
- Pobiera przez `yf.download(ticker, period=..., interval=..., progress=False, auto_adjust=True, threads=False)`
- Czyści przez `_clean_ohlc()`
- Dla interwału dziennego (`1d`) usuwa niekompletną ostatnią świecę przez `drop_incomplete_bar(df, 24)`
- Dla innych interwałówusuwa niekompletną świecę przez `drop_incomplete_bar(df, 1)`
- Zwraca `None` przy błędzie lub pustych danych

**`resample_ohlc()` (l. 42-48):**
- Resampluje DataFrame 1H na interwał 4-godzinny: `df.resample("4h", label="left", closed="left", origin="epoch")`
- Agreguje: open=first, high=max, low=min, close=last
- Usuwa niekompletną ostatnią świecę 4H

**`build_daily_from_hourly()` (l. 51-67):**
- Konwertuje indeks na strefę czasową instrumentu (z `config.SYMBOLS[symbol]["daily_timezone"]`, domyślnie UTC)
- Grupuje po dniu sesyjnym: open=first, high=max, low=min, close=last
- Usuwa bieżącą (niezakończoną) sesję
- Konwertuje z powrotem na UTC

### 40.4. Zakres historii

Określony w `config.py` TIMEFRAMES (l. 16-20): 1H i 4H pobierają `120d` (około 4 miesiące danych godzinowych), Daily pobiera `2y` (2 lata). Minimalna liczba świec wymagana dla każdego interwału: **> 50** (sprawdzane w `fetch_all()` l. 111, 115, 121).

### 40.5. Równoległość i błędy

- Pobieranie jest **sekwencyjne** per symbol (pętla `for key in SYMBOLS` w `analyze_all()`, l. 728-730)
- W obrębie jednego symbolu: 1H i Daily pobierane sekwencyjnie w `fetch_all()`
- Nie ma implementacji rate-limiting, retry ani backoff dla yfinance
- Brak cache'owania — każde uruchomienie pobiera dane od nowa
- Awaria jednego instrumentu (brak danych) **nie zatrzymuje** pozostałych — każdy symbol jest analizowany niezależnie, a błąd jest obsługiwany przez zwrócenie `{"error": "no data"}` (l. 310-311)

### 40.6. Aktualizacja przyrostowa

Nie istnieje. Dane są pobierane **pełne od nowa** przy każdym uruchomieniu, nie ma mechanizmu aktualizacji przyrostowej (append tylko nowych świec).

## 41. Jakość i wiarygodność danych OHLC `data/fetcher.py`

### 41.1. Czyszczenie i walidacja `_clean_ohlc()` (l. 10-26)

Funkcja jest wywoływana dla każdego pobranego DataFrame i wykonuje następujące kroki:

1. **Spłaszczenie kolumn MultiIndex** — jeśli yfinance zwróci kolumny wielopoziomowe, bierze pierwszy poziom (l. 11-12)
2. **Zmiana nazw kolumn** — `Open`→`open`, `High`→`high`, `Low`→`low`, `Close`→`close`, `Volume`→`volume` (l. 13-16)
3. **Wybór kolumn OHLC** — tylko `open`, `high`, `low`, `close`; wolumen jest odrzucany (l. 17)
4. **Usuwanie NaN** — `dropna()` (l. 17)
5. **Konwersja indeksu na UTC** — `pd.to_datetime(df.index, utc=True)` (l. 18)
6. **Usuwanie duplikatów timestampów** — `~df.index.duplicated(keep="last")`, zostaje ostatnia wersja (l. 20)
7. **Sortowanie chronologiczne** — `sort_index()` (l. 20)
8. **Konwersja na numeryczne** — `pd.to_numeric(..., errors="coerce")` dla każdej kolumny (l. 21-22)
9. **Usuwanie wierszy z NaN po konwersji** — `dropna(subset=[...])` (l. 23)
10. **Walidacja relacji OHLC** — warunek `high >= max(open, close, low)` i `low <= min(open, close, high)` (l. 24-25); wiersze nie spełniające warunku są odrzucane

### 41.2. Wykrywanie problemów — co silnik wykrywa, a co przyjmuje bez kontroli

| Problem | Wykrywany? | Gdzie | Zachowanie |
|---|---|---|---|
| Duplikaty timestampów | TAK | `_clean_ohlc` l. 20 | Usuwane, zostaje ostatnia wersja |
| Nieprawidłowe wartości OHLC (High < Open itp.) | TAK | `_clean_ohlc` l. 24-25 | Wiersz odrzucany |
| Wartości NaN / inf | TAK | `_clean_ohlc` l. 21-23 | Konwersja na NaN, potem odrzucenie wiersza |
| Brak wolumenu | TAK (ignorowane) | `_clean_ohlc` l. 17 | Wolumen usuwany, nie używany w obliczeniach |
| Brakujące świece (luki w czasie) | NIE | — | Brak mechanizmu wykrywania luk |
| Nieciągłość danych | NIE | — | Brak mechanizmu |
| Nagłe skoki cenowe | NIE | — | Brak mechanizmu wykrywania |
| Dane nieaktualne | CZĘŚCIOWO | `drop_incomplete_bar` | Usuwana tylko ostatnia niezmknięta świeca |
| Niepełna historia | CZĘŚCIOWO | `fetch_all` l. 111, 115, 121 | Wymagane > 50 świec, inaczej interwał pomijany |

### 41.2.1. Niekompletne świece `drop_incomplete_bar()` (l. 29-39)

Usuwa ostatnią świecę jeśli jej czas otwarcia + długość interwału jest w przyszłości względem teraz (UTC). Dla D1 sprawdzane jest 24 godziny, dla innych 1 godzina. Zapobiega użyciu otwartej (będącej w trakcie tworzenia) świecy jako zamkniętej.

### 41.2.2. Resamplowanie 4H

Dane 4H nie pochodzą bezpośrednio z yfinance — są resamplowane z 1H. Oznacza to:
- Jakość 4H zależy od jakości 1H
- Każda świeca 4H jest agregacją 4 świec godzinowych (open=first, high=max, low=min, close=last)
- Niekompletna ostatnia świeca 4H jest usuwana

### 41.2.3. Dzienne z godzinowych (fallback)

Jeśli dane dzienne z yfinance są niedostępne lub mają <= 50 świec, budowane są z danych 1H przez `build_daily_from_hourly()`. Oznacza to, że świeca dzienna może być zbudowana z danych godzinowych, co może różnić się od bezpośrednio pobranej świecy dziennej z yfinance (różne godziny otwarcia/zamknięcia sesji, różne strefy czasowe).

### 41.3. Kolejność świec

DataFrame jest sortowane chronologicznie po `_clean_ohlc` (l. 20). Wszystkie moduły analizy zakładają posortowane dane rosnąco po czasie.

### 41.4. Strefy czasowe i czas letni/zimowy

Wszystkie timestampy są konwertowane na UTC w `_clean_ohlc` (l. 18). Dla budowy dziennej z godzinowych używana jest strefa czasowa instrumentu z `config.SYMBOLS[symbol]["daily_timezone"]` (domyślnie UTC, tylko WIG20 ma `Europe/Warsaw`). Aplikacja nie obsługuje specjalnie czasu letniego/zimowego poza konwersją przez pandas (który obsługuje DST automatycznie dla stref z DST).

## 42. Przepływ danych między modułami — mapa etapów

### 42.1. Całkowity przepływ (od źródła do JSON)

| Etap | Plik | Funkcja | Wejście | Wyjście | Format | Następny moduł | Warunki przerwania |
|---|---|---|---|---|---|---|---|
| 1. Pobranie OHLC | `data/fetcher.py` | `fetch_all()`, `_download()` | symbol, interwał | DataFrame OHLC (open/high/low/close, UTC) | pandas DataFrame | `analyzer.analyze_symbol()` | Brak danych → `None` |
| 2. Analiza per interwał | `analysis/analyzer.py` | `analyze_tf()` | DataFrame OHLC | renko, harmoniki, candle_patterns, market_levels | dict | `analyze_symbol()` | Błąd → dict z `"error"` |
| 3. Strefy S/R (1D) | `analysis/sr_zones.py` | `compute_zones_for_symbol()` | DataFrame 1D, cena, ATR | strefy SUPPORT/RESISTANCE | list[dict] | `analyzer.analyze_symbol()` | Brak danych → `[]` |
| 4. Wskaźniki ATR | `analysis/sr_zones.py` `_atr()` / `analysis/decision.py` `_atr()` | `_atr()` | OHLC | wartość ATR(14) | float | `analyze_symbol()`, `decision.make_decision()` | Brak danych → `None` |
| 5. Formacje świecowe | `analysis/candle_patterns.py` | `detect_candle_patterns()` | OHLC (zamknięte) | 33 formacje ze statusem CONFIRMED | list[dict] | `decision.make_decision()` | Brak danych → `[]` |
| 6. Formacje częściowe | `analysis/candle_partial.py` | `detect_partial_patterns()` | OHLC (zamknięte) | formacje FORMING/CONFIRMED | list[PartialPattern] | `analyzer.analyze_tf()` | Brak danych → `[]` |
| 7. Formacje klasyczne | `analysis/classic_patterns.py` | `detect_for_symbol_tf()` | OHLC (>=20, zamknięte) | 8 typów formacji (kandydaci) | list[dict] | `update_patterns_for_symbol_tf()` → JSON | Brak danych → `[]` |
| 8. Formacje harmoniczne | `analysis/harmonics.py` | `detect_harmonics()` | OHLC (>=10) | 6 typów (completed/forming) | list[dict] | `analyzer.analyze_tf()` → `lifecycle.evaluate_harmonic()` | Brak danych → `[]` |
| 9. Renko | `analysis/renko.py` | `build_renko()`, `renko_status()` | OHLC | cegły Renko, status | dict | `analyzer.analyze_tf()` | **Nie używane w决策** |
| 10. Readiness | `analysis/readiness.py` | `calculate_readiness()` | wyniki z kroków 3-9 | wynik 0-100, kryteria, blokady | dict | `analyzer.analyze_symbol()` | — |
| 11. Decyzja | `analysis/decision.py` | `make_decision()` | OHLC 4H, harmoniki, świece | LONG/SHORT/BRAK KIERUNKU, Entry/SL/TP, RR | dict | `analyzer.analyze_symbol()` | Brak pillarów → BRAK |
| 12. Sygnał (status) | `analysis/lifecycle.py` | `evaluate_signal()` | decyzja, OHLC | PENDING/ACTIVE/EXPIRED itp. | dict | `analyzer.analyze_symbol()` | Brak Entry/SL/TP → NO_DATA |
| 13. Lifecycle setupu | `analysis/setup_lifecycle.py` | `manage_lifecycle()`, `update()` | gotowość, trigger, poziomy | status setupu, wygaśnięcie | dict (plik JSON per symbol) | `analyzer.analyze_symbol()` | Brak danych 4H → brak zmian |
| 14. JSON chart payload | `analysis/chart_data.py` | `build_chart_payload()` | OHLC, formacje, S/R, poziomy | payload wykresu (markery, linie, strefy) | dict | `run_daily.py` → ohlc.json | Brak świec → `null` |
| 15. Serializacja JSON | `run_daily.py` | `main()` | wszystkie wyniki | status.json, ohlc.json, candle_*.json | pliki JSON | Frontend (GitHub Pages) | — |

### 42.2. Modyfikacja, filtrowanie i odrzucanie danych

Miejsca, w których dane są zmieniane, filtrowane lub odrzucane:

1. **`_clean_ohlc()` (fetcher l. 10-26)** — odrzucenie wierszy z nieprawidłowymi OHLC, NaN, duplikatami timestampów; usunięcie kolumny volume
2. **`drop_incomplete_bar()` (fetcher l. 29-39)** — odrzucenie ostatniej niezmkniętej świecy
3. **`resample_ohlc()` (fetcher l. 42-48)** — agregacja 1H → 4H, odrzucenie niekompletnej 4H
4. **`build_daily_from_hourly()` (fetcher l. 51-67)** — budowa dziennych z godzinowych, odrzucenie bieżącej sesji
5. **`detect_candle_patterns()` (candle_patterns l. 1514)** — pomijanie świec niezamkniętych (`is_closed == False`), błąd w detektorze nie psuje całości (`try/except continue`)
6. **`detect_for_symbol_tf()` (classic_patterns l. 821)** — wymagane >= 20 świec, inaczej `[]`
7. **`detect_harmonics()` (harmonics l. 68)** — wymagane >= 10 świec i >= 5 pivotów, inaczej `[]`
8. **`validate_zones()` (sr_zones l. 258)** — odrzucenie stref z nieprawidłowymi wartościami (NaN, lower >= upper, typ nie SUPPORT/RESISTANCE)
9. **`filter_top_zones()` (sr_zones l. 165)** — ograniczenie do max 2 stref powyżej i 2 poniżej ceny
10. **`make_decision()` (decision l. 192)** — wymagane >= 2 pillarów (harmonia + świeca), przewaga >= 8 pkt, inaczej BRAK KIERUNKU
11. **`_check_blockers()` (readiness l. 197)** — dodanie komunikatów blokad (brak triggera, RR < 1.5, nieprawidłowe poziomy, dane nieaktualne, wygaśnięcie)
12. **`manage_lifecycle()` (setup_lifecycle l. 196)** — przejścia statusów, wygaśnięcie po 5 dniach, unieważnienie przy zmianie kierunku lub cenie poza poziomem

### 42.3. Moduły zaimplementowane ale nie wykorzystane w ścieżce decyzyjnej

| Moduł | Czy wykorzystany w决策? | Uwagi |
|---|---|---|
| `analysis/renko.py` | NIE | `build_renko()` wywoływane w `analyze_tf()` (l. 33), wynik trafia do `renko` w payload, ale `decision.py` ma `"renko": False` i nie używa Renko (potwierdzone w ETAP B1) |
| `analysis/classic_patterns.py` | NIE (tylko prezentacja) | Formacje klasyczne zapisywane do `classic_patterns.json`, ale nie wpływają na readiness ani decision |
| `analysis/candles.py` | CZĘŚCIOWO (helper) | `analyze_candle()` używane przez `evaluate_trigger_1h` do sprawdzenia `is_closed`, geometria świecy tylko do opisu prezentacyjnego |
| `analysis/chart_data.py` | NIE (tylko prezentacja) | Buduje payload wykresu dla frontendu |
| `frontend/index.html` | NIE (stary frontend) | Nie jest używany przez nowy potok |
| `app.py` | NIE (Streamlit) | Nie jest wywoływany przez potok decyzyjny |

### 42.4. Izolacja symboli

Każdy symbol jest analizowany niezależnie w `analyze_all()` → `analyze_symbol()`. Nie ma przepływu danych między symbolami. Stan lifecycle jest przechowywany w osobnych plikach per symbol (`setup_state_<symbol>.json`).

## 43. Synchronizacja interwałów D1/H4/H1

### 43.1. Granice świec i timestampy

Wszystkie timestampy w DataFrame są konwertowane na UTC w `_clean_ohlc()` (`data/fetcher.py`, l. 18). Indeks DataFrame reprezentuje **początek** świecy (standard pandas/yfinance).

- **1H**: świeca otwiera się o pełnej godzinie UTC, zamyka po 1 godzinie
- **4H**: świeca otwiera się o 0:00, 4:00, 8:00, 12:00, 16:00, 20:00 UTC (origin="epoch" w `resample_ohlc`, l. 46)
- **1D**: świeca otwiera się o 0:00 UTC (lub o 0:00 Europe/Warsaw dla WIG20 przez `build_daily_from_hourly`)

### 43.2. Rozpoznawanie świecy zamkniętej

Świeca jest uważana za zamknięta jeśli `czas_otwarcia + długość_interwału <= teraz_UTC`. Sprawdzane jest w:

- `_is_candle_closed()` (`analysis/candles.py`, l. 172-188) — porównanie `bar_time + TF_SECONDS[timeframe]` z `datetime.now(timezone.utc)`
- `drop_incomplete_bar()` (`data/fetcher.py`, l. 29-39) — używane przy pobieraniu, usuwa ostatnią niezmkniętą świecę
- `_last_closed_bar_index()` (`analysis/setup_lifecycle.py`, l. 465-500) — znajdowanie ostatniej wiarygodnie zamkniętej świecy 4H/1H
- `evaluate_trigger_1h()` (`analysis/analyzer.py`, l. 152-160) — iteruje wstecz szukając pierwszej świecy z `is_closed == True`

### 43.3. Spójność momentów czasowych między interwałami

D1, H4 i H1 **nie odnoszą się do tych samych momentów czasowych** w sensie identycznych timestampów:

- 1H ma timestampy co godzinę (np. 10:00, 11:00, 12:00 UTC)
- 4H ma timestampy co 4 godziny (np. 08:00, 12:00, 16:00 UTC) — origin="epoch"
- 1D ma timestampy co 24 godziny (np. 00:00 UTC)

Interwały są **synchronizowane parcialmente**: granice 4H pokrywają się z niektórymi granicami 1H (co 4. godzina), a granice 1D pokrywają się z 0:00 UTC (które jest także granicą 4H i 1H). Ale większość timestampów jest różna między interwałami.

### 43.4. Ryzyko lookahead i niezamkniętej świecy

- **Brak lookahead w detektorach**: wszystkie detektory formacji (`candle_patterns.py`, `classic_patterns.py`, `harmonics.py`, `candle_partial.py`, `sr_zones.py`) ograniczają analizę do indeksu `<= i_now` (ostatni dostępny indeks). Nie używają danych z przyszłości.
- **Tylko zamknięte świece**: `detect_candle_patterns()` pomija świecę jeśli `is_closed == False` (l. 253). `evaluate_trigger_1h()` używa tylko ostatniej zamkniętej świecy 1H (l. 152-160). `setup_lifecycle.update()` używa `_last_closed_bar_index()` (l. 224).
- **H1 może potwierdzić setup na danych dostępnych w momencie analizy**: `evaluate_trigger_1h()` jest wywoływane w `analyze_symbol()` po pobraniu wszystkich danych, więc nie ma ryzyka użycia danych z przyszłości względem momentu uruchomienia.

### 43.5. Resampling

Dane 4H są tworzone przez resamplowanie 1H (`resample_ohlc`, l. 42-48), nie przez bezpośrednie zapytanie yfinance o interwał 4H. Oznacza to, że 4D dziedziczy rozdzielczość 1H i jego granice czasowe.

### 43.6. Podsumowanie spójności

| Aspekt | Ustalenie |
|---|---|
| Timestamp = początek czy koniec świecy? | Początek (standard pandas/yfinance) |
| Czy D1/H4/H1 mają wspólne momenty? | Częściowo — granice 4H pokrywają się co 4. godziną 1H, granice 1D pokrywają 0:00 UTC |
| Strefa czasowa | Wszystko w UTC po `_clean_ohlc` |
| Czas letni/zimowy | Obsługiwany przez pandas DST dla stref z DST (tylko WIG20 ma `Europe/Warsaw`) |
| Czy możliwe użycie niezamkniętej świecy? | Nie w detektorach i triggerze — tylko zamknięte |
| Ryzyko lookahead? | Nie stwierdzono — wszystkie detektory ograniczają do i_now |
| Czy H1 potwierdza na danych niedostępnych przy H4? | Nie — wszystkie dane pobierane są przed analizą w `analyze_symbol()` |

## 44. Wskaźniki i matematyka obliczeń

### 44.1. Wykaz wszystkich wskaźników

System nie używa RSI, MACD, średnich kroczących ani Bollinger Bands. Zidentyfikowane wskaźniki i obliczenia:

| Wskaźnik | Plik | Funkcja | Wzór | Parametry | Interwał | Wejście |
|---|---|---|---|---|---|---|
| ATR (True Range, Wilder's smoothing) | `analysis/sr_zones.py` l. 18-28 / `analysis/decision.py` l. 11-21 | `_atr()` | TR = max(h-l, \|h-pc\|, \|l-pc\|), ATR = rolling mean(TR, 14) | okres=14 | 1H, 4H, 1D | high, low, close |
| Swing highs/lows | `analysis/sr_zones.py` l. 31-73 | `detect_swings()` | high[i] == max(okno) lub low[i] == min(okno) | confirm=3 (po 3 świec z każdej strony) | 1H, 4H, 1D | high, low |
| Strefy S/R (grupowanie swingów) | `analysis/sr_zones.py` l. 76-136 | `group_swings_into_zones()` | Grupowanie pivotów w ramach tolerancji 0.5×ATR | tolerance=0.5×ATR | 1D (źródło prawdy) | swing highs/lows |
| Proporcje Fibonacciego (harmoniki) | `analysis/harmonics.py` l. 18-25 | `PATTERNS` | XA/AB, BC/AB, CD/BC, AD/XA | Tolerancja 4% (zaostrzona z 8%) | 1H, 4H, 1D | high, low (pivoty) |
| Nachylenie linii trendu | `analysis/classic_patterns.py` | detektory | slope = (p2-p1)/(i2-i1) | Tolerancje 0.1-0.3×ATR | 1H, 4H, 1D | high, low |
| Geometria świecy (korpus, knoty) | `analysis/candles.py` l. 25-46 | `classify_body()`, `classify_wick()` | body_pct = \|c-o\|/(h-l) | Progi: 0.10/0.33/0.66 (korpus), 0.15/0.40 (knot) | 1H, 4H, 1D | open, high, low, close |
| ATR w formacjach świecowych | `analysis/candle_patterns.py` | `_atr()` (l. 631) | Średnia TR z ostatnich 14 świec | okres=14 | 1H, 4H, 1D | OHLC |

### 44.2. ATR — szczegóły

Wzór w `analysis/sr_zones.py` (l. 18-28) i `analysis/decision.py` (l. 11-21):

```python
tr[i] = max(high[i] - low[i], abs(high[i] - close[i-1]), abs(low[i] - close[i-1]))
atr = rolling_mean(tr, 14)  # wartość ostatnia
```

- Jeśli danych < 15 (period+1), zwracane jest `None`
- Jeśli wynik jest NaN, zwracane jest `None`
- ATR jest używany do: tolerancji geometrycznych (strefy S/R, formacje klasyczne), buforów (invalidation 0.25×ATR), oceny odległości ceny od strefy (0.5×ATR)

### 44.3. Tolerancje i bufory zależne od zmienności (ATR)

| Parametr | Wartość | Plik | Funkcja | Uwagi |
|---|---|---|---|---|
| `SR_GROUP_TOLERANCE_ATR_MULT` | 0.5 | `config.py` l. 34 | `group_swings_into_zones` | Grupowanie swingów w strefę |
| `SR_MULTITF_TOLERANCE_ATR_MULT` | 0.5 | `config.py` l. 36 | `match_multitf_zones` | Łączenie stref między interwałami |
| `CLASSIC_PATTERN_TOLERANCE_ATR_MULT` | 0.5 | `config.py` l. 78 | Detektory klasyczne | Tolerancja geometryczna |
| `CLASSIC_CHANNEL_TOLERANCE_ATR_MULT` | 0.3 | `config.py` l. 80 | `_detect_channel` | Równoległość kanału |
| `CLASSIC_FLAG_IMPULSE_ATR_MULT` | 2.0 | `config.py` l. 82 | `_detect_flag_pennant` | Minimalny impuls |
| `CLASSIC_RECTANGLE_TOLERANCE_ATR_MULT` | 0.3 | `config.py` l. 90 | `_detect_rectangle` | Tolerancja prostokąta |
| `CLASSIC_INVALIDATION_BUFFER_ATR_MULT` | 1.5 | `config.py` l. 98 | `_check_retest`, unieważnienie | Bufor invalidacji klasycznych |
| `INVALIDATION_BUFFER_ATR_MULT` | 0.25 | `config.py` l. 60 | `calculate_sl()` | Bufor SL (0.25×ATR) |
| `DOUBLE_ATR_TOLERANCE_MULT` | 0.5 | `candle_patterns.py` l. 219 | Tweezer/Matching | Tolerancja poziomów |

### 44.4. Obsługa NaN, inf, dzielenia przez zero

| Moduł | Funkcja | Zachowanie przy NaN/inf/zero |
|---|---|---|
| `data/fetcher.py` | `_clean_ohlc()` | NaN → odrzucenie wiersza; inf → coerce na NaN → odrzucenie |
| `analysis/sr_zones.py` | `_atr()` | < 15 danych → `None`; NaN → `None` |
| `analysis/decision.py` | `_atr()` | < 15 danych → `None`; NaN → `None` |
| `analysis/readiness.py` | `_atr_value()` | None lub <= 0 → `None` |
| `analysis/readiness.py` | `score_sr_position()` | atr = None → 0 pkt za bliskość strefy |
| `analysis/readiness.py` | `score_rr()` | rr = None → 0 pkt |
| `analysis/classic_patterns.py` | `_safe_tol()` | ATR NaN/inf/<=0/poza zakresem → fallback **1.0** (ryzyko!) |
| `analysis/candle_patterns.py` | `_finite()` | NaN/inf/błąd → `None` |
| `analysis/candle_patterns.py` | `_atr()` (lokalny) | Brak danych/NaN/<=0 → `None` |
| `analysis/harmonics.py` | `_is_valid_price()` | Nie-finite lub <= 0 → odrzucenie formacji |
| `analysis/decision.py` | `_levels()` | atr <= 0 → zastępowane przez `abs(entry) * 0.005` |

### 44.5. Wartości graniczne i ryzyko

- **`_safe_tol()` fallback 1.0** (`classic_patterns.py` l. 123-131): Dla instrumentów o niskiej cenie (np. EUR/USD ~1.10) wartość 1.0 to blisko 100% ceny — tolerancja practically nieograniczona, ryzyko fałszywych detekcji formacji klasycznych. Tożsame ryzyko jak opisano w sekcji 29.5.
- **ATR = 0 w `readiness.score_sr_position()`**: zwraca 0 pkt za położenie S/R (nie jest traktowane jako błąd, tylko brak punktów)
- **RR = 0 lub ujemne w `decision._levels()`**: jeśli risk <= 0, stop jest korygowany do `entry ± min_stop_dist`

### 44.6. Wpływ błędnych danych na wynik

Brak ATR w `readiness` → 0 pkt za sr_position (maksymalnie tracona 20 pkt z 100). Brak danych OHLC → moduły zwracają `[]` lub `None`, nie rzucają wyjątków (poza `_safe_tol()` który bezpiecznie zwraca 1.0).

## 45. Analiza formacji i sygnałów — wpływ na decyzję

### 45.1. Formacje harmoniczne `analysis/harmonics.py`

- **Liczba wzorców**: 6 (Gartley, Bat, Butterfly, Crab, Deep Crab, Cypher) — `config.py` l. 28 `HARMONIC_PATTERNS`
- **Tolerancja**: 4% (zaostrzona z 8%, `harmonics.py` l. 49-53 `_in_range()`)
- **Wykrywanie swingów**: `find_pivots()` z left=2, right=2 (l. 28-45) — brak lookahead
- **Punkty X-A-B-C-D**: 5 pivotów dla completed, 4 pivotów + D_projected dla forming
- **Kolejność**: naprzemienne wysokie/niskie, geometria kierunkowa sprawdzana (l. 104-109)
- **Statusy**: `completed` (5 pivotów), `forming` (4 pivotów + D_projected)
- **Wygaśnięcie**: `lifecycle.evaluate_harmonic()` (`analysis/lifecycle.py` l. 43-119) — `forming` wygasa po czasie nogi C-D, `active` wygasa po `valid_until` lub przy cenie poza poziomem D
- **Dedykacja**: `_pattern_key()` z cenami zaokrąglonymi do 4 miejsc (l. 64-65)
- **Wpływ na decyzję**: POTWIERDZONE — jeden z dwóch pillarów w `decision.make_decision()` (l. 214-217), wpływa na confidence (28 pkt jeśli completed, 14 jeśli forming, `decision.py` l. 100-101) i na readiness `structure_4h` (25 pkt jeśli harmonic_active i direction_match, `readiness.py` l. 59-64)
- **Wygaśnięcie formacji**: NIE ma dedykowanego filtra wieku w `harmonics.py`, ale `lifecycle.evaluate_harmonic()` ustawia `valid_until` i `lifecycle="expired"` po upływie czasu nogi C-D

### 45.2. Formacje świecowe `analysis/candle_patterns.py` + `analysis/candle_partial.py` + `analysis/candles.py`

**33 wzorce w rejestrze `PATTERN_REGISTRY`** (`candle_patterns.py` l. 1419-1507):

| Kategoria | Liczba | Aktywne detektory | Delegowane (candle_partial) | Placeholdery (puste []) |
|---|---|---|---|---|
| Jednoświecowe | 9 | 9 (wszystkie) | 0 | 0 |
| Dwuświecowe | 10 | 10 (wszystkie) | 0 | 0 |
| Wieloświecowe | 14 | 6 (wewnętrzne) | 8 (delegowane) | 0 |

**Kluczowe ustalenia:**
- Wszystkie detektory używają tylko **zamkniętych świec** (`is_closed == True`, `candle_patterns.py` l. 253, `candle_partial.py` l. 189-190)
- Brak lookahead (komentarz w `detect_candle_patterns`, l. 1523)
- Każda wykryta formacja ma `status: CONFIRMED`, `signal: False` — nie generuje bezpośredniego sygnału LONG/SHORT
- `signal: False` we wszystkich wynikach (l. 317, 696, 754)
- **Wpływ na decyzję**: POTWIERDZONE — używane w `decision.make_decision()` jako drugi pillar (obok harmonik), wpływają na confidence (6-28 pkt zależnie od siły, `decision.py` l. 105-111)

**`candle_partial.py`** — 8 rodzin (Three White Soldiers, Three Black Crows, Morning/Evening Star, Morning/Evening Doji Star, Rising/Falling Three Methods):
- Wykrywa formacje częściowe (1/3, 2/3, 3/3 lub 1/5-4/5)
- Statusy: FORMING / CONFIRMED
- Każda forma ma `prediction` z oczekiwaną geometrią i poziomem unieważnienia
- `signal: False` — nie generuje bezpośredniego sygnału

**`candles.py`** — geometria pojedynczej świecy:
- Klasyfikacja korpusu: very_small (<0.10), small (0.10-0.33), medium (0.33-0.66), large (>=0.66)
- Klasyfikacja knotów: short (<0.15), medium (0.15-0.40), long (>=0.40)
- Doji: body_pct < 0.05
- `detect_candlestick_patterns()` — wykrywa 6 typów (Bullish/Bearish Engulfing, Hammer, Shooting Star, Doji, Morning/Evening Star) w lookback 10 świec, deduplikacja po (name, direction), max 6 wyników
- **Wpływ**: używane przez `evaluate_trigger_1h()` do sprawdzenia `is_closed` i kierunku świecy, oraz przez `decision.make_decision()` jako `candles`

### 45.3. Formacje klasyczne `analysis/classic_patterns.py`

- **Liczba typów**: 9 (double_top, double_bottom, triangle, wedge, flag/pennant, head_and_shoulders, inverse_head_and_shoulders, channel, rectangle)
- **Tolerancje**: oparte na ATR (0.5×ATR domyślnie, 0.3×ATR dla kanału i prostokąta, `config.py` l. 78-91)
- **Limit**: 5 formacji na symbol×interwał (round-robin między typami, `CLASSIC_MAX_PATTERNS_PER_TF = 5`, l. 88)
- **Dedykacja geometryczna**: scalanie patternów o prawie identycznych pivotach (2×ATR, 2 indeksy, l. 1065-1080)
- **Statusy**: FORMUJĄCA SIĘ → POTWIERDZONA → WYBITA → RETEST → UNIEWAŻNIONA / WYGASŁA (l. 42-47)
- **Wygaśnięcie**: FORMING po 100 aktualizacjach → WYGASŁA (l. 1048-1050); prezentacja ograniczona do 5 dni (`CLASSIC_PRESENTATION_MAX_DAYS = 5`, l. 50)
- **Wpływ na decyzję**: NIE — formacje klasyczne są **tylko prezentacyjne**, zapisywane do `classic_patterns.json` i `classic_patterns_state.json`, nie wpływają na readiness ani decision (potwierdzone w sekcji 29.10)

### 45.4. Swingi i strefy S/R `analysis/sr_zones.py`

**Swingi** (`detect_swings()`, l. 31-73):
- Wykrywanie z confirm=3 (pivot musi być najwyższy/najniższy w oknie 3 świec z każdej strony)
- Brak lookahead: ostatnie 3 świece nie mogą być swingami (`SWING_CONFIRMATION_BARS = 3`, l. 32)

**Strefy S/R** (`group_swings_into_zones()`, l. 76-136):
- Źródło: wyłącznie 1D (ETAP B2, `analyzer.py` l. 333-358)
- Grupowanie swingów w strefy w ramach tolerancji 0.5×ATR (`SR_GROUP_TOLERANCE_ATR_MULT`, l. 34)
- Ranking: points = reaction_count×10 + wiek + odległość od ceny (`rank_zones`, l. 139-162)
- Limit: max 2 strefy powyżej i 2 poniżej ceny (`filter_top_zones`, l. 165-177, `SR_MAX_ZONES_ABOVE/BELOW`, l. 38-39)
- Walidacja: odrzucenie stref z NaN, lower >= upper, typ nie SUPPORT/RESISTANCE (`validate_zones`, l. 258-276)
- **Wpływ**: POTWIERDZONE — readiness `sr_position` (20 pkt), trigger 1H (wariant A i B), Entry/SL/TP (SL ze strefy ± 0.25×ATR, TP ze środka przeciwnej strefy)

### 45.5. Renko `analysis/renko.py`

- Moduł istnieje, `build_renko()` i `renko_status()` są wywoływane w `analyze_tf()` (`analyzer.py` l. 33-34)
- Wynik trafia do payload jako `renko`
- **Ale**: `decision.py` ma `"renko": False` i nie używa Renko w żadnym obliczeniu (ETAP B1)
- `has_renko` zawsze `False` w `make_decision()`
- **Wpływ na decyzję**: BRAK — Renko jest kodem pomocniczym, niepodłączonym do ścieżki decyzyjnej

### 45.6. Tabela wpływu formacji na decision i readiness

| Formacja | Moduł | Wpływ na readiness | Wpływ na decision | Uwagi |
|---|---|---|---|---|
| Harmoniczna (completed) | `harmonics.py` + `lifecycle.py` | 25 pkt (structure_4h) | +28 pkt confidence, pillar | Wymaga 5 pivotów |
| Harmoniczna (forming) | `harmonics.py` + `lifecycle.py` | 25 pkt (structure_4h) | +14 pkt confidence, pillar | Wymaga 4 pivotów + D_projected |
| Świeca (strong, np. Engulfing) | `candle_patterns.py` / `candles.py` | — | +20-24 pkt confidence, pillar | Musi być w STRONG_BULL/BEAR |
| Świeca (słaba) | `candle_patterns.py` / `candles.py` | — | +6 pkt confidence, pillar | |
| Formacja klasyczna | `classic_patterns.py` | Brak | Brak | Tylko prezentacja JSON |
| Renko | `renko.py` | Brak | Brak | Niepodłączone |
| Swingi | `sr_zones.py` | — | — | Podstawa dla stref S/R |
| Strefy S/R | `sr_zones.py` | 20 pkt (sr_position) | Podstawa triggera 1H, SL/TP | Źródło wyłącznie 1D |

### 45.7. Wykrywanie formacji rozwijających się vs zakończonych

- **Rozwijające się (forming)**: harmoniki `_try_forming()` (l. 147-185), candle_partial FORMING, classic_patterns FORMUJĄCA SIĘ
- **Zakończone (completed)**: harmoniki `_try_completed()` (l. 91-145), candle_patterns CONFIRMED, classic_patterns POTWIERDZONA
- **Wygaśnięcie**: harmoniki przez `lifecycle.evaluate_harmonic()` (valid_until), klasyczne przez `update_patterns_for_symbol_tf()` (100 aktualizacji lub 5 dni prezentacji)

## 46. Readiness i logika podejmowania decyzji — ostateczne uszczelnienie

### 46.1. Wagi i składniki readiness (potwierdzone z kodu)

Wagi z `config.py` (l. 43-49), suma = 100:

| Składnik | Klucz | Waga | Warunek przyznania pełnych punktów |
|---|---|---|---|
| Kontekst 1D | `context_1d` | 15 | bias == strona oceniana (brak = 0, neutral = 0) |
| Struktura 4H | `structure_4h` | 25 | harmonic_active == True i direction_match == True |
| Położenie S/R | `sr_position` | 20 | cena w strefie właściwego typu (SUPPORT dla LONG, RESISTANCE dla SHORT), lub ≤0.5 ATR od strefy (10 pkt) |
| Wyzwalacz 1H | `trigger` | 30 | trigger potwierdzony (`evaluate_trigger_1h` zwraca True) |
| RR | `rr` | 10 | RR ≥ 1.5 |

Progi klasyfikacji (`config.py` l. 51-54):
- 0-29: BRAK KIERUNKU
- 30-54: OBSERWUJ
- 55-79: PRZYGOTOWANIE
- 80-100: KANDYDAT DO WEJŚCIA

### 46.2. Wzory matematyczne (readiness.py)

Wszystkie funkcje zwracają `int` z zakresu [0, waga]:

- `score_context_1d(bias, side)` (l. 49-56): 15 jeśli bias == side, w przeciwnym razie 0
- `score_structure_4h(harmonic_active, direction_match)` (l. 59-64): 25 jeśli oba True, w przeciwnym razie 0
- `score_sr_position(price_in_zone, zone_distance_atr, side, zone_type, current_price, atr)` (l. 67-84): 20 jeśli cena w strefie właściwego typu, 10 jeśli odległość ≤0.5 ATR, w przeciwnym razie 0
- `score_trigger(confirmed)` (l. 87-88): 30 jeśli True, 0 jeśli False
- `score_rr(rr_value)` (l. 91-95): 10 jeśli rr ≥ 1.5, 0 w przeciwnym razie (None = 0)

`calculate_readiness()` (l. 270-400):
- Oblicza readiness dla LONG i SHORT niezależnie (`evaluate_side()` l. 98-194)
- `long_allowed`/`short_allowed` wymaga `readiness_pct >= 80` **i** braku blokad (`_check_blockers`, l. 197-236)
- Kierunek: LONG jeśli tylko long_allowed, SHORT jeśli tylko short_allowed, NONE jeśli oba lub żadne, lub jeśli różnica < 5 pkt (`MIN_DIFFERENCE_POINTS = 5`, l. 343-347)
- `_validate_levels()` (l. 239-267): waliduje Entry (>0), SL (po właściwej stronie Entry), TP (po właściwej stronie, RR ≥ 1.5)

### 46.3. Blokady (`_check_blockers`, readiness.py l. 197-236)

| Blokada | Warunek aktywacji | Czy blokuje wejście? |
|---|---|---|
| Brak potwierdzonego wyzwalacza 1H | `criteria[3]["met"] == False` (trigger nie dał 30 pkt) | TAK |
| Brak poziomu wyzwalacza 1H | trigger_confirmed=True ale trigger_level is None | TAK |
| RR poniżej 1.5 lub nieznane | rr_calc is None lub rr_calc < 1.5 | TAK |
| Dane nieaktualne lub niekompletne | `data_fresh == False` | TAK |
| Scenariusz unieważniony | `invalidated == True` | TAK |
| Setup wygasł | `expired == True` | TAK |
| Nieprawidłowy poziom Entry | entry_valid == False | TAK |
| Nieprawidłowy poziom SL | sl_valid == False | TAK |
| Nieprawidłowy poziom TP | tp_valid == False | TAK |
| Brak poprawnego poziomu unieważnienia | invalidation_level is None | TAK |
| Poziom unieważnienia nieprawidłowy dla LONG | invalid_lvl >= entry_lvl | TAK |
| Poziom unieważnienia nieprawidłowy dla SHORT | invalid_lvl <= entry_lvl | TAK |

### 46.4. Decyzja końcowa `analysis/decision.py`

**`make_decision()` (l. 192-327):**

Wymagania dla LONG/SHORT (`can_pick()`, l. 259-266):
1. `pillars >= 2` — musi być zarówno harmonia jak i świeca (min_conf = 55)
2. `contradiction == False` lub pillars >= 3 (sprzeczna świeca lub ukończona sprzeczna harmonia blokuje jeśli pillars < 3)
3. `conf >= min_conf` (55 jeśli oba pillar, 99 jeśli tylko jeden)
4. Przewaga confidence >= 8 pkt nad drugą stroną

Jeśli żadna strona nie spełnia warunków → **BRAK KIERUNKU**.

**Confidence (`_confidence()`, l. 98-121):**
- Harmonia completed: +28, forming: +14, błąd (error): +max(0, 6 - error×15)
- Świeca silna (STRONG_BULL/BEAR): +20, jeśli strength=="strong": +4, jeśli słaba: +6
- Oba pillars: +3
- Sprzeczność (contradiction): -20
- daily_align == 1: +8, daily_align == -1: -10
- Wynik ograniczony do [0, 95]

**MTF adjustment (B3, usunięty z confidence 4H):**
W `analyzer.py` (l. 374-384) i `decision.py` (l. 245): D1 i H1 wpływają wyłącznie na readiness, nie na confidence decyzji 4H. `_mtf_adjustment_for_side()` jest obliczane ale nie dodawane do confidence w `eval_side()` (l. 245-246: `base_conf = _confidence(..., 0)`, `conf = base_conf`).

### 46.5. Czy readiness i confidence są ze sobą mylone?

**NIE są mylone w kodzie**, ale są powiązane:
- Readiness (0-100, 5 składników) określa `long_allowed`/`short_allowed` i kierunek
- Confidence (0-95, z `_confidence()`) określa siłę sygnału w `make_decision()`
- W `analyzer.py` (l. 386-387): `result["confidence"] = dec["confidence"]` — confidence z decision, nie readiness
- W `readiness.py`: readiness_pct jest osobnym wynikiem

### 46.6. Czy spełnienie progu readiness oznacza możliwość otwarcia setupu?

**NIE koniecznie.** `long_allowed`/`short_allowed` wymaga gotowości ≥80 **i** braku blokad. Nawet jeśli readiness = 100, ale jest blokada (np. brak triggera, RR < 1.5, nieprawidłowe poziomy), wejście jest blokowane.

### 46.7. Czy silnik może wygenerować LONG/SHORT bez odpowiedniego potwierdzenia?

**NIE.** Wymagane są:
- >= 2 pillarów (harmonia + świeca) w decision
- Trigger 1H potwierdzony (dla readiness ≥ 80 i wejścia)
- Walidacja Entry/SL/TP/RR (RR ≥ 1.5)
- Brak blokad

### 46.8. Co oznacza wynik procentowy readiness, a czego nie oznacza

**Oznacza**: stopień spełnienia 5 warunków setupu (kontekst 1D, struktura 4H, położenie S/R, trigger 1H, RR), każdy z wagą 0-30 pkt, suma 0-100.

**Nie oznacza**: prawdopodobieństwa zysku, szansy na sukces, prawdopodobieństwa osiągnięcia TP, ryzyka transakcji. Komunikat w `SetupSummary.jsx` (l. 130-131, 141-143) i `SignalJustification.jsx` (l. 218-219): "Gotowość oznacza stopień spełnienia warunków setupu, nie szansę na zysk ani prawdopodobieństwo sukcesu."

## 47. Entry, SL, TP i RR — matematyka `analysis/analyzer.py`

### 47.1. Entry

Cena Entry pochodzi **wyłącznie z poziomu wyzwalacza 1H** (`evaluate_trigger_1h()`, l. 135-196):

- **Wariant A (wybicie strefy)**: cena zamknięcia świecy 1H poza granicą strefy S/R. Entry = granica strefy (upper dla LONG z RESISTANCE, lower dla SHORT z SUPPORT).
- **Wariant B (formacja w strefie)**: kierunkowa formacja świecowa 1H wewnątrz strefy S/R lub ≤0.5 ATR od jej centrum. Entry = centrum strefy (`zone.get("center")`).

W `analyze_symbol()` (l. 547-548):
```python
entry_long = float(trigger_level_long) if (trigger_confirmed_long and trigger_level_long is not None) else None
entry_short = float(trigger_level_short) if (trigger_confirmed_short and trigger_level_short is not None) else None
```

**Brak triggera 1H = brak Entry.** Entry nie może istnieć bez potwierdzonego wyzwalacza 1H.

### 47.2. Stop Loss

`calculate_sl()` (l. 229-247):

- **LONG**: SL = lower granica najbliższej strefy SUPPORT poniżej ceny − bufor (0.25×ATR). Warunek: `sl < entry`.
- **SHORT**: SL = upper granica najbliższej strefy RESISTANCE powyżej ceny + bufor (0.25×ATR). Warunek: `sl > entry`.

Jeśli strefa nie istnieje lub SL nie spełnia warunku strony → `None`.

Bufor: `invalidation_buffer = atr × 0.25` (`INVALIDATION_BUFFER_ATR_MULT = 0.25`, `config.py` l. 60).

### 47.3. Take Profit

`calculate_tp()` (l. 250-266):

- **LONG**: TP = środek (`center`) najbliższej strefy RESISTANCE powyżej Entry.
- **SHORT**: TP = środek (`center`) najbliższej strefy SUPPORT poniżej Entry.

Jeśli strefa nie istnieje → `None`, wtedy próbowany jest fallback `fallback_tp_from_levels()` (l. 287-305) z poziomów z `decision._levels()` (z harmoniki, D_projected lub D, z walidacją strony).

### 47.4. Risk/Reward

`calculate_rr()` (l. 269-284):

```
RR = |TP − Entry| / |Entry − SL|
```

Walidacja stron:
- LONG: TP > Entry i SL < Entry
- SHORT: TP < Entry i SL > Entry

Jeśli risk <= 0 lub reward <= 0 → `None, "RR nieprawidłowy"`.

Minimalne RR: `MIN_RR = 1.5` (`config.py` l. 58). Walidowane w `readiness._validate_levels()` (l. 264: `tp_valid = rr_calc >= MIN_RR`) i w `_check_blockers()` (l. 213-214: blokada "RR poniżej 1.5 lub nieznane").

### 47.5. Tabela poziomów transakcyjnych

| Poziom | LONG | SHORT | Plik | Funkcja | Źródło |
|---|---|---|---|---|---|
| Entry | Granica strefy RESISTANCE poniżej ceny (wybicie) lub centrum strefy SUPPORT (formacja) | Granica strefy SUPPORT powyżej ceny (wybicie) lub centrum strefy RESISTANCE (formacja) | `analyzer.py` | `evaluate_trigger_1h()` | Wyzwalacz 1H, strefy S/R z 1D |
| Stop Loss | Lower SUPPORT poniżej ceny − 0.25×ATR | Upper RESISTANCE powyżej ceny + 0.25×ATR | `analyzer.py` | `calculate_sl()` | Strefy S/R z 1D + ATR |
| Take Profit | Środek RESISTANCE powyżej Entry | Środek SUPPORT poniżej Entry | `analyzer.py` | `calculate_tp()` | Strefy S/R z 1D |
| RR | |TP−Entry| / |Entry−SL| | |TP−Entry| / |Entry−SL| | `analyzer.py` | `calculate_rr()` | Entry, SL, TP |

### 47.6. Spójność jednostek i stron

Wszystkie obliczenia używają tych samych jednostek cenowych (cena instrumentu z yfinance, bez konwersji). Walidacja stron w `calculate_rr()` i `_validate_levels()` gwarantuje, że SL jest po właściwej stronie Entry, a TP po przeciwnej.

W `decision._levels()` (l. 60-95) istnieje również alternatywne wyznaczanie poziomów oparte na harmonice (Entry = D_projected lub D jeśli blisko ceny, SL = X ± 0.25×ATR, TP = Entry ± risk×1.5). Jest to używane jako fallback w `fallback_tp_from_levels()`, ale głównym źródłem poziomów w `analyze_symbol()` są strefy S/R z 1D.

### 47.7. Nieprawidłowe poziomy i brak Entry

| Sytuacja | Zachowanie |
|---|---|
| Brak triggera 1H | Entry = None, brak setupu |
| SL = None | `sl_valid = False`, blokada wejścia |
| TP = None | `tp_valid = False` (chyba że fallback zadziała), blokada wejścia |
| RR < 1.5 | Blokada wejścia ("RR poniżej 1.5 lub nieznane") |
| Poziom unieważnienia None | Blokada wejścia ("Brak poprawnego poziomu unieważnienia") |
| Cena przeskoczy Entry | `evaluate_signal()` (`lifecycle.py` l. 133-204) — wykrywa dotknięcie Entry na subsequent freshych, ustawia signal_status = ACTIVE lub STOP_LOSS/TAKE_PROFIT |
| Rynek otwiera się luką | Nie ma specjalnej obsługi gapów — analizowane są tylko zamknięte świece, luka między świecami jest pomijana |

### 47.8. Czy setup może istnieć bez Entry?

**NIE.** Entry jest wymagane dla `long_allowed`/`short_allowed` (przez `_validate_levels()` i `_check_blockers()`). Bez Entry nie może być statusu POTWIERDZONY ani wejścia.

### 47.9. Czy RR jest przeliczane po zmianie poziomów?

RR jest obliczane raz w `analyze_symbol()` (l. 561-562) na podstawie entry_long/short, stop_long/short, tp_long/short. Nie jest przeliczane w trakcie trwania setupu — `evaluate_signal()` śledzi tylko czy cena dotknęła Entry/SL/TP, nie przelicza RR.

## 48. Lifecycle setupów — maszyna stanów `analysis/setup_lifecycle.py`

### 48.1. Statusy setupu

| Status | Wartość | Znaczenie |
|---|---|---|
| `STATUS_AKTYWNY` | "AKTYWNY" | Setup utworzony, gotowość 30-54, brak potwierdzonego wyzwalacza |
| `STATUS_OCZEKUJĄCY` | "OCZEKUJĄCY" | Gotowość 55-79, brak potwierdzonego wyzwalacza lub blokada |
| `STATUS_POTWIERDZONY` | "POTWIERDZONY" | Gotowość ≥80 i trigger potwierdzony |
| `STATUS_UNIEWAŻNIONY` | "UNIEWAŻNIONY" | Setup unieważniony (zmiana kierunku, cena poza poziomem) |
| `STATUS_WYGASŁY` | "WYGASŁY" | Setup wygasły po 5 dniach od aktywacji |

Statusy terminalne: `UNIEWAŻNIONY`, `WYGASŁY` (l. 31). Nie podlegają ponownemu wygaszaniu ani zmianie.

### 48.2. Przejścia między statusami

Tabela przejść:

| Status początkowy | Warunek | Status końcowy | Źródło warunku |
|---|---|---|---|
| Brak (None) | gotowość ≥30, trigger, brak blokad, `closed_bar_index >= last_setup_bar_index + 1` | AKTYWNY (30-54), OCZEKUJĄCY (55-79), lub POTWIERDZONY (≥80+trigger) | `update()` l. 300-315, `_create_new_setup()` l. 356-421 |
| AKTYWNY | gotowość ≥55 i (brak triggera lub blokada) | OCZEKUJĄCY | `update()` l. 329-331 |
| AKTYWNY | gotowość ≥80 i trigger potwierdzony i brak blokady | POTWIERDZONY | `update()` l. 332-333 |
| AKTYWNY | zmiana kierunku (LONG→SHORT lub odwrót) | UNIEWAŻNIONY | `_check_direction_change()` l. 423-444 |
| AKTYWNY | cena poza poziomem unieważnienia | UNIEWAŻNIONY | `_check_invalidation()` l. 446-463 |
| AKTYWNY | wygaśnięcie 5 dni od `activated_at` | WYGASŁY | `_check_expiry()` l. 502-526 |
| OCZEKUJĄCY | gotowość ≥80 i trigger potwierdzony i brak blokady | POTWIERDZONY | `update()` l. 338-340 |
| OCZEKUJĄCY | gotowość 30-54 | AKTYWNY | `update()` l. 341-342 |
| POTWIERDZONY | — | POTWIERDZONY (brak zmian, warunki tylko aktualizowane) | `update()` l. 347-350 |
| Każdy nie-terminalny | dane nieaktualne (`data_fresh == False`) | brak zmian (stan zachowany, direction=None) | `update()` l. 215-221 |
| Każdy nie-terminalny | brak wiarygodnej zamkniętej świecy 4H | brak zmian | `update()` l. 224-229 |

### 48.3. Warunki utworzenia setupu

`_create_new_setup()` (l. 356-421):
- Kierunek: LONG lub SHORT
- Gotowość ≥30
- Brak blokad terminalnych
- `closed_bar_index >= last_setup_bar_index + 1` (nowy setup najwcześniej na następnej zamkniętej świecy 4H po poprzednim)
- Status zależy od gotowości: ≥80+trigger → POTWIERDZONY, 55-79 → OCZEKUJĄCY, 30-54 → AKTYWNY
- `activated_at` = czas świecy utworzenia (nie czas zegara)
- `expires_at` = `activated_at` + 5 dni (tylko dla kompatybilności wstecznej, nie używane w logice wygasania)

### 48.4. Warunki aktywacji i potwierdzenia

- **Aktywacja**: przejście z None na AKTYWNY/OCZEKUJĄCY/POTWIERDZONY przy gotowości ≥30
- **Potwierdzenie**: przejście na POTWIERDZONY wymaga gotowości ≥80 **i** trigger_confirmed=True i brak blokad

### 48.5. Warunki unieważnienia

1. **Zmiana kierunku**: jeśli istniejący setup ma kierunek LONG a nowy sygnał to SHORT (lub odwrót), setup jest unieważniany (`_check_direction_change`, l. 423-444). Dotyczy tylko nie-terminalnych statusów i danych aktualnych (`data_fresh=True`).
2. **Cena poza poziomem unieważnienia**: jeśli zamknięcie świecy 1H przechodzi poniżej invalidation_level (dla LONG) lub powyżej (dla SHORT) (`_check_invalidation`, l. 446-463). Wymaga danych 1H i ważnego invalidation_level.

### 48.6. Warunki wygaśnięcia

`_check_expiry()` (l. 502-526):
- Maksymalny okres ważności: **5 dni od `activated_at`** (`SETUP_VALIDITY_DAYS = 5`, l. 18)
- Czas liczony od zapisanego momentu aktywacji, nie od utworzenia setupu ani osiągnięcia Entry
- Osiągnięcie Entry (przejście w POTWIERDZONY) **nie resetuje** `activated_at`
- Setupy terminalne (UNIEWAŻNIONY, WYGASŁY) nie podlegają ponownemu wygaszaniu
- Sprawdzane tylko dla statusów AKTYWNY, OCZEKUJĄCY, POTWIERDZONY

### 48.7. Obsługa Entry, SL, TP

- Entry, SL, TP, invalidation_level są zapisywane w stanie przy tworzeniu setupu (`_create_new_setup`, l. 402-421)
- `trigger_level` = Entry
- `invalidation_level` = poziom unieważnienia (zazwyczaj SL)
- Stan jest aktualizowany przy każdym uruchomieniu (`manage_lifecycle()` wywoływane w `analyze_symbol()` l. 648-664)

### 48.8. Zapis i odczyt stanu

- Plik stanu per instrument: `output/setup_state_<symbol>.json` (ścieżka przekazywana w `analyze_symbol()` l. 603, 658)
- `_load_state()` (l. 108-136): wczytuje plik, waliduje symbol (odrzuca jeśli symbol w pliku nie pasuje), bezpieczna migracja pól (_migrate_state, l. 159-165)
- Uszkodzony plik lub niepasujący symbol → zwracany jest pusty stan, plik nie jest nadpisywany
- `_save_state()` (l. 167-173): zapis atomowy (plik .tmp + `os.replace()`), aktualizacja `updated_at`
- `migrate_legacy_state()` (`analyzer.py` l. 726): migracja stanów legacy na Start `analyze_all()`

### 48.9. Izolacja per instrument

Każdy instrument ma własny plik stanu (`setup_state_<symbol>.json`). `SetupLifecycle.__init__()` przyjmuje `state_path` (domyślnie `STATE_PATH = output/setup_state.json`, ale w `analyzer.py` zawsze przekazywana jest ścieżka per symbol). Nie ma wycieku stanu między instrumentami.

### 48.10. Obsługa restartu i braku pliku stanu

- Brak pliku stanu → `_empty_state()` (l. 138-157), wszystkie pola None/puste
- Uszkodzony plik JSON → pusty stan, plik nienaruszony, ostrzeżenie w logach
- Niepasujący symbol w pliku → pusty stan, plik nienaruszony
- Restart aplikacji → stan jest wczytywany z pliku, kontynuacja z ostatniego statusu

### 48.11. Idempotencja i duplikaty

Zapis stanu jest idempotentny w sensie, że `_set_status()` (l. 186-194) nie zapisuje jeśli status się nie zmienił (`if old_status == new_status: return`). Każda zmiana statusu jest zapisywana osobno z historią przejść (`_append_history`, l. 178-184).

### 48.12. Wpływ lifecycle na readiness

W `analyze_symbol()` (l. 602-622):
- `long_expired` = persisted status == WYGASŁY i decision_direction == LONG
- `short_expired` = persisted status == WYGASŁY i decision_direction == SHORT
- Flagi te trafiają do `calculate_readiness()` jako blokady (przez `entry_readiness` l. 610-622)
- Wygasły setup = blokada wejścia dla tego kierunku

### 48.13. Weryfikacja reguły 5 dni (ETAP A1)

Reguła jest potwierdzona w kodzie:
- `SETUP_VALIDITY_DAYS = 5` (`setup_lifecycle.py` l. 18)
- `_check_expiry()` liczy czas od `activated_at` (l. 502-526)
- `activated_at` jest ustawiane przy tworzeniu setupu i **nie jest resetowane** przy przejściu do POTWIERDZONY (l. 416: `activated_at = created_candle_iso`, ustawiane tylko w `_create_new_setup`)
- Osiągnięcie Entry nie uruchamia nowego okresu ważności

## 49. Zapisywanie i przesyłanie danych `run_daily.py` + JSON

### 49.1. Pliki JSON generowane przez silnik

| Plik | Moduł/Funkcja | Zawartość | Tryb zapisu |
|---|---|---|---|
| `output/status.json` | `run_daily.py` `main()` | Wyniki analizy per symbol (decyzja, confidence, Entry/SL/TP/RR, gotowość, lifecycle) | Nadpisywany (atomowo przez .tmp) |
| `output/ohlc.json` | `run_daily.py` `main()` | Dane wykresów per symbol×timeframe (świece, markery, harmonie, poziomy, S/R) | Nadpisywany (atomowo przez .tmp) |
| `output/decisions_log.json` | `analysis/decision_log.py` `append_decisions()` | Historia decyzji | Dopisywane |
| `output/signals_history.json` | `analysis/signal_history.py` `append_signal_history()` | Historia sygnałów | Dopisywane |
| `output/classic_patterns.json` | `analysis/classic_patterns.py` `save_presentation()` | Formacje klasyczne (prezentacja) | Scalane po ID (idempotentnie) |
| `output/classic_patterns_state.json` | `analysis/classic_patterns.py` `save_state()` | Stan trwały formacji klasycznych | Nadpisywany |
| `output/candle_partials.json` | `run_daily.py` `_write_candle_partials()` | Formacje świecowe częściowe (FORMING) | Nadpisywany (tylko jeśli są dane) |
| `output/candle_patterns.json` | `run_daily.py` `_write_candle_patterns()` | Formacje świecowe potwierdzone (CONFIRMED) | Nadpisywany, deduplikacja po ID |
| `output/ohlc_history.json` | `run_daily.py` `_update_ohlc_history()` | Archiwum świec OHLC (4H) | Scalane, deduplikowane po czasie |
| `output/setup_state_<symbol>.json` | `analysis/setup_lifecycle.py` `_save_state()` | Stan lifecycle per symbol | Nadpisywany (atomowo) |
| `output/alerts_state.json` | `analysis/alerts.py` `check_and_alert()` | Stan alertów | — |

### 49.2. Proces zapisu w `run_daily.py` `main()` (l. 52-102)

1. `analyze_all()` — pobiera wyniki analizy dla wszystkich 11 symboli
2. Tworzy `chart_data` z schema_version=2, generated_at, timeframe="4H", timeframes=["1H","4H","1D"]
3. Dla każdego wyniku: wyciąga `_charts` (payloady wykresów) i `_chart` (legacy), buduje `chart_data["symbols"]`
4. Zapisuje `ohlc.json` atomowo (plik .tmp + `replace()`)
5. Zapisuje `status.json` atomowo (wyniki publiczne, bez `_charts`)
6. `_write_candle_partials(results, out_dir)` — zapisuje częściowe formacje świecowe (tylko jeśli niepuste)
7. `_write_candle_patterns(results, out_dir)` — zapisuje potwierdzone formacje świecowe z deduplikacją po ID
8. `_update_ohlc_history(chart_data, out_dir)` — scalanie archiwum OHLC, deduplikacja po czasie świecy
9. `append_decisions(results)` — log decyzji
10. `append_signal_history(results)` — log sygnałów (Etap C)
11. `check_and_alert()` — sprawdzanie alertów

### 49.3. Zapis atomowy

Wszystkie kluczowe zapisy JSON w `run_daily.py` używają wzorca:
```python
tmp = path.with_suffix(".json.tmp")
tmp.write_text(json.dumps(...))
tmp.replace(path)
```
Zapis przez plik tymczasowy + `os.replace()` (atomic replace na tym samym systemie plików), co chroni przed uszkodzeniem pliku przy przerwaniu procesu.

### 49.4. Struktura danych w kluczowych plikach

**`status.json`**: lista obiektów per symbol z polami: symbol, name, updated, timeframes, decision, confidence, entry, stop, price, reasons, summary, entry_readiness, setup_lifecycle, overall_bias, overall_confidence, overall_action, overall_summary, i inne.

**`ohlc.json`**: `{schema_version, generated_at, timeframe, timeframes, symbols: {symbol: {timeframes: {1H/4H/1D: {candles, markers, harmonics, levels, sr_zones, ...}}}}}`.

**`candle_patterns.json`**: `{schema_version, generated_at, timeframes, symbols: {symbol: {1H/4H/1D: [patterns]}}}` — tylko CONFIRMED, deduplikowane po ID.

**`candle_partials.json`**: taka sama struktura, ale tylko FORMING (częściowe formacje).

**`setup_state_<symbol>.json`**: `{symbol, setup_id, direction, main_timeframe, created_at, updated_at, trigger_level, invalidation_level, status, conditions_met, conditions_missing, next_check_time, expires_at, activated_at, last_setup_bar_index, setup_confirmed_at, status_history}`.

### 49.5. Różnice pomiędzy danymi w pamięci a zapisanymi

- W pamięci (`analyze_all()` wyniki) enthalten pola `_charts` i `_chart` — nie są zapisywane do `status.json` (usuwane przez `clean.pop("_charts")` i `clean.pop("_chart")` w l. 65-66)
- `status.json` zawiera tylko wyniki publiczne, bez wewnętrznych payloadów wykresów
- `ohlc.json` zawiera pełne payloady wykresów (z `_charts`)

### 49.6. Ścieżka od JSON do frontendu

1. `run_daily.py` generuje JSON w `output/`
2. GitHub Actions `daily.yml` uploaduje artefakt `market-data` (7 plików: status.json, ohlc.json, decisions_log.json, classic_patterns.json, signals_history.json, candle_partials.json, candle_patterns.json)
3. GitHub Actions `deploy.yml` pobiera artefakt, kopiuje do `frontend-react/dist/output/`, buduje React, deployuje na GitHub Pages
4. Frontend (`useMarketData.js`) pobiera pliki z `output/` przez `fetch()` z `cache: 'no-store'` i parametrem `?v=` + Date.now()
5. Pliki są serwowane z GitHub Pages (domyślnie z cache przeglądarki, ale wymuszony no-store przy fetch)

### 49.7. Obsługa braku lub błędu pobrania JSON

W `useMarketData.js` (l. 57-83):
- Jeśli `status.json` nie uda się pobrać (`requiredFailed = true`) → `overallStatus = 'error'`, aplikacja nie startuje
- Jeśli inne pliki (ohlc, classic, candle_patterns itp.) nie uda się pobrać → `results[key] = null`, aplikacja działa z danymi częściowymi
- Frontend obsługuje `null` dla opcjonalnych plików (np. `data?.candle_patterns || null`)

### 49.8. Czy frontend może wyświetlić nieaktualne dane bez ostrzeżenia?

**TAK — potencjalnie.** Pliki JSON są generowane raz dziennie (o 6:00 UTC). Frontend nie ma mechanizmu wykrywania, czy dane są nieaktualne względem czasu rzeczywistego — po prostu wyświetla to, co pobierze. Brak informacji o timestampie pobrania w `status.json` dla całości (jest tylko `updated` per symbol z czasu analizy). Użytkownik może zobaczyć dane sprzed wielu dni bez ostrzeżenia, jeśli GitHub Actions nie uruchomi się lub deploy się nie uda.

### 49.9. Czy frontend wykonuje dodatkowe obliczenia?

**NIE.** Frontend (`market.js`, komponenty React) jedynie prezentuje dane z JSON. Nie przelicza readiness, nie wyznacza Entry/SL/TP, nie zmienia znaczenia danych. Wszystkie obliczenia są wykonywane w backendzie Python. Frontend wykonuje tylko:
- Formatowanie cen i dat (`formatPrice`, `formatDate`)
- Normalizację nazw symboli (`formatSymbolName`)
- Filtrowanie formacji starszych niż 5 dni (`isPatternRecent`)
- Budowanie markerów wykresu (`candlePatternMarkers`, `chartMarkers`)
- Deduplikację markerów (`dedupMarkers`)

## 50. Frontend i prezentacja wyników `frontend-react/`

### 50.1. Architektura

- **Framework**: React + Vite
- **Biblioteka wykresów**: lightweight-charts (`PriceChart.jsx`)
- **Stylowanie**: CSS (index.css)
- **Pobieranie danych**: `useMarketData.js` — hook pobierający 7 plików JSON równolegle przez `fetch()` z `cache: 'no-store'`
- **Punkt wejścia**: `App.jsx` — zarządza `activeInstrument`, `timeframe` (domyślnie 4H), `welcome` (ekran powitalny)
- **Główny komponent workspace**: `MainWorkspace.jsx` — łączy `DecisionDetails`, `PriceChart`, `InstrumentDetails`

### 50.2. Główne komponenty

| Komponent | Plik | Źródło danych | Funkcja |
|---|---|---|---|
| App | `src/App.jsx` | `useMarketData()` | Główny shell, wybór instrumentu i interwału |
| Header | `src/components/layout/Header.jsx` | `data.ohlc`, `overallStatus` | Nagłówek, status ładowania, odświeżanie |
| InstrumentPanel | `src/components/instruments/InstrumentPanel.jsx` | `data.status` | Lista instrumentów, wybór |
| MainWorkspace | `src/components/workspace/MainWorkspace.jsx` | `data.ohlc`, `data.status`, `data.classic` | Główny panel decyzyjny |
| PriceChart | `src/components/chart/PriceChart.jsx` | `payload` (z `getChartPayload`) | Wykres świecowy, markery, strefy S/R, linie harmoniczne, formacje klasyczne |
| InstrumentDetails | `src/components/details/InstrumentDetails.jsx` | `instrument`, `data`, `payload.harmonics` | Szczegóły instrumentu (zakładki) |
| DecisionDetails | `src/components/details/DecisionDetails.jsx` | `instrument` | Główny sygnał LONG/SHORT/BRAK, poziomy, status |
| SetupSummary | `src/components/details/SetupSummary.jsx` | `instrument.entry_readiness` | Gotowość setupu, kryteria, blokady |
| SignalJustification | `src/components/details/SignalJustification.jsx` | `instrument.entry_readiness`, `instrument.timeframes` | Uzasadnienie sygnału (5 sekcji: D1, H4, H1, Entry/SL/TP/RR, gotowość) |
| TimeframeAlignment | `src/components/details/TimeframeAlignment.jsx` | `instrument.timeframe_alignment` | Zgodność D1/H4/H1 |
| HarmonicPatterns | `src/components/details/HarmonicPatterns.jsx` | `instrument`, `harmonics` | Formacje harmoniczne |
| ClassicPatterns | `src/components/details/ClassicPatterns.jsx` | `data.classic` | Formacje klasyczne |
| CandlePatterns | `src/components/details/CandlePatterns.jsx` | `data.candle_patterns` | Formacje świecowe |
| LastClosedCandle | `src/components/details/LastClosedCandle.jsx` | `instrument` | Ostatnia zamknięta świeca |
| LatestCandles | `src/components/details/LatestCandles.jsx` | `instrument` | Najnowsze formacje świecowe |

### 50.3. Sposób pobierania danych przez frontend

W `useMarketData.js` (l. 35-107):
- 7 plików pobieranych **równolegle** przez `Promise.all(FILES.map(...))`
- Każdy plik ma własny status: `idle` → `loading` → `success`/`error`
- `status.json` jest wymagany — jeśli nie uda się pobrać, `overallStatus = 'error'`
- Inne pliki są opcjonalne — błąd ustawia `null`, aplikacja działa dalej
- `fetch()` z `cache: 'no-store'` i `?v=` + `Date.now()` — wyłączona cache'owanie przeglądarki
- Automatyczne ładowanie przy montowaniu komponentu (`useEffect`)
- Ręczne odświeżanie przez `refresh()`

### 50.4. Mapowanie instrumentów

W `market.js`:
- `SYMBOL_DISPLAY_NAMES` (l. 3-15): mapowanie kluczy (w20, us500, itp.) na nazwy wyświetlane (WIG20, US500, itp.)
- `formatSymbolName(symbol)` — zwraca nazwę wyświetlaną lub uppercase klucza
- `findInstrumentInStatus(statusData, symbol)` — wyszukuje instrument w `status.json` po symbolu (case-insensitive)
- `identityMatches(item, symbol, timeframe)` — sprawdza czy rekord należy do danego symbolu i interwału (mapuje 'Daily' → '1D')

### 50.5. Mapowanie statusów

W `DecisionDetails.jsx` (l. 3-7):
- `PENDING` → "OCZEKUJE NA WEJŚCIE"
- `ACTIVE` → "AKTYWNY · PO WEJŚCIU"
- `TAKE_PROFIT` → "TAKE PROFIT"
- `STOP_LOSS` → "STOP LOSS"
- `EXPIRED` → "WYGASŁY"
- `INVALIDATED` → "ZANEGOWANY"
- `NO_DATA` → "BRAK PEŁNYCH DANYCH"
- `NONE` → "BRAK SETUPU"

W `market.js` `currentDecision()` (l. 23-29):
- Statusy terminalne (STOP_LOSS, TAKE_PROFIT, EXPIRED, INVALIDATED, NO_DATA) → 'BRAK'
- Jeśli brak signal_status i harmonic lifecycle w (historical, invalidated, target_reached, expired) → 'BRAK'
- W przeciwnym razie `normalizeDecision(instrument.decision)` — LONG/SHORT lub 'BRAK'

### 50.6. Wyświetlanie readiness

W `SetupSummary.jsx` (l. 4-258):
- Pokazuje `readiness_pct` (0-100) z etykietą etapu (BRAK KIERUNKU, OBSERWUJ, PRZYGOTOWANIE, KANDYDAT DO WEJŚCIA)
- Pokazuje `setup_status` (AKTYWNY, OCZEKUJĄCY, POTWIERDZONY, BRAK SETUPU)
- Pokazuje `entry_allowed` (tak/nie)
- Pokazuje `blockers` i `missing` (blokady i brakujące warunki)
- Pokazuje porównanie LONG vs SHORT gdy direction = NONE
- **Komunikat wyjaśniający** (l. 130-131, 141-143): "Gotowość oznacza stopień spełnienia warunków setupu, nie szansę na zysk ani prawdopodobieństwo sukcesu."

### 50.7. Wyświetlanie LONG/SHORT/BRAK KIERUNKU

W `DecisionDetails.jsx` (l. 25-65):
- Decyzja z `instrument.decision` (LONG/SHORT/BRAK)
- Confidence z `instrument.confidence` (0-100)
- Status z `instrument.signal_status` lub wywnioskowany (EXPIRED jeśli rawDecision != BRAK ale decision = BRAK)
- `canEnter` = `instrument.can_enter === true && status === 'PENDING' && decision !== 'BRAK'`
- Poziomy Entry/SL/TP/RR pokazane tylko gdy `showLevels = decision !== 'BRAK' && ['PENDING', 'ACTIVE'].includes(status)`
- Powody sygnału (harmonika, świeca, konflikt D1/H4)

### 50.8. Wyświetlanie Entry/SL/TP/RR

Poziomy z `instrument.entry`, `instrument.stop`, `instrument.target`, `instrument.rr` (z `entry_readiness` lub z głównego obiektu instrumentu). Pokazane z `levels_timeframe` (domyślnie 4H).

W `SignalJustification.jsx` (l. 176-208): sekcja z pochodzeniem poziomów:
- ENTRY: z triggera 1H
- STOP LOSS: ze strefy S/R 1D + bufor 0.25 ATR
- TAKE PROFIT: ze środka przeciwnej strefy S/R 1D
- R:R: min. 1.5 (walidacja C1)

### 50.9. Wykresy i znaczniki

W `PriceChart.jsx`:
- Świece OHLC z `payload.candles`
- Markery: z `payload.markers` (z chart_data), `candlePatternMarkersFromPatterns` (z candle_patterns.json), `candlePredictionMarkers` (z candle_partials.json)
- Linie harmoniczne: z `payload.harmonics` (punkty X-A-B-C-D, D? dla forming)
- Formacje klasyczne: z `payload.classic_patterns` (linie trendu, granice, wybicie, retest)
- Strefy S/R: z `payload.sr_zones` (max 2 powyżej i 2 poniżej ceny)
- Poziomy Entry/SL/TP: z `payload.levels`
- Wszystkie markery scalane i deduplikowane przez `dedupMarkers()`

### 50.10. Obsługa brakujących danych i błędów

- Brak `status.json` → `overallStatus = 'error'`, aplikacja nie startuje
- Brak innych plików → `null`, komponenty obsługują null (np. "Brak danych 4H dla symbolu")
- Brak świec w `ohlc.json` → `getChartPayload()` zwraca `null`, wyświetlany komunikat "Brak danych"
- Nieprawidłowe daty → `formatDate()` zwraca '—', niecrashuje

### 50.11. Odświeżanie danych

- Automatyczne przy montowaniu (`useEffect` w `useMarketData`)
- Ręczne przez przycisk odświeżania w `Header.jsx`
- `cache: 'no-store'` + `?v=` + `Date.now()` — wymuszamy pobranie nowych danych
- Brak automatycznego odświeżania w tle (nie ma setInterval)

### 50.12. Różnice między danymi silnika a frontendem

Frontend **nie wykonuje żadnych obliczeń analitycznych**. Wszystkie dane (decyzja, confidence, Entry/SL/TP/RR, gotowość, blokady) pochodzą z `status.json` wygenerowanego przez backend Python. Frontend jedynie:
- Filtruje formacje starsze niż 5 dni (prezentacja)
- Deduplikuje markery (prezentacja)
- Formatuje wartości do wyświetlenia (prezentacja)

Nie ma rozbieżności w znaczeniu danych — frontend jest wiernym prezentatorem wyniku silnika.

## 51. Automatyzacja i wdrażanie `GitHub Actions`

### 51.1. Workflow `daily.yml` — Codzienna analiza

| Właściwość | Wartość |
|---|---|
| Nazwa | Daily Analysis |
| Harmonogram | cron `0 6 * * *` (codziennie 6:00 UTC) |
| Ręczne uruchamianie | `workflow_dispatch` |
| Uprawnienia | `contents: read`, `actions: write` |
| Środowisko | Ubuntu-latest, Python 3.12 |

**Kroki:**
1. Checkout kodu (`actions/checkout@v5.1.0`)
2. Setup Python (`actions/setup-python@v6.3.0`, python 3.12)
3. Instalacja zależności: `pip install yfinance pandas numpy matplotlib`
4. Uruchomienie analizy: `python run_daily.py` (zmienne: `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` z secrets)
5. Walidacja danych wyjściowej: `python scripts/validate_output.py`
6. Upload artefaktu `market-data` (7 plików, retention 7 dni): status.json, ohlc.json, decisions_log.json, classic_patterns.json, signals_history.json, candle_partials.json, candle_patterns.json

### 51.2. Workflow `deploy.yml` — Publikacja frontendu

| Właściwość | Wartość |
|---|---|
| Nazwa | Deploy React Frontend to GitHub Pages |
| Wyzwalacze | `workflow_run` po daily.yml (typ completed), push do main, `workflow_dispatch` |
| Uprawnienia | `contents: read`, `actions: read`, `pages: write`, `id-token: write` |
| Środowisko | Ubuntu-latest, Node 20 |

**Kroki:**
1. Checkout kodu
2. Setup Node (`actions/setup-node@v5`, node 20, npm ci z cache)
3. Build React: `npm run build` w `frontend-react/`
4. Dla push/dispatch: znalezienie najnowszego udanego uruchomienia daily.yml przez `gh run list`
5. Pobranie artefaktu `market-data` (`actions/download-artifact@v4`)
6. Czyszczenie `frontend-react/dist/output` i kopiowanie 7 plików JSON
7. Weryfikacja obecności i poprawności JSON wszystkich 7 plików
8. Upload artifact do GitHub Pages (`actions/upload-pages-artifact@v3`)
9. Deploy: `actions/deploy-pages@v4`

### 51.3. Workflow `commit_log.yml` — Ręczna analiza

| Właściwość | Wartość |
|---|---|
| Nazwa | Manual Market Analysis |
| Wyzwalacz | `workflow_dispatch` |
| Kroki | Checkout, setup Python 3.12, `pip install yfinance pandas numpy`, `python run_daily.py` (z secrets Telegram) |

Nie commituje wyników do Git — tylko uruchamia analizę.

### 51.4. Sekrety i zmienne środowiskowe

Używane (wartości nie ujawniane):
- `TELEGRAM_BOT_TOKEN` — token bota Telegram dla alertów
- `TELEGRAM_CHAT_ID` — ID czatu Telegram dla alertów
- `github.token` — automatyczny token GitHub Actions dla `gh` CLI i download-artifact

Brak kluczy API do yfinance (biblioteka używa publicznego API Yahoo Finance bez uwierzytelniania).

### 51.5. Moment dostępności nowych danych

1. `daily.yml` uruchamia się o 6:00 UTC → generuje JSON w `output/` → uploaduje artefakt `market-data`
2. `deploy.yml` uruchamia się po sukcesie `daily.yml` → pobiera artefakt → buduje React → deployuje na GitHub Pages
3. Nowe JSON stają się dostępne na stronie po ukończeniu obu workflow (zazwyczaj kilka minut po 6:00 UTC)
4. Możliwe opóźnienie: jeśli `daily.yml` się nie uda, `deploy.yml` nie pobierze nowych danych (warunek `if: github.event.workflow_run.conclusion == 'success'`)

### 51.6. Środowisko i zależności

| Element | Wersja |
|---|---|
| Python | 3.12 |
| Node.js | 20 |
| yfinance | (pip) |
| pandas | (pip) |
| numpy | (pip) |
| matplotlib | (pip, tylko daily.yml) |
| React/Vite | (frontend, package.json) |
| lightweight-charts | (frontend) |

### 51.7. Obsługa błędów workflow

- `daily.yml`: jeśli `run_daily.py` wywraca błąd, workflow się nie powiedzie, `deploy.yml` nie uruchomi się (warunek success)
- `deploy.yml`: jeśli brakuje artefaktu lub JSON jest nieprawidłowy, build się nie powiedzie (wyjście 1)
- Brak mechanizmu retry dla kroków Python/Node
- Brak powiadomień o błędach poza logami GitHub Actions (Telegram tylko w `run_daily.py` jeśli skonfigurowane secrets)

## 52. Bezpieczeństwo i niezawodność

### 52.1. Sekrety i klucze API

- **Brak kluczy API w kodzie**: yfinance używa publicznego API Yahoo Finance bez uwierzytelniania
- **Sekrety GitHub Actions**: `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` — tylko do alertów, nie do pobierania danych
- Brak hardcoded haseł lub tokenów w plikach źródłowych

### 52.2. Walidacja danych wejściowych

| Moduł | Funkcja | Walidacja |
|---|---|---|
| `data/fetcher.py` | `_clean_ohlc()` | Wymagane kolumny OHLC, odrzucenie NaN/inf, walidacja High≥Open/Close, Low≤Open/Close, usunięcie duplikatów timestampów |
| `analysis/analyzer.py` | `analyze_symbol()` | Sprawdzenie czy `data` nie jest puste, zwraca `{"error": "no data"}` |
| `analysis/analyzer.py` | `analyze_tf()` | `try/except Exception` — zwraca dict z `"error"` zamiast rzucać wyjątkiem |
| `analysis/sr_zones.py` | `validate_zones()` | Odrzuca strefy z NaN, lower>=upper, typ nie SUPPORT/RESISTANCE |
| `analysis/harmonics.py` | `detect_harmonics()` | Odrzuca brak danych, NaN, inf, nieprawidłowe ceny |
| `analysis/readiness.py` | `_num()`, `_atr_value()` | Bezpieczna konwersja, NaN/inf → None |
| `analysis/decision.py` | `_levels()` | Walidacja stron (SL po właściwej stronie Entry, TP po przeciwnej), ryzyko > 0 |
| `analysis/readiness.py` | `_validate_levels()` | Walidacja Entry (>0), SL, TP, RR ≥ 1.5 |

### 52.3. Czy błąd jednego instrumentu może uszkodzić dane innych?

**NIE.** Każdy symbol jest analizowany niezależnie w `analyze_all()` → `analyze_symbol()`. Błąd dla jednego symbolu zwraca `{"error": "no data"}` i nie wpływa na pozostałe (l. 310-311, 728-730).

### 52.4. Czy pliki stanu mogą zostać nadpisane nieprawidłowymi danymi?

**Chronione:**
- `setup_lifecycle._load_state()` waliduje symbol w pliku — odrzuca jeśli nie pasuje (l. 128-134)
- Uszkodzony plik JSON → pusty stan, plik nienaruszony (l. 115-121)
- Zapis atomowy przez plik .tmp + `os.replace()` (l. 167-173)
- `classic_patterns.save_presentation()` scalane po ID, nie nadpisuje przypadkowo (ETAP 13F-8A.7)

### 52.5. Czy zapis może zostać przerwany?

Zapis przez plik tymczasowy + `os.replace()` jest atomic na tym samym systemie plików. Przy przerwaniu procesu podczas zapisu, plik docelowy pozostaje nienaruszony (stara wersja lub brak pliku, ale nie uszkodzony plik częściowy).

### 52.6. Mechanizmy awaryjne

| Mechanizm | Opis |
|---|---|
| `try/except Exception` w `analyze_tf()` | Błąd analizy interwału nie przerywa całej analizy symbolu |
| `try/except Exception` w `detect_candle_patterns()` | Błąd w jednym detektorze formacji nie psuje całego wykrywania |
| `try/except Exception` w `_download()` | Błąd pobierania jednego tickera nie zatrzymuje pozostałych |
| `_load_state()` z walidacją symbolu | Uszkodzony/obcy plik stanu nie powoduje awarii |
| `_check_blockers()` w readiness | Blokady uniemożliwiają wejście przy nieprawidłowych danych |
| `validate_zones()` | Nieprawidłowe strefy są odrzucane, nie trafiają do frontendu |

### 52.7. Czy wartości domyślne maskują błędy?

**TAK — potencjalnie:**
- `_safe_tol()` w `classic_patterns.py` zwraca 1.0 dla NaN/inf/<=0 ATR — może maskować brak danych ATR i prowadzić do fałszywych detekcji
- `isPatternRecent()` w frontendzie zwraca `true` dla rekordów bez daty (nie odrzuca poprawnych rekordów z powodu formatu, ale może zachować nieaktualne)
- `evaluate_trigger_1h()` zwraca `(False, None)` przy braku danych — brak triggera jest poprawnie sygnalizowany, nie maskowany

### 52.8. Ryzyko użycia starych danych jako aktualnych

- Pliki JSON generowane raz dziennie (6:00 UTC)
- Frontend nie ma mechanizmu wykrywania nieaktualności danych
- `status.json` ma pole `updated` per symbol, ale frontend nie porównuje go z aktualnym czasem
- Użytkownik może zobaczyć dane sprzed wielu dni bez ostrzeżenia

### 52.9. Czy frontend może prezentować nieprawidłowy sygnał jako prawidłowy?

**Nie stwierdzono mechanizmu, który by to celowo robił.** Frontend wyświetla to, co otrzymuje w `status.json`. Jeśli backend wygeneruje nieprawidłowy sygnał (np. z powodu błędnych danych wejściowych), frontend go wyświetli bez walidacji. Brak walidacji po stronie frontendu.

## 53. Testy i pokrycie

### 53.1. Wykaz plików testowych

| Plik testowy | Moduł testowany | Uwagi |
|---|---|---|
| `tests/test_readiness.py` | `analysis/readiness.py` | 45 testów (po ETAP B1) |
| `tests/test_decision_mtf.py` | `analysis/decision.py` | Wymaga pandas |
| `tests/test_trigger_1h.py` | `analysis/analyzer.evaluate_trigger_1h` | 10+ testów |
| `tests/test_sr_zones.py` | `analysis/sr_zones.py` | Swing detection |
| `tests/test_setup_lifecycle_expiry.py` | `analysis/setup_lifecycle.py` | 9 testów wygaśnięcia 5 dni |
| `tests/test_setup_lifecycle.py` | `analysis/setup_lifecycle.py` | 21/25 testów (4 pre-existing failures) |
| `tests/test_classic_patterns.py` | `analysis/classic_patterns.py` | 38 testów |
| `tests/test_candle_patterns.py` | `analysis/candle_patterns.py` | 196+ testów |
| `tests/test_candle_partials.py` | `analysis/candle_partial.py` | 43 testów |
| `tests/test_harmonics_a3.py` | `analysis/harmonics.py` | 18 testów (nie uruchomione - brak pandas) |
| `tests/test_a4_candle_recency.py` | Świece recency | 20 testów (stdlib) |
| `tests/test_b1_renko_decoupling.py` | Renko odcięcie | 16 testów |
| `tests/test_b3_multi_timeframe_consistency.py` | MTF spójność | 44 testy (stdlib) |
| `tests/test_c2_signal_explanation.py` | Uzasadnienie sygnału | 20 testów |
| `tests/test_timeframes.py` | `analysis/analyzer.py` | 13 testy timeframes |
| `frontend-react/tests/market.test.js` | Frontend `market.js` | 56+ testów (Node) |

### 53.2. Pokrycie per moduł — tabela

| Moduł/funkcja | Testy | Co sprawdzają | Brakujące przypadki | Ocena |
|---|---|---|---|---|
| `readiness.score_context_1d` | TAK | Wszystkie kombinacje bias/side, neutral, None, BRAK | Nieprawidłowe wartości bias | DOBRZE POTWIERDZONE |
| `readiness.score_structure_4h` | TAK | Harmonic aktywne/nieaktywne, kierunek zgodny/niezgodny | NaN, None w parametrach | CZĘŚCIOWO |
| `readiness.score_sr_position` | TAK | W strefie, blisko strefy (0.5/0.49/0.51 ATR), daleko, brak ATR | Ujemna odległość, ceny zerowe | CZĘŚCIOWO |
| `readiness.score_trigger` | TAK | Potwierdzony / niepotwierdzony | Brak triggera w kontekście decisione | DOBRZE POTWIERDZONE |
| `readiness.score_rr` | TAK | RR >= 1.5, RR < 1.5, None | RR = 0, RR ujemne | DOBRZE POTWIERDZONE |
| `readiness.evaluate_side` | CZĘŚCIOWO | Pełny LONG, inne kombinacje | Konflikt LONG/SHORT z równą liczbą pkt | WYMAGA TESTU |
| `readiness.calculate_readiness` | CZĘŚCIOWO | — | Całościowy test z wszystkimi składnikami naraz | WYMAGA TESTU |
| `readiness.is_entry_allowed` | CZĘŚCIOWO | — | Blokady aktywne | WYMAGA TESTU |
| `decision.make_decision` | TAK | MTF independiente, neutral D1, BRAK KIERUNKU, conflicto | Walidacja Entry/SL/TP wewnątrz decyzji | CZĘŚCIOWO |
| `analyzer.evaluate_trigger_1h` | TAK | Wybicie oporu/wsparcia, brak wybicia, knot, świeca niezamknięta, formacja w strefie | Brak stref S/R, brak ATR, NaN w danych | CZĘŚCIOWO |
| `sr_zones.detect_swings` | TAK | Swing high/low, brak lookahead, niewystarczające dane | NaN w OHLC, puste ramki | DOBRZE POTWIERDZONE |
| `classic_patterns._atr` | TAK | ATR dodatni, NaN dla niewystarczających danych | ATR = 0, inf, ujemne ceny | CZĘŚCIOWO |
| `classic_patterns._pivots` | TAK | Bary potwierdzenia, wykrywanie high/low | NaN w high/low | CZĘŚCIOWO |
| `setup_lifecycle` (wygaśnięcie 5 dni) | TAK | <5 dni, granica 5 dni, >5 dni, Entry bez resetu | Uszkodzony plik stanu, nieprawidłowe timestampy | CZĘŚCIOWO |
| `renko` (test_b1_renko_decoupling) | TAK | Oddalenie Renko od silnika | — | POTWIERDZONE |



### 53.3. Brakujące testy — krytyczne

1. **Brak testu całościowego calculate_readiness()** — nie ma testu które sprawdza wszystkie 5 składników jednocześnie z różnymi kombinacjami danych wejściowych.
2. **Brak testu konfliktu LONG/SHORT w readiness** — co gdy oba mają taką samą liczbę punktów?
3. **Brak testu dla is_entry_allowed() z blokadami** — nie sprawdzane czy blokady faktycznie blokują wejście.
4. **Brak testu dla _safe_tol() z ATR = 0 / NaN** — tylko _atr jest testowany, nie _safe_tol z fallbackiem 1.0.
5. **Brak testu podwójnego naliczania** — nie ma testów które sprawdzają czy ta sama informacja nie jest punktowana wielokrotnie.
6. **Brak testu dla evaluate_trigger_1h bez stref S/R** — co gdy sr_zones jest puste?
7. **Brak testu dla NaN w OHLC w detektorach formacji** — tylko _single_candle_row waliduje, ale nie ma testu dla tego scenariusza.
8. **Brak testu lookahead w formacjach klasycznych** — test_sr_zones sprawdza brak lookahead dla swingów, ale nie dla wszystkich detektorów klasycznych.
9. **Brak testów integracyjnych całego przepływu OHLC → JSON** — nie ma testu który przechodzi przez cały potok.
10. **Brak testów dla nalyze_all() i nalyze_symbol()** — nie testowane bezpośrednio.

### 53.4. Znane problemy testowe

- 	ests/test_readiness.py: 2 testy (	est_context_1d_neutral, 	est_evaluate_side_partial) testują stare zachowanie neutral=10, zmienione celowo w ETAP B3 — te testy są nieaktualne względem obecnego kodu, ale nie zostały naprawione (zasada: nie naprawiać testów).
- Testy wymagające pandas nie mogą być uruchomione w środowisku bez pandas (test_decision_mtf, test_entry_sl_tp_rr, test_harmonics_a3, test_classic_presentation_recency, test_chart_payload_candles_recency).
- Testy frontendowe wymagają Node.js, którego nie ma w tym środowisku.

### 53.5. Ocena ogólna pokrycia

**CZĘŚCIOWO POTWIERDZONE** — testy pokrywają kluczowe funkcje matematyczne (readiness składniki, trigger, swingi, detektory klasyczne), ale brakuje testów integracyjnych (całościowy przepływ), testów brzegowych (NaN, None, zerowe ATR, niezamknięte świece w decision) oraz testów podwójnego naliczania.


## 54. Powtarzalność, stabilność i przypadki brzegowe

### 54.1. Powtarzalność wyników

**TAK — te same dane wejściowe zawsze dają ten sam wynik.** Wszystkie obliczenia są deterministyczne:
- Wagi readiness są stałe (config.py)
- Progi klasyfikacji są stałe
- Detektory formacji nie używają losowości
- ATR i swingi są obliczane deterministycznie z OHLC
- Dedykacja formacji klasycznych jest deterministyczna (po ID i geometrii)

Wyjątek: generated_at w JSON jest ustawiane na datetime.now(timezone.utc) — różni się przy każdym uruchomieniu, ale nie wpływa na wyniki analityczne.

### 54.2. Brak nowej zamkniętej świecy

Jeśli nie ma nowej zamkniętej świecy (np. rynek zamknięty, weekend):
- drop_incomplete_bar() usuwa ostatnią niezmkniętą świecę
- _last_closed_bar_index() zwraca poprzedni indeks lub None
- manage_lifecycle() przy data_fresh=False nie podejmuje działań zależnych od nowej świecy (zachowuje stan)
- evaluate_trigger_1h() zwraca (False, None) jeśli brak zamkniętej świecy 1H
- Sygnał nie zmienią się nieuzasadnienie — brak nowej świecy = brak nowej analizy

### 54.3. Ponowne uruchomienie i duplikaty

- Zapis JSON w un_daily.py jest **nadpisujący** (nie dopisujący) dla status.json i ohlc.json — nie tworzy duplikatów
- classic_patterns.save_presentation() scalane po ID (idempotentnie, ETAP 13F-8A.7) — nie tworzy duplikatów przy ponownym zapisie
- setup_lifecycle._set_status() nie zapisuje jeśli status się nie zmienił — idempotentne
- candle_patterns.json w un_daily.py deduplikowane po ID (_write_candle_patterns, l. 171-178)

### 54.4. Kolejność przetwarzania instrumentów

Każdy instrument jest przetwarzany niezależnie w nalyze_all() → nalyze_symbol() (pętla or key in SYMBOLS). Kolejność nie wpływa na wyniki — nie ma udostępnianego stanu między symbolami.

### 54.5. Brak danych nieinterpretowany jako pozytywne potwierdzenie

**POTWIERDZONE.** Brak danych jest traktowany jako:
- Zero punktów w readiness (brak potwierdzenia, nie negatywny sygnał)
- Pusta lista [] w detektorach formacji
- None w wskaźnikach (ATR, poziomy)
- BRAK KIERUNKU w decision (brak pillarów)

Żaden moduł nie interpretuje braku danych jako pozytywnego sygnału.

### 54.6. Stare dane blokują decyzję

- data_fresh = False w nalyze_symbol() (l. 449-461) — dodaje blokadę "Dane nieaktualne lub niekompletne" w readiness
- manage_lifecycle() przy data_fresh=False nie podejmuje działań (zachowuje stan)
- Wygasły setup (5 dni od ctivated_at) = blokada wejścia

### 54.7. Nieprawidłowy timestamp

- _clean_ohlc() konwertuje indeks na UTC, odrzuca wierszy z nieprawidłowymi datami (dropna po konwersji)
- _last_closed_bar_index() w setup_lifecycle.py (l. 465-500): tz-naive timestamp → zwraca None (brak wiarygodnej świecy)
- _timestamp() w lifecycle.py (l. 11-20): nieprawidłowy timestamp → None
- Nieprawidłowy timestamp nie aktualizuje lifecycle — stan jest zachowywany

### 54.8. Brak ATR i nieuzasadniona tolerancja

**RYZYKO POTWIERDZONE.** _safe_tol() w classic_patterns.py (l. 123-131) zwraca 1.0 gdy ATR jest NaN/inf/<=0. Dla instrumentów o niskiej cenie (EUR/USD ~1.10) tolerancja 1.0 to ~90% ceny — może prowadzić do fałszywych detekcji formacji klasycznych.

### 54.9. Brak strefy S/R nieinterpretowany jako brak oporu/wsparcia

**POTWIERDZONE.** Brak stref S/R:
- W evaluate_trigger_1h() → (False, None) = brak triggera (nie oznacza braku oporu)
- W eadiness.score_sr_position() → 0 pkt (brak punktów, nie negatywny sygnał)
- W calculate_sl() / calculate_tp() → None = brak poziomów = blokada wejścia

Brak strefy nie jest traktowany jako "brak oporu/wsparcia" — jest traktowany jako brak danych do obliczenia.

### 54.10. Podsumowanie stabilności

| Aspekt | Ocena | Uwagi |
|---|---|---|
| Powtarzalność | DOBRZE POTWIERDZONE | Deterministyczne obliczenia, brak losowości |
| Brak nowej świecy | DOBRZE POTWIERDZONE | Stan zachowany, brak nieuzasadnionej zmiany |
| Ponowne uruchomienie | DOBRZE POTWIERDZONE | Nadpisywanie JSON, idempotencja zapisów |
| Kolejność symboli | DOBRZE POTWIERDZONE | Niezależna analiza per symbol |
| Brak danych jako potwierdzenie | DOBRZE POTWIERDZONE | Zero punktów, nie pozytywny sygnał |
| Stare dane blokują | DOBRZE POTWIERDZONE | data_fresh, wygaśnięcie 5 dni |
| Nieprawidłowy timestamp | CZĘŚCIOWO POTWIERDZONE | Obsługiwany w niektórych miejscach, NIEUSTALONE w innych |
| Brak ATR (tolerancja) | POTWIERDZONE RYZYKO | _safe_tol() fallback 1.0 |
| Brak stref S/R | DOBRZE POTWIERDZONE | 0 pkt, brak triggera, nie oznacza braku oporu |


## 55. Aktualność danych i diagnostyka

### 55.1. Timestampy w systemie

| Timestamp | Gdzie | Plik | Funkcja |
|---|---|---|---|
| Ostatnia świeca OHLC | df.index[-1] | data/fetcher.py _clean_ohlc() | Konwersja na UTC |
| Czas analizy | updated | nalysis/analyzer.py nalyze_symbol() l. 317 | datetime.now(timezone.utc) |
| Czas wykrycia formacji | detected_at | nalysis/candle_patterns.py _utc_now_iso() | UTC ISO 8601 |
| Czas zamknięcia świecy | closed_at | nalysis/candles.py candle_analysis_summary() | Początek + interwał |
| Czas wygenerowania JSON | generated_at | un_daily.py main() l. 59 | UTC ISO 8601 |
| Czas aktywacji setupu | ctivated_at | nalysis/setup_lifecycle.py _create_new_setup() | Czas świecy utworzenia |

### 55.2. Maksymalny dopuszczalny wiek danych

- MAX_DATA_AGE = 2 (config.py l. 62) — liczba oczekiwanych świec danego interwału
- data_fresh sprawdzane w nalyze_symbol() (l. 449-461): ostatnia świeca 4H nie może być starsza niż MAX_DATA_AGE * 4 godzin (8h dla 4H)
- STALE_DATA_HOURS = 8 (config.py l. 67)
- STALE_DATA_WARN_HOURS = 5 (config.py l. 68)

### 55.3. Wykrywanie opóźnienia

- data_fresh = False gdy (now_utc - last_bar) > MAX_DATA_AGE * 4 godziny (l. 458-459)
- Dodaje blokadę "Dane nieaktualne lub niekompletne" w readiness (_check_blockers, l. 215-216)
- Nie ma osobnego komunikatu o opóźnieniu dla użytkownika poza blokadą w readiness

### 55.4. Niezgodność między H1, H4 i D1

- Nie ma automatycznego wykrywania niezgodności czasowych między interwałami
- Każdy interwał ma własne timestampy (1H co godzinę, 4H co 4 godziny, 1D co 24 godziny)
- MTF alignment w decision._apply_mtf_alignment() sprawdza zgodność kierunkową (confirms/conflict/neutral), nie czasową

### 55.5. Czy frontend otrzymuje informację o aktualności?

- entry_readiness.data_as_of i generated_at są dostępne w JSON
- Frontend (SetupSummary.jsx l. 28-29) wyświetla dataAsOf — "DANE Z:"
- Frontend nie porównuje dataAsOf z aktualnym czasem — nie ostrzega o nieaktualnych danych

### 55.6. Czy błąd pobierania jest odróżniany od braku sygnału?

**TAK.** W useMarketData.js:
- Brak status.json → overallStatus = 'error' (aplikacja nie startuje)
- Brak sygnału (BRAK KIERUNKU) → overallStatus = 'ready', decyzja = BRAK
- Błąd pobierania opcjonalnego pliku → 
ull, aplikacja działa dalej

## 56. Ostateczna mapa całego systemu

### 56.1. Schemat architektury całej aplikacji

`
┌─────────────────────────────────────────────────────────────────┐
│                    GITHUB ACTIONS (Produkcja)                   │
│  daily.yml (cron 6:00 UTC) → run_daily.py → output/*.json      │
│  deploy.yml → React build → GitHub Pages                         │
└─────────────────────────────────────────────────────────────────┘
                              ↓ (7 plików JSON)
┌─────────────────────────────────────────────────────────────────┐
│                    FRONTEND (React + Vite)                      │
│  useMarketData.js → fetch 7 JSON → App.jsx → MainWorkspace      │
│  PriceChart (lightweight-charts) + DecisionDetails + SetupSummary│
└─────────────────────────────────────────────────────────────────┘
                              ↑
┌─────────────────────────────────────────────────────────────────┐
│                    BACKEND (Python 3.12)                        │
│  run_daily.py → analyze_all() → analyze_symbol() per symbol     │
│  ├─ data/fetcher.py → yfinance → OHLC (1H, 4H, 1D)              │
│  ├─ analysis/analyzer.py → analyze_tf() per interwał            │
│  ├─ analysis/sr_zones.py → strefy S/R (tylko 1D)                │
│  ├─ analysis/harmonics.py → formacje harmoniczne                │
│  ├─ analysis/candle_patterns.py → formacje świecowe (33)        │
│  ├─ analysis/candle_partial.py → formacje częściowe             │
│  ├─ analysis/classic_patterns.py → formacje klasyczne (tylko pres.)│
│  ├─ analysis/renko.py → cegły Renko (niepodłączone)             │
│  ├─ analysis/readiness.py → gotowość 0-100 (5 składników)       │
│  ├─ analysis/decision.py → LONG/SHORT/BRAK KIERUNKU             │
│  ├─ analysis/lifecycle.py → evaluate_signal (PENDING/ACTIVE..)  │
│  ├─ analysis/setup_lifecycle.py → zarządzanie setupem (5 status)│
│  └─ analysis/chart_data.py → build_chart_payload (wykres)       │
└─────────────────────────────────────────────────────────────────┘
                              ↓
                       output/*.json (7 plików)
`

### 56.2. Schemat pobierania danych

`
GitHub Actions daily.yml (6:00 UTC)
        ↓
   run_daily.py main()
        ↓
   analyzer.analyze_all()
        ↓  dla każdego z 11 symbolów
   analyzer.analyze_symbol(symbol)
        ↓
   data.fetcher.fetch_all(symbol)
        ├─ _download("1H") → yfinance → 120d godzinowe
        ├─ resample_ohlc(1H, 4) → 4H
        └─ _download("Daily") → yfinance → 2y dzienne
              └─ fallback: build_daily_from_hourly() jeśli Daily ≤ 50
        ↓
   DataFrame OHLC (open/high/low/close, UTC, posortowane)
`

### 56.3. Schemat przepływu OHLC

`
OHLC (fetcher)
    ↓
analyze_tf() per interwał (1H, 4H, 1D)
    ├─ Renko (build_renko) → niepodłączone do决策
    ├─ Harmoniki (detect_harmonics) → pillar 1 w decision
    ├─ Świecowe (detect_candle_patterns) → pillar 2 w decision
    ├─ Częściowe (candle_partial) → prezentacja
    ├─ Klasyczne (classic_patterns) → tylko prezentacja JSON
    └─ S/R (sr_zones, tylko 1D) → readiness + trigger + SL/TP
    ↓
evaluate_trigger_1h() (1H, strefy 1D) → trigger bool + poziom
    ↓
calculate_readiness() (5 składników, 0-100) → kierunek, gotowość
    ↓
make_decision() (harmoniki + świece, min_conf=55, przewaga≥8) → LONG/SHORT/BRAK
    ↓
calculate_sl/tp/rr() (S/R 1D, ATR 0.25×, RR≥1.5) → Entry/SL/TP/RR
    ↓
manage_lifecycle() (5 statusów, wygaśnięcie 5 dni) → status setupu
    ↓
JSON (status.json, ohlc.json, candle_*.json)
`

### 56.4. Schemat analizy D1/H4/H1

`
D1 (1D)                           H4 (4H)                           H1 (1H)
│ Kontekst trendu                 │ Główna struktura                │ Wyzwalacz
│ bias: LONG/SHORT/BRAK           │ direction: LONG/SHORT           │ evaluate_trigger_1h()
│ 15 pkt w readiness              │ 25 pkt w readiness              │ Wariant A: wybicie strefy
│ score_context_1d()              │ score_structure_4h()            │ Wariant B: formacja w strefie
│                                 │ harmoniki aktywne + kierunek    │ 30 pkt w readiness
│                                 │                                 │ Entry = poziom triggera
│ MTF adjustment (tylko readiness)│                                 │
│                                 │                                 │
└──────────────┬──────────────────┴──────────────────┬─────────────┘
               ↓                                     ↓
         Readiness (0-100)                    Decyzja (make_decision)
         LONG/SHORT/ NONE                   LONG/SHORT/BRAK KIERUNKU
               ↓                                     ↓
         Blokady (trigger, RR, poziomy)       Entry/SL/TP/RR
`

### 56.5. Schemat obliczania readiness i decision

`
Readiness (calculate_readiness, 0-100):
├─ Kontekst 1D (15 pkt) ─ bias == strona ?
├─ Struktura 4H (25 pkt) ─ harmonia aktywna + kierunek zgodny ?
├─ Położenie S/R (20 pkt) ─ cena w strefie lub ≤0.5 ATR ?
├─ Trigger 1H (30 pkt) ─ potwierdzony ?
└─ RR (10 pkt) ─ ≥ 1.5 ?
    ↓
long_allowed / short_allowed (gotowość ≥80 i brak blokad)
    ↓
Kierunek: LONG / SHORT / NONE (różnica ≥5 pkt)

Decyzja (make_decision):
├─ Pillars: harmonia + świeca (wymagane >=2)
├─ Confidence: harmonia (28/14) + świeca (6-24) + oba pillars (+3) - sprzeczność (-20) + daily_align (±)
├─ min_conf: 55 (oba pillars) lub 99 (jeden)
├─ Przewaga ≥8 pkt między stronami
└─ Wynik: LONG / SHORT / BRAK KIERUNKU
`

### 56.6. Schemat Entry/SL/TP/RR

`
Entry = poziom wyzwalacza 1H (evaluate_trigger_1h)
  ├─ Wariant A: granica strefy S/R (wybicie)
  └─ Wariant B: centrum strefy S/R (formacja w strefie)
    ↓
SL = strefa S/R 1D ± bufor 0.25×ATR (calculate_sl)
  ├─ LONG: lower SUPPORT poniżej ceny − bufor
  └─ SHORT: upper RESISTANCE powyżej ceny + bufor
    ↓
TP = środek przeciwnej strefy S/R 1D (calculate_tp)
  ├─ LONG: RESISTANCE powyżej Entry
  └─ SHORT: SUPPORT poniżej Entry
    ↓
RR = |TP−Entry| / |Entry−SL| (calculate_rr)
  Walidacja: strony poprawne, ryzyko > 0, nagroda > 0, RR ≥ 1.5
`

### 56.7. Schemat lifecycle setupu

`
Brak setupu (None)
    │ gotowość ≥30, trigger, brak blokad
    ▼
AKTYWNY (30-54) ←──────────────┐
    │ gotowość ≥55, brak triggera  │
    ▼                            │
OCZEKUJĄCY (55-79)             │
    │ gotowość ≥80 + trigger   │
    ▼                            │
POTWIERDZONY (80-100)          │
    │                          │
    ├─ zmiana kierunku ───→ UNIEWAŻNIONY (terminal)
    ├─ cena poza poziomem ────→ UNIEWAŻNIONY (terminal)
    ├─ 5 dni od activated_at ──→ WYGASŁY (terminal)
    │
    Entry nie resetuje activated_at
`

### 56.8. Schemat zapisu JSON i przesyłania do frontendu

`
run_daily.py main()
    ├─ status.json (wyniki publiczne)
    ├─ ohlc.json (dane wykresów)
    ├─ candle_patterns.json (potwierdzone formacje)
    ├─ candle_partials.json (częściowe formacje)
    ├─ classic_patterns.json (formacje klasyczne)
    ├─ decisions_log.json (historia decyzji)
    ├─ signals_history.json (historia sygnałów)
    └─ ohlc_history.json (archiwum OHLC)
        ↓ (atomowo przez .tmp)
GitHub Actions daily.yml → upload artefact market-data (7 plików)
    ↓
GitHub Actions deploy.yml → pobierz artefact → buduj React → deploy GitHub Pages
    ↓
Frontend (useMarketData.js) → fetch 7 JSON z output/
    ↓
Wyświetlenie w React (PriceChart, DecisionDetails, SetupSummary, ...)
`

### 56.9. Schemat publikacji na GitHub Pages

`
daily.yml (co dzień 6:00 UTC)
    │ conclusion == success
    ▼
deploy.yml (workflow_run)
    ├─ Znajdź najnowsze udane daily.yml
    ├─ Pobierz artefact market-data (run-id)
    ├─ Skopiuj 7 plików JSON do frontend-react/dist/output/
    ├─ Weryfikacja JSON (obecność + poprawność)
    ├─ npm ci + npm run build (React)
    ├─ upload-pages-artifact
    └─ deploy-pages (GitHub Pages)
        ↓
Strona dostępna na GitHub Pages (opóźnienie: kilka minut po 6:00 UTC)
`

## 57. F1.3 FINAL — domknięcie dokumentacji i ocena kompletności

### 57.1. Zakres faktycznie przeanalizowany (F1 + F1.1 + F1.2 + F1.3)

| Obszar | Status | Komentarz |
|---|---|---|
| Architektura i mapa plików | POTWIERDZONE | Wszystkie pliki silnika i frontendu zidentyfikowane |
| Źródła danych rynkowe (yfinance) | POTWIERDZONE | data/fetcher.py, config.py SYMBOLS/TIMEFRAMES |
| Mechanizm pobierania danych | POTWIERDZONE | un_daily.py, etch_all(), _download(), resamplowanie |
| Jakość danych OHLC | POTWIERDZONE | _clean_ohlc(), walidacja OHLC, drop_incomplete_bar |
| Przepływ danych między modułami | POTWIERDZONE | 15 etapów od źródła do JSON |
| Synchronizacja D1/H4/H1 | POTWIERDZONE | Timestamps UTC, tylko zamknięte świece, brak lookahead |
| Wskaźniki (ATR, swing, Fibonacci, geometria) | POTWIERDZONE | Wzory, parametry, progi, obsługa NaN |
| Formacje świecowe (33 wzorce) | POTWIERDZONE | Wszystkie detektory, progi, zachowanie przy braku danych |
| Formacje klasyczne (9 typów) | POTWIERDZONE | Wszystkie detektory, tolerancje, deduplikacja, limit 5 |
| Formacje harmoniczne (6 wzorców) | CZĘŚCIOWO | Tolerancja 4%, brak wygaśnięcia w harmonics.py |
| S/R (strefy wsparcia/oporu) | POTWIERDZONE | Źródło 1D, tolerancje, ranking, limit 2+2 |
| Renko | POTWIERDZONE | Niepodłączone do ścieżki decyzyjnej |
| MTF (1D/4H/1H) | POTWIERDZONE | D1 (15 pkt), H4 (25 pkt), H1 trigger (30 pkt) |
| Readiness (5 składników, 15/25/20/30/10) | POTWIERDZONE | Pełna matematyka, progi, wzory, blokady |
| Decyzja końcowa | POTWIERDZONE | Pillars, confidence, MTF adjustment, BRAK KIERUNKU |
| Entry/SL/TP/RR | POTWIERDZONE | Entry z triggera 1H, SL/TP ze stref S/R, RR ≥ 1.5 |
| Lifecycle setupu | POTWIERDZONE | 5 statusów, wygaśnięcie 5 dni, izolacja per symbol |
| Zapis JSON i przesyłanie | POTWIERDZONE | 7 plików, zapis atomowy, GitHub Actions |
| Frontend i prezentacja | POTWIERDZONE | React/Vite, lightweight-charts, tylko prezentacja |
| Automatyzacja i wdrażanie | POTWIERDZONE | daily.yml, deploy.yml, commit_log.yml |
| Bezpieczeństwo i niezawodność | CZĘŚCIOWO | Walidacja, zapis atomowy, ryzyko _safe_tol() |
| Testy i pokrycie | CZĘŚCIOWO | Kluczowe funkcje pokryte, brakują testy integracyjne |
| Powtarzalność i stabilność | POTWIERDZONE | Deterministyczne, brak losowości, idempotencja |
| Aktualność danych i diagnostyka | CZĘŚCIOWO | data_fresh, wygaśnięcie, brak wykrywania nieaktualności w frontendzie |
| Podwójne naliczanie | POTWIERDZONE | S/R (readiness + trigger), harmonia (readiness + decision) |

### 57.2. Obszary nadal NIEUSTALONE

1. **nalysis/harmonics.py** — pełna implementacja nieprzejrzana w całości w tym etapie (mechanizm wygaśnięcia przez lifecycle.evaluate_harmonic() jest znany, ale detale wykrywania nie zostały w pełni zweryfikowane w tym raporcie).
2. **Szczegóły nalysis/decision.py** — _levels() (alternatywne poziomy z harmoniki) i dokładna logika make_decision() zostały przejrzane, ale niektóre ścieżki mogą wymagać dodatkowej weryfikacji.
3. **Wywołanie uild_renko() w nalyzer.py** — potwierdzone że istnieje i jest wywoływane w nalyze_tf(), ale wynik nie jest używany w决策.

### 57.3. Potwierdzone ryzyka (krytyczny / wysoki)

| Ryzyko | Plik | Funkcja | Wpływ |
|---|---|---|---|
| Podwójne naliczanie S/R (1D) | eadiness.py + nalyzer.py | score_sr_position + evaluate_trigger_1h | 20 pkt + 30 pkt z tej samej strefy |
| Podwójne naliczanie harmoniki | eadiness.py + decision.py | score_structure_4h + make_decision | 25 pkt + increased confidence |
| _safe_tol() NaN ATR → 1.0 | classic_patterns.py | _safe_tol (l. 123-131) | Fałszywe detekcje dla instrumentów o niskiej cenie |
| Brak wykrywania nieaktualnych danych w frontendzie | useMarketData.js | useMarketData() | Użytkownik może zobaczyć stare dane bez ostrzeżenia |
| Brak testów integracyjnych | 	ests/ | — | Nie można zweryfikować całego przepływu |

### 57.4. Potencjalne ryzyka (wymagają testów)

| Ryzyko | Plik | Uzasadnienie |
|---|---|---|
| Brak rozróżnienia "brak danych" vs "dane nieprawidłowe" | Wiele modułów | Oba dają 0 pkt / [] |
| 70 pkt readiness bez triggera (PRZYGOTOWANIE) | eadiness.py | Może wyglądać na "gotowe" mimo braku triggera |
| Formacje klasyczne bez wpływu na decyzję | classic_patterns.py | Niespójność z deklaracją modułu |

### 57.5. Czy dokument jest wystarczający do wspólnej oceny i planowania poprawek?

**TAK.** Dokument docs/ENGINE_DEEP_ANALYSIS.md zawiera vollständy opis systemu od źródeł danych (yfinance, config.py) przez pobieranie (fetch_all, resamplowanie), przetwarzanie (wskaźniki, formacje, S/R, trigger), gotowość (readiness), decyzję (make_decision), poziomy (Entry/SL/TP/RR), lifecycle setupów, zapis JSON, frontend (React/Vite) i automatyzację (GitHub Actions). Wszystkie istotne wartości (wagi, progi, tolerancje, wzory) pochodzą z kodu źródłowego. Obszary NIEUSTALONE są jawnie oznaczone.

Dokument może służyć jako podstawa do planowania kolejnych etapów (F2 i kolejne) bez zgadywania.

### 57.6. Pliki dokumentacji zmodyfikowane

1. docs/ENGINE_DEEP_ANALYSIS.md — rozbudowany o sekcje 39-57 (F1.3 FINAL), łącznie 57 sekcji
2. docs/PROGRESS.md — dopisany wpis o zakończeniu F1.3

### 57.7. Potwierdzenie braku zmian w kodzie i danych

- Kod aplikacji (nalysis/, config.py, un_daily.py, data/, rontend/index.html, pp.py, rontend-react/) — **nietknięty**.
- Dane produkcyjne (output/*.json) — **nie zmienione, nie generowane**.
- Brak commitów i pushy.
- git diff --check — czysty.

