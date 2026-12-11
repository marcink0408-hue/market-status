# Adapter powiadomień – Market Status dla systemu powiadomień

## Przeznaczenie

Adapter udostępnia systemowi powiadomień portalu rzeczywiste zdarzenia z aplikacji Market Status.
Powiadomienia są pobierane na żądanie (akcja `notifications` przez postMessage), nie generowane automatycznie.

## Kategorie powiadomień

| Kategoria | Opis | Przykład |
|-----------|------|----------|
| `nowy_sygnal` | Pojawienie się nowego sygnału READY | "Nowy sygnał: GOLD – Sprzedaż (NR7)..." |
| `tp_hit` | Osiągnięcie poziomu Take Profit | "Cel cenowy osiągnięty: GOLD..." |
| `sl_hit` | Osiągnięcie poziomu Stop Loss | "Stop Loss trafiony: GOLD..." |
| `time_exit` | Zakończenie sygnału przez czas | "Sygnał zakończony przez czas: GOLD..." |
| `expired` | Wygasnięcie sygnału | "Sygnał wygasły: GOLD..." |
| `data_stale` | Nieaktualne dane | "Dane mogą być nieaktualne..." |
| `data_error` | Błąd danych rynkowych | "Błąd danych rynkowych..." |

## Format powiadomienia

Każde powiadomienie zawiera:

| Pole | Opis |
|------|------|
| `id` | Stabilny identyfikator zdarzenia (np. `signal-new-gold+2026-12-10`) |
| `title` | Tytuł powiadomienia |
| `content` | Treść powiadomienia |
| `date` | Data zdarzenia (ISO) |
| `category` | Kategoria (z tabeli powyżej) |
| `source` | `Market Status` |
| `url` | Link do odpowiedniego widoku w aplikacji |
| `appId` | `market-status` |
| `appName` | `Market Status` |
| `read` | Czy powiadomienie zostało przeczytane |

## Zasady

- Powiadomienia dotyczą wyłącznie rzeczywistych i istotnych zdarzeń
- Nie generuje powiadomień z danych fikcyjnych
- Nie wysyła wielokrotnie tego samego powiadomienia (stabilne ID zapobiegają duplikatom)
- Maksymalnie 50 powiadomień, sortowane od najnowszych
- Dane o nieaktualności są sprawdzane przy każdym pobraniu (próg 4 dni)