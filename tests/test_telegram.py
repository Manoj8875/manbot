"""Tests for the Telegram adapter (mocked HTTP, no network)."""

import unittest

from manbot.adapters.telegram import TelegramAdapter

UPDATE = {
    "update_id": 42,
    "message": {
        "message_id": 7,
        "from": {"id": 111, "username": "alice", "first_name": "Alice"},
        "chat": {"id": 222, "type": "private"},
        "date": 1796000000,
        "text": "Hello Manbot",
    },
}


class TestTelegramAdapter(unittest.TestCase):
    def test_parse_update_extracts_fields(self):
        adapter = TelegramAdapter("TOKEN")
        msg = adapter.parse_update(UPDATE)
        self.assertIsNotNone(msg)
        self.assertEqual(msg.adapter, "telegram")
        self.assertEqual(msg.chat_id, "222")
        self.assertEqual(msg.user, "alice")
        self.assertEqual(msg.text, "Hello Manbot")
        self.assertEqual(msg.message_id, "7")

    def test_parse_update_without_text_returns_none(self):
        adapter = TelegramAdapter("TOKEN")
        self.assertIsNone(adapter.parse_update({"message": {"photo": []}}))
        self.assertIsNone(adapter.parse_update({}))

    def test_parse_update_falls_back_to_first_name(self):
        adapter = TelegramAdapter("TOKEN")
        update = {"message": {"message_id": 1,
                              "from": {"first_name": "Bob"},
                              "chat": {"id": 5}, "text": "hi"}}
        self.assertEqual(adapter.parse_update(update).user, "Bob")

    def test_poll_once_returns_messages_and_advances_offset(self):
        calls = []
        adapter = TelegramAdapter(
            "TOKEN",
            http_get=lambda url: calls.append(url) or {"ok": True, "result": [UPDATE]},
        )
        messages = adapter.poll_once()
        self.assertEqual(len(messages), 1)
        self.assertEqual(messages[0].text, "Hello Manbot")
        self.assertEqual(adapter.offset, 43)  # update_id + 1
        self.assertIn("getUpdates", calls[0])
        self.assertIn("offset=0", calls[0])
        # Second poll uses the new offset.
        adapter.poll_once()
        self.assertIn("offset=43", calls[1])

    def test_poll_empty_result(self):
        adapter = TelegramAdapter("TOKEN", http_get=lambda url: {"result": []})
        self.assertEqual(adapter.poll_once(), [])

    def test_send_posts_to_send_message(self):
        sent = {}

        def fake_post(url, payload):
            sent["url"] = url
            sent["payload"] = payload
            return {"ok": True}

        from manbot.core import Reply

        adapter = TelegramAdapter("TOKEN", http_post=fake_post)
        adapter.send(Reply(text="hello back", chat_id="222"))
        self.assertTrue(sent["url"].endswith("/sendMessage"))
        self.assertEqual(sent["payload"], {"chat_id": "222", "text": "hello back"})

    def test_missing_token_raises(self):
        with self.assertRaises(ValueError):
            TelegramAdapter("")

    def test_run_polls_and_replies(self):
        from manbot.core import Pipeline
        from manbot.llm.mock import CannedLLM

        sent = []
        adapter = TelegramAdapter(
            "TOKEN",
            http_get=lambda url: {"result": [UPDATE]},
            http_post=lambda url, payload: sent.append(payload) or {"ok": True},
        )
        pipeline = Pipeline(llm=CannedLLM("canned hi"))
        adapter.run(pipeline, poll_interval=0, max_polls=1)
        self.assertEqual(len(sent), 1)
        self.assertEqual(sent[0]["text"], "canned hi")


if __name__ == "__main__":
    unittest.main()
