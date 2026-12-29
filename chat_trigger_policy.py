"""Pure addressed-chat trigger decisions, separate from queue orchestration."""
from __future__ import annotations

from typing import Any

from chat_routing import message_mentions_bot, message_fragments_mention_bot, reply_target_login


def evaluate_chat_trigger(
    text: str, bot_login: str, reply: Any, message_fragments: Any = None,
) -> dict[str, Any]:
    """Describe mention/reply routing without touching runtime state or queues."""
    bot = str(bot_login or "").strip().lstrip("@").lower()
    reply_data = reply if isinstance(reply, dict) else {}
    target = reply_target_login(reply_data)
    mentioned = message_mentions_bot(text, bot) or message_fragments_mention_bot(message_fragments, bot)
    is_reply_to_bot = bool(bot and target == bot)
    is_reply_to_viewer = bool(target and target != bot)
    return {
        "mentioned": mentioned,
        "reply_login": target,
        "is_reply_to_bot": is_reply_to_bot,
        "is_reply_to_viewer": is_reply_to_viewer,
        "should_trigger": bool(mentioned or is_reply_to_bot),
    }
