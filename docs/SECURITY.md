# Ograniczenia i zasady bezpieczeństwa – integracja Market Status

## Zasady bezpieczeństwa

1. **Brak tokenów w postMessage** – żadne tokeny uwierzytelniające, klucze API ani sekretów nie są przekazywane przez kanał postMessage.

2. **Weryfikacja origin** – każda wiadomość jest walidowana pod kątem `event.origin === PORTAL_ORIGIN`.

3. **Weryfikacja source** – każda wiadomość jest walidowana pod kątem `event.source === iframe.contentWindow`.

4. **Minimalny zakres danych** – udostępniane są tylko dane niezbędne dla danej funkcji (kontekst AI, wyniki wyszukiwania, powiadomienia). Nie wysyłane są całe zbiory danych.

5. **Brak automatycznego handlu** – Market Status służy wyłącznie do analizy i ręcznego podejmowania decyzji. Nie dodano automatycznego składania zleceń.

6. **Brak fikcyjnych odpowiedzi AI** – adapter udostępnia tylko rzeczywiste dane z plików JSON. DemoProvider w portalu informuje o braku skonfigurowanego dostawcy modelu AI.

## Ograniczenia danych

- Dane pochodzą z plików JSON generowanych przez pipeline (codziennie o 05:30 UTC)
- Dane mogą być nieaktualne – próg ostrzeżenia to 4 dni od ostatniej świecy
- Kursy FX mogą być puste przy braku sieci podczas generowania
- Ceny z Yahoo Finance są orientacyjne względem CFD XTB
- Historia sygnałów jest idempotentna – istniejące sygnały nie są nadpisywane

## Ograniczenia integracyjne

- Adapter AI jest przygotowany, ale portal nadal używa `DemoProvider` (brak rzeczywistego dostawcy modelu AI)
- Adapter nie deklaruje, że prawdziwy model AI już działa
- Powiadomienia są pobierane na żądanie, nie pushowane w czasie rzeczywistym
- Wyszukiwarka nie pobiera wszystkich danych historycznych przy każdym znaku – dane są buforowane i ograniczane

## Co NIE jest udostępniane

- Klucze API XTB, Telegram ani innych usług
- Tokeny Firebase Auth ani idToken
- Dane użytkownika z localStorage (kapitał, ryzyko, ustawienia)
- Sekrety konfiguracyjne