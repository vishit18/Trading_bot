"""
Logging configuration for the trading bot.

Sets up a rotating file handler and a console handler. A redaction filter
strips any accidental leakage of API keys / secrets from log records before
they hit the file or stdout.
"""

import logging
import logging.handlers
import os
import re
from pathlib import Path

LOG_DIR = Path(__file__).resolve().parent.parent / "logs"
LOG_FILE = LOG_DIR / "bot.log"

# Patterns we want to scrub if they ever end up in a log message.
_REDACT_PATTERNS = [
    # X-MBX-APIKEY header value
    (re.compile(r"(X-MBX-APIKEY['\"]?\s*[:=]\s*['\"]?)([A-Za-z0-9]{16,})", re.IGNORECASE), r"\1[REDACTED]"),
    # signature query param
    (re.compile(r"(signature=)([A-Fa-f0-9]{16,})"), r"\1[REDACTED]"),
    # api_key / apiKey assignments
    (re.compile(r"(api[_-]?key['\"]?\s*[:=]\s*['\"]?)([A-Za-z0-9]{16,})", re.IGNORECASE), r"\1[REDACTED]"),
    # api_secret / apiSecret assignments
    (re.compile(r"(api[_-]?secret['\"]?\s*[:=]\s*['\"]?)([A-Za-z0-9]{16,})", re.IGNORECASE), r"\1[REDACTED]"),
]


class RedactSecretsFilter(logging.Filter):
    """Scrubs known secret patterns from every log record."""

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            msg = record.getMessage()
        except Exception:
            return True

        for pattern, replacement in _REDACT_PATTERNS:
            msg = pattern.sub(replacement, msg)

        # Also redact the actual key from env if it's loaded — belt and braces.
        live_key = os.getenv("BINANCE_API_KEY")
        live_secret = os.getenv("BINANCE_API_SECRET")
        if live_key and len(live_key) > 8 and live_key in msg:
            msg = msg.replace(live_key, "[REDACTED_API_KEY]")
        if live_secret and len(live_secret) > 8 and live_secret in msg:
            msg = msg.replace(live_secret, "[REDACTED_API_SECRET]")

        # Replace the rendered message; drop args so it isn't re-formatted.
        record.msg = msg
        record.args = ()
        return True


def setup_logging(level: int = logging.INFO) -> logging.Logger:
    """Configure and return the bot's root logger.

    Idempotent — calling twice will not duplicate handlers.
    """
    LOG_DIR.mkdir(parents=True, exist_ok=True)

    logger = logging.getLogger("bot")
    logger.setLevel(level)

    if logger.handlers:
        return logger

    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    # Rotating file: 5 files of 1 MB each is more than enough for this scope.
    file_handler = logging.handlers.RotatingFileHandler(
        LOG_FILE, maxBytes=1_000_000, backupCount=5, encoding="utf-8"
    )
    file_handler.setFormatter(formatter)
    file_handler.addFilter(RedactSecretsFilter())
    logger.addHandler(file_handler)

    # Console handler — same redaction filter, INFO+ only.
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    console_handler.addFilter(RedactSecretsFilter())
    console_handler.setLevel(logging.WARNING)  # quiet console; CLI does its own printing
    logger.addHandler(console_handler)

    logger.propagate = False
    return logger
