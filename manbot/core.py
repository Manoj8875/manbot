"""Core message pipeline for Manbot.

Flow: Adapter receives a Message -> Pipeline -> Reply.
  1. Plugins get first shot (commands answer directly, short-circuiting).
  2. Knowledge base search adds matching chunks to the prompt.
  3. The LLM produces the reply.

Nothing here touches the network. Adapters and LLMs are injected.
"""

from __future__ import annotations

import threading
import time
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .kb.store import KnowledgeBase
from .llm.base import LLMAdapter
from .llm.mock import EchoLLM
from .llm.openai_compat import OpenAICompatibleLLM
from .plugins import HelpPlugin, PingPlugin, PluginRegistry, TimePlugin


@dataclass
class Message:
    """One incoming chat message, normalised across adapters."""

    adapter: str
    chat_id: str
    user: str
    text: str
    message_id: str = ""
    timestamp: float = field(default_factory=time.time)


@dataclass
class Reply:
    """One outgoing reply, to be sent back on the same adapter."""

    text: str
    chat_id: str


class MessageLog:
    """Thread-safe in-memory ring buffer of recent traffic (for the panel)."""

    def __init__(self, maxlen: int = 200):
        self._entries: deque[dict[str, Any]] = deque(maxlen=maxlen)
        self._lock = threading.Lock()

    def add(self, direction: str, message: Message | Reply, text: str) -> None:
        with self._lock:
            self._entries.append(
                {
                    "direction": direction,
                    "adapter": getattr(message, "adapter", "?"),
                    "chat_id": message.chat_id,
                    "user": getattr(message, "user", "bot"),
                    "text": text,
                    "timestamp": time.time(),
                }
            )

    def recent(self, limit: int = 50) -> list[dict[str, Any]]:
        with self._lock:
            return list(self._entries)[-limit:]

    def __len__(self) -> int:
        with self._lock:
            return len(self._entries)


class Pipeline:
    """Routes a message through plugins, knowledge base and LLM."""

    def __init__(
        self,
        llm: LLMAdapter,
        kb: KnowledgeBase | None = None,
        plugins: PluginRegistry | None = None,
        system_prompt: str = "You are a helpful assistant.",
        log: MessageLog | None = None,
        kb_top_k: int = 3,
    ):
        self.llm = llm
        self.kb = kb
        self.plugins = plugins or PluginRegistry()
        self.system_prompt = system_prompt
        self.log = log or MessageLog()
        self.kb_top_k = kb_top_k

    def handle(self, message: Message) -> Reply | None:
        """Handle one message; returns a Reply, or None for empty input."""
        text = (message.text or "").strip()
        if not text:
            return None
        self.log.add("in", message, text)

        # 1. Plugins first — a command answer short-circuits the LLM.
        plugin_reply = self.plugins.handle(message)
        if plugin_reply is not None:
            reply = Reply(text=plugin_reply, chat_id=message.chat_id)
            self.log.add("out", reply, reply.text)
            return reply

        # 2. Knowledge base context (best-effort; empty KB is fine).
        context = ""
        if self.kb is not None:
            chunks = self.kb.search(text, top_k=self.kb_top_k)
            if chunks:
                context = "\n---\n".join(chunk.text for chunk in chunks)

        # 3. LLM.
        messages = [{"role": "system", "content": self.system_prompt}]
        if context:
            messages.append(
                {
                    "role": "system",
                    "content": "Relevant knowledge from the local knowledge base:\n" + context,
                }
            )
        messages.append({"role": "user", "content": text})
        answer = self.llm.chat(messages)
        reply = Reply(text=answer, chat_id=message.chat_id)
        self.log.add("out", reply, reply.text)
        return reply


def make_llm(llm_cfg: dict) -> LLMAdapter:
    """Build the LLM adapter from the ``llm`` config section."""
    provider = str(llm_cfg.get("provider", "mock")).lower()
    if provider == "mock":
        return EchoLLM()
    if provider == "openai":
        import os

        api_key = os.environ.get(str(llm_cfg.get("api_key_env", "")), "")
        return OpenAICompatibleLLM(
            base_url=str(llm_cfg.get("base_url", "https://api.openai.com/v1")),
            api_key=api_key,
            model=str(llm_cfg.get("model", "gpt-4o-mini")),
            timeout=int(llm_cfg.get("timeout", 30)),
        )
    raise ValueError(f"Unknown LLM provider: {provider!r} (expected 'mock' or 'openai')")


def make_plugins(names: list[str]) -> PluginRegistry:
    """Build the plugin registry from the ``plugins`` config list."""
    registry = PluginRegistry()
    known = {
        "ping": PingPlugin(),
        "help": HelpPlugin(),
        "time": TimePlugin(),
    }
    for name in names:
        plugin = known.get(str(name).lower())
        if plugin is not None:
            registry.register(plugin)
    # Help needs the registry to list commands.
    for plugin in registry.plugins:
        if isinstance(plugin, HelpPlugin):
            plugin.registry = registry
    return registry


def make_kb(kb_cfg: dict) -> KnowledgeBase | None:
    """Build the knowledge base from the ``kb`` config section (None if no dir)."""
    kb_dir = kb_cfg.get("dir")
    if not kb_dir:
        return None
    kb = KnowledgeBase()
    path = Path(str(kb_dir))
    if path.exists():
        kb.load_dir(path)
    return kb


def build_pipeline(cfg: dict, llm: LLMAdapter | None = None) -> Pipeline:
    """Build a ready-to-use Pipeline from a loaded config dict."""
    llm_obj = llm or make_llm(cfg.get("llm", {}))
    kb_obj = make_kb(cfg.get("kb", {}))
    plugins = make_plugins(cfg.get("plugins", []))
    return Pipeline(
        llm=llm_obj,
        kb=kb_obj,
        plugins=plugins,
        system_prompt=str(cfg.get("system_prompt", "You are a helpful assistant.")),
        kb_top_k=int(cfg.get("kb", {}).get("top_k", 3)),
    )
