"""Powiadomienia — interface dla systemu powiadomień (email, Slack, webhook).

Placeholder na przyszłe wdrożenia.
"""

from __future__ import annotations

import abc
from dataclasses import dataclass


class NotificationChannel(abc.ABC):
    """Bazowy kanał powiadomień — do zaimplementowania w przyszłości."""

    @abc.abstractmethod
    def send(self, notification: "Notification") -> bool:
        ...


@dataclass
class Notification:
    title: str
    message: str
    level: str = "info"  # info, warning, error