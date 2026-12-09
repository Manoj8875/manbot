"""Base interface for LLM adapters."""

from __future__ import annotations

from abc import ABC, abstractmethod


class LLMAdapter(ABC):
    """Anything that turns a list of chat messages into a reply string."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Human-readable adapter name (shown in the admin panel)."""

    @abstractmethod
    def chat(self, messages: list[dict]) -> str:
        """Return the assistant reply for *messages* (OpenAI chat format)."""
