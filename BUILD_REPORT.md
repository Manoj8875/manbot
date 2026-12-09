# Manbot — Build Report (v0.1.0)

**Repo name:** `manbot` (Manoj's pick; he knows other "ManBot" projects exist and
chose it anyway). **Folder:** `~/workspace/github-tools/manbot/`
**Date:** 2026-12-09. **Status:** built, fully tested, publish-ready. Not published yet.

## Name note

The working name was "AgentBridge", but `agent-bridge` collides with 4–5
popular repos (nia-teams/agent-bridge, Dagbegnon229/agent-bridge,
merlinh0/agent-bridge, EthanSK/agent-bridge). "chatbridge", "botbridge",
"chatmesh", "chatport" and "chatdock" are all taken too. "chatweave" was free,
but Manoj then picked **Manbot** himself — so Manbot it is.

## What was built (all original code, stdlib-only, no copied code)

Inspired by the *idea* behind langbot-app/LangBot (LLMs + IM bots + KB +
plugins + web panel). Nothing was fetched or copied from LangBot or any repo.

| Area | What works |
|---|---|
| Pipeline (`manbot/core.py`) | Message → plugins → KB context → LLM → Reply; thread-safe message log; factories for LLM/plugins/KB |
| Telegram adapter | Bot API polling (`getUpdates`/`sendMessage`, urllib). Offset tracking, username fallback. Tested with mocked HTTP |
| Console adapter | stdin/stdout chat, `/quit` to stop; injectable streams |
| Discord adapter | **Beta** — send via webhook URL; inbound via web panel `POST /webhook/discord`. No gateway/slash commands yet |
| LLM: Mock | `EchoLLM` (echoes user text) + `CannedLLM` (fixed reply) — offline, zero keys |
| LLM: OpenAI-compatible | `POST {base_url}/chat/completions`; works with OpenAI, DeepSeek, Grok, Ollama, Gemini-compat. Key only from env |
| Knowledge base | TF-IDF over local `.md`/`.txt`, paragraph chunks (≤800 chars), length-normalised scoring. Zero external services |
| Plugins | Interface + registry (first match wins, broken plugin can't kill the pipeline). Shipped: `/ping`, `/help`, `/time` |
| Web admin panel | stdlib `http.server`: dashboard `/`, `/api/status`, `/api/messages`, `POST /webhook/discord`. Secrets masked in config view |
| Config | `config.example.json` + env overrides (`MANBOT_*`). Secrets NEVER in files |
| Entrypoint | `run.py --adapter console\|telegram\|discord\|all --config ... --no-web --web-port ...` |

## Tests

```
python3 -m unittest discover -s tests
Ran 56 tests in ~3s — OK (56/56 pass)
```

Breakdown: config 6, KB 8, plugins 8, LLM 7, pipeline 9, Telegram 8,
Discord 4, web panel 6. No network in tests — every HTTP call is mocked
(except the panel tests, which hit real HTTP on localhost only).

Live smoke tests done (not just unit tests):
- `printf '/ping\nwhat is manbot\n/quit\n' | python3 run.py --no-web` →
  `pong`, echo reply, clean exit, exit 0.
- Web panel started on an ephemeral port: `/api/status` returned correct JSON
  (6 KB chunks loaded from `kb/example.md`), dashboard HTML rendered,
  secrets masked, clean shutdown.

## Honest v1 limits

- Discord is **beta** (webhook send + webhook inbound only). Real-time gateway
  and slash commands are v2 work.
- Each message is stateless — no per-chat conversation memory yet.
- Admin panel has **no auth**; it binds to localhost only. Do not expose publicly.
- Telegram uses polling, not webhooks (simpler, works anywhere).
- KB is TF-IDF keyword retrieval, not vector embeddings (by design: zero deps).
- No Slack/WhatsApp adapters yet (roadmap in README).

## Files (26, publish as-is)

`.gitignore`, `LICENSE` (MIT, © 2026 Manoj Verma), `README.md`,
`BUILD_REPORT.md`, `requirements.txt` (stdlib-only note),
`config.example.json`, `run.py`, `kb/example.md`,
`manbot/__init__.py`, `manbot/config.py`, `manbot/core.py`,
`manbot/plugins.py`,
`manbot/kb/__init__.py`, `manbot/kb/store.py`,
`manbot/llm/__init__.py`, `manbot/llm/base.py`, `manbot/llm/mock.py`,
`manbot/llm/openai_compat.py`,
`manbot/adapters/__init__.py`, `manbot/adapters/base.py`,
`manbot/adapters/console.py`, `manbot/adapters/telegram.py`,
`manbot/adapters/discord.py`,
`manbot/web/__init__.py`, `manbot/web/panel.py`,
`tests/test_config.py`, `tests/test_kb.py`, `tests/test_llm.py`,
`tests/test_pipeline.py`, `tests/test_plugins.py`, `tests/test_telegram.py`,
`tests/test_discord.py`, `tests/test_web.py`.

Suggested repo description: "One bot, many chat apps — connect LLMs to Telegram, Discord and console, with a knowledge base, plugins and a web panel"

## v2 ideas (in README)

Discord gateway + slash commands, Slack/WhatsApp adapters, per-chat memory,
panel auth + deployment guide, optional embedding KB backend, plugin hot-reload.
