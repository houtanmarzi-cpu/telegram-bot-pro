<!-- Author: Houtan Marzi (هوتن مرزی)
Copyright (c) 2026 Houtan Marzi. All Rights Reserved.
نویسنده: هوتن مرزی | تمامی حقوق محفوظ است. © ۲۰۲۶ هوتن مرزی -->

# Help — telegram-bot-pro

**English** · [فارسی](HELP.fa.md) · [README](README.md) ·
[Drive guide](docs/DRIVES.md)

Every command also has bilingual `--help`:
`telegram-bot-pro <command> --help`.

## 1. Install & setup (your choices, your right)

```bash
pip install .
telegram-bot-pro setup
```

The wizard explains **each choice and its consequences before you
pick**, marks every default, and can be **re-run anytime** to change
choices. It never asks for or stores your token.

### Choices explained

| Choice | Options | Default | Consequence |
|---|---|---|---|
| Language | فارسی / English | فارسی | Wizard + summaries language |
| Use case | Private inbox group / Public group / Channel | Private inbox | Sets the Privacy Mode recommendation |
| **Privacy Mode** | **OFF** / **ON** | OFF for private inbox, ON otherwise | See below — you may override |
| Chat id | numeric / @name / blank | blank | Blank = find later with `get-updates` |
| Cloud drive | none / local / Google Drive / Dropbox / OneDrive / Samsung Cloud / WebDAV | none | Inbox files also queued from drive |

### Privacy Mode — read before choosing

- **OFF (Disable in BotFather):** the bot sees **all** group messages
  (text, files, links). **Required** for a private inbox group where
  you drop things for review/chat. Only use in a group you fully trust.
- **ON (Enable in BotFather):** the bot sees **only** commands
  (`/like`), mentions (`@botname`) and replies to itself. Right for
  public groups; members' normal chat stays hidden from the bot.
- Admins always see everything: making the bot group admin also
  bypasses Privacy Mode.
- After changing `/setprivacy`, **remove and re-add the bot** to the
  group, or Telegram keeps the old setting.
- Verify: send a normal message in the group, run
  `telegram-bot-pro inbox poll`. Queued = OFF is active.

Exact BotFather steps: `/setprivacy` → choose bot → **Disable**
(OFF) or **Enable** (ON).

Non-interactive setup (scripts): `telegram-bot-pro setup --yes
--lang en --use-case private_inbox --privacy off --drive local
--folder ~/inbox`.

Config (choices only, **no token**) lives at
`~/.config/telegram-bot-pro/config.json`; the loader refuses
secret-looking keys. Token only via `TELEGRAM_BOT_TOKEN` env/secure
store.

## 2. Inbox queue (group + drive review)

```bash
telegram-bot-pro inbox poll    # queue new group messages + drive files
telegram-bot-pro inbox list    # pending items with keys
telegram-bot-pro inbox done telegram:-100123/42
```

Items are deduplicated; the Telegram offset is persisted, so polling
never re-queues old messages.

## 3. Cloud drives

```bash
telegram-bot-pro drive status  # connected? what is missing?
telegram-bot-pro drive list
```

Google Drive / Dropbox / OneDrive use OAuth access tokens from env
(`GOOGLE_DRIVE_ACCESS_TOKEN`, `DROPBOX_ACCESS_TOKEN`,
`ONEDRIVE_ACCESS_TOKEN`); local folder and WebDAV work without cloud
accounts. **Samsung Cloud has no public third-party API** — sync the
folder locally (or via OneDrive) and watch it with the local adapter.
Full steps: [docs/DRIVES.md](docs/DRIVES.md).

## 4. Sending (dry-run by default)

Mutating commands preview first and send **nothing** until
`--confirm`: `send-message`, `send-photo`, `send-document`,
`edit-message`, `delete-message` (irreversible), `pin`, `unpin`.
Exactly one explicit `--chat-id`; no broadcast.
Read-only: `get-me`, `get-chat`, `get-updates`.

## 5. MCP server

`telegram-bot-pro-mcp` — stdio JSON-RPC, 10 `telegram_*` tools,
mutating tools require `confirm=true`. See `mcp-config-template.json`.

## Troubleshooting

- *Bot doesn't see group messages:* Privacy Mode still ON, or bot not
  re-added after `/setprivacy`, or wrong chat_id in config.
- *401/403:* token wrong/revoked, or bot not admin of the channel.
- *429:* handled automatically with `retry_after` backoff.
- *Drive not configured:* `drive status` prints the exact missing
  env var and where to get it.

All Rights Reserved © 2026 Houtan Marzi. See [LICENSE](LICENSE).
