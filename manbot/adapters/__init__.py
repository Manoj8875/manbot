"""IM adapters package."""

from .base import Adapter
from .console import ConsoleAdapter
from .discord import DiscordAdapter
from .telegram import TelegramAdapter

__all__ = ["Adapter", "ConsoleAdapter", "DiscordAdapter", "TelegramAdapter"]
