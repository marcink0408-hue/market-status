# Kontrakt komunikacyjny – Market Status ↔ MARCIN PLATFORM

## Przegląd

Komunikacja między portalem MARCIN PLATFORM a aplikacją Market Status odbywa się przez ukryty iframe i `postMessage`.
Kontrakt jest zgodny z wzorcem zastosowanym dla MARCIN DOM (`notatnik-mamy/src/integration/`).

## Adresy

| Element | Adres |
|---------|-------|
| Portal | `https://marcink0408-hue.github.io/` |
| Market Status | `https://marcink0408-hue.github.io/market-status/` |
| `PORTAL_ORIGIN` | `https://marcink0408-hue.github.io` |

## Typy wiadomości

| Typ | Stała | Kierunek | Opis |
|-----|-------|----------|------|
| Żądanie | `MARKET_STATUS_INTEGRATION_REQUEST` | Portal → Market Status | Żądanie danych (ping, ai_context, search, notifications) |
| Odpowiedź | `MARKET_STATUS_INTEGRATION_RESPONSE` | Market Status → Portal | Odpowiedź na żądanie |

## Struktura żądania

```json
{
  "type": "MARKET_STATUS_INTEGRATION_REQUEST",
  "id": "ms_<timestamp>_<random>",
  "action": "ping|ai_context|search|notifications",
  "payload": { ... },
  "timestamp": "2026-12-11T01:43:01.295335+00:00"
}
```

## Struktura odpowiedzi

```json
{
  "type": "MARKET_STATUS_INTEGRATION_RESPONSE",
  "requestId": "ms_<timestamp>_<random>",
  "success": true,
  "data": { ... },
  "error": null,
  "timestamp": "2026-12-11T01:43:01.295335+00:00"
}
```

## Walidacja wiadomości

Każda wiadomość jest walidowana po stronie odbiorcy:

1. **origin** – musi być równe `PORTAL_ORIGIN` (`https://marcink0408-hue.github.io`)
2. **source** – musi być oknem zawartości iframe (`event.source === state.iframe.contentWindow`)
3. **typ** – musi być `MARKET_STATUS_INTEGRATION_REQUEST` lub `MARKET_STATUS_INTEGRATION_RESPONSE`
4. **id** – musi być obecny i typu string
5. **action** – musi być obecny i typu string (tylko dla żądań)

## Obsługa błędów

- Timeout żądania: 5000 ms
- Nieznana akcja: odpowiedź z `success: false` i błędem `Nieznana akcja: <action>`
- Błąd wewnętrzny: odpowiedź z `success: false` i komunikatem błędu
- Brak dostępności: `isAvailable()` zwraca `false` dopóki iframe nie zostanie załadowany

## Bezpieczeństwo

- Żadne tokeny uwierzytelniające nie są przekazywane przez `postMessage`
- Nie zakłada się dostępu do JavaScript innej aplikacji tylko dlatego, że jest otwarta w portalu
- Każda aplikacja ma własny, izolowany adapter
- Rozszerzenia kontraktu muszą być zgodne wstecz (nie psują integracji MARCIN DOM)