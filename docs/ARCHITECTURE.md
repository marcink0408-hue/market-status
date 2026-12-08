# ARCHITECTURE â€” Market Status (rebuild 3.0)

Docelowa architektura systemu analitycznego skanera EOD D1 dla swing tradera XTB.

## 1. PRZEKAZ

System jest budowany na nowo (branch `rebuild`) w celu zastÄ…pienia starszej implementacji (`v3`). Nowa konstrukcja jest modularna, z jasnymi granicami odpowiedzialnoĹ›ci, centralnymi kontraktami Pydantic i rozdzieleniem czterech niezaleĹĽnych zagadnieĹ„: kierunek rynku, jakoĹ›Ä‡ konfiguracji, gotowoĹ›Ä‡ do wejĹ›cia i kwalifikacja transakcji.

Nie ma dwĂłch rĂłĹĽnych modeli opisujÄ…cych ten sam obiekt. Nie ma powielania obliczeĹ„. Brak narzucanego jednego typu zlecenia dla wszystkich strategii. Centralny silnik `MarketEngine` koordynuje moduĹ‚y, ale nie przejmuje ich odpowiedzialnoĹ›ci â€” kaĹĽdy moduĹ‚ odpowiada za wĹ‚asny obszar (DATA, MARKET, INDICATORS, STRATEGIES, ENGINE, SIGNALS, BACKTESTING, REPORTING).


## 2. STRUKTURA KATALOGĂ“W

```
src/market_status/
â”śâ”€â”€ __init__.py              # Wersja pakietu i eksporty
â”śâ”€â”€ contracts.py             # Centralne modele Pydantic (wszystkie kontrakty)
â”‚   â”śâ”€â”€ data/                    # WARSTWA DATA â€” wszystkie moduĹ‚y poniĹĽej
â”‚   â”‚   â”śâ”€â”€ __init__.py          # publiczny API warstwy
â”‚   â”‚   â”śâ”€â”€ registry.py          # InstrumentRegistry, DEFAULT_REGISTRY, DEFAULT_INSTRUMENTS
â”‚   â”‚   â”‚                         (jedyny source of truth: id â†’ symbole zewnÄ™trzne)
â”‚   â”‚   â”śâ”€â”€ interfaces.py        # DataProvider (ABC), FetchResult, ProviderErrorCategory
â”‚   â”‚   â”śâ”€â”€ provider.py          # YahooFinanceProvider (implementacja DataProvider)
â”‚   â”‚   â”śâ”€â”€ ohlc.py              # normalize_dataframe, deduplicate_candles, sort_candles
â”‚   â”‚   â”śâ”€â”€ validation.py        # validate_candles, ValidationResult, ValidationIssue, validate_ohlc, validate_freshness
â”‚   â”‚   â”śâ”€â”€ cache.py             # OHLCCache, CacheEntry, FileCacheBackend, CacheBackend(ABC)
â”‚   â”‚   â”śâ”€â”€ quality.py           # assess_quality, DataQuality
â”‚   â”‚   â””â”€â”€ diagnostics.py       # InstrumentDiagnostic, DataDiagnostics (zgodne z EngineRunReport)
â”‚   â”śâ”€â”€ __init__.py
â”‚   â”śâ”€â”€ registry.py          # Rejestr instrumentĂłw (Instrument, InstrumentSpec)
â”‚   â”śâ”€â”€ provider.py          # Dostawcy danych (DataProvider, YahooFinanceProvider)
â”‚   â”śâ”€â”€ ohlc.py              # Normalizacja OHLCV do Candle
â”‚   â”śâ”€â”€ cache.py             # Lokalny cache plikowy (OHLCCache)
â”‚   â”śâ”€â”€ validation.py        # Walidacja spĂłjnoĹ›ci i kompletnoĹ›ci (validate_candles)
â”‚   â”śâ”€â”€ quality.py           # JakoĹ›Ä‡ i Ĺ›wieĹĽoĹ›Ä‡ danych (assess_quality, DataQuality)
â”‚   â””â”€â”€ diagnostics.py       # Diagnostyka per instrument i systemu
â”śâ”€â”€ market/                  # WARSTWA MARKET
â”‚   â”śâ”€â”€ __init__.py
â”‚   â”śâ”€â”€ context.py           # Kontekst rynku D1 (build_market_context)
â”‚   â”śâ”€â”€ trend.py             # Kierunek trendu (detect_trend_direction)
â”‚   â”śâ”€â”€ structure.py         # Struktura H4 (build_market_structure)
â”‚   â”śâ”€â”€ volatility.py        # ZmiennoĹ›Ä‡ (atr, volatility_regime)
â”‚   â”śâ”€â”€ levels.py            # Poziomy techniczne (Donchian, pivoty Fibonacciego)
â”‚   â””â”€â”€ multi_timeframe.py   # Analiza D1/H4/H1 (MultiTimeframeAnalyzer, DecisionPolicy)
â”śâ”€â”€ indicators/              # WARSTWA INDICATORS
â”‚   â”śâ”€â”€ __init__.py
â”‚   â”śâ”€â”€ calculations.py      # WskaĹşniki (ema, sma, rsi, atr14, add_all_indicators)
â”‚   â”śâ”€â”€ tools.py             # NarzÄ™dzia obliczeniowe (rolling, NR7, crossover)
â”‚   â””â”€â”€ framework.py         # Rama wskaĹşnikĂłw (IndicatorCalculator, IndicatorEngine, wbudowane wskaĹşniki)
â”śâ”€â”€ strategies/              # WARSTWA STRATEGIES
â”‚   â”śâ”€â”€ __init__.py
â”‚   â”śâ”€â”€ interface.py         # WspĂłlny interfejs (Strategy, StrategyCondition, calculate_conformity)
â”‚   â”śâ”€â”€ base.py              # Klasy bazowe (BaseTrendStrategy, BaseBreakoutStrategy)
â”‚   â””â”€â”€ registry.py          # Rejestr strategii (StrategyRegistry, registry)
â”śâ”€â”€ engine/                  # WARSTWA ENGINE
â”‚   â”śâ”€â”€ __init__.py
â”‚   â”śâ”€â”€ coordinator.py       # Koordynacja analizy (AnalysisCoordinator, zgodny z nowym rejestrem)
â”‚   â”śâ”€â”€ executor.py          # Wykonywanie strategii (StrategyExecutor)
â”‚   â”śâ”€â”€ aggregator.py        # Agregacja raportĂłw (aggregate_report)
â”‚   â”śâ”€â”€ verdict.py           # KoĹ„cowa ocena instrumentu (determine_instrument_status)
â”‚   â”śâ”€â”€ market_engine.py     # Centralny silnik (MarketEngine) â€” rebuild 3.0
â”‚   â””â”€â”€ strategy_aggregation.py  # Agregacja wynikĂłw strategii (StrategyAggregator) â€” rebuild 3.0
â”śâ”€â”€ signals/                 # WARSTWA SIGNALS (rebuild 3.0 â€” peĹ‚ny cykl ĹĽycia sygnaĹ‚Ăłw)
â”‚   â”śâ”€â”€ __init__.py          # publiczny API warstwy (eksporty)
â”‚   â”śâ”€â”€ direction.py         # Kierunek rynku (LONG/SHORT/NONE, niezaleĹĽny od H1)
â”‚   â”śâ”€â”€ readiness.py         # GotowoĹ›Ä‡ do wejĹ›cia (READY / WATCH / NO_SETUP)
â”‚   â”śâ”€â”€ entry.py             # Poziom wejĹ›cia (Entry) â€” funkcje pomocnicze
â”‚   â”śâ”€â”€ levels.py            # SL, TP1, TP2 â€” poziomy wyjĹ›cia i zarzÄ…dzanie ryzykiem
â”‚   â”śâ”€â”€ invalidation.py      # Warunki uniewaĹĽnienia sygnaĹ‚u
â”‚   â”śâ”€â”€ clock.py             # Kontrolowany czas (SystemClock / FixedClock / utc_now) â€” point-in-time, brak lookahead bias
â”‚   â”śâ”€â”€ lifecycle.py         # Statusy sygnaĹ‚u (CANDIDATE/ACTIVE/ENTRY_REACHED/TARGET_REACHED/STOP_LOSS_REACHED/INVALIDATED/EXPIRED/CANCELLED/CLOSED), legalne przejĹ›cia, SignalEvent
â”‚   â”śâ”€â”€ model.py             # Centralny model sygnaĹ‚u (Signal, PriceEvent) â€” kierunek, jakoĹ›Ä‡, gotowoĹ›Ä‡, kwalifikacja, poziomy, czas, ĹşrĂłdĹ‚a, lifecycle
â”‚   â”śâ”€â”€ detection.py         # Wykrywanie zdarzeĹ„ cenowych (Entry / SL / TP) na Ĺ›wiecy OHLC, obsĹ‚uga niejednoznacznoĹ›ci (ambiguous)
â”‚   â”śâ”€â”€ repository.py        # Interfejs SignalRepository (ABC) + JsonSignalRepository (trwaĹ‚y JSON, zapis atomowy, odpornoĹ›Ä‡ na uszkodzone dane)
â”‚   â””â”€â”€ manager.py           # SignalManager â€” tworzenie kandydatĂłw, aktywacja, przejĹ›cia statusĂłw, monitorowanie Ĺ›wiec, wygaĹ›niÄ™cie (5 dni), anulowanie, zamkniÄ™cie, odczyt, diagnostyka, idempotencja
â”śâ”€â”€ research/                # WARSTWA RESEARCH (rebuild 3.0 â€” badania, eksperymenty, ocena skutecznoĹ›ci)
â”‚   â”śâ”€â”€ __init__.py          # publiczny API warstwy (eksporty)
â”‚   â”śâ”€â”€ contracts_research.py # kontrakty RESEARCH: hipoteza, eksperyment, wynik, metryki, walidacja, multiple testing, ocena jakoĹ›ci dowodĂłw, raport
â”‚   â”śâ”€â”€ repository.py        # ResearchRepository (ABC) + JsonResearchRepository (trwaĹ‚y JSON, zapis atomowy, wersjonowanie, brak nadpisywania historii)
â”‚   â”śâ”€â”€ registry.py          # ResearchRegistry â€” rejestr hipotez i eksperymentĂłw, cykl ĹĽycia, wyszukiwanie, filtrowanie, porĂłwnywanie, grupowanie, odtwarzanie konfiguracji
â”‚   â”śâ”€â”€ validation.py        # ChronologicalValidation â€” podziaĹ‚ train/validation/holdout, walk-forward, point-in-time, brak lookahead bias
â”‚   â”śâ”€â”€ metrics.py           # PerformanceCalculator â€” centralne metryki wydajnoĹ›ci na bazie BacktestTrade (wynik brutto/netto, Sharpe/Sortino/Calmar tylko przy wystarczajÄ…cej prĂłbie)
â”‚   â”śâ”€â”€ multiple_testing.py  # MultipleTestingCorrector â€” rejestr prĂłb badawczych, korekty Bonferroni/Holm/FDR, PBO, DSR (jawne wymagania wejĹ›ciowe, brak obliczeĹ„ pozornych)
â”‚   â”śâ”€â”€ evidence.py          # EvidenceQualityAssessor â€” klasy jakoĹ›ci dowodĂłw (INSUFFICIENT_DATA / RESEARCH_REQUIRED / UNSTABLE / PROMISING / ROBUST / REJECTED), bez arbitralnego scoreingu 0â€“100
â”‚   â”śâ”€â”€ runner.py            # ExperimentRunner â€” koordynator eksperymentĂłw: przyczynowa detekcja sygnaĹ‚Ăłw + BacktestEngine, walidacja, multiple testing, ocena dowodĂłw, izolacja bĹ‚Ä™dĂłw per instrument
â”‚   â”śâ”€â”€ comparison.py        # StrategyComparison â€” porĂłwnywanie wersji strategii, ocena porĂłwnywalnoĹ›ci, wniosek co spowodowaĹ‚o zmianÄ™ wyniku
â”‚   â”śâ”€â”€ reporting.py         # ResearchReportGenerator â€” struktury i generowanie raportĂłw badawczych (odrĂłĹĽnienie wyniku historycznego od dowodu statystycznego)
â”‚   â”śâ”€â”€ history.py           # Historia sygnaĹ‚Ăłw (SignalHistory) â€” zachowana z poprzedniej wersji
â”‚   â”śâ”€â”€ statistics.py        # Statystyki (StrategyStats, compute_stats) â€” zachowana z poprzedniej wersji
â”‚   â”śâ”€â”€ quality.py           # Ocena jakoĹ›ci strategii (KANDYDAT/OBSERWACJA) â€” zachowana z poprzedniej wersji
â”‚   â””â”€â”€ analysis.py          # Analiza wynikĂłw (compare_periods) â€” zachowana z poprzedniej wersji
â”śâ”€â”€ backtesting/             # WARSTWA BACKTESTING
â”‚   â”śâ”€â”€ __init__.py
â”‚   â”śâ”€â”€ engine.py            # Silnik symulacji (BacktestEngine, BacktestTrade)
â”‚   â”śâ”€â”€ lookahead.py         # Kontrola lookahead bias
â”‚   â””â”€â”€ context.py           # Kontekst historyczny (HistoricalDataContext) â€” rebuild 3.0
â”śâ”€â”€ reporting/               # WARSTWA REPORTING
â”‚   â”śâ”€â”€ __init__.py
â”‚   â”śâ”€â”€ briefing.py          # Briefing (build_briefing)
â”‚   â”śâ”€â”€ reports.py           # Publikacja JSON (JSONReportPublisher)
â”‚   â””â”€â”€ diagnostics.py       # Diagnostyka przebiegu (diagnostic_summary)
â””â”€â”€ integrations/            # WARSTWA INTEGRATIONS
    â”śâ”€â”€ __init__.py
    â”śâ”€â”€ telegram.py          # Placeholder integracji Telegrama
    â”śâ”€â”€ publisher.py         # Interface publikacji (Publisher)
    â””â”€â”€ notifications.py     # Interface powiadomieĹ„ (NotificationChannel)
```


## 3. CENTRALNE KONTRAKTY (Pydantic)

Wszystkie modele w `src/market_status/contracts.py`:

| Kontrakt | Opis |
|----------|------|
| `Instrument` | Rejestr instrumentĂłw (symbol, yahoo, xtb_symbol, group, decimals, spec) |
| `InstrumentSpec` | Specyfikacja XTB (value_per_point, min_lot, pip_size, itp.) |
| `Candle` | Pojedyncza Ĺ›wieca OHLC (time, open, high, low, close, volume) |
| `DataQuality` | JakoĹ›Ä‡ i Ĺ›wieĹĽoĹ›Ä‡ danych (bars_count, is_fresh, is_complete, error) |
| `MarketContext` | Kontekst rynku D1 (regime, trend_direction, SMA/EMA, ATR, Donchian) |
| `MarketStructure` | Struktura H4 (swing high/low, kluczowe poziomy, pivoty, NR7) |
| `IndicatorResult` | Wynik obliczenia wskaĹşnika (name, value, is_valid) |
| `StrategyInput` | Dane wejĹ›ciowe strategii (kontekst, struktura, wskaĹşniki, Ĺ›wiece) |
| `StrategyResult` | Wynik oceny strategii (direction, conformity_pct, evidence_status, is_ready) |
| `MarketAnalysis` | Agregowana analiza instrumentu (kontekst + struktura + strategie) |
| `TradingSignal` | PeĹ‚ny sygnaĹ‚ handlowy (entry, SL, TP1, TP2, RR, invalidation) |
| `SignalLifecycle` | Cykl ĹĽycia sygnaĹ‚u (PENDING â†’ OPEN â†’ TP/SL/TIME_EXIT/EXPIRED) |
| `EngineRunReport` | Raport z przebiegu silnika (statystyki, bĹ‚Ä™dy, analizy; rozszerzony o `engine_version`, `started_at`, `finished_at`, `per_strategy_results`, `data_quality_summary`) |
| `StrategyConfig` | Konfiguracja i wersja strategii w rejestrze (typ, wymagane interwaĹ‚y/wskaĹşniki, obsĹ‚ugiwane instrumenty, parametry) |
| `StrategyExecutionResult` | Wynik wykonania strategii ze statusem (SUCCESS / MISSING_DATA / DATA_REJECTED / STRATEGY_ERROR / CONFIG_SKIPPED / NO_SIGNAL) |
| `MultiTimeframeAnalysis` | Wynik analizy D1/H4/H1 (kierunek, jakoĹ›Ä‡ konfiguracji, gotowoĹ›Ä‡ wejĹ›cia, kwalifikacja transakcji) |
| `DecisionPolicy` | Konfigurowalna polityka decyzyjna dla konfliktĂłw miÄ™dzy interwaĹ‚ami |
| `IndicatorSpec` / `IndicatorCalculation` | Deklaracja i wynik obliczenia wskaĹşnika (nazwa, rodzina, parametry, wystarczalnoĹ›Ä‡ historii) |
| `StrategyAggregationResult` | WyjaĹ›nialny wynik agregacji strategii (kierunek, pewnoĹ›Ä‡, konflikty, odrzucenia, braki danych) |
| `StrategyWeight` | Waga strategii w agregacji |

WspĂłlne typy: `Direction` (LONG/SHORT/FLAT/NONE), `SignalStatus` (PENDING/READY/OPEN/TP/SL/TP1/TP2/TIME_EXIT/EXPIRED/INVALIDATED/CLOSED), `EngineStatus` (OK/DATA_ERROR/PARTIAL/FAILED), `EvidenceStatus` (KANDYDAT/OBSERWACJA), `Timeframe` (D1/H4/H1), `StrategyType` (TREND/BREAKOUT/REVERSAL/CONTINUATION/LEVELS/PATTERN), `StrategyExecutionStatus` (SUCCESS/MISSING_DATA/DATA_REJECTED/STRATEGY_ERROR/CONFIG_SKIPPED/NO_SIGNAL), `IndicatorFamily` (MOVING_AVERAGE/RSI/ATR/MACD/BOLLINGER_BANDS/VOLUME).


## 4. PRZEPĹYW DANYCH (MarketEngine)

Dla kaĹĽdego instrumentu (przetwarzanie niezaleĹĽne, bĹ‚Ä…d jednego nie przerywa reszty):

1. **DATA â€” konfiguracja instrumentu**: pobranie `Instrument` z `InstrumentRegistry` (symbol, tickr dostawcy, interwaĹ‚y, strefa czasowa).
2. **DATA â€” pobranie i jakoĹ›Ä‡**: `provider.fetch_candles()` dla kaĹĽdego wymaganego interwaĹ‚u (D1, H4, H1), konwersja do ramki pandas, `assess_quality()` â†’ `DataQuality` per interwaĹ‚. D1 jest warunkiem koniecznym; brak kompletnych danych D1 â†’ `EngineStatus.DATA_ERROR`, inne instrumenty sÄ… dalej przetwarzane.
3. **MARKET â€” kontekst i struktura**: `build_market_context()` (D1, nadrzÄ™dny kierunek), `build_market_structure()` (H4, scenariusz i poziomy), opcjonalnie kontekst H1.
4. **MARKET â€” analiza wielointerwaĹ‚owa**: `MultiTimeframeAnalyzer` Ĺ‚Ä…czy D1/H4/H1 w `MultiTimeframeAnalysis` z czterema rozdzielonymi wymiarami: kierunek, jakoĹ›Ä‡ konfiguracji, gotowoĹ›Ä‡ do wejĹ›cia, kwalifikacja transakcji (kierunek â‰  gotowoĹ›Ä‡ â€” brak triggera H1 nie oznacza braku kierunku).
5. **INDICATORS**: `IndicatorEngine` oblicza wymagane wskaĹşniki per interwaĹ‚ z cachem per przebieg (unikanie wielokrotnego obliczania tych samych wartoĹ›ci); niewystarczajÄ…ca historia â†’ `insufficient_history=True`.
6. **STRATEGIES â€” wejĹ›cie**: budowa `StrategyInput` (kontekst, struktura, wskaĹşniki, Ĺ›wiece per interwaĹ‚).
7. **STRATEGIES â€” wykonanie**: `StrategyRegistry.evaluate_all()` uruchamia wszystkieé©ç”¨ne strategie z izolacjÄ… bĹ‚Ä™dĂłw; kaĹĽda strategia ma osobny status wykonania (`StrategyExecutionStatus`): SUCCESS, MISSING_DATA, DATA_REJECTED, STRATEGY_ERROR, CONFIG_SKIPPED, NO_SIGNAL. BĹ‚Ä…d jednej strategii nie zatrzymuje pozostaĹ‚ych i nie jest zamieniany na pozorny brak sygnaĹ‚u.
8. **AGREGACJA**: `StrategyAggregator` Ĺ‚Ä…czy wyniki per strategia bez uĹ›redniania i bez zakĹ‚adania jednakowej wagi â€” rejestruje kierunki, konflikty miÄ™dzy strategiami, przyczyny odrzucenia, braki danych, wersje strategii, jakoĹ›ciowy poziom pewnoĹ›ci.
9. **WYNIK PER INSTRUMENT**: `MarketAnalysis` z wynikami strategii, szczegĂłĹ‚owymi wynikami wykonania, analizÄ… wielointerwaĹ‚owÄ…, jakoĹ›ciÄ… danych per interwaĹ‚ i najlepszÄ… strategiÄ….
10. **RAPORT PRZEBIEGU**: `EngineRunReport` â€” unikalny `run_id`, czasy rozpoczÄ™cia/zakoĹ„czenia, wersja silnika, status, lista analiz, wyniki per strategia, bĹ‚Ä™dy, podsumowanie jakoĹ›ci danych.

Warstwy SIGNALS (entry, SL/TP1/TP2, uniewaĹĽnienie, lifecycle) oraz REPORTING (briefing, JSON, diagnostyka) konsumujÄ… wyniki `MarketEngine` w kolejnych krokach systemu.


## 5. ANALIZA WIELOINTERWAĹOWA (D1 / H4 / H1)

| InterwaĹ‚ | Rola | OdpowiedzialnoĹ›Ä‡ |
|----------|------|------------------|
| D1 | NadrzÄ™dny kontekst | ReĹĽim trendu, kierunek rynku (LONG/SHORT/NONE), ATR, SMA/EMA |
| H4 | Struktura i scenariusz | Swing high/low, kluczowe poziomy wsparcia/oporu, NR7, pivoty, typ struktury |
| H1 | Warunki aktywacji | Trigger wejĹ›cia i precyzja (trigger H1 wdroĹĽony w kolejnych krokach; dotÄ…d `entry_ready = False`) |

`MultiTimeframeAnalyzer` Ĺ‚Ä…czy kontekst D1, strukturÄ™ H4 i kontekst H1 w `MultiTimeframeAnalysis` z czterema **rozdzielonymi** wymiarami:

1. **Kierunek rynku** â€” z kontekstu D1, niezaleĹĽny od triggera H1.
2. **JakoĹ›Ä‡ konfiguracji** â€” z struktury H4 (NONE / WEAK / MODERATE / STRONG).
3. **GotowoĹ›Ä‡ do wejĹ›cia** â€” trigger H1 / warunki wejĹ›cia (`entry_ready`).
4. **Kwalifikacja transakcji** â€” kierunek + jakoĹ›Ä‡ konfiguracji + dane do ryzyka (ATR).

Dopuszczalne wyniki analizy (kaĹĽdy osobno objaĹ›nialny):
- kierunek LONG, ale brak triggera wejĹ›cia (`direction = LONG`, `entry_ready = False`) â€” kierunek nie jest utoĹĽsamiany z brakiem triggera;
- kierunek SHORT, ale wejĹ›cie nie jest gotowe;
- brak wiarygodnego kierunku (`direction = NONE`);
- dane niewystarczajÄ…ce do oceny (`data_sufficient = False`);
- konfiguracja poprawna, ale transakcja nie speĹ‚nia wymagaĹ„ ryzyka (`trade_qualified = False`).

Rozstrzyganie konfliktĂłw miÄ™dzy interwaĹ‚ami odbywa siÄ™ przez konfigurowalnÄ… `DecisionPolicy` (np. wymaganie zgodnoĹ›ci z trendem D1, minimalna jakoĹ›Ä‡ konfiguracji, tryb conservative/aggressive). Ostateczne reguĹ‚y rozstrzygania wszystkich konfliktĂłw nie sÄ… jeszcze narzucone â€” politykÄ™ moĹĽna zastÄ…piÄ‡ bez przebudowy silnika.


## 6. CZTERY NIEZALEĹ»NE ZAGADNIENIA

1. **Kierunek rynku** â€” `signals/direction.py`, `market/trend.py`, `MarketContext.trend_direction`
2. **JakoĹ›Ä‡ konfiguracji** â€” `strategies/interface.py` (`conformity_pct`), `signals/readiness.py`
3. **GotowoĹ›Ä‡ do wejĹ›cia** â€” `SignalStatus.READY` (100% zgodnoĹ›ci warunkĂłw strategii)
4. **Kwalifikacja transakcji** â€” `signals/entry.py`, `signals/levels.py`, `signals/invalidation.py`, `TradingSignal`


## 7. KONTRAKT STRATEGII I REJESTR (`STRATEGIES`)

KaĹĽda strategia dziedziczy po `Strategy` z `strategies/interface.py` i deklaruje:

- unikalny `strategy_id`, nazwÄ™ `strategy_name` i wersjÄ™ `version`,
- typ `strategy_type` (TREND / BREAKOUT / REVERSAL / CONTINUATION / LEVELS / PATTERN) â€” przewidziano strategie trendowe, wybicia, odwrĂłcenia, kontynuacji, oparte na poziomach oraz na formacjach i Ĺ›wiecach (reguĹ‚y nie sÄ… jeszcze implementowane),
- obsĹ‚ugiwane instrumenty lub klasy instrumentĂłw (`supported_instruments`, `supported_classes`),
- wymagane interwaĹ‚y (`required_timeframes`), dane (`required_data`) i wskaĹşniki (`required_indicators`),
- wĹ‚asne parametry i reguĹ‚y (`params`) oraz flagÄ™ `enabled`.

Metoda `evaluate(StrategyInput) â†’ StrategyResult` przyjmuje jawny `StrategyInput` i zwraca jawny `StrategyResult` z kierunkiem, zgodnoĹ›ciÄ… warunkĂłw, wersjÄ…, statusem wykonania, uzasadnieniem (`conditions_met` / `conditions_missing`, `rejection_reason`, `confidence`). Interfejs nie narzuca jednorazowego sposobu generowania wejĹ›cia â€” kaĹĽda strategia deklaruje, jakich danych wymaga.

`StrategyRegistry` (centralny, niezaleĹĽny od implementacji strategii) umoĹĽliwia:
- rejestracjÄ™ z wykrywaniem powielonych identyfikatorĂłw,
- usuwanie (`unregister`), pobieranie po identyfikatorze (`get`),
- pobieranie aktywnych strategii (`get_active`),
- filtrowanie po instrumencie (`filter_by_instrument`) i interwale (`filter_by_timeframe`),
- sprawdzanie wymaganych danych (`check_requirements`),
- przechowywanie konfiguracji i wersji strategii (`StrategyConfig`).

`evaluate_all()` uruchamia wszystkieé©ç”¨ne strategie i zwraca `StrategyExecutionResult` per strategia z osobnym statusem wykonania: SUCCESS, MISSING_DATA, DATA_REJECTED, STRATEGY_ERROR, CONFIG_SKIPPED, NO_SIGNAL. BĹ‚Ä…d jednej strategii nie zatrzymuje silnika i nie jest zamieniany na pozorny brak sygnaĹ‚u. Dodawanie nowej strategii nie wymaga modyfikacji wnÄ™trza `MarketEngine`.



## 7.5 ZAIMPLEMENTOWANE STRATEGIE (KROK 6)

### 7.5.1 TREND_PULLBACK_EMA (`trend_pullback_ema`) — CONTINUATION

Problem rynkowy: rozpoznawanie końca korekty w ramach trendu D1 i powrotu ceny w kierunku trendu głównego.

Dane i interwały: D1 (kierunek trendu SMA50/SMA200, ATR), H4 (struktura, swing low/high), H1 (trigger: powrót ceny powyżej/poniżej EMA20).

Reguły:
- Kontekst D1: wyraźny trend (SMA50 != SMA200), ATR14 > 0
- Struktura H4: korekta nie przebiła swing_low (LONG) / swing_high (SHORT), głębokość korekty <= 2.0 * ATR(D1)
- Aktywacja H1: zamknięcie H1 >= EMA20(H1) (LONG) lub <= EMA20(H1) (SHORT)
- Entry: EMA20(H1) ± 0.1 * ATR(D1)
- SL: swing_low/swing_high(H4) ∓ 0.2 * ATR(D1), korygowany do [1.0, 3.0] * ATR(D1)
- TP: RR = 2.0

Ograniczenia: brak sygnału w RANGE, wymaga kompletnych danych D1/H4/H1, nie działa przy braku trendu D1.

### 7.5.2 BREAKOUT_DONCHIAN (`breakout_donchian`) — BREAKOUT

Problem rynkowy: rozpoznawanie wybicia ceny z kanału Donchiana 20.

Dane i interwały: D1 (ATR, opcjonalny filtr trendu), H4 (kanał Donchiana 20, swing), H1 (trigger: zamknięcie poza poziomem Donchiana).

Reguły:
- Kontekst D1: ATR14 > 0, kierunek trendu jako filtr wzmacniający (nie wymagany)
- Struktura H4: cena blisko granicy Donchiana (<= 0.5 * ATR(D1)), wybicie poza kanał
- Aktywacja H1: zamknięcie H1 > górna granica Donchiana (LONG) lub < dolna granica (SHORT)
- Entry: poziom Donchiana ± 0.1 * ATR(D1)
- SL: przeciwna wstęga Donchiana ∓ 0.2 * ATR(D1), korygowany do [1.0, 3.0] * ATR(D1)
- TP: RR = 2.0

### 7.5.3 PATTERN_INSIDE_BAR (`pattern_inside_bar`) — PATTERN

Problem rynkowy: rozpoznawanie wybicia z wąskiej konsolidacji w formie inside bar.

Dane i interwały: D1 (ATR, opcjonalny filtr trendu), H4 (detekcja inside bar, swing), H1 (trigger: wybicie z zakresu inside bar).

Reguły:
- Kontekst D1: ATR14 > 0, kierunek trendu jako filtr (nie wymagany)
- Struktura H4: inside bar (high <= prev_high, low >= prev_low), zakres <= 0.5 * ATR(D1)
- Aktywacja H1: zamknięcie H1 > high(matki) (LONG) lub < low(matki) (SHORT)
- Entry: high/low(matki) ± 0.1 * ATR(D1)
- SL: low/high(inside bar) ∓ 0.2 * ATR(D1), korygowany do [1.0, 3.0] * ATR(D1)
- TP: RR = 2.0

### 7.5.4 Strategie odłożone / odrzucone

- PULLBACK (legacy): odrzucona — pokrywa się z TREND_PULLBACK_EMA.
- INSIDE_BAR (legacy): odrzucona — zastąpiona przez PATTERN_INSIDE_BAR.
- S3 (NR7): odłożona — pokrywa się z PATTERN_INSIDE_BAR, brak odrębności wartościowej.
- S4 (Trend 50/200 + Pivot): odrzucona — subiektywne pivoty Fibonacciego, trudne do deterministycznej definicji.
- REVERSAL: odłożone — ocena końca trendu jest subiektywna.

### 7.5.5 Różnice między strategiami

| Cecha | TREND_PULLBACK_EMA | BREAKOUT_DONCHIAN | PATTERN_INSIDE_BAR |
|-------|-------------------|-------------------|-------------------|
| Typ | CONTINUATION | BREAKOUT | PATTERN |
| Wymagany trend D1 | Tak | Nie (filtr) | Nie (filtr) |
| Kluczowy poziom H4 | swing_low/swing_high | Donchian upper/lower | inside bar high/low |
| Trigger H1 | powrót do EMA20 | wybicie poza Donchian | wybicie z inside bar |


## 8. AGREGACJA WYNIKĂ“W STRATEGII

`StrategyAggregator` (`engine/strategy_aggregation.py`) Ĺ‚Ä…czy wyniki wykonania strategii dla jednego instrumentu w `StrategyAggregationResult`:

- nie zakĹ‚ada jednakowej wagi wszystkich strategii â€” wagi konfigurowalne (`StrategyWeight`, domyĹ›lnie 1.0);
- nie tworzy arbitralnego scoringu 0â€“100 â€” `conformity_pct` pozostaje per strategia;
- zachowuje wynik kaĹĽdej strategii z osobna, wersjÄ™ strategii, kierunek, poziom pewnoĹ›ci (`confidence`: NONE/LOW/MEDIUM/HIGH);
- konflikty miÄ™dzy strategiami (np. LONG vs SHORT) sÄ… rejestrowane jawne, nie ukrywane uĹ›rednianiem;
- rejestruje przyczyny odrzucenia, braki wymaganych danych, bĹ‚Ä™dy techniczne (rozrĂłĹĽnione od braku sygnaĹ‚u) oraz strategie READY / w obserwacji;
- wynik jest wyjaĹ›nialny â€” pola `conflicts`, `rejection_reasons`, `missing_data`, `notes`.

## 9. RAMA WSKĂZNIKĂ“W (INDICATORS)

`IndicatorEngine` (`indicators/framework.py`) udostÄ™pnia jednolite wywoĹ‚ywanie obliczeĹ„ z cachem per przebieg (klucz: nazwa + interwaĹ‚ + hash parametrĂłw), dziÄ™ki czemu ten sam wskaĹşnik nie jest liczony wielokrotnie w jednym przebiegu. KaĹĽdy kalkulator (`IndicatorCalculator`) deklaruje `IndicatorSpec`: nazwÄ™, rodzinÄ™ (`IndicatorFamily`), parametry, wymaganÄ… liczbÄ™ Ĺ›wiec i interwaĹ‚y. Przy niewystarczajÄ…cej historii zwracany jest wynik z `insufficient_history=True`.

Przygotowane konstrukcje dla rodzin: Ĺ›rednie kroczÄ…ce (EMA, SMA), RSI, ATR, MACD, pasy Bollingera, wolumen. WskaĹşniki nie sÄ… dodawane do scoringu automatycznie.

## 10. BACKTESTING â€” WSPĂ“LNA LOGIKA

`backtesting/context.py` (`HistoricalDataContext`) udostÄ™pnia strategii wyĹ‚Ä…cznie dane znane w danym historycznym momencie `t` (zamkniÄ™ta Ĺ›wieca `t` i starsze). `StrategyInput` budowany jest z przyciÄ™tej ramki, co gwarantuje brak lookahead bias. Strategia nie posiada osobnej implementacji reguĹ‚ dla produkcji i backtestu â€” obie Ĺ›cieĹĽki uĹĽywajÄ… tych samych klas `Strategy` i tej samej logiki. Zabezpieczenia: `is_causal_index_access` (brak dostÄ™pu do indeksĂłw z przyszĹ‚oĹ›ci), brak uĹĽywania niezamkniÄ™tych Ĺ›wiec w detekcji, brak przesuwania sygnaĹ‚Ăłw w czasie. PeĹ‚ny symulator transakcji i raporty wynikowe nie sÄ… jeszcze implementowane.

## 11. DIAGNOSTYKA WYKONANIA I NIEZAWODNOĹšÄ†

KaĹĽda strategia ma osobny status wykonania (`StrategyExecutionStatus`): SUCCESS, MISSING_DATA, DATA_REJECTED, STRATEGY_ERROR, CONFIG_SKIPPED, NO_SIGNAL. Rozdzielone sÄ…: brak okazji (NO_SIGNAL), brak danych (MISSING_DATA), odrzucenie danych (DATA_REJECTED), bĹ‚Ä…d techniczny (STRATEGY_ERROR) i brak aktywnej strategii (CONFIG_SKIPPED). BĹ‚Ä…d jednej strategii nie zatrzymuje silnika i nie jest zamieniany na pozorny BRAK SYGNAĹU. PeĹ‚ne wyniki per strategia trafiajÄ… do `EngineRunReport.per_strategy_results` oraz `MarketAnalysis.execution_results`.

## 12. ZALEĹ»NOĹšCI MIÄDZY WARSTWAMI

```
FRONTEND (tylko wyĹ›wietla)
    â†‘
REPORTING (briefing, JSON, diagnostyka)
    â†‘
ENGINE (koordynacja, wykonanie, agregacja, werdykt)
    â†‘
SIGNALS (kierunek, gotowoĹ›Ä‡, entry, SL/TP, uniewaĹĽnienie, lifecycle)
    â†‘
STRATEGIES (interfejs, bazowe klasy, rejestr)
    â†‘
MARKET (kontekst D1, trend, struktura H4, zmiennoĹ›Ä‡, poziomy)
    â†‘
INDICATORS (wskaĹşniki, narzÄ™dzia obliczeniowe)
    â†‘
DATA (rejestr, dostawcy, OHLC, cache, walidacja, jakoĹ›Ä‡, diagnostyka)
    â†‘
yfinance (ĹşrĂłdĹ‚o danych zewnÄ™trzne)
```

- Strona zaleĹĽnoĹ›ci: wyĹĽsze warstwy importujÄ… z niĹĽszych, nigdy odwrotnie
- `DATA` nie importuje z ĹĽadnej innej warstwy
- `INDICATORS` importuje z `MARKET` (poziomy techniczne) i nie zna szczegĂłĹ‚Ăłw publikacji
- `ENGINE` importuje z `DATA`, `MARKET`, `INDICATORS`, `STRATEGIES` â€” koordynuje moduĹ‚y, ale nie przejmuje ich odpowiedzialnoĹ›ci
- `STRATEGIES` nie importuje z `FRONTEND` ani z `ENGINE`
- `BACKTESTING` nie zawiera kopii reguĹ‚ strategii (uĹĽywa tych samych klas `Strategy`)
- `SIGNALS` importuje z `contracts`
- `REPORTING` nie podejmuje decyzji rynkowych â€” tylko prezentuje
- `FRONTEND` nie oblicza sygnaĹ‚Ăłw â€” tylko wyĹ›wietla
- `RESEARCH` importuje z `DATA`, `STRATEGIES`, `BACKTESTING` i `SIGNALS` (do badaĹ„ i walidacji); nie jest w gĹ‚Ăłwnym Ĺ‚aĹ„cuchu decyzyjnym i nie przejmuje odpowiedzialnoĹ›ci ENGINE za produkcjÄ™
- `ENGINE` nie moĹĽe przejÄ…Ä‡ odpowiedzialnoĹ›ci za eksperymenty (to RESEARCH)
- `FRONTEND` nie moĹĽe samodzielnie obliczaÄ‡ skutecznoĹ›ci strategii (to RESEARCH)
- `REPORTING` prezentuje wyniki, ale nie podejmuje decyzji badawczych (to RESEARCH)

Unikaj cyklicznych importĂłw. Kontrakty centralne w `contracts.py` i `research/contracts_research.py`; rozszerzenia dokonywane konsekwentnie, bez duplikowania typĂłw.


## 13. KONTRAKT PUBLIKACJI (JSON)

Wyniki sÄ… publikowane jako pliki JSON w katalogu `output/` (gitignored):

- `output/state.json` â€” agregowany stan wszystkich instrumentĂłw (z EngineRunReport, PublicationContract)
- `output/chart/<XTB_SYMBOL>.json` â€” dane wykresu OHLC (500 Ĺ›wiec D1: czas, open, high, low, close, opcjonalnie wolumen; generowane przez backend, gitignored, nie redystrybuowane publicznie)
- `output/research_summary.json` â€” osobny kontrakt publikacyjny RESEARCH (podsumowanie badawcze, schema_version, klasa jakoĹ›ci dowodĂłw, metryki, ograniczenia danych, ostrzeĹĽenia metodologiczne)

JSON jest jedynym kontraktem miÄ™dzy backendem Python a frontendem React. Frontend nie ma wĹ‚asnej logiki decyzyjnej â€” tylko prezentuje dane.
- `BACKTESTING` uĹĽywa tych samych klas co produkcja (brak duplikacji)
- `REPORTING` importuje z `contracts`, `ENGINE`
- `INTEGRATIONS` to placeholders na przyszĹ‚oĹ›Ä‡


## 15. WARSTWA SIGNALS â€” MODEL SYGNAĹU, CYKL Ĺ»YCIA I REPOZYTORIUM

Warstwa SIGNALS rozwija istniejÄ…cÄ… architekturÄ™ (MarketEngine, StrategyRegistry, StrategyResult, MarketAnalysis) â€” nie tworzy drugiej architektury ani rĂłwnolegĹ‚ego silnika. Konsumuje wyniki `StrategyExecutionResult` / `StrategyResult` i `MultiTimeframeAnalysis` z silnika.

### 15.1 Centralny model sygnaĹ‚u (`Signal`)

Model `Signal` (`signals/model.py`) przechowuje peĹ‚ny opis sygnaĹ‚u handlowego i jego cykl ĹĽycia. Rozdzielone sÄ… bezwzglÄ™dnie:

- **kierunek rynku** (`direction`: LONG / SHORT / NONE) â€” wyznaczany z D1, niezaleĹĽny od triggera H1;
- **jakoĹ›Ä‡ konfiguracji** (`setup_quality`: NONE / WEAK / MODERATE / STRONG) â€” ocena setupu H4;
- **gotowoĹ›Ä‡ wejĹ›cia** (`readiness`: READY / WATCH / NO_SETUP) â€” trigger H1;
- **kwalifikacja transakcji** (`trade_qualified`) â€” kierunek + konfiguracja + dane do ryzyka (ATR);
- **status lifecycle** (`lifecycle_status`) â€” zob. sekcja 15.2.

Pola poziomĂłw (entry, stop_loss, take_profit, targets, rr, atr) sÄ… opcjonalne â€” kaĹĽda strategia definiuje wĹ‚asnÄ… metodÄ™ okreĹ›lania poziomĂłw; model nie narzuca jednolitego schematu. Przechowywane sÄ…: `signal_id`, `instrument_id`, `strategy_id`, `strategy_version`, `strategy_type`, `methodology_version`, interwaĹ‚y analizy, kontekst D1, struktura H4, warunki aktywacji H1, czas utworzenia (`created_at`), czas aktywacji (`activated_at`), ostatnia aktualizacja (`updated_at`), deterministyczny czas wygaĹ›niÄ™cia (`valid_until`), uzasadnienie (`reason`), ĹşrĂłdĹ‚owe wyniki strategii (`source_results`).

Wysoka gotowoĹ›Ä‡ (`readiness = READY`) nie jest utoĹĽsamiana z prawdopodobieĹ„stwem zysku.

### 15.2 Statusy i legalne przejĹ›cia lifecycle

Statusy (`signals/lifecycle.py`, klasa `SignalStatus`):

| Status | Znaczenie |
|--------|-----------|
| `CANDIDATE` | Wykryta konfiguracja wymagajÄ…ca dalszej oceny |
| `ACTIVE` | Aktywny sygnaĹ‚ (monitorowany) |
| `ENTRY_REACHED` | Cena osiÄ…gnÄ™Ĺ‚a poziom wejĹ›cia |
| `TARGET_REACHED` | OsiÄ…gniÄ™to cel (Take Profit) |
| `STOP_LOSS_REACHED` | OsiÄ…gniÄ™to Stop Loss |
| `INVALIDATED` | Konfiguracja utraciĹ‚a waĹĽnoĹ›Ä‡ |
| `EXPIRED` | UpĹ‚ynÄ…Ĺ‚ czas waĹĽnoĹ›ci (5 dni od aktywacji) |
| `CANCELLED` | SygnaĹ‚ anulowany |
| `CLOSED` | SygnaĹ‚ zakoĹ„czony |

Statusy terminalne (brak wychodzÄ…cych przejĹ›Ä‡): `INVALIDATED`, `EXPIRED`, `CANCELLED`, `CLOSED`. Statusy monitorowane (ĹĽywe): `ACTIVE`, `ENTRY_REACHED`, `TARGET_REACHED`.

KaĹĽde przejĹ›cie jest kontrolowane przez `is_legal_transition(from, to)` â€” nielegalne zmiany sÄ… odrzucane bĹ‚Ä™dem. KaĹĽda zmiana statusu generuje `SignalEvent` z: `event_id`, `signal_id`, typem zdarzenia, poprzednim i nowym statusem, timestampem (UTC), cenÄ… (jeĹ›li dotyczy), przyczynÄ… i danymi diagnostycznymi. Zdarzenia sÄ… trwale zapisywane i nigdy nie nadpisujÄ… pierwotnej historii.

### 15.3 ReguĹ‚a waĹĽnoĹ›ci â€” maksymalnie 5 dni

Aktywny setup wygasa maksymalnie po 5 dniach od `activated_at` (UTC):

- termin liczy siÄ™ od aktywacji, a nie od utworzenia kandydata;
- osiÄ…gniÄ™cie Entry nie resetuje timera;
- aktualizacja readiness nie resetuje timera;
- ponowna analiza instrumentu nie resetuje timera;
- ponowne pobranie danych nie resetuje timera;
- zmiana ceny nie resetuje timera;
- sygnaĹ‚ nie moĹĽe pozostaÄ‡ aktywny po upĹ‚ywie terminu;
- czas wygaĹ›niÄ™cia jest deterministyczny i oparty na UTC (`valid_until = activated_at + 5 dni`).

WygaĹ›niÄ™cie (`expire_signals(as_of)`) dziaĹ‚a niezaleĹĽnie od nowej analizy / Ĺ›wiecy â€” moĹĽe byÄ‡ wywoĹ‚ywane nawet gdy nie pojawiĹ‚y siÄ™ nowe dane. OdĹ›wieĹĽenie danych ani ponowne uruchomienie silnika nie przedĹ‚uĹĽajÄ… ĹĽycia sygnaĹ‚u.

### 15.4 Wykrywanie zdarzeĹ„ cenowych (`detection`)

`detect_price_events(signal, high, low, close, timestamp)` rozpoznaje na jednej Ĺ›wiecy OHLC:

- osiÄ…gniÄ™cie Entry (LONG: high >= entry; SHORT: low <= entry),
- osiÄ…gniÄ™cie Stop Loss (LONG: low <= SL; SHORT: high >= SL),
- osiÄ…gniÄ™cie Take Profit / kolejnych celĂłw (odpowiednio dla kierunku).

Nie zakĹ‚ada jednolitego formatu poziomĂłw dla wszystkich strategii â€” poziomy czytane sÄ… z obiektu `Signal`. JeĹ›li jedna Ĺ›wieca obejmuje kilka poziomĂłw (np. SL i TP jednoczeĹ›nie), kolejnoĹ›Ä‡ nie jest rozstrzygana arbitralnie â€” wynik oznaczany jako niejednoznaczny (`ambiguous = True`) z zachowaniem wszystkich trafionych poziomĂłw. Brak uĹĽycia przyszĹ‚ych danych â€” ocena wyĹ‚Ä…cznie na podanej (zamkniÄ™tej) Ĺ›wiecy.

### 15.5 Signal Manager (`manager`)

`SignalManager` (`signals/manager.py`) jest centralnym zarzÄ…dcÄ… sygnaĹ‚Ăłw:

- tworzenie sygnaĹ‚Ăłw z wynikĂłw strategii (nie kaĹĽdy `StrategyResult` tworzy aktywny sygnaĹ‚ â€” kierunek bez triggera H1 pozostaje `CANDIDATE`, bĹ‚Ä…d techniczny nie aktywuje);
- aktualizacjÄ™ istniejÄ…cych konfiguracji bez resetowania timera wygaĹ›niÄ™cia;
- aktywacjÄ™ (`CANDIDATE â†’ ACTIVE`, ustawia `activated_at` i `valid_until`);
- kontrolÄ™ legalnych przejĹ›Ä‡ statusĂłw;
- monitorowanie poziomĂłw i wykrywanie zdarzeĹ„ cenowych (`monitor_candle`);
- wygaszanie (reguĹ‚a 5 dni), anulowanie, zamykanie;
- odczyt aktywnych sygnaĹ‚Ăłw i historii, filtrowanie po instrumencie, strategii, statusie i dacie;
- zapobieganie duplikatom (klucz deduplikacji `instrument_id|strategy_id`, idempotencja â€” wielokrotne przetworzenie tego samego wyniku nie tworzy duplikatĂłw sygnaĹ‚Ăłw ani zdarzeĹ„).

Manager nie zawiera reguĹ‚ konkretnych strategii â€” korzysta wyĹ‚Ä…cznie z ich wynikĂłw i kontraktĂłw. BĹ‚Ä…d jednej konfiguracji nie zatrzymuje przetwarzania pozostaĹ‚ych.

### 15.6 TrwaĹ‚e przechowywanie i historia (`repository`)

Modularny interfejs `SignalRepository` (`signals/repository.py`, klasa ABC) z bezpiecznÄ… implementacjÄ… plikowÄ… `JsonSignalRepository` (katalog `state/signals/`, gitignored):

- `signals.json` â€” aktualny stan kaĹĽdego sygnaĹ‚u (klucz = `signal_id`);
- `events.json` â€” historia zdarzeĹ„ (lista, dopisywana).

Zapis atomowy (plik tymczasowy â†’ `os.replace`) chroni przed uszkodzeniem danych przy awarii. Uszkodzone dane przy odczycie nie blokujÄ… dziaĹ‚ania â€” pojedynczy uszkodzony wpis jest pomijany z diagnostykÄ… (`load_errors`).

Zachowywane: pierwotne uzasadnienie sygnaĹ‚u, kolejne aktualizacje (jako nowe zdarzenia / wersje stanu, nie nadpisanie pierwotnej historii), moĹĽliwoĹ›Ä‡ odtworzenia stanu po restarcie aplikacji (odbudowa indeksu deduplikacji z trwaĹ‚ych danych), filtrowanie po instrumencie, strategii, statusie i dacie.

Historia pozwala odpowiedzieÄ‡: dlaczego sygnaĹ‚ powstaĹ‚? na jakich danych i interwaĹ‚ach siÄ™ opieraĹ‚? jaka byĹ‚a pierwotna konfiguracja? kiedy zostaĹ‚ aktywowany? czy osiÄ…gnÄ…Ĺ‚ Entry? co wydarzyĹ‚o siÄ™ pĂłĹşniej? dlaczego zostaĹ‚ zakoĹ„czony? czy wygasĹ‚? jaka byĹ‚a koĹ„cowa klasyfikacja zdarzeĹ„?

### 15.7 Integracja z MarketEngine

`MarketEngine` (`engine/market_engine.py`) tworzy wĹ‚asnÄ… instancjÄ™ `SignalManager` (lub przyjmuje z zewnÄ…trz) i w `analyze_all()`:

- przekazuje wyniki strategii (`StrategyExecutionResult` + `StrategyResult` + `MultiTimeframeAnalysis`) do `signal_manager.process_strategy_result()`;
- bĹ‚Ä™dy sygnaĹ‚Ăłw dla jednego instrumentu nie blokujÄ… pozostaĹ‚ych (izolacja per instrument);
- wywoĹ‚uje `signal_manager.expire_signals(as_of=finished_at)` niezaleĹĽnie od nowej analizy (reguĹ‚a 5 dni);
- umieszcza `signal_summary` (diagnostyka warstwy sygnaĹ‚Ăłw) w `EngineRunReport.signal_summary`.

Zachowane jest rozdzielenie odpowiedzialnoĹ›ci miÄ™dzy ENGINE, SIGNALS, DATA i REPORTING â€” silnik nie zawiera logiki strategii, a SignalManager nie zawiera reguĹ‚ strategii.

### 15.8 Czas historyczny i point-in-time

`signals/clock.py` udostÄ™pnia interfejs `Clock` (`SystemClock` dla produkcji, `FixedClock` dla backtestingu/testĂłw). `SignalManager` oraz wygaĹ›niÄ™cie przyjmujÄ… kontrolowany czas wykonania (`as_of`), co umoĹĽliwia przetwarzanie zdarzeĹ„ chronologicznie wedĹ‚ug czasu dostÄ™pnoĹ›ci danych i chroni przed lookahead bias w przyszĹ‚ym backtestingu. Nie budowano jeszcze peĹ‚nego symulatora transakcji ani systemu rozliczania portfela.

### 15.9 Diagnostyka

`SignalManager.diagnostics()` oraz `SignalRepository.diagnostics()` zwracajÄ…: liczbÄ™ sygnaĹ‚Ăłw per status, liczbÄ™ zdarzeĹ„, bĹ‚Ä™dy odczytu (uszkodzone dane), Ĺ›cieĹĽki plikĂłw. Obejmuje: kandydatĂłw, aktywnych, wygasĹ‚ych, uniewaĹĽnionych, zakoĹ„czonych, bĹ‚Ä™dy zapisu, bĹ‚Ä™dy odtwarzania, konflikty przejĹ›Ä‡ statusĂłw, duplikaty, niejednoznaczne zdarzenia cenowe.

## 17. TECHNOLOGIE

| Warstwa | Technologia |
|----------|-------------|
| Silnik analityczny | Python 3.12 |
| Modele danych | Pydantic v2 |
| Dane rynkowe | yfinance (D1) |
| Przetwarzanie danych | pandas, numpy |
| Frontend | React + Vite + Tailwind |
| Wykresy | lightweight-charts v4.2.2 |
| Kontrakt publikacji | JSON |
| Automatyzacja | GitHub Actions (przyszĹ‚e) |


## 18. ZASADY ROZWOJU SYSTEMU

- Nie tworzyÄ‡ pustych katalogĂłw ani sztucznych moduĹ‚Ăłw
- Nie tworzyÄ‡ dwĂłch rĂłĹĽnych modeli opisujÄ…cych ten sam obiekt
- Nie powielaÄ‡ obliczeĹ„ â€” kaĹĽdy wskaĹşnik liczony raz przez `INDICATORS`
- KaĹĽda nowa strategia rejestrowana w `StrategyRegistry`
- Backtesting uĹĽywa tych samych strategii co produkcja
- Brak lookahead bias â€” detekcja na zamkniÄ™ciu Ĺ›wiecy t, wykonanie na danych znanych w t+1
- Wszystkie modele Pydantic: `frozen=True`, wymagane pola, opis `Field()`
- Nowe funkcjonalnoĹ›ci dodawane jako nowe moduĹ‚y w istniejÄ…cych warstwach, nie przez modyfikacjÄ™ istniejÄ…cych


## 19. CO JEST PRZYGOTOWANE DO DALEJSZEJ IMPLEMENTACJI

- Centralne kontrakty Pydantic (`contracts.py`): modele domeny, konfiguracja i wersja strategii, wynik wykonania strategii, analiza wielointerwaĹ‚owa, polityka decyzyjna, spec/wynik wskaĹşnika, agregacja strategii, rozszerzony `EngineRunReport`
- Warstwa DATA (rejestr instrumentĂłw, dostawca Yahoo Finance, normalizacja OHLCV, cache, walidacja, jakoĹ›Ä‡ i Ĺ›wieĹĽoĹ›Ä‡, diagnostyka)
- Warstwa MARKET (kontekst D1, trend, struktura H4, zmiennoĹ›Ä‡, poziomy techniczne, analiza D1/H4/H1 z rozdzielonymi czterema wymiarami i politykÄ… decyzyjnÄ…)
- Warstwa INDICATORS (wskaĹşniki: EMA, SMA, RSI, ATR, MACD, Bollinger Bands, wolumen; `IndicatorEngine` z cachem per przebieg i obsĹ‚ugÄ… niewystarczajÄ…cej historii)
- Warstwa STRATEGIES (interfejs `Strategy` z ID, nazwÄ…, wersjÄ…, typem, wymaganymi danymi/wskaĹşnikami/interwaĹ‚ami; klasy bazowe trend i wybicie; rejestr z rejestracjÄ…/usuwaniem/filtrowaniem/wykrywaniem duplikatĂłw i statusami wykonania)
- Warstwa ENGINE (centralny `MarketEngine`: 10-krokowy przepĹ‚yw, `EngineRunReport` z `run_id`, czasami, wersjÄ…, statusem, jakoĹ›ciÄ… danych i wynikami per strategia; odpornoĹ›Ä‡ na awariÄ™ pojedynczego instrumentu)
- Warstwa SIGNALS (kierunek, gotowoĹ›Ä‡ do wejĹ›cia, entry, SL/TP1/TP2, uniewaĹĽnienie, lifecycle)
- Warstwa RESEARCH (historia, statystyki, ocena jakoĹ›ci, analiza okresĂłw)
- Warstwa BACKTESTING (silnik symulacji bez lookahead, kontrola lookahead bias, kontekst historyczny `t`)
- Warstwa REPORTING (briefing, publikacja JSON, diagnostyka przebiegu)
- Warstwa INTEGRATIONS (placeholdery: Telegram, Publisher, NotificationChannel)
- Dokumentacja `docs/ARCHITECTURE.md`


## 26. WARSTWA RESEARCH â€” badania, eksperymenty i ocena skutecznoĹ›ci

Warstwa RESEARCH (`src/market_status/research/`) sĹ‚uĹĽy do rzetelnego oceny strategii, prowadzenia historii eksperymentĂłw, porĂłwnywania wersji metodologii i ograniczania ryzyka dopasowania strategii do danych historycznych. Jest niezaleĹĽna od produkcji â€” nie przejmuje odpowiedzialnoĹ›ci za wykonywanie sygnaĹ‚Ăłw na ĹĽywo ani za ENGINE.

### 26.1 Kontrakty (`contracts_research.py`)

Modele Pydantic: `Hypothesis` (hipoteza badawcza z kryterium potwierdzenia i falsyfikacji), `Experiment` (eksperyment, cykl ĹĽycia DRAFTâ†’RUNNINGâ†’COMPLETED/FAILED/CANCELLED, konfiguracja niezmienna po zakoĹ„czeniu), `ExperimentConfig` (strategia, wersja, parametrĂłw, metodologii, instrumenty, interwaĹ‚y, zakres danych, fingerprint, metoda walidacji, koszty), `ExperimentResult` (metryki, walidacja, multiple testing, jakoĹ›Ä‡ dowodĂłw), `PerformanceMetrics` (wynik brutto/netto w R, win rate, expectancy, profit factor, drawdown, Sharpe/Sortino/Calmar tylko przy wystarczajÄ…cej prĂłbie), `ValidationResult` (walidacja chronologiczna/OOS/walk-forward), `MultipleTestingInfo` (liczba prĂłb, korekta, PBO, DSR), `EvidenceQuality` (klasa jakoĹ›ci dowodĂłw), `ResearchReport` (raport badawczy). Wszystkie modele obliczeniowe budowane sÄ… stopniowo; zapisane wyniki eksperymentĂłw sÄ… zamroĹĽone (`frozen=True`).

### 26.2 Repozytorium (`repository.py`)

Interfejs `ResearchRepository` (ABC) odĹ‚Ä…czony od backendu, z bezpiecznÄ… implementacjÄ… plikowÄ… `JsonResearchRepository`:
- zapis atomowy (plik tymczasowy â†’ `os.replace`) + kopia zapasowa przed nadpisaniem;
- obsĹ‚uga uszkodzonych danych (powrĂłt do kopii zapasowej);
- stabilne identyfikatory UUID, wersjonowanie schematu (`schema_version`), moĹĽliwoĹ›Ä‡ migracji;
- **brak nadpisywania historycznych eksperymentĂłw** â€” konfiguracja i wynik zakoĹ„czonego eksperymentu (COMPLETED/FAILED) sÄ… niezmienne; prĂłba nadpisania rzuca `ValueError`;
- odpornoĹ›Ä‡ na przerwanie zapisu.

### 26.3 Rejestr hipotez i eksperymentĂłw (`registry.py`)

`ResearchRegistry` rejestruje hipotezy (bez automatycznego zakĹ‚adania dodatniej skutecznoĹ›ci â€” wynik negatywny lub nierozstrzygajÄ…cy jest peĹ‚noprawnym wynikiem) i eksperymenty. KaĹĽdy nowy wariant strategii to osobny eksperyment (rĂłĹĽny `config_id`/`params_version`/`strategy_version`). Rejestr umoĹĽliwia tworzenie, zapisywanie konfiguracji, cykl ĹĽycia (start/complete/fail/cancel), wyszukiwanie i filtrowanie (strategia, instrument, status, hipoteza), porĂłwnywanie eksperymentĂłw (`compare_experiments`), grupowanie wedĹ‚ug strategii i instrumentu, Ĺ›ledzenie zmian parametrĂłw oraz odtwarzanie konfiguracji historycznej (`get_historical_config`).

### 26.4 Wykonanie eksperymentu (`runner.py`)

`ExperimentRunner` koordynuje badanie: uruchomienie badania dla jednej strategii na wielu instrumentach, porĂłwnanie wariantĂłw parametrĂłw (osobne eksperymenty), badania na okreĹ›lonych zakresach danych (`data_start`/`data_end`), zapis wynikĂłw i diagnostyki, odtwarzanie konfiguracji oraz **niezaleĹĽnÄ… obsĹ‚ugÄ™ bĹ‚Ä™dĂłw per instrument** â€” bĹ‚Ä…d techniczny jest rejestrowany jako ostrzeĹĽenie i nie jest interpretowany jako negatywny wynik strategii.

Runner wykorzystuje istniejÄ…ce `Strategy` / `StrategyRegistry` i `BacktestEngine` (nie tworzy drugiego backtestingu). Dla kaĹĽdego historycznego momentu `t` buduje `StrategyInput` wyĹ‚Ä…cznie z danych znanych do `t` (point-in-time, przez `HistoricalDataContext`), zbiera sygnaĹ‚y wejĹ›cia/SL/TP i symuluje transakcje przez `BacktestEngine` (brak lookahead bias). Oddziela wykonanie eksperymentu, ocenÄ™ wynikĂłw (metryki), klasyfikacjÄ™ wiarygodnoĹ›ci (evidence) i decyzjÄ™ o dopuszczeniu do dalszych badaĹ„ (rejestr zwraca klasÄ™; nie podejmuje automatycznej decyzji inwestycyjnej).

### 26.5 Walidacja historyczna (`validation.py`)

`ChronologicalValidation` udostÄ™pnia:
- podziaĹ‚ danych na okresy train / validation / holdout (out-of-sample) z dokĹ‚adnymi granicami czasowymi;
- **walk-forward analysis** (sekwencyjne okna treningowy/testowy, chronologia zachowana);
- walidacjÄ™ chronologicznÄ… i porĂłwnanie wynikĂłw miÄ™dzy okresami;
- ocenÄ™ stabilnoĹ›ci parametrĂłw i zachowania w rĂłĹĽnych warunkach rynkowych.

Zasady chronologii i point-in-time:
- nigdy nie miesza przyszĹ‚ych danych z przeszĹ‚ymi;
- brak losowego shuffle w szeregach czasowych;
- point-in-time zachowane (`HistoricalDataContext` przycina ramkÄ™ do indeksu `t`);
- brak informacji niedostÄ™pnej w chwili podejmowania decyzji;
- oddzielenie danych do opracowania strategii od danych oceny;
- zapis dokĹ‚adnych granic czasowych kaĹĽdego zbioru (`ValidationSplit`), moĹĽliwoĹ›Ä‡ odtworzenia podziaĹ‚u;
- zabezpieczenie przed lookahead bias i data leakage (`validate_point_in_time`, `out_of_sample_check`, `is_causal_index_access`).

### 26.6 Multiple testing i overfitting (`multiple_testing.py`)

`MultipleTestingCorrector` rejestruje liczbÄ™ przeprowadzonych prĂłb badawczych (warianty strategii, konfiguracje parametrĂłw, instrumenty, interwaĹ‚y, hipotezy, odrzucone/wybrane wyniki) i zapobiega prezentowaniu najlepszego wyniku z duĹĽej liczby prĂłb jako niezaleĹĽnego dowodu skutecznoĹ›ci.

DostÄ™pne metody ze **jawnymi wymaganiami wejĹ›ciowymi, opisem zaĹ‚oĹĽeĹ„ i ograniczeĹ„**:
- korekta Bonferroni i Holm (krok po kroku);
- kontrola False Discovery Rate (Benjamini-Hochberg);
- **PBO** (Probability of Backtest Overfitting) â€” wymaga `n >= 30` backtestĂłw, w przeciwnym razie `pbo = None` z opisem ograniczenia;
- **DSR** (Deflated Sharpe Ratio) â€” wymaga `n >= 30` zwrotĂłw, w przeciwnym razie `dsr = None` z opisem ograniczenia.

JeĹ›li danych jest za maĹ‚o, wynik oznaczany jest jako niewystarczajÄ…cy do wiarygodnej oceny. Nie wymyĹ›lono progĂłw statystycznych ani nie przypisano strategii statusu skutecznej wyĹ‚Ä…cznie z dodatniego wyniku historycznego.


- Konkrete reguĹ‚y strategii handlowych (trend, wybicie, odwrĂłcenie, kontynuacja, poziomy techniczne, formacje i Ĺ›wiece) â€” interfejs, klasy bazowe i rejestr gotowe; reguĹ‚y w nastÄ™pnym zadaniu
- Ostateczny scoring 0â€“100 â€” nie tworzony; agregacja wynikĂłw jest jakoĹ›ciowa (confidence NONE/LOW/MEDIUM/HIGH) i nie ukrywa konfliktĂłw
- PeĹ‚ny lifecycle sygnaĹ‚Ăłw i wykonanie zleceĹ„ (OPEN â†’ TP/SL/TIME_EXIT/EXPIRED) â€” lifecycle sygnaĹ‚Ăłw wdroĹĽony (warstwa SIGNALS); peĹ‚ne wykonanie zleceĹ„ / symulacja transakcji w nastÄ™pnym zadaniu
- Integracja z frontendem React i Telegram â€” bez zmian (frontend tylko wyĹ›wietla dane z JSON)
- Publikacja do GitHub Pages / GitHub Actions workflow
- Testy jednostkowe, backtesty, benchmarki, peĹ‚ne buildy, pobieranie danych z sieci â€” nie uruchamiane w tym zadaniu


## 21. CO ZOSTAĹO USUNIÄTE Z AKTYWNEJ IMPLEMENTACJI

UsuniÄ™te (nie bÄ™dÄ… czÄ™Ĺ›ciÄ… nowego systemu):

- `core/` â€” caĹ‚a stara implementacja silnika (config, setups, indicators, pipeline, state, risk, strategy_registry, backtest, live_strategies, correlation, strategies, backtest_report)
- `scripts/` â€” wszystkie skrypty (telegram_message, evaluate_strategy, run_strategy_research, check_live_vs_backtest, diag_setups)
- `tests/` â€” wszystkie testy Python (test_setups, test_state, test_backtest, test_risk, itp.)
- `run_daily.py` â€” stary skrypt dziennego skanowania

Zachowane:

- `docs/` â€” caĹ‚a dokumentacja, w tym `AUDIT_REDESIGN.md` (ĹşrĂłdĹ‚o wymagaĹ„) i nowy `ARCHITECTURE.md`
- `frontend-react/` â€” frontend React (bez zmian, z wyjÄ…tkiem nietykalnych elementĂłw)
- `.github/workflows/` â€” konfiguracja CI/CD
- `.clinerules`, `AGENTS.md`, `.gitignore`, `requirements.txt`, `Kalkulator_XTB.html`
- `.git/` â€” peĹ‚na historia git (nie modyfikowana)

Nie dotkniÄ™te:

- `frontend-react/src/components/okazja/OrderModal.jsx`
- `frontend-react/src/components/order/` (OrderTicket.jsx)


### 26.7 Metryki wydajnoĹ›ci (metrics.py)

PerformanceCalculator oblicza PerformanceMetrics na bazie BacktestTrade (warstwa BACKTESTING â€” nie tworzy drugiego symulatora):
- liczba obserwacji/transakcji, win rate, Ĺ›redni zysk/strata, expectancy, profit factor;
- maksymalne obsuniÄ™cie (w R), Ĺ›redni czas trwania pozycji, mediana i odchylenie std wyniku w R, serie zyskĂłw/strat;
- wyniki LONG i SHORT oddzielnie, wynik per instrument/okres/warunki rynkowe (per_instrument / per_period);
- rozrĂłĹĽnienie brutto i netto, jeĹ›li koszty transakcyjne dostÄ™pne (costs_available);
- **Sharpe / Sortino / Calmar zwracane sÄ… None** gdy dane nie pozwalajÄ… na poprawne wyznaczenie (n < 10 lub zerowe odchylenie), z insufficient_data_reason;
- przy braku wiarygodnych danych o spreadzie, swapie, prowizji, poĹ›lizgu i specyfice CFD XTB wynik nie jest przedstawiany jako rzeczywista rentownoĹ›Ä‡ handlu na XTB;
- dane Yahoo Finance traktowane jako dane referencyjne, nie automatycznie jako ceny wykonania CFD (data_source = yahoo_reference).

### 26.8 Ocena jakoĹ›ci dowodĂłw (evidence.py)

EvidenceQualityAssessor ocenia jakoĹ›Ä‡ dowodĂłw na wymiarach (nie arbitralny scoring 0â€“100): wynik historyczny, stabilnoĹ›Ä‡, jakoĹ›Ä‡ danych, wielkoĹ›Ä‡ prĂłby, zgodnoĹ›Ä‡ miÄ™dzy okresami, out-of-sample, podatnoĹ›Ä‡ na zmianÄ™ parametrĂłw, wpĹ‚yw kosztĂłw, ryzyko overfittingu, kompletnoĹ›Ä‡ badania.

Klasy koĹ„cowe:
- INSUFFICIENT_DATA â€” za maĹ‚a prĂłba / brak danych;
- RESEARCH_REQUIRED â€” brak walidacji/OOS, wymagane dalsze badania;
- UNSTABLE â€” rozbieĹĽnoĹ›Ä‡ miÄ™dzy okresami lub wysoka czuĹ‚oĹ›Ä‡ na parametry;
- PROMISING â€” dodatni wynik i OOS potwierdzone, ale nie wszystkie warunki ROBUST (nie oznacza gotowoĹ›ci do handlu);
- ROBUST â€” **tylko gdy speĹ‚nione wszystkie warunki metodologiczne** (dodatni i stabilny wynik, OOS potwierdzone, duĹĽa prĂłba â‰Ą100, dobre dane, niskie overfitting, koszty uwzglÄ™dnione, badanie kompletne); nie moĹĽna przyznaÄ‡ rÄ™cznie bez speĹ‚nienia warunkĂłw;
- REJECTED â€” wynik ujemny lub wysokie overfitting.

KaĹĽda klasa ma uzasadnienie i (gdy nie ROBUST) informacjÄ™ cannot_be_robust_reason.

### 26.9 PorĂłwnywanie wersji strategii (comparison.py)

StrategyComparison porĂłwnuje eksperymenty (rĂłĹĽne strategie, wersje, parametry, instrumenty, interwaĹ‚y, okresy, metody walidacji). UwzglÄ™dnia identycznoĹ›Ä‡/rĂłĹĽnice zbiorĂłw danych, okresu, metodologii, kosztĂłw, wielkoĹ›ci prĂłby i ograniczenia. Nie przedstawia dwĂłch wynikĂłw jako bezpoĹ›rednio porĂłwnywalnych, jeĹ›li rĂłĹĽniÄ… siÄ™ warunkami badania (comparable = False). Wskazuje, ktĂłra zmiana spowodowaĹ‚a zmianÄ™ wyniku (impact_on_result) â€” tylko gdy eksperymenty sÄ… porĂłwnywalne i rĂłĹĽniÄ… siÄ™ jednym elementem.

### 26.10 Raportowanie (reporting.py)

ResearchReportGenerator generuje ResearchReport z: hipotezÄ…, konfiguracjÄ… eksperymentu, strategiÄ… i wersjÄ…, instrumentami, okresem, wielkoĹ›ciÄ… prĂłby, wynikami podstawowymi, metrykami, walidacjÄ…, wynikami out-of-sample, stabilnoĹ›ciÄ…, ostrzeĹĽeniami, ograniczeniami danych, liczbÄ… przetestowanych wariantĂłw i koĹ„cowÄ… klasyfikacjÄ… jakoĹ›ci dowodĂłw. Raport jasno odrĂłĹĽnia wynik historyczny od dowodu przewagi statystycznej (historical_vs_statistical). Brak interfejsu frontendowego ani wizualnego raportu na tym etapie.

### 26.11 Integracja z pozostaĹ‚ymi warstwami

- **DATA** dostarcza dane i informacje o ich jakoĹ›ci (dane przekazywane jako argumenty, nie pobierane z sieci przez RESEARCH);
- **STRATEGIES** zawiera reguĹ‚y strategii (runner uĹĽywa Strategy / StrategyRegistry);
- **BACKTESTING** udostÄ™pnia BacktestEngine i HistoricalDataContext (RESEARCH uĹĽywa, nie tworzy drugiego);
- **RESEARCH** koordynuje eksperymenty i ocenÄ™ wynikĂłw;
- **SIGNALS** dostarcza historiÄ™ sygnaĹ‚Ăłw i zdarzeĹ„ (rozdzielone: sygnaĹ‚ analityczny / zdarzenie cenowe / hipotetyczny wynik strategii / rzeczywista transakcja uĹĽytkownika â€” RESEARCH nie zakĹ‚ada wykonania sygnaĹ‚u na rachunku);
- **REPORTING** prezentuje wyniki, nie podejmuje decyzji badawczych;
- **ENGINE** nie przejmuje odpowiedzialnoĹ›ci za eksperymenty;
- **FRONTEND** nie oblicza skutecznoĹ›ci strategii.
Brak cyklicznych zaleĹĽnoĹ›ci. RESEARCH nie jest w gĹ‚Ăłwnym Ĺ‚aĹ„cuchu decyzyjnym ENGINE.

### 26.12 Ograniczenia danych i kosztĂłw transakcyjnych

- JeĹ›li nie ma wiarygodnych danych o spreadzie, swapie, prowizji, poĹ›lizgu i specyfice CFD XTB, wynik nie jest przedstawiany jako rzeczywista rentownoĹ›Ä‡ handlu na XTB (costs_available = False).
- Dane Yahoo Finance traktowane jako dane referencyjne, nie automatycznie jako rzeczywiste ceny wykonania CFD.
- RESEARCH dostarcza dowodĂłw i diagnostyki, a nie podejmuje automatycznych decyzji inwestycyjnych. PROMISING nie utoĹĽsamia siÄ™ z gotowoĹ›ciÄ… do handlu.

## 20. CO NIE ZOSTAĹO ZBUDOWANE (nastÄ™pne zadania)


## 27. WARSTWA OPERACYJNA — ORCHESTRATOR, MONITORING, PUBLICATION (KROK 7)

Warstwa operacyjna (`src/market_status/ops/`) nieprzebudowuje silnika analitycznego, ani nie tworzy drugiego systemu sygnałów. Koordynuje istniejące moduły (DATA, ENGINE, SIGNALS, REPORTING), zapewnia niezawodne wykonywanie analiz, kontrolę danych, monitoring awarii i bezpieczną publikację wyników Market Status 3.0.

### 27.1 Centralny Orchestrator (`orchestrator.py`)

`RunOrchestrator` koordynuje jeden cykl analityczny w 10 krokach:

1. rozpoczęcie przebiegu — unikalny `run_id`, czasy rozpoczęcia/zakończenia (UTC), plikowa blokada współbieżności (`RunLock`);
2. pobranie danych dla obsługiwanych instrumentów i interwałów (D1, H4, H1) przez istniejącego `DataProvider`;
3. ocenę świeżości i jakości danych (`FreshnessEvaluator` + walidacja `validate_candles`);
4. wykonanie istniejącego `MarketEngine` (bez reimplementacji jego logiki);
5. aktualizację SIGNALS (`SignalManager` — engine wywołuje `process_strategy_result` w `analyze_all`);
6. obsługę wygasania sygnałów (`expire_signals`, reguła 5 dni);
7. wygenerowanie raportu (`EngineRunReport` z engine);
8. przygotowanie danych do publikacji (jeden kontrakt `PublicationContract`);
9. bezpieczną publikację (`SafePublisher`);
10. zapis stanu przebiegu do trwałej historii (`RunHistoryStore`).

Zapewnia unikalny `run_id` (lub podany przez `MARKET_STATUS_RUN_ID` dla idempotentnego powtórzenia), czasy UTC, status całego przebiegu oraz status każdego instrumentu i każdego etapu, informacje o błędach i ostrzeżeniach oraz odtwarzalność informacji o przebiegu (trwały rekord w `state/runs/<run_id>.json`).

Awaria jednego instrumentu nie blokuje analizy pozostałych. Rozróżniane statusy: `FULL_SUCCESS`, `PARTIAL_SUCCESS`, `NO_CURRENT_DATA`, `PROVIDER_ERROR`, `ENGINE_ERROR`, `SAVE_ERROR`, `PUBLISH_ERROR`, `FAILED`.

### 27.2 Harmonogram i GitHub Actions (`run_ops.py`, `.github/workflows/daily.yml`)

- Punkt wejścia: `python run_ops.py --once` (lub `python -m src.market_status.ops.cli --once`). Ten sam kod działa lokalnie i w CI — bez zmiany logiki analitycznej.
- Python 3.12, cache zależności pip, ograniczenie czasu wykonania (domyślny timeout 900 s).
- Kontrola współbieżności: plikowa blokada `.run.lock` w `state/runs` — dwa przebiegi nie mogą nadpisać sobie danych.
- Bezpieczne uprawnienia (`contents: write`, `pages: write`, `id-token: write` tylko tam, gdzie potrzebne).
- Publikacja wyłącznie po poprawnym przygotowaniu danych; w przeciwnym razie zachowuje ostatni poprawny stan.
- Zachowanie logów diagnostycznych (stdout alertów, artefakty `state.json`).
- GitHub Actions traktowany jako best-effort harmonogram — brak uruchomienia w oczekiwanym oknie diagnozowany jako alert `MISSED_RUN`, nie blokuje wykonania.
- Nie wprowadzono płatnych usług ani fikcyjnego serwera backupowego.

### 27.3 Polityka świeżości i jakości danych (`freshness.py`)

Centralna polityka, nie stosująca jednej sztywnej granicy wieku dla wszystkich interwałów i instrumentów:

- granice wieku per interwał (D1 domyślnie 4 dni, H4 1 dzień, H1 6 godzin) konfigurowalne przez zmienne środowiskowe;
- uwzględnienie kalendarza sesji handlowych i strefy czasowej instrumentu (`market_tz` z rejestru) — weekendy i dni bez sesji nie oznaczają automatycznie nieaktualności danych;
- opóźnienie dostawcy (`provider_delay_minutes`) przesuwa granicę wieku — dane mogą być "opóźnione, ale dopuszczalne";
- wykrywanie brakujących świec, duplikatów, nieprawidłowych OHLC, skoków cenowych, niekompletnych zakresów;
- poziomy: `CURRENT` (aktualne), `DELAYED_OK` (opóźnione, ale dopuszczalne), `STALE` (nieaktualne), `INCOMPLETE` (niekompletne), `UNRELIABLE` (niewiarygodne);
- dane nieaktualne lub niewiarygodne nie prowadzą do publikacji nowych aktywnych sygnałów tak, jakby były aktualne;
- brak automatycznej korekty nieprawidłowych danych — oryginał zachowany, anomalie tylko diagnozowane (diagnostyka i pochodzenie danych zachowane).

### 27.4 Odporność na błędy i idempotencja (`run_manager.py`)

- `RunLock` — ochrona przed równoczesnym uruchomieniem dwóch przebiegów; stary lock po procesie, który nie żyje (przerwany przebieg), może zostać przejęty z ostrzeżeniem;
- idempotencja: rekord przebiegu o danym `run_id` nie jest nadpisywany po zakończeniu (`RunHistoryStore.save`);
- retry tylko dla błędów przejściowych dostawcy (`RATE_LIMIT`, `TIMEOUT`, `CONNECTION`, `INCOMPLETE_RESPONSE`); błędy trwałe (`INSTRUMENT_NOT_FOUND`, `NO_HISTORY`, `PARSE_ERROR`) nie są ponawiane bezwarunkowo;
- ograniczenie liczby prób (`max_retries`, domyślnie 3) i timeout całego cyklu (`run_timeout_seconds`, domyślnie 900 s);
- zachowanie poprzedniego poprawnego stanu (`output/state.last_good.json`) po nieudanej aktualizacji — częściowy przebieg nie nadpisuje ostatniego kompletnego i poprawnego stanu publikacji.

### 27.5 Monitoring i alerty (`monitoring.py`)

Centralny monitoring z alertami typu: `MISSED_RUN`, `RUN_FAILED`, `RUN_PARTIAL`, `NO_FRESH_DATA`, `PROVIDER_ERROR`, `SAVE_ERROR`, `PUBLISH_ERROR`, `REPEATED_INSTRUMENT_ERROR`, `NO_SIGNAL_STATE_UPDATE`, `CONTRACT_MISMATCH`. Każdy alert zawiera: rodzaj problemu, czas (UTC), instrument lub etap, `run_id`, krótki opis i informację, czy system opublikował poprawny stan.

- deduplikacja po kluczu (typ + instrument + etap) i rate-limiting (domyślnie co 5 min ten sam klucz) — nie wysyłamy alertu o każdym drobnym ostrzeżeniu;
- kanały: log (stdout, łapane przez logi GitHub Actions) oraz opcjonalny Telegram przez `urllib` (biblioteka standardowa, brak nowych zależności);
- Telegram przygotowany jako opcjonalny kanał powiadomień o awariach i ważnych zdarzeniach — brak konfiguracji (`TELEGRAM_BOT_TOKEN` / `TELEGRAM_CHAT_ID`) nie blokuje działania systemu.

### 27.6 Kontrakt publikacji (`publish.py`)

Jeden spójny kontrakt `PublicationContract` (Pydantic) zawierający:

- wersję schematu (`schema_version`), wersję silnika (`engine_version`), identyfikator przebiegu (`run_id`), czas wygenerowania (`generated_at`);
- czas ostatniej poprawnej analizy, status przebiegu, agregowany status danych;
- listę instrumentów z kontekstem rynkowym, aktywnymi sygnałami i kandydatami;
- historię zdarzeń w zakresie przeznaczonym do publikacji, statusy lifecycle, diagnostykę, ostrzeżenia, informacje o świeżości danych per instrument i interwał.

Zachowane jawne `null` i puste kolekcje tam, gdzie brak wartości. Nie publikuje sekretów, tokenów ani niepotrzebnych szczegółów diagnostycznych. Zgodny z rzeczywistymi kontraktami SIGNALS i ENGINE oraz z oczekiwaniami frontendu (`CONTRACT.md` — pola `state.json` zachowane bez zmian).

### 27.7 Bezpieczna publikacja (`SafePublisher`)

- walidacja kontraktu przed publikacją;
- zapis plików atomowy (`.tmp` + `os.replace`);
- nie publikuje niekompletnego przebiegu (status `FAILED` / `NO_CURRENT_DATA` bez instrumentów → zachowuje poprzedni stan);
- zachowuje ostatni poprawny stan (`state.last_good.json`) po błędzie;
- nie publikuje danych nieaktualnych jako świeżych (statusy `STALE` / `UNRELIABLE` wykluczają nowe aktywne sygnały);
- rozdzielenie danych operacyjnych (`state/runs`) od publicznych (`output/state.json`);
- jednoznaczny timestamp publikacji i identyfikator źródłowego przebiegu (`run_id`).

Istniejący sposób publikacji do GitHub Pages zachowany i dostosowany do nowego kontraktu. Nie zmieniono gałęzi produkcyjnej ani nie uruchomiono publikacji produkcyjnej.

### 27.8 Historia operacyjna i przebiegów (`RunHistoryStore`)

Trwała historia przebiegów w `state/runs/` (gitignored): jeden plik JSON na `run_id`, nigdy nadpisywany po zakończeniu. Każdy rekord zawiera `run_id`, czasy rozpoczęcia/zakończenia, wersję silnika, status, instrumenty, statusy etapów, jakość i świeżość danych, liczbę kandydatów i aktywnych sygnałów, błędy i ostrzeżenia, status publikacji. Retencja ograniczona (domyślnie 100 najnowszych plików); usuwane są wyłącznie pliki z `state/runs` — nigdy dane sygnałów (`state/signals`) ani RESEARCH.

### 27.9 Konfiguracja i sekrety (`config.py`)

- wszystkie wartości z zmiennych środowiskowych (GitHub Secrets w CI); brak tokenów i haseł w repozytorium; brak domyślnych fikcyjnych danych uwierzytelniających;
- opcjonalne integracje (Telegram) nie blokują głównego przebiegu; brakująca konfiguracja diagnozowana czytelnie (`missing_optional_secrets`), nie jako błąd krytyczny;
- bezpieczne wartości domyślne (katalogi, timeouty, granice świeżości, retencja).

### 27.10 Zgodność z frontendem

Frontend (`frontend-react/`) nie jest przebudowywany. Kontrakt publikacji zachowuje pola oczekiwane przez `useMarketData.js` i `config.js` (`generated_at`, `last_bar_date`, `fx_rates`, `instruments[]` z `symbol`, `xtb_symbol`, `group`, `price`, `atr`, `atr_pct`, `regime`, `status`, `signal`, `order_ticket`, `strategies`, `najlepsza`), więc komponenty frontendu — w tym nietykalne `frontend-react/src/components/okazja/OrderModal.jsx` i `frontend-react/src/components/order/` — działają bez zmian. Frontend prezentuje stan silnika, świeżość danych i status sygnałów; nie oblicza strategii ani skuteczności.

### 27.11 Ograniczenia infrastruktury

- harmonogram GitHub Actions to mechanizm best-effort; brak gwarancji dokładnego czasu uruchomienia;
- brak płatnych usług i brak fikcyjnego serwera backupowego;
- wszystkie dane operacyjne (`state/runs`, `state/signals`) restentowe lokalnie; nie wymagają zewnętrznego serwera do późniejszego uruchomienia Orchestratora poza GitHub Actions.

## 28. PODSUMOWANIE ZMIAN (KROK 7)

Zaimplementowane moduły operacyjne w `src/market_status/ops/`: `config.py`, `freshness.py`, `run_manager.py`, `monitoring.py`, `publish.py`, `orchestrator.py`, `cli.py`, oraz skrypt wejściowy `run_ops.py`. Zaktualizowano `.github/workflows/daily.yml` oraz niniejszą dokumentację. Nie wykonano commitów, pushów, testów, buildów ani publikacji produkcyjnej.

## 29. INTEGRACJA FRONTENDU (KROK 8)

Frontend (`frontend-react/`, React + Vite + Tailwind) jest wyłącznie warstwą prezentacyjną. Nie oblicza sygnałów, kierunku rynku, jakości strategii, poziomów Entry/SL/TP ani skuteczności systemu — źródłem prawdy jest backend i kontrakt `PublicationContract` publikowany przez `src/market_status/ops/publish.py` (bezpieczna publikacja `SafePublisher`).

### 29.1 Adapter kontraktu publikacji
- `src/adapters/publicationAdapter.js` — centralny adapter frontendu:
  - pobiera kontrakt z `output/state.json` (dev) lub `data/state.json` (produkcja);
  - rozpoznaje `schema_version` — nieznana wersja nie jest traktowana jako sukces;
  - mapuje kontrakt na modele frontendu (`src/types/contract.js`);
  - obsługuje brakujące i opcjonalne pola;
  - rozróżnia: brak danych, błędny kontrakt, błąd pobierania (sieć);
  - nie traktuje niekompletnego przebiegu (`FAILED` / `NO_CURRENT_DATA`) jako sukcesu;
  - odróżnia aktualny stan od ostatniego poprawnego (`state.last_good.json` przez `SafePublisher.last_good_state()`);
  - zachowuje `run_id`, `generated_at`, `last_good_analysis_at`.
- `src/hooks/usePublication.js` — warstwa React: ładuje kontrakt, udostępnia `contract`, `error`, `fetchError`, `source` (`current` / `last_good` / `none`), `lastGood`, `isLoading`, `hasData`, `isLastGoodFallback` oraz `refresh`.

### 29.2 Modele i typy frontendu
`src/types/contract.js` definiuje modele `PublicationModel` i `InstrumentModel` oraz stałe dla statusów: świeżość danych (`CURRENT` / `DELAYED_OK` / `STALE` / `INCOMPLETE` / `UNRELIABLE`), statusy przebiegu (`FULL_SUCCESS` / `PARTIAL_SUCCESS` / `NO_CURRENT_DATA` / `PROVIDER_ERROR` / `ENGINE_ERROR` / `SAVE_ERROR` / `PUBLISH_ERROR` / `FAILED`), kierunki (`LONG` / `SHORT` / `NONE`), jakość konfiguracji (`NONE` / `WEAK` / `MODERATE` / `STRONG`), gotowość wejścia (`READY` / `WATCH` / `NO_SETUP`) oraz pełny cykl życia sygnału (`CANDIDATE` / `ACTIVE` / `ENTRY_REACHED` / `TARGET_REACHED` / `STOP_LOSS_REACHED` / `INVALIDATED` / `EXPIRED` / `CANCELLED` / `CLOSED`).

### 29.3 Przepływ danych
```
BACKEND (Python, EngineRunReport → PublicationContract → SafePublisher → output/state.json)
        ↓ (JSON, jedyny kontrakt)
FRONTEND (usePublication → PublicationAdapter → PublicationModel/InstrumentModel)
        ↓ (tylko prezentacja)
Komponenty React: panel instrumentów, szczegóły, sygnały, monitoring, research
```
Frontend nie ma własnej logiki decyzyjnej. Wszystkie obliczenia (kierunek, jakość, gotowość, kwalifikacja, poziomy, lifecycle) pochodzą z backendu.

### 29.4 Widoki
- **Panel sytuacji rynkowej** (`MarketDashboard`) — lista instrumentów z rejestru backendu (bez zakładania liczby); dla każdego: nazwa, status danych, kierunek rynku (LONG/SHORT/brak), jakość konfiguracji, gotowość wejścia, kwalifikacja transakcji, sygnał lub brak, poziomy Entry/SL/TP i RR, interwały, czas ostatniej analizy, ostrzeżenia. Kierunek LONG/SHORT bez gotowego wejścia nadal jest pokazywany jako kierunek; brak triggera H1 nie oznacza braku kierunku.
- **Szczegóły instrumentu** (`InstrumentDetail`) — pełna analiza D1/H4/H1, sygnał z poziomami, ostrzeżenia, strategie i zgodność, wykres D1.
- **Sygnały i cykl życia** (`SignalsPanel`) — wszystkie statusy lifecycle z kontraktu (bez uproszczeń): aktywni, kandydaci, Entry osiągnięty, TP, SL, unieważnione, wygasłe (reguła 5 dni od `activated_at`, bez resetowania przy Entry), anulowane, zamknięte. Każdy sygnał: instrument, strategia, kierunek, Entry, SL, TP, RR, aktywacja, status, zdarzenia, powód zakończenia. Brak automatycznego składania zleceń.
- **Monitoring** (`MonitoringPanel`) — statusy świeżości i przebiegu z kontraktu, ostrzeżenia, diagnostyka, tabela świeżości per instrument i interwał. Komunikat gdy präsentowany jest ostatni poprawny stan zamiast najnowszej analizy.
- **Research** (`ResearchPanel`) — miejsce na dane z modułu RESEARCH (klasa dowodów, ocena strategii) jeśli dostępne w kontrakcie; brak fikcyjnych wyników backtestów.

### 29.5 Wykres i źródło danych OHLC
Wykres używa istniejącego komponentu `PriceChart` (SVG, zoom kółkiem, pan, reset, SMA 50/200, krzyże, pivoty, poziomy Entry/SL/TP, linia ostatniego zamknięcia), podłączonego do danych wykresowych z `output/chart/<XTB_SYMBOL>.json` przez istniejący hook `useMarketData` (`loadChart`). Nie generuje fikcyjnej historii cen. Jeśli dane wykresowe są niedostępne, pokazywany jest uczciwy komunikat zamiast wymyślonych danych.

### 29.6 Ograniczenia licencyjne danych
Nie publikuje się ani nie dodaje do repozitorium surowych danych OHLC z Yahoo Finance (ani innego dostawcy) bez potwierdzonego prawa do redystrybucji. Dane wykresowe pochodzą wyłącznie z istniejącego, dopuszczonego źródła (`output/chart`, generowane lokalnie, gitignored). Brak danych wykresowe = komunikat o niedostępności, nie fikcyjne świece.

### 29.7 Język i UX


## 27. WYKRES (LIGHTWEIGHT CHARTS)

### 27.1 Komponent
Wykres delantery (`frontend-react/src/components/chart/PriceChart.jsx`) został zmigrowany z własnej implementacji SVG na bibliotekę **lightweight-charts w wersji 4.2.2** (już obecna w projekcie, zależność `lightweight-charts: ^4.2.2`).

Komponent zapewnia: świece OHLC (série świecowa `candlestick`), zoom i przesuwanie historii (`handleScroll`, `handlePinch`, crosshair), dopasowanie widoku (`timeScale().fitContent()`), czytelną oś czasu i cen, obsługę dostępnych interwałów (prop `timeframe`, domyślnie D1), responsywność (ResizeListener, `applyOptions({width, height})`), poziomy Entry/SL/TP (linie cenowe `createPriceLine` z etykietami), oznaczenia zdarzeń sygnału (marker `circle` na ostatniej świecy z etykietą statusu lifecycle), wolumen jeśli dostępny (histogram), oraz czytelne zachowanie przy braku danych (`available=false` z komunikatem, bez pozornego wykresu).

### 27.2 Rzeczywisty przepływ OHLC
Dane wykresowe nie pochodzą z sieci w czasie renderowania frontendu. Backend generuje pliki `output/chart/<XTB_SYMBOL>.json` (500 świec D1, format `{time, o, h, l, c, [volume]}` plus metadata). Pliki są gitignored (`output/`, `data_cache/`) i nie są redystrybuowane publicznie. Frontend ładuje plik przez hook `useChartData` (`${dataDir()}/chart/<symbol>.json`, dev: `output/`, produkcja: `data/`). Backendowy adapter `ChartDataAdapter` (`src/market_status/data/chart_adapter.py`) odczytuje, waliduje i mapuje plik na model `Candle` (`ChartDataResult` z `available`, `error`, `error_code`, `candles`).

### 27.3 Źródło danych i jego ograniczenia
Źródłem jest lokalny plik wygenerowany przez backend z danych Yahoo Finance (dane referencyjne, nie ceny wykonania CFD XTB). Brak potwierdzonego prawa do redystrybucji surowych danych OHLC przez publiczne GitHub Pages — dane wykresowe pozostają lokalne. Adapter nie tworzy fikcyjnych świec, nie interpoluje ani nie zastępuje brakujących danych losowymi wartościami; przy braku/uszkodzeniu pliku zwraca `available=false` i czytelny błąd.

### 27.4 Integracja poziomów sygnału i lifecycle
Poziomy Entry, SL i TP pochodzą **wyłącznie z sygnału backendu** (`signal.entry`, `stop_loss`/`stop`, `tp1`/`take_profit`/`target`), nie z obliczeń frontendowych. Są pokazywane tylko gdy sygnał jest aktywny (`isSignalActive`); dla statusów terminalnych (`INVALIDATED`, `EXPIRED`, `CANCELLED`, `CLOSED`, `TP`, `SL`, `CLOSED`) poziomy nie są rysowane jako aktywne. Znacznik zdarzenia sygnału pochodzi z historii lifecycle (`lifecycle_status`/`status`) jako marker na ostatniej świecy.

### 27.5 Integracja z frontendem
`InstrumentDetail` i `MainWorkspace` przekazują do `PriceChart` propsy `chart`, `signal`, `loading`, `error`, `symbol` oraz opcjonalnie `timeframe`. Brak danych / błąd / ładowanie mają własne stany komponentu (brak fikcyjnych danych, jawny status dostępności).


## 28. OSOBNY KONTRAKT PUBLIKACJI RESEARCH

### 28.1 Kontrakt
Osobny kontrakt publikacyjny RESEARCH (`src/market_status/research/research_summary.py`, model `ResearchSummary`) zawiera wyłącznie informacje potrzebne frontendowi: `schema_version` (obecnie `1.0.0`), `generated_at`, `engine_version`, `run_id` (przebieg analityczny), `report_id` (raport RESEARCH), `strategy_ids`, `status` oraz `evidence_quality` (klasa jakości dowodów: `INSUFFICIENT_DATA`, `RESEARCH_REQUIRED`, `UNSTABLE`, `PROMISING`, `ROBUST`, `REJECTED`), `sample_size` (liczebność próby), `period` (okres badania), `train_validation_holdout` (podział danych), `walk_forward`, `metrics` (podstawowe metryki wydajności), `data_limitations` (ograniczenia danych) i `methodological_warnings` (ostrzeżenia metodologiczne).

Kontrakt nie kopiuje całej bazy eksperymentów do głównego `PublicationContract` ani nie duplikuje obliczeń metryk — wyniki pochodzą z `ResearchReportGenerator` / `EvidenceQualityAssessor` (warstwa RESEARCH). Zapis w osobnym pliku `output/research_summary.json` (`publish_research_summary`), walidacja przed zapisem (`validate_research_summary`), bezpieczny zapis atomowy (plik tymczasowy + `os.replace`, kopia zapasowa), wersjonowanie schematu (odrzucenie nieznanej wersji).

### 28.2 Bezpieczeństwo interpretacji wyników
Zachowane rozróżnienie klas: `INSUFFICIENT_DATA`, `RESEARCH_REQUIRED`, `UNSTABLE`, `PROMISING`, `ROBUST`, `REJECTED`. Frontend nie może samodzielnie zmienić statusu jakości dowodów ani przyznać `ROBUST` — klasyfikacja jest ustalana przez backend. Brak raportu (`research_summary.json`) jest prezentowany jako „brak wykonanego badania”, a nie jako strategia odrzucona ani brak wyników.

### 28.3 Adapter frontendowy i integracja
Adapter `useResearchSummary` (`frontend-react/src/hooks/useResearchSummary.js`) ładuje plik i obsługuje: brak pliku, uszkodzony JSON, nieznaną wersję schematu, nieaktualny raport (`maxAgeDays`) oraz czytelne komunikaty dla użytkownika. `ResearchPanel` używa tego adaptera i prezentuje podsumowanie (klasa dowodów, metryki, okres, podział danych, ograniczenia, ostrzeżenia), nie obliczając własnych metryk ani progów. Brak raportu nie jest mylony z odrzuconą strategią.


## 29. OGRANICZENIA, KTÓRYCH NIE DAŁO SIĘ USUNĄĆ
- Brak potwierdzonego prawa do redystrybucji surowych danych OHLC (Yahoo Finance) przez publiczne GitHub Pages — wykres pozostaje lokalny; pliki `output/chart/` są gitignored.
- Brak wiarygodnych danych o kosztach transakcyjnych CFD XTB (spread, swap, prowizja, poślizg) — wynik netto w RESEARCH to szacunek, a nie rzeczywista rentowność na XTB.
- Dane Yahoo Finance traktowane jako dane referencyjne, nie ceny wykonania CFD XTB.
- Brak raportu RESEARCH nie jest automatycznie interpretowany jako odrzucenie strategii — brak badania to osobny komunikat.
- Frontend nie wykonuje automatycznego handlu i nie tworzy drugiego silnika analitycznego.
Interfejs po polsku, krótkie komunikaty bez żargonu sugerującego gwarantowany zysk. Strona startowa (`WelcomeScreen`) pozostaje bez zmian; nowe widoki integrują się z istniejącą nawigacją w `App.jsx`. Nietknięte pozostają `frontend-react/src/components/okazja/OrderModal.jsx` oraz `frontend-react/src/components/order/`.
