# Author: Houtan Marzi (هوتن مرزی)
# Copyright (c) 2026 Houtan Marzi. All Rights Reserved.
# نویسنده: هوتن مرزی | تمامی حقوق محفوظ است. © ۲۰۲۶ هوتن مرزی
"""Telegram Bot API client — official API, Python standard library only.

Safety by design:
- Token only from TELEGRAM_BOT_TOKEN env (secure store), redacted everywhere.
- Mutating calls are dry-run unless confirm=True.
- chat_id is exactly one explicit chat; no broadcast/lists.
- Retries with exponential backoff on network errors, 5xx and 429
  (honouring Telegram's retry_after), never on other 4xx.
"""
from __future__ import annotations

import json
import mimetypes
import os
import time
import urllib.error
import urllib.request
import uuid
from typing import Any, Callable

from .errors import (ApiError, AuthError, ConfigError, NetworkError,
                     RateLimitError, ValidationError)

API_BASE = "https://api.telegram.org"
MUTATING = frozenset({
    "sendMessage", "sendPhoto", "sendDocument", "editMessageText",
    "deleteMessage", "pinChatMessage", "unpinChatMessage",
    "unpinAllChatMessages",
})
MAX_TEXT = 4096
MAX_CAPTION = 1024
MAX_DOCUMENT_BYTES = 50 * 1024 * 1024  # Bot API upload limit


def get_token() -> str:
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    if not token:
        raise ConfigError(
            "TELEGRAM_BOT_TOKEN is not set. Enter the bot token only "
            "through a secure entry page / secret store, never in chat "
            "or files. / توکن بات تنظیم نشده است؛ فقط از صفحه امن وارد شود.")
    return token


def validate_chat_id(chat_id: Any) -> str:
    s = str(chat_id).strip()
    if not s or any(c in s for c in ",; \t\n"):
        raise ValidationError(
            f"Invalid chat_id {chat_id!r}: exactly one explicit chat_id "
            "is required (no lists, no broadcast).")
    if s.startswith("@"):
        if len(s) < 6:  # @ + at least 5 chars per Telegram usernames
            raise ValidationError(f"Invalid @username chat_id {s!r}.")
        return s
    try:
        int(s)
    except ValueError:
        raise ValidationError(
            f"Invalid chat_id {chat_id!r}: use a numeric id or @channelname.")
    return s


def _check_text(text: str, limit: int = MAX_TEXT, field: str = "text") -> str:
    if not isinstance(text, str) or not text.strip():
        raise ValidationError(f"{field} must be a non-empty string.")
    if len(text) > limit:
        raise ValidationError(f"{field} is {len(text)} chars; limit is {limit}.")
    return text


class TelegramClient:
    """Safe, dependency-free wrapper over the official Bot API."""

    def __init__(self, token: str | None = None, *, max_retries: int = 3,
                 backoff_base: float = 0.5, timeout: int = 30,
                 sleep: Callable[[float], None] = time.sleep,
                 opener: Callable = urllib.request.urlopen):
        self._token = token if token is not None else get_token()
        if not self._token.strip():
            raise ConfigError("Empty bot token.")
        self.max_retries = max(0, int(max_retries))
        self.backoff_base = float(backoff_base)
        self.timeout = int(timeout)
        self._sleep = sleep
        self._opener = opener

    # -- plumbing ---------------------------------------------------------
    def _redact(self, text: str) -> str:
        return text.replace(self._token, "<redacted>") if self._token else text

    def _parse(self, method: str, status: int, body: str) -> Any:
        try:
            data = json.loads(body)
        except json.JSONDecodeError:
            raise ApiError(method, status,
                           self._redact(f"Non-JSON response: {body[:200]}"))
        if data.get("ok"):
            return data["result"]
        code = data.get("error_code", status)
        desc = self._redact(str(data.get("description", "unknown error")))
        retry_after = (data.get("parameters") or {}).get("retry_after")
        if code == 429:
            raise RateLimitError(method, desc, retry_after)
        if code in (401, 403):
            raise AuthError(method, code, desc)
        raise ApiError(method, code, desc)

    def _send_once(self, method: str, req: urllib.request.Request,
                   timeout: int) -> Any:
        try:
            with self._opener(req, timeout=timeout) as resp:
                return self._parse(method, resp.status,
                                   resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            return self._parse(method, e.code,
                               e.read().decode("utf-8", "replace"))
        except urllib.error.URLError as e:
            raise NetworkError(self._redact(
                f"Network error on {method}: {e.reason}"))

    def _with_retries(self, method: str, make_req: Callable[[], Any],
                      timeout: int) -> Any:
        attempt = 0
        while True:
            try:
                return self._send_once(method, make_req(), timeout)
            except RateLimitError as e:
                if attempt >= self.max_retries:
                    raise
                wait = e.retry_after if e.retry_after else \
                    self.backoff_base * (2 ** attempt)
                self._sleep(min(float(wait), 60.0))
            except (NetworkError, ApiError) as e:
                retryable = isinstance(e, NetworkError) or \
                    (isinstance(e, ApiError) and e.code and e.code >= 500)
                if not retryable or attempt >= self.max_retries:
                    raise
                self._sleep(self.backoff_base * (2 ** attempt))
            attempt += 1

    def _call(self, method: str, payload: dict, confirm: bool = False,
              timeout: int | None = None) -> Any:
        if method in MUTATING and not confirm:
            return {"dry_run": True, "method": method, "payload": payload,
                    "note": "Nothing was sent. Re-run with --confirm "
                            "(CLI) or confirm=true (MCP) to execute."}
        url = f"{API_BASE}/bot{self._token}/{method}"
        data = json.dumps(payload).encode("utf-8")

        def make_req():
            return urllib.request.Request(
                url, data=data, method="POST",
                headers={"Content-Type": "application/json"})
        return self._with_retries(method, make_req, timeout or self.timeout)

    def _call_multipart(self, method: str, fields: dict, file_field: str,
                        file_path: str, confirm: bool) -> Any:
        if not confirm:
            return {"dry_run": True, "method": method,
                    "payload": {**fields, f"{file_field}_file": file_path},
                    "note": "Nothing was sent. Re-run with --confirm "
                            "(CLI) or confirm=true (MCP) to execute."}
        if not os.path.isfile(file_path):
            raise ValidationError(f"File not found: {file_path}")
        size = os.path.getsize(file_path)
        if size > MAX_DOCUMENT_BYTES:
            raise ValidationError(
                f"File is {size} bytes; Bot API upload limit is "
                f"{MAX_DOCUMENT_BYTES} bytes (50 MB).")
        boundary = uuid.uuid4().hex
        parts: list[bytes] = []
        for key, value in fields.items():
            if value is None:
                continue
            parts.append(f"--{boundary}\r\nContent-Disposition: form-data; "
                         f'name="{key}"\r\n\r\n{value}\r\n'.encode())
        filename = os.path.basename(file_path)
        ctype = mimetypes.guess_type(filename)[0] or "application/octet-stream"
        with open(file_path, "rb") as fh:
            blob = fh.read()
        parts.append(f"--{boundary}\r\nContent-Disposition: form-data; "
                     f'name="{file_field}"; filename="{filename}"\r\n'
                     f"Content-Type: {ctype}\r\n\r\n".encode()
                     + blob + b"\r\n")
        parts.append(f"--{boundary}--\r\n".encode())
        body = b"".join(parts)
        url = f"{API_BASE}/bot{self._token}/{method}"

        def make_req():
            return urllib.request.Request(
                url, data=body, method="POST",
                headers={"Content-Type":
                         f"multipart/form-data; boundary={boundary}"})
        return self._with_retries(method, make_req, max(self.timeout, 60))

    # -- read-only --------------------------------------------------------
    def get_me(self) -> dict:
        return self._call("getMe", {})

    def get_chat(self, chat_id: Any) -> dict:
        return self._call("getChat", {"chat_id": validate_chat_id(chat_id)})

    def get_updates(self, offset: int | None = None, limit: int = 100,
                    timeout: int = 0,
                    allowed_updates: list[str] | None = None) -> list:
        payload: dict[str, Any] = {"limit": max(1, min(int(limit), 100)),
                                   "timeout": max(0, int(timeout))}
        if offset is not None:
            payload["offset"] = int(offset)
        if allowed_updates:
            payload["allowed_updates"] = list(allowed_updates)
        return self._call("getUpdates", payload,
                          timeout=max(30, int(timeout) + 10))

    # -- mutating (dry-run unless confirm=True) ---------------------------
    def send_message(self, chat_id: Any, text: str, confirm: bool = False,
                     parse_mode: str | None = None,
                     disable_notification: bool = False,
                     reply_to_message_id: int | None = None) -> dict:
        payload: dict[str, Any] = {"chat_id": validate_chat_id(chat_id),
                                   "text": _check_text(text)}
        if parse_mode:
            payload["parse_mode"] = parse_mode
        if disable_notification:
            payload["disable_notification"] = True
        if reply_to_message_id is not None:
            payload["reply_to_message_id"] = int(reply_to_message_id)
        return self._call("sendMessage", payload, confirm=confirm)

    def _send_media(self, method: str, field: str, chat_id: Any, source: str,
                    confirm: bool, caption: str | None,
                    parse_mode: str | None,
                    disable_notification: bool) -> dict:
        fields: dict[str, Any] = {"chat_id": validate_chat_id(chat_id)}
        if caption:
            fields["caption"] = _check_text(caption, MAX_CAPTION, "caption")
        if parse_mode:
            fields["parse_mode"] = parse_mode
        if disable_notification:
            fields["disable_notification"] = True
        if os.path.isfile(source):
            return self._call_multipart(method, fields, field, source, confirm)
        if not source.strip():
            raise ValidationError(f"{field} must not be empty.")
        return self._call(method, {**fields, field: source}, confirm=confirm)

    def send_photo(self, chat_id: Any, photo: str, confirm: bool = False,
                   caption: str | None = None, parse_mode: str | None = None,
                   disable_notification: bool = False) -> dict:
        """photo: local file path, http(s) URL, or Telegram file_id."""
        return self._send_media("sendPhoto", "photo", chat_id, photo,
                                confirm, caption, parse_mode,
                                disable_notification)

    def send_document(self, chat_id: Any, document: str,
                      confirm: bool = False, caption: str | None = None,
                      parse_mode: str | None = None,
                      disable_notification: bool = False) -> dict:
        """document: local file path (e.g. a .md report), URL, or file_id."""
        return self._send_media("sendDocument", "document", chat_id,
                                document, confirm, caption, parse_mode,
                                disable_notification)

    def edit_message_text(self, chat_id: Any, message_id: int, text: str,
                          confirm: bool = False,
                          parse_mode: str | None = None) -> dict:
        payload: dict[str, Any] = {"chat_id": validate_chat_id(chat_id),
                                   "message_id": int(message_id),
                                   "text": _check_text(text)}
        if parse_mode:
            payload["parse_mode"] = parse_mode
        return self._call("editMessageText", payload, confirm=confirm)

    def delete_message(self, chat_id: Any, message_id: int,
                       confirm: bool = False) -> dict:
        return self._call("deleteMessage",
                          {"chat_id": validate_chat_id(chat_id),
                           "message_id": int(message_id)}, confirm=confirm)

    def pin_message(self, chat_id: Any, message_id: int,
                    confirm: bool = False,
                    disable_notification: bool = False) -> dict:
        payload: dict[str, Any] = {"chat_id": validate_chat_id(chat_id),
                                   "message_id": int(message_id)}
        if disable_notification:
            payload["disable_notification"] = True
        return self._call("pinChatMessage", payload, confirm=confirm)

    def unpin_message(self, chat_id: Any, message_id: int | None = None,
                      confirm: bool = False) -> dict:
        chat = validate_chat_id(chat_id)
        if message_id is None:
            return self._call("unpinAllChatMessages", {"chat_id": chat},
                              confirm=confirm)
        return self._call("unpinChatMessage",
                          {"chat_id": chat, "message_id": int(message_id)},
                          confirm=confirm)
