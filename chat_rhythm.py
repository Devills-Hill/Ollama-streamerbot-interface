"""Anonymous chat-pace aggregation shared by the headless runtime."""
from __future__ import annotations

from collections import deque
from typing import Iterable


CHAT_RHYTHM_WINDOW_SECONDS = 300


def append_activity_timestamp(
    timestamps: deque[float], stamp: float,
    window_seconds: float = CHAT_RHYTHM_WINDOW_SECONDS,
) -> None:
    """Append one anonymous timestamp and prune entries outside the rolling window."""
    timestamps.append(float(stamp))
    cutoff = float(stamp) - max(0.0, float(window_seconds))
    while timestamps and timestamps[0] < cutoff:
        timestamps.popleft()


def build_chat_rhythm_snapshot(
    activity_timestamps: Iterable[float],
    reply_timestamps: Iterable[float],
    now: float,
) -> dict[str, int | str | bool]:
    """Summarise activity windows without retaining message content or identities."""
    current = float(now)
    recent = [float(stamp) for stamp in activity_timestamps if 0 <= current - float(stamp) <= 300]
    replies = [float(stamp) for stamp in reply_timestamps if 0 <= current - float(stamp) <= 300]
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
