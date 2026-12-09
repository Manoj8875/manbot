"""OpenAI-compatible LLM adapter (stdlib urllib only).

Works with any endpoint that speaks the OpenAI ``/chat/completions`` API:
OpenAI, DeepSeek, Grok (xAI), Ollama (``/v1``), Gemini-compatible proxies, etc.
Just point ``base_url`` at the provider and set the model + API key.

The API key comes from an environment variable (see config) — never from a
file, and never logged. ``http_post`` is injectable so tests can mock the
network without touching urllib.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Callable

from .base import LLMAdapter

PostFn = Callable[[str, dict, dict], dict]


class OpenAICompatibleLLM(LLMAdapter):
    """Chat-completions client for any OpenAI-compatible endpoint."""

    name = "openai-compatible"

    def __init__(
        self,
        base_url: str,
        api_key: str = "",
        model: str = "gpt-4o-mini",
        timeout: int = 30,
        http_post: PostFn | None = None,
    ):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.timeout = timeout
        self._post = http_post or self._default_post

    def chat(self, messages: list[dict]) -> str:
        url = f"{self.base_url}/chat/completions"
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        payload = {"model": self.model, "messages": messages}
        try:
            data = self._post(url, payload, headers)
        except Exception as exc:
            raise RuntimeError(f"LLM request to {self.base_url} failed: {exc}") from exc
        try:
            return str(data["choices"][0]["message"]["content"])
        except (KeyError, IndexError, TypeError) as exc:
            raise RuntimeError(
                f"Unexpected LLM response shape from {self.base_url}: {data!r}"
            ) from exc

    def _default_post(self, url: str, payload: dict, headers: dict) -> dict:
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers=headers,
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="ignore")[:500]
            raise RuntimeError(f"LLM API returned HTTP {exc.code}: {body}") from exc
