# Author: Houtan Marzi (هوتن مرزی)
# Copyright (c) 2026 Houtan Marzi. All Rights Reserved.
# نویسنده: هوتن مرزی | تمامی حقوق محفوظ است. © ۲۰۲۶ هوتن مرزی
"""Typed errors. Token is never included in any message."""
from __future__ import annotations


class TelegramError(RuntimeError):
    """Base error."""


class ConfigError(TelegramError):
    """Missing/invalid configuration (e.g. no token)."""


class ValidationError(TelegramError, ValueError):
    """Invalid caller input, rejected before any network call."""


class NetworkError(TelegramError):
    """Transport failure after retries."""


class ApiError(TelegramError):
    """Telegram returned ok=false or an HTTP error."""

    def __init__(self, method: str, code: int | None, description: str):
        self.method, self.code, self.description = method, code, description
        super().__init__(f"Telegram API error on {method}: {code} {description}")


class RateLimitError(ApiError):
    """HTTP 429; retry_after seconds when Telegram provides it."""

    def __init__(self, method: str, description: str, retry_after: int | None):
        self.retry_after = retry_after
        super().__init__(method, 429, description)


class AuthError(ApiError):
    """401/403 — bad token or bot lacks permission in the chat."""
