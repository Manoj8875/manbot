"""Telegram adapter — Bot API long-polling via stdlib urllib.

No SDK needed: ``getUpdates`` pulls messages, ``sendMessage`` replies.
HTTP helpers are injectable (``http_get`` / ``http_post``) so tests can mock
the network. Get a token from @BotFather and set MANBOT_TELEGRAM_TOKEN.
"""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from typing import Callable, TYPE_CHECKING

from ..core import Message
from .base import Adapter

if TYPE_CHECKING:
    from ..core import Pipeline, Reply

GetFn = Callable[[str], dict]
PostFn = Callable[[str, dict], dict]


class TelegramAdapter(Adapter):
    """Telegram bot adapter (polling)."""

    name = "telegram"

    def __init__(
        self,
        token: str,
        http_get: GetFn | None = None,
        http_post: PostFn | None = None,
        timeout: int = 30,
    ):
        if not token:
            raise ValueError("TelegramAdapter needs a bot token (MANBOT_TELEGRAM_TOKEN)")
        self.token = token
        self.timeout = timeout
        self.offset = 0
        self._get = http_get or self._default_get
        self._post = http_post or self._default_post

    @property
    def _base(self) -> str:
        return f"https://api.telegram.org/bot{self.token}"

    def parse_update(self, update: dict) -> Message | None:
        """Convert one getUpdates entry into a Message (None if not text)."""
        msg = update.get("message") or {}
        text = msg.get("text")
        if not text:
            return None
        chat = msg.get("chat", {}) or {}
        sender = msg.get("from", {}) or {}
        user = sender.get("username") or sender.get("first_name") or "user"
        return Message(
            adapter="telegram",
            chat_id=str(chat.get("id", "")),
            user=str(user),
            text=str(text),
            message_id=str(msg.get("message_id", "")),
        )

    def poll_once(self) -> list[Message]:
        url = f"{self._base}/getUpdates?offset={self.offset}&timeout=0"
        try:
            data = self._get(url)
        except Exception as exc:
            raise RuntimeError(f"Telegram getUpdates failed: {exc}") from exc
        messages: list[Message] = []
        for update in data.get("result", []) or []:
            self.offset = max(self.offset, int(update.get("update_id", 0)) + 1)
            parsed = self.parse_update(update)
            if parsed is not None:
                messages.append(parsed)
        return messages

    def send(self, reply: "Reply") -> None:
        url = f"{self._base}/sendMessage"
        try:
            self._post(url, {"chat_id": reply.chat_id, "text": reply.text})
        except Exception as exc:
            raise RuntimeError(f"Telegram sendMessage failed: {exc}") from exc

    def run(self, pipeline: "Pipeline", poll_interval: float = 1.0, max_polls: int | None = None, **kwargs) -> None:
        polls = 0
        while max_polls is None or polls < max_polls:
            polls += 1
            for message in self.poll_once():
                reply = pipeline.handle(message)
                if reply is not None:
                    self.send(reply)
            if max_polls is None or polls < max_polls:
                time.sleep(poll_interval)

    # -- default HTTP helpers (urllib) ------------------------------------

    def _default_get(self, url: str) -> dict:
        req = urllib.request.Request(url, method="GET")
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="ignore")[:300]
            raise RuntimeError(f"Telegram API HTTP {exc.code}: {body}") from exc

    def _default_post(self, url: str, payload: dict) -> dict:
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="ignore")[:300]
            raise RuntimeError(f"Telegram API HTTP {exc.code}: {body}") from exc
