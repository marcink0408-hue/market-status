# Architektura integracji z MARCIN PLATFORM

## Cel

Integracja Market Status z centralnym portalem MARCIN PLATFORM, analogicznie do integracji MARCIN DOM.
Aplicacja udostępnia swoje dane trzem systemom portalu:

1. **Centralny asystent AI** – kontekst o sygnałach, instrumentach, wynikach
2. **Globalna wyszukiwarka** – wyszukiwanie instrumentów, sygnałów, strategii
3. **System powiadomień** – powiadomienia o nowych sygnałach, zmianach statusów, błędach danych

## Komponenty

### Market Status (aplikacja, gałąź `v3`)

- `frontend-react/src/integration/portalBridge.js` – most integracyjny (postMessage)
- `frontend-react/src/main.jsx` – inicjalizacja mostu, eksport `window.MARKET_STATUS_INTEGRATION`
- Dane: `data/state.json`, `data/chart/*.json`, `history/signals.json`

### MARCIN PLATFORM (portal, gałąź `main`)

- `portal/src/js/market-status-integration.js` – adapter portalowy (iframe + postMessage)
- `portal/src/js/app-registry.js` – rejestr z flagami `aiIntegration: true`, `searchAdapter: true`, `notificationAdapter: true`
- `portal/src/index.html` – ładowanie skryptu, rejestracja adapterów

## Mechanizm komunikacji

Komunikacja odbywa się przez ukryty iframe w portalu, który ładuje aplikację Market Status.
Wiadomości wymieniane są przez `postMessage` z walidacją:

- **origin** – `https://marcink0408-hue.github.io`
- **source** – okno zawartości iframe
- **typ wiadomości** – `MARKET_STATUS_INTEGRATION_REQUEST` / `MARKET_STATUS_INTEGRATION_RESPONSE`
- **id żądania** – unikalne, używane do dopasowania odpowiedzi

Żadne tokeny uwierzytelniające ani klucze API nie są przekazywane przez ten kanał.

## Akcje obsługiwane przez most

| Akcja | Opis | Używane przez |
|-------|------|---------------|
| `ping` | Sprawdzenie dostępności aplikacji | Wszystkie systemy |
| `ai_context` | Kontekst dla asystenta AI | Centralny asystent AI |
| `search` | Wyniki wyszukiwania | Globalna wyszukiwarka |
| `notifications` | Lista powiadomień | System powiadomień |

## Przepływ danych

1. Portal ładuje ukryty iframe z URL Market Status
2. Most integracyjny w aplikacji inicjalizuje się i nasłuchuje wiadomości
3. Portal wysyła żądanie przez `postMessage`
4. Most odbiera, waliduje, przetwarza i odpowiada przez `postMessage`
5. Portal odbiera odpowiedź i przekazuje ją do odpowiedniego systemu

## Niezależność

Market Status pozostaje niezależnym repozytorium. Portal nie zawiera kopii kodu aplikacji.
Integracja opiera się wyłącznie na publicznych plikach danych udostępnianych przez GitHub Pages.