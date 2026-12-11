# Adapter AI – Market Status dla centralnego asystenta

## Przeznaczenie

Adapter udostępnia centralnemu asystentowi AI rzeczywiste dane z aplikacji Market Status.
Działa tylko gdy portal żąda kontekstu (akcja `ai_context` przez postMessage).

## Udostępniane informacje

Asystent może uzyskać informacje o:

- **Aktualnie dostępnych sygnałach** – symbole, kierunki, ceny wejścia/SL/TP, statusy, evidence status
- **Instrumentach obserwowanych** – lista instrumentów ze statusami (READY, WATCH, NO_SETUP, DATA_ERROR)
- **Statusach sygnałów** – PENDING, OPEN, TP, SL, TIME_EXIT, EXPIRED
- **Poziomach wejścia, SL i TP** – z order_ticket i sygnałów
- **Aktualnym stanie realizacji** – czy sygnał jest aktywny, zakończony, wygasły
- **Historii zamkniętych sygnałów** – z wynikami w R, datami wyjścia, przyczynami
- **Wynikach historycznych** – statystyki zbiorcze (łącznie, TP, SL, czas, avg R)
- **Dostępnych strategiach** – nazwy strategii używanych przez instrumenty
- **Aktualności danych** – data ostatniej świecy, data wygenerowania stanu
- **Ograniczeniach i ostrzeżeniach** – dane mogą być nieaktualne, aplikacja nie wykonuje transakcji

## Format odpowiedzi

Odpowiedź jest zwracana jako zwięzły tekst w formacie:

```
MARKET STATUS – dane aplikacji (aktualizacja: <data>)
Ostatnia świeca rynkowa: <data>
Wygenerowano: <data>

Instrumenty:
- READY: <liczba>
- WATCH (obserwowane): <liczba>
- Brak setupu: <liczba>
- Błąd danych: <liczba>

Aktywne sygnały (READY):
- <SYMBOL>: LONG/SHORT (kupujo/sprzedaż), wejście <cena>, SL <cena>, TP <cena>, status: <status>, evidence: <status>, ważne do: <data>

Zamknięte sygnały (historyczne): <liczba>
- <SYMBOL> LONG/SHORT (<typ>), <status>, R: <wynik>, wyjście: <data>

Statystyki: łącznie <n>, TP: <n>, SL: <n>, czas/wygasłe: <n>, śr. R: <n>

Uwagi:
- Market Status służy wyłącznie do analizy rynku i ręcznego podejmowania decyzji.
- Aplikacja nie wykonuje transakcji automatycznie.
- Dane mogą być nieaktualne – sprawdź datę ostatniej świecy przed podejmowaniem decyzji.
```

## Zasady interpretacji

Asystent rozróżnia:

- **Rzeczywisty sygnał** – status OPEN, pozycja aktywna
- **Sygnał oczekujący** – status PENDING, czekanie na wejście
- **Sygnał aktywny** – pozycja otwarta (OPEN)
- **Sygnał zakończony** – status TP, SL, TIME_EXIT
- **Wynik historyczny** – zamknięty sygnał z wynikiem w R
- **Obserwacja bez sygnału** – instrument ze statusem WATCH lub NO_SETUP

Asystent **nie może** przedstawiać historycznego wyniku jako aktualnej okazji.
Asystent **nie może** wymyślać cen, sygnałów ani statystyk.
Asystent **powinien** znać datę aktualizacji danych i informować o nieaktualnych danych.
Asystent **nie może** sugerować, że aplikacja wykonuje transakcje.

## Bezpieczeństwo

- Udostępniane są wyłącznie informacje przeznaczone dla uwierzytelnionego właściciela
- Nie przekazuje kluczy API, sekretów ani tokenów
- Nie wysyła całych zbiorów danych – tylko ograniczony kontekst
- Nie przesyła danych do zewnętrznego modelu bez skonfigurowanego i zatwierdzonego dostawcy
- Portal nadal używa `DemoProvider` – adapter jest przygotowany, ale nie deklaruje, że prawdziwy model AI już działa