#!/usr/bin/env python3
"""Manbot entrypoint.

Usage:
    python3 run.py                          # console adapter, mock LLM, web panel
    python3 run.py --adapter telegram       # Telegram polling (needs token)
    python3 run.py --adapter all            # Telegram in background + console
    python3 run.py --config config.json     # use your own config file
    python3 run.py --no-web                 # skip the admin panel

Secrets come from the environment only:
    MANBOT_LLM_API_KEY, MANBOT_TELEGRAM_TOKEN, MANBOT_DISCORD_WEBHOOK_URL
"""

from __future__ import annotations

import argparse
import os
import sys
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from manbot.adapters import ConsoleAdapter, DiscordAdapter, TelegramAdapter
from manbot.config import load_config, secret_from_env
from manbot.core import build_pipeline
from manbot.web import AdminPanel


def build_adapters(cfg: dict) -> list:
    """Instantiate the adapters enabled in config (tokens from env)."""
    adapters = []
    adapters_cfg = cfg.get("adapters", {})
    if adapters_cfg.get("console", {}).get("enabled", True):
        adapters.append(ConsoleAdapter())
    if adapters_cfg.get("telegram", {}).get("enabled"):
        token = secret_from_env(
            str(adapters_cfg["telegram"].get("token_env", "MANBOT_TELEGRAM_TOKEN"))
        )
        if token:
            adapters.append(TelegramAdapter(token))
        else:
            print(
                "warning: telegram enabled but no token found "
                "(set MANBOT_TELEGRAM_TOKEN)",
                file=sys.stderr,
            )
    if adapters_cfg.get("discord", {}).get("enabled"):
        webhook = secret_from_env(
            str(
                adapters_cfg["discord"].get(
                    "webhook_env", "MANBOT_DISCORD_WEBHOOK_URL"
                )
            )
        )
        adapters.append(DiscordAdapter(webhook_url=webhook))
    return adapters


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Manbot — one bot, many chat apps.")
    parser.add_argument("--config", default="config.json",
                        help="config file (default: config.json; falls back to defaults)")
    parser.add_argument("--adapter", default="console",
                        choices=["console", "telegram", "discord", "all"],
                        help="which adapter to run in the foreground")
    parser.add_argument("--no-web", action="store_true", help="disable the admin panel")
    parser.add_argument("--web-port", type=int, default=None, help="override web panel port")
    args = parser.parse_args(argv)

    cfg = load_config(args.config)
    if args.web_port is not None:
        cfg["web"]["port"] = args.web_port

    pipeline = build_pipeline(cfg)
    adapters = build_adapters(cfg)
    by_name = {a.name: a for a in adapters}

    panel = None
    if cfg.get("web", {}).get("enabled") and not args.no_web:
        panel = AdminPanel(
            pipeline,
            adapters,
            cfg,
            host=str(cfg["web"].get("host", "127.0.0.1")),
            port=int(cfg["web"].get("port", 8080)),
        )
        port = panel.start()
        print(f"Manbot admin panel: http://127.0.0.1:{port}")

    print(f"Manbot v0.1.0 — LLM: {pipeline.llm.name} — adapters: "
          f"{', '.join(by_name) or 'none'}")

    try:
        if args.adapter == "all":
            threads = []
            for name, adapter in by_name.items():
                if name == "console":
                    continue
                t = threading.Thread(
                    target=adapter.run, args=(pipeline,), daemon=True
                )
                t.start()
                threads.append(t)
            console = by_name.get("console")
            if console is not None:
                console.run(pipeline)
            else:
                for t in threads:
                    t.join()
        elif args.adapter == "console":
            console = by_name.get("console")
            if console is None:
                print("console adapter is disabled in config", file=sys.stderr)
                return 1
            console.run(pipeline)
        else:
            adapter = by_name.get(args.adapter)
            if adapter is None:
                print(f"{args.adapter} adapter is not enabled/configured",
                      file=sys.stderr)
                return 1
            adapter.run(pipeline)
    except KeyboardInterrupt:
        print("\nManbot stopped.")
    finally:
        if panel is not None:
            panel.stop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
