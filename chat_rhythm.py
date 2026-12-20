"""Anonymous chat-pace aggregation shared by the headless runtime."""
from __future__ import annotations

import math
from collections import deque
from typing import Iterable


CHAT_RHYTHM_WINDOW_SECONDS = 300


def _finite_timestamp(value: object, label: str) -> float:
    if isinstance(value, bool):
        raise ValueError(f"{label} must be a finite timestamp.")
    try:
        result = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"{label} must be a finite timestamp.") from exc
    if not math.isfinite(result):
        raise ValueError(f"{label} must be a finite timestamp.")
    return result


def _recent_timestamps(values: Iterable[float], current: float) -> list[float]:
    recent = []
    for value in values:
        stamp = _finite_timestamp(value, "Activity timestamp")
        age = current - stamp
        if 0 <= age <= CHAT_RHYTHM_WINDOW_SECONDS:
            recent.append(stamp)
    return recent


def append_activity_timestamp(
    timestamps: deque[float], stamp: float,
    window_seconds: float = CHAT_RHYTHM_WINDOW_SECONDS,
) -> None:
    """Append one anonymous timestamp and prune entries outside the rolling window."""
    current = _finite_timestamp(stamp, "Activity timestamp")
    window = _finite_timestamp(window_seconds, "Window duration")
    if window < 0:
        raise ValueError("Window duration cannot be negative.")
    # A delayed event must not move the pruning boundary backwards.
    latest = max((current, *timestamps)) if timestamps else current
    timestamps.append(current)
    cutoff = latest - window
    retained = [
        _finite_timestamp(item, "Stored activity timestamp")
        for item in timestamps
        if _finite_timestamp(item, "Stored activity timestamp") >= cutoff
    ]
    timestamps.clear()
    timestamps.extend(retained)


def build_chat_rhythm_snapshot(
    activity_timestamps: Iterable[float],
    reply_timestamps: Iterable[float],
    now: float,
) -> dict[str, int | str | bool]:
    """Summarise activity windows without retaining message content or identities."""
    current = _finite_timestamp(now, "Snapshot time")
    recent = _recent_timestamps(activity_timestamps, current)
    replies = _recent_timestamps(reply_timestamps, current)
    last_minute = sum(current - stamp <= 60 for stamp in recent)
    last_twenty = sum(current - stamp <= 20 for stamp in recent)
    last_five = len(recent)
    replies_last_30 = sum(current - stamp <= 30 for stamp in replies)
    if last_minute >= 21:
        pace = "very busy"
    elif last_minute >= 9:
        pace = "busy"
    elif last_minute >= 2:
        pace = "steady"
    else:
        pace = "quiet"
    return {
        "pace": pace,
        "messages_last_20_seconds": last_twenty,
        "messages_last_minute": last_minute,
        "messages_last_5_minutes": last_five,
        "conversation_active": last_twenty >= 3 or replies_last_30 >= 2,
        "viewer_replies_last_30_seconds": replies_last_30,
        "viewer_conversation_active": replies_last_30 >= 2,
    }
