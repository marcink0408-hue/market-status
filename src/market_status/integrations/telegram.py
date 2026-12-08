"""Integracja z Telegramem — placeholder na przyszłą implementację.

Na tym etapie nie ma implementacji produkcyjnej. Moduł definiuje interfejs
do wysyłania powiadomień, który będzie zaimplementowany w kolejnych krokach.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class TelegramConfig:
    bot_token: str
    chat_id: str
    parse_mode: str = "HTML"


class TelegramNotifier:
    """Interfejs powiadamiania przez Telegrama (niezaimplementowany)."""

    def __init__(self, config: Optional[TelegramConfig] = None):
        self.config = config

    def send(self, text: str) -> bool:
        """Wyśle wiadomość. Zwraca True przy sukcesie, False przy błędzie.

        Na tym etapie zawsze zwraca False i nie wysyła niczego.
        """
        if self.config is None:
            return False
        # Implementacja w kolejnych krokach — integracja z api.telegram.org
        return False