<!-- Author: Houtan Marzi (هوتن مرزی)
Copyright (c) 2026 Houtan Marzi. All Rights Reserved.
نویسنده: هوتن مرزی | تمامی حقوق محفوظ است. © ۲۰۲۶ هوتن مرزی -->

# Changelog / تاریخچه تغییرات

## 1.1.0 — 2026-12-14
- Interactive bilingual setup wizard (`setup`): language, use case,
  Privacy Mode OFF/ON explained with consequences before choosing,
  defaults marked, exact BotFather steps, re-runnable anytime,
  choices recorded in config with no token stored.
- Cloud drive adapters ready to connect: Google Drive, Dropbox,
  Microsoft OneDrive, local folder (working), WebDAV; Samsung Cloud
  limitation documented with synced-folder workaround.
- Inbox watcher: poll private group + drive folder into a
  deduplicated review queue (`inbox poll/list/done`).
- Bilingual HELP.md/HELP.fa.md + docs/DRIVES.md/DRIVES.fa.md;
  `--help` for every command in EN/FA. Tests: 37 passing.

## 1.0.0 — 2026-12-14
- Initial release: safe Bot API client, CLI and MCP server.
- sendMessage/sendPhoto/sendDocument/edit/delete/pin/unpin/getMe/getChat/getUpdates.
- Dry-run by default, retries with backoff, 429 retry_after handling,
  typed errors, token redaction, zero dependencies.
- Bilingual documentation (English / فارسی).
