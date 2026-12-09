"""Web admin panel — stdlib http.server dashboard for Manbot.

Routes:
  GET  /                  dashboard (status, adapters, config, recent messages)
  GET  /api/status        JSON status
  GET  /api/messages      JSON recent message log
  POST /webhook/discord   Discord inbound (beta) -> pipeline -> reply JSON

Secrets in the config view are masked. Binds to localhost by default.
No auth in v1 — do not expose the panel publicly (see README roadmap).
"""

from __future__ import annotations

import copy
import html
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import TYPE_CHECKING

from .. import __version__

if TYPE_CHECKING:
    from ..adapters.discord import DiscordAdapter
    from ..core import Pipeline

MAX_BODY_BYTES = 64 * 1024
_SECRET_HINTS = ("token", "key", "secret", "password")


def mask_config(cfg: dict) -> dict:
    """Deep-copy *cfg* with any secret-looking value replaced by bullets."""

    def walk(obj, key=""):
        if isinstance(obj, dict):
            return {k: walk(v, k) for k, v in obj.items()}
        if isinstance(obj, list):
            return [walk(v, key) for v in obj]
        lowered = key.lower()
        if any(hint in lowered for hint in _SECRET_HINTS) and obj not in ("", None):
            return "••••••"
        return obj

    return walk(copy.deepcopy(cfg))


class AdminPanel:
    """Small admin dashboard + JSON API + Discord webhook endpoint."""

    def __init__(
        self,
        pipeline: "Pipeline",
        adapters: list,
        config: dict,
        host: str = "127.0.0.1",
        port: int = 8080,
    ):
        self.pipeline = pipeline
        self.adapters = adapters
        self.config = config
        self.host = host
        self.port = port
        self._server: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None

    # -- public -----------------------------------------------------------

    def status_dict(self) -> dict:
        kb_size = len(self.pipeline.kb) if self.pipeline.kb is not None else 0
        return {
            "name": "manbot",
            "version": __version__,
            "llm": self.pipeline.llm.name,
            "adapters": [a.name for a in self.adapters],
            "plugins": [p.name for p in self.pipeline.plugins.plugins],
            "kb_chunks": kb_size,
            "messages_logged": len(self.pipeline.log),
        }

    def start(self) -> int:
        """Start the server in a background thread. Returns the bound port."""
        panel = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *args):  # keep test output clean
                pass

            def _send(self, status: int, body: bytes, ctype: str) -> None:
                self.send_response(status)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def _send_json(self, status: int, obj) -> None:
                self._send(status, json.dumps(obj).encode("utf-8"), "application/json")

            def do_GET(self):  # noqa: N802 - http.server naming
                if self.path == "/":
                    self._send(200, panel._dashboard_html().encode("utf-8"), "text/html; charset=utf-8")
                elif self.path == "/api/status":
                    self._send_json(200, panel.status_dict())
                elif self.path == "/api/messages":
                    self._send_json(200, panel.pipeline.log.recent(50))
                else:
                    self._send_json(404, {"error": "not found"})

            def do_POST(self):  # noqa: N802 - http.server naming
                if self.path != "/webhook/discord":
                    self._send_json(404, {"error": "not found"})
                    return
                length = int(self.headers.get("Content-Length") or 0)
                if length <= 0 or length > MAX_BODY_BYTES:
                    self._send_json(400, {"error": "bad request body"})
                    return
                try:
                    payload = json.loads(self.rfile.read(length).decode("utf-8"))
                except (ValueError, UnicodeDecodeError):
                    self._send_json(400, {"error": "invalid JSON"})
                    return
                discord = next(
                    (a for a in panel.adapters if a.name == "discord"), None
                )
                if discord is None:
                    self._send_json(503, {"error": "discord adapter not enabled"})
                    return
                message = discord.parse_payload(payload if isinstance(payload, dict) else {})
                if message is None:
                    self._send_json(400, {"error": "empty content"})
                    return
                reply = panel.pipeline.handle(message)
                if reply is not None:
                    try:
                        discord.send(reply)
                    except Exception as exc:  # noqa: BLE001 - report, don't crash
                        self._send_json(502, {"error": f"discord send failed: {exc}"})
                        return
                    self._send_json(200, {"ok": True, "reply": reply.text})
                else:
                    self._send_json(200, {"ok": True, "reply": None})

        self._server = ThreadingHTTPServer((self.host, self.port), Handler)
        self.port = self._server.server_address[1]
        self._thread = threading.Thread(
            target=self._server.serve_forever, daemon=True
        )
        self._thread.start()
        return self.port

    def stop(self) -> None:
        if self._server is not None:
            self._server.shutdown()
            self._server.server_close()
            self._server = None
        if self._thread is not None:
            self._thread.join(timeout=5)
            self._thread = None

    # -- dashboard --------------------------------------------------------

    def _dashboard_html(self) -> str:
        status = self.status_dict()
        masked = mask_config(self.config)
        rows = "".join(
            "<tr><td>{d}</td><td>{a}</td><td>{u}</td><td>{t}</td></tr>".format(
                d=html.escape(e["direction"]),
                a=html.escape(str(e["adapter"])),
                u=html.escape(str(e["user"])),
                t=html.escape(str(e["text"])[:200]),
            )
            for e in self.pipeline.log.recent(50)
        )
        return f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>Manbot admin</title>
<style>
body {{ font-family: system-ui, sans-serif; margin: 2rem; color: #222; }}
h1 {{ margin-bottom: 0; }} .sub {{ color: #666; }}
table {{ border-collapse: collapse; width: 100%; }}
td, th {{ border: 1px solid #ddd; padding: 6px 10px; text-align: left; }}
pre {{ background: #f6f6f6; padding: 1rem; overflow: auto; }}
</style></head><body>
<h1>Manbot</h1><p class="sub">v{html.escape(status["version"])} — admin panel</p>
<h2>Status</h2>
<ul>
<li>LLM: {html.escape(status["llm"])}</li>
<li>Adapters: {html.escape(", ".join(status["adapters"]) or "none")}</li>
<li>Plugins: {html.escape(", ".join(status["plugins"]) or "none")}</li>
<li>Knowledge base chunks: {status["kb_chunks"]}</li>
<li>Messages logged: {status["messages_logged"]}</li>
</ul>
<h2>Config (secrets masked)</h2>
<pre>{html.escape(json.dumps(masked, indent=2))}</pre>
<h2>Recent messages</h2>
<table><tr><th>Dir</th><th>Adapter</th><th>User</th><th>Text</th></tr>{rows}</table>
<p><a href="/api/status">/api/status</a> · <a href="/api/messages">/api/messages</a></p>
</body></html>"""
