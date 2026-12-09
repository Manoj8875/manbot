"""Tests for the LLM adapters (mock + OpenAI-compatible, mocked HTTP)."""

import unittest

from manbot.llm.mock import CannedLLM, EchoLLM
from manbot.llm.openai_compat import OpenAICompatibleLLM


class TestMockLLM(unittest.TestCase):
    def test_echo_returns_last_user_message(self):
        llm = EchoLLM()
        reply = llm.chat([
            {"role": "system", "content": "Be helpful."},
            {"role": "user", "content": "Hello there"},
        ])
        self.assertEqual(reply, "Echo: Hello there")

    def test_canned_returns_fixed_reply(self):
        llm = CannedLLM("fixed answer")
        self.assertEqual(llm.chat([{"role": "user", "content": "x"}]), "fixed answer")


class TestOpenAICompatibleLLM(unittest.TestCase):
    def _llm(self, fake_post):
        return OpenAICompatibleLLM(
            base_url="https://example.invalid/v1",
            api_key="test-key",
            model="test-model",
            http_post=fake_post,
        )

    def test_chat_returns_content(self):
        seen = {}

        def fake_post(url, payload, headers):
            seen["url"] = url
            seen["payload"] = payload
            seen["headers"] = headers
            return {"choices": [{"message": {"content": "mocked answer"}}]}

        llm = self._llm(fake_post)
        reply = llm.chat([{"role": "user", "content": "hi"}])
        self.assertEqual(reply, "mocked answer")
        self.assertTrue(seen["url"].endswith("/chat/completions"))
        self.assertEqual(seen["payload"]["model"], "test-model")
        self.assertEqual(seen["payload"]["messages"][0]["content"], "hi")
        self.assertEqual(seen["headers"]["Authorization"], "Bearer test-key")

    def test_no_api_key_means_no_auth_header(self):
        seen = {}

        def fake_post(url, payload, headers):
            seen["headers"] = headers
            return {"choices": [{"message": {"content": "ok"}}]}

        llm = OpenAICompatibleLLM(base_url="https://example.invalid/v1",
                                  api_key="", http_post=fake_post)
        llm.chat([{"role": "user", "content": "hi"}])
        self.assertNotIn("Authorization", seen["headers"])

    def test_http_failure_raises_runtime_error(self):
        def failing_post(url, payload, headers):
            raise ConnectionError("network down")

        with self.assertRaises(RuntimeError):
            self._llm(failing_post).chat([{"role": "user", "content": "hi"}])

    def test_unexpected_shape_raises_runtime_error(self):
        def bad_post(url, payload, headers):
            return {"no-choices-here": True}

        with self.assertRaises(RuntimeError):
            self._llm(bad_post).chat([{"role": "user", "content": "hi"}])


if __name__ == "__main__":
    unittest.main()
