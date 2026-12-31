"""Pure Twitch chat identity normalization for the headless runtime."""

from typing import Any


def normalize_bot_login(value: Any) -> str:
    """Normalize an optional configured bot login without inventing a default."""
    return str(value or "").strip().lstrip("@").casefold()


def normalize_chat_identity(chatter: dict[str, Any], data: dict[str, Any]) -> tuple[str, str]:
    """Return normalized account login and display label from the native Twitch event envelope."""
    raw_login = str(
        chatter.get("userLogin") or chatter.get("login") or data.get("username")
        or chatter.get("userName") or ""
    ).strip()
    login = raw_login.casefold()
    display = str(
        chatter.get("userName") or chatter.get("name") or chatter.get("displayName")
        or chatter.get("display_name") or raw_login or "Viewer"
    ).strip() or raw_login or "Viewer"
    return login, display


def reply_target_login(reply: Any) -> str:
    """Return a normalized login from native Twitch reply metadata."""
    if not isinstance(reply, dict):
        return ""
    return str(
        reply.get("userLogin") or reply.get("parentUserLogin")
        or reply.get("parent_user_login") or ""
    ).strip().casefold()


def resolve_bot_login(configured_login: Any, authenticated_login: Any = None) -> str:
    """Prefer the configured bot login, then use the authenticated bot account identity."""
    return normalize_bot_login(configured_login) or normalize_bot_login(authenticated_login)
