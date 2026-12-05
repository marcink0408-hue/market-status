# Swing Signals – specyfikacja v1
Cel: generator sygnałów dla swing tradera (wejście raz, wyjście na SL/TP). Silnik liczy raz dziennie po zamknięciu świecy D1, tylko zamknięte świece, bez lookahead.
Dane: D1 (do walidacji 5-10 lat), W1 z resamplingu D1. 4H opcjonalnie w kolejnych wersjach.
1. Trend: D1 UP = close>EMA50>EMA200, DOWN odwrotnie, inaczej RANGE. Filtr W1: close vs EMA20(W1). Kierunek: D1 UP i W1 nie-DOWN -> LONG;
   D1 DOWN i W1 nie-UP -> SHORT; w innym wypadku BRAK KIERUNKU. Parametry w config.
2. Miejsce: kierunek wyznaczony, a cena jest w strefie S/R zgodnej z kierunkiem lub <=0.5 ATR(D1) od niej albo od EMA50(D1) (korekta w trendzie);
   odległość od EMA50 <= 2.5 ATR (nie goń ruchu).
3. Trigger (zamknięta D1): bullish/bearish engulfing, pin bar (hammer/shooting star), zamknięcie ponad/pod ekstremum poprzedniej świecy po >=2 zamknięciach przeciw trendowi.
4. Poziomy: entry = zamknięcie świecy sygnałowej (realne wejście akceptowane do 0.5 ATR od entry); SL = ekstremum świecy sygnałowej lub granica strefy -/+ 0.5 ATR,
   max 3 ATR; TP = najbliższa strefa przeciwna; RR >= 2; brak celu lub RR < 2 -> brak sygnału (z powodem po polsku).
5. Zarządzanie (podpowiedzi): po 1R SL na wejście; sygnał wejścia wygasa po 3 świecach D1; sugestia wyjścia po 20 świecach D1 bez TP/SL; zamknięcie D1 poza SL = wyjście.
6. Statusy: BRAK KIERUNKU | OBSERWUJ (kierunek, brak miejsca; podaj strefę do obserwacji) | PRZYGOTOWANIE (cena w miejscu, czeka na świecę) | SYGNAŁ (świeca potwierdziła) | W TOKU | ZAKOŃCZONY.
7. Rejestr: signals_history.json (id, symbol, kierunek, data, entry, SL, TP, RR, wynik TP/SL/otwarty/wygasły, wynik w R). Jeden aktywny sygnał na instrument.
8. Ryzyko: rozmiar pozycji z 1% kapitału (Kalkulator_XTB.html); grupy skorelowane (USD: eurusd/usdpln/usdjpy/eurpln; akcje: us500/eu50/uk100/w20; metale: gold/silver/copper) - ostrzeżenie przy kilku sygnałach w grupie.
9. Harmonogram: cron raz dziennie po zamknięciu D1 (pon-pt, wieczorem UTC); opcjonalnie alert Telegram.
10. Walidacja: replay D1 5-10 lat na 11 symbolach, bez lookahead, parametry ustalone z góry (bez strojenia pod wynik), metryki: sygnały/rok, odsetek TP, średnie R, maks. obsunięcie w R, porównanie z wejściem losowym w trendzie. Nie jest to gwarancja skuteczności.
