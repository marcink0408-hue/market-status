"""Warstwa operacyjna Market Status (rebuild 3.0).

Odpowiada za niezawodne uruchamianie cyklu analitycznego, nadzór nad
danymi, monitoring awarii i bezpieczną publikację wyników.

Moduły:
- config        - konfiguracja i sekrety (wyłącznie zmienne środowiskowe)
- freshness     - centralna polityka świeżości i jakości danych
- run_manager   - blokada równoczesnych przebiegów i trwała historia uruchomień
- monitoring    - alerty operacyjne z deduplikacją i rate-limitingiem
- publish       - bezpieczna publikacja zgodna z jednym kontraktem danych
- orchestrator  - centralny mechanizm uruchamiania cyklu analitycznego
- cli           - punkt wejścia wiersza poleceń (działa też poza GitHub Actions)
"""