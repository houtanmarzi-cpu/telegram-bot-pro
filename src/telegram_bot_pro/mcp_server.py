# Author: Houtan Marzi (هوتن مرزی)
# Copyright (c) 2026 Houtan Marzi. All Rights Reserved.
# نویسنده: هوتن مرزی | تمامی حقوق محفوظ است. © ۲۰۲۶ هوتن مرزی
"""Minimal MCP server over stdio (JSON-RPC 2.0), stdlib only.

Tools mirror the client; mutating tools require confirm=true.
"""
from __future__ import annotations

import json
import sys

from .client import TelegramClient
from .errors import TelegramError

TOOLS = [
    ("telegram_get_me", "Show bot identity (read-only)", {}, []),
    ("telegram_get_chat", "Show chat info (read-only)",
     {"chat_id": {"type": "string"}}, ["chat_id"]),
    ("telegram_get_updates", "Poll updates (read-only)",
     {"offset": {"type": "integer"}, "limit": {"type": "integer"},
      "timeout": {"type": "integer"}}, []),
    ("telegram_send_message", "Send text (dry-run unless confirm=true)",
     {"chat_id": {"type": "string"}, "text": {"type": "string"},
      "parse_mode": {"type": "string"}, "confirm": {"type": "boolean"}},
     ["chat_id", "text"]),
    ("telegram_send_photo", "Send photo file/URL/file_id (dry-run unless confirm=true)",
     {"chat_id": {"type": "string"}, "photo": {"type": "string"},
      "caption": {"type": "string"}, "confirm": {"type": "boolean"}},
     ["chat_id", "photo"]),
    ("telegram_send_document", "Send document e.g. .md file (dry-run unless confirm=true)",
     {"chat_id": {"type": "string"}, "document": {"type": "string"},
      "caption": {"type": "string"}, "confirm": {"type": "boolean"}},
     ["chat_id", "document"]),
    ("telegram_edit_message", "Edit message text (dry-run unless confirm=true)",
     {"chat_id": {"type": "string"}, "message_id": {"type": "integer"},
      "text": {"type": "string"}, "confirm": {"type": "boolean"}},
     ["chat_id", "message_id", "text"]),
    ("telegram_delete_message", "Delete message (dry-run unless confirm=true)",
     {"chat_id": {"type": "string"}, "message_id": {"type": "integer"},
      "confirm": {"type": "boolean"}}, ["chat_id", "message_id"]),
    ("telegram_pin_message", "Pin message (dry-run unless confirm=true)",
     {"chat_id": {"type": "string"}, "message_id": {"type": "integer"},
      "confirm": {"type": "boolean"}}, ["chat_id", "message_id"]),
    ("telegram_unpin_message", "Unpin message/all (dry-run unless confirm=true)",
     {"chat_id": {"type": "string"}, "message_id": {"type": "integer"},
      "confirm": {"type": "boolean"}}, ["chat_id"]),
]


def tool_list() -> list[dict]:
    return [{"name": n, "description": d,
             "inputSchema": {"type": "object", "properties": props,
                             "required": req}}
            for n, d, props, req in TOOLS]


def call_tool(bot: TelegramClient, name: str, a: dict):
    confirm = bool(a.get("confirm", False))
    dispatch = {
        "telegram_get_me": lambda: bot.get_me(),
        "telegram_get_chat": lambda: bot.get_chat(a["chat_id"]),
        "telegram_get_updates": lambda: bot.get_updates(
            offset=a.get("offset"), limit=a.get("limit", 100),
            timeout=a.get("timeout", 0)),
        "telegram_send_message": lambda: bot.send_message(
            a["chat_id"], a["text"], confirm=confirm,
            parse_mode=a.get("parse_mode")),
        "telegram_send_photo": lambda: bot.send_photo(
            a["chat_id"], a["photo"], confirm=confirm,
            caption=a.get("caption")),
        "telegram_send_document": lambda: bot.send_document(
            a["chat_id"], a["document"], confirm=confirm,
            caption=a.get("caption")),
        "telegram_edit_message": lambda: bot.edit_message_text(
            a["chat_id"], a["message_id"], a["text"], confirm=confirm),
        "telegram_delete_message": lambda: bot.delete_message(
            a["chat_id"], a["message_id"], confirm=confirm),
        "telegram_pin_message": lambda: bot.pin_message(
            a["chat_id"], a["message_id"], confirm=confirm),
        "telegram_unpin_message": lambda: bot.unpin_message(
            a["chat_id"], a.get("message_id"), confirm=confirm),
    }
    if name not in dispatch:
        raise TelegramError(f"Unknown tool {name}")
    return dispatch[name]()


def handle(bot: TelegramClient, msg: dict) -> dict | None:
    method, mid = msg.get("method"), msg.get("id")
    if method == "initialize":
        result = {"protocolVersion": "2024-11-05",
                  "capabilities": {"tools": {}},
                  "serverInfo": {"name": "telegram-bot-pro",
                                 "version": "1.0.0"}}
    elif method == "tools/list":
        result = {"tools": tool_list()}
    elif method == "tools/call":
        params = msg.get("params") or {}
        try:
            out = call_tool(bot, params.get("name", ""),
                            params.get("arguments") or {})
            result = {"content": [{"type": "text",
                                   "text": json.dumps(out, ensure_ascii=False)}],
                      "isError": False}
        except (TelegramError, KeyError) as e:
            result = {"content": [{"type": "text", "text": str(e)}],
                      "isError": True}
    elif method and method.startswith("notifications/"):
        return None
    else:
        if mid is None:
            return None
        return {"jsonrpc": "2.0", "id": mid,
                "error": {"code": -32601, "message": f"Unknown method {method}"}}
    if mid is None:
        return None
    return {"jsonrpc": "2.0", "id": mid, "result": result}


def main() -> int:
    bot = TelegramClient()
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            continue
        resp = handle(bot, msg)
        if resp is not None:
            print(json.dumps(resp, ensure_ascii=False), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
