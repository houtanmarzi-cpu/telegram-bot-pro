# Author: Houtan Marzi (هوتن مرزی)
# Copyright (c) 2026 Houtan Marzi. All Rights Reserved.
# نویسنده: هوتن مرزی | تمامی حقوق محفوظ است. © ۲۰۲۶ هوتن مرزی
"""Non-secret configuration for telegram-bot-pro.

The config file records *choices* made in the setup wizard (language,
use case, Privacy Mode, chat, drive provider). It must NEVER contain a
bot token or OAuth token: secrets live only in environment variables /
a secure store. Saving refuses secret-looking keys outright.
"""
from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field
from pathlib import Path

from .errors import ConfigError

ENV_CONFIG = "TELEGRAM_BOT_PRO_CONFIG"
USE_CASES = ("private_inbox", "public_group", "channel")
PRIVACY_MODES = ("off", "on")
DRIVE_PROVIDERS = ("none", "local", "google_drive", "dropbox",
                   "onedrive", "samsung_cloud", "webdav")
_SECRET_KEYS = ("token", "secret", "password", "api_key", "apikey",
                "access_token", "refresh_token", "client_secret")


def default_config_path() -> Path:
    env = os.environ.get(ENV_CONFIG, "").strip()
    if env:
        return Path(env).expanduser()
    return Path.home() / ".config" / "telegram-bot-pro" / "config.json"


def recommended_privacy(use_case: str) -> str:
    """OFF for a private inbox (bot must see everything you drop in),
    ON for public groups/channels (bot sees only commands/mentions)."""
    return "off" if use_case == "private_inbox" else "on"


@dataclass
class DriveConfig:
    provider: str = "none"
    folder: str = ""          # local path, or provider folder id/path
    # Secrets are NOT stored here; see drives.py env var names.


@dataclass
class Config:
    language: str = "fa"                  # "fa" | "en"
    use_case: str = "private_inbox"       # see USE_CASES
    privacy_mode: str = "off"             # "off" | "on" (BotFather setting)
    chat_id: str = ""                     # the one group/channel, if known
    drive: DriveConfig = field(default_factory=DriveConfig)
    inbox_queue: str = ""                 # path; default beside config
    version: int = 1

    def validate(self) -> "Config":
        if self.language not in ("fa", "en"):
            raise ConfigError(f"language must be fa|en, got {self.language!r}")
        if self.use_case not in USE_CASES:
            raise ConfigError(f"use_case must be one of {USE_CASES}")
        if self.privacy_mode not in PRIVACY_MODES:
            raise ConfigError("privacy_mode must be 'off' or 'on'")
        if self.drive.provider not in DRIVE_PROVIDERS:
            raise ConfigError(f"drive.provider must be one of {DRIVE_PROVIDERS}")
        return self

    def queue_path(self, config_path: Path | None = None) -> Path:
        if self.inbox_queue:
            return Path(self.inbox_queue).expanduser()
        base = (config_path or default_config_path()).parent
        return base / "inbox-queue.jsonl"

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "Config":
        _reject_secrets(data)
        drive = data.get("drive") or {}
        if isinstance(drive, dict):
            _reject_secrets(drive)
            drive = DriveConfig(provider=drive.get("provider", "none"),
                                folder=drive.get("folder", ""))
        cfg = cls(language=data.get("language", "fa"),
                  use_case=data.get("use_case", "private_inbox"),
                  privacy_mode=data.get("privacy_mode", "off"),
                  chat_id=str(data.get("chat_id", "")),
                  drive=drive,
                  inbox_queue=data.get("inbox_queue", ""),
                  version=int(data.get("version", 1)))
        return cfg.validate()


def _reject_secrets(data: dict) -> None:
    for key in data:
        if any(s in str(key).lower() for s in _SECRET_KEYS):
            raise ConfigError(
                f"Refusing secret key {key!r} in config. Tokens belong "
                "only in environment variables / a secure store, never "
                "in files. / توکن هرگز در فایل کانفیگ ذخیره نمی‌شود.")


def load_config(path: Path | None = None) -> Config:
    p = path or default_config_path()
    if not p.is_file():
        raise ConfigError(
            f"No config at {p}. Run `telegram-bot-pro setup` first. "
            "/ اول دستور setup را اجرا کنید.")
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        raise ConfigError(f"Cannot read config {p}: {e}")
    return Config.from_dict(data)


def save_config(cfg: Config, path: Path | None = None) -> Path:
    cfg.validate()
    _reject_secrets(cfg.to_dict())
    p = path or default_config_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(cfg.to_dict(), ensure_ascii=False, indent=2)
                 + "\n", encoding="utf-8")
    return p
