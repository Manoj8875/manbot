"""Tests for the web admin panel (real HTTP against localhost)."""

import json
import unittest
import urllib.request

from manbot.adapters.discord import DiscordAdapter
from manbot.core import Message, Pipeline
from manbot.llm.mock import CannedLLM
from manbot.web import AdminPanel


def _http(method, url, body=None):
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    if data:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            return resp.status, resp.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode("utf-8")


class TestAdminPanel(unittest.TestCase):
    def setUp(self):
        self.sent = []
        self.discord = DiscordAdapter(
            webhook_url="https://discord.example/webhook",
            http_post=lambda url, payload: self.sent.append(payload) or {},
        )
        self.pipeline = Pipeline(llm=CannedLLM("panel hi"))
        self.panel = AdminPanel(
            self.pipeline, [self.discord], {"llm": {"provider": "mock"}},
            host="127.0.0.1", port=0,
        )
        self.port = self.panel.start()
        self.base = f"http://127.0.0.1:{self.port}"

    def tearDown(self):
        self.panel.stop()

    def test_dashboard_returns_html(self):
        status, body = _http("GET", self.base + "/")
        self.assertEqual(status, 200)
        self.assertIn("Manbot", body)
        self.assertIn("mock-canned", body)

    def test_api_status(self):
        status, body = _http("GET", self.base + "/api/status")
        self.assertEqual(status, 200)
        data = json.loads(body)
        self.assertEqual(data["name"], "manbot")
        self.assertIn("discord", data["adapters"])
        self.assertEqual(data["llm"], "mock-canned")

    def test_api_messages_empty_then_filled(self):
        _, body = _http("GET", self.base + "/api/messages")
        self.assertEqual(json.loads(body), [])
        self.pipeline.handle(Message(
            adapter="console", chat_id="c", user="u", text="hi"))
        _, body = _http("GET", self.base + "/api/messages")
        self.assertEqual(len(json.loads(body)), 2)

    def test_discord_webhook_end_to_end(self):
        status, body = _http("POST", self.base + "/webhook/discord",
                             {"content": "hello", "author": "dave", "channel_id": "7"})
        self.assertEqual(status, 200)
        data = json.loads(body)
        self.assertTrue(data["ok"])
        self.assertEqual(data["reply"], "panel hi")
        self.assertEqual(self.sent, [{"content": "panel hi"}])

    def test_discord_webhook_empty_content_rejected(self):
        status, _ = _http("POST", self.base + "/webhook/discord",
                          {"content": "   "})
        self.assertEqual(status, 400)

    def test_unknown_route_404(self):
        status, _ = _http("GET", self.base + "/nope")
        self.assertEqual(status, 404)


class TestMaskConfig(unittest.TestCase):
    def test_secrets_masked(self):
        from manbot.web.panel import mask_config

        masked = mask_config({
            "llm": {"api_key_env": "MANBOT_LLM_API_KEY"},
            "adapters": {"telegram": {"token_env": "X"}},
            "web": {"port": 8080},
        })
        # Env-var *names* stay visible (they are not secrets); real values mask.
        masked2 = mask_config({"telegram_token": "123:abc", "web": {"port": 8080}})
        self.assertEqual(masked2["telegram_token"], "••••••")
        self.assertEqual(masked2["web"]["port"], 8080)


if __name__ == "__main__":
    unittest.main()
