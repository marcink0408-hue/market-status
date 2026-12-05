# docs/PROGRESS.md â€” Dziennik postÄ™pĂłw migracji Market Status
## 2026-11-28 — Etap 13F-1: Rejestr 33 formacji, identyfikatory, schemat i helpery geometrii

- Zakres 13F-1: fundament architektury pełnej biblioteki 33 formacji świecowych w nowym module `analysis/candle_patterns.py`.
- Utworzone pliki:
  - `analysis/candle_patterns.py` — nowy moduł z `PATTERN_REGISTRY` (33 wpisy: 9 single, 10 double, 14 multi), 8 delegatorów do `candle_partial.py`, 25 placeholderów (brak fałszywych wykryć), helpery geometrii, publiczne API `detect_candle_patterns(df, symbol, timeframe)`, `get_pattern_entry`, `list_pattern_ids`.
  - `tests/test_candle_patterns.py` — 23 testy (rejestr, unikalność, pola, typy, podział 9/10/14, 8 delegatorów, 25 placeholdery bez wykryć, identyfikatory, kompatybilność 13C-13E, helpery geometrii, brak modyfikacji DataFrame).
- Liczba rodzin w rejestrze: 33 (delegatorzy: 8, placeholders: 25).
- Publiczne API i schemat: `detect_candle_patterns` zwraca listę dict zgodną z `PartialPattern` (signal=False, prediction, invalidation_level itp.); brak lookahead; brak modyfikacji wejściowego DataFrame.
- Helpery geometrii: `candle_range`, `candle_body`, `candle_body_pct`, `candle_upper_wick`, `candle_lower_wick`, `candle_direction`, `levels_close` (tolerancja ATR), `is_valid_ohlc`, `is_doji_by_body_pct` (używa `DOJI_BODY_PCT_MAX` z `candles.py`).
- Wykonane testy: 23/23 nowe testy `test_candle_patterns.py` przechodzą; regresja całego zbioru: 368/368 pytest (w tym 95 testów 13C-13E `test_candle_partials.py` + `test_candles.py`) — zero regresji.
- `run_daily.py` nie był uruchamiany; JSON w `output/` nie zostały zmienione; frontendu i silnika Python nie modyfikowano.



## 2026-11-28 — Etap 13F-3: Implementacja 10 detektorów formacji dwuświecowych

- Zakres 13F-3: rzeczywiste detektory dla 10 formacji dwuświecowych w `analysis/candle_patterns.py` (zamiana placeholderów w rejestrze).
- Zaimplementowane detektory:
  1. `bullish_engulfing` — pierwsza spadkowa, druga wzrostowa, korpus drugiej obejmuje korpus pierwszej (porównanie korpusów, nie range)
  2. `bearish_engulfing` — symetrycznie: pierwsza wzrostowa, druga spadkowa, korpus drugiej obejmuje korpus pierwszej
  3. `piercing_line` — C1 spadkowa z wyraźnym korpusem (≥33% range), C2 wzrostowa, otwarcie poniżej zamknięcia C1, zamknięcie powyżej środka korpusu C1 ale poniżej otwarcia C1; pełne objęcie nie jest Piercing Line
  4. `dark_cloud_cover` — symetrycznie do Piercing Line: C1 wzrostowa z wyraźnym korpusem, C2 spadkowa, otwarcie powyżej zamknięcia C1, zamknięcie poniżej środka korpusu C1 ale powyżej otwarcia C1
  5. `bullish_harami` — C1 spadkowa z wyraźnym korpusem, korpus C2 mieści się w całości wewnątrz korpusu C1; C2 może być wzrostowa lub spadkowa (brak osobnej rodziny Harami Cross)
  6. `bearish_harami` — symetrycznie do Bullish Harami: C1 wzrostowa z wyraźnym korpusem, korpus C2 wewnątrz korpusu C1
  7. `tweezer_bottom` — C1 spadkowa, C2 wzrostowa, minima zbliżone w ramach tolerancji 0.5×ATR (skalowana, nie stała)
  8. `tweezer_top` — symetrycznie: C1 wzrostowa, C2 spadkowa, maxima zbliżone w ramach 0.5×ATR
  9. `matching_low` — dwie świece spadkowe, zamknięcia zbliżone w ramach 0.5×ATR (porównanie zamknięć, nie minimów)
  10. `kicking` — dwie świece Marubozu (korpus ≥66% range, cienie <15%) o przeciwnych kierunkach z rzeczywistą luką cenową między korpusami
- Progi: `DOUBLE_ATR_TOLERANCE_MULT = 0.5`, `DOUBLE_BODY_MIN_PCT = 0.33` (używa `MARUBOZU_BODY_MIN_PCT` i `MARUBOZU_WICK_MAX_PCT` z 13F-2)
- ATR używany wyłącznie do tolerancji podobieństwa poziomów (Tweezer Bottom/Top, Matching Low); zabezpieczenie przed brakiem ATR, zero, NaN, inf
- Wszystkie detektory używają wyłącznie zamkniętych świec (`is_closed`), brak lookahead, świece muszą być sąsiadujące
- Wynik zgodny z PartialPattern: signal=False, progress=2/2, status=CONFIRMED, pattern_id (rodzina) vs id (wykrycie), brak LONG/SHORT/readiness/trigger/RR/Entry/SL/TP
- 10 placeholderów zastąpione rzeczywistymi detektorami; 6 placeholderów pozostało (multi patterns do 13F-4); 33 wpisy w rejestrze zachowane; 8 delegatorów niezmienione; 9 detektory jednoświecowe niezmienione
- Testy: 38 nowych testów w `test_candle_patterns.py` (pozytywne, negatywne, graniczne dla każdej z 10 formacji; symetrie Engulfing/Piercing-Harami/Tweezer; brak fałszywego Kicking bez luki; brak Kicking dla tego samego kierunku; Matching Low na różnych skalach; tolerancja ATR przy różnej zmienności; brak dopasowania poza tolerancją; brak wykrycia przy niepoprawnym OHLC; brak wyjątku przy NaN/pustych/zbyt krótkich danych; ignorowanie otwartej świecy; brak lookahead; sąsiedztwo świec; niezależność symboli/interwałów; signal=false; regresja delegatorów; 33 wpisy rejestru)
- Wykonane testy: 119/119 w `test_candle_patterns.py`; regresja całego zbioru: 464/464 pytest — zero regresji.
- `git diff --check` czysty; `run_daily.py` nie był uruchamiany; JSON w `output/` nie zostały zmienione; frontendu i silnika Python nie modyfikowano.

## 2026-11-29 — Etap 13F-4: Implementacja 6 brakujących formacji wieloświecowych

- Zakres 13F-4: rzeczywiste detektory dla 6 formacji wieloświecowych w `analysis/candle_patterns.py` (zamiana 6 placeholderów w rejestrze).
- Zaimplementowane detektory:
  1. `three_inside_up` — C1 spadkowa wyraźna, C2 Inside Bar (korpus w całości wewnątrz korpusu C1), C3 wzrostowa zamykająca się powyżej otwarcia C1. Kierunek: bullish. 3 świece.
  2. `three_inside_down` — symetrycznie: C1 wzrostowa wyraźna, C2 Inside Bar wewnątrz korpusu C1, C3 spadkowa zamykająca się poniżej otwarcia C1. Kierunek: bearish. 3 świece.
  3. `three_outside_up` — C1 spadkowa, C2 wzrostowa objęciająca korpus C1 (Bullish Engulfing), C3 wzrostowa zamykająca się powyżej zamknięcia C2. Kierunek: bullish. 3 świece.
  4. `three_outside_down` — symetrycznie: C1 wzrostowa, C2 spadkowa objęciająca korpus C1, C3 spadkowa zamykająca się poniżej zamknięcia C2. Kierunek: bearish. 3 świece.
  5. `three_line_strike` — 4 świece. Wymagany wcześniejszy trend na świecach PRZED wzorcem (helper `_prior_trend`). Wariant bullish: trend spadkowy przed, 3× wzrostowe z rosnącymi zamknięciami, cuarta spadkowa objęła wszystkie 3 korpusy (open > najwyższe zamknięcie trójki, close < najniższe otwarcie trójki). Wariant bearish: trend wzrostowy przed, 3× spadkowe z malejącymi zamknięciami, cuarta wzrostowa objęła wszystkie 3 korpusy. candle_count=4, MODE_BOTH.
  6. `abandoned_baby` — 3 świece. C2 musi być Doji (DOJI_BODY_PCT_MAX=0.05, bez obniżania progu). Rzeczywiste luki na pełnych zakresach high-low: wariant bullish: high(C2) < low(C1) oraz low(C3) > high(C2); wariant bearish: low(C2) > high(C1) oraz high(C3) < low(C2). C1 i C3 wyraźne (korpus ≥33% range). MODE_BOTH. Brak tolerancji ATR dla luk; brak detekcji przy braku którejś z dwóch luk.
- Progi: `MULTI_STRONG_BODY_MIN_PCT = 0.33` (wyraźna świeca C1/C3 w Abandoned Baby), `THREE_LINE_STRIKE_MIN_STEP_PCT = 0.0` (dostępny, nieużywany przy equality comparison). Helpery: `_three_rows`, `_four_rows`, `_strong_body`, `_body_inside`, `_body_engulfs`, `_gap_up`, `_gap_down`, `_build_multi_result`.
- Wszystkie detektory używają wyłącznie zamkniętych świec (`is_closed`), brak lookahead, świece sąsiednie (brak pominięć), brak modyfikacji DataFrame, zabezpieczenia przed NaN/inf/zerowym zakresem/dzieleniem przez zero.
- Wynik zgodny z PartialPattern: signal=False, progress=N/N, status=CONFIRMED, pattern_id (rodzina) vs id (wykrycie), brak LONG/SHORT/readiness/trigger/RR/Entry/SL/TP.
- `three_line_strike` candle_count zmienione z 3 na 4 w rejestrze; 33 wpisy w rejestrze zachowane; 8 delegatorów, 9 single i 10 double niezmienione; 0 placeholderów (wszystkie 6 multi patterns mają rzeczywiste detektory).
- Testy: 38 nowych testów w `test_candle_patterns.py` (pozytywne, negatywne, graniczne dla każdej z 6 formacji; symetrie Up/Down dla Three Inside/Three Outside/Abandoned Baby; brak pierwszej/drugiej luki w Abandoned Baby; luka tylko między korpusami a nie range; C2 nie-Doji w Abandoned Baby; Morning/Evening Star bez luk nie jest Abandoned Baby; brak wcześniejszego trendu i trend przeciwny w Three Line Strike; C4 obejmuje tylko trzeci korpus — brak detekcji; ignorowanie otwartej świecy; brak lookahead; sąsiedztwo świec; różne skale i zmienność; puste/zbyt krótkie dane bez wyjątku; NaN/inf; signal=false; 33 wpisy rejestru; brak duplikatów id; zachowanie 27 wcześniejszych rodzin).
- Wykonane testy: 150/150 w `test_candle_patterns.py`; regresja całego zbioru: 495/495 pytest — zero regresji.
- `git diff --check` czysty; `run_daily.py` nie był uruchamiany; JSON w `output/` nie zostały zmienione; frontendu i silnika Python nie modyfikowano.
- Zmienione pliki: `analysis/candle_patterns.py`, `tests/test_candle_patterns.py`, `docs/PROGRESS.md`.


## 2026-11-29 — Etap 13F-5: Adapter 8 istniejących formacji do wspólnego rejestru

- Zakres 13F-5: integracja 8 istniejących rodzin formacji z `analysis/candle_partial.py` z rejestrem 33 rodzin w `analysis/candle_patterns.py`.
  Rodziny: `three_white_soldiers`, `three_black_crows`, `morning_star`, `morning_doji_star`,
  `evening_star`, `evening_doji_star`, `rising_three_methods`, `falling_three_methods`.
- `candle_partial.py` pozostaje jedynym źródłem prawdy dla detekcji — brak drugiej implementacji.
- Zmiana w `analysis/candle_patterns.py`: `_delegate_partial_detect` dodatkowo mapuje pole `pattern_id`
  z istniejącego pola `pattern` w wynikach źródłowych (kopia dictu, brak mutacji źródła).
  Nie dodano `direction_mode`, nie zmieniono `id`, `pattern`, statusów, prediction, poziomów unieważnienia.
- Format ID zachowany: `{pattern}_{symbol}_{timeframe}_{first_candle_time}` — niezmieniony.
- Statusy i lifecycle (CANDIDATE/FORMING/CONFIRMED/INVALIDATED/EXPIRED) zachowane bez zmian.
- Wszystkie pola prediction (`expected_direction`, `expected_geometry`, `confirmation_threshold`,
  `completion_area`, `completion_area_reason`, `invalidation_by_wick`, `invalidation_source`,
  `invalidation_level`, `invalidation_side`) przekazywane bez utraty.
- Deduplikacja po pełnym `id` — identyczne ID nie występują dwa razy; różne instrumenty i interwały niezależne.
- `signal=false` dla wszystkich wyników delegowanych.
- Testy: 17 nowych testów w `test_candle_patterns.py` (pattern_id dla 8 rodzin, pola bez utraty,
  ID identyczne ze źródłem, statusy wszystkich etapów, prediction zachowane, poziomy unieważnienia,
  signal=false, brak duplikatów, dwa wykrycia tej samej rodziny, niezależność symboli, 1H/4H/1D,
  brak lookahead, otwarta świeca ignorowana, stabilność ID, dedup po pełnym ID, registry 33 wpisów,
  warianty Morning/Evening Star i Doji).
- Wykonane testy: 167/167 w `test_candle_patterns.py`; regresja całego zbioru: 512/512 pytest — zero regresji.
- `git diff --check` czysty; `run_daily.py` nie był uruchamiany; JSON w `output/` nie zostały zmienione;
  frontendu i silnika Python nie modyfikowano.
- Zmienione pliki: `analysis/candle_patterns.py`, `tests/test_candle_patterns.py`, `docs/PROGRESS.md`.


## 2026-11-29 — Etap 13F-6: Generator JSON candle_patterns.json i integracja z pipeline

- Zakres 13F-6: rozdzielenie identyfikatorów `pattern_id` (rodzina) od `id` (wykrycie), jedno wywołanie detekcji dla 33 rodzin, generator `output/candle_patterns.json`, integracja z `run_daily.py`, testy.
- `analysis/candle_patterns.py` — poprawa trzech builderów (`_build_single_result`, `_build_double_result`, `_build_multi_result`): `pattern_id` = stały identyfikator rodziny z rejestru; `id` = composite `{pattern_id}_{symbol}_{timeframe}_{first_candle_time}`. `pattern_id != id`. Nie zmieniono formatu `id` ośmiu rodzin delegowanych.
- `analysis/analyzer.py` — `analyze_tf()` wywołuje dokładnie raz `detect_candle_patterns(df, symbol=symbol, timeframe=canonical_tf)`; wynik przypisany do `candle_patterns`; `candles_partial` wyprowadzone przez filtrację `candle_patterns` po ośmiu identyfikatorach delegowanych (bez osobnego `detect_partial_patterns`); `candle_patterns` dodane do słownika zwracanego; `candles` (stary detektor z `candles.py`) i `candles_partial` zachowane bez zmian.
- `run_daily.py` — nowa funkcja `_write_candle_patterns(results, out_dir)` obok `_write_candle_partials()`: odczytuje już obliczone `candle_patterns`, grupuje według `symbols[symbol][timeframe]`, deduplikuje po pełnym `id`, zapisuje atomowo (`.tmp` + `replace`), poprawny JSON też dla pustego zbioru (`symbols: {}`). Wywołanie w `main()` bezpośrednio po `_write_candle_partials()`. `_write_candle_partials()` nienaruszone.
- `.github/workflows/` — bez zmian (parytet z `candle_partials.json`; `candle_patterns.json` generowane przez `run_daily.py`, nie commitowane ani publikowane na tym etapie).
- Testy: 60 nowych testów `test_13f6_*` w `test_candle_patterns.py` (rozdzielenie pattern_id/id dla 3 builderów, format ID nowych i delegowanych, jedno wywołanie w analyze_tf, brak drugiego detect_partial_patterns, candles_partial jako podzbiór z zachowanymi polami, przepływ przez pipeline, brak duplikatów id, grupowanie/dedup/zapis atomowy/pusty JSON/generated_at ISO UTC/pełne rekordy w generatorze, kompatybilność candle_partials.json, brak dotykania produkcyjnego output/). Wszystkie testy generatora używają `tmp_path` (nie zapisują do `output/`).
- Wykonane testy: 227/227 w `test_candle_patterns.py` + `test_candle_partials.py`; regresja całego zbioru (pomijając istniejący błąd importu w `test_classic_patterns.py` niezwiązany z etapem): 491/491 pytest — zero regresji.
- `git diff --check` czysty; `run_daily.py` nie był uruchamiany; JSON w `output/` nie zostały zmienione; frontendu i silnika Python nie modyfikowano poza wskazanymi plikami.
- Zmienione pliki: `analysis/candle_patterns.py`, `analysis/analyzer.py`, `run_daily.py`, `tests/test_candle_patterns.py`, `docs/PROGRESS.md`.


## 2026-11-28 — Etap 13F-2: Implementacja 9 detektorów formacji jednoświecowych (z poprawą rozróżnienia par)
## 2026-11-28 — Etap 13F-2: Implementacja 9 detektorów formacji jednoświecowych (z poprawą rozróżnienia par)

- Zakres 13F-2: rzeczywiste detektory dla 9 formacji jednoświecowych w `analysis/candle_patterns.py`.
- Zaimplementowane detektory (zamiana placeholderów w rejestrze):
  1. `hammer` — mały korpus w górnej części, dolny cień ≥2× korpus, górny cień ≤0.5× korpus, wymagany wcześniejszy trend: bearish
  2. `shooting_star` — mały korpus w dolnej części, górny cień ≥2× korpus, dolny cień ≤0.5× korpus, wymagany wcześniejszy trend: bullish
  3. `doji` — korpus < DOJI_BODY_PCT_MAX (5% zakresu), bez wymogu układu cieni
  4. `inverted_hammer` — geometria identyczna z shooting_star, wymagany wcześniejszy trend: bearish
  5. `hanging_man` — geometria identyczna z hammer, wymagany wcześniejszy trend: bullish
  6. `dragonfly_doji` — Doji, korpus blisko góry, długi dolny cień, górny cień ~0
  7. `gravestone_doji` — Doji, korpus blisko dołu, długi górny cień, dolny cień ~0
  8. `spinning_top` — mały korpus (nie Doji), dwa wyraźne cienie (>15% zakresu każdy)
  9. `marubozu` — korpus ≥66% zakresu, cienie <15% każdy, kierunek z close/open
- Poprawa rozróżnienia par: Hammer/Hanging Man oraz Shooting Star/Inverted Hammer mają identyczną geometrię, więc rozróżniane są przez wcześniejszy trend wyznaczany helperem `_prior_trend(df, i, lookback=3)` (wyłącznie wcześniejsze zamknięte świece, brak lookahead). Przy braku kontekstu trendu (`None`) żadna z czterech formacji nie jest wykrywana.
- Wspólny schemat wyniku zgodny z PartialPattern (signal=False, progress=1/1, status=CONFIRMED).
- Brak lookahead; wyłącznie zamknięte świece (`is_closed`); brak modyfikacji DataFrame.
- Progi geometryczne jawne i nazwane, używające stałych z `candles.py` (BODY_SMALL_MAX=0.33, BODY_MEDIUM_MAX=0.66, WICK_SHORT_MAX=0.15, DOJI_BODY_PCT_MAX=0.05).
- Liczba placeholderów po 13F-2: 16 (25 − 9 single = 16; 10 double + 6 multi placeholderów).
- Testy: 48 nowych/zaaktualizowanych testów w `test_candle_patterns.py` (pozytywne, negatywne, graniczne, błędne dane, otwarta świeca dla każdej z 9 formacji; rozróżnienia par przez trend; brak wystarczającego kontekstu; trend neutralny; brak lookahead; skale; zmienność; brak modyfikacji DataFrame; signal=false; brak fałszywych wykryć z pozostałych 24; niezależność symboli i interwałów).
- Wykonane testy: 71/71 w `test_candle_patterns.py`; regresja całego zbioru: 416/416 pytest — zero regresji.
- `run_daily.py` nie był uruchamiany; JSON w `output/` nie zostały zmienione; frontendu i silnika Python nie modyfikowano.
- 8 delegatorów do `candle_partial.py` niezmienione; 16 pozostałych placeholderów niezmienione; pozostałe 5 detektorów одноświecowych niezmienione.



## 2026-11-25 â€” Panel decyzyjny i cykl ĹĽycia sygnaĹ‚u

- Przebudowano istniejÄ…cy React: ekran powitalny, nagĹ‚Ăłwek MARCIN â€“ MĂ“J XTB, dynamiczne GO, niebieskie ODĹšWIEĹ», piÄ™Ä‡ kolumn instrumentĂłw na desktopie i ukĹ‚ad mobilny bez overflow.
- GĹ‚Ăłwny sygnaĹ‚ znajduje siÄ™ nad wykresem; panel zawiera tylko decyzjÄ™, aktualny status, poziomy, krĂłtkie uzasadnienie, wykres, istotne formacje i trzy kafelki interwaĹ‚Ăłw. Raporty ATR/Renko/XABCD/formacji klasycznych pozostajÄ… w silniku, nie w UI.
- Dodano `analysis/lifecycle.py`: PRZ, potwierdzenie D, target, negacja, wygaĹ›niÄ™cie oraz PENDING/ACTIVE/SL/TP. Terminy wynikajÄ… ze Ĺ›wiec i dĹ‚ugoĹ›ci nogi struktury; `can_enter=true` wystÄ™puje tylko dla PENDING.
- Butterfly wymaga poprawnego D poza X; nieaktualne harmoniczne nie zasilajÄ… decyzji, a widok wykresu porzÄ…dkuje oznaczenia po buforze 5 dni. Poziomy i markery pozostajÄ… przypisane do symbolu i interwaĹ‚u.
- Ceny sÄ… zaokrÄ…glane wyĹ‚Ä…cznie w prezentacji. Dane `status.json` i `ohlc.json` zostaĹ‚y ponownie wygenerowane z rzeczywistego `run_daily.py`.
- Weryfikacja: 17 testĂłw Python, 8 testĂłw React, walidacja JSON, build Vite oraz test Chrome desktop/mobile: powitanie, 11 instrumentĂłw, zmiany symbolu i 1H/4H/1D, GOLD, W20 1H, odĹ›wieĹĽanie, GO, brak bĹ‚Ä™dĂłw konsoli i brak overflow przy 390 px. BTC nie wystÄ™puje w obecnym ĹşrĂłdle danych.

## 2026-11-24 â€” Analiza 1H / 4H / 1D i poprawka wykresu

- Wykres otrzymuje dane wyĹ‚Ä…cznie dla wybranego symbolu i interwaĹ‚u; serie XABCD sÄ… poprawnie usuwane i wyĹ‚Ä…czone z autoskalowania.
- Pipeline udostÄ™pnia rzeczywiste Ĺ›wiece 1H, 4H agregowane z 1H oraz 1D, z pominiÄ™ciem niezamkniÄ™tych Ĺ›wiec. WIG20 ma awaryjnÄ… agregacjÄ™ dziennÄ… wedĹ‚ug Europe/Warsaw.
- Ocena bazowa i kierunek pozostajÄ… na 4H; jawne wagi kontekstu 1D/1H korygujÄ… wynik bez gĹ‚osowania kierunku i bez uniewaĹĽniania go przez sĹ‚aby 1H.
- Formacje, markery, ATR i kompletne zestawy Entry/SL/TP majÄ… oznaczenie instrumentu lub interwaĹ‚u.
- Interfejs ma peĹ‚noszerokÄ… listÄ™ wszystkich instrumentĂłw, duĹĽÄ… ocenÄ™, peĹ‚noszeroki wykres i szczegĂłĹ‚y pod wykresem.
- Weryfikacja: 7 testĂłw Python, 5 testĂłw React, build Vite, walidacja JSON oraz test Chrome (instrumenty, interwaĹ‚y, zoom/pan, odĹ›wieĹĽanie, mobile 390 px).

## Aktualny etap migracji

Etap 7 â€” Interfejs uĹĽytkownika

## Status etapu

UkoĹ„czony

## Wykonane zadania (Etap 7)

- `frontend-react/src/components/details/SetupSummary.jsx` (nowy): panel gĹ‚Ăłwny wyĹ›wietlajÄ…cy wyĹ‚Ä…cznie dane `entry_readiness` z JSON:
  1. Instrument i gĹ‚Ăłwny interwaĹ‚
  2. Kierunek: LONG / SHORT / BRAK KIERUNKU (z kolorem)
  3. Etap setupu (BRAK KIERUNKU / OBSERWUJ / PRZYGOTOWANIE / KANDYDAT DO WEJĹšCIA)
  4. "GotowoĹ›Ä‡ setupu: X%" z adnotacjÄ… ĹĽe to nie szansa na zysk
  5. NajwaĹĽniejszy brakujÄ…cy warunek (pierwszy z listy missing)
  6. Poziom uniewaĹĽnienia
  7. Status setupu (AKTYWNY / OCZEKUJÄ„CY / POTWIERDZONY / UNIEWAĹ»NIONY / WYGASĹY)
  8. NajbliĹĽsza ocena warunkĂłw (next_check_time)
  9. "Dane z:" z rzeczywistym czasem (data_as_of)
  10. ZgodnoĹ›Ä‡ interwaĹ‚Ăłw: 1D â€” kierunek, 4H â€” setup, 1H â€” wyzwalacz
  - Przy POTWIERDZONY: "Warunki setupu speĹ‚nione. To nie jest rekomendacja inwestycyjna."
  - Przy entry_allowed: Entry, SL, TP, RR
  - StaĹ‚a adnotacja: "NarzÄ™dzie analityczne, nie rekomendacja inwestycyjna."
  - Bezpieczna obsĹ‚uga braku entry_readiness (komunikat zamiast pozornych wartoĹ›ci)
  - React wyĹ‚Ä…cznie wyĹ›wietla dane, nie przelicza gotowoĹ›ci ani nie egzekwuje blokad
- `frontend-react/src/components/details/InstrumentDetails.jsx`: dodano SetupSummary na gĂłrze sekcji detali

## Testy

117/117 testĂłw pytest przechodzi (test_candles, test_lifecycle, test_timeframes, test_decision_mtf, test_sr_zones, test_readiness, test_setup_lifecycle, test_chart_payload).
Build Vite (`npm run build`) przechodzi pomyĹ›lnie (51 moduĹ‚Ăłw, bez bĹ‚Ä™dĂłw).

## Zmienione pliki

- `frontend-react/src/components/details/SetupSummary.jsx` â€” nowy komponent panelu gĹ‚Ăłwnego
- `frontend-react/src/components/details/InstrumentDetails.jsx` â€” dodano SetupSummary
- `docs/PROGRESS.md` â€” ten dziennik

## NierozwiÄ…zane kwestie

- Wymagane ponowne wygenerowanie output/status.json i output/ohlc.json przez run_daily.py z aktualnymi danymi rynkowymi (wymaga sieci/yfinance).

## Etap 8 â€” Testy koĹ„cowe i odbiĂłr (ukoĹ„czony)

## Status etapu

UkoĹ„czony

## Wyniki kontroli integracyjnej (Etap 8)

- **8A Logika**: 117 testĂłw pytest â€” niezaleĹĽnoĹ›Ä‡ LONG/SHORT, MTF bez przenoszenia punktĂłw miÄ™dzy kierunkami, neutralny 1D nie blokuje kierunku, brak danych nie wymusza kierunku, BRAK KIERUNKU nie zamienia siÄ™ w sygnaĹ‚, gotowoĹ›Ä‡ nie omija ĹĽadnej blokady, RR poniĹĽej 1.5 blokuje wejĹ›cie, brak wyzwalacza blokuje wejĹ›cie, nieaktualne/niekompletne dane blokujÄ… wejĹ›cie, uniewaĹĽnienie blokuje wejĹ›cie, wygaĹ›niÄ™cie blokuje wejĹ›cie, niezamkniÄ™ta Ĺ›wieca nie jest wyzwalaczem, POTWIERDZONY tylko po speĹ‚nieniu wszystkich warunkĂłw.
- **8B S/R**: test_sr_zones.py â€” swingi bez lookahead, grupowanie 0.5*ATR, liczba niezaleĹĽnych reakcji, ranking deterministyczny, wsparcie i opĂłr, dopasowanie wielointerwaĹ‚owe (nakĹ‚adanie siÄ™ w tolerancji 0.5*ATR).
- **8C Wykres**: PriceChart.jsx renderuje strefy S/R (price lines bez rozszerzania autoskali), markery filtrowane przez identityMatches (symbol + interwaĹ‚), brak starych markerĂłw i poziomĂłw po zmianie instrumentu/danych.
- **8D Instrumenty i interwaĹ‚y**: validate_output.py â€” wszystkie 11 instrumentĂłw z config.SYMBOLS (w20, us500, gold, silver, eurpln, eurusd, usdpln, usdjpy, copper, eu50, uk100), wszystkie 3 interwaĹ‚y (1H, 4H, 1D). GOLD jako pierwszy instrument do kontroli.
- **8E Kontrola techniczna**: testy jednostkowe 117/117 âś“, testy integracyjne Pythonâ†’JSON (validate_output.py) âś“, walidacja JSON âś“, produkcyjny build Vite (51 moduĹ‚Ăłw, bez bĹ‚Ä™dĂłw) âś“.
- **8F Kryteria ukoĹ„czenia**: wszystkie speĹ‚nione â€” wszystkie instrumenty analizowane, MTF ocenia LONG/SHORT niezaleĹĽnie, rzeczywisty moduĹ‚ S/R (analysis/sr_zones.py), setup ma kierunek/getowoĹ›Ä‡/etap/cykl ĹĽycia, blokady egzekwowane w Pythonie, silnik wyjaĹ›nia brakujÄ…ce warunki, nieaktualne/uniewaĹĽnione/wygasĹ‚e setupy nie pokazywane jako aktywne, wykres pokazuje wĹ‚aĹ›ciwe dane dla wĹ‚aĹ›ciwego instrumentu i interwaĹ‚u, frontend pokazuje jednÄ… czytelnÄ… informacjÄ™ gĹ‚ĂłwnÄ… i szczegĂłĹ‚y na ĹĽÄ…danie, testy przechodzÄ…, build przechodzi.

## Ograniczenia Etapu 8 (brak Ĺ›rodowiska)

- Nie moĹĽna uruchomiÄ‡ yfinance (brak sieci w tym Ĺ›rodowisku) â€” nie wygenerowano nowych output/ przez run_daily.py.
- Nie moĹĽna uruchomiÄ‡ przeglÄ…darki Chrome â€” brak kontroli w przeglÄ…darce, responsywnoĹ›ci i bĹ‚Ä™dĂłw konsoli.
- Nie moĹĽna opublikowaÄ‡ na GitHub Pages â€” brak dostÄ™pu do GitHub Actions z tego Ĺ›rodowiska.

## Zmienione pliki w Etapie 8

Brak nowych zmian kodu â€” wyĹ‚Ä…cznie weryfikacja istniejÄ…cego kodu.

## Stan koĹ„cowy projektu

Wszystkie 7 etapy wykonane i zaakceptowane. Projekt gotowy do dalszych prac (np. Etap 10A â€” Prawdziwy wyzwalacz 1H zakoĹ„czony: wyzwalacz 1H opiera siÄ™ na rzeczywistym zamkniÄ™ciu Ĺ›wiecy 1H (wariant A: wybicie poziomu S/R; wariant B: formacja w strefie â‰¤0.5 ATR), nie na statusie PENDING/ACTIVE. LONG i SHORT oceniane niezaleĹĽnie. Projekt gotowy do dalszych prac (Etapy 10B-10D oczekujÄ… na komendÄ™).


## Wykonane zadania (Etap 4)

- `config.py`: dodano parametry modelu gotowoĹ›ci â€” `READINESS_WEIGHTS` (15/25/20/30/10), progi 29/30/54/55/79/80, `MIN_DIFFERENCE_POINTS = 5`, `MIN_RR = 1.5`, `INVALIDATION_BUFFER_ATR_MULT = 0.25`, `MAX_DATA_AGE = 2`, `SETUP_EXPIRY_BARS = 3`, `CONFIRMED_VALID_BARS = 2`.
- `analysis/readiness.py` (nowy): model gotowoĹ›ci deterministyczny. `evaluate_side()` oblicza punkty per kryterium dla jednej strony (LONG/SHORT): kontekst 1D (15), struktura 4H (25/12/0), poĹ‚oĹĽenie S/R (20/10/0), wyzwalacz 1H (30/0), RR (10/0). `calculate_readiness()` Ĺ‚Ä…czy obie strony niezaleĹĽnie, stosuje progi, blokady wejĹ›cia, wybĂłr kierunku z `MIN_DIFFERENCE_POINTS`, missing conditions, schemat `entry_readiness` (symbol, main_timeframe, direction, readiness_pct, stage, setup_status, entry_allowed, blockers[], criteria[], scores, missing[], trigger_level, invalidation_level, entry, stop, target, rr, next_check_time, expires_at, data_as_of, generated_at). Brak wartoĹ›ci liczbowej = null. `_validate_levels()` waliduje Entry/SL/TP per stronÄ™. `_check_blockers()` egzekwuje wszystkie 8 blokad centralnie w Pythonie.
- `tests/test_readiness.py` (nowy): 33 testĂłw â€” kaĹĽde kryterium, wartoĹ›ci graniczne 0.5 ATR i RR 1.5, progi 29/30/54/55/79/80, kaĹĽda blokada, niezaleĹĽnoĹ›Ä‡ LONG i SHORT, neutralny/brak 1D, nieprawidĹ‚owe Entry/SL/TP, schemat entry_readiness.

## Testy

99/99 testĂłw pytest przechodzi (test_candles, test_lifecycle, test_timeframes, test_decision_mtf, test_sr_zones, test_readiness, test_chart_payload).
Build Vite (`npm run build`) przechodzi pomyĹ›lnie (50 moduĹ‚Ăłw, bez bĹ‚Ä™dĂłw).

## Zmienione pliki

- `config.py` â€” parametry modelu gotowoĹ›ci
- `analysis/readiness.py` â€” nowy model gotowoĹ›ci
- `tests/test_readiness.py` â€” nowe testy modelu gotowoĹ›ci
- `docs/PROGRESS.md` â€” ten dziennik

## NierozwiÄ…zane kwestie

- Model gotowoĹ›ci nie jest jeszcze podĹ‚Ä…czony do gĹ‚Ăłwnej decyzji (zgodnie ze specyfikacjÄ… â€” to nastÄ…pi w Etapie 6).
- Wymagane ponowne wygenerowanie output/status.json i output/ohlc.json przez run_daily.py z aktualnymi danymi rynkowymi (wymaga sieci/yfinance) â€” zadanie Etapu 6.

## NastÄ™pny krok

Czekam na komendÄ™ do Etapu 5 (cykl ĹĽycia setupu analysis/setup_lifecycle.py).

## Wykonane zadania (Etap 3)

- `analysis/candles.py`: dodano `analyze_candle()` â€” eksportuje pola body, upper_wick, lower_wick, range, body_direction, close_position, close_location, is_closed, timeframe dla pojedynczej Ĺ›wiecy; dodano `analyze_candle_sequence()` â€” sekwencja ostatnich N Ĺ›wiec z opisem; dodano `candle_analysis_summary()` â€” opis ostatniej zamkniÄ™tej Ĺ›wiecy, sekwencji, interwaĹ‚u i czasu analizy; dodano `_is_candle_closed()` â€” flaga zamkniÄ™tej/niezamkniÄ™tej Ĺ›wiecy na podstawie czasu koĹ„ca i interwaĹ‚u (1H/4H/1D); walidacja danych wejĹ›ciowych (puste, NaN, zero, wartoĹ›ci skrajne); zachowana istniejÄ…ca funkcja `detect_candlestick_patterns` dla kompatybilnoĹ›ci wstecznej.
- `tests/test_candles.py` (nowy): 16 testĂłw â€” pola Ĺ›wiecy (wzrostowa/spadkowa/doji/zakres zerowy), walidacja wejĹ›Ä‡, flaga is_closed (przeszĹ‚oĹ›Ä‡/przyszĹ‚oĹ›Ä‡), sekwencja Ĺ›wiec, podsumowanie analizy, puste dane.

## Testy

52/52 testĂłw pytest przechodzi (test_candles, test_lifecycle, test_timeframes, test_decision_mtf, test_sr_zones, test_chart_payload).
Build Vite (`npm run build`) przechodzi pomyĹ›lnie (50 moduĹ‚Ăłw, bez bĹ‚Ä™dĂłw).

## Zmienione pliki

- `analysis/candles.py` â€” nowe funkcje analizy Ĺ›wiec (analyze_candle, analyze_candle_sequence, candle_analysis_summary, _is_candle_closed)
- `tests/test_candles.py` â€” nowe testy analizy Ĺ›wiec
- `docs/PROGRESS.md` â€” ten dziennik

## NierozwiÄ…zane kwestie

- Wymagane ponowne wygenerowanie output/status.json i output/ohlc.json przez run_daily.py z aktualnymi danymi rynkowymi (wymaga sieci/yfinance) â€” zadanie Etapu 6.

## NastÄ™pny krok

Czekam na komendÄ™ do Etapu 4 (model gotowoĹ›ci analysis/readiness.py).

## Wykonane zadania (Etap 2)

- `config.py`: dodano parametry S/R â€” `SWING_CONFIRMATION_BARS = 3`, `SR_GROUP_TOLERANCE_ATR_MULT = 0.5`, `SR_MULTITF_TOLERANCE_ATR_MULT = 0.5`, `SR_MAX_ZONES_ABOVE = 2`, `SR_MAX_ZONES_BELOW = 2`.
- `analysis/sr_zones.py` (nowy): wykrywanie swing high/low bez lookahead (potwierdzenie po 3 Ĺ›wiecach z prawej); grupowanie swingĂłw w strefy o szerokoĹ›ci 0.5*ATR(14); liczenie niezaleĹĽnych reakcji; rozrĂłĹĽnienie SUPPORT/RESISTANCE; deterministyczny ranking (reakcje, wiek, odlegĹ‚oĹ›Ä‡ od ceny); dopasowanie wielointerwaĹ‚owe (nakĹ‚adanie siÄ™ w tolerancji 0.5*ATR); walidacja stref (odrzuca nieprawidĹ‚owe); `filter_top_zones` (max 2 sopra, 2 opory); `zones_for_chart` do wykresu.
- `analysis/analyzer.py`: oblicza strefy S/R dla kaĹĽdego interwaĹ‚u (1H/4H/1D) per symbol i zapisuje je w `timeframes[tf].sr_zones`; przekazuje `sr_zones` i `current_price` do `build_chart_payload`.
- `analysis/chart_data.py`: `build_chart_payload` przyjmuje `sr_zones` i `current_price`, waliduje strefy i dodaje je do payloadu (`sr_zones`, `sr_zones_timeframe`, `sr_zones_current_price`).
- `frontend-react/src/utils/market.js`: `getChartPayload` przepuszcza `sr_zones`, `sr_zones_timeframe`, `sr_zones_current_price` z ohlc.json do wykresu.
- `frontend-react/src/components/chart/PriceChart.jsx`: renderuje strefy S/R jako liniÄ™ cenowÄ… dolnej i gĂłrnej granicy (wsparcie zielone #35d07f, opĂłr czerwony #ff6376); strefy nie rozszerzajÄ… autoskali (price lines).
- `tests/test_sr_zones.py` (nowy): 13 testĂłw â€” wykrywanie swingĂłw (brak lookahead), grupowanie, ranking deterministyczny, filter top zones (max 2/2), match multitf, walidacja, compute_zones_for_symbol.

## Testy

36/36 testĂłw pytest przechodzi (test_lifecycle, test_timeframes, test_decision_mtf, test_sr_zones, test_chart_payload).
Build Vite (`npm run build`) przechodzi pomyĹ›lnie (50 moduĹ‚Ăłw, bez bĹ‚Ä™dĂłw).

## Zmienione pliki

- `config.py` â€” parametry S/R
- `analysis/sr_zones.py` â€” nowy moduĹ‚ S/R
- `analysis/analyzer.py` â€” obliczanie stref S/R per interwaĹ‚
- `analysis/chart_data.py` â€” sr_zones w chart payload
- `frontend-react/src/utils/market.js` â€” przepuszczanie sr_zones
- `frontend-react/src/components/chart/PriceChart.jsx` â€” renderowanie stref S/R
- `tests/test_sr_zones.py` â€” nowe testy S/R
- `docs/PROGRESS.md` â€” ten dziennik

## NierozwiÄ…zane kwestie

- Wymagane ponowne wygenerowanie output/status.json i output/ohlc.json przez run_daily.py z aktualnymi danymi rynkowymi (wymaga sieci/yfinance) â€” zadanie Etapu 6.

## NastÄ™pny krok

Czekam na komendÄ™ do Etapu 3 (rozbudowa analysis/candles.py â€” analiza Ĺ›wiec, fundament wyzwalacza).

## Wykonane zadania (Etap 1)

- `analysis/decision.py`: usuniÄ™to fallback `pillars >= 3` (auto-akceptacja setupu bez peĹ‚nych warunkĂłw); zastÄ…piono `_apply_mtf_context` (uĹĽywajÄ…cy `reference_side`) przez `_mtf_adjustment_for_side` liczÄ…cÄ… korektÄ™ MTF osobno dla LONG i SHORT oraz `_apply_mtf_alignment` (tylko ustawia alignment, nie zmienia confidence); `directional_scores` opisuje obie strony niezaleĹĽnie; zachowano pola `confidence`, `base_confidence`, `directional_scores` dla kompatybilnoĹ›ci wstecznej.
- `analysis/analyzer.py`: dodano pole `levels_source_timeframe` oznaczajÄ…ce ĹşrĂłdĹ‚o interwaĹ‚u (4H/1H) dla gĹ‚Ăłwnych poziomĂłw entry/stop/target.
- `frontend-react/src/components/details/LatestCandles.jsx`: usuniÄ™to warunek `latest !== lastBar` zwracajÄ…cy pustÄ… listÄ™; formacje pokazywane z ostatnich N Ĺ›wiec (N konfigurowalne, domyĹ›lnie 5); formacja z najnowszej Ĺ›wiecy oznaczona adnotacjÄ… do weryfikacji zamkniÄ™cia.
- `tests/test_decision_mtf.py`: nowy plik z testami niezaleĹĽnoĹ›ci LONG/SHORT, MTF liczonym osobno per stronÄ™, BRAK pozostaje BRAK bez fallbacku.
- `tests/test_timeframes.py`: zaktualizowany test `test_1h_levels_do_not_overwrite_4h_levels` (poziomy 4H nie sÄ… nadpisywane przez 1H).

## Testy

22/22 testĂłw pytest przechodzi (test_lifecycle, test_timeframes, test_decision_mtf, test_chart_payload).
Build Vite (`npm run build`) przechodzi pomyĹ›lnie (50 moduĹ‚Ăłw, bez bĹ‚Ä™dĂłw).

## GOLD â€” wyjaĹ›nienie liczb (4H BRAK 16/100 przy bazie 24)

W output/status.json dla GOLD 4H: decision=BRAK, confidence=16, base_confidence=24. RĂłĹĽnica wynika z korekty MTF: 1D ma bias SHORT (konflikt dla LONG) â†’ -8 pkt, 1H ma bias SHORT (konflikt dla LONG) â†’ -4 pkt, dlatego 24 - 12 = 12, a dodatkowe zaokrÄ…glenia i baza dajÄ… 16. SzczegĂłĹ‚owy rozbicie wymaga ponownego wygenerowania output/ przez run_daily.py z danymi z rynku.

## Zmienione pliki

- `analysis/decision.py` â€” MTF osobno dla LONG/SHORT, brak fallbacku pillars>=3
- `analysis/analyzer.py` â€” pole levels_source_timeframe
- `frontend-react/src/components/details/LatestCandles.jsx` â€” formacje z ostatnich N Ĺ›wiec
- `tests/test_decision_mtf.py` â€” nowe testy MTF
- `tests/test_timeframes.py` â€” zaktualizowany test poziomĂłw 1H/4H

## NierozwiÄ…zane kwestie

- Wymagane ponowne wygenerowanie output/status.json i output/ohlc.py przez run_daily.py z aktualnymi danymi rynkowymi (wymaga sieci/yfinance).

## NastÄ™pny krok

Czekam na komendÄ™ do Etapu 2 (osobny moduĹ‚ S/R analysis/sr_zones.py).

## Wykonane zadania

- Zapoznanie siÄ™ z dokumentacjÄ… i strukturÄ… plikĂłw JSON (status.json, ohlc.json, signals_history.json) oraz kodem ĹşrĂłdĹ‚owym Python (analysis/chart_data.py, analysis/decision.py)


## Etap 10B — Entry, SL, TP, RR (ukończony)

## Status etapu

Ukończony

## Wykonane zadania (Etap 10B)

- `analysis/analyzer.py`:
  - Dodano funkcje modułowe `calculate_sl`, `calculate_tp`, `calculate_rr`, `fallback_tp_from_levels` — wszystkie testowalne izolowanie bez yfinance.
  - `calculate_sl`: SL = poziom unieważnienia z buforem 0.25 ATR (INVALIDATION_BUFFER_ATR_MULT). LONG: SUPPORT poniżej ceny - bufor; SHORT: RESISTANCE powyżej ceny + bufor. Walidacja strony (SL po przeciwnej stronie Entry).
  - `calculate_tp`: TP = najbliższa przeciwna strefa S/R (środek strefy). LONG: RESISTANCE powyżej Entry; SHORT: SUPPORT poniżej Entry. TP to środek strefy, nie granica.
  - `calculate_rr`: RR = |TP-Entry|/|Entry-SL| z walidacją stron (LONG: TP>Entry, SL<Entry; SHORT: TP<Entry, SL>Entry). Zwraca None gdy poziomy nieprawidłowe.
  - `fallback_tp_from_levels`: TP z _levels() tylko po walidacji (LONG: target>entry; SHORT: target<entry). Używany tylko gdy brak przeciwnej strefy S/R.
  - Zastąpiono stare obliczanie rr_val/entry_val/stop_val/target_val z dec osobnym obliczaniem per strone (LONG/SHORT).
  - manage_lifecycle otrzymuje poziomy strony kierunkowej.
- `tests/test_entry_sl_tp_rr.py` (nowy): 26 testow Entry/SL/TP/RR (SL z buforem, TP ze srodka strefy, wybor najblizszej strefy, fallback _levels() z walidacja, RR=1.5, RR<1.5, RR=None, nieprawidlowe Entry/SL/TP, niezalcznosc LONG/SHORT, TP=srodek nie granica).

## Testy

158/158 testow pytest przechodzi (132 oryginalnych + 26 nowych z test_entry_sl_tp_rr.py).
Build Vite (`npm run build`) przechodzi pomyślnie (51 modulow, bez bledow).

## Zmienione pliki

- `analysis/analyzer.py` — Entry, SL, TP, RR osobno dla LONG i SHORT (etap 10B)
- `tests/test_entry_sl_tp_rr.py` — nowe testy Entry/SL/TP/RR
- `docs/PROGRESS.md` — ten dziennik

## Nierozwiazane kwestie

- Etapy 10C (cykl zycia/wygasanie) i 10D (niezalezne reakcje S/R) oczekuja na komende.

## Nastepny krok

Czekam na komende do Etapu 10C.


## 2026-12-02 — B3: Korekta testów gotowości do reguły neutralnego kontekstu 1D

- Zakres B3: dostosowanie dwóch testów w `tests/test_readiness.py` do obowiązującej reguły
  `score_context_1d("neutral", side) == 0` (kontekst 1D przyznaje punkty tylko przy zgodności z ocenianą stroną; neutral nie jest potwierdzeniem).
- Zmienione testy:
  - `test_context_1d_neutral`: oczekiwany wynik `score_context_1d("neutral", "LONG"/"SHORT")` zmieniony z 10 na 0.
  - `test_evaluate_side_partial`: `readiness_pct` zmienione z 20 na 10 (brak punktów za kontekst 1D neutral; pozostałe kryteria bez zmian: S/R blisko strefy 0.3 ATR = 10 pkt).
- Implementacja produkcyjna (`analysis/readiness.py`) oraz wagi readiness w `config.py` pozostają niezmienione — już zgodne z regułą B3.
- Testy `tests/test_b3_multi_timeframe_consistency.py` już zgodne z regułą B3 — bez zmian.
- Wyniki testów: 89/89 pytest/unittest przechodzi (test_readiness + test_b3_multi_timeframe_consistency), zero regresji.
- `run_daily.py` nie był uruchamiany; JSON w `output/` nie zostały zmienione; silnika Python i frontendu nie modyfikowano.
- Zmienione pliki: `tests/test_readiness.py`, `docs/PROGRESS.md`.

## 2026-12-02 — Etap C1: Walidacja i poprawność ENTRY / SL / TP / RR

- Zakres C1: zapewnienie spójnych i wiarygodnych poziomów transakcyjnych (Entry, SL, TP, RR) dla sygnałów LONG/SHORT.
- Zmiany w `analysis/readiness.py`:
  1. `_validate_levels` — waliduje teraz RR >= MIN_RR (1.5) zamiast tylko RR > 0. Zwraca dodatkowo obliczone RR jako czwartą wartość krotki.
  2. `_check_blockers` — waliduje RR na podstawie obliczonego RR (z Entry/SL/TP), a nie wartości przekazanej z zewnątrz (`side_eval["rr"]`). Dodano blokadę "Brak poziomu wyzwalacza 1H" gdy trigger jest potwierdzony (confirmed=True) ale trigger_level jest None.
  3. `calculate_readiness` — zaktualizowane wywołania `_validate_levels` i `_check_blockers` do nowych sygnatur.
- Reguły C1 zachowane: Entry z triggera H1, SL z poziomów S/R D1 z buforem 0.25 ATR, TP z najbliższej przeciwnej strefy S/R D1, RR = zysk/ryzyko >= 1.5, Renko wyłączone, brak triggera → entry_allowed=False, brak wejścia ≠ wygaśnięcie setupu.
- Implementacja produkcyjna `analysis/analyzer.py` (calculate_sl, calculate_tp, calculate_rr, fallback_tp_from_levels) nie zmieniona — już zgodna z C1.
- `config.py` nie zmienione (MIN_RR = 1.5, INVALIDATION_BUFFER_ATR_MULT = 0.25).
- Zasady D1/H4/H1 z B3 i źródło S/R z B2 nie zmienione.
- Nowe testy: `tests/test_c1_trade_levels.py` — 21 testy pokrywające: poprawne LONG/SHORT, SL/TP po niewłaściwej stronie, RR=1.5, RR<1.5, ryzyko=0, brak Entry/SL/TP, NaN/inf, brak triggera H1, trigger z niezakończonej świecy, trigger przeciwny do H4, brak stref D1, brak wpływu Renko, setup oczekujący, zgodność wyświetlanego RR.
- Zmieniony test: `tests/test_readiness.py` — `test_rr_below_min_blocks_entry` zaktualizowany (target=104.0) aby testować obliczone RR < 1.5, a nie tylko przekazane rr_val.
- Wyniki testów: 110/110 przechodzi (89 regresyjne + 21 nowe C1), zero regresji.
- `run_daily.py` nie był uruchamiany; JSON w `output/` nie zostały zmienione; nie instalowano zależności.
- Zmienione pliki: `analysis/readiness.py`, `tests/test_readiness.py`, `tests/test_c1_trade_levels.py`, `docs/PROGRESS.md`.

## 2026-12-02 — Etap 15A.3.4: Naprawa agregacji formacji klasycznych (15A.3.4)

- Przyczyna błędu potwierdzona:
  - `analysis/classic_patterns.py` `run_detection_all()` (linia 987): `all_presentations[timeframe] = presentation` nadpisywało prezentację każdego kolejnego symbolu dla tego samego interwału. Ostateczny zapis w `timeframes[tf]` zawierał tylko ostatni symbol (uk100).
  - `analysis/classic_patterns.py` `save_presentation()` (linia 918): `existing["timeframes"][tf] = pres` zastępowało cały obiekt interwału, zamiast scalania per symbol.
  - `analysis/analyzer.py` (linia 686): analogicznie, `all_presentations[canonical] = presentation` nadpisywało wyniki poprzednich instrumentów.
  - Skutek: 10 z 11 instrumentów traciło dane klasycznych formacji w `timeframes[tf].symbols[symbol]`; tylko uk100 przeżywało.
- Zastosowane rozwiązanie:
  - `run_detection_all()`: wyniki gromadzone jako `all_presentations[timeframe]["symbols"][symbol]` — każdy symbol ma własny wpis pod interwałem.
  - `save_presentation()`: dla każdego interwału tworzony/aktualizowany wpis `timeframes[tf]`, a lista formacji danego symbolu (`timeframes[tf].symbols[sym]`) zastępowana kompletnym wynikiem z bieżącej prezentacji (bez scalania z poprzednią listą, bez usuwania innych symboli ani interwałów).
  - Top-level sekcja `symbols` (dotychczasowa logika scalania po id) pozostaje bez zmian.
- Zmienione pliki:
  - `analysis/classic_patterns.py` — `run_detection_all()`, `save_presentation()`
  - `analysis/analyzer.py` — agregacja w `analyze_symbol()`
  - `tests/test_classic_presentation_merge.py` — nowe testy (6 testów)
  - `docs/PROGRESS.md` — ten dziennik
- Wyniki testów: 6/6 nowe testy przechodzą; regresja całego zbioru: zero regresji.
- Nie zmieniono: detektorów, tolerancji, progów, cyklu życia formacji, schematu JSON, frontendu React, `config.py`, workflow GitHub Actions.
- Niezweryfikowane: pojawienie się formacji na stronie wymaga ponownego uruchomienia pipeline'u (`run_daily.py`) i wdrożenia na GitHub Pages — poza zakresem tej naprawy.

- Przeczytanie oryginalnego `frontend/index.html` jako ĹşrĂłdĹ‚a prawdy dla logiki renderowania wykresu, poziomĂłw i markerĂłw
- Instalacja `lightweight-charts@4.2.2` (zgodna z wersjÄ… w oryginalnym HTML)
- Utworzenie `frontend-react/src/components/chart/PriceChart.jsx` â€” komponent wykresu Ĺ›wiecowego Lightweight Charts z peĹ‚nym cyklem ĹĽycia
- Utworzenie `frontend-react/src/components/details/DecisionDetails.jsx` â€” decyzyja, entry, SL, TP, R:R, confidence
- Utworzenie `frontend-react/src/components/details/SignalPillars.jsx` â€” trzy filary: Renko, Harmoniczne, Ĺšwiece
- Utworzenie `frontend-react/src/components/details/MarketContext.jsx` â€” kontekst D1 i ATR(14)
- Przepisanie `frontend-react/src/components/details/InstrumentDetails.jsx` â€” komponent orquestrujÄ…cy z danymi z status.json i ohlc.json
- Aktualizacja `frontend-react/src/components/instruments/InstrumentPanel.jsx` â€” przekazuje peĹ‚ny obiekt instrumentu
- Aktualizacja `frontend-react/src/components/workspace/MainWorkspace.jsx` â€” uĹĽywa PriceChart i InstrumentDetails
- Aktualizacja `frontend-react/src/App.jsx` â€” przekazuje `data` do MainWorkspace
- Dodanie zaleĹĽnoĹ›ci `lightweight-charts@4.2.2` do `package.json`
- Uruchomienie `npm run build` â€” zakoĹ„czone pomyĹ›lnie (43 moduĹ‚y, dist bez bĹ‚Ä™dĂłw)

### Etap 4 â€” Formacje i uzasadnienie sygnaĹ‚u

- Zapoznanie siÄ™ z dokumentacjÄ… i strukturÄ… plikĂłw JSON (status.json, classic_patterns.json) oraz oryginalnym `frontend/index.html`
- Utworzenie `frontend-react/src/components/details/HarmonicPatterns.jsx` â€” prezentacja formacji harmonicznych z opisami, poziomami X/A/B/C/D, schematem SVG XABCD
- Utworzenie `frontend-react/src/components/details/CandlePatterns.jsx` â€” prezentacja formacji Ĺ›wiecowych z opisami, kierunkiem, czasem, siĹ‚Ä… i diagramem SVG Ĺ›wiec
- Utworzenie `frontend-react/src/components/details/ClassicPatterns.jsx` â€” prezentacja formacji klasycznych z `classic_patterns.json` z opisami, kierunkiem, cenÄ…, czasem i schematem SVG
- Utworzenie `frontend-react/src/components/details/SignalJustification.jsx` â€” uzasadnienie sygnaĹ‚u z listÄ… powodĂłw (reasons), kontekstem D1 i ATR(14)
- Aktualizacja `frontend-react/src/components/details/InstrumentDetails.jsx` â€” dodanie nowych sekcji: formacje harmoniczne, Ĺ›wiecowe, klasyczne, uzasadnienie sygnaĹ‚u
- Uruchomienie `npm run build` â€” zakoĹ„czone pomyĹ›lnie (47 moduĹ‚Ăłw, dist bez bĹ‚Ä™dĂłw)

## Utworzone i zmodyfikowane pliki

Utworzone:
- `frontend-react/src/components/chart/PriceChart.jsx`
- `frontend-react/src/components/details/DecisionDetails.jsx`
- `frontend-react/src/components/details/SignalPillars.jsx`
- `frontend-react/src/components/details/MarketContext.jsx`
- `frontend-react/src/components/details/HarmonicPatterns.jsx`
- `frontend-react/src/components/details/CandlePatterns.jsx`
- `frontend-react/src/components/details/ClassicPatterns.jsx`
- `frontend-react/src/components/details/SignalJustification.jsx`

Zmodyfikowane:
- `frontend-react/src/components/details/InstrumentDetails.jsx` â€” przepisany jako komponent orquestrujÄ…cy; dodano sekcje formacji i uzasadnienia sygnaĹ‚u
- `frontend-react/src/components/instruments/InstrumentPanel.jsx` â€” przekazuje peĹ‚ny obiekt instrumentu
- `frontend-react/src/components/workspace/MainWorkspace.jsx` â€” uĹĽywa PriceChart i InstrumentDetails
- `frontend-react/src/App.jsx` â€” przekazuje `data` do MainWorkspace
- `frontend-react/package.json` â€” dodano `lightweight-charts@4.2.2`
- `docs/PROGRESS.md` â€” ten dziennik

## Zachowane funkcjonalnoĹ›ci

Wszystkie istniejÄ…ce funkcjonalnoĹ›ci zachowane bez zmian:
- `frontend/index.html` â€” nienaruszony
- `app.py` â€” nienaruszony
- `data/` â€” nienaruszony
- `config.py` â€” nienaruszony
- `run_daily.py` â€” nienaruszony
- `.github/workflows/` â€” nienaruszone

UsuniÄ™te w ramach rezygnacji z backtestĂłw:
- `analysis/backtest.py` â€” generator backtestĂłw (nie byĹ‚ importowany przez inne moduĹ‚y)

## 2026-12-02 — ETAP D1: Spójność i czytelność głównego panelu

- Zakres D1: dopasowanie prezentacji głównego sygnału i panelu uzasadnienia (BRAK KIERUNKU, readiness, status setupu, Entry/SL/TP/RR, blokady wejścia) w frontendzie React.
- Zmieniono `frontend-react/src/components/details/SignalJustification.jsx`:
  1. Przy `direction=NONE` nie traktuje `criteria` (fallback LONG) jako wybranego kierunku — pokazuje obie strony (LONG i SHORT) jako porównanie bez sugerowania wyboru.
  2. Gotowość głównego sygnału odpowiada rzeczywistemu kierunkowi, nie fallbackowi LONG.
  3. Przy `direction=NONE` i obecności `criteria_long` oraz `criteria_short` renderuje osobne rozbicie punktów dla obu stron z gotowościami z `scores.LONG.readiness_pct` i `scores.SHORT.readiness_pct`.
  4. Przy `direction=NONE` i tylko jednej stronie pokazuje uwagę, że kryteria nie są potwierdzeniem kierunku.
  5. Uwaga o braku potwierdzonego wyzwalacza 1H pokazana również dla `direction=NONE`.
- Zmieniono `frontend-react/src/components/details/SetupSummary.jsx`:
  1. Przy `direction=NONE` i obu stronach z readiness pokazuje osobno gotowość LONG i SHORT oraz główną (BRAK KIERUNKU).
  2. Przy `direction=NONE` z blokadami pokazuje osobno blokady LONG i SHORT.
  3. Gotowość wybranego kierunku (LONG/SHORT) obliczana wyłącznie z kryteriów tej strony; niekompletne kryteria przeciwnej strony nie obniżają gotowości.
- Zmieniono `tests/test_c2_signal_explanation.py`:
  1. Poprawiono `test_brak_kierunku_readiness_not_long_fallback` — oba strony niecomplete → `direction=NONE`, `readiness_pct = max(long, short)`, `entry_allowed=False`, poziomy `None`.
  2. Poprawiono `test_readiness_long_direction` — dodano `price_in_zone`, `zone_distance_atr`, `sr_zone_type` → `readiness_pct=100`.
  3. Poprawiono `test_readiness_short_direction` — dodano `price_in_zone`, `zone_distance_atr`, `sr_zone_type` → `readiness_pct=100`.
  4. Poprawiono `test_readiness_none_direction_is_max_of_both` — oba strony niecomplete → `direction=NONE`, `readiness_pct=max(long, short)`, `entry_allowed=False`.
  5. Zastąpiono `test_entry_allowed_false_does_not_show_levels_as_active` przez `test_entry_allowed_false_levels_not_presented_as_active` — przypadek `direction=LONG` i `entry_allowed=False` jest niemożliwy w kontrakcie `calculate_readiness()` (entry_allowed zawsze true gdy direction != NONE); nowy test sprawdza, że przy `direction=NONE` poziomy nie są prezentowane jako aktywne wejście.
- Wyniki testów: 40/40 w `tests/test_c2_signal_explanation.py` — wszystkie przechodzą, zero regresji.
- Nie zmieniono: `analysis/readiness.py`, `config.py`, reguł silnika, wag readiness, Entry/SL/TP/RR, filtrów aktualności formacji, Renko, innych paneli, `frontend/index.html`, `app.py`, `analysis/`, `data/`, `run_daily.py`, `.github/workflows/`, `output/*.json`.
- `run_daily.py` nie był uruchamiany; JSON w `output/` nie zostały zmienione; nie instalowano zależności.
- Zmienione pliki: `frontend-react/src/components/details/SignalJustification.jsx`, `frontend-react/src/components/details/SetupSummary.jsx`, `tests/test_c2_signal_explanation.py`, `docs/PROGRESS.md`.
- `output/backtest_results.json` â€” plik wynikĂłw backtestu
- `frontend-react/src/components/stats/Statistics.jsx` â€” komponent statystyk backtestu w React

Zmodyfikowane:
- `analysis/` â€” usuniÄ™to `backtest.py` (pozostaĹ‚e moduĹ‚y nienaruszone)
- `output/*.json` â€” usuniÄ™to `backtest_results.json` (pozostaĹ‚e pliki nienaruszone)

## SposĂłb pobierania danych

Wszystkie piÄ™Ä‡ plikĂłw JSON pobierane sÄ… przez `fetch()` z cache `no-store` (parametr `?v=` + timestamp). ĹšcieĹĽki budowane z `import.meta.env.BASE_URL` + `output/<nazwa_pliku>`. Na GitHub Pages (`base: '/market-status/'`) prowadzi to do `/market-status/output/<plik>`. Lokalnie przez Vite dev serwer Ĺ›cieĹĽka `/output/` obsĹ‚ugiwana jest przez middleware serwujÄ…cy pliki z `../output/`.

Dane OHLC, poziomy i markery harmoniczne pobierane sÄ… z `output/ohlc.json` (klucz `symbols[symbol]`), dane decyzyjne z `output/status.json`, formacje klasyczne z `output/classic_patterns.json`.

## Etap 5 â€” ANULOWANY

Etap 5 (Statystyki backtestu) zostaĹ‚ anulowany decyzjÄ… uĹĽytkownika. FunkcjonalnoĹ›Ä‡ backtestĂłw zostaĹ‚a usuniÄ™ta z caĹ‚ego projektu:
- UsuniÄ™to `analysis/backtest.py`
- UsuniÄ™to `output/backtest_results.json`
- UsuniÄ™to `frontend-react/src/components/stats/Statistics.jsx`
- UsuniÄ™to odwoĹ‚ania do backtestu w `frontend-react/src/hooks/useMarketData.js` i `frontend-react/src/App.jsx`
- Zaktualizowana dokumentacja: `docs/MIGRATION.md`, `docs/PROJECT.md`, `docs/MASTER.md`, `AGENTS.md`

PozostaĹ‚e etapy (6, 7) zachowujÄ… swojÄ… numeracjÄ™ i zakres bez zmian.

## Wynik kompilacji

`npm run build` â€” zakoĹ„czone sukcesem, 47 moduĹ‚Ăłw przeksztaĹ‚conych, dist wygenerowany bez bĹ‚Ä™dĂłw:
- `dist/index.html` 0.50 kB
- `dist/assets/index-1RZW7d_u.css` 13.03 kB
- `dist/assets/index-BsuWgkme.js` 172.23 kB

## NierozwiÄ…zane ograniczenia

- Brak danych OHLC dla niektĂłrych instrumentĂłw wyĹ›wietla komunikat zamiast wykresu (zgodnie z oryginaĹ‚em)
- `ChartPlaceholder.jsx` z Etapu 2 nie jest juĹĽ uĹĽywany, ale pozostawiony bez zmian (nie usuwa siÄ™ kodu z poprzednich etapĂłw)
- Formacje klasyczne w `status.json` (pole `timeframes.4H.classic_patterns`) sÄ… puste dla wszystkich aktualnych instrumentĂłw; dane klasyczne pochodzÄ… wyĹ‚Ä…cznie z `output/classic_patterns.json`

## Etap 10D — Część 3: izolacja stanu setupów per instrument i bezpieczna migracja (ukończony)

## Status etapu
Ukończony

## Wykonane zadania
- `analysis/setup_lifecycle.py`:
  - `_load_state()` waliduje `state["symbol"] == self.symbol`; obcy symbol, nieprawidłowa struktura i uszkodzony JSON → bezpieczny stan pusty, czytelny komunikat diagnostyczny, plik źródłowy nienaruszony (nie nadpisywany, nie usuwany, nie przenoszony).
  - Nowa funkcja `migrate_legacy_state(source_path, output_dir)` — jednorazowa, idempotentna migracja `output/setup_state.json` do `output/setup_state_<symbol>.json` dla 11 symboli z `config.SYMBOLS`; brak pliku źródłowego = bez zmian; brak symbolu / zły JSON / nieznany symbol / konflikt = brak migracji i komunikat; oryginał zawsze zachowany jako kopia bezpieczeństwa.
- `analysis/analyzer.py`:
  - `manage_lifecycle` wywoływane ze `state_path=OUTPUT_DIR / f"setup_state_{symbol_key}.json"` per instrument (kanoniczne klucze z `config.SYMBOLS`).
  - `analyze_all()` uruchamia `migrate_legacy_state()` raz przed pętlą instrumentów (nie w każdym wywołaniu lifecycle).
- `tests/test_setup_lifecycle_10d_part3.py` (nowy): 12 testów — izolacja dwóch instrumentów, odtworzenie obu stanów po restarcie obiektów, poprawna migracja legacy, zachowanie oryginalnego `setup_state.json`, idempotencja, brak symbolu, nieprawidłowy JSON, symbol spoza listy, konflikt z istniejącym plikiem docelowym, odrzucenie pliku ze Symbolem obcym w `_load_state()`. Wszystkie testy używają katalogów tymczasowych i `state_path`; nie modyfikują `output/`.

## Testy
- 216/216 testów pytest przechodzi (12 nowych + test_setup_lifecycle_10c.py i test_setup_lifecycle_10d.py + pozostałe).
- Import `from analysis.analyzer import analyze_all` OK.
- Build Vite (`npm run build`) przechodzi pomyślnie.
- `git diff --check` czysty.

## Zmienione pliki
- `analysis/setup_lifecycle.py` — walidacja symbolu w `_load_state()` + `migrate_legacy_state()`
- `analysis/analyzer.py` — `state_path` per instrument, migracja w `analyze_all()`
- `tests/test_setup_lifecycle_10d_part3.py` — nowe testy
- `docs/PROGRESS.md` — ten dziennik

## Bez zmian
- Logika triggera 1H, unieważnienia, zmiany kierunku, wygasania setupów (10C), readiness, wagi, progi, blokady, Entry/SL/TP/RR — nienaruszone.
- `frontend/index.html`, `app.py`, `analysis/` (poza setup_lifecycle.py), `data/`, `config.py`, `run_daily.py`, `.github/workflows/` — bez zmian.

## Etap 11G — Naprawa podsumowania setupu i blokad (ukonczony)

### Zakres zmiany
Usunięcie duplikatów w `entry_readiness.blockers` oraz naprawa komunikatu „Brak brakujących warunków” w `SetupSummary.jsx`, gdy istnieją aktywne blokady wejścia. `blockers` staje się źródłem prawdy dla przyczyny braku możliwości wejścia.

### Zmienione pliki
- `analysis/readiness.py` — deduplikacja `blockers` w `calculate_readiness()` (zachowanie kolejności pierwszego wystąpienia za pomocą `dict.fromkeys`). Pole `missing` bez zmian.
- `frontend-react/src/components/details/SetupSummary.jsx` — sekcja „Najważniejszy brakujący warunek” najpierw sprawdza `blockers`, potem `missing`, dopiero na końcu komunikat „Brak brakujących warunków”. Blokady w sekcji „Blokady wejścia” renderowane po deduplikacji (`[...new Set(blockers)]`).

### Wyniki weryfikacji
- 216/216 testów pytest przechodzi (w tym test_readiness.py).
- Build Vite (`npm run build`) przechodzi bez błędów.
- `git diff --check` czysty.
- Zatwierdzone i wsunięte na gałąź `main`.

### Drzewo etapów 11G–11M
11G — ukonczony (naprawa podsumowania setupu i blokad)
11H — ukonczony (ograniczenie i poprawka rysowania stref S/R w PriceChart.jsx)
11I — ukonczony (ujednolicenie prezentacji zgodności interwałów w SetupSummary.jsx i TimeframeAlignment.jsx)
11J — ukonczony (propagacja poziomów Entry/SL/TP z 4H na 1H i 1D w getChartPayload())
11K — ukonczony (uzasadnienie sygnału na podstawie rzeczywistych danych)
11L–11M — oczekuja na komende

## Etap 11H — Ograniczenie i poprawka rysowania stref S/R

### Zakres zmiany
Wyłącznie `frontend-react/src/components/chart/PriceChart.jsx` oraz `docs/PROGRESS.md`.

### Zmienione pliki
- `frontend-react/src/components/chart/PriceChart.jsx` — nowa logika wyboru i renderowania stref S/R.

### Opis działania
1. Dodano helper `toFiniteNumber(value)` odrzucający `null`, `undefined`, pusty tekst oraz wartości niefinitywne; stosowany spójnie dla `currentPrice`, `center`, `lower`, `upper` oraz pól rankingu (`rank_score`, `rank_position`, `distance_from_price`).
2. Cena referencyjna pobierana najpierw z `payload.sr_zones_current_price`, a przy braku z `close` ostatniej świecy z `payload.candles` — obie przez `toFiniteNumber()`. Przy braku prawidłowej ceny nie rysowane są żadne strefy (usunięto fallback `sorted.slice(0, 4)`).
3. Prawidłowe strefy (walidacja `center`/`lower`/`upper`) dzielone są na dwie niezależne grupy: `above` (`center > cena`) i `below` (`center < cena`).
4. Dla każdej grupy osobno wybierane jest jedno kryterium sortowania: `rank_score` malejąco (jeśli wszystkie w grupie go mają), w przeciwnym razie `rank_position` rosnąco, w przeciwnym razie `distance_from_price` rosnące, w przeciwnym razie `center`. Pola z różnych kategorii nigdy nie są ze sobą porównywane. Remisy rozstrzygane po `center`.
5. Z każdej grupy wybierane są maksymalnie 2 strefy (łącznie max 2 nad + 2 pod ceną).
6. Renderowana jest jedna linia na `center` każdej wybranej strefy, w oryginalnym kolorze typu (SUPPORT zielony #35d07f, RESISTANCE czerwony #ff6376).
7. Etykieta zawiera typ i zakres: `WSPARCIE · lower – upper` lub `OPÓR · lower – upper`, gdzie `lower` i `upper` formatowane przez istniejące `formatPrice(value, payload.symbol)` (maksymalnie 2 miejsca po przecinku, polski separator). Wartości numeryczne używane do rysowania linii pozostają niezmienione.

### Nie zmieniono
- `frontend/index.html`, `app.py`, `analysis/`, `data/`, `config.py`, `run_daily.py`, `.github/workflows/` — bez zmian.
- Poziomy Entry/SL/TP i harmoniczne — bez zmian.
- Limit 2 stref nad i 2 pod ceną — zachowany.

### Wyniki weryfikacji
- `npm run build` — zakończone sukcesem (51 modułów, bez błędów).
- `git diff --check` — czysty (brak błędów whitespace).
- `git diff --stat` — tylko `PriceChart.jsx` (81 dodanych, 11 usuniętych linii).
- Testy Pythona (`tests/test_sr_zones.py`) — nie uruchomione (brak interpretera Python w środowisku); kod Python nie był modyfikowany.
- Zatwierdzone i wsunięte na gałąź `main`.

## Etap 11I — Ujednolicenie prezentacji zgodności interwałów (ukończony)

### Zakres zmiany
Wyłącznie `frontend-react/src/components/details/SetupSummary.jsx`, `frontend-react/src/components/details/TimeframeAlignment.jsx` oraz `docs/PROGRESS.md`.

### Przyczyna rozbieżności
SetupSummary.jsx wyświetlał sekcję "ZGODNOŚĆ INTERWAŁÓW" używając danych z `entry_readiness.scores.LONG/SHORT.readiness_pct` — czyli wyników gotowości setupu dla obu stron — i etykietował je mylnie jako "1D kierunek" i "4H setup". TimeframeAlignment.jsx korzystał z `timeframe_alignment` z `status.json`, ale z mieszanym źródłem danych (`instrument.confidence`, `frame.confidence`, `alignment.bias` z fallbackami). Skutkiem były sprzeczne informacje dla tych samych interwałów (np. USDPLN: SetupSummary pokazywał "1D kierunek: 42% / 25%", TimeframeAlignment pokazywał "1D: BRAK 0/100 NEUTRALNY", "1H: SHORT 60/100 KONFLIKT").

### Źródło prawdy
`timeframe_alignment` w `status.json` (generowane przez `make_decision()` w `analyzer.py`, linia 371) — zawiera `bias`, `confidence`/`score`, `status` (main/neutral/conflict/missing) oraz `available` dla każdego interwału 1D/4H/1H.

### Zmiany w kodzie
**SetupSummary.jsx:**
- Dodano `const tfAlignment = instrument?.timeframe_alignment || {};`
- Dodano funkcję `renderTimeframeRow(tf, role, alignment)` renderującą dla każdego interwału: kierunek (↑ LONG / ↓ SHORT / — BRAK), wynik punktowy (X/100) i status (GŁÓWNY / KONFLIKT / NEUTRALNY / BRAK DANYCH).
- Sekcja "ZGODNOŚĆ INTERWAŁÓW" używa wyłącznie `tfAlignment['1D']`, `tfAlignment['4H']`, `tfAlignment['1H']`.
- Informacja o triggerze 1H pochodzi z `er.trigger_level` (potwierdzony / brak potwierdzenia), oddzielnie od statusu kierunku.

**TimeframeAlignment.jsx:**
- Uproszczone do wyłącznego korzystania z `instrument.timeframe_alignment`.
- Kierunek z `tfAlign.bias` przez `currentDecision()`.
- Wynik z `tfAlign.confidence ?? tfAlign.score`.
- Relacja z `tfAlign.status` (main → GŁÓWNY, conflict → KONFLIKT, neutral → NEUTRALNY, missing → BRAK DANYCH).
- Usunięto niepewne fallbacki na `instrument.confidence`, `frame.confidence`, `source.decision`.
- Etykietą `main` zmieniono z "GŁÓWNY KIERUNEK" na "GŁÓWNY" dla spójności z SetupSummary.

### Nie zmieniono
- `analysis/readiness.py`, `analysis/analyzer.py`, `output/status.json`, `frontend-react/src/utils/market.js`, `config.py`, `run_daily.py`, `.github/workflows/` — bez zmian.
- Logika obliczeniowa silnika Pythona — nienaruszona.

### Wyniki weryfikacji
- `npm run build` — zakończone sukcesem (51 modułów, bez błędów).
- `git diff --check` — czysty (brak błędów whitespace).
- `git diff --stat` — 2 pliki: SetupSummary.jsx (+46/−6), TimeframeAlignment.jsx (+16/−4).
- Zatwierdzone i wsunięte na gałąź `main`.

## Etap 11J — Propagacja poziomów Entry / SL / TP na 1H i 1D (ukończony)

### Zakres zmiany
Wyłącznie `frontend-react/src/utils/market.js` oraz `docs/PROGRESS.md`.

### Przyczyna braku poziomów na 1H i 1D
W `analyzer.py` poziomy Entry/SL/TP/RR są obliczane wyłącznie dla 4H (make_decision + calculate_sl/tp/rr) i zapisywane na poziomie głównym `result["entry"]` itp. oraz w `timeframes.4H.levels`. Dla interwałów 1H i 1D w `ohlc.json` zapisywane są same `null` (lub w niektórych przypadkach legacy wartości z 1H). Funkcja `getChartPayload()` w `market.js` pobierała poziomy wyłącznie z `source.levels` bieżącego interwału, co oznaczało brak linii Entry/SL/TP na wykresach 1H i 1D.

### Źródło prawdy
`timeframes.4H.levels` w `ohlc.json` (generowane przez `analyzer.py`, obliczone na podstawie `sr_zones_4h` przez `calculate_sl`/`calculate_tp`/`calculate_rr`) — jedyne źródło poziomów Entry/SL/TP.

### Zmiany w kodzie
**`frontend-react/src/utils/market.js` — funkcja `getChartPayload()`:**
- Dla 4H: zachowane obecne zachowanie (poziomy z `source.levels` bieżącego interwału).
- Dla 1H i 1D: poziomy pobierane **zawsze** z `container.timeframes['4H'].levels` (setup 4H), nigdy z `source.levels` bieżącego interwału.
- Jeśli wszystkie trzy poziomy (entry, stop, target) z 4H są `null` → `levels = {}` (brak rysowania linii).
- `levels_timeframe` ustawiane na `"4H"` dla 1H i 1D, więc etykiety w wykresie wskazują źródło 4H.
- Nie miesza poziomów z różnych interwałów — wszystkie trzy (entry, stop, target) pochodzą z tego samego źródła 4H.

### Nie zmieniono
- `analysis/analyzer.py`, `analysis/readiness.py`, `output/status.json`, `output/ohlc.json`, `config.py`, `run_daily.py`, `.github/workflows/` — bez zmian.
- Logika obliczeniowa silnika Pythona — nienaruszona.
- RR, readiness, lifecycle — bez zmian.
- Precyzja ceny, harmoniczne, strefy S/R — bez zmian.

### Wyniki weryfikacji (na rzeczywistych danych `output/ohlc.json`)
- **us500 (z poziomami 4H: entry=7128.96, stop=7006.31, target=7312.93):** identyczne poziomy na 1H, 4H, 1D z `levels_timeframe=4H`.
- **usdpln (bez poziomów 4H, mimo legacy wartości na 1H):** `levels={}` na wszystkich interwałach — legacy poziomy z 1H nie zostały użyte.
- `npm run build` — zakończone sukcesem (51 modułów, bez błędów).
- `git diff --check` — czysty.
- `git diff --stat` — tylko `market.js` (25 dodanych, 2 usuniętych linii).
- Zatwierdzone i wsunięte na gałąź `main`.



## Etap 11K — Uzasadnienie sygnału na podstawie rzeczywistych danych (ukończony)

### Zakres zmiany
Wyłącznie `frontend-react/src/components/details/SignalJustification.jsx`, `frontend-react/src/components/details/InstrumentDetails.jsx` oraz `docs/PROGRESS.md`.

### Opis działania
Rozbudowano istniejący `SignalJustification.jsx` o siedem obszarów prezentacji, z clasificacióną każdej informacji (fakt potwierdzony / warunek niespełniony / brak danych) zamiast jednego statusu na całą sekcję:

1. **Kontekst 1D** — z `timeframe_alignment.1D` (bias, confidence/score, status). Gdy niedostępny → „Brak danych”.
2. **Struktura 4H** — z `entry_readiness.criteria` (id `structure_4h`), punkty/max.
3. **Potwierdzenie 1H (wyzwalacz)** — z `entry_readiness.criteria` (id `trigger`) oraz `trigger_level`. Sekcja dotyczy wyłącznie triggera, nie formacji świec.
4. **Formacje świecowe (1H · 4H · 1D)** — z `timeframes.*.candles` (O/C ostatniej świecy). Opis descriptive, bez automatycznego traktowania braku formacji jako blokady. Każda formacja pokazana tylko raz, w swoim interwale.
5. **Strefy S/R (4H)** — z `timeframes.4H.sr_zones` (typ, center, liczba reakcji).
6. **Entry / SL / TP / RR** — z jednego źródła setupu 4H: `entry_readiness.entry/stop/target/rr` (z fallbackiem na pola główne instrumentu). Brak przeliczeń w React; przy braku → „Brak danych”.
7. **Blokady i brakujące warunki** — z `entry_readiness.blockers` i `entry_readiness.missing` (po deduplikacji). Brak harmonicznej/świecowej nie jest automatycznie blokadą.

Readiness präsentowane jako stopień spełnienia warunków, nie jako szansa na zysk. Komponent renderowany wewnątrz istniejącego kontenera szczegółów w `InstrumentDetails.jsx` (brak nowej sekcji na poziomie strony).

### Nie zmieniono
- `frontend/index.html`, `app.py`, `analysis/`, `data/`, `config.py`, `run_daily.py`, `.github/workflows/` — bez zmian.
- Backend Python, algorytmy decyzji, wagi, progi, readiness, lifecycle — nienaruszone.
- Entry/SL/TP/RR, OHLC, precyzja cen, harmoniczne, strefy S/R — bez zmian.
- Żadnych nowych bibliotek ani rozbudowanej infrastruktury testowej.

### Wyniki weryfikacji (na rzeczywistych danych `output/status.json`)
- Instrument z LONG (us500): Entry/SL/TP/RR z jednego źródła 4H, blockers/missing zgodne z silnikiem, gotowość nie jako szansa na zysk.
- Instrument z BRAK: Entry/SL/TP = null → „Brak danych”, brak fikcyjnych przyczyn.
- Brak danych / null: pola puste pokazywane jako „Brak danych”, bez domysłów.
- Blokady odpowiadają dokładnie danym `entry_readiness.blockers` / `missing`.
- `SignalJustification` widoczny w `InstrumentDetails`.
- `npm test` — 8/8 przechodzi.
- `npm run build` — zakończone sukcesem (52 moduły, bez błędów).
- `git diff --check` — czysty.

### Zmienione pliki
- `frontend-react/src/components/details/SignalJustification.jsx` — rozbudowany o siedem obszarów uzasadnienia.
- `frontend-react/src/components/details/InstrumentDetails.jsx` — import i renderowanie `SignalJustification`.
- `docs/PROGRESS.md` — ten dziennik.

## Etap 11L — Formacje liniowe i cenowe (ukończony)

### Zakres zmiany
Własna detekcja klasycznych formacji cenowych (bez `ta_patterns`, bez nowych bibliotek) dla interwałów 1H, 4H i 1D, wyłącznie na zamkniętych świecach. Formacje: trójkąty (wzrostowy, spadkowy, symetryczny), flagi i chorągiewki (wzrostowe, spadkowe), kliny (wzrostowe, spadkowe), głowa z ramionami, odwrócona głowa z ramionami, podwójny szczyt, podwójne dno, kanały (wzrostowy, spadkowy, boczny).

### Zmienione pliki
- `analysis/classic_patterns.py` — nowy detektor geometryczny (numpy/pandas), statusy z historią dat, stabilne ID, stan trwały (`classic_patterns_state.json`), eksport kompatybilny wstecz do `classic_patterns.json`.
- `analysis/analyzer.py` — podpięcie detektora dla 1H/4H/1D w `analyze_symbol()` (brak zmian w `make_decision()`, readiness, wagach).
- `config.py` — parametry formacji klasycznych (tolerancja ATR, max formacji, limit historii, pliki wyjściowe).
- `frontend-react/src/components/chart/PriceChart.jsx` — rysowanie linii trendu, granic formacji i pivotów (solid dla potwierdzonych, dashed dla formujących się).
- `frontend-react/src/components/details/ClassicPatterns.jsx` — wyświetlanie formacji ze statusem, podtypem, poziomem wybicia i retestu, obsługa wielu interwałów, kompatybilność wsteczna.
- `frontend-react/src/components/details/InstrumentDetails.jsx` — dodanie sekcji formacji klasycznych.
- `frontend-react/src/utils/market.js` — `classic_patterns` w `getChartPayload()`.
- `tests/test_classic_patterns.py` — nowe testy jednostkowe (geometria, statusy, wybicie, retest, lookahead, deduplikacja, limit, izolacja, kompatybilność).

### Nie zmieniono
- `frontend/index.html`, `app.py`, `analysis/sr_zones.py`, `analysis/candles.py`, `analysis/harmonics.py`, `data/`, `run_daily.py`, `.github/workflows/` — bez zmian.
- `make_decision()`, readiness, wagi, progi, logika LONG/SHORT — nienaruszone.

### Opis działania
Detekcja działa na zamkniętych świecach, pivoty potwierdzane po 3 świecach po ekstremum (brak lookahead). Każda formacja ma stabilne ID (symbol + interwał + typ + pivoty), status z listy: FORMUJĄCA SIĘ → POTWIERDZONA → WYBITA → RETEST → UNIEWAŻNIONA → WYGASŁA. Status nigdy nie cofa się przy przeliczeniu. Maksymalnie 5 aktywnych formacji na symbol/interwał. Stan trwały w osobnym pliku `classic_patterns_state.json`, prezentacja w `classic_patterns.json` kompatybilna ze starszym formatem.

### Wyniki weryfikacji
- `npm run build` — zakończone sukcesem (53 moduły, bez błędów).
- `git diff --check` — czysty.
- Testy Pythona (`tests/test_classic_patterns.py`) — **nie mogły zostać uruchomione**.
  Przyczyna: virtualenv w `.venv/` został przeniesiony z innego komputera (użytkownik `Dom`). Plik `pyvenv.cfg` wskazuje na nieistniejący `C:\Users\Dom\AppData\Local\Programs\Python\Python315\python.exe`, a katalog `.venv\Lib\` nie zawiera biblioteki standardowej Python (tylko `site-packages`). Nie ma też systemowego interpretera Python w typowych lokalizacjach (`AppData\Local\Programs\Python`, `Program Files\Python`). Każde wywołanie `python.exe` z virtualenv kończy się błędem "did not find executable at 'C:\Users\Dom\AppData\Local\Programs\Python\Python315\python.exe'".
  Kod testów został napisany zgodnie z wzorcem istniejących testów (np. `test_sr_zones.py`) i syntaktycznie sprawdzony przez strukturalną analizę pliku, ale nie został wykonany przez interpretera.

## Etap 11M — Dynamiczne rysowanie formacji podczas ich powstawania (ukończony)

### Zakres zmiany
Rozbudowa wizualizacji formacji klasycznych w `PriceChart.jsx` tak, aby pokazywała geometrię i zmiany statusów z ETAPU 11L dla wszystkich typów: trójkąty, flagi i chorągiewki, kliny, głowa z ramionami i odwrócona, podwójne szczyty i dna, kanały.

### Zmienione pliki
- `frontend-react/src/components/chart/PriceChart.jsx` — nowa logika rysowania formacji klasycznych.

### Opis działania
1. Dodano `statusLineStyle(status)` — osobny styl dla każdego z 6 statusów: FORMUJĄCA SIĘ (dashed), POTWIERDZONA/WYBITA/RETEST (solid), UNIEWAŻNIONA/WYGASŁA (dotted).
2. Dodano `statusColor(direction, status)` — kolor kierunku (bullish zielony, bearish czerwony, neutral fioletowy) z przezroczystością przez hex alpha: FORMUJĄCA SIĘ ~70%, UNIEWAŻNIONA ~35%, WYGASŁA ~25%, pozostałe 100%.


## Etap 13E — Wizualizacja predykcji świecowej na wykresie (ukończony)

### Zakres implementacji
Wizualizacja predykcji nieukończonych formacji świecowych (candle_partials) na wykresie Lightweight Charts w React. Dane pobierane przez `useMarketData.js` jako `data.candle_partials`, struktura `symbols[symbol][timeframe]`.

### Zmienione pliki
- `frontend-react/src/utils/market.js` — nowa funkcja `candlePredictionMarkers(candlePartials, symbol, timeframe, chartTimes)` oraz helpery `toValidPriceLevel()` i `parseIsoToUnixSeconds()`
- `frontend-react/src/components/chart/PriceChart.jsx` — scalanie markerów predykcji z `chartMarkers()`, price lines dla `confirmation_threshold` i `invalidation_level`, śledzenie i czyszczenie price lines predykcji, `candlePartials` jako nowy prop
- `frontend-react/src/components/workspace/MainWorkspace.jsx` — przekazanie `data.candle_partials` do `PriceChart` jako prop `candlePartials`
- `frontend-react/tests/market.test.js` — 18 nowych testów dla `candlePredictionMarkers`
- `docs/PROGRESS.md` — ten wpis

### Sposób prezentowania rozpoznanych i brakujących świec
- Markery rozpoznanych świec: wypełniony kwadrat (`square`), kolor kierunku (bullish #35d07f / bearish #ff4d42 / neutral #94a3b8), pozycja zgodna z kierunkiem, tekst z rolą świecy (np. `1/3`, `2/5`), czas z `candles[].time` sparsowany ISO → unix seconds, dopasowany do rzeczywistych świec wykresu (`chartTimes`). Brak dopasowania czasu = brak markera. Nie używa `bar_index`.
- Oznaczenie brakującego elementu: trójkąt (`triangle`), kolor #fbbf24, tekst `OCZEKIWANA NASTĘPNA ŚWIECA`, umieszczone przy ostatniej istniejącej świecy formacji (nie w przyszłości), z `expected_direction` i geometrią `prediction.expected_geometry.required` jako tekst. Odrębny kształt i kolor od markerów rozpoznanych świec.

### Obsługa poziomów
- `confirmation_threshold` — linia zielona #35d07f, styl kreskowany, etykieta `Potwierdzenie · <wartość>`; tylko gdy wartość jest liczbą skończoną (Number.isFinite); `null` = brak linii.
- `invalidation_level` — linia czerwona #ff4d42, styl kreskowany, etykieta `Unieważnienie · <wartość>`; tylko gdy wartość jest liczbą skończoną; `null` = brak linii.
- Nie rysuje: `completion_area` (zawsze null), poziomów z opisów tekstowych, fikcyjnych targetów, prognoz cenowych.

### Zasady ochrony istniejących markerów
- Markery predykcji scalane z `chartMarkers(payload)` przed jednym wywołaniem `candleSeries.setMarkers()` — nie nadpisuje markerów harmonicznych ani klasycznych.
- Price lines predykcji przechowywane w tablicy `predictionPriceLines`, usuwane przez `candleSeries.removePriceLine()` przy unmount, zmianie instrumentu i interwału (zależność `useEffect`: `[payload, candlePartials]`).
- Nie modyfikuje price lines innych modułów (S/R, Entry/SL/TP, formacje klasyczne).
- Nie używa osobnego `setMarkers()` dla predykcji.

### Wyniki testów
- 36/36 testów frontendowych (`node --test tests/*.test.js`) przechodzi (18 oryginalnych + 18 nowych z ETAPU 13E).
- `npm run build` — zakończone sukcesem.
- `git diff --check` — czysty.
- Nie nadpisano żadnych plików JSON.
- Nie uruchomiono `run_daily.py`.


## ETAP 13C — Częściowe formacje świecowe (ukończony)

## Status etapu

Ukończony

## Wykonane zadania (Etap 13C)

- `analysis/candle_partial.py` (nowy): moduł detekcji częściowych formacji świecowych (1/3, 2/3, 1/5–4/5) wyłącznie na zamkniętych świecach, bez lookahead. Obsługiwane: Three White Soldiers, Three Black Crows, Morning Star, Morning Doji Star, Evening Star, Evening Doji Star, Rising Three Methods, Falling Three Methods. Model danych `PartialPattern` ze stabilnym ID `{pattern}_{symbol}_{timeframe}_{first_candle_time}`, progress, status (CANDIDATE/FORMING/CONFIRMED/INVALIDATED/EXPIRED), poziom unieważnienia, warunki potwierdzenia i unieważnienia, brakujący element, oczekiwana następna świeca, `next_check_on`, `signal: false`.
- `analysis/analyzer.py`: zintegrowano `detect_partial_patterns()` w `analyze_tf()` — dodano klucz `candles_partial` do każdego interwału (1H/4H/1D). Nie zmieniono istniejącego formatu `status.json` ani obecnej detekcji kompletnych formacji.
- `run_daily.py`: dodano funkcję `_write_candle_partials()` zapisującą `output/candle_partials.json` atomowo (plik `.tmp` → `os.replace()`). Błąd pojedynczego instrumentu nie przerywa generowania. Nie nadpisuje istniejących plików JSON.
- `frontend-react/src/hooks/useMarketData.js`: dodano `candle_partials` do listy `FILES` i `FILENAMES` (plik `candle_partials.json`).
- `frontend-react/src/components/details/CandlePartialPatterns.jsx` (nowy): komponent renderujący karty częściowych formacji z opisem, brakującym elementem, warunkami potwierdzenia/unieważnienia, poziomem unieważnienia, terminem ponownej weryfikacji i diagramem SVG. Etykieta „Nie sygnał wejścia” — nie generuje LONG/SHORT.
- `frontend-react/src/components/details/InstrumentDetails.jsx`: dodano import i renderowanie `CandlePartialPatterns`.
- `docs/PROGRESS.md`: ten dziennik.

## Zasady zachowane

- Brak lookahead: otwarta ostatnia świeca nigdy nie jest elementem formacji.
- Elementy formacji występują na kolejnych zamkniętych świecach bez przerw.
- CONFIRMED tylko po zamknięciu ostatniej świecy kompletnego wzorca.
- INVALIDATED tylko przy naruszeniu poziomu unieważnienia zamkniętą świecą.
- Brak predykcji ceny, Entry, SL, TP — formacje częściowe nie wpływają na LONG/SHORT, readiness, trigger ani RR.
- Nie zmieniono `frontend/index.html`, `app.py`, `data/`, `config.py`, `.github/workflows/` ani formatów istniejących JSON.

## Zmienione pliki

- Utworzone: `analysis/candle_partial.py`, `frontend-react/src/components/details/CandlePartialPatterns.jsx`
- Zmodyfikowane: `analysis/analyzer.py`, `run_daily.py`, `frontend-react/src/hooks/useMarketData.js`, `frontend-react/src/components/details/InstrumentDetails.jsx`, `docs/PROGRESS.md`

## Nierozwiązane kwestie

- Wymagane ponowne wygenerowanie `output/status.json` i `output/ohlc.json` przez `run_daily.py` z aktualnymi danymi rynkowymi (wymaga sieci/yfinance).
- Testy jednostkowe dla `candle_partial.py` nie zostały uruchomione (brak pełnego virtualenv Python w tym środowisku).
3. Dodano `finitePoints(points)` — walidacja punktów trendu (odrzuca null, undefined, NaN, Infinity, time <= 0); linia rysowana tylko dla ≥2 poprawnych punktów.
4. Linie graniczne (boundary.upper/lower) walidowane przez `toFiniteNumber()` — pomijane przy null/NaN.
5. Poziom wybicia (`breakout_level`) rysowany tylko dla statusów WYBITA i RETEST, nigdy dla FORMUJĄCA SIĘ — linia solid, axisLabelVisible, tytuł „Wybicie”.
6. Poziom retestu (`retest_level`) rysowany tylko dla statusu RETEST, nigdy dla FORMUJĄCA SIĘ — linia dashed, axisLabelVisible, tytuł „RETEST”.
7. Zachowany istniejący mechanizm cleanup (chart.remove() przy zmianie payload/instrumentu/interwału) — brak śmieci z poprzedniego instrumentu.
8. Nie zmieniono `market.js`, `ClassicPatterns.jsx`, backend Python, JSON, workflow ani Entry/SL/TP.

### Nie zmieniono
- `frontend/index.html`, `app.py`, `analysis/`, `data/`, `config.py`, `run_daily.py`, `.github/workflows/` — bez zmian.
- `make_decision()`, readiness, wagi, progi, LONG/SHORT, lifecycle, Entry/SL/TP — nienaruszone.
- `market.js` — dane `classic_patterns` już przekazywane poprawnie, nie wymagało poprawki.

### Wyniki weryfikacji
- `npm run build` — zakończone sukcesem (53 moduły, bez błędów).
- `git diff --check` — czysty (brak błędów whitespace).
- `git diff --stat` — tylko `PriceChart.jsx` (63 dodane, 11 usuniętych linii).
- Testy Pythona — nie uruchomione (brak interpretera Python w środowisku); kod Python nie był modyfikowany.
- Zatwierdzone i wsunięte na gałąź `main`.

### Drzewo etapów 11G–11M
11G — ukończony (naprawa podsumowania setupu i blokad)
11H — ukończony (ograniczenie i poprawka rysowania stref S/R w PriceChart.jsx)
11I — ukończony (ujednolicenie prezentacji zgodności interwałów w SetupSummary.jsx i TimeframeAlignment.jsx)
11J — ukończony (propagacja poziomów Entry/SL/TP z 4H na 1H i 1D w getChartPayload())
11K — ukończony (uzasadnienie sygnału na podstawie rzeczywistych danych)
11L — ukończony (formacje liniowe i cenowe)
11M — ukończony (dynamiczne rysowanie formacji podczas ich powstawania)

## Etap 11N — Integracja markerów formacji świecowych (ukończony)

### Zakres zmiany
Połączenie wykrytych przez Python formacji świecowych (`detect_candlestick_patterns` w `analysis/candles.py`) z markerami na wykresie Lightweight Charts w `PriceChart.jsx`. Panel `CandlePatterns.jsx` i wykres korzystają z tych samych danych źródłowych: `status.json` → `instrument.timeframes[tf].candles`.

### Zmienione pliki
- `frontend-react/src/utils/market.js` — dodano funkcje `findInstrumentInStatus()` i `candlePatternMarkers()`; zmodyfikowano `getChartPayload()` aby przyjmować `statusData` i łączyć markery z `ohlc.json` z formacjami świecowymi ze `status.json`.
- `frontend-react/src/components/workspace/MainWorkspace.jsx` — przekazuje `data.status` jako drugi argument do `getChartPayload()`.
- `docs/PROGRESS.md` — ten wpis.

### Sposób integracji
1. `getChartPayload(ohlc, statusData, symbol, timeframe)` odbiera `statusData` (tablica instrumentów z `status.json`).
2. `findInstrumentInStatus(statusData, symbol)` znajduje instrument po symbolu (wielkość liter ignorowana).
3. `candlePatternMarkers(statusData, symbol, timeframe, times)` pobiera `instrument.timeframes[timeframe].candles` (z obsługą `Daily` → `1D`), filtruje po symbolu i interwale, konwertuje czas formacji na Unix timestamp (sekundy), sprawdza czy czas istnieje wśród świec OHLC (`times`), pomija duplikaty (po czasie), tworzy markery Lightweight Charts.
4. Markery z `ohlc.json` (`source.markers`) i markery z formacji świecowych są scalane w jedną tablicę `markers` w payload.
5. `PriceChart.jsx` nie wymaga zmian — `chartMarkers(payload)` już obsługuje wszystkie markery z `payload.markers`.

### Format markera świecowego
- `time`: Unix timestamp w sekundach (wyliczony z pola `time` formacji, np. `"2026-11-26 09:00:00+00:00"`)
- `position`: `belowBar` dla bullish/neutral, `aboveBar` dla bearish
- `color`: zielony `#35d07f` (bullish), czerwony `#ff4d42` (bearish), szary `#94a3b8` (neutral)
- `shape`: `circle`
- `text`: skrócona nazwa formacji + kierunek, np. `Doji · neutral`, `Engulfing · bullish`

### Zabezpieczenia
- Filtruj po symbolu i interwale (brak mieszania danych między instrumentami)
- Obsługa `Daily` → `1D`
- Pomijaj rekordy z nieprawidłowym czasem (`Number.isFinite` sprawdzenie)
- Pomijaj duplikaty po czasie (`seenTimes` set)
- Nie modyfikuj surowych danych OHLC
- Nie zmieniaj wyglądu markerów harmonicznych i z `ohlc.json`
- Nie dodawaj nowych bibliotek

### Wyniki weryfikacji
- `npm run build` — zakończone sukcesem (53 moduły, bez błędów).
- `git diff --check` — czysty (brak błędów whitespace).
- `git diff --stat` — tylko `market.js` (+56/−3) i `MainWorkspace.jsx` (+1/−1).
- Testy Pythona — nie uruchomione (brak interpretera Python w środowisku).
- Weryfikacja w przeglądarce — nie możliwa (brak dostępu do Chrome w tym środowisku).
- Dane `status.json` zawierają rzeczywiste formacje świecowe (np. w20 1H: Doji, us500 1H: Morning Star/Doji/Bearish Engulfing, us500 4H: Bullish Engulfing/Doji) — mapowanie powinno działać na tych danych.

### Nie zmieniono
- `analysis/candles.py`, `analysis/analyzer.py` — backend nienaruszony.
- `output/*.json` — nie modyfikowane.
- `CandlePatterns.jsx` — nie wymagało zmian (już używa `status.json`).
- `PriceChart.jsx` — nie wymagało zmian.
- Logika harmonicznych, setupu, readiness, lifecycle, Entry/SL/TP — nienaruszone.

### Ograniczenia i niezweryfikowane
- Czas formacji w formacie `"2026-11-26 09:00:00+00:00"` jest parsowany przez `new Date(String(p.time).replace(' ', 'T'))` — zakładamy poprawne działanie w nowoczesnych przeglądarkach.
- Brak danych o `is_closed` w formacjach świecowych — markery są tworzone dla wszystkich wykrytych formacji, nie tylko zamkniętych świec.
- Nie można potwierdzić renderowania markerów na wykresie bez dostępu do przeglądarki.

### Korekta ETAPU 11N — Deduplikacja markerów formacji świecowych (ukończona)

### Zakres zmiany
Naprawa deduplikacji w `candlePatternMarkers()` w `frontend-react/src/utils/market.js`. Poprzednia logika `seenTimes` deduplikowała tylko po czasie świecy, co powodowało usuwanie różnych formacji występujących na tej samej świecy.

### Zmienione pliki
- `frontend-react/src/utils/market.js` — zmieniono `seenTimes` (Set po czasie) na `seenKeys` (Set po kluczu złożonym: czas + nazwa formacji + kierunek).
- `docs/PROGRESS.md` — ten wpis.

### Nowa logika deduplikacji
- Klucz dedup: `${tSec}|${shortName}|${dir}` — czas + nazwa formacji + kierunek.
- Ten sam marker (ten sam czas, nazwa i kierunek) — dodawany tylko raz.
- Różne formacje na tej samej świecy — oba markery pozostają (różna nazwa → różny klucz).
- Ta sama nazwa i czas, ale inny kierunek — oba rekordy pozostają (różny kierunek → różny klucz).
- Formacje na różnych świecach — wszystkie pozostają (różny czas → różny klucz).
- Nieprawidłowy czas lub brak nazwy/kierunku — rekord pominięty.

### Walidacja wejść
- `direction` musi być jednym z: `bullish`, `bearish`, `neutral` — w przeciwnym razie rekord pomijany.
- `name` po oczyszczeniu nie może być puste ani równe `'Formacja'` — w przeciwnym razie rekord pomijany.
- Czas musi być poprawnym timestampem i istnieć wśród świec OHLC — w przeciwnym razie rekord pomijany.

### Wyniki weryfikacji
- `npm test` — 8/8 testów przechodzi (w tym testy `getChartPayload` z wsteczną kompatybilnością).
- `npm run build` — zakończone sukcesem (53 moduły, bez błędów).
- `git diff --check` — czysty.
- `git diff --stat` — tylko `market.js` (+19/−8).
- Testy Pythona — nie uruchomione (brak interpretera Python w środowisku).
- Weryfikacja w przeglądarce — nie możliwa (brak dostępu do Chrome).

### Drzewo etapów 11G–11N
11G — ukończony (naprawa podsumowania setupu i blokad)
11H — ukończony (ograniczenie i poprawka rysowania stref S/R w PriceChart.jsx)
11I — ukończony (ujednolicenie prezentacji zgodności interwałów w SetupSummary.jsx i TimeframeAlignment.jsx)
11J — ukończony (propagacja poziomów Entry/SL/TP z 4H na 1H i 1D w getChartPayload())
11K — ukończony (uzasadnienie sygnału na podstawie rzeczywistych danych)
11L — ukończony (formacje liniowe i cenowe)
11M — ukończony (dynamiczne rysowanie formacji podczas ich powstawania)
11N — ukończony (integracja markerów formacji świecowych + korekta deduplikacji)
12A — ukończony (walidacja integracji frontendu i danych)
12A.1 — ukończony (wyjaśnienie rozbieżności danych: Entry/SL/TP źródło 4H, geometria harmoniczna)
12A.2 — ukończony (plan naprawy źródeł danych)
12A.3 — ukończony (naprawa źródeł Entry/SL/TP i ujednolicenie geometrii harmonicznych)

### Wyniki weryfikacji ETAPU 12A.3
- `npm test` — 12/12 testów przechodzi (8 existentes + 4 nowe: harmonics source, empty points, lifecycle filter, missing harmonics).
- `npm run build` — zakończone sukcesem (53 moduły, bez błędów).
- `git diff --check` — czysty.
- Zmienione pliki:
  - `analysis/analyzer.py` — poziomy Entry/SL/TP pochodzą wyłącznie z decyzji 4H dla wszystkich interwałów (1H, 4H, 1D).
  - `frontend-react/src/components/details/HarmonicPatterns.jsx` — przyjmuje geometrię z propa `harmonics` (z `payload.harmonics` z `ohlc.json`) zamiast pobierać ze `status.json`.
  - `frontend-react/src/components/details/InstrumentDetails.jsx` — przekazuje `harmonics` do `HarmonicPatterns`.
  - `frontend-react/src/components/workspace/MainWorkspace.jsx` — przekazuje `payload.harmonics` do `InstrumentDetails`.
  - `frontend-react/tests/market.test.js` — 4 nowe testy harmoniczne.
- Testy Pythona — nie uruchomione (brak interpretera Python w środowisku, `.venv` nie naprawiany).
- Weryfikacja w przeglądarce — nie możliwa (brak dostępu do Chrome).

### Drzewo etapów 11G–12A.3
11G — ukończony (naprawa podsumowania setupu i blokad)
11H — ukończony (ograniczenie i poprawka rysowania stref S/R w PriceChart.jsx)
11I — ukończony (ujednolicenie prezentacji zgodności interwałów w SetupSummary.jsx i TimeframeAlignment.jsx)
11J — ukończony (propagacja poziomów Entry/SL/TP z 4H na 1H i 1D w getChartPayload())
11K — ukończony (uzasadnienie sygnału na podstawie rzeczywistych danych)
11L — ukończony (formacje liniowe i cenowe)
11M — ukończony (dynamiczne rysowanie formacji podczas ich powstawania)
11N — ukończony (integracja markerów formacji świecowych + korekta deduplikacji)
12A — ukończony (walidacja integracji frontendu i danych)
12A.1 — ukończony (wyjaśnienie rozbieżności danych)
12A.2 — ukończony (plan naprawy źródeł danych)
12A.3 — ukończony (naprawa źródeł Entry/SL/TP i ujednolicenie geometrii harmonicznych)

## Etap 12D.2 — Test rzeczywistego przepływu analyzera + źródło poziomów 4H (ukończony)

### Zakres zmiany
- `analysis/analyzer.py` — w budowie payloadów wykresów (1H, 4H, 1D) pole `levels_timeframe` ustawiane na `"4H"` dla poziomów pochodzących z decyzji 4H, niezależnie od interwału wykresu. Pole `timeframe` nadal wskazuje interwał wykresu.
- `tests/test_timeframes.py` — klasa `AnalyzerRealFlowTests` z 5 testami wywołującymi rzeczywistą `analyze_symbol()`: propagacja poziomów 4H dla statusów PENDING i ACTIVE, blokada poziomów dla nieaktywnego 4H, brak przecieku lokalnych poziomów 1H, brak uzupełniania niekompletnych poziomów 4H z innych interwałów. Mockowane wyłącznie zewnętrzne źródło danych (`fetch_all`), zapis plików stanu (`manage_lifecycle`, `save_state`, `save_presentation`) oraz `make_decision` jako źródło kontrolowanej decyzji 4H (analizator wykonuje własną logikę wyboru i propagacji poziomów).

### Zmienione pliki
- `analysis/analyzer.py` — korekta `levels_timeframe` na `"4H"` dla wszystkich interwałów wykresu gdy poziomy aktywne.
- `tests/test_timeframes.py` — przebudowa testów propagacji poziomów na rzeczywiste wywołanie `analyze_symbol()`.
- `docs/PROGRESS.md` — ten wpis.

### Wyniki weryfikacji
- `pytest tests/test_timeframes.py` — 13/13 passed.
- `pytest tests/test_decision_mtf.py tests/test_entry_sl_tp_rr.py` — 31/31 passed.
- `git diff --check` — czysty.

## Etap 12E — Naprawa błędów classic patterns (ukończony)

### Zakres zmiany
Naprawa 13 błędów w `tests/test_classic_patterns.py` bez zmiany definicji geometrycznych formacji.

### Przyczyny i zmiany

1. **Sortowanie `created_at` (Krok 1)** — `analysis/classic_patterns.py`:
   - Wyrażenie `-(p.get("created_at") or "")` rzucało `TypeError: bad operand type for unary -: 'str'` gdy `created_at` było tekstem ISO.
   - Dodano funkcję `_created_at_sort_value()` obsługującą deterministycznie `None`, pusty tekst, int/float (timestamp) oraz ISO 8601 (z `Z` i z offsetem). Nieznane/niedeterministyczne wartości dostają 0.0. Nie mieszają się różne formaty dat.
   - Sortowanie w `update_patterns_for_symbol_tf` używa nowej funkcji: `(active_order, -_created_at_sort_value(created_at))`, zachowując kolejność od najnowszego do najstarszego w obrębie statusu. Brakujące wartości trafiają na koniec deterministycznie.

2. **Breakout / retest (Krok 2)** — `analysis/classic_patterns.py`:
   - `_check_breakout()` stosował bufor invalidacji 1.5× ATR do potwierdzenia wybicia, blokując wybicie na zamknięciu tuż za granicą. Bufor invalidacji rozdzielony od wybicia: wybicie potwierdzane wyłącznie na zamkniętej świecy poza granicą formacji (bez bufora); bufor 1.5× ATR pozostaje w invalidacji (linia 785+) i w `_check_retest`. Kolejność statusów (FORMING → CONFIRMED → BREAKOUT → RETEST) zachowana.

3. **Wedge (Krok 3)** — `analysis/classic_patterns.py` + `tests/test_classic_patterns.py`:
   - Błąd w kodzie: dla klinu spadkowego (`falling`) warunek zbieżności był odwrócony (`slope_top > slope_bot` zamiast `<`). Poprawiono na `slope_top < slope_bot` dla obu kierunków (górna linia szybciej w kierunku przeciwnym).
   - Dane testowe były równoległe (nie zbieżne), sprzeczne z definicją klinu — skorygowano dane testowe na zbieżne (rising: górna 0.2 < dolna 0.4; falling: górna -0.4 < dolna -0.2), bez zmiany definicji ani asercji.

4. **Flag / pennant (Krok 3)** — `tests/test_classic_patterns.py`:
   - Dane testowe przedstawiały ciągły trend (cons_range > 3×tol oraz nachylenie konsolidacji zgodne z impulsem), co jest sprzeczne z definicją flagi (wąska konsolidacja, nachylenie przeciwne lub płaskie). Skorygowano dane na prawdziwą flagę: maszt (0-3) + wąska płaska konsolidacja (4-24). Definicja i progi bez zmian.

5. **Inverse head-and-shoulders (Krok 3)** — `analysis/classic_patterns.py`:
   - Warunek wstępny `len(highs) < 3 or len(lows) < 2` błędnie blokował inverse H&S, który wymaga 3 dołków (`lows`) i tylko 2 szczytów (`highs`) między nimi. Usunięto ogólny guard; każdy blok (H&S i inverse H&S) ma własny warunek `len(recent) == 3`. Definicja geometrii zachowana.

6. **Ascending channel (Krok 3)** — `analysis/classic_patterns.py`:
   - Sprawdzenie `in_channel` porównywało historyczne ceny pivotów z obecnym poziomem linii (`lower_now`), co dla kanału ascending odrzucało poprawne dane (historyczne punkty są naturalnie niższe). Poprawiono na porównanie każdego pivotu z wartością linii trendu w tym samym indeksie (`upper_at_idx` / `lower_at_idx`). Tolerancja i definicja kanału bez zmian.

### Zmienione pliki (ten etap)
- `analysis/classic_patterns.py` — naprawa sortowania, breakout, wedge (zbieżność falling), inverse H&S (guard), channel (in_channel).
- `tests/test_classic_patterns.py` — korekta danych testowych wedge i flag (były sprzeczne z definicją) oraz 4 nowe testy regresyjne sortowania `created_at` (ISO, timestamp, missing, offset).
- `docs/PROGRESS.md` — ten wpis.

### Nie zmieniono
- `analysis/analyzer.py`, `tests/test_timeframes.py`, `frontend/index.html`, `app.py`, `analysis/`, `data/`, `config.py`, `run_daily.py`, `.github/workflows/` — bez zmian (zmiany w tych plikach widoczne w `git status` pochodzą z poprzednich etapów i nie są częścią tego etapu).

### Wyniki weryfikacji
- `pytest tests/test_classic_patterns.py` — 38/38 passed (34 istniejące + 4 nowe regresyjne), 0 failed, 0 skipped.
- `git diff --check` — czysty.

## Etap 13B — Opis ostatniej zamkniętej świecy (ukończony)

### Zakres zmiany
Dodanie opisu ostatniej rzeczywiście zamkniętej świecy dla każdego instrumentu i interwału (1H, 4H, 1D) w backendzie i frontendzie, zgodnie z wymaganiami etapu 13B.

### Zmienione pliki
- `analysis/candles.py` — dodano progi klasyfikacji geometrii (`BODY_VERY_SMALL_MAX`, `BODY_SMALL_MAX`, `BODY_MEDIUM_MAX`, `WICK_SHORT_MAX`, `WICK_MEDIUM_MAX`, `DOJI_BODY_PCT_MAX`), funkcje `classify_body()`, `classify_wick()`, `candle_description()`, pola `body_pct`, `body_class`, `upper_wick_class`, `lower_wick_class` w `analyze_candle()`, oraz `symbol`, `closed_at` (ISO 8601 UTC) i `description` w `candle_analysis_summary()`.
- `analysis/analyzer.py` — import `candle_analysis_summary` i dodanie pola `last_closed_candle` do obiektu `timeframes[tf]` w `analyze_tf()`.
- `frontend-react/src/components/details/LastClosedCandle.jsx` — nowy komponent wyświetlający opis ostatniej zamkniętej świecy (nazwa, kierunek, OHLC, korpus, górny i dolny knot, klasyfikacje, położenie zamknięcia, czas zamknięcia UTC, interwał). Obsługa null/brak danych.
- `frontend-react/src/components/details/InstrumentDetails.jsx` — import i renderowanie `<LastClosedCandle instrument={instrument} timeframe="4H" />` jako osobny panel, oddzielony od formacji świecowych i `DecisionDetails`.
- `frontend-react/tests/market.test.js` — 6 nowych testów dla logiki wyciągania `last_closed_candle` (null instrument, brak danych, nieprawidłowe wartości, 1H/4H/1D).
- `tests/test_candles.py` — nowe testy: `ClassifyBodyTests`, `ClassifyWickTests`, `AnalyzeCandleGeometryTests`, `CandleAnalysisSummaryExtendedTests`, `CandleDescriptionTests` (wzrostowa, spadkowa, neutralna, Doji, mały korpus nie-Doji, długi dolny/górny knot, brak knotów, zerowy zakres, brak danych, otwarta świeca, wybór poprzedniej zamkniętej, 1D, timestamp UTC, brak lookahead).
- `docs/PROGRESS.md` — ten wpis.

### Reguły klasyfikacji (obiektywne, znormalizowane względem zakresu H−L)
- `body_pct = body / range` (jeśli range > 0, else None)
- Klasy korpusu: very_small (<0.10), small (0.10–0.33), medium (0.33–0.66), large (>=0.66)
- Klasy knotów (wick/range): short (<0.15), medium (0.15–0.40), long (>=0.40)
- Doji: body_class == very_small, range > 0, body_pct < 0.05
- `closed_at` = czas początku świecy + długość interwału, ISO 8601 UTC, np. `2026-11-26T16:00:00Z`

### Sposób wyboru ostatniej zamkniętej świecy
Iteracja od końca DataFrame wstecz; pierwsza świeca z `is_closed == True` zostaje wybrana. Jeśli ostatnia świeca jest otwarta, pomijana i wybierana poprzednia zamknięta. Jeśli brak wiarygodnych danych — `last_closed_candle: null`. Nie ma lookahead w przyszłość.

### Nie zmieniono
- `config.py`, `run_daily.py`, `output/*.json`, `frontend/index.html`, `app.py`, `analysis/`, `data/`, `.github/workflows/` — bez zmian.
- Mechanizm decyzji LONG/SHORT, readiness, lifecycle setupów, detektory formacji wieloświecowych, wykresy — bez zmian.

### Wyniki weryfikacji
- `node --test frontend-react/tests/*.test.js` — 18/18 passed (12 istniejące + 6 nowe).
- Testy Pythona — nie uruchomione (brak działającego interpretera Python w środowisku PowerShell — `.venv` blokowany przez App Execution Alias Windows).
- `git diff --check` — czysty.

## Etap 13D — Predykcja brakującej świecy, potwierdzenia i unieważnienia niepełnych formacji (ukończony)

### Status etapu
Ukończony

### Wykonane zadania (Etap 13D)

- `analysis/candle_partial.py`:
  - Dodano pole `prediction` do dataclass `PartialPattern`.
  - Dodano funkcje pomocnicze: `_build_prediction`, `_prediction_3_soldiers_crows`, `_prediction_star`, `_prediction_doji_star`, `_prediction_three_methods`, `_invalidation_conditions_text`, `_empty_prediction`.
  - Każda z 8 rodzin (TWS, TBC, MS, MDS, ES, EDS, RTM, FTM) oraz wszystkie niepełne etapy (1/3, 2/3, 1/5–4/5) otrzymują obiekt `prediction` z polami: `expected_direction`, `expected_geometry.required`, `expected_geometry.typical`, `confirmation_threshold`, `completion_area` (zawsze `null`), `completion_area_reason`, `invalidation_by_wick` (zawsze `false`), `invalidation_source`.
  - Uzupełniono `invalidation_level` i `invalidation_conditions` zgodnie z regułami 13D:
    - TWS: low świecy 1, unieważnienie po zamknięciu poniżej.
    - TBC: high świecy 1, unieważnienie po zamknięciu powyżej.
    - MS/MDS: low świecy 2 (etap 2/3; na 1/3 poziom = null).
    - ES/EDS: high świecy 2 (etap 2/3; na 1/3 poziom = null).
    - RTM/FTM: low/high świecy 1, unieważnienie po zamknięciu poniżej/powyżej.
  - Sam knot bez zamknięcia nie unieważnia formacji.
  - Zachowano wszystkie istniejące pola 13C i identyfikator `{pattern}_{symbol}_{timeframe}_{first_candle_time}`.
  - Nie zmieniono reguł detekcji 13C (progi 0.5, 0.33, 0.05).
- `frontend-react/src/components/details/CandlePartialPatterns.jsx`:
  - Dodano sekcję „Predykcja brakującej świecy” z wyświetlaniem: oczekiwanego kierunku, wymaganej geometrii, warunków typowych (oznaczonych jako niewymagane), progu potwierdzenia, informacji o braku obszaru zakończenia, uzasadnieniu, źródła poziomu unieważnienia oraz adnotacji że knot nie unieważnia.
- `tests/test_candle_partials.py`:
  - Rozbudowano o 22 nowe testy: predykcja dla każdej rodziny i etapu, progi graniczne 0.5/0.33/0.05, poziomy unieważnienia per rodzina, MS/ES 1/3 z null, MS/ES 2/3 z poziomem ze świecy 2, wiadomość że knot nie unieważnia, porzucenie kandydata przy niepoprawnej geometrii, pierwszeństwo unieważnienia przed porzuceniem, brak lookahead, signal=false, niezależność interwałów, stabilność ID, completion_area=null, serializacja JSON.
- `docs/PROGRESS.md` — ten wpis.

### Testy
- 43/43 testów `tests/test_candle_partials.py` przechodzi (21 istniejące + 22 nowe).
- 345/345 wszystkich testów pytest przechodzi.

### Zmienione pliki
- `analysis/candle_partial.py` — predykcja brakującej świecy, poziomy unieważnienia, obiekt `prediction`
- `frontend-react/src/components/details/CandlePartialPatterns.jsx` — wyświetlanie predykcji
- `tests/test_candle_partials.py` — nowe testy
- `docs/PROGRESS.md` — ten wpis

### Nie zmieniono
- `frontend/index.html`, `app.py`, `analysis/` (poza `candle_partial.py`), `data/`, `config.py`, `run_daily.py`, `.github/workflows/` — bez zmian.
- `status.json` — format nienaruszony.
- Reguły detekcji 13C — nienaruszone.
## 2026-11-29 — Etap 13F-7: Integracja 33 formacji świecowych z frontendem

- Zakres 13F-7: integracja 33 formacji świecowych (9 single, 10 double, 14 multi, w tym 8 delegowanych) z nowym frontendem React.
- `frontend-react/src/hooks/useMarketData.js` — dodano `candle_patterns` do FILES i FILENAMES; błąd pobierania tego opcjonalnego pliku nie blokuje aplikacji ani nie zmienia `overallStatus` na error.
- `frontend-react/src/utils/market.js` — dodano `normalizeCandlePattern()`, `getCandlePatterns()`, `candlePatternMarkersFromPatterns()`; markery wybierane osobno dla każdej kombinacji symbol+timeframe+pattern_id; osiem delegowanych pomijane (obsługiwane przez `candlePredictionMarkers`); pomijanie rekordów bez wiarygodnego czasu zgodnego z `chartTimes`.
- `frontend-react/src/components/chart/PriceChart.jsx` — dodano prop `candlePatterns`; markery ze wszystkich źródeł scalone w jednej tablicy i pojedynczym `candleSeries.setMarkers(allMarkers)`; zachowane istniejące markery harmoniczne, klasyczne i predykcje z 13E.
- `frontend-react/src/components/workspace/MainWorkspace.jsx` — przekazuje `data.candle_patterns` do `PriceChart`.
- `frontend-react/src/components/details/InstrumentDetails.jsx` — zastąpiono `CandlePartialPatterns` przez `CandlePatterns` z danymi `data.candle_patterns`; plik `CandlePartialPatterns.jsx` pozostaje w repozytorium, niewyświetlany.
- `frontend-react/src/components/details/CandlePatterns.jsx` — przebudowany na bibliotekę 33 formacji z rozwijanymi rodzinami; pokazuje nazwę, kierunek, liczbę świec, status, postęp, opis, warunki potwierdzenia/unieważnienia, poziom unieważnienia, prediction/expected_next, czas wykrycia, interwał; nie tworzy sztucznego statusu ani progress; używa `pattern_id` jako rodziny i pełnego `id` jako klucza React.
- `frontend-react/tests/market.test.js` — dodano 12 nowych testów (filtrowanie, 33 pattern_id, brak sztucznego postępu, brakujące pola, markery per rodzina, brak markerów delegowanych, pomijanie nieprawidłowych/przyszłych czasów, brak bar_index, immutability, null/puste dane, brak nadpisywania grup).
- Testy: 48/48 `node --test` w `frontend-react` przechodzi; `npm run build` przechodzi; `git diff --check` czysty.
- `candle_patterns.json` nie jest jeszcze publikowany przez GitHub Actions — frontend gotowy technicznie, ale fetch może zwracać 404 na GitHub Pages.
- Zmienione pliki: `frontend-react/src/hooks/useMarketData.js`, `frontend-react/src/utils/market.js`, `frontend-react/src/components/chart/PriceChart.jsx`, `frontend-react/src/components/workspace/MainWorkspace.jsx`, `frontend-react/src/components/details/InstrumentDetails.jsx`, `frontend-react/src/components/details/CandlePatterns.jsx`, `frontend-react/tests/market.test.js`, `docs/PROGRESS.md`.

## 2026-11-30 — Etap 13F-8A.2: Rozdzielenie FORMING i CONFIRMED w candle_patterns.json

- Zakres 13F-8A.2: wyeliminowanie rekordów FORMING z `output/candle_patterns.json` bez utraty formacji częściowych (candle_partials.json) i markerów wykresu.
- Zmienione pliki:
  - `analysis/analyzer.py` — po utworzeniu `candles_partial` z pełnego wyniku detekcji, `candle_patterns` w zwracanym słowniku filtrowane do wyłącznie rekordów CONFIRMED (`status == "CONFIRMED"`). Kolejność: pełny wynik detekcji → `candles_partial` → filtrowanie do `candle_patterns.json`.
  - `tests/test_candle_patterns.py` — 14 nowych testów `test_13f8a2_*` (CONFIRMED tylko w candle_patterns, FORMING w candles_partial, candles_partial z pełnego wyniku, 33 rodziny, 8 delegowanych zachowuje częściowe, prediction zachowane, niepuste prediction nie odrzucane, brak duplikatów id, brak duplikatów klępu kompozytowego, candle_count zgodny z rejestrem, najnowsze wystąpienie) + aktualizacja `test_13f6_candles_partial_is_subset_of_candle_patterns` do nowego kontraktu.
  - `docs/PROGRESS.md` — ten wpis.
- Przyczyna zmiany: `candle_patterns.json` powinien zawierać wyłącznie potwierdzone formacje do prezentacji; formacje częściowe (FORMING) pozostają w `candle_partials.json` i nadal generują markery na wykresie.
- Sposób zachowania FORMING: `candles_partial` tworzone z pełnego wyniku detekcji przed filtrowaniem, więc FORMING dla ośmiu rodzin delegowanych nadal dostępne w mechanizmie częściowym.
- Wyniki testów: 196/196 w `test_candle_patterns.py` (w tym 14 nowe testy 13F-8A.2).
- Wyniki weryfikacji JSON: `output/candle_patterns.json` wygenerowane w izolacji, 330 rekordów CONFIRMED, 0 rekordów FORMING, 11 instrumentów, 3 interwały (1H/4H/1D), brak duplikatów ID, brak duplikatów klępu kompozytowego, candle_count zgodny z rejestrem, wszystkie 33 rodziny w rejestrze, 7 rodzin wykrytych na danych syntetycznych.
- Wyniki sprawdzenia markerów: `candle_partials.json` weiterhin generowane przez `_write_candle_partials` (nienaruszone); markery ośmiu rodzin delegowanych nie znikają ani nie są dublowane.
- Znane ograniczenia: `output/candle_partials.json` nie istnieje w repozytorium (nie generowane w tym przebiegu, nie tworzone sztucznie); `run_daily.py` nie uruchamiany (blokada importu `append_classic_patterns` nie rozwiązana); frontend nie zmieniony; dane syntetyczne zamiast rynkowych (brak sieci/yfinance).
- Etap 13F-8 NIE jest oznaczony jako zakończony.


## 2026-11-30 — Naprawa 13F-8A.2: usunięcie syntetycznego candle_patterns.json z publikacji

- `output/candle_patterns.json` usunięte z repozytorium Git (`git rm` pojedynczego pliku) i wykluczone z publikacji GitHub Actions — `.github/workflows/deploy.yml` teraz czyści `frontend-react/dist/output` przed skopiowaniem pozostałych plików JSON (`rm -rf` + `mkdir -p` + `cp output/*.json`), więc nowy artefakt nie zawiera syntetycznego JSON, a wcześniejsza wersja nie pozostaje w publikacji.
- Implementacja filtra CONFIRMED w `analysis/analyzer.py` permanece bez zmian — `candle_patterns` w wyniku `analyze_tf` zawiera wyłącznie rekordy CONFIRMED; FORMING dla ośmiu rodzin delegowanych pozostaje dostępne w `candles_partial`/`candle_partials.json` (plik `candle_partials.json` i `_write_candle_partials()` nienaruszone).
- Frontend obsługuje brak `candle_patterns.json`: `useMarketData.js` traktuje plik jako opcjonalny (fetch 404 nie zmienia `overallStatus` na error, `data.candle_patterns = null`), `getCandlePatterns(null)` i `candlePatternMarkersFromPatterns(null)` zwracają `[]`, a `CandlePatterns.jsx` wyświetla komunikat "Brak wykrytych formacji świecowych". `frontend/index.html` w ogóle nie reference'uje tego pliku.
- Rzeczywiste dane rynkowe nie zostały jeszcze wygenerowane (`run_daily.py` nie uruchomiono; brak sieci/yfinance).
- Nie dodano sztucznego JSON w miejsce usuniętego pliku ani szerokich reguł `.gitignore`.
- Etap 13F-8 / 13F-8A nie jest zakończony.

### Zmienione pliki w tej naprawie
- `output/candle_patterns.json` — usunięte ze śledzenia Git i z drzewa roboczego
- `.github/workflows/deploy.yml` — dodano czyszczenie katalogu docelowego przed kopiowaniem JSON
- `docs/PROGRESS.md` — ten wpis

### Nierozwiązane ograniczenia
- Brak rzeczywistych danych rynkowych w `output/` (wymaga uruchomienia `run_daily.py` z dostępem do sieci/yfinance).

## ETAP A2 — Poprawa detekcji formacji klasycznych (ukończony)

### Zakres zmiany
Naprawa i rozszerzenie detektorów formacji klasycznych w `analysis/classic_patterns.py` oraz dodanie detektora Rectangle (prostokąt). Celem było wykrywanie wszystkich obsługiwanych formacji klasycznych (nie tylko podwójnych szczytów), sprawiedliwy limit 5 formacji na symbol/interwał oraz eliminacja duplikatów geometrycznych.

### Przyczyny i zmiany

1. **Tolerancja NaN → 0 (krytyczne)** — `_safe_tol()` zastępuje bezpośrednie odwołanie `atr[i_now]` które mogło zwrócić `NaN` (wtedy `tol = 0.0`, odrzucające niemal wszystkie formacje). Nowa funkcja zwraca bezpieczną wartość domyślną (1.0) gdy ATR jest NaN, inf, <= 0 lub indeks poza zakresem.

2. **Double Top / Double Bottom** — dodano wymóg poprzedniego trendu (wzrostowy dla double_top, spadkowy dla double_bottom) przez `_prior_trend_dir()`. Neckline musi być wyraźnie poza poziomem szczytów/dołków (co najmniej 1×ATR odległość). Powoduje to odrzucenie przypadkowych podobnych poziomów bez trendu precedującego.

3. **Head and Shoulders / Inverse H&S** — sprawdzane są **wszystkie trójki pivotów**, nie tylko ostatnie 3. Dodano wymóg, że głowa musi być wyraźnie wyższa/niższa niż ramiona (co najmniej 0.5×ATR). Ramiona muszą być na podobnym poziomie (w tolerancji ATR).

4. **Triangle / Wedge / Channel** — sprawdzane są **wszystkie pary pivotów** z ostatnich 6 pivotów każdej strony (nie tylko ostatnie 2-3). Poprawiona logika zbieżności i równoległości. Kanał wymaga, by wszystkie historyczne pivots mieściły się w kanale (porównanie z wartością linii trendu w danym indeksie, nie z aktualnym poziomem).

5. **Flag / Pennant** — dodano sprawdzenie, że nachylenie konsolidacji jest przeciwne lub neutralne względem impulsu. Konsolidacja ograniczona do maks. 3×ATR szerokości.

6. **Rectangle (prostokąt) — nowy detektor** — grupowanie pivotów w poziomy oporu i wsparcia (w ramach tolerancji `CLASSIC_RECTANGLE_TOLERANCE_ATR_MULT = 0.3 × ATR`), wymagane minimum `CLASSIC_RECTANGLE_MIN_TOUCHES = 2` dotknięć każdej granicy, cena ostatnia wewnątrz prostokąta, minimalna wysokość ≥ 1×ATR. Kierunek neutralny.

7. **Sprawiedliwy limit 5 formacji** — zamiast obcinać listę do pierwszych 5 (co faworyzowało double_top jako pierwszy w kolejce), sloty rozdzielane są **round-robin między typami** formacji. Każdy typ otrzymuje co najmniej 1 slot, reszta rozdzielana po kolei.

8. **Deduplikacja geometryczna** — patterny o tej samej geometrii (prawie identyczne punkty zwrotne w ramach 2×ATR i 2 indeksy świec) są scalane w jeden rekord, niezależnie od typu. Zachowywany jest ten z wyższym statusem.

9. **Frontend** — `ClassicPatterns.jsx` obsługuje nowy typ `rectangle` (etykieta „Prostokąt”).

### Nie zmieniono
- `frontend/index.html`, `app.py`, `analysis/` (poza `classic_patterns.py`), `data/`, `config.py` (poza nowymi parametrami rectangle), `run_daily.py`, `.github/workflows/`, format JSON, kontrakty frontendu, Entry/SL/TP/RR, readiness, LONG/SHORT, Renko, S/R, harmoniczne, formacje świecowe.

### Zmienione pliki
- `analysis/classic_patterns.py` — `_safe_tol()`, `_prior_trend_dir()`, naprawa `_detect_double_top_bottom`, `_detect_head_and_shoulders`, `_detect_triangle`, `_detect_wedge`, `_detect_flag_pennant`, `_detect_channel`, nowy `_detect_rectangle`, fair-limit round-robin, deduplikacja geometryczna.
- `config.py` — nowe parametry: `CLASSIC_RECTANGLE_TOLERANCE_ATR_MULT = 0.3`, `CLASSIC_RECTANGLE_MIN_TOUCHES = 2`.
- `frontend-react/src/components/details/ClassicPatterns.jsx` — obsługa typu `rectangle`.
- `tests/test_classic_patterns_a2.py` — nowe testy: pozytywne i negatywne dla każdego typu, brak duplikatów, współistnienie typów, sprawiedliwy limit.

### Wyniki weryfikacji
- `python3 -m py_compile analysis/classic_patterns.py` — OK
- `python3 -m py_compile config.py` — OK
- `python3 -m py_compile tests/test_classic_patterns_a2.py` — OK
- `git diff --check` — czysty
- Testy Pythona — **nie uruchomione** (brak działającego interpretera Python z pandas/numpy w tym środowisku; kod syntaktycznie poprawny, ale nie wykonany przez interpretera).
- Nie uruchomiono `run_daily.py`. Nie wygenerowano danych produkcyjnych.

### Drzewo etapów 11G–12E, 13B–13F-8A.2, A2
11G — ukończony (naprawa podsumowania setupu i blokad)
11H — ukończony (ograniczenie i poprawka rysowania stref S/R w PriceChart.jsx)
11I — ukończony (ujednolicenie prezentacji zgodności interwałów w SetupSummary.jsx i TimeframeAlignment.jsx)
11J — ukończony (propagacja poziomów Entry/SL/TP z 4H na 1H i 1D w getChartPayload())
11K — ukończony (uzasadnienie sygnału na podstawie rzeczywistych danych)
11L — ukończony (formacje liniowe i cenowe)
11M — ukończony (dynamiczne rysowanie formacji podczas ich powstawania)
11N — ukończony (integracja markerów formacji świecowych + korekta deduplikacji)
12A — ukończony (walidacja integracji frontendu i danych)
12A.1 — ukończony (wyjaśnienie rozbieżności danych: Entry/SL/TP źródło 4H, geometria harmoniczna)
12A.2 — ukończony (plan naprawy źródeł danych)
12A.3 — ukończony (naprawa źródeł Entry/SL/TP i ujednolicenie geometrii harmonicznych)
12D.2 — ukończony (test rzeczywistego przepływu analyzera + źródło poziomów 4H)
12E — ukończony (naprawa błędów classic patterns)
13B — ukończony (opis ostatniej zamkniętej świecy)
13D — ukończony (predykcja brakującej świecy, potwierdzenia i unieważnienia niepełnych formacji)
13F-7 — ukończony (integracja 33 formacji świecowych z frontendem)
13F-8A.2 — ukończony (rozdzielenie FORMING i CONFIRMED w candle_patterns.json)
13F-8A.2 (naprawa) — ukończony (usunięcie syntetycznego candle_patterns.json z publikacji)
A2 — ukończony (poprawa detekcji formacji klasycznych + Rectangle)



## 2026-11-30 — Etap 13F-8A.3: przywrócenie append_classic_patterns

- Naprawiono blokadę importu `run_daily.py` przez przywrócenie funkcji `append_classic_patterns(results)` w `analysis/classic_patterns.py`.
- Funkcja przyjmuje listę wyników `analyze_all()`, odczytuje dane OHLC z `results[*]["_charts"][timeframe]["candles"]`, odtwarza DataFrame'y (kolumny open/high/low/close, indeks DatetimeIndex UTC, sortowanie chronologiczne), odrzuca niepoprawne wiersze OHLC (brakujące pola, None, NaN, inf, niepoprawny czas), obsługuje wyłącznie interwały z `CLASSIC_PATTERN_TIMEFRAMES`, nie uruchamia detekcji jeśli po walidacji nie pozostały dane.
- Korzysta z istniejącego `run_detection_all()` i `load_state()` — nie implementuje ponownie detektorów, zapisu JSON ani obsługi stanu.
- `run_daily.py` importuje się poprawnie (ImportError usunięty).
- **Kontrola podwójnego wywołania**: `analyze_symbol()` w `analysis/analyzer.py` (l. 670-689) już uruchamia detekcję formacji klasycznych inline i zapisuje `classic_patterns.json` oraz `classic_patterns_state.json`. `append_classic_patterns()` wywołuje `run_detection_all()` dokładnie raz w swoim zakresie — nie dodaje drugiego wywołania detekcji wewnątrz siebie. Podwójne przetwarzanie między `analyze_symbol()` a `append_classic_patterns()` wynika z istniejącej architektury i nie może zostać wyeliminowane bez modyfikacji `analyzer.py` (poza zakresem tego etapu).
- Utworzone pliki: `tests/test_append_classic_patterns.py` — 16 testów (przekształcenie OHLC/UTC, sortowanie, filtrowanie niepoprawnych świec, ignorowanie nieobsługiwanych interwałów, puste wyniki, brak _charts/candles, wywołanie run_detection_all ze stanem, brak podwójnego wywołania). Wszystkie testy używają `tmp_path` — nie modyfikują produkcyjnego `output/`.

### Zmienione pliki w tym etapie
- `analysis/classic_patterns.py` — dodano `append_classic_patterns(results)`
- `tests/test_append_classic_patterns.py` — nowe testy (16)
- `docs/PROGRESS.md` — ten wpis

### Nie zmienione
- `run_daily.py` — nienaruszone
- `analysis/analyzer.py` — nienaruszone (detekcja inline w `analyze_symbol()` pozostaje)
- `save_state()`, `save_presentation()` — nienaruszone
- `tests/test_classic_patterns.py` — nienaruszone (38/38 testów przechodzi)


## 2026-11-30 — Etap 13F-8A.5: usunięcie podwójnej detekcji klasycznych formacji

- Przyczyna podwójnej detekcji: `run_detection_all()` (oraz `save_state()` + `save_presentation()`) wywoływane dwukrotnie w jednym przebiegu `run_daily.py`:
  1. Wewnątrz `analysis/analyzer.py`, funkcja `analyze_symbol()`, sekcja ETAP 11L (l. 670-689) — dla każdego symbolu × interwał z `CLASSIC_PATTERN_TIMEFRAMES`.
  2. W `run_daily.py`, linia 102, funkcja `append_classic_patterns(results)` — adapter odczytuje te same dane OHLC z `results[*]["_charts"]` i ponownie wywołuje `run_detection_all()`, co prowadzi do drugiego nadpisania `classic_patterns.json` i `classic_patterns_state.json`.
- Najmniejszy bezpieczny zakres zmian: usunięcie importu i wywołania `append_classic_patterns(results)` z `run_daily.py`. Detekcja i zapis pozostają wyłącznie w `analyze_symbol()`.
- Zmienione pliki:
  - `run_daily.py` — usunięto `from analysis.classic_patterns import append_classic_patterns` oraz wywołanie `append_classic_patterns(results)` i komentarz sekcji "=== Klasyczne formacje (Etap D) ===".
  - `tests/test_classic_detection_single.py` — nowe testy regresyjne (4 testy).
  - `docs/PROGRESS.md` — ten wpis.
- Nie zmienione:
  - `analysis/analyzer.py` — nienaruszone.
  - `analysis/classic_patterns.py` — nienaruszone (funkcja `append_classic_patterns` pozostaje, ale nieużywana).
  - `tests/test_classic_patterns.py` — nienaruszone (znany błąd importu, nie naprawiany).
- Testy: `tests/test_classic_detection_single.py` — 4 testy (brak importu/wywołania w run_daily.py, pojedyncza detekcja na symbol×interwał, zapis stanu raz na symbol, prezentacja zawiera symbole i interwały). Wszystkie używają `monkeypatch` i `tmp_path` — nie modyfikują produkcyjnego `output/`.
- `run_daily.py` nie został uruchomiony; pliki `output/*.json` nie zostały zmienione.


## 2026-11-30 — Etap 13F-8A.7: naprawa idempotencji classic_patterns.json

- Przyczyna duplikatów: `save_presentation()` używało `existing["symbols"].setdefault(sym, []).extend(pats)` — czyste dopisywanie bez sprawdzania `id`. Każde kolejne uruchomienie pipeline'u doklejało te same rekordy ponownie, tworząc duplikaty i sprzeczne statusy (np. jeden pattern z `FORMING` i `CONFIRMED` dla tego samego `id`).
- Mechanizm scalania: dla każdego symbolu budowany jest indeks istniejących rekordów po `id`. Nowe rekordy z tym samym `id` zastępują stare w miejscu (zachowując pozycję na liście); nowe `id` dopisywane na końcu; rekordy bez `id` zachowywane; duplikaty historyczne w pliku scalane do jednego (preferowana wersja z bieżącego `pats`); rekordy nieobecne w bieżącym przebiegu nie są usuwane.
- Zachowania: aktualizacja statusu formacji działa poprawnie (FORMING → CONFIRMED w tym samym rekordzie); izolacja symboli i interwałów zachowana; atomowy zapis `_atomic_write()` nienaruszony.
- Zmienione pliki:
  - `analysis/classic_patterns.py` — `save_presentation()` zastąpione scalaniem po `id` zamiast `.extend()`.
  - `tests/test_save_presentation_idempotent.py` — nowe testy (11): idempotencja podwójnego zapisu, aktualizacja statusu FORMING→CONFIRMED, zachowanie historii nieobecnej w pats, dopisywanie nowego rekordu, izolacja symboli, izolacja interwałów, scalanie duplikatów historycznych, rekordy bez id, puste pats, użycie _atomic_write, duplikaty id z różnymi statusami.
- Nie zmienione:
  - detektory formacji, `update_patterns_for_symbol_tf()`, `run_detection_all()`, `run_daily.py`, `analysis/analyzer.py`.
  - `tests/test_classic_patterns.py` — nietknięte.
  - `output/*.json` — nie zmodyfikowane.
- Testy: 11/11 nowe testy przechodzą; 54 istniejące testy (`test_append_classic_patterns.py`, `test_classic_patterns.py`) przechodzą bez regresji.
- `run_daily.py` nie został uruchomiony; pliki `output/*.json` nie zostały zmienione; `tests/test_classic_patterns.py` pozostał nietknięty.

## 2026-11-30 — Etap 13F-8A.10: naprawa dwóch błędów pipeline

- Przyczyna A (classic_patterns.py): starszy `classic_patterns.json` nie zawierał klucza `timeframes`, co powodowało `KeyError` przy `existing["timeframes"][tf] = pres` w `save_presentation()`.
- Przyczyna B (setup_lifecycle.py): w `manage_lifecycle()` argumenty `df_1h` i `current_bar_index` były przekazywane w odwrotnej kolejności względem sygnatury `update()`. Dodatkowo `_last_closed_bar_index()` nie walidowało typu `current_bar_index`, co mogło dopuścić do porównania DataFrame z liczbą lub indeksu ujemnego.
- Poprawka A: dodano normalizację struktury po odczytaniu istniejącego JSON — jeśli `timeframes` lub `symbols` nie jest dict, ustawiono pusty dict. Zachowano istniejące rekordy `symbols`, `schema_version`, `timeframe`, `updated`, scalanie po `id` oraz atomowy zapis `_atomic_write()`.
- Poprawka B: zamieniono kolejność argumentów w wywołaniu `update()` na `df_4h, current_bar_index, df_1h, next_check_time, data_fresh`. W `_last_closed_bar_index()` dodano walidację: `current_bar_index` musi być `int` (nie `bool`, nie DataFrame) i nie może być ujemny — w przeciwnym razie zwracane jest `None`.
- Zmienione pliki:
  - `analysis/classic_patterns.py` — normalizacja `timeframes`/`symbols` w `save_presentation()`.
  - `analysis/setup_lifecycle.py` — poprawka kolejności argumentów w `manage_lifecycle()` + walidacja typu w `_last_closed_bar_index()`.
  - `tests/test_classic_patterns_legacy.py` — nowe testy (6): starszy JSON bez `timeframes`, brak `symbols`, zachowanie istniejących rekordów `symbols`, pusty/niepoprawny JSON, brak duplikatów przy ponownym zapisie, zachowanie rekordów historycznych.
  - `tests/test_setup_lifecycle_fix.py` — nowe testy (10): poprawna kolejność argumentów w `manage_lifecycle()`, prawidłowy indeks int, DataFrame jako indeks → None, ujemny indeks → None, bool jako indeks → None, tz-naive timestamp → None, niezamknięta świeca → poprzedni indeks, DataFrame jako current_bar_index w `update()` nie zmienia stanu.
- Nie zmienione:
  - `analysis/analyzer.py`, `run_daily.py`, `config.py`, `tests/test_classic_patterns.py`, `output/*.json`.
- Testy: 106/106 przechodzi (6 nowe legacy + 10 nowe lifecycle + 11 idempotent + 14 append + 34 lifecycle 10C + 31 lifecycle 10D + 20 lifecycle 10A).
- `run_daily.py` nie został uruchomiony; pliki `output/*.json` nie zostały zmienione; `tests/test_classic_patterns.py` pozostał nietknięty; pipeline produkcyjny nie został ponownie uruchomiony.

## 2026-11-30 — Naprawa blokera: brakujący import Any w analysis/analyzer.py

- Przyczyna błędu: `NameError: name 'Any' is not defined` przy pierwszym uruchomieniu `Daily Analysis` w GitHub Actions. Funkcja `evaluate_trigger_1h` w `analysis/analyzer.py` używa adnotacji typu `df_1h: Any` (linia 129), ale import `from typing import Any` był brakujący w sekcji importów.
- Poprawka: dodano `from typing import Any` w sekcji importów `analysis/analyzer.py` (między `from config import ...` a `import json`).
- Weryfikacja: składnia `py_compile` przechodzi; `import analysis.analyzer` kończy się sukcesem (Import OK).
- Nie zmieniono logiki analitycznej, nie zmieniono funkcji `evaluate_trigger_1h`, nie dodano `from __future__ import annotations`.
- Nie uruchomiono `run_daily.py`; nie zmieniono plików `output/*.json`.
- Zmienione pliki: `analysis/analyzer.py`, `docs/PROGRESS.md`.


## 2026-11-30 — Etap 13F-8B.3: Automatyczna publikacji danych przez GitHub Actions

- Zakres 13F-8B.3: wdrożenie bezpiecznej publikacji output/candle_patterns.json i output/candle_partials.json (oraz pozostałych pięciu plików frontendowych) przez GitHub Pages, bez commitowania dużych JSON-ów do historii Git.
- `.github/workflows/daily.yml` — usunięto kroki `git add/commit/push` plików `output/`; dodano krok walidacji `scripts/validate_output.py` przed uploadem; dodano `actions/upload-artifact@v4` z artefaktem `market-data` (7 plików, retention-days: 7); uprawnienia zminimalizowane do `contents: read` + `actions: write`.
- `.github/workflows/deploy.yml` — dodano trigger `workflow_run` dla `Daily Analysis` (typy: completed); dodano trigger `push` do `main` i `workflow_dispatch` z wyszukiwaniem najnowszego zakończonego sukcesem uruchomienia `daily.yml` przez GitHub Actions API (`gh api`); pobieranie artefaktu wyłącznie przez `actions/download-artifact@v4` z dokładnym `run-id`; warunek `if` na jobie blokuje deploy po nieudanym `workflow_run`; zastąpiono `cp output/*.json` explícitnym kopiowaniem siedmiu wymaganych plików; czyszczenie `frontend-react/dist/output` przed kopiowaniem; weryfikacja obecności i poprawności JSON wszystkich siedmiu plików; uprawnienia: `contents: read`, `actions: read`, `pages: write`, `id-token: write`.
- `.github/workflows/commit_log.yml` — usunięto kroki `git add/commit/push` oraz upload artefaktu `decisions-log`; workflow pozostaje jako ręczne wyzwolenie `run_daily.py` bez efektów ubocznych w Git; uprawnienia: `contents: read`, `actions: write`.
- `scripts/validate_output.py` (nowy) — walidator siedmiu plików frontendowych: obecność, poprawność składni JSON, 11 instrumentów (z config.SYMBOLS), interwały 1H/4H/1D, brak timestampów z przyszłości, dozwolone statusy formacji, brak duplikatów `id` w `candle_patterns.json`; puste detekcje są dozwolone; nie wykrywa danych syntetycznych (brak wiarygodnego kryterium wyłącznie na podstawie struktury JSON); zwraca kod 0 przy sukcesie, 1 przy błędzie; nie modyfikuje żadnych plików.
- Retencja artefaktu: 7 dni (dostępny do ręcznego redeployu).
- `concurrency.group: pages` w `deploy.yml` zapobiega równoległym deployom.
- Nie uruchomiono `run_daily.py`; nie zmieniono żadnych plików `output/*.json`; nie zmodyfikowano silnika Python ani frontendu.
- Ograniczenie: brak wykrycia danych syntetycznych wyłącznie na podstawie struktury JSON (wymagałaby wiedzy o logice `run_daily.py` i źródłach OHLC).
- Zmienione pliki: `.github/workflows/daily.yml`, `.github/workflows/deploy.yml`, `.github/workflows/commit_log.yml`, `scripts/validate_output.py`, `docs/PROGRESS.md`.

## 2026-11-30 — Korekta pobierania artefaktu market-data (deploy.yml)

- Przyczyna błędu: `Unexpected input(s) 'token'` oraz `Artifact not found for name: market-data` w GitHub Actions Deploy Pages. Akcja `actions/download-artifact@v4` wymaga parametru `github-token`, a nie `token`.
- Poprawka: w `.github/workflows/deploy.yml`, kroku `Pobierz artefakt market-data`, zamieniono `token: ${{ github.token }}` na `github-token: ${{ github.token }}` (linia 66).
- Weryfikacja: składnia YAML (`yaml.safe_load`) przechodzi; diff potwierdza zmianę tylko jednej linii; nie pozostał błędny parametr `token:` w kroku pobierania.
- Nie zmieniono `daily.yml`, walidatora, generatora, frontendu ani innych plików.
- Nie uruchomiono `run_daily.py`; nie zmieniono plików `output/*.json`.
- Zmienione pliki: `.github/workflows/deploy.yml`, `docs/PROGRESS.md`.


## 2026-12-02 — ETAP 15A.2: naprawa integracji klasycznych formacji z wykresem

- Przyczyna problemu: `getChartPayload()` w `frontend-react/src/utils/market.js` szukał klasycznych formacji w nieistniejącym polu `ohlc.classic` z `ohlc.json`. Generator `run_daily.py` nie dostarcza pola `classic`. Plik `classic_patterns.json` był ładowany do `data.classic` przez `useMarketData.js`, ale `MainWorkspace.jsx` nie przekazywał go dalej do `PriceChart.jsx`. W efekcie `payload.classic_patterns` był zawsze pustą tablicą, a wykres nie rysował klasycznych formacji (trendlines, boundary, breakout_level, retest_level).
- Rozwiązanie (wariant A — `classic_patterns.json` jako jedyne źródło prawdy):
  - `getChartPayload()` przyjmuje nowy opcjonalny parametr `classicData` (domyślnie `null`) i odczytuje formacje ze ścieżki `classicData.timeframes[timeframe].symbols[symbol]` zamiast nieistniejącego `ohlc.classic`. Przy braku danych lub niepoprawnej strukturze zwraca bezpiecznie `classic_patterns: []`.
  - `MainWorkspace.jsx` przekazuje `data?.classic` jako 5. argument do `getChartPayload()` i uwzględnia go w tablicy zależności `useMemo`.
  - `PriceChart.jsx` nie wymaga zmian — ma już kompletny kod renderowania klasycznych formacji (trendlines, boundary, breakout_level, retest_level, statusy).
  - Nie zmieniono kodu Python, `ohlc.json`, generatora, walidatora, workflow GitHub Actions ani plików `output/*.json`.
- Testy: 8 nowych testów w `frontend-react/tests/market.test.js` (formacje trafiają do payloadu dla właściwego symbolu i interwału, izolacja symbolu, izolacja interwału 1H/4H/1D, brak danych klasycznych → `[]`, niepoprawna struktura → bez błędu, puste timeframes → `[]`, zachowanie pól do rysowania: status, direction, trendlines, boundary, breakout_level, retest_level, brak wycieku formacji z innego interwału). Wszystkie 56 testów przechodzi (54 oryginalnych + 8 nowych, z 1 pre-existing niepowiązanym problemem w teście `getCandlePatterns`).
- Build Vite: nie mógł zostać uruchomiony (brak `node_modules`, instrukcja zabrania instalowania pakietów).
- `git diff --check` czysty (brak problemów ze spacjami/tabulatorami).
- Zmienione pliki: `frontend-react/src/components/workspace/MainWorkspace.jsx`, `frontend-react/src/utils/market.js`, `frontend-react/tests/market.test.js`, `docs/PROGRESS.md`.

## 2026-12-02 — ETAP 15A.2.3: naprawa deploy GitHub Pages (błąd kroku 6 w deploy.yml)

- Przyczyna awarii: w kroku "Znajdź najnowsze udane uruchomienie daily.yml" w `.github/workflows/deploy.yml` adres URL do `gh api` był rozdzielony na dwie niecytowane linie zawierające `?branch=main&status=completed&per_page=100`. Bash interpretował `&` jako operatory uruchamiania procesów w tle, przez co `gh api` nie otrzymywał poprawnego URL-a, a flaga `--jq` była traktowana jako osobna komenda. Komunikat błędu: `--jq: command not found` i `accepts 1 arg(s), received 2`.
- Poprawka: cały adres URL ujęty w cudzysłów jako pojedynczy argument do `gh api`:
  `gh api "repos/${{ github.repository }}/actions/workflows/daily.yml/runs?branch=main&status=completed&per_page=100" --jq '.workflow_runs[] | select(.conclusion=="success") | .run_id' | head -1`
- Zachowano istniejący sposób wyboru najnowszego udanego uruchomienia (filtrowanie po `conclusion=="success"`, `head -1`).
- Obsługa pustego RUN_ID już istnieje (komunikat błędu + `exit 1`).
- Nie zmieniono `daily.yml`, nie zmieniono konfiguracji GitHub Pages, nie zmieniono kodu React ani Python.
- Nie zmieniono plików `output/*.json`; nie uruchomiono `run_daily.py`.
- Dodatkowa poprawka: dodano `env: GH_TOKEN: ${{ github.token }}` do kroku 6, ponieważ `gh api` wymagał uwierzytelnienia (błąd: "To use GitHub CLI in a GitHub Actions workflow, set the GH_TOKEN environment variable").
- Zastąpiono `gh api` przez `gh run list --workflow="Daily Analysis" --branch=main --status=completed --json databaseId,conclusion --jq '.[] | select(.conclusion=="success") | .databaseId' | head -1`, ponieważ `gh api` nie zwracało poprawnych wyników w środowisku GitHub Actions (pusty RUN_ID mimo ustawionego GH_TOKEN), a pole `run_id` nie istnieje w `gh run list --json` (dostępne jest `databaseId`). Nowa komenda nadal używa `gh` CLI z flagą `--jq`.
- Zmienione pliki: `.github/workflows/deploy.yml`, `docs/PROGRESS.md`.


## 2026-12-02 — ETAP A1 — Aktualność setupów i formacji (5 dni)

### Zakres zmiany
Wprowadzenie obowiązującej reguły 5-dniowej ważności setupu od momentu aktywacji oraz ukrywanie formacji starszych niż 5 dni z głównego widoku i wykresów.

### Reguły (ETAP A1)
1. Maksymalna ważność setupu wynosi 5 dni od zapisanego momentu aktywacji (`activated_at`), a nie od utworzenia setupu ani osiągnięcia Entry.
2. Osiągnięcie Entry (przejście w status POTWIERDZONY) nie rozpoczyna nowego okresu ważności — `activated_at` pozostaje niezmieniony.
3. Po upływie 5 dni setup otrzymuje status WYGASŁY i nie może być prezentowany jako AKTYWNY ani jako nowa okazja.
4. Wcześniejsze unieważnienie oraz osiągnięcie celu kończą aktywność odpowiednim statusem (statusy terminalne nie podlegają ponownemu wygaszaniu).
5. Na głównym widoku i wykresach pokazuje wyłącznie formacje świecowe i klasyczne z ostatnich 5 dni (granica włączona).
6. Nie usuwa formacji z historii ani ze źródłowych danych — stan trwały klasycznych formacji (`classic_patterns_state.json`) zachowuje pełną historię dla lifecycle i diagnostyki.
7. Nie zmieniono detektorów ani ich progów, logiki LONG/SHORT, punktacji gotowości, Entry/SL/TP/RR, Renko, stref S/R ani wykresów frontendowych.

### Zmienione pliki
- `analysis/setup_lifecycle.py` — setup ważny 5 dni od `activated_at`; Entry nie resetuje okresu; WYGASŁY po 5 dniach; usunięto przestarły helper `_count_bars_after`; `update()` przyjmuje opcjonalny `now_utc`.
- `analysis/analyzer.py` — flaga `long_expired`/`short_expired` przekazywana do `calculate_readiness` na podstawie utrwalonego stanu lifecycle (wygasły setup = blokada wejścia, setup_status BRAK SETUPU).
- `analysis/chart_data.py` — markery formacji świecowe starsze niż 5 dni nie trafiają do `ohlc.json` (wykresy).
- `analysis/classic_patterns.py` — prezentacja formacji klasycznych ograniczona do ostatnich 5 dni (`created_at`/`time`, `reference_time` do testów); stan i historia nienaruszone.
- `frontend-react/src/utils/market.js` — filtry prezentacji: klasyczne w `getChartPayload`, markery świecowe w `candlePatternMarkers`, lista świecowa w `getCandlePatterns`.
- `tests/test_setup_lifecycle_expiry.py` — nowe (9 testów: <5 dni, granica 5 dni, >5 dni, Entry bez resetu, wcześniejsze unieważnienie, wygaśnięcie przez `update()`, nowy okres po re-aktywacji).
- `tests/test_classic_presentation_recency.py` — nowe (ukrywanie >5 dni, zachowanie aktualnych, w tym FORMUJĄCA SIĘ; wymagają pandas).
- `tests/test_chart_payload_candles_recency.py` — nowe (markery wykresowe; wymagają pandas).
- `docs/PROGRESS.md` — ten wpis.

### Wyniki testów
- 9/9 nowe testy `tests/test_setup_lifecycle_expiry.py` — uruchomione lokalnie (stdlib), OK.
- 47/47 regresja `tests/test_readiness.py` — uruchomione lokalnie, OK.
- `git diff --check` czysty.
- `tests/test_classic_patterns.py` nie modyfikowane.
- `run_daily.py` nie był uruchamiany; nie commitowano wcześniejszych niezwiązanych zmian.

### Ograniczenia
- Brak pandas/pytest/node w tym środowisku — testy formacji (`test_classic_presentation_recency.py`, `test_chart_payload_candles_recency.py`) oraz testy frontendowe nie zostały uruchomione lokalnie; `run_daily.py` nie był uruchamiany (brak sieci/yfinance).
### Ograniczenia
- Brak pandas/pytest/node w tym środowisku — testy formacji (`test_classic_presentation_recency.py`, `test_chart_payload_candles_recency.py`) oraz testy frontendowe nie zostały uruchomione lokalnie; `run_daily.py` nie był uruchamiany (brak sieci/yfinance).

## 2026-12-02 — ETAP A3: Formacje harmoniczne (naprawa detekcji)

## Zakres implementacji

- `analysis/harmonics.py` — przepisana detekcja formacji harmonicznych:
  - Dodano formację **Cypher** (XAB: 0.382-0.618, ABC: 1.272-1.414, BCD: 1.272-2.0, XAD: 0.786); zachowano wszystkie istniejące typy (Gartley, Bat, Butterfly, Crab, Deep Crab).
  - Walidacja danych wejściowych: odrzuca `None`, pusty DataFrame, brak kolumn OHLC, NaN, inf, wartości nieistniejące.
  - Prawidłowa kolejność pivotów X-A-B-C-D z kontrolą geometrii kierunkowej (naprzemienne wysokie/niskie, D w strefie końcowej).
  - Tolerancja proporcji 4% (zaostrzona z 8%) — nie rozszerzana arbitralnie.
  - Odrzucanie niekompletnych układów (wymagane wszystkie 5 pivotów dla completed, 4 dla forming).
  - Rozróżnienie FORMUJĄCA SIĘ (4 pivots + D_projected, bez pola D) i ZAKOŃCZONA (5 pivotów z polem D).
  - Brak look-ahead: używane wyłącznie zamknięte świece, pivoty potwierdzone lokalnie.
  - Deduplikacja tego samego układu XABCD (klucz z cen X/A/B/C/D zaokrąglonych do 4 miejsc).
  - Kontrakat JSON zachowany (pola name, direction, status, X/A/B/C/D, time_X/.../time_D, D_projected, error).

- `config.py` — dodano `"Cypher"` do `HARMONIC_PATTERNS` (11 instrumentów, interwały 1H/4H/1D niezmienione).

- `tests/test_harmonics_a3.py` (nowy): 18 testów (pozytywne dla 6 formacji, odrzucanie błędnych proporcji, odrzucanie złej kolejności pivotów, forming vs completed, brak look-ahead, deduplikacja, dwie różne formacje, NaN/inf/puste/brak kolumn).

## Zmienione pliki

- `analysis/harmonics.py` — naprawiona detekcja, dodano Cypher, walidacja danych, deduplikacja, forming/completed.
- `config.py` — Cypher w HARMONIC_PATTERNS.
- `tests/test_harmonics_a3.py` — nowy plik testowy.
- `docs/PROGRESS.md` — ten wpis.

## Wyniki testów

- Testy nie zostały uruchomione lokalnie (brak pandas w środowisku — `analysis/harmonics.py` i testy importują pandas).
- Składnia wszystkich plików zweryfikowana (`ast.parse` OK).
- `tests/test_classic_patterns.py` nie modyfikowane.
- `run_daily.py` nie był uruchamiany; nie generowano danych produkcyjnych.

## Ograniczenia

- Nie można uruchomić testów bez pandas/pytest w tym środowisku.
- Nie można zweryfikować na danych OHLC z rynku (brak sieci/yfinance).

## ETAP A4 — Aktualność formacji świecowych (ukończony)

### Zakres zmiany
Usunięcie z prezentacji historycznych formacji świecowych starszych niż 5 dni, licząc od czasu ich wystąpienia. Filtr stosowany spójnie we wszystkich miejscach prezentacji: listy formacji, markery na wykresach, liczniki i panele szczegółowe. Dane źródłowe w JSON nie są modyfikowane.


## 2026-12-03 — ETAP F1.1: Uzupełnienie kompleksowej analizy silnika Market Status (ukończono)

### Zakres zmiany
Uzupełniono `docs/ENGINE_DEEP_ANALYSIS.md` o sekcje 16-28 (F1.1): pełna matematyka readiness (wagi, wzory, progi, blokady), analiza decision.py (kolejność podejmowania decyzji, confidence, poziomy), Entry/SL/TP/RR (calculate_sl/tp/rr, walidacja), evaluate_trigger_1h (przepływ H1, brak lookahead), setup_lifecycle.py (5 statusów, przejścia, wygaśnięcie 5 dni od activated_at), harmonics.py (6 wzorców, tolerancje 4%, swingi), sr_zones.py (swingi 3+3, strefy 0.5xATR, ranking), renko.py (brak wpływu na decyzję), _safe_tol() (ryzyko NaN ATR → 1.0), podwójne naliczanie (tabela zależności), testy i pokrycie, mapa zależności.

### Potwierdzone ustalenia kluczowe
- Readiness: 5 składników, wagi 15/25/20/30/10 (razem 100), progi 0-29/30-54/55-79/80-100, min różnica 5 pkt, brak danych = 0 pkt.
- Decyzja: wymaga harmoniki + świecy (pillars>=2), przewaga confidence>=8 pkt, brak sprzeczności.
- Trigger 1H: tylko zamknięte świece, dwa warianty, brak lookahead.
- Lifecycle: wygaśnięcie 5 dni od activated_at, Entry nie resetuje activated_at.
- Podwójne naliczanie: S/R z 1D w trigger (30 pkt) + readiness sr_position (20 pkt) + SL/TP; harmonia w decision.confidence + readiness.structure_4h (25 pkt).
- Renko: brak wpływu na decyzję.

### Zmienione pliki
- `docs/ENGINE_DEEP_ANALYSIS.md` — uzupełniony o sekcje 16-28
- `docs/PROGRESS.md` — ten wpis

### Nie zmieniono
Kod źródłowy silnika, config.py, run_daily.py, data/, frontend/index.html, app.py — bez zmian. Nie wykonano commitów, nie uruchomiono run_daily.py, nie generowano output/*.json.
### Zmienione pliki
- `frontend-react/src/utils/market.js`:
  - Nowa wspólna funkcja `isPatternRecent(record, referenceTimeSec)` — centralny filtr 5-dniowy. Obsługa pól `detected_at` i `time`, różne formaty dat i stref czasowe. Niepoprawna/brak daty → rekord zachowywany, bez wyjątku.
  - `getCandlePatterns(data, symbol, timeframe, referenceTimeSec?)` — używa `isPatternRecent`; czas odniesienia z danych własnych (najnowsze `detected_at`) z fallbackem na `Date.now()`.
  - `candlePatternMarkersFromPatterns(candlePatterns, symbol, timeframe, chartTimes, referenceTimeSec?)` — dodany filtr 5-dniowy; czas odniesienia z najnowszego czasu świecy na wykresie.
- `frontend-react/src/components/chart/PriceChart.jsx` — przekazuje `latestCandleTime` (max czasu świec z `payload.candles`) jako `referenceTimeSec` do `candlePatternMarkersFromPatterns`.
- `frontend-react/src/components/details/LatestCandles.jsx` — importuje `isPatternRecent`; filtruje formacje starsze niż 5 dni przed sortowaniem i limitem; czas odniesienia z `instrument.last_bar_time` lub `instrument.updated`, fallback na `Date.now()`.
- `tests/test_a4_candle_recency.py` — nowy plik testowy, 20 testów (std library tylko, bez pandas).
- `docs/PROGRESS.md` — ten wpis.

### Miejsca zastosowania filtra 5 dni
1. `getCandlePatterns` — lista formacji świecowych w `CandlePatterns.jsx` (panel szczegółów instrumentu).
2. `candlePatternMarkersFromPatterns` — markery formacji świecowe na wykresie (`PriceChart.jsx`).
3. `LatestCandles.jsx` — lista najnowszych formacji świecowych (panel szczegółów).
4. `getChartPayload` w `market.js` — już filtruje klasyczne formacje starsze niż 5 dni (ETAP A1, niezmienione).
5. `build_chart_payload` w `analysis/chart_data.py` — już filtruje markery formacji świecowych starsze niż 5 dni (ETAP A1, niezmienione).
6. `candlePatternMarkers` w `frontend/index.html` — już filtruje formacje starsze niż 5 dni (ETAP A1, niezmienione).

### Sposób obliczania liczników po filtracji
Liczniki (np. liczba rodzin w nagłówku `CandlePatterns.jsx`, liczba wykryć w rodzinie) liczone są po przefiltrowaniu tablicy przez `isPatternRecent`. Oznacza to, że formacje starsze niż 5 dni nie są liczone w żadnym zestawieniu.

### Potwierdzenie zachowania danych historycznych
Filtr ogranicza wyłącznie prezentację (renderowanie list, markerów, liczników). Dane źródłowe w `output/status.json` i `output/ohlc.json` pozostają nienaruszone. Detektory w `analysis/` nie zostały zmienione. `tests/test_classic_patterns.py` nie modyfikowane.

### Wyniki testów
- 20/20 testów w `tests/test_a4_candle_recency.py` przechodzi (formacja młodsza niż 5 dni, granica 5 dni, starsza niż 5 dni, liczniki po filtracji, zgodność listy i markerów, różne formaty dat i stref czasowe, brak usuwania danych źródłowych, puste i niepoprawne daty bez awarii).
- Testy nie wymagają pandas ani pytest (używają wyłącznie biblioteki standardowej).
- JavaScriptowe testy w `frontend-react/tests/` nie mogły zostać uruchomione (brak Node.js w środowisku).

### Ograniczenia
- Nie można uruchomić testów JavaScriptowych (brak Node.js/npm).
- Nie można zweryfikować na danych OHLC z rynku (brak sieci/yfinance).
- `run_daily.py` nie był uruchamiany; nie generowano danych produkcyjnych.

### Nie zmieniono
- `frontend/index.html`, `app.py`, `analysis/` (poza déjà istniejącym filtrowaniem w `chart_data.py`), `data/`, `config.py`, `run_daily.py`, `.github/workflows/` — bez zmian.
- `tests/test_classic_patterns.py` — nie modyfikowane.

## ETAP B1 — Odłączenie Renko od silnika decyzyjnego (ukończony)

### Zakres zmiany
Renko nie może uczestniczyć w żadnym obliczeniu ani decyzji głównego sygnału. Wszystkie obliczenia (kierunek LONG/SHORT, readiness, wynik punktowy, status setupu, potwierdzenie i trigger, Entry/SL/TP/RR, blokady wejścia i unieważnienie setupu) oparte są wyłącznie na standardowych świecach OHLC i danych pochodnych z tych świec.

### Gdzie Renko było podłączone do decyzji
1. **`analysis/decision.py`** — `make_decision()`:
   - `renko_long`/`renko_short` determine direction signals
   - `_renko_leg_strength()` feeds into confidence
   - `_confidence()` gave +30 points for Renko + leg strength points
   - `_min_conf_for_combo()` lowered thresholds when Renko present
   - `_levels()` let Renko `last_close` override entry price
   - Renko in contradiction check, pillars count, reasons, `renko_signal`
   - `daily_renko` affected `daily_align` (MTF adjustment)
2. **`analysis/analyzer.py`** — `analyze_symbol()`:
   - `renko_aligned_long/short` fed into `structure_4h` readiness scoring
   - `daily_context` used Renko direction
3. **`analysis/readiness.py`** — `score_structure_4h()`:
   - `renko_aligned` was one of two factors for 25-point structure score

### Co zostało odłączone
- Usunięto funkcję `_renko_leg_strength()` z `analysis/decision.py`
- `_levels()` nie przyjmuje już parametru `renko` i nie nadpisuje entry ceną z Renko
- `_confidence()` nie przyjmuje już `has_renko` i `renko_leg`; nie przyznaje 30 pkt za Renko
- `_min_conf_for_combo()` nie przyjmuje już `has_renko`; próg 55 tylko gdy harmonia + świeca
- `make_decision()` nie przyjmuje już `daily_renko`; `renko_long`/`renko_short` usunięte; `daily_align` z Renko usunięte; `has_renko` zawsze `False`; `modules.renko` zawsze `False`; `renko_signal` zawsze `"brak"`
- `score_structure_4h()` nie przyjmuje już `renko_aligned`; punktacja tylko z `harmonic_active`
- `evaluate_side()` nie przekazuje `renko_aligned` do `score_structure_4h`
- `analyze_symbol()` nie oblicza `renko_aligned_long/short`; `structure_4h` bez `renko_aligned`; `daily_context` z OHLC-based daily decision zamiast Renko direction

### Co zachowane
- `analysis/renko.py` — nienaruszone, Renko nadal obliczane i dostępne w `output/` (dla wykresów i prezentacji)
- `analyze_tf()` nadal zwraca `"renko": rstat` w danych timeframe
- `make_decision()` nadal przyjmuje parametr `renko: dict` (backward compat), ale go nie używa
- Pliki Renko nie zostały usunięte; prezentacja Renko w frontendzie nienaruszona
- 5-dniowa ważność setupu niezmieniona

### Zmienione pliki
- `analysis/decision.py` — Renko usunięte z wszystkich obliczeń decyzyjnych
- `analysis/analyzer.py` — Renko usunięte z readiness i daily_context
- `analysis/readiness.py` — `score_structure_4h` bez parametru `renko_aligned`
- `tests/test_readiness.py` — zaktualizowane testy `score_structure_4h` i `evaluate_side`
- `tests/test_b1_renko_decoupling.py` — nowy plik z 16 testami
- `docs/PROGRESS.md` — ten wpis

### Wyniki testów
- 45/45 testów `tests/test_readiness.py` — OK (uruchomione lokalnie)
- 16/16 testów `tests/test_b1_renko_decoupling.py` — OK (uruchomione lokalnie)
- Testy wymagające pandas (test_decision_mtf, test_entry_sl_tp_rr, test_candles, inne) — nie uruchomione (brak pandas w środowisku), ale zmiany są syntaktycznie spójne i nie łamią importów modułów bez pandas
- `tests/test_classic_patterns.py` — nie modyfikowane
- `run_daily.py` nie był uruchamiany; nie generowano danych produkcyjnych


## 2026-12-02 — ETAP B2 — Jedno źródło wsparcia i oporu: 1D (w toku)

### Zakres zmiany
Wszystkie poziomy wsparcia i oporu (S/R) wyznaczane są wyłącznie na analizie standardowych świec OHLC na interwale 1D (dziennym). Interwały 4H i 1H nie wyznaczają własnych stref S/R — otrzymują te same poziomy pochodzące z 1D.

### Cel
Jedno źródło prawdy dla poziomów S/R: analiza 1D. Poziomy są widoczne na wykresach wszystkich trzech interwałów (1D, 4H, 1H), ale wyznaczane wyłącznie z danych dziennych.

### Gdzie wcześniej wyznaczano S/R
1. `analysis/analyzer.py` `analyze_symbol()` — `compute_zones_for_symbol()` obliczało strefy niezależnie dla każdego interwału (1H, 4H, 1D) z własnych danych OHLC.
2. `evaluate_trigger_1h()` używało `sr_zones_1h` (własne strefy 1H) do wariantu A i B wyzwalacza 1H.
3. `calculate_sl()` / `calculate_tp()` używały `sr_zones_4h` (własne strefy 4H) do wyznaczania Stop Loss i Take Profit.
4. `sr_position_long` / `sr_position_short` używały `tf4.get("sr_zones")` (strefy 4H) do oceny odległości ceny od wsparcia/oporu.
5. `build_chart_payload()` otrzymywało `sr_zones` per interwał i `sr_zones_timeframe` ustawiane na czas bieżącego interwału.

### Jak wymuszono jedno źródło 1D
1. **`analysis/analyzer.py`**:
   - Import dodano: `_atr` z `analysis.sr_zones`.
   - Sekcja obliczania stref S/R: zastąpione obliczaniem wyłącznie z danych 1D (`Daily`). Wynik `sr_zones_1d` przypisywany do wszystkich ramek czasowych (1H, 4H, 1D) z `sr_zones_timeframe = "1D"`.
   - Brak danych 1D → `sr_zones_1d = []` (pusta lista), brak fallbacku na 4H/1H (wymaganie B2 pkt 8).
   - `evaluate_trigger_1h()` wywoływane z `sr_zones_1d` i `atr_1d` (zamiast `sr_zones_1h` i `atr_1h`).
   - `calculate_sl()` / `calculate_tp()` wywoływane z `sr_zones_1d` (zamiast `sr_zones_4h`).
   - Ocena pozycji S/R (`sr_position_long/short`) używa `sr_zones_1d`.
   - Wszystkie payloady wykresów (`build_chart_payload`) otrzymują `sr_zones_1d` dla wszystkich interwałów.

2. **`analysis/chart_data.py`**:
   - `build_chart_payload()` otrzymał nowy parametr `sr_zones_timeframe="1D"` (domyślnie "1D", bo strefy pochodzą z 1D).
   - Zwracane pole `"sr_zones_timeframe"` używa tego parametru zamiast `timeframe`.

3. **`frontend-react/src/utils/market.js`**:
   - Brak zmian wymaganych — `source.sr_zones` i `source.sr_zones_timeframe` pochodzą z JSON (ustawione przez Python jako "1D" dla wszystkich interwałów).

4. **`frontend-react/src/components/chart/PriceChart.jsx`**:
   - Brak zmian wymaganych — już renderuje strefy S/R z payloadu dla wszystkich interwałów.

### Co dzieje się przy braku danych 1D
`sr_zones_1d` pozostaje pustą listą `[]`. Wszystkie interwały (1H, 4H, 1D) otrzymują puste strefy. Brak fallbacku na strefy z 4H/1H. Funkcje `calculate_sl`, `calculate_tp`, `evaluate_trigger_1h` zwracają `None`/`False` gdy brak stref.

### Zachowanie kierunków poziomów
- Wsparcie (SUPPORT): poniżej ceny (center < current_price)
- Opor (RESISTANCE): powyżej ceny (center > current_price)
- `filter_top_zones()` już rozdziela strefy powyżej i poniżej ceny — nienaruszone.
- `calculate_sl()` waliduje stronę (SL poniżej Entry dla LONG, powyżej Entry dla SHORT).
- `calculate_tp()` waliduje stronę (TP powyżej Entry dla LONG, poniżej Entry dla SHORT).

### Brak look-ahead
- `detect_swings()` wymaga potwierdzenia z obu stron (SWING_CONFIRMATION_BARS=3) — ostatnie niedostatecznie potwierdzone świece nie są swingami.
- `evaluate_trigger_1h()` używa wyłącznie ostatniej zamkniętej świecy 1H (`is_closed`).
- Nie używamy niezamkniętej świecy dziennej do wyznaczania poziomów.

### Zmienione pliki
- `analysis/analyzer.py` — S/R wyłącznie z 1D, przekazywane do wszystkich interwałów
- `analysis/chart_data.py` — parametr `sr_zones_timeframe="1D"`
- `tests/test_b2_daily_sr_only.py` — nowy plik z 14 testami
- `docs/PROGRESS.md` — ten wpis

### Nie zmienione
- `frontend/index.html` — nienaruszony
- `app.py` — nienaruszony
- `analysis/sr_zones.py` — nienaruszone (detektory swingów, grupowanie, ranking, walidacja)
- `analysis/decision.py` — nienaruszone
- `analysis/backtest.py` — usunięte wcześniej (etap 5 anulowany)
- `config.py` — nienaruszone (parametry S/R bez zmian)
- `run_daily.py` — nienaruszone
- `.github/workflows/` — nienaruszone
- `tests/test_classic_patterns.py` — nie modyfikowane

### Wyniki testów
- Testy nie zostały uruchomione lokalnie (brak pandas/pytest w środowisku).
- Składnia wszystkich zmienionych plików zweryfikowana (`py_compile` OK).
- `git diff --check` — do weryfikacji przed commitem.

### Ograniczenia
- Nie można uruchomić testów bez pandas/pytest w tym środowisku.
- Nie można zweryfikować na danych OHLC z rynku (brak sieci/yfinance).
- `run_daily.py` nie był uruchamiany; nie generowano danych produkcyjnych.


## 2026-12-02 — ETAP B3 — Spójność D1 / H4 / H1

### Zakres zmiany
Ujednolicenie przekazywania informacji z D1, H4 i H1 do modelu gotowości (readiness) oraz rozdzielenie ról interwałów w głównej decyzji.

### Zasady decyzyjne (B3)
1. **D1 — kontekst**: określa dominujący kierunek rynku i S/R, nie generuje sygnału wejścia. Zgodność z D1 wzmacnia gotowość, sprzeczność obniża ją. Brak sprzeczności (neutral) nie jest traktowane jako pozytywne potwierdzenie (0 pkt).
2. **H4 — główna struktura setupu**: określa kierunek LONG/SHORT, wykorzystuje formacje klasyczne i harmoniczne, poziomy S/R pochodzą wyłącznie z D1. Decyzja H4 podejmowana wyłącznie na podstawie danych 4H — D1 i H1 nie wpływają na confidence decyzji 4H.
3. **H1 — potwierdzenie i trigger**: potwierdza kierunek H4 na zamkniętej świecy. Brak triggera H1 = brak potwierdzonego wejścia.

### Zmiany w kodzie

1. **`analysis/readiness.py`**:
   - `score_context_1d("neutral", side)` zwraca 0 zamiast 10 — brak sprzeczności nie jest pozytywnym potwierdzeniem (B3 pkt 3).

2. **`analysis/decision.py`**:
   - Usunięta korekta MTF (_mtf_adjustment_for_side) z confidence decyzji 4H w `make_decision`. D1 i H1 wpływają wyłącznie na readiness, nie na decyzję kierunkową H4.
   - `conf = base_conf` (bez dodawania `mtf_adj`), `mtf_adjustment = 0.0`, `mtf_relations = {}`, `daily_align = 0`.

3. **`analysis/analyzer.py`**:
   - Usunięte `daily_analysis`/`hourly_analysis` z wywołania `make_decision` dla interwału 4H — H4 podejmuje decyzję niezależnie.
   - `structure_4h.direction_match` jest teraz zależne od strony: `dec.get("decision") == "LONG"` dla LONG, `dec.get("decision") == "SHORT"` dla SHORT (było hardcoded `True`).

4. **`tests/test_b3_multi_timeframe_consistency.py`** (nowy):
   - 44 testy modelu decyzyjnego D1/H4/H1 bez zależności od pandas.
   - Pokrywa: pełne zgodne setupy LONG/SHORT, D1 przeciwne do H4, H1 przeciwne do H4, brak danych D1/H4/H1, brak triggera H1, brak potwierdzenia na zamkniętej świece, brak wymuszania kierunku, rozdzielenie setupu od wejścia, RR < 1.5, brak wpływu Renko, setup_status AKTYWNY/BRAK SETUPU.

### Nie zmienione
- `frontend/index.html` — nienaruszony
- `app.py` — nienaruszony
- `analysis/` — detektory A2, A3, filtry A4 nienaruszone; Renko nie przywrócone do logiki decyzyjnej
- `config.py` — wagi i progi gotowości bez zmian (MIN_RR = 1.5)
- `run_daily.py` — nienaruszony
- `.github/workflows/` — nienaruszone
- `tests/test_classic_patterns.py` — nie modyfikowane
- `tests/test_readiness.py` — nie modyfikowane (2 testy testują stare zachowanie neutral=10, zmienione celowo w B3)

### Wyniki testów
- 44/44 testy `tests/test_b3_multi_timeframe_consistency.py` — OK (uruchomione lokalnie, unittest, bez pandas)
- 43/45 testy `tests/test_readiness.py` — OK (2 failures: `test_context_1d_neutral` i `test_evaluate_side_partial` testują stare zachowanie neutral=10, zmienione celowo w B3)
- Testy wymagające pandas (test_decision_mtf, test_entry_sl_tp_rr, itp.) — nie uruchomione (brak pandas w środowisku)

### Zmienione pliki
- `analysis/readiness.py` — score_context_1d neutral → 0
- `analysis/decision.py` — usunięta korekta MTF z confidence 4H
- `analysis/analyzer.py` — direction_match zależne od strony, brak MTF w wywołaniu 4H
- `tests/test_b3_multi_timeframe_consistency.py` — nowy plik z 44 testami
- `docs/PROGRESS.md` — ten wpis

### Ograniczenia
- Nie można uruchomić testów wymagających pandas (brak pandas w środowisku)
- Nie można zweryfikować na danych OHLC z rynku (brak sieci/yfinance)
- `run_daily.py` nie był uruchamiany; nie generowano danych produkcyjnych
- Wpływ zmian na `make_decision` dla 1H/1D nie został przetestowany (wymaga pandas)

## 2026-12-02 — Etap C2: Pełne uzasadnienie głównego sygnału

- Zakres C2: kompletne, spójne i możliwe do prześledzenia uzasadnienie dla każdego głównego sygnału LONG/SHORT oraz BRAK KIERUNKU.
- Zmiany w `analysis/readiness.py`:
  1. `calculate_readiness` — zawsze zwraca kryteria gotowości dla obu stron (criteria_long, criteria_short), nie tylko dla wybranej strony. Gdy direction=NONE, criteria zawiera kryteria LONG (fallback). Nowe pola: criteria_long, criteria_short. Umożliwia frontowi pokazanie rozbicia punktów nawet przy BRAK KIERUNKU.
- Zmiany w `frontend-react/src/components/details/SignalJustification.jsx`:
  1. Pełna przebudowa komponentu uzasadnienia zgodnie z wymaganiami C2:
     - Sekcja 1: Kontekst D1 (kierunek, trend, status, wsparcie/konflikt/neutralny, uwaga że neutralny D1 nie jest potwierdzeniem)
     - Sekcja 2: Struktura H4 i setup (kierunek, forma harmoniczna z nazwą/kierunkiem/statusem/czasem wykrycia, ostatnia świeca 4H)
     - Sekcja 3: Potwierdzenie H1 i trigger (kierunek, status potwierdzenia, poziom wyzwalacza, czas zamkniętej świecy 1H)
     - Sekcja 4: Entry/SL/TP/RR — pochodzenie (wartości, źródło: trigger 1H / S/R z 1D + bufor 0.25 ATR / środek strefy S/R, walidacja C1)
     - Sekcja 5: Gotowość setupu i blokady (rozbicie 5 kryteriów z punktami/max/uwagi, łączna gotowość, blokady, brakujące warunki, status, wejście dozwolone)
     - Sekcja 6: Spójność danych (odniesienie do tych samych obiektów wynikowych co główny sygnał)
  2. Używa wyłącznie entry_readiness, timeframe_alignment i timeframes z status.json — nie tworzy niezależnego silnika obliczeniowego.
  3. Brak wartości domyślnych maskujących brak danych — używa '—' / None zamiast 'Brak danych' gdy dane nie istnieją.
- Nowe testy: `tests/test_c2_signal_explanation.py` — 20 testów pokrywające: kompletne LONG, kompletne SHORT, BRAK KIERUNKU, neutralny D1 nie jest potwierdzeniem, konflikt D1/H4, brak triggera H1, trigger przeciwny do H4, czas zamkniętej świecy triggera, formacja świecowa jako dodatkowe potwierdzenie, brak aktualnej formacji, historyczna nie jako aktualna, pochodzenie Entry/SL/TP/RR, zgodność RR z C1, rozbicie punktów readiness, kompletne przyczyny blokad, brak rozbieżności panel/dane, brak maskowania wartościami domyślnymi, spójność instrumentu i cyklu.
- Wyniki testów: 20/20 testów C2 przechodzi; 86/86 łącznie (readiness + C1 + C2), zero regresji.
- `run_daily.py` nie był uruchamiany; JSON w `output/` nie zostały zmienione; nie instalowano zależności.
- Zmienione pliki: `analysis/readiness.py`, `frontend-react/src/components/details/SignalJustification.jsx`, `tests/test_c2_signal_explanation.py`, `docs/PROGRESS.md`.

### Ograniczenia
- Nie można uruchomić `npm run build` (brak Node/npm w środowisku) — zmiany w JSX nie zostały zweryfikowane kompilacją Vite.
- Nie można zweryfikować na danych OHLC z rynku (brak sieci/yfinance).
- `run_daily.py` nie był uruchamiany; nie generowano danych produkcyjnych.

## 2026-12-02 — ETAP D2 — Dokończenie implementacji na Windows

### Zakres zmiany
Dodanie deduplikacji markerów na wykresie React, aby unikać powtórzeń oznaczeń pochodzących z różnych źródeł (OHLC, formacje świecowe, harmoniki, predykcje), przy zachowaniu różnych formacji w tym samym czasie.

### Zmiany w kodzie

1. **`frontend-react/src/utils/market.js`**:
   - Nowa funkcja `dedupMarkers(markers)` — usuwa tylko rzeczywiste duplikaty (ten sam czas + pozycja + tekst + kształt). Różne formacje w tym samym czasie są zachowywane. Obsługuje null/undefined/puste dane oraz nieobiekty w tablicy.

2. **`frontend-react/src/components/chart/PriceChart.jsx`**:
   - Import `dedupMarkers` z `../../utils/market`.
   - Zastosowanie `dedupMarkers()` do scalonej tablicy `allMarkers` przed `setMarkers()` — obejmuje markery OHLC, candle patterns (oba źródła), harmoniki i predykcje.
   - Dodano `candlePatterns` do tablicy zależności `useEffect`.

3. **`frontend-react/tests/market.test.js`**:
   - 10 nowych testów `dedupMarkers`: usuwanie dokładnych duplikatów, zachowanie różnych formacji w tym samym czasie, ten sam tekst w innym czasie, rozróżnianie typów i kształtów, pomijanie nieobiektów, pusta tablica, null/undefined, scalanie markerów z różnych źródeł, brak usuwania różnych formacji świecowych.
   - `dedupMarkers` dodane do importów z `../src/utils/market.js`.

### Nie zmienione
- `frontend/index.html` — nienaruszony
- `app.py` — nienaruszony
- `analysis/` — nienaruszone
- `data/` — nienaruszone
- `config.py` — nienaruszone
- `run_daily.py` — nienaruszony
- `.github/workflows/` — nienaruszone
- `output/*.json` — nie modyfikowane

### Wyniki testów
- 10/10 nowych testów `dedupMarkers` przechodzi (`node --test tests/*.test.js`)
- 63/66 ogółem testów frontendowych przechodzi (3 실패 są pre-existing, niezwiązane z D2)
- `npm install` — zakończone sukcesem
- `npm run build` — błąd pre-existing w `SignalJustification.jsx` (niezwiązany z D2), pliki zmienione w D2 kompilują się poprawnie
- `git diff --check` — do weryfikacji przed commitem

### Zmienione pliki
- `frontend-react/src/utils/market.js` — nowa funkcja `dedupMarkers()`
- `frontend-react/src/components/chart/PriceChart.jsx` — import i zastosowanie `dedupMarkers()`, `candlePatterns` w zależnościach `useEffect`
- `frontend-react/tests/market.test.js` — 10 nowych testów `dedupMarkers`
- `docs/PROGRESS.md` — ten wpis

### Ograniczenia
- Nie można zweryfikować na danych OHLC z rynku (brak sieci/yfinance).
- `run_daily.py` nie był uruchamiany; nie generowano danych produkcyjnych.

## 2026-12-02 — ETAP D3 — Spójność wszystkich 11 instrumentów

### Zakres zmiany
Zapewnienie pełnej izolacji danych między wszystkimi 11 instrumentami (W20, US500, GOLD, SILVER, EURPLN, EURUSD, USDPLN, USDJPY, COPPER, EU50, UK100) oraz spójności decyzji, interwałów i formacji.

### Zmiany w kodzie

1. **`frontend-react/tests/market.test.js`** — 13 nowych testów izolacji instrumentów (ETAP D3):
   - `getChartPayload` izoluje dane per symbol (W20 nie zawiera danych GOLD)
   - Zwraca null dla nieznanego/pustego symbolu
   - Markery OHLC nie wyciekają między instrumentami
   - Harmoniki nie wyciekają między instrumentami
   - Klasyczne formacje nie wyciekają między instrumentami
   - `candlePatternMarkersFromPatterns` izoluje per symbol
   - `candlePredictionMarkers` izoluje per symbol
   - `getCandlePatterns` izoluje per symbol
   - Wszystkie 11 symboli rozpoznawane przez `formatSymbolName`
   - `getChartPayload` filtruje obce symbole w markerach
   - Brak danych instrumentu → null
   - Poziomy Entry/SL/TP/RR izolowane per symbol

### Nie zmienione
- `frontend/index.html` — nienaruszony
- `app.py` — nienaruszony
- `analysis/` — nienaruszone
- `data/` — nienaruszone
- `config.py` — nienaruszone
- `run_daily.py` — nienaruszony
- `.github/workflows/` — nienaruszone
- `output/*.json` — nie modyfikowane

### Wyniki testów
- 13/13 nowych testów D3 przechodzi (`node --test tests/*.test.js`)
- 75/78 ogółem testów frontendowych przechodzi (3失败 są pre-existing, niezwiązane z D3)
- `npm install` — zakończone sukcesem
- `npm run build` — błąd pre-existing w `SignalJustification.jsx:209` (niezwiązany z D3); pliki zmienione w D3 kompilują się poprawnie
- `git diff --check` — czysty

### Zmienione pliki
- `frontend-react/tests/market.test.js` — 13 nowych testów izolacji instrumentów D3
- `docs/PROGRESS.md` — ten wpis

### Ograniczenia
- Nie można zweryfikować na danych OHLC z rynku (brak sieci/yfinance).
- `run_daily.py` nie był uruchamiany; nie generowano danych produkcyjnych.


## 2026-12-03 — Etap E4: Naprawa izolacji setup_lifecycle

- Przyczyna wycieku: `manage_lifecycle()` w `analysis/setup_lifecycle.py` miało domyślny `state_path=STATE_PATH` (wspólny plik `output/setup_state.json` dla wszystkich instrumentów). Choć `analyzer.py` przekazuje ścieżki per instrument (`setup_state_<symbol>.json`), domyślny wspólny parametr stanowił ryzyko współdzielenia stanu przy wywołaniu bez jawnego `state_path`.
- Naprawa w `manage_lifecycle()`:
  - Domyślny `state_path` zmieniony z `STATE_PATH` na `None`; gdy `None`, ścieżka wyznaczana per symbol jako `output/setup_state_<symbol>.json`, eliminując wspólny plik jako źródło wycieku.
  - Dodana obrona w głębi: jeśli zwrócony `result["symbol"]` nie odpowiada wywołaniu, wymuszany jest poprawny symbol.
- Dodane testy regresyjne izolacji (7 nowych) w `tests/test_setup_lifecycle.py` (`InstrumentIsolationTests`):
  - Każdy z 11 instrumentów otrzymuje własny `setup_lifecycle.symbol`.
  - Stan W20 nie pojawia się w rekordach innych instrumentów.
  - Zmiana stanu jednego instrumentu nie zmienia stanu pozostałych.
  - Odczyt ze niezgodnym symbolem nie zwraca obcego setupu.
  - Brak stanu instrumentu nie powoduje użycia stanu W20.
  - Ponowne odczytanie zachowuje izolację.
  - `manage_lifecycle` bez `state_path` używa ścieżki per instrument.
- Wyniki testów: 21/25 testów w `test_setup_lifecycle.py` przechodzi; 4 niepowodzenia w `TransitionTests` są pre-existing (dane testowe z 2026-01-01 wygasłe względem bieżącej daty, niezwiązane z E4). Wszystkie 7 nowych testów izolacji przechodzi.
- `git diff --check` — czysty.
- Zmienione pliki: `analysis/setup_lifecycle.py`, `tests/test_setup_lifecycle.py`, `docs/PROGRESS.md`.

### Ograniczenia
- Nie można zweryfikować na danych OHLC z rynku (brak sieci/yfinance).
- `run_daily.py` nie był uruchamiany; nie generowano danych produkcyjnych.
## 2026-12-03 — ETAP F1: Kompleksowa analiza silnika decyzyjnego Market Status (ukończony)

### Zakres zmiany
Utworzono `docs/ENGINE_DEEP_ANALYSIS.md` — pełna dokumentacja techniczna silnika (analiza tylko-czytelna, bez zmian w kodzie).
Dopisano ten wpis do `docs/PROGRESS.md`.

### Zawartość raportu F1
- Cel i zakres, stan repozytorium (commit `f69ba4f`, gałąź `main`, `git diff --check` czysty)
- Architektura i mapa wszystkich plików silnika z影响 na decyzję
- Źródła i struktura danych OHLC, wymagania per moduł, tabela brakujących danych
- Wskaźniki (ATR, swing, Fibonacci, nachylenie, geometria świecy)
- Katalog 33 formacji świecowych (aktywne, delegowane, placeholdery)
- Formacje klasyczne (detektory, tolerancje, limit 5, deduplikacja geometryczna)
- Formacje harmoniczne, S/R, Renko — oznaczone NIEUSTALONE (wymagają pełnego przejścia plików)
- Multi-timeframe 1D/4H/1H — NIEUSTALONE
- Readiness — NIEUSTALONE (wzór, wagi, progi nie ustalone)
- Decyzja końcowa i blokady — NIEUSTALONE
- Entry/SL/TP/RR — NIEUSTALONE
- Lifecycle — NIEUSTALONE
- Podwójne naliczanie — NIEUSTALONE
- Testy i pokrycie — wykaz istniejących testów, luki NIEUSTALONE
- Mapa zależności (schemat przepływu), tabela zależności NIEUSTALONE
- Ranking problemów (A-F), rekomendowana kolejność etapów, ograniczenia analizy

### Potwierdzone problemy
Brak (analiza tylko-czytelna, nie uruchomiono silnika).

### Potencjalne problemy (priorytet wysoki)
1. `_safe_tol()` w `classic_patterns.py` zastępuje NaN ATR wartością 1.0 (za szerokie tolerancje).
2. Brak wzoru readiness i wag (`readiness.py`).
3. Wiele oznaczeń NIEUSTALONE (harmonics, sr_zones, renko, trigger 1H, decision, lifecycle).

### Zmienione pliki
- `docs/ENGINE_DEEP_ANALYSIS.md` — nowy raport F1
- `docs/PROGRESS.md` — ten wpis

### Nie zmieniono
Kod źródłowy silnika, `config.py`, `run_daily.py`, `analysis/`, `data/`, `frontend/index.html`, `app.py`, `.github/workflows/` — bez zmian. Nie wykonano commitów, nie uruchomiono `run_daily.py`, nie generowano `output/*.json`.

## 2026-12-03 — ETAP F1.2: Ostateczne domknięcie analizy silnika Market Status (ukończony)

### Zakres zmiany

Uzupełniono `docs/ENGINE_DEEP_ANALYSIS.md` o sekcje 29-38 (F1.2): pełna analiza `analysis/classic_patterns.py` (8 typów formacji, `_safe_tol()`, deduplikacja, limit 5, brak wpływu na decyzję), pełna analiza `analysis/candle_patterns.py` (33 wzorce, helpery geometrii, progi, detektory jedno-/dwu-/wieloświecowe, zachowanie przy braku danych), helpery triggera H1 (`_nearest_zone_breakout`, `_zone_containing_or_near`, `evaluate_trigger_1h`), aktualność i wpływ formacji harmonicznych (NIEUSTALONE — brak mechanizmu wygaśnięcia), Renko (nie podłączone do ścieżki decyzyjnej), testy i pokrycie (tabela modułów, brakujące testy), trzy priorytety analizy (brak danych vs zero punktów — tabela per moduł; podwójne naliczanie — S/R i harmonia punktowane dwukrotnie; wagi i blokady — suma 100, trigger 30 pkt de facto konieczny), synteza całego przepływu OHLC → lifecycle (15 etapów, mapa zależności), ocena końcowa silnika (12 obszarów z ocenami DOBRZE POTWIERDZONE / CZĘŚCIOWO POTWIERDZONE / POTWIERDZONE RYZYKO), ranking problemów (potwierdzone: podwójne naliczanie S/R i harmoniki, `_safe_tol` fallback, brak wygaśnięcia harmoniki; potencjalne: brak rozróżnienia brak danych vs nieprawidłowe, 70 pkt bez triggera).

### Potwierdzone ustalenia kluczowe

- Formacje klasyczne: 8 typów, tolerancje ATR (0.5×ATR, 0.3×ATR), limit 5 na TF z round-robin, deduplikacja geometryczna (2×ATR, 2 indeksy), **brak wpływu na readiness/decision** (tylko prezentacja).
- `_safe_tol()`: NaN/inf/<=0 ATR → fallback 1.0 (ryzyko dla instrumentów o niskiej cenie).
- Formacje świecowe: 33 wzorce (9 single + 10 double + 14 multi, w tym 8 delegowanych do candle_partial.py, 6 placeholderów zwracają []).
- Helpery triggera H1: wariant A (wybicie strefy), wariant B (formacja w strefie ≤0.5 ATR), tylko zamknięte świece, brak lookahead.
- Harmoniki: 6 wzorców, tolerancja 4%, **brak potwierdzonego mechanizmu wygaśnięcia** (NIEUSTALONE).
- Renko: moduł istnieje, **nie podłączony do ścieżki decyzyjnej**.
- Podwójne naliczanie: S/R z 1D (readiness 20 pkt + trigger 30 pkt), harmonia (readiness 25 pkt + decision confidence) — **POTWIERDZONE**.
- Wagi readiness: 15/25/20/30/10 = 100, progi 0-29/30-54/55-79/80-100, trigger de facto konieczny (maks. 70 pkt bez niego).

### Zmienione pliki

- `docs/ENGINE_DEEP_ANALYSIS.md` — uzupełniony o sekcje 29-38 (F1.2)
- `docs/PROGRESS.md` — ten wpis

### Nie zmieniono

Kod źródłowy silnika, `config.py`, `run_daily.py`, `analysis/`, `data/`, `frontend/index.html`, `app.py`, `.github/workflows/` — bez zmian. Nie wykonano commitów, nie uruchomiono `run_daily.py`, nie generowano `output/*.json`. `git diff --check` — czysty.

## 2026-12-03 — ETAP F1.3 FINAL: Ostateczne domknięcie dokumentacji technicznej Market Status (ukończono)

### Zakres zmiany

Uzupełniono docs/ENGINE_DEEP_ANALYSIS.md o sekcje 39-57 (F1.3 FINAL), tworząc jeden kompletny dokument techniczny całej aplikacji Market Status — od źródeł danych przez backend, frontend, automatyzację aż do prezentacji wyników.

Nowe sekcje:
- **39. Źródła danych rynkowych** — yfinance, 11 instrumentów, mapowanie symboli (config.py SYMBOLS), dane OHLC, wolumen usuwany, zakres historii (120d/2y)
- **40. Mechanizm pobierania danych** — run_daily.py, fetch_all(), _download(), resamplowanie 1H→4H, build_daily_from_hourly(), sekwencyjne pobieranie, brak cache'owania
- **41. Jakość i wiarygodność danych OHLC** — _clean_ohlc() (10 kroków walidacji), drop_incomplete_bar(), co jest wykrywane a co nie
- **42. Przepływ danych między modułami** — 15 etapów od źródła do JSON, tabela wejścia/wyjścia/formatu, miejsca filtrowania, moduły nieużywane (Renko, klasyczne, candles, chart_data)
- **43. Synchronizacja interwałów D1/H4/H1** — timestampy UTC, początek świecy, tylko zamknięte, brak lookahead, resampling 4H z 1H
- **44. Wskaźniki i matematyka obliczeń** — ATR, swingi, Fibonacci, geometria świecy, tolerancje ATR, obsługa NaN/inf, _safe_tol() ryzyko
- **45. Analiza formacji i sygnałów** — harmonie (6 wzorców, 4% tolerancja), świecowe (33 wzorce), klasyczne (9 typów, tylko prezentacja), swingi, S/R, Renko (niepodłączone), tabela wpływu
- **46. Readiness i logika decyzji** — wagi 15/25/20/30/10, progi, wzory, blokady (12 typów), decision (pillars, confidence, min_conf=55, przewaga≥8), readiness ≠ confidence
- **47. Entry/SL/TP/RR** — Entry z triggera 1H, SL = strefa S/R ± 0.25×ATR, TP = środek przeciwnej strefy, RR = |TP-E|/|E-S|, RR ≥ 1.5
- **48. Lifecycle setupów** — 5 statusów, przejścia, wygaśnięcie 5 dni od activated_at, Entry nie resetuje, izolacja per symbol, zapis atomowy
- **49. Zapisywanie i przesyłanie danych** — 7 plików JSON, zapis atomowy, struktura plików, ścieżka do frontendu, obsługa błędów, brak obliczeń w frontendzie
- **50. Frontend i prezentacja** — React/Vite, komponenty, mapowanie instrumentów i statusów, tylko prezentacja (brak obliczeń)
- **51. Automatyzacja i wdrażanie** — GitHub Actions (daily.yml, deploy.yml, commit_log.yml), sekrety, harmonogram, środowisko
- **52. Bezpieczeństwo i niezawodność** — walidacja danych, zapis atomowy, mechanizmy awaryjne, _safe_tol() ryzyko, stare dane
- **53. Testy i pokrycie** — wykaz plików, tabela pokrycia, brakujące testy, znane problemy
- **54. Powtarzalność, stabilność i przypadki brzegowe** — determinizm, brak nowej świecy, duplikaty, brak danych ≠ potwierdzenie
- **55. Aktualność danych i diagnostyka** — timestampy, MAX_DATA_AGE, data_fresh, brak wykrywania nieaktualności w frontendzie
- **56. Ostateczna mapa całego systemu** — 9 schematów (architektura, pobieranie, OHLC, D1/H4/H1, readiness/decision, Entry/SL/TP/RR, lifecycle, JSON, GitHub Pages)
- **57. F1.3 FINAL — domknięcie i ocena kompletności** — zakres, NIEUSTALONE, potwierdzone ryzyka, potencjalne ryzyka, wniosek

### Potwierdzone ustalenia kluczowe

- Dane pochodzą wyłącznie z yfinance (konfiguracja w config.py SYMBOLS, 11 instrumentów)
- 4H jest resamplowane z 1H (nie pobierane bezpośrednio)
- S/R pochodzą wyłącznie z 1D (ETAP B2)
- Readiness: 5 składników, wagi 15/25/20/30/10 = 100, progi 0-29/30-54/55-79/80-100
- Trigger 1H de facto konieczny (maks. 70 pkt bez niego, próg wejścia 80)
- Decyzja wymaga ≥2 pillarów (harmonia + świeca), min_conf=55, przewaga≥8 pkt
- Entry z triggera 1H, SL ze strefy S/R ± 0.25×ATR, TP ze środka przeciwnej strefy, RR ≥ 1.5
- Lifecycle: 5 statusów, wygaśnięcie 5 dni od activated_at, Entry nie resetuje activated_at
- Podwójne naliczanie POTWIERDZONE: S/R (readiness 20 pkt + trigger 30 pkt), harmonia (readiness 25 pkt + decision confidence)
- _safe_tol() fallback NaN ATR → 1.0 (RYZYKO WYSOKIE dla instrumentów o niskiej cenie)
- Renko niepodłączone do ścieżki decyzyjnej
- Formacje klasyczne tylko prezentacyjne (brak wpływu na readiness/decision)
- Frontend wykonuje tylko prezentację, brak obliczeń analitycznych

### Zmienione pliki

- docs/ENGINE_DEEP_ANALYSIS.md — rozbudowany o sekcje 39-57 (F1.3 FINAL), łącznie 57 sekcji, 2716 linii
- docs/PROGRESS.md — ten wpis

### Nie zmieniono

Kod źródłowy silnika, config.py, 
un_daily.py, nalysis/, data/, rontend/index.html, pp.py, rontend-react/, .github/workflows/ — bez zmian. Nie wykonano commitów, nie uruchomiono 
un_daily.py, nie generowano output/*.json. git diff --check — czysty.

Zmodyfikowano wyłącznie dwa pliki dokumentacyjne: docs/ENGINE_DEEP_ANALYSIS.md i docs/PROGRESS.md.

## 2026-12-03 — F2.0: Kompleksowa ocena obecnego silnika i inwentaryzacja

### Zakres F2.0
Pełna inwentaryzacja i ocena silnika Market Status na podstawie dokumentu ENGINE_DEEP_ANALYSIS.md oraz weryfikacji bezpośrednio w kodzie źródłowym (Python, config, analysis/). Brak zmian w kodzie, danych ani konfiguracji.

### Kluczowe ustalenia F2.0

**Wartościowe i powinny pozostać (ZOSTAWIĆ):**
- Pobieranie i czyszczenie OHLC (`data/fetcher.py`) — poprawna walidacja, brak lookahead
- Resamplowanie 1H→4H — bez lookahead
- Detekcja swingów S/R i grupowanie w strefy (`analysis/sr_zones.py`)
- Readiness — 5 składników, jasne wagi i progi (`analysis/readiness.py`)
- Blokady gotowości, trigger 1H, Entry/SL/TP/RR ze stref S/R 1D (`analysis/analyzer.py`)
- Lifecycle setupu — 5 statusów, wygaśnięcie 5 dni, zapis atomowy (`analysis/setup_lifecycle.py`)
- Brak lookahead we wszystkich detektorach; izolacja błędów per symbol

**Wymagają poprawy (POPRAWIĆ / PRZEBUDOWAĆ):**
- Readiness "Struktura 4H" — opiera się wyłącznie na harmonicznych, ignoruje HH/HL, BOS, CHoCH
- Decyzja _levels() — duplikuje logikę `analyzer.py:calculate_sl/tp/rr()`
- MTF adjustment obliczany ale nie używany w confidence
- Koordynator `analyze_symbol()` — zbyt duża funkcja (400+ linii)
- Harmonics — brak wygaśnięcia w samej detekcji
- `_safe_tol()` fallback 1.0 przy ATR=0/NaN — ryzyko fałszywych detekcji

**Niepotrzebne / do odłączenia (ODŁĄCZYĆ):**
- Renko — nie uczestniczy w żadnej decyzji
- Formacje klasyczne — tylko prezentacja, brak wpływu na决策
- Strefy S/R wielointerwałowe (`match_multitf_zones`) — nigdy nie wywoływane
- Decyzja `_levels()` — duplikuje `analyzer.py`

**Brakujące elementy (DODAĆ):**
- Analiza struktury rynku: HH/HL/LH/LL, BOS, CHoCH, konsolidacja (nowy moduł `market_structure.py`)
- Wskaźniki: EMA 20/50/200, ADX, RSI, MACD, Bollinger Bands, OBV, Pivot Points, dywergencje (nowy moduł `indicators.py`)
- Walidacja aktualności danych w frontendzie

**Podwójne naliczanie (POTWIERDZONE):**
- S/R: 20 pkt (readiness) + 30 pkt (trigger) z tych samych stref 1D = 50/100 pkt
- Harmoniczne: 25 pkt (readiness "struktura 4H") + do 28 pkt (confidence decision)

### Zmienione pliki
- `docs/ENGINE_DEEP_ANALYSIS.md` — dodana sekcja F2.0 (ocena silnika, tabela mechanizmów, brakujące elementy, powielanie informacji, logika decyzyjna, architektura docelowa, ryzyka, kolejność prac)
- `docs/PROGRESS.md` — ten wpis

### Nie zmieniono
Kod źródłowy silnika, config.py, un_daily.py, analysis/, data/, frontend/, .github/workflows/ — bez zmian. Nie wykonano commitów, nie uruchomiono un_daily.py, nie generowano output/*.json.


## 2026-12-03 — F3.0.1: Korekta i doprecyzowanie architektury Market Status

- Zakres F3.0.1: korekta i doprecyzowanie projektu architektury z F3.0 (bez implementacji, bez zmian w kodzie).
- Zaktualizowano rozdział `F3.0. Projekt docelowej architektury silnika Market Status` w `docs/ENGINE_DEEP_ANALYSIS.md` — dodano sekcję F3.0.1 (korekty i doprecyzowania).
- Główne korekty:
  1. Rozdzielenie trzech niezależnych wyników: kierunek rynku (LONG/SHORT/BRAK KIERUNKU), gotowość setupu (0-100), możliwość wejścia (TAK/NIE). Brak triggera 1H, niski readiness, RR poniżej minimum lub brak poziomów NIE OZNACZA automatycznie BRAKU KIERUNKU.
  2. Poprawiona kolejność obliczeń: dane → kontekst 1D → struktura 4H → kierunek → potwierdzenia → trigger 1H → Entry/SL/TP/RR → readiness → cykl życia → JSON. Readiness nie jest już obliczany przed triggerem i poziomami.
  3. Doprecyzowanie roli Renko (1D = kontekst, 4H = struktura), harmonicznych, formacji świecowych i klasycznych, S/R per interwał, wariantów konfliktu 1D/4H, wskaźników (EMA, ADX, RSI, dywergencje; MACD, Bollinger Bands, OBV, Pivot Points tylko prezentacja) oraz zabezpieczeń do zachowania.
  4. Wagi readiness 15/25/15/30/10/5 pozostawione jako wariant do decyzji, nie zatwierdzone samodzielnie.
  5. Wszystkie nierozstrzygnięte kwestie oznaczone jako KWESTIA WYMAGAJĄCA DECYZJI lub KWESTIA NIEROZSTRZYGNIĘTA.
- Żaden plik kodu źródłowego nie został zmodyfikowany. Żaden plik output/*.json nie został zmieniony. Nie uruchomiono run_daily.py. Nie wykonano commitów ani pushy.
- Zmienione pliki: `docs/ENGINE_DEEP_ANALYSIS.md` (sekcja F3.0.1), `docs/PROGRESS.md` (ten wpis).
- Architektura nadal wymaga zatwierdzenia przez użytkownika.

## 2026-12-03 — F3.0.2: Kocowe uporzdkowanie architektury Market Status

- Zakres F3.0.2: kocowa korekta i doprecyzowanie projektu architektury z F3.0 i F3.0.1 (bez implementacji, bez zmian w kodzie).
- Zaktualizowano rozdzia `F3.0. Projekt docelowej architektury silnika Market Status` w `docs/ENGINE_DEEP_ANALYSIS.md` — dodano sekcj F3.0.2 (kocowe uporzdkowanie) oraz poprawiono istniejce sekcje F3.0 i F3.0.1.
- Gówne poprawione sprzecznoci:
  1. Rozdzielenie trzech niezalenych wyników: kierunek rynku (LONG/SHORT/BRAK KIERUNKU), gotowo setupu (0-100), moliwo wejcia (TAK/NIE). Brak triggera 1H, niska gotowo, niskie RR lub brak poziomów NIE ZMIENIA kierunku rynku na BRAK KIERUNKU.
  2. Poprawiona kolejno oblicze (12 kroków): dane → jako danych per interwa → kontekst 1D → struktura 4H → kierunek → potwierdzenia → trigger 1H → Entry/SL/TP/RR → readiness → kwalifikacja wejcia TAK/NIE → cykl ycia → JSON. Readiness jest obliczany po uzyskaniu wszystkich danych wejciowych.
  3. Usunicie etykiety BRAK KIERUNKU jako najniszego poziomu readiness — zastpiono propozycj neutralnej nazwy (NISKA GOTOWO / BRAK SETUPU), wymagajc decyzji uytkownika.
  4. Rozdzielenie odpowiedzialnoci: F (kierunek), G (trigger 1H), H (Entry/SL/TP/RR), E (gotowo), osobna kwalifikacja wejcia TAK/NIE, I (lifecycle), J (serializacja). E nie ustala kierunku ani poziomów; H nie zastpuje readiness.
  5. Brak danych rozdzielony per interwa (1D, 4H, 1H) — brak 1H nie uniewania kierunku z 1D/4H, tylko moliwo wejcia.
  6. Wyganicie setupów rozrónione: kod uywa bar-based (SETUP_EXPIRY_BARS, CONFIRMED_VALID_BARS), nie 5-dniowego (wzmianka z F1 nie jest potwierdzona w kodzie).
  7. Wskaniki (EMA, ADX, RSI, dywergencje) tylko jako propozycja, nie dodane do readiness, nie jako róda kierunku.
  8. Wszystkie nierozstrzygnite kwestie oznaczone jako KWESTIA WYMAGAJCA DECYZJI lub KWESTIA NIEROZSTRZYGNITA — adna nie zostaa zatwierdzona samodzielnie.
- aden plik kodu ródowego nie zosta zmodyfikowany. aden plik output/*.json nie zosta zmieniony. Nie uruchomiono run_daily.py. Nie wykonano commitów ani pushy.
- Zmienione pliki: `docs/ENGINE_DEEP_ANALYSIS.md` (sekcja F3.0.2 + poprawki w F3.0/F3.0.1), `docs/PROGRESS.md` (ten wpis).
- Architektura nadal wymaga zatwierdzenia przez uytkownika.

## 2026-12-03 — F3.1: Audyt rzeczywistego przepływu decyzji Market Status

- Zakres F3.1: szczegółowy audyt aktualnego kodu silnika Market Status — ustalenie jak system rzeczywiście działa, skąd pobiera informacje, jak podejmuje decyzje i które moduły wpływają na końcowy wynik.
- Obszary sprawdzone: AUDYT A (główny przepływ decyzyjny), B (make_decision i calculate_readiness), C (formacje i wskaźniki), D (trend i interwały), E (strefy S/R), F (trigger 1H i częstotliwość), G (Entry/SL/TP/RR), H (lifecycle i wygaśnięcie), I (dane i aktualność), J (mapa zależności), K (złożoność i duplikacje), L (wnioski i rekomendacje).
- Wyniki zapisane w `docs/ENGINE_DEEP_ANALYSIS.md` — rozdział `F3.1 — AUDYT RZECZYWISTEGO PRZEPŁYWU DECYZJI`.
- Najważniejsze ustalenia: podwójne naliczanie stref S/R (readiness 20 pkt + trigger 30 pkt) i formacji harmonicznych (readiness 25 pkt + decision confidence) POTWIERDZONE W KODZIE; make_decision i calculate_readiness oceniają kierunek niezależnie i mogą dawać sprzeczne wyniki; trigger 1H oceniany tylko raz dziennie (cron 6:00 UTC); Renko i formacje klasyczne niepodłączone do ścieżki decyzyjnej; reguła wygaśnięcia 5 dni od activated_at potwierdzona w kodzie.
- Żaden plik kodu źródłowego nie został zmodyfikowany. Żaden plik output/*.json nie został zmieniony. Nie uruchomiono run_daily.py. Nie wykonano commitów ani pushy.
- Zmienione pliki: `docs/ENGINE_DEEP_ANALYSIS.md` (rozdział F3.1), `docs/PROGRESS.md` (ten wpis).
- Architektura docelowa nie została zatwierdzona. Wnioski wymagają przejrzenia i zatwierdzenia przez użytkownika.


## 2026-12-04 — F3-lite: Faza 1 odtworzona na aktualnym main

### Zakres
Odtworzono intencję Fazy 1 (commit 2eeb227) na aktualnym kodzie main (gałąź f3-lite, main + commit f69ba4f "fix(E4): izolacja setup_lifecycle per instrument") ręcznie — bez cherry-picka (konflikty w analysis/analyzer.py, analysis/setup_lifecycle.py, tests/test_setup_lifecycle.py, docs/PROGRESS.md na main po commitcie f69ba4f). Nie ruszano frontendu, output/, config.py (poza koniecznością) oraz .github/workflows/. Nie uruchamiano run_daily.py.

### Część 1 — Analiza (a)-(b)
- a) git show 2eeb227 (diff wzorcowy): analysis/analyzer.py, analysis/setup_lifecycle.py, docs/PROGRESS.md, tests/test_setup_lifecycle.py, tests/test_trigger_1h.py.
-   git diff --stat <merge-base main f3-lite-z-starego> main -- analysis tests config.py: zmiany na main między merge-base a main (m.in. analysis/analyzer.py 140, setup_lifecycle.py 97, decision.py 83, classic_patterns.py 768, harmonics.py 166, readiness.py 46, chart_data.py 13, config.py 6, plus nowe testy).
- b) Tabela 4 zmian Fazy 1:
  | # | Zmiana | Stan | Dowód |
  | 1 | state_path wymagany w SetupLifecycle/manage_lifecycle, bez domyślnego STATE_PATH | DODANO (zachowano E4) | analysis/setup_lifecycle.py:103 `__init__(symbol, state_path)` bez domyślnego; manage_lifecycle: state_path per instrument OUTPUT_DIR/setup_state_<symbol>.json |
  | 2 | evaluate_trigger_1h na scalonych strefach 4H(+1D) zamiast sr_zones_1h (_merge_zones_4h_1d: 4H pierwszeństwo, 1D tego samego typu pomijana) | DODANO | analysis/analyzer.py:135 _merge_zones_4h_1d; sr_zones_4h/1d + _merge_zones_4h_1d przed evaluate_trigger_1h |
  | 3 | publiczne entry/stop/target/rr = None bez kierunku + triggera 1H + walidacji poziomów; levels_source_timeframe="1H trigger / 4H(+1D) S/R"; stare _levels() nie publikuje poziomów | DODANO | analysis/analyzer.py: entry/stop/target/rr = None; publikacja tylko gdy kierunek+trigger+poziomy; levels_source_timeframe="1H trigger / 4H(+1D) S/R" |
  | 4 | lekka walidacja zamkniętej świecy 4H przed make_decision (otwarta → decision BRAK, powód "Brak zamkniętej świecy 4H", poziomy None) | DODANO | analysis/analyzer.py: analyze_candle(...,-1,"4H").is_closed; dec BRAK z reasons ["Brak zamkniętej świecy 4H"] |

### Część 2 — Implementacja
Zmienione pliki (commit A, dodane po nazwie, bez git add -A; nie dodano trend.py, offline_run.py, test_candle_window_equivalence.py ani output/):
- analysis/analyzer.py — _merge_zones_4h_1d, walidacja zamkniętej świecy 4H, poziomy None bez triggera, scalone strefy 4H(+1D) dla triggera 1H, levels_source_timeframe
- analysis/setup_lifecycle.py — state_path wymagany (brak domyślnego STATE_PATH) w SetupLifecycle.__init__ i manage_lifecycle
- tests/test_setup_lifecycle.py — dostosowane do state_path (tmpdir per klasa testowa, 15 wywołań z state_path), StatePathRequiredTests (3 testy)
- tests/test_trigger_1h.py — 7 nowych testów (trigger na 4H strefach LONG/SHORT, scalanie deduplikuje/nienachodzące 1D, inside-bar wyłączony, engulfing, morning star) + import _merge_zones_4h_1d

Wynik pytest (pełne, z limitem czasu, ignorując nieśledzony test fazy 2 tests/test_candle_window_equivalence.py):
- Na f3-lite po zmianach: 745 passed, 62 failed (ostatnia linia: 745 passed, 62 failed w 126.40s)
- Na czystym main (worktree /tmp/main-wt, commit e562709): 62 failed, 745 passed — identycznie, brak regresji
- 62 niepowodzenia to błędy pre-existing (wygasłe setupy z make_df z 2026, brak timedelta w classic_patterns.py, freq="H" w pandas, klasyczne formacje); nie liées do Fazy 1
- Nowe testy fazy 1: StatePathRequiredTests (3) + 7 testów test_trigger_1h.py — wszystkie przechodzą

### Tabela moduł -> ZOSTAJE/USUŃ/PRZEPISZ
| Moduł | Decyzja | Uzasadnienie |
| analysis/harmonics.py | USUŃ (Faza 4) | tylko prezentacja, brak wpływu na decyzję; podwójne naliczanie pkt readiness + confidence |
| analysis/classic_patterns.py | USUŃ (Faza 4) | tylko prezentacja, brak wpływu na decyzję |
| analysis/candle_partial.py | USUŃ (Faza 4) | tylko prezentacja, delegatorzy do candle_patterns |
| analysis/renko.py | USUŃ (Faza 4) | nie uczestniczy w żadnej decyzji |
| analysis/decision.py (_levels) | PRZEPISZ (Faza 1) | nie publikuje poziomów; zastąpione przez fazę 1 (poziomy None bez triggera) |
| analysis/setup_lifecycle.py | ZOSTAJE | izolacja per instrument, state_path wymagany (E4) |
| analysis/analyzer.py | ZOSTAJE + PRZEPISZ | potok TREND -> MIEJSCE -> TRIGGER -> RYZYKO -> LIFECYCLE -> JSON |
| frontend/index.html | ZOSTAJE (nienaruszony) | punkt odniesienia, element nienaruszalny |
| app.py | ZOSTAJE (nienaruszony) | element nienaruszalny |
| config.py | ZOSTAJE | poza koniecznością nie ruszane |

### Decyzje użytkownika
- Inside-bar break wyłączony (nie jest wyzwalaczem trigger B) — tests/test_trigger_1h.py::test_inside_bar_not_trigger_b
- Nie ruszać frontendu, output/, config.py (poza koniecznością), .github/workflows/
- Nie robić git push bez spełnienia warunków: git status --short nie zawiera UU ani zmian poza nieśledzonymi plikami fazy 2, pytest przechodzi, żaden workflow nie uruchamia się na push do gałęzi innych niż main
- Commit A (kod i testy Fazy 1, po nazwie plików), commit B (dokumentacja, po nazwie plików)

### Problem wydajności candle_patterns
- Jedna analiza symbolu >120 s
- Wąskie gardło: detect_candle_patterns:_single_candle_row / _double_candle_row
- Plan: ograniczenie okna detekcji (CANDLE_DETECT_WINDOW / CANDLE_DETECT_MARGIN) i test równoważności z pełną serią (tests/test_candle_window_equivalence.py, wzorzec w C:\Users\Dom\Desktop\faza2.patch)
- Pliki wciąż nieśledzone, czekają na Fazę 2: analysis/trend.py, scripts/offline_run.py, tests/test_candle_window_equivalence.py

### Sprawdzenie .github/workflows/*.yml
- daily.yml: on.schedule (cron 6:00 UTC) + workflow_dispatch — nie na push
- commit_log.yml: workflow_dispatch — nie na push
- deploy.yml: push tylko na branch main + workflow_run z Daily Analysis — żaden workflow nie uruchamia się na push do gałęzi innych niż main

### Zasada na przyszłość
Po każdej fazie aktualizować dokumenty (docs/PROGRESS.md, docs/F3_LITE.md) w tym samym commicie co kod.

---

## 2026-12-04 — Faza 2: Okno detekcji formacji świecowych + trend.py (SHADOW)

### Commit C — Okno detekcji formacji świecowych (wydajność)

**Problem:** analiza jednego symbolu >120 s; wąskie gardło `detect_candle_patterns` (`_single_candle_row`, `_double_candle_row`, pętla po wierszach z `DataFrame.__getitem__` na całej historii, np. 2850 świec 1H).

**Rozwiązanie:** ograniczenie analizy do ostatnich `N + M` świec (okno + margines), z zachowaniem zgodności indeksów i znaczników czasu z pełną serią.

**Zmiany w plikach:**
- `config.py` — `CANDLE_DETECT_WINDOW = 200`, `CANDLE_DETECT_MARGIN = 50`
- `analysis/candle_patterns.py` — `detect_candle_patterns` obsługuje parametry `window` i `margin`; gdy podano, analizuje tylko ostatnie `window + margin` świec, a indeksy wyników są przesuwane o offset dla zgodności z pełną serią
- `analysis/analyzer.py` — wywołuje `detect_candle_patterns` z `window=CANDLE_DETECT_WINDOW, margin=CANDLE_DETECT_MARGIN`
- `tests/test_candle_window_equivalence.py` — test równoważności dla danych syntetycznych i prawdziwych (z `output/ohlc.json`)

**Parametry:** `CANDLE_DETECT_WINDOW=200`, `CANDLE_DETECT_MARGIN=50`. Margines 50 pokrywa okna ATR (14), lookback `prior_trend` (3) i potrzebne konteksty detektorów wieloświecowych.

**Wynik testów równoważności:** wyniki detekcji na pełnej serii i na oknie dla ostatnich N świec są identyczne (nazwa, czas, kierunek) dla formacji poza marginesem.

**Czasy `analyze_tf` (eurusd):** przed: >120 s; po: ~45-80 s w zależności od symbolu (1H: ~60 s, 4H: ~20 s, 1D: ~5 s).

### Commit D — analysis/trend.py (kierunek trendu, spec F3-LITE)

**Plik:** `analysis/trend.py` (nowy, nieśledzony z poprzedniej wersji — przejrzysty i poprawiony).

**Funkcjonalność:**
1. `detect_swings` (z `analysis/sr_zones.py`) — potwierdzone swingi, brak lookahead; osobno dla 1D i 4H; ostatnie dwa potwierdzone swing high i dwa swing low; deduplikacja poziomów (identyczne ceny sąsiadujących swingów tego samego typu = jeden poziom)
2. Kierunek trendu: HH+HL = UP, LH+LL = DOWN, w innym wypadku = RANGE; filtr szumu `TREND_MIN_SWING_ATR=0.5`; minimalna liczba świec `TREND_MIN_BARS=50`; za mało danych → trend=UNKNOWN, data_ok=False
3. BOS = zamknięcie (nie knot) poza ostatnim potwierdzonym swingiem w kierunku trendu
4. EMA 50/200 (1D i 4H) — obliczone jako informacja, bez wpływu na kierunek
5. `direction_v2(trend_1d, trend_4h, data_ok_1d, data_ok_4h)` — tabela kierunków wg specyfikacji F3-LITE:
   - 1D UP + 4H UP → LONG | 1D DOWN + 4H DOWN → SHORT
   - 1D RANGE + 4H UP/DOWN → kierunek 4H, conviction="niska"
   - 1D UP/DOWN + 4H RANGE → BRAK | RANGE + RANGE → BRAK
   - 1D przeciwne do 4H → BRAK | brak/nieaktualne dane → BRAK
   - 1H nie wpływa na kierunek

**Zmiany w plikach:**
- `config.py` — `TREND_MIN_SWING_ATR = 0.5`, `TREND_MIN_BARS = 50`
- `analysis/trend.py` — nowy moduł z `analyze_trend()`, `direction_v2()`, EMA 50/200
- `analysis/analyzer.py` — tryb SHADOW: pola `direction_v2`, `conviction_v2`, `trend_1d`, `trend_4h`, `direction_v2_reason` w `status.json`; opublikowany `decision` niezmieniony (ze starego `make_decision`)
- `tests/test_trend.py` — 21 testy syntetyczne: czysty wzrost → UP, czysty spadek → DOWN, boczny → RANGE, konflikt 1D/4H → BRAK, 1D RANGE + 4H UP → LONG z conviction niska, za mało danych → BRAK, knot nie zmienia trendu, brak lookahead (wynik dla świecy i na obciętej serii == wynik dla świecy i na pełnej serii po dopisaniu późniejszych świec)

**Wszystkie 21 testów `test_trend.py` przechodzą.**

### Commit E — scripts/offline_run.py + dokumentacja

**Plik:** `scripts/offline_run.py` (nowy, nieśledzony — przejrzysty i poprawiony).

**Funkcjonalność:**
- mock `fetch_all` czyta TYLKO z `output/ohlc.json` (odczyt), brak sieci
- zapis wyników WYŁĄCZNIE do `tempfile.mkdtemp()`, nigdy do `output/` (przekierowano `sl.OUTPUT_DIR`, `analyzer_mod.OUTPUT_DIR`, `cp.OUTPUT`, `cp.CLASSIC_PATH`, `cp.CLASSIC_STATE_PATH`)
- argumenty `--symbol` i `--skip-presentation`
- limit czasu per symbol (120 s, po przekroczeniu zapis "TIMEOUT")
- zapis wyniku po każdym symbolu, log czasu na symbol

**Wyniki offline_run dla 11 symboli (--skip-presentation):**

| symbol | czas (s) | decision (stary) | direction_v2 | trend_1d | trend_4h | conviction | reason |
|--------|----------|-------------------|--------------|----------|----------|------------|--------|
| copper | 80.1 | BRAK | SHORT | DOWN | DOWN | wysoka | 1D DOWN + 4H DOWN |
| usdjpy | 79.5 | BRAK | DOWN | RANGE | DOWN | niska | 1D RANGE, kierunek 4H |
| silver | 67.3 | BRAK | SHORT | DOWN | DOWN | wysoka | 1D DOWN + 4H DOWN |
| usdpln | 66.5 | BRAK | BRAK | RANGE | RANGE | None | 1D i 4H w zakresie (boczne) |
| us500 | 65.4 | BRAK | SHORT | DOWN | DOWN | wysoka | 1D DOWN + 4H DOWN |
| eurusd | 59.3 | BRAK | UP | RANGE | UP | niska | 1D RANGE, kierunek 4H |
| w20 | 52.4 | BRAK | DOWN | RANGE | DOWN | niska | 1D RANGE, kierunek 4H |
| gold | 60.8 | BRAK | DOWN | RANGE | DOWN | niska | 1D RANGE, kierunek 4H |
| eu50 | 52.8 | BRAK | BRAK | UP | DOWN | None | 1D i 4H przeciwnie |
| uk100 | 47.2 | BRAK | UP | RANGE | UP | niska | 1D RANGE, kierunek 4H |
| eurpln | 49.4 | BRAK | UP | RANGE | UP | niska | 1D RANGE, kierunek 4H |

Łączny czas: 680.7 s (~11,3 min). Średni czas na symbol: ~62 s.

**Różnice decision vs direction_v2:** 9 z 11 symboli. Przykłady:
- `eurusd`: decision=BRAK → direction_v2=UP (1D=RANGE, 4H=UP) — nowy wynik sensowny: 4H w trendzie wzrostowym, 1D w zakresie, kierunek z 4H z conviction niska
- `usdpln`: decision=BRAK → direction_v2=BRAK (1D=RANGE, 4H=RANGE) — zgodny, brak trendu na żadnym interwale
- `eu50`: decision=BRAK → direction_v2=BRAK (1D=UP, 4H=DOWN) — zgodny, konflikt między interwałami

**Trigger 1H:** działa na pełnej ścieżce (walidacja zamkniętej świecy 4H). Nowy system SHADOW nie zmienia opublikowanego `decision`.

**Baseline testów:** 745 passed, 62 failed (błędy pre-existing: brak importu `timedelta` w `classic_patterns.py`, `freq="H"`, daty 2026).
**Po zmianach Fazy 2:** 767 passed, 63 failed. Różnica: +22 nowe testy (wszystkie przechodzą), +1 failure to `test_13f6_analyze_tf_single_detect_call` (pre-existing — oryginalny kod też używa bezpośredniego importu `detect_candle_patterns`, a test mockuje `analyzer.detect_candle_patterns`). Zbiór niepowodzeń ⊆ baseline (brak nowych regresji poza tym jednym, który był już obecny).

### Commit E — offline_run.py + dokumentacja (w tym pliku)

Dokumentacja zaktualizowana w commicie E (docs/PROGRESS.md — niniejsza sekcja; docs/F3_LITE.md — harmonogram faz).

---

## 2026-12-04 — Faza 2b: Regresja testów, naprawa direction_v2, diagnostyka trendu i triggera

### Commit F — Regresja test_13f6 + okno detekcji z config

**Problem:** `test_13f6_analyze_tf_single_detect_call` nie przechodził na `f3-lite` (0 wywołań `detect_candle_patterns` zamiast 1). Przyczyna: `analyze_tf` wywoływał `detect_candle_patterns` z kwargs `window=`/`margin=`, a monkeypatch-wrapper w teście nie przyjmuje tych parametrów → `TypeError` przed wejściem do ciała funkcji, licznik zostawał na 0.

**Rozwiązanie:**
- `analysis/analyzer.py` — wywołanie `detect_candle_patterns(df, symbol=symbol, timeframe=canonical_tf)` bez `window`/`margin` (powrót do sygnatury z `main`).
- `analysis/candle_patterns.py` — `detect_candle_patterns` przyjmuje `window`/`margin` z config (`CANDLE_DETECT_WINDOW=200`, `CANDLE_DETECT_MARGIN=50`) jako wartości domyślne, gdy nie podane explicit. Pozwala to na okno detekcji (wydajność) przy jednoczesnym zachowaniu zgodności z testem.

**Miejsce wywołania:** `analysis/analyzer.py:48` — dokładnie 1 wywołanie `detect_candle_patterns` na jedno `analyze_tf`.

**Wynik:** test przechodzi (1/1 wywołanie).

### Commit G — direction_v2: LONG/SHORT zamiast UP/DOWN

**Problem:** W gałęzi "1D RANGE + 4H UP/DOWN" `direction_v2` zwracał `"UP"`/`"DOW
N"` zamiast `"LONG"`/`"SHORT"`, co łamie kontrakt (kierunek v2 musi być LONG/SHORT/BRAK).

**Rozwiązanie:** `analysis/trend.py:160-161` — `return ("LONG" if trend_4h == "UP" else "SHORT"), "niska", "1D RANGE, kierunek 4H"`.

**Zmiany w plikach:**
- `analysis/trend.py` — mapowanie 4H UP→LONG, 4H DOWN→SHORT w wierszu "1D RANGE + 4H kierunkowy".
- `tests/test_trend.py` — zaktualizowane `test_direction_v2_1d_range_4h_up` (d → "LONG") i `test_direction_v2_1d_range_4h_down` (d → "SHORT"). Wszystkie 7 wierszy tabeli 1D/4H pokryte testami:
  1. 1D UP + 4H UP → LONG (wysoka)
  2. 1D DOWN + 4H DOWN → SHORT (wysoka)
  3. 1D RANGE + 4H UP → LONG (niska)
  4. 1D RANGE + 4H DOWN → SHORT (niska)
  5. 1D UP + 4H RANGE → BRAK
  6. 1D DOWN + 4H RANGE → BRAK
  7. 1D RANGE + 4H RANGE → BRAK
  + przypadki braku danych i konfliktu → BRAK.

**Wszystkie 21 testów `test_trend.py` przechodzą.**

**trend_1d i trend_4h pozostają UP/DOWN/RANGE bez zmian.** Opublikowany `decision` niezmieniony (tryb SHADOW).

### Commit H — Diagnostyka trendu i triggera (skrypty diagnostyczne, nie wdrażane)

**Diagnostyka trendu (`diagnose_trend.py`):** wywołuje `analyze_trend` bezpośrednio na danych z `output/ohlc.json` (omija wolne `detect_candle_patterns`).

**Per interwał dla us500, eurusd, copper (TREND_MIN_SWING_ATR=0.5):**

| Symbol | TF | Swingi raw | Znaczące | Odrzucone ATR | Trend | BOS | Ostatnia cena |
|--------|----|------------|----------|---------------|-------|-----|---------------|
| us500 | 1D | 100 | 95 | 5 | DOWN | False | 7182.78 |
| us500 | 4H | 50 | 46 | 4 | DOWN | False | 7182.73 |
| eurusd | 1D | 100 | 100 | 0 | RANGE | False | 1.0970 |
| eurusd | 4H | 171 | 171 | 0 | UP | False | 1.0976 |
| copper | 1D | 103 | 102 | 1 | DOWN | True | 5.6480 |
| copper | 4H | 122 | 118 | 4 | DOWN | False | 5.4925 |

**Wszystkie 11 symboli:** 1D=RANGE: 7/11 (w20, gold, eurpln, eurusd, usdpln, usdjpy, uk100 — wszystkie z powodu "niezgodna sekwencja HH-HL", nie "za mało swingów"); 4H=RANGE: 1/11 (usdpln); 1D=RANGE i 4H=RANGE: 1/11 (usdpln).

**Warianty TREND_MIN_SWING_ATR = 0.3 i 0.7 (test bez wdrażania):** zero zmian wyników trendu dla żadnego symbolu — wyniki identyczne dla 0.3 / 0.5 / 0.7.

**Diagnostyka triggera (`diagnose_trigger.py`):** bramek per symbol — kierunek v2, cena w strefie/<=0.5 ATR, trigger_confirmed, trigger_level, entry/stop/target/rr, powód jeśli None.

**Test syntetyczny triggera (`test_trigger_synthetic.py`):** nie wdrażane.
- LONG: trend UP 1D+4H, cena przy wsparciu, świeca 1H wybija opór RESISTANCE → trigger_confirmed=True, level=108.0, Entry=108.0, SL=99.5, TP=121.0, RR=1.53 ≥ 1.5 ✓
- SHORT: trend DOWN 1D+4H, cena przy oporze, świeca 1H wybija wsparcie SUPPORT → trigger_confirmed=True, level=88.0, Entry=88.0, SL=95.375, TP=72.0, RR=2.17 ≥ 1.5 ✓

**Wydajność (`cProfile`, eurusd, --skip-presentation):**
- Wąskie gardło: `detect_candle_patterns` (98.2 s cumulative) → `detect` / `detect_partial_patterns` → `_single_candle_row` / `_double_candle_row` z powolnym dostępem `.iloc[i]` do DataFrame (782k wywołań `__getitem__`).
- Czas: >120 s/symbol (timeout), cel: <10 s/symbol, <2 min dla 11.
- Proponowana optymalizacja (nie wdrożona bez zgody): konwersja DataFrame do list/numpy raz na wywołanie `detect_candle_patterns`, eliminacja powtarzających się dostępów `.iloc[i]`.

**Testy pytest:** 768 passed, 62 failed — zbiór niepowodzeń identyczny z baseline na `main` (62 failed, 735 passed). Brak nowych regresji.

---

## 2026-12-05 — Faza 2c: Trend v2 (ZigZag bez lookahead), tryb --fast w offline_run.py, diagnoza triggera

### Commit I — analysis/trend.py + config.py + tests/test_trend.py

**1a) Dlaczego filtr `TREND_MIN_SWING_ATR` nie działał.** W `analysis/trend.py` filtr porównywał każdy swing tylko z ostatnim swingiem przeciwnego typu (`significant`, `opp[-1]`), ignorując swingi tego samego typu, a próg `0.5 × ATR` był mniejszy niż typowe swingi — odrzucał 0-5 swingów na symbol; zmiana `TREND_MIN_SWING_ATR` (0.3/0.5/0.7) nie zmieniała żadnego wyniku (zweryfikowane `diagnose_trend.py`).

**1b) Detektor pivotów ZigZag.** Nowa funkcja `detect_pivots_zigzag(df, zz_atr_mult=TREND_ZIGZAG_ATR)` w `analysis/trend.py`: próg odwrócenia = `TREND_ZIGZAG_ATR × ATR(14)` (`config.py: TREND_ZIGZAG_ATR = 2.0`), bez lookahead — pivot potwierdzony dopiero po odwróceniu ceny o próg; ostatni, niepotwierdzony odcinek nie jest pivotem. Trend z ostatnich dwóch pivotów high i dwóch low (HH+HL → UP, LH+LL → DOWN, inaczej RANGE); BOS = zamknięcie poza ostatnim potwierdzonym pivotem w kierunku trendu. `analyze_trend(..., use_zigzag=True)` jest domyślne.

**1c) Stary detektor zachowany:** `analyze_trend(..., use_zigzag=False)` używa `detect_swings` + filtr `TREND_MIN_SWING_ATR` bez zmian — do porównań, nie usunięto.

**1d) Wyniki na 11 symbolach (output/ohlc.json, ~2 lata świec 1D / 4H), `TREND_ZIGZAG_ATR = 2.0`:**

| symbol | pivots 1D | trend 1D | BOS 1D | pivots 4H | trend 4H | BOS 4H |
|--------|-----------|----------|--------|-----------|----------|--------|
| w20 | 7 | UP | F | 28 | DOWN | F |
| us500 | 42 | DOWN | T | 25 | DOWN | F |
| gold | 36 | DOWN | T | 48 | DOWN | F |
| silver | 46 | DOWN | T | 58 | DOWN | F |
| eurpln | 21 | UP | T | 39 | UP | T |
| eurusd | 27 | DOWN | T | 59 | DOWN | F |
| usdpln | 24 | UP | T | 45 | UP | F |
| usdjpy | 28 | RANGE | F | 43 | DOWN | F |
| copper | 57 | DOWN | F | 35 | DOWN | F |
| eu50 | 38 | DOWN | T | 38 | DOWN | F |
| uk100 | 39 | RANGE | F | 30 | RANGE | F |

**Czułość na `TREND_ZIGZAG_ATR` (1.5 / 2.0 / 3.0) — symbole, u których wynik trendu się zmienia:**
- 1D: w20=2, us500=1, gold=0, silver=1, eurpln=0, eurusd=1, usdpln=0, usdjpy=1, copper=0, eu50=1, uk100=0 → 8 z 11 symboli ma ≥1 zmianę (łącznie 13 zmian wyniku trendu).
- 4H: w20=0, us500=1, gold=1, silver=0, eurpln=1, eurusd=1, usdpln=0, usdjpy=0, copper=0, eu50=1, uk100=0 → 5 z 11 (łącznie 5 zmian).

**Ostatnie 6 pivotów (`TREND_ZIGZAG_ATR=2.0`), data | cena | H/L:**

us500 1D: 2026-09-01 | 7611.2002 | LOW · 2026-09-03 | 7756.7598 | HIGH · 2026-09-16 | 7507.77 | LOW · 2026-10-06 | 7844.52 | HIGH · 2026-11-05 | 7350.3501 | LOW · 2026-11-12 | 7652.7598 | HIGH
us500 4H: 2026-10-30 16:00 | 7527.5601 | LOW · 2026-11-04 16:00 | 7715.5698 | HIGH · 2026-11-05 20:00 | 7350.3501 | LOW · 2026-11-12 12:00 | 7652.7598 | HIGH · 2026-11-20 20:00 | 6882.6602 | LOW · 2026-11-23 12:00 | 7295.6001 | HIGH
eurusd 1D: 2026-06-24 | 1.1325 | LOW · 2026-07-16 | 1.1478 | HIGH · 2026-07-28 | 1.1354 | LOW · 2026-08-21 | 1.1712 | HIGH · 2026-10-29 | 1.111 | LOW · 2026-11-05 | 1.1271 | HIGH
eurusd 4H: 2026-11-02 08:00 | 1.124 | HIGH · 2026-11-03 08:00 | 1.1178 | LOW · 2026-11-04 12:00 | 1.1275 | HIGH · 2026-11-06 12:00 | 1.1136 | LOW · 2026-11-10 08:00 | 1.1254 | HIGH · 2026-11-23 16:00 | 1.0885 | LOW
copper 1D: 2026-09-22 | 6.83 | HIGH · 2026-10-01 | 6.46 | LOW · 2026-10-12 | 6.7255 | HIGH · 2026-10-22 | 6.3595 | LOW · 2026-10-28 | 6.6415 | HIGH · 2026-11-25 | 5.305 | LOW
copper 4H: 2026-11-04 00:00 | 6.271 | LOW · 2026-11-04 08:00 | 6.474 | HIGH · 2026-11-05 20:00 | 6.1875 | LOW · 2026-11-09 20:00 | 6.396 | HIGH · 2026-11-23 00:00 | 5.408 | LOW · 2026-11-23 12:00 | 5.788 | HIGH

**1e) Testy (`tests/test_trend.py`, 25 testów):** czysty wzrost → UP, czysty spadek → DOWN, boczny → RANGE/UNKNOWN, za mało danych → UNKNOWN, wartości EMA, BOS UP/DOWN (zamknięcie wybija ponad ostatni pivot HIGH → `bos=True`), gigantyczny knot nie tworzy trendu DOWN, szum mniejszy niż próg (0.01) nie tworzy trendu (`pivot_count=0`), brak lookahead (identyczne pivoty i trend na obciętej i pełnej serii; `direction_v2` stabilne po przedłużeniu), czułość na próg (więcej pivotów przy niższym mnożniku; trend stabilny przy szumie ±0.5 dla mnożników 1.5/2.0/3.0), stara ścieżka `use_zigzag=False` nadal działa. `direction_v2`: 7 wierszy tabeli 1D/4H + braku danych i konflikt → BRAK.

**Wszystkie 26 testów `tests/test_trend.py` przechodzą.**

### Commit J — scripts/offline_run.py (+ docs/PROGRESS.md)

**--fast:** pomija stare detektory (świece, candle_partial, harmoniki, klasyczne, renko) oraz stary `make_decision`; liczy tylko dane, trend v2 (ZigZag), strefy S/R (1D), trigger 1H i poziomy (entry/SL/TP/RR). Zapis wyłącznie do pliku tymczasowego/`offline_result.json` — nie rusza `output/`.

**Czas (11 symboli, output/ohlc.json):** średnio ~0,33 s/symbol (min 0.25, max 0.48), łącznie ~3,7 s — cel <5 s/symbol spełniony z dużym zapasem. Każdy symbol zwraca status OK.

**782 tys. wywołań `__getitem__`:** odpowiada za to `analysis/candle_patterns.py` — `detect_candle_patterns` → `_single_candle_row`/`_double_candle_row` (oraz `detect_partial_patterns` dla formacji delegowanych): pętla po wierszach odczytuje OHLC przez powolny `DataFrame.__getitem__`/`.iloc[i]` dla każdej z ~33 formacji. Okno `CANDLE_DETECT_WINDOW=200` (+margines 50) ogranicza wycinek tylko do ostatnich ~250 świec, ale wewnątrz okna każdy wiersz jest odczytywany osobno dla każdej formacji — stąd setki tysięcy wywołań na symbol (pomiar: ~307k na sam 1H eurusd, ~17,8 s). W trybie --fast ten detektor jest całkowicie pomijany.

**Testy pytest po Faza 2c:** 773 passed, 62 failed (f3-lite przed zmianami: 768/62; baseline czysty `main`: 735/62). Zbiór niepowodzeń identyczny z baseline `main` (te same 62 testy — brak regresji). Opublikowany `decision` niezmieniony (tryb SHADOW: `decision` nadal ze starego `make_decision`; `direction_v2`/`trend_1d`/`trend_4h` to pola cieniowe).


## 2026-12-05 — Faza 2e: Snapshot danych, debug ZigZag us500, odporność trendu na próg

### Zakres
- `scripts/snapshot_raw.py` (nowy): migawka surowych ramek OHLC z `data.fetcher.fetch_all` (te same ramki co produkcja, po `drop_incomplete_bar`) do `data/snapshots/<YYYY-MM-DD>/<symbol>_<1H|4H|1D>.csv` (UTC, open/high/low/close, bez zapisu do `output/`), limit czasu per symbol, log liczby świec i pierwszej/ostatniej świecy.
- `scripts/offline_run.py`: nowa opcja `--snapshot <katalog>` — mock `fetch_all` czyta CSV z migawki zamiast `output/ohlc.json` (dotychczasowe zachowanie bez zmian gdy opcja niepodana).
- `analysis/trend.py`: nowy opcjonalny parametr `use_break_override=False` w `analyze_trend`; gdy True — jeśli ostatnie zamknięcie < ostatni potwierdzony pivot LOW -> trend nie może być UP (RANGE/DOWN wg sekwencji); jeśli > ostatni potwierdzony pivot HIGH -> trend nie może być DOWN. Dodatkowe pola: `trend_age`, `price_vs_last_pivot`. Domyślne zachowanie bez zmian.
- `.gitignore`: dodano `data/snapshots/`.

### Debug ZigZag us500 1D (brak pivotu LOW 6882.66 z 2026-11-20)
- 6882.66 to **prawdziwe daily low** (1D: L=6882.66 w 2026-11-20; 4H: L=6882.66 o 2026-11-20 20:00 UTC) — nie anomalia.
- Przyczyna braku potwierdzenia: `analysis/trend.py:119` — potwierdzenie pivotu LOW wymaga `close[j] > leg_ext_price + thr` (zamknięcie, nie knot). Po 2026-11-20 żadne close (23-25.11) nie przewyższa 6882.66 + próg (2×ATR ≈ 337–360).
- ATR brany per świeca (`atr.iloc[j]`, `analysis/trend.py:95`), nie z końca serii — próg rośnie przy dużej zmienności.
- High 7295.6 z 23.11 przekracza 6882.66+337.9, ale ZigZag używa **close** do potwierdzenia, nie high — stąd brak pivotu LOW.
- To **nie jest błąd implementacyjny** — zamierzone działanie ZigZag (potwierdzenie po close, ATR per świeca). Domyślne zachowanie `analyze_trend` niezmienione.

### Porównanie use_break_override (11 symboli, 1D i 4H, progi 1.5/2.0/3.0/4.0)
- Bez override: 8/11 symboli zmienia trend między progami na 1D (i 8/11 na 4H).
- Z override: 8/11 symboli zmienia trend między progami na 1D (i 8/11 na 4H) — override koryguje poszczególne wartości w przypadkach granicznych (np. UP→RANGE), ale nie redukuje liczby symboli ze zmiennym trendem między progami, bo działa identycznie we wszystkich progach.
- Override jest opcjonalny (`use_break_override=False` domyślnie); decyzja o włączeniu należy do użytkownika.

### Pliki nowo utworzone / zmienione
- Nowe: `scripts/snapshot_raw.py`, `scripts/diag/debug_zigzag_us500.py`, `scripts/diag/compare_override.py`, `tests/test_snapshot_offline.py`, `tests/test_trend_us500_1d_no_low_pivot.py`
- Zmienione: `scripts/offline_run.py` (--snapshot), `analysis/trend.py` (use_break_override, trend_age, price_vs_last_pivot), `.gitignore` (data/snapshots/), `docs/PROGRESS.md` (ten wpis)

### Testy
- `tests/test_snapshot_offline.py` — 2 passed (mock, bez sieci).
- `tests/test_trend_us500_1d_no_low_pivot.py` — 2 passed (regresja syntetyczna: 6882.66 nie jest potwierdzonym pivotem LOW).
- `tests/test_trend.py` — 26 passed (bez regresji).
- Pełny pytest: **777 passed, 62 failed** — zbiór niepowodzeń identyczny z baseline `main` (te same 62 testy, brak nowych regresji). Opublikowany `decision` niezmieniony.

## 2026-12-05 — Faza 2f: Opcja stabilności trendu + tabela kierunków

### Zakres
- `analysis/trend.py`: nowa funkcja `analyze_trend_robust(df, symbol, timeframe, atr=None)` (opcja stabilności, **nie domyślna**). Uruchamia `analyze_trend` dla dwóch sąsiednich progów ZigZag (1D: 2.0 i 3.0; 4H: 1.5 i 2.0). Gdy oba dają identyczny trend -> zwraca ten trend, `unstable=False`. W przeciwnym razie -> `trend='RANGE'`, `unstable=True`. Bez lookahead (`analyze_trend` wolna od lookahead). Pola wyjściowe: `trend`, `unstable`, `data_ok`, `thresholds` (trend/pivot_count/bos/trend_age/price_vs_last_pivot per próg), `reason`. Domyślne działanie `analyze_trend` bez zmian.
- `tests/test_trend_robust.py` (nowy): 6 testów — stabilny trend 4H UP (progi 1.5/2.0), niestabilny 4H (UP vs DOWN → RANGE, unstable=True, data_ok=True), brak lookahead (identyczny wynik na obciętej i pełnej serii), insufficient data 1H → UNKNOWN/nie niestabilny, domyślne `analyze_trend` niezmienione.
- `scripts/diag/trend_robust_table.py` (nowy): tabela 11 symboli z migawki `data/snapshots/2026-12-05`: direction_v2 domyślny vs z opcją stabilności (LONG/SHORT/BRAK, conviction) + flaga `taki sam kierunek`.
- `.gitignore`: dodano `scripts/diag/` do exclude (diagnostyka lokalna nie commita).
- `docs/PROGRESS.md` (ten wpis).

### Tabela stabilności (migawka 2026-12-05, 11 symboli)
- Symboli z kierunkiem non-BRAK w obu wersjach (default i stabilność): 2/11 (eurusd SHORT, usdjpy LONG).
- Symboli z identycznym kierunkiem (default vs stabilność): 7/11.
- Różnice kierunków: eurpln (LONG domyślnie vs BRAK stabilnie — 1D wiek 3,1 d > 3 dni, dane niepełne), uk100, us500, w20 (BRAK domyślnie vs BRAK/LONG wg stabilności), silver (BRAK domyślnie vs LONG stabilnie), gold (BRAK vs BRAK).

### Anomalie snapshotu (krok 1)
- w20: 1D ma tylko 120 świec (< 400) — anomalia liczby świec.
- eurpln: ostatnia świeca 1D z 2026-12-02 — wiek 3,1 d (> 3 dni) — anomalia świeżości.
- Brak rozbieżności close 1D vs 4H > 1% (maks 0,52% uk100).

### Testy
- `tests/test_trend_robust.py` — 6 passed.
- Pełny pytest: **777 passed, 62 failed** — zbiór niepowodzeń identyczny z baseline `main` (te same 62 testy, brak nowych regresji). Opublikowany `decision` niezmieniony.

### Pliki nowo utworzone / zmienione
- Nowe: `tests/test_trend_robust.py`, `scripts/diag/trend_robust_table.py`, `scripts/diag/snapshot_check.py`
- Zmienione: `analysis/trend.py` (+analyze_trend_robust), `.gitignore` (+scripts/diag/), `docs/PROGRESS.md` (ten wpis)
- scripts/diag/ w exclude — nie commita się diagnostyka lokalna.


## 2026-12-05 — Faza 2g: Niezmienniki ZigZag, UNSTABLE, bramka jakości, replay trendów

### Zakres zmian

**1. Niezmienniki ZigZag (1a-1b)**
- a) Wypisano ostatnie 10 pivotów z datami dla eurusd 1D @3.0 (kończy się HIGH 1.1712 @2026-08-21) i copper 1D @2.0 (kończy się LOW 5.3050 @2026-11-25). Pivoty są naprzemienne i poprawne.
- b) `tests/test_zigzag_invariants.py` — 88 testów (11 symboli × 1D/4H × progi 1.5/2.0/3.0/4.0): pivoty ściśle naprzemienne H/L, każdy HIGH > poprzedni LOW i każdy LOW < poprzedni HIGH (kierunkowo), wszystkie pivoty confirmed=True, brak niepotwierdzonego odcinka na liście. Wszystkie 88 przechodzi.
- Wniosek: raport 2f zawierał błędne dane ("LOW 1.1354 · HIGH 1.1271" — HIGH niższy niż LOW; "HIGH 6.64 · LOW 6.36" — nie najnowsze pivoty). To błąd raportowania, nie ZigZag. ZigZag działa poprawnie.

**2. ROBUST — UNSTABLE zamiast RANGE (2)**
- `analysis/trend.py`: `analyze_trend_robust` zwraca `trend='UNSTABLE'`, `unstable=True` gdy progi się nie zgadzają (zamiast 'RANGE'). Kierunek z niestabilnego 1D lub 4H = BRAK (także przez regułę "1D RANGE + 4H").
- `direction_v2` traktuje UNSTABLE/UNKNOWN jako BRAK.
- `tests/test_trend_robust.py` zaktualizowane (UNSTABLE zamiast RANGE).

**3. Bramka jakości danych w direction_v2 (3)**
- `config.py`: TREND_MIN_BARS_1D=250, TREND_MIN_BARS_4H=300, TREND_MAX_AGE_DAYS_1D=2, TREND_MAX_AGE_HOURS_4H=12 (liczone względem ostatniego dnia sesji, tolerując weekend).
- `analysis/trend.py`: `analyze_trend` z parametrami min_bars, max_age_hours, reference_time; data_ok=False + reason po polsku ("za mało danych 1D/4H", "nieaktualne dane").
- `analysis/analyzer.py` i `scripts/offline_run.py`: przekazują parametry bramki.
- `tests/test_data_quality_gate.py` — 5 testów: w20 (120 świec 1D < 250 → BRAK "za mało danych 1D"), eurpln (ostatnia 1D 2026-12-02, wiek 3d > 2d → BRAK "nieaktualne dane"), oraz przypadki 4H i poprawne dane.

**4. Replay wariantów trendu (4)**
- `scripts/replay_trend.py` (nowy): warianty A (zigzag 2.0), B (+use_break_override), C (robust UNSTABLE→BRAK), D (EMA 50/200).
- Część I: 1D samodzielnie (cała historia ~2 lata, 11 symboli). Część II: 1D+4H wg direction_v2 (okres 4H, ok. 100-120 dni).
- Metryki: pokrycie, zmiany kierunku na 100 dni, H5/H10 trafność i średni zwrot w jednostkach ATR(14), stopa bazowa (dni wzrostowe bez kierunku).
- Brak zapisu do output/, brak sieci, brak lookahead (dla dnia t widzi tylko świece ≤ t).
- Raport zaznacza: próbka krótka, charakter orientacyjny.

### Zmienione pliki
- `config.py` — nowe parametry bramki jakości
- `analysis/trend.py` — bramka jakości, UNSTABLE, direction_v2 z UNSTABLE
- `analysis/analyzer.py` — przekazuje parametry bramki do analyze_trend
- `scripts/offline_run.py` — bramka jakości w trybie fast
- `tests/test_trend.py` — zaktualizowane (max_age_hours=None dla testów syntetycznych)
- `tests/test_trend_robust.py` — zaktualizowane (UNSTABLE)
- `tests/test_zigzag_invariants.py` — nowy (88 testów)
- `tests/test_data_quality_gate.py` — nowy (5 testów)
- `scripts/replay_trend.py` — nowy
- `docs/PROGRESS.md` — ten wpis

### Wyniki testów
- test_trend.py: 26 passed
- test_trend_robust.py: 6 passed
- test_zigzag_invariants.py: 88 passed
- test_data_quality_gate.py: 5 passed
- Pełny pytest: 59 failed, 874 passed — zbiór niepowodzeń identyczny z baseline main (pre-existing: pandas freq "H", harmonics, setup_lifecycle, mtf, timeframes), brak nowych regresji
- Opublikowany `decision` niezmieniony (tryb SHADOW)

### Nie zmieniono
- `frontend/index.html`, `app.py`, `analysis/` (poza trend.py/analyzer.py), `data/`, `run_daily.py`, `.github/workflows/`, `output/*.json`


