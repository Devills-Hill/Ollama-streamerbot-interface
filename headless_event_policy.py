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


def event_category(event_type: str) -> str:
    """Map an event name to a bounded, non-sensitive reaction category."""
    import re

    name = re.sub(r"[_\-\s]", "", str(event_type or "").casefold())
    if any(token in name for token in ("hypetrain", "goal", "poll", "prediction", "milestone")):
        return "milestone"
    if any(token in name for token in ("scenechange", "sourcevisibility", "recordingstart", "recordingstop")):
        return "obs"
    if any(token in name for token in (
        "streamonline", "streamoffline", "streamupdate", "broadcastupdate",
        "adbreak", "commercial", "streamtitle", "gamechanged",
    )):
        return "stream"
    if any(token in name for token in (
        "follow", "cheer", "sub", "resub", "giftsub", "giftbomb", "raid",
        "rewardredemption", "shoutout", "channelpoint",
    )):
        return "community"
    return "other"


def event_context_from_data(data: dict | None) -> str:
    """Extract bounded descriptive facts; never pass raw event payloads to the model."""
    import re

    if not isinstance(data, dict):
        return "No additional event details were supplied."
    allowed = {
        "username", "user", "displayname", "login", "name", "viewer", "raider",
        "userlogin", "userdisplayname", "frombroadcaster", "frombroadcasterusername",
        "gifter", "giftername", "recipient", "recipientname", "receiver", "receivername",
        "amount", "bits", "months", "streakmonths", "cumulativemonths", "tier",
        "subplan", "subscriptiontier", "giftcount", "viewers", "raidviewercount",
        "rewardname", "rewardtitle", "reward", "goal", "current", "target", "poll",
        "prediction", "title", "duration", "scenename", "scene_name", "currentscene",
        "source", "sourcename", "eventname", "gamename", "game", "streamtitle",
        "count", "viewercount", "message", "resubmessage", "text", "announcement",
        "description", "donation", "currency", "total",
    }
    values: list[str] = []

    def visit(item, depth: int = 0) -> None:
        if depth > 2 or len(values) >= 12:
            return
        if isinstance(item, dict):
            for key, value in item.items():
                normalized = re.sub(r"[^a-z0-9]", "", str(key).casefold())
                if normalized not in allowed:
                    if isinstance(value, dict):
                        visit(value, depth + 1)
                    elif isinstance(value, list):
                        for nested in value[:5]:
                            if isinstance(nested, (dict, list)):
                                visit(nested, depth + 1)
                    continue
                if isinstance(value, (str, int, float)) and not isinstance(value, bool):
                    clean = " ".join(str(value).split())
                    clean = re.sub(r"https?://\S+|www\.\S+", "[link]", clean, flags=re.IGNORECASE)
                    clean = re.sub(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}", "[email]", clean)
                    if clean:
                        values.append(f"{str(key)[:32]}={clean[:100]}")
                elif isinstance(value, dict):
                    visit(value, depth + 1)
        elif isinstance(item, list):
            for value in item[:5]:
                visit(value, depth + 1)

    visit(data)
    return "; ".join(values)[:700] if values else "No additional event details were supplied."


def scene_name_from_event(data: dict) -> str:
    """Extract a bounded scene label from common OBS event payload shapes."""
    candidates = [
        data.get("sceneName"), data.get("scene_name"), data.get("currentScene"),
        data.get("current_scene"), data.get("scene"),
    ]
    for key in ("scene", "currentScene", "current_scene", "eventData"):
        nested = data.get(key)
        if isinstance(nested, dict):
            candidates.extend((nested.get("name"), nested.get("sceneName"), nested.get("scene_name")))
    for value in candidates:
        if isinstance(value, str):
            clean = " ".join(value.split())
            if clean and len(clean) <= 100 and not any(ord(ch) < 32 for ch in clean):
                return clean
    return ""


def stable_event_key(source: str, event_type: str, data: dict) -> str | None:
    """Hash only explicit provider event/message IDs; never infer identity from text."""
    import hashlib

    message = data.get("message")
    candidates = [
        data.get("eventId"), data.get("event_id"), data.get("messageId"),
        data.get("message_id"), data.get("id"),
    ]
    if isinstance(message, dict):
        candidates.extend((
            message.get("id"), message.get("messageId"), message.get("message_id"),
        ))
    stable_id = next((
        str(value).strip() for value in candidates
        if isinstance(value, (str, int)) and not isinstance(value, bool)
        and str(value).strip() and len(str(value).strip()) <= 256
    ), "")
    if not stable_id:
        return None
    identity = f"{str(source or '').casefold()}|{str(event_type or '').casefold()}|{stable_id}"
    return hashlib.sha256(identity.encode("utf-8")).hexdigest()
