# Author: Houtan Marzi (هوتن مرزی)
# Copyright (c) 2026 Houtan Marzi. All Rights Reserved.
# نویسنده: هوتن مرزی | تمامی حقوق محفوظ است. © ۲۰۲۶ هوتن مرزی
"""Inbox watcher: poll the group + drive, queue items for review.

Anything dropped into the private group (needs Privacy Mode OFF, or
bot admin) or into the watched drive folder lands in a JSONL queue,
deduplicated by source+id, so an agent/human can review it later:
`telegram-bot-pro inbox poll|list|done`.
"""
from __future__ import annotations

import json
import re
import time
from pathlib import Path

from .config import Config
from .drives import DriveAdapter, make_adapter

_URL_RE = re.compile(r"https?://\S+")


class InboxQueue:
    def __init__(self, path: Path):
        self.path = Path(path)
        self._items: list[dict] = []
        if self.path.is_file():
            for line in self.path.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    self._items.append(json.loads(line))

    def _save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(
            "".join(json.dumps(i, ensure_ascii=False) + "\n"
                    for i in self._items), encoding="utf-8")

    def enqueue(self, source: str, item_id: str, kind: str,
                summary: str, payload: dict | None = None) -> bool:
        """Add if new. Returns True when queued, False if duplicate."""
        key = f"{source}:{item_id}"
        if any(i["key"] == key for i in self._items):
            return False
        self._items.append({
            "key": key, "source": source, "id": str(item_id),
            "kind": kind, "summary": summary[:500],
            "payload": payload or {}, "status": "pending",
            "queued_at": int(time.time())})
        self._save()
        return True

    def pending(self) -> list[dict]:
        return [i for i in self._items if i["status"] == "pending"]

    def mark_done(self, key: str) -> bool:
        for item in self._items:
            if item["key"] == key and item["status"] == "pending":
                item["status"] = "done"
                self._save()
                return True
        return False


def _message_item(update: dict) -> tuple[str, str, str, dict] | None:
    msg = update.get("message") or update.get("channel_post")
    if not msg:
        return None
    chat = (msg.get("chat") or {}).get("id", "")
    text = msg.get("text") or msg.get("caption") or ""
    if msg.get("document"):
        doc = msg["document"]
        return (str(msg["message_id"]), "document",
                f"[{chat}] document {doc.get('file_name', '')} {text}",
                {"chat_id": chat, "file_id": doc.get("file_id"),
                 "file_name": doc.get("file_name")})
    if msg.get("photo"):
        return (str(msg["message_id"]), "photo",
                f"[{chat}] photo {text}",
                {"chat_id": chat,
                 "file_id": msg["photo"][-1].get("file_id")})
    urls = _URL_RE.findall(text)
    kind = "link" if urls else "text"
    return (str(msg["message_id"]), kind, f"[{chat}] {text}",
            {"chat_id": chat, "text": text, "urls": urls})


def poll_telegram(client, queue: InboxQueue, state_path: Path,
                  chat_id: str = "") -> dict:
    """Fetch new updates, queue group messages, persist the offset."""
    offset = None
    if state_path.is_file():
        try:
            offset = json.loads(state_path.read_text(
                encoding="utf-8")).get("offset")
        except (OSError, json.JSONDecodeError):
            offset = None
    updates = client.get_updates(offset=offset,
                                 allowed_updates=["message",
                                                  "channel_post"])
    queued = 0
    last_id = None
    for update in updates:
        last_id = update.get("update_id", last_id)
        parsed = _message_item(update)
        if not parsed:
            continue
        msg_id, kind, summary, payload = parsed
        if chat_id and str(payload.get("chat_id")) != str(chat_id):
            continue
        if queue.enqueue("telegram", f"{payload.get('chat_id')}/{msg_id}",
                         kind, summary, payload):
            queued += 1
    if last_id is not None:
        state_path.parent.mkdir(parents=True, exist_ok=True)
        state_path.write_text(json.dumps({"offset": last_id + 1}),
                              encoding="utf-8")
    return {"updates": len(updates), "queued": queued}


def poll_drive(adapter: DriveAdapter, queue: InboxQueue) -> dict:
    items = [it for it in adapter.list_items()
             if not it.path or Path(it.path) != queue.path]
    queued = sum(1 for it in items
                 if queue.enqueue(it.provider, it.id, "file",
                                  it.name, it.to_dict()))
    return {"items": len(items), "queued": queued}


def poll_inbox(client, cfg: Config, config_path: Path | None = None,
               adapter: DriveAdapter | None = None) -> dict:
    """One watcher pass over Telegram group + configured drive."""
    queue = InboxQueue(cfg.queue_path(config_path))
    state = queue.path.with_name("inbox-state.json")
    result: dict = {"telegram": None, "drive": None,
                    "pending": 0}
    if client is not None:
        result["telegram"] = poll_telegram(client, queue, state,
                                           chat_id=cfg.chat_id)
    adapter = adapter if adapter is not None else make_adapter(cfg.drive)
    if adapter is not None:
        result["drive"] = poll_drive(adapter, queue)
    result["pending"] = len(queue.pending())
    return result
