"""Configuration loading for Manbot.

Config is a single JSON file (see ``config.example.json``). Values can be
overridden with environment variables. Secrets (API keys, bot tokens) are
NEVER read from the config file — only from environment variables.
"""

from __future__ import annotations

import copy
import json
import os
from pathlib import Path

DEFAULTS = {
    "llm": {
        "provider": "mock",  # "mock" or "openai" (OpenAI-compatible endpoint)
        "base_url": "https://api.openai.com/v1",
        "model": "gpt-4o-mini",
        "api_key_env": "MANBOT_LLM_API_KEY",
        "timeout": 30,
    },
    "system_prompt": (
        "You are Manbot, a helpful assistant answering on "
        "Telegram, Discord and console."
    ),
    "kb": {"dir": "kb", "top_k": 3},
    "plugins": ["ping", "help", "time"],
    "adapters": {
        "console": {"enabled": True},
        "telegram": {"enabled": False, "token_env": "MANBOT_TELEGRAM_TOKEN"},
        "discord": {"enabled": False, "webhook_env": "MANBOT_DISCORD_WEBHOOK_URL"},
    },
    "web": {"enabled": True, "host": "127.0.0.1", "port": 8080},
}

# Env var -> (section, key). Port is parsed as int.
ENV_OVERRIDES = {
    "MANBOT_LLM_PROVIDER": ("llm", "provider"),
    "MANBOT_LLM_BASE_URL": ("llm", "base_url"),
    "MANBOT_LLM_MODEL": ("llm", "model"),
    "MANBOT_KB_DIR": ("kb", "dir"),
    "MANBOT_WEB_PORT": ("web", "port"),
    "MANBOT_WEB_HOST": ("web", "host"),
}


def _deep_merge(base: dict, override: dict) -> dict:
    """Recursively merge *override* over *base* (dicts merge, others replace)."""
    out = copy.deepcopy(base)
    for key, value in override.items():
        if (
            key in out
            and isinstance(out[key], dict)
            and isinstance(value, dict)
        ):
            out[key] = _deep_merge(out[key], value)
        else:
            out[key] = copy.deepcopy(value)
    return out


def load_config(path: str | os.PathLike | None = None) -> dict:
    """Load config from *path* (JSON) over the defaults, then env overrides.

    If *path* is None or the file does not exist, defaults (+ env) are used.
    Raises ValueError if the file is not valid JSON.
    """
    cfg = copy.deepcopy(DEFAULTS)
    if path is not None:
        p = Path(path)
        if p.exists():
            try:
                with p.open(encoding="utf-8") as fh:
                    data = json.load(fh)
            except json.JSONDecodeError as exc:
                raise ValueError(f"Invalid JSON in config file {p}: {exc}") from exc
            if not isinstance(data, dict):
                raise ValueError(f"Config file {p} must contain a JSON object")
            cfg = _deep_merge(cfg, data)
    for env_name, (section, key) in ENV_OVERRIDES.items():
        raw = os.environ.get(env_name)
        if raw is None or raw == "":
            continue
        if key == "port":
            try:
                cfg[section][key] = int(raw)
            except ValueError as exc:
                raise ValueError(
                    f"Environment variable {env_name} must be an integer"
                ) from exc
        else:
            cfg[section][key] = raw
    return cfg


def secret_from_env(env_name: str) -> str:
    """Return a secret from the environment, or "" if unset (never raise)."""
    return os.environ.get(env_name, "")
