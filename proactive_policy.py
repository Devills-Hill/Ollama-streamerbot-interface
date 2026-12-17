"""Pure eligibility policy for optional proactive stream messages."""

from __future__ import annotations


def proactive_eligible(
    enabled: bool,
    connected: bool,
    stream_live: bool,
    quiet_seconds: float,
    quiet_required: int,
    queue_empty: bool,
    reply_busy: bool,
    recent_sends: list[float],
    now: float,
    cooldown: int,
    hourly_cap: int,
    chat_pace: str = "quiet",
    viewer_conversation_active: bool = False,
) -> bool:
    """Return whether a proactive message may be considered right now.

    This policy is intentionally conservative: it never overrides connection,
    live-stream, queue, reply, quiet-period, chat-pace, viewer-conversation,
    cooldown, or hourly-cap guards.
    """
    recent = [stamp for stamp in recent_sends if 0 <= now - stamp < 3600]
    return bool(
        enabled
        and connected
        and stream_live
        and queue_empty
        and not reply_busy
        and quiet_seconds >= max(0, quiet_required)
        and chat_pace not in {"busy", "very busy"}
        and not viewer_conversation_active
        and (not recent or now - recent[-1] >= max(0, cooldown))
        and len(recent) < max(0, hourly_cap)
    )
