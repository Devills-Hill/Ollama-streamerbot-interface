"""Pure chat payload interpretation for the Docker headless runtime."""

from typing import Any


def parse_chat_payload(data: dict[str, Any]) -> tuple[str, Any, Any]:
    """Return normalized message text, reply metadata and chatter payload.

    Preserve the Streamer.bot field fallback order; validation and all runtime
    side effects remain the responsibility of the event consumer.
    """
    message = data.get("message") or {}
    if isinstance(message, dict):
        text = str(message.get("text") or message.get("message") or data.get("text") or "").strip()
        reply = data.get("reply") or message.get("reply") or {}
    else:
        text = str(data.get("text") or message or "").strip()
        reply = data.get("reply") or {}
    chatter = data.get("user") or data.get("chatter") or {}
    return text, reply, chatter
