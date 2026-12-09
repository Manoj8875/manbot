"""Discord adapter — BETA.

v1 sends through a Discord webhook URL (set MANBOT_DISCORD_WEBHOOK_URL) and
receives through the web panel's ``POST /webhook/discord`` endpoint, which
forwards the payload here. There is no gateway connection and no slash
commands yet — that is the v2 work (see README roadmap).

Payload format for inbound messages (JSON):
    {"content": "hello", "author": "alice", "channel_id": "123"}
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Callable, TYPE_CHECKING

from ..core import Message
from .base import Adapter

if TYPE_CHECKING:
    from ..core import Reply

PostFn = Callable[[str, dict], dict]


class DiscordAdapter(Adapter):
    """Discord adapter, webhook-based (beta)."""

    name = "discord"

    def __init__(
        self,
        webhook_url: str = "",
        http_post: PostFn | None = None,
        timeout: int = 30,
    ):
        self.webhook_url = webhook_url
        self.timeout = timeout
        self._post = http_post or self._default_post

    def parse_payload(self, payload: dict) -> Message | None:
        """Convert an inbound webhook payload into a Message (None if empty)."""
        content = (payload.get("content") or "").strip()
        if not content:
            return None
        return Message(
            adapter="discord",
            chat_id=str(payload.get("channel_id", "discord")),
            user=str(payload.get("author", "user")),
            text=content,
            message_id=str(payload.get("id", "")),
        )

    def send(self, reply: "Reply") -> None:
        if not self.webhook_url:
            raise RuntimeError(
                "DiscordAdapter has no webhook URL (MANBOT_DISCORD_WEBHOOK_URL)"
            )
        self._post(self.webhook_url, {"content": reply.text})

    def _default_post(self, url: str, payload: dict) -> dict:
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                raw = resp.read().decode("utf-8")
                return json.loads(raw) if raw else {}
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="ignore")[:300]
            raise RuntimeError(f"Discord webhook HTTP {exc.code}: {body}") from exc
