# Adapter wyszukiwarki – Market Status dla globalnej wyszukiwarki

## Przeznaczenie

Adapter udostępnia globalnej wyszukiwarce portalu rzeczywiste dane z aplikacji Market Status.
Działa tylko gdy użytkownik wpisuje zapytanie w wyszukiwarkę (akcja `search` przez postMessage).

## Wyniki wyszukiwania

Wyszukiwarka znajduje:

- **Instrumenty** – nazwa, symbol XTB, grupa, status, trend
- **Aktualne sygnały** – symbole z sygnałami READY, typ setupu, kierunek, poziomy
- **Sygnały historyczne** – zamknięte sygnały ze statusem i wynikiem
- **Strategie** – nazwy strategii używanych przez instrumenty

## Format wyniku

Każdy wynik zawiera:

| Pole | Opis |
|------|------|
| `id` | Unikalny identyfikownik (np. `instrument-us500`, `signal-us500+2026-12-07`) |
| `title` | Nazwa wyświetlana (np. `US500`, `US500 – Sprzedaż (PULLBACK)`) |
| `description` | Krótki opis (np. `Instrument INDEKSY – status READY, trend UP`) |
| `type` | Typ wyniku: `instrument`, `signal`, `signal_history`, `strategy` |
| `source` | `Market Status` |
| `url` | Bezpośredni adres do odpowiedniego miejsca w aplikacji |
| `appId` | `market-status` |
| `appName` | `Market Status` |
| `icon` | Emoji ikona |
| `date` | Data aktualizacji lub sygnału |

## Wydajność

- Nie pobiera wszystkich historycznych danych przy każdym wpisanym znaku
- Dane są ładowane leniwie i buforowane (state.json, history/signals.json)
- Wyniki są ograniczane do 50 pozycji
- Sortowane po dacie (najnowsze pierwsze)

## Przykładowe wyniki

```json
[
  {
    "id": "instrument-us500",
    "title": "US500",
    "description": "Instrument INDEKSY – status READY, trend UP",
    "type": "instrument",
    "source": "Market Status",
    "url": "https://marcink0408-hue.github.io/market-status/#instrument/us500",
    "appId": "market-status",
    "appName": "Market Status",
    "icon": "📊",
    "date": "2026-12-11T01:43:01.295335+00:00"
  },
  {
    "id": "signal-us500+2026-12-07T00:00:00",
    "title": "US500 – Sprzedaż (PULLBACK)",
    "description": "Sygnał OBSERWACJA: wejście 7187.85, SL 7447.41, TP 6538.95",
    "type": "signal",
    "source": "Market Status",
    "url": "https://marcink0408-hue.github.io/market-status/#instrument/us500",
    "appId": "market-status",
    "appName": "Market Status",
    "icon": "🎯",
    "date": "2026-12-07T00:00:00"
  }
]
```