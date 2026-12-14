<!-- Author: Houtan Marzi (هوتن مرزی)
Copyright (c) 2026 Houtan Marzi. All Rights Reserved.
نویسنده: هوتن مرزی | تمامی حقوق محفوظ است. © ۲۰۲۶ هوتن مرزی -->

# Cloud drive inbox — setup guide

**English** · [فارسی](DRIVES.fa.md) · [Help](../HELP.md)

Choose the provider in `telegram-bot-pro setup` (re-runnable anytime).
Secrets go **only** in environment variables / secure store — never in
config, code, or chat. Check state with `telegram-bot-pro drive status`.

| Provider | Works today | Credential (env) | Notes |
|---|---|---|---|
| Local folder | ✅ | — | Any synced folder (Drive/Dropbox/OneDrive/Samsung desktop sync, NAS) |
| Google Drive | ✅ with token | `GOOGLE_DRIVE_ACCESS_TOKEN` | OAuth, `drive.readonly` |
| Dropbox | ✅ with token | `DROPBOX_ACCESS_TOKEN` | App access token |
| Microsoft OneDrive | ✅ with token | `ONEDRIVE_ACCESS_TOKEN` | Microsoft Graph, `Files.Read` |
| WebDAV | ✅ with env | `WEBDAV_URL`, `WEBDAV_USERNAME`, `WEBDAV_PASSWORD` | Nextcloud, NAS, many hosts |
| Samsung Cloud | ❌ no public API | — | See workaround below |

## Google Drive
1. Google Cloud Console → create project → enable Drive API.
2. OAuth consent + client; grant scope
   `https://www.googleapis.com/auth/drive.readonly`.
3. Obtain an access token (refresh it in your secret manager) and set
   `GOOGLE_DRIVE_ACCESS_TOKEN`. Folder = Drive folder **id** (blank = all).

## Dropbox
1. dropbox.com/developers → create app (scoped access, `files.metadata.read`).
2. Generate access token → `DROPBOX_ACCESS_TOKEN`.
   Folder = path like `/Inbox` (blank = root).

## Microsoft OneDrive
1. Microsoft Entra → app registration → delegated `Files.Read`.
2. OAuth flow → access token → `ONEDRIVE_ACCESS_TOKEN`.
   Folder = path like `Inbox` (blank = root).

## WebDAV
Set `WEBDAV_URL` to the folder URL plus username/password env vars.
Works with Nextcloud (`/remote.php/dav/files/<user>/`), Synology, etc.

## Samsung Cloud — limitation & workaround
Samsung Cloud offers **no public API for third-party bots/apps** to
list or read user files, so it cannot be connected directly — any tool
claiming otherwise is using unofficial, fragile routes. Workarounds:
1. **Sync locally:** Samsung Cloud / OneDrive sync on a computer, then
   watch that synced folder with the `local` adapter (the setup wizard
   does this mapping for you when you pick Samsung Cloud).
2. **Move the inbox** to Google Drive or OneDrive (both supported).
3. **WebDAV bridge** if your storage exposes one.

## How the inbox uses drives
`telegram-bot-pro inbox poll` lists the watched folder and queues new
files (deduplicated) alongside new Telegram group messages;
`inbox list` / `inbox done <key>` manage review.
