"""Offline LLM adapters — no network, for tests and local demos."""

from __future__ import annotations

from .base import LLMAdapter


def _last_user_text(messages: list[dict]) -> str:
    for msg in reversed(messages):
        if msg.get("role") == "user":
            return str(msg.get("content", ""))
    return ""


class EchoLLM(LLMAdapter):
    """Echoes the last user message. Default provider: works with no keys."""

    name = "mock-echo"

    def chat(self, messages: list[dict]) -> str:
        return "Echo: " + _last_user_text(messages)


class CannedLLM(LLMAdapter):
    """Always returns the same reply (handy for tests and demos)."""

    name = "mock-canned"

    def __init__(self, reply: str = "Hello from Manbot."):
        self.reply = reply

    def chat(self, messages: list[dict]) -> str:
        return self.reply
