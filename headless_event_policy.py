"""Pure event-route and reaction guidance policies for the Docker headless runtime."""

import re
from typing import Any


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


def event_context_from_data(data: dict | None, event_type: str = "") -> str:
    """Extract bounded descriptive facts; explicitly separate moderation target and actor."""
    import re

    if not isinstance(data, dict):
        return "No additional event details were supplied."
    allowed = {
        "username", "user", "displayname", "login", "name", "viewer", "raider",
        "userlogin", "userdisplayname", "frombroadcaster", "frombroadcasterusername", "frombroadcasterdisplayname",
        "tobroadcaster", "tobroadcasterusername", "tobroadcasterdisplayname",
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

    def clean_value(value: object) -> str:
        clean = " ".join(str(value).split())
        clean = re.sub(r"https?://\S+|www\.\S+", "[link]", clean, flags=re.IGNORECASE)
        clean = re.sub(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}", "[email]", clean)
        return clean[:100]

    # Streamer.bot documents WatchStreak's subject and channel as separate
    # objects. Never let a broadcaster alias become the streak owner.
    normalized_event_name = re.sub(r"[^a-z0-9]", "", str(event_type).casefold())
    if normalized_event_name == "watchstreak":
        def identity_label(value: object) -> str:
            if not isinstance(value, dict):
                return ""
            login = clean_value(value.get("login")) if isinstance(value.get("login"), str) else ""
            display = clean_value(value.get("name")) if isinstance(value.get("name"), str) else ""
            if login and display and login.casefold() != display.casefold():
                return f"{display} (login: {login})"
            return login or display

        subject = identity_label(data.get("user"))
        broadcaster = identity_label(data.get("broadcaster"))
        details = [
            "EVENT SUBJECT (viewer who achieved the watch streak)=" + (subject or "unknown; Streamer.bot supplied no usable data.user identity"),
            "CHANNEL BROADCASTER (not the streak subject)=" + (broadcaster or "unknown"),
        ]
        streak = data.get("streakCount")
        if isinstance(streak, int) and not isinstance(streak, bool) and streak >= 0:
            details.append(f"WATCH STREAK COUNT={streak}")
        points = data.get("channelPointsAwarded")
        if isinstance(points, int) and not isinstance(points, bool) and points >= 0:
            details.append(f"CHANNEL POINTS AWARDED={points}")
        return "; ".join(details)[:700]

    # Twitch community event schemas assign different semantic roles to
    # similarly named objects. Resolve those roles before generic flattening.
    twitch_roles = {
        "follow": (("FOLLOWER", "targetUser"),),
        "cheer": (("CHEERER", "user"),),
        "sub": (("SUBSCRIBER", "user"),),
        "resub": (("SUBSCRIBER", "user"), ("GIFT GIVER", "gifter")),
        "giftsub": (("GIFT GIVER", "user"), ("GIFT RECIPIENT", "recipient")),
        "giftbomb": (("GIFT GIVER", "user"),),
        "rewardredemption": (("REWARD REDEEMER", "user"),),
        "automaticrewardredemption": (("REWARD REDEEMER", "user"),),
        "raid": (("RAIDER", "raider"),),
        "raidstart": (("RAID DESTINATION CHANNEL", "targetUser"),),
        "raidsend": (("RAID DESTINATION CHANNEL", "targetUser"),),
        "userbanned": (("BANNED USER", "targetUser"), ("MODERATOR/ACTOR", "moderator")),
        "usertimedout": (("TIMED-OUT USER", "targetUser"), ("MODERATOR/ACTOR", "moderator")),
        "userunbanned": (("UNBANNED USER", "targetUser"), ("MODERATOR/ACTOR", "moderator")),
        "useruntimedout": (("UNTIMED-OUT USER", "targetUser"), ("MODERATOR/ACTOR", "moderator")),
        "warneduser": (("WARNED USER", "user"), ("MODERATOR/ACTOR", "moderator")),
        "warningacknowledged": (("USER ACKNOWLEDGING WARNING", "user"),),
        "unbanrequestcreated": (("UNBAN REQUESTER", "user"),),
        "unbanrequestapproved": (("UNBAN REQUESTER", "user"), ("MODERATOR/DECISION MAKER", "moderator")),
        "unbanrequestdenied": (("UNBAN REQUESTER", "user"), ("MODERATOR/DECISION MAKER", "moderator")),
    }
    if normalized_event_name in twitch_roles:
        def role_identity(value: object) -> str:
            if not isinstance(value, dict):
                return ""
            login = clean_value(value.get("login")) if isinstance(value.get("login"), str) else ""
            display = clean_value(value.get("name")) if isinstance(value.get("name"), str) else ""
            if login and display and login.casefold() != display.casefold():
                return f"{display} (login: {login})"
            return login or display

        role_details = []
        for label, field in twitch_roles[normalized_event_name]:
            identity = role_identity(data.get(field))
            role_details.append(f"{label}={identity or 'unknown; no usable data.' + field + ' identity'}")
        broadcaster = role_identity(data.get("broadcaster"))
        if "broadcaster" in data:
            role_details.append(f"CHANNEL BROADCASTER (context, not the event actor)={broadcaster or 'unknown'}")
        if normalized_event_name == "giftbomb":
            recipients = data.get("recipients")
            if isinstance(recipients, list):
                names = [role_identity(item) for item in recipients[:10]]
                names = [name for name in names if name]
                role_details.append("GIFT RECIPIENTS=" + (", ".join(names) if names else "unknown"))
        numeric_fields = {
            "usertimedout": (("TIMEOUT DURATION SECONDS", "duration"),),
            "cheer": (("BITS", "bits"),),
            "sub": (("SUBSCRIPTION DURATION MONTHS", "durationMonths"),),
            "resub": (("SUBSCRIPTION CUMULATIVE MONTHS", "cumulativeMonths"), ("SUBSCRIPTION STREAK MONTHS", "streakMonths")),
            "giftbomb": (("GIFT SUBSCRIPTION COUNT", "total"),),
            "raid": (("RAID VIEWER COUNT", "viewers"),),
            "raidstart": (("RAID VIEWER COUNT", "viewers"),),
            "raidsend": (("RAID VIEWER COUNT", "viewers"),),
        }
        for label, field in numeric_fields.get(normalized_event_name, ()):
            value = data.get(field)
            if isinstance(value, int) and not isinstance(value, bool) and value >= 0:
                role_details.append(f"{label}={value}")
        if normalized_event_name in {"sub", "resub", "giftsub", "giftbomb"}:
            tier = data.get("subTier")
            if isinstance(tier, str) and tier.strip():
                role_details.append(f"SUBSCRIPTION TIER={clean_value(tier)}")
        if normalized_event_name == "rewardredemption":
            reward = data.get("reward")
            if isinstance(reward, dict):
                title = reward.get("title")
                if isinstance(title, str) and title.strip():
                    role_details.append(f"REDEEMED REWARD={clean_value(title)}")
            user_input = data.get("userInput")
            if isinstance(user_input, str) and user_input.strip():
                role_details.append(f"REWARD USER INPUT={clean_value(user_input)}")
        if normalized_event_name in {"userbanned", "usertimedout", "warneduser", "warningacknowledged"}:
            reason = data.get("reason")
            if isinstance(reason, str) and reason.strip():
                role_details.append(f"MODERATION REASON={clean_value(reason)}")
        if normalized_event_name == "unbanrequestcreated":
            request_text = data.get("text")
            if isinstance(request_text, str) and request_text.strip():
                role_details.append(f"UNBAN REQUEST MESSAGE={clean_value(request_text)}")
        if normalized_event_name in {"unbanrequestapproved", "unbanrequestdenied"}:
            request_message = data.get("message")
            if isinstance(request_message, str) and request_message.strip():
                role_details.append(f"UNBAN REQUEST MESSAGE={clean_value(request_message)}")
        if normalized_event_name == "resub" and data.get("isGift") is True:
            role_details.append("SUBSCRIPTION IS A GIFT=true; subscriber and gifter remain separate roles")
        return "; ".join(role_details)[:700]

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
                    clean = clean_value(value)
                    if clean:
                        values.append(f"{str(key)[:32]}={clean}")
                elif isinstance(value, dict):
                    visit(value, depth + 1)
        elif isinstance(item, list):
            for value in item[:5]:
                visit(value, depth + 1)

    visit(data)
    details = "; ".join(values)[:700] if values else "No additional event details were supplied."
    event_name = re.sub(r"[^a-z0-9]", "", str(event_type).casefold())
    if any(token in event_name for token in ("ban", "timeout", "unban", "moderation")):
        def find_value(keys: tuple[str, ...]) -> str:
            # Search each alias across the complete bounded payload in priority
            # order, so an earlier generic userName cannot beat targetUserName.
            for alias in keys:
                wanted = re.sub(r"[^a-z0-9]", "", alias.casefold())
                found = ""
                def search(item: object, depth: int = 0) -> None:
                    nonlocal found
                    if found or depth > 2:
                        return
                    if isinstance(item, dict):
                        for key, value in item.items():
                            normalized = re.sub(r"[^a-z0-9]", "", str(key).casefold())
                            if normalized == wanted and isinstance(value, (str, int)) and not isinstance(value, bool):
                                candidate = clean_value(value)
                                if candidate:
                                    found = candidate
                                    return
                            if isinstance(value, (dict, list)):
                                search(value, depth + 1)
                    elif isinstance(item, list):
                        for value in item[:5]:
                            search(value, depth + 1)
                search(data)
                if found:
                    return found
            return ""

        target = find_value((
            "bannedUserName", "bannedUsername", "targetUserName", "targetUsername",
            "targetLogin", "targetDisplayName", "userName", "username", "userDisplayName",
            "userLogin", "user",
        ))
        actor = find_value((
            "moderatorName", "moderatorUsername", "moderatorLogin", "actorName",
            "performedBy", "broadcasterName", "fromBroadcasterUsername",
        ))
        if target:
            details += f"; MODERATION TARGET (person the action applies to)={target}"
        if actor:
            details += f"; MODERATOR/ACTOR (person who performed the action; NOT the target)={actor}"
        if not target:
            details += "; MODERATION TARGET=not identified in supplied fields; do not guess from the moderator/actor"
    return details[:1000]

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


def stable_event_key(
    source: str, event_type: str, data: dict, timestamp: object = None,
) -> str | None:
    """Build a bounded duplicate key from a provider ID or the exact event envelope identity."""
    import hashlib
    import json
    import math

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
    identity_prefix = f"{str(source or '').casefold()}|{str(event_type or '').casefold()}|"
    if stable_id:
        identity = identity_prefix + "id:" + stable_id
    else:
        # Streamer.bot does not guarantee a unique ID on every event family.
        # Its event envelope timestamp is the best fallback: combine it with a
        # canonical payload fingerprint so distinct same-time events remain distinct.
        if isinstance(timestamp, bool) or not isinstance(timestamp, (str, int, float)):
            return None
        timestamp_text = str(timestamp).strip()
        if not timestamp_text or len(timestamp_text) > 128:
            return None
        if isinstance(timestamp, float) and not math.isfinite(timestamp):
            return None
        try:
            payload = json.dumps(
                data, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                allow_nan=False,
            )
        except (TypeError, ValueError, OverflowError):
            return None
        if len(payload) > 65536:
            return None
        identity = identity_prefix + "envelope:" + timestamp_text + "|" + payload
    return hashlib.sha256(identity.encode("utf-8")).hexdigest()



def event_reaction_cooldown_key(source: str, event_type: str) -> str:
    """Return an independent cooldown identity for this exact source/event pair."""
    return f"{str(source or '').casefold()}/{str(event_type or '').casefold()}"


def event_reaction_cooldown_seconds(
    settings: dict, source: str, event_type: str,
) -> int:
    """Read one event's configured cooldown; malformed values safely mean zero."""
    import json

    configured = settings.get("event_reaction_cooldowns_json", "{}")
    try:
        cooldowns = json.loads(configured) if isinstance(configured, str) else configured
    except (TypeError, ValueError):
        return 0
    if not isinstance(cooldowns, dict):
        return 0
    source_key = next((
        key for key in cooldowns
        if isinstance(key, str) and key.casefold() == str(source or "").casefold()
    ), None)
    source_values = cooldowns.get(source_key, {}) if source_key else {}
    if not isinstance(source_values, dict):
        return 0
    event_key = next((
        key for key in source_values
        if isinstance(key, str) and key.casefold() == str(event_type or "").casefold()
    ), None)
    raw = source_values.get(event_key, 0) if event_key else 0
    if isinstance(raw, bool):
        return 0
    if isinstance(raw, int):
        value = raw
    elif isinstance(raw, str) and raw.strip().isdigit():
        value = int(raw.strip())
    else:
        return 0
    return value if 0 <= value <= 86400 else 0


def _raid_identity(data: Any, aliases: set[str]) -> str:
    """Find a bounded broadcaster identity in a nested Streamer.bot event payload."""
    if isinstance(data, dict):
        for key, value in data.items():
            normalized = re.sub(r"[^a-z0-9]", "", str(key).casefold())
            if normalized in aliases:
                if isinstance(value, dict):
                    nested = _raid_identity(value, {"username", "displayname", "login", "name"})
                    if nested:
                        return nested
                elif isinstance(value, (str, int)) and not isinstance(value, bool):
                    identity = str(value).strip().lstrip("@")
                    if identity:
                        return identity[:100]
        for value in data.values():
            if isinstance(value, (dict, list)):
                identity = _raid_identity(value, aliases)
                if identity:
                    return identity
    elif isinstance(data, list):
        for value in data[:10]:
            identity = _raid_identity(value, aliases)
            if identity:
                return identity
    return ""


def event_reaction_guidance(
    source: str, event_type: str, event_data: dict | None = None,
    channel_login: str = "",
) -> str:
    """Return contextual instructions, resolving raid direction before describing it."""
    name = re.sub(r"[^a-z0-9]", "", str(event_type or "").casefold())
    readable = re.sub(r"([a-z0-9])([A-Z])", lambda match: match.group(1) + " " + match.group(2), str(event_type or "event"))
    readable = re.sub(r"[_-]+", " ", readable).strip().lower() or "event"
    category = str(source or "Streamer.bot")[:40]
    if "follow" in name:
        return "For this " + category + " follow event, welcome the follower by supplied display name and make it personal."
    if any(x in name for x in ("resub", "renew")):
        return "For this " + category + " renewal event, thank the returning subscriber by name and mention only supplied tenure/streak details."
    if any(x in name for x in ("giftsub", "giftbomb", "massgift")):
        return "For this " + category + " gift event, thank the gift-giver (not the recipient) and use only supplied gift details."
    if any(x in name for x in ("subscription", "subscribe", "newsub", "subscribed", "sub")):
        return "For this " + category + " subscription event, thank or welcome the subscriber by name; do not assume paid, gifted, or renewed status."
    if "raid" in name:
        sender = _raid_identity(event_data, {"frombroadcaster", "frombroadcasterusername", "frombroadcasterdisplayname"})
        destination = _raid_identity(event_data, {"tobroadcaster", "tobroadcasterusername", "tobroadcasterdisplayname"})
        owner = str(channel_login or "").strip().lstrip("@").casefold()
        sender_login = sender.casefold()
        destination_login = destination.casefold()
        if name.startswith("raidstarted") or name.startswith("raidstart") or (
            sender_login and destination_login and owner
            and sender_login == owner and destination_login != owner
        ):
            return (
                "This is an OUTGOING raid: this channel is sending its community to "
                + (destination if destination else "another channel")
                + ". Describe the channel as starting/sending a raid; do NOT welcome an incoming raid, "
                "do NOT say this channel was raided, and do NOT thank the destination as a raider. "
                "Use only supplied viewer count."
            )
        if sender_login and destination_login and owner and destination_login == owner and sender_login != owner:
            return (
                "This is an INCOMING raid from " + sender + " to this channel. Welcome the incoming "
                "community and thank the raider; do NOT describe this channel as sending a raid. "
                "Use only supplied viewer count."
            )
        return (
            "Raid direction is UNKNOWN from the supplied event metadata. Do NOT assume this channel "
            "was raided or that it sent a raid. Describe only the neutral raid activity supported by "
            "the supplied details; do not invent a raider, destination, or direction."
        )
    if any(x in name for x in ("cheer", "bits")):
        return "For this " + category + " cheer event, thank the chatter and acknowledge only the supplied Bits amount."
    if any(x in name for x in ("superchat", "supersticker", "donation", "donordrive", "kofi", "tip", "patreon", "fourthwall", "streamlabs", "tipeee", "treatstream")):
        return "For this " + category + " support event, thank the identified sender and mention amount/currency only when supplied."
    if any(x in name for x in ("reward", "redeem", "channelpoint")):
        return "For this " + category + " reward event, acknowledge the redeemer and supplied reward; fulfil a request only when clear and safe."
    if "hypetrain" in name:
        return "For this " + category + " Hype Train event, celebrate collective participation and supplied progress, not an invented individual."
    if any(x in name for x in ("poll", "prediction", "goal")):
        return "For this " + category + " " + readable + " event, acknowledge supplied status/results and invite participation without guessing."
    if any(x in name for x in ("streamonline", "streamstarted", "streamingstarted", "livestart")):
        return "For this " + category + " start event, give the room a concise in-character welcome."
    if any(x in name for x in ("streamoffline", "streamstopped", "streamingstopped", "livestop")):
        return "For this " + category + " stop event, give the room a brief warm sign-off."
    if any(x in name for x in ("adbreak", "commercial", "adstarted")):
        return "For this " + category + " ad event, at most make a brief dry aside; do not praise ads or pressure viewers."
    if any(x in name for x in ("scene", "recording", "sourcevisibility", "obs")):
        return "For this " + category + " production event (" + readable + "), use supplied names/status only; never claim to see visuals."
    if any(x in name for x in ("ban", "timeout", "unban", "moderation", "delete")):
        return "For this " + category + " moderation event (" + readable + "), remain neutral, protect deleted/private content, and do not shame or speculate."
    if any(x in name for x in ("whisper", "directmessage", "private")):
        return "For this " + category + " private-message event, never repeat private content in public chat."
    if any(x in name for x in ("chat", "message")):
        return "For this " + category + " message event, do not duplicate normal chat replies or expose private/deleted content."
    if any(x in name for x in ("error", "fail", "disconnect", "connect")):
        return "For this " + category + " status event (" + readable + "), report only supplied state and never claim recovery until confirmed."
    if "command" in name:
        return "For this " + category + " command event, acknowledge its actual purpose and supplied arguments without exposing internal commands or secrets."
    return (
        "For this " + category + " event (" + readable + "), infer its purpose only from the event name and payload, "
        "then create a brief relevant in-character acknowledgement. Use supplied names and values only; never invent "
        "a person, amount, action, result, or visual detail. Stay silent if a public reaction would be inappropriate."
    )

