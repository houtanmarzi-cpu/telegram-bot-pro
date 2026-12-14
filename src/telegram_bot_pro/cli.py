# Author: Houtan Marzi (هوتن مرزی)
# Copyright (c) 2026 Houtan Marzi. All Rights Reserved.
# نویسنده: هوتن مرزی | تمامی حقوق محفوظ است. © ۲۰۲۶ هوتن مرزی
"""CLI: telegram-bot-pro. Mutating commands are dry-run without --confirm.

Every command has bilingual (EN/FA) --help explaining what it does, its
consequences, and its defaults. Full guide: HELP.md / HELP.fa.md.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .client import TelegramClient
from .config import DRIVE_PROVIDERS, USE_CASES, load_config
from .drives import make_adapter
from .errors import TelegramError
from .inbox import InboxQueue, poll_inbox
from .setup_wizard import run_setup

EPILOG = (
    "Examples / مثال‌ها:\n"
    "  telegram-bot-pro setup                  # wizard / ویزارد نصب\n"
    "  telegram-bot-pro inbox poll             # queue new items / صف بررسی\n"
    "  telegram-bot-pro send-document --chat-id @chan --document r.md\n"
    "  telegram-bot-pro send-document --chat-id @chan --document r.md --confirm\n"
    "Token only from TELEGRAM_BOT_TOKEN env (secure store), never in "
    "chat/files. / توکن فقط از متغیر محیطی، هرگز در چت یا فایل.\n"
    "Full help: HELP.md (EN) · HELP.fa.md (فارسی)")


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="telegram-bot-pro", epilog=EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
        description="Telegram Bot API helper (stdlib only). Mutating "
                    "commands are dry-run unless --confirm is given. "
                    "| هلپر تلگرام؛ فرمان‌های تغییردهنده بدون --confirm "
                    "فقط نمایشی‌اند و چیزی ارسال نمی‌شود.")
    sub = p.add_subparsers(dest="command", required=True,
                           metavar="command")

    def add(name, help_en, help_fa):
        return sub.add_parser(
            name, help=f"{help_en} | {help_fa}",
            description=f"{help_en}\n{help_fa}",
            formatter_class=argparse.RawDescriptionHelpFormatter)

    # -- setup wizard ------------------------------------------------------
    c = add("setup",
            "Interactive install wizard: language, use case, Privacy "
            "Mode explained & chosen, BotFather steps, optional drive. "
            "Re-run anytime to change choices; never asks/stores token.",
            "ویزارد نصب تعاملی: زبان، کاربرد، توضیح و انتخاب Privacy "
            "Mode، قدم‌های BotFather و درایو اختیاری. هر وقت خواستید "
            "دوباره اجرا کنید تا انتخاب‌ها عوض شود؛ توکن نمی‌پرسد و "
            "ذخیره نمی‌کند.")
    c.add_argument("--lang", choices=["fa", "en"],
                   help="Wizard language (default: ask; fa first) | "
                        "زبان ویزارد (پیش‌فرض: پرسیده می‌شود)")
    c.add_argument("--use-case", choices=list(USE_CASES),
                   help="private_inbox=private group inbox (default), "
                        "public_group, channel | کاربرد بات")
    c.add_argument("--privacy", choices=["off", "on"],
                   help="Privacy Mode: off=bot sees ALL group messages "
                        "(needed for private inbox), on=commands/"
                        "mentions/replies only (public groups). "
                        "Default: recommended for use case. | حالت "
                        "حریم خصوصی؛ پیش‌فرض پیشنهاد کاربرد شماست")
    c.add_argument("--chat-id", help="Group/channel id if known | شناسه چت")
    c.add_argument("--drive", choices=list(DRIVE_PROVIDERS),
                   help="Cloud drive inbox provider (default none) | "
                        "درایو ابری صندوق ورودی")
    c.add_argument("--folder", help="Drive folder path/id to watch | پوشه")
    c.add_argument("--config", help="Config path (default "
                   "~/.config/telegram-bot-pro/config.json)")
    c.add_argument("--yes", action="store_true",
                   help="Non-interactive: accept defaults/flags | "
                        "بدون پرسش، با پیش‌فرض‌ها")

    # -- inbox -------------------------------------------------------------
    c = add("inbox",
            "Inbox queue: poll group+drive, list pending, mark done.",
            "صف صندوق ورودی: پایش گروه و درایو، فهرست در انتظار، انجام‌شده.")
    inbox_sub = c.add_subparsers(dest="inbox_command", required=True)
    for name, en, fa in (
            ("poll", "Fetch new group messages (Privacy Mode OFF/admin) "
                     "and drive files into the review queue.",
                     "پیام‌های تازه گروه و فایل‌های درایو را در صف "
                     "بررسی می‌گذارد."),
            ("list", "Show pending review items.", "موارد در انتظار بررسی."),
            ("done", "Mark one item reviewed by its key.",
                     "یک مورد را با کلیدش انجام‌شده علامت می‌زند.")):
        ic = inbox_sub.add_parser(name, help=f"{en} | {fa}",
                                  description=f"{en}\n{fa}")
        ic.add_argument("--config", help="Config path | مسیر کانفیگ")
        if name == "done":
            ic.add_argument("key", help="Item key, e.g. telegram:-1001/42")

    # -- drive -------------------------------------------------------------
    c = add("drive",
            "Cloud drive adapter status/list (Google Drive, Dropbox, "
            "OneDrive, local, WebDAV; Samsung Cloud documented).",
            "وضعیت و فهرست درایو ابری (گوگل، دراپ‌باکس، وان‌درایو، "
            "محلی، WebDAV؛ سامسونگ کلاود مستند شده).")
    drive_sub = c.add_subparsers(dest="drive_command", required=True)
    for name, en, fa in (
            ("status", "Is the configured drive connected? What is "
                       "missing?", "درایو وصل است؟ چه چیزی کم است؟"),
            ("list", "List files in the watched drive folder.",
                     "فایل‌های پوشه درایو را فهرست می‌کند.")):
        dc = drive_sub.add_parser(name, help=f"{en} | {fa}",
                                  description=f"{en}\n{fa}")
        dc.add_argument("--config", help="Config path | مسیر کانفیگ")
        dc.add_argument("--limit", type=int, default=100)

    # -- read-only ---------------------------------------------------------
    add("get-me", "Show bot identity (read-only, verifies token).",
        "هویت بات (فقط خواندنی، بررسی توکن).")
    c = add("get-chat", "Show chat info (read-only).",
            "اطلاعات چت (فقط خواندنی).")
    c.add_argument("--chat-id", required=True,
                   help="Numeric id or @channelname | شناسه یا نام کانال")
    c = add("get-updates",
            "Poll updates (read-only); use to find chat ids. Normal "
            "group messages appear only with Privacy Mode OFF/admin.",
            "دریافت آپدیت‌ها (فقط خواندنی)؛ برای پیدا کردن شناسه چت. "
            "پیام عادی گروه فقط با Privacy Mode خاموش یا ادمین دیده می‌شود.")
    c.add_argument("--offset", type=int, help="First update_id to fetch")
    c.add_argument("--limit", type=int, default=100)
    c.add_argument("--timeout", type=int, default=0,
                   help="Long-poll seconds (default 0)")
    c.add_argument("--allowed-updates",
                   help="Comma list, e.g. message,channel_post")

    # -- mutating ----------------------------------------------------------
    def mutating(name, help_en, help_fa):
        c = add(name, help_en + " Dry-run unless --confirm.",
                help_fa + " بدون --confirm فقط نمایشی است.")
        c.add_argument("--chat-id", required=True,
                       help="Exactly one chat: numeric id or "
                            "@channelname (no broadcast) | فقط یک چت")
        c.add_argument("--confirm", action="store_true",
                       help="Actually execute (default: dry-run "
                            "preview, nothing sent) | اجرای واقعی")
        return c

    c = mutating("send-message", "Send a text message.",
                 "ارسال پیام متنی.")
    c.add_argument("--text", required=True, help="Max 4096 chars")
    c.add_argument("--parse-mode", choices=["HTML", "MarkdownV2", "Markdown"])
    c.add_argument("--disable-notification", action="store_true")
    c.add_argument("--reply-to", type=int)

    for name, field, fa in (("send-photo", "photo", "ارسال عکس."),
                            ("send-document", "document",
                             "ارسال سند، مثل گزارش MD روزانه.")):
        c = mutating(name, f"Send a {field} (file path, URL, or file_id).",
                     fa)
        c.add_argument(f"--{field}", required=True)
        c.add_argument("--caption", help="Max 1024 chars")
        c.add_argument("--parse-mode",
                       choices=["HTML", "MarkdownV2", "Markdown"])
        c.add_argument("--disable-notification", action="store_true")

    c = mutating("edit-message", "Edit a sent message's text.",
                 "ویرایش متن پیام ارسال‌شده.")
    c.add_argument("--message-id", type=int, required=True)
    c.add_argument("--text", required=True)
    c.add_argument("--parse-mode", choices=["HTML", "MarkdownV2", "Markdown"])

    c = mutating("delete-message", "Delete a message (irreversible).",
                 "حذف پیام (برگشت‌ناپذیر).")
    c.add_argument("--message-id", type=int, required=True)

    c = mutating("pin", "Pin a message.", "پین‌کردن پیام.")
    c.add_argument("--message-id", type=int, required=True)
    c.add_argument("--disable-notification", action="store_true")

    c = mutating("unpin", "Unpin one message, or all if no --message-id.",
                 "برداشتن پین یک پیام، یا همه بدون --message-id.")
    c.add_argument("--message-id", type=int)
    return p


def _config_path(args) -> Path | None:
    return Path(args.config).expanduser() if getattr(args, "config", None) \
        else None


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        cmd = args.command
        # Commands that must work before/without a token:
        if cmd == "setup":
            cfg = run_setup(language=args.lang, use_case=args.use_case,
                            privacy_mode=args.privacy, chat_id=args.chat_id,
                            drive_provider=args.drive,
                            drive_folder=args.folder,
                            config_path=_config_path(args),
                            non_interactive=args.yes)
            print(json.dumps({"ok": True, "config": cfg.to_dict()},
                             ensure_ascii=False, indent=2))
            return 0
        if cmd == "drive":
            cfg = load_config(_config_path(args))
            adapter = make_adapter(cfg.drive)
            if adapter is None:
                result = {"provider": "none", "configured": False,
                          "hint": "Run setup and choose a drive. / "
                                  "در setup یک درایو انتخاب کنید."}
            elif args.drive_command == "status":
                result = adapter.status()
            else:
                result = [i.to_dict()
                          for i in adapter.list_items(args.limit)]
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return 0
        if cmd == "inbox" and args.inbox_command in ("list", "done"):
            cfg = load_config(_config_path(args))
            queue = InboxQueue(cfg.queue_path(_config_path(args)))
            if args.inbox_command == "list":
                result = queue.pending()
            else:
                result = {"done": queue.mark_done(args.key), "key": args.key}
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return 0

        bot = TelegramClient()
        if cmd == "inbox":  # poll
            cfg = load_config(_config_path(args))
            result = poll_inbox(bot, cfg, _config_path(args))
        elif cmd == "get-me":
            result = bot.get_me()
        elif cmd == "get-chat":
            result = bot.get_chat(args.chat_id)
        elif cmd == "get-updates":
            allowed = (args.allowed_updates.split(",")
                       if args.allowed_updates else None)
            result = bot.get_updates(offset=args.offset, limit=args.limit,
                                     timeout=args.timeout,
                                     allowed_updates=allowed)
        elif cmd == "send-message":
            result = bot.send_message(
                args.chat_id, args.text, confirm=args.confirm,
                parse_mode=args.parse_mode,
                disable_notification=args.disable_notification,
                reply_to_message_id=args.reply_to)
        elif cmd == "send-photo":
            result = bot.send_photo(
                args.chat_id, args.photo, confirm=args.confirm,
                caption=args.caption, parse_mode=args.parse_mode,
                disable_notification=args.disable_notification)
        elif cmd == "send-document":
            result = bot.send_document(
                args.chat_id, args.document, confirm=args.confirm,
                caption=args.caption, parse_mode=args.parse_mode,
                disable_notification=args.disable_notification)
        elif cmd == "edit-message":
            result = bot.edit_message_text(
                args.chat_id, args.message_id, args.text,
                confirm=args.confirm, parse_mode=args.parse_mode)
        elif cmd == "delete-message":
            result = bot.delete_message(args.chat_id, args.message_id,
                                        confirm=args.confirm)
        elif cmd == "pin":
            result = bot.pin_message(
                args.chat_id, args.message_id, confirm=args.confirm,
                disable_notification=args.disable_notification)
        elif cmd == "unpin":
            result = bot.unpin_message(args.chat_id, args.message_id,
                                       confirm=args.confirm)
        else:  # pragma: no cover
            raise TelegramError(f"Unknown command {cmd}")
    except TelegramError as e:
        print(json.dumps({"ok": False, "error": str(e),
                          "error_type": type(e).__name__},
                         ensure_ascii=False), file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
