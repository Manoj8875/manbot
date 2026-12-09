# Manbot

**One bot, many chat apps.** Manbot is a small open-source platform that
connects large language models (LLMs) to instant-messaging apps — Telegram,
Discord and a local console — with a knowledge base, a plugin system and a
web admin panel. Python 3.12, **standard library only**: nothing to install.

> Inspired by the idea behind LangBot (an agentic IM-bot platform). All code
> here is written from scratch for this project — nothing is copied from
> LangBot or any other repo.

## Status: v1 (0.1.0)

| Piece | Status |
|---|---|
| Message pipeline (adapter → plugins → KB → LLM → reply) | ✅ working, tested |
| Telegram adapter (Bot API polling) | ✅ working, tested (mocked HTTP) |
| Console adapter | ✅ working, tested |
| Discord adapter | ⚠️ **beta** — sending via webhook works; inbound only through the web panel's `/webhook/discord` endpoint (no gateway / slash commands yet) |
| LLM: Mock/Echo (offline) | ✅ working |
| LLM: OpenAI-compatible (OpenAI, DeepSeek, Grok, Ollama, Gemini-compat) | ✅ working, tested (mocked HTTP) |
| Knowledge base (TF-IDF over local `.md`/`.txt`) | ✅ working, tested |
| Plugins (`/ping`, `/help`, `/time`) | ✅ working, tested |
| Web admin panel | ✅ working, tested |

## Quickstart

```bash
git clone https://github.com/Manoj8875/manbot.git
cd manbot
cp config.example.json config.json

# Try it offline (mock LLM, no keys needed):
python3 run.py

# Use a real model (OpenAI-compatible endpoint):
export MANBOT_LLM_API_KEY="sk-..."
export MANBOT_LLM_PROVIDER="openai"
export MANBOT_LLM_BASE_URL="https://api.openai.com/v1"   # or DeepSeek / Grok / Ollama
export MANBOT_LLM_MODEL="gpt-4o-mini"
python3 run.py

# Telegram (get a token from @BotFather, enable it in config.json):
export MANBOT_TELEGRAM_TOKEN="123456:ABC..."
python3 run.py --adapter telegram
```

Then open the admin panel at http://127.0.0.1:8080 (status, config, recent messages).

## How it works

```
Telegram / Discord / Console
        │  Message(adapter, chat_id, user, text)
        ▼
   Pipeline
     1. Plugins first — /ping, /help, /time answer directly
     2. Knowledge base — TF-IDF search over kb/*.md, top chunks added to the prompt
     3. LLM — OpenAI-compatible chat completions (or the offline mock)
        ▼
   Reply sent back on the same adapter
```

Layout:

```
manbot/
  config.py      config file + env overrides (secrets only from env)
  core.py        Message / Reply / Pipeline / MessageLog / factories
  plugins.py     plugin interface + Ping / Help / Time plugins
  kb/store.py    TF-IDF knowledge base over local .md/.txt files
  llm/           base.py, mock.py (Echo/Canned), openai_compat.py
  adapters/      base.py, console.py, telegram.py, discord.py (beta)
  web/panel.py   stdlib http.server admin panel + Discord webhook endpoint
run.py           entrypoint: --adapter console|telegram|discord|all
kb/              example knowledge files (add your own .md/.txt)
tests/           unittest suite (no network — everything mocked)
```

## Configuration

Copy `config.example.json` to `config.json` and edit it. Environment
variables override the file:

| Env var | Overrides |
|---|---|
| `MANBOT_LLM_PROVIDER` | `llm.provider` (`mock` or `openai`) |
| `MANBOT_LLM_BASE_URL` | `llm.base_url` |
| `MANBOT_LLM_MODEL` | `llm.model` |
| `MANBOT_LLM_API_KEY` | LLM API key (never put keys in the config file) |
| `MANBOT_TELEGRAM_TOKEN` | Telegram bot token |
| `MANBOT_DISCORD_WEBHOOK_URL` | Discord webhook URL (sending) |
| `MANBOT_KB_DIR` | `kb.dir` |
| `MANBOT_WEB_PORT` / `MANBOT_WEB_HOST` | `web.port` / `web.host` |

## Knowledge base

Drop `.md` / `.txt` files into the `kb/` folder and restart. Manbot
splits them into chunks, builds a TF-IDF index and injects the top matches
into the LLM prompt. No external service, no embeddings, works offline.

## Plugins

A plugin is a class with `handles(message)` and `handle(message) -> str | None`.
Add one in `manbot/plugins.py`, register its name in `make_plugins()`
and list it in `config.json` under `plugins`. Example plugins shipped:

- `/ping` → `pong` (is the bot alive?)
- `/help` → lists all commands
- `/time` → current UTC time

## Web admin panel

`http.server`-based, at `http://127.0.0.1:8080` by default:

- `/` — dashboard: adapters, LLM, KB size, recent messages
- `/api/status` — JSON status
- `/api/messages` — JSON recent message log
- `POST /webhook/discord` — Discord inbound (beta): `{"content": "...", "author": "...", "channel_id": "..."}`

Secrets in the config view are masked. The panel binds to localhost only by
default — do not expose it publicly without adding auth (see Roadmap).

## Tests

```bash
python3 -m unittest discover -s tests -v
```

No network access: every HTTP call is mocked. (Test count is in
`BUILD_REPORT.md`.)

## Roadmap (v2 ideas)

- Discord gateway (real-time receive + slash commands) instead of webhook-only
- Slack / WhatsApp adapters
- Per-chat conversation memory (today each message is stateless)
- Auth on the admin panel + remote (non-localhost) deployment guide
- Vector embeddings as an optional KB backend (still stdlib-only by default)
- Plugin hot-reload from a `plugins/` folder

## License

MIT — see `LICENSE`.
