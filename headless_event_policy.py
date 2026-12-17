"""Pure event-route classification for the Docker headless runtime."""


def classify_event_route(
    source: str, event_type: str, data: dict, offline_mode: bool,
) -> str:
    """Classify an accepted event without mutating runtime or session state."""
    event_name = (str(source or "") + "." + str(event_type or "")).casefold()
    if offline_mode and ("streamonline" in event_name or "streamoffline" in event_name):
        return "offline_lifecycle"
    if "streamonline" in event_name:
        return "online"
    if "streamoffline" in event_name or str(data.get("type", "")).casefold() == "offline":
        return "offline"
    if "chatmessage" in event_name:
        return "chat"
    return "event"
