# Author: Houtan Marzi (هوتن مرزی)
# Copyright (c) 2026 Houtan Marzi. All Rights Reserved.
# نویسنده: هوتن مرزی | تمامی حقوق محفوظ است. © ۲۰۲۶ هوتن مرزی
"""Interactive bilingual (EN/FA) setup wizard: `telegram-bot-pro setup`.

Walks the user through, step by step:
1. Language, 2. use case, 3. **Privacy Mode explained and chosen**,
4. exact BotFather steps, 5. optional chat id, 6. optional cloud drive.
The wizard never asks for or stores a token; it records only choices.
"""
from __future__ import annotations

from pathlib import Path
from typing import Callable

from .config import (DRIVE_PROVIDERS, USE_CASES, Config, DriveConfig,
                     recommended_privacy, save_config)
from .errors import ConfigError

STRINGS = {
    "en": {
        "title": "telegram-bot-pro setup / راه‌اندازی",
        "lang_q": "Language / زبان: [1] فارسی  [2] English (default 1): ",
        "use_case": (
            "\nWhat is this bot for?\n"
            "  [1] Private inbox group — you drop files/links/messages "
            "in a private group and the bot reviews & replies there.\n"
            "  [2] Public group — community group, bot answers commands.\n"
            "  [3] Channel — bot publishes posts/documents.\n"
            "Choose 1-3 (default 1): "),
        "privacy_title": "\n--- Privacy Mode (important choice) ---",
        "privacy_off": (
            "Privacy Mode OFF: the bot sees ALL messages in the group "
            "(text, files, links). This is REQUIRED for a private inbox: "
            "without it, things you drop in the group are invisible to "
            "the bot. Use OFF only in a group you fully trust."),
        "privacy_on": (
            "Privacy Mode ON: the bot sees ONLY commands (/like this), "
            "messages that mention it (@botname), and replies to its own "
            "messages. Safer for public groups; members' normal chat "
            "stays private from the bot."),
        "privacy_rec": "Recommended for your use case: {rec}.",
        "privacy_q": "Privacy Mode: [1] OFF (see everything)  "
                     "[2] ON (commands/mentions only) (default {d}): ",
        "botfather": (
            "\n--- Set it in BotFather (exact steps) ---\n"
            "1. Open @BotFather in Telegram and send /setprivacy\n"
            "2. Choose your bot\n"
            "3. Tap {action}\n"
            "4. If the bot is already in the group, remove it and add it "
            "back — Telegram applies the change only then.\n"
            "Note: admins always see everything; making the bot admin "
            "also bypasses Privacy Mode."),
        "botfather_done": "Done in BotFather? [y/N]: ",
        "token_note": (
            "\nToken: never type it here or in chat. Put it in a secure "
            "store / environment as TELEGRAM_BOT_TOKEN."),
        "chat_q": "\nGroup/channel chat_id if known (blank = find later "
                  "with get-updates): ",
        "drive_q": ("\nCloud drive inbox (optional):\n"
                    "  [1] none  [2] local folder  [3] Google Drive  "
                    "[4] Dropbox  [5] Microsoft OneDrive  "
                    "[6] Samsung Cloud  [7] WebDAV\nChoose 1-7 (default 1): "),
        "folder_q": "Folder path / id to watch (blank = root/default): ",
        "samsung_note": (
            "Samsung Cloud has no public API for third-party bots, so "
            "it cannot be connected directly. Workaround: sync that "
            "folder to a computer (or move files to OneDrive/Google "
            "Drive) and watch the synced local folder instead — saved "
            "as a local-folder adapter. See docs/DRIVES.md."),
        "saved": "\nSaved config (choices only, no token): {path}",
        "summary": "Summary: language={lang} use_case={uc} "
                   "privacy_mode={pm} chat_id={chat} drive={drive}",
        "verify": ("Verify later: send a normal (non-command) message in "
                   "the group, then run `telegram-bot-pro inbox poll`. "
                   "If it is queued, Privacy Mode OFF is active; if "
                   "not, re-check /setprivacy and re-add the bot."),
    },
    "fa": {
        "title": "راه‌اندازی telegram-bot-pro / setup",
        "lang_q": "زبان / Language: [1] فارسی  [2] English (پیش‌فرض ۱): ",
        "use_case": (
            "\nاین بات برای چه کاری است؟\n"
            "  [۱] گروه خصوصی صندوق ورودی — فایل و لینک و پیام در گروه "
            "خصوصی می‌گذارید و بات همان‌جا بررسی و جواب می‌دهد.\n"
            "  [۲] گروه عمومی — گروه اجتماعی، بات به فرمان‌ها جواب می‌دهد.\n"
            "  [۳] کانال — بات پست و سند منتشر می‌کند.\n"
            "عدد ۱ تا ۳ (پیش‌فرض ۱): "),
        "privacy_title": "\n--- حالت حریم خصوصی Privacy Mode (انتخاب مهم) ---",
        "privacy_off": (
            "حالت OFF (خاموش): بات همه پیام‌های گروه را می‌بیند (متن، "
            "فایل، لینک). برای گروه خصوصی صندوق ورودی لازم است؛ بدون آن "
            "چیزهایی که در گروه می‌گذارید برای بات دیده نمی‌شود. فقط در "
            "گروهی استفاده کنید که کاملاً به آن اعتماد دارید."),
        "privacy_on": (
            "حالت ON (روشن): بات فقط فرمان‌ها (/مثل این)، پیام‌هایی که "
            "منشنش کنند (@botname) و پاسخ به پیام‌های خودش را می‌بیند. "
            "برای گروه عمومی امن‌تر است و گفت‌وگوی عادی اعضا از بات "
            "پنهان می‌ماند."),
        "privacy_rec": "پیشنهاد برای کاربرد شما: {rec}.",
        "privacy_q": "حالت حریم خصوصی: [۱] خاموش OFF (دیدن همه)  "
                     "[۲] روشن ON (فقط فرمان و منشن) (پیش‌فرض {d}): ",
        "botfather": (
            "\n--- تنظیم در BotFather (قدم‌های دقیق) ---\n"
            "۱. در تلگرام @BotFather را باز کنید و /setprivacy بفرستید\n"
            "۲. بات خود را انتخاب کنید\n"
            "۳. گزینه {action} را بزنید\n"
            "۴. اگر بات از قبل در گروه است، آن را حذف و دوباره اضافه "
            "کنید؛ تلگرام تغییر را فقط آن‌وقت اعمال می‌کند.\n"
            "نکته: ادمین‌ها همیشه همه‌چیز را می‌بینند؛ ادمین‌کردن بات "
            "هم Privacy Mode را دور می‌زند."),
        "botfather_done": "در BotFather انجام شد؟ [y/N]: ",
        "token_note": (
            "\nتوکن: هرگز اینجا یا در چت تایپ نکنید. آن را در صفحه امن / "
            "متغیر محیطی با نام TELEGRAM_BOT_TOKEN بگذارید."),
        "chat_q": "\nشناسه چت گروه/کانال اگر می‌دانید (خالی = بعداً با "
                  "get-updates پیدا می‌شود): ",
        "drive_q": ("\nدرایو ابری برای صندوق ورودی (اختیاری):\n"
                    "  [۱] هیچ‌کدام  [۲] پوشه محلی  [۳] گوگل درایو  "
                    "[۴] دراپ‌باکس  [۵] مایکروسافت وان‌درایو  "
                    "[۶] سامسونگ کلاود  [۷] WebDAV\nعدد ۱ تا ۷ (پیش‌فرض ۱): "),
        "folder_q": "مسیر/شناسه پوشه برای پایش (خالی = ریشه/پیش‌فرض): ",
        "samsung_note": (
            "سامسونگ کلاود برای بات‌های شخص ثالث API عمومی ندارد و "
            "مستقیم وصل نمی‌شود. راه جایگزین: آن پوشه را با کامپیوتر "
            "همگام کنید (یا فایل‌ها را به وان‌درایو/گوگل درایو ببرید) "
            "و پوشه محلی همگام‌شده را پایش کنید؛ به‌صورت آداپتور پوشه "
            "محلی ذخیره شد. ببینید docs/DRIVES.fa.md."),
        "saved": "\nکانفیگ ذخیره شد (فقط انتخاب‌ها، بدون توکن): {path}",
        "summary": "خلاصه: زبان={lang} کاربرد={uc} "
                   "حالت حریم خصوصی={pm} شناسه چت={chat} درایو={drive}",
        "verify": ("بررسی بعدی: یک پیام عادی (بدون فرمان) در گروه "
                   "بفرستید و `telegram-bot-pro inbox poll` را اجرا "
                   "کنید. اگر در صف آمد، Privacy Mode خاموش فعال است؛ "
                   "اگر نیامد، /setprivacy را دوباره چک و بات را "
                   "دوباره به گروه اضافه کنید."),
    },
}

_DRIVE_MENU = ["none", "local", "google_drive", "dropbox", "onedrive",
               "samsung_cloud", "webdav"]


def _ask(input_fn, prompt: str, default: str = "") -> str:
    try:
        answer = input_fn(prompt)
    except EOFError:
        answer = ""
    answer = (answer or "").strip()
    # Accept Persian digits too.
    answer = answer.translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789"))
    return answer or default


def run_setup(input_fn: Callable[[str], str] = input,
              print_fn: Callable[[str], None] = print,
              config_path: Path | None = None,
              language: str | None = None,
              use_case: str | None = None,
              privacy_mode: str | None = None,
              chat_id: str | None = None,
              drive_provider: str | None = None,
              drive_folder: str | None = None,
              non_interactive: bool = False) -> Config:
    """Run the wizard. Any pre-supplied choice skips its question."""
    s = STRINGS["fa"]
    print_fn(s["title"])
    if language is None and not non_interactive:
        language = "en" if _ask(input_fn, s["lang_q"], "1") == "2" else "fa"
    language = language or "fa"
    if language not in STRINGS:
        raise ConfigError("language must be fa|en")
    s = STRINGS[language]

    if use_case is None:
        if non_interactive:
            use_case = "private_inbox"
        else:
            pick = _ask(input_fn, s["use_case"], "1")
            use_case = USE_CASES[int(pick) - 1] if pick in ("1", "2", "3") \
                else "private_inbox"
    if use_case not in USE_CASES:
        raise ConfigError(f"use_case must be one of {USE_CASES}")

    # Privacy Mode: always explain, then choose (default = recommendation).
    rec = recommended_privacy(use_case)
    print_fn(s["privacy_title"])
    print_fn(s["privacy_off"])
    print_fn(s["privacy_on"])
    print_fn(s["privacy_rec"].format(
        rec="OFF" if rec == "off" else "ON"))
    if privacy_mode is None:
        if non_interactive:
            privacy_mode = rec
        else:
            default_pick = "1" if rec == "off" else "2"
            pick = _ask(input_fn, s["privacy_q"].format(d=default_pick),
                        default_pick)
            privacy_mode = "off" if pick == "1" else "on"
    if privacy_mode not in ("off", "on"):
        raise ConfigError("privacy_mode must be off|on")

    action = "Disable" if privacy_mode == "off" else "Enable"
    print_fn(s["botfather"].format(action=action))
    if not non_interactive:
        _ask(input_fn, s["botfather_done"], "n")
    print_fn(s["token_note"])

    if chat_id is None:
        chat_id = "" if non_interactive else _ask(input_fn, s["chat_q"], "")

    if drive_provider is None:
        if non_interactive:
            drive_provider = "none"
        else:
            pick = _ask(input_fn, s["drive_q"], "1")
            drive_provider = _DRIVE_MENU[int(pick) - 1] \
                if pick in [str(i) for i in range(1, 8)] else "none"
    if drive_provider not in DRIVE_PROVIDERS:
        raise ConfigError(f"drive provider must be one of {DRIVE_PROVIDERS}")
    if drive_folder is None:
        drive_folder = "" if (non_interactive or drive_provider == "none") \
            else _ask(input_fn, s["folder_q"], "")
    if drive_provider == "samsung_cloud":
        print_fn(s["samsung_note"])
        drive_provider = "local"  # workaround: watch the synced folder

    cfg = Config(language=language, use_case=use_case,
                 privacy_mode=privacy_mode, chat_id=chat_id,
                 drive=DriveConfig(provider=drive_provider,
                                   folder=drive_folder or ""))
    path = save_config(cfg, config_path)
    print_fn(s["saved"].format(path=path))
    print_fn(s["summary"].format(lang=language, uc=use_case,
                                 pm=privacy_mode.upper(),
                                 chat=chat_id or "-",
                                 drive=drive_provider))
    print_fn(s["verify"])
    return cfg
