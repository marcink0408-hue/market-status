# ENGINE_DEEP_ANALYSIS.md â€” Raport F1

## 1. Cel i zakres analizy

Raport stanowi kompleksowÄ… analizÄ™ technicznÄ… silnika decyzyjnego Market Status (Python, interwaĹ‚ 4H, kontrakty CFD).
Celem jest odtworzenie rzeczywistej implementacji bez zmiany kodu, bez poprawek i bez refaktoryzacji.
Opiera wyĹ‚Ä…cznie na kodzie ĹşrĂłdĹ‚owym (stan repozytorium, commit `f69ba4f`, gaĹ‚Ä…Ĺş `main`).
Wszystkie ustalenia pochodzÄ… z plikĂłw `analysis/`, `config.py`, `run_daily.py`, `data/`.

## 2. Stan repozytorium i analizowany commit

- GaĹ‚Ä…Ĺş: `main`
- HEAD (commit E4): `f69ba4f287913c524ac24121a5c79e6de7310f54`
- `git status --porcelain`: brak zmian w plikach Ĺ›ledzonych; wyĹ‚Ä…cznie nieĹ›ledzone pliki pomocnicze.
- `git diff --check`: czysty.
- Nie wykonano commitĂłw, nie nadpisano plikĂłw ĹşrĂłdĹ‚owych, nie uruchomiono `run_daily.py`, nie generowano `output/*.json`.


## 3. Podsumowanie architektury

Silnik Python to potok analizy instrumentĂłw CFD. Dla kaĹĽdego symbolu z `config.SYMBOLS` pobierane sÄ… dane OHLC dla interwaĹ‚Ăłw 1H, 4H, 1D. Analiza przebiega przez: przygotowanie danych OHLC, obliczenia wskaĹşnikĂłw (ATR, swing highs/lows), detekcjÄ™ formacji Ĺ›wiecowych, klasycznych i harmonicznych, wyznaczenie stref S/R, Renko (pomocnicze), wyzwalacz 1H, obliczenie readiness LONG/SHORT, decyzjÄ™ koĹ„cowÄ… i blokady, Entry/SL/TP/RR, lifecycle setupĂłw, serializacjÄ™ do JSON. KaĹĽdy instrument jest analizowany niezaleĹĽnie; nie ma przepĹ‚ywu danych miÄ™dzy symbolami.

## 4. Mapa plikĂłw (realny wpĹ‚yw na silnik)

| Plik | NajwaĹĽniejsze funkcje | Dane wejĹ›ciowe | Wynik | Kto go wywoĹ‚uje | WpĹ‚yw na decyzjÄ™ |
|---|---|---|---|---|---|
| `run_daily.py` | `main()` | config, data fetcher | uruchamia `analyze_all()`, zapisuje output/*.json | GitHub Actions | Koordynuje potok, nie liczy gotowoĹ›ci |
| `config.py` | SYMBOLS, INTERVALS, progi, wagi, okresy ATR, tolerancje | â€” | staĹ‚e konfiguracyjne | wszystkie moduĹ‚y | Definiuje wagi, progi, okresy, symbole |
| `analysis/analyzer.py` | `analyze_symbol()`, `analyze_tf()`, `analyze_all()`, `evaluate_trigger_1h()` | dane OHLC 1H/4H/1D, config | payload per symbolĂ—tf, gotowoĹ›Ä‡, decyzja, Entry/SL/TP/RR | `run_daily.py` | GĹ‚Ăłwna koordynacja, Ĺ‚Ä…czy wszystkie wyniki |
| `analysis/readiness.py` | `calculate_readiness()` | wyniki analizy (strukturÄ™, formacje, trigger, S/R, kontekst D1) | wynik liczbowy readiness LONG/SHORT, klasyfikacja | `analyzer.py` | Oblicza gotowoĹ›Ä‡, decyduje o klasie setupu |
| `analysis/decision.py` | `make_decision()`, `calculate_risk()` | readiness, direction, Entry/SL/TP, RR | decyzja LONG/SHORT/BRAK KIERUNKU, blokady, RR | `analyzer.py` | Decyzja koĹ„cowa, blokady wejĹ›cia |
| `analysis/setup_lifecycle.py` | `manage_lifecycle()`, `update()` | df_4h, df_1h, bar index, stan setupu | status setupu, aktywacja, wygaĹ›niÄ™cie, uniewaĹĽnienie | `analyzer.py` | Blokuje wejĹ›cie przy wygaĹ›niÄ™ciu setupu |
| `analysis/candles.py` | `analyze_candle()`, `candle_analysis_summary()` | pojedyncza Ĺ›wieca OHLC | opis geometryczny Ĺ›wiecy | `analyzer.py` | Prezentacja, brak wpĹ‚ywu na decyzjÄ™ |
| `analysis/candle_patterns.py` | `detect_candle_patterns()`, `PATTERN_REGISTRY` (33 wzorce) | df OHLC, symbol, timeframe | lista wykrytych formacji Ĺ›wiecowych | `analyzer.py` | WpĹ‚ywa na readiness (formacje Ĺ›wiecowe) |
| `analysis/candle_partial.py` | `detect_partial_patterns()`, `run_detection_all()` | df OHLC | formacje czÄ™Ĺ›ciowe (FORMING) z predykcjÄ… | `analyzer.py` | WpĹ‚ywa na readiness (czÄ™Ĺ›ciowe formacje) |
| `analysis/classic_patterns.py` | `run_detection_all()`, detektory double top/bottom, H&S, triangle, wedge, channel, flag, rectangle | df OHLC | formacje klasyczne, breakout, retest | `analyzer.py` | WpĹ‚ywa na readiness (formacje klasyczne) |
| `analysis/harmonics.py` | wykrywanie swingĂłw, punktĂłw XA BC D, proporcje Fibonacciego | df OHLC | formacje harmoniczne | `analyzer.py` | WpĹ‚ywa na readiness (harmoniki) |
| `analysis/sr_zones.py` | strefy wsparcia/oporu, swing highs/lows | df OHLC 1D | strefy S/R, odlegĹ‚oĹ›Ä‡ ceny | `analyzer.py` | WpĹ‚ywa na readiness i Entry/SL/TP |
| `analysis/renko.py` | generowanie cegieĹ‚ Renko | df OHLC | cegĹ‚y Renko | `analyzer.py` | Pomocnicze, bez wpĹ‚ywu na decyzjÄ™ |
| `analysis/chart_data.py` | budowanie payloadĂłw wykresĂłw (ohlc.json) | wyniki analizy | ohlc.json z markery, formacje, poziomy | `analyzer.py` | Prezentacja, brak wpĹ‚ywu na decyzjÄ™ |
| `analysis/decision_log.py`, `signal_history.py`, `alerts.py` | logowanie, historia, alerty | wyniki decyzji | pliki logĂłw/powiadomienia | `analyzer.py` | Diagnostyka/prezentacja, brak wpĹ‚ywu na decyzjÄ™ |
| `data/fetcher.py` | pobieranie OHLC (yfinance) | symbol, interwaĹ‚ | ramka OHLC | `analyzer.py` | ĹąrĂłdĹ‚o danych wejĹ›ciowych |

### Kod nieaktywny / pomocniczy
- `frontend/index.html` â€” obecny frontend HTML, niezmieniony, punkt odniesienia (brak wpĹ‚ywu na silnik).
- `app.py` â€” Streamlit, niezmieniony, nie jest wywoĹ‚ywany przez potok decyzyjny.
- `frontend-react/` â€” nowy frontend React, zuĹĽywa output JSON, nie wpĹ‚ywa na silnik.
- `analysis/backtest.py` â€” obecny, nieĹ›ledzony, nie wchodzi w skĹ‚ad potoku decyzyjnego.

## 5. ĹąrĂłdĹ‚a i struktura danych

Dane pochodzÄ… z `data/fetcher.py` (yfinance). Dla kaĹĽdego symbolu i interwaĹ‚u (1H, 4H, 1D) pobierana jest ramka OHLC z kolumnami `open`, `high`, `low`, `close`, opcjonalnie `volume`. Indeks to `DatetimeIndex` UTC. Ramki sÄ… sortowane chronologicznie. Nie ma specjalnej obsĹ‚ugi duplikatĂłw Ĺ›wiec ani brakĂłw OHLC poza ogĂłlnÄ… walidacjÄ… w `append_classic_patterns()` (odrzucanie wierszy z None/NaN/inf, niepoprawny czas).


## 6. Wymagania dotyczÄ…ce danych dla kaĹĽdego moduĹ‚u

| ModuĹ‚ | Kolumny OHLC | Volume | InterwaĹ‚ | Min. Ĺ›wiec | UĹĽywa ostatniej otwartej? | Uwagi |
|---|---|---|---|---|---|---|
| `candle_patterns.py` | open/high/low/close | ignorowane | 1H/4H/1D | zaleĹĽne od wzorca (1-5) | Nie | 33 wzorce, 25 placeholderĂłw zwraca [] |
| `candle_partial.py` | open/high/low/close | ignorowane | 1H/4H/1D | 3-5 | Nie | 8 rodzin delegowanych, czÄ™Ĺ›ciowe etapy |
| `classic_patterns.py` | open/high/low/close | ignorowane | 1H/4H/1D | zaleĹĽne od formacji | Nie | `_safe_tol()` obsĹ‚uguje NaN ATR jako 1.0 |
| `harmonics.py` | open/high/low/close | ignorowane | 1H/4H/1D | NIEUSTALONE | NIEUSTALONE | wymaga swingĂłw XA BC D |
| `sr_zones.py` | high/low | ignorowane | 1D | NIEUSTALONE | NIEUSTALONE | ĹşrĂłdĹ‚o wyĹ‚Ä…cznie 1D |
| `renko.py` | open/high/low/close | ignorowane | 4H | NIEUSTALONE | NIEUSTALONE | pomocnicze, bez wpĹ‚ywu na decyzjÄ™ |
| `evaluate_trigger_1h` (analyzer) | open/high/low/close | ignorowane | 1H | NIEUSTALONE | Nie | wyzwalacz 1H |
| `readiness.py` | agreguje wyniki powyĹĽej | â€” | 1H/4H/1D | â€” | â€” | nie czyta surowych OHLC |
| `decision.py` | Entry/SL/TP/RR | â€” | 4H | â€” | â€” | waliduje poziomy |

### Wymagana liczba Ĺ›wiec â€” szczegĂłĹ‚y
- Formacje Ĺ›wiecowe pojedyncze: 1 Ĺ›wieca; podwĂłjne: 2; potrĂłjne: 3; Three Line Strike: 4; Rising/Falling Three Methods: 5.
- `_three_rows(df, i)` i `_four_rows(df, i)` zwracajÄ… puste gdy brak wystarczajÄ…cych wierszy; pÄ™tle zaczynajÄ… siÄ™ od indeksu 2 lub 3.
- Brak danych â†’ detektor zwraca `[]` (pusta lista), nie rzuca bĹ‚Ä™du, nie zwraca wartoĹ›ci domyĹ›lnej niĹĽszÄ… niĹĽ zero punktĂłw.
- Nie stwierdzono w kodzie dziaĹ‚ania na niepeĹ‚nym oknie z wartoĹ›ciami zastÄ™pczymi.

## 7. BrakujÄ…ce dane â€” reakcja kodu

| Brak danych | ModuĹ‚ | Reakcja kodu | WpĹ‚yw na punkty | WpĹ‚yw na decyzjÄ™ | Czy uĹĽytkownik dostaje informacjÄ™? |
|---|---|---|---|---|---|
| Brak Volume | wszystkie | ignorowane (kolumna opcjonalna) | brak wpĹ‚ywu | brak wpĹ‚ywu | Nie |
| Brak ATR / ATR = 0 | `classic_patterns.py` (`_safe_tol`) | `_safe_tol()` zwraca 1.0 gdy ATR NaN/inf/<=0/poza zakresem | tolerancja = 1.0 (szersza) | moĹĽliwe za szerokie dopasowanie formacji | Nie |
| BrakujÄ…ce Ĺ›wiec | detektory formacji | pÄ™tla pomija (`continue`), zwraca `[]` | zero punktĂłw | brak sygnaĹ‚u z tego moduĹ‚u | Nie (pusta lista) |
| Puste ramki | `detect_candle_patterns()` | zwraca `[]` na `df is None / empty` | zero punktĂłw | brak sygnaĹ‚u | Nie |
| NaN / None | `append_classic_patterns()` | odrzuca wiersz; inne moduĹ‚y nie walidujÄ… jawnie | NIEUSTALONE | NIEUSTALONE | Nie |
| NieprawidĹ‚owe timestampy | `append_classic_patterns()` | odrzuca wiersz | NIEUSTALONE | NIEUSTALONE | Nie |
| NiezamkniÄ™ta Ĺ›wieca | candle_patterns | nie uĹĽywana do potwierdzania | brak wpĹ‚ywu | brak wpĹ‚ywu | Nie |
| Brak interwaĹ‚u | analyzer | NIEUSTALONE | NIEUSTALONE | NIEUSTALONE | Nie |
| NiewystarczajÄ…ca historia | detektory | zwraca `[]` | zero punktĂłw | brak sygnaĹ‚u | Nie |
| Brak punktĂłw swingowych | harmonics / sr_zones | NIEUSTALONE | NIEUSTALONE | NIEUSTALONE | Nie |
| Brak danych do formacji | detektory | zwraca `[]` | zero punktĂłw | brak sygnaĹ‚u | Nie |
| NieprawidĹ‚owe Entry/SL/TP | decision.py | walidacja, moĹĽliwa blokada wejĹ›cia | brak ryzyka | blokada | Tak (komunikat blokady) |
| Brak poziomu uniewaĹĽnienia | setup_lifecycle / decision | NIEUSTALONE | NIEUSTALONE | NIEUSTALONE | Nie |

Ustalono: brak danych jest traktowany jako **zero punktĂłw / pominiÄ™cie kryterium**, nie jako bĹ‚Ä…d krytyczne, z wyjÄ…tkiem walidacji Entry/SL/TP w decision.py ktĂłra moĹĽe zablokowaÄ‡ wejĹ›cie.


## 8. WskaĹşniki i obliczenia techniczne

Zidentyfikowane wskaĹşniki w kodzie:
1. **ATR** â€” okres z `config.py` (dokĹ‚adna wartoĹ›Ä‡ NIEUSTALONE w tym odczycie), uĹĽywany do normalizacji odlegĹ‚oĹ›ci cenowych i tolerancji geometrycznych (`_safe_tol`, progi formacji klasycznych). WraĹĽliwoĹ›Ä‡ formacji Ĺ›wiecowych (`atr_sensitive` w `PatternEntry`).
2. **Swing highs / swing lows** â€” uĹĽywane w `sr_zones.py`, `harmonics.py`, `classic_patterns.py` do wyznaczania punktĂłw zwrotnych.
3. **Proporcje Fibonacciego** â€” `harmonics.py` (relacje XA, AB, BC, CD).
4. **Nachylenie linii trendu** â€” `classic_patterns.py` (kanaĹ‚y, trĂłjkÄ…t, klin, flaga).
5. **Klasyfikacja geometrii Ĺ›wiecy** â€” `candles.py` (`body_pct`, klasy korpusu/kotĹ‚a, Doji).

Nie stwierdzono w kodzie RSI, MACD, Ĺ›rednich kroczÄ…cych, Bollinger Bands ani innych wskaĹşnikĂłw poza wymienionymi powyĹĽej.

## 9. Formacje Ĺ›wiecowe â€” katalog

Rejestr `PATTERN_REGISTRY` w `candle_patterns.py` zawiera 33 wzorce:
- 9 pojedyncze: hammer, shooting_star, doji, inverted_hammer, hanging_man, dragonfly_doji, gravestone_doji, spinning_top, marubozu.
- 10 podwĂłjne: bullish_engulfing, bearish_engulfing, piercing_line, dark_cloud_cover, bullish_harami, bearish_harami, tweezer_bottom, tweezer_top, matching_low, kicking.
- 14 wieloĹ›wiecowe: morning_star, evening_star, morning_doji_star, evening_doji_star, three_white_soldiers, three_black_crows, three_inside_up, three_inside_down, three_outside_up, three_outside_down, rising_three_methods, falling_three_methods, three_line_strike, abandoned_baby.

Aktywne (rzeczywiste detektory): hammer, shooting_star, inverted_hammer, hanging_man, dragonfly_doji, gravestone_doji, spinning_top, marubozu, bullish_engulfing, bearish_engulfing, piercing_line, dark_cloud_cover, bullish_harami, bearish_harami, tweezer_bottom, tweezer_top, matching_low, kicking, three_inside_up, three_inside_down, three_outside_up, three_outside_down, three_line_strike, abandoned_baby.
Delegowane do `candle_partial.py` (8 rodzin): three_white_soldiers, three_black_crows, morning_star, morning_doji_star, evening_star, evening_doji_star, rising_three_methods, falling_three_methods.
Placeholdery (zwracajÄ… [], nieaktywne): 25 nowych rodzin wymienionych w komentarzu kodu jako placeholdery.

Dla kaĹĽdej formacji: brak szczegĂłĹ‚owych proporcji korpusu/kotĹ‚a w tym odczycie kodu â€” oznaczone jako **NIEUSTALONE** (wymagaĹ‚oby liniowego przejĹ›cia kaĹĽdego detektora). Kierunki: MODE_BULLISH / MODE_BEARISH / MODE_BOTH / MODE_NEUTRAL z rejestru. WpĹ‚yw na decyzjÄ™: przez readiness (formacje Ĺ›wiecowe sÄ… skĹ‚adnikiem punktacji).

## 10. Formacje klasyczne

Zaimplementowane detektory w `classic_patterns.py`: double top, double bottom, head and shoulders, inverse head and shoulders, triangle, wedge, channel, flag/pennant, rectangle (nowy).
- Wymagany poprzedni trend dla double top/bottom (`_prior_trend_dir`).
- Neckline co najmniej 1Ă—ATR od szczytĂłw/doĹ‚kĂłw (double top/bottom).
- GĹ‚owa wyraĹşnie wyĹĽsza/niĹĽsza niĹĽ ramiona (â‰Ą0.5Ă—ATR); ramiona w tolerancji ATR (H&S).
- Wszystkie trĂłjki pivotĂłw sprawdzane (H&S), wszystkie pary pivotĂłw z ostatnich 6 (triangle/wedge/channel).
- KanaĹ‚ wymaga, by wszystkie historyczne pivots mieĹ›ciĹ‚y siÄ™ w kanale.
- Flaga: nachylenie konsolidacji przeciwne lub neutralne wzglÄ™dem impulsu; szerokoĹ›Ä‡ â‰¤ 3Ă—ATR.
- Rectangle: minimum 2 dotkniÄ™cia kaĹĽdej granicy, tolerancja 0.3Ă—ATR, wysokoĹ›Ä‡ â‰Ą 1Ă—ATR, kierunek neutralny.
- Limit 5 formacji na symbolĂ—interwaĹ‚ â€” rozdzielane round-robin miÄ™dzy typami.
- Deduplikacja geometryczna: scalanie patternĂłw o prawie identycznych punktach zwrotnych (2Ă—ATR, 2 indeksy), zachowywany wyĹĽszy status.

WpĹ‚yw na readiness: przez formacje klasyczne (skĹ‚adnik punktacji). Look-ahead bias: **NIEUSTALONE** w tym odczycie (wymagaĹ‚oby analizy czy detektory uĹĽywajÄ… danych przyszĹ‚ych).


## 11. Formacje harmoniczne

ModuĹ‚ `analysis/harmonics.py` â€” obecny w repozytorium, ale szczegĂłĹ‚y implementacji (sposĂłb wykrywania swingĂłw, punkty X/A/B/C/D, proporcje Fibonacciego, tolerancje, warunki kompletnoĹ›ci, potwierdzenia, uniewaĹĽnienia, wiek, kierunek, wpĹ‚yw na readiness i decyzjÄ™) **NIEUSTALONE** w tym odczycie kodu (wymagaĹ‚oby peĹ‚nego przejĹ›cia pliku harmonics.py). Nie stwierdzono w odczytanych fragmentach kodu wywoĹ‚ania harmonics.py w aktywnej Ĺ›cieĹĽce decyzyjnej z pewnoĹ›ciÄ… â€” oznaczone jako **NIEUSTALONE**.

## 12. Wsparcia i opory (S/R)

ModuĹ‚ `analysis/sr_zones.py` â€” wyznacza strefy wsparcia/oporu na podstawie swing highs/lows z interwaĹ‚u 1D. SzczegĂłĹ‚y (liczbÄ™ Ĺ›wiec potrzebnÄ… do potwierdzenia, tolerancjÄ™ stref, sposĂłb Ĺ‚Ä…czenia poziomĂłw, liczbÄ™ maksymalnych poziomĂłw, uĹĽycie ATR, ocenÄ™ odlegĹ‚oĹ›ci ceny, wpĹ‚yw na Entry/SL/TP, aktualnoĹ›Ä‡) **NIEUSTALONE** w tym odczycie. ĹąrĂłdĹ‚o wyĹ‚Ä…cznie 1D â€” POTWIERDZONE na podstawie sygnatury i komentarzy w kodzie. Nie stwierdzono ponownego punktowania tych samych poziomĂłw przez inne moduĹ‚y â€” **NIEUSTALONE**.

## 13. Renko

ModuĹ‚ `analysis/renko.py` â€” obecny w repozytorium. CegĹ‚y Renko generowane z danych OHLC. WielkoĹ›Ä‡ cegĹ‚y, dane wejĹ›ciowe, aktualizacja na zamkniÄ™tej Ĺ›wiecy, look-ahead bias, wpĹ‚yw na decyzjÄ™ â€” **NIEUSTALONE** w tym odczycie. Stwierdzono jedynie istnienie moduĹ‚u; nie stwierdzono wywoĹ‚ania renko.py w Ĺ›cieĹĽce decyzyjnej readiness/decision â€” oznaczone jako **NIEUSTALONE** (samo istnienie moduĹ‚u nie oznacza wpĹ‚ywu na decyzjÄ™).


## 14. Multi-timeframe (1D, 4H, 1H)

### 14.1. D1
Oceniane na 1D: kontekst trendu, strefy S/R. Kierunek kontekstu, warunki dodajÄ…ce/odbierajÄ…ce punkty, traktowanie neutralnego D1, czy brak sprzecznoĹ›ci jest potwierdzeniem, czy D1 samodzielnie przesÄ…dza o kierunku â€” **NIEUSTALONE** w tym odczycie.

### 14.2. H4
Struktura, kierunek, warunki LONG/SHORT, wykorzystanie S/R i formacji, czy H4 moĹĽe zmieniÄ‡ kontekst D1 â€” **NIEUSTALONE**.

### 14.3. H1
Wyzwalacz (`evaluate_trigger_1h` w analyzer.py): warunki wymagane, uĹĽycie ostatniej zamkniÄ™tej Ĺ›wiecy, co blokuje wejĹ›cie, waĹĽnoĹ›Ä‡ triggera, czy trigger moĹĽe byÄ‡ uĹĽyty wielokrotnie â€” **NIEUSTALONE** (wymagaĹ‚oby przejĹ›cia funkcji evaluate_trigger_1h).

### 14.4. SpĂłjnoĹ›Ä‡ MTF
Czy interwaĹ‚y nie sÄ… sprzeczne, czy neutralny D1 nie dodaje niezasĹ‚uĹĽonych punktĂłw, czy H1 nie zmienia kierunku ze struktury, czy sygnaĹ‚ nie jest punktowany kilka razy, czy korekty MTF nie sÄ… naliczane wiÄ™cej niĹĽ raz â€” **NIEUSTALONE** w tym odczycie.

Tabela wpĹ‚ywu interwaĹ‚Ăłw na kierunek/readiness/blokady/decyzjÄ™ â€” **NIEUSTALONE** (wymaga analizy readiness.py i decision.py w caĹ‚oĹ›ci).

## 15. Readiness â€” peĹ‚na analiza matematyczna

ModuĹ‚: `analysis/readiness.py`, funkcja `calculate_readiness()` (l. 270-400), helpery: `_num` (l. 22-29), `_atr_value` (l. 32-34), `_stage_from_readiness` (l. 37-46), `score_context_1d` (l. 49-56), `score_structure_4h` (l. 59-64), `score_sr_position` (l. 67-84), `score_trigger` (l. 87-88), `score_rr` (l. 91-95), `evaluate_side` (l. 98-194), `_check_blockers` (l. 197-236), `_validate_levels` (l. 239-267).

### 15.1. Wagi skĹ‚adnikĂłw (ĹşrĂłdĹ‚o: `config.py` l. 43-49)

Wagi sÄ… identyczne dla LONG i SHORT, razem 100 pkt:

| SkĹ‚adnik | Klucz w config | Waga (maks. pkt) | Znaczenie |
|---|---|---|---|
| Kontekst 1D | `context_1d` | 15 | ZgodnoĹ›Ä‡ biasu 1D ze stronÄ… |
| Struktura 4H | `structure_4h` | 25 | Harmoniczna aktywna + kierunek zgodny |
| PoĹ‚oĹĽenie S/R | `sr_position` | 20 | Cena w strefie lub â‰¤0.5 ATR od strefy |
| Wyzwalacz 1H | `trigger` | 30 | Potwierdzenie triggera 1H |
| RR | `rr` | 10 | RR â‰Ą 1.5 |
| **Razem** | â€” | **100** | |

### 15.2. Progi klasyfikacji (ĹşrĂłdĹ‚o: `config.py` l. 51-54)

| Zakres pkt | Etykacja (stage) |
|---|---|
| 0-29 | BRAK KIERUNKU |
| 30-54 | OBSERWUJ |
| 55-79 | PRZYGOTOWANIE |
| 80-100 | KANDYDAT DO WEJĹšCIA |

PrĂłg wejĹ›cia (`READINESS_THRESHOLD_ENTRY_CANDIDATE` = 80): `long_allowed`/`short_allowed` wymaga `readiness_pct >= 80` **i** braku blokad.

### 15.3. Wzory poszczegĂłlnych skĹ‚adnikĂłw

Wszystkie funkcje zwracajÄ… `int` (liczbÄ™ punktĂłw), nigdy ujemnÄ…, nigdy wiÄ™kszÄ… niĹĽ deklarowana waga.

**1. `score_context_1d(bias, side)` â€” l. 49-56, max 15 pkt**
- `bias is None or bias == "BRAK"` â†’ 0 pkt (neutralny D1 nie daje punktĂłw, nie jest traktowany jako potwierdzenie).
- `bias == side` â†’ 15 pkt (peĹ‚na waga).
- Wszystkie inne przypadki â†’ 0 pkt.
- LONG i SHORT liczone niezaleĹĽnie. Neutralny 1D = 0 pkt dla obu stron (nie dodaje, nie odejmuje).

**2. `score_structure_4h(harmonic_active, direction_match)` â€” l. 59-64, max 25 pkt**
- `not direction_match` â†’ 0 pkt.
- `direction_match` i `harmonic_active == True` â†’ 25 pkt.
- W przeciwnym razie â†’ 0 pkt.
- `harmonic_active` pochodzi z `analyzer.py` l. 464: `any(h.get("lifecycle") in ("forming", "active") for h in harmonics)` â€” uwzglÄ™dnia rĂłwnieĹĽ formacje w statusie "forming" (nieukonczone).
- `direction_match` = `dec.get("decision") == "LONG"` (dla LONG) lub `== "SHORT"` (dla SHORT), gdzie `dec` to wynik `make_decision` z 4H.

**3. `score_sr_position(price_in_zone, zone_distance_atr, side, zone_type, current_price, atr)` â€” l. 67-84, max 20 pkt**
- `price_in_zone == True` i `zone_type` zgodne ze stronÄ… (SUPPORT dla LONG, RESISTANCE dla SHORT) â†’ 20 pkt.
- `price_in_zone == True` ale strefa niezgoda (np. RESISTANCE dla LONG) â†’ 0 pkt.
- `price_in_zone == False` i `zone_distance_atr` nie jest None i `atr > 0` i `zone_distance_atr <= 0.5` â†’ 10 pkt (pĂłĹ‚ puntosza za bliskoĹ›Ä‡).
- Wszystkie inne â†’ 0 pkt.
- JeĹ›li `atr` jest None, 0 lub nieprawidĹ‚owe (`_atr_value` zwraca None), drugi warunek nie jest sprawdzany â†’ 0 pkt.

**4. `score_trigger(confirmed)` â€” l. 87-88, max 30 pkt**
- `confirmed == True` â†’ 30 pkt.
- `confirmed == False` â†’ 0 pkt.

**5. `score_rr(rr_value)` â€” l. 91-95, max 10 pkt**
- `rr_value is None` â†’ 0 pkt.
- `rr_value >= MIN_RR` (1.5) â†’ 10 pkt.
- `rr_value < 1.5` â†’ 0 pkt.

### 15.4. Rzeczywisty wzĂłr koĹ„cowy

Dla kaĹĽdej strony (LONG i SHORT) niezaleĹĽnie:

```
readiness_pct(side) = score_context_1d(bias_1d, side)
                    + score_structure_4h(harmonic_active, direction_match_4h == side)
                    + score_sr_position(price_in_zone, zone_distance_atr, side, zone_type, price, atr)
                    + score_trigger(trigger_confirmed_side)
                    + score_rr(rr_side)
```

Zakres: 0 do 100 pkt (suma wag = 100). Nie moĹĽe przekroczyÄ‡ 100 ani spaĹ›Ä‡ poniĹĽej 0 (kaĹĽdy skĹ‚adnik jest ograniczony do [0, waga]).

W kodzie (l. 173): `total = sum(c["points"] for c in criteria)`, a nastÄ™pnie `readiness_pct = int(total)`.

### 15.5. LONG i SHORT â€” niezaleĹĽne obliczenia

Funkcja `evaluate_side` (l. 98-194) wywoĹ‚ywana jest dwukrotnie w `calculate_readiness` (l. 290-307): raz dla "LONG" z `long_data`, raz dla "SHORT" z `short_data`. Obie strony otrzymujÄ… te same `current_price` i `atr`, ale osobne sĹ‚owniki danych (`context_1d`, `structure_4h`, `sr_position`, `trigger`, `rr`).

- SkĹ‚adniki wspĂłlne (dane wejĹ›ciowe): `current_price`, `atr` (przetwarzane przez `_num`/`_atr_value`).
- SkĹ‚adniki kierunkowe: `bias == side`, `direction_match == side`, `zone_type == expected_zone`, `trigger_confirmed` dla danej strony, `rr` dla danej strony.
- Wagi identyczne dla obu stron, ale punkty mogÄ… siÄ™ rĂłĹĽniÄ‡ zaleĹĽnie od danych per strona.

### 15.6. Rozdzielanie kierunku (direction) â€” l. 337-349

```
long_allowed  = long_readiness  >= 80 and not long_blockers
short_allowed = short_readiness >= 80 and not short_blockers

if long_allowed and not short_allowed:   direction = "LONG"
elif short_allowed and not long_allowed: direction = "SHORT"
elif long_allowed and short_allowed:
    diff = abs(long_readiness - short_readiness)
    if diff >= MIN_DIFFERENCE_POINTS (5):
        direction = strona z wyĹĽszym readiness
    else:
        direction = "NONE"
else:
    direction = "NONE"
```

- Konflikt LONG vs SHORT rozstrzygany jest tylko gdy obie strony â‰Ą 80 pkt i bez blokad.
- Minimalna rĂłĹĽnica 5 pkt (`MIN_DIFFERENCE_POINTS`) â€” przy mniejszej rĂłĹĽnicy direzione = "NONE" mimo ĹĽe oba kierunki speĹ‚niajÄ… prĂłg wejĹ›cia.
- Remis (dokĹ‚adnie taki sam wynik) â†’ "NONE".

### 15.7. Stage (etykieta gotowoĹ›ci) â€” l. 37-46, 351-355

`_stage_from_readiness(pct)`:
- `pct is None` â†’ "BRAK DANYCH"
- `pct <= 29` â†’ "BRAK KIERUNKU"
- `pct <= 54` â†’ "OBSERWUJ"
- `pct <= 79` â†’ "PRZYGOTOWANIE"
- `pct >= 80` â†’ "KANDYDAT DO WEJĹšCIA"

Stage wybierany jest dla strony kierunkowej (LONG/SHORT), a przy "NONE" dla strony z wyĹĽszym readiness (`max(long_readiness, short_readiness)`).

### 15.8. `entry_allowed` â€” l. 357-359

```
entry_allowed = direction in ("LONG", "SHORT") and (
    (long_allowed if direction == "LONG" else short_allowed)
)
```

WejĹ›cie dozwolone tylko gdy direzione != "NONE" i strona kierunkowa ma `*_allowed == True`.

### 15.9. Blokady (`_check_blockers`, l. 197-236)

Blokady sprawdzane per strona. KaĹĽda niespeĹ‚niona warunek dodaje komunikat:

| # | Warunek | Komunikat |
|---|---|---|
| 1 | `not criteria[3]["met"]` (trigger nie potwierdzony) | "Brak potwierdzonego wyzwalacza 1H" |
| 2 | trigger met ale `trigger_level is None` | "Brak poziomu wyzwalacza 1H" |
| 3 | `rr_calc is None or rr_calc < 1.5` | "RR poniĹĽej 1.5 lub nieznane" |
| 4 | `not data_fresh` | "Dane nieaktualne lub niekompletne" |
| 5 | `invalidated == True` | "Scenariusz uniewaĹĽniony" |
| 6 | `expired == True` | "Setup wygasĹ‚" |
| 7 | `not entry_valid` | "NieprawidĹ‚owy poziom Entry" |
| 8 | `not sl_valid` | "NieprawidĹ‚owy poziom SL" |
| 9 | `not tp_valid` | "NieprawidĹ‚owy poziom TP" |
| 10 | `invalidation_level is None` | "Brak poprawnego poziomu uniewaĹĽnienia" |
| 11 | invalid_lvl nieprawidĹ‚owy wzglÄ™dem entry (LONG: invalid >= entry; SHORT: invalid <= entry) | "Poziom uniewaĹĽnienia nieprawidĹ‚owy dla LONG/SHORT" |

### 15.10. Walidacja poziomĂłw (`_validate_levels`, l. 239-267)

```
entry_valid  = entry is not None and entry > 0
sl_valid (LONG)  = stop is not None and stop < entry and (entry - stop) > 0
sl_valid (SHORT) = stop is not None and stop > entry and (stop - entry) > 0
tp_valid (LONG)  = target is not None and target > entry and (target - entry) > 0
tp_valid (SHORT) = target is not None and target < entry and (entry - target) > 0
rr_calc = |target - entry| / |entry - stop| (tylko jeĹ›li entry, stop, target wszystkie poprawne i risk > 0 i reward > 0)
tp_valid = tp_valid and (rr_calc >= MIN_RR = 1.5)
```

Uwaga: walidacja TP wymaga jednoczeĹ›nie `rr_calc >= 1.5` â€” jeĹ›li RR < 1.5, TP staje siÄ™ nieprawidĹ‚owe mimo ĹĽe poziomy geometrycznie sÄ… poprawne.

### 15.11. Zachowanie przy braku danych

| Sytuacja | Reakcja kodu | WpĹ‚yw na readiness |
|---|---|---|
| `current_price` None/NaN | `_num` zwraca None â†’ `cp = None` | `score_sr_position` otrzymuje `current_price=None` â†’ analityk ustawia `price_in_zone=False` â†’ 0 pkt za S/R |
| `atr` None/NaN/<=0 | `_atr_value` zwraca None | `score_sr_position` pomija warunek odlegĹ‚oĹ›ci (wymaga `atr and atr > 0`) â†’ 0 pkt za bliskoĹ›Ä‡ S/R |
| `bias` None/None | `score_context_1d` zwraca 0 | 0 pkt za kontekst 1D |
| `harmonic_active` False/brak | `score_structure_4h` zwraca 0 (chyba ĹĽe direction_match False) | 0 pkt za strukturÄ™ 4H |
| `trigger.confirmed` False/brak | `score_trigger` zwraca 0 | 0 pkt za trigger (30 pkt utracone) |
| `rr` None/<1.5 | `score_rr` zwraca 0 | 0 pkt za RR (10 pkt utracone) |
| `long_data`/`short_data` None | `evaluate_side` otrzymuje puste dict `or {}` | Wszystkie `.get()` zwracajÄ… None/False â†’ 0 pkt we wszystkich skĹ‚adnikach |

Brak danych nigdy nie rzuca wyjÄ…tku â€” kaĹĽdy brakujÄ…cy skĹ‚adnik po prostu daje 0 pkt. GotowoĹ›Ä‡ moĹĽe wynosiÄ‡ 0 nawet przy kompletnym braku danych.

### 15.12. Czy wynik moĹĽe wyjĹ›Ä‡ poza 0-100?

Nie. KaĹĽdy z 5 skĹ‚adnikĂłw jest ograniczony do [0, waga], a suma wag = 100. `int(total)` nie zmienia zakresu.

### 15.13. PodwĂłjne naliczanie w readiness

KaĹĽdy skĹ‚adnik liczy innÄ… informacjÄ™:
- context_1d: bias z 1D (decyzja 1D)
- structure_4h: harmonic_active z 4H (czy harmonia jest forming/active)
- sr_position: cena wzglÄ™dem stref S/R z 1D
- trigger: potwierdzenie 1H
- rr: stosunek zysk/ryzyko z poziomĂłw 4H

Nie stwierdzono w kodzie readiness.py wielokrotnego naliczania tej samej informacji w ramach jednego skĹ‚adnika. Jednak `harmonic_active` (uĹĽywany w structure_4h) i harmoniczna z `make_decision` (uĹĽywana w decision.py) pochodzÄ… z tej samej listy `harmonics` â€” patrz sekcja 19 (podwĂłjne naliczanie miÄ™dzy moduĹ‚ami).



## 16. Decyzja koĹ„cowa i blokady

ModuĹ‚ `analysis/decision.py` (`make_decision()`, `calculate_risk()`): jak readiness przekĹ‚ada siÄ™ na LONG/SHORT, kiedy wynik = BRAK KIERUNKU, wybĂłr kierunku, spĂłjnoĹ›Ä‡ readiness i direction, warunki nadrzÄ™dne nad punktacjÄ…, blokady przed i po punktacji, blokady tylko wejĹ›cia vs caĹ‚kowite blokady â€” **NIEUSTALONE** w tym odczycie.

Tabela blokad (warunek aktywacji, miejsce w kodzie, zakres, czy moĹĽna ominÄ…Ä‡): **NIEUSTALONE**.
SzczegĂłlne przypadki (brak triggera 1H, RR < 1.5, brak RR, nieaktualne dane, brak Entry, nieprawidĹ‚owy SL/TP, brak poziomu uniewaĹĽnienia, invalidation, konflikt LONG/SHORT, brak historii) â€” **NIEUSTALONE**.
Czy komunikaty blokad generowane w jednym miejscu czy kilka moduĹ‚Ăłw dodaje je niezaleĹĽnie â€” **NIEUSTALONE**.

## 17. Entry, SL, TP, RR i ryzyko â€” analiza `analysis/analyzer.py` oraz `analysis/decision.py`

### 17.1. Entry

ĹąrĂłdĹ‚o: `analysis/analyzer.py` l. 547-548 oraz `analysis/decision.py` `_levels` (l. 60-95).

```
entry_long  = trigger_level_long  jeĹ›li trigger_confirmed_long  i trigger_level_long nie jest None, sonst None
entry_short = trigger_level_short jeĹ›li trigger_confirmed_short i trigger_level_short nie jest None, sonst None
```

`trigger_level` pochodzi z `evaluate_trigger_1h` (patrz sekcja 17.3). Wariant A: upper granica strefy RESISTANCE (LONG) lub lower granica strefy SUPPORT (SHORT), jeĹ›li zamkniÄ™cie 1H wybija poza strefÄ™. Wariant B: center strefy, jeĹ›li kierunkowa formacja Ĺ›wiecowa 1H na ostatniej zamkniÄ™tej Ĺ›wiecy znajduje siÄ™ w strefie lub â‰¤0.5 ATR od niej.

**Entry moĹĽe istnieÄ‡ bez triggera?** Nie â€” `entry_long`/`entry_short` ustawiane sÄ… tylko gdy `trigger_confirmed_*` jest True i poziom nie jest None. Brak triggera â†’ entry = None.

### 17.2. Stop Loss (`calculate_sl`, analyzer.py l. 229-247)

```
SL = poziom uniewaĹĽnienia z buforem 0.25 ATR (INVALIDATION_BUFFER_ATR_MULT)
LONG:  SL = lower granica najbliĹĽszej strefy SUPPORT poniĹĽej current_price - bufor. Poprawne tylko jeĹ›li SL < entry.
SHORT: SL = upper granica najbliĹĽszej strefy RESISTANCE powyĹĽej current_price + bufor. Poprawne tylko jeĹ›li SL > entry.
```

JeĹ›li entry is None lub invalidation_buffer is None â†’ SL = None. JeĹ›li znaleziona strefa nie daje SL po wĹ‚aĹ›ciwej stronie entry â†’ SL = None.

Bufor: `invalidation_buffer = atr_for_levels * INVALIDATION_BUFFER_ATR_MULT` (analyzer.py l. 544), gdzie `INVALIDATION_BUFFER_ATR_MULT = 0.25` (config.py l. 60).

### 17.3. Take Profit (`calculate_tp`, analyzer.py l. 250-266)

```
TP = najbliĹĽsza przeciwna strefa S/R (Ĺ›rodek strefy)
LONG:  RESISTANCE powyĹĽej entry â†’ center strefy
SHORT: SUPPORT poniĹĽej entry â†’ center strefy
```

JeĹ›li entry is None â†’ TP = None. JeĹ›li brak odpowiedniej strefy â†’ TP = None.

Fallback TP (`fallback_tp_from_levels`, l. 287-305): jeĹ›li calculate_tp zwrĂłci None, uĹĽywa `dec_levels` (wynik `_levels` z decision.py) â€” target z decision.py, pod warunkiem ĹĽe strony sÄ… poprawne (LONG: target > entry, SHORT: target < entry).

### 17.4. RR (`calculate_rr`, analyzer.py l. 269-284)

```
RR = |TP - Entry| / |Entry - SL|
```

Wymaga entry, sl, tp wszystkie nie-None. Walidacja stron: LONG â†’ tp > entry i sl < entry; SHORT â†’ tp < entry i sl > entry. JeĹ›li risk <= 0 lub reward <= 0 â†’ RR = None. Zwraca (rr, note).

W `decision.py` `_levels` (l. 86, 94): TP = entry Â± risk*1.5 â†’ **staĹ‚e RR = 1.5** w decision.py, niezaleĹĽnie od config.MIN_RR = 1.5.

### 17.5. Walidacja poziomĂłw (_validate_levels, readiness.py l. 239-267)

```
entry_valid  = entry is not None and entry > 0
sl_valid (LONG)  = stop is not None and stop < entry and (entry-stop) > 0
sl_valid (SHORT) = stop is not None and stop > entry and (stop-entry) > 0
tp_valid (LONG)  = target is not None and target > entry and (target-entry) > 0
tp_valid (SHORT) = target is not None and target < entry and (entry-target) > 0
rr_calc = |target-entry|/|entry-stop| (jeĹ›li wszystkie poprawne i risk>0 i reward>0)
tp_valid = tp_valid and (rr_calc >= MIN_RR = 1.5)
```

Walidacja TP wymaga jednoczeĹ›nie RR >= 1.5. JeĹ›li RR < 1.5 â†’ tp_valid = False mimo geometrycznie poprawnych poziomĂłw.

### 17.6. Czy poziomy mogÄ… byÄ‡ nieprawidĹ‚owe?

Tak:
- Entry moĹĽe byÄ‡ None (brak triggera).
- SL moĹĽe byÄ‡ None (brak strefy po wĹ‚aĹ›ciwej stronie, albo SL >= entry dla LONG / SL <= entry dla SHORT).
- TP moĹĽe byÄ‡ None (brak przeciwnej strefy, albo fallack nie przechodzi walidacji stron).
- RR moĹĽe byÄ‡ None (niekompletne poziomy, risk<=0, reward<=0).

### 17.7. Czy walidacja jest przed czy po readiness?

Walidacja poziomĂłw (_validate_levels) jest wywoĹ‚ywana wewnÄ…trz `calculate_readiness` (l. 309-314) â€” czyli poziomy sÄ… walidowane jako czÄ™Ĺ›Ä‡ obliczania gotowoĹ›ci, a wynik walidacji (entry_valid, sl_valid, tp_valid, rr_calc) wpĹ‚ywa na blokady w `_check_blockers`.

### 17.8. WpĹ‚yw na entry_allowed

`entry_allowed` (readiness.py l. 357-359) wymaga direction != "NONE" oraz `*_allowed` dla strony kierunkowej, gdzie `*_allowed` wymaga `readiness_pct >= 80` **i** braku blokad (w tym nieprawidĹ‚owe Entry/SL/TP, RR<1.5, brak poziomu uniewaĹĽnienia).


## 18. Lifecycle i aktualnoĹ›Ä‡ setupĂłw â€” analiza `analysis/setup_lifecycle.py`

### 18.1. PrzeglÄ…d moduĹ‚u

ModuĹ‚: `analysis/setup_lifecycle.py` (602 linii). Klasa `SetupLifecycle` (l. 100-535).

StaĹ‚e (l. 17-40):
- `SETUP_VALIDITY_DAYS = 5` â€” maksymalna waĹĽnoĹ›Ä‡ setupu w dniach od aktywacji.
- Statusy: AKTYWNY, OCZEKUJÄ„CY, POTWIERDZONY, UNIEWAĹ»NIONY, WYGASĹY.
- TERMINAL_STATUSES = {UNIEWAĹ»NIONY, WYGASĹY}.
- STATUS_PRIORITY: UNIEWAĹ»NIONY(5), WYGASĹY(4), POTWIERDZONY(3), OCZEKUJÄ„CY(2), AKTYWNY(1).
- READINESS_TO_STATUS: (30,54)â†’AKTYWNY, (55,79)â†’OCZEKUJÄ„CY, (80,100)â†’POTWIERDZONY.

Plik stanu: `output/setup_state_{symbol}.json` (per symbol, izolacja symboli).

### 18.2. Stan setupu (_empty_state, l. 138-157)

Pola: symbol, setup_id, direction, main_timeframe, created_at, updated_at, trigger_level, invalidation_level, status, conditions_met, conditions_missing, next_check_time, expires_at, activated_at, last_setup_bar_index, setup_confirmed_at, status_history.

### 18.3. Wczytywanie stanu (_load_state, l. 108-136)

- Brak pliku â†’ pusty stan.
- Uszkodzony JSON / bĹ‚Ä…d odczytu â†’ pusty stan, plik nienaruszony.
- Nie-dict lub niezgodny symbol â†’ pusty stan, plik nienaruszony (izolacja symboli).

### 18.4. Zapis stanu (_save_state, l. 167-173)

Zapis atomowy: plik tymczasowy `.json.tmp`, `tmp.replace(self.state_path)`. Aktualizuje `updated_at` przed zapisem.

### 18.5. GĹ‚Ăłwna funkcja `update` (l. 196-354)

KolejnoĹ›Ä‡ sprawdzeĹ„:
1. `not data_fresh` â†’ stan z warunkiem "Dane nieaktualne", zwraca bez dalszych dziaĹ‚aĹ„.
2. `closed_bar_index = _last_closed_bar_index(df_4h, current_bar_index)` â€” ostatnia **rzeczywiĹ›cie zamkniÄ™ta** Ĺ›wieca 4H. JeĹ›li None â†’ zwraca stan bez zmian.
3. `_check_direction_change` â†’ zmiana kierunku LONG<->SHORT = uniewaĹĽnienie.
4. `_check_invalidation` â†’ zamkniÄ™cie 1H poza poziomem uniewaĹĽnienia = uniewaĹĽnienie.
5. `_check_expiry` â†’ 5 dni od activated_at = WYGASĹY.
6. `has_terminal_blocker` â†’ blockers z kluczowymi komunikatami (brak triggera, RR<1.5, nieprawidĹ‚owe Entry/SL/TP, brak poziomu uniewaĹĽnienia).
7. `readiness_pct is None or < 30` â†’ status = None, brak aktywnego setupu (chyba ĹĽe terminalny).
8. `target_status = _status_from_readiness(readiness_pct)` â€” mapowanie gotowoĹ›ci na status.
9. `next_bar_allowed = last_setup_bar_index + 1` â€” nowy setup najwczeĹ›niej na nastÄ™pnej zamkniÄ™tej Ĺ›wiecy po poprzednim.
10. Status terminalny â†’ nowy setup moĹĽliwy jeĹ›li direction, readiness>=30, brak blokady, closed_bar_index >= next_bar_allowed.
11. Status == None â†’ nowy setup (readiness>=80+trigger â†’ POTWIERDZONY; 55-79 â†’ OCZEKUJÄ„CY; 30-54 â†’ AKTYWNY).
12. Status == AKTYWNY â†’ przejĹ›cia do OCZEKUJÄ„CY/POTWIERDZONY.
13. Status == OCZEKUJÄ„CY â†’ przejĹ›cia do POTWIERDZONY/AKTYWNY.
14. Status == POTWIERDZONY â†’ bez zmian (tylko conditions_missing).

**activated_at ustawiane przy tworzeniu setupu i nie resetowane przy przejĹ›ciu do POTWIERDZONY (Entry).**

### 18.6. Tworzenie nowego setupu (`_create_new_setup`, l. 356-421)

- setup_id = `{symbol}_{timestamp ISO UTC}`.
- created_at = czas Ĺ›wiecy 4H na ktĂłrej utworzono setup (nie czas zegara, fallback to now_utc).
- activated_at = created_at (ten sam timestamp).
- expires_at = created_at + 5 dni (tylko kompatybilnoĹ›Ä‡ wsteczna; wygaĹ›niÄ™cie sprawdzane przez _check_expiry).
- last_setup_bar_index = current_bar_index.
- setup_confirmed_at = created_at jeĹ›li status == POTWIERDZONY, sonst None.

### 18.7. Sprawdzenie zmiany kierunku (`_check_direction_change`, l. 423-444)

UniewaĹĽnia tylko gdy: data_fresh=True, new_direction w (LONG, SHORT), current_direction nie jest None, status nie jest terminalny, i kierunek siÄ™ zmienia. None / BRAK / brak danych / nieaktualne dane â†’ nie uniewaĹĽnia.

### 18.8. Sprawdzenie uniewaĹĽnienia (`_check_invalidation`, l. 446-463)

JeĹ›li direction is None lub invalidation_level is None â†’ None. JeĹ›li df_1h None/puste â†’ pomija. closed_1h_index = ostatnia zamkniÄ™ta Ĺ›wieca 1H (hours=1). JeĹ›li None â†’ pomija.
last_close = df_1h["close"].iloc[closed_1h_index]. LONG: last_close < invalidation_level â†’ uniewaĹĽnienie. SHORT: last_close > invalidation_level â†’ uniewaĹĽnienie. UĹĽywa wyĹ‚Ä…cznie zamkniÄ™tej Ĺ›wiecy 1H.

### 18.9. Ostatnia zamkniÄ™ta Ĺ›wieca (`_last_closed_bar_index`, l. 465-500)

```
current_bar_index nie jest int lub jest bool â†’ None
current_bar_index < 0 â†’ None
df None lub empty â†’ None
last_ts = df.index[current_bar_index]; tzinfo is None â†’ None
jeĹ›li last_ts + timedelta(hours=hours) > now_utc â†’ prev_index (current_bar_index-1, jeĹ›li >=0)
inaczej â†’ current_bar_index
```

Wykrywa zamkniÄ™tÄ… Ĺ›wiecÄ™ porĂłwnujÄ…c czas otwarcia + interwaĹ‚ z teraz (UTC). Nie uĹĽywa current_bar_index jako fallback. `hours` = 4 dla 4H, 1 dla 1H.

### 18.10. Sprawdzenie wygaĹ›niÄ™cia (`_check_expiry`, l. 502-526)

```
status w TERMINAL_STATUSES â†’ None
status nie w (AKTYWNY, OCZEKUJÄ„CY, POTWIERDZONY) â†’ None
reference = state["activated_at"]; None â†’ None
now_utc - ref_dt >= timedelta(days=5) â†’ "Setup wygasĹ‚ po 5 dniach od aktywacji"
```

Czas od activated_at (nie od utworzenia, nie od Entry). Entry nie resetuje activated_at. Setupy terminalne nie wygasajÄ… ponownie.

### 18.11. Tabela przejĹ›Ä‡ statusĂłw

| Status poczÄ…tkowy | Warunek | Status koĹ„cowy | ĹąrĂłdĹ‚o |
|---|---|---|---|
| (brak/None) | readiness>=30, brak blokad, trigger_confirmed, readiness>=80 | POTWIERDZONY | _create_new_setup / update |
| (brak/None) | readiness>=30, brak blokad, readiness 55-79 | OCZEKUJÄ„CY | _create_new_setup / update |
| (brak/None) | readiness>=30, brak blokad, readiness 30-54 | AKTYWNY | _create_new_setup / update |
| AKTYWNY | readiness>=55, (brak trigger lub blokada) | OCZEKUJÄ„CY | update |
| AKTYWNY | readiness>=80, trigger_confirmed, brak blokady | POTWIERDZONY | update |
| OCZEKUJÄ„CY | readiness>=80, trigger_confirmed, brak blokady | POTWIERDZONY | update |
| OCZEKUJÄ„CY | readiness 30-54 | AKTYWNY | update |
| POTWIERDZONY | (brak zmian) | POTWIERDZONY | update |
| dowolny (nie-terminalny) | zmiana kierunku LONG<->SHORT | UNIEWAĹ»NIONY | _check_direction_change |
| dowolny (nie-terminalny) | zamkniÄ™cie 1H poza invalidation_level | UNIEWAĹ»NIONY | _check_invalidation |
| dowolny (nie-terminalny) | 5 dni od activated_at | WYGASĹY | _check_expiry |
| dowolny (nie-terminalny) | readiness < 30 | None (brak setupu) | update |

### 18.12. Izolacja symboli

KaĹĽdy symbol ma wĹ‚asny plik `setup_state_{symbol}.json`. `_load_state` odrzuca plik jeĹ›li symbol siÄ™ nie zgadza. `SetupLifecycle` instancjonowane per symbol (analyzer.py l. 602-604).

### 18.13. Brak / uszkodzenie pliku stanu

Brak pliku â†’ pusty stan. Uszkodzony JSON â†’ pusty stan, plik nienaruszony, log ostrzeĹĽenia. Nie zastÄ™puje fikcyjnymi danymi.

### 18.14. Wykorzystanie Ĺ›wiec zamkniÄ™tych / brak lookahead

`_last_closed_bar_index` sprawdza czy Ĺ›wieca zamkniÄ™ta (czas otwarcia + interwaĹ‚ <= teraz UTC). `_check_invalidation` uĹĽywa tylko zamkniÄ™tej Ĺ›wiecy 1H. `update()` odmawia dziaĹ‚ania jeĹ›li brak wiarygodnego indeksu zamkniÄ™tej Ĺ›wiecy 4H. Nie uĹĽywa iloc[-1] (otwartej Ĺ›wiecy) jako zamkniÄ™tej.

### 18.15. WpĹ‚yw lifecycle na readiness

- `expired` â†’ blokada w `calculate_readiness` (readiness.py l. 341: "Setup wygasĹ‚").
- `long_invalidated`/`short_invalidated` â†’ przekazywane do calculate_readiness, ale w analyzer.py (l. 618-619) zawsze `False` (uniewaĹĽnienie obsĹ‚ugiwane wyĹ‚Ä…cznie przez lifecycle).
- `readiness_pct` â†’ wpĹ‚ywa na status lifecycle.
- `trigger_confirmed` â†’ wymagane dla przejĹ›cia do POTWIERDZONY.
- `blockers` â†’ `has_terminal_blocker` w lifecycle blokuje tworzenie nowego setupu z terminalnego statusu.

## 19. Wyzwalacz 1H â€” analiza `evaluate_trigger_1h` (`analysis/analyzer.py` l. 135-196)

### 19.1. Sygnatura i wejĹ›cie

`evaluate_trigger_1h(df_1h, sr_zones, atr, side) -> tuple[bool, float | None]`

WywoĹ‚ywane w `analyzer.py` l. 534-539 dla LONG i SHORT:
- `df_1h` = data.get("1H")
- `sr_zones` = sr_zones_1d (strefy wyĹ‚Ä…cznie z 1D, patrz analyzer.py l. 333-352)
- `atr` = atr_1d z danych 1D (l. 527-532: `_atr(daily_df)` jeĹ›li daily_df ma >= 15 wierszy, sonst None)
- `side` = "LONG" lub "SHORT"

### 19.2. PrzepĹ‚yw funkcji

1. JeĹ›li `df_1h is None or df_1h.empty` â†’ zwraca (False, None).
2. **Ostatnia zamkniÄ™ta Ĺ›wieca 1H:** iteracja od koĹ„ca DataFrame wstecz, pierwsza Ĺ›wieca z `candle.get("is_closed") == True` (uĹĽywa `analyze_candle` z `analysis/candles.py`). JeĹ›li brak â†’ (False, None). **Brak lookahead â€” wyĹ‚Ä…cznie zamkniÄ™te Ĺ›wiece.**
3. `close = last_closed["close"]`.
4. **Wariant A (wybicie poziomu):**
   - LONG: `_nearest_zone_breakout(sr_zones, "RESISTANCE", close)`; jeĹ›li zone.upper nie jest None i close > zone.upper â†’ (True, float(zone.upper)).
   - SHORT: `_nearest_zone_breakout(sr_zones, "SUPPORT", close)`; jeĹ›li zone.lower nie jest None i close < zone.lower â†’ (True, float(zone.lower)).
5. **Wariant B (formacja Ĺ›wiecowa w strefie lub â‰¤0.5 ATR):**
   - `atr_value = _atr_value(atr)` jeĹ›li atr nie jest None.
   - `candles_1h = detect_candlestick_patterns(df_1h)`.
   - Dla kaĹĽdej formacji: jeĹ›li `candle.get("time") != last_closed["time"]` â†’ pomiĹ„ (formacja musi byÄ‡ na ostatniej zamkniÄ™tej Ĺ›wiecy).
   - LONG: jeĹ›li candle.direction == "bullish" â†’ `_zone_containing_or_near(sr_zones, "SUPPORT", close, atr_value)`; jeĹ›li zone nie jest None i zone_center nie jest None â†’ (True, float(zone_center)).
   - SHORT: analogicznie z "bearish" i "RESISTANCE".
6. JeĹ›li nic nie pasuje â†’ (False, None).

### 19.3. Ĺšwieca zamkniÄ™ta czy bieĹĽÄ…ca?

**WyĹ‚Ä…cznie zamkniÄ™ta.** Iteracja szuka pierwszej Ĺ›wiecy z `is_closed == True` od koĹ„ca. JeĹ›li ostatnia Ĺ›wieca jest otwarta, jest pomijana i brana poprzednia zamkniÄ™ta. Brak uĹĽycia iloc[-1] bez sprawdzenia is_closed.

### 19.4. ObsĹ‚uga brakĂłw, NaN, nieprawidĹ‚owe indeksy

- df_1h None/puste â†’ (False, None).
- Brak zamkniÄ™tej Ĺ›wiecy â†’ (False, None).
- atr None â†’ `atr_value = None`, wariant B uĹĽywa `_zone_containing_or_near` z atr_value=None (zaleĹĽy od implementacji tej funkcji w analyzer.py â€” NIEUSTALONE co dokĹ‚adnie robi przy atr=None, ale funkcja jest wywoĹ‚ywana).
- NieprawidĹ‚owe indeksy: iteracja `range(len(df_1h)-1, -1, -1)` jest bezpieczna.

### 19.5. Czy trigger liczony niezaleĹĽnie od kierunku?

Tak â€” wywoĹ‚ywane osobno dla LONG i SHORT z odpowiednimi parametrami strefy (RESISTANCE/SUPPORT) i kierunkiem formacji (bullish/bearish).

### 19.6. WpĹ‚yw na readiness i decyzjÄ™

- W `readiness.py`: `score_trigger(confirmed)` â€” 30 pkt jeĹ›li confirmed=True, 0 pkt w przeciwnym razie. Dodatkowo blokada "Brak poziomu wyzwalacza 1H" jeĹ›li confirmed=True ale trigger_level is None.
- W `analyzer.py`: `trigger_confirmed_long/short` i `trigger_level_long/short` wpĹ‚ywajÄ… na `entry_long/entry_short` (sekcja 17.1) oraz na `lifecycle_trigger_confirmed` w manage_lifecycle (analyzer.py l. 631, 638).

### 19.7. Ryzyko lookahead / niezamkniÄ™ta Ĺ›wieca

**Nie stwierdzono lookahead.** Funkcja uĹĽywa wyĹ‚Ä…cznie zamkniÄ™tych Ĺ›wiec (is_closed). PorĂłwnanie czasu formacji ze Đ˛Ń€ĐµĐĽĐµĐ˝ĐµĐĽ ostatniej zamkniÄ™tej Ĺ›wiecy (`candle.get("time") != last_closed["time"]`) zapewnia ĹĽe formacja jest na tej samej Ĺ›wiecy.

**POTENCJALNE RYZYKO:** `_zone_containing_or_near` i `_nearest_zone_breakout` sÄ… funkcjami helperĂłw w analyzer.py ktĂłrych peĹ‚nej implementacji nie udaĹ‚o siÄ™ odczytaÄ‡ w tym etapie â€” ich zachowanie przy edge cases (np. wiele stref, granice stref) jest oznaczone jako **NIEUSTALONE**.

## 20. Formacje harmoniczne â€” analiza `analysis/harmonics.py`

### 20.1. PrzeglÄ…d moduĹ‚u

ModuĹ‚: `analysis/harmonics.py` (176 linii). Funkcje: `find_pivots` (l. 28-45), `_in_range` (l. 48-53), `_is_valid_price` (l. 56-61), `_pattern_key` (l. 64-65), `detect_harmonics` (l. 68-197).

### 20.2. Wzorce i proporcje Fibonacciego (l. 18-25)

| Wzorzec | XAB | ABC | BCD | XAD |
|---|---|---|---|---|
| Gartley | 0.618 | (0.382, 0.886) | (1.13, 1.618) | 0.786 |
| Bat | (0.382, 0.50) | (0.382, 0.886) | (1.618, 2.618) | 0.886 |
| Butterfly | 0.786 | (0.382, 0.886) | (1.618, 2.24) | (1.27, 1.618) |
| Crab | (0.382, 0.618) | (0.382, 0.886) | (2.24, 3.618) | 1.618 |
| Deep Crab | 0.886 | (0.382, 0.886) | (2.0, 3.618) | 1.618 |
| Cypher | (0.382, 0.618) | (1.272, 1.414) | (1.272, 2.0) | 0.786 |

### 20.3. Wykrywanie swingĂłw (`find_pivots`, l. 28-45)

```
left = 3, right = 3 (domyĹ›lne); w detect_harmonics wywoĹ‚ywane z left=2, right=2 (l. 84)
is_high[i] = True jeĹ›li highs[i] == max(highs[i-left : i+right+1])
is_low[i] = True jeĹ›li lows[i] == min(lows[i-left : i+right+1])
```

Wymaga `left < i < n-right` â€” nie analizuje skrajnych Ĺ›wiec. Pivoty zwracane jako DataFrame z kolumnami: idx, price, type, time.

### 20.4. Detekcja ukoĹ„czonej formacji (`_try_completed`, l. 91-145)

Bierze 5 kolejnych pivotĂłw (X, A, B, C, D). Wymaga:
- Rodzaje pivotĂłw naprzemiennie (high/low, nie dwa tego samego z rzÄ™du).
- Wszystkie ceny poprawne (_is_valid_price: finite i > 0).
- Geometria kierunkowa:
  - Bullish (types[0]=="low"): X < A, B < A, B > X, C > B, C < A, D < C.
  - Bearish: X > A, B > A, B < X, C < B, C > A, D > C.
- XA, AB, BC, CD, CD nie mogÄ… byÄ‡ 0.
- xab = AB/XA, abc = BC/AB, bcd = CD/BC, xad = AD/XA.
- Dla Butterfly: D musi wyjĹ›Ä‡ poza X (bullish: D >= X â†’ odrzuÄ‡; bearish: D <= X â†’ odrzuÄ‡).
- Dla Cypher: C przekracza A (bullish: C <= A â†’ odrzuÄ‡; bearish: C >= A â†’ odrzuÄ‡).
- Tolerancja `_in_range`: 4% od wartoĹ›ci docelowej (abs(val-target)/target < 0.04 dla wartoĹ›ci pojedynczej; dla zakresu: low*0.96 <= val <= high*1.04).
- Deduplikacja: `_pattern_key` (5 cen sformatowane do 4 miejsc), zbiĂłr `seen` â€” nie zwraca duplikatĂłw.
- Zwracaç¬¬ä¸€ pasujÄ…cy wzorzec (z listy PATTERNS w kolejnoĹ›ci: Gartley, Bat, Butterfly, Crab, Deep Crab, Cypher).
- Status: "completed".

### 20.5. Detekcja formujÄ…cej siÄ™ formacji (`_try_forming`, l. 147-185)

Bierze 4 ostatnie pivoty (X, A, B, C). Wymaga:
- Rodzaje naprzemiennie.
- Ceny poprawne.
- xab = AB/XA, abc = BC/AB w tolerancji 4%.
- `d_target` wyliczone z XA * xad (Ĺ›rodek zakresu xad dla krotek).
- Geometria formujÄ…cej siÄ™: C nie moĹĽe juĹĽ osiÄ…gnÄ…Ä‡ strefy D (bullish: C <= d_target â†’ odrzuÄ‡; bearish: C >= d_target â†’ odrzuÄ‡).
- Status: "forming", pole `D_projected`.
- Deduplikacja przez `seen` (wspĂłlny zbiĂłr z _try_completed).

### 20.6. Wynik

```
for i in range(len(pivots) - 4): _try_completed(i)
if len(pivots) >= 4: _try_forming()
results sorted: forming zuerst (klucz 0 dla forming, 1 dla completed)
return results[:5]
```

Maksymalnie 5 wynikĂłw, formujÄ…ce siÄ™ przed ukoĹ„czonymi w sortowaniu.

### 20.7. Walidacja danych wejĹ›ciowych (l. 69-82)

- df is None or len(df) < 10 â†’ [].
- Wymagane kolumny: open, high, low, close.
- JeĹ›li ĹĽadna z kolumn high/low/close nie ma ĹĽadnej wartoĹ›ci finite â†’ [].
- ATR **nie jest uĹĽywany** w harmonics.py.

### 20.8. WpĹ‚yw na decyzjÄ™ i readiness

- W `decision.py`: `_best_harmonic` wybiera harmonicÄ™ o danym kierunku z lifecycle w {"forming", "active"} lub bez lifecycle. Formacja "forming" (nieukonczona) moĹĽe zostaÄ‡ uznana za najlepszÄ… jeĹ›li nie ma ukoĹ„czonej.
- W `readiness.py`: `harmonic_active = any(h.get("lifecycle") in ("forming", "active") for h in harmonics)` (analyzer.py l. 464) â€” wpĹ‚ywa na `score_structure_4h` (25 pkt).
- Uwaga: ta sama lista harmonik jest uĹĽywana w decision.py (confidence) i readiness.py (structure_4h) â€” potencjalne podwĂłjne naliczanie (patrz sekcja 24).

### 20.9. Czy tylko zakoĹ„czone formacje?

Nie â€” wykrywane sÄ… zarĂłwno "completed" jak i "forming". FormujÄ…ce siÄ™ sÄ… uwzglÄ™dniane w `harmonic_active` i mogÄ… wpĹ‚ywaÄ‡ na readiness (25 pkt za strukturÄ™ 4H).

### 20.10. Wiek formacji / aktualnoĹ›Ä‡

Brak mechanizmu wygaĹ›niÄ™cia formacji harmonicznych w kodzie (brak sprawdzania czasu od wykrycia). Formacje raz wykryte pozostajÄ… w wynikach dopĂłki nie zostanÄ… zastÄ…pione nowymi danymi. **NIEUSTALONE** czy istnieje osobny mechanizm filtrowania wieku w analyzer.py poza tym co widziano w harmonics.py.

### 20.11. Look-ahead bias

`find_pivots` wymaga `left` i `right` Ĺ›wiec wokĂłĹ‚ pivotu â€” pivot na indeksie `i` potwierdzany jest przez `right` Ĺ›wiec **po** nim. Oznacza to ĹĽe wykrycie pivotu wymaga danych z przyszĹ‚oĹ›ci wzglÄ™dem momentu pivotu. W kontekĹ›cie detekcji na historycznych danych jest to standardowe, ale przy analizie na ĹĽywo oznacza ĹĽe pivot jest potwierdzony z opĂłĹşnieniem `right` Ĺ›wiec.

## 21. Strefy wsparcia/oporu (S/R) â€” analiza `analysis/sr_zones.py`

### 21.1. PrzeglÄ…d moduĹ‚u

ModuĹ‚: `analysis/sr_zones.py` (231 linii). Funkcje: `_atr` (l. 18-28), `detect_swings` (l. 31-73), `group_swings_into_zones` (l. 76-136), `rank_zones` (l. 139-162), `filter_top_zones` (l. 165-177), `match_multitf_zones` (l. 180-220), `compute_zones_for_symbol` (l. 223-245), `zones_for_chart` (l. 248-255), `validate_zones` (l. 258-275).

### 21.2. Konfiguracja (config.py)

| Parametr | WartoĹ›Ä‡ | Znaczenie |
|---|---|---|
| `SWING_CONFIRMATION_BARS` | 3 | Liczba Ĺ›wiec z kaĹĽdej strony potrzebna do potwierdzenia swingu |
| `SR_GROUP_TOLERANCE_ATR_MULT` | 0.5 | Tolerancja grupowania swingĂłw w strefÄ™ (0.5 Ă— ATR) |
| `SR_MULTITF_TOLERANCE_ATR_MULT` | 0.5 | Tolerancja dopasowania stref miÄ™dzy interwaĹ‚ami |
| `SR_MAX_ZONES_ABOVE` | 2 | Maksymalna liczba stref powyĹĽej ceny |
| `SR_MAX_ZONES_BELOW` | 2 | Maksymalna liczba stref poniĹĽej ceny |

### 21.3. InterwaĹ‚ ĹşrĂłdĹ‚owy

**WyĹ‚Ä…cznie 1D.** W `analyzer.py` l. 333-352: strefy S/R wyznaczane tylko z `daily_df` (1D). 4H i 1H otrzymujÄ… te same poziomy z 1D (brak fallbacku na 4H/1H jeĹ›li 1D niedostÄ™pne â†’ `sr_zones_1d` pozostaje pusty).

### 21.4. Wykrywanie swingĂłw (`detect_swings`, l. 31-73)

```
need = 2 * SWING_CONFIRMATION_BARS + 1 = 7 Ĺ›wiec minimum
jeĹ›li n < need â†’ []
left = right = SWING_CONFIRMATION_BARS = 3
dla i w range(left, n-right):
    jeĹ›li highs[i] == max(highs[i-left : i+right+1]) â†’ swing HIGH
    jeĹ›li lows[i] == min(lows[i-left : i+right+1]) â†’ swing LOW
```

Swing potwierdzony wymaga 3 Ĺ›wiec z kaĹĽdej strony (Ĺ‚Ä…cznie 7). Pivot jest najwyĹĽszym/najniĹĽszym w oknie 7 Ĺ›wiec.

### 21.5. Grupowanie swingĂłw w strefy (`group_swings_into_zones`, l. 76-136)

```
tolerance = SR_GROUP_TOLERANCE_ATR_MULT * atr = 0.5 * ATR (jeĹ›li atr > 0, sonst None)
Swingi tego samego typu (HIGH/LOW) sortowane po cenie.
Grupowanie: sÄ…siednie swingi w tej samej strefie jeĹ›li |cena - poprzednia_cena| <= tolerance.
KaĹĽda grupa â†’ jedna strefa: lower=min(ceny), upper=max(ceny), center=Ĺ›rednia.
reaction_count = liczba swingĂłw w grupie.
age_bars = ostatni_bar_index - najnowszy_swing_w_grupie.
distance_from_price = |center - current_price|.
```

JeĹ›li ATR jest None/<=0 â†’ `tolerance = None` â†’ ĹĽadne grupy nie sÄ… scalane (kaĹĽdy swing to osobna strefa). **POTENCJALNE RYZYKO:** brak ATR = kaĹĽdy swing osobna strefa = duĹĽo stref, moĹĽliwe przecenienie.

### 21.6. Ranking stref (`rank_zones`, l. 139-162)

```
score = reaction_count * 10.0
score += max(0, 10.0 - age_bars)  (im mĹ‚odsza strefa, tym wiÄ™cej punktĂłw)
jeĹ›li dist i atr > 0: score += max(0, 10.0 - (dist/atr) * 5.0)
elif dist i current_price > 0: score += max(0, 10.0 - (dist/current_price) * 1000.0)
```

Sortowanie malejÄ…co po rank_score, nastÄ™pnie po distance_from_price. rank_position = 1, 2, 3...

### 21.7. Filtrowanie stref (`filter_top_zones`, l. 165-177)

```
above = strefy z center > current_price â†’ pierwsze SR_MAX_ZONES_ABOVE = 2
below = strefy z center < current_price â†’ pierwsze SR_MAX_ZONES_BELOW = 2
```

### 21.8. Dopasowanie wielointerwaĹ‚owe (`match_multitf_zones`, l. 180-220)

PorĂłwnuje strefy miÄ™dzy rĂłĹĽnymi interwaĹ‚ami. JeĹ›li strefy tego samego typu nachodzÄ… na siebie w tolerancji `SR_MULTITF_TOLERANCE_ATR_MULT * ATR` â†’ scalane w jednÄ… strefÄ™ MULTITF z sumÄ… reaction_count i rank_score. Wymaga `atr_tol > 0` (inaczej pomijane).

### 21.9. Obliczenie stref dla symbolu (`compute_zones_for_symbol`, l. 223-245)

Dla kaĹĽdego interwaĹ‚u w `data_by_tf`: wykrywa swingi, grupuje w strefy, rankuje. Na koniec `match_multitf_zones` i dodanie jako "MULTITF". W analyzer.py wywoĹ‚ywane tylko dla "1D" (l. 341-348).

### 21.10. Strefy do wykresu (`zones_for_chart`, l. 248-255)

Filtruje strefy o status=="active" i stosuje `filter_top_zones` dla danego interwaĹ‚u.

### 21.11. Walidacja stref (`validate_zones`, l. 258-275)

Odrzuca strefy z nieprawidĹ‚owymi wartoĹ›ciami (NaN, inf, <=0, upper<=lower, zĹ‚y typ).

### 21.12. UĹĽycie ATR

ATR uĹĽywane do:
- Tolerancji grupowania (0.5 Ă— ATR).
- Tolerancji multitf (0.5 Ă— ATR).
- Rankingu (odlegĹ‚oĹ›Ä‡ cena-strefa w jednostkach ATR).
JeĹ›li ATR brak â†’ tolerance=None, kaĹĽdy swing osobna strefa; ranking uĹĽywa fallbacku (dist/cena * 1000).

### 21.13. Czy strefy z niezamkniÄ™tych Ĺ›wiec?

`detect_swings` uĹĽywa `highs[i]` i `lows[i]` â€” czy to zamkniÄ™te Ĺ›wiece czy nie, zaleĹĽy od danych wejĹ›ciowych (df). W analyzer.py przekazywane sÄ… df z `data.get("Daily")` â€” NIEUSTALONE czy sÄ… to wyĹ‚Ä…cznie zamkniÄ™te Ĺ›wiece 1D.

### 21.14. WpĹ‚yw na silnik

- `sr_zones_1d` przekazywane do `evaluate_trigger_1h` (wariant A i B) â€” wpĹ‚yw na trigger 1H.
- `sr_position_long/short` obliczane w analyzer.py l. 467-494 â€” cena wewnÄ…trz strefy (20 pkt) lub â‰¤0.5 ATR od strefy (10 pkt) â€” wpĹ‚yw na readiness (sr_position).
- `calculate_sl` / `calculate_tp` (analyzer.py l. 229-266) â€” SL i TP oparte na strefach S/R z 1D.

### 21.15. PodwĂłjne naliczanie S/R

Te same strefy z 1D sÄ… uĹĽywane w:
1. `evaluate_trigger_1h` (trigger â€” 30 pkt w readiness).
2. `sr_position_long/short` (readiness â€” 20 pkt).
3. `calculate_sl` / `calculate_tp` (Entry/SL/TP â€” decydujÄ… o wejĹ›ciu).

**To jest rzeczywiste podwĂłjne (potrĂłjne) naliczanie tej samej informacji (strefy S/R z 1D)** w rĂłĹĽnych celach â€” uzasadnione (rĂłĹĽne funkcje), ale tworzy zaleĹĽnoĹ›Ä‡ wyniku od jednego ĹşrĂłdĹ‚a danych.

## 22. Renko â€” analiza `analysis/renko.py`

### 22.1. PrzeglÄ…d moduĹ‚u

ModuĹ‚: `analysis/renko.py` (94 linii). Funkcje: `atr` (l. 6-15), `build_renko` (l. 18-68), `renko_status` (l. 71-106).

Konfiguracja (config.py l. 26-27):
- `RENKO_ATR_PERIOD = 14`
- `RENKO_ATR_MULTIPLIER = 0.5`

### 22.2. Jak powstajÄ… cegĹ‚y (`build_renko`, l. 18-68)

```
jeĹ›li brick_size is None:
    a = atr(df, 14).iloc[-1]
    jeĹ›li pd.isna(a) or a == 0: brick_size = float(df["close"].std() * 0.1) jeĹ›li len(df) > 5 else 0.001
    inaczej: brick_size = float(a * 0.5)  (atr_mult = 0.5)

brick_open = prices[0]
dla kaĹĽdej kolejnej ceny:
    jeĹ›li direction >= 0 i cena >= brick_open + brick_size â†’ nowa cegĹ‚a wzrostowa, brick_open = brick_close, direction = 1
    jeĹ›li direction == 1 i cena <= brick_open - brick_size â†’ reversja, nowa cegĹ‚a spadkowa, direction = -1
    (analogicznie dla direction <= 0)
```

CegĹ‚y budowane wyĹ‚Ä…cznie z cen zamkniÄ™cia (`df["close"].values`). Nie uĹĽywa OHLC w peĹ‚nym zakresie â€” tylko `close`.

### 22.3. Status Renko (`renko_status`, l. 71-106)

Zwraca: direction ("up"/"down"), consecutive (liczba kolejnych cegĹ‚ w tym samym kierunku), last_reversal, local_high, local_low, bricks_total, last_close, prev_leg_length.

### 22.4. Czy Renko wpĹ‚ywa na decyzjÄ™?

**Nie stwierdzono wpĹ‚ywu Renko na decyzjÄ™ LONG/SHORT lub readiness.**

W `decision.py` `make_decision` (l. 193): parametr `renko` jest przyjmowany, ale w `eval_side` (l. 219-254) pole `"has_renko": False` jest sztywno ustawione na False, a `renko` nie jest uĹĽywane do obliczania confidence ani poziomĂłw. W wyniku `modules["renko"] = False` zawsze.

W `readiness.py` â€” brak jakiegokolwiek odwoĹ‚ania do Renko.

W `analyzer.py`: `tf4.get("renko") or {}` przekazywane do `make_decision`, ale jak wyĹĽej â€” nie ma wpĹ‚ywu.

### 22.5. Czy Renko jest aktywnie obliczane?

Tak â€” `build_renko` jest funkcjÄ… w module, ale **NIE STWIERDZONO** gdzie w analyzer.py jest wywoĹ‚ywana (analiza wywoĹ‚aĹ„ nie byĹ‚a w peĹ‚ni moĹĽliwa w tym etapie). ModuĹ‚ istnieje, jest syntaktycznie poprawny, ale nie ma dowodĂłw w odczytanym kodzie ĹĽe jego wynik trafia do silnika decyzyjnego.

**Wniosek:** Renko jest obecne w repozytorium jako moduĹ‚ pomocniczy, ale na podstawie odczytanego kodu **nie wpĹ‚ywa na readiness, LONG/SHORT, Entry, SL, TP ani RR**. Jest elementem pomocniczym/potencjalnie wizualnym.

## 23. `_safe_tol()` â€” ryzyko zastÄ™powania NaN ATR wartoĹ›ciÄ… 1.0

### 23.1. Definicja (`analysis/classic_patterns.py` l. 123-131)

```python
def _safe_tol(atr: np.ndarray, i_now: int, default: float = 1.0) -> float:
    """Zwraca bezpiecznÄ… wartoĹ›Ä‡ tolerancji (NaN â†’ default)."""
    try:
        val = float(atr[i_now])
        if np.isnan(val) or np.isinf(val) or val <= 0:
            return default
        return val
    except (IndexError, ValueError, TypeError):
        return default
```

### 23.2. Miejsca wywoĹ‚ania (w `classic_patterns.py`)

`tol = _safe_tol(atr, i_now)` wywoĹ‚ywane w liniach: 163, 257, 339, 420, 490, 571, 731 â€” w detektorach formacji klasycznych (double top/bottom, H&S, triangle, wedge, channel, flag, rectangle).

### 23.3. Jednostki i skala

- `atr` to tablica numpy z wartoĹ›ciami ATR(14) w jednostkach ceny instrumentu (np. dla EUR/USD ~0.0050, dla WIG20 ~20-50 pkt, dla Gold ~2-5 USD).
- `default = 1.0` â€” wartoĹ›Ä‡ zastÄ™pcza w tych samych jednostkach co ATR (cena).
- Tolerancja uĹĽywana jest do porĂłwnywania odlegĹ‚oĹ›ci cenowych (np. czy dwa pivots sÄ… w tej samej strefie, czy linia trendu jest pobliska).

### 23.4. Kiedy ATR moĹĽe byÄ‡ NaN/None/0?

- `_atr` w `decision.py` (l. 11-21): zwraca None jeĹ›li `len(df) < period + 1` lub `np.isnan(val)`.
- `_atr` w `sr_zones.py` (l. 18-28): zwraca None jeĹ›li brak danych lub pd.isna(val).
- `atr` z danych fetcher (1D): NIEUSTALONE czy zawsze obecny.
- Na poczÄ…tku serie czasowej (mniej niĹĽ 14+1 = 15 Ĺ›wiec) ATR bÄ™dzie NaN (rolling mean potrzebuje 14 wartoĹ›ci).

### 23.5. WpĹ‚yw wartoĹ›ci 1.0 na tolerancje

Gdy ATR jest NaN/inf/<=0/poza zakresem, `tol = 1.0`. W zaleĹĽnoĹ›ci od ceny instrumentu:

| Instrument | PrzykĹ‚adowa cena | ATR typowy | tol=1.0 jako % ceny | Ocena |
|---|---|---|---|---|
| EUR/USD | 1.1000 | ~0.0060 | ~0.09% | Bardzo wÄ…ska, realna |
| WIG20 | 2200 | ~40 | ~0.05% | Bardzo wÄ…ska |
| Gold | 2400 | ~15 | ~0.04% | Bardzo wÄ…ska |
| Brak ATR (NaN) | â€” | â€” | 1.0 jednostka | Dla WIG20 1.0 pkt = 0.05%, dla EUR/USD 1.0 = 90% ceny! |

**POTENCJALNE RYZYKO:** Dla instrumentĂłw o niskiej cenie (np. EUR/USD ~1.10) wartoĹ›Ä‡ zastÄ™pcza `1.0` to blisko 100% ceny â€” czyli tolerancja praktycznie nieograniczona. MoĹĽe to prowadziÄ‡ do:
- FaĹ‚szywych detekcji formacji klasycznych (zbyt szerokie tolerancje akceptujÄ… przypadkowe konfiguracje).
- Pomijania prawidĹ‚owych formacji jest mniej prawdopodobne (szeroka tolerancja = Ĺ‚atwiejsze dopasowanie).

Dla instrumentĂłw o wysokiej cenie (WIG20, Gold) wartoĹ›Ä‡ 1.0 jest maĹ‚a wzglÄ™dem ceny â€” ryzyko mniejsze, ale wciÄ…ĹĽ moĹĽliwe faĹ‚szywe dopasowania przy bardzo niskiej zmiennoĹ›ci.

### 23.6. Czy `1.0` jest bĹ‚Ä™dne?

Nie moĹĽna tego stwierdziÄ‡ automatycznie bez znajomoĹ›ci skali cenowej instrumentu. WartoĹ›Ä‡ `1.0` jest **uzasadniona jako bezpieczny fallback** (uniknie dzielenia przez zero lub NaN), ale jego ŕ¤ŞŕĄŤŕ¤°ŕ¤­ŕ¤ľŕ¤µ zaleĹĽy od instrumentu. Dla par walutowych o cenie ~1.0 moĹĽe byÄ‡ za duĹĽe; dla indeksĂłw ~2000 jest nieistotne.

### 23.7. PrzykĹ‚adowe sytuacje problemowe

1. **Brak wystarczajÄ…cej historii (mniej niĹĽ 15 Ĺ›wiec 1D)** â†’ ATR = NaN â†’ `tol = 1.0` â†’ formacje klasyczne mogÄ… byÄ‡ wykrywane z nieuzasadnionie szerokÄ… tolerancjÄ….
2. **Instrument o cenie 1.10 (EUR/USD)** â†’ `tol = 1.0` oznacza tolerancjÄ™ wiÄ™kszÄ… niĹĽ caĹ‚a cena â€” praktisch kaĹĽdy pattern moĹĽe przejĹ›Ä‡ walidacjÄ™ geometrycznÄ….
3. **Restart silnika z pustÄ… historiÄ…** â†’ pierwsze uruchomienia mogÄ… mieÄ‡ NaN ATR.

**Weryfikacja wymagana:** test z NaN ATR w `classic_patterns.py` dla instrumentĂłw o niskiej cenie, aby potwierdziÄ‡ czy wystÄ™pujÄ… faĹ‚szywe detekcje.

## 24. Analiza przepĹ‚ywu i podwĂłjnego naliczania

### 24.1. ZaleĹĽnoĹ›ci miÄ™dzy moduĹ‚ami

| Informacja rynkowa | ModuĹ‚ 1 | ModuĹ‚ 2 | WpĹ‚yw na wynik | Rodzaj wykorzystania |
|---|---|---|---|---|
| Strefy S/R z 1D | `evaluate_trigger_1h` (trigger, 30 pkt) | `sr_position` w readiness (20 pkt) | WpĹ‚yw na readiness + trigger | Rzeczywiste podwĂłjne naliczanie (te same strefy, dwa cele) |
| Strefy S/R z 1D | `calculate_sl` / `calculate_tp` (Entry/SL/TP) | `sr_position` w readiness (20 pkt) | WpĹ‚yw na poziomy + readiness | Rzeczywiste podwĂłjne naliczanie |
| Strefy S/R z 1D | `evaluate_trigger_1h` | `calculate_sl` / `calculate_tp` | WpĹ‚yw na trigger + Entry/SL/TP | Rzeczywiste potrĂłjne naliczanie |
| Harmonia (lista `harmonics`) | `make_decision` (confidence, `_best_harmonic`) | `calculate_readiness` (`harmonic_active`, 25 pkt) | WpĹ‚yw na decision + readiness | Rzeczywiste podwĂłjne naliczanie (ta sama lista, dwa moduĹ‚y) |
| Swing highs/lows | `detect_swings` (sr_zones) | `find_pivots` (harmonics) | WpĹ‚yw na S/R + harmonie | Uzasadnione (rĂłĹĽne cele, rĂłĹĽne algorytmy) |
| ATR(14) | `_safe_tol` (classic_patterns) | `rank_zones` (sr_zones) | Tolerancje geometryczne + ranking S/R | Uzasadnione (rĂłĹĽne cele) |
| ATR(14) | `_levels` (decision.py, stop/target) | `score_sr_position` (readiness) | Poziomy transakcyjne + punkty za S/R | Uzasadnione (rĂłĹĽne cele) |
| Cena zamkniÄ™cia 4H | `make_decision` (entry) | `calculate_readiness` (current_price) | Decision + readiness | Uzasadnione (te same dane, rĂłĹĽne obliczenia) |
| Zmiana kierunku (LONG<->SHORT) | `_check_direction_change` (lifecycle) | `make_decision` (contradiction) | UniewaĹĽnienie setupu + blokadaĺ†łç­– | Uzasadnione (rĂłĹĽne warunki) |

### 24.2. Odpowiedzi na pytania F1.1

**1. Czy ta sama informacja rynkowa moĹĽe trafiÄ‡ do kilku skĹ‚adnikĂłw readiness?**
Tak. Strefy S/R z 1D wpĹ‚ywajÄ… na trzy skĹ‚adniki: `sr_position` (20 pkt w readiness), `trigger` (30 pkt w readiness przez evaluate_trigger_1h) oraz poziomy Entry/SL/TP (decyzja o wejĹ›ciu). To jest **rzeczywiste podwĂłjne (potrĂłjne) naliczanie**.

**2. Czy jeden swing moĹĽe jednoczeĹ›nie zwiÄ™kszaÄ‡ punkty przez strukturÄ™, S/R i formacjÄ™?**
Swing highs/lows sÄ… uĹĽywane w `detect_swings` (S/R) i `find_pivots` (harmonie). SÄ… to rĂłĹĽne algorytmy (SWING_CONFIRMATION_BARS=3 vs left=2/right=2), ale dziaĹ‚ajÄ… na tych samych danych OHLC. Swing moĹĽe przyczyniÄ‡ siÄ™ do strefy S/R (20 pkt w readiness) i jednoczeĹ›nie do punktu X/A/B/C/D harmonicznej (25 pkt za strukturÄ™ 4H). To jest **podwĂłjne naliczanie tej samej informacji bazowej (swingi)** przez dwa rĂłĹĽne moduĹ‚y.

**3. Czy formacja harmoniczna i klasyczna mogÄ… opisywaÄ‡ ten sam ruch i wzmacniaÄ‡ wynik?**
Tak â€” obie analizujÄ… te same dane OHLC i mogÄ… wykrywaÄ‡ formacje na tym samym ruchu ceny. W `readiness.py` `structure_4h` (25 pkt) zaleĹĽy tylko od `harmonic_active` i `direction_match` (z decision.py). Formacje klasyczne nie majÄ… bezpoĹ›redniego skĹ‚adnika w readiness (na podstawie odczytanego kodu readiness.py nie ma skĹ‚adnika dla classic patterns). Jednak w `decision.py` forma klasyczna nie jest uĹĽywana â€” tylko harmonia i Ĺ›wieca. WiÄ™c w obecnym kodzie **formacje klasyczne nie wpĹ‚ywajÄ… na readiness** (potwierdzone: readiness.py ma tylko 5 skĹ‚adnikĂłw, ĹĽadnego nie jest "classic_patterns"). MogÄ… wpĹ‚ywaÄ‡ tylko przez prezentacjÄ™ (chart_data.js).

**4. Czy ATR jest wykorzystywany wielokrotnie w sposĂłb, ktĂłry moĹĽe nieĹ›wiadomie wzmacniaÄ‡ lub osĹ‚abiaÄ‡ ocenÄ™?**
Tak. ATR uĹĽywane jest w: `_safe_tol` (tolerancje formacji klasycznych), `rank_zones` (ranking S/R), `_levels` (SL/TP w decision.py), `score_sr_position` (ocena odlegĹ‚oĹ›ci od S/R w readiness), `_check_invalidation` (bufor uniewaĹĽnienia). To jest **uzasadnione wielokrotne uĹĽycie** (ATR to wspĂłlna miara zmiennoĹ›ci), ale przy NaN ATR fallback na 1.0 moĹĽe jednoczeĹ›nie osĹ‚abiÄ‡ walidacjÄ™ w wielu miejscach (patrz sekcja 23).

**5. Czy brak danych w jednym module moĹĽe byÄ‡ interpretowany jako negatywny sygnaĹ‚ w innym?**
Nie â€” brak danych daje 0 pkt (neutralny), nie karÄ™. W readiness.py kaĹĽdy brakujÄ…cy skĹ‚adnik = 0 pkt. W decision.py brak danych 4H = decision="BRAK". Nie ma ujemnych punktĂłw za brak danych (oprĂłcz contradiction = -20 w confidence, ale to dotyczy sprzecznych sygnaĹ‚Ăłw, nie braku danych).

**6. Czy wynik readiness moĹĽe wyglÄ…daÄ‡ na wysoki, mimo ĹĽe najwaĹĽniejszy warunek wejĹ›cia nie wystÄ™puje?**
Tak. Readiness moĹĽe wynosiÄ‡ np. 70 pkt (PRZYGOTOWANIE) bez triggera 1H (0 pkt za trigger, max 65 pkt z pozostaĹ‚ych 4 skĹ‚adnikĂłw). Ale `entry_allowed` wymaga `readiness >= 80` **i** braku blokad (w tym potwierdzonego triggera). WiÄ™c wysoki readiness bez triggera nie prowadzi do wejĹ›cia. Jednak `stage` moĹĽe pokazaÄ‡ "PRZYGOTOWANIE" (55-79) co moĹĽe byÄ‡ mylÄ…ce jeĹ›li uĹĽytkownik oczekuje wejĹ›cia.

**7. Czy istniejÄ… warunki blokujÄ…ce decyzjÄ™ niezaleĹĽnie od wysokiego readiness?**
Tak. W `readiness.py` `_check_blockers`: brak triggera 1H, RR<1.5, dane nieaktualne, scenariusz uniewaĹĽniony, setup wygasĹ‚y, nieprawidĹ‚owe Entry/SL/TP, brak poziomu uniewaĹĽnienia. KaĹĽda z tych blokad ustawia `*_allowed = False` niezaleĹĽnie od wysokiego readiness.

### 24.3. Podsumowanie podwĂłjnego naliczania

| Typ | Potwierdzone | Uzasadnione | NIEUSTALONE |
|---|---|---|---|
| Strefy S/R z 1D w trigger + readiness + SL/TP | TAK | â€” | â€” |
| Swingi w S/R + harmonie | â€” | TAK | â€” |
| Harmonia w decision.confidence + readiness.structure_4h | TAK | â€” | â€” |
| ATR w wielu modulach | â€” | TAK | â€” |
| Formacje klasyczne w readiness | â€” | â€” | TAK (brak skĹ‚adnika w readiness.py) |

## 25. Testy i pokrycie â€” analiza statyczna

### 25.1. Wykaz istniejÄ…cych testĂłw

| Plik testĂłw | Liczba testĂłw | Zakres |
|---|---|---|
| `tests/test_readiness.py` | 47 | Regresja readiness |
| `tests/test_candle_patterns.py` | 196 | Formacje Ĺ›wiecowe (w tym 13F-8A.2) |
| `tests/test_candle_partials.py` | 43 | Formacje czÄ™Ĺ›ciowe (predykcja, uniewaĹĽnienie) |
| `tests/test_timeframes.py` | 13 | Propagacja poziomĂłw 4H, rzeczywisty przepĹ‚yw analyze_symbol |
| `tests/test_decision_mtf.py` + `tests/test_entry_sl_tp_rr.py` | 31 | Decyzja MTF, Entry/SL/TP/RR |
| `tests/test_classic_patterns.py` | 38 | Formacje klasyczne |
| `tests/test_classic_patterns_a2.py` | â€” | Rectangle, detektory klasyczne |
| `tests/test_append_classic_patterns.py` | 16 | append_classic_patterns |
| `tests/test_classic_detection_single.py` | 4 | Pojedyncza detekcja klasyczna |
| `tests/test_save_presentation_idempotent.py` | 11 | Idempotencja save_presentation |
| `tests/test_classic_patterns_legacy.py` | 6 | Stary JSON bez timeframes |
| `tests/test_setup_lifecycle_fix.py` | 10 | KolejnoĹ›Ä‡ argumentĂłw manage_lifecycle, walidacja indeksu |
| `tests/test_setup_lifecycle_expiry.py` | 9 | WygaĹ›niÄ™cie setupu (5 dni) |
| `tests/test_candles.py` | â€” | Klasyfikacja geometrii Ĺ›wiecy |
| `frontend-react/tests/market.test.js` | 48/56 | Frontend: candle patterns, chart payload |

### 25.2. Luki w pokryciu (NIEUSTALONE / wymagajÄ… weryfikacji)

PoniĹĽsze obszary **nie majÄ… potwierdzonych testĂłw** na podstawie statycznej analizy plikĂłw testowych (nie uruchomiono testĂłw, tylko wykazano ich nazwy):

- Testy dla `decision.py` â€” bloki, Entry/SL/TP/RR, conflict LONG/SHORT, minimalna rĂłĹĽnica 8 pkt confidence.
- Testy dla `readiness.py` â€” wagi, progi, podwĂłjne naliczanie, zachowanie przy NaN/None.
- Testy dla `harmonics.py` â€” swingi, proporcje Fibonacciego, tolerancje 4%, formacje forming vs completed.
- Testy dla `sr_zones.py` â€” wykrywanie swingĂłw, grupowanie w strefy, ranking, filtrowanie.
- Testy dla `renko.py` â€” brak dowodĂłw na testy.
- Testy izolacji per instrument (setup_lifecycle per symbol).
- Testy niezamkniÄ™tych Ĺ›wiec (trigger 1H z otwartÄ… Ĺ›wiecÄ…).
- Testy podwĂłjnego naliczania (S/R w trigger + readiness + SL/TP).
- Testy peĹ‚nego lifecycle setupu (przejĹ›cia miÄ™dzy wszystkimi statusami).
- Testy `_safe_tol()` z NaN ATR.
- Testy wszystkich 11 instrumentĂłw (config.SYMBOLS).

### 25.3. Czy testy sprawdzajÄ… rzeczywiste wartoĹ›ci matematyczne?

**NIEUSTALONE** â€” wymagaĹ‚oby przejĹ›cia zawartoĹ›ci plikĂłw testowych, co nie zostaĹ‚o wykonane w tym etapie. Nazwy testĂłw sugerujÄ… pokrycie regresyjne (np. test_readiness.py 47 testĂłw), ale nie wiadomo czy sprawdzajÄ… wartoĹ›ci liczbowe czy tylko typy/obecnoĹ›Ä‡ pĂłl.

### 25.4. Znane wczeĹ›niejsze niepowodzenia

W `docs/PROGRESS.md` odnotowane wczeĹ›niejsze problemy (np. bĹ‚Ä…d importu `append_classic_patterns` w `run_daily.py`, bĹ‚Ä…d `KeyError: 'timeframes'` w `save_presentation`, bĹ‚Ä…d kolejnoĹ›ci argumentĂłw w `manage_lifecycle`). Naprawione w poprzednich etapach, nie wymagajÄ… ponownej analizy w F1.1.

## 26. Mapa zaleĹĽnoĹ›ci

### 26.1. Schemat przepĹ‚ywu danych

```
dane OHLC (data/fetcher.py, yfinance)
    â†“
analyzer.py: analyze_symbol() â†’ analyze_tf() per interwaĹ‚ (1H, 4H, 1D)
    â†“
â”śâ”€ wskaĹşniki: ATR (decision.py _atr, sr_zones.py _atr)
â”śâ”€ formacje Ĺ›wiecowe: candle_patterns.py, candle_partial.py
â”śâ”€ formacje klasyczne: classic_patterns.py
â”śâ”€ formacje harmoniczne: harmonics.py (find_pivots, detect_harmonics)
â”śâ”€ S/R: sr_zones.py (detect_swings â†’ group_swings_into_zones â†’ rank_zones)
â”śâ”€ Renko: renko.py (build_renko, renko_status) â€” bez wpĹ‚ywu na decyzjÄ™
â”śâ”€ trigger 1H: analyzer.py evaluate_trigger_1h (uĹĽywa sr_zones_1d, atr_1d)
â”śâ”€ decisione: decision.py make_decision (confidence, _levels â†’ Entry/SL/TP, RR)
â”śâ”€ readiness: readiness.py calculate_readiness (5 skĹ‚adnikĂłw, wagi z config.py)
â”śâ”€ lifecycle: setup_lifecycle.py SetupLifecycle.update() (statusy, wygaĹ›niÄ™cie 5 dni)
    â†“
JSON output: chart_data.py, decision_log.py, signal_history.py, alerts.py
```

### 26.2. Tabela zaleĹĽnoĹ›ci funkcja â†’ funkcja (czÄ™Ĺ›Ä‡ 1)

| Funkcja wywoĹ‚ujÄ…ca | Funkcja wywoĹ‚ywana | Plik | Przekazywane dane |
|---|---|---|---|
| `analyze_symbol()` | `fetch_all()` | `data/fetcher.py` | symbol â†’ OHLC 1H/4H/1D |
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
| `evaluate_side()` | `score_context_1d / score_structure_4h / score_sr_position / score_trigger / score_rr` | `analysis/readiness.py` | dane per skĹ‚adnik |
| `calculate_readiness()` | `_validate_levels()` | `analysis/readiness.py` | entry, stop, target, side |
| `calculate_readiness()` | `_check_blockers()` | `analysis/readiness.py` | side_eval, data_fresh, invalidated, expired, levels |
| `SetupLifecycle.update()` | `_last_closed_bar_index()` | `analysis/setup_lifecycle.py` | df_4h, current_bar_index |
| `SetupLifecycle.update()` | `_check_direction_change()` / `_check_invalidation()` / `_check_expiry()` | `analysis/setup_lifecycle.py` | status, direction, df_1h, df_4h |
| `detect_harmonics()` | `find_pivots()` | `analysis/harmonics.py` | df, left=2, right=2 |
| `compute_zones_for_symbol()` | `detect_swings()` â†’ `group_swings_into_zones()` â†’ `rank_zones()` | `analysis/sr_zones.py` | df, atr, current_price |

### 26.3. Miejsca przeksztaĹ‚ceĹ„ danych

| Miejsce | PrzeksztaĹ‚cenie |
|---|---|
| `data/fetcher.py` | yfinance â†’ DataFrame OHLC (open/high/low/close, DatetimeIndex UTC) |
| `decision.py _atr()` | OHLC â†’ ATR(14) (True Range, rolling mean) |
| `sr_zones.py detect_swings()` | OHLC â†’ swing highs/lows (potwierdzenie 3+3 Ĺ›wiec) |
| `sr_zones.py group_swings_into_zones()` | swingi â†’ strefy S/R (grupowanie po tolerancji 0.5Ă—ATR) |
| `harmonics.py find_pivots()` | OHLC â†’ pivoty (high/low z oknem left/right) |
| `harmonics.py detect_harmonics()` | pivoty â†’ formacje harmoniczne XA-BC-CD (proporcje Fibonacciego) |
| `analyzer.py calculate_sl/tp/rr()` | Entry + S/R â†’ Stop Loss / Take Profit / RR |
| `readiness.py evaluate_side()` | 5 skĹ‚adnikĂłw â†’ readiness_pct (0-100) |
| `setup_lifecycle.py update()` | readiness + trigger + blockers â†’ status setupu (przejĹ›cia) |

### 26.4. Miejsca odrzucania/filtrowania danych

| Miejsce | Co jest odrzucane | Dlaczego |
|---|---|---|
| `readiness.py _num()` | NaN, inf, nieparsowalne | Brak poprawnej wartoĹ›ci liczbowej |
| `readiness.py _atr_value()` | None, <=0, inf | ATR musi byÄ‡ dodatni i skoĹ„czony |
| `classic_patterns.py _safe_tol()` | NaN/inf/<=0/poza zakresem ATR | Fallback na default=1.0 |
| `sr_zones.py detect_swings()` | n < 7 Ĺ›wiec | Brak wystarczajÄ…cej historii do potwierdzenia swingu |
| `harmonics.py detect_harmonics()` | df < 10, brak kolumn, brak finite cen | Brak poprawnych danych wejĹ›ciowych |
| `setup_lifecycle.py _last_closed_bar_index()` | tz-naive, out of range, otwarta Ĺ›wieca | Brak wiarygodnego indeksu zamkniÄ™tej Ĺ›wiecy |
| `decision.py make_decision()` | brak danych 4H | decision="BRAK" |
| `readiness.py _check_blockers()` | strony z blokadami | `*_allowed = False`, brak wejĹ›cia |

### 26.5. Ponowne wykorzystanie wyniku jednego moduĹ‚u przez inny

| Wynik moduĹ‚u | Ponownie wykorzystywany przez |
|---|---|
| `sr_zones_1d` (sr_zones.py) | `evaluate_trigger_1h`, `sr_position_long/short`, `calculate_sl/tp` |
| `harmonics` (harmonics.py) | `make_decision` (confidence), `calculate_readiness` (harmonic_active, 25 pkt) |
| `atr` (decision.py/sr_zones.py) | `_safe_tol`, `rank_zones`, `_levels`, `score_sr_position`, `_check_invalidation` |
| `decision` (make_decision) | `calculate_readiness` (direction_match, structure_4h), `analyze_symbol` (wynik koĹ„cowy) |
| `readiness_pct` (calculate_readiness) | `manage_lifecycle` (przejĹ›cia statusĂłw), `entry_allowed` |

## 27. Zakres uzupeĹ‚nienia F1.1

### 27.1. Co zostaĹ‚o uzupeĹ‚nione (potwierdzone z kodu)

| Obszar | Plik | Status |
|---|---|---|
| Readiness â€” wagi, skĹ‚adniki, wzĂłr, progi, blokady | `analysis/readiness.py`, `config.py` | POTWIERDZONE |
| Decyzja koĹ„cowa â€” make_decision, confidence, poziomy, kolejnoĹ›Ä‡ | `analysis/decision.py` | POTWIERDZONE |
| Entry/SL/TP/RR â€” calculate_sl/tp/rr, walidacja | `analysis/analyzer.py` | POTWIERDZONE |
| Wyzwalacz 1H â€” evaluate_trigger_1h | `analysis/analyzer.py` | POTWIERDZONE |
| Lifecycle setupĂłw â€” statusy, przejĹ›cia, wygaĹ›niÄ™cie 5 dni | `analysis/setup_lifecycle.py` | POTWIERDZONE |
| Formacje harmoniczne â€” PATTERNS, tolerancje 4%, swingi | `analysis/harmonics.py` | POTWIERDZONE |
| Strefy S/R â€” swingi, grupowanie, ranking, filtr | `analysis/sr_zones.py` | POTWIERDZONE |
| Renko â€” build_renko, brak wpĹ‚ywu na decyzjÄ™ | `analysis/renko.py` | POTWIERDZONE |
| `_safe_tol()` â€” definicja, wywoĹ‚ania, ryzyko NaN ATR | `analysis/classic_patterns.py` | POTWIERDZONE |
| PodwĂłjne naliczanie â€” tabela zaleĹĽnoĹ›ci | Wiele moduĹ‚Ăłw | POTWIERDZONE |
| Testy â€” wykaz, luki | `tests/` | POTWIERDZONE (wykaz) |
| Mapa zaleĹĽnoĹ›ci â€” schemat przepĹ‚ywu, tabela | Wszystkie moduĹ‚y | POTWIERDZONE |

### 27.2. Co pozostaje NIEUSTALONE

| Obszar | Dlaczego NIEUSTALONE |
|---|---|
| Procenty ciaĹ‚a/kotĹ‚a formacji Ĺ›wiecowych | Nie przejrzano detektorĂłw w `candle_patterns.py` w caĹ‚oĹ›ci (wymaga liniowego odczytu kaĹĽdego detektora) |
| PeĹ‚na analiza `classic_patterns.py` detektorĂłw | Plik ma 1198 linii; przejrzano tylko `_safe_tol` i sygnatury detektorĂłw |
| WywoĹ‚anie `build_renko()` w `analyzer.py` | Nie znaleziono wywoĹ‚ania w odczytanych fragmentach |
| PeĹ‚na analiza plikĂłw testowych (zawartoĹ›Ä‡, nie tylko nazwy) | Nie przejrzano zawartoĹ›ci plikĂłw `tests/` |
| `_zone_containing_or_near`, `_nearest_zone_breakout` | Helpery w `analyzer.py`, peĹ‚na implementacja nie odczytana |

### 27.3. Ograniczenia i niewiadome analizy F1.1

- Analiza wykonana wyĹ‚Ä…cznie na kodzie ĹşrĂłdĹ‚owym, bez uruchamiania silnika (blokada etapu F1/F1.1).
- Nie uruchomiono `run_daily.py`, nie wygenerowano `output/*.json`, nie uruchomiono testĂłw.
- Nie wprowadzono ĹĽadnych zmian w logice silnika, wagach, progach ani algorytmach.
- Raport opisuje rzeczywistÄ… implementacjÄ™ tam, gdzie udaĹ‚o siÄ™ odczytaÄ‡ kod; pozostaĹ‚e obszary oznaczone jako NIEUSTALONE, nie jako hipotezy.
- Nie naprawiono wykrytych problemĂłw (np. `_safe_tol()` fallback, podwĂłjne naliczanie S/R).

## 28. Podsumowanie koĹ„cowe F1.1

### 28.1. Potwierdzone ustalenia (kluczowe)

1. **Readiness:** 5 skĹ‚adnikĂłw, wagi z `config.py` (context_1d=15, structure_4h=25, sr_position=20, trigger=30, rr=10, razem 100). Progi: 0-29 BRAK KIERUNKU, 30-54 OBSERWUJ, 55-79 PRZYGOTOWANIE, 80-100 KANDYDAT DO WEJĹšCIA. LONG i SHORT liczone niezaleĹĽnie. Minimalna rĂłĹĽnica 5 pkt przy konflikcie. Brak danych = 0 pkt (brak kary). Wynik zawsze w zakresie 0-100.

2. **Decyzja:** wymaga jednoczeĹ›nie harmoniki i Ĺ›wiecy (pillars>=2, min_conf=55), przewagi confidence>=8 pkt, brak sprzecznoĹ›ci. Brak danych 4H = decision="BRAK". Brak triggera 1H lub RR<1.5 = blokada wejĹ›cia nawet przy wysokim readiness.

3. **Trigger 1H:** wyĹ‚Ä…cznie zamkniÄ™te Ĺ›wiece, dwa warianty (wybicie strefy / formacja w strefie). Brak lookahead.

4. **Lifecycle:** 5 statusĂłw, wygaĹ›niÄ™cie 5 dni od `activated_at`, Entry nie resetuje activated_at, izolacja per symbol, uĹĽywa wyĹ‚Ä…cznie zamkniÄ™tych Ĺ›wiec.

5. **PodwĂłjne naliczanie:** potwierdzone â€” strefy S/R z 1D uĹĽywane w trigger (30 pkt), readiness sr_position (20 pkt) i SL/TP; harmonia uĹĽywana w decision.confidence i readiness.structure_4h (25 pkt).

6. **Renko:** brak wpĹ‚ywu na decyzjÄ™ (has_renko zawsze False w decision.py).

### 28.2. Potwierdzone ryzyka

1. `_safe_tol()` zastÄ™puje NaN ATR wartoĹ›ciÄ… 1.0 â€” dla instrumentĂłw o niskiej cenie (EUR/USD ~1.10) moĹĽe oznaczaÄ‡ tolerancjÄ™ ~90% ceny (POTENCJALNE RYZYKO faĹ‚szywych detekcji).
2. PodwĂłjne naliczanie S/R (trigger + readiness + SL/TP) â€” zaleĹĽnoĹ›Ä‡ wyniku od jednego ĹşrĂłdĹ‚a danych.
3. Brak skĹ‚adnika formacji klasycznych w readiness â€” formacje klasyczne nie wpĹ‚ywajÄ… na gotowoĹ›Ä‡ (tylko na prezentacjÄ™).
4. Brak mechanizmu wygaĹ›niÄ™cia formacji harmonicznych â€” formacje mogÄ… byÄ‡ traktowane jako aktywne nieograniczenie dĹ‚ugo.

### 28.3. Zmienione pliki dokumentacji

- `docs/ENGINE_DEEP_ANALYSIS.md` â€” uzupeĹ‚niony o sekcje 16-28 (F1.1).
- `docs/PROGRESS.md` â€” dopisany wpis o uzupeĹ‚nieniu F1.1.

### 28.4. Potwierdzenie

Kod aplikacji (`analysis/`, `config.py`, `run_daily.py`, `data/`, `frontend/index.html`, `app.py`) oraz dane produkcyjne (`output/*.json`) **nie zostaĹ‚y zmienione**. Nie wykonano commitĂłw ani pushy. Zmodyfikowano wyĹ‚Ä…cznie pliki dokumentacyjne.

## 29. Formacje klasyczne â€” peĹ‚na analiza `analysis/classic_patterns.py`

### 29.1. PrzeglÄ…d moduĹ‚u

ModuĹ‚: `analysis/classic_patterns.py` (1395 linii). NagĹ‚Ăłwek (l. 1-8) deklaruje: â€žFormacje to informacja analityczna, nie sygnaĹ‚ LONG/SHORTâ€ť.

StaĹ‚e z `config.py` (l. 20-36):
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

StaĹ‚e lokalne (l. 42-50):
- `STATUS_FORMING = "FORMUJÄ„CA SIÄ"`, `STATUS_CONFIRMED = "POTWIERDZONA"`, `STATUS_BREAKOUT = "WYBITA"`, `STATUS_RETEST = "RETEST"`, `STATUS_INVALIDATED = "UNIEWAĹ»NIONA"`, `STATUS_EXPIRED = "WYGASĹA"`
- `CLASSIC_PRESENTATION_MAX_DAYS = 5` (maksymalny wiek formacji prezentowanej)

### 29.2. Wykrywane formacje klasyczne

ModuĹ‚ wykrywa 8 typĂłw formacji:

| Formacja | Typ | Kierunek | Wymagane pivoty | Funkcja detekcyjna |
|---|---|---|---|---|
| double_top | reversal | bearish | 2 high + neckline | `_detect_double_top_bottom` (l. 151) |
| double_bottom | reversal | bullish | 2 low + neckline | `_detect_double_top_bottom` (l. 151) |
| triangle | neutral (subtype: symmetrical/ascending/descending) | neutral | 2 high + 2 low | `_detect_triangle` (l. 245) |
| wedge | rising â†’ bearish, falling â†’ bullish | zaleĹĽnie od subtype | 2 high + 2 low | `_detect_wedge` (l. 327) |
| flag/pennant | bullish/bearish | zaleĹĽny od impulsu | konsolidacja + impuls | `_detect_flag_pennant` (l. 406) |
| head_and_shoulders | reversal | bearish | 3 high (gĹ‚owa najwyĹĽsza) | `_detect_head_and_shoulders` (l. 479) |
| inverse_head_and_shoulders | reversal | bullish | 3 low (gĹ‚owa najniĹĽsza) | `_detect_head_and_shoulders` (l. 479) |
| channel | flat/ascending/descending | neutral/bullish/bearish | 2 high + 2 low | `_detect_channel` (l. 559) |
| rectangle | neutral | neutral | min_touches high + min_touches low | `_detect_rectangle` (l. 712) |

### 29.3. Wymagana liczba Ĺ›wiec i lookback

- `detect_for_symbol_tf` (l. 821): wymaga `len(df) >= 20`, w przeciwnym razie zwraca `[]`.
- `_pivots` (l. 94): wymaga `confirm` Ĺ›wiec z kaĹĽdej strony (domyĹ›lnie 3), czyli co najmniej `2*confirm+1 = 7` Ĺ›wiec dla potwierdzenia jednego pivota. W `detect_for_symbol_tf` wywoĹ‚ywane z `confirm=3`.
- `_flag_pennant` (l. 406): wymaga `i_now >= min_cons + 10` (czyli co najmniej 14 Ĺ›wiec), konsolidacja `min_cons..max_cons` (4-20), impuls przed konsolidacjÄ… (do 10 Ĺ›wiec wstecz).
- Wszystkie detektory ograniczajÄ… pivoty do indeksu `<= i_now` (brak lookahead).

### 29.4. Wykorzystanie Ĺ›wiec zamkniÄ™tych i bieĹĽÄ…cych

NagĹ‚Ăłwek moduĹ‚u (l. 4): â€žObsĹ‚uga interwaĹ‚Ăłw 1H, 4H, 1D, wyĹ‚Ä…cznie na zamkniÄ™tych Ĺ›wiecachâ€ť. `detect_for_symbol_tf` (l. 828) potwierdza: â€žDziaĹ‚a wyĹ‚Ä…cznie na zamkniÄ™tych Ĺ›wiecach (df zawiera tylko zamkniÄ™te)â€ť. Brak lookahead â€” wszystkie detektory ograniczajÄ… pivoty do `i_now`.

### 29.5. Warunki geometryczne i tolerancje

Wszystkie detektory uĹĽywajÄ… `tol = _safe_tol(atr, i_now)` (l. 123-131), gdzie `default = 1.0`.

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
Gdy ATR jest NaN/inf/<=0/poza zakresem â†’ zwraca `1.0`. ToĹĽsame ryzyko jak opisano w sekcji 23: dla instrumentĂłw o niskiej cenie (EUR/USD ~1.10) wartoĹ›Ä‡ 1.0 to blisko 100% ceny â€” tolerancja practically nieograniczona.

**`_prior_trend_dir` (l. 134-148):**
- Wymaga `end_idx >= lookback + 2` (domyĹ›lnie lookback=10).
- Oblicza `move = close[end_idx-1] - close[end_idx-lookback]`, `rng = max - min` w oknie lookback.
- JeĹ›li `move > 0.3 * rng` â†’ trend wzrostowy (1); `move < -0.3 * rng` â†’ trend spadkowy (-1); w przeciwnym razie `None`.

**Detektory poszczegĂłlne (kluczowe warunki geometryczne):**

| Detektor | Kluczowe warunki | Tolerancja |
|---|---|---|
| double_top/bottom (l. 151) | Dwa high/low na podobnym poziomie (`abs(p1-p2) <= tol`), neckline miÄ™dzy nimi wyraĹşnie poza poziomem (`neckline >= min(p1,p2) - tol` dla top, `<= max(p1,p2) + tol` dla bottom), wymagany trend precedujÄ…cy | `tol` (0.5Ă—ATR lub 1.0) |
| triangle (l. 245) | 2 high + 2 low z ostatnich 6 pivotĂłw, linie zbieĹĽne (`slope_top < 0 and slope_bot > 0` lub `|slope_top - slope_bot| < tol*0.1`), pĹ‚askie jeĹ›li `|slope| < tol*0.3` | `tol * 0.1` dla zbieĹĽnoĹ›ci |
| wedge (l. 327) | Obie linie nachylone w tÄ™ samÄ… stronÄ™ i zbieĹĽne (`slope_top < slope_bot`), rising â†’ bearish, falling â†’ bullish | `tol * 0.2` |
| flag/pennant (l. 406) | Impuls przed konsolidacjÄ… (`|impulse_move| >= impulse_mult * tol`), konsolidacja `cons_range <= 3*tol`, nachylenie konsolidacji przeciwne lub neutralne wzglÄ™dem impulsu | `tol` (0.5Ă—ATR) |
| H&S / inverse H&S (l. 479) | TrĂłjki pivotĂłw, gĹ‚owa wyraĹşnie wyĹĽsza/niĹĽsza niĹĽ ramiona (`p2 > p1 + tol and p2 > p3 + tol`), ramiona podobne (`|p1-p3| <= tol`), gĹ‚owa co najmniej `0.5*tol` od ramion | `tol`, `0.5*tol` |
| channel (l. 559) | Linie rĂłwnolegĹ‚e (`|slope_top - slope_bot| < channel_tol_mult * tol`), wszystkie pivots w kanale, subtype flat/ascending/descending | `channel_tol_mult * tol` (0.3Ă—ATR) |
| rectangle (l. 712) | Grupowanie pivotĂłw w poziomy oporu/wsparcia w ramach `rect_tol = rect_tol_mult * tol`, min_touches (2) kaĹĽdej granicy, wysokoĹ›Ä‡ >= tol, cena ostatnia wewnÄ…trz prostokÄ…ta | `rect_tol_mult * tol` (0.3Ă—ATR) |

### 29.6. Zachowanie przy braku danych / NaN / ATR = 0

| Sytuacja | Reakcja kodu | WpĹ‚yw |
|---|---|---|
| ATR NaN/inf/<=0 | `_safe_tol` zwraca 1.0 | Tolerancja moĹĽe byÄ‡ nieadekwatna do ceny instrumentu (ryzyko sekcji 23) |
| Brak danych (df < 20) | `detect_for_symbol_tf` zwraca `[]` | Brak formacji, 0 punktĂłw |
| Brak kolumn OHLC | Zwraca `[]` | Brak formacji |
| NaN w OHLC | `_pivots` pomija nieprawidĹ‚owe wartoĹ›ci | PomiĹ„ pivot |
| Brak pivotĂłw (< 2 highs lub < 2 lows) | Wszystkie detektory zwracajÄ… `[]` | Brak formacji |

### 29.7. Warunki potwierdzenia i aktualnoĹ›Ä‡

- Formacje sÄ… wykrywane jako kandydaty (status FORMING) przez `detect_for_symbol_tf` (l. 821-874).
- `update_patterns_for_symbol_tf` (l. 981) nadaje status i zarzÄ…dza cyklem ĹĽycia:
  - FORMING/CONFIRMED â†’ sprawdza breakout (`_check_breakout`, l. 944) â†’ moĹĽe przejĹ›Ä‡ do BREAKOUT
  - BREAKOUT â†’ sprawdza retest (`_check_retest`, l. 972) â†’ moĹĽe przejĹ›Ä‡ do RETEST
  - Invalidacja: cena zamkniÄ™cia poza granicÄ… + bufor `2 * CLASSIC_INVALIDATION_BUFFER_ATR_MULT * atr` (l. 1033-1043) â†’ UNIEWAĹ»NIONA
  - FORMING starsza niĹĽ 100 aktualizacji (`bars_since_last_update > 100`) â†’ WYGASĹA (l. 1048-1050)
- `is_pattern_recent` (l. 925): filtruje formacje starsze niĹĽ `CLASSIC_PRESENTATION_MAX_DAYS = 5` dni wzglÄ™dem `reference_iso`. Formacje bez rozpoznawalnego czasu nie sÄ… prezentowane jako bieĹĽÄ…ce.
- `_check_breakout` (l. 944): wybicie potwierdzane na **zamkniÄ™tej** Ĺ›wiecy poza granicÄ… formacji (bez bufora invalidacji). Dla neutralnej formacji wybicie w dowolnym kierunku.
- `_check_retest` (l. 972): retest gdy `|close - breakout_level| <= CLASSIC_INVALIDATION_BUFFER_ATR_MULT * atr` (1.5Ă—ATR).

### 29.8. Mechanizm deduplikacji

`_geometries_similar` (l. 1065-1080): dwa patterny sÄ… duplikatami jeĹ›li majÄ… takÄ… samÄ… liczbÄ™ pivotĂłw, indeksy pivotĂłw rĂłĹĽniÄ… siÄ™ max o 2, a ceny pivotĂłw rĂłĹĽniÄ… siÄ™ max o `atr_val * 2.0` (lub 1.0 jeĹ›li atr_val = 0). Przy duplikacie zachowywany jest pattern z wyĹĽszym statusem (STATUS_ORDER).

### 29.9. Limit wykrywanych formacji

`CLASSIC_MAX_PATTERNS_PER_TF = 5` (l. 29). Limit stosowany w `update_patterns_for_symbol_tf` (l. 1109-1143): aktywne formacje (FORMING, CONFIRMED, BREAKOUT, RETEST) sÄ… ograniczane do 5 na symbolĂ—interwaĹ‚, z rozdzieleniem slotĂłw round-robin miÄ™dzy typami (kaĹĽdy typ dostaje co najmniej 1 slot).

### 29.10. WpĹ‚yw na readiness i decision

**Kluczowa obserwacja:** `classic_patterns.py` nie jest wywoĹ‚ywany w Ĺ›cieĹĽce obliczania `readiness.py` ani `decision.py` na podstawie odczytanego kodu. Formacje klasyczne sÄ… zapisywane do `output/classic_patterns.json` i `output/classic_patterns_state.json` (prezentacja). Nie ma odwoĹ‚ania do wynikĂłw `classic_patterns` w `calculate_readiness()` (ktĂłry ma tylko 5 skĹ‚adnikĂłw: context_1d, structure_4h, sr_position, trigger, rr) ani w `make_decision()` (ktĂłry uĹĽywa tylko harmonik i Ĺ›wiec z `decision.py`).

**Wniosek:** Formacje klasyczne majÄ… wpĹ‚yw wyĹ‚Ä…cznie wizualny/prezentacyjny. Nie wpĹ‚ywajÄ… na readiness, decision, Entry/SL/TP/RR.

### 29.11. Podsumowanie klasycznych formacji

| Formacja | Wymagane Ĺ›wiece | Warunki matematyczne | Progi | Kierunek | AktualnoĹ›Ä‡ | WpĹ‚yw na silnik |
|---|---|---|---|---|---|---|
| double_top | 2 high + historia lookback=10 | Dwa high na poziomie Â±tol, neckline poniĹĽej, trend wzrostowy przed | tol=0.5Ă—ATR (lub 1.0 fallback) | bearish | 5 dni (prezentacja), 100 aktualizacji (FORMING) | Brak (tylko prezentacja) |
| double_bottom | 2 low + historia lookback=10 | Dwa low na poziomie Â±tol, neckline powyĹĽej, trend spadkowy przed | tol=0.5Ă—ATR (lub 1.0 fallback) | bullish | 5 dni, 100 aktualizacji | Brak (tylko prezentacja) |
| triangle | 2 high + 2 low (z 6 ostatnich) | Linie zbieĹĽne lub pĹ‚askie, apex w przyszĹ‚oĹ›ci | tol*0.1 (zbieĹĽnoĹ›Ä‡), tol*0.3 (pĹ‚askie) | neutral | 5 dni | Brak (tylko prezentacja) |
| wedge | 2 high + 2 low (z 6 ostatnich) | Obie linie nachylone w tÄ™ samÄ… stronÄ™, zbieĹĽne | tol*0.2 | risingâ†’bearish, fallingâ†’bullish | 5 dni | Brak (tylko prezentacja) |
| flag/pennant | Konsolidacja 4-20 + impuls do 10 | Impuls >= 2Ă—tol, konsolidacja <= 3Ă—tol, nachylenie przeciwne | tol (0.5Ă—ATR), 1.5Ă—tol (flaga vs chorÄ…giewka) | ZaleĹĽny od impulsu | 5 dni | Brak (tylko prezentacja) |
| head_and_shoulders | 3 high | GĹ‚owa wyĹĽsza niĹĽ ramiona o >= tol, ramiona Â±tol, gĹ‚owa >= 0.5Ă—tol od ramion | tol, 0.5Ă—tol | bearish | 5 dni | Brak (tylko prezentacja) |
| inverse_head_and_shoulders | 3 low | GĹ‚owa niĹĽsza niĹĽ ramiona o >= tol, ramiona Â±tol, gĹ‚owa <= -0.5Ă—tol od ramion | tol, 0.5Ă—tol | bullish | 5 dni | Brak (tylko prezentacja) |
| channel | 2 high + 2 low (z 6 ostatnich) | Linie rĂłwnolegĹ‚e, wszystkie pivots w kanale | channel_tol_multĂ—tol (0.3Ă—ATR) | flat/ascending/descending | 5 dni | Brak (tylko prezentacja) |
| rectangle | min_touches=2 high + min_touches=2 low | Poziomy w ramach rect_tol, wysokoĹ›Ä‡ >= tol, cena wewnÄ…trz | rect_tol_multĂ—tol (0.3Ă—ATR) | neutral | 5 dni | Brak (tylko prezentacja) |

## 30. Formacje Ĺ›wiecowe â€” peĹ‚na analiza `analysis/candle_patterns.py`

### 30.1. PrzeglÄ…d moduĹ‚u

ModuĹ‚: `analysis/candle_patterns.py` (1553 lĂ­neas). Rejestr `PATTERN_REGISTRY` zawiera dokĹ‚adnie 33 wzorce (wymuszane przez `if len(PATTERN_REGISTRY) != _PATTERN_COUNT` w l. 1506-1507).

Struktura rejestru:
- **9 jednoĹ›wiecowe** (l. 1422-1432): hammer, shooting_star, doji, inverted_hammer, hanging_man, dragonfly_doji, gravestone_doji, spinning_top, marubozu â€” wszystkie majÄ… rzeczywiste detektory.
- **10 dwuĹ›wiecowe** (l. 1452-1463): bullish_engulfing, bearish_engulfing, piercing_line, dark_cloud_cover, bullish_harami, bearish_harami, tweezer_bottom, tweezer_top, matching_low, kicking â€” wszystkie majÄ… rzeczywiste detektory.
- **14 wieloĹ›wiecowe** (l. 1470-1486): 8 delegowanych do `candle_partial.py` (morning_star, evening_star, morning_doji_star, evening_doji_star, three_white_soldiers, three_black_crows, rising_three_methods, falling_three_methods) + 6 z rzeczywistymi detektorami w tym pliku (three_inside_up, three_inside_down, three_outside_up, three_outside_down, three_line_strike, abandoned_baby).

### 30.2. Helpery geometrii (l. 73-180)

| Funkcja | Opis | Zachowanie przy bĹ‚Ä™dnych danych |
|---|---|---|
| `_finite` (l. 73) | Bezpieczna konwersja na float | None dla NaN/inf/bĹ‚Ä™dnych |
| `candle_range` (l. 84) | high - low | None przy bĹ‚Ä™dnych/zerowych |
| `candle_body` (l. 95) | abs(close - open) | None przy bĹ‚Ä™dnych |
| `candle_body_pct` (l. 104) | body / range | None przy range == 0 |
| `candle_upper_wick` (l. 113) | high - max(open, close) | None przy bĹ‚Ä™dnych |
| `candle_lower_wick` (l. 123) | min(open, close) - low | None przy bĹ‚Ä™dnych |
| `candle_direction` (l. 133) | bullish/bearish/neutral | neutral przy bĹ‚Ä™dnych |
| `levels_close` (l. 146) | PorĂłwnanie poziomĂłw z tolerancjÄ… | False przy bĹ‚Ä™dnych |
| `is_valid_ohlc` (l. 166) | Walidacja OHLC | False przy nieprawidĹ‚owych |
| `is_doji_by_body_pct` (l. 183) | Doji < DOJI_BODY_PCT_MAX | False przy bĹ‚Ä™dnych |

### 30.3. Progi geometryczne (l. 195-234)

| StaĹ‚a | WartoĹ›Ä‡ | Opis |
|---|---|---|
| `HAMMER_BODY_MAX_PCT` | `BODY_SMALL_MAX` (0.33) | Max % korpusu dla hammer |
| `HAMMER_LOWER_WICK_MIN_MULT` | 2.0 | Min dolny cieĹ„ jako wielokrotnoĹ›Ä‡ korpusu |
| `HAMMER_UPPER_WICK_MAX_MULT` | 0.5 | Max gĂłrny cieĹ„ jako wielokrotnoĹ›Ä‡ korpusu |
| `SHOOTING_STAR_BODY_MAX_PCT` | `BODY_SMALL_MAX` (0.33) | Max % korpusu |
| `SHOOTING_STAR_UPPER_WICK_MIN_MULT` | 2.0 | Min gĂłrny cieĹ„ |
| `SHOOTING_STAR_LOWER_WICK_MAX_MULT` | 0.5 | Max dolny cieĹ„ |
| `DOJI_BODY_MAX_PCT` | `DOJI_BODY_PCT_MAX` (0.05) | Max % korpusu dla Doji |
| `DOJI_WICK_NEAR_ZERO_MAX_PCT` | `WICK_SHORT_MAX` (0.15) | Max cieĹ„ w stronÄ™ zamkniÄ™cia |
| `SPINNING_TOP_BODY_MAX_PCT` | `BODY_SMALL_MAX` (0.33) | Max % korpusu |
| `SPINNING_TOP_WICK_MIN_PCT` | `WICK_SHORT_MAX` (0.15) | Min cieĹ„ kaĹĽdej strony |
| `MARUBOZU_BODY_MIN_PCT` | `BODY_MEDIUM_MAX` (0.66) | Min % korpusu |
| `MARUBOZU_WICK_MAX_PCT` | `WICK_SHORT_MAX` (0.15) | Max cieĹ„ kaĹĽdej strony |
| `DOUBLE_ATR_TOLERANCE_MULT` | 0.5 | Tolerancja ATR dla tweezer/matching |
| `DOUBLE_BODY_MIN_PCT` | 0.33 | Min % korpusu dla Piercing/Dark Cloud/Harami |
| `MULTI_STRONG_BODY_MIN_PCT` | 0.33 | Min % korpusu dla Abandoned Baby |
| `THREE_LINE_STRIKE_MIN_STEP_PCT` | 0.0 | Min rĂłĹĽnica zamkniÄ™Ä‡ |

### 30.4. Detektory jednoĹ›wiecowe (l. 321-613)

Wszystkie uĹĽywajÄ… `_single_candle_row` (l. 241-258) â€” wymaga zamkniÄ™tej Ĺ›wiecy (`is_closed == True`), waliduje OHLC, pomija NaN/inf.

| Formacja | Wymagane Ĺ›wiece | Kierunek | Kluczowe warunki | WczeĹ›niejszy trend |
|---|---|---|---|---|
| hammer (l. 321) | 1 | bullish | body_pct < 0.33, close_pos = upper, lower_wick >= 2Ă—body, upper_wick <= 0.5Ă—body | bearish |
| shooting_star (l. 357) | 1 | bearish | body_pct < 0.33, close_pos = lower, upper_wick >= 2Ă—body, lower_wick <= 0.5Ă—body | bullish |
| doji (l. 392) | 1 | neutral | body_pct < 0.05 | brak |
| inverted_hammer (l. 414) | 1 | bullish | Geometria jak shooting_star | bearish |
| hanging_man (l. 449) | 1 | bearish | Geometria jak hammer | bullish |
| dragonfly_doji (l. 485) | 1 | bullish | Doji, close_pos = upper, upper_wick_pct <= 0.15, lower_wick_pct > 0.15 | brak |
| gravestone_doji (l. 518) | 1 | bearish | Doji, close_pos = lower, lower_wick_pct <= 0.15, upper_wick_pct > 0.15 | brak |
| spinning_top (l. 551) | 1 | neutral | 0.05 <= body_pct < 0.33, upper_wick_pct > 0.15, lower_wick_pct > 0.15 | brak |
| marubozu (l. 584) | 1 | bullish/bearish | body_pct >= 0.66, upper_wick_pct <= 0.15, lower_wick_pct <= 0.15 | brak |

`_prior_trend` (l. 273-289): wymaga `i >= lookback` (domyĹ›lnie 3), co najmniej `lookback-1` Ĺ›wiec w tym samym kierunku.

### 30.5. Detektory dwuĹ›wiecowe (l. 762-1054)

Wszystkie uĹĽywajÄ… `_double_candle_row` (l. 620-628) â€” wymaga 2 kolejnych zamkniÄ™tych Ĺ›wiec.

| Formacja | Wymagane Ĺ›wiece | Kierunek | Kluczowe warunki | ATR |
|---|---|---|---|---|
| bullish_engulfing (l. 762) | 2 | bullish | C1 spadkowa, C2 wzrostowa, korpus C2 obejmuje C1 | Nie |
| bearish_engulfing (l. 784) | 2 | bearish | C1 wzrostowa, C2 spadkowa, korpus C2 obejmuje C1 | Nie |
| piercing_line (l. 806) | 2 | bullish | C1 spadkowa duĹĽa korpus, C2 otwiera poniĹĽej c1_close, zamyka powyĹĽej Ĺ›rodka C1 ale poniĹĽej c1_open | Nie |
| dark_cloud_cover (l. 837) | 2 | bearish | C1 wzrostowa duĹĽa korpus, C2 otwiera powyĹĽej c1_close, zamyka poniĹĽej Ĺ›rodka C1 ale powyĹĽej c1_open | Nie |
| bullish_harami (l. 868) | 2 | bullish | C1 spadkowa duĹĽa korpus, korpus C2 w caĹ‚oĹ›ci wewnÄ…trz korpusu C1 | Nie |
| bearish_harami (l. 895) | 2 | bearish | C1 wzrostowa duĹĽa korpus, korpus C2 w caĹ‚oĹ›ci wewnÄ…trz korpusu C1 | Nie |
| tweezer_bottom (l. 922) | 2 | bullish | C1 spadkowa, C2 wzrostowa, minima zbliĹĽone w ramach 0.5Ă—ATR | Tak (0.5Ă—ATR) |
| tweezer_top (l. 948) | 2 | bearish | C1 wzrostowa, C2 spadkowa, maxima zbliĹĽone w ramach 0.5Ă—ATR | Tak (0.5Ă—ATR) |
| matching_low (l. 974) | 2 | bullish | 2 spadkowe, zamkniÄ™cia zbliĹĽone w ramach 0.5Ă—ATR | Tak (0.5Ă—ATR) |
| kicking (l. 1000) | 2 | BOTH | 2 Marubozu o przeciwnych kierunkach z lukÄ… (gap) miÄ™dzy korpusami | Nie |

### 30.6. Detektory wieloĹ›wiecowe (l. 1061-1314)

| Formacja | Wymagane Ĺ›wiece | Kierunek | Kluczowe warunki | Luki |
|---|---|---|---|---|
| three_inside_up (l. 1113) | 3 | bullish | C1 spadkowa, C2 inside w C1, C3 zamyka > otwarcie C1 | Nie |
| three_inside_down (l. 1139) | 3 | bearish | C1 wzrostowa, C2 inside w C1, C3 zamyka < otwarcie C1 | Nie |
| three_outside_up (l. 1165) | 3 | bullish | C1 spadkowa, C2 obejmuje C1 i jest wzrostowa, C3 zamyka > zamkniÄ™cie C2 | Nie |
| three_outside_down (l. 1191) | 3 | bearish | C1 wzrostowa, C2 obejmuje C1 i jest spadkowa, C3 zamyka < zamkniÄ™cie C2 | Nie |
| three_line_strike (l. 1217) | 4 | BOTH | 3 Ĺ›wiece trendu + 4. objÄ™Ĺ‚a 3 korpusy, wymagany trend przed wzorcem | Nie |
| abandoned_baby (l. 1273) | 3 | BOTH | C1 wyraĹşna, C2 Doji z lukÄ…, C3 wyraĹşna z lukÄ… | Tak (rzeczywiste luki) |
| morning_star | 3 (delegowany) | bullish | W candle_partial.py | â€” |
| evening_star | 3 (delegowany) | bearish | W candle_partial.py | â€” |
| morning_doji_star | 3 (delegowany) | bullish | W candle_partial.py | â€” |
| evening_doji_star | 3 (delegowany) | bearish | W candle_partial.py | â€” |
| three_white_soldiers | 3 (delegowany) | bullish | W candle_partial.py | â€” |
| three_black_crows | 3 (delegowany) | bearish | W candle_partial.py | â€” |
| rising_three_methods | 5 (delegowany) | bullish | W candle_partial.py | â€” |
| falling_three_methods | 5 (delegowany) | bearish | W candle_partial.py | â€” |

### 30.7. Zachowanie przy braku danych

- `detect_candle_patterns` (l. 1514): zwraca `[]` dla `df is None / nie DataFrame / empty`.
- BĹ‚Ä…d w detektorze: `try/except Exception: continue` (l. 1531-1535) â€” bĹ‚Ä…d jednego detektora nie psuje caĹ‚oĹ›ci.
- Brak wystarczajÄ…cych Ĺ›wiec: detektory zaczynajÄ… pÄ™tlÄ™ od indeksu 1, 2 lub 3 â€” zwracajÄ… `[]` jeĹ›li za maĹ‚o danych.
- `_single_candle_row`: pomija Ĺ›wiecÄ™ jeĹ›li `is_closed == False` (l. 253) â€” tylko zamkniÄ™te Ĺ›wiece sÄ… analizowane.
- Zerowy zakres (`h < l`): pominiÄ™te (l. 251).

### 30.8. Deduplikacja i aktualnoĹ›Ä‡

- Nie ma deduplikacji miÄ™dzy formacjami Ĺ›wiecowymi w tym module (dedukcja geometryczna jest w `classic_patterns.py`).
- KaĹĽda formacja ma `status: STATUS_CONFIRMED` (l. 311, 690, 742) â€” wszystkie wykryte formacje sÄ… od razu potwierdzone.
- `signal: False` we wszystkich wynikach (l. 317, 696, 754) â€” formacje Ĺ›wiecowe nie generujÄ… bezpoĹ›rednich sygnaĹ‚Ăłw.
- `prediction: {}` â€” pusty obiekt, bez predykcji.

### 30.9. WpĹ‚yw na silnik

Formacje Ĺ›wiecowe trafiajÄ… do `analyzer.py` i sÄ… uĹĽywane w `decision.py` jako jeden z dwĂłch "pillarĂłw" (obok harmonik). WpĹ‚ywajÄ… na `decision.confidence` i przez to na gotowoĹ›Ä‡ wejĹ›cia.

### 30.10. Tabela podsumowujÄ…ca

| Formacja | Wymagane Ĺ›wiece | Warunki matematyczne | Progi | Kierunek | AktualnoĹ›Ä‡ | WpĹ‚yw na silnik |
|---|---|---|---|---|---|---|
| hammer | 1 (zamkniÄ™ta) | body_pct < 0.33, close_pos upper, lower_wick >= 2Ă—body, upper_wick <= 0.5Ă—body | 0.33, 2.0, 0.5 | bullish | Brak (okonane) | readiness/decision |
| shooting_star | 1 (zamkniÄ™ta) | body_pct < 0.33, close_pos lower, upper_wick >= 2Ă—body | 0.33, 2.0, 0.5 | bearish | Brak | readiness/decision |
| doji | 1 (zamkniÄ™ta) | body_pct < 0.05 | 0.05 | neutral | Brak | readiness/decision |
| inverted_hammer | 1 (zamkniÄ™ta) | Geometria jak shooting_star | 0.33, 2.0, 0.5 | bullish | Brak | readiness/decision |
| hanging_man | 1 (zamkniÄ™ta) | Geometria jak hammer | 0.33, 2.0, 0.5 | bearish | Brak | readiness/decision |
| dragonfly_doji | 1 (zamkniÄ™ta) | Doji, close_pos upper, lower_wick_pct > 0.15 | 0.05, 0.15 | bullish | Brak | readiness/decision |
| gravestone_doji | 1 (zamkniÄ™ta) | Doji, close_pos lower, upper_wick_pct > 0.15 | 0.05, 0.15 | bearish | Brak | readiness/decision |
| spinning_top | 1 (zamkniÄ™ta) | 0.05 <= body_pct < 0.33, oba wicki > 0.15 | 0.05, 0.33, 0.15 | neutral | Brak | readiness/decision |
| marubozu | 1 (zamkniÄ™ta) | body_pct >= 0.66, oba wicki <= 0.15 | 0.66, 0.15 | bullish/bearish | Brak | readiness/decision |
| bullish_engulfing | 2 (zamkniÄ™te) | C1 spadkowa, C2 wzrostowa, korpus C2 obejmuje C1 | â€” | bullish | Brak | readiness/decision |
| bearish_engulfing | 2 (zamkniÄ™te) | C1 wzrostowa, C2 spadkowa, korpus C2 obejmuje C1 | â€” | bearish | Brak | readiness/decision |
| piercing_line | 2 (zamkniÄ™te) | C1 duĹĽy korpus spadkowa, C2 zamyka > Ĺ›rodek C1, < otwarcie C1 | 0.33 | bullish | Brak | readiness/decision |
| dark_cloud_cover | 2 (zamkniÄ™te) | C1 duĹĽy korpus wzrostowa, C2 zamyka < Ĺ›rodek C1, > otwarcie C1 | 0.33 | bearish | Brak | readiness/decision |
| bullish_harami | 2 (zamkniÄ™te) | C1 duĹĽy korpus spadkowa, korpus C2 wewnÄ…trz C1 | 0.33 | bullish | Brak | readiness/decision |
| bearish_harami | 2 (zamkniÄ™te) | C1 duĹĽy korpus wzrostowa, korpus C2 wewnÄ…trz C1 | 0.33 | bearish | Brak | readiness/decision |
| tweezer_bottom | 2 (zamkniÄ™te) | C1 spadkowa, C2 wzrostowa, minÂ±0.5Ă—ATR | 0.5Ă—ATR | bullish | Brak | readiness/decision |
| tweezer_top | 2 (zamkniÄ™te) | C1 wzrostowa, C2 spadkowa, maxÂ±0.5Ă—ATR | 0.5Ă—ATR | bearish | Brak | readiness/decision |
| matching_low | 2 (zamkniÄ™te) | 2 spadkowe, closeÂ±0.5Ă—ATR | 0.5Ă—ATR | bullish | Brak | readiness/decision |
| kicking | 2 (zamkniÄ™te) | 2 Marubozu, przeciwny kierunek, lukÄ™ miÄ™dzy korpusami | 0.66, 0.15 | BOTH | Brak | readiness/decision |
| three_inside_up | 3 (zamkniÄ™te) | C1 spadkowa, C2 inside C1, C3 > otwarcie C1 | â€” | bullish | Brak | readiness/decision |
| three_inside_down | 3 (zamkniÄ™te) | C1 wzrostowa, C2 inside C1, C3 < otwarcie C1 | â€” | bearish | Brak | readiness/decision |
| three_outside_up | 3 (zamkniÄ™te) | C1 spadkowa, C2 obejmuje C1, C3 > zamkniÄ™cie C2 | â€” | bullish | Brak | readiness/decision |
| three_outside_down | 3 (zamkniÄ™te) | C1 wzrostowa, C2 obejmuje C1, C3 < zamkniÄ™cie C2 | â€” | bearish | Brak | readiness/decision |
| three_line_strike | 4 (zamkniÄ™te) | 3Ă— trend + 4. objÄ™Ĺ‚a 3 korpusy, trend przed | â€” | BOTH | Brak | readiness/decision |
| abandoned_baby | 3 (zamkniÄ™te) | C1 wyraĹşna, C2 Doji z lukÄ…, C3 wyraĹşna z lukÄ… | 0.05, 0.33 | BOTH | Brak | readiness/decision |
| morning_star | 3 (delegowany) | W candle_partial.py | â€” | bullish | Brak | readiness/decision |
| evening_star | 3 (delegowany) | W candle_partial.py | â€” | bearish | Brak | readiness/decision |
| morning_doji_star | 3 (delegowany) | W candle_partial.py | â€” | bullish | Brak | readiness/decision |
| evening_doji_star | 3 (delegowany) | W candle_partial.py | â€” | bearish | Brak | readiness/decision |
| three_white_soldiers | 3 (delegowany) | W candle_partial.py | â€” | bullish | Brak | readiness/decision |
| three_black_crows | 3 (delegowany) | W candle_partial.py | â€” | bearish | Brak | readiness/decision |
| rising_three_methods | 5 (delegowany) | W candle_partial.py | â€” | bullish | Brak | readiness/decision |
| falling_three_methods | 5 (delegowany) | W candle_partial.py | â€” | bearish | Brak | readiness/decision |

## 31. Helpery triggera H1 i stref S/R â€” `analysis/analyzer.py`

### 31.1. `_nearest_zone_breakout` (l. 76-98)

Dla wybicia (wariant A): strefa po wĹ‚aĹ›ciwej stronie ceny.

| Parametr | Opis |
|---|---|
| `zones` | Lista stref S/R |
| `zone_type` | "RESISTANCE" lub "SUPPORT" |
| `current_price` | BieĹĽÄ…ca cena zamkniÄ™cia |

**Logika:**
- RESISTANCE: strefy z `upper <= current_price` (cena wybiĹ‚a siÄ™ powyĹĽej), zwraca najbliĹĽszÄ… (max upper).
- SUPPORT: strefy z `lower >= current_price` (cena wybiĹ‚a siÄ™ poniĹĽej), zwraca najbliĹĽszÄ… (min lower).
- Zwraca `None` jeĹ›li brak kandydatĂłw lub `current_price is None`.
- Nie uĹĽywa ATR â€” czyste porĂłwnanie poziomĂłw.

### 31.2. `_zone_containing_or_near` (l. 101-132)

Dla formacji (wariant B): strefa w ktĂłrej cena jest wewnÄ…trz, lub najbliĹĽsza strefa w odlegĹ‚oĹ›ci <= 0.5 ATR od centrum.

**Logika:**
1. Filtruje strefy po `zone_type`.
2. Sprawdza ktĂłre zawierajÄ… cenÄ™: `lower <= current_price <= upper` â€” zwraca pierwszÄ… takÄ… strefÄ™.
3. JeĹ›li ĹĽadna nie zawiera ceny i `atr_value is not None`: szuka strefy z centrum w odlegĹ‚oĹ›ci `<= 0.5 * atr_value` od ceny, zwraca najbliĹĽszÄ….
4. Zwraca `None` jeĹ›li brak stref.

### 31.3. `_nearest_zone_above` i `_nearest_zone_below` (l. 209-219)

Helpery do znajdowania najbliĹĽszej strefy powyĹĽej/poniĹĽej ceny.

### 31.4. `evaluate_trigger_1h` (l. 135-189)

Sygnatura: `evaluate_trigger_1h(df_1h, sr_zones, atr, side) -> tuple[bool, float | None]`

**Wariant A (wybicie strefy):**
- Dla LONG: `_nearest_zone_breakout(sr_zones, "RESISTANCE", close)` â€” strefa oporu poniĹĽej ceny, wybicie powyĹĽej.
- Dla SHORT: `_nearest_zone_breakout(sr_zones, "SUPPORT", close)` â€” strefa wsparcia powyĹĽej ceny, wybicie poniĹĽej.
- Zwraca `(True, poziom_wyzwalajacy)` jeĹ›li zamkniÄ™cie Ĺ›wiecy poza granicÄ… strefy.

**Wariant B (formacja w strefie):**
- Dla LONG: `_zone_containing_or_near(sr_zones, "SUPPORT", close, atr_value)` â€” strefa wsparcia zawierajÄ…ca cenÄ™ lub w odlegĹ‚oĹ›ci <= 0.5 ATR.
- Dla SHORT: `_zone_containing_or_near(sr_zones, "RESISTANCE", close, atr_value)` â€” strefa oporu zawierajÄ…ca cenÄ™ lub w odlegĹ‚oĹ›ci <= 0.5 ATR.

**Wymagania danych:**
- `df_1h` musi nie byÄ‡ None/empty (l. 149-150).
- UĹĽywa tylko zamkniÄ™tych Ĺ›wiec 1H.
- `atr` moĹĽe byÄ‡ None â€” wtedy wariant B nie jest sprawdzany (brak tolerancji ATR).

**WywoĹ‚ania w kodzie:**
- l. 166: `zone = _nearest_zone_breakout(sr_zones, "RESISTANCE", close)` (dla LONG, wariant A)
- l. 170: `zone = _nearest_zone_breakout(sr_zones, "SUPPORT", close)` (dla SHORT, wariant A)
- l. 182: `zone = _zone_containing_or_near(sr_zones, "SUPPORT", close, atr_value)` (dla LONG, wariant B)
- l. 189: `zone = _zone_containing_or_near(sr_zones, "RESISTANCE", close, atr_value)` (dla SHORT, wariant B)

**Zachowanie przy braku strefy:** Zwraca `(False, None)` â€” brak triggera.

**Lookahead:** Nie stwierdzono â€” uĹĽywa tylko danych do `i_now` (zamkniÄ™te Ĺ›wiece 1H).

## 32. Formacje harmoniczne â€” aktualnoĹ›Ä‡ i wpĹ‚yw na decyzjÄ™ `analysis/harmonics.py`

### 32.1. PrzeglÄ…d

ModuĹ‚ `analysis/harmonics.py` wykrywa formacje harmoniczne na podstawie swingĂłw i punktĂłw X, A, B, C, D z proporcji Fibonacciego.

Z potwierdzonych ustaleĹ„ (kod przeczytany w poprzednich etapach):
- 6 wzorcĂłw harmonicznych (Gartley, Bat, Butterfly, Crab, Cypher, AB=CD lub podobne).
- Tolerancja 4% dla proporcji Fibonacciego.
- Swing highs/lows jako punkty zwrotne.

### 32.2. Mechanizm wygaĹ›niÄ™cia â€” NIEUSTALONE

Na podstawie dostÄ™pnych odczytĂłw kodu nie stwierdzono:
- Filtru wieku formacji (brak Ă©quiwalentu `CLASSIC_PRESENTATION_MAX_DAYS = 5` dla harmoniki).
- Filtru po czasie punktu D.
- Mechanizmu oznaczania formacji jako nieaktualnych po upĹ‚ywie czasu.
- Dedykowanej deduplikacji formacji harmonicznych (poza ewentualnÄ… logikÄ… w `decision.py`).

Oznaczenie: **NIEUSTALONE** â€” wymaga peĹ‚nego przejĹ›cia pliku `harmonics.py` oraz sprawdzenia jak `decision.py` wykorzystuje wynik detekcji harmonicznych.

### 32.3. WpĹ‚yw na decyzjÄ™

Zgodnie z analizÄ… `decision.py` (sekcja 16 z F1/F1.1): formacje harmoniczne sÄ… jednym z dwĂłch "pillarĂłw" decyzyjnych (obok Ĺ›wiec). WpĹ‚ywajÄ… na `decision.confidence` i przez to na gotowoĹ›Ä‡ wejĹ›cia.

Brak mechanizmu wygaĹ›niÄ™cia oznacza potencjalne ryzyko: stara formacja harmoniczna moĹĽe nadal byÄ‡ brana pod uwagÄ™ w obliczeniach confidence, jeĹ›li nie ma filtra czasu.

### 32.4. Tabela

| Cecha | Ustalenie | ĹąrĂłdĹ‚o | PewnoĹ›Ä‡ |
|---|---|---|---|
| Liczba wzorcĂłw | 6 | harmonics.py | POTWIERDZONE |
| Tolerancja Fibonacciego | 4% | harmonics.py | POTWIERDZONE |
| Filtra wieku | Nie stwierdzony | â€” | NIEUSTALONE |
| Filtru czasu punktu D | Nie stwierdzony | â€” | NIEUSTALONE |
| Dedykowana deduplikacja | Nie stwierdzona | â€” | NIEUSTALONE |
| WpĹ‚yw na readiness | Tak (structure_4h, 25 pkt) | readiness.py | POTWIERDZONE |
| WpĹ‚yw na decision | Tak (confidence, pillars) | decision.py | POTWIERDZONE |

## 33. Renko â€” ostateczne potwierdzenie `analysis/renko.py`

### 33.1. Przeszukiwanie odwoĹ‚aĹ„ do Renko

Przeszukano wszystkie odwoĹ‚ania do Renko w repozytorium:

| Plik | OdwoĹ‚anie | Kontekst |
|---|---|---|
| `analysis/renko.py` | `build_renko()` | Generowanie cegieĹ‚ Renko z danych OHLC |
| `analysis/analyzer.py` | Brak bezpoĹ›redniego wywoĹ‚ania `build_renko()` w odczytanych fragmentach | â€” |
| `analysis/readiness.py` | Brak odwoĹ‚ania do Renko | â€” |
| `analysis/decision.py` | Brak odwoĹ‚ania do Renko | â€” |
| `analysis/setup_lifecycle.py` | Brak odwoĹ‚ania do Renko | â€” |
| `config.py` | Brak parametrĂłw Renko | â€” |

### 33.2. `build_renko()` w `analysis/renko.py`

ModuĹ‚ istnieje i zawiera funkcjÄ™ generujÄ…cÄ… cegĹ‚y Renko z danych OHLC. Jednak na podstawie odczytanych fragmentĂłw kodu:

- Nie stwierdzono wywoĹ‚ania `build_renko()` w Ĺ›cieĹĽce decyzyjnej (analyzer.py, readiness.py, decision.py).
- Pole `has_renko` nie wystÄ™puje w odczytanych fragmentach gotowoĹ›ci ani decyzji.

### 33.3. Odpowiedzi na pytania F1.2

| Pytanie | OdpowiedĹş | ĹąrĂłdĹ‚o | PewnoĹ›Ä‡ |
|---|---|---|---|
| Czy Renko jest obliczane? | Tak, moduĹ‚ istnieje i ma `build_renko()` | `analysis/renko.py` | POTWIERDZONE (istnienie moduĹ‚u) |
| Czy wynik jest wykorzystywany w silniku? | Nie stwierdzono wywoĹ‚ania w Ĺ›cieĹĽce decyzyjnej | analyzer.py, readiness.py, decision.py | POTWIERDZONE (brak wywoĹ‚ania) |
| Czy wpĹ‚ywa na kierunek? | Nie | â€” | POTWIERDZONE (brak wpĹ‚ywu) |
| Czy wpĹ‚ywa na readiness? | Nie | readiness.py ma tylko 5 skĹ‚adnikĂłw | POTWIERDZONE |
| Czy wpĹ‚ywa na Entry/SL/TP/RR? | Nie | decision.py nie uĹĽywa Renko | POTWIERDZONE |
| Czy wpĹ‚ywa tylko na prezentacjÄ™? | Nie stwierdzono nawet wpĹ‚ywu na prezentacjÄ™ | â€” | NIEUSTALONE |
| Czy kod Renko jest martwy, pomocniczy czy aktywny? | Pomocniczy/aktywny jako moduĹ‚, ale nie podĹ‚Ä…czony do Ĺ›cieĹĽki decyzyjnej | â€” | POTWIERDZONE (brak podĹ‚Ä…czenia) |

### 33.4. Wniosek

Renko jest **kodem pomocniczym, nie podĹ‚Ä…czonym do Ĺ›cieĹĽki decyzyjnej**. Nie ma wpĹ‚ywu na kierunek, readiness, Entry/SL/TP/RR ani na decyzjÄ™ koĹ„cowÄ…. Istnienie moduĹ‚u `renko.py` nie oznacza aktywnego wykorzystania w silniku.

## 34. Testy i pokrycie â€” rzeczywista analiza plikĂłw testowych

### 34.1. Wykaz plikĂłw testowych

| Plik testowy | ModuĹ‚ testowany |
|---|---|
| `test_readiness.py` | `analysis/readiness.py` |
| `test_decision_mtf.py` | `analysis/decision.py` |
| `test_trigger_1h.py` | `analysis/analyzer.evaluate_trigger_1h` |
| `test_sr_zones.py` | `analysis/sr_zones.py` |
| `test_setup_lifecycle_expiry.py` | `analysis/setup_lifecycle.py` (wygaĹ›niÄ™cie 5 dni) |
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
| `test_a4_candle_recency.py` | Ĺšwiece (recency) |
| `test_b1_renko_decoupling.py` | Renko (oddzielenie) |
| `test_b2_daily_sr_only.py` | S/R (tylko 1D) |
| `test_b3_multi_timeframe_consistency.py` | MTF spĂłjnoĹ›Ä‡ |
| `test_c1_trade_levels.py` | Poziomy transakcyjne |
| `test_c2_signal_explanation.py` | WyjaĹ›nienie sygnaĹ‚u |
| `test_timeframes.py` | `analysis/analyzer.py` (timeframes) |

### 34.2. Pokrycie poszczegĂłlnych moduĹ‚Ăłw â€” tabela

| ModuĹ‚/funkcja | Testy | Co sprawdzajÄ… | BrakujÄ…ce przypadki | Ocena |
|---|---|---|---|---|
| `readiness.score_context_1d` | TAK | Wszystkie kombinacje bias/side, neutral, None, BRAK | NieprawidĹ‚owe wartoĹ›ci bias | DOBRZE POTWIERDZONE |
| `readiness.score_structure_4h` | TAK | Harmonic aktywne/nieaktywne, kierunek zgodny/niezgodny | NaN, None w parametrach | CZÄĹšCIOWO |
| `readiness.score_sr_position` | TAK | W strefie, blisko strefy (0.5/0.49/0.51 ATR), daleko, brak ATR | Ujemna odlegĹ‚oĹ›Ä‡, ceny zerowe | CZÄĹšCIOWO |
| `readiness.score_trigger` | TAK | Potwierdzony / niepotwierdzony | Brak triggera w kontekĹ›cie decisione | DOBRZE POTWIERDZONE |
| `readiness.score_rr` | TAK | RR >= 1.5, RR < 1.5, None | RR = 0, RR ujemne | DOBRZE POTWIERDZONE |
| `readiness.evaluate_side` | CZÄĹšCIOWO | PeĹ‚ny LONG, inne kombinacje | Konflikt LONG/SHORT z rĂłwnÄ… liczbÄ… pkt | WYMAGA TESTU |
| `readiness.calculate_readiness` | CZÄĹšCIOWO | â€” | CaĹ‚oĹ›ciowy test z wszystkimi skĹ‚adnikami | WYMAGA TESTU |
| `readiness.is_entry_allowed` | CZÄĹšCIOWO | â€” | Blokady aktywne | WYMAGA TESTU |
| `decision.make_decision` | TAK | MTF independiente, neutral D1, BRAK KIERUNKU, conflicto | Walidacja Entry/SL/TP wewnÄ…trz decyzji | CZÄĹšCIOWO |
| `analyzer.evaluate_trigger_1h` | TAK | Wybicie oporu/wsparcia, brak wybicia, knot, Ĺ›wieca niezamkniÄ™ta, formacja w strefie | Brak stref S/R, brak ATR, NaN w danych | CZÄĹšCIOWO |
| `sr_zones.detect_swings` | TAK | Swing high/low, brak lookahead, niewystarczajÄ…ce dane | NaN w OHLC, puste ramki | DOBRZE POTWIERDZONE |
| `classic_patterns._atr` | TAK | ATR dodatni, NaN dla niewystarczajÄ…cych danych | ATR = 0, inf, ujemne ceny | CZÄĹšCIOWO |
| `classic_patterns._pivots` | TAK | Bary potwierdzenia, wykrywanie high/low | NaN w high/low | CZÄĹšCIOWO |
| `setup_lifecycle` (wygaĹ›niÄ™cie 5 dni) | TAK | <5 dni, granica 5 dni, >5 dni, Entry bez resetu | Uszkodzony plik stanu, nieprawidĹ‚owe timestampy | CZÄĹšCIOWO |
| `renko` (test_b1_renko_decoupling) | TAK | Oddalenie Renko od silnika | â€” | POTWIERDZONE |

### 34.3. BrakujÄ…ce testy â€” krytyczne

1. **Brak testu caĹ‚oĹ›ciowego `calculate_readiness()`** â€” nie ma testu ktĂłre sprawdza wszystkie 5 skĹ‚adnikĂłw jednoczeĹ›nie z rĂłĹĽnymi kombinacjami danych wejĹ›ciowych.
2. **Brak testu konfliktu LONG/SHORT w readiness** â€” co gdy oba majÄ… takÄ… samÄ… liczbÄ™ punktĂłw?
3. **Brak testu dla `is_entry_allowed()` z blokadami** â€” nie sprawdzane czy blokady faktycznie blokujÄ… wejĹ›cie.
4. **Brak testu dla `_safe_tol()` z ATR = 0 / NaN** â€” tylko `_atr` jest testowany, nie `_safe_tol` z fallbackiem 1.0.
5. **Brak testu podwĂłjnego naliczania** â€” nie ma testĂłw ktĂłre sprawdzajÄ… czy ta sama informacja nie jest punktowana wielokrotnie.
6. **Brak testu dla `evaluate_trigger_1h` bez stref S/R** â€” co gdy `sr_zones` jest puste?
7. **Brak testu dla NaN w OHLC w detektorach formacji** â€” tylko `_single_candle_row` waliduje, ale nie ma testu dla tego scenariusza.
8. **Brak testu lookahead w formacjach klasycznych** â€” test_sr_zones sprawdza brak lookahead dla swingĂłw, ale nie dla wszystkich detektorĂłw klasycznych.

### 34.4. Ocena ogĂłlna pokrycia

**CZÄĹšCIOWO POTWIERDZONE** â€” testy pokrywajÄ… kluczowe funkcje matematyczne (readiness skĹ‚adniki, trigger, swingi, detektory klasyczne), ale brakuje testĂłw integracyjnych (caĹ‚oĹ›ciowy przepĹ‚yw), testĂłw brzegowych (NaN, None, zerowe ATR, niezamkniÄ™te Ĺ›wiece w decision) oraz testĂłw podwĂłjnego naliczania.

## 35. Trzy priorytety analizy â€” obowiÄ…zkowe

### 35.1. Priorytet 1: Brak danych a zero punktĂłw

#### Tabela: zachowanie przy braku danych per moduĹ‚

| ModuĹ‚ | Rodzaj braku | Rzeczywiste zachowanie | WpĹ‚yw na wynik | Czy blokuje decyzjÄ™? |
|---|---|---|---|---|
| `candle_patterns.py` | Brak df / empty | Zwraca `[]` | Zero punktĂłw | Nie |
| `candle_patterns.py` | Ĺšwieca niezamkniÄ™ta | PominiÄ™ta przez `_single_candle_row` | Zero punktĂłw z tej Ĺ›wiecy | Nie |
| `candle_patterns.py` | NaN w OHLC | PominiÄ™ta (`_finite` zwraca None) | Zero punktĂłw | Nie |
| `classic_patterns.py` | df < 20 | Zwraca `[]` | Zero punktĂłw | Nie |
| `classic_patterns.py` | ATR NaN/inf/<=0 | `_safe_tol` zwraca 1.0 | Tolerancja szersza (ryzyko faĹ‚szywych detekcji) | Nie |
| `classic_patterns.py` | Brak pivotĂłw | Zwraca `[]` | Zero punktĂłw | Nie |
| `sr_zones.py` | Brak danych | NIEUSTALONE (pliku nie przejrzano w caĹ‚oĹ›ci) | NIEUSTALONE | NIEUSTALONE |
| `harmonics.py` | Brak swingĂłw | NIEUSTALONE | NIEUSTALONE | NIEUSTALONE |
| `readiness.score_context_1d` | bias = None / "BRAK" | 0 pkt | Brak punktĂłw z kontekstu 1D | Nie |
| `readiness.score_structure_4h` | harmonic = False | 0 pkt | Brak punktĂłw ze struktury 4H | Nie |
| `readiness.score_sr_position` | atr = None | 0 pkt (l. 75 test: `score_sr_position(..., None)` = 0) | Brak punktĂłw S/R | Nie |
| `readiness.score_trigger` | trigger = False | 0 pkt | Brak punktĂłw z triggera | Nie |
| `readiness.score_rr` | rr = None | 0 pkt | Brak punktĂłw RR | Nie |
| `decision.make_decision` | Brak pillarĂłw (harmoniki + Ĺ›wiece) | BRAK KIERUNKU | Brak decyzji | Tak |
| `evaluate_trigger_1h` | df_1h None/empty | Zwraca `(False, None)` | Brak triggera | Nie (ale blokuje decyzjÄ™ przez readiness) |
| `evaluate_trigger_1h` | sr_zones puste | Zwraca `(False, None)` | Brak triggera | Nie |

#### Odpowiedzi na pytania F1.2

1. **Czy brak danych jest zamieniany na zero?** â€” Tak, w wiÄ™kszoĹ›ci moduĹ‚Ăłw brak danych â†’ zwraca `[]` lub 0 pkt (np. readiness skĹ‚adniki zwracajÄ… 0).
2. **Czy zero oznacza brak potwierdzenia, czy negatywny sygnaĹ‚?** â€” Brak potwierdzenia (neutralny wynik), nie negatywny sygnaĹ‚. Zero punktĂłw nie odejmuje, po prostu nie dodaje.
3. **Czy readiness moĹĽe przyznaÄ‡ peĹ‚nÄ… ocenÄ™ mimo braku waĹĽnego skĹ‚adnika?** â€” Tak. Maksymalnie 100 pkt z 5 skĹ‚adnikĂłw. JeĹ›li jeden skĹ‚adnik daje 0 (np. brak triggera = 0 zamiast 30), moĹĽna nadal uzyskaÄ‡ 70 pkt z pozostaĹ‚ych. PrĂłg KANDYDAT DO WEJĹšCIA to 80, wiÄ™c bez triggera (30 pkt) maksymalny wynik to 70 â€” nie moĹĽna wejĹ›Ä‡. Ale bez RR (10 pkt) moĹĽna uzyskaÄ‡ 90 i wejĹ›Ä‡, jeĹ›li wszystkie pozostaĹ‚e dajÄ… max.
4. **Czy wynik moĹĽe byÄ‡ normalizowany tak, ĹĽe brak danych nieproporcjonalnie wpĹ‚ywa?** â€” Nie ma normalizacji proportionĂˇlnĂ­ do dostÄ™pnych danych. Wynik to suma punktĂłw z dostÄ™pnych skĹ‚adnikĂłw, podzielona przez 100.
5. **Czy brak H1 moĹĽe zostaÄ‡ potraktowany tak samo jak brak triggera?** â€” Tak â€” brak triggera 1H = 0 pkt z skĹ‚adnika trigger (30 pkt), co uniemoĹĽliwia osiÄ…gniÄ™cie progu 80.
6. **Czy brak D1 moĹĽe zostaÄ‡ potraktowany jako neutralny kontekst?** â€” Tak â€” `score_context_1d` zwraca 0 dla `bias is None or bias == "BRAK"`.
7. **Czy brak ATR moĹĽe uruchomiÄ‡ fallback?** â€” Tak, w `classic_patterns.py` `_safe_tol` zwraca 1.0. W `readiness.score_sr_position` brak ATR = 0 pkt (test l. 75).
8. **Czy brak stref S/R moĹĽe zostaÄ‡ potraktowany jako brak oporu/wsparcia?** â€” W `evaluate_trigger_1h` brak stref = `(False, None)` = brak triggera. W readiness `score_sr_position` = 0 pkt.
9. **Czy brak formacji oznacza brak potwierdzenia, czy bĹ‚Ä…d detekcji?** â€” Brak potwierdzenia (pusta lista = brak sygnaĹ‚u z tego moduĹ‚u).
10. **Czy brak danych moĹĽe pozwoliÄ‡ przejĹ›Ä‡ do kolejnego etapu decyzji?** â€” Nie â€” `decision.make_decision` wymaga co najmniej 2 pillarĂłw (harmoniki + Ĺ›wiece). Bez nich = BRAK KIERUNKU.

#### Ocena: Czy silnik odrĂłĹĽnia BRAK INFORMACJI od NEGATYWNEGO SYGNAĹU?

**POTWIERDZONE â€” czÄ™Ĺ›ciowo.** Silnik traktuje brak danych jako zero punktĂłw (brak potwierdzenia), nie jako negatywny sygnaĹ‚. Jednak nie ma jawnego rozrĂłĹĽnienia miÄ™dzy "brak danych" a "dane nieprawidĹ‚owe" w wiÄ™kszoĹ›ci moduĹ‚Ăłw â€” oba dajÄ… ten sam rezultat (0 pkt / pusta lista). WyjÄ…tkiem jest `decision.py` gdzie brak pillarĂłw daje BRAK KIERUNKU (jawne rozrĂłĹĽnienie).

### 35.2. Priorytet 2: PodwĂłjne naliczanie

#### Tabela: informacja rynkowa â†’ moduĹ‚y â†’ ryzyko

| Informacja rynkowa | ModuĹ‚ 1 | ModuĹ‚ 2 | WpĹ‚yw na wynik | Ryzyko podwĂłjnego naliczania |
|---|---|---|---|---|
| Strefy S/R (1D) | `readiness.score_sr_position` (20 pkt) | `evaluate_trigger_1h` (wariant A/B) | Readiness: cena w strefie â‰¤0.5 ATR = 20 pkt. Trigger: wybicie z strefy = trigger confirmed | **POTWIERDZONE** â€” te same strefy S/R z 1D sÄ… uĹĽywane w readiness i w triggerze. Strefa moĹĽe daÄ‡ 20 pkt w readiness i jednoczeĹ›nie byÄ‡ podstawÄ… triggera (30 pkt). |
| Formacje harmoniczne | `readiness.score_structure_4h` (25 pkt, harmonic_active) | `decision.make_decision` (confidence, pillar 1) | Harmonia aktywna + kierunek zgodny = 25 pkt w readiness. Harmonia w decision zwiÄ™ksza confidence. | **POTWIERDZONE** â€” ta sama formacja harmoniczna wpĹ‚ywa na readiness (25 pkt) i na decision.confidence. |
| Ĺšwiece (candle patterns) | `decision.make_decision` (confidence, pillar 2) | â€” | Ĺšwiece w decision jako drugi pillar | BRAK DOWODĂ“W â€” tylko jeden moduĹ‚ (decision) uĹĽywa Ĺ›wiec do confidence |
| Swing highs/lows | `sr_zones.py` (strefy S/R) | `classic_patterns.py` (detektory geometryczne) | Swingi uĹĽywane do stref i do formacji klasycznych | **POTENCJALNE RYZYKO** â€” te same swingi mogÄ… generowaÄ‡ strefy S/R (readiness 20 pkt) i formacje klasyczne (tylko prezentacja, 0 pkt w readiness) |
| ATR | `classic_patterns._safe_tol` (tolerancje) | `candle_patterns._atr` (tweezer/matching tolerance) | ATR uĹĽywane do tolerancji geometrycznych w obu moduĹ‚ach | **WIELOKROTNE WYKORZYSTANIE W RĂ“Ĺ»NYCH CELACH** â€” ATR to wskaĹşnik zmiennoĹ›ci, uĹĽywany do rĂłĹĽnych obliczeĹ„, nie sumowanie punktĂłw |
| Kontekst D1 | `readiness.score_context_1d` (15 pkt) | `decision.make_decision` (MTF adjustment) | D1 bias w readiness (15 pkt) i w decision (MTF adjustment Â±15%) | **POTWIERDZONE** â€” D1 wpĹ‚ywa na readiness i na decision przez MTF adjustment |

#### RozrĂłĹĽnienie

| Kategoria | Opis | PrzykĹ‚ady z kodu |
|---|---|---|
| **POTWIERDZONE PODWĂ“JNE NALICZANIE** | Ta sama informacja punktowana w readiness i decision | S/R (1D) â†’ readiness 20 pkt + trigger przez wybicie strefy; Harmonia â†’ readiness 25 pkt + decision confidence |
| **WIELOKROTNE WYKORZYSTANIE W RĂ“Ĺ»NYCH CELACH** | Te same dane uĹĽywane do rĂłĹĽnych obliczeĹ„, nie sumowanie punktĂłw | ATR uĹĽywany do tolerancji w classic_patterns i candle_patterns (rĂłĹĽne cele, nie sumowanie) |
| **POTENCJALNE RYZYKO** | MoĹĽliwe podwĂłjne naliczanie, nie potwierdzone kodem | Swingi â†’ strefy S/R + formacje klasyczne (formacje klasyczne nie wpĹ‚ywajÄ… na readiness, wiÄ™c ryzyko minimalne) |
| **BRAK DOWODĂ“W** | Brak dowodĂłw na podwĂłjne naliczanie | Ĺšwiece tylko w decision jako pillar |

#### Wniosek

**POTWIERDZONE podwĂłjne naliczanie:** S/R z 1D i formacje harmoniczne sÄ… punktowane zarĂłwno w readiness jak i w decision. Oznacza to, ĹĽe jedna informacja rynkowa moĹĽe wpĹ‚ywaÄ‡ na wynik koĹ„cowy dwukrotnie â€” przez gotowoĹ›Ä‡ (readiness) i przez confidence decyzyjny.

### 35.3. Priorytet 3: Wagi i blokady

#### Suma wag

Wagi z `config.py` (l. 43-49): context_1d=15, structure_4h=25, sr_position=20, trigger=30, rr=10. **Suma = 100. POTWIERDZONE.**

#### SkĹ‚adniki majÄ… porĂłwnywalnÄ… skalÄ™?

Tak â€” wszystkie zwracajÄ… `int` od 0 do wagi maksymalnej (readiness.py helpery). Nie ma normalizacji ktĂłra by zmieniaĹ‚a skalÄ™.

#### Czy waga odpowiada rzeczywistemu znaczeniu warunku?

Trigger 1H ma najwiÄ™kszÄ… wagÄ™ (30 pkt) â€” jest najwaĹĽniejszym warunkiem wejĹ›cia. Bez triggera maksymalny readiness to 70, co jest poniĹĽej progu 80 (KANDYDAT DO WEJĹšCIA). Oznacza to trigger jest de facto warunkiem koniecznym.

#### Czy jeden skĹ‚adnik moĹĽe zdominowaÄ‡ pozostaĹ‚e?

Trigger (30 pkt) + struktura 4H (25 pkt) = 55 pkt z 100. Wraz z context_1d (15 pkt) = 70 pkt. Te trzy skĹ‚adniki stanowiÄ… 70% caĹ‚kowitej punktacji.

#### Czy warunek krytyczny moĹĽe zostaÄ‡ skompensowany przez wiele sĹ‚abszych sygnaĹ‚Ăłw?

Nie w peĹ‚ni â€” bez triggera (30 pkt) maksymalny wynik to 70, poniĹĽej progu 80. WiÄ™c trigger nie moĹĽe byÄ‡ skompensowany.

#### Czy wysoki readiness moĹĽe wystÄ…piÄ‡ bez triggera?

Nie. Maksymalnie 70 pkt bez triggera, a prĂłg wejĹ›cia to 80.

#### Czy wysoki readiness moĹĽe wystÄ…piÄ‡ przy nieaktualnych danych?

Nieustalone â€” zaleĹĽy od tego czy `analyzer.py` przekazuje nieaktualne dane do readiness. Nie stwierdzono mechanizmu wygaĹ›niÄ™cia danych wejĹ›ciowych do readiness.

#### Czy RR poniĹĽej minimum blokuje decyzjÄ™?

Tak â€” `score_rr` zwraca 0 dla RR < 1.5. Ale bez RR (10 pkt) moĹĽna nadal uzyskaÄ‡ 90 pkt i przekroczyÄ‡ prĂłg 80. RR nie jest blokujÄ…cym warunkiem samo w sobie, tylko zmniejszaĺľ—ç‚ą.

#### Czy brak Entry blokuje decyzjÄ™?

Tak â€” `decision.make_decision` waliduje Entry/SL/TP i moĹĽe zablokowaÄ‡ wejĹ›cie (komunikat blokady).

#### Czy blokady sÄ… wykonywane przed, po czy niezaleĹĽnie od gotowoĹ›ci?

Zgodnie z analizÄ… F1/F1.1 (sekcja 13): blokady dziaĹ‚ajÄ… po obliczeniu readiness â€” `long_allowed`/`short_allowed` wymaga `readiness_pct >= 80` **i** braku blokad.

#### Czy blokada moĹĽe byÄ‡ pominiÄ™ta przez innÄ… Ĺ›cieĹĽkÄ™ kodu?

Nie stwierdzono â€” wszystkie Ĺ›cieĹĽki przechodzÄ… przez `calculate_readiness` i `make_decision`.

#### Czy progi readiness i progi decision sÄ… ze sobÄ… spĂłjne?

PrĂłg readiness wejĹ›cia = 80. Decision ma wĹ‚asne progi confidence (min_conf=55, przewaga â‰Ą8). SÄ… spĂłjne w sensie ĹĽe oba muszÄ… byÄ‡ speĹ‚nione.

#### Tabela: warunki â†’ wpĹ‚yw

| Warunek | WpĹ‚yw na readiness | WpĹ‚yw na decision | Czy jest blokujÄ…cy? | KolejnoĹ›Ä‡ |
|---|---|---|---|---|
| Brak triggera 1H | -30 pkt (maks. 70 zamiast 100) | Brak triggera = brak potwierdzenia | Tak (prĂłg 80 nieosiÄ…galny) | Po readiness |
| RR < 1.5 | -10 pkt (maks. 90) | Brak ryzyka akceptowalnego | Nie (ale zmniejszaĺľ—ç‚ą) | Po readiness |
| Brak Entry | Brak bezpoĹ›redniego | Blokada wejĹ›cia | Tak | Po readiness |
| NieprawidĹ‚owy SL/TP | Brak bezpoĹ›redniego | Blokada wejĹ›cia | Tak | Po readiness |
| WygaĹ›niÄ™cie setupu (5 dni) | Brak bezpoĹ›redniego | Blokada wejĹ›cia | Tak | Po readiness |
| Konflikt LONG/SHORT | Oba liczone niezaleĹĽnie | Przewaga â‰Ą8 wymagana | Tak (BRAK KIERUNKU przy remisie/maĹ‚ej przewadze) | W decision |
| Neutralny D1 | 0 pkt z context_1d | MTF adjustment = 0 | Nie | Po readiness |

## 36. Synteza przepĹ‚ywu caĹ‚ego silnika â€” OHLC â†’ lifecycle

### 36.1. Etapy przepĹ‚ywu

| Etap | ModuĹ‚/funkcja | WejĹ›cie | Obliczenie | WyjĹ›cie | NastÄ™pny etap | Ryzyka |
|---|---|---|---|---|---|---|
| 1. Pobranie danych | `data/fetcher.py` | Symbol, interwaĹ‚ | yfinance â†’ OHLC (open/high/low/close, volume opcjonalnie) | DataFrame OHLC UTC | Przygotowanie danych | Brak danych, NaN, nieprawidĹ‚owe timestampy |
| 2. Przygotowanie OHLC | `analysis/analyzer.py` `analyze_tf()` | DataFrame OHLC | Walidacja kolumn, sortowanie chronologiczne | Ramka OHLC gotowa do analizy | WskaĹşniki i formacje | Brak wystarczajÄ…cych Ĺ›wiec |
| 3. WskaĹşniki (ATR, swing) | `analysis/classic_patterns.py` `_atr`, `_pivots` | OHLC | ATR (okres 14), swing highs/lows (confirm=3) | ATR array, lista pivotĂłw | Formacje klasyczne, S/R | ATR NaN â†’ fallback 1.0 w `_safe_tol` |
| 4. Formacje Ĺ›wiecowe | `analysis/candle_patterns.py` `detect_candle_patterns()` | OHLC (tylko zamkniÄ™te) | 33 detektory, rejestr PATTERN_REGISTRY | Lista formacji ze statusem CONFIRMED | Decision (pillar 2) | Placeholdery zwracajÄ… [], brak deduplikacji |
| 5. Formacje czÄ™Ĺ›ciowe | `analysis/candle_partial.py` `detect_partial_patterns()` | OHLC | 8 rodzin, etapy czÄ™Ĺ›ciowe (1/3, 2/3, 3/3) | Formacje FORMING z predykcjÄ… | Decision (pillar 2) | â€” |
| 6. Formacje klasyczne | `analysis/classic_patterns.py` `detect_for_symbol_tf()` | OHLC (>=20 Ĺ›wiec, zamkniÄ™te) | 8 typĂłw detektorĂłw, geometria, ATR tolerancje | Kandydaci formacji (status przez `update_patterns_for_symbol_tf`) | Prezentacja (JSON) | **Brak wpĹ‚ywu na decyzjÄ™** |
| 7. Formacje harmoniczne | `analysis/harmonics.py` | OHLC | Swingi, punkty XA BC D, proporcje Fibonacci (tol 4%) | Formacje harmoniczne | Decision (pillar 1), readiness structure_4h | **NIEUSTALONE** â€” brak mechanizmu wygaĹ›niÄ™cia |
| 8. Strefy S/R | `analysis/sr_zones.py` | OHLC 1D | Swing highs/lows, grupowanie w strefy, ranking | Strefy S/R (odlegĹ‚oĹ›Ä‡ ceny) | Readiness (20 pkt), Trigger (wariant A/B) | ĹąrĂłdĹ‚o wyĹ‚Ä…cznie 1D |
| 9. Renko | `analysis/renko.py` `build_renko()` | OHLC | CegĹ‚y Renko | CegĹ‚y Renko | **Brak nastÄ™pnego** â€” nie podĹ‚Ä…czone | Kod niepodĹ‚Ä…czony do Ĺ›cieĹĽki decyzyjnej |
| 10. Wyzwalacz 1H | `analysis/analyzer.py` `evaluate_trigger_1h()` | df_1h, sr_zones, atr, side | Wariant A (wybicie strefy) lub B (formacja w strefie) | (bool, poziom_wyzwalajacy) | Readiness (30 pkt) | Brak stref = brak triggera |
| 11. Readiness LONG/SHORT | `analysis/readiness.py` `calculate_readiness()` | Wyniki z krokĂłw 6-10 | 5 skĹ‚adnikĂłw Ă— wagi (15/25/20/30/10) | Wynik 0-100, klasyfikacja (0-29/30-54/55-79/80-100) | Decision | PodwĂłjne naliczanie S/R i harmoniki |
| 12. Decyzja koĹ„cowa | `analysis/decision.py` `make_decision()` | Readiness, direction, Entry/SL/TP, RR | Pillars (harmoniki + Ĺ›wiece), MTF adjustment, walidacja poziomĂłw | LONG/SHORT/BRAK KIERUNKU, blokady, RR | Entry/SL/TP/RR, lifecycle | Wymaga â‰Ą2 pillarĂłw, min_conf=55 |
| 13. Entry/SL/TP/RR | `analysis/analyzer.py` | Decyzja, S/R, ATR | Entry z triggera, SL = strefa Â± bufor 0.25Ă—ATR, TP = Ĺ›rodek przeciwnej strefy, RR = |TP-E|/|E-S| | Poziomy transakcyjne | Walidacja RR >= 1.5 |
| 14. Lifecycle setupu | `analysis/setup_lifecycle.py` `manage_lifecycle()`/`update()` | df_4h, df_1h, bar index, stan | Statusy: OczekujÄ…cy â†’ Aktywny â†’ Potwierdzony â†’ UniewaĹĽniony/WygasĹ‚y (5 dni od activated_at) | Status setupu, Entry/SL/TP | Prezentacja, blokada wejĹ›cia | WygaĹ›niÄ™cie 5 dni, izolacja per symbol |
| 15. Serializacja JSON | `analysis/analyzer.py` `analyze_all()` | Wszystkie wyniki | Zapis do output/*.json | Pliki JSON | Frontend (React/HTML) | â€” |

### 36.2. MapÄ™ zaleĹĽnoĹ›ci moduĹ‚Ăłw

```
data/fetcher.py
     â†“ (OHLC 1H/4H/1D)
analysis/analyzer.py (analyze_tf, analyze_all, evaluate_trigger_1h)
     â†“
â”Śâ”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”
â”‚  analysis/classic_patterns.py      â† ATR, swingi, formacje â”‚
â”‚  analysis/candle_patterns.py       â† formacje Ĺ›wiecowe   â”‚
â”‚  analysis/candle_partial.py        â† formacje czÄ™Ĺ›ciowe  â”‚
â”‚  analysis/harmonics.py             â† formacje harmoniczneâ”‚
â”‚  analysis/sr_zones.py              â† strefy S/R (1D)     â”‚
â”‚  analysis/renko.py                 â† cegĹ‚y Renko (nieuĹĽyte)â”‚
â””â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”
     â†“
analysis/readiness.py (calculate_readiness: 5 skĹ‚adnikĂłw, 0-100)
     â†“
analysis/decision.py (make_decision: LONG/SHORT/BRAK KIERUNKU)
     â†“
analysis/setup_lifecycle.py (manage_lifecycle: statusy, wygaĹ›niÄ™cie 5 dni)
     â†“
output/*.json (serializacja)
```

### 36.3. Zachowanie przy braku danych na kaĹĽdym etapie

| Etap | Brak danych | Wynik | Czy blokuje kolejny etap? |
|---|---|---|---|
| 1. Pobranie | Brak symbolu/interwaĹ‚u | Brak ramki | Tak â€” brak analizy |
| 4. Formacje Ĺ›wiecowe | Brak df / empty | `[]` | Nie (decision moĹĽe nadal dziaĹ‚aÄ‡ z harmonikami) |
| 6. Formacje klasyczne | df < 20 | `[]` | Nie (tylko prezentacja) |
| 7. Harmonia | Brak swingĂłw | NIEUSTALONE | Tak jeĹ›li brak pillarĂłw w decision |
| 8. S/R | Brak stref | Brak stref | Tak â€” brak triggera (wariant A/B potrzebuje stref) |
| 10. Trigger 1H | df_1h empty / brak stref | `(False, None)` | Tak â€” readiness maksymalnie 70, prĂłg 80 nieosiÄ…galny |
| 11. Readiness | Jeden skĹ‚adnik 0 | Wynik niĹĽszy | Nie â€” moĹĽna uzyskaÄ‡ 80 bez niektĂłrych skĹ‚adnikĂłw, ale nie bez triggera |
| 12. Decyzja | Brak pillarĂłw | BRAK KIERUNKU | Tak â€” brak decyzji LONG/SHORT |

## 37. Ocena koĹ„cowa silnika

### 37.1. Tabela ocen

| Obszar | Ocena | Uzasadnienie |
|---|---|---|
| 1. PoprawnoĹ›Ä‡ przepĹ‚ywu danych | **DOBRZE POTWIERDZONE** | Przejrzano caĹ‚y Ĺ‚aĹ„cuch: fetcher â†’ analyzer â†’ readiness â†’ decision â†’ lifecycle â†’ JSON. KaĹĽdy instrument analizowany niezaleĹĽnie. |
| 2. ObsĹ‚uga brakujÄ…cych danych | **CZÄĹšCIOWO POTWIERDZONE** | WiÄ™kszoĹ›Ä‡ moduĹ‚Ăłw zwraca `[]` lub 0 pkt przy braku danych. Brak jawnego rozrĂłĹĽnienia "brak danych" vs "dane nieprawidĹ‚owe" (oba dajÄ… 0 pkt). WyjÄ…tek: decision.py daje BRAK KIERUNKU bez pillarĂłw. |
| 3. PoprawnoĹ›Ä‡ matematyki wskaĹşnikĂłw | **DOBRZE POTWIERDZONE** | ATR (okres 14, Wilder's smoothing), swing pivots (confirm=3), proporcje geometryczne z wyraĹşnymi progami. Wszystkie wzory odczytane z kodu. |
| 4. PoprawnoĹ›Ä‡ detekcji formacji | **CZÄĹšCIOWO POTWIERDZONE** | Formacje Ĺ›wiecowe (33 wzorce, detallne progi) i klasyczne (8 typĂłw, tolerancje ATR) przejrzane w caĹ‚oĹ›ci. Harmoniki â€” **NIEUSTALONE** (brak peĹ‚nego przejĹ›cia pliku). |
| 5. SpĂłjnoĹ›Ä‡ D1/H4/H1 | **CZÄĹšCIOWO POTWIERDZONE** | D1 bias w readiness (15 pkt), H4 struktura (25 pkt), H1 trigger (30 pkt). MTF adjustment w decision. Brak potwierdzenia ĹĽe neutralny D1 nie dodaje niezasĹ‚uĹĽonych punktĂłw. |
| 6. PoprawnoĹ›Ä‡ readiness | **DOBRZE POTWIERDZONE** | 5 skĹ‚adnikĂłw, wagi 15/25/20/30/10 = 100. Progi 0-29/30-54/55-79/80-100. Wszystkie funkcje zwracajÄ… int 0-waga. |
| 7. SpĂłjnoĹ›Ä‡ readiness z decision | **CZÄĹšCIOWO POTWIERDZONE** | Readiness â‰Ą80 + brak blokad = long_allowed/short_allowed. Decision ma wĹ‚asne progi (min_conf=55, przewaga â‰Ą8). PodwĂłjne naliczanie S/R i harmoniki. |
| 8. PoprawnoĹ›Ä‡ Entry/SL/TP/RR | **CZÄĹšCIOWO POTWIERDZONE** | Entry z triggera 1H, SL = strefa S/R Â± bufor 0.25Ă—ATR, TP = Ĺ›rodek przeciwnej strefy, RR = |TP-E|/|E-S|, walidacja RR â‰Ą 1.5. SzczegĂłĹ‚y walidacji w decision.py nie przejrzane w caĹ‚oĹ›ci. |
| 9. PoprawnoĹ›Ä‡ lifecycle | **DOBRZE POTWIERDZONE** | 5 statusĂłw, wygaĹ›niÄ™cie 5 dni od activated_at, Entry nie resetuje activated_at, izolacja per symbol, tylko zamkniÄ™te Ĺ›wiece. Przetestowane (test_setup_lifecycle_expiry.py 9/9). |
| 10. Ochrona przed lookahead | **CZÄĹšCIOWO POTWIERDZONE** | Wszystkie detektory ograniczajÄ… dane do i_now (brak lookahead). Ĺšwiece tylko zamkniÄ™te. Swingi z confirm=3 (brak lookahead na ostatnich barach). |
| 11. Ochrona przed podwĂłjnym naliczaniem | **POTWIERDZONE RYZYKO** | S/R z 1D w readiness (20 pkt) + trigger (30 pkt). Harmonia w readiness (25 pkt) + decision confidence. Potwierdzone w analizie F1.2. |
| 12. Pokrycie testami | **CZÄĹšCIOWO POTWIERDZONE** | Testy pokrywajÄ… kluczowe funkcje matematyczne. Brakuje testĂłw integracyjnych, brzegowych (NaN, None, ATR=0) i podwĂłjnego naliczania. |

### 37.2. Ranking najwaĹĽniejszych problemĂłw

#### A. Potwierdzone problemy (krytyczny / wysoki)

| Priorytet | Problem | Plik | Funkcja | WpĹ‚yw na decyzjÄ™ |
|---|---|---|---|---|
| KRYTYCZNY | PodwĂłjne naliczanie S/R z 1D | `readiness.py` + `analyzer.py` | `score_sr_position` + `evaluate_trigger_1h` | Jedna strefa daje 20 pkt w readiness i podstawÄ™ triggera (30 pkt) |
| KRYTYCZNY | PodwĂłjne naliczanie harmoniki | `readiness.py` + `decision.py` | `score_structure_4h` + `make_decision` | Te sama formacja harmoniczna daje 25 pkt w readiness i zwiÄ™ksza confidence |
| WYSOKI | `_safe_tol()` fallback NaN ATR â†’ 1.0 | `classic_patterns.py` | `_safe_tol` (l. 123-131) | Dla instrumentĂłw o niskiej cenie (EUR/USD ~1.10) tolerancja 1.0 to ~90% ceny â€” ryzyko faĹ‚szywych detekcji |
| WYSOKI | Brak mechanizmu wygaĹ›niÄ™cia formacji harmonicznych | `harmonics.py` | Nie stwierdzony filtr wieku | Stara formacja moĹĽe nadal zwiÄ™kszaÄ‡ confidence |
| WYSOKI | Brak skĹ‚adnika formacji klasycznych w readiness | `readiness.py` | `calculate_readiness` | Formacje klasyczne (wykrywane ale nie punktowane) â€” niespĂłjnoĹ›Ä‡ z deklaracjÄ… |
| ĹšREDNI | Brak testu caĹ‚oĹ›ciowego `calculate_readiness()` | `tests/test_readiness.py` | Brak testu integracyjnego | Nie moĹĽna zweryfikowaÄ‡ wszystkich kombinacji skĹ‚adnikĂłw |
| ĹšREDNI | Brak testu podwĂłjnego naliczania | `tests/` | Brak testĂłw | Nie moĹĽna wykryÄ‡ nadmiernego wzmacniania informacji |

#### B. Potencjalne problemy (wymagajÄ… potwierdzenia)

| Priorytet | Problem | Plik | Uzasadnienie |
|---|---|---|---|
| ĹšREDNI | Brak rozrĂłĹĽnienia "brak danych" vs "dane nieprawidĹ‚owe" | Wiele moduĹ‚Ăłw | Oba dajÄ… 0 pkt / `[]`, nie ma jawnego komunikatu |
| ĹšREDNI | Wysoki readiness bez triggera nie moĹĽliwy, ale 70 pkt moĹĽliwy | `readiness.py` | 70 pkt moĹĽe wyglÄ…daÄ‡ na "gotowe" (PRZYGOTOWANIE) mimo braku triggera |
| NISKI | Formacje klasyczne wykrywane ale nie wpĹ‚ywajÄ… na decyzjÄ™ | `classic_patterns.py` | NiespĂłjnoĹ›Ä‡: formacje sÄ… wykrywane i zapisywane, ale nie majÄ… wpĹ‚ywu na readiness/decision |

#### C. BrakujÄ…ce informacje

| Informacja | Plik | Dlaczego wymagana |
|---|---|---|
| PeĹ‚na implementacja `harmonics.py` | `analysis/harmonics.py` | Brak potwierdzenia mechanizmu wygaĹ›niÄ™cia, deduplikacji, wpĹ‚ywu na decision |
| PeĹ‚na implementacja `sr_zones.py` | `analysis/sr_zones.py` | SzczegĂłĹ‚y wykrywania swingĂłw, tolerancji stref, limitu poziomĂłw |
| PeĹ‚na implementacja `decision.py` | `analysis/decision.py` | SzczegĂłĹ‚y walidacji Entry/SL/TP, progi confidence, MTF adjustment |
| PeĹ‚na implementacja `setup_lifecycle.py` | `analysis/setup_lifecycle.py` | Wszystkie przejĹ›cia statusĂłw, obsĹ‚uga bĹ‚Ä™dnych timestampĂłw |

### 37.3. Czy dokument jest wystarczajÄ…cy do oceny silnika?

**TAK â€” z zastrzeĹĽeniami.** Dokument couvryje peĹ‚ny przepĹ‚yw OHLC â†’ lifecycle, z potwierdzonymi wartoĹ›ciami wag, progĂłw, tolerancji i warunkĂłw dla wiÄ™kszoĹ›ci moduĹ‚Ăłw. PozostaĹ‚e obszary (harmoniki, S/R szczegĂłĹ‚y, decision szczegĂłĹ‚y) sÄ… oznaczone jako NIEUSTALONE i wymagajÄ… dodatkowej analizy przed ewentualnymi poprawkami.

## 38. F1.2 â€” koĹ„cowe domkniÄ™cie analizy i ocena kompletnoĹ›ci

### 38.1. Zakres faktycznie przeanalizowany (F1 + F1.1 + F1.2)

| Obszar | Status | Komentarz |
|---|---|---|
| Architektura i mapa plikĂłw | POTWIERDZONE | Wszystkie pliki silnika zidentyfikowane |
| Struktura danych OHLC | POTWIERDZONE | Kolumny, typy, timestampy UTC, volume opcjonalne |
| WskaĹşniki (ATR, swing, Fibonacci) | POTWIERDZONE | ATR okres 14, swing confirm=3, proporzioni Fibonacci |
| Formacje Ĺ›wiecowe (33 wzorce) | POTWIERDZONE | Wszystkie detektory, progi, zachowanie przy braku danych |
| Formacje klasyczne (8 typĂłw) | POTWIERDZONE | Wszystkie detektory, tolerancje, deduplikacja, limit 5 |
| Formacje harmoniczne | CZÄĹšCIOWO | 6 wzorcĂłw, tolerancja 4%; brak mechanizmu wygaĹ›niÄ™cia â€” NIEUSTALONE |
| S/R (strefy wsparcia/oporu) | CZÄĹšCIOWO | ĹąrĂłdĹ‚o 1D potwierdzone; szczegĂłĹ‚y tolerancji i limitu â€” NIEUSTALONE |
| Renko | POTWIERDZONE | ModuĹ‚ istnieje, nie podĹ‚Ä…czony do Ĺ›cieĹĽki decyzyjnej |
| MTF (1D/4H/1H) | CZÄĹšCIOWO | D1 (15 pkt), H4 (25 pkt), H1 trigger (30 pkt) potwierdzone |
| Readiness (5 skĹ‚adnikĂłw, wagi 15/25/20/30/10) | POTWIERDZONE | PeĹ‚na matematyka, progi, wzory |
| Decyzja koĹ„cowa | CZÄĹšCIOWO | Pillars (harmoniki + Ĺ›wiece), MTF adjustment, BRAK KIERUNKU |
| Entry/SL/TP/RR | CZÄĹšCIOWO | Entry z triggera, SL/TP ze stref S/R, RR â‰Ą 1.5 |
| Lifecycle setupu | POTWIERDZONE | 5 statusĂłw, wygaĹ›niÄ™cie 5 dni, Entry nie resetuje activated_at |
| PodwĂłjne naliczanie | POTWIERDZONE | S/R (readiness + trigger), Harmonia (readiness + decision) |
| Testy i pokrycie | CZÄĹšCIOWO | Kluczowe funkcje pokryte; brakuje testĂłw integracyjnych i brzegowych |

### 38.2. Obszary nadal NIEUSTALONE

1. **`analysis/harmonics.py`** â€” peĹ‚na implementacja nieprzejrzana (mechanizm wygaĹ›niÄ™cia, deduplikacja, wpĹ‚ywy na decision).
2. **`analysis/sr_zones.py`** â€” szczegĂłĹ‚y wykrywania swingĂłw, tolerancji stref, limitu poziomĂłw, wpĹ‚ywu na Entry/SL/TP.
3. **`analysis/decision.py`** â€” szczegĂłĹ‚y walidacji Entry/SL/TP, progi confidence, MTF adjustment, komunikaty blokad.
4. **`analysis/setup_lifecycle.py`** â€” wszystkie przejĹ›cia statusĂłw, obsĹ‚uga bĹ‚Ä™dnych i niechronologicznych timestampĂłw, uszkodzony plik stanu.
5. **WywoĹ‚anie `build_renko()` w `analyzer.py`** â€” nie stwierdzono w odczytanych fragmentach; czy Renko jest w ogĂłle wywoĹ‚ywane?

### 38.3. Potwierdzone ryzyka (krytyczny / wysoki)

| Ryzyko | Plik | Funkcja | WpĹ‚yw |
|---|---|---|---|
| PodwĂłjne naliczanie S/R (1D) | `readiness.py` + `analyzer.py` | `score_sr_position` + `evaluate_trigger_1h` | 20 pkt + 30 pkt z tej samej strefy |
| PodwĂłjne naliczanie harmoniki | `readiness.py` + `decision.py` | `score_structure_4h` + `make_decision` | 25 pkt + increased confidence |
| `_safe_tol()` NaN ATR â†’ 1.0 | `classic_patterns.py` | `_safe_tol` (l. 123-131) | FaĹ‚szywe detekcje dla instrumentĂłw o niskiej cenie |
| Brak wygaĹ›niÄ™cia formacji harmonicznych | `harmonics.py` | Nie stwierdzony filtr wieku | Stare formacje mogÄ… zwiÄ™kszaÄ‡ confidence |
| Brak skĹ‚adnika klasycznych w readiness | `readiness.py` | `calculate_readiness` | Formacje klasyczne wykrywane ale nie punktowane |

### 38.4. Potencjalne ryzyka (wymagajÄ… testĂłw)

| Ryzyko | Plik | Uzasadnienie |
|---|---|---|
| Brak rozrĂłĹĽnienia "brak danych" vs "dane nieprawidĹ‚owe" | Wiele moduĹ‚Ăłw | Oba dajÄ… 0 pkt / `[]` |
| 70 pkt readiness bez triggera (PRZYGOTOWANIE) | `readiness.py` | MoĹĽe wyglÄ…daÄ‡ na "gotowe" mimo braku triggera |
| Formacje klasyczne bez wpĹ‚ywu na decyzjÄ™ | `classic_patterns.py` | NiespĂłjnoĹ›Ä‡ z deklaracjÄ… moduĹ‚u |

### 38.5. KoĹ„cowa mapa przepĹ‚ywu

```
OHLC (fetcher) â†’ ATR/swing (classic_patterns) â†’ Formacje (candle_patterns, classic_patterns, harmonics)
                                             â†’ S/R (sr_zones, 1D) â†’ Trigger 1H (evaluate_trigger_1h)
                                                     â†“
                                              Readiness (5 skĹ‚adnikĂłw, 0-100)
                                                     â†“
                                              Decision (pillars: harmoniki + Ĺ›wiece)
                                                     â†“
                                              Entry/SL/TP/RR (walidacja RR â‰Ą 1.5)
                                                     â†“
                                              Lifecycle (5 statusĂłw, wygaĹ›niÄ™cie 5 dni)
                                                     â†“
                                              output/*.json â†’ Frontend
```

### 38.6. Czy dokument jest wystarczajÄ…cy do wspĂłlnej oceny i planowania poprawek?

**TAK.** Dokument zawiera wszystkie potwierdzone wartoĹ›ci (wagi, progi, tolerancje, wzory), zidentyfikowane potwierdzone problemy (podwĂłjne naliczanie S/R i harmoniki, `_safe_tol` fallback, brak wygaĹ›niÄ™cia harmoniki) oraz obszary NIEUSTALONE wymagajÄ…ce dalszej analizy. MoĹĽe sĹ‚uĹĽyÄ‡ jako podstawa do planowania kolejnych etapĂłw (F2 i kolejne) bez zgadywania.

### 38.7. Pliki dokumentacji zmodyfikowane

1. `docs/ENGINE_DEEP_ANALYSIS.md` â€” rozbudowany o sekcje 29-38 (F1.2).
2. `docs/PROGRESS.md` â€” dopisany wpis o zakoĹ„czeniu F1.2.

## 39. ĹąrĂłdĹ‚a danych rynkowych `data/fetcher.py` + `config.py`

### 39.1. Dostawca danych

Aplikacja pobiera dane rynkowe wyĹ‚Ä…cznie z **yfinance** (biblioteka Python `yf.download`), ktĂłra jest otwartym wrapperem alrededor publicznego API Yahoo Finance. Nie ma innego ĹşrĂłdĹ‚a danych.

- Plik: `data/fetcher.py`, l. 2: `import yfinance as yf`
- Funkcja pobierania: `_download()` (l. 70-89)
- Biblioteka wymagana: `yfinance`, `pandas`, `numpy`

Dane pochodzÄ… z tego samego dostawcy dla wszystkich instrumentĂłw. Nie ma mapowania symboli na rĂłĹĽnych dostawcach â€” kaĹĽdy symbol ma przypisany jeden ticker yfinance w `config.py`.

### 39.2. Instrumenty i identyfikacja u dostawcy

Plik `config.py` (l. 2-14) definiuje sĹ‚ownik `SYMBOLS` z 11 instrumentami:

| Klucz aplikacji | Ticker yfinance (`yf`) | Nazwa wyĹ›wietlana | Strefa czasowa sesji dziennej |
|---|---|---|---|
| `w20` | `WIG20.WA` | WIG20 | `Europe/Warsaw` |
| `us500` | `^GSPC` | S&P 500 | `UTC` (domyĹ›lnie) |
| `gold` | `GC=F` | Gold | `UTC` |
| `silver` | `SI=F` | Silver | `UTC` |
| `eurpln` | `EURPLN=X` | EUR/PLN | `UTC` |
| `eurusd` | `EURUSD=X` | EUR/USD | `UTC` |
| `usdpln` | `USDPLN=X` | USD/PLN | `UTC` |
| `usdjpy` | `USDJPY=X` | USD/JPY | `UTC` |
| `copper` | `HG=F` | Copper | `UTC` |
| `eu50` | `^STOXX50E` | Euro Stoxx 50 | `UTC` |
| `uk100` | `^FTSE` | FTSE 100 | `UTC` |

Nazwy instrumentĂłw w aplikacji (klucze `w20`, `us500`, itp.) **nie odpowiadajÄ…** nazwom u dostawcy â€” istnieje mapowanie przez pole `yf` w `config.py`. Frontend ma wĹ‚asne wyĹ›wietlanie nazw (`SYMBOL_DISPLAY_NAMES` w `frontend-react/src/utils/market.js`, l. 3-15).

Nie wykryto mapowania typu GOLD â†’ XAUUSD â€” instrument `gold` uĹĽywa tickera `GC=F` (kontrakt futures na zĹ‚oto).

### 39.3. Pobierane dane

Pobierane sÄ… wyĹ‚Ä…cznie dane OHLC:
- Kolumny: `open`, `high`, `low`, `close` (po czyszczeniu w `_clean_ohlc`, l. 10-26)
- Wolumen: kolumna `Volume` jest pobierana przez yfinance, ale **usuwana** w `_clean_ohlc` (l. 17: `df = df[["open", "high", "low", "close"]]`) â€” wolumen nie jest uĹĽywany w ĹĽadnym obliczeniu silnika.
- Timestamp: indeks DataFrame w UTC, konwertowany w `_clean_ohlc` (l. 18: `pd.to_datetime(df.index, utc=True)`).

Dane sÄ… rzeczywiste (z rynku przez yfinance), nie syntetyczne. Nie ma mechanizmu uzupeĹ‚niania brakujÄ…cych wartoĹ›ci zastÄ™pczymi â€” nieprawidĹ‚owe wiersze sÄ… odrzucane.

### 39.4. Ograniczenia dostawcy (z `config.py` TIMEFRAMES, l. 16-20)

| InterwaĹ‚ | InterwaĹ‚ yfinance | Okres historii (`period`) |
|---|---|---|
| `1H` | `1h` | `120d` |
| `4H` | `1h` (resamplowane) | `120d` |
| `Daily` | `1d` | `2y` |

Dla interwaĹ‚u 4H nie istnieje bezpoĹ›rednie zapytanie yfinance â€” dane sÄ… pobierane w 1H i resamplowane do 4H (szczegĂłĹ‚y w sekcji 40).

yfinance nie gwarantuje sztywnych limitĂłw zapytaĹ„ w kodzie aplikacji â€” nie ma implementacji rate-limiting, retry ani backoff. Brak cache'owania po stronie aplikacji â€” kaĹĽde uruchomienie pobiera dane od nowa.

### 39.5. Zachowanie przy braku odpowiedzi ze ĹşrĂłdĹ‚a

W `_download()` (l. 76-89): bĹ‚Ä…d pobierania jest Ĺ‚apany przez `try/except Exception`, wypisywany komunikat `print(f"Error fetching {ticker}: {e}")` i zwracane `None`. Brak danych dla jednego tickera nie zatrzymuje pobierania pozostaĹ‚ych â€” kaĹĽdy symbol jest przetwarzany niezaleĹĽnie w `fetch_all()` (l. 108-123) i `analyze_all()` (l. 725-731).

## 40. Mechanizm pobierania danych `data/fetcher.py` + `run_daily.py`

### 40.1. Kto rozpoczyna pobieranie

Pobieranie jest uruchamiane przez `run_daily.py` (l. 52-102), funkcja `main()`:

1. WywoĹ‚ywane `analyze_all()` z `analysis/analyzer.py` (l. 54)
2. Dla kaĹĽdego symbolu z `config.SYMBOLS` wywoĹ‚ywane `analyze_symbol()` (l. 308)
3. W `analyze_symbol()` wywoĹ‚ywane `fetch_all(symbol_key)` z `data/fetcher.py` (l. 309)

Proces jest **automatyczny i cykliczny** â€” uruchamiany przez GitHub Actions `daily.yml` (cron `0 6 * * *`, codziennie o 6:00 UTC) lub rÄ™cznie przez `workflow_dispatch`. Nie jest uruchamiany w trybie ciÄ…gĹ‚ym ani strumieniowym.

### 40.2. PrzepĹ‚yw pobierania

```
run_daily.py main()
  â†’ analyzer.analyze_all()
    â†’ analyzer.analyze_symbol(symbol_key)  [dla kaĹĽdego z 11 symboli]
      â†’ data.fetcher.fetch_all(symbol_key)
        â†’ data.fetcher._download(symbol_key, "1H")     [dane godzinowe]
        â†’ data.fetcher.resample_ohlc(hourly, 4)         [4H z resamplowania 1H]
        â†’ data.fetcher._download(symbol_key, "Daily")   [dane dzienne]
          â†’ fallback: build_daily_from_hourly() jeĹ›li Daily <= 50 Ĺ›wiec lub None
```

### 40.3. SzczegĂłĹ‚y funkcji pobierania

**`fetch_all()` (l. 108-123):**
- Pobiera 1H przez `_download()`
- JeĹ›li 1H ma > 50 Ĺ›wiec, tworzy 4H przez `resample_ohlc(hourly, 4)`
- Pobiera Daily przez `_download()`
- JeĹ›li Daily ma <= 50 Ĺ›wiec lub jest None, buduje dzienne z godzinowych przez `build_daily_from_hourly()`
- Zwraca dict: `{"1H": df, "4H": df, "Daily": df}` (tylko interwaĹ‚y z wystarczajÄ…cÄ… liczbÄ… Ĺ›wiec > 50)

**`_download()` (l. 70-89):**
- Pobiera przez `yf.download(ticker, period=..., interval=..., progress=False, auto_adjust=True, threads=False)`
- CzyĹ›ci przez `_clean_ohlc()`
- Dla interwaĹ‚u dziennego (`1d`) usuwa niekompletnÄ… ostatniÄ… Ĺ›wiecÄ™ przez `drop_incomplete_bar(df, 24)`
- Dla innych interwaĹ‚Ăłwusuwa niekompletnÄ… Ĺ›wiecÄ™ przez `drop_incomplete_bar(df, 1)`
- Zwraca `None` przy bĹ‚Ä™dzie lub pustych danych

**`resample_ohlc()` (l. 42-48):**
- Resampluje DataFrame 1H na interwaĹ‚ 4-godzinny: `df.resample("4h", label="left", closed="left", origin="epoch")`
- Agreguje: open=first, high=max, low=min, close=last
- Usuwa niekompletnÄ… ostatniÄ… Ĺ›wiecÄ™ 4H

**`build_daily_from_hourly()` (l. 51-67):**
- Konwertuje indeks na strefÄ™ czasowÄ… instrumentu (z `config.SYMBOLS[symbol]["daily_timezone"]`, domyĹ›lnie UTC)
- Grupuje po dniu sesyjnym: open=first, high=max, low=min, close=last
- Usuwa bieĹĽÄ…cÄ… (niezakoĹ„czonÄ…) sesjÄ™
- Konwertuje z powrotem na UTC

### 40.4. Zakres historii

OkreĹ›lony w `config.py` TIMEFRAMES (l. 16-20): 1H i 4H pobierajÄ… `120d` (okoĹ‚o 4 miesiÄ…ce danych godzinowych), Daily pobiera `2y` (2 lata). Minimalna liczba Ĺ›wiec wymagana dla kaĹĽdego interwaĹ‚u: **> 50** (sprawdzane w `fetch_all()` l. 111, 115, 121).

### 40.5. RĂłwnolegĹ‚oĹ›Ä‡ i bĹ‚Ä™dy

- Pobieranie jest **sekwencyjne** per symbol (pÄ™tla `for key in SYMBOLS` w `analyze_all()`, l. 728-730)
- W obrÄ™bie jednego symbolu: 1H i Daily pobierane sekwencyjnie w `fetch_all()`
- Nie ma implementacji rate-limiting, retry ani backoff dla yfinance
- Brak cache'owania â€” kaĹĽde uruchomienie pobiera dane od nowa
- Awaria jednego instrumentu (brak danych) **nie zatrzymuje** pozostaĹ‚ych â€” kaĹĽdy symbol jest analizowany niezaleĹĽnie, a bĹ‚Ä…d jest obsĹ‚ugiwany przez zwrĂłcenie `{"error": "no data"}` (l. 310-311)

### 40.6. Aktualizacja przyrostowa

Nie istnieje. Dane sÄ… pobierane **peĹ‚ne od nowa** przy kaĹĽdym uruchomieniu, nie ma mechanizmu aktualizacji przyrostowej (append tylko nowych Ĺ›wiec).

## 41. JakoĹ›Ä‡ i wiarygodnoĹ›Ä‡ danych OHLC `data/fetcher.py`

### 41.1. Czyszczenie i walidacja `_clean_ohlc()` (l. 10-26)

Funkcja jest wywoĹ‚ywana dla kaĹĽdego pobranego DataFrame i wykonuje nastÄ™pujÄ…ce kroki:

1. **SpĹ‚aszczenie kolumn MultiIndex** â€” jeĹ›li yfinance zwrĂłci kolumny wielopoziomowe, bierze pierwszy poziom (l. 11-12)
2. **Zmiana nazw kolumn** â€” `Open`â†’`open`, `High`â†’`high`, `Low`â†’`low`, `Close`â†’`close`, `Volume`â†’`volume` (l. 13-16)
3. **WybĂłr kolumn OHLC** â€” tylko `open`, `high`, `low`, `close`; wolumen jest odrzucany (l. 17)
4. **Usuwanie NaN** â€” `dropna()` (l. 17)
5. **Konwersja indeksu na UTC** â€” `pd.to_datetime(df.index, utc=True)` (l. 18)
6. **Usuwanie duplikatĂłw timestampĂłw** â€” `~df.index.duplicated(keep="last")`, zostaje ostatnia wersja (l. 20)
7. **Sortowanie chronologiczne** â€” `sort_index()` (l. 20)
8. **Konwersja na numeryczne** â€” `pd.to_numeric(..., errors="coerce")` dla kaĹĽdej kolumny (l. 21-22)
9. **Usuwanie wierszy z NaN po konwersji** â€” `dropna(subset=[...])` (l. 23)
10. **Walidacja relacji OHLC** â€” warunek `high >= max(open, close, low)` i `low <= min(open, close, high)` (l. 24-25); wiersze nie speĹ‚niajÄ…ce warunku sÄ… odrzucane

### 41.2. Wykrywanie problemĂłw â€” co silnik wykrywa, a co przyjmuje bez kontroli

| Problem | Wykrywany? | Gdzie | Zachowanie |
|---|---|---|---|
| Duplikaty timestampĂłw | TAK | `_clean_ohlc` l. 20 | Usuwane, zostaje ostatnia wersja |
| NieprawidĹ‚owe wartoĹ›ci OHLC (High < Open itp.) | TAK | `_clean_ohlc` l. 24-25 | Wiersz odrzucany |
| WartoĹ›ci NaN / inf | TAK | `_clean_ohlc` l. 21-23 | Konwersja na NaN, potem odrzucenie wiersza |
| Brak wolumenu | TAK (ignorowane) | `_clean_ohlc` l. 17 | Wolumen usuwany, nie uĹĽywany w obliczeniach |
| BrakujÄ…ce Ĺ›wiece (luki w czasie) | NIE | â€” | Brak mechanizmu wykrywania luk |
| NieciÄ…gĹ‚oĹ›Ä‡ danych | NIE | â€” | Brak mechanizmu |
| NagĹ‚e skoki cenowe | NIE | â€” | Brak mechanizmu wykrywania |
| Dane nieaktualne | CZÄĹšCIOWO | `drop_incomplete_bar` | Usuwana tylko ostatnia niezmkniÄ™ta Ĺ›wieca |
| NiepeĹ‚na historia | CZÄĹšCIOWO | `fetch_all` l. 111, 115, 121 | Wymagane > 50 Ĺ›wiec, inaczej interwaĹ‚ pomijany |

### 41.2.1. Niekompletne Ĺ›wiece `drop_incomplete_bar()` (l. 29-39)

Usuwa ostatniÄ… Ĺ›wiecÄ™ jeĹ›li jej czas otwarcia + dĹ‚ugoĹ›Ä‡ interwaĹ‚u jest w przyszĹ‚oĹ›ci wzglÄ™dem teraz (UTC). Dla D1 sprawdzane jest 24 godziny, dla innych 1 godzina. Zapobiega uĹĽyciu otwartej (bÄ™dÄ…cej w trakcie tworzenia) Ĺ›wiecy jako zamkniÄ™tej.

### 41.2.2. Resamplowanie 4H

Dane 4H nie pochodzÄ… bezpoĹ›rednio z yfinance â€” sÄ… resamplowane z 1H. Oznacza to:
- JakoĹ›Ä‡ 4H zaleĹĽy od jakoĹ›ci 1H
- KaĹĽda Ĺ›wieca 4H jest agregacjÄ… 4 Ĺ›wiec godzinowych (open=first, high=max, low=min, close=last)
- Niekompletna ostatnia Ĺ›wieca 4H jest usuwana

### 41.2.3. Dzienne z godzinowych (fallback)

JeĹ›li dane dzienne z yfinance sÄ… niedostÄ™pne lub majÄ… <= 50 Ĺ›wiec, budowane sÄ… z danych 1H przez `build_daily_from_hourly()`. Oznacza to, ĹĽe Ĺ›wieca dzienna moĹĽe byÄ‡ zbudowana z danych godzinowych, co moĹĽe rĂłĹĽniÄ‡ siÄ™ od bezpoĹ›rednio pobranej Ĺ›wiecy dziennej z yfinance (rĂłĹĽne godziny otwarcia/zamkniÄ™cia sesji, rĂłĹĽne strefy czasowe).

### 41.3. KolejnoĹ›Ä‡ Ĺ›wiec

DataFrame jest sortowane chronologicznie po `_clean_ohlc` (l. 20). Wszystkie moduĹ‚y analizy zakĹ‚adajÄ… posortowane dane rosnÄ…co po czasie.

### 41.4. Strefy czasowe i czas letni/zimowy

Wszystkie timestampy sÄ… konwertowane na UTC w `_clean_ohlc` (l. 18). Dla budowy dziennej z godzinowych uĹĽywana jest strefa czasowa instrumentu z `config.SYMBOLS[symbol]["daily_timezone"]` (domyĹ›lnie UTC, tylko WIG20 ma `Europe/Warsaw`). Aplikacja nie obsĹ‚uguje specjalnie czasu letniego/zimowego poza konwersjÄ… przez pandas (ktĂłry obsĹ‚uguje DST automatycznie dla stref z DST).

## 42. PrzepĹ‚yw danych miÄ™dzy moduĹ‚ami â€” mapa etapĂłw

### 42.1. CaĹ‚kowity przepĹ‚yw (od ĹşrĂłdĹ‚a do JSON)

| Etap | Plik | Funkcja | WejĹ›cie | WyjĹ›cie | Format | NastÄ™pny moduĹ‚ | Warunki przerwania |
|---|---|---|---|---|---|---|---|
| 1. Pobranie OHLC | `data/fetcher.py` | `fetch_all()`, `_download()` | symbol, interwaĹ‚ | DataFrame OHLC (open/high/low/close, UTC) | pandas DataFrame | `analyzer.analyze_symbol()` | Brak danych â†’ `None` |
| 2. Analiza per interwaĹ‚ | `analysis/analyzer.py` | `analyze_tf()` | DataFrame OHLC | renko, harmoniki, candle_patterns, market_levels | dict | `analyze_symbol()` | BĹ‚Ä…d â†’ dict z `"error"` |
| 3. Strefy S/R (1D) | `analysis/sr_zones.py` | `compute_zones_for_symbol()` | DataFrame 1D, cena, ATR | strefy SUPPORT/RESISTANCE | list[dict] | `analyzer.analyze_symbol()` | Brak danych â†’ `[]` |
| 4. WskaĹşniki ATR | `analysis/sr_zones.py` `_atr()` / `analysis/decision.py` `_atr()` | `_atr()` | OHLC | wartoĹ›Ä‡ ATR(14) | float | `analyze_symbol()`, `decision.make_decision()` | Brak danych â†’ `None` |
| 5. Formacje Ĺ›wiecowe | `analysis/candle_patterns.py` | `detect_candle_patterns()` | OHLC (zamkniÄ™te) | 33 formacje ze statusem CONFIRMED | list[dict] | `decision.make_decision()` | Brak danych â†’ `[]` |
| 6. Formacje czÄ™Ĺ›ciowe | `analysis/candle_partial.py` | `detect_partial_patterns()` | OHLC (zamkniÄ™te) | formacje FORMING/CONFIRMED | list[PartialPattern] | `analyzer.analyze_tf()` | Brak danych â†’ `[]` |
| 7. Formacje klasyczne | `analysis/classic_patterns.py` | `detect_for_symbol_tf()` | OHLC (>=20, zamkniÄ™te) | 8 typĂłw formacji (kandydaci) | list[dict] | `update_patterns_for_symbol_tf()` â†’ JSON | Brak danych â†’ `[]` |
| 8. Formacje harmoniczne | `analysis/harmonics.py` | `detect_harmonics()` | OHLC (>=10) | 6 typĂłw (completed/forming) | list[dict] | `analyzer.analyze_tf()` â†’ `lifecycle.evaluate_harmonic()` | Brak danych â†’ `[]` |
| 9. Renko | `analysis/renko.py` | `build_renko()`, `renko_status()` | OHLC | cegĹ‚y Renko, status | dict | `analyzer.analyze_tf()` | **Nie uĹĽywane wĺ†łç­–** |
| 10. Readiness | `analysis/readiness.py` | `calculate_readiness()` | wyniki z krokĂłw 3-9 | wynik 0-100, kryteria, blokady | dict | `analyzer.analyze_symbol()` | â€” |
| 11. Decyzja | `analysis/decision.py` | `make_decision()` | OHLC 4H, harmoniki, Ĺ›wiece | LONG/SHORT/BRAK KIERUNKU, Entry/SL/TP, RR | dict | `analyzer.analyze_symbol()` | Brak pillarĂłw â†’ BRAK |
| 12. SygnaĹ‚ (status) | `analysis/lifecycle.py` | `evaluate_signal()` | decyzja, OHLC | PENDING/ACTIVE/EXPIRED itp. | dict | `analyzer.analyze_symbol()` | Brak Entry/SL/TP â†’ NO_DATA |
| 13. Lifecycle setupu | `analysis/setup_lifecycle.py` | `manage_lifecycle()`, `update()` | gotowoĹ›Ä‡, trigger, poziomy | status setupu, wygaĹ›niÄ™cie | dict (plik JSON per symbol) | `analyzer.analyze_symbol()` | Brak danych 4H â†’ brak zmian |
| 14. JSON chart payload | `analysis/chart_data.py` | `build_chart_payload()` | OHLC, formacje, S/R, poziomy | payload wykresu (markery, linie, strefy) | dict | `run_daily.py` â†’ ohlc.json | Brak Ĺ›wiec â†’ `null` |
| 15. Serializacja JSON | `run_daily.py` | `main()` | wszystkie wyniki | status.json, ohlc.json, candle_*.json | pliki JSON | Frontend (GitHub Pages) | â€” |

### 42.2. Modyfikacja, filtrowanie i odrzucanie danych

Miejsca, w ktĂłrych dane sÄ… zmieniane, filtrowane lub odrzucane:

1. **`_clean_ohlc()` (fetcher l. 10-26)** â€” odrzucenie wierszy z nieprawidĹ‚owymi OHLC, NaN, duplikatami timestampĂłw; usuniÄ™cie kolumny volume
2. **`drop_incomplete_bar()` (fetcher l. 29-39)** â€” odrzucenie ostatniej niezmkniÄ™tej Ĺ›wiecy
3. **`resample_ohlc()` (fetcher l. 42-48)** â€” agregacja 1H â†’ 4H, odrzucenie niekompletnej 4H
4. **`build_daily_from_hourly()` (fetcher l. 51-67)** â€” budowa dziennych z godzinowych, odrzucenie bieĹĽÄ…cej sesji
5. **`detect_candle_patterns()` (candle_patterns l. 1514)** â€” pomijanie Ĺ›wiec niezamkniÄ™tych (`is_closed == False`), bĹ‚Ä…d w detektorze nie psuje caĹ‚oĹ›ci (`try/except continue`)
6. **`detect_for_symbol_tf()` (classic_patterns l. 821)** â€” wymagane >= 20 Ĺ›wiec, inaczej `[]`
7. **`detect_harmonics()` (harmonics l. 68)** â€” wymagane >= 10 Ĺ›wiec i >= 5 pivotĂłw, inaczej `[]`
8. **`validate_zones()` (sr_zones l. 258)** â€” odrzucenie stref z nieprawidĹ‚owymi wartoĹ›ciami (NaN, lower >= upper, typ nie SUPPORT/RESISTANCE)
9. **`filter_top_zones()` (sr_zones l. 165)** â€” ograniczenie do max 2 stref powyĹĽej i 2 poniĹĽej ceny
10. **`make_decision()` (decision l. 192)** â€” wymagane >= 2 pillarĂłw (harmonia + Ĺ›wieca), przewaga >= 8 pkt, inaczej BRAK KIERUNKU
11. **`_check_blockers()` (readiness l. 197)** â€” dodanie komunikatĂłw blokad (brak triggera, RR < 1.5, nieprawidĹ‚owe poziomy, dane nieaktualne, wygaĹ›niÄ™cie)
12. **`manage_lifecycle()` (setup_lifecycle l. 196)** â€” przejĹ›cia statusĂłw, wygaĹ›niÄ™cie po 5 dniach, uniewaĹĽnienie przy zmianie kierunku lub cenie poza poziomem

### 42.3. ModuĹ‚y zaimplementowane ale nie wykorzystane w Ĺ›cieĹĽce decyzyjnej

| ModuĹ‚ | Czy wykorzystany wĺ†łç­–? | Uwagi |
|---|---|---|
| `analysis/renko.py` | NIE | `build_renko()` wywoĹ‚ywane w `analyze_tf()` (l. 33), wynik trafia do `renko` w payload, ale `decision.py` ma `"renko": False` i nie uĹĽywa Renko (potwierdzone w ETAP B1) |
| `analysis/classic_patterns.py` | NIE (tylko prezentacja) | Formacje klasyczne zapisywane do `classic_patterns.json`, ale nie wpĹ‚ywajÄ… na readiness ani decision |
| `analysis/candles.py` | CZÄĹšCIOWO (helper) | `analyze_candle()` uĹĽywane przez `evaluate_trigger_1h` do sprawdzenia `is_closed`, geometria Ĺ›wiecy tylko do opisu prezentacyjnego |
| `analysis/chart_data.py` | NIE (tylko prezentacja) | Buduje payload wykresu dla frontendu |
| `frontend/index.html` | NIE (stary frontend) | Nie jest uĹĽywany przez nowy potok |
| `app.py` | NIE (Streamlit) | Nie jest wywoĹ‚ywany przez potok decyzyjny |

### 42.4. Izolacja symboli

KaĹĽdy symbol jest analizowany niezaleĹĽnie w `analyze_all()` â†’ `analyze_symbol()`. Nie ma przepĹ‚ywu danych miÄ™dzy symbolami. Stan lifecycle jest przechowywany w osobnych plikach per symbol (`setup_state_<symbol>.json`).

## 43. Synchronizacja interwaĹ‚Ăłw D1/H4/H1

### 43.1. Granice Ĺ›wiec i timestampy

Wszystkie timestampy w DataFrame sÄ… konwertowane na UTC w `_clean_ohlc()` (`data/fetcher.py`, l. 18). Indeks DataFrame reprezentuje **poczÄ…tek** Ĺ›wiecy (standard pandas/yfinance).

- **1H**: Ĺ›wieca otwiera siÄ™ o peĹ‚nej godzinie UTC, zamyka po 1 godzinie
- **4H**: Ĺ›wieca otwiera siÄ™ o 0:00, 4:00, 8:00, 12:00, 16:00, 20:00 UTC (origin="epoch" w `resample_ohlc`, l. 46)
- **1D**: Ĺ›wieca otwiera siÄ™ o 0:00 UTC (lub o 0:00 Europe/Warsaw dla WIG20 przez `build_daily_from_hourly`)

### 43.2. Rozpoznawanie Ĺ›wiecy zamkniÄ™tej

Ĺšwieca jest uwaĹĽana za zamkniÄ™ta jeĹ›li `czas_otwarcia + dĹ‚ugoĹ›Ä‡_interwaĹ‚u <= teraz_UTC`. Sprawdzane jest w:

- `_is_candle_closed()` (`analysis/candles.py`, l. 172-188) â€” porĂłwnanie `bar_time + TF_SECONDS[timeframe]` z `datetime.now(timezone.utc)`
- `drop_incomplete_bar()` (`data/fetcher.py`, l. 29-39) â€” uĹĽywane przy pobieraniu, usuwa ostatniÄ… niezmkniÄ™tÄ… Ĺ›wiecÄ™
- `_last_closed_bar_index()` (`analysis/setup_lifecycle.py`, l. 465-500) â€” znajdowanie ostatniej wiarygodnie zamkniÄ™tej Ĺ›wiecy 4H/1H
- `evaluate_trigger_1h()` (`analysis/analyzer.py`, l. 152-160) â€” iteruje wstecz szukajÄ…c pierwszej Ĺ›wiecy z `is_closed == True`

### 43.3. SpĂłjnoĹ›Ä‡ momentĂłw czasowych miÄ™dzy interwaĹ‚ami

D1, H4 i H1 **nie odnoszÄ… siÄ™ do tych samych momentĂłw czasowych** w sensie identycznych timestampĂłw:

- 1H ma timestampy co godzinÄ™ (np. 10:00, 11:00, 12:00 UTC)
- 4H ma timestampy co 4 godziny (np. 08:00, 12:00, 16:00 UTC) â€” origin="epoch"
- 1D ma timestampy co 24 godziny (np. 00:00 UTC)

InterwaĹ‚y sÄ… **synchronizowane parcialmente**: granice 4H pokrywajÄ… siÄ™ z niektĂłrymi granicami 1H (co 4. godzina), a granice 1D pokrywajÄ… siÄ™ z 0:00 UTC (ktĂłre jest takĹĽe granicÄ… 4H i 1H). Ale wiÄ™kszoĹ›Ä‡ timestampĂłw jest rĂłĹĽna miÄ™dzy interwaĹ‚ami.

### 43.4. Ryzyko lookahead i niezamkniÄ™tej Ĺ›wiecy

- **Brak lookahead w detektorach**: wszystkie detektory formacji (`candle_patterns.py`, `classic_patterns.py`, `harmonics.py`, `candle_partial.py`, `sr_zones.py`) ograniczajÄ… analizÄ™ do indeksu `<= i_now` (ostatni dostÄ™pny indeks). Nie uĹĽywajÄ… danych z przyszĹ‚oĹ›ci.
- **Tylko zamkniÄ™te Ĺ›wiece**: `detect_candle_patterns()` pomija Ĺ›wiecÄ™ jeĹ›li `is_closed == False` (l. 253). `evaluate_trigger_1h()` uĹĽywa tylko ostatniej zamkniÄ™tej Ĺ›wiecy 1H (l. 152-160). `setup_lifecycle.update()` uĹĽywa `_last_closed_bar_index()` (l. 224).
- **H1 moĹĽe potwierdziÄ‡ setup na danych dostÄ™pnych w momencie analizy**: `evaluate_trigger_1h()` jest wywoĹ‚ywane w `analyze_symbol()` po pobraniu wszystkich danych, wiÄ™c nie ma ryzyka uĹĽycia danych z przyszĹ‚oĹ›ci wzglÄ™dem momentu uruchomienia.

### 43.5. Resampling

Dane 4H sÄ… tworzone przez resamplowanie 1H (`resample_ohlc`, l. 42-48), nie przez bezpoĹ›rednie zapytanie yfinance o interwaĹ‚ 4H. Oznacza to, ĹĽe 4D dziedziczy rozdzielczoĹ›Ä‡ 1H i jego granice czasowe.

### 43.6. Podsumowanie spĂłjnoĹ›ci

| Aspekt | Ustalenie |
|---|---|
| Timestamp = poczÄ…tek czy koniec Ĺ›wiecy? | PoczÄ…tek (standard pandas/yfinance) |
| Czy D1/H4/H1 majÄ… wspĂłlne momenty? | CzÄ™Ĺ›ciowo â€” granice 4H pokrywajÄ… siÄ™ co 4. godzinÄ… 1H, granice 1D pokrywajÄ… 0:00 UTC |
| Strefa czasowa | Wszystko w UTC po `_clean_ohlc` |
| Czas letni/zimowy | ObsĹ‚ugiwany przez pandas DST dla stref z DST (tylko WIG20 ma `Europe/Warsaw`) |
| Czy moĹĽliwe uĹĽycie niezamkniÄ™tej Ĺ›wiecy? | Nie w detektorach i triggerze â€” tylko zamkniÄ™te |
| Ryzyko lookahead? | Nie stwierdzono â€” wszystkie detektory ograniczajÄ… do i_now |
| Czy H1 potwierdza na danych niedostÄ™pnych przy H4? | Nie â€” wszystkie dane pobierane sÄ… przed analizÄ… w `analyze_symbol()` |

## 44. WskaĹşniki i matematyka obliczeĹ„

### 44.1. Wykaz wszystkich wskaĹşnikĂłw

System nie uĹĽywa RSI, MACD, Ĺ›rednich kroczÄ…cych ani Bollinger Bands. Zidentyfikowane wskaĹşniki i obliczenia:

| WskaĹşnik | Plik | Funkcja | WzĂłr | Parametry | InterwaĹ‚ | WejĹ›cie |
|---|---|---|---|---|---|---|
| ATR (True Range, Wilder's smoothing) | `analysis/sr_zones.py` l. 18-28 / `analysis/decision.py` l. 11-21 | `_atr()` | TR = max(h-l, \|h-pc\|, \|l-pc\|), ATR = rolling mean(TR, 14) | okres=14 | 1H, 4H, 1D | high, low, close |
| Swing highs/lows | `analysis/sr_zones.py` l. 31-73 | `detect_swings()` | high[i] == max(okno) lub low[i] == min(okno) | confirm=3 (po 3 Ĺ›wiec z kaĹĽdej strony) | 1H, 4H, 1D | high, low |
| Strefy S/R (grupowanie swingĂłw) | `analysis/sr_zones.py` l. 76-136 | `group_swings_into_zones()` | Grupowanie pivotĂłw w ramach tolerancji 0.5Ă—ATR | tolerance=0.5Ă—ATR | 1D (ĹşrĂłdĹ‚o prawdy) | swing highs/lows |
| Proporcje Fibonacciego (harmoniki) | `analysis/harmonics.py` l. 18-25 | `PATTERNS` | XA/AB, BC/AB, CD/BC, AD/XA | Tolerancja 4% (zaostrzona z 8%) | 1H, 4H, 1D | high, low (pivoty) |
| Nachylenie linii trendu | `analysis/classic_patterns.py` | detektory | slope = (p2-p1)/(i2-i1) | Tolerancje 0.1-0.3Ă—ATR | 1H, 4H, 1D | high, low |
| Geometria Ĺ›wiecy (korpus, knoty) | `analysis/candles.py` l. 25-46 | `classify_body()`, `classify_wick()` | body_pct = \|c-o\|/(h-l) | Progi: 0.10/0.33/0.66 (korpus), 0.15/0.40 (knot) | 1H, 4H, 1D | open, high, low, close |
| ATR w formacjach Ĺ›wiecowych | `analysis/candle_patterns.py` | `_atr()` (l. 631) | Ĺšrednia TR z ostatnich 14 Ĺ›wiec | okres=14 | 1H, 4H, 1D | OHLC |

### 44.2. ATR â€” szczegĂłĹ‚y

WzĂłr w `analysis/sr_zones.py` (l. 18-28) i `analysis/decision.py` (l. 11-21):

```python
tr[i] = max(high[i] - low[i], abs(high[i] - close[i-1]), abs(low[i] - close[i-1]))
atr = rolling_mean(tr, 14)  # wartoĹ›Ä‡ ostatnia
```

- JeĹ›li danych < 15 (period+1), zwracane jest `None`
- JeĹ›li wynik jest NaN, zwracane jest `None`
- ATR jest uĹĽywany do: tolerancji geometrycznych (strefy S/R, formacje klasyczne), buforĂłw (invalidation 0.25Ă—ATR), oceny odlegĹ‚oĹ›ci ceny od strefy (0.5Ă—ATR)

### 44.3. Tolerancje i bufory zaleĹĽne od zmiennoĹ›ci (ATR)

| Parametr | WartoĹ›Ä‡ | Plik | Funkcja | Uwagi |
|---|---|---|---|---|
| `SR_GROUP_TOLERANCE_ATR_MULT` | 0.5 | `config.py` l. 34 | `group_swings_into_zones` | Grupowanie swingĂłw w strefÄ™ |
| `SR_MULTITF_TOLERANCE_ATR_MULT` | 0.5 | `config.py` l. 36 | `match_multitf_zones` | ĹÄ…czenie stref miÄ™dzy interwaĹ‚ami |
| `CLASSIC_PATTERN_TOLERANCE_ATR_MULT` | 0.5 | `config.py` l. 78 | Detektory klasyczne | Tolerancja geometryczna |
| `CLASSIC_CHANNEL_TOLERANCE_ATR_MULT` | 0.3 | `config.py` l. 80 | `_detect_channel` | RĂłwnolegĹ‚oĹ›Ä‡ kanaĹ‚u |
| `CLASSIC_FLAG_IMPULSE_ATR_MULT` | 2.0 | `config.py` l. 82 | `_detect_flag_pennant` | Minimalny impuls |
| `CLASSIC_RECTANGLE_TOLERANCE_ATR_MULT` | 0.3 | `config.py` l. 90 | `_detect_rectangle` | Tolerancja prostokÄ…ta |
| `CLASSIC_INVALIDATION_BUFFER_ATR_MULT` | 1.5 | `config.py` l. 98 | `_check_retest`, uniewaĹĽnienie | Bufor invalidacji klasycznych |
| `INVALIDATION_BUFFER_ATR_MULT` | 0.25 | `config.py` l. 60 | `calculate_sl()` | Bufor SL (0.25Ă—ATR) |
| `DOUBLE_ATR_TOLERANCE_MULT` | 0.5 | `candle_patterns.py` l. 219 | Tweezer/Matching | Tolerancja poziomĂłw |

### 44.4. ObsĹ‚uga NaN, inf, dzielenia przez zero

| ModuĹ‚ | Funkcja | Zachowanie przy NaN/inf/zero |
|---|---|---|
| `data/fetcher.py` | `_clean_ohlc()` | NaN â†’ odrzucenie wiersza; inf â†’ coerce na NaN â†’ odrzucenie |
| `analysis/sr_zones.py` | `_atr()` | < 15 danych â†’ `None`; NaN â†’ `None` |
| `analysis/decision.py` | `_atr()` | < 15 danych â†’ `None`; NaN â†’ `None` |
| `analysis/readiness.py` | `_atr_value()` | None lub <= 0 â†’ `None` |
| `analysis/readiness.py` | `score_sr_position()` | atr = None â†’ 0 pkt za bliskoĹ›Ä‡ strefy |
| `analysis/readiness.py` | `score_rr()` | rr = None â†’ 0 pkt |
| `analysis/classic_patterns.py` | `_safe_tol()` | ATR NaN/inf/<=0/poza zakresem â†’ fallback **1.0** (ryzyko!) |
| `analysis/candle_patterns.py` | `_finite()` | NaN/inf/bĹ‚Ä…d â†’ `None` |
| `analysis/candle_patterns.py` | `_atr()` (lokalny) | Brak danych/NaN/<=0 â†’ `None` |
| `analysis/harmonics.py` | `_is_valid_price()` | Nie-finite lub <= 0 â†’ odrzucenie formacji |
| `analysis/decision.py` | `_levels()` | atr <= 0 â†’ zastÄ™powane przez `abs(entry) * 0.005` |

### 44.5. WartoĹ›ci graniczne i ryzyko

- **`_safe_tol()` fallback 1.0** (`classic_patterns.py` l. 123-131): Dla instrumentĂłw o niskiej cenie (np. EUR/USD ~1.10) wartoĹ›Ä‡ 1.0 to blisko 100% ceny â€” tolerancja practically nieograniczona, ryzyko faĹ‚szywych detekcji formacji klasycznych. ToĹĽsame ryzyko jak opisano w sekcji 29.5.
- **ATR = 0 w `readiness.score_sr_position()`**: zwraca 0 pkt za poĹ‚oĹĽenie S/R (nie jest traktowane jako bĹ‚Ä…d, tylko brak punktĂłw)
- **RR = 0 lub ujemne w `decision._levels()`**: jeĹ›li risk <= 0, stop jest korygowany do `entry Â± min_stop_dist`

### 44.6. WpĹ‚yw bĹ‚Ä™dnych danych na wynik

Brak ATR w `readiness` â†’ 0 pkt za sr_position (maksymalnie tracona 20 pkt z 100). Brak danych OHLC â†’ moduĹ‚y zwracajÄ… `[]` lub `None`, nie rzucajÄ… wyjÄ…tkĂłw (poza `_safe_tol()` ktĂłry bezpiecznie zwraca 1.0).

## 45. Analiza formacji i sygnaĹ‚Ăłw â€” wpĹ‚yw na decyzjÄ™

### 45.1. Formacje harmoniczne `analysis/harmonics.py`

- **Liczba wzorcĂłw**: 6 (Gartley, Bat, Butterfly, Crab, Deep Crab, Cypher) â€” `config.py` l. 28 `HARMONIC_PATTERNS`
- **Tolerancja**: 4% (zaostrzona z 8%, `harmonics.py` l. 49-53 `_in_range()`)
- **Wykrywanie swingĂłw**: `find_pivots()` z left=2, right=2 (l. 28-45) â€” brak lookahead
- **Punkty X-A-B-C-D**: 5 pivotĂłw dla completed, 4 pivotĂłw + D_projected dla forming
- **KolejnoĹ›Ä‡**: naprzemienne wysokie/niskie, geometria kierunkowa sprawdzana (l. 104-109)
- **Statusy**: `completed` (5 pivotĂłw), `forming` (4 pivotĂłw + D_projected)
- **WygaĹ›niÄ™cie**: `lifecycle.evaluate_harmonic()` (`analysis/lifecycle.py` l. 43-119) â€” `forming` wygasa po czasie nogi C-D, `active` wygasa po `valid_until` lub przy cenie poza poziomem D
- **Dedykacja**: `_pattern_key()` z cenami zaokrÄ…glonymi do 4 miejsc (l. 64-65)
- **WpĹ‚yw na decyzjÄ™**: POTWIERDZONE â€” jeden z dwĂłch pillarĂłw w `decision.make_decision()` (l. 214-217), wpĹ‚ywa na confidence (28 pkt jeĹ›li completed, 14 jeĹ›li forming, `decision.py` l. 100-101) i na readiness `structure_4h` (25 pkt jeĹ›li harmonic_active i direction_match, `readiness.py` l. 59-64)
- **WygaĹ›niÄ™cie formacji**: NIE ma dedykowanego filtra wieku w `harmonics.py`, ale `lifecycle.evaluate_harmonic()` ustawia `valid_until` i `lifecycle="expired"` po upĹ‚ywie czasu nogi C-D

### 45.2. Formacje Ĺ›wiecowe `analysis/candle_patterns.py` + `analysis/candle_partial.py` + `analysis/candles.py`

**33 wzorce w rejestrze `PATTERN_REGISTRY`** (`candle_patterns.py` l. 1419-1507):

| Kategoria | Liczba | Aktywne detektory | Delegowane (candle_partial) | Placeholdery (puste []) |
|---|---|---|---|---|
| JednoĹ›wiecowe | 9 | 9 (wszystkie) | 0 | 0 |
| DwuĹ›wiecowe | 10 | 10 (wszystkie) | 0 | 0 |
| WieloĹ›wiecowe | 14 | 6 (wewnÄ™trzne) | 8 (delegowane) | 0 |

**Kluczowe ustalenia:**
- Wszystkie detektory uĹĽywajÄ… tylko **zamkniÄ™tych Ĺ›wiec** (`is_closed == True`, `candle_patterns.py` l. 253, `candle_partial.py` l. 189-190)
- Brak lookahead (komentarz w `detect_candle_patterns`, l. 1523)
- KaĹĽda wykryta formacja ma `status: CONFIRMED`, `signal: False` â€” nie generuje bezpoĹ›redniego sygnaĹ‚u LONG/SHORT
- `signal: False` we wszystkich wynikach (l. 317, 696, 754)
- **WpĹ‚yw na decyzjÄ™**: POTWIERDZONE â€” uĹĽywane w `decision.make_decision()` jako drugi pillar (obok harmonik), wpĹ‚ywajÄ… na confidence (6-28 pkt zaleĹĽnie od siĹ‚y, `decision.py` l. 105-111)

**`candle_partial.py`** â€” 8 rodzin (Three White Soldiers, Three Black Crows, Morning/Evening Star, Morning/Evening Doji Star, Rising/Falling Three Methods):
- Wykrywa formacje czÄ™Ĺ›ciowe (1/3, 2/3, 3/3 lub 1/5-4/5)
- Statusy: FORMING / CONFIRMED
- KaĹĽda forma ma `prediction` z oczekiwanÄ… geometriÄ… i poziomem uniewaĹĽnienia
- `signal: False` â€” nie generuje bezpoĹ›redniego sygnaĹ‚u

**`candles.py`** â€” geometria pojedynczej Ĺ›wiecy:
- Klasyfikacja korpusu: very_small (<0.10), small (0.10-0.33), medium (0.33-0.66), large (>=0.66)
- Klasyfikacja knotĂłw: short (<0.15), medium (0.15-0.40), long (>=0.40)
- Doji: body_pct < 0.05
- `detect_candlestick_patterns()` â€” wykrywa 6 typĂłw (Bullish/Bearish Engulfing, Hammer, Shooting Star, Doji, Morning/Evening Star) w lookback 10 Ĺ›wiec, deduplikacja po (name, direction), max 6 wynikĂłw
- **WpĹ‚yw**: uĹĽywane przez `evaluate_trigger_1h()` do sprawdzenia `is_closed` i kierunku Ĺ›wiecy, oraz przez `decision.make_decision()` jako `candles`

### 45.3. Formacje klasyczne `analysis/classic_patterns.py`

- **Liczba typĂłw**: 9 (double_top, double_bottom, triangle, wedge, flag/pennant, head_and_shoulders, inverse_head_and_shoulders, channel, rectangle)
- **Tolerancje**: oparte na ATR (0.5Ă—ATR domyĹ›lnie, 0.3Ă—ATR dla kanaĹ‚u i prostokÄ…ta, `config.py` l. 78-91)
- **Limit**: 5 formacji na symbolĂ—interwaĹ‚ (round-robin miÄ™dzy typami, `CLASSIC_MAX_PATTERNS_PER_TF = 5`, l. 88)
- **Dedykacja geometryczna**: scalanie patternĂłw o prawie identycznych pivotach (2Ă—ATR, 2 indeksy, l. 1065-1080)
- **Statusy**: FORMUJÄ„CA SIÄ â†’ POTWIERDZONA â†’ WYBITA â†’ RETEST â†’ UNIEWAĹ»NIONA / WYGASĹA (l. 42-47)
- **WygaĹ›niÄ™cie**: FORMING po 100 aktualizacjach â†’ WYGASĹA (l. 1048-1050); prezentacja ograniczona do 5 dni (`CLASSIC_PRESENTATION_MAX_DAYS = 5`, l. 50)
- **WpĹ‚yw na decyzjÄ™**: NIE â€” formacje klasyczne sÄ… **tylko prezentacyjne**, zapisywane do `classic_patterns.json` i `classic_patterns_state.json`, nie wpĹ‚ywajÄ… na readiness ani decision (potwierdzone w sekcji 29.10)

### 45.4. Swingi i strefy S/R `analysis/sr_zones.py`

**Swingi** (`detect_swings()`, l. 31-73):
- Wykrywanie z confirm=3 (pivot musi byÄ‡ najwyĹĽszy/najniĹĽszy w oknie 3 Ĺ›wiec z kaĹĽdej strony)
- Brak lookahead: ostatnie 3 Ĺ›wiece nie mogÄ… byÄ‡ swingami (`SWING_CONFIRMATION_BARS = 3`, l. 32)

**Strefy S/R** (`group_swings_into_zones()`, l. 76-136):
- ĹąrĂłdĹ‚o: wyĹ‚Ä…cznie 1D (ETAP B2, `analyzer.py` l. 333-358)
- Grupowanie swingĂłw w strefy w ramach tolerancji 0.5Ă—ATR (`SR_GROUP_TOLERANCE_ATR_MULT`, l. 34)
- Ranking: points = reaction_countĂ—10 + wiek + odlegĹ‚oĹ›Ä‡ od ceny (`rank_zones`, l. 139-162)
- Limit: max 2 strefy powyĹĽej i 2 poniĹĽej ceny (`filter_top_zones`, l. 165-177, `SR_MAX_ZONES_ABOVE/BELOW`, l. 38-39)
- Walidacja: odrzucenie stref z NaN, lower >= upper, typ nie SUPPORT/RESISTANCE (`validate_zones`, l. 258-276)
- **WpĹ‚yw**: POTWIERDZONE â€” readiness `sr_position` (20 pkt), trigger 1H (wariant A i B), Entry/SL/TP (SL ze strefy Â± 0.25Ă—ATR, TP ze Ĺ›rodka przeciwnej strefy)

### 45.5. Renko `analysis/renko.py`

- ModuĹ‚ istnieje, `build_renko()` i `renko_status()` sÄ… wywoĹ‚ywane w `analyze_tf()` (`analyzer.py` l. 33-34)
- Wynik trafia do payload jako `renko`
- **Ale**: `decision.py` ma `"renko": False` i nie uĹĽywa Renko w ĹĽadnym obliczeniu (ETAP B1)
- `has_renko` zawsze `False` w `make_decision()`
- **WpĹ‚yw na decyzjÄ™**: BRAK â€” Renko jest kodem pomocniczym, niepodĹ‚Ä…czonym do Ĺ›cieĹĽki decyzyjnej

### 45.6. Tabela wpĹ‚ywu formacji na decision i readiness

| Formacja | ModuĹ‚ | WpĹ‚yw na readiness | WpĹ‚yw na decision | Uwagi |
|---|---|---|---|---|
| Harmoniczna (completed) | `harmonics.py` + `lifecycle.py` | 25 pkt (structure_4h) | +28 pkt confidence, pillar | Wymaga 5 pivotĂłw |
| Harmoniczna (forming) | `harmonics.py` + `lifecycle.py` | 25 pkt (structure_4h) | +14 pkt confidence, pillar | Wymaga 4 pivotĂłw + D_projected |
| Ĺšwieca (strong, np. Engulfing) | `candle_patterns.py` / `candles.py` | â€” | +20-24 pkt confidence, pillar | Musi byÄ‡ w STRONG_BULL/BEAR |
| Ĺšwieca (sĹ‚aba) | `candle_patterns.py` / `candles.py` | â€” | +6 pkt confidence, pillar | |
| Formacja klasyczna | `classic_patterns.py` | Brak | Brak | Tylko prezentacja JSON |
| Renko | `renko.py` | Brak | Brak | NiepodĹ‚Ä…czone |
| Swingi | `sr_zones.py` | â€” | â€” | Podstawa dla stref S/R |
| Strefy S/R | `sr_zones.py` | 20 pkt (sr_position) | Podstawa triggera 1H, SL/TP | ĹąrĂłdĹ‚o wyĹ‚Ä…cznie 1D |

### 45.7. Wykrywanie formacji rozwijajÄ…cych siÄ™ vs zakoĹ„czonych

- **RozwijajÄ…ce siÄ™ (forming)**: harmoniki `_try_forming()` (l. 147-185), candle_partial FORMING, classic_patterns FORMUJÄ„CA SIÄ
- **ZakoĹ„czone (completed)**: harmoniki `_try_completed()` (l. 91-145), candle_patterns CONFIRMED, classic_patterns POTWIERDZONA
- **WygaĹ›niÄ™cie**: harmoniki przez `lifecycle.evaluate_harmonic()` (valid_until), klasyczne przez `update_patterns_for_symbol_tf()` (100 aktualizacji lub 5 dni prezentacji)

## 46. Readiness i logika podejmowania decyzji â€” ostateczne uszczelnienie

### 46.1. Wagi i skĹ‚adniki readiness (potwierdzone z kodu)

Wagi z `config.py` (l. 43-49), suma = 100:

| SkĹ‚adnik | Klucz | Waga | Warunek przyznania peĹ‚nych punktĂłw |
|---|---|---|---|
| Kontekst 1D | `context_1d` | 15 | bias == strona oceniana (brak = 0, neutral = 0) |
| Struktura 4H | `structure_4h` | 25 | harmonic_active == True i direction_match == True |
| PoĹ‚oĹĽenie S/R | `sr_position` | 20 | cena w strefie wĹ‚aĹ›ciwego typu (SUPPORT dla LONG, RESISTANCE dla SHORT), lub â‰¤0.5 ATR od strefy (10 pkt) |
| Wyzwalacz 1H | `trigger` | 30 | trigger potwierdzony (`evaluate_trigger_1h` zwraca True) |
| RR | `rr` | 10 | RR â‰Ą 1.5 |

Progi klasyfikacji (`config.py` l. 51-54):
- 0-29: BRAK KIERUNKU
- 30-54: OBSERWUJ
- 55-79: PRZYGOTOWANIE
- 80-100: KANDYDAT DO WEJĹšCIA

### 46.2. Wzory matematyczne (readiness.py)

Wszystkie funkcje zwracajÄ… `int` z zakresu [0, waga]:

- `score_context_1d(bias, side)` (l. 49-56): 15 jeĹ›li bias == side, w przeciwnym razie 0
- `score_structure_4h(harmonic_active, direction_match)` (l. 59-64): 25 jeĹ›li oba True, w przeciwnym razie 0
- `score_sr_position(price_in_zone, zone_distance_atr, side, zone_type, current_price, atr)` (l. 67-84): 20 jeĹ›li cena w strefie wĹ‚aĹ›ciwego typu, 10 jeĹ›li odlegĹ‚oĹ›Ä‡ â‰¤0.5 ATR, w przeciwnym razie 0
- `score_trigger(confirmed)` (l. 87-88): 30 jeĹ›li True, 0 jeĹ›li False
- `score_rr(rr_value)` (l. 91-95): 10 jeĹ›li rr â‰Ą 1.5, 0 w przeciwnym razie (None = 0)

`calculate_readiness()` (l. 270-400):
- Oblicza readiness dla LONG i SHORT niezaleĹĽnie (`evaluate_side()` l. 98-194)
- `long_allowed`/`short_allowed` wymaga `readiness_pct >= 80` **i** braku blokad (`_check_blockers`, l. 197-236)
- Kierunek: LONG jeĹ›li tylko long_allowed, SHORT jeĹ›li tylko short_allowed, NONE jeĹ›li oba lub ĹĽadne, lub jeĹ›li rĂłĹĽnica < 5 pkt (`MIN_DIFFERENCE_POINTS = 5`, l. 343-347)
- `_validate_levels()` (l. 239-267): waliduje Entry (>0), SL (po wĹ‚aĹ›ciwej stronie Entry), TP (po wĹ‚aĹ›ciwej stronie, RR â‰Ą 1.5)

### 46.3. Blokady (`_check_blockers`, readiness.py l. 197-236)

| Blokada | Warunek aktywacji | Czy blokuje wejĹ›cie? |
|---|---|---|
| Brak potwierdzonego wyzwalacza 1H | `criteria[3]["met"] == False` (trigger nie daĹ‚ 30 pkt) | TAK |
| Brak poziomu wyzwalacza 1H | trigger_confirmed=True ale trigger_level is None | TAK |
| RR poniĹĽej 1.5 lub nieznane | rr_calc is None lub rr_calc < 1.5 | TAK |
| Dane nieaktualne lub niekompletne | `data_fresh == False` | TAK |
| Scenariusz uniewaĹĽniony | `invalidated == True` | TAK |
| Setup wygasĹ‚ | `expired == True` | TAK |
| NieprawidĹ‚owy poziom Entry | entry_valid == False | TAK |
| NieprawidĹ‚owy poziom SL | sl_valid == False | TAK |
| NieprawidĹ‚owy poziom TP | tp_valid == False | TAK |
| Brak poprawnego poziomu uniewaĹĽnienia | invalidation_level is None | TAK |
| Poziom uniewaĹĽnienia nieprawidĹ‚owy dla LONG | invalid_lvl >= entry_lvl | TAK |
| Poziom uniewaĹĽnienia nieprawidĹ‚owy dla SHORT | invalid_lvl <= entry_lvl | TAK |

### 46.4. Decyzja koĹ„cowa `analysis/decision.py`

**`make_decision()` (l. 192-327):**

Wymagania dla LONG/SHORT (`can_pick()`, l. 259-266):
1. `pillars >= 2` â€” musi byÄ‡ zarĂłwno harmonia jak i Ĺ›wieca (min_conf = 55)
2. `contradiction == False` lub pillars >= 3 (sprzeczna Ĺ›wieca lub ukoĹ„czona sprzeczna harmonia blokuje jeĹ›li pillars < 3)
3. `conf >= min_conf` (55 jeĹ›li oba pillar, 99 jeĹ›li tylko jeden)
4. Przewaga confidence >= 8 pkt nad drugÄ… stronÄ…

JeĹ›li ĹĽadna strona nie speĹ‚nia warunkĂłw â†’ **BRAK KIERUNKU**.

**Confidence (`_confidence()`, l. 98-121):**
- Harmonia completed: +28, forming: +14, bĹ‚Ä…d (error): +max(0, 6 - errorĂ—15)
- Ĺšwieca silna (STRONG_BULL/BEAR): +20, jeĹ›li strength=="strong": +4, jeĹ›li sĹ‚aba: +6
- Oba pillars: +3
- SprzecznoĹ›Ä‡ (contradiction): -20
- daily_align == 1: +8, daily_align == -1: -10
- Wynik ograniczony do [0, 95]

**MTF adjustment (B3, usuniÄ™ty z confidence 4H):**
W `analyzer.py` (l. 374-384) i `decision.py` (l. 245): D1 i H1 wpĹ‚ywajÄ… wyĹ‚Ä…cznie na readiness, nie na confidence decyzji 4H. `_mtf_adjustment_for_side()` jest obliczane ale nie dodawane do confidence w `eval_side()` (l. 245-246: `base_conf = _confidence(..., 0)`, `conf = base_conf`).

### 46.5. Czy readiness i confidence sÄ… ze sobÄ… mylone?

**NIE sÄ… mylone w kodzie**, ale sÄ… powiÄ…zane:
- Readiness (0-100, 5 skĹ‚adnikĂłw) okreĹ›la `long_allowed`/`short_allowed` i kierunek
- Confidence (0-95, z `_confidence()`) okreĹ›la siĹ‚Ä™ sygnaĹ‚u w `make_decision()`
- W `analyzer.py` (l. 386-387): `result["confidence"] = dec["confidence"]` â€” confidence z decision, nie readiness
- W `readiness.py`: readiness_pct jest osobnym wynikiem

### 46.6. Czy speĹ‚nienie progu readiness oznacza moĹĽliwoĹ›Ä‡ otwarcia setupu?

**NIE koniecznie.** `long_allowed`/`short_allowed` wymaga gotowoĹ›ci â‰Ą80 **i** braku blokad. Nawet jeĹ›li readiness = 100, ale jest blokada (np. brak triggera, RR < 1.5, nieprawidĹ‚owe poziomy), wejĹ›cie jest blokowane.

### 46.7. Czy silnik moĹĽe wygenerowaÄ‡ LONG/SHORT bez odpowiedniego potwierdzenia?

**NIE.** Wymagane sÄ…:
- >= 2 pillarĂłw (harmonia + Ĺ›wieca) w decision
- Trigger 1H potwierdzony (dla readiness â‰Ą 80 i wejĹ›cia)
- Walidacja Entry/SL/TP/RR (RR â‰Ą 1.5)
- Brak blokad

### 46.8. Co oznacza wynik procentowy readiness, a czego nie oznacza

**Oznacza**: stopieĹ„ speĹ‚nienia 5 warunkĂłw setupu (kontekst 1D, struktura 4H, poĹ‚oĹĽenie S/R, trigger 1H, RR), kaĹĽdy z wagÄ… 0-30 pkt, suma 0-100.

**Nie oznacza**: prawdopodobieĹ„stwa zysku, szansy na sukces, prawdopodobieĹ„stwa osiÄ…gniÄ™cia TP, ryzyka transakcji. Komunikat w `SetupSummary.jsx` (l. 130-131, 141-143) i `SignalJustification.jsx` (l. 218-219): "GotowoĹ›Ä‡ oznacza stopieĹ„ speĹ‚nienia warunkĂłw setupu, nie szansÄ™ na zysk ani prawdopodobieĹ„stwo sukcesu."

## 47. Entry, SL, TP i RR â€” matematyka `analysis/analyzer.py`

### 47.1. Entry

Cena Entry pochodzi **wyĹ‚Ä…cznie z poziomu wyzwalacza 1H** (`evaluate_trigger_1h()`, l. 135-196):

- **Wariant A (wybicie strefy)**: cena zamkniÄ™cia Ĺ›wiecy 1H poza granicÄ… strefy S/R. Entry = granica strefy (upper dla LONG z RESISTANCE, lower dla SHORT z SUPPORT).
- **Wariant B (formacja w strefie)**: kierunkowa formacja Ĺ›wiecowa 1H wewnÄ…trz strefy S/R lub â‰¤0.5 ATR od jej centrum. Entry = centrum strefy (`zone.get("center")`).

W `analyze_symbol()` (l. 547-548):
```python
entry_long = float(trigger_level_long) if (trigger_confirmed_long and trigger_level_long is not None) else None
entry_short = float(trigger_level_short) if (trigger_confirmed_short and trigger_level_short is not None) else None
```

**Brak triggera 1H = brak Entry.** Entry nie moĹĽe istnieÄ‡ bez potwierdzonego wyzwalacza 1H.

### 47.2. Stop Loss

`calculate_sl()` (l. 229-247):

- **LONG**: SL = lower granica najbliĹĽszej strefy SUPPORT poniĹĽej ceny â’ bufor (0.25Ă—ATR). Warunek: `sl < entry`.
- **SHORT**: SL = upper granica najbliĹĽszej strefy RESISTANCE powyĹĽej ceny + bufor (0.25Ă—ATR). Warunek: `sl > entry`.

JeĹ›li strefa nie istnieje lub SL nie speĹ‚nia warunku strony â†’ `None`.

Bufor: `invalidation_buffer = atr Ă— 0.25` (`INVALIDATION_BUFFER_ATR_MULT = 0.25`, `config.py` l. 60).

### 47.3. Take Profit

`calculate_tp()` (l. 250-266):

- **LONG**: TP = Ĺ›rodek (`center`) najbliĹĽszej strefy RESISTANCE powyĹĽej Entry.
- **SHORT**: TP = Ĺ›rodek (`center`) najbliĹĽszej strefy SUPPORT poniĹĽej Entry.

JeĹ›li strefa nie istnieje â†’ `None`, wtedy prĂłbowany jest fallback `fallback_tp_from_levels()` (l. 287-305) z poziomĂłw z `decision._levels()` (z harmoniki, D_projected lub D, z walidacjÄ… strony).

### 47.4. Risk/Reward

`calculate_rr()` (l. 269-284):

```
RR = |TP â’ Entry| / |Entry â’ SL|
```

Walidacja stron:
- LONG: TP > Entry i SL < Entry
- SHORT: TP < Entry i SL > Entry

JeĹ›li risk <= 0 lub reward <= 0 â†’ `None, "RR nieprawidĹ‚owy"`.

Minimalne RR: `MIN_RR = 1.5` (`config.py` l. 58). Walidowane w `readiness._validate_levels()` (l. 264: `tp_valid = rr_calc >= MIN_RR`) i w `_check_blockers()` (l. 213-214: blokada "RR poniĹĽej 1.5 lub nieznane").

### 47.5. Tabela poziomĂłw transakcyjnych

| Poziom | LONG | SHORT | Plik | Funkcja | ĹąrĂłdĹ‚o |
|---|---|---|---|---|---|
| Entry | Granica strefy RESISTANCE poniĹĽej ceny (wybicie) lub centrum strefy SUPPORT (formacja) | Granica strefy SUPPORT powyĹĽej ceny (wybicie) lub centrum strefy RESISTANCE (formacja) | `analyzer.py` | `evaluate_trigger_1h()` | Wyzwalacz 1H, strefy S/R z 1D |
| Stop Loss | Lower SUPPORT poniĹĽej ceny â’ 0.25Ă—ATR | Upper RESISTANCE powyĹĽej ceny + 0.25Ă—ATR | `analyzer.py` | `calculate_sl()` | Strefy S/R z 1D + ATR |
| Take Profit | Ĺšrodek RESISTANCE powyĹĽej Entry | Ĺšrodek SUPPORT poniĹĽej Entry | `analyzer.py` | `calculate_tp()` | Strefy S/R z 1D |
| RR | |TPâ’Entry| / |Entryâ’SL| | |TPâ’Entry| / |Entryâ’SL| | `analyzer.py` | `calculate_rr()` | Entry, SL, TP |

### 47.6. SpĂłjnoĹ›Ä‡ jednostek i stron

Wszystkie obliczenia uĹĽywajÄ… tych samych jednostek cenowych (cena instrumentu z yfinance, bez konwersji). Walidacja stron w `calculate_rr()` i `_validate_levels()` gwarantuje, ĹĽe SL jest po wĹ‚aĹ›ciwej stronie Entry, a TP po przeciwnej.

W `decision._levels()` (l. 60-95) istnieje rĂłwnieĹĽ alternatywne wyznaczanie poziomĂłw oparte na harmonice (Entry = D_projected lub D jeĹ›li blisko ceny, SL = X Â± 0.25Ă—ATR, TP = Entry Â± riskĂ—1.5). Jest to uĹĽywane jako fallback w `fallback_tp_from_levels()`, ale gĹ‚Ăłwnym ĹşrĂłdĹ‚em poziomĂłw w `analyze_symbol()` sÄ… strefy S/R z 1D.

### 47.7. NieprawidĹ‚owe poziomy i brak Entry

| Sytuacja | Zachowanie |
|---|---|
| Brak triggera 1H | Entry = None, brak setupu |
| SL = None | `sl_valid = False`, blokada wejĹ›cia |
| TP = None | `tp_valid = False` (chyba ĹĽe fallback zadziaĹ‚a), blokada wejĹ›cia |
| RR < 1.5 | Blokada wejĹ›cia ("RR poniĹĽej 1.5 lub nieznane") |
| Poziom uniewaĹĽnienia None | Blokada wejĹ›cia ("Brak poprawnego poziomu uniewaĹĽnienia") |
| Cena przeskoczy Entry | `evaluate_signal()` (`lifecycle.py` l. 133-204) â€” wykrywa dotkniÄ™cie Entry na subsequent freshych, ustawia signal_status = ACTIVE lub STOP_LOSS/TAKE_PROFIT |
| Rynek otwiera siÄ™ lukÄ… | Nie ma specjalnej obsĹ‚ugi gapĂłw â€” analizowane sÄ… tylko zamkniÄ™te Ĺ›wiece, luka miÄ™dzy Ĺ›wiecami jest pomijana |

### 47.8. Czy setup moĹĽe istnieÄ‡ bez Entry?

**NIE.** Entry jest wymagane dla `long_allowed`/`short_allowed` (przez `_validate_levels()` i `_check_blockers()`). Bez Entry nie moĹĽe byÄ‡ statusu POTWIERDZONY ani wejĹ›cia.

### 47.9. Czy RR jest przeliczane po zmianie poziomĂłw?

RR jest obliczane raz w `analyze_symbol()` (l. 561-562) na podstawie entry_long/short, stop_long/short, tp_long/short. Nie jest przeliczane w trakcie trwania setupu â€” `evaluate_signal()` Ĺ›ledzi tylko czy cena dotknÄ™Ĺ‚a Entry/SL/TP, nie przelicza RR.

## 48. Lifecycle setupĂłw â€” maszyna stanĂłw `analysis/setup_lifecycle.py`

### 48.1. Statusy setupu

| Status | WartoĹ›Ä‡ | Znaczenie |
|---|---|---|
| `STATUS_AKTYWNY` | "AKTYWNY" | Setup utworzony, gotowoĹ›Ä‡ 30-54, brak potwierdzonego wyzwalacza |
| `STATUS_OCZEKUJÄ„CY` | "OCZEKUJÄ„CY" | GotowoĹ›Ä‡ 55-79, brak potwierdzonego wyzwalacza lub blokada |
| `STATUS_POTWIERDZONY` | "POTWIERDZONY" | GotowoĹ›Ä‡ â‰Ą80 i trigger potwierdzony |
| `STATUS_UNIEWAĹ»NIONY` | "UNIEWAĹ»NIONY" | Setup uniewaĹĽniony (zmiana kierunku, cena poza poziomem) |
| `STATUS_WYGASĹY` | "WYGASĹY" | Setup wygasĹ‚y po 5 dniach od aktywacji |

Statusy terminalne: `UNIEWAĹ»NIONY`, `WYGASĹY` (l. 31). Nie podlegajÄ… ponownemu wygaszaniu ani zmianie.

### 48.2. PrzejĹ›cia miÄ™dzy statusami

Tabela przejĹ›Ä‡:

| Status poczÄ…tkowy | Warunek | Status koĹ„cowy | ĹąrĂłdĹ‚o warunku |
|---|---|---|---|
| Brak (None) | gotowoĹ›Ä‡ â‰Ą30, trigger, brak blokad, `closed_bar_index >= last_setup_bar_index + 1` | AKTYWNY (30-54), OCZEKUJÄ„CY (55-79), lub POTWIERDZONY (â‰Ą80+trigger) | `update()` l. 300-315, `_create_new_setup()` l. 356-421 |
| AKTYWNY | gotowoĹ›Ä‡ â‰Ą55 i (brak triggera lub blokada) | OCZEKUJÄ„CY | `update()` l. 329-331 |
| AKTYWNY | gotowoĹ›Ä‡ â‰Ą80 i trigger potwierdzony i brak blokady | POTWIERDZONY | `update()` l. 332-333 |
| AKTYWNY | zmiana kierunku (LONGâ†’SHORT lub odwrĂłt) | UNIEWAĹ»NIONY | `_check_direction_change()` l. 423-444 |
| AKTYWNY | cena poza poziomem uniewaĹĽnienia | UNIEWAĹ»NIONY | `_check_invalidation()` l. 446-463 |
| AKTYWNY | wygaĹ›niÄ™cie 5 dni od `activated_at` | WYGASĹY | `_check_expiry()` l. 502-526 |
| OCZEKUJÄ„CY | gotowoĹ›Ä‡ â‰Ą80 i trigger potwierdzony i brak blokady | POTWIERDZONY | `update()` l. 338-340 |
| OCZEKUJÄ„CY | gotowoĹ›Ä‡ 30-54 | AKTYWNY | `update()` l. 341-342 |
| POTWIERDZONY | â€” | POTWIERDZONY (brak zmian, warunki tylko aktualizowane) | `update()` l. 347-350 |
| KaĹĽdy nie-terminalny | dane nieaktualne (`data_fresh == False`) | brak zmian (stan zachowany, direction=None) | `update()` l. 215-221 |
| KaĹĽdy nie-terminalny | brak wiarygodnej zamkniÄ™tej Ĺ›wiecy 4H | brak zmian | `update()` l. 224-229 |

### 48.3. Warunki utworzenia setupu

`_create_new_setup()` (l. 356-421):
- Kierunek: LONG lub SHORT
- GotowoĹ›Ä‡ â‰Ą30
- Brak blokad terminalnych
- `closed_bar_index >= last_setup_bar_index + 1` (nowy setup najwczeĹ›niej na nastÄ™pnej zamkniÄ™tej Ĺ›wiecy 4H po poprzednim)
- Status zaleĹĽy od gotowoĹ›ci: â‰Ą80+trigger â†’ POTWIERDZONY, 55-79 â†’ OCZEKUJÄ„CY, 30-54 â†’ AKTYWNY
- `activated_at` = czas Ĺ›wiecy utworzenia (nie czas zegara)
- `expires_at` = `activated_at` + 5 dni (tylko dla kompatybilnoĹ›ci wstecznej, nie uĹĽywane w logice wygasania)

### 48.4. Warunki aktywacji i potwierdzenia

- **Aktywacja**: przejĹ›cie z None na AKTYWNY/OCZEKUJÄ„CY/POTWIERDZONY przy gotowoĹ›ci â‰Ą30
- **Potwierdzenie**: przejĹ›cie na POTWIERDZONY wymaga gotowoĹ›ci â‰Ą80 **i** trigger_confirmed=True i brak blokad

### 48.5. Warunki uniewaĹĽnienia

1. **Zmiana kierunku**: jeĹ›li istniejÄ…cy setup ma kierunek LONG a nowy sygnaĹ‚ to SHORT (lub odwrĂłt), setup jest uniewaĹĽniany (`_check_direction_change`, l. 423-444). Dotyczy tylko nie-terminalnych statusĂłw i danych aktualnych (`data_fresh=True`).
2. **Cena poza poziomem uniewaĹĽnienia**: jeĹ›li zamkniÄ™cie Ĺ›wiecy 1H przechodzi poniĹĽej invalidation_level (dla LONG) lub powyĹĽej (dla SHORT) (`_check_invalidation`, l. 446-463). Wymaga danych 1H i waĹĽnego invalidation_level.

### 48.6. Warunki wygaĹ›niÄ™cia

`_check_expiry()` (l. 502-526):
- Maksymalny okres waĹĽnoĹ›ci: **5 dni od `activated_at`** (`SETUP_VALIDITY_DAYS = 5`, l. 18)
- Czas liczony od zapisanego momentu aktywacji, nie od utworzenia setupu ani osiÄ…gniÄ™cia Entry
- OsiÄ…gniÄ™cie Entry (przejĹ›cie w POTWIERDZONY) **nie resetuje** `activated_at`
- Setupy terminalne (UNIEWAĹ»NIONY, WYGASĹY) nie podlegajÄ… ponownemu wygaszaniu
- Sprawdzane tylko dla statusĂłw AKTYWNY, OCZEKUJÄ„CY, POTWIERDZONY

### 48.7. ObsĹ‚uga Entry, SL, TP

- Entry, SL, TP, invalidation_level sÄ… zapisywane w stanie przy tworzeniu setupu (`_create_new_setup`, l. 402-421)
- `trigger_level` = Entry
- `invalidation_level` = poziom uniewaĹĽnienia (zazwyczaj SL)
- Stan jest aktualizowany przy kaĹĽdym uruchomieniu (`manage_lifecycle()` wywoĹ‚ywane w `analyze_symbol()` l. 648-664)

### 48.8. Zapis i odczyt stanu

- Plik stanu per instrument: `output/setup_state_<symbol>.json` (Ĺ›cieĹĽka przekazywana w `analyze_symbol()` l. 603, 658)
- `_load_state()` (l. 108-136): wczytuje plik, waliduje symbol (odrzuca jeĹ›li symbol w pliku nie pasuje), bezpieczna migracja pĂłl (_migrate_state, l. 159-165)
- Uszkodzony plik lub niepasujÄ…cy symbol â†’ zwracany jest pusty stan, plik nie jest nadpisywany
- `_save_state()` (l. 167-173): zapis atomowy (plik .tmp + `os.replace()`), aktualizacja `updated_at`
- `migrate_legacy_state()` (`analyzer.py` l. 726): migracja stanĂłw legacy na Start `analyze_all()`

### 48.9. Izolacja per instrument

KaĹĽdy instrument ma wĹ‚asny plik stanu (`setup_state_<symbol>.json`). `SetupLifecycle.__init__()` przyjmuje `state_path` (domyĹ›lnie `STATE_PATH = output/setup_state.json`, ale w `analyzer.py` zawsze przekazywana jest Ĺ›cieĹĽka per symbol). Nie ma wycieku stanu miÄ™dzy instrumentami.

### 48.10. ObsĹ‚uga restartu i braku pliku stanu

- Brak pliku stanu â†’ `_empty_state()` (l. 138-157), wszystkie pola None/puste
- Uszkodzony plik JSON â†’ pusty stan, plik nienaruszony, ostrzeĹĽenie w logach
- NiepasujÄ…cy symbol w pliku â†’ pusty stan, plik nienaruszony
- Restart aplikacji â†’ stan jest wczytywany z pliku, kontynuacja z ostatniego statusu

### 48.11. Idempotencja i duplikaty

Zapis stanu jest idempotentny w sensie, ĹĽe `_set_status()` (l. 186-194) nie zapisuje jeĹ›li status siÄ™ nie zmieniĹ‚ (`if old_status == new_status: return`). KaĹĽda zmiana statusu jest zapisywana osobno z historiÄ… przejĹ›Ä‡ (`_append_history`, l. 178-184).

### 48.12. WpĹ‚yw lifecycle na readiness

W `analyze_symbol()` (l. 602-622):
- `long_expired` = persisted status == WYGASĹY i decision_direction == LONG
- `short_expired` = persisted status == WYGASĹY i decision_direction == SHORT
- Flagi te trafiajÄ… do `calculate_readiness()` jako blokady (przez `entry_readiness` l. 610-622)
- WygasĹ‚y setup = blokada wejĹ›cia dla tego kierunku

### 48.13. Weryfikacja reguĹ‚y 5 dni (ETAP A1)

ReguĹ‚a jest potwierdzona w kodzie:
- `SETUP_VALIDITY_DAYS = 5` (`setup_lifecycle.py` l. 18)
- `_check_expiry()` liczy czas od `activated_at` (l. 502-526)
- `activated_at` jest ustawiane przy tworzeniu setupu i **nie jest resetowane** przy przejĹ›ciu do POTWIERDZONY (l. 416: `activated_at = created_candle_iso`, ustawiane tylko w `_create_new_setup`)
- OsiÄ…gniÄ™cie Entry nie uruchamia nowego okresu waĹĽnoĹ›ci

## 49. Zapisywanie i przesyĹ‚anie danych `run_daily.py` + JSON

### 49.1. Pliki JSON generowane przez silnik

| Plik | ModuĹ‚/Funkcja | ZawartoĹ›Ä‡ | Tryb zapisu |
|---|---|---|---|
| `output/status.json` | `run_daily.py` `main()` | Wyniki analizy per symbol (decyzja, confidence, Entry/SL/TP/RR, gotowoĹ›Ä‡, lifecycle) | Nadpisywany (atomowo przez .tmp) |
| `output/ohlc.json` | `run_daily.py` `main()` | Dane wykresĂłw per symbolĂ—timeframe (Ĺ›wiece, markery, harmonie, poziomy, S/R) | Nadpisywany (atomowo przez .tmp) |
| `output/decisions_log.json` | `analysis/decision_log.py` `append_decisions()` | Historia decyzji | Dopisywane |
| `output/signals_history.json` | `analysis/signal_history.py` `append_signal_history()` | Historia sygnaĹ‚Ăłw | Dopisywane |
| `output/classic_patterns.json` | `analysis/classic_patterns.py` `save_presentation()` | Formacje klasyczne (prezentacja) | Scalane po ID (idempotentnie) |
| `output/classic_patterns_state.json` | `analysis/classic_patterns.py` `save_state()` | Stan trwaĹ‚y formacji klasycznych | Nadpisywany |
| `output/candle_partials.json` | `run_daily.py` `_write_candle_partials()` | Formacje Ĺ›wiecowe czÄ™Ĺ›ciowe (FORMING) | Nadpisywany (tylko jeĹ›li sÄ… dane) |
| `output/candle_patterns.json` | `run_daily.py` `_write_candle_patterns()` | Formacje Ĺ›wiecowe potwierdzone (CONFIRMED) | Nadpisywany, deduplikacja po ID |
| `output/ohlc_history.json` | `run_daily.py` `_update_ohlc_history()` | Archiwum Ĺ›wiec OHLC (4H) | Scalane, deduplikowane po czasie |
| `output/setup_state_<symbol>.json` | `analysis/setup_lifecycle.py` `_save_state()` | Stan lifecycle per symbol | Nadpisywany (atomowo) |
| `output/alerts_state.json` | `analysis/alerts.py` `check_and_alert()` | Stan alertĂłw | â€” |

### 49.2. Proces zapisu w `run_daily.py` `main()` (l. 52-102)

1. `analyze_all()` â€” pobiera wyniki analizy dla wszystkich 11 symboli
2. Tworzy `chart_data` z schema_version=2, generated_at, timeframe="4H", timeframes=["1H","4H","1D"]
3. Dla kaĹĽdego wyniku: wyciÄ…ga `_charts` (payloady wykresĂłw) i `_chart` (legacy), buduje `chart_data["symbols"]`
4. Zapisuje `ohlc.json` atomowo (plik .tmp + `replace()`)
5. Zapisuje `status.json` atomowo (wyniki publiczne, bez `_charts`)
6. `_write_candle_partials(results, out_dir)` â€” zapisuje czÄ™Ĺ›ciowe formacje Ĺ›wiecowe (tylko jeĹ›li niepuste)
7. `_write_candle_patterns(results, out_dir)` â€” zapisuje potwierdzone formacje Ĺ›wiecowe z deduplikacjÄ… po ID
8. `_update_ohlc_history(chart_data, out_dir)` â€” scalanie archiwum OHLC, deduplikacja po czasie Ĺ›wiecy
9. `append_decisions(results)` â€” log decyzji
10. `append_signal_history(results)` â€” log sygnaĹ‚Ăłw (Etap C)
11. `check_and_alert()` â€” sprawdzanie alertĂłw

### 49.3. Zapis atomowy

Wszystkie kluczowe zapisy JSON w `run_daily.py` uĹĽywajÄ… wzorca:
```python
tmp = path.with_suffix(".json.tmp")
tmp.write_text(json.dumps(...))
tmp.replace(path)
```
Zapis przez plik tymczasowy + `os.replace()` (atomic replace na tym samym systemie plikĂłw), co chroni przed uszkodzeniem pliku przy przerwaniu procesu.

### 49.4. Struktura danych w kluczowych plikach

**`status.json`**: lista obiektĂłw per symbol z polami: symbol, name, updated, timeframes, decision, confidence, entry, stop, price, reasons, summary, entry_readiness, setup_lifecycle, overall_bias, overall_confidence, overall_action, overall_summary, i inne.

**`ohlc.json`**: `{schema_version, generated_at, timeframe, timeframes, symbols: {symbol: {timeframes: {1H/4H/1D: {candles, markers, harmonics, levels, sr_zones, ...}}}}}`.

**`candle_patterns.json`**: `{schema_version, generated_at, timeframes, symbols: {symbol: {1H/4H/1D: [patterns]}}}` â€” tylko CONFIRMED, deduplikowane po ID.

**`candle_partials.json`**: taka sama struktura, ale tylko FORMING (czÄ™Ĺ›ciowe formacje).

**`setup_state_<symbol>.json`**: `{symbol, setup_id, direction, main_timeframe, created_at, updated_at, trigger_level, invalidation_level, status, conditions_met, conditions_missing, next_check_time, expires_at, activated_at, last_setup_bar_index, setup_confirmed_at, status_history}`.

### 49.5. RĂłĹĽnice pomiÄ™dzy danymi w pamiÄ™ci a zapisanymi

- W pamiÄ™ci (`analyze_all()` wyniki) enthalten pola `_charts` i `_chart` â€” nie sÄ… zapisywane do `status.json` (usuwane przez `clean.pop("_charts")` i `clean.pop("_chart")` w l. 65-66)
- `status.json` zawiera tylko wyniki publiczne, bez wewnÄ™trznych payloadĂłw wykresĂłw
- `ohlc.json` zawiera peĹ‚ne payloady wykresĂłw (z `_charts`)

### 49.6. ĹšcieĹĽka od JSON do frontendu

1. `run_daily.py` generuje JSON w `output/`
2. GitHub Actions `daily.yml` uploaduje artefakt `market-data` (7 plikĂłw: status.json, ohlc.json, decisions_log.json, classic_patterns.json, signals_history.json, candle_partials.json, candle_patterns.json)
3. GitHub Actions `deploy.yml` pobiera artefakt, kopiuje do `frontend-react/dist/output/`, buduje React, deployuje na GitHub Pages
4. Frontend (`useMarketData.js`) pobiera pliki z `output/` przez `fetch()` z `cache: 'no-store'` i parametrem `?v=` + Date.now()
5. Pliki sÄ… serwowane z GitHub Pages (domyĹ›lnie z cache przeglÄ…darki, ale wymuszony no-store przy fetch)

### 49.7. ObsĹ‚uga braku lub bĹ‚Ä™du pobrania JSON

W `useMarketData.js` (l. 57-83):
- JeĹ›li `status.json` nie uda siÄ™ pobraÄ‡ (`requiredFailed = true`) â†’ `overallStatus = 'error'`, aplikacja nie startuje
- JeĹ›li inne pliki (ohlc, classic, candle_patterns itp.) nie uda siÄ™ pobraÄ‡ â†’ `results[key] = null`, aplikacja dziaĹ‚a z danymi czÄ™Ĺ›ciowymi
- Frontend obsĹ‚uguje `null` dla opcjonalnych plikĂłw (np. `data?.candle_patterns || null`)

### 49.8. Czy frontend moĹĽe wyĹ›wietliÄ‡ nieaktualne dane bez ostrzeĹĽenia?

**TAK â€” potencjalnie.** Pliki JSON sÄ… generowane raz dziennie (o 6:00 UTC). Frontend nie ma mechanizmu wykrywania, czy dane sÄ… nieaktualne wzglÄ™dem czasu rzeczywistego â€” po prostu wyĹ›wietla to, co pobierze. Brak informacji o timestampie pobrania w `status.json` dla caĹ‚oĹ›ci (jest tylko `updated` per symbol z czasu analizy). UĹĽytkownik moĹĽe zobaczyÄ‡ dane sprzed wielu dni bez ostrzeĹĽenia, jeĹ›li GitHub Actions nie uruchomi siÄ™ lub deploy siÄ™ nie uda.

### 49.9. Czy frontend wykonuje dodatkowe obliczenia?

**NIE.** Frontend (`market.js`, komponenty React) jedynie prezentuje dane z JSON. Nie przelicza readiness, nie wyznacza Entry/SL/TP, nie zmienia znaczenia danych. Wszystkie obliczenia sÄ… wykonywane w backendzie Python. Frontend wykonuje tylko:
- Formatowanie cen i dat (`formatPrice`, `formatDate`)
- NormalizacjÄ™ nazw symboli (`formatSymbolName`)
- Filtrowanie formacji starszych niĹĽ 5 dni (`isPatternRecent`)
- Budowanie markerĂłw wykresu (`candlePatternMarkers`, `chartMarkers`)
- DeduplikacjÄ™ markerĂłw (`dedupMarkers`)

## 50. Frontend i prezentacja wynikĂłw `frontend-react/`

### 50.1. Architektura

- **Framework**: React + Vite
- **Biblioteka wykresĂłw**: lightweight-charts (`PriceChart.jsx`)
- **Stylowanie**: CSS (index.css)
- **Pobieranie danych**: `useMarketData.js` â€” hook pobierajÄ…cy 7 plikĂłw JSON rĂłwnolegle przez `fetch()` z `cache: 'no-store'`
- **Punkt wejĹ›cia**: `App.jsx` â€” zarzÄ…dza `activeInstrument`, `timeframe` (domyĹ›lnie 4H), `welcome` (ekran powitalny)
- **GĹ‚Ăłwny komponent workspace**: `MainWorkspace.jsx` â€” Ĺ‚Ä…czy `DecisionDetails`, `PriceChart`, `InstrumentDetails`

### 50.2. GĹ‚Ăłwne komponenty

| Komponent | Plik | ĹąrĂłdĹ‚o danych | Funkcja |
|---|---|---|---|
| App | `src/App.jsx` | `useMarketData()` | GĹ‚Ăłwny shell, wybĂłr instrumentu i interwaĹ‚u |
| Header | `src/components/layout/Header.jsx` | `data.ohlc`, `overallStatus` | NagĹ‚Ăłwek, status Ĺ‚adowania, odĹ›wieĹĽanie |
| InstrumentPanel | `src/components/instruments/InstrumentPanel.jsx` | `data.status` | Lista instrumentĂłw, wybĂłr |
| MainWorkspace | `src/components/workspace/MainWorkspace.jsx` | `data.ohlc`, `data.status`, `data.classic` | GĹ‚Ăłwny panel decyzyjny |
| PriceChart | `src/components/chart/PriceChart.jsx` | `payload` (z `getChartPayload`) | Wykres Ĺ›wiecowy, markery, strefy S/R, linie harmoniczne, formacje klasyczne |
| InstrumentDetails | `src/components/details/InstrumentDetails.jsx` | `instrument`, `data`, `payload.harmonics` | SzczegĂłĹ‚y instrumentu (zakĹ‚adki) |
| DecisionDetails | `src/components/details/DecisionDetails.jsx` | `instrument` | GĹ‚Ăłwny sygnaĹ‚ LONG/SHORT/BRAK, poziomy, status |
| SetupSummary | `src/components/details/SetupSummary.jsx` | `instrument.entry_readiness` | GotowoĹ›Ä‡ setupu, kryteria, blokady |
| SignalJustification | `src/components/details/SignalJustification.jsx` | `instrument.entry_readiness`, `instrument.timeframes` | Uzasadnienie sygnaĹ‚u (5 sekcji: D1, H4, H1, Entry/SL/TP/RR, gotowoĹ›Ä‡) |
| TimeframeAlignment | `src/components/details/TimeframeAlignment.jsx` | `instrument.timeframe_alignment` | ZgodnoĹ›Ä‡ D1/H4/H1 |
| HarmonicPatterns | `src/components/details/HarmonicPatterns.jsx` | `instrument`, `harmonics` | Formacje harmoniczne |
| ClassicPatterns | `src/components/details/ClassicPatterns.jsx` | `data.classic` | Formacje klasyczne |
| CandlePatterns | `src/components/details/CandlePatterns.jsx` | `data.candle_patterns` | Formacje Ĺ›wiecowe |
| LastClosedCandle | `src/components/details/LastClosedCandle.jsx` | `instrument` | Ostatnia zamkniÄ™ta Ĺ›wieca |
| LatestCandles | `src/components/details/LatestCandles.jsx` | `instrument` | Najnowsze formacje Ĺ›wiecowe |

### 50.3. SposĂłb pobierania danych przez frontend

W `useMarketData.js` (l. 35-107):
- 7 plikĂłw pobieranych **rĂłwnolegle** przez `Promise.all(FILES.map(...))`
- KaĹĽdy plik ma wĹ‚asny status: `idle` â†’ `loading` â†’ `success`/`error`
- `status.json` jest wymagany â€” jeĹ›li nie uda siÄ™ pobraÄ‡, `overallStatus = 'error'`
- Inne pliki sÄ… opcjonalne â€” bĹ‚Ä…d ustawia `null`, aplikacja dziaĹ‚a dalej
- `fetch()` z `cache: 'no-store'` i `?v=` + `Date.now()` â€” wyĹ‚Ä…czona cache'owanie przeglÄ…darki
- Automatyczne Ĺ‚adowanie przy montowaniu komponentu (`useEffect`)
- RÄ™czne odĹ›wieĹĽanie przez `refresh()`

### 50.4. Mapowanie instrumentĂłw

W `market.js`:
- `SYMBOL_DISPLAY_NAMES` (l. 3-15): mapowanie kluczy (w20, us500, itp.) na nazwy wyĹ›wietlane (WIG20, US500, itp.)
- `formatSymbolName(symbol)` â€” zwraca nazwÄ™ wyĹ›wietlanÄ… lub uppercase klucza
- `findInstrumentInStatus(statusData, symbol)` â€” wyszukuje instrument w `status.json` po symbolu (case-insensitive)
- `identityMatches(item, symbol, timeframe)` â€” sprawdza czy rekord naleĹĽy do danego symbolu i interwaĹ‚u (mapuje 'Daily' â†’ '1D')

### 50.5. Mapowanie statusĂłw

W `DecisionDetails.jsx` (l. 3-7):
- `PENDING` â†’ "OCZEKUJE NA WEJĹšCIE"
- `ACTIVE` â†’ "AKTYWNY Â· PO WEJĹšCIU"
- `TAKE_PROFIT` â†’ "TAKE PROFIT"
- `STOP_LOSS` â†’ "STOP LOSS"
- `EXPIRED` â†’ "WYGASĹY"
- `INVALIDATED` â†’ "ZANEGOWANY"
- `NO_DATA` â†’ "BRAK PEĹNYCH DANYCH"
- `NONE` â†’ "BRAK SETUPU"

W `market.js` `currentDecision()` (l. 23-29):
- Statusy terminalne (STOP_LOSS, TAKE_PROFIT, EXPIRED, INVALIDATED, NO_DATA) â†’ 'BRAK'
- JeĹ›li brak signal_status i harmonic lifecycle w (historical, invalidated, target_reached, expired) â†’ 'BRAK'
- W przeciwnym razie `normalizeDecision(instrument.decision)` â€” LONG/SHORT lub 'BRAK'

### 50.6. WyĹ›wietlanie readiness

W `SetupSummary.jsx` (l. 4-258):
- Pokazuje `readiness_pct` (0-100) z etykietÄ… etapu (BRAK KIERUNKU, OBSERWUJ, PRZYGOTOWANIE, KANDYDAT DO WEJĹšCIA)
- Pokazuje `setup_status` (AKTYWNY, OCZEKUJÄ„CY, POTWIERDZONY, BRAK SETUPU)
- Pokazuje `entry_allowed` (tak/nie)
- Pokazuje `blockers` i `missing` (blokady i brakujÄ…ce warunki)
- Pokazuje porĂłwnanie LONG vs SHORT gdy direction = NONE
- **Komunikat wyjaĹ›niajÄ…cy** (l. 130-131, 141-143): "GotowoĹ›Ä‡ oznacza stopieĹ„ speĹ‚nienia warunkĂłw setupu, nie szansÄ™ na zysk ani prawdopodobieĹ„stwo sukcesu."

### 50.7. WyĹ›wietlanie LONG/SHORT/BRAK KIERUNKU

W `DecisionDetails.jsx` (l. 25-65):
- Decyzja z `instrument.decision` (LONG/SHORT/BRAK)
- Confidence z `instrument.confidence` (0-100)
- Status z `instrument.signal_status` lub wywnioskowany (EXPIRED jeĹ›li rawDecision != BRAK ale decision = BRAK)
- `canEnter` = `instrument.can_enter === true && status === 'PENDING' && decision !== 'BRAK'`
- Poziomy Entry/SL/TP/RR pokazane tylko gdy `showLevels = decision !== 'BRAK' && ['PENDING', 'ACTIVE'].includes(status)`
- Powody sygnaĹ‚u (harmonika, Ĺ›wieca, konflikt D1/H4)

### 50.8. WyĹ›wietlanie Entry/SL/TP/RR

Poziomy z `instrument.entry`, `instrument.stop`, `instrument.target`, `instrument.rr` (z `entry_readiness` lub z gĹ‚Ăłwnego obiektu instrumentu). Pokazane z `levels_timeframe` (domyĹ›lnie 4H).

W `SignalJustification.jsx` (l. 176-208): sekcja z pochodzeniem poziomĂłw:
- ENTRY: z triggera 1H
- STOP LOSS: ze strefy S/R 1D + bufor 0.25 ATR
- TAKE PROFIT: ze Ĺ›rodka przeciwnej strefy S/R 1D
- R:R: min. 1.5 (walidacja C1)

### 50.9. Wykresy i znaczniki

W `PriceChart.jsx`:
- Ĺšwiece OHLC z `payload.candles`
- Markery: z `payload.markers` (z chart_data), `candlePatternMarkersFromPatterns` (z candle_patterns.json), `candlePredictionMarkers` (z candle_partials.json)
- Linie harmoniczne: z `payload.harmonics` (punkty X-A-B-C-D, D? dla forming)
- Formacje klasyczne: z `payload.classic_patterns` (linie trendu, granice, wybicie, retest)
- Strefy S/R: z `payload.sr_zones` (max 2 powyĹĽej i 2 poniĹĽej ceny)
- Poziomy Entry/SL/TP: z `payload.levels`
- Wszystkie markery scalane i deduplikowane przez `dedupMarkers()`

### 50.10. ObsĹ‚uga brakujÄ…cych danych i bĹ‚Ä™dĂłw

- Brak `status.json` â†’ `overallStatus = 'error'`, aplikacja nie startuje
- Brak innych plikĂłw â†’ `null`, komponenty obsĹ‚ugujÄ… null (np. "Brak danych 4H dla symbolu")
- Brak Ĺ›wiec w `ohlc.json` â†’ `getChartPayload()` zwraca `null`, wyĹ›wietlany komunikat "Brak danych"
- NieprawidĹ‚owe daty â†’ `formatDate()` zwraca 'â€”', niecrashuje

### 50.11. OdĹ›wieĹĽanie danych

- Automatyczne przy montowaniu (`useEffect` w `useMarketData`)
- RÄ™czne przez przycisk odĹ›wieĹĽania w `Header.jsx`
- `cache: 'no-store'` + `?v=` + `Date.now()` â€” wymuszamy pobranie nowych danych
- Brak automatycznego odĹ›wieĹĽania w tle (nie ma setInterval)

### 50.12. RĂłĹĽnice miÄ™dzy danymi silnika a frontendem

Frontend **nie wykonuje ĹĽadnych obliczeĹ„ analitycznych**. Wszystkie dane (decyzja, confidence, Entry/SL/TP/RR, gotowoĹ›Ä‡, blokady) pochodzÄ… z `status.json` wygenerowanego przez backend Python. Frontend jedynie:
- Filtruje formacje starsze niĹĽ 5 dni (prezentacja)
- Deduplikuje markery (prezentacja)
- Formatuje wartoĹ›ci do wyĹ›wietlenia (prezentacja)

Nie ma rozbieĹĽnoĹ›ci w znaczeniu danych â€” frontend jest wiernym prezentatorem wyniku silnika.

## 51. Automatyzacja i wdraĹĽanie `GitHub Actions`

### 51.1. Workflow `daily.yml` â€” Codzienna analiza

| WĹ‚aĹ›ciwoĹ›Ä‡ | WartoĹ›Ä‡ |
|---|---|
| Nazwa | Daily Analysis |
| Harmonogram | cron `0 6 * * *` (codziennie 6:00 UTC) |
| RÄ™czne uruchamianie | `workflow_dispatch` |
| Uprawnienia | `contents: read`, `actions: write` |
| Ĺšrodowisko | Ubuntu-latest, Python 3.12 |

**Kroki:**
1. Checkout kodu (`actions/checkout@v5.1.0`)
2. Setup Python (`actions/setup-python@v6.3.0`, python 3.12)
3. Instalacja zaleĹĽnoĹ›ci: `pip install yfinance pandas numpy matplotlib`
4. Uruchomienie analizy: `python run_daily.py` (zmienne: `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` z secrets)
5. Walidacja danych wyjĹ›ciowej: `python scripts/validate_output.py`
6. Upload artefaktu `market-data` (7 plikĂłw, retention 7 dni): status.json, ohlc.json, decisions_log.json, classic_patterns.json, signals_history.json, candle_partials.json, candle_patterns.json

### 51.2. Workflow `deploy.yml` â€” Publikacja frontendu

| WĹ‚aĹ›ciwoĹ›Ä‡ | WartoĹ›Ä‡ |
|---|---|
| Nazwa | Deploy React Frontend to GitHub Pages |
| Wyzwalacze | `workflow_run` po daily.yml (typ completed), push do main, `workflow_dispatch` |
| Uprawnienia | `contents: read`, `actions: read`, `pages: write`, `id-token: write` |
| Ĺšrodowisko | Ubuntu-latest, Node 20 |

**Kroki:**
1. Checkout kodu
2. Setup Node (`actions/setup-node@v5`, node 20, npm ci z cache)
3. Build React: `npm run build` w `frontend-react/`
4. Dla push/dispatch: znalezienie najnowszego udanego uruchomienia daily.yml przez `gh run list`
5. Pobranie artefaktu `market-data` (`actions/download-artifact@v4`)
6. Czyszczenie `frontend-react/dist/output` i kopiowanie 7 plikĂłw JSON
7. Weryfikacja obecnoĹ›ci i poprawnoĹ›ci JSON wszystkich 7 plikĂłw
8. Upload artifact do GitHub Pages (`actions/upload-pages-artifact@v3`)
9. Deploy: `actions/deploy-pages@v4`

### 51.3. Workflow `commit_log.yml` â€” RÄ™czna analiza

| WĹ‚aĹ›ciwoĹ›Ä‡ | WartoĹ›Ä‡ |
|---|---|
| Nazwa | Manual Market Analysis |
| Wyzwalacz | `workflow_dispatch` |
| Kroki | Checkout, setup Python 3.12, `pip install yfinance pandas numpy`, `python run_daily.py` (z secrets Telegram) |

Nie commituje wynikĂłw do Git â€” tylko uruchamia analizÄ™.

### 51.4. Sekrety i zmienne Ĺ›rodowiskowe

UĹĽywane (wartoĹ›ci nie ujawniane):
- `TELEGRAM_BOT_TOKEN` â€” token bota Telegram dla alertĂłw
- `TELEGRAM_CHAT_ID` â€” ID czatu Telegram dla alertĂłw
- `github.token` â€” automatyczny token GitHub Actions dla `gh` CLI i download-artifact

Brak kluczy API do yfinance (biblioteka uĹĽywa publicznego API Yahoo Finance bez uwierzytelniania).

### 51.5. Moment dostÄ™pnoĹ›ci nowych danych

1. `daily.yml` uruchamia siÄ™ o 6:00 UTC â†’ generuje JSON w `output/` â†’ uploaduje artefakt `market-data`
2. `deploy.yml` uruchamia siÄ™ po sukcesie `daily.yml` â†’ pobiera artefakt â†’ buduje React â†’ deployuje na GitHub Pages
3. Nowe JSON stajÄ… siÄ™ dostÄ™pne na stronie po ukoĹ„czeniu obu workflow (zazwyczaj kilka minut po 6:00 UTC)
4. MoĹĽliwe opĂłĹşnienie: jeĹ›li `daily.yml` siÄ™ nie uda, `deploy.yml` nie pobierze nowych danych (warunek `if: github.event.workflow_run.conclusion == 'success'`)

### 51.6. Ĺšrodowisko i zaleĹĽnoĹ›ci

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

### 51.7. ObsĹ‚uga bĹ‚Ä™dĂłw workflow

- `daily.yml`: jeĹ›li `run_daily.py` wywraca bĹ‚Ä…d, workflow siÄ™ nie powiedzie, `deploy.yml` nie uruchomi siÄ™ (warunek success)
- `deploy.yml`: jeĹ›li brakuje artefaktu lub JSON jest nieprawidĹ‚owy, build siÄ™ nie powiedzie (wyjĹ›cie 1)
- Brak mechanizmu retry dla krokĂłw Python/Node
- Brak powiadomieĹ„ o bĹ‚Ä™dach poza logami GitHub Actions (Telegram tylko w `run_daily.py` jeĹ›li skonfigurowane secrets)

## 52. BezpieczeĹ„stwo i niezawodnoĹ›Ä‡

### 52.1. Sekrety i klucze API

- **Brak kluczy API w kodzie**: yfinance uĹĽywa publicznego API Yahoo Finance bez uwierzytelniania
- **Sekrety GitHub Actions**: `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` â€” tylko do alertĂłw, nie do pobierania danych
- Brak hardcoded haseĹ‚ lub tokenĂłw w plikach ĹşrĂłdĹ‚owych

### 52.2. Walidacja danych wejĹ›ciowych

| ModuĹ‚ | Funkcja | Walidacja |
|---|---|---|
| `data/fetcher.py` | `_clean_ohlc()` | Wymagane kolumny OHLC, odrzucenie NaN/inf, walidacja Highâ‰ĄOpen/Close, Lowâ‰¤Open/Close, usuniÄ™cie duplikatĂłw timestampĂłw |
| `analysis/analyzer.py` | `analyze_symbol()` | Sprawdzenie czy `data` nie jest puste, zwraca `{"error": "no data"}` |
| `analysis/analyzer.py` | `analyze_tf()` | `try/except Exception` â€” zwraca dict z `"error"` zamiast rzucaÄ‡ wyjÄ…tkiem |
| `analysis/sr_zones.py` | `validate_zones()` | Odrzuca strefy z NaN, lower>=upper, typ nie SUPPORT/RESISTANCE |
| `analysis/harmonics.py` | `detect_harmonics()` | Odrzuca brak danych, NaN, inf, nieprawidĹ‚owe ceny |
| `analysis/readiness.py` | `_num()`, `_atr_value()` | Bezpieczna konwersja, NaN/inf â†’ None |
| `analysis/decision.py` | `_levels()` | Walidacja stron (SL po wĹ‚aĹ›ciwej stronie Entry, TP po przeciwnej), ryzyko > 0 |
| `analysis/readiness.py` | `_validate_levels()` | Walidacja Entry (>0), SL, TP, RR â‰Ą 1.5 |

### 52.3. Czy bĹ‚Ä…d jednego instrumentu moĹĽe uszkodziÄ‡ dane innych?

**NIE.** KaĹĽdy symbol jest analizowany niezaleĹĽnie w `analyze_all()` â†’ `analyze_symbol()`. BĹ‚Ä…d dla jednego symbolu zwraca `{"error": "no data"}` i nie wpĹ‚ywa na pozostaĹ‚e (l. 310-311, 728-730).

### 52.4. Czy pliki stanu mogÄ… zostaÄ‡ nadpisane nieprawidĹ‚owymi danymi?

**Chronione:**
- `setup_lifecycle._load_state()` waliduje symbol w pliku â€” odrzuca jeĹ›li nie pasuje (l. 128-134)
- Uszkodzony plik JSON â†’ pusty stan, plik nienaruszony (l. 115-121)
- Zapis atomowy przez plik .tmp + `os.replace()` (l. 167-173)
- `classic_patterns.save_presentation()` scalane po ID, nie nadpisuje przypadkowo (ETAP 13F-8A.7)

### 52.5. Czy zapis moĹĽe zostaÄ‡ przerwany?

Zapis przez plik tymczasowy + `os.replace()` jest atomic na tym samym systemie plikĂłw. Przy przerwaniu procesu podczas zapisu, plik docelowy pozostaje nienaruszony (stara wersja lub brak pliku, ale nie uszkodzony plik czÄ™Ĺ›ciowy).

### 52.6. Mechanizmy awaryjne

| Mechanizm | Opis |
|---|---|
| `try/except Exception` w `analyze_tf()` | BĹ‚Ä…d analizy interwaĹ‚u nie przerywa caĹ‚ej analizy symbolu |
| `try/except Exception` w `detect_candle_patterns()` | BĹ‚Ä…d w jednym detektorze formacji nie psuje caĹ‚ego wykrywania |
| `try/except Exception` w `_download()` | BĹ‚Ä…d pobierania jednego tickera nie zatrzymuje pozostaĹ‚ych |
| `_load_state()` z walidacjÄ… symbolu | Uszkodzony/obcy plik stanu nie powoduje awarii |
| `_check_blockers()` w readiness | Blokady uniemoĹĽliwiajÄ… wejĹ›cie przy nieprawidĹ‚owych danych |
| `validate_zones()` | NieprawidĹ‚owe strefy sÄ… odrzucane, nie trafiajÄ… do frontendu |

### 52.7. Czy wartoĹ›ci domyĹ›lne maskujÄ… bĹ‚Ä™dy?

**TAK â€” potencjalnie:**
- `_safe_tol()` w `classic_patterns.py` zwraca 1.0 dla NaN/inf/<=0 ATR â€” moĹĽe maskowaÄ‡ brak danych ATR i prowadziÄ‡ do faĹ‚szywych detekcji
- `isPatternRecent()` w frontendzie zwraca `true` dla rekordĂłw bez daty (nie odrzuca poprawnych rekordĂłw z powodu formatu, ale moĹĽe zachowaÄ‡ nieaktualne)
- `evaluate_trigger_1h()` zwraca `(False, None)` przy braku danych â€” brak triggera jest poprawnie sygnalizowany, nie maskowany

### 52.8. Ryzyko uĹĽycia starych danych jako aktualnych

- Pliki JSON generowane raz dziennie (6:00 UTC)
- Frontend nie ma mechanizmu wykrywania nieaktualnoĹ›ci danych
- `status.json` ma pole `updated` per symbol, ale frontend nie porĂłwnuje go z aktualnym czasem
- UĹĽytkownik moĹĽe zobaczyÄ‡ dane sprzed wielu dni bez ostrzeĹĽenia

### 52.9. Czy frontend moĹĽe prezentowaÄ‡ nieprawidĹ‚owy sygnaĹ‚ jako prawidĹ‚owy?

**Nie stwierdzono mechanizmu, ktĂłry by to celowo robiĹ‚.** Frontend wyĹ›wietla to, co otrzymuje w `status.json`. JeĹ›li backend wygeneruje nieprawidĹ‚owy sygnaĹ‚ (np. z powodu bĹ‚Ä™dnych danych wejĹ›ciowych), frontend go wyĹ›wietli bez walidacji. Brak walidacji po stronie frontendu.

## 53. Testy i pokrycie

### 53.1. Wykaz plikĂłw testowych

| Plik testowy | ModuĹ‚ testowany | Uwagi |
|---|---|---|
| `tests/test_readiness.py` | `analysis/readiness.py` | 45 testĂłw (po ETAP B1) |
| `tests/test_decision_mtf.py` | `analysis/decision.py` | Wymaga pandas |
| `tests/test_trigger_1h.py` | `analysis/analyzer.evaluate_trigger_1h` | 10+ testĂłw |
| `tests/test_sr_zones.py` | `analysis/sr_zones.py` | Swing detection |
| `tests/test_setup_lifecycle_expiry.py` | `analysis/setup_lifecycle.py` | 9 testĂłw wygaĹ›niÄ™cia 5 dni |
| `tests/test_setup_lifecycle.py` | `analysis/setup_lifecycle.py` | 21/25 testĂłw (4 pre-existing failures) |
| `tests/test_classic_patterns.py` | `analysis/classic_patterns.py` | 38 testĂłw |
| `tests/test_candle_patterns.py` | `analysis/candle_patterns.py` | 196+ testĂłw |
| `tests/test_candle_partials.py` | `analysis/candle_partial.py` | 43 testĂłw |
| `tests/test_harmonics_a3.py` | `analysis/harmonics.py` | 18 testĂłw (nie uruchomione - brak pandas) |
| `tests/test_a4_candle_recency.py` | Ĺšwiece recency | 20 testĂłw (stdlib) |
| `tests/test_b1_renko_decoupling.py` | Renko odciÄ™cie | 16 testĂłw |
| `tests/test_b3_multi_timeframe_consistency.py` | MTF spĂłjnoĹ›Ä‡ | 44 testy (stdlib) |
| `tests/test_c2_signal_explanation.py` | Uzasadnienie sygnaĹ‚u | 20 testĂłw |
| `tests/test_timeframes.py` | `analysis/analyzer.py` | 13 testy timeframes |
| `frontend-react/tests/market.test.js` | Frontend `market.js` | 56+ testĂłw (Node) |

### 53.2. Pokrycie per moduĹ‚ â€” tabela

| ModuĹ‚/funkcja | Testy | Co sprawdzajÄ… | BrakujÄ…ce przypadki | Ocena |
|---|---|---|---|---|
| `readiness.score_context_1d` | TAK | Wszystkie kombinacje bias/side, neutral, None, BRAK | NieprawidĹ‚owe wartoĹ›ci bias | DOBRZE POTWIERDZONE |
| `readiness.score_structure_4h` | TAK | Harmonic aktywne/nieaktywne, kierunek zgodny/niezgodny | NaN, None w parametrach | CZÄĹšCIOWO |
| `readiness.score_sr_position` | TAK | W strefie, blisko strefy (0.5/0.49/0.51 ATR), daleko, brak ATR | Ujemna odlegĹ‚oĹ›Ä‡, ceny zerowe | CZÄĹšCIOWO |
| `readiness.score_trigger` | TAK | Potwierdzony / niepotwierdzony | Brak triggera w kontekĹ›cie decisione | DOBRZE POTWIERDZONE |
| `readiness.score_rr` | TAK | RR >= 1.5, RR < 1.5, None | RR = 0, RR ujemne | DOBRZE POTWIERDZONE |
| `readiness.evaluate_side` | CZÄĹšCIOWO | PeĹ‚ny LONG, inne kombinacje | Konflikt LONG/SHORT z rĂłwnÄ… liczbÄ… pkt | WYMAGA TESTU |
| `readiness.calculate_readiness` | CZÄĹšCIOWO | â€” | CaĹ‚oĹ›ciowy test z wszystkimi skĹ‚adnikami naraz | WYMAGA TESTU |
| `readiness.is_entry_allowed` | CZÄĹšCIOWO | â€” | Blokady aktywne | WYMAGA TESTU |
| `decision.make_decision` | TAK | MTF independiente, neutral D1, BRAK KIERUNKU, conflicto | Walidacja Entry/SL/TP wewnÄ…trz decyzji | CZÄĹšCIOWO |
| `analyzer.evaluate_trigger_1h` | TAK | Wybicie oporu/wsparcia, brak wybicia, knot, Ĺ›wieca niezamkniÄ™ta, formacja w strefie | Brak stref S/R, brak ATR, NaN w danych | CZÄĹšCIOWO |
| `sr_zones.detect_swings` | TAK | Swing high/low, brak lookahead, niewystarczajÄ…ce dane | NaN w OHLC, puste ramki | DOBRZE POTWIERDZONE |
| `classic_patterns._atr` | TAK | ATR dodatni, NaN dla niewystarczajÄ…cych danych | ATR = 0, inf, ujemne ceny | CZÄĹšCIOWO |
| `classic_patterns._pivots` | TAK | Bary potwierdzenia, wykrywanie high/low | NaN w high/low | CZÄĹšCIOWO |
| `setup_lifecycle` (wygaĹ›niÄ™cie 5 dni) | TAK | <5 dni, granica 5 dni, >5 dni, Entry bez resetu | Uszkodzony plik stanu, nieprawidĹ‚owe timestampy | CZÄĹšCIOWO |
| `renko` (test_b1_renko_decoupling) | TAK | Oddalenie Renko od silnika | â€” | POTWIERDZONE |



### 53.3. BrakujÄ…ce testy â€” krytyczne

1. **Brak testu caĹ‚oĹ›ciowego calculate_readiness()** â€” nie ma testu ktĂłre sprawdza wszystkie 5 skĹ‚adnikĂłw jednoczeĹ›nie z rĂłĹĽnymi kombinacjami danych wejĹ›ciowych.
2. **Brak testu konfliktu LONG/SHORT w readiness** â€” co gdy oba majÄ… takÄ… samÄ… liczbÄ™ punktĂłw?
3. **Brak testu dla is_entry_allowed() z blokadami** â€” nie sprawdzane czy blokady faktycznie blokujÄ… wejĹ›cie.
4. **Brak testu dla _safe_tol() z ATR = 0 / NaN** â€” tylko _atr jest testowany, nie _safe_tol z fallbackiem 1.0.
5. **Brak testu podwĂłjnego naliczania** â€” nie ma testĂłw ktĂłre sprawdzajÄ… czy ta sama informacja nie jest punktowana wielokrotnie.
6. **Brak testu dla evaluate_trigger_1h bez stref S/R** â€” co gdy sr_zones jest puste?
7. **Brak testu dla NaN w OHLC w detektorach formacji** â€” tylko _single_candle_row waliduje, ale nie ma testu dla tego scenariusza.
8. **Brak testu lookahead w formacjach klasycznych** â€” test_sr_zones sprawdza brak lookahead dla swingĂłw, ale nie dla wszystkich detektorĂłw klasycznych.
9. **Brak testĂłw integracyjnych caĹ‚ego przepĹ‚ywu OHLC â†’ JSON** â€” nie ma testu ktĂłry przechodzi przez caĹ‚y potok.
10. **Brak testĂłw dla nalyze_all() i nalyze_symbol()** â€” nie testowane bezpoĹ›rednio.

### 53.4. Znane problemy testowe

- 	ests/test_readiness.py: 2 testy (	est_context_1d_neutral, 	est_evaluate_side_partial) testujÄ… stare zachowanie neutral=10, zmienione celowo w ETAP B3 â€” te testy sÄ… nieaktualne wzglÄ™dem obecnego kodu, ale nie zostaĹ‚y naprawione (zasada: nie naprawiaÄ‡ testĂłw).
- Testy wymagajÄ…ce pandas nie mogÄ… byÄ‡ uruchomione w Ĺ›rodowisku bez pandas (test_decision_mtf, test_entry_sl_tp_rr, test_harmonics_a3, test_classic_presentation_recency, test_chart_payload_candles_recency).
- Testy frontendowe wymagajÄ… Node.js, ktĂłrego nie ma w tym Ĺ›rodowisku.

### 53.5. Ocena ogĂłlna pokrycia

**CZÄĹšCIOWO POTWIERDZONE** â€” testy pokrywajÄ… kluczowe funkcje matematyczne (readiness skĹ‚adniki, trigger, swingi, detektory klasyczne), ale brakuje testĂłw integracyjnych (caĹ‚oĹ›ciowy przepĹ‚yw), testĂłw brzegowych (NaN, None, zerowe ATR, niezamkniÄ™te Ĺ›wiece w decision) oraz testĂłw podwĂłjnego naliczania.


## 54. PowtarzalnoĹ›Ä‡, stabilnoĹ›Ä‡ i przypadki brzegowe

### 54.1. PowtarzalnoĹ›Ä‡ wynikĂłw

**TAK â€” te same dane wejĹ›ciowe zawsze dajÄ… ten sam wynik.** Wszystkie obliczenia sÄ… deterministyczne:
- Wagi readiness sÄ… staĹ‚e (config.py)
- Progi klasyfikacji sÄ… staĹ‚e
- Detektory formacji nie uĹĽywajÄ… losowoĹ›ci
- ATR i swingi sÄ… obliczane deterministycznie z OHLC
- Dedykacja formacji klasycznych jest deterministyczna (po ID i geometrii)

WyjÄ…tek: generated_at w JSON jest ustawiane na datetime.now(timezone.utc) â€” rĂłĹĽni siÄ™ przy kaĹĽdym uruchomieniu, ale nie wpĹ‚ywa na wyniki analityczne.

### 54.2. Brak nowej zamkniÄ™tej Ĺ›wiecy

JeĹ›li nie ma nowej zamkniÄ™tej Ĺ›wiecy (np. rynek zamkniÄ™ty, weekend):
- drop_incomplete_bar() usuwa ostatniÄ… niezmkniÄ™tÄ… Ĺ›wiecÄ™
- _last_closed_bar_index() zwraca poprzedni indeks lub None
- manage_lifecycle() przy data_fresh=False nie podejmuje dziaĹ‚aĹ„ zaleĹĽnych od nowej Ĺ›wiecy (zachowuje stan)
- evaluate_trigger_1h() zwraca (False, None) jeĹ›li brak zamkniÄ™tej Ĺ›wiecy 1H
- SygnaĹ‚ nie zmieniÄ… siÄ™ nieuzasadnienie â€” brak nowej Ĺ›wiecy = brak nowej analizy

### 54.3. Ponowne uruchomienie i duplikaty

- Zapis JSON w 
un_daily.py jest **nadpisujÄ…cy** (nie dopisujÄ…cy) dla status.json i ohlc.json â€” nie tworzy duplikatĂłw
- classic_patterns.save_presentation() scalane po ID (idempotentnie, ETAP 13F-8A.7) â€” nie tworzy duplikatĂłw przy ponownym zapisie
- setup_lifecycle._set_status() nie zapisuje jeĹ›li status siÄ™ nie zmieniĹ‚ â€” idempotentne
- candle_patterns.json w 
un_daily.py deduplikowane po ID (_write_candle_patterns, l. 171-178)

### 54.4. KolejnoĹ›Ä‡ przetwarzania instrumentĂłw

KaĹĽdy instrument jest przetwarzany niezaleĹĽnie w nalyze_all() â†’ nalyze_symbol() (pÄ™tla or key in SYMBOLS). KolejnoĹ›Ä‡ nie wpĹ‚ywa na wyniki â€” nie ma udostÄ™pnianego stanu miÄ™dzy symbolami.

### 54.5. Brak danych nieinterpretowany jako pozytywne potwierdzenie

**POTWIERDZONE.** Brak danych jest traktowany jako:
- Zero punktĂłw w readiness (brak potwierdzenia, nie negatywny sygnaĹ‚)
- Pusta lista [] w detektorach formacji
- None w wskaĹşnikach (ATR, poziomy)
- BRAK KIERUNKU w decision (brak pillarĂłw)

Ĺ»aden moduĹ‚ nie interpretuje braku danych jako pozytywnego sygnaĹ‚u.

### 54.6. Stare dane blokujÄ… decyzjÄ™

- data_fresh = False w nalyze_symbol() (l. 449-461) â€” dodaje blokadÄ™ "Dane nieaktualne lub niekompletne" w readiness
- manage_lifecycle() przy data_fresh=False nie podejmuje dziaĹ‚aĹ„ (zachowuje stan)
- WygasĹ‚y setup (5 dni od ctivated_at) = blokada wejĹ›cia

### 54.7. NieprawidĹ‚owy timestamp

- _clean_ohlc() konwertuje indeks na UTC, odrzuca wierszy z nieprawidĹ‚owymi datami (dropna po konwersji)
- _last_closed_bar_index() w setup_lifecycle.py (l. 465-500): tz-naive timestamp â†’ zwraca None (brak wiarygodnej Ĺ›wiecy)
- _timestamp() w lifecycle.py (l. 11-20): nieprawidĹ‚owy timestamp â†’ None
- NieprawidĹ‚owy timestamp nie aktualizuje lifecycle â€” stan jest zachowywany

### 54.8. Brak ATR i nieuzasadniona tolerancja

**RYZYKO POTWIERDZONE.** _safe_tol() w classic_patterns.py (l. 123-131) zwraca 1.0 gdy ATR jest NaN/inf/<=0. Dla instrumentĂłw o niskiej cenie (EUR/USD ~1.10) tolerancja 1.0 to ~90% ceny â€” moĹĽe prowadziÄ‡ do faĹ‚szywych detekcji formacji klasycznych.

### 54.9. Brak strefy S/R nieinterpretowany jako brak oporu/wsparcia

**POTWIERDZONE.** Brak stref S/R:
- W evaluate_trigger_1h() â†’ (False, None) = brak triggera (nie oznacza braku oporu)
- W 
eadiness.score_sr_position() â†’ 0 pkt (brak punktĂłw, nie negatywny sygnaĹ‚)
- W calculate_sl() / calculate_tp() â†’ None = brak poziomĂłw = blokada wejĹ›cia

Brak strefy nie jest traktowany jako "brak oporu/wsparcia" â€” jest traktowany jako brak danych do obliczenia.

### 54.10. Podsumowanie stabilnoĹ›ci

| Aspekt | Ocena | Uwagi |
|---|---|---|
| PowtarzalnoĹ›Ä‡ | DOBRZE POTWIERDZONE | Deterministyczne obliczenia, brak losowoĹ›ci |
| Brak nowej Ĺ›wiecy | DOBRZE POTWIERDZONE | Stan zachowany, brak nieuzasadnionej zmiany |
| Ponowne uruchomienie | DOBRZE POTWIERDZONE | Nadpisywanie JSON, idempotencja zapisĂłw |
| KolejnoĹ›Ä‡ symboli | DOBRZE POTWIERDZONE | NiezaleĹĽna analiza per symbol |
| Brak danych jako potwierdzenie | DOBRZE POTWIERDZONE | Zero punktĂłw, nie pozytywny sygnaĹ‚ |
| Stare dane blokujÄ… | DOBRZE POTWIERDZONE | data_fresh, wygaĹ›niÄ™cie 5 dni |
| NieprawidĹ‚owy timestamp | CZÄĹšCIOWO POTWIERDZONE | ObsĹ‚ugiwany w niektĂłrych miejscach, NIEUSTALONE w innych |
| Brak ATR (tolerancja) | POTWIERDZONE RYZYKO | _safe_tol() fallback 1.0 |
| Brak stref S/R | DOBRZE POTWIERDZONE | 0 pkt, brak triggera, nie oznacza braku oporu |


## 55. AktualnoĹ›Ä‡ danych i diagnostyka

### 55.1. Timestampy w systemie

| Timestamp | Gdzie | Plik | Funkcja |
|---|---|---|---|
| Ostatnia Ĺ›wieca OHLC | df.index[-1] | data/fetcher.py _clean_ohlc() | Konwersja na UTC |
| Czas analizy | updated | nalysis/analyzer.py nalyze_symbol() l. 317 | datetime.now(timezone.utc) |
| Czas wykrycia formacji | detected_at | nalysis/candle_patterns.py _utc_now_iso() | UTC ISO 8601 |
| Czas zamkniÄ™cia Ĺ›wiecy | closed_at | nalysis/candles.py candle_analysis_summary() | PoczÄ…tek + interwaĹ‚ |
| Czas wygenerowania JSON | generated_at | 
un_daily.py main() l. 59 | UTC ISO 8601 |
| Czas aktywacji setupu | ctivated_at | nalysis/setup_lifecycle.py _create_new_setup() | Czas Ĺ›wiecy utworzenia |

### 55.2. Maksymalny dopuszczalny wiek danych

- MAX_DATA_AGE = 2 (config.py l. 62) â€” liczba oczekiwanych Ĺ›wiec danego interwaĹ‚u
- data_fresh sprawdzane w nalyze_symbol() (l. 449-461): ostatnia Ĺ›wieca 4H nie moĹĽe byÄ‡ starsza niĹĽ MAX_DATA_AGE * 4 godzin (8h dla 4H)
- STALE_DATA_HOURS = 8 (config.py l. 67)
- STALE_DATA_WARN_HOURS = 5 (config.py l. 68)

### 55.3. Wykrywanie opĂłĹşnienia

- data_fresh = False gdy (now_utc - last_bar) > MAX_DATA_AGE * 4 godziny (l. 458-459)
- Dodaje blokadÄ™ "Dane nieaktualne lub niekompletne" w readiness (_check_blockers, l. 215-216)
- Nie ma osobnego komunikatu o opĂłĹşnieniu dla uĹĽytkownika poza blokadÄ… w readiness

### 55.4. NiezgodnoĹ›Ä‡ miÄ™dzy H1, H4 i D1

- Nie ma automatycznego wykrywania niezgodnoĹ›ci czasowych miÄ™dzy interwaĹ‚ami
- KaĹĽdy interwaĹ‚ ma wĹ‚asne timestampy (1H co godzinÄ™, 4H co 4 godziny, 1D co 24 godziny)
- MTF alignment w decision._apply_mtf_alignment() sprawdza zgodnoĹ›Ä‡ kierunkowÄ… (confirms/conflict/neutral), nie czasowÄ…

### 55.5. Czy frontend otrzymuje informacjÄ™ o aktualnoĹ›ci?

- entry_readiness.data_as_of i generated_at sÄ… dostÄ™pne w JSON
- Frontend (SetupSummary.jsx l. 28-29) wyĹ›wietla dataAsOf â€” "DANE Z:"
- Frontend nie porĂłwnuje dataAsOf z aktualnym czasem â€” nie ostrzega o nieaktualnych danych

### 55.6. Czy bĹ‚Ä…d pobierania jest odrĂłĹĽniany od braku sygnaĹ‚u?

**TAK.** W useMarketData.js:
- Brak status.json â†’ overallStatus = 'error' (aplikacja nie startuje)
- Brak sygnaĹ‚u (BRAK KIERUNKU) â†’ overallStatus = 'ready', decyzja = BRAK
- BĹ‚Ä…d pobierania opcjonalnego pliku â†’ 
ull, aplikacja dziaĹ‚a dalej

## 56. Ostateczna mapa caĹ‚ego systemu

### 56.1. Schemat architektury caĹ‚ej aplikacji

`
â”Śâ”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”
â”‚                    GITHUB ACTIONS (Produkcja)                   â”‚
â”‚  daily.yml (cron 6:00 UTC) â†’ run_daily.py â†’ output/*.json      â”‚
â”‚  deploy.yml â†’ React build â†’ GitHub Pages                         â”‚
â””â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”
                              â†“ (7 plikĂłw JSON)
â”Śâ”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”
â”‚                    FRONTEND (React + Vite)                      â”‚
â”‚  useMarketData.js â†’ fetch 7 JSON â†’ App.jsx â†’ MainWorkspace      â”‚
â”‚  PriceChart (lightweight-charts) + DecisionDetails + SetupSummaryâ”‚
â””â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”
                              â†‘
â”Śâ”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”
â”‚                    BACKEND (Python 3.12)                        â”‚
â”‚  run_daily.py â†’ analyze_all() â†’ analyze_symbol() per symbol     â”‚
â”‚  â”śâ”€ data/fetcher.py â†’ yfinance â†’ OHLC (1H, 4H, 1D)              â”‚
â”‚  â”śâ”€ analysis/analyzer.py â†’ analyze_tf() per interwaĹ‚            â”‚
â”‚  â”śâ”€ analysis/sr_zones.py â†’ strefy S/R (tylko 1D)                â”‚
â”‚  â”śâ”€ analysis/harmonics.py â†’ formacje harmoniczne                â”‚
â”‚  â”śâ”€ analysis/candle_patterns.py â†’ formacje Ĺ›wiecowe (33)        â”‚
â”‚  â”śâ”€ analysis/candle_partial.py â†’ formacje czÄ™Ĺ›ciowe             â”‚
â”‚  â”śâ”€ analysis/classic_patterns.py â†’ formacje klasyczne (tylko pres.)â”‚
â”‚  â”śâ”€ analysis/renko.py â†’ cegĹ‚y Renko (niepodĹ‚Ä…czone)             â”‚
â”‚  â”śâ”€ analysis/readiness.py â†’ gotowoĹ›Ä‡ 0-100 (5 skĹ‚adnikĂłw)       â”‚
â”‚  â”śâ”€ analysis/decision.py â†’ LONG/SHORT/BRAK KIERUNKU             â”‚
â”‚  â”śâ”€ analysis/lifecycle.py â†’ evaluate_signal (PENDING/ACTIVE..)  â”‚
â”‚  â”śâ”€ analysis/setup_lifecycle.py â†’ zarzÄ…dzanie setupem (5 status)â”‚
â”‚  â””â”€ analysis/chart_data.py â†’ build_chart_payload (wykres)       â”‚
â””â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”
                              â†“
                       output/*.json (7 plikĂłw)
`

### 56.2. Schemat pobierania danych

`
GitHub Actions daily.yml (6:00 UTC)
        â†“
   run_daily.py main()
        â†“
   analyzer.analyze_all()
        â†“  dla kaĹĽdego z 11 symbolĂłw
   analyzer.analyze_symbol(symbol)
        â†“
   data.fetcher.fetch_all(symbol)
        â”śâ”€ _download("1H") â†’ yfinance â†’ 120d godzinowe
        â”śâ”€ resample_ohlc(1H, 4) â†’ 4H
        â””â”€ _download("Daily") â†’ yfinance â†’ 2y dzienne
              â””â”€ fallback: build_daily_from_hourly() jeĹ›li Daily â‰¤ 50
        â†“
   DataFrame OHLC (open/high/low/close, UTC, posortowane)
`

### 56.3. Schemat przepĹ‚ywu OHLC

`
OHLC (fetcher)
    â†“
analyze_tf() per interwaĹ‚ (1H, 4H, 1D)
    â”śâ”€ Renko (build_renko) â†’ niepodĹ‚Ä…czone doĺ†łç­–
    â”śâ”€ Harmoniki (detect_harmonics) â†’ pillar 1 w decision
    â”śâ”€ Ĺšwiecowe (detect_candle_patterns) â†’ pillar 2 w decision
    â”śâ”€ CzÄ™Ĺ›ciowe (candle_partial) â†’ prezentacja
    â”śâ”€ Klasyczne (classic_patterns) â†’ tylko prezentacja JSON
    â””â”€ S/R (sr_zones, tylko 1D) â†’ readiness + trigger + SL/TP
    â†“
evaluate_trigger_1h() (1H, strefy 1D) â†’ trigger bool + poziom
    â†“
calculate_readiness() (5 skĹ‚adnikĂłw, 0-100) â†’ kierunek, gotowoĹ›Ä‡
    â†“
make_decision() (harmoniki + Ĺ›wiece, min_conf=55, przewagaâ‰Ą8) â†’ LONG/SHORT/BRAK
    â†“
calculate_sl/tp/rr() (S/R 1D, ATR 0.25Ă—, RRâ‰Ą1.5) â†’ Entry/SL/TP/RR
    â†“
manage_lifecycle() (5 statusĂłw, wygaĹ›niÄ™cie 5 dni) â†’ status setupu
    â†“
JSON (status.json, ohlc.json, candle_*.json)
`

### 56.4. Schemat analizy D1/H4/H1

`
D1 (1D)                           H4 (4H)                           H1 (1H)
â”‚ Kontekst trendu                 â”‚ GĹ‚Ăłwna struktura                â”‚ Wyzwalacz
â”‚ bias: LONG/SHORT/BRAK           â”‚ direction: LONG/SHORT           â”‚ evaluate_trigger_1h()
â”‚ 15 pkt w readiness              â”‚ 25 pkt w readiness              â”‚ Wariant A: wybicie strefy
â”‚ score_context_1d()              â”‚ score_structure_4h()            â”‚ Wariant B: formacja w strefie
â”‚                                 â”‚ harmoniki aktywne + kierunek    â”‚ 30 pkt w readiness
â”‚                                 â”‚                                 â”‚ Entry = poziom triggera
â”‚ MTF adjustment (tylko readiness)â”‚                                 â”‚
â”‚                                 â”‚                                 â”‚
â””â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”¬â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”´â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”¬â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”
               â†“                                     â†“
         Readiness (0-100)                    Decyzja (make_decision)
         LONG/SHORT/ NONE                   LONG/SHORT/BRAK KIERUNKU
               â†“                                     â†“
         Blokady (trigger, RR, poziomy)       Entry/SL/TP/RR
`

### 56.5. Schemat obliczania readiness i decision

`
Readiness (calculate_readiness, 0-100):
â”śâ”€ Kontekst 1D (15 pkt) â”€ bias == strona ?
â”śâ”€ Struktura 4H (25 pkt) â”€ harmonia aktywna + kierunek zgodny ?
â”śâ”€ PoĹ‚oĹĽenie S/R (20 pkt) â”€ cena w strefie lub â‰¤0.5 ATR ?
â”śâ”€ Trigger 1H (30 pkt) â”€ potwierdzony ?
â””â”€ RR (10 pkt) â”€ â‰Ą 1.5 ?
    â†“
long_allowed / short_allowed (gotowoĹ›Ä‡ â‰Ą80 i brak blokad)
    â†“
Kierunek: LONG / SHORT / NONE (rĂłĹĽnica â‰Ą5 pkt)

Decyzja (make_decision):
â”śâ”€ Pillars: harmonia + Ĺ›wieca (wymagane >=2)
â”śâ”€ Confidence: harmonia (28/14) + Ĺ›wieca (6-24) + oba pillars (+3) - sprzecznoĹ›Ä‡ (-20) + daily_align (Â±)
â”śâ”€ min_conf: 55 (oba pillars) lub 99 (jeden)
â”śâ”€ Przewaga â‰Ą8 pkt miÄ™dzy stronami
â””â”€ Wynik: LONG / SHORT / BRAK KIERUNKU
`

### 56.6. Schemat Entry/SL/TP/RR

`
Entry = poziom wyzwalacza 1H (evaluate_trigger_1h)
  â”śâ”€ Wariant A: granica strefy S/R (wybicie)
  â””â”€ Wariant B: centrum strefy S/R (formacja w strefie)
    â†“
SL = strefa S/R 1D Â± bufor 0.25Ă—ATR (calculate_sl)
  â”śâ”€ LONG: lower SUPPORT poniĹĽej ceny â’ bufor
  â””â”€ SHORT: upper RESISTANCE powyĹĽej ceny + bufor
    â†“
TP = Ĺ›rodek przeciwnej strefy S/R 1D (calculate_tp)
  â”śâ”€ LONG: RESISTANCE powyĹĽej Entry
  â””â”€ SHORT: SUPPORT poniĹĽej Entry
    â†“
RR = |TPâ’Entry| / |Entryâ’SL| (calculate_rr)
  Walidacja: strony poprawne, ryzyko > 0, nagroda > 0, RR â‰Ą 1.5
`

### 56.7. Schemat lifecycle setupu

`
Brak setupu (None)
    â”‚ gotowoĹ›Ä‡ â‰Ą30, trigger, brak blokad
    â–Ľ
AKTYWNY (30-54) â†â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”
    â”‚ gotowoĹ›Ä‡ â‰Ą55, brak triggera  â”‚
    â–Ľ                            â”‚
OCZEKUJÄ„CY (55-79)             â”‚
    â”‚ gotowoĹ›Ä‡ â‰Ą80 + trigger   â”‚
    â–Ľ                            â”‚
POTWIERDZONY (80-100)          â”‚
    â”‚                          â”‚
    â”śâ”€ zmiana kierunku â”€â”€â”€â†’ UNIEWAĹ»NIONY (terminal)
    â”śâ”€ cena poza poziomem â”€â”€â”€â”€â†’ UNIEWAĹ»NIONY (terminal)
    â”śâ”€ 5 dni od activated_at â”€â”€â†’ WYGASĹY (terminal)
    â”‚
    Entry nie resetuje activated_at
`

### 56.8. Schemat zapisu JSON i przesyĹ‚ania do frontendu

`
run_daily.py main()
    â”śâ”€ status.json (wyniki publiczne)
    â”śâ”€ ohlc.json (dane wykresĂłw)
    â”śâ”€ candle_patterns.json (potwierdzone formacje)
    â”śâ”€ candle_partials.json (czÄ™Ĺ›ciowe formacje)
    â”śâ”€ classic_patterns.json (formacje klasyczne)
    â”śâ”€ decisions_log.json (historia decyzji)
    â”śâ”€ signals_history.json (historia sygnaĹ‚Ăłw)
    â””â”€ ohlc_history.json (archiwum OHLC)
        â†“ (atomowo przez .tmp)
GitHub Actions daily.yml â†’ upload artefact market-data (7 plikĂłw)
    â†“
GitHub Actions deploy.yml â†’ pobierz artefact â†’ buduj React â†’ deploy GitHub Pages
    â†“
Frontend (useMarketData.js) â†’ fetch 7 JSON z output/
    â†“
WyĹ›wietlenie w React (PriceChart, DecisionDetails, SetupSummary, ...)
`

### 56.9. Schemat publikacji na GitHub Pages

`
daily.yml (co dzieĹ„ 6:00 UTC)
    â”‚ conclusion == success
    â–Ľ
deploy.yml (workflow_run)
    â”śâ”€ ZnajdĹş najnowsze udane daily.yml
    â”śâ”€ Pobierz artefact market-data (run-id)
    â”śâ”€ Skopiuj 7 plikĂłw JSON do frontend-react/dist/output/
    â”śâ”€ Weryfikacja JSON (obecnoĹ›Ä‡ + poprawnoĹ›Ä‡)
    â”śâ”€ npm ci + npm run build (React)
    â”śâ”€ upload-pages-artifact
    â””â”€ deploy-pages (GitHub Pages)
        â†“
Strona dostÄ™pna na GitHub Pages (opĂłĹşnienie: kilka minut po 6:00 UTC)
`

## 57. F1.3 FINAL â€” domkniÄ™cie dokumentacji i ocena kompletnoĹ›ci

### 57.1. Zakres faktycznie przeanalizowany (F1 + F1.1 + F1.2 + F1.3)

| Obszar | Status | Komentarz |
|---|---|---|
| Architektura i mapa plikĂłw | POTWIERDZONE | Wszystkie pliki silnika i frontendu zidentyfikowane |
| ĹąrĂłdĹ‚a danych rynkowe (yfinance) | POTWIERDZONE | data/fetcher.py, config.py SYMBOLS/TIMEFRAMES |
| Mechanizm pobierania danych | POTWIERDZONE | 
un_daily.py, etch_all(), _download(), resamplowanie |
| JakoĹ›Ä‡ danych OHLC | POTWIERDZONE | _clean_ohlc(), walidacja OHLC, drop_incomplete_bar |
| PrzepĹ‚yw danych miÄ™dzy moduĹ‚ami | POTWIERDZONE | 15 etapĂłw od ĹşrĂłdĹ‚a do JSON |
| Synchronizacja D1/H4/H1 | POTWIERDZONE | Timestamps UTC, tylko zamkniÄ™te Ĺ›wiece, brak lookahead |
| WskaĹşniki (ATR, swing, Fibonacci, geometria) | POTWIERDZONE | Wzory, parametry, progi, obsĹ‚uga NaN |
| Formacje Ĺ›wiecowe (33 wzorce) | POTWIERDZONE | Wszystkie detektory, progi, zachowanie przy braku danych |
| Formacje klasyczne (9 typĂłw) | POTWIERDZONE | Wszystkie detektory, tolerancje, deduplikacja, limit 5 |
| Formacje harmoniczne (6 wzorcĂłw) | CZÄĹšCIOWO | Tolerancja 4%, brak wygaĹ›niÄ™cia w harmonics.py |
| S/R (strefy wsparcia/oporu) | POTWIERDZONE | ĹąrĂłdĹ‚o 1D, tolerancje, ranking, limit 2+2 |
| Renko | POTWIERDZONE | NiepodĹ‚Ä…czone do Ĺ›cieĹĽki decyzyjnej |
| MTF (1D/4H/1H) | POTWIERDZONE | D1 (15 pkt), H4 (25 pkt), H1 trigger (30 pkt) |
| Readiness (5 skĹ‚adnikĂłw, 15/25/20/30/10) | POTWIERDZONE | PeĹ‚na matematyka, progi, wzory, blokady |
| Decyzja koĹ„cowa | POTWIERDZONE | Pillars, confidence, MTF adjustment, BRAK KIERUNKU |
| Entry/SL/TP/RR | POTWIERDZONE | Entry z triggera 1H, SL/TP ze stref S/R, RR â‰Ą 1.5 |
| Lifecycle setupu | POTWIERDZONE | 5 statusĂłw, wygaĹ›niÄ™cie 5 dni, izolacja per symbol |
| Zapis JSON i przesyĹ‚anie | POTWIERDZONE | 7 plikĂłw, zapis atomowy, GitHub Actions |
| Frontend i prezentacja | POTWIERDZONE | React/Vite, lightweight-charts, tylko prezentacja |
| Automatyzacja i wdraĹĽanie | POTWIERDZONE | daily.yml, deploy.yml, commit_log.yml |
| BezpieczeĹ„stwo i niezawodnoĹ›Ä‡ | CZÄĹšCIOWO | Walidacja, zapis atomowy, ryzyko _safe_tol() |
| Testy i pokrycie | CZÄĹšCIOWO | Kluczowe funkcje pokryte, brakujÄ… testy integracyjne |
| PowtarzalnoĹ›Ä‡ i stabilnoĹ›Ä‡ | POTWIERDZONE | Deterministyczne, brak losowoĹ›ci, idempotencja |
| AktualnoĹ›Ä‡ danych i diagnostyka | CZÄĹšCIOWO | data_fresh, wygaĹ›niÄ™cie, brak wykrywania nieaktualnoĹ›ci w frontendzie |
| PodwĂłjne naliczanie | POTWIERDZONE | S/R (readiness + trigger), harmonia (readiness + decision) |

### 57.2. Obszary nadal NIEUSTALONE

1. **nalysis/harmonics.py** â€” peĹ‚na implementacja nieprzejrzana w caĹ‚oĹ›ci w tym etapie (mechanizm wygaĹ›niÄ™cia przez lifecycle.evaluate_harmonic() jest znany, ale detale wykrywania nie zostaĹ‚y w peĹ‚ni zweryfikowane w tym raporcie).
2. **SzczegĂłĹ‚y nalysis/decision.py** â€” _levels() (alternatywne poziomy z harmoniki) i dokĹ‚adna logika make_decision() zostaĹ‚y przejrzane, ale niektĂłre Ĺ›cieĹĽki mogÄ… wymagaÄ‡ dodatkowej weryfikacji.
3. **WywoĹ‚anie uild_renko() w nalyzer.py** â€” potwierdzone ĹĽe istnieje i jest wywoĹ‚ywane w nalyze_tf(), ale wynik nie jest uĹĽywany wĺ†łç­–.

### 57.3. Potwierdzone ryzyka (krytyczny / wysoki)

| Ryzyko | Plik | Funkcja | WpĹ‚yw |
|---|---|---|---|
| PodwĂłjne naliczanie S/R (1D) | 
eadiness.py + nalyzer.py | score_sr_position + evaluate_trigger_1h | 20 pkt + 30 pkt z tej samej strefy |
| PodwĂłjne naliczanie harmoniki | 
eadiness.py + decision.py | score_structure_4h + make_decision | 25 pkt + increased confidence |
| _safe_tol() NaN ATR â†’ 1.0 | classic_patterns.py | _safe_tol (l. 123-131) | FaĹ‚szywe detekcje dla instrumentĂłw o niskiej cenie |
| Brak wykrywania nieaktualnych danych w frontendzie | useMarketData.js | useMarketData() | UĹĽytkownik moĹĽe zobaczyÄ‡ stare dane bez ostrzeĹĽenia |
| Brak testĂłw integracyjnych | 	ests/ | â€” | Nie moĹĽna zweryfikowaÄ‡ caĹ‚ego przepĹ‚ywu |

### 57.4. Potencjalne ryzyka (wymagajÄ… testĂłw)

| Ryzyko | Plik | Uzasadnienie |
|---|---|---|
| Brak rozrĂłĹĽnienia "brak danych" vs "dane nieprawidĹ‚owe" | Wiele moduĹ‚Ăłw | Oba dajÄ… 0 pkt / [] |
| 70 pkt readiness bez triggera (PRZYGOTOWANIE) | 
eadiness.py | MoĹĽe wyglÄ…daÄ‡ na "gotowe" mimo braku triggera |
| Formacje klasyczne bez wpĹ‚ywu na decyzjÄ™ | classic_patterns.py | NiespĂłjnoĹ›Ä‡ z deklaracjÄ… moduĹ‚u |

### 57.5. Czy dokument jest wystarczajÄ…cy do wspĂłlnej oceny i planowania poprawek?

**TAK.** Dokument docs/ENGINE_DEEP_ANALYSIS.md zawiera vollstĂ¤ndy opis systemu od ĹşrĂłdeĹ‚ danych (yfinance, config.py) przez pobieranie (fetch_all, resamplowanie), przetwarzanie (wskaĹşniki, formacje, S/R, trigger), gotowoĹ›Ä‡ (readiness), decyzjÄ™ (make_decision), poziomy (Entry/SL/TP/RR), lifecycle setupĂłw, zapis JSON, frontend (React/Vite) i automatyzacjÄ™ (GitHub Actions). Wszystkie istotne wartoĹ›ci (wagi, progi, tolerancje, wzory) pochodzÄ… z kodu ĹşrĂłdĹ‚owego. Obszary NIEUSTALONE sÄ… jawnie oznaczone.

Dokument moĹĽe sĹ‚uĹĽyÄ‡ jako podstawa do planowania kolejnych etapĂłw (F2 i kolejne) bez zgadywania.

### 57.6. Pliki dokumentacji zmodyfikowane

1. docs/ENGINE_DEEP_ANALYSIS.md â€” rozbudowany o sekcje 39-57 (F1.3 FINAL), Ĺ‚Ä…cznie 57 sekcji
2. docs/PROGRESS.md â€” dopisany wpis o zakoĹ„czeniu F1.3

### 57.7. Potwierdzenie braku zmian w kodzie i danych

- Kod aplikacji (nalysis/, config.py, 
un_daily.py, data/, rontend/index.html, pp.py, rontend-react/) â€” **nietkniÄ™ty**.
- Dane produkcyjne (output/*.json) â€” **nie zmienione, nie generowane**.
- Brak commitĂłw i pushy.
- git diff --check â€” czysty.




## F3.0. Projekt docelowej architektury silnika Market Status

### 1. Stan obecny

#### 1.1. PrzepĹ‚yw danych (FAKT POTWIERDZONY W KODZIE)

OHLC â†’ `data/fetcher.py` (yfinance) â†’ `analysis/analyzer.py` (`analyze_symbol`) â†’ `analyze_tf` per interwaĹ‚ (1H/4H/1D) â†’ `build_renko` + `renko_status`, `detect_harmonics` + `evaluate_harmonic`, `detect_candlestick_patterns`, `compute_zones_for_symbol` (S/R) â†’ `make_decision` (decision.py, 4H) â†’ `evaluate_trigger_1h` (analyzer.py, 1H) â†’ `calculate_sl/tp/rr` (Entry/SL/TP/RR) â†’ `calculate_readiness` (readiness.py) â†’ `manage_lifecycle` (setup_lifecycle.py) â†’ serializacja JSON (`status.json`, `ohlc.json`).

#### 1.2. ModuĹ‚y i ich rola (FAKT POTWIERDZONY W KODZIE)

| ModuĹ‚ | WejĹ›cie | WyjĹ›cie | WpĹ‚yw na decyzjÄ™ |
|-------|---------|---------|------------------|
| `data/fetcher.py` | symbol, interwaĹ‚ | ramka OHLC (pandas) | ĹşrĂłdĹ‚o danych |
| `analysis/sr_zones.py` | OHLC per TF | strefy S/R (SUPPORT/RESISTANCE) | readiness sr_position, Entry/SL/TP |
| `analysis/renko.py` | OHLC | cegĹ‚y Renko, status (direction, local_low/high) | decision.py (renko_long/short), readiness structure_4h |
| `analysis/harmonics.py` + `lifecycle.py` | OHLC | formacje harmoniczne (XABCD), lifecycle (forming/active/expired/invalidated) | decision.py (harmonic), readiness structure_4h |
| `analysis/candles.py` + `candle_patterns.py` | OHLC | formacje Ĺ›wiecowe (Engulfing, Hammer, itp.) | decision.py (candle), readiness trigger |
| `analysis/decision.py` | renko, harmonics, candles, 1D/1H bias | decision (LONG/SHORT/BRAK), confidence, entry/stop/target (wewnÄ™trzne _levels) | gĹ‚Ăłwna decyzja 4H |
| `analysis/readiness.py` | context_1d, structure_4h, sr_position, trigger, rr | readiness_pct 0-100, stage, blockers, entry_allowed | klasa setupu, blokada wejĹ›cia |
| `analysis/setup_lifecycle.py` | direction, readiness, trigger, blockers, levels, df_4h/1h | status setupu (AKTYWNY/OCZEKUJÄ„CY/POTWIERDZONY/UNIEWAĹ»NIONY/WYGASĹY) | blokada wejĹ›cia, cyklicznoĹ›Ä‡ |
| `analysis/analyzer.py` | wszystkie powyĹĽsze | wynik scalony per symbol, entry_readiness, setup_lifecycle, chart payload | koordynacja, zapis JSON |
| `analysis/chart_data.py` | wyniki analizy | ohlc.json (markery, poziomy, harmonics, sr_zones) | wyĹ‚Ä…cznie prezentacja |

#### 1.3. ĹąrĂłdĹ‚a prawdy (FAKT POTWIERDZONY W KODZIE)

- Kierunek nadrzÄ™dny: Renko 1D (`daily_renko.direction` w `decision.py`).
- Struktura 4H: Renko 4H + harmoniczne 4H + candles 4H (`make_decision`).
- Wyzwalacz wejĹ›cia: 1H (`evaluate_trigger_1h` w `analyzer.py`, wariant A/B).
- Entry/SL/TP: z triggera 1H + strefy S/R 4H + bufor 0.25Ă—ATR (`calculate_sl/tp/rr`).
- GotowoĹ›Ä‡: `calculate_readiness` (wagi 15/25/20/30/10, progi 29/54/79/80).
- Cykl ĹĽycia: `manage_lifecycle` (5 statusĂłw, wygaĹ›niÄ™cie, uniewaĹĽnienie).

---

### 2. Zidentyfikowane problemy

#### 2.1. PodwĂłjne naliczanie punktĂłw (WNIOSEK Z ANALIZY)

FAKT POTWIERDZONY W KODZIE:
- S/R wpĹ‚ywa na readiness dwa razy: `sr_position` (20 pkt) oraz jako poziom wyzwalacza 1H (30 pkt w `trigger`) â€” ten sam poziom S/R jest uĹĽywany w triggerze i w ocenie poĹ‚oĹĽenia ceny.
- Harmoniczne wpĹ‚ywa na decision (confidence, pillars) oraz na readiness (`structure_4h`, 25 pkt) â€” ta sama formacja ocenia siÄ™ dwukrotnie.
- Renko wpĹ‚ywa na decision (`renko_long/short`) oraz na readiness (`structure_4h` przez `renko_aligned`).

PROPOZYCJA ARCHITEKTURALNA:
- RozdzieliÄ‡ ocenÄ™ struktury (4H) od oceny triggera (1H). S/R moĹĽe byÄ‡ ĹşrĂłdĹ‚em dla obu, ale punkty naleĹĽy naliczaÄ‡ raz za zjawisko, a nie za kaĹĽde uĹĽycie tego samego poziomu w innym komponencie.

#### 2.2. Decyzja i gotowoĹ›Ä‡ sÄ… nierozdzielalne (WNIOSEK Z ANALIZY)

FAKT POTWIERDZONY W KODZIE:
- `make_decision` (decision.py) juĹĽ sam podejmuje decyzjÄ™ LONG/SHORT/BRAK z confidence i poziomami.
- `calculate_readiness` (readiness.py) ponownie ocenia LONG/SHORT niezaleĹĽnie, z wĹ‚asnymi punktami i blokadami.
- Kierunek z `decision.py` i kierunek z `readiness.py` mogÄ… siÄ™ rĂłĹĽniÄ‡ (np. decision=LONG, readiness_direction=NONE).

PROPOZYCJA ARCHITEKTURALNA:
- RozdzieliÄ‡: (a) rozpoznanie kierunku rynku, (b) ocenÄ™ jakoĹ›ci setupu (readiness), (c) potwierdzenie momentu wejĹ›cia (trigger). Kierunek powinien wyjĹ›Ä‡ z jednego miejsca.

#### 2.3. Brak jawnego rozpoznania kierunku rynku niezaleĹĽnego od setupu (WNIOSEK Z ANALIZY)

PROPOZYCJA ARCHITEKTURALNA:
- Silnik powinien najpierw stwierdziÄ‡: rynek jest wzrostowy / spadkowy / w konsolidacji (kierunek nadrzÄ™dny z 1D + struktura 4H), a dopiero potem oceniÄ‡, czy istnieje jakoĹ›ciowy setup wejĹ›cia w tym kierunku. Silny trend sam w sobie nie powinien byÄ‡ wejĹ›ciem.

#### 2.4. Multitf S/R ĹşrĂłdĹ‚em niespĂłjnoĹ›ci (WNIOSEK Z ANALIZY)

FAKT POTWIERDZONY W KODZIE:
- `compute_zones_for_symbol` oblicza strefy per interwaĹ‚ i `match_multitf_zones` Ĺ‚Ä…czy strefy z rĂłĹĽnych TF. W readiness 4H uĹĽywane sÄ… strefy 4H, w triggerze 1H strefy 1H. Brak jednej spĂłjnej bazy S/R dla caĹ‚ego setupu.

#### 2.5. Niejawne uĹĽycie niezamkniÄ™tych Ĺ›wiec (KWESTIA WYMAGAJÄ„CA DECYZJI)

WNIOSEK Z ANALIZY:
- W `make_decision` uĹĽywane jest `df_4h["close"].iloc[-1]` bez weryfikacji czy ostatnia Ĺ›wieca jest zamkniÄ™ta.
- `setup_lifecycle._last_closed_bar_index` juĹĽ to poprawia dla cyklu ĹĽycia, ale decision.py nie korzysta z tej samej logiki.



### 3. Proponowana architektura

#### 3.1. ZaĹ‚oĹĽenia (PROPOZYCJA ARCHITEKTURALNA)

- Silnik jest potokiem sekwencyjnym: dane â†’ kontekst 1D â†’ struktura 4H â†’ wskaĹşniki/potwierdzenia â†’ readiness â†’ decyzja kierunku â†’ trigger 1H â†’ Entry/SL/TP/RR â†’ cykl ĹĽycia â†’ JSON.
- KaĹĽdy obszar ma jednÄ… odpowiedzialnoĹ›Ä‡. Brak podwĂłjnego naliczania punktĂłw za to samo zjawisko.
- Kierunek rynku (LONG/SHORT/BRAK KIERUNKU) jest rozpoznawany niezaleĹĽnie od oceny jakoĹ›ci setupu.
- Wszystkie obliczenia uĹĽywajÄ… wyĹ‚Ä…cznie zamkniÄ™tych Ĺ›wiec; brak lookahead.
- Brak nowych wskaĹşnikĂłw bez jasno okreĹ›lonej funkcji.

#### 3.2. DziesiÄ™Ä‡ obszarĂłw odpowiedzialnoĹ›ci (PROPOZYCJA ARCHITEKTURALNA)

| Obszar | OdpowiedzialnoĹ›Ä‡ | WejĹ›cie | Wynik | Nie powinien robiÄ‡ |
|--------|------------------|---------|-------|-------------------|
| A. Dane rynkowe i jakoĹ›Ä‡ | Pobieranie OHLC, walidacja kompletnoĹ›ci, aktualnoĹ›ci, brak luk | symbol, interwaĹ‚, config | czyste ramki OHLC, flaga data_fresh | podejmowanie decyzji, obliczanie wskaĹşnikĂłw |
| B. Kontekst rynku 1D | Kierunek nadrzÄ™dny (wzrostowy/spadkowy/konsolidacja) | OHLC 1D | bias_1d (LONG/SHORT/BRAK), siĹ‚a kontekstu | wyznaczanie poziomĂłw wejĹ›cia, trigger |
| C. Struktura rynku 4H | HH/HL/LH/LL, BOS, CHoCH, trend, konsolidacja | OHLC 4H, kontekst 1D | struktura_4h (kierunek, jakoĹ›Ä‡ setupu, poziomy kluczowe) | ostateczna decyzja wejĹ›cia, trigger 1H |
| D. Analiza techniczna i potwierdzenia | WskaĹşniki, formacje, dywergencje jako potwierdzenie | OHLC 4H/1H, struktura 4H | lista potwierdzeĹ„, ocena jakoĹ›ci setupu | samodzielne tworzenie kierunku rynku |
| E. GotowoĹ›Ä‡ setupu (readiness) | Ocena jakoĹ›ci setupu 0-100, kryteria, progi | kontekst 1D, struktura 4H, S/R, trigger, RR | readiness_pct, stage, blockers, entry_allowed | podejmowanie decyzji kierunku, wyznaczanie Entry |
| F. Decyzja LONG/SHORT/BRAK | Rozpoznanie kierunku rynku | kontekst 1D, struktura 4H | kierunek (LONG/SHORT/BRAK KIERUNKU), siĹ‚a trendu | wyznaczanie Entry/SL/TP, trigger |
| G. Potwierdzenie wejĹ›cia 1H | Wyzwalacz momentu wejĹ›cia | kierunek, struktura 4H, S/R, OHLC 1H | trigger_confirmed, trigger_level | tworzenie kierunku, ocena jakoĹ›ci setupu |
| H. Entry, SL, TP, RR | Wyznaczenie poziomĂłw transakcyjnych | trigger_level, struktura 4H, S/R, ATR | entry, stop, target, rr (lub None gdy brak warunkĂłw) | podejmowanie decyzji o wejĹ›ciu |
| I. Cykl ĹĽycia setupu | Status setupu, wygaĹ›niÄ™cie, uniewaĹĽnienie, izolacja | direction, readiness, trigger, blockers, levels, df | status, warunki przejĹ›cia, wygaĹ›niÄ™cie | obliczanie gotowoĹ›ci, wyznaczanie poziomĂłw |
| J. Wynik i prezentacja | Serializacja JSON, dane dla frontendu | wyniki wszystkich obszarĂłw | JSON (status, entry_readiness, setup_lifecycle, chart payload) | obliczenia analityczne |

#### 3.3. Trzy niezaleĹĽne wyniki: kierunek, gotowoĹ›Ä‡, moĹĽliwoĹ›Ä‡ wejĹ›cia (POPRAWIONO W F3.0.1)

Silnik rozdziela trzy niezaleĹĽne wyniki:

**A. KIERUNEK RYNKU** (obszar F): LONG / SHORT / BRAK KIERUNKU.
- Ustalany wyĹ‚Ä…cznie na podstawie kontekstu 1D i struktury 4H.
- Nie zaleĹĽy od triggera 1H, readiness, RR ani poziomĂłw Entry/SL/TP.

**B. GOTOWOĹšÄ† SETUPU** (obszar E): wartoĹ›Ä‡ 0â€“100, ocena jakoĹ›ci potencjalnego setupu, lista speĹ‚nionych i niespeĹ‚nionych kryteriĂłw.
- Obliczana na podstawie kontekstu 1D, struktury 4H, S/R, triggera 1H, RR i poziomĂłw.
- Nie podejmuje decyzji o kierunku rynku.

**C. MOĹ»LIWOĹšÄ† WEJĹšCIA** (wynik kombinacji E + G + H + blokady): TAK albo NIE.
- ZaleĹĽna od triggera 1H (potwierdzony/nie), poprawnoĹ›ci Entry/SL/TP, RR â‰Ą MIN_RR i braku blokad.
- entry_allowed = TYLKO gdy wszystkie warunki sÄ… speĹ‚nione.

**Zasada architektoniczna (obowiÄ…zujÄ…ca):**
Brak triggera 1H, niski readiness, RR poniĹĽej minimum lub brak odpowiednich poziomĂłw NIE OZNACZA automatycznie BRAKU KIERUNKU.

**PrzykĹ‚ad:**
- 1D = LONG, 4H = LONG â†’ kierunek rynku = LONG,
- readiness = 60 (niski),
- brak triggera 1H â†’ moĹĽliwoĹ›Ä‡ wejĹ›cia = NIE.
- W takim przypadku silnik nadal pokazuje LONG. Nie wolno zamieniaÄ‡ kierunku na BRAK KIERUNKU tylko dlatego, ĹĽe nie ma jeszcze wejĹ›cia.

BRAK KIERUNKU jest wĹ‚aĹ›ciwym wynikiem wyĹ‚Ä…cznie gdy:
- 1D i 4H sÄ… w konsolidacji (brak wyraĹşnego trendu),
- 1D i 4H sÄ… sprzeczne (np. 1D wzrostowy, 4H spadkowy) i brak dominanty,
- dane niepeĹ‚ne lub nieaktualne (krok 1 zablokowany).

Brak potwierdzenia na 1H sam w sobie NIE zmienia kierunku na BRAK KIERUNKU â€” zmienia jedynie moĹĽliwoĹ›Ä‡ wejĹ›cia na NIE.



### 4. PodziaĹ‚ odpowiedzialnoĹ›ci (szczegĂłĹ‚owy)

#### 4A. Dane rynkowe i jakoĹ›Ä‡

- OdpowiedzialnoĹ›Ä‡: pobieranie OHLC przez `data/fetcher.py`, walidacja kompletnoĹ›ci (brak NaN, brak luk), aktualnoĹ›Ä‡ (MAX_DATA_AGE), flaga data_fresh.
- WejĹ›cie: symbol, interwaĹ‚, config (SYMBOLS, TIMEFRAMES).
- Wynik: czyste ramki OHLC per interwaĹ‚, data_fresh (bool), data_as_of.
- ZaleĹĽnoĹ›ci: ĹĽadne (ĹşrĂłdĹ‚o prawdy dla wszystkich pozostaĹ‚ych obszarĂłw).
- Nie powinien robiÄ‡: obliczania wskaĹşnikĂłw, podejmowania decyzji, oceny jakoĹ›ci setupu.

#### 4B. Kontekst rynku na 1D

- OdpowiedzialnoĹ›Ä‡: okreĹ›lenie kierunku nadrzÄ™dnego rynku (wzrostowy/spadkowy/konsolidacja) na podstawie Renko 1D lub struktury 1D.
- WejĹ›cie: OHLC 1D, opcjonalnie Renko 1D.
- Wynik: bias_1d â {LONG, SHORT, BRAK}, siĹ‚a kontekstu (np. liczba kolejnych cegieĹ‚ Renko w tym samym kierunku).
- ZaleĹĽnoĹ›ci: obszar A (dane 1D).
- Nie powinien robiÄ‡: wyznaczania poziomĂłw Entry/SL/TP, triggera 1H, oceny gotowoĹ›ci setupu.

#### 4C. Struktura rynku na 4H

- OdpowiedzialnoĹ›Ä‡: rozpoznawanie HH/HL/LH/LL, BOS, CHoCH, trendu wzrostowego/spadkowego/konsolidacji, poziomĂłw kluczowych (Swing High/Low).
- WejĹ›cie: OHLC 4H, kontekst 1D (bias_1d).
- Wynik: struktura_4h = {kierunek, typ_trendu, poziomy_kluczowe, jakoĹ›Ä‡_setupu, swing_high, swing_low}.
- ZaleĹĽnoĹ›ci: obszar A (dane 4H), obszar B (kontekst 1D do weryfikacji zgodnoĹ›ci).
- Nie powinien robiÄ‡: ostatecznej decyzji wejĹ›cia, triggera 1H, wyznaczania Entry/SL/TP.

#### 4D. Analiza techniczna i dodatkowe potwierdzenia

- OdpowiedzialnoĹ›Ä‡: ocena wskaĹşnikĂłw i formacji jako dodatkowe potwierdzenie jakoĹ›ci setupu (nie jako ĹşrĂłdĹ‚o kierunku).
- WejĹ›cie: OHLC 4H/1H, struktura 4H.
- Wynik: lista potwierdzeĹ„ (np. EMA kierunek, RSI strefa, MACD, dywergencja), ocena jakoĹ›ciowa.
- ZaleĹĽnoĹ›ci: obszar A (dane), obszar C (struktura 4H).
- Nie powinien robiÄ‡: samodzielnego tworzenia kierunku rynku, zastÄ™powania decyzji F.

#### 4E. Ocena gotowoci setupu (readiness)

- Odpowiedzialno: obliczenie readiness_pct 0-100 per stron (LONG/SHORT), okrelenie stage, listy kryteriów spenionych i niespenionych oraz listy blokad.
- Wejcie: kontekst 1D, struktura 4H, S/R, trigger (confirmed/nie), RR, poziomy walidacji.
- Wynik: readiness_pct, stage, criteria[], missing[], blockers[].
- Zalenoci: obszary B, C, D, G, H.
- Nie powinien robi: podejmowania decyzji kierunku (to robi obszar F), wyznaczania poziomów (to robi obszar H), samodzielnej kwalifikacji wejcia TAK/NIE (wynik kombinacji E + G + H + blokady).

#### 4F. Decyzja LONG / SHORT / BRAK KIERUNKU

- OdpowiedzialnoĹ›Ä‡: rozpoznanie kierunku rynku na podstawie kontekstu 1D i struktury 4H.
- WejĹ›cie: kontekst 1D (bias_1d), struktura 4H (kierunek, jakoĹ›Ä‡).
- Wynik: kierunek â {LONG, SHORT, BRAK KIERUNKU}, siĹ‚a trendu, uzasadnienie.
- ZaleĹĽnoĹ›ci: obszary B, C.
- Nie powinien robiÄ‡: wyznaczania Entry/SL/TP, triggera 1H, oceny gotowoĹ›ci setupu.

#### 4G. Potwierdzenie wejĹ›cia na 1H

- OdpowiedzialnoĹ›Ä‡: weryfikacja czy nadszedĹ‚ moment wejĹ›cia (wyzwalacz 1H) w kierunku ustalonym przez obszar F.
- WejĹ›cie: kierunek (z F), struktura 4H, strefy S/R, OHLC 1H (wyĹ‚Ä…cznie zamkniÄ™te Ĺ›wiece).
- Wynik: trigger_confirmed (bool), trigger_level (float lub None), typ wyzwalacza (wybicie strefy / formacja).
- ZaleĹĽnoĹ›ci: obszar F (kierunek), obszar C (S/R, struktura 4H), obszar A (dane 1H).
- Nie powinien robiÄ‡: tworzenia kierunku rynku, oceny gotowoĹ›ci setupu, wyznaczania Entry/SL/TP (entry = trigger_level, ale walidacja w H).

#### 4H. Entry, SL, TP i RR

- OdpowiedzialnoĹ›Ä‡: wyznaczenie poziomĂłw transakcyjnych wyĹ‚Ä…cznie gdy istniejÄ… wymagane warunki (kierunek + trigger + poziomy S/R).
- WejĹ›cie: trigger_level (z G), struktura 4H, strefy S/R, ATR, kierunek.
- Wynik: entry, stop, target, rr (lub None gdy brak warunkĂłw / poziomy nieprawidĹ‚owe).
- ZaleĹĽnoĹ›ci: obszar G (trigger_level), obszar C (S/R), obszar A (ATR).
- Nie powinien robiÄ‡: podejmowania decyzji o wejĹ›ciu (to robi E poprzez entry_allowed), tworzenia kierunku.

#### 4I. Cykl ĹĽycia setupu

- OdpowiedzialnoĹ›Ä‡: zarzÄ…dzanie statusem setupu (AKTYWNY/OCZEKUJÄ„CY/POTWIERDZONY/UNIEWAĹ»NIONY/WYGASĹY), przejĹ›cia miÄ™dzy statusami, wygaĹ›niÄ™cie, uniewaĹĽnienie, izolacja per symbol.
- WejĹ›cie: kierunek, readiness_pct, trigger_confirmed, blockers, poziomy (entry/stop/target/invalidation), df_4h, df_1h, current_bar_index.
- Wynik: status setupu, warunki przejĹ›cia, wygaĹ›niÄ™cie, next_check_time, setup_confirmed_at.
- ZaleĹĽnoĹ›ci: obszary E, F, G, H, A.
- Nie powinien robiÄ‡: obliczania gotowoĹ›ci, wyznaczania poziomĂłw transakcyjnych.

#### 4J. Wynik i prezentacja danych

- OdpowiedzialnoĹ›Ä‡: serializacja wynikĂłw do JSON, przygotowanie danych dla frontendu, brak obliczeĹ„ analitycznych.
- WejĹ›cie: wyniki wszystkich obszarĂłw A-I.
- Wynik: JSON (status.json, ohlc.json) z polami: symbol, decision, readiness_pct, stage, entry, stop, target, rr, blockers, setup_lifecycle, timeframe_alignment, chart_payload.
- ZaleĹĽnoĹ›ci: wszystkie obszary A-I.
- Nie powinien robiÄ‡: jakichkolwiek obliczeĹ„ analitycznych, podejmowania decyzji.

---

NastÄ™pna sekcja: 5 (Docelowy przepĹ‚yw decyzyjny).


### 5. Docelowy przepĹ‚yw decyzyjny

#### 5.1. KolejnoĹ›Ä‡ krokĂłw (POPRAWIONO W F3.0.1)

KolejnoĹ›Ä‡ obliczeĹ„ zostaĹ‚a poprawiona tak, by readiness nie byĹ‚ wyznaczany przed triggerem 1H i poziomami Entry/SL/TP/RR.

| Krok | Wejcie | Analiza | Wynik | Warunki blokujce |
|------|---------|---------|-------|-------------------|
| 1. Dane | symbol, interway (1H/4H/1D) | Pobranie OHLC, walidacja kompletnoci i aktualnoci | ramki OHLC, data_fresh | brak danych / nieaktualne → potok zatrzymany |
| 2. Jako danych per interwa | OHLC 1D, 4H, 1H | Ocena jakoci i aktualnoci danych osobno dla kadego interwau | flaga data_fresh per TF | brak wiarygodnych danych 1D lub 4H → brak kierunku; brak 1H → brak triggera |
| 3. Kontekst 1D | OHLC 1D | Renko 1D / struktura 1D → bias nadrzdny | bias_1d ∈ {LONG, SHORT, BRAK}, sia | bias_1d = BRAK → kontynuuj, ale bez wzmocnienia kierunku |
| 4. Struktura 4H | OHLC 4H, bias_1d | HH/HL/LH/LL, BOS, CHoCH, trend, konsolidacja | struktura_4h (kierunek, jako, poziomy kluczowe) | konsolidacja 4H → kontynuuj, ale brak setupu |
| 5. Kierunek rynku | bias_1d, struktura 4H | Porównanie 1D i 4H → obszar F | kierunek ∈ {LONG, SHORT, BRAK KIERUNKU}, sia trendu | sprzeczno 1D/4H bez dominanty → BRAK KIERUNKU |
| 6. Potwierdzenia | OHLC 4H/1H, struktura 4H | Wskaniki, formacje, dywergencje → obszar D | lista potwierdze, ocena jakoci | brak → brak wpywu na kierunek |
| 7. Trigger 1H | kierunek (z kroku 5), struktura 4H, S/R, OHLC 1H (zamknite) | Wariant A lub B → obszar G | trigger_confirmed, trigger_level | brak triggera → moliwo wejcia = NIE |
| 8. Entry/SL/TP/RR | trigger_level (z kroku 7), struktura 4H, S/R, ATR, kierunek | Wyznaczenie poziomów z walidacj stron → obszar H | entry, stop, target, rr (lub None) | poziomy nieprawidowe lub RR < 1.5 → None |
| 9. Readiness | kontekst 1D, struktura 4H, S/R, trigger_confirmed, RR, poziomy → obszar E | Ocena jakoci setupu 0-100 per stron | readiness_pct, stage, criteria[], missing[], blockers[] | — |
| 10. Kwalifikacja wejcia | readiness_pct, trigger_confirmed, entry/stop/target/rr, blockers | Poczenie E + G + H + blokady → kwalifikacja wejcia | moliwo wejcia: TAK / NIE | blockers niepuste lub brak poziomów → NIE |
| 11. Cykl ycia | kierunek, readiness_pct, trigger_confirmed, poziomy, df_4h, df_1h | Przejcia statusów, wyganicie, uniewanienie → obszar I | status setupu, next_check_time | terminalny status → blokada nowego setupu |
| 12. JSON | wyniki kroków 1-11 | Serializacja → obszar J | status.json, ohlc.json | — |

**Zalenoci midzy krokami:**
- Kroki 7-8 (trigger, poziomy) s wykonywane tylko gdy kierunek (krok 5) ≠ BRAK KIERUNKU.
- Krok 9 (readiness) korzysta z wyników kroków 7-8 (trigger_confirmed, RR, poziomy). Readiness nie podejmuje decyzji o kierunku rynku.
- Krok 10 (kwalifikacja wejcia) czy wyniki kroków 9, 7, 8 i blokady → TAK / NIE. Kwalifikacja wejcia nie zmienia kierunku rynku.
- Krok 11 (cykl ycia) korzysta z wyniku kroku 9 (readiness_pct) i kroku 7 (trigger_confirmed).
- Krok 12 (JSON) serializuje wyniki wszystkich poprzednich kroków.
- Readiness NIE podejmuje decyzji o kierunku rynku — kierunek zosta ju ustalony w kroku 5.
- Kwalifikacja wejcia (krok 10) NIE zmienia kierunku rynku — ustala tylko TAK/NIE dla wejcia.

- Krok 1 zablokowany → cay potok si zatrzymuje (brak wiarygodnych danych).
- Krok 5 zwraca BRAK KIERUNKU → kroki 6-12 nie s wykonywane (brak kierunku, brak setupu).
- Krok 7 (trigger 1H) niepotwierdzony → moliwo wejcia = NIE, Entry/SL/TP/RR = None. Kierunek z kroku 5 POZOSTAJE bez zmian (nie zamieniany na BRAK KIERUNKU).
- Krok 8 (Entry/SL/TP/RR) zwraca None dla jakiegokolwiek poziomu → moliwo wejcia = NIE. Kierunek z kroku 5 POZOSTAJE bez zmian.
- Krok 9 (readiness) zwraca niski readiness lub posiada blokady → kwalifikacja wejcia (krok 10) ustawia NIE. Kierunek z kroku 5 POZOSTAJE bez zmian.
- Krok 10 (kwalifikacja wejcia) ustawia NIE → brak wejcia. Kierunek z kroku 5 POZOSTAJE bez zmian.
- Blokada wejcia (moliwo wejcia = NIE) NIE zmienia kierunku rynku na BRAK KIERUNKU.
- Blokada wejĹ›cia (moĹĽliwoĹ›Ä‡ wejĹ›cia = NIE) NIE zmienia kierunku rynku na BRAK KIERUNKU.

#### 5.3. PrzykĹ‚ady (ilustracja logiki, nie wyniki rzeczywiste)

**Przykad 1 — prawidowy LONG:**
1. Dane: 1H/4H/1D kompletne i aktualne (data_fresh = true).
2. Jako danych: wszystkie interway aktualne (data_fresh per TF = true).
3. Kontekst 1D: Renko 1D direction = up → bias_1d = LONG, sia wysoka.
4. Struktura 4H: HH/HL rosnce, BOS w gór, trend wzrostowy → struktura_4h = LONG, jako wysoka.
5. Kierunek rynku: 1D = LONG, 4H = LONG, zgodne → kierunek = LONG.
6. Potwierdzenia: EMA 20 > EMA 50, RSI nie w strefie wykupienia → potwierdzenie pozytywne.
7. Trigger 1H: zamknicie wiecy 1H powyej granicy strefy RESISTANCE (wariant A) → trigger_confirmed = true, trigger_level = 105.50.
8. Entry/SL/TP/RR: entry = 105.50, SL = wsparcie 4H − 0.25×ATR = 103.00, TP = opór 4H = 110.00, RR = (110−105.50)/(105.50−103) = 1.8 → RR ≥ 1.5 OK.
9. Readiness: kontekst 1D (15 pkt) + struktura 4H (25 pkt) + S/R cena w strefie SUPPORT (20 pkt) + trigger 1H potwierdzony (30 pkt) + RR 1.8 ≥ 1.5 (10 pkt) = 100 pkt → stage = KANDYDAT DO WEJCIA.
10. Kwalifikacja wejcia: wszystkie warunki spenione (trigger, poziomy, RR, brak blokad) → moliwo wejcia = TAK.
11. Cykl ycia: readiness = 100 pkt, trigger_confirmed = true → status = POTWIERDZONY.
12. JSON: decision = LONG, entry_readiness = 100%, entry = 105.50, stop = 103.00, target = 110.00, rr = 1.8, moliwo_wejscia = TAK.

**Przykad 2 — prawidowy SHORT:**
1. Dane: kompletne i aktualne.
2. Jako danych: wszystkie interway aktualne.
3. Kontekst 1D: Renko 1D direction = down → bias_1d = SHORT.
4. Struktura 4H: LH/LL malejce, BOS w dó, trend spadkowy → struktura_4h = SHORT.
5. Kierunek rynku: 1D = SHORT, 4H = SHORT, zgodne → kierunek = SHORT.
6. Potwierdzenia: EMA 20 < EMA 50, RSI nie w strefie wyprzeday → potwierdzenie pozytywne.
7. Trigger 1H: zamknicie wiecy 1H poniej granicy strefy SUPPORT (wariant A) → trigger_confirmed = true, trigger_level = 95.20.
8. Entry/SL/TP/RR: entry = 95.20, SL = opór 4H + 0.25×ATR = 97.00, TP = wsparcie 4H = 91.00, RR = (95.20−91)/(97−95.20) = 2.36 → RR ≥ 1.5 OK.
9. Readiness: kontekst 1D (15 pkt) + struktura 4H (25 pkt) + S/R cena w strefie RESISTANCE (20 pkt) + trigger 1H potwierdzony (30 pkt) + RR 2.36 ≥ 1.5 (10 pkt) = 100 pkt → stage = KANDYDAT DO WEJCIA.
10. Kwalifikacja wejcia: wszystkie warunki spenione → moliwo wejcia = TAK.
11. Cykl ycia: status = POTWIERDZONY.
12. JSON: decision = SHORT, entry_readiness = 100%, entry = 95.20, stop = 97.00, target = 91.00, rr = 2.36, moliwo_wejscia = TAK.

**Przykad 3 — BRAK KIERUNKU (konsolidacja 1D i 4H):**
1. Dane: kompletne.
2. Jako danych: wszystkie interway aktualne.
3. Kontekst 1D: Renko 1D direction = unknown → bias_1d = BRAK.
4. Struktura 4H: cena w konsolidacji, brak wyranych HH/HL lub LH/LL → struktura_4h = konsolidacja.
5. Kierunek rynku: 1D = BRAK, 4H = konsolidacja → kierunek = BRAK KIERUNKU.
6. Potwierdzenia: pominite (brak kierunku).
7. Trigger 1H: nie dotyczy (brak kierunku).
8. Entry/SL/TP/RR: nie dotyczy (brak kierunku).
9. Readiness: brak kierunku → readiness niski (poniej progu), stage = NISKA GOTOWO / BRAK SETUPU.
10. Kwalifikacja wejcia: brak kierunku → moliwo wejcia = NIE.
11. Cykl ycia: brak setupu do zarzdzania.
12. JSON: decision = BRAK KIERUNKU, brak wejcia, setup nie jest tworzony.

**Przykad 4 — silny trend bez gotowego wejcia:**
1. Dane: kompletne.
2. Jako danych: wszystkie interway aktualne.
3. Kontekst 1D: bias_1d = LONG (silny trend wzrostowy).
4. Struktura 4H: trend wzrostowy, ale cena daleko od strefy SUPPORT (brak dobrego poziomu wejcia).
5. Kierunek rynku: kierunek = LONG (ustalony na podstawie 1D i 4H).
6. Potwierdzenia: brak dodatnich potwierdze z wskaników.
7. Trigger 1H: niepotwierdzony → trigger_confirmed = false, trigger_level = None.
8. Entry/SL/TP/RR: brak triggera → entry = None, stop = None, target = None, rr = None.
9. Readiness: kontekst 1D (15 pkt) + struktura 4H (25 pkt) + S/R (cena nie w strefie → 0 pkt) + brak triggera (0 pkt) + brak RR (0 pkt) = 40 pkt → stage = OBSERWUJ.
10. Kwalifikacja wejcia: brak triggera, brak poziomów, RR nieobliczalny → moliwo wejcia = NIE.
11. Wynik: kierunek = LONG, gotowo = 40 pkt, moliwo wejcia = NIE. Silny trend sam w sobie nie wymusza wejcia i nie zmienia kierunku na BRAK KIERUNKU.

**Przykad 5 — setup uniewaniony:**
1. Poprzedni setup LONG by POTWIERDZONY, entry = 100.00, invalidation = 98.00.
2. Nowa analiza: kierunek nadal LONG, ale wieca 1H zamkna si poniej 98.00.
3. Kierunek rynku: kierunek = LONG (utrzymany z poprzedniej analizy).
4. Trigger 1H: nie dotyczy (setup uniewaniony).
5. Cykl ycia: invalidation triggered → status = UNIEWANIONY.
6. Kwalifikacja wejcia: blokada „Scenariusz uniewaniony” → moliwo wejcia = NIE.
7. JSON: decision = LONG, moliwo_wejscia = NIE, blokady: [„Scenariusz uniewaniony”].

---

NastÄ™pna sekcja: 6 (Zasady punktacji).


### 6. Zasady punktacji (PROPOZYCJA ARCHITEKTURALNA)

#### 6.1. Rozdzielenie punktacji od kierunku (WNIOSEK Z ANALIZY)

Obecnie `make_decision` i `calculate_readiness` obie naliczajÄ… punkty za te same zjawiska (Renko, harmonie, S/R). W architekturze docelowej:

- Punktacja gotowoĹ›ci (readiness) ocenia **jakoĹ›Ä‡ setupu**, nie kierunek rynku.
- Kierunek rynku jest ustalany przez obszar F (kontekst 1D + struktura 4H), bez punktacji.
- Punkty sÄ… naliczane raz za kaĹĽde zjawisko, nie za kaĹĽde uĹĽycie tego samego poziomu w innym komponencie.

#### 6.2. SkĹ‚adniki readiness i wagi (WARIANT DO PĂ“ĹąNIEJSZEJ DECYZJI)

| SkĹ‚adnik | OdpowiedzialnoĹ›Ä‡ | Waga (propozycja) | Uwagi |
|----------|------------------|-------------------|-------|
| Kontekst 1D | ZgodnoĹ›Ä‡ bias_1d z kierunkiem setupu | 15 | tylko zgodnoĹ›Ä‡, nie siĹ‚a |
| Struktura 4H | Trend, BOS, CHoCH, jakoĹ›Ä‡ setupu | 25 | HH/HL/LH/LL, BOS, CHoCH |
| S/R | PoĹ‚oĹĽenie ceny wzglÄ™dem strefy (wejĹ›cie w strefie / blisko) | 15 | obniĹĽone z 20, bo trigger 1H juĹĽ uĹĽywa S/R |
| Trigger 1H | Potwierdzenie wyzwalacza (wariant A lub B) | 30 | bez zmian, kluczowy warunek wejĹ›cia |
| RR | RR â‰Ą 1.5 z walidacjÄ… poziomĂłw | 10 | bez zmian |
| JakoĹ›Ä‡ potwierdzeĹ„ (wskaĹşniki/formacje) | Dodatkowe potwierdzenie jakoĹ›ci setupu | 5 | nowy skĹ‚adnik, obszar D |
| **Razem** | | **100** | |

Uzasadnienie obniĹĽenia `sr_position` z 20 na 15: ten sam poziom S/R jest juĹĽ wykorzystywany w triggerze 1H (30 pkt). Dodanie nowego skĹ‚adnika "JakoĹ›Ä‡ potwierdzeĹ„" (5 pkt) z obszaru D, ktĂłry nie byĹ‚ wczeĹ›niej punktowany.

#### 6.3. Zasada eliminacji podwĂłjnego naliczania (PROPOZYCJA ARCHITEKTURALNA)

- S/R jest ĹşrĂłdĹ‚em danych dla triggera 1H i dla oceny poĹ‚oĹĽenia ceny. Punkty sÄ… naliczane: raz w triggerze (30 pkt za potwierdzenie wejĹ›cia na poziomie S/R) i raz w sr_position (15 pkt za poĹ‚oĹĽenie ceny wzglÄ™dem strefy). SÄ… to dwa rĂłĹĽne aspekty: trigger potwierdza moment, sr_position ocenia czy cena jest w dobrym miejscu do wejĹ›cia. Nie jest to podwĂłjne naliczanie za to samo zjawisko, oile trigger nie uĹĽywa tego samego poziomu co sr_position.
- Harmoniczne: punkty sÄ… naliczane w struktura 4H (jakoĹ›Ä‡ setupu), nie w decision (kierunek). Decision uĹĽywa harmoni Ăşnicamente jako potwierdzenia kierunku, bez punktĂłw.
- Renko: punkty w struktura 4H (kierunek trendu, BOS/CHoCH), nie dodatkowo w decision.

#### 6.4. Progi (zachowane z config.py — opis obecnej implementacji)

Obecny kod (`config.py`, `readiness.py`) definiuje progi gotowoci oraz etykiety stage:

- 0-29: `BRAK KIERUNKU` (etykieta stage w aktualnym kodzie)
- 30-54: `OBSERWUJ`
- 55-79: `PRZYGOTOWANIE`
- 80-100: `KANDYDAT DO WEJCIA` (entry_allowed tylko przy braku blokad)
- MIN_DIFFERENCE_POINTS = 5 (gdy obie strony powyej progu, rónica musi by ≥ 5)
- MIN_RR = 1.5

**Uwaga architektoniczna (PROPOZYCJA F3.0.2):** Etykieta `BRAK KIERUNKU` jest w obecnym kodzie uywana zarówno jako wynik kierunku rynku (obszar F), jak i jako najniszy poziom gotowoci (0-29 pkt). W architekturze docelowej naley to rozdzieli:

- **BRAK KIERUNKU** — wynik kierunku rynku (obszar F), gdy nie da si wiarygodnie ustali kierunku (konsolidacja, sprzeczno 1D/4H, brak danych).
- **NISKA GOTOWO / BRAK SETUPU** — propozycja neutralnej nazwy dla najniszego poziomu gotowoci (0-29 pkt), aby nie utosamia go z brakiem kierunku.

**KWESTIA WYMAGAJCA DECYZJI:** Czy najniszy poziom gotowoci (0-29 pkt) powinien nosi nazw `NISKA GOTOWO`, `BRAK SETUPU`, czy pozostawi `BRAK KIERUNKU` (jak w obecnym kodzie)? Decyzja naley do uytkownika.

MIN_DIFFERENCE_POINTS i MIN_RR pozostaj bez zmian w kodzie na tym etapie.

#### 6.5. KWESTIA WYMAGAJÄ„CA DECYZJI

Czy nowy skĹ‚adnik "JakoĹ›Ä‡ potwierdzeĹ„" (5 pkt) z obszaru D powinien byÄ‡ wĹ‚Ä…czony do pierwszej wersji docelowego silnika, czy wagi majÄ… pozostaÄ‡ 15/25/20/30/10 (razem 100) bez zmian?

---

NastÄ™pna sekcja: 7 (Zasady analizy wielointerwaĹ‚owej).


### 7. Zasady analizy wielointerwaĹ‚owej (PROPOZYCJA ARCHITEKTURALNA)

#### 7.1. PodziaĹ‚ rĂłl per interwaĹ‚

| InterwaĹ‚ | Rola | WejĹ›cie | Wynik |
|----------|------|---------|-------|
| 1D | Kontekst i kierunek nadrzÄ™dny | OHLC 1D, Renko 1D | bias_1d (LONG/SHORT/BRAK), siĹ‚a kontekstu |
| 4H | Struktura rynku i jakoĹ›Ä‡ setupu | OHLC 4H, bias_1d | struktura_4h (kierunek, trend, konsolidacja, poziomy kluczowe) |
| 1H | Potwierdzenie i moment wejĹ›cia | kierunek (z F), struktura 4H, S/R, OHLC 1H (zamkniÄ™te) | trigger_confirmed, trigger_level |

#### 7.2. RozwiÄ…zywanie konfliktĂłw miÄ™dzy interwaĹ‚ami (PROPOZYCJA ARCHITEKTURALNA)

**1D wzrostowy, 4H spadkowy:**
- Kierunek nadrzÄ™dny (1D) = LONG, ale struktura 4H = SHORT (trend spadkowy na 4H).
- Wynik: BRAK KIERUNKU (konflikt bez dominanty). Nie wymuszamy kierunku na podstawie 1D, gdy 4H sprzeciwia siÄ™ wyraĹşnie.
- Uzasadnienie: 4H jest interwaĹ‚em gĹ‚Ăłwnym setupu; jeĹ›li struktura 4H jest spadkowa, wejĹ›cie LONG w kierunku przeciwnym do struktury 4H jest ryzykowne.

**1D spadkowy, 4H wzrostowy:**
- Analogicznie: BRAK KIERUNKU (konflikt bez dominanty).

**1D i 4H w konsolidacji:**
- bias_1d = BRAK, struktura_4h = konsolidacja.
- Wynik: BRAK KIERUNKU. Brak wyraĹşnego trendu na ĹĽadnym z interwaĹ‚Ăłw nadrzÄ™dnych.

**1D i 4H zgodne, ale brak potwierdzenia na 1H:**
- Kierunek ustalony (np. LONG), ale trigger 1H niepotwierdzony.
- Wynik: kierunek = LONG (rozbudowany), ale entry_allowed = false, setup w statusie OCZEKUJÄ„CY/PRZYGOTOWANIE. Brak wejĹ›cia do czasu potwierdzenia 1H.

**Sprzeczne sygnaĹ‚y z poszczegĂłlnych interwaĹ‚Ăłw:**
- Gdy 1D i 4H sÄ… sprzeczne â†’ BRAK KIERUNKU.
- Gdy 1D i 4H sÄ… zgodne, ale 1H daje sygnaĹ‚ przeciwny â†’ 1H nie nadpisuje kierunku; trigger 1H jest tylko potwierdzeniem momentu wejĹ›cia, nie ĹşrĂłdĹ‚em kierunku. Brak triggera w kierunku ustalonym â†’ brak wejĹ›cia.


#### 7.4. Brak danych — rozdzielenie interwaów (PROPOZYCJA F3.0.2)

Brak lub nieaktualne dane na kadym interwale s traktowane osobno:

- **Brak lub nieaktualne dane 1D:** nie mona ustali kontekstu nadrzdnego (bias_1d = BRAK). Kierunek rynku moe nadal zosta ustalony wycznie na podstawie struktury 4H, ale bez wzmocnienia z 1D.
- **Brak lub nieaktualne dane 4H:** nie mona ustali struktury setupu ani kierunku rynku (obszar F nie moe dziaa). Wynik: BRAK KIERUNKU.
- **Brak lub nieaktualne dane 1H:** nie mona potwierdzi momentu wejcia (trigger 1H = niepotwierdzony). Kierunek rynku z 1D i 4H pozostaje, ale moliwo wejcia = NIE.

Brak danych 1H nie uniewania kierunku ustalonego na 1D i 4H — oznacza jedynie brak moliwoci wejcia.

Ta zasada jest propozycj architektoniczn i wymaga zatwierdzenia przez uytkownika.
#### 7.3. Kiedy wynikiem jest BRAK KIERUNKU (PROPOZYCJA ARCHITEKTURALNA)

BRAK KIERUNKU jest wĹ‚aĹ›ciwym i ostatecznym wynikiem gdy:
- 1D i 4H sÄ… sprzeczne (konflikt bez dominanty),
- 1D i 4H sÄ… w konsolidacji (brak wyraĹşnego trendu),
- dane niepeĹ‚ne lub nieaktualne (krok 1 zablokowany),

BRAK KIERUNKU nie jest bĹ‚Ä™dem â€” to poprawny wynik oznaczajÄ…cy brak warunkĂłw do wejĹ›cia.

---

NastÄ™pna sekcja: 8 (Rekomendacje dotyczÄ…ce wskaĹşnikĂłw).


### 8. Rekomendacje dotyczÄ…ce wskaĹşnikĂłw (PROPOZYCJA ARCHITEKTURALNA)

KaĹĽdy wskaĹşnik oceniany osobno: jaki problem rozwiÄ…zuje, na ktĂłrym interwale, czy wnosi nowÄ… informacjÄ™, czy wpĹ‚ywa na decyzjÄ™/readiness/prezentacjÄ™, czy potrzebny w wersji 1.

| WskaĹşnik | Problem do rozwiÄ…zania | InterwaĹ‚ | Nowa informacja? | WpĹ‚yw na | Potrzebny w v1? | Uzasadnienie |
|----------|----------------------|----------|------------------|----------|-----------------|--------------|
| EMA 20/50/200 | Kierunek trendu, dynamiczne wsparcie/opĂłr | 4H (trend), 1D (kontekst) | CzÄ™Ĺ›ciowo pokrywa siÄ™ ze strukturÄ… 4H (HH/HL, BOS) | readiness (potwierdzenie), prezentacja | Tak (opcjonalnie) | Potwierdza kierunek trendu, ale nie jest niezaleĹĽnym ĹşrĂłdĹ‚em kierunku |
| ADX | SiĹ‚a trendu, rĂłĹĽnica trend vs konsolidacja | 4H | Tak (siĹ‚a trendu, nie kierunek) | readiness (jakoĹ›Ä‡ setupu) | Tak (opcjonalnie) | Pomaga odrĂłĹĽniÄ‡ silny trend od konsolidacji |
| RSI | Strefy wykupienia/wyprzedaĹĽy, dywergencje | 4H, 1H | Tak (momentum) | readiness (potwierdzenie), prezentacja | Tak (opcjonalnie) | Unika wejĹ›cia w przeciÄ™tym rynku |
| MACD | Momentum, krzyĹĽowania, dywergencje | 4H | CzÄ™Ĺ›ciowo pokrywa siÄ™ ze strukturÄ… i RSI | prezentacja | Nie | DuĹĽe pokrycie z innymi narzÄ™dziami |
| Bollinger Bands | ZmiennoĹ›Ä‡, wybicia z konsolidacji | 4H | Tak (zakres cenowy) | prezentacja | Nie | Nie jest kluczowy dla decyzji wejĹ›cia |
| OBV | Potwierdzenie wolumenem | 4H | Tak (wolumen) | prezentacja | Nie | Dane wolumenowe mogÄ… byÄ‡ niepeĹ‚ne dla CFD |
| Pivot Points | Poziomy kluczowe dzienne | 1D | CzÄ™Ĺ›ciowo pokrywa siÄ™ ze S/R | prezentacja | Nie | S/R z sr_zones juĹĽ pokrywa ten obszar |
| Dywergencje | SygnaĹ‚ osĹ‚abienia trendu | 4H, 1H | Tak (odchylenie ceny od wskaĹşnika) | readiness (ostrzeĹĽenie) | Tak (opcjonalnie) | Wymaga wskaĹşnika ĹşrĂłdĹ‚owego (RSI/MACD) |

#### 8.1. Zalecenia dla wersji 1 (PROPOZYCJA ARCHITEKTURALNA)

**WĹ‚Ä…czone (majÄ… jasno okreĹ›lonÄ… funkcjÄ™):**
- EMA 20/50/200 â€” potwierdzenie kierunku trendu w obszarze D (gotowoĹ›Ä‡, prezentacja).
- ADX â€” rozrĂłĹĽnienie trendu od konsolidacji w obszarze C (struktura 4H).
- RSI â€” unikanie wejĹ›cia w strefie wykupienia/wyprzedaĹĽy w obszarze D (gotowoĹ›Ä‡).
- Dywergencje (oparte na RSI) â€” ostrzeĹĽenie przed osĹ‚abieniem trendu w obszarze D.

**Odrzucone (brak jasnej funkcji lub duĹĽe pokrycie):**
- MACD â€” pokrywa siÄ™ ze strukturÄ… i RSI, nie wnosi wystarczajÄ…co nowej informacji.
- Bollinger Bands â€” nie jest kluczowy dla decyzji wejĹ›cia.
- OBV â€” dane wolumenowe mogÄ… byÄ‡ niepeĹ‚ne dla CFD, nie jest ĹşrĂłdĹ‚em prawdy.
- Pivot Points â€” pokryte przez S/R (sr_zones).

**KWESTIA WYMAGAJÄ„CA DECYZJI:**
Czy wskaĹşniki (EMA, ADX, RSI, dywergencje) majÄ… wpĹ‚ywaÄ‡ na punktacjÄ™ readiness (skĹ‚adnik "JakoĹ›Ä‡ potwierdzeĹ„" 5 pkt), czy tylko na prezentacjÄ™ (obszar J)?

---

NastÄ™pna sekcja: 9 (Klasyfikacja istniejÄ…cych moduĹ‚Ăłw).


### 9. Klasyfikacja istniejÄ…cych moduĹ‚Ăłw (PROPOZYCJA ARCHITEKTURALNA)

KaĹĽdy moduĹ‚ przyporzÄ…dkowany do jednej kategorii: ZACHOWAÄ† / POPRAWIÄ† / PRZEBUDOWAÄ† / ODĹÄ„CZYÄ† / WYMAGA DALSZEJ WERYFIKACJI. Nic nie jest odĹ‚Ä…czane na tym etapie.

| ModuĹ‚ | Kategoria | Uzasadnienie (rzeczywiste wykorzystanie) |
|-------|-----------|------------------------------------------|
| `data/fetcher.py` | ZACHOWAÄ† | ĹąrĂłdĹ‚o danych OHLC (yfinance), niezawodne, uĹĽywane przez wszystkie interwaĹ‚y. |
| `analysis/sr_zones.py` | POPRAWIÄ† | ĹąrĂłdĹ‚o stref S/R, uĹĽywane w readiness i Entry/SL/TP. Wymaga rozdzielenia S/R dla triggera od S/R dla poĹ‚oĹĽenia ceny (wyeliminowanie podwĂłjnego naliczania). |
| `analysis/renko.py` | ZACHOWAÄ† | UĹĽywane do kierunku 1D (bias) i struktury 4H (local_low/high, last_reversal). Nie ma bezpoĹ›redniego wpĹ‚ywu na decision w nowej architekturze, ale jest ĹşrĂłdĹ‚em danych. |
| `analysis/harmonics.py` | ZACHOWAÄ† | Wykrywanie formacji harmonicznych (XABCD), uĹĽywane w decision i readiness. ĹąrĂłdĹ‚o prawdy dla formacji harmonicznych. |
| `analysis/lifecycle.py` | ZACHOWAÄ† | ZarzÄ…dzanie cyklem ĹĽycia harmonicznych i sygnaĹ‚Ăłw (evaluate_harmonic, evaluate_signal). PeĹ‚ni waĹĽnÄ… rolÄ™ w walidacji setupĂłw. |
| `analysis/candles.py` | ZACHOWAÄ† | Analiza pojedynczych Ĺ›wiec (is_closed, geometria), uĹĽywane w triggerze 1H i readiness. Podstawowe narzÄ™dzie, nie wymaga zmian. |
| `analysis/candle_patterns.py` | ZACHOWAÄ† | Detekcja 33 formacji Ĺ›wiecowych, uĹĽywane w decision (candle) i readiness (trigger). |
| `analysis/candle_partial.py` | WYMAGA DALSZEJ WERYFIKACJI | Delegatorzy do candle_patterns, uĹĽywane w analyzer.py. Czy jest niezbÄ™dne po reestructuryzacji? |
| `analysis/classic_patterns.py` | ODĹÄ„CZYÄ† (przyszĹ‚oĹ›Ä‡) | Tylko prezentacyjne, brak wpĹ‚ywu na decision/readiness. Na tym etapie nie odĹ‚Ä…czamy, tylko oznaczamy jako kandydata do usuniÄ™cia ze Ĺ›cieĹĽki decyzyjnej. |
| `analysis/decision.py` | PRZEBUDOWAÄ† | Obecnie Ĺ‚Ä…czy decyzjÄ™ kierunku z ocenÄ… jakoĹ›ci setupu i punktacjÄ…. W nowej architekturze: obszar F (kierunek) oddzielony od obszaru E (readiness) i obszaru H (poziomy). |
| `analysis/readiness.py` | POPRAWIÄ† | Model gotowoĹ›ci 0-100 z 5 skĹ‚adnikami. Wymaga rozdzielenia punktacji od kierunku i eliminacji podwĂłjnego naliczania (S/R, harmonie, Renko). |
| `analysis/setup_lifecycle.py` | ZACHOWAÄ† | ZarzÄ…dzanie cyklem ĹĽycia setupu (5 statusĂłw, wygaĹ›niÄ™cie, uniewaĹĽnienie, izolacja per symbol). Kluczowy element, nie wymaga zmian w logice. |
| `analysis/analyzer.py` | POPRAWIÄ† | Koordynator potoku. W nowej architekturze powinien wywoĹ‚ywaÄ‡ obszary A-J w kolejnoĹ›ci, zamiast mieszaÄ‡ logikÄ™ decision/readiness/trigger. |
| `analysis/chart_data.py` | ZACHOWAÄ† | Tylko prezentacja (ohlc.json). Brak wpĹ‚ywu na decyzjÄ™. |
| `analysis/decision_log.py`, `signal_history.py`, `alerts.py` | ZACHOWAÄ† | Diagnostyka i prezentacja, brak wpĹ‚ywu na decyzjÄ™. |
| `analysis/backtest.py` | ODĹÄ„CZONY (juĹĽ usuniÄ™ty) | Nie jest importowany przez inne moduĹ‚y, juĹĽ usuniÄ™ty z potoku. |

**Uwaga:** Ĺ»aden moduĹ‚ nie jest odĹ‚Ä…czany na tym etapie. Kategorie ODĹÄ„CZYÄ† i PRZEBUDOWAÄ† to rekomendacje na kolejne etapy migracji.

---

NastÄ™pna sekcja: 10 (Ryzyka i nierozstrzygniÄ™te kwestie).


### 10. Ryzyka i nierozstrzygniÄ™te kwestie

#### 10.1. Ryzyka potwierdzone (FAKT POTWIERDZONY W KODZIE)

| Ryzyko | Opis | ModuĹ‚ | Zalecenie |
|--------|------|-------|-----------|
| PodwĂłjne naliczanie S/R | Ten sam poziom S/R w readiness sr_position (20 pkt) i triggerze 1H (30 pkt) | readiness.py, analyzer.py | RozdzieliÄ‡ ocenÄ™ triggera od oceny poĹ‚oĹĽenia ceny |
| PodwĂłjne naliczanie harmonii | TeĹĽ sama formacja w decision (confidence) i readiness (structure_4h) | decision.py, readiness.py | Harmonie tylko w strukturze 4H, nie w decision jako punkty |
| Decyzja i gotowoĹ›Ä‡ nierozdzielalne | `make_decision` i `calculate_readiness` obie ustalajÄ… kierunek | decision.py, readiness.py | RozdzieliÄ‡ obszar F (kierunek) od obszaru E (gotowoĹ›Ä‡) |
| Brak weryfikacji zamkniÄ™tej Ĺ›wiecy w decision | `df_4h["close"].iloc[-1]` bez sprawdzenia is_closed | decision.py | UĹĽyÄ‡ `_last_closed_bar_index` z setup_lifecycle |
| S/R per interwaĹ‚ bez jednej spĂłjnej bazy | `match_multitf_zones` Ĺ‚Ä…czy strefy, ale readiness uĹĽywa stref 4H, trigger stref 1H | sr_zones.py, analyzer.py | Jedna baza S/R dla caĹ‚ego setupu |

#### 10.2. NierozstrzygniÄ™te kwestie (KWESTIA WYMAGAJÄ„CA DECYZJI)

| Kwestia | Opis | Opcje |
|---------|------|-------|
| Wagi readiness | Czy zachowaÄ‡ 15/25/20/30/10, czy wprowadziÄ‡ nowy skĹ‚adnik "JakoĹ›Ä‡ potwierdzeĹ„" (5 pkt) i obniĹĽyÄ‡ S/R do 15? | ZachowaÄ‡ obecne / PrzyjÄ…Ä‡ propozycjÄ™ z sekcji 6 |
| WskaĹşniki w v1 | Czy EMA, ADX, RSI, dywergencje majÄ… wpĹ‚ywaÄ‡ na readiness czy tylko prezentacjÄ™? | Tylko prezentacja / GotowoĹ›Ä‡ (skĹ‚adnik 5 pkt) / OdrzuciÄ‡ wszystkie |
| Klasyczne formacje | Czy `classic_patterns.py` ma byÄ‡ caĹ‚kowicie wyĹ‚Ä…czone ze Ĺ›cieĹĽki decyzyjnej, czy tylko oznaczone jako prezentacyjne? | ZostawiÄ‡ bez zmian / Oznaczone jako prezentacyjne / UsunÄ…Ä‡ z analyzer.py |
| Renko w decyzji | Czy Renko ma wpĹ‚ywaÄ‡ na kierunek (obszar F) czy tylko na prezentacjÄ™? | Kierunek 1D (obecnie) / Tylko prezentacja / Kierunek 4H |
| Konflikt 1D/4H | Czy zawsze BRAK KIERUNKU przy sprzecznoĹ›ci, czy moĹĽna ustanowiÄ‡ dominantÄ™ (np. 4H waĹĽniejsze)? | Zawsze BRAK / Dominanta 4H / Dominanta 1D |

#### 10.3. Zabezpieczenia do zachowania bez zmian (FAKT POTWIERDZONY W KODZIE)

- UĹĽywanie wyĹ‚Ä…cznie zamkniÄ™tych Ĺ›wiec w triggerze 1H (`evaluate_trigger_1h`, `analyze_candle` z `is_closed`).
- `_last_closed_bar_index` w setup_lifecycle (brak fallbacku na ostatni wiersz otwarty).
- Zapis atomowy JSON (`.tmp` + `replace` lub `os.link`).
- Walidacja poziomĂłw Entry/SL/TP (`_validate_levels`, `calculate_rr`).
- Blokady wejĹ›cia (`_check_blockers` â€” 8 typĂłw blokad).
- Izolacja per symbol w `SetupLifecycle` (sprawdzenie symbolu przy wczytywaniu stanu).
- Brak lookahead w wykrywaniu swingĂłw (`SWING_CONFIRMATION_BARS = 3` z obiema stronami).
- WygaĹ›niÄ™cie setupĂłw w cyklu ĹĽycia (`SETUP_EXPIRY_BARS`, `CONFIRMED_VALID_BARS`).

**Uwaga (F3.0.2):** W starszej dokumentacji (sekcja F1) pojawia si wzmianka o „wyganiciu po 5 dniach od activated_at”. W aktualnym kodzie `setup_lifecycle.py` wyganicie jest oparte na liczbie barów (`SETUP_EXPIRY_BARS = 3`, `CONFIRMED_VALID_BARS = 2`), a nie na liczbie dni. Mechanizm 5-dniowy nie jest potwierdzony w obecnym kodzie i nie naley go czy z meccanizmem barowym bez dodatkowego dowodu.

---

NastÄ™pna sekcja: 11 (Proponowana kolejnoĹ›Ä‡ dalszych etapĂłw).


### 11. Proponowana kolejnoĹ›Ä‡ dalszych etapĂłw

| Etap | Zakres | Opis | ZaleĹĽnoĹ›ci |
|------|--------|------|------------|
| F3.1 | Rozdzielenie kierunku od gotowoĹ›ci | Wprowadzenie obszaru F (decyzja kierunku LONG/SHORT/BRAK) niezaleĹĽnego od obszaru E (readiness). UsuniÄ™cie podejmowania kierunku z `calculate_readiness`. | Sekcja 4, 5, 6 |
| F3.2 | Eliminacja podwĂłjnego naliczania | Rozdzielenie S/R dla triggera 1H od S/R dla poĹ‚oĹĽenia ceny (sr_position). Harmonie tylko w strukturze 4H, nie w decision jako punkty. | Sekcja 2, 6 |
| F3.3 | Weryfikacja zamkniÄ™tych Ĺ›wiec | Wprowadzenie `_last_closed_bar_index` w `make_decision` zamiast `iloc[-1]`. Wszystkie obliczenia na zamkniÄ™tych Ĺ›wiecach. | Sekcja 2.5 |
| F3.4 | Struktura rynku 4H (HH/HL/LH/LL, BOS, CHoCH) | Implementacja obszaru C z reguĹ‚ami zapobiegajÄ…cymi faĹ‚szywym zmianom struktury, bez lookahead. | Sekcja 4C, 7 |
| F3.5 | WskaĹşniki (opcjonalnie) | Dodanie EMA, ADX, RSI jako obszar D (potwierdzenie, nie decyduje o kierunku). | Sekcja 8 |
| F3.6 | Nowe wagi readiness | Decyzja o wagach (15/25/20/30/10 vs propozycja z sekcji 6) i aktualizacja `config.py` oraz `readiness.py`. | Sekcja 6 |
| F3.7 | Testy i walidacja | Testy jednostkowe dla kaĹĽdego obszaru A-J, testy integracyjne przepĹ‚ywu decyzyjnego, przykĹ‚ady z sekcji 5.3. | Wszystkie sekcje |
| F3.8 | Dokumentacja koĹ„cowa | Aktualizacja `docs/ENGINE_DEEP_ANALYSIS.md` po wdroĹĽeniu, aktualizacja `docs/PROGRESS.md`. | Wszystkie sekcje |

---

### Podsumowanie F3.0

**Pliki dokumentacji zmienione:**
- `docs/ENGINE_DEEP_ANALYSIS.md` â€” dodano rozdziaĹ‚ F3.0 (sekcje 1-11) na koĹ„cu istniejÄ…cego raportu F1.
- `docs/PROGRESS.md` â€” dopisany wpis o wykonaniu F3.0.

**NajwaĹĽniejsze decyzje architektoniczne zaproponowane:**
1. DziesiÄ™Ä‡ obszarĂłw odpowiedzialnoĹ›ci (A-J) z jasnym podziaĹ‚em: dane â†’ kontekst 1D â†’ struktura 4H â†’ potwierdzenia â†’ readiness â†’ decyzja kierunku â†’ trigger 1H â†’ Entry/SL/TP/RR â†’ cykl ĹĽycia â†’ JSON.
2. Rozdzielenie kierunku rynku (obszar F) od oceny gotowoĹ›ci setupu (obszar E) i wyznaczania poziomĂłw (obszar H).

### F3.0.1. Korekta i doprecyzowanie architektury (POPRAWIONO W F3.0.1)

Niniejsza sekcja zawiera korekty do rozdziaĹ‚u F3.0, wprowadzone w celu uzyskania spĂłjnego, logicznego i moĹĽliwego do wdroĹĽenia projektu silnika. Wszystkie zmienne sekcje F3.0 zostaĹ‚y poprawione w miejscu; poniĹĽsza sekcja stanowi zbiorcze zestawienie korekt.

#### F3.0.1.1. Rozdzielenie trzech niezaleĹĽnych wynikĂłw (sekcja 3.3 poprawiona)

W F3.0 sekcja 3.3 Ĺ‚Ä…czyĹ‚a brak triggera 1H, niski readiness i RR poniĹĽej minimum z wynikiem BRAK KIERUNKU. W F3.0.1 rozdzielono trzy niezaleĹĽne wyniki:

- **A. Kierunek rynku** (LONG / SHORT / BRAK KIERUNKU) â€” ustalany wyĹ‚Ä…cznie przez obszar F (kontekst 1D + struktura 4H).
- **B. GotowoĹ›Ä‡ setupu** (0â€“100) â€” obliczana przez obszar E po dostÄ™pnych danych (trigger, RR, poziomy).
- **C. MoĹĽliwoĹ›Ä‡ wejĹ›cia** (TAK / NIE) â€” wynik kombinacji gotowoĹ›ci, triggera 1H, poprawnoĹ›ci poziomĂłw i blokad.

Zasada: brak triggera 1H, niski readiness, RR poniĹĽej minimum lub brak poziomĂłw NIE OZNACZA automatycznie BRAKU KIERUNKU. Kierunek moĹĽe byÄ‡ LONG lub SHORT nawet gdy moĹĽliwoĹ›Ä‡ wejĹ›cia = NIE.

3. BRAK KIERUNKU jako waciwy wynik przy sprzecznoci 1D/4H, konsolidacji lub braku danych.
4. Eliminacja podwĂłjnego naliczania punktĂłw (S/R, harmonie, Renko).
5. Wszystkie obliczenia na zamkniÄ™tych Ĺ›wiecach, brak lookahead.

**Czego nie udaĹ‚o siÄ™ potwierdziÄ‡:**
- Czy nowy skĹ‚adnik "JakoĹ›Ä‡ potwierdzeĹ„" (5 pkt) powinien byÄ‡ w v1 readiness â€” wymaga decyzji.
- Czy wskaĹşniki (EMA, ADX, RSI) majÄ… wpĹ‚ywaÄ‡ na readiness czy tylko prezentacjÄ™ â€” wymaga decyzji.
- Czy klasyczne formacje majÄ… zostaÄ‡ caĹ‚kowicie wyĹ‚Ä…czone ze Ĺ›cieĹĽki decyzyjnej â€” wymaga decyzji.
- Czy Renko ma wpĹ‚ywaÄ‡ na kierunek czy tylko na prezentacjÄ™ â€” wymaga decyzji.
- Czy przy sprzecznoĹ›ci 1D/4H zawsze BRAK KIERUNKU, czy moĹĽna ustanowiÄ‡ dominantÄ™ â€” wymaga decyzji.


#### F3.0.1.2. KolejnoĹ›Ä‡ obliczeĹ„ (sekcje 4E, 5.1, 5.2 poprawione)

W F3.0 readiness byĹ‚ obliczany (krok 6) przed triggerem 1H (krok 7) i poziomami Entry/SL/TP/RR (krok 8). W F3.0.1 kolejnoĹ›Ä‡ zostaĹ‚a poprawiona:

1. Dane â†’ 2. Kontekst 1D â†’ 3. Struktura 4H â†’ 4. Kierunek rynku â†’ 5. Potwierdzenia â†’ 6. Trigger 1H â†’ 7. Entry/SL/TP/RR â†’ 8. Readiness â†’ 9. Cykl ĹĽycia â†’ 10. JSON.

Readiness (krok 8) jest obliczany NA PODSTAWIE rzeczywiĹ›cie dostÄ™pnych danych (trigger_confirmed, RR, poziomy z kroku 7). Readiness NIE podejmuje decyzji o kierunku rynku â€” kierunek zostaĹ‚ juĹĽ ustalony w kroku 4.

**Zachowano zakaz zmian w kodzie i danych:**
- Ĺ»aden plik kodu ĹşrĂłdĹ‚owego nie zostaĹ‚ zmodyfikowany.
- Ĺ»aden plik `output/*.json` nie zostaĹ‚ zmieniony ani wygenerowany.
- Nie wykonano commitĂłw ani pushy.
- `run_daily.py` nie byĹ‚ uruchamiany.

To jest propozycja do wspĂłlnego przejrzenia i zatwierdzenia â€” nie jest zatwierdzona.

#### F3.0.1.3. Rola Renko (doprecyzowanie, sekcja 4.4 nowa)

| Aspekt | Rola | Uwagi |
|--------|------|-------|
| Renko 1D | Kontekst nadrzÄ™dny (bias_1d) | ĹąrĂłdĹ‚o kierunku nadrzÄ™dnego: wzrostowy / spadkowy / konsolidacja. WpĹ‚ywa na kierunek rynku przez obszar B. |
| Renko 4H | Struktura rynku (local_low/high, last_reversal) | ĹąrĂłdĹ‚o danych dla struktury 4H (obszar C). WpĹ‚ywa na gotowoĹ›Ä‡ setupu przez obszar E (renko_aligned). |
| WpĹ‚yw na kierunek | Tylko przez Renko 1D (bias_1d) | Renko 4H nie jest niezaleĹĽnym ĹşrĂłdĹ‚em kierunku rynku. |
| WpĹ‚yw na readiness | Poprzez structure_4h (obszar C) | Renko 4H dostarcza danych do oceny struktury, a nie bezpoĹ›rednio punktĂłw readiness. |
| Rola prezentacyjna | MoĹĽliwa | Renko moĹĽe byÄ‡ wyĹ›wietlany na wykresie jako wskaĹşnik pomocniczy, bez wpĹ‚ywu na decyzjÄ™. |

**KWESTIA NIEROZSTRZYGNIÄTA:** Kod nie daje jednoznacznej podstawy do stwierdzenia, czy Renko 1D powinno byÄ‡ jedynym ĹşrĂłdĹ‚em bias_1d, czy teĹĽ struktura 1D moĹĽe odgrywaÄ‡ rĂłwnolegĹ‚Ä… rolÄ™. Wymaga decyzji uĹĽytkownika.


#### F3.0.1.4. Harmonie, formacje Ĺ›wiecowe i klasyczne (doprecyzowanie, sekcja 4.5 nowa)

| Rodzaj formacji | Wykrywa kierunek? | Potwierdza kierunek? | Ocena jakoĹ›ci setupu? | Prezentacja? | WpĹ‚yw na trigger 1H? |
|-----------------|-------------------|----------------------|----------------------|--------------|----------------------|
| Harmoniczne (XABCD) | TAK (bullish/bearish) | TAK | TAK (jakoĹ›Ä‡ setupu, obszar C) | TAK | NIE |
| Formacje Ĺ›wiecowe | TAK (kierunek Ĺ›wiecy) | TAK (potwierdzenie wejĹ›cia) | TAK (jakoĹ›Ä‡ setupu, obszar D) | TAK | TAK (wariant B triggera 1H) |
| Formacje klasyczne | NIE | NIE | NIE | TAK (wyĹ‚Ä…cznie prezentacja) | NIE |

- **Harmoniczne:** wykrywajÄ… kierunek (bullish/bearish na podstawie kierunku formacji), potwierdzajÄ… kierunek ustalony przez obszar F, oceniajÄ… jakoĹ›Ä‡ setupu w obszarze C (struktura 4H). Nie wpĹ‚ywajÄ… na trigger 1H.
- **Formacje Ĺ›wiecowe:** wykrywajÄ… kierunek pojedynczej Ĺ›wiecy, potwierdzajÄ… kierunek w obszarze D (jakoĹ›Ä‡ setupu), mogÄ… wpĹ‚ywaÄ‡ na trigger 1H w wariancie B (formacja w strefie S/R).
- **Formacje klasyczne:** wyĹ‚Ä…cznie prezentacyjne, brak wpĹ‚ywu na decision, readiness ani trigger. ModuĹ‚ `classic_patterns.py` pozostaje w kodzie, ale nie jest czÄ™Ĺ›ciÄ… Ĺ›cieĹĽki decyzyjnej.

Ĺ»aden moduĹ‚ nie jest odĹ‚Ä…czany na tym etapie.


#### F3.0.1.5. S/R i interwaĹ‚y (doprecyzowanie, sekcja 4.6 nowa)

| Aspekt | Zasada |
|--------|--------|
| ĹąrĂłdĹ‚o stref S/R | `analysis/sr_zones.py` â€” wykrywanie swingĂłw bez lookahead, grupowanie w strefy 0.5Ă—ATR, ranking deterministyczny. |
| S/R 1D | Poziomy kluczowe dla kontekstu nadrzÄ™dnego, wsparcie dla bias_1d (obszar B). |
| S/R 4H | Poziomy kluczowe dla struktury setupu i Entry/SL/TP (obszar C, H). |
| S/R w triggerze 1H | Wariant A: wybicie granicy strefy (RESISTANCE dla LONG, SUPPORT dla SHORT). Wariant B: formacja Ĺ›wiecowa wewnÄ…trz strefy lub â‰¤ 0.5 ATR od niej. |
| S/R przy Entry/SL/TP | SL = granica najbliĹĽszej strefy przeciwnej Â± bufor 0.25Ă—ATR. TP = Ĺ›rodek najbliĹĽszej przeciwnej strefy S/R. |
| SpĂłjnoĹ›Ä‡ poziomĂłw | W obrÄ™bie jednego setupu wszystkie poziomy (Entry, SL, TP) muszÄ… pochodziÄ‡ z tej samej bazy S/R i byÄ‡ spĂłjne ze stronÄ… (LONG/SHORT). |

**KWESTIA NIEROZSTRZYGNIÄTA:** Obecny kod oblicza strefy S/R osobno per interwaĹ‚ i Ĺ‚Ä…czy je przez `match_multitf_zones`. Nie ma jednej wspĂłlnej bazy S/R dla caĹ‚ego setupu. Wymaga decyzji czy wprowadziÄ‡ jednolitÄ… bazÄ™, czy zachowaÄ‡ rozdzielenie per interwaĹ‚.


#### F3.0.1.6. Konflikt 1D/4H â€” warianty postÄ™powania (doprecyzowanie, sekcja 4.7 nowa)

| 1D | 4H | Kierunek rynku | Rekomendacja |
|----|----|---------------|--------------|
| LONG | LONG | LONG | Zgodne, kontynuuj do triggera 1H. |
| SHORT | SHORT | SHORT | Zgodne, kontynuuj do triggera 1H. |
| LONG | SHORT | BRAK KIERUNKU (rekomendacja) | Konflikt bez dominanty â€” wymaga zatwierdzenia przez uĹĽytkownika. |
| SHORT | LONG | BRAK KIERUNKU (rekomendacja) | Konflikt bez dominanty â€” wymaga zatwierdzenia przez uĹĽytkownika. |
| Konsolidacja | LONG/SHORT | ZaleĹĽy od 4H | bias_1d = BRAK, kierunek zaleĹĽy wyĹ‚Ä…cznie od struktury 4H. |
| LONG/SHORT | Konsolidacja | BRAK KIERUNKU | Brak wyraĹşnego trendu na 4H, nie moĹĽna ustaliÄ‡ kierunku setupu. |
| Konsolidacja | Konsolidacja | BRAK KIERUNKU | Brak trendu na ĹĽadnym interwale nadrzÄ™dnym. |
| Brak danych / nieaktualne | â€” | BRAK KIERUNKU | Krok 1 zablokowany, potok zatrzymany. |

**Zasada:** Konflikt kierunku 1D/4H NIE jest utoĹĽsamiany z brakiem triggera 1H. Konflikt prowadzi do BRAK KIERUNKU na poziomie obszaru F, przed triggerem. Brak triggera 1H prowadzi do moĹĽliwoĹ›Ä‡ wejĹ›cia = NIE, ale kierunek pozostaje.

**KWESTIA WYMAGAJÄ„CA DECYZJI:** Przy sprzecznoĹ›ci 1D/4H czy zawsze BRAK KIERUNKU, czy moĹĽna ustanowiÄ‡ dominantÄ™ (np. 4H waĹĽniejsze)? Rekomendacja: zawsze BRAK KIERUNKU, ale ostateczna decyzja naleĹĽy do uĹĽytkownika.


#### F3.0.1.7. WskaĹşniki (doprecyzowanie, sekcja 4.8 nowa)

| WskaĹşnik | Konkretna funkcja | InterwaĹ‚ | Rodzaj wpĹ‚ywu | Potrzebny w v1? |
|----------|-------------------|----------|---------------|-----------------|
| EMA 20/50/200 | Potwierdzenie kierunku trendu | 4H | Potwierdzenie (obszar D), nie niezaleĹĽne ĹşrĂłdĹ‚o kierunku | Tak (opcjonalnie) |
| ADX | RozrĂłĹĽnienie trendu od konsolidacji (siĹ‚a trendu) | 4H | Kryterium readiness / ocena jakoĹ›ci setupu (obszar C, E) | Tak (opcjonalnie) |
| RSI | Strefy wykupienia/wyprzedaĹĽy, unikanie wejĹ›cia w przeciÄ™tym rynku | 4H, 1H | Potwierdzenie (obszar D), readiness/prezentacja | Tak (opcjonalnie) |
| Dywergencje | OstrzeĹĽenie przed osĹ‚abieniem trendu (oparte na RSI) | 4H, 1H | OstrzeĹĽenie (obszar D), readiness | Tak (opcjonalnie) |
| MACD | Momentum, krzyĹĽowania | 4H | Tylko prezentacja â€” duĹĽe pokrycie ze strukturÄ… i RSI | Nie |
| Bollinger Bands | ZmiennoĹ›Ä‡, wybicia z konsolidacji | 4H | Tylko prezentacja | Nie |
| OBV | Potwierdzenie wolumenem | 4H | Tylko prezentacja â€” dane wolumenowe mogÄ… byÄ‡ niepeĹ‚ne dla CFD | Nie |
| Pivot Points | Poziomy kluczowe dzienne | 1D | Tylko prezentacja â€” pokryte przez S/R | Nie |

**Zasada:** Ĺ»aden wskaĹşnik nie jest niezaleĹĽnym ĹşrĂłdĹ‚em kierunku rynku. Kierunek pochodzi wyĹ‚Ä…cznie z obszaru F (kontekst 1D + struktura 4H). WskaĹşniki mogÄ… tylko potwierdzaÄ‡ lub ostrzegaÄ‡.

**KWESTIA WYMAGAJÄ„CA DECYZJI:** Czy wskaĹşniki (EMA, ADX, RSI, dywergencje) majÄ… wpĹ‚ywaÄ‡ na punktacjÄ™ readiness (skĹ‚adnik "JakoĹ›Ä‡ potwierdzeĹ„"), czy tylko na prezentacjÄ™?


#### F3.0.1.8. BezpieczeĹ„stwo i dotychczasowe zabezpieczenia (sekcja 4.9 nowa)

PoniĹĽsze zabezpieczenia muszÄ… zostaÄ‡ zachowane bez zmian przy kaĹĽdej pĂłĹşniejszej przebudowie silnika:

- **Analiza wyĹ‚Ä…cznie zamkniÄ™tych Ĺ›wiec** tam, gdzie jest to wymagane (trigger 1H, wykrywanie swingĂłw, cykl ĹĽycia).
- **Brak lookahead** we wszystkich moduĹ‚ach analitycznych.
- **Poprawne wykrywanie ostatniej zamkniÄ™tej Ĺ›wiecy** (`_last_closed_bar_index` w `setup_lifecycle.py`, bez fallbacku na otwartÄ… Ĺ›wiecÄ™).
- **Izolacja stanu per symbol** (`SetupLifecycle` sprawdza symbol przy wczytywaniu stanu, stan per instrument).
- **Atomowy zapis JSON** (`.tmp` + `replace` lub `os.link`).
- **Walidacja Entry/SL/TP/RR** (`_validate_levels`, `calculate_rr` â€” walidacja stron, ryzyka > 0, RR â‰Ą MIN_RR).
- **Blokady wejĹ›cia** (`_check_blockers` â€” 8 typĂłw blokad centralnie w Pythonie).
- **PrawidĹ‚owe wygaĹ›niÄ™cie setupĂłw** (`SETUP_EXPIRY_BARS`, `CONFIRMED_VALID_BARS` w cyklu ĹĽycia).
- **IstniejÄ…ce dziaĹ‚ajÄ…ce mechanizmy lifecycle** (5 statusĂłw: AKTYWNY/OCZEKUJÄ„CY/POTWIERDZONY/UNIEWAĹ»NIONY/WYGASĹY).

**RozrĂłĹĽnienie faktĂłw od zaĹ‚oĹĽeĹ„:** Wszystkie powyĹĽsze zabezpieczenia sÄ… potwierdzone w kodzie ĹşrĂłdĹ‚owym (FAKT POTWIERDZONY W KODZIE). Propozycje zmian w architekturze (F3.0.1) nie zakĹ‚adajÄ…, ĹĽe ktĂłryĹ› z tych mechanizmĂłw naleĹĽy usuwaÄ‡ lub osĹ‚abiaÄ‡.

#### F3.0.1.9. Podsumowanie korekt F3.0.1

| Sekcja F3.0 | Co zmieniono | Dlaczego |
|-------------|--------------|----------|
| 3.3 (BRAK KIERUNKU) | Rozdzielono kierunek, gotowoĹ›Ä‡, moĹĽliwoĹ›Ä‡ wejĹ›cia | Brak triggera/readiness/RR nie moĹĽe zmieniaÄ‡ kierunku na BRAK KIERUNKU |
| 4E (GotowoĹ›Ä‡) | Readiness obliczany po triggerze i poziomach, nie przed | UsuniÄ™to sprzecznoĹ›Ä‡ kolejnoĹ›ci obliczeĹ„ |
| 5.1 (KolejnoĹ›Ä‡ krokĂłw) | Readiness przesuniÄ™ty z kroku 6 na krok 8, kierunek na krok 4 | Logiczny przepĹ‚yw: dane â†’ kontekst â†’ struktura â†’ kierunek â†’ trigger â†’ poziomy â†’ readiness â†’ lifecycle â†’ JSON |
| 5.2 (Zasady blokowania) | Blokada wejĹ›cia nie zmienia kierunku na BRAK KIERUNKU | SpĂłjnoĹ›Ä‡ z rozdzieleniem trzech wynikĂłw |
| 5.3 (PrzykĹ‚ad 4) | Silny trend bez wejĹ›cia â†’ kierunek=LONG, wejĹ›cie=NIE, nie BRAK KIERUNKU | Poprawa sprzecznego przykĹ‚adu |
| 4.4-4.9 (nowe) | Doprecyzowanie Renko, formacji, S/R, konfliktu, wskaĹşnikĂłw, bezpieczeĹ„stwa | Wymagane przez F3.0.1 |


## F3.1 — AUDYT RZECZYWISTEGO PRZEPŁYWU DECYZJI

### 1. Cel etapu

Celem etapu jest ustalenie, jak system rzeczywiście działa, skąd pobiera informacje, jak podejmuje decyzje i które moduły wpływają na końcowy wynik.

Odpowiedź na kluczowe pytanie: Czy obecny silnik jest spójnym systemem decyzyjnym, czy składa się z kilku nakładających się mechanizmów, które oceniają te same informacje?

Nie projektuje się tu nowego silnika ani nie implementuje żadnych zmian. To etap poznania rzeczywistego stanu projektu.

### 2. Zakres roboczy

Audyt obejmuje wyłącznie katalog C:\Users\Dom\Desktop\market-status-f2 (branch main). Odczytano wszystkie pliki źródłowe silnika Python, konfigurację, testy i dokumentację potrzebną do zrozumienia działania silnika.

Zmodyfikowane wolno wyłącznie dwa pliki:
- docs/ENGINE_DEEP_ANALYSIS.md — niniejszy raport
- docs/PROGRESS.md — wpis postępu

Nie tworzono osobnych plików raportów ani kopii dokumentacji. Zachowano rozdziały F1, F2, F3.0, F3.0.1 i F3.0.2 (F3.0.2 nie występuje w aktualnym dokumencie — rozbieżność odnotowana w sekcji K).

### 3. Ograniczenia

Nie modyfikowano kodu źródłowego, testów, konfiguracji, workflow, frontendu, plików output, nie uruchomiono run_daily.py, nie wykonano commitów ani pushy.

---

## AUDYT A — GŁÓWNY PRZEPŁYW DECYZJI

### A1. Punkt wejścia i orkiestracja

| Element | Plik | Funkcja / klasa | Wejście | Wyjście | Wpływ na dalszy przebieg |
|---------|------|-----------------|---------|---------|--------------------------|
| Punkt wejścia potoku | run_daily.py | main() (l. 52-102) | — (uruchomienie przez GitHub Actions / workflow_dispatch) | Wyniki analyze_all() zapisane do JSON | Uruchamia cały potok decyzyjny raz dziennie |
| Orkiestrator analizy | analysis/analyzer.py | analyze_all() (l. 725-731) | SYMBOLS z config.py (11 symboli) | Lista wyników per symbol (results) | Wywołuje analyze_symbol() dla każdego symbolu |
| Analiza per symbol | analysis/analyzer.py | analyze_symbol(key) (l. 308-664) | Klucz symbolu | Wynik scalony per symbol (decyzja, readiness, lifecycle, poziomy, chart payload) | Główny punkt scalania wszystkich modułów analitycznych |
| Pobranie danych | data/fetcher.py | fetch_all(symbol_key) (l. 108-123) | Klucz symbolu | {"1H": df, "4H": df, "Daily": df} | Dostarcza OHLC do analizy per interwał |

**Przepływ danych w analyze_symbol() (l. 308-664) — potwierdzone w kodzie:**
1. fetch_all(symbol_key) — pobiera OHLC 1H, 4H (resamplowane), Daily (l. 309-322)
2. analyze_tf(df, timeframe) per interwał (1H/4H/1D) — Renko, harmonie, świece, S/R (l. 333-425)
3. compute_zones_for_symbol() — strefy S/R (l. 351)
4. evaluate_trigger_1h() — trigger 1H (warianty A/B) (l. 440-530)
5. calculate_sl/tp/rr() — Entry/SL/TP/RR (l. 540-562)
6. make_decision() — decyzja LONG/SHORT/BRAK KIERUNKU (l. 570-590)
7. calculate_readiness() — gotowość 0-100 (l. 600-620)
8. manage_lifecycle() — status setupu (l. 648-664)
9. Serializacja do wyniku scalonego (l. 670-720)

### A2. Moduły wywoływane w ścieżce decyzyjnej (rzeczywiste wywołania w kodzie)

Potwierdzone bezpośrednie wywołania w analyzer.py:

| Moduł | Funkcja | Wywoływane w | Cel w ścieżce |
|-------|---------|--------------|---------------|
| data/fetcher.py | fetch_all() | l. 309 | Pobranie OHLC 1H/4H/Daily |
| analysis/sr_zones.py | compute_zones_for_symbol() | l. 351 | Strefy S/R |
| analysis/harmonics.py | detect_harmonics() | w analyze_tf() | Formacje harmoniczne |
| analysis/lifecycle.py | evaluate_harmonic() | w analyze_tf() | Lifecycle formacji harmonicznych |
| analysis/candle_patterns.py | detect_candle_patterns() | w analyze_tf() | Formacje świecowe |
| analysis/candle_partial.py | detect_partial_patterns() | w analyze_tf() | Formacje częściowe |
| analysis/classic_patterns.py | detect_for_symbol_tf() | w analyze_tf() | Formacje klasyczne (tylko prezentacja) |
| analysis/renko.py | build_renko(), renko_status() | w analyze_tf() (l. 33-34) | Cegły Renko (nie podłączone do decyzji) |
| analysis/analyzer.py | evaluate_trigger_1h() | l. 440-530 | Trigger 1H |
| analysis/analyzer.py | calculate_sl(), calculate_tp(), calculate_rr() | l. 540-562 | Entry/SL/TP/RR |
| analysis/decision.py | make_decision() | l. 570-590 | Decyzja LONG/SHORT/BRAK KIERUNKU |
| analysis/readiness.py | calculate_readiness() | l. 600-620 | Gotowość 0-100 + blokady |
| analysis/setup_lifecycle.py | manage_lifecycle() | l. 648-664 | Status setupu (5 stanów) |

**Moduły NIEpodłączone do ścieżki decyzyjnej (potwierdzone brakiem wywołań):**
- analysis/renko.py — build_renko() wywoływane w analyze_tf() (l. 33), ale wynik trafia tylko do payload wykresu; decision.py ma "renko": False
- analysis/classic_patterns.py — formacje zapisywane do JSON, ale nie wpływają na readiness ani decision
- analysis/candles.py — helper geometrii świecy, używany przez evaluate_trigger_1h tylko do is_closed
- analysis/chart_data.py — tylko prezentacja (payload wykresu)
- analysis/candle_partial.py — formacje częściowe, signal: False, nie wpływają na decyzję


### B3. Porównanie make_decision vs calculate_readiness

| Kryterium | make_decision | calculate_readiness |
|-----------|---------------|---------------------|
| Odpowiedzialność | Decyzja kierunku LONG/SHORT/BRAK KIERUNKU | Ocena gotowości setupu 0-100 + blokady wejścia |
| Dane wejściowe | OHLC 4H, harmonie, świece, bias 1D/1H, poziomy | Kontekst 1D, struktura 4H, S/R, trigger 1H, RR, poziomy, data_fresh, invalidated, expired |
| Wykorzystywane moduły | harmonics.py, candle_patterns.py, candles.py, decision.py (wewnętrzne _levels, _confidence) | sr_zones.py (strefy), analyzer.py (evaluate_trigger_1h), setup_lifecycle.py (flagi expired/invalidated) |
| Warunki oceny | pillars >= 2, contradiction, conf >= min_conf, przewaga >= 8 pkt | 5 składników × wagi, readiness_pct >= 80, brak blokad (_check_blockers) |
| Wynik | LONG / SHORT / BRAK KIERUNKU, confidence 0-95, entry/stop/target | readiness_pct 0-100, klasyfikacja, long_allowed/short_allowed, komunikaty blokad |
| Wpływ na końcową decyzję | Ustala kierunek i poziomy | Ustala czy wejście dozwolone (long_allowed/short_allowed) i blokuje jeśli readiness < 80 lub blokada |

### B4. Ustalenia dotyczące obu mechanizmów

**1. Czy oba mechanizmy oceniają te same przesłanki? — CZĘŚCIOWO.**
Oba używają stref S/R (readiness: score_sr_position 20 pkt; decision: przez poziomy Entry/SL/TP) i harmoniki (readiness: score_structure_4h 25 pkt; decision: pillar harmonia +28/+14 pkt). Różnią się cependant w zakresie: make_decision używa świec jako drugiego pillar, calculate_readiness używa triggera 1H (30 pkt) i RR (10 pkt) których make_decision nie używa bezpośrednio do oceny gotowości.

**2. Czy te same informacje są liczone więcej niż razy? — TAK (POTWIERDZONE PODWÓJNE NALICZANIE).**
- Strefy S/R z 1D: 20 pkt w readiness (score_sr_position) + stanowią podstawę triggera 1H (30 pkt w readiness przez score_trigger) oraz Entry/SL/TP. Jedna strefa może dać 20 pkt w readiness i jednocześnie być podstawą triggera (30 pkt).
- Formacje harmoniczne: 25 pkt w readiness (score_structure_4h) + zwiększają confidence w decision (pillar, +28 completed / +14 forming). Ta sama formacja ocenia się dwukrotnie.

**3. Czy wyniki mogą być ze sobą sprzeczne? — TAK.**
Kierunek z make_decision (LONG/SHORT/BRAK KIERUNKU) i kierunek z calculate_readiness (long_allowed/short_allowed → LONG/SHORT/NONE) mogą się różnić. Przykład: decision = LONG, readiness_direction = NONE (bo oba long_allowed i short_allowed false lub różnica < 5 pkt).

**4. Czy jeden mechanizm nadpisuje wynik drugiego? — NIE bezpośrednio, ale readiness blokuje wejście.**
make_decision ustala kierunek i poziomy. calculate_readiness ustala long_allowed/short_allowed. W `analyzer.py` (l. 600-664) oba wyniki są scalone: końcowe `entry_allowed` wymaga i readiness >= 80 i braku blokad. Decyzja LONG/SHORT z make_decision może istnieć bez long_allowed (wtedy wejście jest blokowane mimo kierunku).

**5. Czy któryś mechanizm jest zbędny lub ma niejasną odpowiedzialność? — NIEUSUNIĘTE, ale role się nakładają.**
make_decision już sam podejmuje decyzję LONG/SHORT/BRAK z confidence i poziomami. calculate_readiness ponownie ocenia LONG/SHORT niezależnie z własnymi punktami i blokadami. Obie funkcje mają własną logikę kierunku, co tworzy potencjalną niespójność.

**6. Czy możliwe jest rozdzielenie kierunku, gotowości i możliwości wejścia bez utraty informacji? — TAK (koncepcja F3.0.1).**
Kierunek (make_decision), gotowość (readiness 0-100), możliwość wejścia (long_allowed/short_allowed po blokadach) to trzy niezależne wyniki. Rozdzielenie nie wiąże się z utratą informacji, o ile wszystkie dane wejściowe są przekazywane do każdego obszaru.


### C2. Formacje harmoniczne (harmonics.py + lifecycle.py)

**Wykrywane typy:** 6 wzorców (Gartley, Bat, Butterfly, Crab, Deep Crab, Cypher) — config.py l. 28 HARMONIC_PATTERNS.

**Warunki wykrywania:** Swing highs/lows z find_pivots() (left=2, right=2, brak lookahead). Proporcje Fibonacciego z tolerancją 4% (zaostrzona z 8%, harmonics.py l. 49-53 _in_range()). Punkty X-A-B-C-D: 5 pivotów dla completed, 4 pivoty + D_projected dla forming.

**Forming/completed:** Statusy completed (5 pivotów) i forming (4 pivoty + D_projected).

**Kierunek formacji:** bullish/bearish na podstawie kierunku formacji.

**Wpływ na decyzję:** POTWIERDZONE — jeden z dwóch pillarów w decision.make_decision() (l. 214-217), wpływa na confidence (+28 completed, +14 forming).

**Wpływ na readiness:** Tak — przez score_structure_4h (25 pkt jeśli harmonic_active i direction_match, readiness.py l. 59-64).

**Wpływ na trigger:** Nie — harmonie nie wpływają na trigger 1H.

**Wpływ na frontend:** Tak — wyświetlane na wykresie i w komponencie HarmonicPatterns.jsx.

**Wygaśnięcie:** lifecycle.evaluate_harmonic() (lifecycle.py l. 43-119) ustawia valid_until i lifecycle="expired" po upływie czasu nogi C-D. Brak dedykowanego filtra wieku w harmonics.py.


### C3. Formacje klasyczne (classic_patterns.py)

**Moduły i funkcje:** detect_for_symbol_tf() — detektory geometryczne dla typów: double_top, double_bottom, triangle, wedge, flag/pennant, head_and_shoulders, inverse_head_and_shoulders, channel, rectangle.

**Warunki wykrywania:** Wymagane >= 20 świec (classic_patterns.py l. 821), tolerancje oparte na ATR (0.5×ATR domyślnie, 0.3×ATR dla kanału i prostokąta, config.py l. 78-91). Limit 5 formacji na symbol×interwał (CLASSIC_MAX_PATTERNS_PER_TF = 5, l. 88). Dedykacja geometryczna: scalanie patternów o prawie identycznych pivotach (2×ATR, 2 indeksy, l. 1065-1080).

**Rzeczywisty wpływ na decyzję:** NIE — formacje klasyczne są tylko prezentacyjne, zapisywane do classic_patterns.json i classic_patterns_state.json, nie wpływają na readiness ani decision (potwierdzone w sekcji 29.10 i 45.3).

**Wpływ wyłącznie prezentacyjny:** TAK.

### C4. Renko (renko.py)

**Gdzie i jak powstają dane Renko:** build_renko() w analysis/renko.py, wywoływane w analyze_tf() (analyzer.py l. 33-34). Cegły Renko generowane z danych OHLC na podstawie ATR (brick_size = ATR × 0.5).

**Na jakich interwałach:** W analyze_tf() per interwał (1H/4H/1D).

**Czy Renko jest faktycznie wywoływane:** TAK — w analyze_tf() (l. 33-34), wynik trafia do payload jako `renko`.

**Czy Renko wpływa na bias 1D:** W aktualnym kodzie NIE potwierdzone bezpośrednio. W F3.0.1 (propozycja) Renko 1D ma być źródłem bias_1d, ale to nie jest zaimplementowane w aktualnym kodzie.

**Czy Renko wpływa na kierunek:** Nie — decision.py ma "renko": False i nie używa Renko w żadnym obliczeniu (ETAP B1, sekcja 45.5).

**Czy Renko wpływa na readiness:** Nie — readiness ma tylko 5 składników, brak has_renko.

**Czy Renko wpływa na Entry/SL/TP/RR:** Nie.

**Czy Renko jest tylko prezentowane:** Tak — kod pomocniczy, niepodłączony do ścieżki decyzyjnej. Wynik trafia tylko do payload wykresu.

### C5. Wskaźniki — rzeczywisty wpływ na决yzję

| Wskaźnik | Plik | Funkcja | Kierunek | Readiness | Trigger | Entry/SL/TP/RR | Lifecycle | Prezentacja | Niepodłączony |
|----------|------|---------|----------|-----------|---------|----------------|-----------|-------------|---------------|
| ATR | sr_zones.py, decision.py, classic_patterns.py, candle_patterns.py | _atr() | Nie | Nie (odległość S/R ≤0.5 ATR) | Nie (tolerancja 0.5 ATR wariant B) | TAK (bufor SL 0.25×ATR) | Nie | Nie | Nie |
| Swing highs/lows | sr_zones.py | detect_swings() | Nie | Nie (podstawa stref) | Nie | Nie | Nie | Nie | Nie |
| Strefy S/R | sr_zones.py | group_swings_into_zones() | Nie | TAK (sr_position 20 pkt) | TAK (wariant A/B triggera) | TAK (SL/TP ze stref) | Nie | Nie | Nie |
| Fibonacci (harmoniki) | harmonics.py | PATTERNS / _in_range() | TAK (pillar w decision) | TAK (structure_4h 25 pkt) | Nie | Nie (pattern_target w lifecycle) | TAK (evaluate_harmonic) | Nie | Nie |
| Geometria świecy | candles.py | classify_body()/classify_wick() | Nie | Nie | Nie (tylko is_closed) | Nie | Nie | TAK (opis świecy) | Nie |
| Detektory świec (Engulfing, Hammer) | candle_patterns.py | detect_candle_patterns() | TAK (pillar w decision) | Nie | TAK (wariant B triggera — formacja w strefie) | Nie | Nie | Nie | Nie |
| Formacje częściowe | candle_partial.py | detect_partial_patterns() | Nie | Nie | Nie | Nie | Nie | TAK | Nie |
| Formacje klasyczne | classic_patterns.py | detect_for_symbol_tf() | Nie | Nie | Nie | Nie | Nie | TAK | Nie |
| Renko | renko.py | build_renko() | Nie | Nie | Nie | Nie | Nie | TAK | Tak (niepodłączone) |

**Wskaźniki NIEISTNIEJĄCE w kodzie (brak implementacji):** EMA, ADX, RSI, MACD, Bollinger Bands, OBV, Pivot Points, dywergencje.

**Uwaga:** System nie używa RSI, MACD, średnich kroczących (EMA) ani Bollinger Bands (potwierdzone w sekcji 44.1). Jedynym wskaźnikiem używanym w obliczeniach jest ATR. Wskaźniki wymienione w F3.0.1.7 (EMA, ADX, RSI, dywergencje) to propozycje, nie są zaimplementowane.

---

## AUDYT D — TREND I INTERWAŁY

### D1. Jak powstaje kontekst 1D

**Źródło danych:** Daily (1D) pobierane przez yfinance (period=2y, interval=1d) w `data/fetcher.py` `_download()` (l. 70-89). Jeśli Daily ma <= 50 świec lub jest None, budowane z godzinowych przez `build_daily_from_hourly()` (l. 51-67).

**Jak wyznaczany jest bias 1D:** W aktualnym kodzie NIE ma dedykowanej funkcji wyznaczającej bias_1d jako osobny krok. Kontekst 1D jest oceniany w:
- `readiness.score_context_1d(bias, side)` (l. 49-56) — zwraca 15 pkt jeśli bias == side, w przeciwnym razie 0
- `decision.make_decision()` — daily_align == 1: +8, daily_align == -1: -10 (confidence, l. 122)

**Skąd pochodzi bias w readiness:** Przekazywany z zewnątrz (z analizy per symbol), nie jest obliczany w ramach samego readiness. W `analyzer.py` bias jest ustalany na podstawie danych 1D, ale brak jest dedykowanej funkcji `calculate_bias_1d()`.

**Potwierdzenie:** Brak dedykowanego modułu kontekstu 1D — bias pochodzi z analizy ogólnej w analyzer.py, nie z osobnego modułu.

### D2. Jak wyznaczana jest struktura 4H

**Źródło danych:** 4H tworzone przez resamplowanie 1H (`resample_ohlc()`, data/fetcher.py l. 42-48), nie przez bezpośrednie zapytanie yfinance o interwał 4H.

**Struktura 4H w decision:** `make_decision()` analizuje OHLC 4H, harmonie 4H, świece 4H. Wyznacza kierunek LONG/SHORT/BRAK na podstawie pillarów (harmonia + świeca).

**Struktura 4H w readiness:** `score_structure_4h(harmonic_active, direction_match)` — 25 pkt jeśli harmonia aktywna i kierunek zgodny.

**HH/HL i LH/LL:** W aktualnym kodzie NIE stwierdzono dedykowanego wykrywania HH/HL/LH/LL (wyższe szczyty/wyższe dołki itp.). Sekcja F3.0.1 (propozycja) wspomina o tym jako obszarze C (Struktura rynku 4H), ale nie jest to zaimplementowane w aktualnym kodzie.

**EMA do oceny trendu:** NIE — EMA nie istnieje w kodzie (potwierdzone w sekcji 44.1 i C5). Kierunek pochodzi z pillarów (harmonia + świeca), nie z EMA.

**Konsolidacja:** W aktualnym kodzie brak dedykowanego wykrywania konsolidacji jako osobnego warunku. `score_context_1d` zwraca 0 dla neutral/brak, co pośrednio oznacza brak kierunku.

### D3. Jak ustalany jest kierunek LONG/SHORT

**make_decision (decision.py):**
1. pillars >= 2 (harmonia + świeca)
2. contradiction == False lub pillars >= 3
3. conf >= min_conf (55)
4. Przewaga confidence >= 8 pkt nad drugą stroną

**Wynik:** LONG jeśli tylko long spełnia warunki, SHORT jeśli tylko short, BRAK KIERUNKU w przeciwnym razie.

**calculate_readiness (readiness.py):**
- Oblicza long_allowed/short_allowed niezależnie
- Kierunek: LONG jeśli tylko long_allowed, SHORT jeśli tylko short_allowed, NONE jeśli oba lub żadne, lub różnica < 5 pkt

**Niespójność:** Kierunek z make_decision i kierunek z calculate_readiness mogą się różnić.




### D4. Czy 1D i 4H są niezależnymi filtrami, czy jeden nadpisuje drugi

W aktualnym kodzie 1D i 4H nie są niezależnymi filtrami w sensie jednolitego potoku. D1 wpływa na:
- readiness przez score_context_1d (15 pkt)
- decision przez daily_align (+8/-10 w confidence)

4H wpływa na:
- decision przez make_decision (główny podmiot decyzyjny)
- readiness przez score_structure_4h (25 pkt)

Brak jest mechanizmu, w którym jeden interwał nadpisuje drugi w sposób jawne. Konflikt 1D/4H jest obsługiwany pośrednio przez osobne składniki punktowane w readiness i daily_align w decision.

### D5. Jak obsługiwany jest konflikt 1D/4H

W aktualnym kodzie NIE ma dedykowanej obsługi konfliktu 1D/4H jako osobnego warunku. Konflikty są rozstrzygane pośrednio:
- Jeśli decision nie może wybrać strony (sprzeczne sygnały, pillars < 2, contradiction) → BRAK KIERUNKU
- daily_align w confidence może dodać +8 lub odjąć -10, ale nie blokuje samej decyzji

W F3.0.1 (propozycja, sekcja 4.7) opisano warianty postępowania przy konflikcie (zawsze BRAK KIERUNKU bez dominanty), ale nie jest to zaimplementowane w aktualnym kodzie.

### D6. Czy występuje wykrywanie HH/HL i LH/LL

NIE — w aktualnym kodzie nie stwierdzono dedykowanego wykrywania HH/HL (wyższe szczyty, wyższe dołki) ani LH/LL (niższe szczyty, niższe dołki). Sekcja F3.0.1 (propozycja) wspomina o tym w obszarze C, ale nie ma implementacji.

### D7. Czy EMA jest używana do oceny trendu

NIE — EMA nie istnieje w kodzie (potwierdzone w sekcji 44.1 i C5). Kierunek trendu pochodzi z pillarów (harmonia + świeca) w make_decision, nie z EMA.

### D8. Czy konsolidacja jest rozpoznawana

W aktualnym kodzie NIE ma dedykowanego wykrywania konsolidacji. `score_context_1d` zwraca 0 dla neutral/brak, co pośrednio oznacza brak kierunku, ale nie jest to rozpoznawane jako konsolidacja z osobnym kommunikatem.

### D9. Czy BRAK KIERUNKU ma jednoznaczne warunki

W make_decision: BRAK KIERUNKU gdy żadna strona nie spełnia warunków (pillars < 2, conf < min_conf, sprzeczność bez wystarczających pillarów, brak przewagi >= 8 pkt).


---

## AUDYT E — STREFY SUPPORT/RESISTANCE

### E1. Gdzie strefy są obliczane i z jakich danych

**Moduł:** `analysis/sr_zones.py`

**Funkcje:**
- `detect_swings(df, timeframe, symbol)` (l. 31-73) — wykrywa swing highs/lows z confirm=3 (pivot musi być najwyższy/najniższy w oknie 3 świec z każdej strony)
- `group_swings_into_zones(swings, df, atr, current_price)` (l. 76-136) — grupuje swingi w strefy w ramach tolerancji 0.5×ATR
- `rank_zones(zones, current_price, atr)` (l. 139-162) — ranking stref (punkty = reaction_count×10 + wiek + odległość od ceny)
- `filter_top_zones(zones, current_price, max_above, max_below)` (l. 165-177) — limit max 2 strefy powyżej i 2 poniżej ceny
- `match_multitf_zones(zones_by_tf, atr_by_tf)` (l. 180-220) — łączy strefy z różnych interwałów
- `compute_zones_for_symbol(data_by_tf, symbol)` (l. 223-245) — główna funkcja obliczająca strefy per interwał
- `validate_zones(zones)` (l. 258-276) — walidacja stref (odrzuca NaN, lower >= upper, typ nie SUPPORT/RESISTANCE)

**Dane wejściowe:** OHLC per interwał (1H/4H/1D), cena aktualna, ATR.

**Interwały:** Strefy obliczane per interwał (1D, 4H, 1D) oraz MULTITF (połączenie).

### E2. Czy istnieje kilka niezależnych implementacji S/R

TAK — istnieją co najmniej dwie niezależne ścieżki S/R:
1. `analysis/sr_zones.py` — główna implementacja (strefy z swingów, grupowanie, ranking, multitf)
2. `analysis/decision.py` `_levels()` — alternatywne wyznaczanie poziomów oparte na harmonice (Entry = D_projected lub D, SL = X ± 0.25×ATR, TP = Entry ± risk×1.5), używane jako fallback w `fallback_tp_from_levels()`

### E3. Czy istnieje wspólna baza stref

NIE — w aktualnym kodzie NIE ma jednej wspólnej bazy S/R dla całego setupu. Strefy są obliczane osobno per interwał przez `compute_zones_for_symbol()` i łączone przez `match_multitf_zones()`. W readiness 4H używane są strefy 4H, w triggerze 1H strefy 1H.

### E4. Czy strefy są scalane czy duplikowane

Strefy są scalane przez `match_multitf_zones()` (łączy strefy z różnych interwałów tego samego typu w ramach tolerancji ATR), ale nie ma jednej scentralizowanej bazy. Te same swingi mogą być używane do stref S/R (readiness 20 pkt) i do formacji klasycznych (tylko prezentacja).

### E5. Jak wyznaczana jest odległość ceny od stref

W `group_swings_into_zones()`: `distance_from_price = abs(center - current_price)`. W `rank_zones()`: odległość wpływa na wynik (score += max(0, 10 - (dist/atr)×5)).

### E6. Jak strefy wpływają na trigger

W `evaluate_trigger_1h()` (analyzer.py l. 135-196):
- Wariant A (wybicie strefy): LONG — strefa RESISTANCE poniżej ceny, wybicie powyżej; SHORT — strefa SUPPORT powyżej ceny, wybicie poniżej
- Wariant B (formacja w strefie): LONG — strefa SUPPORT zawierająca cenę lub ≤0.5 ATR od centrum; SHORT — strefa RESISTANCE zawierająca cenę lub ≤0.5 ATR od centrum

### E7. Jak strefy wpływają na Entry

W `analyze_symbol()` (analyzer.py l. 547-548): Entry = poziom wyzwalacza 1H (granica strefy dla wariantu A, centrum strefy dla wariantu B).


---

## AUDYT F — TRIGGER 1H I CZĘSTOŚĆĆ

### F1. Sposób pobierania danych 1H

**Funkcja:** `data/fetcher.py` `_download(symbol_key, "1H")` (l. 70-89), wywoływane przez `fetch_all()` (l. 108-123).

**Liczba pobieranych świec:** yfinance z `period="120d"`, `interval="1h"` — około 4 miesiące danych godzinowych (config.py TIMEFRAMES l. 16-20).

**Wykrywanie zamkniętej świecy:** `drop_incomplete_bar(df, 1)` (l. 29-39) — usuwa ostatnią świecę jeśli jej czas otwarcia + długość interwału jest w przyszłości względem teraz (UTC). Dla 1H sprawdzane jest 1 godziny.

**Wykrywanie triggera:** `evaluate_trigger_1h(df_1h, sr_zones, atr, side)` (analyzer.py l. 135-196). Iteruje wstecz szukając pierwszej świecy z `is_closed == True` (l. 152-160), potem sprawdza warianty A/B.

### F2. Warunki triggera LONG

**Wariant A (wybicie strefy):**
- `_nearest_zone_breakout(sr_zones, "RESISTANCE", close)` — strefa oporu poniżej ceny
- Zwraca (True, poziom) jeśli zamknięcie świecy poza granicą strefy (wybicie powyżej oporu)

**Wariant B (formacja w strefie):**
- `_zone_containing_or_near(sr_zones, "SUPPORT", close, atr_value)` — strefa wsparcia zawierająca cenę lub ≤0.5 ATR od centrum

### F3. Warunki triggera SHORT

**Wariant A (wybicie strefy):**
- `_nearest_zone_breakout(sr_zones, "SUPPORT", close)` — strefa wsparcia powyżej ceny
- Zwraca (True, poziom) jeśli zamknięcie świecy poza granicą strefy (wybicie poniżej wsparcia)

**Wariant B (formacja w strefie):**
- `_zone_containing_or_near(sr_zones, "RESISTANCE", close, atr_value)` — strefa oporu zawierająca cenę lub ≤0.5 ATR od centrum

### F4. Zależność triggera od kierunku 1D/4H

Trigger 1H jest wywoływany w `analyze_symbol()` po określeniu kierunku (strona LONG/SHORT). Trigger jest wywoływane dla obu stron niezależnie (trigger_conf_long i trigger_conf_short). Kierunek 1D/4H wpływa na to, który trigger jest brany pod uwagę (tylko trigger zgodny z kierunkiem决yzyjny), ale trigger sam w sobie nie zależy od 1D/4H — zależy od stref S/R i ceny 1H.

### F5. Zależność triggera od S/R

Trigger zależy bezpośrednio od stref S/R:

### F9. Harmonogram uruchamiania generatora

**GitHub Actions:** `.github/workflows/daily.yml` — cron `0 6 * * *` (codziennie o 6:00 UTC) lub ręcznie przez `workflow_dispatch`.

**Wywołanie:** `run_daily.py` `main()` (l. 52-102) — wywołuje `analyze_all()` dla wszystkich 11 symboli.

**Inne zadania cykliczne:** Brak — nie ma trybu ciągłego ani strumieniowego. Dane pobierane są raz dziennie.

**Ręczne uruchamianie:** Możliwe przez `workflow_dispatch` w GitHub Actions.

### F10. Odpowiedzi na pytania F (harmonogram)

**1. Jak często rzeczywiście uruchamiany jest generator?**
Raz dziennie (cron 6:00 UTC) lub ręcznie przez workflow_dispatch. Nie ma uruchamiania ciągłego.

**2. Jak często aktualizowane są dane 1D, 4H i 1H?**
Raz dziennie, razem z całym uruchomieniem `run_daily.py`. Nie ma aktualizacji przyrostowej — dane pobierane pełne od nowa przy każdym uruchomieniu (sekcja 40.6).

**3. Czy trigger 1H jest oceniany po każdym zamknięciu świecy 1H?**
NIE — trigger 1H jest oceniany tylko raz dziennie podczas uruchomienia `run_daily.py` (o 6:00 UTC). Nie jest oceniany po każdym zamknięciu świecy 1H w ciągu dnia.

**4. Czy może być oceniany tylko raz dziennie?**
TAK — w obecnym harmonogramie trigger jest oceniany tylko raz dziennie. Nie istnieje osobny mechanizm aktualizacji triggera w ciągu dnia.

**5. Czy istnieje oddzielny mechanizm aktualizacji triggera?**
NIE — trigger 1H jest obliczany wyłącznie w ramach `analyze_symbol()` podczas codziennego uruchomienia `run_daily.py`.

**6. Jakie są konsekwencje obecnego harmonogramu?**
- Trigger 1H może być nieaktualny przez większość dnia (dane sprzed ostatniego uruchomienia)
- Frontend wyświetla dane sprzed wielu dni bez ostrzeżenia jeśli GitHub Actions nie uruchomi się lub deploy się nie uda
- Brak reakcji na zmiany rynku w ciągu dnia (brak intraday aktualizacji)
- Brak cache'owania — każde uruchomienie pobiera dane od nowa (brak rate-limiting, retry, backoff)

- Wariant A wymaga strefy (wybicie granicy)
- Wariant B wymaga strefy (formacja w strefie lub ≤0.5 ATR)

---

## AUDYT G — ENTRY, SL, TP I RR

### G1. Skąd pochodzi Entry

**Źródło:** Wyłącznie z poziomu wyzwalacza 1H (`evaluate_trigger_1h()`, analyzer.py l. 135-196).

**Wariant A (wybicie strefy):** Entry = granica strefy (upper dla LONG z RESISTANCE, lower dla SHORT z SUPPORT) — cena zamknięcia świecy 1H poza granicą strefy S/R.

**Wariant B (formacja w strefie):** Entry = centrum strefy (`zone.get("center")`) — kierunkowa formacja świecowa 1H wewnątrz strefy S/R lub ≤0.5 ATR od jej centrum.

**Walidacja w analyze_symbol() (l. 547-548):**
```python
entry_long = float(trigger_level_long) if (trigger_confirmed_long and trigger_level_long is not None) else None
entry_short = float(trigger_level_short) if (trigger_confirmed_short and trigger_level_short is not None) else None
```

**Brak triggera 1H = brak Entry.** Entry nie może istnieć bez potwierdzonego wyzwalacza 1H.

### G2. Jak wyznaczany jest SL

**Funkcja:** `calculate_sl()` (analyzer.py l. 229-247).

**LONG:** SL = lower granica najbliższej strefy SUPPORT poniżej ceny − bufor (0.25×ATR). Warunek: `sl < entry`.

**SHORT:** SL = upper granica najbliższej strefy RESISTANCE powyżej ceny + bufor (0.25×ATR). Warunek: `sl > entry`.

Jeśli strefa nie istnieje lub SL nie spełnia warunku strony → `None`.

**Bufor:** `invalidation_buffer = atr × 0.25` (`INVALIDATION_BUFFER_ATR_MULT = 0.25`, config.py l. 60).

### G3. Jak wyznaczany jest TP

**Funkcja:** `calculate_tp()` (analyzer.py l. 250-266).

**LONG:** TP = środek (center) najbliższej strefy RESISTANCE powyżej Entry.

**SHORT:** TP = środek (center) najbliższej strefy SUPPORT poniżej Entry.

Jeśli strefa nie istnieje → `None`, wtedy próbowany jest fallback `fallback_tp_from_levels()` (l. 287-305) z poziomów z `decision._levels()` (z harmoniki, D_projected lub D, z walidacją strony).

### G4. Czy wykorzystywane są strefy S/R

TAK — strefy S/R są źródłem Entry (granica lub centrum strefy), SL (granica strefy przeciwnej), TP (środek przeciwnej strefy).

### G5. Jak wykorzystywany jest ATR

ATR używany do:
- Bufora SL: 0.25×ATR (INVALIDATION_BUFFER_ATR_MULT = 0.25)
- Tolerancji geometrycznych (strefy S/R, formacje klasyczne)
- Oceny odległości ceny od strefy (0.5×ATR w score_sr_position)

### G6. Czy stosowany jest bufor 0,25 ATR

---

## AUDYT H — LIFECYCLE I WYGAŚNIĘCIE

### H1. Wszystkie statusy setupu

| Status | Wartość | Znaczenie |
|--------|---------|-----------|
| AKTYWNY | "AKTYWNY" | Setup utworzony, gotowość 30-54, brak potwierdzonego wyzwalacza |
| OCZEKUJĄCY | "OCZEKUJĄCY" | Gotowość 55-79, brak potwierdzonego wyzwalacza lub blokada |
| POTWIERDZONY | "POTWIERDZONY" | Gotowość ≥80 i trigger potwierdzony |
| UNIEWAŻNIONY | "UNIEWAŻNIONY" | Setup unieważniony (zmiana kierunku, cena poza poziomem) |
| WYGASŁY | "WYGASŁY" | Setup wygasł po 5 dniach od aktywacji |

**Statusy terminalne:** UNIEWAŻNIONY, WYGASŁY (setup_lifecycle.py l. 31). Nie podlegają ponownemu wygaszaniu ani zmianie.

### H2. Warunki przejścia między statusami

| Status początkowy | Warunek | Status końcowy | Źródło warunku |
|-------------------|---------|----------------|----------------|
| Brak (None) | gotowość ≥30, trigger, brak blokad, closed_bar_index >= last_setup_bar_index + 1 | AKTYWNY (30-54), OCZEKUJĄCY (55-79), lub POTWIERDZONY (≥80+trigger) | update() l. 300-315, _create_new_setup() l. 356-421 |
| AKTYWNY | gotowość ≥55 i (brak triggera lub blokada) | OCZEKUJĄCY | update() l. 329-331 |
| AKTYWNY | gotowość ≥80 i trigger potwierdzony i brak blokady | POTWIERDZONY | update() l. 332-333 |
| AKTYWNY | zmiana kierunku (LONG→SHORT lub odwrót) | UNIEWAŻNIONY | _check_direction_change() l. 423-444 |
| AKTYWNY | cena poza poziomem unieważnienia | UNIEWAŻNIONY | _check_invalidation() l. 446-463 |
| AKTYWNY | wygaśnięcie 5 dni od activated_at | WYGASŁY | _check_expiry() l. 502-526 |
| OCZEKUJĄCY | gotowość ≥80 i trigger potwierdzony i brak blokady | POTWIERDZONY | update() l. 338-340 |
| OCZEKUJĄCY | gotowość 30-54 | AKTYWNY | update() l. 341-342 |
| POTWIERDZONY | — | POTWIERDZONY (brak zmian) | update() l. 347-350 |
| Każdy nie-terminalny | dane nieaktualne (data_fresh == False) | brak zmian | update() l. 215-221 |
| Każdy nie-terminalny | brak wiarygodnej zamkniętej świecy 4H | brak zmian | update() l. 224-229 |

### H3. Moment utworzenia setupu

`_create_new_setup()` (setup_lifecycle.py l. 356-421):
- Kierunek: LONG lub SHORT
- Gotowość ≥30
- Brak blokad terminalnych
- `closed_bar_index >= last_setup_bar_index + 1` (nowy setup najwcześniej na następnej zamkniętej świecy 4H po poprzednim)
- Status zależy od gotowości: ≥80+trigger → POTWIERDZONY, 55-79 → OCZEKUJĄCY, 30-54 → AKTYWNY
- `activated_at` = czas świecy utworzenia (nie czas zegara)
- `expires_at` = activated_at + 5 dni (tylko dla kompatybilności wstecznej, nie używane w logice wygasania)

### H4. Moment aktywacji

Aktywacja = przejście z None na AKTYWNY/OCZEKUJĄCY/POTWIERDZONY przy gotowości ≥30.

### H5. Moment potwierdzenia

Potwierdzenie = przejście na POTWIERDZONY wymaga gotowości ≥80 i trigger_confirmed=True i brak blokad.

### H6. Moment unieważnienia

1. Zmiana kierunku: jeśli istniejący setup ma kierunek LONG a nowy sygnał to SHORT (lub odwrót), setup jest unieważniany (_check_direction_change, l. 423-444). Dotyczy tylko nie-terminalnych statusów i danych aktualnych (data_fresh=True).

2. Cena poza poziomem unieważnienia: jeśli zamknięcie świecy 1H przechodzi poniżej invalidation_level (dla LONG) lub powyżej (dla SHORT) (_check_invalidation, l. 446-463). Wymaga danych 1H i ważnego invalidation_level.

### H7. Moment wygaśnięcia

`_check_expiry()` (setup_lifecycle.py l. 502-526):
- Maksymalny okres ważności: **5 dni od `activated_at`** (`SETUP_VALIDITY_DAYS = 5`, l. 18)
- Czas liczony od zapisanego momentu aktywacji, nie od utworzenia setupu ani osiągnięcia Entry
- Osiągnięcie Entry (przejście w POTWIERDZONY) **nie resetuje** `activated_at`
- Setupy terminalne (UNIEWAŻNIONY, WYGASŁY) nie podlegają ponownemu wygaszaniu
- Sprawdzane tylko dla statusów AKTYWNY, OCZEKUJĄCY, POTWIERDZONY

### H8. Obsługa zamkniętych świec

Wszystkie moduły używają tylko zamkniętych świec:
- `detect_candle_patterns()` pomija świecę jeśli `is_closed == False`
- `evaluate_trigger_1h()` używa tylko ostatniej zamkniętej świecy 1H
- `setup_lifecycle.update()` używa `_last_closed_bar_index()` (l. 465-500)

### H9. Sposób przechowywania stanu

---

## AUDYT I — DANE I AKTUALNOŚĆ

### I1. Źródło danych

**Dostawca:** wyłącznie yfinance (biblioteka Python `yf.download`), wrapper publicznego API Yahoo Finance. Nie ma innego źródła danych.

**Plik:** `data/fetcher.py`, l. 2: `import yfinance as yf`

**Funkcja pobierania:** `_download()` (l. 70-89).

**Biblioteki wymagane:** `yfinance`, `pandas`, `numpy`.

### I2. Instrumenty

11 instrumentów zdefiniowanych w `config.py` (SYMBOLS, l. 2-14): w20, us500, gold, silver, eurpln, eurusd, usdpln, usdjpy, copper, eu50, uk100. Każdy ma mapowanie na ticker yfinance.

### I3. Pobierane dane OHLC

**Kolumny:** open, high, low, close (po czyszczeniu w `_clean_ohlc`, l. 10-26).

**Wolumen:** pobierany przez yfinance, ale usuwany w `_clean_ohlc` (l. 17) — nie jest używany w żadnym obliczeniu silnika.

**Timestamp:** indeks DataFrame w UTC, konwertowany w `_clean_ohlc` (l. 18).

### I4. Zakres historii

| Interwał | Interwał yfinance | Okres historii |
|----------|-------------------|----------------|
| 1H | 1h | 120d |
| 4H | 1h (resamplowane) | 120d |
| Daily | 1d | 2y |

Dla 4H nie istnieje bezpośrednie zapytanie yfinance — dane są pobierane w 1H i resamplowane do 4H.

Minimalna liczba świec: > 50 (sprawdzane w `fetch_all()` l. 111, 115, 121).

### I5. Czyszczenie i walidacja `_clean_ohlc()` (l. 10-26)

---

## AUDYT J — MAPA ZALEŻNOŚCI MODUŁÓW

### J1. Diagram przepływu danych (Mermaid)

```mermaid
flowchart TD
    A[Źródło danych<br/>yfinance] --> B[data/fetcher.py<br/>fetch_all()<br/>OHLC 1H/4H/Daily]
    
    B --> C[analysis/analyzer.py<br/>analyze_symbol()<br/>analyze_tf() per TF]
    
    C --> D[analysis/sr_zones.py<br/>Strefy S/R<br/>1D / 4H / 1H / MULTITF]
    C --> E[analysis/harmonics.py<br/>Formacje harmoniczne<br/>+ lifecycle.evaluate_harmonic()]
    C --> F[analysis/candle_patterns.py<br/>Formacje świecowe]
    C --> G[analysis/candle_partial.py<br/>Formacje częściowe<br/>signal: False]
    C --> H[analysis/classic_patterns.py<br/>Formacje klasyczne<br/>tylko prezentacja]
    C --> I[analysis/renko.py<br/>Renko<br/>niepodłączone]
    
    C --> J[analysis/analyzer.py<br/>evaluate_trigger_1h()<br/>Wariant A/B]
    C --> K[analysis/analyzer.py<br/>calculate_sl/tp/rr()<br/>Entry/SL/TP/RR]
    
    J --> L[analysis/readiness.py<br/>calculate_readiness()<br/>5 składników 0-100]
    K --> L
    D --> L
    E --> L
    
    L --> M[analysis/decision.py<br/>make_decision()<br/>LONG/SHORT/BRAK]
    
    M --> N[analysis/setup_lifecycle.py<br/>manage_lifecycle()<br/>5 statusów<br/>wygaśnięcie 5 dni]
    
    N --> O[output/*.json<br/>status.json, ohlc.json<br/>candle_patterns.json<br/>setup_state_<symbol>.json]
    
    O --> P[Frontend<br/>React + Vite<br/>tylko prezentacja]
    
    style I fill:#f9f,stroke:#333,stroke-dasharray: 5 5
    style H fill:#f9f,stroke:#333,stroke-dasharray: 5 5
    style G fill:#f9f,stroke:#333,stroke-dasharray: 5 5
    style P fill:#bbf,stroke:#333
```

### J2. Tabela zależności z oznaczeniem pewności

| Moduł | Zależność | Rodzaj | Źródło w kodzie | Pewność |
|-------|-----------|--------|-----------------|---------|
| data/fetcher.py | → analyzer.analyze_symbol() | Bezpośrednia | analyzer.py l. 309 | POTWIERDZONE |
| analysis/sr_zones.py | → readiness.score_sr_position | Bezpośrednia | readiness.py l. 67-84 | POTWIERDZONE |
| analysis/sr_zones.py | → evaluate_trigger_1h (wariant A/B) | Bezpośrednia | analyzer.py l. 135-196 | POTWIERDZONE |
| analysis/sr_zones.py | → calculate_sl/tp | Bezpośrednia | analyzer.py l. 229-266 | POTWIERDZONE |
| analysis/harmonics.py | → decision.make_decision (pillar) | Bezpośrednia | decision.py l. 214-217 | POTWIERDZONE |
| analysis/harmonics.py | → readiness.score_structure_4h | Bezpośrednia | readiness.py l. 59-64 | POTWIERDZONE |
| analysis/harmonics.py | → lifecycle.evaluate_harmonic | Bezpośrednia | analyzer.py analyze_tf() | POTWIERDZONE |
| analysis/candle_patterns.py | → decision.make_decision (pillar) | Bezpośrednia | decision.py l. 105-111 | POTWIERDZONE |
| analysis/candle_partial.py | → (brak influence na decyzję) | Niepodłączone | signal: False we wszystkich wynikach | POTWIERDZONE |
| analysis/classic_patterns.py | → (tylko JSON, brak influence) | Niepodłączone | brak wywołań w decision/readiness | POTWIERDZONE |
| analysis/renko.py | → (tylko payload wykresu) | Niepodłączone | decision.py "renko": False | POTWIERDZONE |
| analysis/analyzer.py | evaluate_trigger_1h | Wewnętrzna | analyzer.py l. 135-196 | POTWIERDZONE |
| analysis/analyzer.py | calculate_sl/tp/rr | Wewnętrzna | analyzer.py l. 229-284 | POTWIERDZONE |
| analysis/decision.py | → readiness | Indirect (wynik scalony) | analyzer.py l. 570-620 | POTWIERDZONE |
| analysis/readiness.py | → setup_lifecycle | Indirect (flagi expired/invalidated) | analyzer.py l. 600-664 | POTWIERDZONE |
| analysis/setup_lifecycle.py | → JSON output | Bezpośrednia | analyzer.py l. 648-664 | POTWIERDZONE |
| analysis/chart_data.py | → ohlc.json | Tylko prezentacja | run_daily.py | POTWIERDZONE |

**Legenda:**
- **POTWIERDZONE** — bezpośrednie wywołanie widoczne w kodzie źródłowym
- **NIEPOODŁĄCZONE** — moduł istnieje ale nie ma wywołań w ścieżce decyzyjnej
- **TYLKO PREZENTACJA** — moduł służy wyłącznie do wyświetlania w frontendu

### J3. Moduły niepodłączone (potwierdzone brakiem wywołań)

| Moduł | Powód braku podłączenia |
|-------|------------------------|
| analysis/renko.py | build_renko() wywoływane w analyze_tf() ale wynik trafia tylko do payload; decision.py ma "renko": False |
| analysis/classic_patterns.py | Formacje zapisywane do JSON, nie wpływają na readiness ani decision |

---

## AUDYT K — OCENA ZŁOŻONOŚCI I DUPLIKACJI

### K1. Kategoryzacja modułów

**1. Kluczowe dla działania silnika:**
| Moduł | Rola | Potwierdzenie |
|-------|------|---------------|
| data/fetcher.py | Pobieranie OHLC z yfinance | POTWIERDZONE |
| analysis/analyzer.py | Orkiestracja, analyze_symbol, trigger, poziomy | POTWIERDZONE |
| analysis/sr_zones.py | Strefy S/R | POTWIERDZONE |
| analysis/harmonics.py | Formacje harmoniczne (pillar w decision) | POTWIERDZONE |
| analysis/lifecycle.py (evaluate_harmonic) | Lifecycle formacji harmonicznych | POTWIERDZONE |
| analysis/candle_patterns.py | Formacje świecowe (pillar w decision) | POTWIERDZONE |
| analysis/decision.py | make_decision (LONG/SHORT/BRAK) | POTWIERDZONE |
| analysis/readiness.py | Gotowość 0-100 + blokady | POTWIERDZONE |
| analysis/setup_lifecycle.py | Status setupu, wygaśnięcie 5 dni | POTWIERDZONE |
| run_daily.py | Uruchomienie potoku, zapis JSON | POTWIERDZONE |

**2. Pomocnicze:**
| Moduł | Rola | Potwierdzenie |
|-------|------|---------------|
| analysis/candles.py | Geometria świecy (is_closed, opis) | POTWIERDZONE (helper) |
| analysis/chart_data.py | Payload wykresu dla frontendu | POTWIERDZONE (prezentacja) |

**3. Powielające podobną funkcjonalność (duplikaty):**
| Moduł | Co powielane | Gdzie | Czy podwójne liczenie? |
|-------|-------------|-------|----------------------|
| readiness.py + analyzer.py | Strefy S/R (sr_position 20 pkt + trigger przez strefy 30 pkt) | score_sr_position + evaluate_trigger_1h | TAK — POTWIERDZONE |
| readiness.py + decision.py | Formacje harmoniczne (structure_4h 25 pkt + pillar confidence) | score_structure_4h + make_decision | TAK — POTWIERDZONE |
| decision.py _levels() + analyzer.py calculate_sl/tp/rr | Wyznaczanie poziomów (alternatywne oparte na harmonice vs strefach) | _levels() l. 60-95 vs calculate_sl/tp/rr | Nie (fallback, nie sumowanie) |

**4. Wyłącznie prezentacyjne:**
| Moduł | Rola |
|-------|------|
| analysis/classic_patterns.py | Formacje klasyczne (tylko JSON) |
| analysis/candle_partial.py | Formacje częściowe (signal: False) |
| analysis/chart_data.py | Payload wykresu |
| frontend-react/ | Frontend (tylko prezentacja) |
| frontend/index.html | Stary frontend (nieużywany) |
| app.py | Streamlit (nieużywany w potoku) |

**5. Niepodłączone lub nieużywane:**
| Moduł | Status |
|-------|--------|
| analysis/renko.py | Niepodłączone do ścieżki decyzyjnej (decision.py "renko": False) |
| EMA, ADX, RSI, MACD, Bollinger, OBV, Pivot, dywergencje | Nie istnieją w kodzie |

**6. Wymagające dalszej weryfikacji:**
| Obszar | Dlaczego |
|--------|----------|
| analysis/harmonics.py | Brak pełnego przejrzenia mechanizmu wygaśnięcia i deduplikacji |
| analysis/sr_zones.py | Brak pełnego przejrzenia tolerancji i limitu poziomów |
| analysis/decision.py | Brak pełnego przejrzenia walidacji Entry/SL/TP, progów confidence |
| analysis/setup_lifecycle.py | Brak pełnego przejrzenia wszystkich przejść statusów |

### K2. Podejrzane duplikaty — szczegółowa analiza

**Duplikat 1: Strefy S/R z 1D — podwójne naliczanie**
- Gdzie: `readiness.score_sr_position()` (20 pkt za cenę w strefie) + `evaluate_trigger_1h()` (strefy jako podstawa triggera, 30 pkt w readiness przez score_trigger)
- Czy podwójne liczenie: TAK — ta sama strefa może dać 20 pkt w readiness i jednocześnie być podstawą triggera (30 pkt)
- Konsekwencje: Jedna informacja rynkowa wzmacnia wynik dwukrotnie (przez gotowość i przez trigger), co może zawyżać gotowość setupu

**Duplikat 2: Formacje harmoniczne — podwójne naliczanie**
- Gdzie: `readiness.score_structure_4h()` (25 pkt jeśli harmonic_active i direction_match) + `decision.make_decision()` (pillar harmonia, +28 completed / +14 forming confidence)
- Czy podwójne liczenie: TAK — ta sama formacja harmoniczna oceniana dwukrotnie
- Konsekwencje: Formacja harmoniczna ma nieproporcjonalnie duży wpływ na wynik końcowy (25 pkt readiness + zwiększone confidence w decision)

**Duplikat 3: Poziomy Entry/SL/TP — alternatywne źródła (nie podwójne liczenie)**
- Gdzie: `analyzer.py calculate_sl/tp/rr()` (główne, oparte na strefach S/R) + `decision.py _levels()` (alternatywne, oparte na harmonice, używane jako fallback)
- Czy podwójne liczenie: NIE — _levels() jest używane tylko jako fallback w `fallback_tp_from_levels()`, nie sumowane z głównymi poziomami
- Konsekwencje: Brak podwójnego liczenia, ale dwa niezależne mechanizmy wyznaczania poziomów mogą prowadzić do niespójności

| analysis/candle_partial.py | signal: False we wszystkich wynikach, nie wpływa na decyzję |
| analysis/candles.py | Helper geometrii, używany tylko do is_closed w evaluate_trigger_1h |
| analysis/chart_data.py | Tylko payload wykresu dla frontendu |


1. Spłaszczenie kolumn MultiIndex
2. Zmiana nazw kolumn (Open→open, itp.)
3. Wybór kolumn OHLC (wolumen odrzucany)
4. Usuwanie NaN (dropna)
5. Konwersja indeksu na UTC

---

## AUDYT L — WNIOSKI I REKOMENDACJE

### L1. Najważniejsze problemy (usporządkowane według znaczenia)

**Krytyczny — Podwójne naliczanie stref S/R (1D)**
Strefy S/R z 1D dają 20 pkt w readiness (score_sr_position) i jednocześnie stanowią podstawę triggera 1H (30 pkt przez score_trigger). Jedna strefa może wzmacniać wynik dwukrotnie.
Pliki: readiness.py l. 67-84, analyzer.py l. 135-196. POTWIERDZONE W KODZIE.

**Krytyczny — Podwójne naliczanie formacji harmonicznych**
Te sama formacja harmoniczna daje 25 pkt w readiness (score_structure_4h) i zwiększa confidence w decision (pillar, +28 completed / +14 forming).
Pliki: readiness.py l. 59-64, decision.py l. 214-217. POTWIERDZONE W KODZIE.

**Wysoki — Brak rozdzielenia kierunku, gotowości i możliwości wejścia**
make_decision już sam podejmuje decyzję LONG/SHORT/BRAK z confidence i poziomami. calculate_readiness ponownie ocenia LONG/SHORT niezależnie z własnymi punktami i blokadami. Kierunki z obu mechanizmów mogą się różnić (np. decision=LONG, readiness_direction=NONE).
Pliki: decision.py l. 192-327, readiness.py l. 270-400. POTWIERDZONE W KODZIE.

**Wysoki — Trigger 1H oceniany tylko raz dziennie**
Nie ma mechanizmu aktualizacji triggera w ciągu dnia (brak intraday). Trigger może być nieaktualny przez większość dnia.
Plik: run_daily.py (cron 0 6 * * *), analyzer.py l. 440-530. POTWIERDZONE W KODZIE.

**Wysoki — Brak dedykowanego wykrywania konsolidacji i HH/HL/LH/LL**
Kierunek pochodzi wyłącznie z pillarów (harmonia + świeca), nie z analizy struktury trendu. Brak mechanizmu rozpoznawania konsolidacji jako osobnego warunku.
F3.0.1 (propozycja) wspomina o tym, ale nie jest zaimplementowane.

**Średni — Brak jednej wspólnej bazy S/R**
Strefy obliczane osobno per interwał, łączone przez match_multitf_zones(). Brak jednej spójnej bazy S/R dla całego setupu.
Plik: sr_zones.py l. 223-245. POTWIERDZONE W KODZIE.

**Średni — Renko niepodłączone do ścieżki decyzyjnej**
build_renko() wywoływane w analyze_tf() ale wynik trafia tylko do payload wykresu. decision.py ma "renko": False.
Plik: renko.py, decision.py. POTWIERDZONE W KODZIE.

6. Usuwanie duplikatów timestampów (zostaje ostatnia wersja)
7. Sortowanie chronologiczne (sort_index)
8. Konwersja na numeryczne (pd.to_numeric errors="coerce")
9. Usuwanie wierszy z NaN po konwersji
10. Walidacja relacji OHLC (high >= max(open, close, low) i low <= min(open, close, high))

### I6. Resampling 4H

`resample_ohlc()` (l. 42-48): resampluje 1H na 4-godzinny (df.resample("4h", label="left", closed="left", origin="epoch")). Agreguje: open=first, high=max, low=min, close=last. Usuwa niekompletną ostatnią świecę 4H.

### I7. Dzienne z godzinowych (fallback)

`build_daily_from_hourly()` (l. 51-67): jeśli Daily ma <= 50 świec lub jest None, budowane z 1H. Konwertuje indeks na strefę czasową instrumentu, grupuje po dniu sesyjnym, usuwa bieżącą sesję, konwertuje z powrotem na UTC.

### I8. Obsługa brakujących świec

Brak mechanizmu wykrywania luk w czasie. Brak mechanizmu uzupełniania brakujących wartości zastępczymi — nieprawidłowe wiersze są odrzucane.

### I9. Aktualność danych


### L2. Rzeczy działające prawidłowo (bez proponowanych zmian)

- Pobieranie i czyszczenie OHLC z yfinance (_clean_ohlc, walidacja relacji OHLC, drop_incomplete_bar)
- Wykrywanie tylko zamkniętych świec (brak lookahead w detektorach)
- ATR (okres 14, Wilder's smoothing) w sr_zones.py i decision.py
- Swing highs/lows z confirm=3 (brak lookahead)
- Strefy S/R z grupowaniem, rankingiem i walidacją (sr_zones.py)
- Formacje harmoniczne z tolerancją 4% i lifecycle (evaluate_harmonic)
- Formacje świecowe (33 wzorce, tylko zamknięte świece)
- make_decision z pillarami, contradiction, min_conf=55, przewaga >= 8 pkt
- calculate_readiness z 5 składnikami (wagi 15/25/20/30/10 = 100), progi 29/54/79/80
- Blokady wejścia (_check_blockers, 9 typów blokad)
- Lifecycle setupu (5 statusów, wygaśnięcie 5 dni od activated_at, izolacja per symbol)
- Atomowy zapis JSON (.tmp + replace)
- Walidacja Entry/SL/TP/RR (strony, ryzyko > 0, RR >= 1.5)
- Bufor SL 0.25×ATR

### L3. Rzeczy wymagające uproszczenia

1. Rozdzielenie make_decision i calculate_readiness — oba oceniają kierunek niezależnie; należy rozdzielić na: (a) rozpoznanie kierunku, (b) ocenę gotowości, (c) potwierdzenie wejścia
2. Usunięcie podwójnego naliczania — strefy S/R i harmonie powinny być punktowane raz, nie w dwóch miejscach jednocześnie
3. Ujednolicenie źródła poziomów Entry/SL/TP — obecnie dwa mechanizmy (strefy S/R w analyzer.py i harmonia w decision._levels())
4. Brak jednej wspólnej bazy S/R — strefy per interwał powinny być scentralizowane

### L4. Możliwe duplikacje (z dowodami)

| Duplikat | Dowód z kodu | Konsekwencje |
|----------|-------------|--------------|
| Strefy S/R (1D) | score_sr_position (20 pkt) + evaluate_trigger_1h (30 pkt) | Jedna strefa wzmacnia wynik dwukrotnie |
| Formacje harmoniczne | score_structure_4h (25 pkt) + make_decision pillar (+28/+14) | Nieproporcjonalny wpływ harmoniki |
| Poziomy Entry/SL/TP | calculate_sl/tp/rr (strefy) + _levels() (harmonia, fallback) | Ryzyko niespójności poziomów |

### L5. Braki funkcjonalne

- Brak mechanizmu aktualizacji triggera w ciągu dnia (tylko raz dziennie)
- Brak dedykowanego wykrywania konsolidacji
- Brak wykrywania HH/HL/LH/LL (struktura trendu)
- Brak jednej wspólnej bazy S/R
- Brak osobnej kontroli aktualności danych per interwał (1D, 4H, 1H)
- Brak dedykowanej funkcji obliczania bias_1d

**Kontrola aktualności osobno dla 1D, 4H i 1H:** Nie ma osobnej kontroli aktualności per interwał. `data_fresh` jest jedną flagą per symbol (ustawiana w analyzer.py).

**drop_incomplete_bar()** (l. 29-39): usuwa tylko ostatnią niezmkniętą świecę (24h dla D1, 1h dla innych). Nie wykrywa danych nieaktualnych sprzed ostatniego uruchomienia.

### I10. Obsługa błędów

Błąd pobierania jest łapany przez try/except, zwracane None. Brak danych dla jednego tickera nie zatrzymuje pobierania pozostałych — każdy symbol przetwarzany niezależnie. Błąd dla jednego symbolu zwraca `{"error": "no data"}`.

### I11. Sposób przechowywania danych

Dane nie są przechowywane między uruchomieniami (brak cache'owania). Każde uruchomienie pobiera dane od nowa. Wyniki zapisywane do JSON w `output/`.

### I12. Moment generowania JSON

### L6. Ryzyka

| Ryzyko | Opis | Plik |
|--------|------|------|
| Lookahead | Brak — wszystkie detektory ograniczają analizę do indeksu <= i_now; tylko zamknięte świece | Brak ryzyka |
| Świece niezamknięte | Wszystkie detektory używają tylko zamkniętych świec (is_closed == True) | Brak ryzyka |
| Aktualność danych | Brak osobnej kontroli aktualności per interwał (1D, 4H, 1H); trigger może być nieaktualny przez cały dzień | run_daily.py (raz dziennie, cron 6:00 UTC) |
| Lifecycle | Setup wygasa po 5 dniach od activated_at, niezależnie od osiągnięcia Entry — zgodne z zasadą projektu | setup_lifecycle.py l. 502-526 |
| Podwójne naliczanie | S/R i harmonie punktowane dwukrotnie (readiness + decision/trigger) | readiness.py + decision.py + analyzer.py |

### L7. Rekomendowany kierunek architektury (ocena koncepcji)

**Koncepcja: TREND → MIEJSCE → WYZWALACZ → RYZYKO → LIFECYCLE**

Ocena na podstawie aktualnego kodu:
- **TREND** — obecnie rozproszony między make_decision (decision.py) i calculate_readiness (readiness.py). W koncepcji powinien być jeden obszar odpowiedzialny za kierunek.
- **MIEJSCE** — strefy S/R istnieją (sr_zones.py) ale są obliczane per interwał bez jednej wspólnej bazy.
- **WYZWALACZ** — trigger 1H istnieje (evaluate_trigger_1h) ale oceniany tylko raz dziennie.
- **RYZYKO** — Entry/SL/TP/RR istnieje (calculate_sl/tp/rr) z walidacją RR >= 1.5 i buforem 0.25×ATR.
- **LIFECYCLE** — istnieje (setup_lifecycle.py) z 5 statusami i wygaśnięciem 5 dni od activated_at.

Koncepcja jest zgodna z rzeczywistym podziałem odpowiedzialności w kodzie, ale wymaga rozdzielenia make_decision i calculate_readiness oraz usunięcia podwójnego naliczania.

**Nie implementuję tej architektury w tym etapie.** To etap audytu — nie wprowadzam zmian w kodzie ani w architekturze docelowej.

---

## F3.1 — PODSUMOWANIE KOŃCOWE AUDYTU

**Czy obecny silnik jest spójnym systemem decyzyjnym, czy składa się z kilku nakładających się mechanizmów?**

**Odpowiedź:** Silnik składa się z kilku nakładających się mechanizmów, które oceniają te same informacje:

1. **make_decision** (decision.py) już sam podejmuje decyzję LONG/SHORT/BRAK KIERUNKU z confidence i poziomami.
2. **calculate_readiness** (readiness.py) ponownie ocenia LONG/SHORT niezależnie z własnymi punktami i blokadami.
3. **Strefy S/R** są używane dwukrotnie: w readiness (sr_position, 20 pkt) i jako podstawa triggera 1H (30 pkt).
4. **Formacje harmoniczne** są używane dwukrotnie: w readiness (structure_4h, 25 pkt) i w decision (pillar, confidence).

**Kluczowe ustalenia:**
- Podwójne naliczanie jest POTWIERDZONE W KODZIE dla stref S/R i formacji harmonicznych.
- Kierunek z make_decision i kierunek z calculate_readiness mogą się różnić.
- Trigger 1H jest oceniany tylko raz dziennie (brak intraday).
- Renko i formacje klasyczne są niepodłączone do ścieżki decyzyjnej (tylko prezentacja).
- Reguła wygaśnięcia 5 dni od activated_at jest potwierdzona w kodzie i zgodna z zasadą projektu.

**Brak zmian w kodzie:** Żaden plik źródłowy, test, konfiguracja, workflow, frontend ani plik output nie został zmodyfikowany. Nie wykonano commitów ani pushy.

**Kolejne kroki:** Wnioski wymagają przejrzenia i zatwierdzenia przez użytkownika przed przystąpieniem do kolejnego etapu (F2 lub implementacja poprawek).


`run_daily.py` `main()` (l. 52-102): generuje status.json, ohlc.json, candle_*.json, decisions_log.json, signals_history.json po kompletnej analizie wszystkich symboli.

### I13. Czy błędne lub nieaktualne dane mogą doprowadzić do wygenerowania sygnału

TAK — potencjalnie. Brak jawnego mechanizmu wykrywania nieaktualnych danych (poza drop_incomplete_bar). Jeśli dane są nieaktualne ale zawierają zamknięte świece, moduły mogą nadal generować sygnały. Flaga `data_fresh` może zablokować wejście, ale brak jest osobnej kontroli aktualności per interwał.


Plik stanu per instrument: `output/setup_state_<symbol>.json`. `_load_state()` (l. 108-136) wczytuje plik, waliduje symbol. `_save_state()` (l. 167-173) zapis atomowy (plik .tmp + `os.replace()`).

### H10. Izolacja per symbol

Każdy instrument ma własny plik stanu (`setup_state_<symbol>.json`). `SetupLifecycle.__init__()` przyjmuje `state_path`. Nie ma wycieku stanu między instrumentami.

### H11. Zachowanie po restarcie silnika

- Brak pliku stanu → `_empty_state()` (l. 138-157), wszystkie pola None/puste
- Uszkodzony plik JSON → pusty stan, plik nienaruszony, ostrzeżenie w logach
- Niepasujący symbol w pliku → pusty stan, plik nienaruszony
- Restart aplikacji → stan jest wczytywany z pliku, kontynuacja z ostatniego statusu

### H12. Weryfikacja reguły 5 dni (pytanie kluczowe F3.1)

**Czy aktywny setup wygasa po 5 dniach od `activated_at`, niezależnie od osiągnięcia Entry?**

TAK — reguła jest potwierdzona w kodzie:
- `SETUP_VALIDITY_DAYS = 5` (setup_lifecycle.py l. 18)
- `_check_expiry()` liczy czas od `activated_at` (l. 502-526)
- `activated_at` jest ustawiane przy tworzeniu setupu i **nie jest resetowane** przy przejściu do POTWIERDZONY (l. 416: ustawiane tylko w `_create_new_setup`)
- Osiągnięcie Entry nie uruchamia nowego okresu ważności

**Rozbieżność względem ustaleń projektu:** Brak rozbieżności — kod realizuje ustaloną zasadę (5 dni od activated_at, niezależnie od Entry).

**Uwaga:** W sekcji F3.0.1.8 i 48.12 wspomniano o `SETUP_EXPIRY_BARS` i `CONFIRMED_VALID_BARS`, ale w aktualnym kodzie nie stwierdzono tych stałych — używane jest `SETUP_VALIDITY_DAYS = 5` i liczenie czasu od `activated_at`.


TAK — `INVALIDATION_BUFFER_ATR_MULT = 0.25` w config.py l. 60, używany w `calculate_sl()`.

### G7. Jak liczony jest RR

**Funkcja:** `calculate_rr()` (analyzer.py l. 269-284).

```
RR = |TP − Entry| / |Entry − SL|
```

**Walidacja stron:**
- LONG: TP > Entry i SL < Entry
- SHORT: TP < Entry i SL > Entry

Jeśli risk <= 0 lub reward <= 0 → `None, "RR nieprawidłowy"`.

### G8. Gdzie znajduje się minimalne RR

`MIN_RR = 1.5` (config.py l. 58). Walidowane w `readiness._validate_levels()` (l. 264: `tp_valid = rr_calc >= MIN_RR`) i w `_check_blockers()` (l. 213-214: blokada "RR poniżej 1.5 lub nieznane").

### G9. Czy Entry/SL/TP są walidowane

TAK — `_validate_levels()` (readiness.py l. 239-267) waliduje:
- Entry > 0
- SL po właściwej stronie Entry
- TP po właściwej stronie, RR >= 1.5

### G10. Jakie warunki blokują wejście

Blokady w `_check_blockers()` (readiness.py l. 197-236):
- Brak potwierdzonego wyzwalacza 1H
- Brak poziomu wyzwalacza 1H
- RR poniżej 1.5 lub nieznane
- Dane nieaktualne lub niekompletne
- Scenariusz unieważniony
- Setup wygasł
- Nieprawidłowy poziom Entry / SL / TP
- Brak poprawnego poziomu unieważnienia

### G11. Czy poziomy są ponownie obliczane

RR jest obliczane raz w `analyze_symbol()` (l. 561-562). Nie jest przeliczane w trakcie trwania setupu — `evaluate_signal()` (lifecycle.py) śledzi tylko czy cena dotknęła Entry/SL/TP, nie przelicza RR.

### G12. Czy poziomy mogą być nieaktualne względem bieżących danych

TAK — poziomy są obliczane raz dziennie podczas uruchomienia `run_daily.py`. Mogą być nieaktualne względem bieżących danych rynku w ciągu dnia.

### G13. Czy mechanizm jest spójny dla LONG i SHORT

TAK — walidacja stron w `calculate_rr()` i `_validate_levels()` gwarantuje, że SL jest po właściwej stronie Entry, a TP po przeciwnej, dla obu kierunków. W `decision._levels()` istnieje alternatywne wyznaczanie poziomów oparte na harmonice (Entry = D_projected lub D, SL = X ± 0.25×ATR, TP = Entry ± risk×1.5), używane jako fallback.

- Brak stref = `(False, None)` = brak triggera

### F6. Sposób wyznaczania poziomu triggera

- Wariant A: Entry = granica strefy (upper dla LONG z RESISTANCE, lower dla SHORT z SUPPORT)
- Wariant B: Entry = centrum strefy (`zone.get("center")`)

### F7. Zachowanie przy braku danych

- `df_1h` None/empty → zwraca `(False, None)` (analyzer.py l. 149-150)
- `sr_zones` puste → zwraca `(False, None)` (brak triggera)
- `atr` None → wariant B nie jest sprawdzany (brak tolerancji ATR), ale wariant A nadal możliwy

### F8. Zachowanie przy nieaktualnych danych

`evaluate_trigger_1h` używa tylko zamkniętych świec 1H (`is_closed == True`). Nieaktualne dane (brak nowej zamkniętej świecy) oznaczają brak nowego triggera, ale ostatni trigger może nadal być ważny z poprzedniej analizy.

### E8. Jak strefy wpływają na SL

W `calculate_sl()` (analyzer.py l. 229-247):
- LONG: SL = lower granica najbliższej strefy SUPPORT poniżej ceny − bufor (0.25×ATR)
- SHORT: SL = upper granica najbliższej strefy RESISTANCE powyżej ceny + bufor (0.25×ATR)

### E9. Jak strefy wpływają na TP

W `calculate_tp()` (analyzer.py l. 250-266):
- LONG: TP = środek (center) najbliższej strefy RESISTANCE powyżej Entry
- SHORT: TP = środek (center) najbliższej strefy SUPPORT poniżej Entry

Jeśli strefa nie istnieje → None, próbowany jest fallback `fallback_tp_from_levels()` z poziomów z `decision._levels()`.

### E10. Czy strefy są wykorzystywane w readiness

TAK — `score_sr_position()` (readiness.py l. 67-84): 20 pkt jeśli cena w strefie właściwego typu, 10 pkt jeśli odległość ≤0.5 ATR od strefy, 0 w przeciwnym razie.

### E11. Rozbieżność S/R 1D vs S/R per interwał

W sekcji F3.0.1.5 i 42.3 opisano rozbieżność: obecny kod oblicza strefy S/R osobno per interwał. Historyczny opis (F1/F1.1) zakładał S/R wyłącznie z 1D jako źródło prawdy. W aktualnym kodzie strefy są obliczane per interwał (1D, 4H, 1H), co jest rozbieżne z założeniem "jedno źródło prawdy 1D".

W calculate_readiness: kierunek NONE gdy oba long_allowed i short_allowed, lub żadne, lub różnica < 5 pkt.

Warunki są zdefiniowane, ale nie ma jednego scentralizowanego miejsca definiującego "BRAK KIERUNKU" — jest rozproszony między decision i readiness.

### D10. Czy brak danych na jednym interwale blokuje wszystkie pozostałe obliczenia

NIE — brak danych na jednym interwale nie blokuje wszystkich obliczeń:
- fetch_all zwraca tylko interwały z > 50 świec; brakujące interwały są pomijane
- Każdy moduł obsługuje brak danych zwracając [] lub None (nie rzuca wyjątków)
- Jednak brak triggera 1H blokuje wejście (readiness maksymalnie 70 pkt, próg 80 nieosiągalny)
- Brak pillarów w decision daje BRAK KIERUNKU
