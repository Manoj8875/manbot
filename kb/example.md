# Manbot

Manbot is a small open-source platform that connects large language
models to instant-messaging apps. One bot, many chat apps.

## What it does

- Receives a message from Telegram, Discord or the console.
- Runs it through a plugin system (commands like `/ping`, `/help`, `/time`).
- Searches a local knowledge base and adds the best matching notes to the prompt.
- Asks the configured LLM for a reply and sends it back on the same app.

## Running it

Manbot runs on Python 3.12 and uses only the standard library — there is
nothing to install. API keys are never stored in files; they come from
environment variables.

Set `MANBOT_LLM_API_KEY` to use a real OpenAI-compatible provider, or
leave the `mock` provider on to try it offline.
