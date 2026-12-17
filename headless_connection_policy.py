"""Pure connection-status transition decisions for the headless runtime."""


def evaluate_connection_status(status: str, currently_connected: bool) -> dict[str, bool]:
    """Describe connection and session effects without mutating runtime state."""
    normalized = str(status or "")
    connected = normalized == "Connected"
    reconnecting = normalized.casefold().startswith("reconnecting")
    disconnected = bool(currently_connected) and not connected
    return {
        "connected": connected,
        "reconnecting": reconnecting,
        "disconnected": disconnected,
        "invalidate_session": bool(disconnected or reconnecting),
    }
