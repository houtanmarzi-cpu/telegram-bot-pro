# Author: Houtan Marzi (هوتن مرزی)
"""telegram-bot-pro — safe Telegram Bot API client, CLI and MCP server.

Copyright (c) 2026 Houtan Marzi. All Rights Reserved. See LICENSE.
"""
from .client import TelegramClient, get_token, validate_chat_id
from .errors import (ApiError, AuthError, ConfigError, NetworkError,
                     RateLimitError, TelegramError, ValidationError)

__version__ = "1.1.0"
__all__ = ["TelegramClient", "get_token", "validate_chat_id",
           "TelegramError", "ConfigError", "ValidationError", "NetworkError",
           "ApiError", "RateLimitError", "AuthError", "__version__"]
