"""Pure event identity, category and bounded aggregation policies."""

from __future__ import annotations

import hashlib
import json
import re
from typing import Any


def parse_event_reaction_categories(raw: str) -> list[str]:
    if not isinstance(raw, str) or len(raw.encode("utf-8", errors="replace")) > 4096:
        raise ValueError("Event reaction categories must be a JSON list of at most 32 entries.")
    try:
        values = json.loads(raw)
    except (json.JSONDecodeError, TypeError) as exc:
        raise ValueError(f"Event reaction categories must be valid JSON: {exc}") from exc
    allowed = {"community", "stream", "obs", "milestone"}
    if not isinstance(values, list) or len(values) > 32 or any(
        not isinstance(value, str) or value not in allowed for value in values
    ):
        raise ValueError(
            "Event reaction categories must be a JSON list selected from community, stream, obs, milestone."
        )
    return list(dict.fromkeys(values))


def increment_event_type_count(
    counts: dict[str, int], source: str, event_type: str, limit: int = 32,
) -> dict[str, int]:
    """Return bounded counts keyed only by sanitized Streamer.bot source/event names."""
    if not isinstance(limit, int) or isinstance(limit, bool) or limit < 1:
        raise ValueError("Event type count limit must be a positive integer.")
    if not isinstance(counts, dict) or len(counts) > min(limit, 256):
        raise ValueError("Existing event type counts must be a bounded dictionary.")
    for existing_key, existing_count in counts.items():
        if (
            not isinstance(existing_key, str) or len(existing_key) > 80
            or type(existing_count) is not int or existing_count < 0
            or existing_count > 2_147_483_647
        ):
            raise ValueError("Existing event type counts contain an invalid entry.")
    if source is not None and not isinstance(source, str):
        raise ValueError("Event source must be text.")
    if event_type is not None and not isinstance(event_type, str):
        raise ValueError("Event type must be text.")
    source_text = (source if source else "unknown")[:256]
    event_text = (event_type or "")[:256]
    # Treat escaped control notation as the control itself, not as a
    # meaningful trailing letter after punctuation has been stripped.
    source_text = re.sub(r"\\\\[nrt]", "", source_text)
    event_text = re.sub(r"\\\\[nrt]", "", event_text)
    safe_source = re.sub(r"[^a-zA-Z0-9_-]", "", source_text)[:24].casefold()
    safe_type = re.sub(r"[^a-zA-Z0-9_-]", "", event_text)[:48]
    if not safe_type:
        return dict(counts)
    key = f"{safe_source or 'unknown'}/{safe_type}"
    updated = dict(counts)
    if key in updated:
        updated[key] = min(updated[key] + 1, 2_147_483_647)
    elif len(updated) < limit:
        updated[key] = 1
    return updated


def stable_event_key(normalized: Any) -> str | None:
    """Return a key only when Streamer.bot supplies an explicit stable event/message ID."""
    data = getattr(normalized, "data", None)
    source_value = getattr(normalized, "source", None)
    event_value = getattr(normalized, "event_type", None)
    if not isinstance(data, dict) or not isinstance(source_value, str) or not isinstance(event_value, str):
        return None
    message = data.get("message")
    candidates = [
        data.get("eventId"), data.get("event_id"), data.get("messageId"),
        data.get("message_id"), data.get("id"),
    ]
    if isinstance(message, dict):
        candidates.extend((message.get("id"), message.get("messageId"), message.get("message_id")))
    stable_id = ""
    for value in candidates:
        if isinstance(value, str):
            if len(value) > 256:
                continue
            candidate = value.strip()
        elif type(value) is int and value.bit_length() <= 1024:
            candidate = str(value)
        else:
            continue
        if candidate:
            stable_id = candidate
            break
    if not stable_id:
        return None
    source = str(normalized.source).lower()[:128]
    event_type = str(normalized.event_type).lower()[:128]
    identity = f"{source}|{event_type}|{stable_id}"
    return hashlib.sha256(identity.encode("utf-8")).hexdigest()
