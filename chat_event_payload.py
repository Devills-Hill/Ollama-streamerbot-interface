"""Pure extraction of the chat fields carried by Streamer.bot events."""

from __future__ import annotations

from typing import Any


def parse_chat_event_payload(data: dict[str, Any]) -> tuple[str, dict[str, Any], str, str, Any]:
    """Return message text, chatter, normalized login, display name and reply.

    Invalid message/user shapes continue to raise TypeError, matching the
    compatibility runtime's former inline parsing contract.
    """
    message = data.get("message") or {}
    if isinstance(message, str):
        message_text = message
        reply = data.get("reply") or {}
    elif isinstance(message, dict):
        message_text = message.get("text") or message.get("message") or ""
        reply = data.get("reply") or message.get("reply") or {}
    else:
        raise TypeError("chat message field must be text or an object")
    text = str(data.get("text") or message_text or "").strip()
    chatter = data.get("user") or data.get("chatter") or {}
    if not isinstance(chatter, dict):
        raise TypeError("chat user field must be an object")
    login = str(
        chatter.get("login") or chatter.get("userName")
        or data.get("username") or ""
    ).lower()
    display = str(
        chatter.get("name") or chatter.get("displayName")
        or chatter.get("display_name") or login or "Viewer"
    )
    return text, chatter, login, display, reply
