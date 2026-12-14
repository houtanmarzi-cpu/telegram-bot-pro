<!-- Author: Houtan Marzi (هوتن مرزی)
Copyright (c) 2026 Houtan Marzi. All Rights Reserved.
نویسنده: هوتن مرزی | تمامی حقوق محفوظ است. © ۲۰۲۶ هوتن مرزی -->

<p align="center"><img src="assets/banner.svg" alt="telegram-bot-pro" width="100%"></p>

<p align="center">
<img alt="Python" src="https://img.shields.io/badge/python-3.10%2B-blue">
<img alt="Dependencies" src="https://img.shields.io/badge/dependencies-zero-brightgreen">
<img alt="Tests" src="https://img.shields.io/badge/tests-37%20passing-brightgreen">
<img alt="License" src="https://img.shields.io/badge/license-All%20Rights%20Reserved-red">
<img alt="Docs" src="https://img.shields.io/badge/docs-EN%20%2F%20فارسی-orange">
</p>

# telegram-bot-pro

**English** · [فارسی](README.fa.md)

A safe, zero-dependency client for the official Telegram Bot API —
as a Python library, a CLI, and an MCP server for AI agents.
Built so an agent can publish to your channel **without ever sending
anything by accident**: every mutating call is a dry run until you
explicitly confirm it.

## Why this one?

| Capability | telegram-bot-pro | typical MCP wrappers |
|---|---|---|
| Dependencies | **Zero** (stdlib only) | Often several packages |
| sendDocument (reports, .md) | ✅ | Sometimes missing |
| Dry-run before every mutation | ✅ default | ❌ sends immediately |
| 429 `retry_after` + backoff | ✅ | Rare |
| Typed errors | ✅ | Generic exceptions |
| Token redaction in errors | ✅ | Rare |
| Broadcast guard (one chat only) | ✅ | ❌ |
| CLI **and** MCP server | ✅ both | Usually one |
| Bilingual docs EN/FA | ✅ | ❌ |
| Setup wizard + Privacy Mode choice | ✅ explained, re-runnable | ❌ |
| Group/drive inbox queue | ✅ | ❌ |
| Cloud drives (Google/Dropbox/OneDrive/local/WebDAV) | ✅ | ❌ |
| Tests (mocked HTTP) | ✅ 37 | Varies |

## Architecture

```mermaid
flowchart LR
    A[You / AI agent] --> B[CLI]
    A --> C[MCP server]
    A --> D[Python library]
    B --> E[TelegramClient]
    C --> E
    D --> E
    E -->|dry-run gate| F{confirm?}
    F -->|no| G[Preview JSON, nothing sent]
    F -->|yes| H[Official Bot API]
    H --> I[Your channel / group]
```

## Quickstart

1. Create a bot with [@BotFather](https://t.me/BotFather) (`/newbot`).
2. Run the bilingual setup wizard — it explains every choice
   (including **Privacy Mode OFF vs ON**) before you pick, marks
   defaults, and can be re-run anytime to change them:

```bash
pip install .
telegram-bot-pro setup
```

3. Add the bot to your group/channel (admin, or Privacy Mode OFF for
   a private inbox group — the wizard gives exact BotFather steps).
4. Put the token in a secret store / environment — never in code or chat:

```bash
export TELEGRAM_BOT_TOKEN="<from secure store>"
telegram-bot-pro get-me
```

4. Preview, then send:

```bash
# Dry run — nothing is sent:
telegram-bot-pro send-document --chat-id @mychannel --document report.md
# Execute:
telegram-bot-pro send-document --chat-id @mychannel --document report.md --confirm
```

## Commands

| Command | Read-only | Description |
|---|---|---|
| `setup` | — | Bilingual wizard: choices explained, defaults marked, re-runnable |
| `inbox poll/list/done` | ✅ | Queue group + drive items for review |
| `drive status/list` | ✅ | Cloud drive adapters (see docs/DRIVES.md) |
| `get-me` | ✅ | Bot identity |
| `get-chat --chat-id` | ✅ | Chat info |
| `get-updates` | ✅ | Poll updates (find chat ids) |
| `send-message` | dry-run | Text, parse modes, reply-to |
| `send-photo` | dry-run | File path, URL, or file_id |
| `send-document` | dry-run | Any file up to 50 MB (e.g. daily .md reports) |
| `edit-message` / `delete-message` | dry-run | Manage sent messages |
| `pin` / `unpin` | dry-run | Pin management |

## MCP server

```bash
telegram-bot-pro-mcp   # stdio JSON-RPC, 10 tools telegram_*
```

See `mcp-config-template.json`. Mutating tools require `confirm=true`.

## Help

Full bilingual guide: [HELP.md](HELP.md) · [HELP.fa.md](HELP.fa.md) ·
[docs/DRIVES.md](docs/DRIVES.md). Every command has `--help` in EN/FA.
Samsung Cloud has no public third-party API; the guide documents the
synced-folder workaround.

## Security

- Token only from `TELEGRAM_BOT_TOKEN`; redacted from every error/log.
- Dry-run by default; explicit `--confirm` / `confirm=true` to execute.
- Exactly one explicit `chat_id` — no lists, no broadcast.
- Retries only on network/5xx/429, honouring `retry_after`; other 4xx fail fast.
- Input validation before any network call (text/caption limits, file size).

## Tests

```bash
python -m unittest discover -s tests -v   # 37 tests, mocked HTTP, no network
```

## Roadmap

- Webhook mode, media groups, inline keyboards.
- More documentation languages on demand — if there is significant
  interest from Chinese or other international users, docs and UI
  strings will be localized for those languages too.
- PyPI release after licensing decision.

## License

All Rights Reserved © 2026 Houtan Marzi. See [LICENSE](LICENSE).
Public visibility grants no license; written permission is required
for any use.
