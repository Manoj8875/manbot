"""Console adapter — talk to Manbot from your terminal.

Reads lines from stdin, answers on stdout. Type ``/quit`` to stop.
Streams are injectable so tests can drive it with StringIO.
"""

from __future__ import annotations

import sys
from typing import IO, TYPE_CHECKING

from ..core import Message
from .base import Adapter

if TYPE_CHECKING:
    from ..core import Pipeline, Reply

BANNER = (
    "Manbot console — type a message, /ping, /help or /time. "
    "Type /quit to stop.\n"
)


class ConsoleAdapter(Adapter):
    """Local terminal adapter (always available, needs no keys)."""

    name = "console"

    def send(self, reply: "Reply") -> None:
        print(f"Manbot: {reply.text}")

    def run(
        self,
        pipeline: "Pipeline",
        input_stream: IO[str] | None = None,
        output_stream: IO[str] | None = None,
        **kwargs,
    ) -> None:
        inp = input_stream or sys.stdin
        out = output_stream or sys.stdout
        out.write(BANNER)
        out.flush()
        while True:
            out.write("You: ")
            out.flush()
            line = inp.readline()
            if not line:  # EOF
                break
            text = line.strip()
            if text.lower() in {"/quit", "/exit", "quit", "exit"}:
                out.write("Manbot stopped. Bye!\n")
                break
            if not text:
                continue
            message = Message(
                adapter="console", chat_id="console", user="you", text=text
            )
            reply = pipeline.handle(message)
            if reply is not None:
                out.write(f"Manbot: {reply.text}\n")
                out.flush()
