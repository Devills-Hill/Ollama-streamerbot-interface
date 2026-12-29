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
        r"(?<![A-Za-z0-9_@])@" + re.escape(login) + r"(?![A-Za-z0-9_])",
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
    """Return only an explicit direct reply target; never infer one from a thread root."""
    if not isinstance(reply, dict):
        return ""
    # The direct recipient takes precedence. A thread-root author is not
    # necessarily the recipient, so root metadata is never a fallback.
    return str(
        reply.get("userLogin") or reply.get("parentUserLogin")
        or reply.get("parent_user_login") or ""
    ).strip().casefold()

def message_fragments_mention_bot(fragments: Any, bot_login: str) -> bool:
    """Match Twitch's typed mention fragments, even when rendered text omits @login."""
    login = str(bot_login or "").strip().lstrip("@").casefold()
    if not login or not isinstance(fragments, list):
        return False
    for fragment in fragments:
        if not isinstance(fragment, dict) or fragment.get("type") != "mention":
            continue
        mentioned_login = fragment.get("user_login") or fragment.get("userLogin")
        if isinstance(mentioned_login, str) and mentioned_login.strip().lstrip("@").casefold() == login:
            return True
        fragment_text = fragment.get("text")
        if isinstance(fragment_text, str) and fragment_text.strip().casefold() == "@" + login:
            return True
    return False
