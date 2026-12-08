"""Publikacja wyników — interface dla publikacji na zewnętrzne systemy.

Placeholder na przyszłe wdrożenia (GitHub Pages, API, pliki JSON, itp.).
"""

from __future__ import annotations

from abc import ABC, abstractmethod


class Publisher(ABC):
    """Bazowy interfejs wydawcy wyników."""

    @abstractmethod
    def publish(self, data: dict) -> bool:
        """Opublikuj dane. Zwraca True przy sukcesie."""
        ...