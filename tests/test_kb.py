"""Tests for the TF-IDF knowledge base."""

import os
import tempfile
import unittest

from manbot.kb.store import KnowledgeBase


class TestKnowledgeBase(unittest.TestCase):
    def test_search_finds_relevant_chunk(self):
        kb = KnowledgeBase()
        kb.add_text("a.md", "Manbot connects language models to Telegram and Discord.")
        kb.add_text("b.md", "The capital of France is Paris and the river is the Seine.")
        results = kb.search("How does Manbot connect to Telegram?")
        self.assertEqual(len(results), 1)
        self.assertIn("Manbot", results[0].text)
        self.assertEqual(results[0].source, "a.md")

    def test_search_unrelated_returns_empty(self):
        kb = KnowledgeBase()
        kb.add_text("a.md", "Manbot connects language models to Telegram.")
        self.assertEqual(kb.search("quantum entanglement photon spin"), [])

    def test_empty_kb_search_returns_empty(self):
        self.assertEqual(KnowledgeBase().search("anything"), [])

    def test_empty_query_returns_empty(self):
        kb = KnowledgeBase()
        kb.add_text("a.md", "Some content here.")
        self.assertEqual(kb.search("   "), [])

    def test_top_k_respected(self):
        kb = KnowledgeBase()
        for i in range(5):
            kb.add_text(f"doc{i}.md", f"Manbot telegram bridge note number {i}.")
        results = kb.search("Manbot telegram", top_k=2)
        self.assertEqual(len(results), 2)

    def test_load_dir_ingests_md_and_txt(self):
        with tempfile.TemporaryDirectory() as tmp:
            with open(os.path.join(tmp, "one.md"), "w", encoding="utf-8") as fh:
                fh.write("Manbot knowledge base stores markdown notes.")
            with open(os.path.join(tmp, "two.txt"), "w", encoding="utf-8") as fh:
                fh.write("Plain text files are indexed too.")
            with open(os.path.join(tmp, "skip.json"), "w", encoding="utf-8") as fh:
                fh.write('{"ignored": true}')
            kb = KnowledgeBase()
            added = kb.load_dir(tmp)
        self.assertEqual(added, 2)
        self.assertEqual(len(kb), 2)
        self.assertEqual(len(kb.search("markdown notes")), 1)
        self.assertEqual(len(kb.search("plain text files")), 1)

    def test_load_missing_dir_returns_zero(self):
        self.assertEqual(KnowledgeBase().load_dir("/nonexistent/kb-dir"), 0)

    def test_long_paragraph_is_split(self):
        kb = KnowledgeBase()
        long_text = " ".join(f"Sentence number {i} about Manbot." for i in range(100))
        added = kb.add_text("long.md", long_text)
        self.assertGreater(added, 1)
        for chunk in kb.chunks:
            self.assertLessEqual(len(chunk.text), 850)


if __name__ == "__main__":
    unittest.main()
