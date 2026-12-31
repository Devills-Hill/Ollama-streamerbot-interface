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
    has_thread_root = any(key in reply_data for key in (
        "threadUserLogin", "thread_user_login", "threadUserId", "thread_user_id",
        "threadMessageId", "thread_message_id",
    ))
    if has_thread_root:
        # In a threaded payload userLogin can be the current chatter; only an
        # explicit parent field identifies the message being replied to.
        target = str(
            reply_data.get("parentUserLogin") or reply_data.get("parent_user_login") or ""
        ).strip().casefold()
    else:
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
