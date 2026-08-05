"""
Structured logger for the Digital Gold AI Assistant.

Every log entry is a JSON line written to stdout, making it easy to
ingest into any log aggregation system (Loki, CloudWatch, etc.).
"""

import json
import logging
import sys
from datetime import datetime, timezone
from typing import Any


# Root logger – configure once at import time
_handler = logging.StreamHandler(sys.stdout)
_handler.setFormatter(logging.Formatter("%(message)s"))

logger = logging.getLogger("gold_assistant")
logger.setLevel(logging.DEBUG)
logger.addHandler(_handler)
logger.propagate = False


def _build_entry(level: str, event: str, **kwargs: Any) -> str:
    entry: dict[str, Any] = {
        "ts": datetime.now(timezone.utc).isoformat(),
        "level": level,
        "event": event,
    }
    entry.update({k: v for k, v in kwargs.items() if v is not None})
    return json.dumps(entry, default=str)


def log_info(event: str, **kwargs: Any) -> None:
    logger.info(_build_entry("INFO", event, **kwargs))


def log_warning(event: str, **kwargs: Any) -> None:
    logger.warning(_build_entry("WARNING", event, **kwargs))


def log_error(event: str, **kwargs: Any) -> None:
    logger.error(_build_entry("ERROR", event, **kwargs))


def log_request(
    user_id: int,
    intent: str,
    message: str,
    reply: str,
    purchase_id: int | None = None,
    sip_id: int | None = None,
    error: str | None = None,
) -> None:
    """Log a complete chat-request lifecycle entry."""
    log_info(
        "chat_request",
        user_id=user_id,
        intent=intent,
        message=message,
        reply=reply,
        purchase_id=purchase_id,
        sip_id=sip_id,
        error=error,
    )
