"""Tests for the Discord adapter (beta, webhook-based, mocked HTTP)."""

import unittest

from manbot.adapters.discord import DiscordAdapter
from manbot.core import Reply


class TestDiscordAdapter(unittest.TestCase):
    def test_parse_payload_builds_message(self):
        adapter = DiscordAdapter()
        msg = adapter.parse_payload(
            {"content": "hello bot", "author": "carol", "channel_id": "99"}
        )
        self.assertIsNotNone(msg)
        self.assertEqual(msg.adapter, "discord")
        self.assertEqual(msg.chat_id, "99")
        self.assertEqual(msg.user, "carol")
        self.assertEqual(msg.text, "hello bot")

    def test_parse_payload_empty_content_returns_none(self):
        adapter = DiscordAdapter()
        self.assertIsNone(adapter.parse_payload({"content": "   "}))
        self.assertIsNone(adapter.parse_payload({}))

    def test_send_posts_content_to_webhook(self):
        sent = {}

        def fake_post(url, payload):
            sent["url"] = url
            sent["payload"] = payload
            return {}

        adapter = DiscordAdapter(
            webhook_url="https://discord.com/api/webhooks/123/abc",
            http_post=fake_post,
        )
        adapter.send(Reply(text="hi there", chat_id="99"))
        self.assertEqual(sent["url"], "https://discord.com/api/webhooks/123/abc")
        self.assertEqual(sent["payload"], {"content": "hi there"})

    def test_send_without_webhook_raises(self):
        with self.assertRaises(RuntimeError):
            DiscordAdapter().send(Reply(text="hi", chat_id="1"))


if __name__ == "__main__":
    unittest.main()
