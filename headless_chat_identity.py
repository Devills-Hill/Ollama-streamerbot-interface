"""Pure Twitch chat identity normalization for the headless runtime."""

from typing import Any


def normalize_bot_login(value: Any) -> str:
    """Normalize an optional configured bot login without inventing a default."""
    return str(value or "").strip().lstrip("@").casefold()


def normalize_chat_identity(chatter: dict[str, Any], data: dict[str, Any]) -> tuple[str, str]:
    """Return normalized account login and a display label from Streamer.bot fields."""
    login = str(
        chatter.get("login") or chatter.get("userName")
        or data.get("username") or ""
    ).strip().casefold()
    display = str(
        chatter.get("name") or chatter.get("displayName")
        or chatter.get("display_name") or login or "Viewer"
    ).strip() or login or "Viewer"
    return login, display
