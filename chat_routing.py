"""Small, side-effect-free chat routing and session eligibility rules."""
from __future__ import annotations

import re
from typing import Any


def reply_session_is_current(
    session_generation: int, current_generation: int,
    connected: bool, stream_is_live: bool,
) -> bool:
    # Addressed chat is valid whenever the transport and session generation
    # are current. Stream-live state gates proactive/event reactions only.
    return bool(connected and session_generation == current_generation)


def message_mentions_bot(text: str, bot_login: str) -> bool:
    """Match the exact @login token, not a longer username sharing its prefix."""
    login = str(bot_login or "").strip().lstrip("@")
    if not login:
        return False
    return bool(re.search(
        r"(?<![A-Za-z0-9_])@" + re.escape(login) + r"(?![A-Za-z0-9_])",
        str(text or ""), re.IGNORECASE,
    ))


def is_eligible_chat_message(data: Any) -> bool:
    """Ignore synthetic/test and Streamer.bot-internal chat events."""
    if not isinstance(data, dict):
        return False
    metadata = data.get("meta")
    if isinstance(metadata, dict) and (
        metadata.get("isTest") is True or metadata.get("internal") is True
    ):
        return False
    return data.get("isTest") is not True


def reply_target_login(reply: Any) -> str:
    """Return the direct reply target, falling back to the thread root."""
    if not isinstance(reply, dict):
        return ""
    # A thread-root author is not necessarily the direct recipient of this
    # message. When Streamer.bot supplies thread metadata, fail closed rather
    # than treating the root participant as a direct reply target.
    if reply.get("threadUserLogin") or reply.get("thread_user_login"):
        return ""
    return str(
        reply.get("userLogin") or reply.get("parentUserLogin")
        or reply.get("parent_user_login") or ""
    ).strip().casefold()
