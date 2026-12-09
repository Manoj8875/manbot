"""Base interface for IM adapters.

An adapter bridges one chat app and the Manbot pipeline:
- ``poll_once()`` pulls new messages (polling adapters; [] if push-only).
- ``send(reply)`` delivers a reply on that app.
- ``run(pipeline)`` is the optional blocking loop an adapter provides.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ..core import Message, Pipeline, Reply


class Adapter(ABC):
    """One chat app connected to Manbot."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Short adapter name (``telegram``, ``console``, ...)."""

    def poll_once(self) -> list["Message"]:
        """Pull new messages once; [] for push-only adapters."""
        return []

    @abstractmethod
    def send(self, reply: "Reply") -> None:
        """Deliver *reply* on this chat app."""

    def run(self, pipeline: "Pipeline", **kwargs) -> None:
        """Blocking serve loop (optional; default polls until stopped)."""
        import time

        interval = float(kwargs.get("poll_interval", 1.0))
        max_polls = kwargs.get("max_polls")
        polls = 0
        while max_polls is None or polls < max_polls:
            polls += 1
            for message in self.poll_once():
                reply = pipeline.handle(message)
                if reply is not None:
                    self.send(reply)
            if max_polls is None or polls < max_polls:
                time.sleep(interval)
