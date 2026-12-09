"""Tests for the plugin system and the shipped example plugins."""

import unittest

from manbot.core import Message
from manbot.plugins import HelpPlugin, PingPlugin, PluginRegistry, TimePlugin


def _msg(text: str) -> Message:
    return Message(adapter="console", chat_id="c1", user="tester", text=text)


class TestPlugins(unittest.TestCase):
    def test_ping_returns_pong(self):
        self.assertEqual(PingPlugin().handle(_msg("/ping")), "pong")

    def test_ping_case_insensitive_with_args(self):
        plugin = PingPlugin()
        self.assertTrue(plugin.handles(_msg("/PING please")))
        self.assertEqual(plugin.handle(_msg("/PING please")), "pong")

    def test_ping_does_not_handle_other_text(self):
        self.assertFalse(PingPlugin().handles(_msg("hello")))
        self.assertFalse(PingPlugin().handles(_msg("/pong")))

    def test_help_lists_commands(self):
        registry = PluginRegistry([PingPlugin(), TimePlugin()])
        help_plugin = HelpPlugin()
        help_plugin.registry = registry
        registry.register(help_plugin)
        text = help_plugin.handle(_msg("/help"))
        self.assertIn("/ping", text)
        self.assertIn("/time", text)
        self.assertIn("/help", text)

    def test_help_without_registry_still_works(self):
        text = HelpPlugin().handle(_msg("/help"))
        self.assertIn("/ping", text)

    def test_time_returns_utc_string(self):
        text = TimePlugin().handle(_msg("/time"))
        self.assertIn("UTC", text)
        self.assertRegex(text, r"20\d\d-\d\d-\d\d")

    def test_registry_first_match_wins(self):
        registry = PluginRegistry([PingPlugin()])
        self.assertEqual(registry.handle(_msg("/ping")), "pong")
        self.assertIsNone(registry.handle(_msg("just chatting")))

    def test_broken_plugin_does_not_kill_registry(self):
        class Broken:
            name = "broken"
            description = ""

            def handles(self, message):
                raise RuntimeError("boom")

            def handle(self, message):
                raise RuntimeError("boom")

        registry = PluginRegistry([Broken(), PingPlugin()])
        self.assertEqual(registry.handle(_msg("/ping")), "pong")


if __name__ == "__main__":
    unittest.main()
