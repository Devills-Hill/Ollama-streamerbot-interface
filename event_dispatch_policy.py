"""Pure routing decisions for incoming Streamer.bot events."""

from __future__ import annotations

from typing import Any


def classify_incoming_event(source: str, event_type: str, data: dict[str, Any]) -> str:
    """Classify an event before stateful dispatch and deduplication.

    Returns one of: ignore, offline, online, chat, event.
    """
    metadata = data.get("meta")
    if (
        data.get("isTest") is True
        or (isinstance(metadata, dict) and metadata.get("isTest") is True)
    ):
        return "ignore"
    event_name = f"{source}.{event_type}".casefold()
    if "streamoffline" in event_name or str(data.get("type", "")).casefold() == "offline":
        return "offline"
    if "streamonline" in event_name:
        return "online"
    if "chatmessage" in event_name:
        return "chat"
    return "event"
