"""Plugin system for Manbot.

A plugin answers a message directly (commands) and short-circuits the LLM.
Interface: ``handles(message) -> bool`` and ``handle(message) -> str | None``.
The registry tries plugins in registration order; the first hit wins.

To add a plugin: subclass :class:`Plugin`, implement both methods, add it to
``make_plugins()`` in ``manbot/core.py`` and list its name in config.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime, timezone
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .core import Message


class Plugin(ABC):
    """Base class for a Manbot plugin."""

    name: str = "base"
    description: str = ""

    def handles(self, message: "Message") -> bool:
        """True if this plugin wants to answer *message*."""
        return False

    @abstractmethod
    def handle(self, message: "Message") -> str | None:
        """Return the reply text, or None to let the next plugin/LLM try."""
        raise NotImplementedError


class PluginRegistry:
    """Ordered list of plugins; first handling plugin wins."""

    def __init__(self, plugins: list[Plugin] | None = None):
        self.plugins: list[Plugin] = list(plugins or [])

    def register(self, plugin: Plugin) -> None:
        self.plugins.append(plugin)

    def handle(self, message: "Message") -> str | None:
        for plugin in self.plugins:
            try:
                if plugin.handles(message):
                    reply = plugin.handle(message)
                    if reply is not None:
                        return reply
            except Exception:
                # A broken plugin must never kill the pipeline.
                continue
        return None

    def help_text(self) -> str:
        lines = ["Available commands:"]
        for plugin in self.plugins:
            if plugin.description:
                lines.append(f"  {plugin.description}")
        if len(lines) == 1:
            lines.append("  (no commands registered)")
        return "\n".join(lines)


def _is_command(message: "Message", command: str) -> bool:
    """True if the message text is exactly ``/command`` (case-insensitive)."""
    text = (message.text or "").strip().lower()
    return text == command or text.startswith(command + " ")


class PingPlugin(Plugin):
    """Health check: /ping -> pong."""

    name = "ping"
    description = "/ping — check the bot is alive"

    def handles(self, message: "Message") -> bool:
        return _is_command(message, "/ping")

    def handle(self, message: "Message") -> str | None:
        return "pong"


class HelpPlugin(Plugin):
    """/help -> list all registered commands."""

    name = "help"
    description = "/help — list commands"

    def __init__(self) -> None:
        self.registry: PluginRegistry | None = None

    def handles(self, message: "Message") -> bool:
        return _is_command(message, "/help")

    def handle(self, message: "Message") -> str | None:
        if self.registry is not None:
            return self.registry.help_text()
        return "Available commands:\n  /ping — check the bot is alive\n  /help — list commands"


class TimePlugin(Plugin):
    """/time -> current UTC time (works fully offline)."""

    name = "time"
    description = "/time — current UTC time"

    def handles(self, message: "Message") -> bool:
        return _is_command(message, "/time")

    def handle(self, message: "Message") -> str | None:
        now = datetime.now(timezone.utc)
        return "Current time (UTC): " + now.strftime("%Y-%m-%d %H:%M:%S UTC")
