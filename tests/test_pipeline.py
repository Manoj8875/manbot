"""Tests for the core pipeline: plugins -> KB -> LLM -> reply."""

import unittest

from manbot.core import Message, Pipeline, build_pipeline, make_llm
from manbot.kb.store import KnowledgeBase
from manbot.llm.base import LLMAdapter
from manbot.llm.mock import CannedLLM
from manbot.plugins import PingPlugin, PluginRegistry


def _msg(text: str) -> Message:
    return Message(adapter="console", chat_id="c1", user="tester", text=text)


class RecordingLLM(LLMAdapter):
    name = "recording"

    def __init__(self):
        self.calls = 0
        self.last_messages = []

    def chat(self, messages):
        self.calls += 1
        self.last_messages = list(messages)
        return "recorded reply"


class TestPipeline(unittest.TestCase):
    def test_plugin_short_circuits_llm(self):
        llm = RecordingLLM()
        pipeline = Pipeline(llm=llm, plugins=PluginRegistry([PingPlugin()]))
        reply = pipeline.handle(_msg("/ping"))
        self.assertEqual(reply.text, "pong")
        self.assertEqual(llm.calls, 0)  # LLM never called

    def test_normal_message_goes_to_llm(self):
        llm = RecordingLLM()
        pipeline = Pipeline(llm=llm)
        reply = pipeline.handle(_msg("hello"))
        self.assertEqual(reply.text, "recorded reply")
        self.assertEqual(reply.chat_id, "c1")
        self.assertEqual(llm.calls, 1)

    def test_kb_context_is_injected(self):
        kb = KnowledgeBase()
        kb.add_text("facts.md", "Manbot was created by Manoj in December 2026.")
        llm = RecordingLLM()
        pipeline = Pipeline(llm=llm, kb=kb)
        pipeline.handle(_msg("Who created Manbot?"))
        system_texts = [m["content"] for m in llm.last_messages
                        if m["role"] == "system"]
        joined = "\n".join(system_texts)
        self.assertIn("December 2026", joined)
        self.assertIn("Who created Manbot?", llm.last_messages[-1]["content"])

    def test_no_kb_context_without_match(self):
        kb = KnowledgeBase()
        kb.add_text("facts.md", "Manbot was created by Manoj.")
        llm = RecordingLLM()
        pipeline = Pipeline(llm=llm, kb=kb)
        pipeline.handle(_msg("quantum tunneling explained"))
        self.assertEqual(len(llm.last_messages), 2)  # system prompt + user only

    def test_empty_text_returns_none(self):
        pipeline = Pipeline(llm=CannedLLM())
        self.assertIsNone(pipeline.handle(_msg("   ")))

    def test_messages_are_logged(self):
        pipeline = Pipeline(llm=CannedLLM("hi"))
        pipeline.handle(_msg("hello"))
        self.assertEqual(len(pipeline.log), 2)  # in + out
        recent = pipeline.log.recent()
        self.assertEqual(recent[0]["direction"], "in")
        self.assertEqual(recent[1]["direction"], "out")
        self.assertEqual(recent[1]["text"], "hi")


class TestFactories(unittest.TestCase):
    def test_make_llm_mock(self):
        self.assertEqual(make_llm({"provider": "mock"}).name, "mock-echo")

    def test_make_llm_unknown_provider_raises(self):
        with self.assertRaises(ValueError):
            make_llm({"provider": "mystery"})

    def test_build_pipeline_from_config(self):
        cfg = {
            "llm": {"provider": "mock"},
            "system_prompt": "Be brief.",
            "kb": {"dir": "", "top_k": 2},
            "plugins": ["ping"],
        }
        pipeline = build_pipeline(cfg)
        self.assertEqual(pipeline.handle(_msg("/ping")).text, "pong")
        self.assertEqual(pipeline.system_prompt, "Be brief.")


if __name__ == "__main__":
    unittest.main()
