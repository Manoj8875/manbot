"""Tests for config loading (defaults, file merge, env overrides)."""

import json
import os
import tempfile
import unittest
from unittest import mock

from manbot.config import DEFAULTS, load_config


class TestLoadConfig(unittest.TestCase):
    def test_defaults_when_no_file(self):
        cfg = load_config(None)
        self.assertEqual(cfg["llm"]["provider"], "mock")
        self.assertEqual(cfg["web"]["port"], 8080)
        self.assertIn("ping", cfg["plugins"])

    def test_missing_file_falls_back_to_defaults(self):
        cfg = load_config("/nonexistent/path/config.json")
        self.assertEqual(cfg, load_config(None))

    def test_file_merges_over_defaults(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "config.json")
            with open(path, "w", encoding="utf-8") as fh:
                json.dump({"llm": {"model": "deepseek-chat"}, "web": {"port": 9999}}, fh)
            cfg = load_config(path)
        self.assertEqual(cfg["llm"]["model"], "deepseek-chat")
        self.assertEqual(cfg["web"]["port"], 9999)
        # Untouched defaults survive the merge.
        self.assertEqual(cfg["llm"]["provider"], DEFAULTS["llm"]["provider"])
        self.assertEqual(cfg["kb"]["top_k"], 3)

    def test_invalid_json_raises(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "config.json")
            with open(path, "w", encoding="utf-8") as fh:
                fh.write("{not json")
            with self.assertRaises(ValueError):
                load_config(path)

    def test_env_override(self):
        with mock.patch.dict(os.environ, {"MANBOT_LLM_PROVIDER": "openai",
                                          "MANBOT_LLM_MODEL": "gpt-x",
                                          "MANBOT_WEB_PORT": "1234"}):
            cfg = load_config(None)
        self.assertEqual(cfg["llm"]["provider"], "openai")
        self.assertEqual(cfg["llm"]["model"], "gpt-x")
        self.assertEqual(cfg["web"]["port"], 1234)

    def test_env_port_must_be_int(self):
        with mock.patch.dict(os.environ, {"MANBOT_WEB_PORT": "not-a-port"}):
            with self.assertRaises(ValueError):
                load_config(None)


if __name__ == "__main__":
    unittest.main()
