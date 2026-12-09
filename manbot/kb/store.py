"""RAG-lite knowledge base: TF-IDF retrieval over local .md/.txt files.

Standard library only — no embeddings, no external service, works offline.
Files are split into paragraph chunks (max ~800 chars), indexed with
term-frequency / inverse-document-frequency, and searched with a
length-normalised cosine-style score.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

MAX_CHUNK_CHARS = 800

STOPWORDS = frozenset(
    """
    a an the and or but if then else when at by for with about into through
    after over between out against during without before under around among
    is am are was were be been being have has had do does did will would
    shall should can could may might must of to in on off up down as it its
    this that these those i you he she we they me him her us them my your his
    our their what which who whom how why where when there here not no yes
    """.split()
)

_TOKEN_RE = re.compile(r"[a-z0-9]+")


def _tokens(text: str) -> list[str]:
    """Lowercase alphanumeric tokens, minus stopwords."""
    return [t for t in _TOKEN_RE.findall(text.lower()) if t not in STOPWORDS]


@dataclass
class Chunk:
    """One retrievable piece of knowledge."""

    source: str
    text: str
    score: float = 0.0
    _counts: Counter = field(default_factory=Counter, repr=False)

    @property
    def length(self) -> int:
        return sum(self._counts.values())


class KnowledgeBase:
    """In-memory TF-IDF store over text chunks."""

    def __init__(self) -> None:
        self.chunks: list[Chunk] = []

    def __len__(self) -> int:
        return len(self.chunks)

    def add_text(self, source: str, text: str) -> int:
        """Split *text* into chunks and add them. Returns chunks added."""
        added = 0
        for paragraph in text.split("\n\n"):
            paragraph = paragraph.strip()
            if not paragraph:
                continue
            for piece in self._split_long(paragraph):
                piece = piece.strip()
                if not piece:
                    continue
                counts = Counter(_tokens(piece))
                if not counts:
                    continue
                self.chunks.append(Chunk(source=source, text=piece, _counts=counts))
                added += 1
        return added

    @staticmethod
    def _split_long(paragraph: str) -> list[str]:
        """Split a paragraph longer than MAX_CHUNK_CHARS on sentence ends."""
        if len(paragraph) <= MAX_CHUNK_CHARS:
            return [paragraph]
        pieces: list[str] = []
        current = ""
        for sentence in re.split(r"(?<=[.!?])\s+", paragraph):
            if len(current) + len(sentence) + 1 > MAX_CHUNK_CHARS and current:
                pieces.append(current)
                current = sentence
            else:
                current = f"{current} {sentence}".strip()
        if current:
            pieces.append(current)
        return pieces

    def load_dir(self, path: str | Path) -> int:
        """Ingest every .md/.txt file under *path* (recursive). Returns chunks."""
        root = Path(path)
        added = 0
        if not root.exists():
            return 0
        for file in sorted(root.rglob("*")):
            if file.is_file() and file.suffix.lower() in {".md", ".txt"}:
                try:
                    text = file.read_text(encoding="utf-8", errors="ignore")
                except OSError:
                    continue
                added += self.add_text(str(file), text)
        return added

    def search(self, query: str, top_k: int = 3) -> list[Chunk]:
        """Return the top_k chunks most relevant to *query* (score > 0)."""
        query_tokens = _tokens(query)
        if not query_tokens or not self.chunks:
            return []
        n = len(self.chunks)
        # Document frequency per query term.
        df: dict[str, int] = {}
        for term in set(query_tokens):
            df[term] = sum(1 for c in self.chunks if term in c._counts)
        scored: list[Chunk] = []
        for chunk in self.chunks:
            score = 0.0
            for term in set(query_tokens):
                tf = chunk._counts.get(term, 0)
                if tf == 0:
                    continue
                idf = math.log((n + 1) / (df[term] + 1)) + 1.0
                score += tf * idf
            if score > 0:
                # Length normalisation so long chunks don't always win.
                chunk.score = score / math.sqrt(max(chunk.length, 1))
                scored.append(chunk)
        scored.sort(key=lambda c: c.score, reverse=True)
        return scored[: max(top_k, 0)]
