"""Twitch EventSub WebSocket protocol and chat subscription boundary.

The module is transport-independent at its parsing boundary so fixtures can
exercise Twitch frames without a live socket or account authorization.
"""
from __future__ import annotations

import copy
import hashlib
import json
import math
import os
import re
import stat
import tempfile
import unicodedata
from pathlib import Path
from collections import OrderedDict
from datetime import datetime, timezone
import threading
import time
from typing import Any, Callable
from urllib.parse import urlsplit

import requests

from provider_contracts import EventAdmissionOutcome, NormalizedEvent
from twitch_http import read_bounded_json
from twitch_user_oauth import TwitchUserOAuthTransientError

EVENTSUB_URL = "wss://eventsub.wss.twitch.tv/ws"
EVENTSUB_CONNECT_TIMEOUT_SECONDS = 10.0
EVENTSUB_READ_TIMEOUT_SECONDS = 0.25
SUBSCRIPTIONS_URL = "https://api.twitch.tv/helix/eventsub/subscriptions"
CHAT_MESSAGE_TYPE = "channel.chat.message"
CHAT_MESSAGE_VERSION = "1"
CHAT_NOTIFICATION_TYPE = "channel.chat.notification"
CHAT_NOTIFICATION_VERSION = "1"
STREAM_ONLINE_TYPE = "stream.online"
STREAM_OFFLINE_TYPE = "stream.offline"
STREAM_EVENT_TYPES = {STREAM_ONLINE_TYPE, STREAM_OFFLINE_TYPE}
FOLLOW_EVENT_TYPE = "channel.follow"
FOLLOW_EVENT_VERSION = "2"
REWARD_REDEMPTION_TYPE = "channel.channel_points_custom_reward_redemption.add"
REWARD_REDEMPTION_UPDATE_TYPE = "channel.channel_points_custom_reward_redemption.update"
RAID_EVENT_TYPE = "channel.raid"
RAID_EVENT_VERSION = "1"
CHEER_EVENT_TYPE = "channel.cheer"
CHEER_EVENT_VERSION = "1"
HYPE_TRAIN_EVENT_TYPES = {"channel.hype_train.begin", "channel.hype_train.progress", "channel.hype_train.end"}
HYPE_TRAIN_EVENT_VERSION = "2"
POLL_EVENT_TYPES = {"channel.poll.begin", "channel.poll.progress", "channel.poll.end"}
POLL_EVENT_VERSION = "1"
PREDICTION_EVENT_TYPES = {"channel.prediction.begin", "channel.prediction.progress", "channel.prediction.lock", "channel.prediction.end"}
PREDICTION_EVENT_VERSION = "1"
GOAL_EVENT_TYPES = {"channel.goal.begin", "channel.goal.progress", "channel.goal.end"}
GOAL_EVENT_VERSION = "1"
CHARITY_EVENT_TYPES = {"channel.charity_campaign.start", "channel.charity_campaign.progress", "channel.charity_campaign.stop", "channel.charity_campaign.donate"}
CHARITY_EVENT_VERSION = "1"
CHANNEL_UPDATE_TYPE = "channel.update"
CHANNEL_UPDATE_VERSION = "2"
STREAM_MARKER_TYPE = "channel.stream_marker"
STREAM_MARKER_VERSION = "1"

# Keep initial setup, revocation handling and in-session recovery on one
# authoritative family inventory so capability health cannot drift by path.
BROADCASTER_EVENTSUB_HEALTH_FAMILIES = (
    "chat_notifications", "stream_lifecycle", "follows", "raids",
    "reward_redemptions", "channel_subscriptions", "channel_updates",
    "ad_breaks", "moderation", "chat_settings", "moderator_roles", "vips",
    "shield_mode", "suspicious_users", "unban_requests", "warnings",
    "chat_clears", "chat_message_delete", "chat_message_moderation",
    "cheers", "hype_train", "polls", "predictions", "goals", "charity",
    "shared_chat", "shoutouts", "guest_star", "automod_messages",
)

GUEST_STAR_EVENT_TYPES = {
    "channel.guest_star_session.begin",
    "channel.guest_star_session.end", "channel.guest_star_guest.update",
    "channel.guest_star_settings.update",
}
GUEST_STAR_EVENT_VERSION = "beta"


SHOUTOUT_EVENT_TYPES = {"channel.shoutout.create", "channel.shoutout.receive"}
SHOUTOUT_EVENT_VERSION = "1"

_TWITCH_REWARD_ID_PATTERN = re.compile(
    r"(?:[0-9]{1,64}|[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-"
    r"[1-8][0-9a-fA-F]{3}-[89abAB][0-9a-fA-F]{3}-[0-9a-fA-F]{12})",
    flags=re.ASCII,
)


def _valid_twitch_reward_id(value: Any) -> bool:
    return type(value) is str and _TWITCH_REWARD_ID_PATTERN.fullmatch(value) is not None


def _normalized_eventsub_condition(event_type: str, condition: dict[str, Any]) -> dict[str, Any]:
    """Normalize documented empty optional fields returned by Twitch Helix.

    Twitch includes the unused alternative raid identity and an empty reward_id
    in subscription metadata even when those optional condition fields were
    omitted from the create request. They are semantically absent, not a
    different subscription contract.
    """
    normalized = dict(condition)
    optional_empty_fields = {
        RAID_EVENT_TYPE: ("from_broadcaster_user_id", "to_broadcaster_user_id"),
        REWARD_REDEMPTION_TYPE: ("reward_id",),
        REWARD_REDEMPTION_UPDATE_TYPE: ("reward_id",),
    }.get(event_type, ())
    for field in optional_empty_fields:
        if normalized.get(field) == "":
            normalized.pop(field)
    return normalized

SHARED_CHAT_EVENT_TYPES = {"channel.shared_chat.begin", "channel.shared_chat.update", "channel.shared_chat.end"}
SHARED_CHAT_EVENT_VERSION = "1"

AUTOMOD_MESSAGE_HOLD_TYPE = "automod.message.hold"
AUTOMOD_MESSAGE_UPDATE_TYPE = "automod.message.update"
AUTOMOD_MESSAGE_HOLD_VERSION = "2"
AUTOMOD_MESSAGE_UPDATE_VERSION = "2"
AUTOMOD_MESSAGE_EVENT_TYPES = {AUTOMOD_MESSAGE_HOLD_TYPE, AUTOMOD_MESSAGE_UPDATE_TYPE}



def _serialize_pending_event(event: Any) -> dict[str, Any]:
    """Convert provider events to an unambiguous JSON-safe retry envelope."""
    if isinstance(event, NormalizedEvent):
        payload = {
            "provider": event.provider,
            "platform": event.platform,
            "event_type": event.event_type,
            "channel_id": event.channel_id,
            "account_id": event.account_id,
            "actor_id": event.actor_id,
            "occurred_at": event.occurred_at,
            "delivery_id": event.delivery_id,
            "version": event.version,
            "data": copy.deepcopy(event.data),
        }
        kind = "normalized_event"
    elif isinstance(event, dict):
        payload = copy.deepcopy(event)
        kind = "mapping"
    else:
        raise ValueError("Unsupported pending EventSub event.")
    return {"__eventsub_retry_record__": {"kind": kind, "payload": payload}}


def _deserialize_pending_event(record: dict[str, Any]) -> Any:
    """Restore a durable event; accept legacy dictionary records during upgrade."""
    envelope = record.get("__eventsub_retry_record__")
    if not isinstance(envelope, dict):
        return copy.deepcopy(record)
    kind, payload = envelope.get("kind"), envelope.get("payload")
    if not isinstance(payload, dict):
        raise ValueError("Invalid pending EventSub event record.")
    if kind == "mapping":
        return copy.deepcopy(payload)
    if kind != "normalized_event":
        raise ValueError("Unknown pending EventSub event record.")
    return NormalizedEvent(
        provider=payload["provider"], platform=payload["platform"],
        event_type=payload["event_type"], channel_id=payload.get("channel_id"),
        account_id=payload.get("account_id"), actor_id=payload.get("actor_id"),
        occurred_at=payload.get("occurred_at"), delivery_id=payload.get("delivery_id"),
        version=payload["version"], data=payload["data"],
    )


def build_automod_message_subscription(*, event_type: str, broadcaster_user_id: str,
                                       moderator_user_id: str, session_id: str) -> dict[str, Any]:
    versions = {AUTOMOD_MESSAGE_HOLD_TYPE: AUTOMOD_MESSAGE_HOLD_VERSION,
                AUTOMOD_MESSAGE_UPDATE_TYPE: AUTOMOD_MESSAGE_UPDATE_VERSION}
    if not isinstance(event_type, str) or event_type not in versions:
        raise ValueError("Unsupported Twitch AutoMod message event.")
    if (not _safe_twitch_user_id(broadcaster_user_id)
            or not _safe_twitch_user_id(moderator_user_id)
            or not _safe_eventsub_text(session_id, maximum=256)):
        raise ValueError("Verified Twitch broadcaster, moderator and session IDs are required.")
    return {"type": event_type, "version": versions[event_type],
            "condition": {"broadcaster_user_id": broadcaster_user_id.strip(),
                          "moderator_user_id": moderator_user_id.strip()},
            "transport": {"method": "websocket", "session_id": session_id.strip()}}


def normalize_automod_message_notification(frame: dict[str, Any], *,
                                           broadcaster_user_id: str,
                                           moderator_user_id: str | None = None) -> NormalizedEvent:
    frame = _object(frame, "frame")
    metadata = _object(frame.get("metadata"), "metadata")
    event_type = metadata.get("subscription_type")
    versions = {AUTOMOD_MESSAGE_HOLD_TYPE: AUTOMOD_MESSAGE_HOLD_VERSION,
                AUTOMOD_MESSAGE_UPDATE_TYPE: AUTOMOD_MESSAGE_UPDATE_VERSION}
    if (metadata.get("message_type") != "notification" or not isinstance(event_type, str) or event_type not in versions
            or metadata.get("subscription_version") != versions.get(event_type)):
        raise TwitchEventSubError("EventSub notification is not a supported AutoMod message event.")
    delivery_id = metadata.get("message_id")
    if not _safe_eventsub_text(delivery_id, maximum=256):
        raise TwitchEventSubError("EventSub delivery identity is invalid.")
    event = _object(_object(frame.get("payload"), "payload").get("event"), "AutoMod message event")
    if type(event) is not dict:
        raise TwitchEventSubError("EventSub AutoMod message event must be a plain object.")
    for key in ("broadcaster_user_id", "moderator_user_id", "user_id"):
        if not _safe_twitch_user_id(event.get(key)):
            raise TwitchEventSubError("EventSub AutoMod participant identity is invalid.")
    if not _safe_twitch_user_id(broadcaster_user_id) or event["broadcaster_user_id"] != broadcaster_user_id:
        raise TwitchEventSubError("EventSub AutoMod notification is for a different broadcaster.")
    if moderator_user_id is not None and (
            not _safe_twitch_user_id(moderator_user_id)
            or event["moderator_user_id"] != moderator_user_id):
        raise TwitchEventSubError("EventSub AutoMod notification is for a different moderator.")
    for key in ("broadcaster_user_login", "broadcaster_user_name", "moderator_user_login",
                "moderator_user_name", "user_login", "user_name", "message_id"):
        if type(event.get(key)) is not str or not _safe_eventsub_text(event.get(key), maximum=256):
            raise TwitchEventSubError("EventSub AutoMod message details are invalid.")
    message = event.get("message")
    if type(message) is dict:
        message_text = message.get("text")
    elif type(message) is str:
        message_text = message
    else:
        raise TwitchEventSubError("EventSub AutoMod message body must be a plain object or string.")
    if type(message_text) is not str or not _safe_eventsub_text(message_text, maximum=5000, allow_empty=True):
        raise TwitchEventSubError("EventSub AutoMod message body is invalid.")
    data = {key: event[key] for key in (
        "broadcaster_user_id", "broadcaster_user_login", "broadcaster_user_name",
        "moderator_user_id", "moderator_user_login", "moderator_user_name",
        "user_id", "user_login", "user_name", "message_id")}
    data["message"] = {"text": message_text}
    if event_type == AUTOMOD_MESSAGE_HOLD_TYPE:
        if "status" in event:
            raise TwitchEventSubError("An AutoMod hold notification cannot contain a decision status.")
        held_at = _validated_eventsub_timestamp(event.get("held_at"), "AutoMod held")
        delivery_timestamp = _validated_eventsub_timestamp(
            metadata.get("message_timestamp"), "AutoMod hold delivery")
        if _eventsub_timestamp_datetime(delivery_timestamp) < _eventsub_timestamp_datetime(held_at):
            raise TwitchEventSubError("An AutoMod hold delivery cannot precede its held timestamp.")
        level, category = event.get("level"), event.get("category")
        if type(level) is not int or not 0 <= level <= 4:
            raise TwitchEventSubError("EventSub AutoMod level is invalid.")
        if type(category) is not str or not _safe_eventsub_text(category, maximum=128):
            raise TwitchEventSubError("EventSub AutoMod category is invalid.")
        data.update({"held_at": held_at, "level": level, "category": category})
        occurred_at = held_at
    else:
        if any(key in event for key in ("held_at", "level", "category")):
            raise TwitchEventSubError("An AutoMod decision cannot contain hold-only details.")
        status = event.get("status")
        if type(status) is not str or status not in {"approved", "denied"}:
            raise TwitchEventSubError("EventSub AutoMod decision status is invalid.")
        data["status"] = status
        occurred_at = _validated_eventsub_timestamp(metadata.get("message_timestamp"), "AutoMod decision")
    return NormalizedEvent(provider="twitch", platform="twitch", event_type=event_type,
        channel_id=broadcaster_user_id, account_id=broadcaster_user_id,
        actor_id=event["user_id"], occurred_at=occurred_at,
        delivery_id=delivery_id, data=data)



def _eventsub_timestamp_datetime(value: str) -> datetime:
    """Parse an already validated RFC3339 timestamp for chronological comparisons."""
    normalized = value[:-1] + "+00:00" if value[-1:] in {"Z", "z"} else value
    return datetime.fromisoformat(normalized)


def _validated_eventsub_timestamp(value: Any, label: str, *, optional: bool = False) -> str | None:
    """Validate an EventSub RFC3339 timestamp before exposing it to trigger actions."""
    if optional and value is None:
        return None
    if (not isinstance(value, str) or not value.strip() or len(value) > 80
            or any(ord(char) < 32 or 0xD800 <= ord(char) <= 0xDFFF for char in value)):
        raise TwitchEventSubError(f"EventSub {label} timestamp is invalid.")
    # datetime.fromisoformat accepts several ISO-8601 extensions (such as
    # compact dates and offsets with seconds). EventSub requires RFC3339's
    # fixed date/time and timezone shape, so constrain the lexical form first.
    if not re.fullmatch(
            r"\d{4}-\d{2}-\d{2}[Tt]\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:[Zz]|[+-]\d{2}:\d{2})",
            value, flags=re.ASCII):
        raise TwitchEventSubError(f"EventSub {label} timestamp is not RFC3339.")
    try:
        normalized = value[:-1] + "+00:00" if value[-1:] in {"Z", "z"} else value
        parsed = datetime.fromisoformat(normalized)
    except ValueError:
        raise TwitchEventSubError(f"EventSub {label} timestamp is invalid.") from None
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise TwitchEventSubError(f"EventSub {label} timestamp must include a timezone.")
    return value
AD_BREAK_BEGIN_TYPE = "channel.ad_break.begin"
AD_BREAK_BEGIN_VERSION = "1"



BAN_EVENT_TYPES = {"channel.ban", "channel.unban"}
BAN_EVENT_VERSION = "1"


def build_ban_subscription(*, event_type: str, broadcaster_user_id: str,
                            session_id: str) -> dict[str, Any]:
    """Build channel.ban/unban subscriptions using broadcaster authorization."""
    if not isinstance(event_type, str) or event_type not in BAN_EVENT_TYPES:
        raise ValueError("Unsupported Twitch moderation event.")
    if (not _safe_twitch_user_id(broadcaster_user_id)
            or not _safe_eventsub_text(session_id, maximum=256)):
        raise ValueError("Verified Twitch broadcaster and session IDs are required.")
    return {
        "type": event_type, "version": BAN_EVENT_VERSION,
        "condition": {"broadcaster_user_id": broadcaster_user_id.strip()},
        "transport": {"method": "websocket", "session_id": session_id.strip()},
    }


def normalize_ban_notification(frame: dict[str, Any], *, broadcaster_user_id: str) -> NormalizedEvent:
    frame = _object(frame, "frame")
    metadata = _object(frame.get("metadata"), "metadata")
    event_type = metadata.get("subscription_type")
    if metadata.get("message_type") != "notification" or not isinstance(event_type, str) or event_type not in BAN_EVENT_TYPES:
        raise TwitchEventSubError("EventSub notification is not a moderation event.")
    if metadata.get("subscription_version") != BAN_EVENT_VERSION:
        raise TwitchEventSubError("EventSub moderation version is unsupported.")
    delivery_id = metadata.get("message_id")
    if not _safe_eventsub_text(delivery_id, maximum=256):
        raise TwitchEventSubError("EventSub delivery identity is invalid.")
    event = _object(_object(frame.get("payload"), "payload").get("event"), "moderation event")
    if (not _safe_twitch_user_id(broadcaster_user_id)
            or event.get("broadcaster_user_id") != broadcaster_user_id):
        raise TwitchEventSubError("EventSub moderation notification is for a different broadcaster.")
    for key in ("broadcaster_user_id", "moderator_user_id", "user_id"):
        if not _safe_twitch_user_id(event.get(key)):
            raise TwitchEventSubError("EventSub moderation identity is invalid.")
    data = {"broadcaster_user_id": broadcaster_user_id,
            "moderator_user_id": event["moderator_user_id"],
            "user_id": event["user_id"]}
    for key in ("broadcaster_user_login", "broadcaster_user_name",
                "moderator_user_login", "moderator_user_name",
                "user_login", "user_name"):
        value = event.get(key)
        if not _safe_eventsub_text(value, maximum=256):
            raise TwitchEventSubError("EventSub moderation participant details are invalid.")
        data[key] = value
    if event_type == "channel.ban":
        reason = event.get("reason")
        if not _safe_eventsub_text(reason, maximum=500, allow_empty=True):
            raise TwitchEventSubError("EventSub ban reason is invalid.")
        data["reason"] = reason
        data["is_permanent"] = event.get("is_permanent")
        if not isinstance(data["is_permanent"], bool):
            raise TwitchEventSubError("EventSub ban permanence is invalid.")
        ends_at = event.get("ends_at")
        if data["is_permanent"]:
            if ends_at is not None:
                raise TwitchEventSubError("A permanent EventSub ban cannot have an end timestamp.")
            data["ends_at"] = None
        else:
            data["ends_at"] = _validated_eventsub_timestamp(ends_at, "ban end")
        data["banned_at"] = _validated_eventsub_timestamp(event.get("banned_at"), "ban start")
        if not data["is_permanent"]:
            try:
                ban_started = _eventsub_timestamp_datetime(data["banned_at"])
                ban_ends = _eventsub_timestamp_datetime(data["ends_at"])
            except (TypeError, ValueError):
                raise TwitchEventSubError("EventSub ban timestamps are invalid.")
            if ban_ends <= ban_started:
                raise TwitchEventSubError("A timeout must end after its start timestamp.")
    else:
        # channel.unban does not report whether a ban or timeout was removed.
        # Do not manufacture ban-only fields or imply permanence.
        data["reason"] = None
        data["is_permanent"] = None
        data["ends_at"] = None
        data["banned_at"] = None
    occurred_at = _validated_eventsub_timestamp(metadata.get("message_timestamp"), "moderation event")
    if event_type == "channel.ban":
        try:
            event_time = _eventsub_timestamp_datetime(occurred_at)
            ban_time = _eventsub_timestamp_datetime(data["banned_at"])
        except (TypeError, ValueError):
            raise TwitchEventSubError("EventSub moderation timestamps are invalid.")
        if event_time < ban_time:
            raise TwitchEventSubError("A ban notification cannot precede its ban start timestamp.")
    return NormalizedEvent(provider="twitch", platform="twitch", event_type=event_type,
        channel_id=broadcaster_user_id, account_id=broadcaster_user_id,
        actor_id=event["user_id"], occurred_at=occurred_at, delivery_id=delivery_id, data=data)

def build_stream_lifecycle_subscription(*, event_type: str, broadcaster_user_id: str,
                                        session_id: str) -> dict[str, Any]:
    if not isinstance(event_type, str) or event_type not in STREAM_EVENT_TYPES:
        raise ValueError("Unsupported Twitch stream lifecycle event.")
    values = (broadcaster_user_id, session_id)
    if (not _safe_twitch_user_id(broadcaster_user_id)
            or not _safe_eventsub_text(session_id, maximum=256)):
        raise ValueError("Verified Twitch broadcaster and session IDs are required.")
    return {
        "type": event_type, "version": "1",
        "condition": {"broadcaster_user_id": broadcaster_user_id.strip()},
        "transport": {"method": "websocket", "session_id": session_id.strip()},
    }


def build_ad_break_begin_subscription(*, broadcaster_user_id: str, session_id: str) -> dict[str, Any]:
    values = (broadcaster_user_id, session_id)
    if (not _safe_twitch_user_id(broadcaster_user_id)
            or not _safe_eventsub_text(session_id, maximum=256)):
        raise ValueError("Verified Twitch broadcaster and session IDs are required.")
    return {
        "type": AD_BREAK_BEGIN_TYPE, "version": AD_BREAK_BEGIN_VERSION,
        "condition": {"broadcaster_user_id": broadcaster_user_id.strip()},
        "transport": {"method": "websocket", "session_id": session_id.strip()},
    }


def normalize_ad_break_begin_notification(frame: dict[str, Any], *,
                                           broadcaster_user_id: str) -> NormalizedEvent:
    frame = _object(frame, "frame")
    metadata = _object(frame.get("metadata"), "metadata")
    if (metadata.get("message_type") != "notification"
            or metadata.get("subscription_type") != AD_BREAK_BEGIN_TYPE):
        raise TwitchEventSubError("EventSub notification is not an ad-break-begin event.")
    if metadata.get("subscription_version") != AD_BREAK_BEGIN_VERSION:
        raise TwitchEventSubError("EventSub ad-break version is unsupported.")
    delivery_id = metadata.get("message_id")
    if not _safe_eventsub_text(delivery_id, maximum=256):
        raise TwitchEventSubError("EventSub delivery identity is invalid.")
    payload = _object(frame.get("payload"), "payload")
    event = _object(payload.get("event"), "ad-break event")
    if not _safe_twitch_user_id(broadcaster_user_id) or not _safe_twitch_user_id(event.get("broadcaster_user_id")) or event.get("broadcaster_user_id") != broadcaster_user_id:
        raise TwitchEventSubError("EventSub ad-break notification is for a different broadcaster.")
    duration = event.get("duration_seconds")
    automatic = event.get("is_automatic")
    started_at = event.get("started_at")
    if (isinstance(duration, bool) or not isinstance(duration, int)
            or not 0 <= duration <= 86400 or not isinstance(automatic, bool)):
        raise TwitchEventSubError("EventSub ad-break details are invalid.")
    started_at = _validated_eventsub_timestamp(started_at, "ad-break started_at")
    data = {
        "broadcaster_user_id": broadcaster_user_id,
        "duration_seconds": duration,
        "started_at": started_at,
        "is_automatic": automatic,
    }
    for field in ("broadcaster_user_login", "broadcaster_user_name",
                  "requester_user_id", "requester_user_login", "requester_user_name"):
        value = event.get(field)
        if value is not None:
            valid = (_safe_twitch_user_id(value)
                     if field in {"broadcaster_user_id", "requester_user_id"}
                     else _safe_eventsub_text(value, maximum=256))
            if not valid:
                raise TwitchEventSubError("EventSub ad-break participant identity is invalid.")
            data[field] = value
    return NormalizedEvent(
        provider="twitch", platform="twitch", event_type=AD_BREAK_BEGIN_TYPE,
        channel_id=broadcaster_user_id, account_id=broadcaster_user_id,
        actor_id=data.get("requester_user_id"), occurred_at=started_at,
        delivery_id=delivery_id, data=data,
    )


def build_follow_subscription(*, broadcaster_user_id: str, moderator_user_id: str, session_id: str) -> dict[str, Any]:
    values = (broadcaster_user_id, moderator_user_id, session_id)
    if (not _safe_twitch_user_id(broadcaster_user_id)
            or not _safe_twitch_user_id(moderator_user_id)
            or not _safe_eventsub_text(session_id, maximum=256)):
        raise ValueError("Verified Twitch broadcaster, moderator and session IDs are required.")
    return {
        "type": FOLLOW_EVENT_TYPE, "version": FOLLOW_EVENT_VERSION,
        "condition": {"broadcaster_user_id": broadcaster_user_id.strip(),
                      "moderator_user_id": moderator_user_id.strip()},
        "transport": {"method": "websocket", "session_id": session_id.strip()},
    }


def normalize_follow_notification(frame: dict[str, Any], *, broadcaster_user_id: str) -> NormalizedEvent:
    frame = _object(frame, "frame")
    metadata = _object(frame.get("metadata"), "metadata")
    if metadata.get("message_type") != "notification" or metadata.get("subscription_type") != FOLLOW_EVENT_TYPE:
        raise TwitchEventSubError("EventSub notification is not a follow event.")
    if metadata.get("subscription_version") != FOLLOW_EVENT_VERSION:
        raise TwitchEventSubError("EventSub follow version is unsupported.")
    delivery_id = metadata.get("message_id")
    if not _safe_eventsub_text(delivery_id, maximum=256):
        raise TwitchEventSubError("EventSub delivery identity is invalid.")
    payload = _object(frame.get("payload"), "payload")
    event = _object(payload.get("event"), "follow event")
    if (not _safe_twitch_user_id(broadcaster_user_id)
            or not _safe_twitch_user_id(event.get("broadcaster_user_id"))
            or event.get("broadcaster_user_id") != broadcaster_user_id):
        raise TwitchEventSubError("EventSub follow notification is for a different broadcaster.")
    broadcaster_login = event.get("broadcaster_user_login")
    broadcaster_name = event.get("broadcaster_user_name")
    user_id, login, display, followed_at = event.get("user_id"), event.get("user_login"), event.get("user_name"), event.get("followed_at")
    values = ((broadcaster_login, 256), (broadcaster_name, 256),
              (user_id, 256), (login, 256), (display, 256), (followed_at, 80))
    if (not _safe_twitch_user_id(user_id)
            or not all(isinstance(value, str) and value.strip() and len(value) <= limit
                       and not any(
            unicodedata.category(char) == "Cc"
            or 0xD800 <= ord(char) <= 0xDFFF
            for char in value
        )
                       for value, limit in values if value is not user_id)):
        raise TwitchEventSubError("EventSub follow broadcaster, follower identity or timestamp is invalid.")
    # Apply the shared strict RFC3339 contract before exposing event time.
    followed_at = _validated_eventsub_timestamp(followed_at, "follow")
    return NormalizedEvent(
        provider="twitch", platform="twitch", event_type=FOLLOW_EVENT_TYPE,
        channel_id=broadcaster_user_id, account_id=broadcaster_user_id, actor_id=user_id, occurred_at=followed_at,
        delivery_id=delivery_id,
        data={"broadcaster_user_id": broadcaster_user_id,
              "broadcaster_user_login": broadcaster_login,
              "broadcaster_user_name": broadcaster_name,
              "user_id": user_id, "user_login": login,
              "user_name": display, "followed_at": followed_at},
    )


def build_raid_subscription(*, broadcaster_user_id: str, session_id: str) -> dict[str, Any]:
    values = (broadcaster_user_id, session_id)
    if (not _safe_twitch_user_id(broadcaster_user_id)
            or not _safe_eventsub_text(session_id, maximum=256)):
        raise ValueError("Verified Twitch broadcaster and session IDs are required.")
    return {
        "type": RAID_EVENT_TYPE, "version": RAID_EVENT_VERSION,
        "condition": {"to_broadcaster_user_id": broadcaster_user_id.strip()},
        "transport": {"method": "websocket", "session_id": session_id.strip()},
    }


SUBSCRIPTION_EVENT_TYPES = {
    "channel.subscribe", "channel.subscription.gift",
    "channel.subscription.message", "channel.subscription.end",
}


def normalize_subscription_notification(frame: dict[str, Any], *, broadcaster_user_id: str) -> NormalizedEvent:
    frame = _object(frame, "frame")
    metadata = _object(frame.get("metadata"), "metadata")
    event_type = metadata.get("subscription_type")
    if metadata.get("message_type") != "notification" or not isinstance(event_type, str) or event_type not in SUBSCRIPTION_EVENT_TYPES:
        raise TwitchEventSubError("EventSub notification is not a supported subscription event.")
    if metadata.get("subscription_version") != "1":
        raise TwitchEventSubError("EventSub subscription version is unsupported.")
    delivery_id = metadata.get("message_id")
    if not _safe_eventsub_text(delivery_id, maximum=256):
        raise TwitchEventSubError("EventSub delivery identity is invalid.")
    payload = _object(frame.get("payload"), "payload")
    event = _object(payload.get("event"), "subscription event")
    if (not _safe_twitch_user_id(broadcaster_user_id)
            or not _safe_twitch_user_id(event.get("broadcaster_user_id"))
            or event.get("broadcaster_user_id") != broadcaster_user_id):
        raise TwitchEventSubError("EventSub subscription notification is for a different broadcaster.")
    broadcaster_login = event.get("broadcaster_user_login")
    broadcaster_name = event.get("broadcaster_user_name")
    if not all(
        isinstance(value, str) and value.strip() and len(value) <= 256
        and not any(unicodedata.category(char) == "Cc" or 0xD800 <= ord(char) <= 0xDFFF for char in value)
        for value in (broadcaster_login, broadcaster_name)
    ):
        raise TwitchEventSubError("EventSub subscription broadcaster identity is incomplete.")
    data = {
        "broadcaster_user_id": broadcaster_user_id,
        "broadcaster_user_login": broadcaster_login,
        "broadcaster_user_name": broadcaster_name,
    }
    for key in (
        "user_id", "user_login", "user_name", "tier", "is_gift", "is_free_trial",
        "is_anonymous", "total", "cumulative_total", "is_prime", "gifter_is_sub_tenure",
        "cumulative_months", "streak_months", "duration_months", "gifter_user_id",
        "gifter_user_login", "gifter_user_name",
    ):
        if key in event:
            value = event[key]
            boolean_fields = {"is_gift", "is_free_trial", "is_anonymous", "is_prime", "gifter_is_sub_tenure"}
            numeric_fields = {"total", "cumulative_total", "cumulative_months", "streak_months", "duration_months"}
            if key in boolean_fields and value is not None and not isinstance(value, bool):
                raise TwitchEventSubError("EventSub subscription boolean field is invalid.")
            if key in numeric_fields and value is not None and (
                    isinstance(value, bool) or not isinstance(value, int)
                    or value < (1 if key in {"duration_months", "streak_months"} else 0)
                    or value > 10000000):
                raise TwitchEventSubError("EventSub subscription numeric field is invalid.")
            if key not in boolean_fields | numeric_fields and value is not None and (
                    not _safe_eventsub_text(value, maximum=512)):
                raise TwitchEventSubError("EventSub subscription text field is invalid.")
            data[key] = value
    message = event.get("message")
    if message is not None:
        message = _object(message, "subscription message")
        text_value = message.get("text")
        if not _safe_eventsub_text(text_value, maximum=5000, allow_empty=True):
            raise TwitchEventSubError("EventSub subscription message is invalid.")
        data["message"] = {"text": text_value}

    # Keep fields from one lifecycle schema out of sibling event types.
    # This catches mixed/incorrect envelopes instead of silently publishing
    # them as a different subscription event.
    event_fields = {
        "channel.subscribe": {"is_gift", "is_prime", "is_free_trial"},
        "channel.subscription.end": {"is_gift"},
        "channel.subscription.gift": {"is_anonymous", "total", "cumulative_total"},
        "channel.subscription.message": {
            "message", "cumulative_months", "streak_months", "duration_months",
            "gifter_is_sub_tenure", "gifter_user_id", "gifter_user_login", "gifter_user_name",
        },
    }
    all_event_fields = set().union(*event_fields.values())
    if any(field in event and field not in event_fields[event_type]
           for field in all_event_fields):
        raise TwitchEventSubError("EventSub subscription fields do not match the lifecycle event.")

    # Validate the distinct EventSub schemas instead of accepting a partially
    # populated envelope as a real subscription lifecycle event.
    tier = data.get("tier")
    # Validate the untrusted provider value's type before set membership:
    # JSON arrays/objects are unhashable and must become a contained contract
    # error, not leak TypeError out of the EventSub notification boundary.
    if not isinstance(tier, str) or tier not in {"1000", "2000", "3000"}:
        raise TwitchEventSubError("EventSub subscription tier is invalid.")
    if event_type == "channel.subscription.gift":
        if (not isinstance(data.get("is_anonymous"), bool)
                or isinstance(data.get("total"), bool)
                or not isinstance(data.get("total"), int)
                or data["total"] < 1 or data["total"] > 10000000):
            raise TwitchEventSubError("EventSub gifted subscription details are incomplete.")
        cumulative_total = data.get("cumulative_total")
        if cumulative_total is not None and cumulative_total < data["total"]:
            raise TwitchEventSubError("EventSub cumulative gift total cannot be below this event's gift total.")
        # Anonymous gifts must not expose partial gifter identity. Named
        # gifts require a complete, validated identity tuple.
        identity_fields = ("user_id", "user_login", "user_name")
        if data["is_anonymous"]:
            if any(event.get(key) is not None for key in identity_fields):
                raise TwitchEventSubError("Anonymous EventSub gifts must not expose a gifter identity.")
            data.update({key: None for key in identity_fields})
        elif (not all(_safe_eventsub_text(data.get(key), maximum=256)
                      for key in identity_fields)
                or not _safe_twitch_user_id(data.get("user_id"))):
            raise TwitchEventSubError("EventSub gifter identity is incomplete.")
    else:
        if not all(_safe_eventsub_text(data.get(key), maximum=256)
                   for key in ("user_id", "user_login", "user_name")):
            raise TwitchEventSubError("EventSub subscriber identity is incomplete.")
        if event_type in {"channel.subscribe", "channel.subscription.end"}:
            if not isinstance(data.get("is_gift"), bool):
                raise TwitchEventSubError("EventSub subscription gift flag is invalid.")
        if event_type == "channel.subscription.message":
            if ("message" not in data
                    or isinstance(data.get("cumulative_months"), bool)
                    or not isinstance(data.get("cumulative_months"), int)
                    or data["cumulative_months"] < 1 or data["cumulative_months"] > 10000000
                    or isinstance(data.get("duration_months"), bool)
                    or not isinstance(data.get("duration_months"), int)
                    or data["duration_months"] < 1 or data["duration_months"] > 10000000):
                raise TwitchEventSubError("EventSub subscription message details are incomplete.")
            streak_months = data.get("streak_months")
            if streak_months is not None and streak_months > data["cumulative_months"]:
                raise TwitchEventSubError("EventSub subscription streak cannot exceed cumulative months.")

    actor_id = data.get("user_id")
    if actor_id is not None and not _safe_twitch_user_id(actor_id):
        raise TwitchEventSubError("EventSub subscriber identity is invalid.")
    gifter_fields = ("gifter_user_id", "gifter_user_login", "gifter_user_name")
    gifter_values = tuple(data.get(key) for key in gifter_fields)
    if any(value is not None for value in gifter_values):
        if (not _safe_twitch_user_id(gifter_values[0])
                or not all(_safe_eventsub_text(value, maximum=256)
                           for value in gifter_values[1:])):
            raise TwitchEventSubError("EventSub gifter identity is incomplete or invalid.")
    if data.get("gifter_is_sub_tenure") is True and not all(
            value is not None for value in gifter_values):
        raise TwitchEventSubError("EventSub gifter tenure requires complete gifter identity.")
    occurred_at = _validated_eventsub_timestamp(
        metadata.get("message_timestamp"), "subscription",
    )
    return NormalizedEvent(
        provider="twitch", platform="twitch", event_type=event_type,
        channel_id=broadcaster_user_id, account_id=broadcaster_user_id, actor_id=actor_id if isinstance(actor_id, str) else None,
        occurred_at=occurred_at,
        delivery_id=delivery_id, data=data,
    )


def normalize_reward_redemption_update_notification(frame: dict[str, Any], *, broadcaster_user_id: str) -> NormalizedEvent:
    """Normalize Twitch redemption status updates using the same bounded identity contract."""
    frame = _object(frame, "frame")
    metadata = _object(frame.get("metadata"), "metadata")
    if metadata.get("subscription_type") != REWARD_REDEMPTION_UPDATE_TYPE:
        raise TwitchEventSubError("EventSub notification is not a custom reward redemption update.")
    if metadata.get("subscription_version") != "1":
        raise TwitchEventSubError("EventSub reward redemption update version is unsupported.")
    normalized_frame = dict(frame)
    normalized_metadata = dict(metadata)
    normalized_metadata["subscription_type"] = REWARD_REDEMPTION_TYPE
    normalized_frame["metadata"] = normalized_metadata
    event = normalize_reward_redemption_notification(
        normalized_frame, broadcaster_user_id=broadcaster_user_id,
        allow_status_updates=True,
    )
    updated_at = _validated_eventsub_timestamp(
        metadata.get("message_timestamp"), "reward redemption update",
    )
    # A status transition cannot predate creation of its redemption.
    redeemed_at = _eventsub_timestamp_datetime(event.occurred_at)
    transition_at = _eventsub_timestamp_datetime(updated_at)
    if transition_at < redeemed_at:
        raise TwitchEventSubError("EventSub reward redemption update predates redemption.")
    return NormalizedEvent(
        provider=event.provider, platform=event.platform,
        event_type="channel.reward_redemption_update",
        channel_id=event.channel_id, account_id=event.account_id, actor_id=event.actor_id,
        occurred_at=updated_at, delivery_id=event.delivery_id,
        data={**event.data, "status_updated_at": updated_at},
    )


def normalize_reward_redemption_notification(frame: dict[str, Any], *, broadcaster_user_id: str,
                                             allow_status_updates: bool = False) -> NormalizedEvent:
    frame = _object(frame, "frame")
    metadata = _object(frame.get("metadata"), "metadata")
    if (metadata.get("message_type") != "notification"
            or metadata.get("subscription_type") != REWARD_REDEMPTION_TYPE):
        raise TwitchEventSubError("EventSub notification is not a custom reward redemption.")
    # Both redemption.add and redemption.update use EventSub version 1.
    # Validate the envelope contract before interpreting the nested payload;
    # a future/unknown schema version must not be silently parsed as v1.
    if metadata.get("subscription_version") != "1":
        raise TwitchEventSubError("EventSub reward redemption version is unsupported.")
    delivery_id = metadata.get("message_id")
    if not _safe_eventsub_text(delivery_id, maximum=256):
        raise TwitchEventSubError("EventSub delivery identity is invalid.")
    payload = _object(frame.get("payload"), "payload")
    event = _object(payload.get("event"), "reward redemption")
    if (not _safe_twitch_user_id(broadcaster_user_id) or not _safe_twitch_user_id(event.get("broadcaster_user_id")) or event.get("broadcaster_user_id") != broadcaster_user_id):
        raise TwitchEventSubError("EventSub reward redemption is for a different broadcaster.")
    broadcaster_login = event.get("broadcaster_user_login")
    broadcaster_name = event.get("broadcaster_user_name")
    if any(not isinstance(value, str) or not value.strip() or len(value) > 25
           or any(ord(char) < 32 or 0xD800 <= ord(char) <= 0xDFFF for char in value)
           for value in (broadcaster_login, broadcaster_name)):
        raise TwitchEventSubError("EventSub reward broadcaster identity is incomplete.")
    user_id, login, display = event.get("user_id"), event.get("user_login"), event.get("user_name")
    if not _safe_twitch_user_id(user_id) or not all(_safe_eventsub_text(value, maximum=25)
               for value in (login, display)):
        raise TwitchEventSubError("EventSub reward redeemer identity is incomplete.")
    redemption_id = event.get("id")
    redeemed_at = event.get("redeemed_at")
    status = event.get("status")
    user_input = event.get("user_input", "")
    if (not _safe_eventsub_text(redemption_id, maximum=64)
            or not isinstance(status, str)
            or status not in {"unknown", "unfulfilled", "fulfilled", "canceled"}
            or not _safe_eventsub_text(user_input, maximum=500, allow_empty=True)):
        raise TwitchEventSubError("EventSub reward redemption metadata is invalid.")
    # Twitch documents all four redemption statuses on both add and update
    # notifications. Keep the delivery valid even when the state is unknown;
    # the Native Action router separately suppresses non-actionable states.
    redeemed_at = _validated_eventsub_timestamp(redeemed_at, "reward redemption")
    reward = _object(event.get("reward"), "reward")
    reward_id, title, prompt, cost = (
        reward.get("id"), reward.get("title"), reward.get("prompt"), reward.get("cost")
    )
    if (not isinstance(reward_id, str)
            or not re.fullmatch(r"(?:[0-9]{1,64}|[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[1-8][0-9a-fA-F]{3}-[89abAB][0-9a-fA-F]{3}-[0-9a-fA-F]{12})", reward_id, flags=re.ASCII)
            or not isinstance(redemption_id, str)
            or not re.fullmatch(r"[!-~]{1,64}", redemption_id, flags=re.ASCII)
            or not _safe_eventsub_text(title, maximum=45)
            or not _safe_eventsub_text(prompt, maximum=1000, allow_empty=True)
            or isinstance(cost, bool) or not isinstance(cost, int) or not 1 <= cost <= 10000000):
        raise TwitchEventSubError("EventSub reward definition is invalid.")
    return NormalizedEvent(
        provider="twitch", platform="twitch", event_type="channel.reward_redemption",
        channel_id=broadcaster_user_id, account_id=broadcaster_user_id, actor_id=user_id, occurred_at=redeemed_at,
        delivery_id=delivery_id,
        data={
            "broadcaster_user_id": broadcaster_user_id,
            "broadcaster_user_login": broadcaster_login,
            "broadcaster_user_name": broadcaster_name,
            "redemption_id": redemption_id,
            "user_id": user_id, "user_login": login, "user_name": display,
            "user_input": user_input, "status": status, "redeemed_at": redeemed_at,
            "reward": {"id": reward_id, "title": title, "prompt": prompt, "cost": cost},
        },
    )


def normalize_raid_notification(frame: dict[str, Any], *, broadcaster_user_id: str) -> NormalizedEvent:
    frame = _object(frame, "frame")
    metadata = _object(frame.get("metadata"), "metadata")
    if metadata.get("message_type") != "notification" or metadata.get("subscription_type") != RAID_EVENT_TYPE:
        raise TwitchEventSubError("EventSub notification is not a raid event.")
    if metadata.get("subscription_version") != RAID_EVENT_VERSION:
        raise TwitchEventSubError("EventSub raid version is unsupported.")
    delivery_id = metadata.get("message_id")
    if not _safe_eventsub_text(delivery_id, maximum=256):
        raise TwitchEventSubError("EventSub delivery identity is invalid.")
    payload = _object(frame.get("payload"), "payload")
    event = _object(payload.get("event"), "raid event")
    if (not _safe_twitch_user_id(broadcaster_user_id)
            or not _safe_twitch_user_id(event.get("to_broadcaster_user_id"))
            or event.get("to_broadcaster_user_id") != broadcaster_user_id):
        raise TwitchEventSubError("EventSub raid notification is for a different or invalid broadcaster.")
    source_values = (
        event.get("from_broadcaster_user_id"), event.get("from_broadcaster_user_login"),
        event.get("from_broadcaster_user_name"),
    )
    target_values = (
        event.get("to_broadcaster_user_id"), event.get("to_broadcaster_user_login"),
        event.get("to_broadcaster_user_name"),
    )
    if (source_values[0] == target_values[0]
            or not all(_safe_twitch_user_id(value) for value in (source_values[0], target_values[0]))
            or any(not _safe_eventsub_text(value, maximum=256)
                   for value in (source_values[1], source_values[2], target_values[1], target_values[2]))):
        raise TwitchEventSubError("EventSub raid broadcaster identity is incomplete.")
    viewers = event.get("viewers")
    if isinstance(viewers, bool) or not isinstance(viewers, int) or viewers < 0 or viewers > 10000000:
        raise TwitchEventSubError("EventSub raid viewer count is invalid.")
    occurred_at = metadata.get("message_timestamp")
    occurred_at = _validated_eventsub_timestamp(occurred_at, "raid message_timestamp")
    return NormalizedEvent(
        provider="twitch", platform="twitch", event_type=RAID_EVENT_TYPE,
        channel_id=broadcaster_user_id, account_id=broadcaster_user_id, actor_id=source_values[0],
        occurred_at=occurred_at,
        delivery_id=delivery_id,
        data={
            "from_broadcaster_user_id": source_values[0],
            "from_broadcaster_user_login": source_values[1],
            "from_broadcaster_user_name": source_values[2],
            "to_broadcaster_user_id": target_values[0],
            "to_broadcaster_user_login": target_values[1],
            "to_broadcaster_user_name": target_values[2],
            "viewers": viewers,
        },
    )



def normalize_hype_train_notification(frame: dict[str, Any], *, broadcaster_user_id: str) -> NormalizedEvent:
    frame = _object(frame, "frame")
    metadata = _object(frame.get("metadata"), "metadata")
    event_type = metadata.get("subscription_type")
    if (metadata.get("message_type") != "notification"
            or not isinstance(event_type, str) or event_type not in HYPE_TRAIN_EVENT_TYPES
            or metadata.get("subscription_version") not in {"1", HYPE_TRAIN_EVENT_VERSION}):
        raise TwitchEventSubError("EventSub notification is not a supported Hype Train event.")
    delivery_id = metadata.get("message_id")
    if not _safe_eventsub_text(delivery_id, maximum=256):
        raise TwitchEventSubError("EventSub delivery identity is invalid.")
    event = _object(_object(frame.get("payload"), "payload").get("event"), "Hype Train event")
    if not _safe_twitch_user_id(broadcaster_user_id) or event.get("broadcaster_user_id") != broadcaster_user_id:
        raise TwitchEventSubError("EventSub Hype Train notification is for a different broadcaster.")
    train_id, level = event.get("id"), event.get("level")
    if not _safe_eventsub_text(train_id, maximum=256) or isinstance(level, bool) or not isinstance(level, int) or not 1 <= level <= 100:
        raise TwitchEventSubError("Hype Train identity or level is invalid.")
    data = {"broadcaster_user_id": broadcaster_user_id, "id": train_id, "level": level}
    required_values = ("total", "goal") if event_type == "channel.hype_train.begin" else (("total", "progress", "goal") if event_type == "channel.hype_train.progress" else ("total",))
    for key in ("total", "progress", "goal"):
        if key not in event and key not in required_values:
            continue
        value = event.get(key)
        if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= 100000000:
            raise TwitchEventSubError("Hype Train progress value is invalid.")
        data[key] = value
    started_at = _validated_eventsub_timestamp(event.get("started_at"), "Hype Train start")
    data["started_at"] = started_at
    for key in ("expires_at", "ended_at"):
        if event.get(key) is not None:
            data[key] = _validated_eventsub_timestamp(event[key], f"Hype Train {key}")
            if _eventsub_timestamp_datetime(data[key]) < _eventsub_timestamp_datetime(started_at):
                raise TwitchEventSubError(f"Hype Train {key} cannot precede its start.")
    if event_type == "channel.hype_train.end":
        if "ended_at" not in data:
            raise TwitchEventSubError("Hype Train end notification requires ended_at.")
    elif "ended_at" in data:
        raise TwitchEventSubError("An active Hype Train cannot include an end timestamp.")
    contributions = event.get("top_contributions", [])
    if not isinstance(contributions, list) or len(contributions) > 20:
        raise TwitchEventSubError("Hype Train contributions are invalid.")
    clean = []
    for item in contributions:
        item = _object(item, "Hype Train contribution")
        user_id, kind, total = item.get("user_id"), item.get("type"), item.get("total")
        if (not _safe_twitch_user_id(user_id) or not isinstance(kind, str)
                or kind not in {"bits", "subscription", "other"}
                or isinstance(total, bool) or not isinstance(total, int) or not 0 <= total <= 100000000):
            raise TwitchEventSubError("Hype Train contribution is invalid.")
        clean.append({"user_id": user_id, "type": kind, "total": total})
    if event_type == "channel.hype_train.progress" and data["progress"] > data["goal"]:
        raise TwitchEventSubError("Hype Train progress cannot exceed its current goal.")
    data["top_contributions"] = clean
    return NormalizedEvent(provider="twitch", platform="twitch", event_type=event_type,
        channel_id=broadcaster_user_id, account_id=broadcaster_user_id, actor_id=None,
        occurred_at=started_at, delivery_id=delivery_id, data=data)


def normalize_channel_update_notification(frame: dict[str, Any], *, broadcaster_user_id: str) -> NormalizedEvent:
    frame = _object(frame, "frame")
    metadata = _object(frame.get("metadata"), "metadata")
    if (metadata.get("message_type") != "notification"
            or metadata.get("subscription_type") != CHANNEL_UPDATE_TYPE
            or metadata.get("subscription_version") != CHANNEL_UPDATE_VERSION):
        raise TwitchEventSubError("EventSub notification is not a channel update.")
    delivery_id = metadata.get("message_id")
    if not _safe_eventsub_text(delivery_id, maximum=256):
        raise TwitchEventSubError("EventSub delivery identity is invalid.")
    event = _object(_object(frame.get("payload"), "payload").get("event"), "channel update")
    if not _safe_twitch_user_id(broadcaster_user_id) or event.get("broadcaster_user_id") != broadcaster_user_id:
        raise TwitchEventSubError("EventSub channel update is for a different broadcaster.")
    data = {"broadcaster_user_id": broadcaster_user_id}
    for key, maximum in (("broadcaster_user_login", 64), ("broadcaster_user_name", 128),
                         ("title", 500), ("language", 32), ("category_id", 64),
                         ("category_name", 256)):
        value = event.get(key)
        if not isinstance(value, str) or len(value) > maximum or any(
                ord(char) < 32 or 0xD800 <= ord(char) <= 0xDFFF for char in value):
            raise TwitchEventSubError("EventSub channel update details are invalid.")
        data[key] = value
    labels = event.get("content_classification_labels")
    if (not isinstance(labels, list) or len(labels) > 100
            or any(not _safe_eventsub_text(label, maximum=128) for label in labels)):
        raise TwitchEventSubError("EventSub channel update labels are invalid.")
    data["content_classification_labels"] = list(labels)
    occurred_at = _validated_eventsub_timestamp(metadata.get("message_timestamp"), "channel update")
    return NormalizedEvent(provider="twitch", platform="twitch", event_type=CHANNEL_UPDATE_TYPE,
        channel_id=broadcaster_user_id, account_id=broadcaster_user_id, actor_id=None,
        occurred_at=occurred_at, delivery_id=delivery_id, data=data)


def normalize_stream_marker_notification(frame: dict[str, Any], *, broadcaster_user_id: str) -> NormalizedEvent:
    frame = _object(frame, "frame")
    metadata = _object(frame.get("metadata"), "metadata")
    if (metadata.get("message_type") != "notification"
            or metadata.get("subscription_type") != STREAM_MARKER_TYPE
            or metadata.get("subscription_version") != STREAM_MARKER_VERSION):
        raise TwitchEventSubError("EventSub notification is not a stream marker.")
    delivery_id = metadata.get("message_id")
    if not _safe_eventsub_text(delivery_id, maximum=256):
        raise TwitchEventSubError("EventSub delivery identity is invalid.")
    event = _object(_object(frame.get("payload"), "payload").get("event"), "stream marker")
    if not _safe_twitch_user_id(broadcaster_user_id) or event.get("user_id") != broadcaster_user_id:
        raise TwitchEventSubError("EventSub stream marker is for a different broadcaster.")
    marker_id = event.get("id")
    description = event.get("description")
    position = event.get("position_seconds")
    if (not _safe_eventsub_text(marker_id, maximum=256)
            or not _safe_eventsub_text(description, maximum=140, allow_empty=True)
            or isinstance(position, bool) or not isinstance(position, int)
            or not 0 <= position <= 2**31 - 1):
        raise TwitchEventSubError("EventSub stream marker details are invalid.")
    created_at = _validated_eventsub_timestamp(event.get("created_at"), "stream marker")
    data = {"broadcaster_user_id": broadcaster_user_id, "id": marker_id,
            "description": description, "position_seconds": position, "created_at": created_at}
    url = event.get("url")
    if url is not None:
        if not _safe_eventsub_text(url, maximum=2048) or not url.startswith("https://"):
            raise TwitchEventSubError("EventSub stream marker URL is invalid.")
        try:
            parts = urlsplit(url)
            port = parts.port
        except (TypeError, ValueError):
            raise TwitchEventSubError("EventSub stream marker URL is invalid.") from None
        if (not parts.hostname or parts.username is not None or parts.password is not None
                or parts.fragment or port not in (None, 443)):
            raise TwitchEventSubError("EventSub stream marker URL is invalid.")
        data["url"] = url
    return NormalizedEvent(provider="twitch", platform="twitch", event_type=STREAM_MARKER_TYPE,
        channel_id=broadcaster_user_id, account_id=broadcaster_user_id, actor_id=None,
        occurred_at=created_at, delivery_id=delivery_id, data=data)




def normalize_guest_star_notification(frame: dict[str, Any], *, broadcaster_user_id: str) -> NormalizedEvent:
    """Normalize Guest Star session/guest lifecycle events against Twitch's beta schema."""
    frame = _object(frame, "frame")
    metadata = _object(frame.get("metadata"), "metadata")
    event_type = metadata.get("subscription_type")
    if (metadata.get("message_type") != "notification"
            or not isinstance(event_type, str) or event_type not in GUEST_STAR_EVENT_TYPES
            or metadata.get("subscription_version") != GUEST_STAR_EVENT_VERSION):
        raise TwitchEventSubError("EventSub notification is not a supported Guest Star event.")
    delivery_id = metadata.get("message_id")
    if not _safe_eventsub_text(delivery_id, maximum=256):
        raise TwitchEventSubError("EventSub delivery identity is invalid.")
    event = _object(_object(frame.get("payload"), "payload").get("event"), "Guest Star event")
    if (not _safe_twitch_user_id(broadcaster_user_id)
            or event.get("broadcaster_user_id") != broadcaster_user_id):
        raise TwitchEventSubError("EventSub Guest Star notification is for a different broadcaster.")

    settings_update = event_type == "channel.guest_star_settings.update"
    guest_update = event_type == "channel.guest_star_guest.update"
    session_begin = event_type == "channel.guest_star_session.begin"
    session_end = event_type == "channel.guest_star_session.end"
    session_lifecycle = session_begin or session_end
    session_id = event.get("session_id")
    if settings_update:
        if any(event.get(key) is not None for key in ("session_id", "guest_user_id", "slot_id", "state")):
            raise TwitchEventSubError("A Guest Star settings update cannot contain session or guest state.")
        data = {"broadcaster_user_id": broadcaster_user_id}
    else:
        if not _safe_eventsub_text(session_id, maximum=256):
            raise TwitchEventSubError("EventSub Guest Star session identity is invalid.")
        data = {"broadcaster_user_id": broadcaster_user_id, "session_id": session_id}

    for key in ("broadcaster_user_login", "broadcaster_user_name"):
        value = event.get(key)
        if value is not None:
            if not _safe_eventsub_text(value, maximum=256):
                raise TwitchEventSubError("EventSub Guest Star broadcaster details are invalid.")
            data[key] = value

    if settings_update:
        for key in ("is_moderator_send_live_enabled", "is_browser_source_audio_enabled"):
            value = event.get(key)
            if type(value) is not bool:
                raise TwitchEventSubError("EventSub Guest Star settings boolean is invalid.")
            data[key] = value
        slot_count = event.get("slot_count")
        if isinstance(slot_count, bool) or not isinstance(slot_count, int) or not 1 <= slot_count <= 6:
            raise TwitchEventSubError("EventSub Guest Star slot count is invalid.")
        data["slot_count"] = slot_count
        layout = event.get("group_layout")
        if not isinstance(layout, str) or layout not in {
                "tiled", "screenshare", "horizontal_top", "horizontal_bottom",
                "vertical_left", "vertical_right"}:
            raise TwitchEventSubError("EventSub Guest Star layout is invalid.")
        data["group_layout"] = layout

    if guest_update:
        # Twitch explicitly sends null guest/slot/state values when a slot is
        # empty, or when an invite has no assigned slot. Require the fields,
        # but preserve their nullable semantics.
        for key in ("guest_user_id", "guest_user_login", "guest_user_name", "slot_id", "state",
                    "moderator_user_id", "moderator_user_login", "moderator_user_name",
                    "host_user_id", "host_user_login", "host_user_name",
                    "host_video_enabled", "host_audio_enabled", "host_volume"):
            if key not in event:
                raise TwitchEventSubError(f"Guest Star guest update is missing {key}.")

        guest_id = event["guest_user_id"]
        guest_login, guest_name = event["guest_user_login"], event["guest_user_name"]
        if guest_id is None:
            if guest_login is not None or guest_name is not None:
                raise TwitchEventSubError("An empty Guest Star slot cannot contain guest names.")
        else:
            if (not _safe_twitch_user_id(guest_id)
                    or not _safe_eventsub_text(guest_login, maximum=256)
                    or not _safe_eventsub_text(guest_name, maximum=256)):
                raise TwitchEventSubError("EventSub Guest Star guest identity is invalid.")
            data.update({"guest_user_id": guest_id, "guest_user_login": guest_login,
                         "guest_user_name": guest_name})

        slot_id = event["slot_id"]
        if slot_id is not None and not _safe_eventsub_text(slot_id, maximum=64):
            raise TwitchEventSubError("EventSub Guest Star slot identity is invalid.")
        if slot_id is not None:
            data["slot_id"] = slot_id

        state = event["state"]
        if state is not None and (
                not isinstance(state, str)
                or state not in {"invited", "accepted", "backstage", "live", "removed"}):
            raise TwitchEventSubError("EventSub Guest Star guest state is invalid.")
        if state is not None:
            data["state"] = state

        moderator_id = event["moderator_user_id"]
        moderator_login, moderator_name = event["moderator_user_login"], event["moderator_user_name"]
        if moderator_id is None:
            if moderator_login is not None or moderator_name is not None:
                raise TwitchEventSubError("A Guest Star update without a moderator cannot contain moderator names.")
        else:
            if (not _safe_twitch_user_id(moderator_id)
                    or not _safe_eventsub_text(moderator_login, maximum=256)
                    or not _safe_eventsub_text(moderator_name, maximum=256)):
                raise TwitchEventSubError("EventSub Guest Star moderator identity is invalid.")
            data.update({"moderator_user_id": moderator_id, "moderator_user_login": moderator_login,
                         "moderator_user_name": moderator_name})

        host_id = event["host_user_id"]
        host_login, host_name = event["host_user_login"], event["host_user_name"]
        if (not _safe_twitch_user_id(host_id)
                or not _safe_eventsub_text(host_login, maximum=256)
                or not _safe_eventsub_text(host_name, maximum=256)):
            raise TwitchEventSubError("EventSub Guest Star host identity is invalid.")
        data.update({"host_user_id": host_id, "host_user_login": host_login, "host_user_name": host_name})

        for key in ("host_video_enabled", "host_audio_enabled"):
            value = event[key]
            if value is not None and type(value) is not bool:
                raise TwitchEventSubError("EventSub Guest Star host media setting is invalid.")
            data[key] = value
        host_volume = event["host_volume"]
        if host_volume is not None and (
                isinstance(host_volume, bool) or not isinstance(host_volume, int)
                or not 0 <= host_volume <= 200):
            raise TwitchEventSubError("EventSub Guest Star host volume is invalid.")
        data["host_volume"] = host_volume
        actor_id = guest_id
    else:
        guest_id = None
        actor_id = None
        if session_lifecycle:
            if any(event.get(key) is not None for key in ("guest_user_id", "slot_id", "state")):
                raise TwitchEventSubError("A Guest Star session lifecycle event cannot contain guest slot state.")
            if session_begin:
                occurred_at = _validated_eventsub_timestamp(event.get("started_at"), "Guest Star session start")
                data["started_at"] = occurred_at
            else:
                started_at = _validated_eventsub_timestamp(event.get("started_at"), "Guest Star session start")
                ended_at = _validated_eventsub_timestamp(event.get("ended_at"), "Guest Star session end")
                if _eventsub_timestamp_datetime(ended_at) < _eventsub_timestamp_datetime(started_at):
                    raise TwitchEventSubError("A Guest Star session cannot end before it starts.")
                data.update({"started_at": started_at, "ended_at": ended_at})
                host_id = event.get("host_user_id")
                if not _safe_twitch_user_id(host_id):
                    raise TwitchEventSubError("EventSub Guest Star session host identity is invalid.")
                data["host_user_id"] = host_id
                for key in ("host_user_login", "host_user_name"):
                    if not _safe_eventsub_text(event.get(key), maximum=256):
                        raise TwitchEventSubError("EventSub Guest Star session host details are invalid.")
                    data[key] = event[key]
                actor_id = host_id
        else:
            occurred_at = None

    if settings_update:
        occurred_at = _validated_eventsub_timestamp(metadata.get("message_timestamp"), "Guest Star event")
    elif guest_update:
        occurred_at = _validated_eventsub_timestamp(metadata.get("message_timestamp"), "Guest Star event")
    elif session_begin:
        occurred_at = data["started_at"]
    elif session_end:
        occurred_at = data["ended_at"]

    return NormalizedEvent(provider="twitch", platform="twitch", event_type=event_type,
        channel_id=broadcaster_user_id, account_id=broadcaster_user_id,
        actor_id=actor_id, occurred_at=occurred_at, delivery_id=delivery_id, data=data)

def normalize_shared_chat_notification(frame: dict[str, Any], *, broadcaster_user_id: str) -> NormalizedEvent:
    frame = _object(frame, "frame")
    metadata = _object(frame.get("metadata"), "metadata")
    event_type = metadata.get("subscription_type")
    if (metadata.get("message_type") != "notification" or not isinstance(event_type, str) or event_type not in SHARED_CHAT_EVENT_TYPES
            or metadata.get("subscription_version") != SHARED_CHAT_EVENT_VERSION):
        raise TwitchEventSubError("EventSub notification is not a supported shared chat event.")
    delivery_id = metadata.get("message_id")
    if not _safe_eventsub_text(delivery_id, maximum=256):
        raise TwitchEventSubError("EventSub delivery identity is invalid.")
    event = _object(_object(frame.get("payload"), "payload").get("event"), "shared chat event")
    if event.get("broadcaster_user_id") != broadcaster_user_id or not _safe_twitch_user_id(broadcaster_user_id):
        raise TwitchEventSubError("EventSub shared chat notification is for a different broadcaster.")
    session_id = event.get("session_id")
    if not _safe_eventsub_text(session_id, maximum=256):
        raise TwitchEventSubError("EventSub shared chat session identity is invalid.")
    data = {"session_id": session_id}
    for prefix in ("broadcaster", "host_broadcaster"):
        for suffix in ("user_id", "user_login", "user_name"):
            key = f"{prefix}_{suffix}"
            value = event.get(key)
            valid = _safe_twitch_user_id(value) if suffix == "user_id" else _safe_eventsub_text(value, maximum=256)
            if not valid:
                raise TwitchEventSubError("EventSub shared chat channel identity is invalid.")
            data[key] = value
    if data["broadcaster_user_id"] != broadcaster_user_id:
        raise TwitchEventSubError("EventSub shared chat broadcaster identity does not match.")
    if event_type == "channel.shared_chat.end" and "participants" in event:
        raise TwitchEventSubError("A shared chat end notification cannot contain active participants.")
    if event_type in {"channel.shared_chat.begin", "channel.shared_chat.update"}:
        participants = event.get("participants")
        if not isinstance(participants, list) or not participants or len(participants) > 100:
            raise TwitchEventSubError("EventSub shared chat participants are invalid.")
        normalized, seen = [], set()
        for participant in participants:
            participant = _object(participant, "shared chat participant")
            user_id = participant.get("broadcaster_user_id")
            login, name = participant.get("broadcaster_user_login"), participant.get("broadcaster_user_name")
            if (not _safe_twitch_user_id(user_id) or user_id in seen
                    or not _safe_eventsub_text(login, maximum=256)
                    or not _safe_eventsub_text(name, maximum=256)):
                raise TwitchEventSubError("EventSub shared chat participant identity is invalid.")
            seen.add(user_id)
            normalized.append({"broadcaster_user_id": user_id, "broadcaster_user_login": login,
                               "broadcaster_user_name": name})
        if broadcaster_user_id not in seen or data["host_broadcaster_user_id"] not in seen:
            raise TwitchEventSubError("EventSub shared chat participants omit the broadcaster or host.")
        participant_by_id = {participant["broadcaster_user_id"]: participant for participant in normalized}
        for prefix in ("broadcaster", "host_broadcaster"):
            participant = participant_by_id[data[f"{prefix}_user_id"]]
            if (participant["broadcaster_user_login"] != data[f"{prefix}_user_login"]
                    or participant["broadcaster_user_name"] != data[f"{prefix}_user_name"]):
                raise TwitchEventSubError("EventSub shared chat participant details conflict with channel identity.")
        data["participants"] = normalized
    occurred_at = _validated_eventsub_timestamp(metadata.get("message_timestamp"), "shared chat event")
    return NormalizedEvent(provider="twitch", platform="twitch", event_type=event_type,
        channel_id=broadcaster_user_id, account_id=broadcaster_user_id, actor_id=None,
        occurred_at=occurred_at, delivery_id=delivery_id, data=data)



CHAT_SETTINGS_UPDATE_TYPE = "channel.chat_settings.update"
CHAT_SETTINGS_UPDATE_VERSION = "1"
MODERATOR_ROLE_EVENT_TYPES = {"channel.moderator.add", "channel.moderator.remove"}
MODERATOR_ROLE_EVENT_VERSION = "1"
VIP_EVENT_TYPES = {"channel.vip.add", "channel.vip.remove"}
VIP_EVENT_VERSION = "1"
SHIELD_MODE_EVENT_TYPES = {"channel.shield_mode.begin", "channel.shield_mode.end"}
SHIELD_MODE_EVENT_VERSION = "1"
SUSPICIOUS_USER_EVENT_TYPES = {"channel.suspicious_user.message", "channel.suspicious_user.update"}
SUSPICIOUS_USER_EVENT_VERSION = "1"
UNBAN_REQUEST_EVENT_TYPES = {"channel.unban_request.create", "channel.unban_request.resolve"}
UNBAN_REQUEST_EVENT_VERSION = "1"
WARNING_EVENT_TYPES = {"channel.warning.send", "channel.warning.acknowledge"}
WARNING_EVENT_VERSION = "1"
CHAT_CLEAR_EVENT_TYPES = {"channel.chat.clear", "channel.chat.clear_user_messages"}
CHAT_CLEAR_EVENT_VERSION = "1"
CHAT_MESSAGE_DELETE_TYPE = "channel.chat.message_delete"
CHAT_MESSAGE_DELETE_VERSION = "1"
CHAT_MESSAGE_MODERATION_EVENT_TYPES = {"channel.chat.user_message_hold", "channel.chat.user_message_update"}
CHAT_MESSAGE_MODERATION_VERSION = "1"


def normalize_chat_settings_update_notification(frame: dict[str, Any], *, broadcaster_user_id: str) -> NormalizedEvent:
    frame = _object(frame, "frame")
    metadata = _object(frame.get("metadata"), "metadata")
    if (metadata.get("message_type") != "notification"
            or metadata.get("subscription_type") != CHAT_SETTINGS_UPDATE_TYPE
            or metadata.get("subscription_version") != CHAT_SETTINGS_UPDATE_VERSION):
        raise TwitchEventSubError("EventSub notification is not a supported chat settings update.")
    delivery_id = metadata.get("message_id")
    if not _safe_eventsub_text(delivery_id, maximum=256):
        raise TwitchEventSubError("EventSub delivery identity is invalid.")
    event = _object(_object(frame.get("payload"), "payload").get("event"), "chat settings event")
    if event.get("broadcaster_user_id") != broadcaster_user_id or not _safe_twitch_user_id(broadcaster_user_id):
        raise TwitchEventSubError("EventSub chat settings notification is for a different broadcaster.")
    data = {"broadcaster_user_id": broadcaster_user_id}
    for key in ("broadcaster_user_login", "broadcaster_user_name"):
        if not _safe_eventsub_text(event.get(key), maximum=256):
            raise TwitchEventSubError("EventSub chat settings broadcaster identity is invalid.")
        data[key] = event[key]
    for key in ("emote_mode", "follower_mode", "slow_mode", "subscriber_mode", "unique_chat_mode"):
        if not isinstance(event.get(key), bool):
            raise TwitchEventSubError("EventSub chat setting flag is invalid.")
        data[key] = event[key]
    for key, enabled_key in (("follower_mode_duration_minutes", "follower_mode"),
                             ("slow_mode_wait_time_seconds", "slow_mode")):
        value = event.get(key)
        if value is not None and (isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= 86400):
            raise TwitchEventSubError("EventSub chat setting duration is invalid.")
        if event[enabled_key] and value is None:
            raise TwitchEventSubError("Enabled Twitch chat mode is missing its duration.")
        if not event[enabled_key] and value is not None:
            raise TwitchEventSubError("Disabled Twitch chat mode has an unexpected duration.")
        data[key] = value
    occurred_at = _validated_eventsub_timestamp(metadata.get("message_timestamp"))
    return NormalizedEvent(provider="twitch", platform="twitch", event_type=CHAT_SETTINGS_UPDATE_TYPE,
        channel_id=broadcaster_user_id, account_id=broadcaster_user_id, actor_id=None,
        occurred_at=occurred_at, delivery_id=delivery_id, data=data)



def normalize_moderator_role_notification(frame: dict[str, Any], *, broadcaster_user_id: str) -> NormalizedEvent:
    frame = _object(frame, "frame")
    metadata = _object(frame.get("metadata"), "metadata")
    event_type = metadata.get("subscription_type")
    if (metadata.get("message_type") != "notification" or not isinstance(event_type, str) or event_type not in MODERATOR_ROLE_EVENT_TYPES
            or metadata.get("subscription_version") != MODERATOR_ROLE_EVENT_VERSION):
        raise TwitchEventSubError("EventSub notification is not a supported moderator role event.")
    delivery_id = metadata.get("message_id")
    if not _safe_eventsub_text(delivery_id, maximum=256):
        raise TwitchEventSubError("EventSub delivery identity is invalid.")
    event = _object(_object(frame.get("payload"), "payload").get("event"), "moderator role event")
    if not _safe_twitch_user_id(broadcaster_user_id) or event.get("broadcaster_user_id") != broadcaster_user_id:
        raise TwitchEventSubError("EventSub moderator role notification is for a different broadcaster.")
    data = {"broadcaster_user_id": broadcaster_user_id}
    for key in ("broadcaster_user_login", "broadcaster_user_name", "user_login", "user_name"):
        if not _safe_eventsub_text(event.get(key), maximum=256):
            raise TwitchEventSubError("EventSub moderator role participant details are invalid.")
        data[key] = event[key]
    if not _safe_twitch_user_id(event.get("user_id")):
        raise TwitchEventSubError("EventSub moderator role user identity is invalid.")
    data["user_id"] = event["user_id"]
    occurred_at = _validated_eventsub_timestamp(metadata.get("message_timestamp"))
    # This notification identifies the affected moderator, not the actor
    # who performed the change. Twitch schema has no actor field here.
    return NormalizedEvent(provider="twitch", platform="twitch", event_type=event_type,
        channel_id=broadcaster_user_id, account_id=broadcaster_user_id, actor_id=None,
        occurred_at=occurred_at, delivery_id=delivery_id, data=data)












def build_chat_message_moderation_subscription(*, event_type: str, broadcaster_user_id: str,
                                                user_id: str, session_id: str) -> dict[str, Any]:
    if not isinstance(event_type, str) or event_type not in CHAT_MESSAGE_MODERATION_EVENT_TYPES:
        raise ValueError("Unsupported Twitch chat message moderation event.")
    if (not _safe_twitch_user_id(broadcaster_user_id) or not _safe_twitch_user_id(user_id)
            or not _safe_eventsub_text(session_id, maximum=256)):
        raise ValueError("Verified Twitch broadcaster, chat user and session IDs are required.")
    return {"type": event_type, "version": CHAT_MESSAGE_MODERATION_VERSION,
            "condition": {"broadcaster_user_id": broadcaster_user_id.strip(), "user_id": user_id.strip()},
            "transport": {"method": "websocket", "session_id": session_id.strip()}}


def normalize_chat_message_moderation_notification(frame: dict[str, Any], *,
                                                    broadcaster_user_id: str,
                                                    bot_user_id: str) -> NormalizedEvent:
    frame = _object(frame, "frame")
    metadata = _object(frame.get("metadata"), "metadata")
    event_type = metadata.get("subscription_type")
    if (metadata.get("message_type") != "notification"
            or not isinstance(event_type, str) or event_type not in CHAT_MESSAGE_MODERATION_EVENT_TYPES
            or metadata.get("subscription_version") != CHAT_MESSAGE_MODERATION_VERSION):
        raise TwitchEventSubError("EventSub notification is not a supported chat message moderation event.")
    delivery_id = metadata.get("message_id")
    if not _safe_eventsub_text(delivery_id, maximum=256):
        raise TwitchEventSubError("EventSub delivery identity is invalid.")
    event = _object(_object(frame.get("payload"), "payload").get("event"), "chat message moderation event")
    if (not _safe_twitch_user_id(broadcaster_user_id)
            or not _safe_twitch_user_id(bot_user_id)
            or event.get("broadcaster_user_id") != broadcaster_user_id
            or event.get("user_id") != bot_user_id):
        raise TwitchEventSubError("EventSub chat message moderation identity is invalid.")
    data = {"broadcaster_user_id": broadcaster_user_id, "user_id": event["user_id"]}
    for key in ("broadcaster_user_login", "broadcaster_user_name", "user_login", "user_name"):
        if not _safe_eventsub_text(event.get(key), maximum=256):
            raise TwitchEventSubError("EventSub chat message moderation participant details are invalid.")
        data[key] = event[key]
    if not _safe_eventsub_text(event.get("message_id"), maximum=256):
        raise TwitchEventSubError("EventSub chat message moderation message identity is invalid.")
    message = _object(event.get("message"), "message")
    text = message.get("text")
    fragments = message.get("fragments")
    if (not _safe_eventsub_text(text, maximum=5000, allow_empty=True)
            or not isinstance(fragments, list) or len(fragments) > 100
            or any(not isinstance(fragment, dict) for fragment in fragments)):
        raise TwitchEventSubError("EventSub chat message moderation body is invalid.")
    data["message_id"] = event["message_id"]
    data["message"] = {"text": text, "fragments": copy.deepcopy(fragments)}
    if event_type == "channel.chat.user_message_update":
        status = event.get("status")
        if not isinstance(status, str) or status not in {"approved", "denied", "invalid"}:
            raise TwitchEventSubError("EventSub chat message moderation status is invalid.")
        data["status"] = status
    occurred_at = _validated_eventsub_timestamp(metadata.get("message_timestamp"), "chat message moderation")
    actor_id = event["moderator_user_id"] if event_type == "channel.unban_request.resolve" else event["user_id"]
    return NormalizedEvent(provider="twitch", platform="twitch", event_type=event_type,
        channel_id=broadcaster_user_id, account_id=broadcaster_user_id, actor_id=actor_id,
        occurred_at=occurred_at, delivery_id=delivery_id, data=data)

def normalize_chat_message_delete_notification(frame: dict[str, Any], *, broadcaster_user_id: str) -> NormalizedEvent:
    frame = _object(frame, "frame")
    metadata = _object(frame.get("metadata"), "metadata")
    if (metadata.get("message_type") != "notification"
            or metadata.get("subscription_type") != CHAT_MESSAGE_DELETE_TYPE
            or metadata.get("subscription_version") != CHAT_MESSAGE_DELETE_VERSION):
        raise TwitchEventSubError("EventSub notification is not a supported chat message deletion.")
    delivery_id = metadata.get("message_id")
    if not _safe_eventsub_text(delivery_id, maximum=256):
        raise TwitchEventSubError("EventSub delivery identity is invalid.")
    event = _object(_object(frame.get("payload"), "payload").get("event"), "chat message deletion event")
    if (not _safe_twitch_user_id(broadcaster_user_id)
            or event.get("broadcaster_user_id") != broadcaster_user_id):
        raise TwitchEventSubError("EventSub chat message deletion is for a different broadcaster.")
    data = {"broadcaster_user_id": broadcaster_user_id}
    for key in ("broadcaster_user_login", "broadcaster_user_name",
                "target_user_id", "target_user_login", "target_user_name", "message_id"):
        valid = (_safe_twitch_user_id(event.get(key)) if key == "target_user_id"
                 else _safe_eventsub_text(event.get(key), maximum=256))
        if not valid:
            raise TwitchEventSubError("EventSub deleted-message identity is invalid.")
        data[key] = event[key]
    occurred_at = _validated_eventsub_timestamp(metadata.get("message_timestamp"), "chat message deletion")
    return NormalizedEvent(provider="twitch", platform="twitch", event_type=CHAT_MESSAGE_DELETE_TYPE,
        channel_id=broadcaster_user_id, account_id=broadcaster_user_id, actor_id=data["target_user_id"],
        occurred_at=occurred_at, delivery_id=delivery_id, data=data)


def normalize_chat_clear_notification(frame: dict[str, Any], *, broadcaster_user_id: str) -> NormalizedEvent:
    frame = _object(frame, "frame")
    metadata = _object(frame.get("metadata"), "metadata")
    event_type = metadata.get("subscription_type")
    if (metadata.get("message_type") != "notification" or not isinstance(event_type, str) or event_type not in CHAT_CLEAR_EVENT_TYPES
            or metadata.get("subscription_version") != CHAT_CLEAR_EVENT_VERSION):
        raise TwitchEventSubError("EventSub notification is not a supported chat-clear event.")
    delivery_id = metadata.get("message_id")
    if not _safe_eventsub_text(delivery_id, maximum=256):
        raise TwitchEventSubError("EventSub delivery identity is invalid.")
    event = _object(_object(frame.get("payload"), "payload").get("event"), "chat-clear event")
    if (not _safe_twitch_user_id(broadcaster_user_id)
            or event.get("broadcaster_user_id") != broadcaster_user_id):
        raise TwitchEventSubError("EventSub chat-clear notification is for a different broadcaster.")
    data = {"broadcaster_user_id": broadcaster_user_id}
    for key in ("broadcaster_user_login", "broadcaster_user_name"):
        if not _safe_eventsub_text(event.get(key), maximum=256):
            raise TwitchEventSubError("EventSub chat-clear broadcaster details are invalid.")
        data[key] = event[key]
    actor_id = None
    if event_type == "channel.chat.clear_user_messages":
        for key in ("target_user_id", "target_user_login", "target_user_name"):
            valid = (_safe_twitch_user_id(event.get(key)) if key == "target_user_id"
                     else _safe_eventsub_text(event.get(key), maximum=256))
            if not valid:
                raise TwitchEventSubError("EventSub cleared-user identity is invalid.")
            data[key] = event[key]
        actor_id = data["target_user_id"]
    occurred_at = _validated_eventsub_timestamp(metadata.get("message_timestamp"), "chat clear")
    return NormalizedEvent(provider="twitch", platform="twitch", event_type=event_type,
        channel_id=broadcaster_user_id, account_id=broadcaster_user_id, actor_id=actor_id,
        occurred_at=occurred_at, delivery_id=delivery_id, data=data)



def normalize_warning_notification(frame: dict[str, Any], *, broadcaster_user_id: str) -> NormalizedEvent:
    frame = _object(frame, "frame")
    metadata = _object(frame.get("metadata"), "metadata")
    event_type = metadata.get("subscription_type")
    if (metadata.get("message_type") != "notification" or not isinstance(event_type, str) or event_type not in WARNING_EVENT_TYPES
            or metadata.get("subscription_version") != WARNING_EVENT_VERSION):
        raise TwitchEventSubError("EventSub notification is not a supported channel warning event.")
    delivery_id = metadata.get("message_id")
    if not _safe_eventsub_text(delivery_id, maximum=256):
        raise TwitchEventSubError("EventSub delivery identity is invalid.")
    event = _object(_object(frame.get("payload"), "payload").get("event"), "warning event")
    if not _safe_twitch_user_id(broadcaster_user_id) or event.get("broadcaster_user_id") != broadcaster_user_id:
        raise TwitchEventSubError("EventSub warning notification is for a different broadcaster.")
    for key in ("broadcaster_user_id", "user_id"):
        if not _safe_twitch_user_id(event.get(key)):
            raise TwitchEventSubError("EventSub warning participant identity is invalid.")
    for key in ("broadcaster_user_login", "broadcaster_user_name", "user_login", "user_name"):
        if not _safe_eventsub_text(event.get(key), maximum=256):
            raise TwitchEventSubError("EventSub warning participant details are invalid.")
    data = {key: event[key] for key in ("broadcaster_user_id", "broadcaster_user_login", "broadcaster_user_name", "user_id", "user_login", "user_name")}
    if event_type == "channel.warning.send":
        for key in ("moderator_user_id", "moderator_user_login", "moderator_user_name"):
            valid = _safe_twitch_user_id(event.get(key)) if key == "moderator_user_id" else _safe_eventsub_text(event.get(key), maximum=256)
            if not valid:
                raise TwitchEventSubError("EventSub warning moderator identity is invalid.")
            data[key] = event[key]
        reason, rules = event.get("reason"), event.get("chat_rules_cited")
        if reason is not None and not _safe_eventsub_text(reason, maximum=500, allow_empty=True):
            raise TwitchEventSubError("EventSub warning reason is invalid.")
        if rules is not None and (not isinstance(rules, list) or not rules or len(rules) > 100 or any(not _safe_eventsub_text(rule, maximum=500) for rule in rules)):
            raise TwitchEventSubError("EventSub cited chat rules are invalid.")
        if reason is None and rules is None:
            raise TwitchEventSubError("EventSub warning details are missing.")
        data.update({"reason": reason, "chat_rules_cited": list(rules) if rules is not None else None})
    occurred_at = _validated_eventsub_timestamp(metadata.get("message_timestamp"), "warning event")
    return NormalizedEvent(provider="twitch", platform="twitch", event_type=event_type, channel_id=broadcaster_user_id,
        account_id=broadcaster_user_id, actor_id=event["user_id"], occurred_at=occurred_at, delivery_id=delivery_id, data=data)


def normalize_unban_request_notification(frame: dict[str, Any], *, broadcaster_user_id: str) -> NormalizedEvent:
    frame = _object(frame, "frame")
    metadata = _object(frame.get("metadata"), "metadata")
    event_type = metadata.get("subscription_type")
    if (metadata.get("message_type") != "notification" or not isinstance(event_type, str) or event_type not in UNBAN_REQUEST_EVENT_TYPES
            or metadata.get("subscription_version") != UNBAN_REQUEST_EVENT_VERSION):
        raise TwitchEventSubError("EventSub notification is not a supported unban-request event.")
    delivery_id = metadata.get("message_id")
    if not _safe_eventsub_text(delivery_id, maximum=256):
        raise TwitchEventSubError("EventSub delivery identity is invalid.")
    event = _object(_object(frame.get("payload"), "payload").get("event"), "unban-request event")
    if event.get("broadcaster_user_id") != broadcaster_user_id or not _safe_twitch_user_id(broadcaster_user_id):
        raise TwitchEventSubError("EventSub unban-request notification is for a different broadcaster.")
    for key in ("id", "user_id"):
        if not _safe_eventsub_text(event.get(key), maximum=256):
            raise TwitchEventSubError("EventSub unban-request identity is invalid.")
    for key in ("broadcaster_user_login", "broadcaster_user_name", "user_login", "user_name"):
        if not _safe_eventsub_text(event.get(key), maximum=256):
            raise TwitchEventSubError("EventSub unban-request participant details are invalid.")
    data = {"request_id": event["id"], "broadcaster_user_id": broadcaster_user_id,
            "broadcaster_user_login": event["broadcaster_user_login"], "broadcaster_user_name": event["broadcaster_user_name"],
            "user_id": event["user_id"], "user_login": event["user_login"], "user_name": event["user_name"]}
    if event_type.endswith(".create"):
        text_value = event.get("text")
        if not _safe_eventsub_text(text_value, maximum=5000, allow_empty=True):
            raise TwitchEventSubError("EventSub unban-request message is invalid.")
        occurred_at = _validated_eventsub_timestamp(event.get("created_at"), "unban-request creation")
        data.update({"text": text_value, "status": "pending"})
    else:
        status = event.get("status")
        if not isinstance(status, str) or status not in {"approved", "denied", "canceled"}:
            raise TwitchEventSubError("EventSub unban-request resolution status is invalid.")
        resolution_text = event.get("resolution_text")
        if resolution_text is not None and not _safe_eventsub_text(resolution_text, maximum=5000, allow_empty=True):
            raise TwitchEventSubError("EventSub unban-request resolution text is invalid.")
        if not _safe_twitch_user_id(event.get("moderator_user_id")):
            raise TwitchEventSubError("EventSub unban-request moderator identity is invalid.")
        for key in ("moderator_user_login", "moderator_user_name"):
            if not _safe_eventsub_text(event.get(key), maximum=256):
                raise TwitchEventSubError("EventSub unban-request moderator details are invalid.")
            data[key] = event[key]
        data.update({"moderator_user_id": event["moderator_user_id"], "status": status, "resolution_text": resolution_text})
        occurred_at = _validated_eventsub_timestamp(metadata.get("message_timestamp"), "unban-request resolution")
    actor_id = event["moderator_user_id"] if event_type.endswith(".update") else event["user_id"]
    return NormalizedEvent(provider="twitch", platform="twitch", event_type=event_type,
        channel_id=broadcaster_user_id, account_id=broadcaster_user_id, actor_id=actor_id,
        occurred_at=occurred_at, delivery_id=delivery_id, data=data)


def normalize_suspicious_user_notification(frame: dict[str, Any], *, broadcaster_user_id: str) -> NormalizedEvent:
    frame = _object(frame, "frame")
    metadata = _object(frame.get("metadata"), "metadata")
    event_type = metadata.get("subscription_type")
    if (metadata.get("message_type") != "notification" or not isinstance(event_type, str) or event_type not in SUSPICIOUS_USER_EVENT_TYPES
            or metadata.get("subscription_version") != SUSPICIOUS_USER_EVENT_VERSION):
        raise TwitchEventSubError("EventSub notification is not a supported suspicious-user event.")
    delivery_id = metadata.get("message_id")
    if not _safe_eventsub_text(delivery_id, maximum=256):
        raise TwitchEventSubError("EventSub delivery identity is invalid.")
    event = _object(_object(frame.get("payload"), "payload").get("event"), "suspicious-user event")
    if not _safe_twitch_user_id(broadcaster_user_id) or event.get("broadcaster_user_id") != broadcaster_user_id:
        raise TwitchEventSubError("EventSub suspicious-user notification is for a different broadcaster.")
    for key in ("broadcaster_user_id", "user_id"):
        if not _safe_twitch_user_id(event.get(key)):
            raise TwitchEventSubError("EventSub suspicious-user participant identity is invalid.")
    data = {"broadcaster_user_id": broadcaster_user_id}
    for key in ("broadcaster_user_login", "user_login"):
        if (not isinstance(event.get(key), str)
                or not re.fullmatch(r"[A-Za-z0-9_]{1,25}", event[key], flags=re.ASCII)):
            raise TwitchEventSubError("EventSub suspicious-user login is invalid.")
        data[key] = event[key]
    for key in ("broadcaster_user_name", "user_name"):
        if not _safe_eventsub_text(event.get(key), maximum=25):
            raise TwitchEventSubError("EventSub suspicious-user display name is invalid.")
        data[key] = event[key]
    data["user_id"] = event["user_id"]
    if event_type.endswith(".update"):
        if not _safe_twitch_user_id(event.get("moderator_user_id")):
            raise TwitchEventSubError("EventSub suspicious-user moderator identity is invalid.")
        if (not isinstance(event.get("moderator_user_login"), str)
                or not re.fullmatch(r"[A-Za-z0-9_]{1,25}", event["moderator_user_login"], flags=re.ASCII)):
            raise TwitchEventSubError("EventSub suspicious-user moderator login is invalid.")
        if not _safe_eventsub_text(event.get("moderator_user_name"), maximum=25):
            raise TwitchEventSubError("EventSub suspicious-user moderator display name is invalid.")
        data["moderator_user_login"] = event["moderator_user_login"]
        data["moderator_user_name"] = event["moderator_user_name"]
        data["moderator_user_id"] = event["moderator_user_id"]
    status = event.get("low_trust_status")
    if (not isinstance(status, str) or status not in {"active_monitoring", "restricted", "no_treatment"}
            or (event_type.endswith(".message") and status == "no_treatment")):
        raise TwitchEventSubError("EventSub suspicious-user status is invalid.")
    data["low_trust_status"] = status
    if event_type.endswith(".update"):
        occurred_at = _validated_eventsub_timestamp(metadata.get("message_timestamp"), "suspicious-user update")
    else:
        message = _object(event.get("message"), "suspicious-user message")
        message_id, message_text = message.get("message_id"), message.get("text")
        if not _safe_eventsub_text(message_id, maximum=256) or not _safe_eventsub_text(message_text, maximum=5000, allow_empty=True):
            raise TwitchEventSubError("EventSub suspicious-user message details are invalid.")
        data["message"] = {"message_id": message_id, "text": message_text}
        shared_bans = event.get("shared_ban_channel_ids")
        if shared_bans is not None and (not isinstance(shared_bans, list) or len(shared_bans) > 500
                or any(not _safe_twitch_user_id(item) for item in shared_bans)):
            raise TwitchEventSubError("EventSub suspicious-user shared-ban channel list is invalid.")
        types = event.get("types")
        supported_types = {"manually_added", "ban_evader", "banned_in_shared_channel"}
        if (not isinstance(types, list) or not types or len(types) > len(supported_types)
                or any(not isinstance(item, str) or item not in supported_types for item in types)
                or len(set(types)) != len(types)):
            raise TwitchEventSubError("EventSub suspicious-user classification list is invalid.")
        evaluation = event.get("ban_evasion_evaluation")
        if not isinstance(evaluation, str) or evaluation not in {"possible", "likely", "unknown"}:
            raise TwitchEventSubError("EventSub ban-evasion evaluation is invalid.")
        data.update({"shared_ban_channel_ids": list(shared_bans) if shared_bans is not None else None,
                     "types": list(types), "ban_evasion_evaluation": evaluation})
        occurred_at = _validated_eventsub_timestamp(metadata.get("message_timestamp"), "suspicious-user message")
    return NormalizedEvent(provider="twitch", platform="twitch", event_type=event_type,
        channel_id=broadcaster_user_id, account_id=broadcaster_user_id, actor_id=event["user_id"],
        occurred_at=occurred_at, delivery_id=delivery_id, data=data)


def normalize_shield_mode_notification(frame: dict[str, Any], *, broadcaster_user_id: str) -> NormalizedEvent:
    frame = _object(frame, "frame")
    metadata = _object(frame.get("metadata"), "metadata")
    event_type = metadata.get("subscription_type")
    if (metadata.get("message_type") != "notification" or not isinstance(event_type, str) or event_type not in SHIELD_MODE_EVENT_TYPES
            or metadata.get("subscription_version") != SHIELD_MODE_EVENT_VERSION):
        raise TwitchEventSubError("EventSub notification is not a supported Shield Mode event.")
    delivery_id = metadata.get("message_id")
    if not _safe_eventsub_text(delivery_id, maximum=256):
        raise TwitchEventSubError("EventSub delivery identity is invalid.")
    event = _object(_object(frame.get("payload"), "payload").get("event"), "Shield Mode event")
    if not _safe_twitch_user_id(broadcaster_user_id) or event.get("broadcaster_user_id") != broadcaster_user_id:
        raise TwitchEventSubError("EventSub Shield Mode notification is for a different broadcaster.")
    data = {"broadcaster_user_id": broadcaster_user_id}
    for key in ("broadcaster_user_login", "broadcaster_user_name",
                "moderator_user_login", "moderator_user_name"):
        if not _safe_eventsub_text(event.get(key), maximum=256):
            raise TwitchEventSubError("EventSub Shield Mode participant details are invalid.")
        data[key] = event[key]
    if not _safe_twitch_user_id(event.get("moderator_user_id")):
        raise TwitchEventSubError("EventSub Shield Mode moderator identity is invalid.")
    data["moderator_user_id"] = event["moderator_user_id"]
    timestamp_key = "started_at" if event_type.endswith(".begin") else "ended_at"
    occurred_at = _validated_eventsub_timestamp(event.get(timestamp_key))
    data[timestamp_key] = occurred_at
    data["active"] = event_type.endswith(".begin")
    return NormalizedEvent(provider="twitch", platform="twitch", event_type=event_type,
        channel_id=broadcaster_user_id, account_id=broadcaster_user_id,
        actor_id=data["moderator_user_id"], occurred_at=occurred_at,
        delivery_id=delivery_id, data=data)


def normalize_vip_notification(frame: dict[str, Any], *, broadcaster_user_id: str) -> NormalizedEvent:
    frame = _object(frame, "frame")
    metadata = _object(frame.get("metadata"), "metadata")
    event_type = metadata.get("subscription_type")
    if (metadata.get("message_type") != "notification" or not isinstance(event_type, str) or event_type not in VIP_EVENT_TYPES
            or metadata.get("subscription_version") != VIP_EVENT_VERSION):
        raise TwitchEventSubError("EventSub notification is not a supported VIP role event.")
    delivery_id = metadata.get("message_id")
    if not _safe_eventsub_text(delivery_id, maximum=256):
        raise TwitchEventSubError("EventSub delivery identity is invalid.")
    event = _object(_object(frame.get("payload"), "payload").get("event"), "VIP role event")
    if not _safe_twitch_user_id(broadcaster_user_id) or event.get("broadcaster_user_id") != broadcaster_user_id:
        raise TwitchEventSubError("EventSub VIP role notification is for a different broadcaster.")
    data = {"broadcaster_user_id": broadcaster_user_id}
    for key in ("broadcaster_user_login", "broadcaster_user_name", "user_login", "user_name"):
        if not _safe_eventsub_text(event.get(key), maximum=256):
            raise TwitchEventSubError("EventSub VIP role participant details are invalid.")
        data[key] = event[key]
    if not _safe_twitch_user_id(event.get("user_id")):
        raise TwitchEventSubError("EventSub VIP role user identity is invalid.")
    data["user_id"] = event["user_id"]
    occurred_at = _validated_eventsub_timestamp(metadata.get("message_timestamp"))
    return NormalizedEvent(provider="twitch", platform="twitch", event_type=event_type,
        channel_id=broadcaster_user_id, account_id=broadcaster_user_id, actor_id=None,
        occurred_at=occurred_at, delivery_id=delivery_id, data=data)


def normalize_shoutout_notification(frame: dict[str, Any], *, broadcaster_user_id: str) -> NormalizedEvent:
    frame = _object(frame, "frame")
    metadata = _object(frame.get("metadata"), "metadata")
    event_type = metadata.get("subscription_type")
    if (metadata.get("message_type") != "notification" or not isinstance(event_type, str) or event_type not in SHOUTOUT_EVENT_TYPES
            or metadata.get("subscription_version") != SHOUTOUT_EVENT_VERSION):
        raise TwitchEventSubError("EventSub notification is not a supported shoutout event.")
    delivery_id = metadata.get("message_id")
    if not _safe_eventsub_text(delivery_id, maximum=256):
        raise TwitchEventSubError("EventSub delivery identity is invalid.")
    event = _object(_object(frame.get("payload"), "payload").get("event"), "shoutout event")
    if not _safe_twitch_user_id(broadcaster_user_id) or event.get("broadcaster_user_id") != broadcaster_user_id:
        raise TwitchEventSubError("EventSub shoutout notification is for a different broadcaster.")
    if isinstance(event.get("viewer_count"), bool) or not isinstance(event.get("viewer_count"), int) or event["viewer_count"] < 0:
        raise TwitchEventSubError("EventSub shoutout viewer count is invalid.")
    data = {"broadcaster_user_id": broadcaster_user_id, "viewer_count": event["viewer_count"]}
    for key in ("broadcaster_user_login", "broadcaster_user_name"):
        if not _safe_eventsub_text(event.get(key), maximum=256):
            raise TwitchEventSubError("EventSub shoutout broadcaster details are invalid.")
        data[key] = event[key]
    if event_type == "channel.shoutout.create":
        if "from_broadcaster_user_id" in event or any(
                key in event for key in ("from_broadcaster_user_login", "from_broadcaster_user_name")):
            raise TwitchEventSubError("A sent shoutout cannot contain received-shoutout sender fields.")
        fields = ("moderator_user_id", "moderator_user_login", "moderator_user_name",
                  "to_broadcaster_user_id", "to_broadcaster_user_login", "to_broadcaster_user_name")
        actor_id = event.get("moderator_user_id")
        if not all(_safe_twitch_user_id(event.get(k)) for k in ("moderator_user_id", "to_broadcaster_user_id")):
            raise TwitchEventSubError("EventSub shoutout participant identity is invalid.")
        if not all(_safe_eventsub_text(event.get(k), maximum=256) for k in fields if not k.endswith("_id")):
            raise TwitchEventSubError("EventSub shoutout participant details are invalid.")
        data.update({k: event[k] for k in fields})
        occurred_at = _validated_eventsub_timestamp(event.get("started_at"), "shoutout")
        for key in ("cooldown_ends_at", "target_cooldown_ends_at"):
            if key in event:
                data[key] = _validated_eventsub_timestamp(event[key], key, optional=True)
                if data[key] is not None and _eventsub_timestamp_datetime(data[key]) < _eventsub_timestamp_datetime(occurred_at):
                    raise TwitchEventSubError("A shoutout cooldown cannot end before the shoutout starts.")
    else:
        if any(key in event for key in (
                "moderator_user_id", "moderator_user_login", "moderator_user_name",
                "to_broadcaster_user_id", "to_broadcaster_user_login", "to_broadcaster_user_name",
                "cooldown_ends_at", "target_cooldown_ends_at")):
            raise TwitchEventSubError("A received shoutout cannot contain sent-shoutout details.")
        actor_id = event.get("from_broadcaster_user_id")
        if not _safe_twitch_user_id(actor_id):
            raise TwitchEventSubError("EventSub shoutout sender identity is invalid.")
        for key in ("from_broadcaster_user_login", "from_broadcaster_user_name"):
            if not _safe_eventsub_text(event.get(key), maximum=256):
                raise TwitchEventSubError("EventSub shoutout sender details are invalid.")
            data[key] = event[key]
        data["from_broadcaster_user_id"] = actor_id
        occurred_at = _validated_eventsub_timestamp(event.get("started_at"), "received shoutout")
    return NormalizedEvent(provider="twitch", platform="twitch", event_type=event_type,
        channel_id=broadcaster_user_id, account_id=broadcaster_user_id, actor_id=actor_id,
        occurred_at=occurred_at, delivery_id=delivery_id, data=data)


def normalize_charity_notification(frame: dict[str, Any], *, broadcaster_user_id: str) -> NormalizedEvent:
    frame = _object(frame, "frame")
    metadata = _object(frame.get("metadata"), "metadata")
    event_type = metadata.get("subscription_type")
    if (metadata.get("message_type") != "notification" or not isinstance(event_type, str)
            or event_type not in CHARITY_EVENT_TYPES
            or metadata.get("subscription_version") != CHARITY_EVENT_VERSION):
        raise TwitchEventSubError("EventSub notification is not a supported charity event.")
    delivery_id = metadata.get("message_id")
    if not _safe_eventsub_text(delivery_id, maximum=256):
        raise TwitchEventSubError("EventSub delivery identity is invalid.")
    event = _object(_object(frame.get("payload"), "payload").get("event"), "charity event")
    if not _safe_twitch_user_id(broadcaster_user_id) or event.get("broadcaster_user_id") != broadcaster_user_id:
        raise TwitchEventSubError("EventSub charity notification is for a different broadcaster.")

    def amount(value: Any, label: str) -> dict[str, Any]:
        value = _object(value, label)
        number, decimals, currency = value.get("value"), value.get("decimal_places"), value.get("currency")
        if (isinstance(number, bool) or not isinstance(number, int) or not 0 <= number <= 10**15
                or isinstance(decimals, bool) or not isinstance(decimals, int) or not 0 <= decimals <= 4
                or not isinstance(currency, str) or not re.fullmatch(r"[A-Z]{3}", currency)):
            raise TwitchEventSubError("EventSub charity amount is invalid.")
        return {"value": number, "decimal_places": decimals, "currency": currency}

    if event_type == "channel.charity_campaign.donate":
        donation_id, campaign_id = event.get("id"), event.get("campaign_id")
        if not _safe_eventsub_text(donation_id, maximum=256) or not _safe_eventsub_text(campaign_id, maximum=256):
            raise TwitchEventSubError("EventSub charity donation identity is invalid.")
        user_id, login, name = event.get("user_id"), event.get("user_login"), event.get("user_name")
        if not _safe_twitch_user_id(user_id) or not _safe_eventsub_text(login, maximum=64) or not _safe_eventsub_text(name, maximum=128):
            raise TwitchEventSubError("EventSub charity donor identity is invalid.")
        data = {"broadcaster_user_id": broadcaster_user_id, "id": donation_id,
                "campaign_id": campaign_id, "user_id": user_id, "user_login": login,
                "user_name": name, "charity_name": event.get("charity_name"),
                "amount": amount(event.get("amount"), "donation amount")}
        if not _safe_eventsub_text(data["charity_name"], maximum=256):
            raise TwitchEventSubError("EventSub charity name is invalid.")
        occurred_at = _validated_eventsub_timestamp(event.get("created_at"), "charity donation created_at")
        data["created_at"] = occurred_at
    else:
        campaign_id, charity_name = event.get("id"), event.get("charity_name")
        if not _safe_eventsub_text(campaign_id, maximum=256) or not _safe_eventsub_text(charity_name, maximum=256):
            raise TwitchEventSubError("EventSub charity campaign identity is invalid.")
        description = event.get("charity_description", "")
        if not isinstance(description, str) or len(description) > 2000:
            raise TwitchEventSubError("EventSub charity description is invalid.")
        optional_urls = {}
        for field in ("charity_logo", "charity_website"):
            url = event.get(field)
            if url is not None:
                if (not _safe_eventsub_text(url, maximum=2048)
                        or not url.startswith("https://")):
                    raise TwitchEventSubError("EventSub charity URL is invalid.")
                try:
                    parts = urlsplit(url)
                    port = parts.port
                except (TypeError, ValueError):
                    raise TwitchEventSubError("EventSub charity URL is invalid.") from None
                if (not parts.hostname or parts.username is not None or parts.password is not None
                        or parts.fragment or port not in (None, 443)):
                    raise TwitchEventSubError("EventSub charity URL is invalid.")
            optional_urls[field] = url
        data = {"broadcaster_user_id": broadcaster_user_id, "id": campaign_id,
                "campaign_id": campaign_id, "charity_name": charity_name, "charity_description": description,
                **optional_urls,
                "target_amount": amount(event.get("charity_target_amount"), "charity target amount")}
        if event_type != "channel.charity_campaign.start":
            data["current_amount"] = amount(event.get("current_amount"), "charity current amount")
            target_amount = data["target_amount"]
            current_amount = data["current_amount"]
            if (target_amount["currency"] != current_amount["currency"]
                    or target_amount["decimal_places"] != current_amount["decimal_places"]):
                raise TwitchEventSubError("EventSub charity campaign amounts use inconsistent currencies.")
        started_at = _validated_eventsub_timestamp(event.get("started_at"), "charity campaign start")
        data["started_at"] = started_at
        if event_type == "channel.charity_campaign.stop":
            stopped_at = _validated_eventsub_timestamp(event.get("stopped_at"), "charity campaign stop")
            if _eventsub_timestamp_datetime(stopped_at) < _eventsub_timestamp_datetime(started_at):
                raise TwitchEventSubError("Charity campaign stop timestamp cannot precede its start.")
            data["stopped_at"] = stopped_at
            occurred_at = stopped_at
        else:
            if event.get("stopped_at") is not None:
                raise TwitchEventSubError("An active charity campaign cannot include a stop timestamp.")
            occurred_at = started_at
    return NormalizedEvent(provider="twitch", platform="twitch", event_type=event_type,
        channel_id=broadcaster_user_id, account_id=broadcaster_user_id,
        actor_id=data.get("user_id"), occurred_at=occurred_at,
        delivery_id=delivery_id, data=data)


def normalize_goal_notification(frame: dict[str, Any], *, broadcaster_user_id: str) -> NormalizedEvent:
    frame = _object(frame, "frame")
    metadata = _object(frame.get("metadata"), "metadata")
    event_type = metadata.get("subscription_type")
    if (metadata.get("message_type") != "notification" or not isinstance(event_type, str)
            or event_type not in GOAL_EVENT_TYPES
            or metadata.get("subscription_version") != GOAL_EVENT_VERSION):
        raise TwitchEventSubError("EventSub notification is not a supported goal event.")
    delivery_id = metadata.get("message_id")
    if not _safe_eventsub_text(delivery_id, maximum=256):
        raise TwitchEventSubError("EventSub delivery identity is invalid.")
    event = _object(_object(frame.get("payload"), "payload").get("event"), "goal event")
    if not _safe_twitch_user_id(broadcaster_user_id) or event.get("broadcaster_user_id") != broadcaster_user_id:
        raise TwitchEventSubError("EventSub goal notification is for a different broadcaster.")
    goal_id, goal_type = event.get("id"), event.get("type")
    description = event.get("description", "")
    if (not _safe_eventsub_text(goal_id, maximum=256)
            or not _safe_eventsub_text(goal_type, maximum=128)
            or not _safe_eventsub_text(description, maximum=500, allow_empty=True)):
        raise TwitchEventSubError("EventSub goal identity or description is invalid.")
    current, target = event.get("current_amount"), event.get("target_amount")
    if (isinstance(current, bool) or not isinstance(current, int) or not 0 <= current <= 1000000000
            or isinstance(target, bool) or not isinstance(target, int) or not 1 <= target <= 1000000000):
        raise TwitchEventSubError("EventSub goal amounts are invalid.")
    data = {"broadcaster_user_id": broadcaster_user_id, "id": goal_id, "type": goal_type,
            "description": description, "current_amount": current, "target_amount": target}
    data["started_at"] = _validated_eventsub_timestamp(event.get("started_at"), "goal started_at")
    if event_type == "channel.goal.end":
        data["ended_at"] = _validated_eventsub_timestamp(event.get("ended_at"), "goal ended_at")
        started = _eventsub_timestamp_datetime(data["started_at"])
        ended = _eventsub_timestamp_datetime(data["ended_at"])
        if ended < started:
            raise TwitchEventSubError("EventSub goal end timestamp precedes its start.")
    elif event.get("ended_at") is not None:
        raise TwitchEventSubError("An active EventSub goal cannot include an end timestamp.")
    occurred_at = data.get("ended_at", data["started_at"])
    return NormalizedEvent(provider="twitch", platform="twitch", event_type=event_type,
        channel_id=broadcaster_user_id, account_id=broadcaster_user_id, actor_id=None,
        occurred_at=occurred_at, delivery_id=delivery_id, data=data)


def normalize_prediction_notification(frame: dict[str, Any], *, broadcaster_user_id: str) -> NormalizedEvent:
    frame = _object(frame, "frame")
    metadata = _object(frame.get("metadata"), "metadata")
    event_type = metadata.get("subscription_type")
    if (metadata.get("message_type") != "notification" or not isinstance(event_type, str)
            or event_type not in PREDICTION_EVENT_TYPES
            or metadata.get("subscription_version") != PREDICTION_EVENT_VERSION):
        raise TwitchEventSubError("EventSub notification is not a supported prediction event.")
    delivery_id = metadata.get("message_id")
    if not _safe_eventsub_text(delivery_id, maximum=256):
        raise TwitchEventSubError("EventSub delivery identity is invalid.")
    event = _object(_object(frame.get("payload"), "payload").get("event"), "prediction event")
    if not _safe_twitch_user_id(broadcaster_user_id) or event.get("broadcaster_user_id") != broadcaster_user_id:
        raise TwitchEventSubError("EventSub prediction notification is for a different broadcaster.")
    prediction_id, title = event.get("id"), event.get("title")
    if not _safe_eventsub_text(prediction_id, maximum=256) or not _safe_eventsub_text(title, maximum=500):
        raise TwitchEventSubError("EventSub prediction identity or title is invalid.")
    outcomes = event.get("outcomes")
    if not isinstance(outcomes, list) or not 2 <= len(outcomes) <= 10:
        raise TwitchEventSubError("EventSub prediction outcomes are invalid.")
    normalized, outcome_ids = [], set()
    for outcome in outcomes:
        outcome = _object(outcome, "prediction outcome")
        oid, name, color = outcome.get("id"), outcome.get("title"), outcome.get("color")
        if (not _safe_eventsub_text(oid, maximum=256) or oid in outcome_ids
                or not _safe_eventsub_text(name, maximum=100) or not isinstance(color, str)
                or color not in {"BLUE", "PINK"}):
            raise TwitchEventSubError("EventSub prediction outcome identity is invalid.")
        outcome_ids.add(oid)
        users, points = outcome.get("users"), outcome.get("channel_points")
        if (isinstance(users, bool) or not isinstance(users, int) or not 0 <= users <= 100000000
                or isinstance(points, bool) or not isinstance(points, int) or not 0 <= points <= 1000000000000
                or points < users):
            raise TwitchEventSubError("EventSub prediction outcome totals are invalid.")
        normalized.append({"id": oid, "title": name, "color": color, "users": users, "channel_points": points})
    data = {"broadcaster_user_id": broadcaster_user_id, "id": prediction_id,
            "title": title, "outcomes": normalized}
    for field in ("started_at", "locks_at"):
        data[field] = _validated_eventsub_timestamp(event.get(field), "prediction " + field)
    started = _eventsub_timestamp_datetime(data["started_at"])
    locks = _eventsub_timestamp_datetime(data["locks_at"])
    if locks < started:
        raise TwitchEventSubError("EventSub prediction lock time precedes its start.")
    if event_type in {"channel.prediction.lock", "channel.prediction.end"}:
        data["locked_at"] = _validated_eventsub_timestamp(event.get("locked_at"), "prediction locked_at")
        locked = _eventsub_timestamp_datetime(data["locked_at"])
        if locked < started or locked < locks:
            raise TwitchEventSubError("EventSub prediction lock timestamp is inconsistent.")
    elif event.get("locked_at") is not None:
        raise TwitchEventSubError("An unlocked EventSub prediction cannot include a lock timestamp.")
    if event_type == "channel.prediction.end":
        data["ended_at"] = _validated_eventsub_timestamp(event.get("ended_at"), "prediction ended_at")
        ended = _eventsub_timestamp_datetime(data["ended_at"])
        if ended < locked:
            raise TwitchEventSubError("EventSub prediction end timestamp precedes its lock.")
        winning = event.get("winning_outcome_id")
        if winning is not None and (not _safe_eventsub_text(winning, maximum=256) or winning not in outcome_ids):
            raise TwitchEventSubError("EventSub prediction winning outcome is invalid.")
        data["winning_outcome_id"] = winning
        top = event.get("top_predictors", [])
        if not isinstance(top, list) or len(top) > 10:
            raise TwitchEventSubError("EventSub prediction top predictors are invalid.")
        clean_top = []
        for predictor in top:
            predictor = _object(predictor, "top predictor")
            user_id, login, name = predictor.get("user_id"), predictor.get("user_login"), predictor.get("user_name")
            used, won = predictor.get("channel_points_used"), predictor.get("channel_points_won")
            if (not _safe_twitch_user_id(user_id)
                    or not isinstance(login, str)
                    or not re.fullmatch(r"[A-Za-z0-9_]{1,25}", login, flags=re.ASCII)
                    or not _safe_eventsub_text(name, maximum=128)
                    or isinstance(used, bool) or not isinstance(used, int) or not 0 <= used <= 1000000000000
                    or isinstance(won, bool) or not isinstance(won, int) or not 0 <= won <= 1000000000000):
                raise TwitchEventSubError("EventSub prediction top predictor is invalid.")
            clean_top.append({"user_id": user_id, "user_login": login, "user_name": name,
                              "channel_points_used": used, "channel_points_won": won})
        data["top_predictors"] = clean_top
    elif any(event.get(field) is not None for field in ("ended_at", "winning_outcome_id", "top_predictors")):
        raise TwitchEventSubError("A non-ended EventSub prediction cannot include end details.")
    occurred_at = data.get("ended_at", data.get("locked_at", data["started_at"]))
    return NormalizedEvent(provider="twitch", platform="twitch", event_type=event_type,
        channel_id=broadcaster_user_id, account_id=broadcaster_user_id, actor_id=None,
        occurred_at=occurred_at, delivery_id=delivery_id, data=data)


def normalize_poll_notification(frame: dict[str, Any], *, broadcaster_user_id: str) -> NormalizedEvent:
    frame = _object(frame, "frame")
    metadata = _object(frame.get("metadata"), "metadata")
    event_type = metadata.get("subscription_type")
    if (metadata.get("message_type") != "notification"
            or not isinstance(event_type, str) or event_type not in POLL_EVENT_TYPES
            or metadata.get("subscription_version") != POLL_EVENT_VERSION):
        raise TwitchEventSubError("EventSub notification is not a supported poll event.")
    delivery_id = metadata.get("message_id")
    if not _safe_eventsub_text(delivery_id, maximum=256):
        raise TwitchEventSubError("EventSub delivery identity is invalid.")
    event = _object(_object(frame.get("payload"), "payload").get("event"), "poll event")
    if not _safe_twitch_user_id(broadcaster_user_id) or event.get("broadcaster_user_id") != broadcaster_user_id:
        raise TwitchEventSubError("EventSub poll notification is for a different broadcaster.")
    poll_id, title, status = event.get("id"), event.get("title"), event.get("status")
    expected_statuses = {"ACTIVE"} if event_type in {"channel.poll.begin", "channel.poll.progress"} else {"COMPLETED", "ARCHIVED"}
    if (not _safe_eventsub_text(poll_id, maximum=256) or not _safe_eventsub_text(title, maximum=500)
            or not isinstance(status, str) or status not in expected_statuses):
        raise TwitchEventSubError("EventSub poll identity, title or lifecycle status is invalid.")
    choices = event.get("choices")
    if not isinstance(choices, list) or not 2 <= len(choices) <= 5:
        raise TwitchEventSubError("EventSub poll choices are invalid.")
    normalized, ids, total = [], set(), 0
    for choice in choices:
        choice = _object(choice, "poll choice")
        cid, ctitle = choice.get("id"), choice.get("title")
        if not _safe_eventsub_text(cid, maximum=256) or cid in ids or not _safe_eventsub_text(ctitle, maximum=100):
            raise TwitchEventSubError("EventSub poll choice identity is invalid.")
        ids.add(cid)
        item = {"id": cid, "title": ctitle}
        for field in ("votes", "channel_points_votes", "bits_votes"):
            value = choice.get(field, 0)
            if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= 100000000:
                raise TwitchEventSubError("EventSub poll vote count is invalid.")
            item[field] = value
        if item["channel_points_votes"] + item["bits_votes"] > item["votes"]:
            raise TwitchEventSubError("EventSub poll paid vote counts exceed the total choice votes.")
        total += item["votes"]
        normalized.append(item)
    data = {"broadcaster_user_id": broadcaster_user_id, "id": poll_id, "title": title,
            "status": status, "choices": normalized, "total_votes": total}
    for field in ("bits_voting", "channel_points_voting"):
        voting = _object(event.get(field), field)
        enabled, amount = voting.get("is_enabled"), voting.get("amount_per_vote")
        if (not isinstance(enabled, bool) or isinstance(amount, bool)
                or not isinstance(amount, int) or not 0 <= amount <= 1000000
                or (enabled and amount < 1) or (not enabled and amount != 0)):
            raise TwitchEventSubError("EventSub poll voting configuration is invalid.")
        data[field] = {"is_enabled": enabled, "amount_per_vote": amount}
    for field in ("started_at", "ends_at"):
        data[field] = _validated_eventsub_timestamp(event.get(field), "poll " + field)
    if _eventsub_timestamp_datetime(data["ends_at"]) < _eventsub_timestamp_datetime(data["started_at"]):
        raise TwitchEventSubError("Poll end deadline cannot precede its start.")
    if event_type == "channel.poll.end":
        data["ended_at"] = _validated_eventsub_timestamp(event.get("ended_at"), "poll end")
        if _eventsub_timestamp_datetime(data["ended_at"]) < _eventsub_timestamp_datetime(data["started_at"]):
            raise TwitchEventSubError("Poll end timestamp cannot precede its start.")
        winner = event.get("winning_vote_id")
        if winner is not None and (not _safe_eventsub_text(winner, maximum=256) or winner not in ids):
            raise TwitchEventSubError("EventSub poll winning choice is invalid.")
        data["winning_vote_id"] = winner
    elif event.get("ended_at") is not None or event.get("winning_vote_id") is not None:
        raise TwitchEventSubError("An active EventSub poll cannot include end details.")
    return NormalizedEvent(provider="twitch", platform="twitch", event_type=event_type,
        channel_id=broadcaster_user_id, account_id=broadcaster_user_id, actor_id=None,
        occurred_at=data.get("ended_at") if event_type == "channel.poll.end" else data["started_at"],
        delivery_id=delivery_id, data=data)


def normalize_cheer_notification(frame: dict[str, Any], *, broadcaster_user_id: str) -> NormalizedEvent:
    frame = _object(frame, "frame")
    metadata = _object(frame.get("metadata"), "metadata")
    if (metadata.get("message_type") != "notification" or metadata.get("subscription_type") != CHEER_EVENT_TYPE
            or metadata.get("subscription_version") != CHEER_EVENT_VERSION):
        raise TwitchEventSubError("EventSub notification is not a supported cheer event.")
    delivery_id = metadata.get("message_id")
    if not _safe_eventsub_text(delivery_id, maximum=256):
        raise TwitchEventSubError("EventSub delivery identity is invalid.")
    event = _object(_object(frame.get("payload"), "payload").get("event"), "cheer event")
    if not _safe_twitch_user_id(broadcaster_user_id) or event.get("broadcaster_user_id") != broadcaster_user_id:
        raise TwitchEventSubError("EventSub cheer notification is for a different broadcaster.")
    bits, message, anonymous = event.get("bits"), event.get("message"), event.get("is_anonymous")
    if isinstance(bits, bool) or not isinstance(bits, int) or not 1 <= bits <= 10000000:
        raise TwitchEventSubError("EventSub cheer bit amount is invalid.")
    if not _safe_eventsub_text(message, maximum=5000, allow_empty=True) or not isinstance(anonymous, bool):
        raise TwitchEventSubError("EventSub cheer details are invalid.")
    data = {"broadcaster_user_id": broadcaster_user_id, "bits": bits, "message": message, "is_anonymous": anonymous}
    for key in ("broadcaster_user_login", "broadcaster_user_name"):
        if not _safe_eventsub_text(event.get(key), maximum=256):
            raise TwitchEventSubError("EventSub cheer broadcaster details are invalid.")
        data[key] = event[key]
    user_id = event.get("user_id")
    if anonymous:
        if any(event.get(key) is not None for key in ("user_id", "user_login", "user_name")):
            raise TwitchEventSubError("Anonymous EventSub cheer must not expose a user identity.")
        data.update({"user_id": None, "user_login": None, "user_name": None})
    else:
        if not _safe_twitch_user_id(user_id):
            raise TwitchEventSubError("EventSub cheer user identity is invalid.")
        for key in ("user_login", "user_name"):
            if not _safe_eventsub_text(event.get(key), maximum=256):
                raise TwitchEventSubError("EventSub cheer user details are invalid.")
            data[key] = event[key]
        data["user_id"] = user_id
    occurred_at = _validated_eventsub_timestamp(metadata.get("message_timestamp"), "cheer")
    return NormalizedEvent(provider="twitch", platform="twitch", event_type=CHEER_EVENT_TYPE,
        channel_id=broadcaster_user_id, account_id=broadcaster_user_id, actor_id=user_id,
        occurred_at=occurred_at, delivery_id=delivery_id, data=data)


def normalize_stream_lifecycle_notification(frame: dict[str, Any], *,
                                            broadcaster_user_id: str) -> NormalizedEvent:
    frame = _object(frame, "frame")
    metadata = _object(frame.get("metadata"), "metadata")
    event_type = metadata.get("subscription_type")
    if (metadata.get("message_type") != "notification"
            or not isinstance(event_type, str) or event_type not in STREAM_EVENT_TYPES):
        raise TwitchEventSubError("EventSub notification is not a supported stream lifecycle event.")
    if metadata.get("subscription_version") != "1":
        raise TwitchEventSubError("EventSub stream lifecycle version is unsupported.")
    delivery_id = metadata.get("message_id")
    if not _safe_eventsub_text(delivery_id, maximum=256):
        raise TwitchEventSubError("EventSub delivery identity is invalid.")
    payload = _object(frame.get("payload"), "payload")
    event = _object(payload.get("event"), "stream event")
    if (not _safe_twitch_user_id(broadcaster_user_id)
            or not _safe_twitch_user_id(event.get("broadcaster_user_id"))
            or event.get("broadcaster_user_id") != broadcaster_user_id):
        raise TwitchEventSubError("EventSub stream notification is for a different broadcaster.")
    login = event.get("broadcaster_user_login")
    display = event.get("broadcaster_user_name")
    stream_id = event.get("id")
    if (not _safe_eventsub_text(stream_id, maximum=256)
            or not _safe_eventsub_text(login, maximum=256)
            or not _safe_eventsub_text(display, maximum=256)):
        raise TwitchEventSubError("EventSub stream identity or broadcaster metadata is incomplete.")
    data = {"broadcaster_user_id": broadcaster_user_id,
            "broadcaster_user_login": login, "broadcaster_user_name": display,
            "stream_id": stream_id}
    if event_type == STREAM_ONLINE_TYPE:
        stream_type = event.get("type")
        if not isinstance(stream_type, str) or stream_type not in {
                "live", "playlist", "watch_party", "premiere", "rerun"}:
            raise TwitchEventSubError("EventSub stream type is invalid.")
        started_at = _validated_eventsub_timestamp(event.get("started_at"), "stream start")
        data.update({"stream_type": stream_type, "started_at": started_at})
        occurred_at = started_at
    else:
        # stream.offline has no started_at or stream type fields. Reject an
        # online-shaped envelope instead of silently normalizing mixed data.
        if "started_at" in event or "type" in event:
            raise TwitchEventSubError("EventSub offline stream fields do not match the lifecycle event.")
        occurred_at = _validated_eventsub_timestamp(
            metadata.get("message_timestamp"), "stream offline delivery",
        )
    return NormalizedEvent(
        provider="twitch", platform="twitch", event_type=event_type,
        channel_id=broadcaster_user_id, account_id=broadcaster_user_id, actor_id=None,
        occurred_at=occurred_at, delivery_id=delivery_id, data=data,
    )


_TIMEOUT = (5, 15)
_SUBSCRIPTION_TIMEOUT = (3, 5)  # Bound connect/read stalls for each provider request.
_MAX_SUBSCRIPTION_RESPONSE_BYTES = 1024 * 1024
_MAX_INVENTORY_RESPONSE_BYTES = 4 * 1024 * 1024
_MAX_FRAME_BYTES = 256 * 1024
_MAX_KEEPALIVE_SECONDS = 600


class TwitchEventSubError(RuntimeError):
    """Sanitized EventSub protocol or subscription failure."""


class TwitchEventSubConflictError(TwitchEventSubError):
    """The provider reports a subscription conflict; inventory must be refreshed."""


class TwitchEventSubAuthenticationError(TwitchEventSubError):
    pass


class TwitchEventSubTransientError(TwitchEventSubError):
    pass


class TwitchEventSubShutdownError(TwitchEventSubError):
    """An EventSub operation was abandoned between provider requests."""


class TwitchEventSubDeadlineError(TwitchEventSubTransientError):
    """The bounded EventSub reconciliation budget was exhausted."""


def _object(value: Any, label: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise TwitchEventSubError(f"EventSub {label} is invalid.")
    return value


def _safe_eventsub_text(value: Any, *, maximum: int, allow_empty: bool = False) -> bool:
    """Return whether provider text is bounded, UTF-8-safe and free of controls."""
    return (
        isinstance(value, str)
        and len(value) <= maximum
        and (allow_empty or bool(value.strip()))
        and not any(ord(char) < 32 or 0xD800 <= ord(char) <= 0xDFFF for char in value)
    )



def _close_eventsub_response(response: Any) -> None:
    """Release an HTTP response without masking the request's actual outcome."""
    close = getattr(response, "close", None)
    if callable(close):
        try:
            close()
        except Exception:
            # Cleanup must not replace the original API result or exception.
            pass


def _safe_twitch_user_id(value: Any) -> bool:
    """Twitch account IDs are bounded decimal strings, never arbitrary provider text."""
    return isinstance(value, str) and value.isascii() and value.isdigit() and 1 <= len(value) <= 32

def _eventsub_condition_failure(condition: Any) -> str | None:
    """Return a bounded field/category diagnostic without exposing provider values."""
    pending = [(condition, 0)]
    visited = 0
    while pending:
        current, depth = pending.pop()
        visited += 1
        if visited > 10000 or depth > 32:
            return "condition_structure"
        if type(current) is dict:
            if len(current) > 1024:
                return "condition_structure"
            for key, value in current.items():
                if not _safe_eventsub_text(key, maximum=128):
                    return "condition_key"
                if key.endswith("_user_id"):
                    if not isinstance(value, str):
                        return "condition_user_id_type"
                    if not _safe_twitch_user_id(value):
                        return "condition_user_id_format"
                if type(value) in (dict, list):
                    pending.append((value, depth + 1))
                elif (isinstance(value, str) and len(value) > 4096
                      or value is not None
                      and (type(value) not in (str, int, float, bool)
                           or (type(value) is float and not math.isfinite(value)))):
                    return "condition_value"
        elif type(current) is list:
            if len(current) > 4096:
                return "condition_structure"
            for value in current:
                if type(value) in (dict, list):
                    pending.append((value, depth + 1))
                elif (isinstance(value, str) and len(value) > 4096
                      or value is not None
                      and (type(value) not in (str, int, float, bool)
                           or (type(value) is float and not math.isfinite(value)))):
                    return "condition_value"
        elif current is not None:
            return "condition_structure"
    return None


def _validate_eventsub_condition_account_ids(condition: Any) -> bool:
    """Reject unsafe account IDs and structurally unbounded subscription conditions."""
    return _eventsub_condition_failure(condition) is None


def _reject_eventsub_json_constant(value: str):
    raise ValueError("Invalid JSON constant.")


def _unique_eventsub_json_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON object key.")
        result[key] = value
    return result


def _validate_eventsub_unicode(value: Any) -> None:
    pending = [value]
    while pending:
        current = pending.pop()
        if isinstance(current, str):
            try:
                current.encode("utf-8")
            except UnicodeEncodeError:
                raise TwitchEventSubError("EventSub frame is not valid UTF-8.") from None
        elif isinstance(current, dict):
            pending.extend(current.keys())
            pending.extend(current.values())
        elif isinstance(current, list):
            pending.extend(current)


def parse_eventsub_frame(raw: str | bytes) -> dict[str, Any]:
    if isinstance(raw, bytes):
        if len(raw) > _MAX_FRAME_BYTES:
            raise TwitchEventSubError("EventSub frame exceeds the size limit.")
        try:
            raw = raw.decode("utf-8")
        except UnicodeDecodeError:
            raise TwitchEventSubError("EventSub frame is not valid UTF-8.") from None
    if not isinstance(raw, str):
        raise TwitchEventSubError("EventSub frame is invalid.")
    try:
        encoded_size = len(raw.encode("utf-8"))
    except UnicodeEncodeError:
        raise TwitchEventSubError("EventSub frame is not valid UTF-8.") from None
    if encoded_size > _MAX_FRAME_BYTES:
        raise TwitchEventSubError("EventSub frame exceeds the size limit.")
    try:
        payload = json.loads(
            raw,
            parse_constant=_reject_eventsub_json_constant,
            object_pairs_hook=_unique_eventsub_json_object,
        )
    except (ValueError, TypeError, RecursionError):
        # Deeply nested but size-bounded JSON can exceed the stdlib decoder's
        # recursion limit. Treat it as an invalid frame, not a worker crash.
        raise TwitchEventSubError("EventSub frame is not valid JSON.") from None
    _validate_eventsub_unicode(payload)
    frame = _object(payload, "frame")
    metadata = _object(frame.get("metadata"), "metadata")
    message_type = metadata.get("message_type")
    if (not _safe_eventsub_text(message_type, maximum=64)
            or not message_type.isascii()):
        raise TwitchEventSubError("EventSub message type is invalid.")
    if message_type in {"notification", "session_welcome", "session_reconnect", "revocation"}:
        message_id = metadata.get("message_id")
        if (not _safe_eventsub_text(message_id, maximum=256)
                or not message_id.isascii()):
            raise TwitchEventSubError("EventSub message identity is missing.")
    if message_type == "notification":
        subscription_type = metadata.get("subscription_type")
        subscription_version = metadata.get("subscription_version")
        if (not _safe_eventsub_text(subscription_type, maximum=128)
                or not subscription_type.isascii()):
            raise TwitchEventSubError("EventSub subscription type is invalid.")
        if (not _safe_eventsub_text(subscription_version, maximum=32)
                or not subscription_version.isascii()):
            raise TwitchEventSubError("EventSub subscription version is invalid.")
    return frame


def build_chat_message_subscription(*, broadcaster_user_id: str, bot_user_id: str,
                                     session_id: str) -> dict[str, Any]:
    values = (broadcaster_user_id, bot_user_id, session_id)
    if any(not _safe_eventsub_text(value, maximum=256) for value in values):
        raise ValueError("Verified Twitch broadcaster, bot and session IDs are required.")
    return {
        "type": CHAT_MESSAGE_TYPE,
        "version": CHAT_MESSAGE_VERSION,
        "condition": {
            "broadcaster_user_id": broadcaster_user_id.strip(),
            "user_id": bot_user_id.strip(),
        },
        "transport": {"method": "websocket", "session_id": session_id.strip()},
    }


def build_chat_notification_subscription(*, broadcaster_user_id: str, bot_user_id: str,
                                         session_id: str) -> dict[str, Any]:
    """Subscribe to structured system notices, including Shared Chat raid notices."""
    values = (broadcaster_user_id, bot_user_id, session_id)
    if any(not _safe_eventsub_text(value, maximum=256) for value in values):
        raise ValueError("Verified Twitch broadcaster, bot and session IDs are required.")
    return {"type": CHAT_NOTIFICATION_TYPE, "version": CHAT_NOTIFICATION_VERSION,
            "condition": {"broadcaster_user_id": broadcaster_user_id.strip(), "user_id": bot_user_id.strip()},
            "transport": {"method": "websocket", "session_id": session_id.strip()}}

def normalize_shared_chat_raid_notification(frame: dict[str, Any], *,
                                            broadcaster_user_id: str) -> NormalizedEvent | None:
    """Normalize structured raid notices from channel.chat.notification.

    Twitch uses raid for a notice in the subscribed channel and shared_chat_raid
    when the notice belongs to another participant in the shared-chat session.
    Both carry the same nested raid identity. Never infer a raider from text.
    """
    frame = _object(frame, "frame")
    metadata = _object(frame.get("metadata"), "metadata")
    if metadata.get("message_type") != "notification" or metadata.get("subscription_type") != CHAT_NOTIFICATION_TYPE:
        raise TwitchEventSubError("EventSub notification is not a chat notification.")
    if metadata.get("subscription_version") != CHAT_NOTIFICATION_VERSION:
        raise TwitchEventSubError("EventSub chat notification version is unsupported.")
    delivery_id = metadata.get("message_id")
    if not _safe_eventsub_text(delivery_id, maximum=256):
        raise TwitchEventSubError("EventSub delivery identity is invalid.")
    payload = _object(frame.get("payload"), "payload")
    event = _object(payload.get("event"), "chat notification event")
    if event.get("broadcaster_user_id") != broadcaster_user_id:
        raise TwitchEventSubError("EventSub chat notification is for a different broadcaster.")
    notice_type = event.get("notice_type")
    if not _safe_eventsub_text(notice_type, maximum=64):
        raise TwitchEventSubError("EventSub chat notice type is invalid.")
    if notice_type not in {"raid", "shared_chat_raid"}:
        anonymous = event.get("chatter_is_anonymous")
        chatter_id = event.get("chatter_user_id")
        chatter_login = event.get("chatter_user_login")
        chatter_name = event.get("chatter_user_name")
        if not isinstance(anonymous, bool):
            raise TwitchEventSubError("EventSub chat notice anonymous flag is invalid.")
        if anonymous:
            if any(value is not None for value in (chatter_id, chatter_login, chatter_name)):
                raise TwitchEventSubError("Anonymous EventSub chat notice contains chatter identity.")
        elif (not _safe_twitch_user_id(chatter_id)
              or not _safe_eventsub_text(chatter_login, maximum=256)
              or not _safe_eventsub_text(chatter_name, maximum=256)):
            raise TwitchEventSubError("EventSub chat notice chatter identity is invalid.")
        if (not _safe_twitch_user_id(broadcaster_user_id)
                or not _safe_eventsub_text(event.get("broadcaster_user_login"), maximum=256)
                or not _safe_eventsub_text(event.get("broadcaster_user_name"), maximum=256)):
            raise TwitchEventSubError("EventSub chat notice broadcaster identity is invalid.")
        system_message, color, message_id = event.get("system_message"), event.get("color"), event.get("message_id")
        message = _object(event.get("message"), "chat notice message")
        message_text, fragments = message.get("text"), message.get("fragments")
        if (not _safe_eventsub_text(system_message, maximum=2000, allow_empty=True)
                or not _safe_eventsub_text(color, maximum=32, allow_empty=True)
                or not _safe_eventsub_text(message_id, maximum=256)
                or not _safe_eventsub_text(message_text, maximum=4096, allow_empty=True)
                or not isinstance(fragments, list) or len(fragments) > 100
                or any(not isinstance(item, dict) for item in fragments)):
            raise TwitchEventSubError("EventSub chat notice message is invalid.")
        badges = event.get("badges")
        if not isinstance(badges, list) or len(badges) > 100:
            raise TwitchEventSubError("EventSub chat notice badges are invalid.")
        safe_badges = []
        for badge in badges:
            badge = _object(badge, "chat notice badge")
            safe_badges.append({key: value for key, value in badge.items()
                                if key in {"set_id", "id", "info"}
                                and _safe_eventsub_text(value, maximum=256, allow_empty=True)})
        notice_data = {}
        notice_fields = (
            "sub", "resub", "sub_gift", "community_sub_gift", "gift_paid_upgrade",
            "prime_paid_upgrade", "pay_it_forward", "community_pay_it_forward", "unraid", "announcement",
            "bits_badge_tier", "charity_donation", "watch_streak", "modiversary",
            "gifted_drops_summary", "raid", "shared_chat_sub", "shared_chat_resub",
            "shared_chat_sub_gift", "shared_chat_community_sub_gift",
            "shared_chat_gift_paid_upgrade", "shared_chat_prime_paid_upgrade",
            "shared_chat_pay_it_forward", "shared_chat_announcement",
            "shared_chat_modiversary", "shared_chat_gifted_drops_summary",
        )
        for key in notice_fields:
            value = event.get(key)
            if value is not None:
                if not isinstance(value, dict):
                    raise TwitchEventSubError("EventSub chat notice details are invalid.")
                notice_data[key] = copy.deepcopy(value)
        source = {}
        for suffix in ("user_id", "user_login", "user_name"):
            key = "source_broadcaster_" + suffix
            value = event.get(key)
            if value is not None:
                valid = _safe_twitch_user_id(value) if suffix == "user_id" else _safe_eventsub_text(value, maximum=256)
                if not valid:
                    raise TwitchEventSubError("EventSub shared-chat source identity is invalid.")
            source[key] = value
        source_message_id = event.get("source_message_id")
        if source_message_id is not None and not _safe_eventsub_text(source_message_id, maximum=256):
            raise TwitchEventSubError("EventSub shared-chat source message identity is invalid.")
        is_source_only = event.get("is_source_only")
        if is_source_only is not None and not isinstance(is_source_only, bool):
            raise TwitchEventSubError("EventSub shared-chat source-only flag is invalid.")
        data = {
            "broadcaster_user_id": broadcaster_user_id,
            "broadcaster_user_login": event["broadcaster_user_login"],
            "broadcaster_user_name": event["broadcaster_user_name"],
            "chatter_user_id": chatter_id, "chatter_user_login": chatter_login,
            "chatter_user_name": chatter_name, "chatter_is_anonymous": anonymous,
            "color": color, "badges": safe_badges, "system_message": system_message,
            "message_id": message_id, "message": {"text": message_text, "fragments": copy.deepcopy(fragments)},
            "notice_type": notice_type, "notice_data": notice_data,
            **source, "source_message_id": source_message_id, "is_source_only": is_source_only,
        }
        try:
            if len(json.dumps(data, ensure_ascii=False, allow_nan=False).encode("utf-8")) > 16_384:
                raise TwitchEventSubError("EventSub chat notice details exceed the supported size.")
        except (TypeError, ValueError):
            raise TwitchEventSubError("EventSub chat notice details are invalid.") from None
        timestamp = _validated_eventsub_timestamp(metadata.get("message_timestamp"), "chat notice")
        return NormalizedEvent(provider="twitch", platform="twitch", event_type=CHAT_NOTIFICATION_TYPE,
            channel_id=broadcaster_user_id, account_id=broadcaster_user_id, actor_id=chatter_id,
            occurred_at=timestamp, delivery_id=delivery_id, data=data)
    raid_field = "shared_chat_raid" if notice_type == "shared_chat_raid" else "raid"
    raid = _object(event.get(raid_field), raid_field)
    raider_id, raider_login, raider_name = (
        raid.get("user_id"), raid.get("user_login"), raid.get("user_name"),
    )
    viewers = raid.get("viewer_count")
    if (not _safe_eventsub_text(raider_id, maximum=256)
            or not _safe_eventsub_text(raider_login, maximum=256)
            or not _safe_eventsub_text(raider_name, maximum=256)
            or isinstance(viewers, bool) or not isinstance(viewers, int)
            or not 0 <= viewers <= 10000000):
        raise TwitchEventSubError("EventSub raid notice details are invalid.")

    # These fields identify the channel whose chat originated the notice;
    # they are not the broadcaster who performed the raid.
    origin_values = (
        event.get("source_broadcaster_user_id"),
        event.get("source_broadcaster_user_login"),
        event.get("source_broadcaster_user_name"),
    )
    if any(value is not None for value in origin_values) and not all(
        _safe_eventsub_text(value, maximum=256) for value in origin_values
    ):
        raise TwitchEventSubError("EventSub shared-chat source broadcaster identity is incomplete.")
    target_login = event.get("broadcaster_user_login")
    target_name = event.get("broadcaster_user_name")
    for value in (target_login, target_name):
        if value is not None and not _safe_eventsub_text(value, maximum=256):
            raise TwitchEventSubError("EventSub raid target broadcaster identity is invalid.")
    timestamp = _validated_eventsub_timestamp(
        metadata.get("message_timestamp"), "shared-chat raid", optional=True,
    )

    shared_chat = notice_type == "shared_chat_raid" or origin_values[0] is not None
    return NormalizedEvent(
        provider="twitch", platform="twitch", event_type=RAID_EVENT_TYPE,
        channel_id=broadcaster_user_id, account_id=broadcaster_user_id,
        actor_id=raider_id, occurred_at=timestamp, delivery_id=delivery_id,
        data={
            "from_broadcaster_user_id": raider_id,
            "from_broadcaster_user_login": raider_login,
            "from_broadcaster_user_name": raider_name,
            "to_broadcaster_user_id": broadcaster_user_id,
            "to_broadcaster_user_login": target_login,
            "to_broadcaster_user_name": target_name,
            "viewers": viewers,
            "shared_chat": shared_chat,
            "raid_notice_type": notice_type,
            "source_broadcaster_user_id": origin_values[0],
            "source_broadcaster_user_login": origin_values[1],
            "source_broadcaster_user_name": origin_values[2],
        },
    )

def normalize_chat_notification(frame: dict[str, Any], *,
                                broadcaster_user_id: str,
                                bot_user_id: str) -> NormalizedEvent:
    frame = _object(frame, "frame")
    metadata = _object(frame.get("metadata"), "metadata")
    if metadata.get("message_type") != "notification" or metadata.get("subscription_type") != CHAT_MESSAGE_TYPE:
        raise TwitchEventSubError("EventSub notification is not a chat message.")
    if metadata.get("subscription_version") != CHAT_MESSAGE_VERSION:
        raise TwitchEventSubError("EventSub chat message version is unsupported.")
    delivery_id = metadata.get("message_id")
    if not _safe_eventsub_text(delivery_id, maximum=256):
        raise TwitchEventSubError("EventSub delivery identity is invalid.")
    payload = _object(frame.get("payload"), "payload")
    event = _object(payload.get("event"), "chat event")
    if (not _safe_twitch_user_id(broadcaster_user_id)
            or not _safe_twitch_user_id(event.get("broadcaster_user_id"))
            or event.get("broadcaster_user_id") != broadcaster_user_id):
        raise TwitchEventSubError("EventSub chat notification is for a different broadcaster.")
    if (not _safe_twitch_user_id(event.get("chatter_user_id"))
            or not _safe_twitch_user_id(bot_user_id) or event.get("message") is None):
        raise TwitchEventSubError("EventSub chat event is incomplete.")
    message = _object(event["message"], "message")
    text = message.get("text")
    fragments = message.get("fragments")
    if (not _safe_eventsub_text(text, maximum=4096, allow_empty=True)
            or not isinstance(fragments, list) or len(fragments) > 100):
        raise TwitchEventSubError("EventSub chat text or fragments are invalid.")
    safe_fragments = []
    for fragment in fragments:
        if not isinstance(fragment, dict):
            raise TwitchEventSubError("EventSub chat fragment is invalid.")
        fragment_type = fragment.get("type")
        fragment_text = fragment.get("text")
        if (not isinstance(fragment_type, str)
                or fragment_type not in {"text", "cheermote", "emote", "mention", "gif"}
                or not _safe_eventsub_text(fragment_text, maximum=4096, allow_empty=True)):
            raise TwitchEventSubError("EventSub chat fragment type or text is invalid.")
        # Retain Twitch's typed fragment metadata (emote IDs, cheermote tier,
        # mention identity) while enforcing a strict JSON and aggregate-size bound.
        try:
            encoded_fragment = json.dumps(
                fragment, ensure_ascii=False, allow_nan=False, separators=(",", ":")
            ).encode("utf-8")
        except (TypeError, ValueError, UnicodeError):
            raise TwitchEventSubError("EventSub chat fragment metadata is invalid.") from None
        if len(encoded_fragment) > 4096:
            raise TwitchEventSubError("EventSub chat fragment metadata exceeds its size limit.")
        safe_fragments.append(copy.deepcopy(fragment))
    try:
        if len(json.dumps(safe_fragments, ensure_ascii=False, allow_nan=False).encode("utf-8")) > 16_384:
            raise TwitchEventSubError("EventSub chat fragments exceed the supported size.")
    except (TypeError, ValueError, UnicodeError):
        raise TwitchEventSubError("EventSub chat fragments are invalid.") from None
    actor_id = event.get("chatter_user_id")
    chat_message_id = event.get("message_id")
    if not _safe_eventsub_text(chat_message_id, maximum=256):
        raise TwitchEventSubError("EventSub chat message identity is missing or invalid.")
    reply_data = None
    raw_reply = event.get("reply")
    if raw_reply is not None:
        raw_reply = _object(raw_reply, "chat reply")
        parent_message_id = raw_reply.get("parent_message_id")
        parent_user_id = raw_reply.get("parent_user_id")
        parent_user_login = raw_reply.get("parent_user_login")
        parent_user_name = raw_reply.get("parent_user_name")
        thread_message_id = raw_reply.get("thread_message_id")
        thread_user_id = raw_reply.get("thread_user_id")
        parent_message_body = raw_reply.get("parent_message_body")
        if (not _safe_eventsub_text(parent_message_id, maximum=256)
                or not _safe_twitch_user_id(parent_user_id)
                or not _safe_eventsub_text(parent_user_login, maximum=256)
                or not _safe_eventsub_text(parent_user_name, maximum=256)
                or not _safe_eventsub_text(thread_message_id, maximum=256)
                or not _safe_twitch_user_id(thread_user_id)
                or not _safe_eventsub_text(parent_message_body, maximum=5000, allow_empty=True)):
            raise TwitchEventSubError("EventSub chat reply context is invalid.")
        reply_data = {
            "parent_message_id": parent_message_id,
            "parent_user_id": parent_user_id,
            "parent_user_login": parent_user_login,
            "parent_user_name": parent_user_name,
            "parent_message_body": parent_message_body,
            "thread_message_id": thread_message_id,
            "thread_user_id": thread_user_id,
        }
    login = event.get("chatter_user_login")
    display_name = event.get("chatter_user_name")
    broadcaster_login = event.get("broadcaster_user_login")
    broadcaster_name = event.get("broadcaster_user_name")
    if not _safe_twitch_user_id(actor_id):
        raise TwitchEventSubError("EventSub chatter identity is invalid.")
    # Twitch's channel.chat.message v1 event contract requires both participant
    # login/display-name pairs. Treating them as optional silently drops common
    # Twitch identity variables and makes incomplete provider payloads look valid.
    for value in (login, display_name, broadcaster_login, broadcaster_name):
        if (not isinstance(value, str) or not value.strip() or len(value) > 25
                or any(ord(char) < 32 or 0xD800 <= ord(char) <= 0xDFFF for char in value)):
            raise TwitchEventSubError("EventSub chat participant profile is incomplete or invalid.")
    # Preserve Twitch's message subtype separately from the runtime's
    # generic "chat" message_type. This distinguishes highlighted/sub-only
    # messages and Power-up effects without changing legacy action semantics.
    twitch_message_type = event.get("message_type")
    if twitch_message_type not in {
        "text", "channel_points_highlighted", "channel_points_sub_only",
        "power_ups_message_effect", "power_ups_gigantified_emote",
    }:
        raise TwitchEventSubError("EventSub chat message type is invalid.")
    color = event.get("color")
    if color is not None and (not isinstance(color, str) or len(color) > 16
                              or (color and (len(color) != 7 or not color.startswith("#")
                                             or any(c not in "0123456789abcdefABCDEF" for c in color[1:])))):
        raise TwitchEventSubError("EventSub chat color is invalid.")
    # Twitch channel.chat.message names this field
    # chatter_is_first_time. Keep first_message as a compatibility alias for
    # older normalized producers, but prefer the documented EventSub field.
    first_message = event.get("chatter_is_first_time")
    if first_message is None:
        first_message = event.get("first_message")
    if first_message is not None and not isinstance(first_message, bool):
        raise TwitchEventSubError("EventSub first-message flag is invalid.")
    cheer = event.get("cheer")
    bits = None
    if cheer is not None:
        cheer = _object(cheer, "chat cheer")
        bits = cheer.get("bits")
        if isinstance(bits, bool) or not isinstance(bits, int) or not 1 <= bits <= 2_147_483_647:
            raise TwitchEventSubError("EventSub cheer bit count is invalid.")
    badges = event.get("badges", [])
    if type(badges) is not list or len(badges) > 100:
        raise TwitchEventSubError("EventSub chat badges are invalid.")
    # Broadcaster authority comes from the authenticated EventSub channel
    # identity, never from a badge attached to an arbitrary chatter.
    roles = {"broadcaster"} if actor_id == broadcaster_user_id else set()
    recognized_badges = {"subscriber", "moderator", "vip", "founder"}
    safe_badges = []
    for badge in badges:
        if type(badge) is not dict:
            raise TwitchEventSubError("EventSub chat badge is invalid.")
        set_id = badge.get("set_id")
        badge_id = badge.get("id")
        if (type(set_id) is not str or type(badge_id) is not str
                or not _safe_eventsub_text(set_id, maximum=64)
                or not _safe_eventsub_text(badge_id, maximum=64)):
            raise TwitchEventSubError("EventSub chat badge identity is invalid.")
        info = badge.get("info", "")
        if not _safe_eventsub_text(info, maximum=256, allow_empty=True):
            raise TwitchEventSubError("EventSub chat badge metadata is invalid.")
        safe_badges.append({"set_id": set_id, "id": badge_id, "info": info})
        normalized_badge = set_id.casefold()
        if normalized_badge in recognized_badges:
            roles.add(normalized_badge)
    timestamp = metadata.get("message_timestamp")
    if timestamp is not None:
        timestamp = _validated_eventsub_timestamp(timestamp, "chat")
    return NormalizedEvent(
        provider="twitch", platform="twitch", event_type=CHAT_MESSAGE_TYPE,
        channel_id=broadcaster_user_id, account_id=broadcaster_user_id, actor_id=actor_id,
        occurred_at=timestamp, delivery_id=delivery_id,
        data={
            "message": text,
            "message_fragments": safe_fragments,
            "message_id": chat_message_id,
            **({"reply": reply_data} if reply_data is not None else {}),
            "user": login or display_name or actor_id,
            "user_id": actor_id,
            "user_login": login,
            "user_name": display_name,
            "broadcaster_user_id": broadcaster_user_id,
            "broadcaster_user_login": broadcaster_login,
            "broadcaster_user_name": broadcaster_name,
            "bot_user_id": bot_user_id,
            "message_type": "chat",
            "twitch_message_type": twitch_message_type,
            "roles": sorted(roles),
            "badges": safe_badges,
            "color": color,
            "first_message": first_message,
            "bits": bits,
        },
    )


def plan_subscription_reconciliation(desired: list[dict[str, Any]],
                                      inventory: list[dict[str, Any]], *,
                                      session_id: str) -> dict[str, list[dict[str, Any]]]:
    """Plan safe, deterministic EventSub reconciliation without side effects.

    Only subscriptions attached to the supplied current WebSocket session are
    eligible for matching or stale classification. Other sessions are left
    untouched because their lifecycle may still be active during handoff.
    """
    import json

    if not _safe_eventsub_text(session_id, maximum=256):
        raise ValueError("A valid EventSub session ID is required.")
    if not isinstance(desired, list) or not isinstance(inventory, list):
        raise ValueError("EventSub desired state and inventory must be lists.")
    if len(desired) > 1000 or len(inventory) > 2000:
        raise ValueError("EventSub reconciliation input exceeds its bound.")

    def canonical(value):
        return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)

    def validate_condition(condition, label):
        # The planner is also a public pure helper, so enforce structural
        # limits here rather than relying solely on the bounded Helix reader.
        pending = [(condition, 0)]
        visited = 0
        while pending:
            current, depth = pending.pop()
            visited += 1
            if visited > 10000 or depth > 32:
                raise ValueError("An EventSub condition exceeds its structural bound.")
            if isinstance(current, dict):
                if len(current) > 1024:
                    raise ValueError("An EventSub condition object is too large.")
                for key, value in current.items():
                    if not _safe_eventsub_text(key, maximum=128):
                        raise ValueError("An EventSub condition key is invalid.")
                    if key.endswith("_user_id") and not _safe_twitch_user_id(value):
                        raise ValueError("An EventSub account ID is invalid.")
                    if isinstance(value, (dict, list)):
                        pending.append((value, depth + 1))
                    elif (isinstance(value, str) and len(value) > 4096
                          or value is not None
                          and (not isinstance(value, (str, int, float, bool))
                               or (isinstance(value, float) and not math.isfinite(value)))):
                        raise ValueError("An EventSub condition is not JSON-compatible.")
            elif isinstance(current, list):
                if len(current) > 4096:
                    raise ValueError("An EventSub condition list is too large.")
                for value in current:
                    if isinstance(value, (dict, list)):
                        pending.append((value, depth + 1))
                    elif (isinstance(value, str) and len(value) > 4096
                          or value is not None
                          and (not isinstance(value, (str, int, float, bool))
                               or (isinstance(value, float) and not math.isfinite(value)))):
                        raise ValueError("An EventSub condition is not JSON-compatible.")

    desired_by_key = {}
    for spec in desired:
        if not isinstance(spec, dict):
            raise ValueError("An EventSub desired subscription is invalid.")
        kind, version = spec.get("type"), spec.get("version")
        condition, transport = spec.get("condition"), spec.get("transport")
        if (not _safe_eventsub_text(kind, maximum=128)
                or not _safe_eventsub_text(version, maximum=32)
                or not isinstance(condition, dict) or not isinstance(transport, dict)
                or transport.get("method") != "websocket"):
            raise ValueError("An EventSub desired subscription is invalid.")
        if set(transport) - {"method", "session_id"}:
            raise ValueError("An EventSub desired transport contains unsupported fields.")
        if transport.get("session_id") != session_id:
            raise ValueError("An EventSub desired subscription targets another session.")
        normalized_condition = _normalized_eventsub_condition(kind, condition)
        validate_condition(normalized_condition, "desired")
        try:
            condition_key = canonical(normalized_condition)
        except (TypeError, ValueError):
            raise ValueError("An EventSub desired condition is not JSON-compatible.") from None
        key = (kind, version, condition_key, "websocket", session_id)
        if key in desired_by_key:
            raise ValueError("Duplicate EventSub desired subscription signature.")
        desired_by_key[key] = {
            "type": kind, "version": version, "condition": condition,
            "transport": {"method": "websocket", "session_id": session_id},
        }

    seen_ids = set()
    eligible = []
    unrelated = []
    for record in inventory:
        if not isinstance(record, dict):
            raise ValueError("An EventSub inventory record is invalid.")
        sub_id, kind, version, status = (record.get("id"), record.get("type"),
                                         record.get("version"), record.get("status"))
        condition, transport = record.get("condition"), record.get("transport")
        if (not isinstance(sub_id, str) or not sub_id or len(sub_id) > 256
                or sub_id in seen_ids or not isinstance(kind, str) or not kind
                or not isinstance(version, str) or not version
                or not isinstance(status, str) or not status
                or not isinstance(condition, dict) or not isinstance(transport, dict)
                or not isinstance(transport.get("method"), str)):
            raise ValueError("An EventSub inventory record is invalid.")
        seen_ids.add(sub_id)
        record_session = transport.get("session_id")
        if (not _safe_eventsub_text(sub_id, maximum=256)
                or not _safe_eventsub_text(kind, maximum=128)
                or not _safe_eventsub_text(version, maximum=32)
                or not _safe_eventsub_text(status, maximum=64)):
            raise ValueError("An EventSub inventory record contains invalid metadata.")
        if record_session is not None and not _safe_eventsub_text(record_session, maximum=256):
            raise ValueError("An EventSub inventory session is invalid.")
        normalized_condition = _normalized_eventsub_condition(kind, condition)
        validate_condition(normalized_condition, "inventory")
        try:
            condition_key = canonical(normalized_condition)
        except (TypeError, ValueError):
            raise ValueError("An EventSub inventory condition is not JSON-compatible.") from None
        if record_session != session_id or transport.get("method") != "websocket":
            unrelated.append({"id": sub_id, "type": kind, "status": status,
                              "session_id": record_session})
            continue
        eligible.append((record, (kind, version, condition_key, "websocket", session_id),
                         (kind, condition_key)))

    matched, missing, stale, consumed = [], [], [], set()
    for key in sorted(desired_by_key):
        spec = desired_by_key[key]
        exact = [entry for entry in eligible if entry[1] == key and entry[0]["status"] == "enabled"]
        if exact:
            chosen = min(exact, key=lambda entry: entry[0]["id"])
            matched.append({"desired": spec, "subscription_id": chosen[0]["id"], "status": "enabled"})
            consumed.add(chosen[0]["id"])
        else:
            missing.append(spec)

    desired_families = {(key[0], key[2]) for key in desired_by_key}
    for record, key, family in eligible:
        if family in desired_families and record["id"] not in consumed:
            stale.append({"id": record["id"], "type": record["type"],
                          "version": record["version"], "status": record["status"],
                          "session_id": session_id})
        elif family not in desired_families:
            unrelated.append({"id": record["id"], "type": record["type"],
                              "status": record["status"], "session_id": session_id})
    matched.sort(key=lambda item: (item["desired"]["type"], item["desired"]["version"],
                                   canonical(item["desired"]["condition"])))
    missing.sort(key=lambda item: (item["type"], item["version"], canonical(item["condition"])))
    stale.sort(key=lambda item: (item["type"], item["version"], item["id"]))
    unrelated.sort(key=lambda item: (item["type"], item["id"]))
    return {"matched": matched, "missing": missing, "stale": stale,
            "unrelated": unrelated}


def _safe_subscription_rejection_diagnostic(response) -> str:
    """Map Twitch's bounded rejection body to a fixed, non-sensitive diagnostic."""
    status = getattr(response, "status_code", 0)
    fallback = f"http_{status}" if isinstance(status, int) and 400 <= status <= 599 else "provider_rejection"
    try:
        payload = read_bounded_json(response, 16 * 1024)
    except (requests.RequestException, ValueError, TypeError, UnicodeError, RecursionError):
        return fallback
    if type(payload) is not dict:
        return fallback
    message = payload.get("message")
    if type(message) is not str:
        return fallback
    message = message.casefold()
    if "version" in message and any(word in message for word in ("unsupported", "not supported", "invalid")):
        return "unsupported_version"
    if "scope" in message or "permission" in message or "authorization" in message:
        return "authorization_requirement"
    if "condition" in message and any(word in message for word in ("missing", "invalid", "required", "must")):
        return "invalid_condition"
    if "transport" in message or "session" in message:
        return "invalid_transport"
    if "already exists" in message or "duplicate" in message:
        return "subscription_conflict"
    if "user" in message and ("match" in message or "must be" in message or "same" in message):
        return "authorization_identity"
    return "provider_rejection"


class TwitchEventSubSubscriptionClient:
    """Create Twitch chat, lifecycle and broadcaster event subscriptions on one user-token socket."""

    def __init__(self, client_id: str, token_provider, *, session=None, monotonic=None,
                 expected_user_id: str | None = None):
        if not isinstance(client_id, str) or not client_id.strip() or len(client_id) > 256:
            raise ValueError("A valid Twitch application client ID is required.")
        if not callable(getattr(token_provider, "get_valid_access_token", None)):
            raise ValueError("A Twitch user-token provider is required.")
        if (expected_user_id is not None
                and (not _safe_eventsub_text(expected_user_id, maximum=256))):
            raise ValueError("A valid expected Twitch user ID is required.")
        self.client_id = client_id.strip()
        self.token_provider = token_provider
        self.session = session or requests.Session()
        self._monotonic = monotonic or time.monotonic
        self._identity_lock = threading.RLock()
        self.expected_user_id = expected_user_id

    def bind_user_identity(self, user_id: str) -> None:
        """Pin this Helix subscription client to its owning EventSub socket user."""
        if not _safe_eventsub_text(user_id, maximum=256):
            raise ValueError("A valid expected Twitch user ID is required.")
        with self._identity_lock:
            if self.expected_user_id is not None and self.expected_user_id != user_id:
                raise ValueError("The EventSub subscription client is already bound to another Twitch user.")
            self.expected_user_id = user_id

    def _validate_bound_user_identity(self) -> None:
        with self._identity_lock:
            expected_user_id = self.expected_user_id
        if expected_user_id is None:
            return
        store = getattr(self.token_provider, "store", None)
        status_reader = getattr(store, "status", None)
        if not callable(status_reader):
            raise TwitchEventSubAuthenticationError(
                "Twitch EventSub authorization identity cannot be verified."
            )
        try:
            status = status_reader()
        except Exception:
            raise TwitchEventSubAuthenticationError(
                "Twitch EventSub authorization identity cannot be verified."
            ) from None
        if (not isinstance(status, dict) or status.get("connected") is not True
                or status.get("user_id") != expected_user_id):
            raise TwitchEventSubAuthenticationError(
                "Twitch EventSub authorization no longer matches its connected account."
            )

    def _monotonic_now(self):
        try:
            now = self._monotonic()
        except Exception:
            raise TwitchEventSubTransientError(
                "EventSub monotonic clock is temporarily unavailable."
            ) from None
        if (isinstance(now, bool) or not isinstance(now, (int, float))
                or not math.isfinite(now)):
            raise TwitchEventSubTransientError(
                "EventSub monotonic clock returned an invalid value."
            )
        return float(now)

    def _remaining_timeout(self, deadline):
        if deadline is None:
            return _SUBSCRIPTION_TIMEOUT
        if (isinstance(deadline, bool) or not isinstance(deadline, (int, float))
                or not math.isfinite(deadline)):
            raise TwitchEventSubError("EventSub reconciliation deadline is invalid.")
        remaining = deadline - self._monotonic_now()
        if remaining <= 0:
            raise TwitchEventSubDeadlineError("EventSub reconciliation deadline exceeded.")
        return (max(0.001, min(_SUBSCRIPTION_TIMEOUT[0], remaining)),
                max(0.001, min(_SUBSCRIPTION_TIMEOUT[1], remaining)))

    def _access_token(self, deadline=None):
        """Acquire a bounded, usable bearer token for EventSub Helix requests."""
        # WebSocket sessions are user-owned. A later re-authorization must not
        # silently create subscriptions under a different user on the old
        # session; validate both sides of token refresh just as chat sending does.
        self._validate_bound_user_identity()
        timeout_provider = getattr(
            self.token_provider, "get_valid_access_token_with_timeout_provider", None,
        )
        try:
            if callable(timeout_provider):
                token = timeout_provider(lambda: self._remaining_timeout(deadline))
            else:
                timeout = self._remaining_timeout(deadline)
                bounded = getattr(self.token_provider, "get_valid_access_token_with_timeout", None)
                token = bounded(timeout) if callable(bounded) else self.token_provider.get_valid_access_token()
        except (TwitchUserOAuthTransientError, TwitchEventSubDeadlineError,
                    TwitchEventSubShutdownError):
            raise
        except Exception:
            raise TwitchEventSubAuthenticationError(
                "Twitch user authorization is unavailable."
            ) from None
        if not isinstance(token, str) or not token.strip():
            raise TwitchEventSubAuthenticationError(
                "Twitch user authorization returned an unusable access token."
            )
        self._validate_bound_user_identity()
        return token

    def _create_subscription(self, body: dict[str, Any], *, expected_type: str,
                             session_id: str, deadline=None) -> dict[str, str]:
        if (not isinstance(body, dict)
                or body.get("type") != expected_type
                or not isinstance(body.get("version"), str)
                or not body.get("version")
                or not isinstance(body.get("condition"), dict)
                or not _validate_eventsub_condition_account_ids(body.get("condition"))
                or not isinstance(body.get("transport"), dict)
                or body["transport"].get("method") != "websocket"
                or body["transport"].get("session_id") != session_id
                or set(body["transport"]) != {"method", "session_id"}
                or not _safe_eventsub_text(session_id, maximum=256)):
            raise ValueError("The requested EventSub subscription contract is invalid.")
        timeout = self._remaining_timeout(deadline)
        try:
            token = self._access_token(deadline)
        except TwitchUserOAuthTransientError:
            raise TwitchEventSubTransientError("Twitch user authorization is temporarily unavailable.") from None
        timeout = self._remaining_timeout(deadline)
        try:
            response = self.session.post(
                SUBSCRIPTIONS_URL, json=body,
                headers={"Authorization": "Bearer " + token,
                         "Client-Id": self.client_id, "Content-Type": "application/json"},
                timeout=timeout, stream=True,
            )
        except requests.RequestException:
            raise TwitchEventSubTransientError("Twitch EventSub subscription request failed.") from None
        try:
            if response.status_code == 401:
                error = TwitchEventSubAuthenticationError("Twitch rejected the authorized account.")
                error.safe_diagnostic = "http_401"
                raise error
            if response.status_code == 409:
                error = TwitchEventSubConflictError("Twitch reports an existing EventSub subscription.")
                error.safe_diagnostic = "http_409"
                raise error
            if response.status_code in (408, 425, 429) or response.status_code >= 500:
                error = TwitchEventSubTransientError("Twitch EventSub subscription service is temporarily unavailable.")
                error.safe_diagnostic = f"http_{int(response.status_code)}"
                raise error
            if response.status_code != 202:
                error = TwitchEventSubError("Twitch rejected an EventSub subscription.")
                error.safe_diagnostic = _safe_subscription_rejection_diagnostic(response)
                raise error
            try:
                payload = read_bounded_json(response, _MAX_SUBSCRIPTION_RESPONSE_BYTES)
                records = payload["data"]
                if not isinstance(records, list) or len(records) != 1:
                    raise ValueError
                record = records[0]
                if not isinstance(record, dict):
                    raise ValueError
                subscription_id = record["id"]
                status = record["status"]
                kind = record["type"]
                accepted_version = record["version"]
                accepted_condition = record["condition"]
                transport = record["transport"]
                accepted_method = transport["method"]
                accepted_session = transport["session_id"]
            except requests.RequestException:
                raise TwitchEventSubTransientError("Twitch EventSub subscription response failed.") from None
            except (ValueError, TypeError, KeyError, IndexError, RecursionError):
                error = TwitchEventSubError("Twitch returned an invalid subscription response.")
                error.safe_diagnostic = "create_response"
                raise error from None
            contract_failure = None
            if not _safe_eventsub_text(subscription_id, maximum=256):
                contract_failure = "create_contract_identity"
            elif status != "enabled":
                contract_failure = "create_contract_status"
            elif kind != expected_type:
                contract_failure = "create_contract_type"
            elif (not isinstance(accepted_version, str)
                    or accepted_version != body.get("version")):
                contract_failure = "create_contract_version"
            elif (not isinstance(accepted_condition, dict)
                    or not _validate_eventsub_condition_account_ids(
                        _normalized_eventsub_condition(expected_type, accepted_condition)
                    )
                    or _normalized_eventsub_condition(expected_type, accepted_condition)
                        != _normalized_eventsub_condition(expected_type, body.get("condition", {}))):
                contract_failure = "create_contract_condition"
            elif accepted_method != "websocket" or accepted_session != session_id:
                contract_failure = "create_contract_transport"
            if contract_failure is not None:
                error = TwitchEventSubError(
                    "Twitch did not enable the exact requested EventSub subscription contract."
                )
                error.safe_diagnostic = contract_failure
                raise error
            return {"subscription_id": subscription_id, "status": status,
                    "session_id": accepted_session, "type": expected_type}
        finally:
            _close_eventsub_response(response)

    def list_subscriptions(self, *, status: str | None = None,
                           subscription_type: str | None = None,
                           max_pages: int = 20, should_stop=None,
                           deadline=None) -> list[dict[str, Any]]:
        """Read the authorized account's EventSub inventory with bounded pagination.

        Returns only validated, non-secret subscription metadata. This is
        intentionally read-only; callers must not infer that deletion or
        replacement is safe from an inventory snapshot alone.
        """
        if status is not None and not _safe_eventsub_text(status, maximum=64):
            raise ValueError("A valid EventSub status filter is required.")
        if (subscription_type is not None
                and (not _safe_eventsub_text(subscription_type, maximum=128)
                     or not subscription_type.isascii())):
            raise ValueError("A valid EventSub type filter is required.")
        if isinstance(max_pages, bool) or not isinstance(max_pages, int) or not 1 <= max_pages <= 20:
            raise ValueError("EventSub inventory page bound is invalid.")
        if should_stop is not None and not callable(should_stop):
            raise ValueError("EventSub shutdown callback is invalid.")
        records = []
        seen_record_ids = set()
        cursor = None
        seen_cursors = set()
        for _ in range(max_pages):
            if should_stop is not None and should_stop():
                raise TwitchEventSubShutdownError("EventSub inventory stopped during shutdown.")
            timeout = self._remaining_timeout(deadline)
            try:
                token = self._access_token(deadline)
            except TwitchUserOAuthTransientError:
                raise TwitchEventSubTransientError("Twitch user authorization is temporarily unavailable.") from None
            timeout = self._remaining_timeout(deadline)
            params = {"first": "100"}
            if status is not None:
                params["status"] = status
            if subscription_type is not None:
                # Twitch supports server-side type filtering. Keep the required
                # chat listener independent from unrelated legacy/optional
                # subscription records in the broadcaster's inventory.
                params["type"] = subscription_type
            if cursor is not None:
                params["after"] = cursor
            try:
                response = self.session.get(
                    SUBSCRIPTIONS_URL, params=params,
                    headers={"Authorization": "Bearer " + token,
                             "Client-Id": self.client_id},
                    timeout=timeout, stream=True,
                )
            except requests.RequestException:
                raise TwitchEventSubTransientError("Twitch EventSub inventory request failed.") from None
            try:
                if response.status_code == 401:
                    error = TwitchEventSubAuthenticationError("Twitch rejected the authorized account.")
                    error.safe_diagnostic = "http_401"
                    raise error
                if response.status_code in (408, 425, 429) or response.status_code >= 500:
                    error = TwitchEventSubTransientError("Twitch EventSub inventory is temporarily unavailable.")
                    error.safe_diagnostic = f"http_{int(response.status_code)}"
                    raise error
                if response.status_code != 200:
                    error = TwitchEventSubError("Twitch rejected the EventSub inventory request.")
                    # HTTP status is safe operational metadata; never expose the
                    # provider response body, headers, URL or authorization data.
                    error.safe_diagnostic = f"http_{int(response.status_code)}"
                    raise error
                diagnostic_stage = "inventory_json"
                try:
                    payload = read_bounded_json(response, _MAX_INVENTORY_RESPONSE_BYTES)
                    if should_stop is not None and should_stop():
                        raise TwitchEventSubShutdownError("EventSub inventory stopped during shutdown.")
                    diagnostic_stage = "inventory_page"
                    page = payload["data"]
                    pagination = payload.get("pagination", {})
                    if (not isinstance(page, list) or len(page) > 100
                            or not isinstance(pagination, dict)
                            or set(pagination) - {"cursor"}):
                        raise ValueError
                    for item in page:
                        diagnostic_stage = "inventory_record_shape"
                        if not isinstance(item, dict):
                            raise ValueError
                        diagnostic_stage = "inventory_record_transport"
                        transport = item["transport"]
                        if not isinstance(transport, dict):
                            raise ValueError
                        diagnostic_stage = "inventory_record_condition"
                        condition = item["condition"]
                        if not isinstance(condition, dict):
                            diagnostic_stage = "inventory_record_condition_shape"
                            raise ValueError
                        condition_failure = _eventsub_condition_failure(
                            _normalized_eventsub_condition(item.get("type"), condition)
                        )
                        if condition_failure is not None:
                            diagnostic_stage = "inventory_" + condition_failure
                            raise ValueError
                        diagnostic_stage = "inventory_record_metadata"
                        record = {
                            "id": item["id"], "type": item["type"],
                            "version": item["version"], "status": item["status"],
                            "condition": condition,
                            "transport": {
                                "method": transport["method"],
                                "session_id": transport.get("session_id"),
                            },
                        }
                        if (not _safe_eventsub_text(record["id"], maximum=256)
                                or record["id"] in seen_record_ids
                                or not _safe_eventsub_text(record["type"], maximum=128)
                                or not _safe_eventsub_text(record["version"], maximum=32)
                                or not _safe_eventsub_text(record["status"], maximum=64)):
                            raise ValueError
                        diagnostic_stage = "inventory_record_method"
                        method = record["transport"]["method"]
                        if not isinstance(method, str) or method not in {"websocket", "webhook", "conduit"}:
                            raise ValueError
                        diagnostic_stage = "inventory_record_session"
                        session = record["transport"]["session_id"]
                        if session is not None and not _safe_eventsub_text(session, maximum=256):
                            raise ValueError
                        if method == "websocket" and not session:
                            raise ValueError
                        if method != "websocket" and session is not None:
                            raise ValueError
                        seen_record_ids.add(record["id"])
                        records.append(record)
                    diagnostic_stage = "inventory_cursor"
                    next_cursor = pagination.get("cursor")
                    if next_cursor is None:
                        return records
                    if (not _safe_eventsub_text(next_cursor, maximum=2048)
                            or next_cursor in seen_cursors or next_cursor == cursor):
                        raise ValueError
                    seen_cursors.add(next_cursor)
                    cursor = next_cursor
                except TwitchEventSubShutdownError:
                    raise
                except requests.RequestException:
                    error = TwitchEventSubTransientError("Twitch EventSub inventory response failed.")
                    error.safe_diagnostic = "inventory_transport"
                    raise error from None
                except (ValueError, TypeError, KeyError, RecursionError):
                    error = TwitchEventSubError("Twitch returned an invalid EventSub inventory.")
                    error.safe_diagnostic = diagnostic_stage
                    raise error from None
            finally:
                _close_eventsub_response(response)
        raise TwitchEventSubError("Twitch EventSub inventory exceeded the pagination limit.")

    def reconcile_subscriptions(self, desired: list[dict[str, Any]], *,
                                session_id: str, max_conflict_retries: int = 2,
                                should_stop=None, timeout_seconds: float = 45.0
                                ) -> dict[str, Any]:
        """Create missing current-session subscriptions after a fresh inventory read.

        This operation never deletes subscriptions. A provider conflict triggers
        a bounded inventory refresh; it is accepted only if the exact desired
        subscription is now enabled. Other conflicts fail closed.
        """
        if (isinstance(max_conflict_retries, bool)
                or not isinstance(max_conflict_retries, int)
                or not 0 <= max_conflict_retries <= 3):
            raise ValueError("EventSub conflict retry bound is invalid.")
        if should_stop is not None and not callable(should_stop):
            raise ValueError("EventSub shutdown callback is invalid.")
        if (isinstance(timeout_seconds, bool) or not isinstance(timeout_seconds, (int, float))
                or not math.isfinite(timeout_seconds)
                or not 1 <= timeout_seconds <= 180):
            raise ValueError("EventSub reconciliation timeout is invalid.")
        import json
        deadline = self._monotonic_now() + float(timeout_seconds)
        def check_shutdown():
            if should_stop is not None and should_stop():
                raise TwitchEventSubShutdownError("EventSub reconciliation stopped during shutdown.")
            self._remaining_timeout(deadline)
        # Validate and normalize the desired specifications before any network call.
        plan_subscription_reconciliation(desired, [], session_id=session_id)
        check_shutdown()
        desired_types = {item["type"] for item in desired}
        # A single-type reconciliation (especially channel.chat.message) must
        # not depend on validating unrelated EventSub families. Twitch applies
        # this filter server-side before returning the inventory.
        inventory = self.list_subscriptions(
            subscription_type=next(iter(desired_types)) if len(desired_types) == 1 else None,
            should_stop=should_stop, deadline=deadline,
        )
        check_shutdown()
        plan = plan_subscription_reconciliation(desired, inventory, session_id=session_id)
        created = []
        outcomes = [
            {"type": item["desired"]["type"], "version": item["desired"]["version"],
             "condition": item["desired"]["condition"], "status": "matched",
             "subscription_id": item["subscription_id"]}
            for item in plan["matched"]
        ]
        # Keep locally acknowledged creations authoritative during this call.
        # A concurrent provider inventory refresh may lag behind a successful
        # create; dropping those records could make the final plan report a
        # subscription we just created as missing.
        confirmed_created_inventory = []
        conflicts = 0
        for candidate in list(plan["missing"]):
            check_shutdown()
            candidate_conflicts = 0
            body = {
                "type": candidate["type"], "version": candidate["version"],
                "condition": candidate["condition"],
                "transport": candidate["transport"],
            }
            while True:
                try:
                    check_shutdown()
                    result = self._create_subscription(
                        body, expected_type=candidate["type"], session_id=session_id,
                        deadline=deadline,
                    )
                    created.append(result)
                    check_shutdown()
                    confirmed_record = {
                        "id": result["subscription_id"], "type": candidate["type"],
                        "version": candidate["version"], "status": "enabled",
                        "condition": candidate["condition"],
                        "transport": candidate["transport"],
                    }
                    confirmed_created_inventory.append(confirmed_record)
                    inventory.append(confirmed_record)
                    outcomes.append({
                        "type": candidate["type"], "version": candidate["version"],
                        "condition": candidate["condition"], "status": "created",
                        "subscription_id": result["subscription_id"],
                    })
                    break
                except TwitchEventSubShutdownError:
                    raise
                except TwitchEventSubConflictError:
                    check_shutdown()
                    if candidate_conflicts >= max_conflict_retries:
                        raise
                    candidate_conflicts += 1
                    conflicts += 1
                    inventory = self.list_subscriptions(
                        subscription_type=next(iter(desired_types)) if len(desired_types) == 1 else None,
                        should_stop=should_stop, deadline=deadline,
                    )
                    check_shutdown()
                    inventory_ids = {item["id"] for item in inventory}
                    inventory.extend(
                        item for item in confirmed_created_inventory
                        if item["id"] not in inventory_ids
                    )
                    refreshed = plan_subscription_reconciliation(
                        desired, inventory, session_id=session_id,
                    )
                    recovered_match = next((
                        item for item in refreshed["matched"]
                        if item["desired"]["type"] == candidate["type"]
                        and item["desired"]["version"] == candidate["version"]
                        and item["desired"]["condition"] == candidate["condition"]
                    ), None)
                    if recovered_match is not None:
                        outcomes.append({
                            "type": candidate["type"], "version": candidate["version"],
                            "condition": candidate["condition"], "status": "matched_after_conflict",
                            "subscription_id": recovered_match["subscription_id"],
                        })
                        break
                    # A conflict without an exact enabled inventory match is
                    # not success; retry only this candidate within its budget.
                    if any(item["type"] == candidate["type"]
                           and item["version"] == candidate["version"]
                           and item["condition"] == candidate["condition"]
                           for item in refreshed["missing"]):
                        if candidate_conflicts >= max_conflict_retries:
                            raise
                        continue
                    raise TwitchEventSubError(
                        "EventSub conflict recovery could not classify the desired subscription."
                    )
        final_plan = plan_subscription_reconciliation(desired, inventory, session_id=session_id)
        outcome_keys = {
            (item["type"], item["version"],
             json.dumps(item["condition"], sort_keys=True, separators=(",", ":")))
            for item in outcomes
        }
        for item in final_plan["missing"]:
            key = (item["type"], item["version"],
                   __import__("json").dumps(item["condition"], sort_keys=True, separators=(",", ":")))
            if key not in outcome_keys:
                outcomes.append({
                    "type": item["type"], "version": item["version"],
                    "condition": item["condition"], "status": "missing",
                })
        return {"matched": final_plan["matched"], "missing": final_plan["missing"],
                "stale": final_plan["stale"], "unrelated": final_plan["unrelated"],
                "created": created, "outcomes": outcomes,
                "conflicts_recovered": conflicts}

    def subscribe_chat_messages(self, *, broadcaster_user_id: str, bot_user_id: str,
                                session_id: str) -> dict[str, str]:
        body = build_chat_message_subscription(
            broadcaster_user_id=broadcaster_user_id,
            bot_user_id=bot_user_id, session_id=session_id,
        )
        return self._create_subscription(body, expected_type=CHAT_MESSAGE_TYPE,
                                         session_id=session_id)

    def subscribe_ad_break_begin(self, *, broadcaster_user_id: str, session_id: str) -> dict[str, str]:
        body = build_ad_break_begin_subscription(
            broadcaster_user_id=broadcaster_user_id, session_id=session_id,
        )
        return self._create_subscription(
            body, expected_type=AD_BREAK_BEGIN_TYPE, session_id=session_id,
        )

    def subscribe_follows(self, *, broadcaster_user_id: str, moderator_user_id: str, session_id: str) -> dict[str, str]:
        body = build_follow_subscription(
            broadcaster_user_id=broadcaster_user_id,
            moderator_user_id=moderator_user_id, session_id=session_id,
        )
        return self._create_subscription(body, expected_type=FOLLOW_EVENT_TYPE, session_id=session_id)

    def subscribe_raids(self, *, broadcaster_user_id: str, session_id: str) -> dict[str, str]:
        body = build_raid_subscription(broadcaster_user_id=broadcaster_user_id, session_id=session_id)
        return self._create_subscription(body, expected_type=RAID_EVENT_TYPE, session_id=session_id)

    def subscribe_automod_messages(self, *, broadcaster_user_id: str,
                                    moderator_user_id: str, session_id: str) -> dict[str, dict[str, str]]:
        """Subscribe to held AutoMod messages and their approval/denial updates."""
        results = {}
        for event_type in sorted(AUTOMOD_MESSAGE_EVENT_TYPES):
            body = build_automod_message_subscription(
                event_type=event_type, broadcaster_user_id=broadcaster_user_id,
                moderator_user_id=moderator_user_id, session_id=session_id,
            )
            results[event_type] = self._create_subscription(
                body, expected_type=event_type, session_id=session_id.strip(),
            )
        return results

    def subscribe_moderation(self, *, broadcaster_user_id: str,
                             session_id: str) -> dict[str, dict[str, str]]:
        results = {}
        for event_type in sorted(BAN_EVENT_TYPES):
            body = build_ban_subscription(event_type=event_type,
                broadcaster_user_id=broadcaster_user_id, session_id=session_id)
            results[event_type] = self._create_subscription(
                body, expected_type=event_type, session_id=session_id.strip())
        return results

    def subscribe_reward_redemptions(self, *, broadcaster_user_id: str, session_id: str) -> dict[str, str]:
        """Subscribe to both new redemptions and subsequent status updates."""
        if (not _safe_twitch_user_id(broadcaster_user_id)
                or not _safe_eventsub_text(session_id, maximum=256)):
            raise ValueError("Verified Twitch broadcaster and session IDs are required.")
        result = {}
        for event_type in (REWARD_REDEMPTION_TYPE, REWARD_REDEMPTION_UPDATE_TYPE):
            body = {
                "type": event_type, "version": "1",
                "condition": {"broadcaster_user_id": broadcaster_user_id.strip()},
                "transport": {"method": "websocket", "session_id": session_id.strip()},
            }
            result[event_type] = self._create_subscription(
                body, expected_type=event_type, session_id=session_id.strip(),
            )
        return result[REWARD_REDEMPTION_TYPE]

    def subscribe_hype_train(self, *, broadcaster_user_id: str, session_id: str) -> dict[str, dict[str, str]]:
        results = {}
        for event_type in sorted(HYPE_TRAIN_EVENT_TYPES):
            body = {"type": event_type, "version": HYPE_TRAIN_EVENT_VERSION, "condition": {"broadcaster_user_id": broadcaster_user_id}, "transport": {"method": "websocket", "session_id": session_id}}
            results[event_type] = self._create_subscription(body, expected_type=event_type, session_id=session_id)
        return results



    def subscribe_chat_settings_update(self, *, broadcaster_user_id: str, user_id: str, session_id: str) -> dict[str, str]:
        if (not _safe_twitch_user_id(broadcaster_user_id) or not _safe_twitch_user_id(user_id)
                or not _safe_eventsub_text(session_id, maximum=256)):
            raise ValueError("Verified Twitch broadcaster, chat user and session IDs are required.")
        body = {"type": CHAT_SETTINGS_UPDATE_TYPE, "version": CHAT_SETTINGS_UPDATE_VERSION,
                "condition": {"broadcaster_user_id": broadcaster_user_id.strip(), "user_id": user_id.strip()},
                "transport": {"method": "websocket", "session_id": session_id.strip()}}
        return self._create_subscription(body, expected_type=CHAT_SETTINGS_UPDATE_TYPE, session_id=session_id)

    def subscribe_vips(self, *, broadcaster_user_id: str, session_id: str) -> dict[str, dict[str, str]]:
        if not _safe_twitch_user_id(broadcaster_user_id) or not _safe_eventsub_text(session_id, maximum=256):
            raise ValueError("Verified Twitch broadcaster and session IDs are required.")
        results = {}
        for event_type in sorted(VIP_EVENT_TYPES):
            body = {"type": event_type, "version": VIP_EVENT_VERSION,
                    "condition": {"broadcaster_user_id": broadcaster_user_id.strip()},
                    "transport": {"method": "websocket", "session_id": session_id.strip()}}
            results[event_type] = self._create_subscription(body, expected_type=event_type, session_id=session_id)
        return results

    def subscribe_chat_message_moderation(self, *, broadcaster_user_id: str, user_id: str, session_id: str) -> dict[str, dict[str, str]]:
        results = {}
        for event_type in sorted(CHAT_MESSAGE_MODERATION_EVENT_TYPES):
            body = build_chat_message_moderation_subscription(event_type=event_type,
                broadcaster_user_id=broadcaster_user_id, user_id=user_id, session_id=session_id)
            results[event_type] = self._create_subscription(body, expected_type=event_type, session_id=session_id)
        return results

    def subscribe_chat_message_delete(self, *, broadcaster_user_id: str, user_id: str, session_id: str) -> dict[str, str]:
        if (not _safe_twitch_user_id(broadcaster_user_id) or not _safe_twitch_user_id(user_id)
                or not _safe_eventsub_text(session_id, maximum=256)):
            raise ValueError("Verified Twitch broadcaster, chat user and session IDs are required.")
        body = {"type": CHAT_MESSAGE_DELETE_TYPE, "version": CHAT_MESSAGE_DELETE_VERSION,
                "condition": {"broadcaster_user_id": broadcaster_user_id.strip(), "user_id": user_id.strip()},
                "transport": {"method": "websocket", "session_id": session_id.strip()}}
        return self._create_subscription(body, expected_type=CHAT_MESSAGE_DELETE_TYPE, session_id=session_id)

    def subscribe_chat_clear(self, *, broadcaster_user_id: str, user_id: str, session_id: str) -> dict[str, dict[str, str]]:
        if (not _safe_twitch_user_id(broadcaster_user_id) or not _safe_twitch_user_id(user_id)
                or not _safe_eventsub_text(session_id, maximum=256)):
            raise ValueError("Verified Twitch broadcaster, chat user and session IDs are required.")
        results = {}
        for event_type in sorted(CHAT_CLEAR_EVENT_TYPES):
            body = {"type": event_type, "version": CHAT_CLEAR_EVENT_VERSION,
                    "condition": {"broadcaster_user_id": broadcaster_user_id.strip(), "user_id": user_id.strip()},
                    "transport": {"method": "websocket", "session_id": session_id.strip()}}
            results[event_type] = self._create_subscription(body, expected_type=event_type, session_id=session_id)
        return results

    def subscribe_warnings(self, *, broadcaster_user_id: str, moderator_user_id: str, session_id: str) -> dict[str, dict[str, str]]:
        if (not _safe_twitch_user_id(broadcaster_user_id) or not _safe_twitch_user_id(moderator_user_id) or not _safe_eventsub_text(session_id, maximum=256)):
            raise ValueError("Verified Twitch broadcaster, moderator and session IDs are required.")
        results = {}
        for event_type in sorted(WARNING_EVENT_TYPES):
            body = {"type": event_type, "version": WARNING_EVENT_VERSION,
                "condition": {"broadcaster_user_id": broadcaster_user_id.strip(), "moderator_user_id": moderator_user_id.strip()},
                "transport": {"method": "websocket", "session_id": session_id.strip()}}
            results[event_type] = self._create_subscription(body, expected_type=event_type, session_id=session_id)
        return results

    def subscribe_unban_requests(self, *, broadcaster_user_id: str, moderator_user_id: str, session_id: str) -> dict[str, dict[str, str]]:
        if (not _safe_twitch_user_id(broadcaster_user_id) or not _safe_twitch_user_id(moderator_user_id)
                or not _safe_eventsub_text(session_id, maximum=256)):
            raise ValueError("Verified Twitch broadcaster, moderator and session IDs are required.")
        results = {}
        for event_type in sorted(UNBAN_REQUEST_EVENT_TYPES):
            body = {"type": event_type, "version": UNBAN_REQUEST_EVENT_VERSION,
                    "condition": {"broadcaster_user_id": broadcaster_user_id.strip(), "moderator_user_id": moderator_user_id.strip()},
                    "transport": {"method": "websocket", "session_id": session_id.strip()}}
            results[event_type] = self._create_subscription(body, expected_type=event_type, session_id=session_id)
        return results


    def subscribe_suspicious_users(self, *, broadcaster_user_id: str, moderator_user_id: str, session_id: str) -> dict[str, dict[str, str]]:
        if (not _safe_twitch_user_id(broadcaster_user_id) or not _safe_twitch_user_id(moderator_user_id)
                or not _safe_eventsub_text(session_id, maximum=256)):
            raise ValueError("Verified Twitch broadcaster, moderator and session IDs are required.")
        results = {}
        for event_type in sorted(SUSPICIOUS_USER_EVENT_TYPES):
            body = {"type": event_type, "version": SUSPICIOUS_USER_EVENT_VERSION,
                    "condition": {"broadcaster_user_id": broadcaster_user_id.strip(), "moderator_user_id": moderator_user_id.strip()},
                    "transport": {"method": "websocket", "session_id": session_id.strip()}}
            results[event_type] = self._create_subscription(body, expected_type=event_type, session_id=session_id)
        return results


    def subscribe_shield_mode(self, *, broadcaster_user_id: str, moderator_user_id: str,
                              session_id: str) -> dict[str, dict[str, str]]:
        if (not _safe_twitch_user_id(broadcaster_user_id) or not _safe_twitch_user_id(moderator_user_id)
                or not _safe_eventsub_text(session_id, maximum=256)):
            raise ValueError("Verified Twitch broadcaster, moderator and session IDs are required.")
        results = {}
        for event_type in sorted(SHIELD_MODE_EVENT_TYPES):
            body = {"type": event_type, "version": SHIELD_MODE_EVENT_VERSION,
                    "condition": {"broadcaster_user_id": broadcaster_user_id.strip(),
                                  "moderator_user_id": moderator_user_id.strip()},
                    "transport": {"method": "websocket", "session_id": session_id.strip()}}
            results[event_type] = self._create_subscription(body, expected_type=event_type, session_id=session_id)
        return results

    def subscribe_moderator_roles(self, *, broadcaster_user_id: str, session_id: str) -> dict[str, dict[str, str]]:
        if not _safe_twitch_user_id(broadcaster_user_id) or not _safe_eventsub_text(session_id, maximum=256):
            raise ValueError("Verified Twitch broadcaster and session IDs are required.")
        results = {}
        for event_type in sorted(MODERATOR_ROLE_EVENT_TYPES):
            body = {"type": event_type, "version": MODERATOR_ROLE_EVENT_VERSION,
                    "condition": {"broadcaster_user_id": broadcaster_user_id.strip()},
                    "transport": {"method": "websocket", "session_id": session_id.strip()}}
            results[event_type] = self._create_subscription(body, expected_type=event_type, session_id=session_id)
        return results

    def subscribe_shared_chat(self, *, broadcaster_user_id: str, session_id: str) -> dict[str, dict[str, str]]:
        if not _safe_twitch_user_id(broadcaster_user_id) or not _safe_eventsub_text(session_id, maximum=256):
            raise ValueError("Verified Twitch broadcaster and session IDs are required.")
        results = {}
        for event_type in sorted(SHARED_CHAT_EVENT_TYPES):
            body = {"type": event_type, "version": SHARED_CHAT_EVENT_VERSION,
                    "condition": {"broadcaster_user_id": broadcaster_user_id.strip()},
                    "transport": {"method": "websocket", "session_id": session_id.strip()}}
            results[event_type] = self._create_subscription(body, expected_type=event_type, session_id=session_id)
        return results

    def subscribe_guest_star(self, *, broadcaster_user_id: str, moderator_user_id: str,
                             session_id: str) -> dict[str, dict[str, str]]:
        if (not _safe_twitch_user_id(broadcaster_user_id)
                or not _safe_twitch_user_id(moderator_user_id)
                or not _safe_eventsub_text(session_id, maximum=256)):
            raise ValueError("Verified Twitch broadcaster, moderator and session IDs are required.")
        results = {}
        for event_type in sorted(GUEST_STAR_EVENT_TYPES):
            body = {"type": event_type, "version": GUEST_STAR_EVENT_VERSION,
                    "condition": {"broadcaster_user_id": broadcaster_user_id.strip(),
                                  "moderator_user_id": moderator_user_id.strip()},
                    "transport": {"method": "websocket", "session_id": session_id.strip()}}
            results[event_type] = self._create_subscription(
                body, expected_type=event_type, session_id=session_id,
            )
        return results

    def subscribe_shoutouts(self, *, broadcaster_user_id: str, moderator_user_id: str,
                            session_id: str) -> dict[str, dict[str, str]]:
        if (not _safe_twitch_user_id(broadcaster_user_id) or not _safe_twitch_user_id(moderator_user_id)
                or not _safe_eventsub_text(session_id, maximum=256)):
            raise ValueError("Verified Twitch broadcaster, moderator and session IDs are required.")
        results = {}
        for event_type in sorted(SHOUTOUT_EVENT_TYPES):
            body = {"type": event_type, "version": SHOUTOUT_EVENT_VERSION,
                    "condition": {"broadcaster_user_id": broadcaster_user_id.strip(),
                                  "moderator_user_id": moderator_user_id.strip()},
                    "transport": {"method": "websocket", "session_id": session_id.strip()}}
            results[event_type] = self._create_subscription(body, expected_type=event_type, session_id=session_id)
        return results

    def subscribe_stream_marker(self, *, broadcaster_user_id: str, session_id: str) -> dict[str, str]:
        body = {"type": STREAM_MARKER_TYPE, "version": STREAM_MARKER_VERSION,
                "condition": {"user_id": broadcaster_user_id},
                "transport": {"method": "websocket", "session_id": session_id}}
        return self._create_subscription(body, expected_type=STREAM_MARKER_TYPE, session_id=session_id)

    def subscribe_channel_update(self, *, broadcaster_user_id: str, session_id: str) -> dict[str, str]:
        body = {"type": CHANNEL_UPDATE_TYPE, "version": CHANNEL_UPDATE_VERSION,
                "condition": {"broadcaster_user_id": broadcaster_user_id},
                "transport": {"method": "websocket", "session_id": session_id}}
        return self._create_subscription(body, expected_type=CHANNEL_UPDATE_TYPE, session_id=session_id)

    def subscribe_charity(self, *, broadcaster_user_id: str, session_id: str) -> dict[str, dict[str, str]]:
        results = {}
        for event_type in sorted(CHARITY_EVENT_TYPES):
            body = {"type": event_type, "version": CHARITY_EVENT_VERSION,
                    "condition": {"broadcaster_user_id": broadcaster_user_id},
                    "transport": {"method": "websocket", "session_id": session_id}}
            results[event_type] = self._create_subscription(body, expected_type=event_type, session_id=session_id)
        return results

    def subscribe_goals(self, *, broadcaster_user_id: str, session_id: str) -> dict[str, dict[str, str]]:
        results = {}
        for event_type in sorted(GOAL_EVENT_TYPES):
            body = {"type": event_type, "version": GOAL_EVENT_VERSION,
                    "condition": {"broadcaster_user_id": broadcaster_user_id},
                    "transport": {"method": "websocket", "session_id": session_id}}
            results[event_type] = self._create_subscription(body, expected_type=event_type, session_id=session_id)
        return results

    def subscribe_predictions(self, *, broadcaster_user_id: str, session_id: str) -> dict[str, dict[str, str]]:
        results = {}
        for event_type in sorted(PREDICTION_EVENT_TYPES):
            body = {"type": event_type, "version": PREDICTION_EVENT_VERSION,
                    "condition": {"broadcaster_user_id": broadcaster_user_id},
                    "transport": {"method": "websocket", "session_id": session_id}}
            results[event_type] = self._create_subscription(body, expected_type=event_type, session_id=session_id)
        return results

    def subscribe_polls(self, *, broadcaster_user_id: str, session_id: str) -> dict[str, dict[str, str]]:
        results = {}
        for event_type in sorted(POLL_EVENT_TYPES):
            body = {"type": event_type, "version": POLL_EVENT_VERSION, "condition": {"broadcaster_user_id": broadcaster_user_id}, "transport": {"method": "websocket", "session_id": session_id}}
            results[event_type] = self._create_subscription(body, expected_type=event_type, session_id=session_id)
        return results

    def subscribe_cheers(self, *, broadcaster_user_id: str, session_id: str) -> dict[str, str]:
        body = {"type": CHEER_EVENT_TYPE, "version": CHEER_EVENT_VERSION,
                "condition": {"broadcaster_user_id": broadcaster_user_id},
                "transport": {"method": "websocket", "session_id": session_id}}
        return self._create_subscription(body, expected_type=CHEER_EVENT_TYPE, session_id=session_id)

    def subscribe_channel_subscriptions(self, *, broadcaster_user_id: str, session_id: str) -> dict[str, dict[str, str]]:
        """Create broadcaster-authorized subscription notifications on this WebSocket."""
        results = {}
        for event_type in (
            "channel.subscribe", "channel.subscription.gift",
            "channel.subscription.message", "channel.subscription.end",
        ):
            body = {
                "type": event_type, "version": "1",
                "condition": {"broadcaster_user_id": broadcaster_user_id},
                "transport": {"method": "websocket", "session_id": session_id},
            }
            try:
                results[event_type] = self._create_subscription(
                    body, expected_type=event_type, session_id=session_id,
                )
            except (TwitchEventSubAuthenticationError, TwitchEventSubTransientError):
                # Authentication and service failures are session-level: let
                # the worker stop or reconnect rather than reporting a
                # misleading connected session with missing subscriptions.
                raise
            except TwitchEventSubError as exc:
                # Permanent per-type rejection is isolated so sibling event
                # types can still be established. Never retain provider text.
                results[event_type] = {
                    "status": "unavailable", "reason": type(exc).__name__,
                }
        return results

    def subscribe_stream_lifecycle(self, *, broadcaster_user_id: str,
                                   session_id: str) -> list[dict[str, str]]:
        results = []
        for event_type in (STREAM_ONLINE_TYPE, STREAM_OFFLINE_TYPE):
            body = build_stream_lifecycle_subscription(
                event_type=event_type, broadcaster_user_id=broadcaster_user_id,
                session_id=session_id,
            )
            results.append(self._create_subscription(
                body, expected_type=event_type, session_id=session_id,
            ))
        return results


class TwitchEventSubWebSocketClient:
    """Managed EventSub socket with keepalive, welcome and Twitch reconnect handoff.

    The client owns one worker thread. Callbacks run on that thread and must
    enqueue quickly; they must not perform chat output or blocking work.
    """

    def __init__(self, *, broadcaster_user_id: str, bot_user_id: str,
                 subscription_client: TwitchEventSubSubscriptionClient,
                 on_event: Callable[[NormalizedEvent], bool | EventAdmissionOutcome | None],
                 broadcaster_subscription_client=None,
                 on_status=None, websocket_factory=None,
                 clock=None, sleeper=None, history_path=None,
                 broadcaster_only=False, defer_broadcaster_optional=False,
                 moderator_subscription_client=None):
        import time
        if not callable(on_event):
            raise ValueError("An event callback is required.")
        self.broadcaster_user_id = broadcaster_user_id
        self.bot_user_id = bot_user_id
        self.subscription_client = subscription_client
        self.broadcaster_subscription_client = broadcaster_subscription_client
        self.moderator_subscription_client = moderator_subscription_client
        self.broadcaster_only = broadcaster_only is True
        self.defer_broadcaster_optional = defer_broadcaster_optional is True
        self.broadcaster_subscriptions_status = "not_configured"
        self.broadcaster_subscriptions_error = ""
        self.optional_subscription_status = {}
        # Retain the desired optional contracts so a live session can repair
        # only unavailable event types without rebuilding the WebSocket.
        self._optional_subscription_specs = {}
        self._optional_retry_family_cursor = ""
        self._optional_retry_state = {}
        self._optional_retry_wakeup = threading.Event()
        # Optional API repair must never block the live WebSocket reader.
        self._optional_recovery_thread = None
        self.required_subscription_status = {"status": "enabled", "reason": ""}
        self._required_chat_spec = None
        self._required_chat_retry_state = {"attempts": 0, "next_retry_at": 0.0, "status": "idle"}
        self._subscription_revocations = []
        self._optional_recovery_history = []
        self._optional_recovery_history_archive = []
        self._required_chat_recovery_history = []
        self._retry_scheduler_metrics = {
            "required_runs": 0, "optional_runs": 0, "alternations": 0,
            "optional_worker_errors": 0, "last_optional_worker_error": "",
            "last_queue": "",
        }
        self.on_event = on_event
        self.on_status = on_status or (lambda state, detail="": None)
        self._factory = websocket_factory
        self._clock = clock or time.monotonic
        self._stop = threading.Event()
        self._sleep = sleeper
        self._thread = None
        self._lifecycle_lock = threading.RLock()
        # Serialize notification admission with public shutdown so no new
        # application callback can begin after stop has been published.
        # Reentrant because an event callback may synchronously stop its own provider.
        self._notification_lock = threading.RLock()
        self._socket_lock = threading.Lock()
        self._socket = None
        # Track both sides of a reconnect handoff so stop() can interrupt reads
        # on the old socket as well as the newly published replacement.
        self._sockets = []
        # A close implementation is external code and may itself block. Keep
        # bounded daemon close workers visible until they actually finish.
        self._pending_socket_closes = set()
        # Socket identities remain owned until close succeeds. This set fences
        # duplicate close workers while stop() and worker retirement race.
        self._closing_sockets = set()
        # Failed close attempts retain their socket and a bounded exception type
        # for safe diagnostics; the next stop() may retry the same handle.
        self._socket_close_failures = {}
        self._state_lock = threading.Lock()
        self._status_lock = threading.RLock()
        # Serialize complete snapshot/write cycles so concurrent lifecycle,
        # notification and recovery updates cannot replace a newer file with
        # an older snapshot.
        self._history_persistence_lock = threading.Lock()
        # Serialize recovery cursor mutations with their durable commit so a
        # failed clear/update cannot leave memory ahead of the on-disk cursor.
        self._recovery_progress_update_lock = threading.Lock()
        self._state = "stopped"
        self._connection_history = []
        self._connection_transition_count = 0
        self._connection_history_path = Path(history_path) if history_path is not None else None
        self._connection_history_storage_status = "disabled" if history_path is None else "ready"
        self._connection_history_storage_error = ""
        self._connection_history_storage_failures = 0
        self._connection_history_storage_dirty = False
        self._next_history_storage_retry = 0.0
        self._connection_history_retry_in_progress = False
        self._last_activity = 0.0
        self._keepalive_timeout = 10
        self._session_id = ""
        self._session_generation = 0
        self._session_ready = False
        self._last_handoff_error = ""
        self._handoff_failure_count = 0
        self._notification_admitted = 0
        self._notification_rejected = 0
        self._notification_unsupported = 0
        self._notification_last_unsupported_type = ""
        self._notification_pending_admission_overflow = 0
        self._notification_pending_admission_overflow_by_type = {}
        self._notification_pending_admission_overflow_first_seen_by_type = {}
        self._notification_pending_admission_overflow_last_seen_by_type = {}
        self._redemption_recovery_progress = {}
        self._notification_callback_errors = 0
        self._notification_retry_attempts = 0
        self._notification_retry_admitted = 0
        self._notification_retry_last_attempt_at = None
        self._notification_retry_last_success_at = None
        self._notification_retry_last_outcome = "idle"
        self._notification_retry_active = False
        # EventSub may redeliver the same provider message after reconnect.
        # Remember terminal outcomes (admitted or ambiguous callback failures),
        # while explicit no-admission results remain locally retryable. Keep the cache bounded.
        self._notification_delivery_ids = OrderedDict()
        self._notification_persisted_fingerprints = OrderedDict()
        self._notification_persisted_deduplication_limit = 512
        self._notification_duplicate_count = 0
        # A False callback result is an explicit bounded-queue rejection,
        # so it is safe to retry locally without risking ambiguous dispatch.
        self._notification_pending_admissions = OrderedDict()
        self._notification_pending_admission_limit = 64
        self._notification_pending_admission_batch_size = 8
        self._notification_deduplication_limit = 4096
        if self._connection_history_path is not None:
            self._load_connection_history()
        self._worker_context = threading.local()

    def _wait(self, delay):
        """Wait for a retry/poll interval, waking immediately on shutdown."""
        if self._sleep is not None:
            self._sleep(delay)
            return self._stop.is_set()
        return self._stop.wait(max(0.0, delay))

    def _session_stable_for_backoff(self, session_started_at):
        """Reset reconnect backoff only when a session's age is verifiable."""
        if (isinstance(session_started_at, bool)
                or not isinstance(session_started_at, (int, float))
                or not math.isfinite(session_started_at)):
            return False
        try:
            now = self._clock()
        except BaseException:
            return False
        if (isinstance(now, bool) or not isinstance(now, (int, float))
                or not math.isfinite(now)):
            return False
        return now >= session_started_at and now - session_started_at >= 30.0

    @property
    def state(self):
        with self._state_lock:
            return self._state

    def _load_connection_history(self):
        """Load only validated, sanitized connection transitions from disk."""
        path = self._connection_history_path
        try:
            # Open without following a final-component symlink where the
            # platform supports it. Non-blocking open plus fstat also rejects
            # FIFOs/devices before any read can hang or consume unbounded data.
            flags = os.O_RDONLY | getattr(os, "O_BINARY", 0)
            flags |= getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
            descriptor = os.open(str(path), flags)
            try:
                file_stat = os.fstat(descriptor)
                if not stat.S_ISREG(file_stat.st_mode):
                    raise ValueError("unsafe_file")
                if file_stat.st_size > 65536:
                    raise ValueError("file_too_large")
                with os.fdopen(descriptor, "rb") as history_file:
                    descriptor = -1
                    # The bounded read also handles files that grow after fstat.
                    raw = history_file.read(65537)
            finally:
                if descriptor >= 0:
                    os.close(descriptor)
            if len(raw) > 65536:
                raise ValueError("file_too_large")
            document = json.loads(
                raw.decode("utf-8"),
                parse_constant=_reject_eventsub_json_constant,
                object_pairs_hook=_unique_eventsub_json_object,
            )
            records = document.get("records") if isinstance(document, dict) else None
            schema_version = document.get("schema_version") if isinstance(document, dict) else None
            if (type(schema_version) is not int
                    or schema_version not in {1, 2, 3, 4, 5, 6, 7, 8, 9}
                    or type(records) is not list or len(records) > 64):
                raise ValueError("invalid_document")
            validated = []
            for item in records:
                if type(item) is not dict:
                    raise ValueError("invalid_record")
                timestamp, previous, current, category = (
                    item.get("at"), item.get("from"), item.get("to"), item.get("category"))
                if (not all(type(value) is str for value in (timestamp, previous, current, category))
                        or not timestamp or len(timestamp) > 40
                        or not previous or len(previous) > 64
                        or not current or len(current) > 64
                        or category not in {"authorization", "connection", "recovered", "lifecycle", "transport", "state_change"}):
                    raise ValueError("invalid_record")
                try:
                    parsed_timestamp = datetime.fromisoformat(timestamp)
                except (TypeError, ValueError):
                    raise ValueError("invalid_record") from None
                if parsed_timestamp.tzinfo is None or parsed_timestamp.utcoffset() is None:
                    raise ValueError("invalid_record")
                validated.append({"at": timestamp, "from": previous, "to": current, "category": category})
            transition_count = document.get("transition_count", len(validated))
            if type(transition_count) is not int or not 0 <= transition_count <= 2**53:
                raise ValueError("invalid_document")
            metrics = document.get("notification_metrics", {}) if schema_version >= 2 else {}
            if type(metrics) is not dict:
                raise ValueError("invalid_document")
            metric_names = ("admitted", "rejected", "callback_errors", "duplicates_suppressed", "pending_admission_overflow")
            loaded_metrics = {}
            for name in metric_names:
                value = metrics.get(name, 0)
                if type(value) is not int or not 0 <= value <= 2**31 - 1:
                    raise ValueError("invalid_document")
                loaded_metrics[name] = value
            # Validate every persisted section before mutating live state. A
            # corrupt later section must not leave earlier counters/history
            # partially restored from a document we have rejected.
            fingerprints = document.get("delivery_fingerprints", []) if schema_version >= 3 else []
            if type(fingerprints) is not list or len(fingerprints) > self._notification_persisted_deduplication_limit:
                raise ValueError("invalid_document")
            validated_fingerprints = []
            for fingerprint in fingerprints:
                if (type(fingerprint) is not str or len(fingerprint) != 64
                        or any(character not in "0123456789abcdef" for character in fingerprint)):
                    raise ValueError("invalid_document")
                validated_fingerprints.append(fingerprint)
            overflow_by_type = document.get("pending_admission_overflow_by_type", {}) if schema_version >= 6 else {}
            if type(overflow_by_type) is not dict or len(overflow_by_type) > 32:
                raise ValueError("invalid_document")
            validated_overflow_by_type = {}
            for event_type, count in overflow_by_type.items():
                if (type(event_type) is not str or not 1 <= len(event_type) <= 128
                        or not event_type.isascii()
                        or any(ord(char) < 33 or ord(char) > 126 for char in event_type)
                        or type(count) is not int
                        or not 0 <= count <= 2**31 - 1):
                    raise ValueError("invalid_document")
                validated_overflow_by_type[event_type] = count
            overflow_first_seen = document.get("pending_admission_overflow_first_seen_by_type", {}) if schema_version >= 6 else {}
            overflow_last_seen = document.get("pending_admission_overflow_last_seen_by_type", {}) if schema_version >= 6 else {}
            if type(overflow_first_seen) is not dict or len(overflow_first_seen) > 32:
                raise ValueError("invalid_document")
            if type(overflow_last_seen) is not dict or len(overflow_last_seen) > 32:
                raise ValueError("invalid_document")
            validated_overflow_last_seen = {}
            for event_type, timestamp in overflow_last_seen.items():
                if (type(event_type) is not str or not 1 <= len(event_type) <= 128
                        or not event_type.isascii()
                        or any(ord(char) < 33 or ord(char) > 126 for char in event_type)
                        or type(timestamp) is not int
                        or not 0 <= timestamp <= 2**31 - 1):
                    raise ValueError("invalid_document")
                validated_overflow_last_seen[event_type] = timestamp
            validated_overflow_first_seen = {}
            for event_type, timestamp in overflow_first_seen.items():
                if (type(event_type) is not str or not 1 <= len(event_type) <= 128
                        or not event_type.isascii()
                        or any(ord(char) < 33 or ord(char) > 126 for char in event_type)
                        or type(timestamp) is not int
                        or not 0 <= timestamp <= 2**31 - 1):
                    raise ValueError("invalid_document")
                validated_overflow_first_seen[event_type] = timestamp
            # Overflow windows are recorded as a pair: first-seen is set
            # once and last-seen is updated for every subsequent overflow.
            # Mismatched keys or reversed timestamps indicate a torn/corrupt
            # snapshot and must not be restored as plausible telemetry.
            if set(validated_overflow_first_seen) != set(validated_overflow_last_seen):
                raise ValueError("invalid_document")
            if any(validated_overflow_first_seen[key] > validated_overflow_last_seen[key]
                   for key in validated_overflow_first_seen):
                raise ValueError("invalid_document")
            recovery_progress = document.get("redemption_recovery_progress", {}) if schema_version >= 7 else {}
            if type(recovery_progress) is not dict or len(recovery_progress) > 20:
                raise ValueError("invalid_document")
            validated_recovery_progress = {}
            for reward_id, progress in recovery_progress.items():
                if (not _valid_twitch_reward_id(reward_id)
                        or type(progress) is not dict):
                    raise ValueError("invalid_document")
                cursor, window_start, window_end = (
                    progress.get("cursor"), progress.get("first_seen"), progress.get("last_seen"))
                if (type(cursor) is not str or not 1 <= len(cursor) <= 512
                        or not cursor.isascii()
                        or any(ord(char) < 33 or ord(char) > 126 for char in cursor)
                        or type(window_start) is not int or type(window_end) is not int
                        or not 1 <= window_start <= 2**53 or not window_start <= window_end <= 2**53):
                    raise ValueError("invalid_document")
                validated_recovery_progress[reward_id] = {
                    "cursor": cursor, "first_seen": window_start, "last_seen": window_end,
                    # A checkpoint loaded at startup survived an interrupted scan.
                    "interrupted": True}
            pending_admissions = document.get("pending_notification_admissions", []) if schema_version >= 5 else []
            if type(pending_admissions) is not list or len(pending_admissions) > self._notification_pending_admission_limit:
                raise ValueError("invalid_document")
            validated_pending_admissions = []
            pending_admission_bytes = 0
            seen_delivery_ids = set()
            for item in pending_admissions:
                if type(item) is not dict:
                    raise ValueError("invalid_record")
                delivery_id, fingerprint, event = item.get("delivery_id"), item.get("fingerprint"), item.get("event")
                if (type(delivery_id) is not str or not 1 <= len(delivery_id) <= 256
                        or not delivery_id.isascii()
                        or any(ord(char) < 33 or ord(char) > 126 for char in delivery_id)
                        or delivery_id in seen_delivery_ids
                        or type(fingerprint) is not str or len(fingerprint) != 64
                        or any(char not in "0123456789abcdef" for char in fingerprint)
                        or fingerprint != hashlib.sha256(delivery_id.encode("utf-8")).hexdigest()
                        or type(event) is not dict):
                    raise ValueError("invalid_record")
                encoded_event = json.dumps(event, separators=(",", ":"), allow_nan=False).encode("utf-8")
                if len(encoded_event) > 4096:
                    raise ValueError("invalid_record")
                # Validate typed retry envelopes during startup, not only when
                # a delivery eventually reaches the callback. Otherwise a
                # malformed durable record can poison the queue until retry
                # time and be silently discarded as an ambiguous callback error.
                try:
                    _deserialize_pending_event(event)
                except Exception:
                    raise ValueError("invalid_record") from None
                pending_admission_bytes += len(encoded_event)
                if pending_admission_bytes > 32768:
                    raise ValueError("invalid_document")
                seen_delivery_ids.add(delivery_id)
                validated_pending_admissions.append((delivery_id, event, fingerprint))
            recovery_history = document.get("optional_recovery_history_archive", []) if schema_version >= 4 else []
            if type(recovery_history) is not list or len(recovery_history) > 128:
                raise ValueError("invalid_document")
            validated_recovery_history = []
            for item in recovery_history:
                if type(item) is not dict:
                    raise ValueError("invalid_record")
                family, event_type = item.get("family"), item.get("event_type")
                result, reason = item.get("result"), item.get("reason", "")
                generation, attempt = item.get("session_generation"), item.get("attempt")
                at, recorded_at, duration = item.get("at"), item.get("recorded_at"), item.get("duration_ms")
                if (type(family) is not str or not 1 <= len(family) <= 64
                        or not family.isascii() or not all(char.isalnum() or char in "_.-" for char in family)
                        or type(event_type) is not str or not 1 <= len(event_type) <= 128
                        or not event_type.isascii() or not all(char.isalnum() or char in "_.-" for char in event_type)
                        or type(result) is not str or result not in {"recovered", "failed", "blocked"}
                        or type(reason) is not str or len(reason) > 80
                        or not reason.isascii() or not all(char.isalnum() or char in "_.-" for char in reason)
                        or type(generation) is not int or not 0 <= generation <= 2**53
                        or type(attempt) is not int or not 0 <= attempt <= 5
                        or any(type(value) not in (int, float) or value < 0 or value > 2**53
                               or (type(value) is float and not math.isfinite(value))
                               for value in (at, recorded_at))
                        or type(duration) not in (int, float) or duration < 0 or duration > 3_600_000
                        or (type(duration) is float and not math.isfinite(duration))):
                    raise ValueError("invalid_record")
                validated_recovery_history.append({
                    "session_generation": generation, "family": family, "event_type": event_type,
                    "result": result, "attempt": attempt, "reason": reason,
                    "at": float(at), "recorded_at": float(recorded_at), "duration_ms": float(duration),
                })
            revocation_history = document.get("subscription_revocations", []) if schema_version >= 9 else []
            if type(revocation_history) is not list or len(revocation_history) > 32:
                raise ValueError("invalid_document")
            validated_revocations = []
            valid_revocation_statuses = {
                "authorization_revoked", "user_removed", "moderator_removed",
                "version_removed", "beta_maintenance", "unknown",
            }
            valid_recovery_actions = {
                "reauthorize_account", "restore_subscription_access",
                "restore_moderator_access", "update_subscription_version",
                "automatic_retry", "manual_review",
            }
            for item in revocation_history:
                if type(item) is not dict:
                    raise ValueError("invalid_record")
                family, event_type, status = item.get("family"), item.get("type"), item.get("status")
                action, received_at = item.get("recovery_action"), item.get("received_at")
                resolved = item.get("resolved", False)
                resolved_at = item.get("resolved_at")
                if (type(family) is not str or not 1 <= len(family) <= 80
                        or not family.isascii() or not all(char.isalnum() or char in "_.-" for char in family)
                        or type(event_type) is not str or not 1 <= len(event_type) <= 160
                        or not event_type.isascii() or not all(char.isalnum() or char in "_.-" for char in event_type)
                        or type(status) is not str or status not in valid_revocation_statuses
                        or type(action) is not str or action not in valid_recovery_actions
                        or type(received_at) not in (int, float) or not 0 <= received_at <= 2**53
                        or (type(received_at) is float and not math.isfinite(received_at))
                        or type(resolved) is not bool
                        or (resolved_at is not None and (
                            type(resolved_at) not in (int, float) or not 0 <= resolved_at <= 2**53
                            or (type(resolved_at) is float and not math.isfinite(resolved_at))
                        ))
                        or (resolved and resolved_at is None)):
                    raise ValueError("invalid_record")
                message_id = item.get("message_id")
                if (message_id is not None
                        and (type(message_id) is not str
                             or not _safe_eventsub_text(message_id, maximum=256))):
                    raise ValueError("invalid_record")
                validated_item = {
                    "family": family, "type": event_type, "status": status,
                    "recovery_action": action, "received_at": float(received_at),
                    "resolved": resolved,
                    "resolved_at": float(resolved_at) if resolved_at is not None else None,
                }
                if message_id is not None:
                    validated_item["message_id"] = message_id
                validated_revocations.append(validated_item)
            required_history = document.get("required_chat_recovery_history", []) if schema_version >= 8 else []
            if type(required_history) is not list or len(required_history) > 32:
                raise ValueError("invalid_document")
            validated_required_history = []
            for item in required_history:
                if type(item) is not dict:
                    raise ValueError("invalid_record")
                outcome = item.get("result")
                recorded_at = item.get("recorded_at", item.get("at"))
                duration = item.get("duration_ms", 0.0)
                attempt = item.get("attempt", 0)
                if (type(outcome) is not str or outcome not in {"recovered", "failed", "blocked"}
                        or type(recorded_at) not in (int, float)
                        or recorded_at < 0 or recorded_at > 2**53
                        or (type(recorded_at) is float and not math.isfinite(recorded_at))
                        or type(duration) not in (int, float)
                        or duration < 0 or duration > 3_600_000
                        or (type(duration) is float and not math.isfinite(duration))
                        or type(attempt) is not int or not 0 <= attempt <= 5):
                    raise ValueError("invalid_record")
                validated_required_history.append({
                    "result": outcome, "recorded_at": float(recorded_at),
                    "duration_ms": float(duration), "attempt": attempt,
                })
            self._connection_history = validated
            self._connection_transition_count = min(transition_count, 2**31 - 1)
            self._notification_admitted = loaded_metrics["admitted"]
            self._notification_rejected = loaded_metrics["rejected"]
            self._notification_callback_errors = loaded_metrics["callback_errors"]
            self._notification_duplicate_count = loaded_metrics["duplicates_suppressed"]
            self._notification_pending_admission_overflow = loaded_metrics["pending_admission_overflow"]
            self._notification_pending_admission_overflow_by_type = validated_overflow_by_type
            self._notification_pending_admission_overflow_first_seen_by_type = validated_overflow_first_seen
            self._notification_pending_admission_overflow_last_seen_by_type = validated_overflow_last_seen
            self._notification_persisted_fingerprints = OrderedDict(
                (fingerprint, None) for fingerprint in validated_fingerprints
            )
            self._notification_pending_admissions = OrderedDict(
                (delivery_id, (event, fingerprint))
                for delivery_id, event, fingerprint in validated_pending_admissions
            )
            self._redemption_recovery_progress = validated_recovery_progress
            self._optional_recovery_history_archive = validated_recovery_history
            self._required_chat_recovery_history = validated_required_history
            self._subscription_revocations = validated_revocations
            # Rehydrate the session-facing window from durable records too.
            # The archive is the canonical cross-restart history; the smaller
            # list remains the dashboard's recent-history view.
            self._optional_recovery_history = [dict(item) for item in validated_recovery_history[-32:]]
            self._connection_history_storage_status = "healthy"
            self._connection_history_storage_error = ""
            self._connection_history_storage_dirty = False
        except FileNotFoundError:
            self._connection_history_storage_status = "ready"
            self._connection_history_storage_dirty = False
        except RecursionError:
            # Parser implementation details are not useful diagnostics. Treat
            # excessive nesting like any other malformed persisted document.
            self._connection_history_storage_status = "degraded"
            self._connection_history_storage_error = "invalid_document"
        except (OSError, UnicodeError, ValueError, TypeError, json.JSONDecodeError) as exc:
            self._connection_history_storage_status = "degraded"
            self._connection_history_storage_error = (
                str(exc) if str(exc) in {"unsafe_file", "file_too_large", "invalid_document", "invalid_record"}
                else type(exc).__name__
            )

    def _retry_pending_connection_history(self, now=None):
        """Retry dirty durable state at a bounded cadence while the socket is live."""
        # Retry deadlines are created with time.monotonic() in the persistence
        # path. Never compare them with the injected host clock used by the
        # EventSub scheduler; its epoch and rate are not required to match.
        retry_clock = time.monotonic()
        # Claim the retry under the same lock used by persistence state updates.
        # This prevents concurrent worker ticks from scheduling duplicate writes.
        with self._status_lock:
            if (not self._connection_history_storage_dirty
                    or self._connection_history_retry_in_progress
                    or retry_clock < self._next_history_storage_retry):
                return False
            self._connection_history_retry_in_progress = True
        # The persistence method takes its own consistent snapshot. Do not
        # retain the lifecycle lock while waiting for filesystem operations.
        try:
            return self._persist_connection_history()
        finally:
            with self._status_lock:
                self._connection_history_retry_in_progress = False

    def _persist_connection_history(self, *, force=False):
        """Persist a consistent state snapshot atomically without holding status lock during I/O."""
        # Serialize writers first, then take a short status-locked snapshot.
        # The status lock is released before directory creation, fsync, rename,
        # or any other filesystem operation so EventSub keepalives and session
        # handoffs remain responsive on slow or unhealthy storage.
        with self._history_persistence_lock:
            path = self._connection_history_path
            if path is None:
                return False
            temporary = None
            temporary_descriptor = None
            try:
                # Snapshot notification-owned state first, then lifecycle
                # state, matching the global notification -> status lock order.
                # Both locks are released before any filesystem operation.
                with self._notification_lock:
                    with self._status_lock:
                        if self._connection_history_storage_dirty and not force:
                            retry_clock = time.monotonic()
                            if retry_clock < self._next_history_storage_retry:
                                return False
                        document = {
                            "schema_version": 9,
                            "transition_count": self._connection_transition_count,
                            "records": self._connection_history[-64:],
                            "notification_metrics": {
                                "admitted": self._notification_admitted,
                                "rejected": self._notification_rejected,
                                "callback_errors": self._notification_callback_errors,
                                "duplicates_suppressed": self._notification_duplicate_count,
                                "pending_admission_overflow": self._notification_pending_admission_overflow,
                                "pending_admission_overflow_by_type": dict(self._notification_pending_admission_overflow_by_type),
                                "pending_admission_overflow_first_seen_by_type": dict(self._notification_pending_admission_overflow_first_seen_by_type),
                                "pending_admission_overflow_last_seen_by_type": dict(self._notification_pending_admission_overflow_last_seen_by_type),
                            },
                            "delivery_fingerprints": list(self._notification_persisted_fingerprints.keys())[-self._notification_persisted_deduplication_limit:],
                            "redemption_recovery_progress": {
                                reward_id: dict(progress)
                                for reward_id, progress in self._redemption_recovery_progress.items()
                            },
                            "pending_notification_admissions": [
                                {"delivery_id": delivery_id, "event": event, "fingerprint": fingerprint}
                                for delivery_id, (event, fingerprint) in self._notification_pending_admissions.items()
                            ],
                            "optional_recovery_history_archive": self._optional_recovery_history_archive[-128:],
                            "required_chat_recovery_history": self._required_chat_recovery_history[-32:],
                            "subscription_revocations": self._subscription_revocations[-32:],
                        }
                        encoded = json.dumps(document, separators=(",", ":"), allow_nan=False).encode("utf-8")
                        if len(encoded) > 65536:
                            raise ValueError("file_too_large")
                path.parent.mkdir(parents=True, exist_ok=True)
                if path.is_symlink():
                    raise ValueError("unsafe_file")
                temporary_descriptor, temporary = tempfile.mkstemp(
                    prefix=".twitch-eventsub-history-", suffix=".tmp", dir=str(path.parent))
                if hasattr(os, "fchmod"):
                    os.fchmod(temporary_descriptor, 0o600)
                stream = os.fdopen(temporary_descriptor, "wb")
                temporary_descriptor = None  # Ownership transferred to the file object.
                with stream:
                    stream.write(encoded)
                    stream.flush()
                    os.fsync(stream.fileno())
                os.replace(temporary, path)
                temporary = None
                if os.name == "posix":
                    directory_flags = (
                        os.O_RDONLY
                        | getattr(os, "O_DIRECTORY", 0)
                        | getattr(os, "O_CLOEXEC", 0)
                        | getattr(os, "O_NOFOLLOW", 0)
                    )
                    directory_fd = os.open(str(path.parent), directory_flags)
                    try:
                        os.fsync(directory_fd)
                    finally:
                        os.close(directory_fd)
                with self._status_lock:
                    self._connection_history_storage_status = "healthy"
                    self._connection_history_storage_error = ""
                    self._connection_history_storage_dirty = False
                    self._next_history_storage_retry = 0.0
                return True
            except (OSError, ValueError, TypeError, RecursionError) as exc:
                with self._status_lock:
                    self._connection_history_storage_status = "degraded"
                    self._connection_history_storage_dirty = True
                    self._next_history_storage_retry = time.monotonic() + 5.0
                    self._connection_history_storage_failures = min(
                        self._connection_history_storage_failures + 1, 2**31 - 1)
                    self._connection_history_storage_error = (
                        str(exc) if str(exc) in {"unsafe_file", "file_too_large"}
                        else type(exc).__name__
                    )
                return False
            except BaseException as exc:
                # Preserve process-control semantics, but never leave health
                # reporting as healthy after an interrupted persistence write.
                with self._status_lock:
                    self._connection_history_storage_status = "degraded"
                    self._connection_history_storage_dirty = True
                    self._next_history_storage_retry = time.monotonic() + 5.0
                    self._connection_history_storage_failures = min(
                        self._connection_history_storage_failures + 1, 2**31 - 1)
                    self._connection_history_storage_error = type(exc).__name__
                raise
            finally:
                if temporary_descriptor is not None:
                    try:
                        os.close(temporary_descriptor)
                    except OSError:
                        pass
                if temporary is not None:
                    try:
                        os.unlink(temporary)
                    except OSError:
                        pass

    @staticmethod
    def _connection_failure_category(state):
        """Map provider lifecycle states to stable, non-sensitive categories."""
        if state in {"authorization_error", "authorization_revoked"}:
            return "authorization"
        if state in {"connecting", "awaiting_welcome", "subscribing", "reconnecting"}:
            return "connection"
        if state == "connected":
            return "recovered"
        if state in {"stopping", "stopped"}:
            return "lifecycle"
        if state in {"error", "failed", "connection_error"}:
            return "transport"
        return "state_change"

    def _set_state(self, state, detail="", *, expected_session_id=None,
                   expected_session_generation=None, allow_unready_session=False):
        # Publish state and durable history atomically, but never call host
        # observers while holding the status lock: observers may synchronously
        # stop/reconfigure providers and otherwise invert notification/lifecycle
        # lock ordering against the EventSub reader.
        persist_transition = False
        with self._status_lock:
            if (expected_session_id is not None
                    and (expected_session_id != self._session_id
                         or expected_session_generation != self._session_generation
                         or (not self._session_ready and not allow_unready_session))):
                return False
            with self._state_lock:
                if self._stop.is_set() and state not in {
                        "stopping", "stopped", "authorization_revoked", "authorization_error"}:
                    return False
                previous_state = self._state
                self._state = state
                if state != previous_state:
                    self._connection_transition_count += 1
                    self._connection_history.append({
                        "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                        "from": previous_state,
                        "to": state,
                        "category": self._connection_failure_category(state),
                    })
                    if len(self._connection_history) > 64:
                        del self._connection_history[:-64]
                    persist_transition = True
        if persist_transition:
            self._persist_connection_history()
        # Durable history writes can block while a replacement session takes
        # ownership. Do not let the retired transition notify observers after
        # that handoff; UI/runtime callbacks must reflect the active generation.
        if expected_session_id is not None:
            with self._status_lock:
                if (expected_session_id != self._session_id
                        or expected_session_generation != self._session_generation
                        or (not self._session_ready and not allow_unready_session)
                        or self._stop.is_set()):
                    return False
        try:
            callback = getattr(self._worker_context, "on_status", self.on_status)
            callback(state, detail[:160] if isinstance(detail, str) else "")
        except BaseException:
            # Status observers are optional integrations and must never
            # terminate the transport worker or corrupt lifecycle cleanup.
            pass
        return True

    def _request_stop(self):
        """Publish the shutdown request atomically with lifecycle state updates."""
        with self._state_lock:
            self._stop.set()

    def _publish_socket(self, sock):
        """Publish a connected socket unless shutdown has already begun."""
        with self._socket_lock:
            if self._stop.is_set():
                # A connect can finish after stop() has taken its socket
                # snapshot. Still claim ownership so the worker's finally
                # block can retire this late socket instead of leaking it.
                if not any(item is sock for item in self._sockets):
                    self._sockets.append(sock)
                return False
            self._socket = sock
            if not any(item is sock for item in self._sockets):
                self._sockets.append(sock)
            return True

    def _retire_socket(self, sock):
        """Claim socket retirement once, then close outside the ownership lock.

        Stop and worker retirement share one identity-based close claim.
        Socket ownership remains registered until the close worker confirms
        success, so shutdown can discover pending or retryable cleanup.
        """
        with self._socket_lock:
            if not any(item is sock for item in self._sockets):
                return False
            if self._socket is sock:
                self._socket = None
        # Report whether this caller actually completed retirement. A
        # concurrent caller that observes an in-flight close must not report
        # success merely because the socket was initially registered.
        return self._close_socket_bounded(sock)

    def _close_socket_bounded(self, sock, timeout=0.1):
        """Close integration-owned sockets without letting close block lifecycle."""
        def close():
            failure = None
            try:
                sock.close()
            except BaseException as exc:
                # Preserve the socket handle for a later shutdown retry. Keep
                # only the exception class; provider text may contain secrets.
                failure = type(exc).__name__[:80] or "UnknownError"
            finally:
                with self._socket_lock:
                    socket_id = id(sock)
                    self._closing_sockets.discard(socket_id)
                    if failure is None:
                        self._socket_close_failures.pop(socket_id, None)
                        self._sockets = [item for item in self._sockets if item is not sock]
                        if self._socket is sock:
                            self._socket = None
                    else:
                        if not any(item is sock for item in self._sockets):
                            self._sockets.append(sock)
                        self._socket_close_failures[socket_id] = (sock, failure)
                    self._pending_socket_closes.discard(threading.current_thread())

        try:
            worker = threading.Thread(
                target=close, name="twitch-eventsub-socket-close", daemon=True)
        except BaseException:
            # Thread construction can fail before start() is reached (for
            # example, resource exhaustion). Keep socket ownership intact and
            # publish the same retryable diagnostic as a start failure.
            with self._socket_lock:
                # stop() may have completed retirement while the Thread
                # constructor was failing. Never resurrect an already-closed
                # socket after ownership has been released.
                if not any(item is sock for item in self._sockets):
                    return False
                self._socket_close_failures[id(sock)] = (sock, "ThreadCreateError")
            return False
        # Registration and Thread.start() must be one socket-lock operation.
        # Otherwise stop() can observe a registered-but-not-yet-started worker
        # as not alive, report a clean shutdown, and let that close begin later.
        with self._socket_lock:
            if not any(item is sock for item in self._sockets):
                return False
            socket_id = id(sock)
            if socket_id in self._closing_sockets:
                return False
            self._closing_sockets.add(socket_id)
            self._pending_socket_closes.add(worker)
            try:
                worker.start()
            except BaseException:
                self._closing_sockets.discard(socket_id)
                self._pending_socket_closes.discard(worker)
                # Retain ownership so a later stop() can retry. Never orphan
                # a socket because the OS refused to create its close worker.
                if not any(item is sock for item in self._sockets):
                    self._sockets.append(sock)
                self._socket_close_failures[id(sock)] = (sock, "ThreadStartError")
                return False
        worker.join(max(0.0, timeout))
        if worker.is_alive():
            return False
        # A worker can terminate normally after sock.close() raised. Thread
        # completion alone is therefore not proof of retirement: the close
        # callback deliberately retains ownership and publishes a failure.
        with self._socket_lock:
            return (not any(item is sock for item in self._sockets)
                    and socket_id not in self._closing_sockets
                    and socket_id not in self._socket_close_failures)

    def start(self, *, on_status=None):
        with self._lifecycle_lock:
            if self._thread and self._thread.is_alive():
                if self._stop.is_set():
                    raise RuntimeError("The previous Twitch EventSub worker is still shutting down.")
                return False
            with self._socket_lock:
                if any(thread.is_alive() for thread in self._pending_socket_closes):
                    raise RuntimeError("A previous Twitch EventSub socket is still closing.")
                if self._sockets:
                    raise RuntimeError("A previous Twitch EventSub socket still requires cleanup.")
            with self._status_lock:
                recovery_worker = self._optional_recovery_thread
                if recovery_worker is not None and recovery_worker.is_alive():
                    raise RuntimeError(
                        "A previous Twitch EventSub recovery worker is still running."
                    )
            with self._state_lock:
                self._stop.clear()
            try:
                thread = threading.Thread(
                    target=self._run, args=(on_status,), name="twitch-eventsub", daemon=True
                )
            except BaseException:
                # Construction can fail before start() (for example, resource
                # exhaustion). Restore the same restart-safe state as a failed
                # start without publishing a phantom worker.
                self._thread = None
                self._stop.set()
                with self._state_lock:
                    self._state = "stopped"
                    self._last_error = "ThreadCreateError"
                raise
            self._thread = thread
            try:
                thread.start()
            except BaseException:
                # A failed Thread.start() never entered _run(), so no worker
                # exists to publish the normal stopped transition.
                self._thread = None
                self._stop.set()
                with self._state_lock:
                    self._state = "stopped"
                    self._last_error = "ThreadStartError"
                raise
            return True

    def stop(self, timeout=5):
        import math
        if (isinstance(timeout, bool) or not isinstance(timeout, (int, float))
                or not math.isfinite(timeout) or timeout < 0):
            raise ValueError("EventSub shutdown timeout must be a finite non-negative number.")
        # Lock order is notification -> lifecycle. Event callbacks run while
        # holding notification admission and may synchronously request stop;
        # never hold lifecycle while waiting for that callback to release it.
        with self._notification_lock:
            self._lifecycle_lock.acquire()
        try:
            self._request_stop()
            import time
            deadline = time.monotonic() + max(0.1, min(float(timeout), 10.0))
            # Snapshot owned sockets without releasing ownership. The
            # per-socket in-flight identity fence arbitrates with retirement;
            # close workers stay published until completion updates ownership.
            with self._socket_lock:
                sockets = tuple(self._sockets)
            for sock in sockets:
                self._close_socket_bounded(sock, max(0.0, deadline - time.monotonic()))
            thread = self._thread
            if thread and thread is not threading.current_thread():
                thread.join(max(0.0, deadline - time.monotonic()))
            # Optional subscription repair runs outside the socket reader, but
            # it still owns provider requests and session-scoped state. Shutdown
            # must not report stopped while that worker is executing.
            with self._status_lock:
                optional_worker = self._optional_recovery_thread
            if optional_worker is not None and optional_worker is not threading.current_thread():
                optional_worker.join(max(0.0, deadline - time.monotonic()))
            # Join every close worker already in flight, including workers
            # published by _retire_socket() before stop() began. Each join uses
            # the same absolute deadline; a slow first close cannot multiply
            # the caller's shutdown budget by the number of sockets.
            while True:
                with self._socket_lock:
                    pending_workers = tuple(
                        item for item in self._pending_socket_closes
                        if item is not threading.current_thread()
                    )
                if not pending_workers:
                    break
                for worker in pending_workers:
                    worker.join(max(0.0, deadline - time.monotonic()))
                if time.monotonic() >= deadline:
                    break
            with self._socket_lock:
                pending_closes = tuple(
                    item for item in self._pending_socket_closes if item.is_alive())
                unclosed_sockets = bool(self._sockets)
                close_failures = bool(self._socket_close_failures)
            with self._status_lock:
                optional_worker = self._optional_recovery_thread
            optional_recovery_pending = (
                optional_worker is not None and optional_worker.is_alive()
            )
            stopped = ((thread is None or not thread.is_alive())
                       and not optional_recovery_pending
                       and not pending_closes and not unclosed_sockets)
            if not stopped:
                detail = ("EventSub socket close failed; ownership retained for retry."
                          if close_failures else
                          "EventSub socket close is still pending."
                          if pending_closes or unclosed_sockets else
                          "Optional subscription recovery is still running."
                          if optional_recovery_pending else
                          "EventSub worker has not exited within the shutdown wait.")
                self._set_state("stopping", detail)
            elif self.state not in {"authorization_revoked", "authorization_error"}:
                self._set_state("stopped")
            # A state transition normally persists during _set_state(), but a
            # prior storage outage can leave the latest snapshot dirty even
            # when shutdown does not change the state. Always make one final
            # bounded persistence attempt before returning to the caller.
            if self._connection_history_storage_dirty:
                self._persist_connection_history(force=True)
            return stopped
        finally:
            self._lifecycle_lock.release()

    def set_redemption_recovery_progress(self, reward_id: str, progress: dict | None):
        """Persist a bounded Helix cursor for resumable reward-history recovery."""
        if not _valid_twitch_reward_id(reward_id):
            return False
        validated = None
        if progress is not None:
            if type(progress) is not dict:
                return False
            cursor = progress.get("cursor")
            first_seen = progress.get("first_seen")
            last_seen = progress.get("last_seen")
            if (type(cursor) is not str or not 1 <= len(cursor) <= 512
                    or not cursor.isascii()
                    or any(ord(char) < 33 or ord(char) > 126 for char in cursor)
                    or type(first_seen) is not int or type(last_seen) is not int
                    or not 1 <= first_seen <= 2**53 or not first_seen <= last_seen <= 2**53):
                return False
            validated = {"cursor": cursor, "first_seen": first_seen, "last_seen": last_seen,
                         "interrupted": False}
        # Keep each cursor mutation and its persistence outcome ordered. On a
        # failed write restore the previous in-memory value, matching the last
        # known durable checkpoint rather than pretending the update committed.
        with self._recovery_progress_update_lock:
            with self._status_lock:
                previous = self._redemption_recovery_progress.get(reward_id)
                if previous is not None:
                    previous = dict(previous)
                if validated is None:
                    self._redemption_recovery_progress.pop(reward_id, None)
                else:
                    if reward_id not in self._redemption_recovery_progress and len(self._redemption_recovery_progress) >= 20:
                        return False
                    self._redemption_recovery_progress[reward_id] = validated
            try:
                persisted = self._persist_connection_history()
            except BaseException:
                with self._status_lock:
                    if validated is None or self._redemption_recovery_progress.get(reward_id) is validated:
                        if previous is None:
                            self._redemption_recovery_progress.pop(reward_id, None)
                        else:
                            self._redemption_recovery_progress[reward_id] = previous
                raise
            with self._status_lock:
                committed = (
                    self._connection_history_path is None
                    or (persisted and not self._connection_history_storage_dirty)
                )
                if not committed:
                    if validated is None or self._redemption_recovery_progress.get(reward_id) is validated:
                        if previous is None:
                            self._redemption_recovery_progress.pop(reward_id, None)
                        else:
                            self._redemption_recovery_progress[reward_id] = previous
                return committed

    def _notification_diagnostics_snapshot(self):
        """Return bounded notification admission counters without event payloads."""
        # Recovery checkpoints and persistence state are owned by _status_lock.
        with self._status_lock:
            recovery_progress = {
                reward_id: dict(progress)
                for reward_id, progress in self._redemption_recovery_progress.items()
            }
            storage_diagnostics = {
                "storage_status": self._connection_history_storage_status,
                "storage_error": self._connection_history_storage_error,
                "storage_failures": self._connection_history_storage_failures,
                "storage_pending": self._connection_history_storage_dirty,
            }
        interrupted_recovery_count = sum(
            1 for progress in recovery_progress.values()
            if progress.get("interrupted") is True
        )
        with self._notification_lock:
            return {
                "admitted": self._notification_admitted,
                "rejected": self._notification_rejected,
                "unsupported": self._notification_unsupported,
                "last_unsupported_type": self._notification_last_unsupported_type,
                "callback_errors": self._notification_callback_errors,
                "duplicates_suppressed": self._notification_duplicate_count,
                "pending_admission_overflow": self._notification_pending_admission_overflow,
                "pending_admission_overflow_by_type": dict(self._notification_pending_admission_overflow_by_type),
                "pending_admission_overflow_first_seen_by_type": dict(self._notification_pending_admission_overflow_first_seen_by_type),
                "pending_admission_overflow_last_seen_by_type": dict(self._notification_pending_admission_overflow_last_seen_by_type),
                "redemption_recovery_progress": recovery_progress,
                "redemption_recovery_checkpoint_count": len(recovery_progress),
                "redemption_recovery_interrupted_count": interrupted_recovery_count,
                "redemption_recovery_resumed_count": len(recovery_progress) - interrupted_recovery_count,
                "pending_admissions": len(self._notification_pending_admissions),
                "retry_attempts": self._notification_retry_attempts,
                "retry_admitted": self._notification_retry_admitted,
                "retry_last_attempt_at": self._notification_retry_last_attempt_at,
                "retry_last_success_at": self._notification_retry_last_success_at,
                "retry_last_outcome": self._notification_retry_last_outcome,
                "pending_admission_limit": self._notification_pending_admission_limit,
                "pending_admission_batch_size": self._notification_pending_admission_batch_size,
                "persisted_fingerprints": len(self._notification_persisted_fingerprints),
                "deduplication_cache_size": len(self._notification_delivery_ids),
                **storage_diagnostics,
                "deduplication_cache_limit": self._notification_deduplication_limit,
            }

    def diagnostics(self):
        """Return bounded, non-sensitive transport and shutdown diagnostics."""
        with self._socket_lock:
            pending = tuple(
                worker for worker in self._pending_socket_closes if worker.is_alive())
            registered_sockets = len(self._sockets)
            close_failures = tuple(self._socket_close_failures.values())
        worker = self._thread
        worker_alive = bool(worker and worker.is_alive())
        state = self.state
        with self._status_lock:
            handoff_error = self._last_handoff_error
            handoff_failures = self._handoff_failure_count
            optional_status = {
                name: dict(value) for name, value in self.optional_subscription_status.items()
                if isinstance(name, str) and isinstance(value, dict)
            }
            broadcaster_status = self.broadcaster_subscriptions_status
            broadcaster_error = self.broadcaster_subscriptions_error
            required_subscription_status = dict(self.required_subscription_status)
            required_chat_retry_state = {
                field: value for field, value in self._required_chat_retry_state.items()
                if field != "_claim_token"
            }
            subscription_revocations = [dict(item) for item in self._subscription_revocations[-32:]]
            optional_recovery_history = [dict(item) for item in self._optional_recovery_history[-32:]]
            optional_recovery_history_archive = [dict(item) for item in self._optional_recovery_history_archive[-128:]]
            required_chat_recovery_history = [dict(item) for item in self._required_chat_recovery_history[-32:]]
            session_generation = self._session_generation
            connection_history = [dict(item) for item in self._connection_history[-64:]]
            # Opaque claim tokens are scheduler-internal ownership markers.
            # Never expose them through diagnostics or persistence snapshots.
            optional_retry_state = {
                str(key): {
                    field: item for field, item in value.items()
                    if field != "_claim_token"
                }
                for key, value in self._optional_retry_state.items()
                if type(value) is dict
            }
            optional_retry_lookup = {
                key: {
                    field: item for field, item in value.items()
                    if field != "_claim_token"
                }
                for key, value in self._optional_retry_state.items()
                if isinstance(key, tuple) and len(key) == 2 and type(value) is dict
            }
            retry_scheduler_metrics = dict(self._retry_scheduler_metrics)
            optional_subscription_registrations = tuple(
                (name, tuple(copy.deepcopy(specs)))
                for name, (_, specs) in self._optional_subscription_specs.items()
            )
        # Derive current session/outage duration from the last persisted
        # transition. A duration is unavailable when no trustworthy transition
        # timestamp exists (for example, history was disabled or is empty).
        connection_duration = {
            "state": state,
            "state_since": None,
            "state_duration_seconds": None,
            "session_uptime_seconds": None,
            "outage_duration_seconds": None,
        }
        latest_connection = connection_history[-1] if connection_history else None
        if isinstance(latest_connection, dict) and latest_connection.get("to") == state:
            state_since = latest_connection.get("at")
            try:
                parsed_state_since = datetime.fromisoformat(state_since)
                if parsed_state_since.tzinfo is None:
                    parsed_state_since = parsed_state_since.replace(tzinfo=timezone.utc)
                duration = max(0.0, (datetime.now(timezone.utc) - parsed_state_since.astimezone(timezone.utc)).total_seconds())
                if math.isfinite(duration) and duration <= 315360000:
                    connection_duration["state_since"] = state_since
                    connection_duration["state_duration_seconds"] = round(duration, 1)
                    if state == "connected":
                        connection_duration["session_uptime_seconds"] = round(duration, 1)
                    else:
                        connection_duration["outage_duration_seconds"] = round(duration, 1)
            except (TypeError, ValueError, OverflowError):
                pass
        # Summarize only complete connected/outage intervals in the bounded
        # transition window. Open intervals are reported separately by
        # connection_duration above and are not mixed into historical averages.
        completed_sessions = []
        completed_outages = []
        connected_since = None
        outage_since = None
        outage_states = {
            "connecting", "awaiting_welcome", "subscribing", "reconnecting",
            "authorization_revoked", "authorization_error", "unavailable",
            "error", "failed", "connection_error",
        }
        terminal_states = {"stopping", "stopped"}
        for transition in connection_history:
            try:
                transition_at = datetime.fromisoformat(transition.get("at"))
                if transition_at.tzinfo is None:
                    transition_at = transition_at.replace(tzinfo=timezone.utc)
                transition_at = transition_at.astimezone(timezone.utc)
            except (TypeError, ValueError, OverflowError):
                continue
            previous_state = transition.get("from")
            next_state = transition.get("to")
            if next_state == "connected":
                if outage_since is not None:
                    elapsed = (transition_at - outage_since).total_seconds()
                    if 0 <= elapsed <= 315360000:
                        completed_outages.append(elapsed)
                    outage_since = None
                connected_since = transition_at
            elif previous_state == "connected":
                if connected_since is not None:
                    elapsed = (transition_at - connected_since).total_seconds()
                    if 0 <= elapsed <= 315360000:
                        completed_sessions.append(elapsed)
                connected_since = None
                if next_state in outage_states:
                    outage_since = transition_at
            elif next_state in terminal_states:
                outage_since = None
            elif outage_since is None and next_state in outage_states and previous_state in {
                "unknown", "stopped", "connecting",
            }:
                outage_since = transition_at
        connection_reliability = {
            "sample_sessions": len(completed_sessions),
            "sample_outages": len(completed_outages),
            "average_session_uptime_seconds": (
                round(sum(completed_sessions) / len(completed_sessions), 1)
                if completed_sessions else None
            ),
            "average_outage_seconds": (
                round(sum(completed_outages) / len(completed_outages), 1)
                if completed_outages else None
            ),
            "longest_outage_seconds": (
                round(max(completed_outages), 1) if completed_outages else None
            ),
            "history_window": len(connection_history),
        }
        subscription_inventory = {"desired": 1, "enabled": 0, "unavailable": 0, "unknown": 0}
        required_state = required_subscription_status.get("status")
        if required_state == "enabled":
            subscription_inventory["enabled"] += 1
        elif required_state == "unavailable":
            subscription_inventory["unavailable"] += 1
        else:
            subscription_inventory["unknown"] += 1
        for family, specs in optional_subscription_registrations:
            family_state = optional_status.get(family, {})
            event_states = family_state.get("events", {}) if isinstance(family_state, dict) else {}
            for spec in specs:
                subscription_inventory["desired"] += 1
                event_state = event_states.get(spec.get("type"))
                event_status = event_state.get("status") if isinstance(event_state, dict) else None
                if event_status == "enabled":
                    subscription_inventory["enabled"] += 1
                elif event_status == "unavailable":
                    subscription_inventory["unavailable"] += 1
                else:
                    subscription_inventory["unknown"] += 1
        subscription_inventory["revocations_observed"] = len(subscription_revocations)

        try:
            now = self._clock()
            if (isinstance(now, bool) or not isinstance(now, (int, float))
                    or not math.isfinite(now)):
                raise ValueError("invalid monotonic clock value")
            retry_clock_available = True
        except Exception:
            # Diagnostics must remain readable even when an injected clock
            # fails. Do not invent retry countdowns without a valid timebase.
            now = 0.0
            retry_clock_available = False
        optional_retry_deadlines = []
        optional_retry_queued = 0
        optional_unavailable_count = 0
        optional_blocked_count = 0
        optional_exhausted_count = 0
        optional_retry_details = {}
        for family, specs in optional_subscription_registrations:
            family_state = optional_status.get(family, {})
            event_states = family_state.get("events", {}) if isinstance(family_state, dict) else {}
            for spec in specs:
                event_type = spec.get("type")
                event_state = event_states.get(event_type)
                if not isinstance(event_state, dict) or event_state.get("status") != "unavailable":
                    continue
                optional_unavailable_count += 1
                retry = optional_retry_lookup.get((family, event_type), {})
                retry_status = retry.get("status", "scheduled")
                if retry_status not in {"scheduled", "manual_pending", "running", "exhausted", "blocked", "stopped"}:
                    retry_status = "scheduled"
                try:
                    retry_attempts = self._safe_retry_attempts(retry)
                except (TypeError, ValueError, OverflowError):
                    retry_attempts = 0
                retry_detail = {
                    "family": family,
                    "event_type": event_type,
                    "status": retry_status,
                    "attempts": max(0, min(5, retry_attempts)),
                }
                if retry_status == "blocked":
                    optional_blocked_count += 1
                elif retry_status == "exhausted":
                    optional_exhausted_count += 1
                if retry_status in {"scheduled", "manual_pending", "running"}:
                    optional_retry_queued += 1
                    try:
                        retry_deadline = float(retry.get("next_retry_at", now))
                    except (TypeError, ValueError, OverflowError):
                        retry_deadline = now
                    if not math.isfinite(retry_deadline):
                        retry_deadline = now
                    if retry_clock_available:
                        retry_in = max(0.0, retry_deadline - now)
                        optional_retry_deadlines.append(retry_in)
                        retry_detail["next_retry_in"] = round(retry_in, 2)
                    else:
                        retry_detail["next_retry_in"] = None
                optional_retry_details[f"{family}:{event_type}"] = retry_detail
        required_retry_queued = int(
            required_subscription_status.get("status") == "unavailable"
            and type(required_chat_retry_state.get("status")) is str
            and required_chat_retry_state.get("status") in {"manual_pending", "scheduled", "running"}
        )
        if required_retry_queued and retry_clock_available:
            try:
                required_retry_deadline = float(required_chat_retry_state.get("next_retry_at", now))
            except (TypeError, ValueError, OverflowError):
                required_retry_deadline = now
            if not math.isfinite(required_retry_deadline):
                required_retry_deadline = now
            required_retry_in = max(0.0, required_retry_deadline - now)
        else:
            required_retry_in = None
        notification_metrics = self._notification_diagnostics_snapshot()
        if close_failures:
            shutdown_detail = "socket_close_failed"
        elif pending or (registered_sockets and self._stop.is_set()):
            shutdown_detail = "socket_close_pending"
        elif worker_alive and self._stop.is_set():
            shutdown_detail = "worker_stopping"
        elif state == "stopped":
            shutdown_detail = "stopped"
        else:
            shutdown_detail = "none"
        if state in {"authorization_error", "authorization_revoked"}:
            connection_health = {
                "status": "attention",
                "issue": "authorization_required",
                "action": "Reconnect the broadcaster Twitch account and grant the requested EventSub permissions.",
                "retry_in": None,
            }
        elif state == "stopping":
            connection_health = {
                "status": "recovering",
                "issue": "shutdown_in_progress",
                "action": "Wait for the EventSub worker and socket shutdown to finish before restarting.",
                "retry_in": None,
            }
        elif state == "stopped":
            connection_health = {
                "status": "offline",
                "issue": "runtime_stopped",
                "action": "Start the native Twitch runtime to establish an EventSub connection.",
                "retry_in": None,
            }
        elif state == "connected" and not worker_alive:
            connection_health = {
                "status": "attention",
                "issue": "worker_not_running",
                "action": "Restart the native Twitch runtime; the connection state has no active worker.",
                "retry_in": None,
            }
        elif (state == "connected" and required_subscription_status.get("status") == "unavailable"
              and required_chat_retry_state.get("status") == "blocked"):
            connection_health = {
                "status": "attention",
                "issue": "required_chat_subscription_blocked",
                "action": "Reconnect the Twitch accounts and grant the required chat EventSub permissions, then manually retry the chat subscription.",
                "retry_in": None,
            }
        elif (state == "connected" and required_subscription_status.get("status") == "unavailable"
              and required_chat_retry_state.get("status") == "exhausted"):
            connection_health = {
                "status": "degraded",
                "issue": "required_chat_subscription_retries_exhausted",
                "action": "Inspect the required chat subscription error, resolve the underlying issue, then manually retry.",
                "retry_in": None,
            }
        elif (state == "connected" and required_subscription_status.get("status") == "unavailable"
              and required_chat_retry_state.get("status") == "stopped"):
            connection_health = {
                "status": "attention",
                "issue": "required_chat_subscription_retry_stopped",
                "action": "Restart the native Twitch runtime to resume required chat subscription recovery.",
                "retry_in": None,
            }
        elif state == "connected" and required_subscription_status.get("status") == "unavailable":
            connection_health = {
                "status": "degraded",
                "issue": "required_chat_subscription_unavailable",
                "action": "Retry the required chat subscription; if it remains unavailable, re-authorize the broadcaster and bot accounts.",
                "retry_in": required_retry_in,
            }
        elif state == "connected" and optional_retry_queued:
            connection_health = {
                "status": "degraded",
                "issue": "optional_subscriptions_recovering",
                "action": "EventSub is connected. Allow the scheduled optional-subscription retries to run.",
                "retry_in": min(optional_retry_deadlines) if optional_retry_deadlines else None,
            }
        elif state == "connected" and optional_blocked_count:
            connection_health = {
                "status": "attention",
                "issue": "optional_subscriptions_blocked",
                "action": "Reconnect the broadcaster Twitch account and grant the missing EventSub permissions, then retry the affected subscriptions.",
                "retry_in": None,
            }
        elif state == "connected" and optional_exhausted_count:
            connection_health = {
                "status": "degraded",
                "issue": "optional_subscription_retries_exhausted",
                "action": "Inspect the affected optional subscription errors and manually retry after resolving the underlying issue.",
                "retry_in": None,
            }
        elif state == "connected" and optional_unavailable_count:
            connection_health = {
                "status": "degraded",
                "issue": "optional_subscriptions_unavailable",
                "action": "Inspect the affected optional subscription errors and retry the unavailable subscriptions.",
                "retry_in": None,
            }
        elif state == "connected" and notification_metrics.get("storage_status") == "degraded":
            connection_health = {
                "status": "degraded",
                "issue": "notification_history_storage_degraded",
                "action": "Inspect the local EventSub connection-history storage path and permissions; notification delivery may continue, but recovery and deduplication history may not survive a restart.",
                "retry_in": None,
            }
        elif state == "connected" and notification_metrics.get("pending_admissions", 0):
            connection_health = {
                "status": "degraded",
                "issue": "notification_admissions_pending",
                "action": "EventSub notifications are waiting for local admission. Inspect consumer backpressure and allow the supervised retry queue to drain.",
                "retry_in": None,
            }
        elif state == "connected" and notification_metrics.get("callback_errors", 0):
            connection_health = {
                "status": "degraded",
                "issue": "notification_consumer_errors",
                "action": "Inspect the local Twitch event consumer and dispatch queue; rejected notifications are not replayed by reconnecting.",
                "retry_in": None,
            }
        elif state == "connected" and notification_metrics.get("rejected", 0):
            connection_health = {
                "status": "degraded",
                "issue": "notification_admission_rejections",
                "action": "Inspect dispatch queue capacity and event admission; rejected Twitch notifications are not replayed by reconnecting.",
                "retry_in": None,
            }
        elif state == "connected":
            connection_health = {
                "status": "healthy",
                "issue": "none",
                "action": "No action required.",
                "retry_in": None,
            }
        elif state in {"connecting", "awaiting_welcome", "subscribing", "reconnecting"}:
            connection_health = {
                "status": "recovering",
                "issue": "connection_transition",
                "action": "EventSub is establishing or restoring its session. Wait for the next connection update.",
                "retry_in": None,
            }
        else:
            connection_health = {
                "status": "unknown",
                "issue": "connection_state_unknown",
                "action": "Inspect the Twitch connection state and runtime logs.",
                "retry_in": None,
            }
        return {
            "state": state,
            "worker_alive": worker_alive,
            "registered_socket_count": registered_sockets,
            "pending_socket_close_count": len(pending),
            "socket_close_error_count": len(close_failures),
            "socket_close_error": close_failures[0][1] if close_failures else "",
            # Keep the full bounded set of failure classes: the legacy single
            # value remains for compatibility, but must not hide independent
            # socket failures from operator-facing diagnostics.
            "socket_close_error_types": sorted({failure for _, failure in close_failures})[:16],
            "shutdown_detail": shutdown_detail,
            "connection_health": connection_health,
            "connection_transition_count": self._connection_transition_count,
            "connection_history": [dict(item) for item in self._connection_history[-32:]],
            "connection_duration": connection_duration,
            "connection_reliability": connection_reliability,
            "connection_history_storage": {
                "status": self._connection_history_storage_status,
                "error": self._connection_history_storage_error,
                "dirty": self._connection_history_storage_dirty,
                "failures": self._connection_history_storage_failures,
                "retry_pending": self._connection_history_storage_dirty,
            },
            "last_handoff_error": handoff_error,
            "handoff_failure_count": handoff_failures,
            "optional_subscription_status": optional_status,
            "subscription_inventory": subscription_inventory,
            "optional_subscription_retry_state": optional_retry_state,
            "broadcaster_subscriptions_status": broadcaster_status,
            "broadcaster_subscriptions_error": broadcaster_error,
            "required_subscription_status": required_subscription_status,
            "required_chat_retry_state": required_chat_retry_state,
            "optional_subscription_retry_details": optional_retry_details,
            "retry_scheduler": {
                "required_queued": required_retry_queued,
                "optional_queued": optional_retry_queued,
                "required_next_retry_in": required_retry_in,
                "required_status": required_chat_retry_state.get("status", "idle"),
                "optional_next_retry_in": min(optional_retry_deadlines) if optional_retry_deadlines else None,
                "clock_available": retry_clock_available,
                "metrics": retry_scheduler_metrics,
            },
            "subscription_revocations": subscription_revocations,
            "session_generation": session_generation,
            "notifications": notification_metrics,
            "optional_recovery_history": optional_recovery_history,
            "optional_recovery_history_archive": optional_recovery_history_archive,
            "required_chat_recovery_history": required_chat_recovery_history,
        }


    def retry_optional_subscriptions(self, family=None, event_type=None, required_chat=False):
        """Atomically schedule recovery for the currently active EventSub session.

        Returns a bounded summary; reconciliation always runs on the WebSocket
        worker so callers never race provider subscription state themselves.
        """
        if type(required_chat) is not bool:
            return {"scheduled": 0, "reason": "invalid_required_chat_selector"}
        if family is not None and type(family) is not str:
            return {"scheduled": 0, "reason": "unknown_family"}
        if event_type is not None and type(event_type) is not str:
            return {"scheduled": 0, "reason": "invalid_event_type"}
        wake_worker = False
        # The injected clock is host code. Snapshot session ownership first,
        # call it without holding the status lock, then revalidate before any
        # retry state is changed.
        with self._status_lock:
            session_id = self._session_id
            session_generation = self._session_generation
            if self._stop.is_set() or not session_id or not self._thread or not self._session_ready:
                return {"scheduled": 0, "reason": "session_not_ready"}
        try:
            now = self._clock()
            if (isinstance(now, bool) or not isinstance(now, (int, float))
                    or not math.isfinite(now)):
                raise ValueError("invalid monotonic clock value")
        except Exception:
            return {"scheduled": 0, "reason": "clock_unavailable"}
        with self._status_lock:
            if (self._stop.is_set() or session_id != self._session_id
                    or session_generation != self._session_generation
                    or not self._thread or not self._session_ready):
                return {"scheduled": 0, "reason": "session_changed"}
            if required_chat:
                if family is not None or event_type is not None:
                    return {"scheduled": 0, "reason": "conflicting_retry_selectors"}
                retry_state = self._required_chat_retry_state
                required_status = self.required_subscription_status
                if type(retry_state) is not dict or type(required_status) is not dict:
                    return {"scheduled": 0, "reason": "invalid_retry_state"}
                required_state = retry_state.get("status")
                if required_state == "running":
                    return {"scheduled": 0, "reason": "required_chat_recovery_in_progress"}
                if required_state == "manual_pending":
                    return {"scheduled": 0, "reason": "required_chat_recovery_already_scheduled"}
                if (required_status.get("status") != "unavailable"
                        or type(self._required_chat_spec) is not dict):
                    return {"scheduled": 0, "reason": "required_chat_not_unavailable"}
                self._required_chat_retry_state = {
                    "attempts": 0, "next_retry_at": now, "status": "manual_pending",
                }
                wake_worker = True
                response = {"scheduled": 1, "event_types": [CHAT_MESSAGE_TYPE], "reason": ""}
            else:
                registry = self._optional_subscription_specs
                statuses = self.optional_subscription_status
                retries = self._optional_retry_state
                if (type(registry) is not dict or type(statuses) is not dict
                        or type(retries) is not dict):
                    return {"scheduled": 0, "reason": "invalid_retry_state"}
                if family is not None and family not in registry:
                    return {"scheduled": 0, "reason": "unknown_family"}
                if event_type is not None and (not event_type or len(event_type) > 160):
                    return {"scheduled": 0, "reason": "invalid_event_type"}
                selected = (
                    [(family, registry[family])]
                    if family is not None else list(registry.items())
                )
                scheduled = []
                for name, registration in selected:
                    if (type(name) is not str or type(registration) is not tuple
                            or len(registration) != 2 or type(registration[1]) is not list):
                        continue
                    registration_types = [
                        spec.get("type") for spec in registration[1]
                        if type(spec) is dict and type(spec.get("type")) is str
                    ]
                    if (len(registration_types) != len(registration[1])
                            or len(registration_types) != len(set(registration_types))):
                        # Match the worker's recovery contract validation: a
                        # duplicate identity cannot be scheduled successfully.
                        continue
                    current = statuses.get(name, {})
                    if type(current) is not dict:
                        continue
                    event_states = current.get("events", {})
                    if type(event_states) is not dict:
                        continue
                    for spec in registration[1]:
                        if type(spec) is not dict or type(spec.get("type")) is not str:
                            continue
                        candidate_type = spec["type"]
                        if event_type is not None and candidate_type != event_type:
                            continue
                        state = event_states.get(candidate_type)
                        if type(state) is not dict or state.get("status") != "unavailable":
                            continue
                        key = (name, candidate_type)
                        retry = retries.get(key, {})
                        if type(retry) is not dict:
                            continue
                        if (type(retry.get("status")) is str
                                and retry.get("status") in {"scheduled", "running", "manual_pending"}):
                            continue
                        self._optional_retry_state[key] = {
                            "attempts": 0, "next_retry_at": now, "status": "manual_pending",
                        }
                        scheduled.append(candidate_type)
                wake_worker = bool(scheduled)
                response = {
                    "scheduled": len(scheduled),
                    "event_types": sorted(set(scheduled))[:64],
                    "reason": "" if scheduled else "no_unavailable_matching_subscriptions",
                }
            # Session ownership was checked while holding the same lock used
            # by recovery completion and reconnect status publication.
            if (session_id != self._session_id
                    or session_generation != self._session_generation):
                return {"scheduled": 0, "reason": "session_changed"}
            # Publish the wakeup under the same lock used by the worker when
            # consuming it. This prevents a concurrent manual retry from being
            # erased by the worker's Event.clear().
            if wake_worker:
                self._optional_retry_wakeup.set()
        return response

    @staticmethod
    def _validate_websocket_url(url):
        # Twitch reconnect URLs are ASCII URLs. Reject non-ASCII whitespace,
        # controls and Unicode lookalikes before URL parsing or socket creation.
        if (not isinstance(url, str) or not url or len(url) > 4096
                or any(ord(char) < 33 or ord(char) > 126 for char in url)):
            raise TwitchEventSubError("Twitch supplied an invalid EventSub WebSocket URL.")
        try:
            parts = urlsplit(url)
            port = parts.port
        except (TypeError, ValueError):
            raise TwitchEventSubError("Twitch supplied an invalid EventSub WebSocket URL.") from None
        if (parts.scheme != "wss" or parts.hostname != "eventsub.wss.twitch.tv"
                or port not in (None, 443) or parts.path != "/ws"
                or parts.username is not None or parts.password is not None
                or parts.fragment):
            raise TwitchEventSubError("Twitch supplied an invalid EventSub WebSocket URL.")
        return url

    def _connect(self, url):
        self._validate_websocket_url(url)
        if self._factory is None:
            import websocket
            factory = websocket.create_connection
        else:
            factory = self._factory
        # The WebSocket library uses its initial timeout for the TCP/TLS
        # connection and HTTP upgrade as well as subsequent reads. A 250 ms
        # handshake budget is too short for real deployments; use a practical
        # connect deadline, then switch the established socket to the short
        # polling timeout used by the worker's keepalive/recovery loop.
        # create_connection forwards options to both the WebSocket constructor
        # and connect(). enable_multithread is a constructor option, so passing
        # it here leaks into connect() and raises TypeError. The library's
        # default already enables multithread support.
        # Keep the handshake portable across websocket-client releases.
        # Twitch EventSub does not require a custom Origin header, and this
        # optional keyword is forwarded through connect() by create_connection.
        sock = factory(url, timeout=EVENTSUB_CONNECT_TIMEOUT_SECONDS)
        try:
            set_timeout = getattr(sock, "settimeout", None)
            if callable(set_timeout):
                set_timeout(EVENTSUB_READ_TIMEOUT_SECONDS)
        except BaseException:
            # The socket is not published to the lifecycle registry until
            # _connect returns. If timeout configuration fails here, close
            # the otherwise-unowned transport before propagating the error.
            close = getattr(sock, "close", None)
            if callable(close):
                try:
                    close()
                except BaseException:
                    pass
            raise
        return sock

    @staticmethod
    def _recv(sock):
        import websocket
        try:
            return sock.recv_data(control_frame=True)
        except websocket.WebSocketTimeoutException:
            return None
        except websocket.WebSocketConnectionClosedException:
            raise TwitchEventSubTransientError("Twitch EventSub WebSocket closed.") from None
        except TimeoutError:
            return None

    def _read_json(self, sock):
        import websocket
        item = self._recv(sock)
        if item is None:
            return None
        opcode, payload = item
        if opcode == websocket.ABNF.OPCODE_PING:
            sock.pong(payload)
            return None
        if opcode == websocket.ABNF.OPCODE_PONG:
            return None
        if opcode == websocket.ABNF.OPCODE_CLOSE:
            raise TwitchEventSubTransientError("Twitch EventSub WebSocket closed.")
        if opcode != websocket.ABNF.OPCODE_TEXT:
            raise TwitchEventSubError("Twitch sent an unsupported WebSocket frame.")
        return parse_eventsub_frame(payload)

    def _welcome(self, sock, *, old_socket=None, deadline_seconds=9.0):
        # During handoff, the old socket remains authoritative only for the
        # generation that owned it when replacement welcome began.
        with self._status_lock:
            old_session_id = self._session_id
            old_session_generation = self._session_generation
        deadline = self._clock() + deadline_seconds
        while not self._stop.is_set() and self._clock() < deadline:
            frame = self._read_json(sock)
            if frame is not None:
                kind = frame["metadata"]["message_type"]
                if kind == "session_reconnect":
                    # A replacement transport can itself be retired before it
                    # welcomes. Preserve that protocol handoff signal so the
                    # worker follows the newest reconnect URL instead of
                    # discarding it as a generic failed welcome.
                    self._handle_frame(frame)
                if kind != "session_welcome":
                    raise TwitchEventSubError("Twitch did not send a welcome message first.")
                session = _object(_object(frame.get("payload"), "payload").get("session"), "session")
                session_id = session.get("id")
                timeout = session.get("keepalive_timeout_seconds")
                if (not _safe_eventsub_text(session_id, maximum=256)
                        or isinstance(timeout, bool) or not isinstance(timeout, int)
                        or not 10 <= timeout <= _MAX_KEEPALIVE_SECONDS):
                    raise TwitchEventSubError("Twitch welcome session is invalid.")
                # Keepalive deadlines belong to the newly welcomed session.
                # Old-socket activity during handoff must not extend its window.
                self._last_activity = self._clock()
                return session_id, timeout
            if old_socket is not None:
                try:
                    old_frame = self._read_json(old_socket)
                    if old_frame is not None:
                        # Old-session traffic is best-effort during handoff.
                        # A malformed/stale frame from the retiring socket must
                        # never invalidate a replacement that is still within
                        # its own welcome deadline.
                        self._handle_frame(
                            old_frame, update_activity=False,
                            expected_session_id=old_session_id,
                            expected_session_generation=old_session_generation,
                        )
                except BaseException:
                    # Every failure from the retiring transport or its
                    # best-effort frame handling belongs to that old socket.
                    # It must not abort the replacement session's welcome.
                    old_socket = None
            self._wait(0.01)
        raise TwitchEventSubTransientError("Twitch EventSub welcome deadline expired.")

    def _handle_frame(self, frame, *, update_activity=True, expected_session_id=None, expected_session_generation=None):
        # Validate the outer envelope before indexing it. Malformed provider
        # frames are rejected as notification errors so the serving loop can
        # discard them without tearing down an otherwise healthy socket.
        if type(frame) is not dict or type(frame.get("metadata")) is not dict:
            raise TwitchEventSubError("EventSub frame envelope is invalid.")
        kind = frame["metadata"].get("message_type")
        if not isinstance(kind, str) or not _safe_eventsub_text(kind, maximum=128):
            raise TwitchEventSubError("EventSub frame message type is invalid.")
        if kind == "session_keepalive":
            if update_activity:
                # The injected clock is host code. Sample it before taking
                # lifecycle/admission locks, then fence the write by generation.
                try:
                    activity_timestamp = self._clock()
                    if (isinstance(activity_timestamp, bool)
                            or not isinstance(activity_timestamp, (int, float))
                            or not math.isfinite(activity_timestamp)):
                        activity_timestamp = None
                except Exception:
                    # Activity telemetry must never turn a valid keepalive
                    # into a transport failure or force an unnecessary reconnect.
                    activity_timestamp = None
                with self._notification_lock:
                    with self._status_lock:
                        if (self._stop.is_set()
                                or (expected_session_id is not None and (
                                    self._session_id != expected_session_id
                                    or self._session_generation != expected_session_generation
                                ))):
                            return
                        if activity_timestamp is not None:
                            self._last_activity = float(activity_timestamp)
            return
        if kind == "notification":
            subscription_type = frame["metadata"].get("subscription_type")
            if (not isinstance(subscription_type, str)
                    or not _safe_eventsub_text(subscription_type, maximum=128)
                    or not subscription_type.isascii()):
                raise TwitchEventSubError("EventSub notification subscription type is invalid.")
            if subscription_type == CHAT_MESSAGE_TYPE:
                event = normalize_chat_notification(
                    frame, broadcaster_user_id=self.broadcaster_user_id,
                    bot_user_id=self.bot_user_id,
                )
            elif subscription_type == CHAT_NOTIFICATION_TYPE:
                event = normalize_shared_chat_raid_notification(frame, broadcaster_user_id=self.broadcaster_user_id)
                if event is None:
                    return
            elif isinstance(subscription_type, str) and subscription_type in STREAM_EVENT_TYPES:
                event = normalize_stream_lifecycle_notification(
                    frame, broadcaster_user_id=self.broadcaster_user_id,
                )
            elif subscription_type == AD_BREAK_BEGIN_TYPE:
                event = normalize_ad_break_begin_notification(
                    frame, broadcaster_user_id=self.broadcaster_user_id,
                )
            elif subscription_type in BAN_EVENT_TYPES:
                event = normalize_ban_notification(frame, broadcaster_user_id=self.broadcaster_user_id)
            elif subscription_type in AUTOMOD_MESSAGE_EVENT_TYPES:
                event = normalize_automod_message_notification(
                    frame, broadcaster_user_id=self.broadcaster_user_id,
                    moderator_user_id=self.bot_user_id,
                )
            elif subscription_type == FOLLOW_EVENT_TYPE:
                event = normalize_follow_notification(frame, broadcaster_user_id=self.broadcaster_user_id)
            elif subscription_type == RAID_EVENT_TYPE:
                event = normalize_raid_notification(frame, broadcaster_user_id=self.broadcaster_user_id)
            elif subscription_type == CHEER_EVENT_TYPE:
                event = normalize_cheer_notification(frame, broadcaster_user_id=self.broadcaster_user_id)
            elif subscription_type in HYPE_TRAIN_EVENT_TYPES:
                event = normalize_hype_train_notification(frame, broadcaster_user_id=self.broadcaster_user_id)
            elif subscription_type in POLL_EVENT_TYPES:
                event = normalize_poll_notification(frame, broadcaster_user_id=self.broadcaster_user_id)
            elif subscription_type in PREDICTION_EVENT_TYPES:
                event = normalize_prediction_notification(frame, broadcaster_user_id=self.broadcaster_user_id)
            elif subscription_type in GOAL_EVENT_TYPES:
                event = normalize_goal_notification(frame, broadcaster_user_id=self.broadcaster_user_id)
            elif subscription_type == CHANNEL_UPDATE_TYPE:
                event = normalize_channel_update_notification(frame, broadcaster_user_id=self.broadcaster_user_id)
            elif subscription_type in SHOUTOUT_EVENT_TYPES:
                event = normalize_shoutout_notification(frame, broadcaster_user_id=self.broadcaster_user_id)
            elif subscription_type in CHAT_MESSAGE_MODERATION_EVENT_TYPES:
                event = normalize_chat_message_moderation_notification(frame, broadcaster_user_id=self.broadcaster_user_id,
                    bot_user_id=self.bot_user_id)
            elif subscription_type == CHAT_MESSAGE_DELETE_TYPE:
                event = normalize_chat_message_delete_notification(frame, broadcaster_user_id=self.broadcaster_user_id)
            elif subscription_type in CHAT_CLEAR_EVENT_TYPES:
                event = normalize_chat_clear_notification(frame, broadcaster_user_id=self.broadcaster_user_id)
            elif subscription_type in WARNING_EVENT_TYPES:
                event = normalize_warning_notification(frame, broadcaster_user_id=self.broadcaster_user_id)
            elif subscription_type in UNBAN_REQUEST_EVENT_TYPES:
                event = normalize_unban_request_notification(frame, broadcaster_user_id=self.broadcaster_user_id)
            elif subscription_type in SUSPICIOUS_USER_EVENT_TYPES:
                event = normalize_suspicious_user_notification(frame, broadcaster_user_id=self.broadcaster_user_id)
            elif subscription_type in SHIELD_MODE_EVENT_TYPES:
                event = normalize_shield_mode_notification(frame, broadcaster_user_id=self.broadcaster_user_id)
            elif subscription_type in VIP_EVENT_TYPES:
                event = normalize_vip_notification(frame, broadcaster_user_id=self.broadcaster_user_id)
            elif subscription_type in MODERATOR_ROLE_EVENT_TYPES:
                event = normalize_moderator_role_notification(frame, broadcaster_user_id=self.broadcaster_user_id)
            elif subscription_type == CHAT_SETTINGS_UPDATE_TYPE:
                event = normalize_chat_settings_update_notification(frame, broadcaster_user_id=self.broadcaster_user_id)
            elif subscription_type in GUEST_STAR_EVENT_TYPES:
                event = normalize_guest_star_notification(frame, broadcaster_user_id=self.broadcaster_user_id)
            elif subscription_type in SHARED_CHAT_EVENT_TYPES:
                event = normalize_shared_chat_notification(frame, broadcaster_user_id=self.broadcaster_user_id)
            elif subscription_type in CHARITY_EVENT_TYPES:
                event = normalize_charity_notification(frame, broadcaster_user_id=self.broadcaster_user_id)
            elif isinstance(subscription_type, str) and subscription_type in SUBSCRIPTION_EVENT_TYPES:
                event = normalize_subscription_notification(frame, broadcaster_user_id=self.broadcaster_user_id)
            elif subscription_type == REWARD_REDEMPTION_TYPE:
                event = normalize_reward_redemption_notification(frame, broadcaster_user_id=self.broadcaster_user_id)
            elif subscription_type == REWARD_REDEMPTION_UPDATE_TYPE:
                event = normalize_reward_redemption_update_notification(frame, broadcaster_user_id=self.broadcaster_user_id)
            else:
                # Forward-compatible EventSub servers may deliver event types
                # this runtime does not yet normalize. They are still valid
                # transport activity and must refresh the keepalive deadline.
                # Sample the injected clock before taking lifecycle locks.
                activity_timestamp = None
                if update_activity:
                    try:
                        sampled_activity = self._clock()
                        if (not isinstance(sampled_activity, bool)
                                and isinstance(sampled_activity, (int, float))
                                and math.isfinite(sampled_activity)):
                            activity_timestamp = float(sampled_activity)
                    except Exception:
                        activity_timestamp = None
                # Ignore unknown payloads, but expose bounded metadata so
                # operators can spot missing support without retaining payloads.
                with self._notification_lock:
                    with self._status_lock:
                        if (self._stop.is_set()
                                or (expected_session_id is not None and (
                                    self._session_id != expected_session_id
                                    or self._session_generation != expected_session_generation
                                ))):
                            return
                        if activity_timestamp is not None:
                            self._last_activity = activity_timestamp
                    self._notification_unsupported += 1
                    self._notification_last_unsupported_type = (
                        subscription_type if isinstance(subscription_type, str) else "unknown"
                    )[:128]
                return
            if not isinstance(event, NormalizedEvent):
                raise TwitchEventSubError(
                    "EventSub notification did not produce a normalized event."
                )
            # Avoid invoking the injected host clock while either admission
            # or lifecycle locks are held. The subsequent generation fence
            # decides whether this sample still belongs to the active session.
            activity_timestamp = None
            if update_activity:
                try:
                    sampled_activity = self._clock()
                    if (not isinstance(sampled_activity, bool)
                            and isinstance(sampled_activity, (int, float))
                            and math.isfinite(sampled_activity)):
                        activity_timestamp = float(sampled_activity)
                except Exception:
                    # Delivery admission is independent from optional activity
                    # telemetry; a failing host clock must not drop Twitch events.
                    activity_timestamp = None
            persist_admission = False
            fatal_callback_error = None
            with self._notification_lock:
                # Session replacement uses the same notification -> status
                # lock order, making this ownership check the atomic admission
                # boundary: a retired generation cannot mutate dedupe, counters,
                # callbacks, or durable history after handoff.
                with self._status_lock:
                    if (self._stop.is_set()
                            or (expected_session_id is not None and (
                                self._session_id != expected_session_id
                                or self._session_generation != expected_session_generation
                            ))):
                        return
                    if activity_timestamp is not None:
                        self._last_activity = activity_timestamp
                delivery_key = event.deduplication_key
                # Events without an authoritative provider delivery identity
                # cannot be safely deduplicated. In particular, None must not
                # become a shared identity that suppresses every later event
                # from providers/adapters that omit delivery IDs.
                delivery_fingerprint = (
                    hashlib.sha256(delivery_key.encode("utf-8", errors="replace")).hexdigest()
                    if delivery_key is not None else None
                )
                if (delivery_key is not None and (
                        delivery_key in self._notification_delivery_ids
                        or delivery_key in self._notification_pending_admissions
                        or delivery_fingerprint in self._notification_persisted_fingerprints)):
                    self._notification_duplicate_count += 1
                    # A fingerprint restored from disk may not yet exist in the
                    # current process LRU. Promote it into the live cache so later
                    # duplicates take the fast path without another disk lookup.
                    self._notification_delivery_ids[delivery_key] = None
                    self._notification_delivery_ids.move_to_end(delivery_key)
                    while len(self._notification_delivery_ids) > self._notification_deduplication_limit:
                        self._notification_delivery_ids.popitem(last=False)
                    persist_admission = True
                else:
                    # Preserve the normalized delivery before invoking external
                    # code: a rejecting callback may mutate its argument before
                    # returning False, but the retry must retain the original payload.
                    pending_event = _serialize_pending_event(event) if delivery_key is not None else event
                    try:
                        admitted = self.on_event(event)
                    except Exception:
                        # A local consumer failure is not a transport failure. Twitch
                        # does not replay notifications after reconnect, so reconnecting
                        # cannot recover this delivery and would amplify local overload.
                        self._notification_callback_errors += 1
                        self._notification_rejected += 1
                        self._notification_retry_last_outcome = "callback_error"
                        # The callback may have performed side effects before raising.
                        # Treat the outcome as terminal to prevent provider duplicates
                        # from repeating those ambiguous effects.
                        self._remember_notification_delivery(delivery_key, delivery_fingerprint)
                        persist_admission = True
                    except BaseException as exc:
                        # Fatal host exceptions are still ambiguous callback
                        # outcomes. Defer propagation until the terminal
                        # deduplication checkpoint has been persisted.
                        self._notification_callback_errors += 1
                        self._notification_rejected += 1
                        self._notification_retry_last_outcome = "callback_error"
                        self._remember_notification_delivery(delivery_key, delivery_fingerprint)
                        persist_admission = True
                        fatal_callback_error = exc
                    else:
                        if admitted is False or admitted is EventAdmissionOutcome.RETRY:
                            # Explicit backpressure guarantees no downstream side
                            # effect, so preserve the immutable delivery for retry.
                            self._notification_rejected += 1
                            # Preserve FIFO ownership: a full retry queue must not
                            # discard an older delivery that is already waiting.
                            self._store_pending_notification_admission(
                                delivery_key, pending_event, delivery_fingerprint,
                                subscription_type=subscription_type,
                            )
                        elif admitted is EventAdmissionOutcome.REJECTED:
                            # A terminal validation/scope/generation rejection is
                            # not queue backpressure. Retrying it can never succeed
                            # and can pin the oldest delivery ahead of valid chat.
                            self._notification_rejected += 1
                            self._notification_retry_last_outcome = "terminal_rejection"
                            self._remember_notification_delivery(delivery_key, delivery_fingerprint)
                        else:
                            self._notification_admitted += 1
                            self._remember_notification_delivery(delivery_key, delivery_fingerprint)
                        persist_admission = True
            if persist_admission:
                try:
                    self._persist_connection_history(force=True)
                except BaseException:
                    if fatal_callback_error is None:
                        raise
                    # Keep the fatal consumer exception as the primary failure.
                    # Persistence has already marked history storage degraded;
                    # do not let a secondary checkpoint failure mask the cause.
            if fatal_callback_error is not None:
                raise fatal_callback_error
            return
        if kind == "revocation":
            subscription = _object(
                _object(frame.get("payload"), "payload").get("subscription"),
                "subscription",
            )
            revoked_type = subscription.get("type")
            if (not isinstance(revoked_type, str)
                    or revoked_type not in {CHAT_MESSAGE_TYPE, *EVENTSUB_REVOCATION_FAMILY_BY_TYPE}):
                return
            raw_status = subscription.get("status", "revoked")
            known_statuses = {
                "authorization_revoked", "user_removed", "version_removed",
                "moderator_removed", "beta_maintenance",
            }
            status = raw_status if isinstance(raw_status, str) and raw_status in known_statuses else "unknown"
            family = EVENTSUB_REVOCATION_FAMILY_BY_TYPE.get(revoked_type)
            reason = "subscription_" + status
            received_at = round(time.time(), 3)
            metadata = frame.get("metadata", {})
            message_id = metadata.get("message_id") if isinstance(metadata, dict) else None
            if not _safe_eventsub_text(message_id, maximum=256):
                message_id = None
            # Reject replayed or retired-session deliveries before invoking the
            # injected clock. The final locked check below closes the race with
            # another frame or a reconnect while the clock callback runs.
            with self._status_lock:
                if (message_id is not None and any(
                        isinstance(item, dict) and item.get("message_id") == message_id
                        for item in self._subscription_revocations)):
                    return
                if (expected_session_id is not None
                        and (self._session_id != expected_session_id
                             or self._session_generation != expected_session_generation)):
                    return
            retry_deadline = None
            if status == "beta_maintenance":
                # The injected clock is host code. Never invoke it while the
                # lifecycle lock is held; a callback may reconfigure this
                # provider. Session ownership is rechecked before publication.
                try:
                    retry_now = self._clock()
                    if (not isinstance(retry_now, bool)
                            and isinstance(retry_now, (int, float))
                            and math.isfinite(retry_now)):
                        retry_deadline = float(retry_now) + 30.0
                except Exception:
                    retry_deadline = None
            with self._status_lock:
                # EventSub deliveries are at-least-once. A repeated revocation
                # must not reset retry state or duplicate the audit record.
                if (message_id is not None and any(
                        isinstance(item, dict) and item.get("message_id") == message_id
                        for item in self._subscription_revocations)):
                    return
                # The retiring socket is read opportunistically during reconnect
                # handoff. Its revocations must not mutate the replacement
                # session's subscription health or stop that session.
                if (expected_session_id is not None
                        and (self._session_id != expected_session_id
                             or self._session_generation != expected_session_generation)):
                    return
                normalized_status = status if status in {
                    "authorization_revoked", "user_removed", "moderator_removed",
                    "version_removed", "beta_maintenance",
                } else "unknown"
                recovery_action = {
                    "authorization_revoked": "reauthorize_account",
                    "user_removed": "restore_subscription_access",
                    "moderator_removed": "restore_moderator_access",
                    "version_removed": "update_subscription_version",
                    "beta_maintenance": "automatic_retry",
                    "unknown": "manual_review",
                }[normalized_status]
                revocation_record = {
                    "type": revoked_type, "status": normalized_status, "family": family or "required",
                    "recovery_action": recovery_action,
                    "received_at": received_at,
                }
                if message_id is not None:
                    revocation_record["message_id"] = message_id
                self._subscription_revocations.append(revocation_record)
                self._subscription_revocations = self._subscription_revocations[-32:]
                if family is None:
                    self.required_subscription_status = {
                        "status": "unavailable", "reason": reason,
                    }
                    # Beta maintenance is temporary; permission/configuration
                    # revocations remain operator-driven to avoid retry storms.
                    if retry_deadline is not None:
                        self._required_chat_retry_state = {
                            "attempts": 0, "next_retry_at": retry_deadline,
                            "status": "scheduled",
                        }
                        self._optional_retry_wakeup.set()
                    else:
                        # A permission/removal revocation supersedes any
                        # previously scheduled maintenance retry. Do not let
                        # stale beta-maintenance work hammer the API.
                        previous_retry = self._required_chat_retry_state
                        attempts = self._safe_retry_attempts(previous_retry)
                        self._required_chat_retry_state = {
                            "attempts": attempts, "next_retry_at": 0.0,
                            "status": "blocked",
                        }
                else:
                    current_family = self.optional_subscription_status.get(family, {})
                    event_states = (
                        dict(current_family.get("events", {}))
                        if isinstance(current_family, dict) else {}
                    )
                    # Older callback-based family results expose only an
                    # aggregate status. When that aggregate was fully enabled,
                    # preserve the known-good sibling subscriptions rather
                    # than treating the revoked event as the entire family.
                    if (not event_states and isinstance(current_family, dict)
                            and current_family.get("status") == "enabled"):
                        event_states = {
                            event_type: {"status": "enabled"}
                            for event_type, event_family
                            in EVENTSUB_REVOCATION_FAMILY_BY_TYPE.items()
                            if event_family == family and event_type != revoked_type
                        }
                    event_states[revoked_type] = {
                        "status": "unavailable", "reason": reason,
                    }
                    family_states = [
                        item.get("status") for item in event_states.values()
                        if isinstance(item, dict)
                    ]
                    self.optional_subscription_status[family] = {
                        "status": "partial" if any(item == "enabled" for item in family_states)
                        else "unavailable",
                        "reason": reason,
                        "events": event_states,
                    }
                    # Only beta maintenance is expected to clear without an
                    # operator permission/configuration change. Other revocations
                    # remain manually retryable without hammering Helix.
                    retry_key = (family, revoked_type)
                    if retry_deadline is not None:
                        self._optional_retry_state[retry_key] = {
                            "attempts": 0, "next_retry_at": retry_deadline,
                            "status": "scheduled",
                        }
                        self._optional_retry_wakeup.set()
                    else:
                        # A new authorization/removal revocation invalidates
                        # any older scheduled retry for this exact contract.
                        previous_retry = self._optional_retry_state.get(retry_key, {})
                        self._optional_retry_state[retry_key] = {
                            "attempts": self._safe_retry_attempts(previous_retry),
                            "next_retry_at": 0.0,
                            "status": "blocked",
                        }
                if family in BROADCASTER_EVENTSUB_HEALTH_FAMILIES:
                    broadcaster_states = [
                        self.optional_subscription_status.get(name, {}).get("status")
                        for name in BROADCASTER_EVENTSUB_HEALTH_FAMILIES
                    ]
                    self.broadcaster_subscriptions_status = (
                        "enabled" if all(item == "enabled" for item in broadcaster_states)
                        else "partial" if any(item in {"enabled", "partial"} for item in broadcaster_states)
                        else "unavailable"
                    )
                    self.broadcaster_subscriptions_error = reason
            # Persist the audit snapshot only after releasing the lifecycle
            # lock. Storage I/O can block and must not stall keepalives,
            # session handoff, or shutdown.
            self._persist_connection_history()
            if status == "authorization_revoked":
                # Keep the generation check, authorization state publication
                # and global stop request atomic with session replacement.
                # Otherwise a new session could be installed after _set_state
                # succeeds but before _request_stop(), stopping the new worker.
                with self._status_lock:
                    changed = self._set_state(
                        "authorization_revoked", reason,
                        expected_session_id=expected_session_id,
                        expected_session_generation=expected_session_generation,
                    )
                    if changed:
                        self._request_stop()
            else:
                # A single contract being removed must not tear down unrelated
                # chat, lifecycle and redemption subscriptions on this socket.
                self._set_state(
                    "connected", reason,
                    expected_session_id=expected_session_id,
                    expected_session_generation=expected_session_generation,
                )
            return
        if kind == "session_reconnect":
            # Reconnect URLs are authoritative only when received from the
            # candidate socket being welcomed. A retiring socket is read on a
            # best-effort basis during handoff and must never redirect it.
            if expected_session_id is not None:
                return
            session = _object(_object(frame.get("payload"), "payload").get("session"), "session")
            reconnect_url = session.get("reconnect_url")
            self._validate_websocket_url(reconnect_url)
            raise _ReconnectRequested(reconnect_url)
        if kind not in {"session_welcome"}:
            raise TwitchEventSubError("Twitch sent an unsupported EventSub message.")

    def _subscribe_optional(self, name, callback, result, *, desired_specs=None,
                            reconciliation_client=None, expected_session_generation=None, **kwargs):
        """Attempt one optional family, isolating permanent failures per event type."""
        if desired_specs is not None:
            # Subscription contracts are security-sensitive inputs to provider
            # reconciliation. Reject custom containers before copying or reading
            # them so user-defined mapping hooks cannot run on this boundary.
            if type(desired_specs) is not list:
                raise TwitchEventSubError("Optional EventSub contracts must be a plain list.")
            for spec in desired_specs:
                if (type(spec) is not dict
                        or type(spec.get("type")) is not str
                        or type(spec.get("version")) is not str
                        or type(spec.get("condition")) is not dict
                        or type(spec.get("transport")) is not dict):
                    raise TwitchEventSubError("Optional EventSub contract is malformed.")
            # Own a stable copy: callers may rebuild their session contract
            # registry while this worker is between registration and requests.
            desired_specs = copy.deepcopy(desired_specs)
        expected_session_id = kwargs.get("session_id")

        def session_owned():
            with self._status_lock:
                return (
                    not self._stop.is_set()
                    and (expected_session_generation is None
                         or expected_session_generation == self._session_generation)
                    and (expected_session_id is None
                         or expected_session_id == self._session_id)
                )

        if not session_owned():
            return
        if desired_specs is not None and callable(
                getattr(reconciliation_client, "reconcile_subscriptions", None)):
            with self._status_lock:
                if (self._stop.is_set()
                        or (expected_session_generation is not None
                            and expected_session_generation != self._session_generation)
                        or (expected_session_id is not None
                            and expected_session_id != self._session_id)):
                    return
                # Recovery passes only currently due contracts. Merge those
                # replacements into the session's full family registry rather
                # than dropping healthy siblings from future retry scheduling.
                existing = self._optional_subscription_specs.get(name)
                if (existing is not None
                        and (type(existing) is not tuple or len(existing) != 2
                             or existing[0] is not reconciliation_client
                             or type(existing[1]) is not list)):
                    existing = None
                merged = {}
                if existing is not None and existing[0] is reconciliation_client:
                    merged.update({
                        spec.get("type"): copy.deepcopy(spec)
                        for spec in existing[1]
                        if type(spec) is dict and type(spec.get("type")) is str
                    })
                merged.update({
                    spec.get("type"): copy.deepcopy(spec)
                    for spec in desired_specs
                    if isinstance(spec, dict) and isinstance(spec.get("type"), str)
                })
                self._optional_subscription_specs[name] = (
                    reconciliation_client, list(merged.values())
                )
            value = {}
            reconcile = reconciliation_client.reconcile_subscriptions
            for index, desired in enumerate(desired_specs):
                event_type = desired["type"]
                with self._status_lock:
                    if (self._stop.is_set()
                            or (expected_session_generation is not None
                                and expected_session_generation != self._session_generation)
                            or (expected_session_id is not None
                                and expected_session_id != self._session_id)):
                        return
                if self._stop.is_set():
                    for pending in desired_specs[index:]:
                        value[pending["type"]] = {
                            "status": "unavailable", "reason": "ShutdownRequested",
                        }
                    break
                try:
                    # Reconcile one optional contract at a time: a permanent
                    # rejection must not roll back siblings already confirmed.
                    # If a provider adapter explicitly reports a still-missing
                    # outcome, retry only this contract once; successful
                    # outcomes are never submitted again.
                    state = None
                    for attempt in range(2):
                        if not session_owned():
                            return
                        if self._stop.is_set():
                            raise TwitchEventSubShutdownError(
                                "EventSub optional subscription setup stopped."
                            )
                        if isinstance(reconciliation_client, TwitchEventSubSubscriptionClient):
                            state = reconcile(
                                [desired], session_id=kwargs["session_id"],
                                should_stop=self._stop.is_set,
                            )
                        else:
                            state = reconcile([desired], session_id=kwargs["session_id"])
                        # Provider calls can outlive the socket that initiated
                        # them. Never validate/retry/publish their response after
                        # a reconnect has replaced that session.
                        if not session_owned():
                            return
                        if type(state) is not dict:
                            raise TwitchEventSubError(
                                "Optional EventSub reconciliation returned an invalid result."
                            )
                        outcomes = state.get("outcomes")
                        if type(outcomes) is not list:
                            raise TwitchEventSubError(
                                "Optional EventSub reconciliation outcomes are missing or malformed."
                            )
                        if outcomes is not None:
                            if any(type(item) is not dict for item in outcomes):
                                raise TwitchEventSubError(
                                    "Optional EventSub reconciliation outcome is malformed."
                                )
                            seen_signatures = set()
                            seen_subscription_ids = set()
                            for item in outcomes:
                                kind, version = item.get("type"), item.get("version")
                                condition, status = item.get("condition"), item.get("status")
                                if (type(kind) is not str or not kind
                                        or type(version) is not str or not version
                                        or type(condition) is not dict
                                        or type(status) is not str
                                        or status not in {"matched", "created", "matched_after_conflict", "missing"}):
                                    raise TwitchEventSubError(
                                        "Optional EventSub reconciliation outcome fields are malformed."
                                    )
                                signature = (kind, version, json.dumps(
                                    condition, sort_keys=True, separators=(",", ":")
                                ))
                                if signature in seen_signatures:
                                    raise TwitchEventSubError(
                                        "Optional EventSub reconciliation contains duplicate outcomes."
                                    )
                                seen_signatures.add(signature)
                                if status != "missing":
                                    subscription_id = item.get("subscription_id")
                                    if type(subscription_id) is not str or not subscription_id:
                                        raise TwitchEventSubError(
                                            "Optional EventSub outcome subscription identity is malformed."
                                        )
                                    if subscription_id in seen_subscription_ids:
                                        raise TwitchEventSubError(
                                            "Optional EventSub reconciliation reuses a subscription identity."
                                        )
                                    seen_subscription_ids.add(subscription_id)
                            matches = [
                                item for item in outcomes
                                if type(item.get("type")) is str
                                and type(item.get("version")) is str
                                and type(item.get("condition")) is dict
                                and item.get("type") == desired["type"]
                                and item.get("version") == desired["version"]
                                and item.get("condition") == desired["condition"]
                            ]
                            if len(matches) != 1:
                                raise TwitchEventSubError(
                                    "Optional EventSub outcome was not uniquely confirmed."
                                )
                            outcome_status = matches[0].get("status")
                            if type(outcome_status) is not str:
                                raise TwitchEventSubError(
                                    "Optional EventSub outcome status is malformed."
                                )
                            for key in ("matched", "created", "missing"):
                                if key in state and (
                                        type(state[key]) is not list
                                        or any(type(record) is not dict for record in state[key])):
                                    raise TwitchEventSubError(
                                        "Optional EventSub reconciliation records are malformed."
                                    )
                            if outcome_status in {
                                "matched", "created", "matched_after_conflict",
                            }:
                                matched_records = state.get("matched", [])
                                created_records = state.get("created", [])
                                missing_records = state.get("missing", [])
                                if (missing_records or len(matched_records) + len(created_records) != 1):
                                    raise TwitchEventSubError(
                                        "Optional EventSub subscription was not uniquely confirmed."
                                    )
                                subscription_id = matches[0].get("subscription_id")
                                if type(subscription_id) is not str or not subscription_id:
                                    raise TwitchEventSubError(
                                        "Optional EventSub subscription identity is malformed."
                                    )
                                if outcome_status in {"matched", "matched_after_conflict"}:
                                    if len(matched_records) != 1 or created_records:
                                        raise TwitchEventSubError(
                                            "Optional EventSub matched record is inconsistent."
                                        )
                                    record = matched_records[0]
                                    if type(record) is not dict:
                                        raise TwitchEventSubError(
                                            "Optional EventSub matched record is malformed."
                                        )
                                    record_desired = record.get("desired")
                                    if (type(record_desired) is not dict
                                            or record_desired.get("type") != desired["type"]
                                            or record_desired.get("version") != desired["version"]
                                            or type(record_desired.get("condition")) is not dict
                                            or record_desired.get("condition") != desired["condition"]
                                            or record.get("subscription_id") != subscription_id
                                            or record.get("status") != "enabled"):
                                        raise TwitchEventSubError(
                                            "Optional EventSub matched record does not match the requested subscription."
                                        )
                                else:
                                    if len(created_records) != 1 or matched_records:
                                        raise TwitchEventSubError(
                                            "Optional EventSub created record is inconsistent."
                                        )
                                    record = created_records[0]
                                    if (type(record) is not dict
                                            or record.get("subscription_id") != subscription_id):
                                        raise TwitchEventSubError(
                                            "Optional EventSub created record does not match the confirmed outcome."
                                        )
                                value[event_type] = {"status": "enabled"}
                                break
                            if outcome_status == "missing" and attempt == 0:
                                continue
                            raise TwitchEventSubError(
                                "Optional EventSub subscription remains missing."
                            )
                        raise TwitchEventSubError(
                            "Optional EventSub reconciliation did not provide an explicit outcome."
                        )
                except (TwitchEventSubAuthenticationError, TwitchEventSubTransientError,
                        TwitchEventSubShutdownError):
                    raise
                except Exception as exc:
                    diagnostic = getattr(exc, "safe_diagnostic", "")
                    if (not isinstance(diagnostic, str)
                            or len(diagnostic) > 32
                            or not diagnostic.replace("_", "").isalnum()):
                        diagnostic = ""
                    value[event_type] = {
                        "status": "unavailable",
                        "reason": diagnostic or type(exc).__name__,
                    }
            if not session_owned():
                return
            result[name] = value
        else:
            if not callable(callback):
                return
            try:
                value = callback(**kwargs)
                if not session_owned():
                    return
                result[name] = value
            except (TwitchEventSubAuthenticationError, TwitchEventSubTransientError):
                raise
            except Exception as exc:
                diagnostic = getattr(exc, "safe_diagnostic", "")
                if (not isinstance(diagnostic, str)
                        or len(diagnostic) > 32
                        or not diagnostic.replace("_", "").isalnum()):
                    diagnostic = ""
                reason = diagnostic or type(exc).__name__
                result[name] = {"status": "unavailable", "reason": reason}
                with self._status_lock:
                    if (not self._stop.is_set()
                            and (expected_session_generation is None
                                 or expected_session_generation == self._session_generation)):
                        self.optional_subscription_status[name] = {
                            "status": "unavailable", "reason": reason,
                        }
                return

        # Clock and wall-time providers are injectable host code. Sample
        # them before taking the lifecycle lock so failures/re-entrancy cannot
        # strand session state or suppress a valid reconciliation result.
        retry_now = None
        try:
            candidate_now = self._clock()
            if (not isinstance(candidate_now, bool)
                    and isinstance(candidate_now, (int, float))
                    and math.isfinite(candidate_now)):
                retry_now = float(candidate_now)
        except Exception:
            pass
        try:
            resolved_at = round(time.time(), 3)
        except Exception:
            resolved_at = None
        persist_history = False
        with self._status_lock:
            if (self._stop.is_set()
                    or (expected_session_generation is not None
                        and expected_session_generation != self._session_generation)
                    or (expected_session_id is not None
                        and expected_session_id != self._session_id)):
                return
            if (type(value) is dict and value
                    and all(type(item) is dict
                            and type(item.get("status")) is str
                            and item.get("status") in {"enabled", "unavailable"}
                            for item in value.values())):
                states = [item["status"] for item in value.values()]
                family_status = (
                    "enabled" if all(state == "enabled" for state in states)
                    else "partial" if any(state in {"enabled", "partial"} for state in states)
                    else "unavailable"
                )
                reasons = [item.get("reason", "") for item in value.values()
                           if item.get("status") != "enabled" and item.get("reason")]
                self.optional_subscription_status[name] = {
                    "status": family_status, "reason": reasons[0] if reasons else "",
                    "events": dict(value),
                }
                for event_type, event_state in value.items():
                    key = (name, event_type)
                    if event_state.get("status") == "enabled":
                        # A fresh session can restore a revoked contract without
                        # passing through the in-session retry scheduler. Keep
                        # the revocation for audit, but clear its active warning.
                        for revocation in self._subscription_revocations:
                            if (type(revocation) is dict
                                    and revocation.get("family") == name
                                    and revocation.get("type") == event_type
                                    and not revocation.get("resolved")):
                                revocation["resolved"] = True
                                revocation["resolved_at"] = resolved_at
                                persist_history = True
                        existing_retry = self._optional_retry_state.get(key, {})
                        # The retry scheduler owns running claims until it has
                        # published the matching attempt's recovery record.
                        if not (type(existing_retry) is dict
                                and existing_retry.get("_claim_token") is not None):
                            self._optional_retry_state.pop(key, None)
                    elif event_state.get("status") == "unavailable" and retry_now is not None:
                        self._optional_retry_state.setdefault(key, {
                            "attempts": 0, "next_retry_at": retry_now + 30.0,
                            "status": "scheduled",
                        })
            else:
                self.optional_subscription_status[name] = {
                    "status": "unavailable", "reason": "invalid_reconciliation_result",
                }
        if persist_history:
            self._persist_connection_history()

    def _session_is_ready(self, session_id, expected_generation=None):
        """Confirm this exact session generation owns a reconciled runtime."""
        with self._status_lock:
            return (
                session_id == self._session_id
                and (expected_generation is None
                     or expected_generation == self._session_generation)
                and self._session_ready
                and not self._stop.is_set()
            )

    def _session_matches(self, session_id, session_generation):
        """Check session ownership and shutdown state under the status lock."""
        with self._status_lock:
            return (
                session_id == self._session_id
                and session_generation == self._session_generation
                and not self._stop.is_set()
            )

    def _adopt_reconnected_session(self, session_id):
        """Adopt Twitch's transferred subscriptions without creating them again."""
        if not _safe_eventsub_text(session_id, maximum=256):
            raise TwitchEventSubError("Reconnected EventSub session identity is invalid.")
        # Twitch's reconnect_url transfers the existing subscription set.
        # Preserve its verified health/retry state and only rebind session IDs
        # in the retained desired specs for any later, genuinely missing repair.
        with self._notification_lock, self._status_lock:
            if self._stop.is_set():
                return None
            if not self._session_id or not self._session_ready:
                raise TwitchEventSubTransientError(
                    "Cannot adopt a reconnect target before the prior session is ready."
                )
            self._session_generation += 1
            generation = self._session_generation
            self._session_id = session_id
            if type(self._required_chat_spec) is dict:
                self._required_chat_spec = copy.deepcopy(self._required_chat_spec)
                transport = self._required_chat_spec.get("transport")
                if type(transport) is dict:
                    transport["session_id"] = session_id
            rebound = {}
            for family, entry in self._optional_subscription_specs.items():
                if type(entry) is not tuple or len(entry) != 2 or type(entry[1]) is not list:
                    continue
                client, specs = entry
                updated_specs = copy.deepcopy(specs)
                for spec in updated_specs:
                    if type(spec) is not dict:
                        continue
                    transport = spec.get("transport")
                    if type(transport) is dict and transport.get("method") == "websocket":
                        transport["session_id"] = session_id
                rebound[family] = (client, updated_specs)
            self._optional_subscription_specs = rebound
            # _session_ready and the verified subscription status maps remain
            # valid because Twitch transferred these subscriptions atomically.
            return generation

    def _subscribe(self, session_id):
        # Publish the new generation and reset all session-scoped observations
        # as one transaction. Retry APIs and diagnostics use this same lock,
        # so they cannot observe a new generation paired with stale session data.
        with self._notification_lock, self._status_lock:
            self._session_generation += 1
            session_generation = self._session_generation
            self._session_id = session_id
            self._session_ready = False
            # Invalidate the previous session before attempting any work. Even
            # required-chat failure must not leave stale capabilities advertised.
            self.optional_subscription_status = {}
            self._optional_retry_state = {}
            self._optional_retry_family_cursor = ""
            # A manual wakeup belongs to the retired session's retry registry.
            # Clear it under the same lock used by the serve loop when consuming
            # wakeups so it cannot leak into the replacement session.
            self._optional_retry_wakeup.clear()
            # Registrations belong to one EventSub session only. Retaining
            # an old registry can make the new scheduler retry contracts that
            # are no longer configured (or whose client belongs to the old session).
            self._optional_subscription_specs = {}
            self.required_subscription_status = {"status": "enabled", "reason": ""}
            self._required_chat_spec = None
            self._required_chat_retry_state = {"attempts": 0, "next_retry_at": 0.0, "status": "idle"}
            # Revocations are durable audit history, not session-scoped state.
            # Keep them across reconnects and resolve only contracts positively
            # confirmed by this session's reconciliation.
            self._optional_recovery_history = []
            self._required_chat_recovery_history = []
            self.broadcaster_subscriptions_status = (
                "not_configured" if self.broadcaster_subscription_client is None else "unavailable"
            )
            self.broadcaster_subscriptions_error = ""
        if not self.broadcaster_only:
            # Chat is the required transport subscription. Optional event families
            # are isolated so one missing scope/unsupported type cannot prevent
            # unrelated subscriptions from being attempted on this session.
            self._set_state(
                "subscribing",
                "Confirming the required Twitch channel.chat.message subscription.",
                expected_session_id=session_id,
                expected_session_generation=session_generation,
                allow_unready_session=True,
            )
            reconcile = getattr(self.subscription_client, "reconcile_subscriptions", None)
            if callable(reconcile):
                desired_chat = build_chat_message_subscription(
                    broadcaster_user_id=self.broadcaster_user_id,
                    bot_user_id=self.bot_user_id, session_id=session_id,
                )
                with self._status_lock:
                    if (self._session_id != session_id
                            or self._session_generation != session_generation
                            or self._stop.is_set()):
                        return {}
                    self._required_chat_spec = copy.deepcopy(desired_chat)
                if isinstance(self.subscription_client, TwitchEventSubSubscriptionClient):
                    reconciliation = reconcile(
                        [desired_chat], session_id=session_id, should_stop=self._stop.is_set,
                    )
                else:
                    reconciliation = reconcile([desired_chat], session_id=session_id)
                if not self._session_matches(session_id, session_generation):
                    return {}
                if reconciliation.get("missing"):
                    raise TwitchEventSubError(
                        "The required Twitch chat subscription remains missing after reconciliation."
                    )
                confirmed = reconciliation.get("matched") or reconciliation.get("created")
                if not isinstance(confirmed, list) or len(confirmed) != 1:
                    raise TwitchEventSubError(
                        "The required Twitch chat subscription was not confirmed."
                    )
                result = {
                    "subscription_id": confirmed[0]["subscription_id"],
                    "status": "enabled", "session_id": session_id,
                    "type": CHAT_MESSAGE_TYPE,
                }
            else:
                # Keep protocol test doubles and older injected adapters compatible;
                # the production subscription client always uses reconciliation.
                result = self.subscription_client.subscribe_chat_messages(
                    broadcaster_user_id=self.broadcaster_user_id,
                    bot_user_id=self.bot_user_id, session_id=session_id,
                )
            if not self._session_matches(session_id, session_generation):
                return result
        else:
            result = {"status": "enabled", "session_id": session_id,
                      "transport": "broadcaster_only"}
        resolved_at = round(time.time(), 3)
        required_revocation_resolved = False
        with self._status_lock:
            if (session_id == self._session_id
                    and session_generation == self._session_generation
                    and not self._stop.is_set()):
                for revocation in self._subscription_revocations:
                    if (type(revocation) is dict
                            and revocation.get("family") == "required"
                            and revocation.get("type") == CHAT_MESSAGE_TYPE
                            and not revocation.get("resolved")):
                        revocation["resolved"] = True
                        revocation["resolved_at"] = resolved_at
                        required_revocation_resolved = True
        if required_revocation_resolved:
            # Required-chat restoration is a lifecycle transition; persist its
            # audit resolution after releasing _status_lock so slow storage
            # cannot block session publication or EventSub diagnostics.
            self._persist_connection_history()
        self._set_state(
            "subscribing",
            ("Reconciling broadcaster EventSub subscriptions."
             if self.broadcaster_only else
             "Required Twitch chat subscription confirmed; reconciling optional event subscriptions."),
            expected_session_id=session_id,
            expected_session_generation=session_generation,
            allow_unready_session=True,
        )
        common = {"broadcaster_user_id": self.broadcaster_user_id, "session_id": session_id}
        if not self.broadcaster_only:
            self._subscribe_optional(
                "chat_notifications", None, result,
                reconciliation_client=self.subscription_client,
                desired_specs=[build_chat_notification_subscription(
                    broadcaster_user_id=self.broadcaster_user_id, bot_user_id=self.bot_user_id, session_id=session_id,
                )], broadcaster_user_id=self.broadcaster_user_id, bot_user_id=self.bot_user_id,
                session_id=session_id, expected_session_generation=session_generation,
            )
            if not self._session_matches(session_id, session_generation):
                return result
            self._subscribe_optional(
                "stream_lifecycle",
                getattr(self.subscription_client, "subscribe_stream_lifecycle", None),
                result, reconciliation_client=self.subscription_client,
                desired_specs=[
                    build_stream_lifecycle_subscription(
                        event_type=event_type, broadcaster_user_id=self.broadcaster_user_id,
                        session_id=session_id,
                    )
                    for event_type in (STREAM_ONLINE_TYPE, STREAM_OFFLINE_TYPE)
                ], expected_session_generation=session_generation, **common,
            )
            if not self._session_matches(session_id, session_generation):
                return result
        if not self.defer_broadcaster_optional:
            # EventSub v2 requires moderator_user_id to match the user access
            # token that authorizes the subscription. Prefer the already-verified
            # broadcaster grant (the broadcaster is a moderator of their own
            # channel); use the bot token only when no broadcaster subscription
            # client is available and the bot itself has moderator authorization.
            broadcaster_follow_client = self.broadcaster_subscription_client
            if (broadcaster_follow_client is not None
                    and callable(getattr(broadcaster_follow_client, "subscribe_follows", None))):
                follow_client = broadcaster_follow_client
                follow_moderator_user_id = self.broadcaster_user_id
            else:
                follow_client = self.subscription_client
                follow_moderator_user_id = self.bot_user_id
            self._subscribe_optional(
                "follows", getattr(follow_client, "subscribe_follows", None),
                result, reconciliation_client=follow_client,
                desired_specs=[build_follow_subscription(
                    broadcaster_user_id=self.broadcaster_user_id,
                    moderator_user_id=follow_moderator_user_id,
                    session_id=session_id,
                )], moderator_user_id=follow_moderator_user_id,
                expected_session_generation=session_generation, **common,
            )
            if not self._session_matches(session_id, session_generation):
                return result
            self._subscribe_optional(
                "raids", getattr(self.subscription_client, "subscribe_raids", None),
                result, reconciliation_client=self.subscription_client,
                desired_specs=[build_raid_subscription(
                    broadcaster_user_id=self.broadcaster_user_id, session_id=session_id,
                )], expected_session_generation=session_generation, **common,
            )
            if not self._session_matches(session_id, session_generation):
                return result
        if not self.broadcaster_only:
            # Chat-scoped subscriptions identify the reading user in their condition.
            # They must be created with that same user's token (the bot grant), not
            # the broadcaster token used for broadcaster-owned event families.
            self._subscribe_optional(
                "chat_message_delete", getattr(self.subscription_client, "subscribe_chat_message_delete", None),
                result, reconciliation_client=self.subscription_client,
                desired_specs=[{"type": CHAT_MESSAGE_DELETE_TYPE, "version": CHAT_MESSAGE_DELETE_VERSION,
                    "condition": {"broadcaster_user_id": self.broadcaster_user_id, "user_id": self.bot_user_id},
                    "transport": {"method": "websocket", "session_id": session_id}}],
                expected_session_generation=session_generation, user_id=self.bot_user_id, **common,
            )
            self._subscribe_optional(
                "chat_message_moderation", getattr(self.subscription_client, "subscribe_chat_message_moderation", None),
                result, reconciliation_client=self.subscription_client,
                desired_specs=[build_chat_message_moderation_subscription(event_type=kind,
                    broadcaster_user_id=self.broadcaster_user_id, user_id=self.bot_user_id, session_id=session_id)
                    for kind in sorted(CHAT_MESSAGE_MODERATION_EVENT_TYPES)],
                expected_session_generation=session_generation, user_id=self.bot_user_id, **common,
            )
            self._subscribe_optional(
                "chat_clears", getattr(self.subscription_client, "subscribe_chat_clear", None),
                result, reconciliation_client=self.subscription_client,
                desired_specs=[{"type": kind, "version": CHAT_CLEAR_EVENT_VERSION,
                    "condition": {"broadcaster_user_id": self.broadcaster_user_id, "user_id": self.bot_user_id},
                    "transport": {"method": "websocket", "session_id": session_id}}
                    for kind in sorted(CHAT_CLEAR_EVENT_TYPES)],
                expected_session_generation=session_generation, user_id=self.bot_user_id, **common,
            )
            self._subscribe_optional(
                "chat_settings", getattr(self.subscription_client, "subscribe_chat_settings_update", None),
                result, reconciliation_client=self.subscription_client,
                desired_specs=[{"type": CHAT_SETTINGS_UPDATE_TYPE, "version": CHAT_SETTINGS_UPDATE_VERSION,
                    "condition": {"broadcaster_user_id": self.broadcaster_user_id, "user_id": self.bot_user_id},
                    "transport": {"method": "websocket", "session_id": session_id}}],
                expected_session_generation=session_generation, user_id=self.bot_user_id, **common,
            )
        def subscription_client_for_scope(required_scopes):
            # Twitch requires the user token's identity to match moderator_user_id.
            # A scope match on a different moderator account is not sufficient.
            # Shoutout subscriptions accept either read or manage permission.
            accepted_scopes = (frozenset({required_scopes}) if isinstance(required_scopes, str)
                              else frozenset(required_scopes))
            for candidate in (
                    self.moderator_subscription_client,
                    self.broadcaster_subscription_client):
                if candidate is None:
                    continue
                try:
                    token_provider = getattr(candidate, "token_provider", None)
                    store = getattr(token_provider, "store", None)
                    status_method = getattr(store, "status", None)
                    status = status_method() if callable(status_method) else {}
                    if (type(status) is dict
                            and status.get("user_id") == self.broadcaster_user_id
                            and type(status.get("scopes")) is list
                            and accepted_scopes.intersection(status["scopes"])):
                        return candidate
                except Exception:
                    # An unreadable/expired token store is not authorization.
                    continue
            # Do not silently fall back to a token with unknown identity or
            # insufficient permissions. _subscribe_optional records this family
            # as unavailable and its health remains truthful.
            return None
        if self.broadcaster_subscription_client is not None:
            reward_spec = {
                "type": REWARD_REDEMPTION_TYPE, "version": "1",
                "condition": {"broadcaster_user_id": self.broadcaster_user_id},
                "transport": {"method": "websocket", "session_id": session_id},
            }
            reward_update_spec = {
                "type": REWARD_REDEMPTION_UPDATE_TYPE, "version": "1",
                "condition": {"broadcaster_user_id": self.broadcaster_user_id},
                "transport": {"method": "websocket", "session_id": session_id},
            }
            subscription_specs = [
                {
                    "type": event_type, "version": "1",
                    "condition": {"broadcaster_user_id": self.broadcaster_user_id},
                    "transport": {"method": "websocket", "session_id": session_id},
                }
                for event_type in sorted(SUBSCRIPTION_EVENT_TYPES)
            ]
            moderation_specs = [build_ban_subscription(
                event_type=event_type, broadcaster_user_id=self.broadcaster_user_id,
                session_id=session_id,
            ) for event_type in sorted(BAN_EVENT_TYPES)]
            self._subscribe_optional(
                "reward_redemptions",
                self.broadcaster_subscription_client.subscribe_reward_redemptions,
                result, reconciliation_client=self.broadcaster_subscription_client,
                desired_specs=[reward_spec, reward_update_spec],
                expected_session_generation=session_generation, **common,
            )
            if not self._session_matches(session_id, session_generation):
                return result
            self._subscribe_optional(
                "channel_subscriptions",
                self.broadcaster_subscription_client.subscribe_channel_subscriptions,
                result, reconciliation_client=self.broadcaster_subscription_client,
                desired_specs=subscription_specs,
                expected_session_generation=session_generation, **common,
            )
            self._subscribe_optional(
                "moderation", getattr(self.broadcaster_subscription_client, "subscribe_moderation", None),
                result, reconciliation_client=self.broadcaster_subscription_client,
                desired_specs=moderation_specs,
                expected_session_generation=session_generation, **common,
            )
            if not self._session_matches(session_id, session_generation):
                return result
            self._subscribe_optional(
                "cheers", getattr(self.broadcaster_subscription_client, "subscribe_cheers", None),
                result, reconciliation_client=self.broadcaster_subscription_client,
                desired_specs=[{"type": CHEER_EVENT_TYPE, "version": CHEER_EVENT_VERSION,
                    "condition": {"broadcaster_user_id": self.broadcaster_user_id},
                    "transport": {"method": "websocket", "session_id": session_id}}],
                expected_session_generation=session_generation, **common,
            )
            if not self._session_matches(session_id, session_generation):
                return result
            self._subscribe_optional(
                "hype_train", getattr(self.broadcaster_subscription_client, "subscribe_hype_train", None),
                result, reconciliation_client=self.broadcaster_subscription_client,
                desired_specs=[{"type": kind, "version": HYPE_TRAIN_EVENT_VERSION, "condition": {"broadcaster_user_id": self.broadcaster_user_id}, "transport": {"method": "websocket", "session_id": session_id}} for kind in sorted(HYPE_TRAIN_EVENT_TYPES)],
                expected_session_generation=session_generation, **common,
            )
            if not self._session_matches(session_id, session_generation):
                return result
            self._subscribe_optional(
                "polls", getattr(self.broadcaster_subscription_client, "subscribe_polls", None),
                result, reconciliation_client=self.broadcaster_subscription_client,
                desired_specs=[{"type": kind, "version": POLL_EVENT_VERSION, "condition": {"broadcaster_user_id": self.broadcaster_user_id}, "transport": {"method": "websocket", "session_id": session_id}} for kind in sorted(POLL_EVENT_TYPES)],
                expected_session_generation=session_generation, **common,
            )
            if not self._session_matches(session_id, session_generation):
                return result
            self._subscribe_optional(
                "predictions", getattr(self.broadcaster_subscription_client, "subscribe_predictions", None),
                result, reconciliation_client=self.broadcaster_subscription_client,
                desired_specs=[{"type": kind, "version": PREDICTION_EVENT_VERSION, "condition": {"broadcaster_user_id": self.broadcaster_user_id}, "transport": {"method": "websocket", "session_id": session_id}} for kind in sorted(PREDICTION_EVENT_TYPES)],
                expected_session_generation=session_generation, **common,
            )
            if not self._session_matches(session_id, session_generation):
                return result
            self._subscribe_optional(
                "goals", getattr(self.broadcaster_subscription_client, "subscribe_goals", None),
                result, reconciliation_client=self.broadcaster_subscription_client,
                desired_specs=[{"type": kind, "version": GOAL_EVENT_VERSION, "condition": {"broadcaster_user_id": self.broadcaster_user_id}, "transport": {"method": "websocket", "session_id": session_id}} for kind in sorted(GOAL_EVENT_TYPES)],
                expected_session_generation=session_generation, **common,
            )
            if not self._session_matches(session_id, session_generation):
                return result
            self._subscribe_optional(
                "charity", getattr(self.broadcaster_subscription_client, "subscribe_charity", None),
                result, reconciliation_client=self.broadcaster_subscription_client,
                desired_specs=[{"type": kind, "version": CHARITY_EVENT_VERSION, "condition": {"broadcaster_user_id": self.broadcaster_user_id}, "transport": {"method": "websocket", "session_id": session_id}} for kind in sorted(CHARITY_EVENT_TYPES)],
                expected_session_generation=session_generation, **common,
            )
            if not self._session_matches(session_id, session_generation):
                return result
            self._subscribe_optional(
                "channel_updates", getattr(self.broadcaster_subscription_client, "subscribe_channel_update", None),
                result, reconciliation_client=self.broadcaster_subscription_client,
                desired_specs=[{"type": CHANNEL_UPDATE_TYPE, "version": CHANNEL_UPDATE_VERSION,
                    "condition": {"broadcaster_user_id": self.broadcaster_user_id},
                    "transport": {"method": "websocket", "session_id": session_id}}],
                expected_session_generation=session_generation, **common,
            )
            if not self._session_matches(session_id, session_generation):
                return result
            self._subscribe_optional(
                "vips", getattr(self.broadcaster_subscription_client, "subscribe_vips", None),
                result, reconciliation_client=self.broadcaster_subscription_client,
                desired_specs=[{"type": kind, "version": VIP_EVENT_VERSION,
                    "condition": {"broadcaster_user_id": self.broadcaster_user_id},
                    "transport": {"method": "websocket", "session_id": session_id}}
                    for kind in sorted(VIP_EVENT_TYPES)],
                expected_session_generation=session_generation, **common,
            )
            if not self._session_matches(session_id, session_generation):
                return result
            self._subscribe_optional(
                "shield_mode", getattr(subscription_client_for_scope({"moderator:read:shield_mode", "moderator:manage:shield_mode"}), "subscribe_shield_mode", None),
                result, reconciliation_client=subscription_client_for_scope({"moderator:read:shield_mode", "moderator:manage:shield_mode"}),
                desired_specs=[{"type": kind, "version": SHIELD_MODE_EVENT_VERSION,
                    "condition": {"broadcaster_user_id": self.broadcaster_user_id,
                                  "moderator_user_id": self.broadcaster_user_id},
                    "transport": {"method": "websocket", "session_id": session_id}}
                    for kind in sorted(SHIELD_MODE_EVENT_TYPES)],
                expected_session_generation=session_generation, moderator_user_id=self.broadcaster_user_id, **common,
            )
            if not self._session_matches(session_id, session_generation):
                return result
            if not self._session_matches(session_id, session_generation):
                return result
            if not self._session_matches(session_id, session_generation):
                return result
            if not self._session_matches(session_id, session_generation):
                return result
            self._subscribe_optional(
                "automod_messages", getattr(subscription_client_for_scope("moderator:manage:automod"), "subscribe_automod_messages", None),
                result, reconciliation_client=subscription_client_for_scope("moderator:manage:automod"),
                desired_specs=[build_automod_message_subscription(
                    event_type=kind, broadcaster_user_id=self.broadcaster_user_id,
                    moderator_user_id=self.broadcaster_user_id, session_id=session_id,
                ) for kind in sorted(AUTOMOD_MESSAGE_EVENT_TYPES)],
                expected_session_generation=session_generation,
                moderator_user_id=self.broadcaster_user_id, **common,
            )
            if not self._session_matches(session_id, session_generation):
                return result
            self._subscribe_optional(
                "warnings", getattr(subscription_client_for_scope({"moderator:read:warnings", "moderator:manage:warnings"}), "subscribe_warnings", None),
                result, reconciliation_client=subscription_client_for_scope({"moderator:read:warnings", "moderator:manage:warnings"}),
                desired_specs=[{"type": kind, "version": WARNING_EVENT_VERSION,
                    "condition": {"broadcaster_user_id": self.broadcaster_user_id, "moderator_user_id": self.broadcaster_user_id},
                    "transport": {"method": "websocket", "session_id": session_id}} for kind in sorted(WARNING_EVENT_TYPES)],
                expected_session_generation=session_generation, moderator_user_id=self.broadcaster_user_id, **common,
            )
            if not self._session_matches(session_id, session_generation):
                return result
            self._subscribe_optional(
                "unban_requests", getattr(subscription_client_for_scope({"moderator:read:unban_requests", "moderator:manage:unban_requests"}), "subscribe_unban_requests", None),
                result, reconciliation_client=subscription_client_for_scope({"moderator:read:unban_requests", "moderator:manage:unban_requests"}),
                desired_specs=[{"type": kind, "version": UNBAN_REQUEST_EVENT_VERSION,
                    "condition": {"broadcaster_user_id": self.broadcaster_user_id, "moderator_user_id": self.broadcaster_user_id},
                    "transport": {"method": "websocket", "session_id": session_id}}
                    for kind in sorted(UNBAN_REQUEST_EVENT_TYPES)],
                expected_session_generation=session_generation, moderator_user_id=self.broadcaster_user_id, **common,
            )
            if not self._session_matches(session_id, session_generation):
                return result
            self._subscribe_optional(
                "suspicious_users", getattr(subscription_client_for_scope({"moderator:read:suspicious_users", "moderator:manage:suspicious_users"}), "subscribe_suspicious_users", None),
                result, reconciliation_client=subscription_client_for_scope({"moderator:read:suspicious_users", "moderator:manage:suspicious_users"}),
                desired_specs=[{"type": kind, "version": SUSPICIOUS_USER_EVENT_VERSION,
                    "condition": {"broadcaster_user_id": self.broadcaster_user_id, "moderator_user_id": self.broadcaster_user_id},
                    "transport": {"method": "websocket", "session_id": session_id}}
                    for kind in sorted(SUSPICIOUS_USER_EVENT_TYPES)],
                expected_session_generation=session_generation, moderator_user_id=self.broadcaster_user_id, **common,
            )
            if not self._session_matches(session_id, session_generation):
                return result
            self._subscribe_optional(
                "moderator_roles", getattr(subscription_client_for_scope("moderation:read"), "subscribe_moderator_roles", None),
                result, reconciliation_client=subscription_client_for_scope("moderation:read"),
                desired_specs=[{"type": kind, "version": MODERATOR_ROLE_EVENT_VERSION,
                    "condition": {"broadcaster_user_id": self.broadcaster_user_id},
                    "transport": {"method": "websocket", "session_id": session_id}}
                    for kind in sorted(MODERATOR_ROLE_EVENT_TYPES)],
                expected_session_generation=session_generation, **common,
            )
            if not self._session_matches(session_id, session_generation):
                return result
            if not self._session_matches(session_id, session_generation):
                return result
            self._subscribe_optional(
                "shared_chat", getattr(self.broadcaster_subscription_client, "subscribe_shared_chat", None),
                result, reconciliation_client=self.broadcaster_subscription_client,
                desired_specs=[{"type": kind, "version": SHARED_CHAT_EVENT_VERSION,
                    "condition": {"broadcaster_user_id": self.broadcaster_user_id},
                    "transport": {"method": "websocket", "session_id": session_id}}
                    for kind in sorted(SHARED_CHAT_EVENT_TYPES)],
                expected_session_generation=session_generation, **common,
            )
            if not self._session_matches(session_id, session_generation):
                return result
            self._subscribe_optional(
                "shoutouts", getattr(subscription_client_for_scope({"moderator:read:shoutouts", "moderator:manage:shoutouts"}), "subscribe_shoutouts", None),
                result, reconciliation_client=subscription_client_for_scope({"moderator:read:shoutouts", "moderator:manage:shoutouts"}),
                desired_specs=[{"type": kind, "version": SHOUTOUT_EVENT_VERSION,
                    "condition": {"broadcaster_user_id": self.broadcaster_user_id,
                                  "moderator_user_id": self.broadcaster_user_id},
                    "transport": {"method": "websocket", "session_id": session_id}}
                    for kind in sorted(SHOUTOUT_EVENT_TYPES)],
                expected_session_generation=session_generation,
                moderator_user_id=self.broadcaster_user_id, **common,
            )
            if not self._session_matches(session_id, session_generation):
                return result
            self._subscribe_optional(
                "guest_star", getattr(self.broadcaster_subscription_client, "subscribe_guest_star", None),
                result, reconciliation_client=self.broadcaster_subscription_client,
                desired_specs=[{"type": kind, "version": GUEST_STAR_EVENT_VERSION,
                    "condition": {"broadcaster_user_id": self.broadcaster_user_id,
                                  "moderator_user_id": self.broadcaster_user_id},
                    "transport": {"method": "websocket", "session_id": session_id}}
                    for kind in sorted(GUEST_STAR_EVENT_TYPES)],
                expected_session_generation=session_generation,
                moderator_user_id=self.broadcaster_user_id, **common,
            )
            if not self._session_matches(session_id, session_generation):
                return result
            self._subscribe_optional(
                "ad_breaks",
                getattr(self.broadcaster_subscription_client, "subscribe_ad_break_begin", None),
                result, reconciliation_client=self.broadcaster_subscription_client,
                desired_specs=[{
                    "type": AD_BREAK_BEGIN_TYPE, "version": AD_BREAK_BEGIN_VERSION,
                    "condition": {"broadcaster_user_id": self.broadcaster_user_id},
                    "transport": {"method": "websocket", "session_id": session_id},
                }], expected_session_generation=session_generation, **common,
            )
            if not self._session_matches(session_id, session_generation):
                return result
            aggregate = self._publish_broadcaster_subscription_health(
                session_id, session_generation,
            )
            if aggregate is None:
                return result
            if aggregate["status"] != "enabled":
                result["broadcaster_subscriptions"] = aggregate
        with self._status_lock:
            if (self._session_id == session_id
                    and self._session_generation == session_generation
                    and not self._stop.is_set()):
                self._session_ready = True
        return result

    def _publish_broadcaster_subscription_health(self, session_id, session_generation):
        """Publish aggregate health only while the originating session owns it."""
        bot_owned_families = {
            "chat_notifications", "stream_lifecycle", "chat_clears",
            "chat_message_delete", "chat_message_moderation", "chat_settings",
        }
        families = tuple(
            family for family in BROADCASTER_EVENTSUB_HEALTH_FAMILIES
            if not self.broadcaster_only or family not in bot_owned_families
        )
        with self._status_lock:
            if (session_id != self._session_id
                    or session_generation != self._session_generation
                    or self._stop.is_set()):
                return None
            states = [
                self.optional_subscription_status.get(name, {}).get("status")
                for name in families
            ]
            if states and all(state == "enabled" for state in states):
                self.broadcaster_subscriptions_status = "enabled"
                self.broadcaster_subscriptions_error = ""
                return {"status": "enabled", "reason": ""}
            status = (
                "partial" if any(state in {"enabled", "partial"} for state in states)
                else "unavailable"
            )
            failures = [
                self.optional_subscription_status.get(name, {}).get("reason", "")
                for name in families
                if self.optional_subscription_status.get(name, {}).get("status") != "enabled"
            ]
            reason = next((item for item in failures if item), "Unavailable")
            self.broadcaster_subscriptions_status = status
            self.broadcaster_subscriptions_error = reason
            return {"status": status, "reason": reason}

    def _retry_required_chat_subscription(
            self, *, expected_session_id=None, expected_session_generation=None):
        """Repair required chat only for the socket generation that requested it."""
        with self._status_lock:
            session_id = self._session_id
            session_generation = self._session_generation
            if (expected_session_id is not None
                    and (session_id != expected_session_id
                         or session_generation != expected_session_generation)):
                return
            if (not session_id or self._stop.is_set()
                    or not isinstance(self._required_chat_spec, dict)):
                return
            retry_record = self._required_chat_retry_state
            if type(retry_record) is not dict:
                return
            retry = dict(retry_record)
            spec_record = self._required_chat_spec
            if type(spec_record) is not dict:
                return
            if (type(spec_record.get("type")) is not str
                    or type(spec_record.get("version")) is not str
                    or type(spec_record.get("condition")) is not dict
                    or type(spec_record.get("transport")) is not dict):
                return
            required_chat_spec = copy.deepcopy(spec_record)
            if retry.get("status") not in {"manual_pending", "scheduled"}:
                return
        # The injected clock is host code. Sample it without the status lock,
        # then fence the snapshot before claiming the recovery slot.
        try:
            now = self._clock()
            if (isinstance(now, bool) or not isinstance(now, (int, float))
                    or not math.isfinite(now)):
                return
        except Exception:
            return
        with self._status_lock:
            if (self._stop.is_set() or session_id != self._session_id
                    or session_generation != self._session_generation
                    or self._required_chat_retry_state is not retry_record
                    or self._required_chat_spec is not spec_record):
                return
            if not self._retry_deadline_reached(now, retry, 0.0):
                return
            # Claim the single recovery slot before releasing the lock. A
            # concurrent operator retry must not replace the attempt being run.
            retry_claim = object()
            self._required_chat_retry_state = {
                **retry, "status": "running", "_claim_token": retry_claim,
            }
        try:
            reconcile = getattr(self.subscription_client, "reconcile_subscriptions", None)
            if not callable(reconcile):
                raise TwitchEventSubError("Required chat reconciliation is unavailable.")
            if isinstance(self.subscription_client, TwitchEventSubSubscriptionClient):
                result = reconcile(
                    [required_chat_spec], session_id=session_id,
                    should_stop=self._stop.is_set,
                )
            else:
                result = reconcile([required_chat_spec], session_id=session_id)
            if self._stop.is_set():
                raise TwitchEventSubShutdownError(
                    "EventSub required chat recovery stopped."
                )
            required_resolved_at = round(time.time(), 3)
            with self._status_lock:
                if (session_id != self._session_id
                        or session_generation != self._session_generation):
                    return
                current_retry = self._required_chat_retry_state
                if (type(current_retry) is not dict
                        or current_retry.get("_claim_token") is not retry_claim):
                    return
            if type(result) is not dict:
                raise TwitchEventSubError(
                    "Required chat reconciliation returned an invalid result."
                )
            matched_records = result.get("matched", [])
            created_records = result.get("created", [])
            missing_records = result.get("missing", [])
            outcomes = result.get("outcomes")
            if (type(outcomes) is not list or len(outcomes) != 1
                    or type(outcomes[0]) is not dict):
                raise TwitchEventSubError(
                    "Required chat reconciliation outcome is missing or malformed."
                )
            if any(type(records) is not list for records in (
                    matched_records, created_records, missing_records)):
                raise TwitchEventSubError(
                    "Required chat reconciliation records are malformed."
                )
            if any(type(record) is not dict for record in (
                    matched_records + created_records + missing_records)):
                raise TwitchEventSubError(
                    "Required chat reconciliation record is malformed."
                )
            if (missing_records or len(matched_records) + len(created_records) != 1):
                raise TwitchEventSubError("Required chat subscription remains missing.")
            confirmed = matched_records + created_records
            confirmed_record = confirmed[0]
            record_desired = confirmed_record.get("desired")
            subscription_id = confirmed_record.get("subscription_id")
            outcome = outcomes[0]
            if (type(outcome.get("type")) is not str
                    or outcome.get("type") != required_chat_spec.get("type")
                    or type(outcome.get("version")) is not str
                    or outcome.get("version") != required_chat_spec.get("version")
                    or type(outcome.get("condition")) is not dict
                    or outcome.get("condition") != required_chat_spec.get("condition")
                    or type(outcome.get("subscription_id")) is not str
                    or outcome.get("subscription_id") != subscription_id
                    or type(outcome.get("status")) is not str
                    or outcome.get("status") not in {
                        "matched", "created", "matched_after_conflict",
                    }):
                raise TwitchEventSubError(
                    "Required chat reconciliation outcome does not confirm the subscription."
                )
            if (type(record_desired) is not dict
                    or type(record_desired.get("type")) is not str
                    or record_desired.get("type") != required_chat_spec.get("type")
                    or type(record_desired.get("version")) is not str
                    or record_desired.get("version") != required_chat_spec.get("version")
                    or type(record_desired.get("condition")) is not dict
                    or record_desired.get("condition") != required_chat_spec.get("condition")
                    or type(subscription_id) is not str or not subscription_id
                    or type(confirmed_record.get("status")) is not str
                    or confirmed_record.get("status") != "enabled"
                    or (matched_records and created_records)):
                raise TwitchEventSubError(
                    "Required chat confirmation does not match the requested subscription."
                )
            try:
                completed_at = self._clock()
                if (isinstance(completed_at, bool)
                        or not isinstance(completed_at, (int, float))
                        or not math.isfinite(completed_at)):
                    completed_at = now
            except Exception:
                completed_at = now
            recovery_record = {
                "session_generation": session_generation,
                "event_type": CHAT_MESSAGE_TYPE,
                "result": "recovered",
                "attempt": min(5, self._safe_retry_attempts(retry) + 1),
                "reason": "",
                "at": round(completed_at, 3),
            }
            with self._status_lock:
                if (session_id != self._session_id
                        or session_generation != self._session_generation):
                    return
                current_retry = self._required_chat_retry_state
                if (type(current_retry) is not dict
                        or current_retry.get("_claim_token") is not retry_claim):
                    return
                if self._stop.is_set():
                    raise TwitchEventSubShutdownError(
                        "EventSub required chat recovery stopped before publishing."
                    )
                self.required_subscription_status = {"status": "enabled", "reason": ""}
                self._required_chat_retry_state = {
                    "attempts": 0, "next_retry_at": 0.0, "status": "idle",
                }
                # Required chat revocations use the same durable audit trail
                # as optional contracts. Clear their active warning only after
                # reconciliation has positively confirmed the desired contract.
                for revocation in self._subscription_revocations:
                    if (type(revocation) is dict
                            and revocation.get("family") == "required"
                            and revocation.get("type") == required_chat_spec.get("type")):
                        revocation["resolved"] = True
                        revocation["resolved_at"] = required_resolved_at
                self._required_chat_recovery_history.append(recovery_record)
                if len(self._required_chat_recovery_history) > 32:
                    del self._required_chat_recovery_history[:-32]
            self._persist_connection_history()
        except TwitchEventSubAuthenticationError as exc:
            # Shutdown takes precedence over a late provider auth response.
            # Do not publish a terminal authorization state after the owner
            # has already requested worker termination.
            auth_failure_recorded_at = round(time.time(), 3)
            with self._status_lock:
                owns_session = (
                    session_id == self._session_id
                    and session_generation == self._session_generation
                )
                stopping = self._stop.is_set()
                current_retry = self._required_chat_retry_state
                owns_claim = (
                    type(current_retry) is dict
                    and current_retry.get("_claim_token") is retry_claim
                )
                if owns_session and owns_claim:
                    self._required_chat_retry_state = {
                        **retry,
                        "status": "stopped" if stopping else "blocked",
                        "next_retry_at": 0.0,
                    }
                    if not stopping:
                        self.required_subscription_status = {
                            "status": "unavailable", "reason": type(exc).__name__,
                        }
                        self._required_chat_recovery_history.append({
                            "result": "blocked",
                            "recorded_at": round(now, 3),
                            "duration_ms": 0.0,
                            "attempt": min(5, self._safe_retry_attempts(retry) + 1),
                        })
                        if len(self._required_chat_recovery_history) > 32:
                            del self._required_chat_recovery_history[:-32]
            if not owns_session or not owns_claim:
                # The authorization response belongs to a retired session or
                # a superseded retry attempt. Neither has authority to block
                # or terminate the currently active worker.
                return
            if stopping:
                raise TwitchEventSubShutdownError(
                    "EventSub required chat recovery stopped."
                ) from exc
            self._persist_connection_history()
            # Persistence can overlap a reconnect. A late authorization
            # failure must not escape into the replacement socket's worker.
            with self._status_lock:
                if (session_id != self._session_id
                        or session_generation != self._session_generation):
                    return
                current_retry = self._required_chat_retry_state
                if (type(current_retry) is not dict
                        or current_retry.get("_claim_token") is not retry_claim):
                    return
            raise
        except TwitchEventSubShutdownError:
            # Only the session and opaque claim that initiated this operation
            # may propagate its shutdown signal. A superseded adapter can
            # raise late while the replacement worker is healthy.
            with self._status_lock:
                owns_session = (
                    session_id == self._session_id
                    and session_generation == self._session_generation
                )
                current_retry = self._required_chat_retry_state
                owns_claim = (
                    type(current_retry) is dict
                    and current_retry.get("_claim_token") is retry_claim
                )
                if owns_session and owns_claim:
                    self._required_chat_retry_state = {
                        **retry, "status": "stopped", "next_retry_at": 0.0,
                    }
            if not owns_session or not owns_claim:
                return
            raise
        except Exception as exc:
            # A late failure from a retired provider request has no authority
            # over the replacement session. Fence it before invoking even the
            # injected telemetry clock, not only before publishing retry state.
            with self._status_lock:
                if (session_id != self._session_id
                        or session_generation != self._session_generation):
                    return
                current_retry = self._required_chat_retry_state
                if (type(current_retry) is not dict
                        or current_retry.get("_claim_token") is not retry_claim):
                    return
            # Provider timeouts, rate limits and temporary Helix failures are
            # isolated to this contract; do not tear down the healthy socket.
            try:
                completed_at = self._clock()
                if (isinstance(completed_at, bool)
                        or not isinstance(completed_at, (int, float))
                        or not math.isfinite(completed_at)):
                    completed_at = now
            except Exception:
                completed_at = now
            with self._status_lock:
                if (session_id != self._session_id
                        or session_generation != self._session_generation):
                    return
                current_retry = self._required_chat_retry_state
                if (type(current_retry) is not dict
                        or current_retry.get("_claim_token") is not retry_claim):
                    return
            attempts = min(5, self._safe_retry_attempts(retry) + 1)
            delay = min(30.0 * (2 ** attempts), 900.0)
            recovery_record = {
                "session_generation": session_generation,
                "event_type": CHAT_MESSAGE_TYPE,
                "result": "failed",
                "attempt": attempts,
                "reason": type(exc).__name__,
                "at": round(completed_at, 3),
            }
            with self._status_lock:
                if (session_id != self._session_id
                        or session_generation != self._session_generation):
                    return
                current_retry = self._required_chat_retry_state
                if (type(current_retry) is not dict
                        or current_retry.get("_claim_token") is not retry_claim):
                    return
                # A stop can race with the provider's ordinary failure path
                # after the earlier ownership check. Re-check under the same
                # lock used to publish retry state so shutdown cannot be
                # overwritten by a newly scheduled retry.
                if self._stop.is_set():
                    self._required_chat_retry_state = {
                        **retry, "status": "stopped", "next_retry_at": 0.0,
                    }
                    stopping = True
                else:
                    stopping = False
                    self.required_subscription_status = {
                        "status": "unavailable", "reason": type(exc).__name__,
                    }
                    self._required_chat_retry_state = {
                        "attempts": attempts,
                        "next_retry_at": completed_at + delay if attempts < 5 else 0.0,
                        "status": "scheduled" if attempts < 5 else "exhausted",
                    }
                    self._required_chat_recovery_history.append(recovery_record)
                    if len(self._required_chat_recovery_history) > 32:
                        del self._required_chat_recovery_history[:-32]
            if stopping:
                raise TwitchEventSubShutdownError(
                    "EventSub required chat recovery stopped."
                ) from exc
            # Failed required-contract attempts are durable recovery history,
            # just like successful attempts. Persist after releasing the status
            # lock so diagnostics survive restart without holding lifecycle state.
            self._persist_connection_history()
        except BaseException:
            # Fatal adapter exceptions escape to the worker boundary. Release
            # this required-contract claim first so reconnect cannot inherit a
            # permanently running retry slot.
            with self._status_lock:
                current_retry = self._required_chat_retry_state
                if (session_id == self._session_id
                        and session_generation == self._session_generation
                        and type(current_retry) is dict
                        and current_retry.get("_claim_token") is retry_claim):
                    attempts = min(5, self._safe_retry_attempts(retry) + 1)
                    if self._stop.is_set():
                        state, deadline = "stopped", 0.0
                    elif attempts >= 5:
                        state, deadline = "exhausted", 0.0
                    else:
                        state, deadline = "scheduled", now + min(30.0 * (2 ** attempts), 900.0)
                    self._required_chat_retry_state = {
                        "attempts": attempts,
                        "next_retry_at": deadline,
                        "status": state,
                    }
            raise

    @staticmethod
    def _validated_optional_recovery_outcomes(repaired, due_specs):
        """Return bounded, fail-closed outcomes for the contracts just reconciled."""
        if type(repaired) is not dict:
            repaired = {}
        outcomes = {}
        for spec in due_specs:
            if type(spec) is not dict or type(spec.get("type")) is not str:
                continue
            event_type = spec["type"]
            raw = repaired.get(event_type)
            if (type(raw) is dict and type(raw.get("status")) is str
                    and raw["status"] in {"enabled", "unavailable"}):
                reason = raw.get("reason", "")
                outcomes[event_type] = {
                    "status": raw["status"],
                    "reason": reason[:80] if type(reason) is str else "",
                }
            else:
                outcomes[event_type] = {
                    "status": "unavailable",
                    "reason": "InvalidRecoveryOutcome",
                }
        return outcomes

    def _run_optional_recovery_worker(self, session_id, session_generation):
        """Run slow optional API recovery away from the live WebSocket reader."""
        try:
            self._retry_unavailable_optional_subscriptions(
                max_families=1, expected_session_id=session_id,
                expected_session_generation=session_generation,
            )
        except Exception as exc:
            # Optional recovery is best-effort; it must not tear down chat.
            # Keep unexpected worker-boundary failures visible in health data.
            with self._status_lock:
                self._retry_scheduler_metrics["optional_worker_errors"] += 1
                self._retry_scheduler_metrics["last_optional_worker_error"] = (
                    type(exc).__name__[:80]
                )
        finally:
            # Keep the completed Thread object published. Callers can then
            # join it even during the tiny interval between the worker's last
            # state update and actual thread termination. The scheduler already
            # replaces a completed worker after checking is_alive().
            # stop() may be called re-entrantly by an integration running on
            # this worker. In that case stop() cannot join the current thread;
            # complete the final state transition after this worker exits.
            if self._stop.is_set():
                with self._status_lock:
                    main_worker = self._thread
                    terminal_state = self.state in {
                        "authorization_revoked", "authorization_error",
                    }
                with self._socket_lock:
                    cleanup_pending = bool(self._sockets) or any(
                        worker.is_alive() for worker in self._pending_socket_closes
                    )
                if (not terminal_state
                        and (main_worker is None or not main_worker.is_alive())
                        and not cleanup_pending):
                    self._set_state("stopped")

    def _schedule_optional_subscription_recovery(self, *, session_id,
                                                 session_generation):
        """Schedule one optional recovery task without blocking socket I/O."""
        with self._status_lock:
            if (self._stop.is_set() or session_id != self._session_id
                    or session_generation != self._session_generation):
                return False
            current = self._optional_recovery_thread
            if current is not None and current.is_alive():
                return False
            worker = None
            try:
                worker = threading.Thread(
                    target=self._run_optional_recovery_worker,
                    args=(session_id, session_generation),
                    name="twitch-eventsub-optional-recovery",
                    daemon=True,
                )
                self._optional_recovery_thread = worker
                worker.start()
            except BaseException as exc:
                # Construction/start failures never enter the worker's finally
                # block. Roll back publication even for process-level interrupts.
                if (worker is not None
                        and self._optional_recovery_thread is worker):
                    self._optional_recovery_thread = None
                # Ordinary startup failures are recoverable. Do not suppress
                # KeyboardInterrupt/SystemExit or other process-level signals.
                if not isinstance(exc, Exception):
                    raise
                return False
            self._retry_scheduler_metrics["optional_runs"] += 1
            self._retry_scheduler_metrics["last_queue"] = "optional"
            return True

    def _retry_unavailable_optional_subscriptions(
            self, max_families=1, *, expected_session_id=None,
            expected_session_generation=None):
        """Repair optional contracts only for the requesting socket generation."""
        if type(max_families) is not int or not 1 <= max_families <= 16:
            return
        with self._status_lock:
            session_id = self._session_id
            session_generation = self._session_generation
            if (expected_session_id is not None
                    and (session_id != expected_session_id
                         or session_generation != expected_session_generation)):
                return
            if not session_id or self._stop.is_set():
                return
            # The registry is replaced as sessions are initialized. Snapshot
            # its contents with session ownership so this worker cannot iterate
            # a mixed registry or retain mutable contract dictionaries.
            registrations = []
            for name, registration in tuple(self._optional_subscription_specs.items()):
                if (type(name) is not str or type(registration) is not tuple
                        or len(registration) != 2 or type(registration[1]) is not list
                        or any(type(spec) is not dict
                               or type(spec.get("type")) is not str
                               for spec in registration[1])):
                    continue
                # A family must have one contract per event type. Duplicate
                # identities collapse retry claims and can otherwise cause the
                # same provider reconciliation to be counted more than once.
                event_types = [spec["type"] for spec in registration[1]]
                if len(event_types) != len(set(event_types)):
                    continue
                registrations.append((
                    name, registration[0], copy.deepcopy(registration[1]),
                ))
            registrations = tuple(registrations)
            cursor = self._optional_retry_family_cursor
            if registrations and cursor:
                names = [item[0] for item in registrations]
                if cursor in names:
                    start = (names.index(cursor) + 1) % len(registrations)
                    registrations = registrations[start:] + registrations[:start]
        try:
            now = self._clock()
            if isinstance(now, bool) or not isinstance(now, (int, float)) or not math.isfinite(now):
                return
        except Exception:
            # No retry deadlines can be evaluated safely without a valid clock.
            # Leave every contract untouched so the next scheduler tick can retry.
            return
        # The clock is injectable and may run arbitrary test/host code. Recheck
        # ownership after it returns before claiming any work for this session.
        with self._status_lock:
            if (self._stop.is_set() or session_id != self._session_id
                    or session_generation != self._session_generation):
                return
        max_attempts = 5
        processed_families = 0
        for name, client, specs in registrations:
            if self._stop.is_set():
                return
            with self._status_lock:
                if (session_id != self._session_id
                        or session_generation != self._session_generation):
                    return
                current = self.optional_subscription_status.get(name, {})
                event_states = current.get("events", {}) if isinstance(current, dict) else {}
                due = []
                for spec in specs:
                    event_type = spec.get("type")
                    event_state = event_states.get(event_type)
                    if not isinstance(event_state, dict) or event_state.get("status") != "unavailable":
                        continue
                    key = (name, event_type)
                    retry = self._optional_retry_state.get(key)
                    if type(retry) is not dict:
                        retry = {
                            "attempts": 0, "next_retry_at": now + 30.0,
                            "status": "scheduled",
                        }
                        self._optional_retry_state[key] = retry
                    if retry.get("status") == "running":
                        continue
                    if self._safe_retry_attempts(retry, max_attempts) >= max_attempts:
                        retry["status"] = "exhausted"
                        continue
                    if (type(retry.get("status")) is str
                            and retry.get("status") in {"manual_pending", "scheduled"}
                            and self._retry_deadline_reached(
                                now, retry, now + 30.0,
                            )):
                        retry["status"] = "running"
                        retry_claim = object()
                        retry["_claim_token"] = retry_claim
                        due.append(spec)
                before = dict(event_states)
            if not due:
                continue
            # Preserve the claimed attempt counters across _subscribe_optional:
            # that helper clears retry entries immediately when a contract is
            # confirmed, before this scheduler records its recovery outcome.
            claimed_retries = {}
            with self._status_lock:
                if (session_id != self._session_id
                        or session_generation != self._session_generation):
                    return
                claimed_retries = {
                    (name, spec["type"]): {
                        "snapshot": dict(self._optional_retry_state.get(
                            (name, spec["type"]), {}
                        )),
                        "token": self._optional_retry_state.get(
                            (name, spec["type"]), {}
                        ).get("_claim_token"),
                    }
                    for spec in due
                }
            result = {}
            # Reuse the validated scheduler timestamp. A second clock read
            # here could strand the just-claimed contracts in the running state.
            recovery_started_at = now
            try:
                self._subscribe_optional(
                    name, None, result, desired_specs=due,
                    reconciliation_client=client, session_id=session_id,
                    expected_session_generation=session_generation,
                )
                # Subscription adapters and their callbacks are host code. A
                # normal return does not preserve authority if they replaced
                # the active session while reconciliation was in flight.
                with self._status_lock:
                    if (session_id != self._session_id
                            or session_generation != self._session_generation):
                        return
                # Shutdown may race with a provider adapter that returns
                # normally after observing its stop callback. Do not publish
                # that partial result as a retryable provider failure.
                if self._stop.is_set():
                    raise TwitchEventSubShutdownError(
                        "EventSub optional subscription recovery stopped."
                    )
                repaired = result.get(name, {})
                if not isinstance(repaired, dict):
                    repaired = {}
            except TwitchEventSubAuthenticationError as exc:
                # A retired session's late provider response has no authority
                # over the replacement session, including its worker lifetime.
                # Check ownership before interpreting the authentication error.
                with self._status_lock:
                    owns_session = (
                        session_id == self._session_id
                        and session_generation == self._session_generation
                    )
                    stopping = self._stop.is_set()
                    owns_claim = any(
                        type(self._optional_retry_state.get((name, spec["type"]), {})) is dict
                        and claimed_retries.get((name, spec["type"]), {}).get("token") is not None
                        and self._optional_retry_state[(name, spec["type"])].get("_claim_token")
                            is claimed_retries[(name, spec["type"])]["token"]
                        for spec in due
                    )
                    if owns_session and owns_claim and stopping:
                        for spec in due:
                            key = (name, spec["type"])
                            retry = self._optional_retry_state.get(key, {})
                            claim = claimed_retries.get(key, {}).get("token")
                            if (type(retry) is not dict or claim is None
                                    or retry.get("_claim_token") is not claim):
                                continue
                            self._optional_retry_state[key] = {
                                **retry, "status": "stopped", "next_retry_at": 0.0,
                            }
                            self._optional_retry_state[key].pop("_claim_token", None)
                if not owns_session or not owns_claim:
                    # A superseded retry batch cannot block the worker, even
                    # when the session itself is still current.
                    return
                # A concurrent user shutdown takes precedence over an auth
                # failure returned by an adapter that was already in flight.
                if stopping:
                    raise TwitchEventSubShutdownError(
                        "EventSub optional subscription recovery stopped."
                    ) from exc
                # Authorization failure is terminal for the current worker.
                # Release every claimed event as blocked instead of swallowing
                # the error into ordinary transient retry bookkeeping.
                with self._status_lock:
                    if (session_id == self._session_id
                            and session_generation == self._session_generation):
                        current = self.optional_subscription_status.get(name, {})
                        events = dict(current.get("events", {})) if isinstance(current, dict) else {}
                        owned_specs = []
                        for spec in due:
                            key = (name, spec["type"])
                            retry = self._optional_retry_state.get(key, {})
                            claim = claimed_retries.get(key, {}).get("token")
                            if (type(retry) is not dict or claim is None
                                    or retry.get("_claim_token") is not claim):
                                continue
                            owned_specs.append(spec)
                            event_type = spec["type"]
                            previous = events.get(event_type, {})
                            events[event_type] = {
                                **(previous if isinstance(previous, dict) else {}),
                                "status": "unavailable",
                                "reason": type(exc).__name__,
                            }
                            key = (name, event_type)
                            retry = self._optional_retry_state.get(key, {})
                            self._optional_retry_state[key] = {
                                **retry, "status": "blocked", "next_retry_at": 0.0,
                            }
                            # Retain the opaque claim through durable history
                            # persistence. It is released only after confirming
                            # that this batch still owns it.
                            recovery_record = {
                                "session_generation": session_generation,
                                "family": name,
                                "event_type": event_type,
                                "result": "blocked",
                                "attempt": min(max_attempts, self._safe_retry_attempts(retry, max_attempts) + 1),
                                "reason": type(exc).__name__,
                                # The scheduler timestamp was validated before
                                # claiming these contracts. Do not call an injected
                                # clock while holding the status lock: a failure here
                                # would mask the terminal auth error and strand claims.
                                "at": round(recovery_started_at, 3),
                                "recorded_at": round(time.time(), 3),
                                "duration_ms": 0.0,
                            }
                            self._optional_recovery_history.append(dict(recovery_record))
                            self._optional_recovery_history_archive.append(recovery_record)
                            if len(self._optional_recovery_history) > 32:
                                del self._optional_recovery_history[:-32]
                            if len(self._optional_recovery_history_archive) > 128:
                                del self._optional_recovery_history_archive[:-128]
                        if owned_specs:
                            event_states = [
                                item.get("status") for item in events.values()
                                if isinstance(item, dict)
                            ]
                            family_status = (
                                "enabled" if event_states and all(item == "enabled" for item in event_states)
                                else "partial" if any(item == "enabled" for item in event_states)
                                else "unavailable"
                            )
                            self.optional_subscription_status[name] = {
                                "status": family_status, "reason": type(exc).__name__,
                                "events": events,
                            }
                        broadcaster_families = BROADCASTER_EVENTSUB_HEALTH_FAMILIES
                        if name in broadcaster_families:
                            broadcaster_states = [
                                self.optional_subscription_status.get(family_name, {}).get("status")
                                for family_name in broadcaster_families
                            ]
                            self.broadcaster_subscriptions_status = (
                                "enabled" if all(item == "enabled" for item in broadcaster_states)
                                else "partial" if any(item in {"enabled", "partial"} for item in broadcaster_states)
                                else "unavailable"
                            )
                            failures = [
                                self.optional_subscription_status.get(family_name, {}).get("reason", "")
                                for family_name in broadcaster_families
                                if self.optional_subscription_status.get(family_name, {}).get("status") != "enabled"
                            ]
                            self.broadcaster_subscriptions_error = next(
                                (reason for reason in failures if reason), ""
                            )
                self._persist_connection_history()
                # Persistence is outside the lifecycle lock and may overlap a
                # reconnect. A late authorization failure from this retired
                # recovery batch must not escape into the replacement socket's
                # worker loop.
                with self._status_lock:
                    if (session_id != self._session_id
                            or session_generation != self._session_generation):
                        return
                    still_owns_claim = any(
                        type(self._optional_retry_state.get((name, spec["type"]), {})) is dict
                        and claimed_retries.get((name, spec["type"]), {}).get("token") is not None
                        and self._optional_retry_state[(name, spec["type"])].get("_claim_token")
                            is claimed_retries[(name, spec["type"])]["token"]
                        for spec in due
                    )
                    if not still_owns_claim:
                        return
                    for spec in due:
                        key = (name, spec["type"])
                        retry = self._optional_retry_state.get(key, {})
                        claim = claimed_retries.get(key, {}).get("token")
                        if (type(retry) is dict and claim is not None
                                and retry.get("_claim_token") is claim):
                            retry.pop("_claim_token", None)
                raise
            except TwitchEventSubShutdownError:
                # Shutdown is terminal only while this session and at least
                # one original retry claim still own the in-flight operation.
                # A superseded adapter may raise after a manual retry replaced
                # every claim; that stale exception must not stop the worker.
                with self._status_lock:
                    if (session_id != self._session_id
                            or session_generation != self._session_generation):
                        return
                    owned_claims = []
                    for spec in due:
                        key = (name, spec["type"])
                        retry = self._optional_retry_state.get(key, {})
                        claim = claimed_retries.get(key, {}).get("token")
                        if (type(retry) is not dict or claim is None
                                or retry.get("_claim_token") is not claim):
                            continue
                        owned_claims.append((key, retry))
                    if not owned_claims:
                        return
                    for key, retry in owned_claims:
                        self._optional_retry_state[key] = {
                            **retry, "status": "stopped", "next_retry_at": 0.0,
                        }
                        self._optional_retry_state[key].pop("_claim_token", None)
                raise
            except Exception as exc:
                # A failure from a retired adapter is no longer actionable.
                # Fence it before the completion clock or any other host hook,
                # and require that this batch still owns at least one claim.
                with self._status_lock:
                    if (session_id != self._session_id
                            or session_generation != self._session_generation):
                        return
                    owns_claim = any(
                        type(self._optional_retry_state.get((name, spec["type"]), {})) is dict
                        and self._optional_retry_state[(name, spec["type"])].get("_claim_token")
                            is claimed_retries.get((name, spec["type"]), {}).get("token")
                        and claimed_retries.get((name, spec["type"]), {}).get("token") is not None
                        for spec in due
                    )
                    if not owns_claim:
                        return
                # A provider failure must flow through the normal bounded
                # retry bookkeeping below; never strand claimed events as
                # "running". Keep only the exception class in diagnostics.
                repaired = {
                    spec["type"]: {
                        "status": "unavailable",
                        "reason": type(exc).__name__,
                    }
                    for spec in due
                }
            except BaseException:
                # The worker boundary contains fatal integration exceptions,
                # so release this batch's claims before allowing one to escape.
                # Otherwise the worker reconnects while these contracts remain
                # permanently marked running and can never be retried.
                with self._status_lock:
                    if (session_id == self._session_id
                            and session_generation == self._session_generation):
                        for spec in due:
                            key = (name, spec["type"])
                            retry = self._optional_retry_state.get(key)
                            claim = claimed_retries.get(key, {}).get("token")
                            if (type(retry) is not dict or claim is None
                                    or retry.get("_claim_token") is not claim):
                                continue
                            attempts = min(
                                max_attempts,
                                self._safe_retry_attempts(retry, max_attempts) + 1,
                            )
                            retry["attempts"] = attempts
                            retry["status"] = (
                                "stopped" if self._stop.is_set()
                                else "exhausted" if attempts >= max_attempts
                                else "scheduled"
                            )
                            retry["next_retry_at"] = (
                                0.0 if retry["status"] in {"stopped", "exhausted"}
                                else recovery_started_at + min(30.0 * (2 ** attempts), 900.0)
                            )
                            retry.pop("_claim_token", None)
                raise
            merged = dict(before)
            merged.update(self._validated_optional_recovery_outcomes(repaired, due))
            try:
                completed_at = self._clock()
                if (isinstance(completed_at, bool)
                        or not isinstance(completed_at, (int, float))
                        or not math.isfinite(completed_at)):
                    completed_at = recovery_started_at
            except Exception:
                # Preserve recovery publication and release single-flight claims
                # even if the injected clock fails after the provider call.
                completed_at = recovery_started_at
            recovery_duration_ms = round(max(0.0, completed_at - recovery_started_at) * 1000.0, 1)
            recovery_recorded_at = round(time.time(), 3)
            with self._status_lock:
                # A retired worker must never publish recovery results into a
                # replacement session's capability or retry state.
                if (session_id != self._session_id
                        or session_generation != self._session_generation):
                    return
                # A manual retry may replace only some claims while this
                # provider request is in flight. Publish outcomes exclusively
                # for event types whose original opaque claim is still owned;
                # otherwise a stale result could overwrite newer UI health.
                publishable_outcomes = {}
                for spec in due:
                    event_type = spec["type"]
                    key = (name, event_type)
                    current_claim = self._optional_retry_state.get(key, {})
                    claimed = claimed_retries.get(key, {})
                    if (type(current_claim) is dict
                            and claimed.get("token") is not None
                            and current_claim.get("_claim_token") is claimed.get("token")):
                        if event_type in merged:
                            publishable_outcomes[event_type] = merged[event_type]
                if not publishable_outcomes:
                    return
                merged = dict(before)
                merged.update(publishable_outcomes)
                for spec in due:
                    event_type = spec["type"]
                    key = (name, event_type)
                    current_claim = self._optional_retry_state.get(key, {})
                    claimed = claimed_retries.get(key, {})
                    # Retry state may be replaced by an explicit/manual retry
                    # while the provider request is in flight. Only the exact
                    # claim that started this request may publish or clear it.
                    if (type(current_claim) is not dict
                            or current_claim.get("_claim_token") is not claimed.get("token")
                            or claimed.get("token") is None):
                        continue
                    outcome = merged.get(event_type, {})
                    recovered = isinstance(outcome, dict) and outcome.get("status") == "enabled"
                    retry = self._optional_retry_state.get(key, {})
                    claimed_retry = claimed.get("snapshot", retry)
                    recovery_record = {
                        "session_generation": session_generation,
                        "family": name,
                        "event_type": event_type,
                        "result": "recovered" if recovered else "failed",
                        "attempt": min(max_attempts, self._safe_retry_attempts(claimed_retry, max_attempts) + 1),
                        "reason": "" if recovered else (
                            str(outcome.get("reason", "RecoveryUnavailable"))[:80]
                            if isinstance(outcome, dict) else "RecoveryUnavailable"
                        ),
                        "at": round(completed_at, 3),
                        "recorded_at": recovery_recorded_at,
                        "duration_ms": recovery_duration_ms,
                    }
                    self._optional_recovery_history.append(dict(recovery_record))
                    self._optional_recovery_history_archive.append(recovery_record)
                    if len(self._optional_recovery_history) > 32:
                        del self._optional_recovery_history[:-32]
                    if len(self._optional_recovery_history_archive) > 128:
                        del self._optional_recovery_history_archive[:-128]
                    if recovered:
                        self._optional_retry_state.pop(key, None)
                        # Keep the revocation as audit history, but mark it
                        # resolved so health surfaces and retry controls no
                        # longer present a stale active warning.
                        for revocation in self._subscription_revocations:
                            if (type(revocation) is dict
                                    and revocation.get("family") == name
                                    and revocation.get("type") == event_type):
                                revocation["resolved"] = True
                                revocation["resolved_at"] = recovery_recorded_at
                        continue
                    retry = self._optional_retry_state.setdefault(key, {
                        "attempts": 0, "next_retry_at": completed_at, "status": "scheduled",
                    })
                    retry.pop("_claim_token", None)
                    retry["attempts"] = min(max_attempts, self._safe_retry_attempts(retry, max_attempts) + 1)
                    if retry["attempts"] >= max_attempts:
                        retry["status"] = "exhausted"
                        retry["next_retry_at"] = 0.0
                    else:
                        delay = min(30.0 * (2 ** retry["attempts"]), 900.0)
                        retry["status"] = "scheduled"
                        retry["next_retry_at"] = completed_at + delay
                states = [item.get("status") for item in merged.values() if isinstance(item, dict)]
                family_status = (
                    "enabled" if states and all(state == "enabled" for state in states)
                    else "partial" if any(state == "enabled" for state in states)
                    else "unavailable"
                )
                reasons = [
                    item.get("reason") for item in merged.values()
                    if isinstance(item, dict) and item.get("status") != "enabled"
                    and isinstance(item.get("reason"), str)
                ]
                self.optional_subscription_status[name] = {
                    "status": family_status, "reason": reasons[0] if reasons else "",
                    "events": merged,
                }
                # Recovery can restore the final missing broadcaster contract
                # without reconnecting. Keep the aggregate health and error in
                # sync with the per-family state just as initial setup does.
                broadcaster_families = BROADCASTER_EVENTSUB_HEALTH_FAMILIES
                if name in broadcaster_families:
                    broadcaster_states = [
                        self.optional_subscription_status.get(family_name, {}).get("status")
                        for family_name in broadcaster_families
                    ]
                    self.broadcaster_subscriptions_status = (
                        "enabled" if all(state == "enabled" for state in broadcaster_states)
                        else "partial" if any(state in {"enabled", "partial"} for state in broadcaster_states)
                        else "unavailable"
                    )
                    failures = [
                        self.optional_subscription_status.get(family_name, {}).get("reason", "")
                        for family_name in broadcaster_families
                        if self.optional_subscription_status.get(family_name, {}).get("status") != "enabled"
                    ]
                    self.broadcaster_subscriptions_error = next(
                        (reason for reason in failures if reason), ""
                    )
            if any(
                item.get("family") == name and item.get("session_generation") == session_generation
                for item in self._optional_recovery_history[-len(due):]
            ):
                self._persist_connection_history()
            processed_families += 1
            with self._status_lock:
                if (session_id == self._session_id
                        and session_generation == self._session_generation):
                    self._optional_retry_family_cursor = name
            if processed_families >= max_families:
                return

    @staticmethod
    def _safe_retry_attempts(retry, maximum=5):
        """Read only plain integer retry counters; malformed state starts at zero."""
        if type(retry) is not dict:
            return 0
        attempts = retry.get("attempts", 0)
        if type(attempts) is not int:
            return 0
        if type(maximum) is not int or maximum < 0:
            maximum = 5
        return max(0, min(maximum, attempts))

    @staticmethod
    def _retry_deadline_reached(now, retry, default_deadline):
        """Treat malformed retry deadlines as immediately due, never as fatal."""
        if type(retry) is not dict:
            return True
        deadline = retry.get("next_retry_at", default_deadline)
        if type(deadline) not in (int, float):
            return True
        if type(now) not in (int, float):
            return True
        try:
            if not math.isfinite(deadline) or not math.isfinite(now):
                return True
        except (TypeError, OverflowError):
            return True
        return now >= deadline

    def _optional_subscription_retry_due(self, now):
        """Return whether any optional event contract is ready for recovery."""
        with self._status_lock:
            registrations = self._optional_subscription_specs
            statuses = self.optional_subscription_status
            retries = self._optional_retry_state
            if type(registrations) is not dict or type(statuses) is not dict or type(retries) is not dict:
                return False
            for name, registration in tuple(registrations.items()):
                if (type(name) is not str or type(registration) is not tuple
                        or len(registration) != 2 or type(registration[1]) is not list):
                    continue
                current = statuses.get(name, {})
                if type(current) is not dict:
                    continue
                events = current.get("events", {})
                if type(events) is not dict:
                    continue
                for spec in registration[1]:
                    if type(spec) is not dict or type(spec.get("type")) is not str:
                        continue
                    event_type = spec["type"]
                    state = events.get(event_type)
                    if type(state) is not dict or state.get("status") != "unavailable":
                        continue
                    retry = retries.get((name, event_type))
                    if retry is None or type(retry) is not dict:
                        # Malformed records must wake the scheduler so it can
                        # replace them with a clean bounded retry entry.
                        return True
                    if (type(retry.get("status")) is str
                            and retry.get("status") in {"manual_pending", "scheduled"}
                            and self._retry_deadline_reached(now, retry, now + 30.0)):
                        return True
        return False

    def _required_chat_retry_due(self, now):
        """Read required-contract status and its retry schedule atomically."""
        with self._status_lock:
            status = self.required_subscription_status
            retry = self._required_chat_retry_state
            return (
                type(status) is dict and status.get("status") == "unavailable"
                and type(retry) is dict
                and type(retry.get("status")) is str
                and retry.get("status") in {"manual_pending", "scheduled"}
                and self._retry_deadline_reached(now, retry, 0.0)
            )

    def _remember_notification_delivery(self, delivery_key, fingerprint):
        """Remember a terminal delivery outcome so provider duplicates cannot re-run it."""
        if delivery_key is None or fingerprint is None:
            return
        self._notification_delivery_ids[delivery_key] = None
        self._notification_delivery_ids.move_to_end(delivery_key)
        self._notification_persisted_fingerprints[fingerprint] = None
        self._notification_persisted_fingerprints.move_to_end(fingerprint)
        while len(self._notification_delivery_ids) > self._notification_deduplication_limit:
            self._notification_delivery_ids.popitem(last=False)
        while len(self._notification_persisted_fingerprints) > self._notification_persisted_deduplication_limit:
            self._notification_persisted_fingerprints.popitem(last=False)

    def _store_pending_notification_admission(self, delivery_key, event, fingerprint, *, subscription_type=None):
        """Store a retry only when it fits; never evict older unadmitted work."""
        stored = False
        valid_delivery_identity = (
            isinstance(delivery_key, str) and 1 <= len(delivery_key) <= 256
            and delivery_key.isascii()
            and all(33 <= ord(char) <= 126 for char in delivery_key)
            and isinstance(fingerprint, str) and len(fingerprint) == 64
            and fingerprint == hashlib.sha256(delivery_key.encode("utf-8")).hexdigest()
        )
        if (valid_delivery_identity and isinstance(event, dict)
                and delivery_key not in self._notification_pending_admissions):
            try:
                # The queue owns its payload independently of every caller,
                # including callers other than the normalized notification path.
                stored_event = copy.deepcopy(event)
                event_size = len(json.dumps(
                    stored_event, separators=(",", ":"), allow_nan=False).encode("utf-8"))
            except BaseException:
                # A failed snapshot is an explicit admission rejection. Do not
                # let process-control exceptions bypass overflow accounting and
                # the caller's durable notification checkpoint.
                stored_event = None
                event_size = 16385
            if stored_event is not None and event_size <= 4096:
                try:
                    pending_bytes = sum(
                        len(json.dumps(item[0], separators=(",", ":"), allow_nan=False).encode("utf-8"))
                        for item in self._notification_pending_admissions.values()
                    )
                except BaseException:
                    # Existing entries are retained work: never evict or rewrite
                    # them just because their size can no longer be measured.
                    # Treat the queue as full and account for this new rejection.
                    pending_bytes = 32769
                if (len(self._notification_pending_admissions) < self._notification_pending_admission_limit
                        and pending_bytes + event_size <= 32768):
                    self._notification_pending_admissions[delivery_key] = (
                        stored_event, fingerprint)
                    self._notification_pending_admissions.move_to_end(delivery_key)
                    stored = True
        if not stored:
            self._notification_pending_admission_overflow += 1
            if (isinstance(subscription_type, str) and 1 <= len(subscription_type) <= 128
                    and subscription_type.isascii()
                    and all(33 <= ord(char) <= 126 for char in subscription_type)):
                bucket = subscription_type
                if (bucket not in self._notification_pending_admission_overflow_by_type
                        and (bucket == "__other__" or len(
                            self._notification_pending_admission_overflow_by_type) >= 31)):
                    bucket = "__other__"
                self._notification_pending_admission_overflow_first_seen_by_type.setdefault(
                    bucket, int(time.time()))
                self._notification_pending_admission_overflow_last_seen_by_type[bucket] = int(time.time())
                self._notification_pending_admission_overflow_by_type[bucket] = (
                    self._notification_pending_admission_overflow_by_type.get(bucket, 0) + 1)
        return stored

    def retry_pending_notification_admissions(self):
        """Manually retry one bounded batch of locally retained EventSub deliveries."""
        with self._status_lock:
            session_ready = (
                not self._stop.is_set() and bool(self._session_id)
                and self._session_ready
            )
            session_id = self._session_id
            session_generation = self._session_generation
        if not session_ready:
            # Never acquire the notification lock while holding the status
            # lock: retry admission uses the opposite (notification -> status)
            # order to fence session ownership.
            with self._notification_lock:
                pending = len(self._notification_pending_admissions)
            return {"retried": 0, "pending": pending, "reason": "session_not_ready"}
        retried, last_outcome, pending = self._retry_pending_notification_admissions(
            session_id=session_id, session_generation=session_generation,
            include_outcome=True,
        )
        with self._status_lock:
            interrupted = (
                self._stop.is_set() or self._session_id != session_id
                or self._session_generation != session_generation
            )
        if interrupted:
            reason = "shutdown_requested"
        elif last_outcome == "retry_in_progress":
            reason = "retry_in_progress"
        elif pending and last_outcome == "backpressured":
            reason = "backpressured"
        elif last_outcome == "callback_error":
            reason = "callback_error"
        elif last_outcome == "storage_error":
            reason = "storage_error"
        elif pending and retried >= self._notification_pending_admission_batch_size:
            reason = "batch_limit"
        elif pending:
            reason = "pending"
        else:
            reason = "completed"
        return {"retried": retried, "pending": pending, "reason": reason}

    def _retry_pending_notification_admissions(
            self, *, session_id, session_generation, include_outcome=False):
        """Retry explicitly rejected deliveries while preserving provider order."""
        # The injected clock is host code. Read it before taking the admission
        # lock so a slow/reentrant clock cannot block shutdown or notifications.
        try:
            retry_timestamp = self._clock()
            if (isinstance(retry_timestamp, bool)
                    or not isinstance(retry_timestamp, (int, float))
                    or not math.isfinite(retry_timestamp)):
                retry_timestamp = None
        except Exception:
            # Telemetry must never prevent an already queued delivery from
            # reaching its consumer.
            retry_timestamp = None

        with self._notification_lock:
            with self._status_lock:
                if (self._stop.is_set() or self._session_id != session_id
                        or self._session_generation != session_generation):
                    pending = len(self._notification_pending_admissions)
                    return (0, "shutdown_requested", pending) if include_outcome else 0
            if self._notification_retry_active:
                pending = len(self._notification_pending_admissions)
                return (0, "retry_in_progress", pending) if include_outcome else 0
            self._notification_retry_active = True
            pending_batch = list(self._notification_pending_admissions.items())[
                :self._notification_pending_admission_batch_size]

        retried = 0
        batch_outcome = "idle"
        callback_error_seen = False
        try:
            for delivery_key, (event, fingerprint) in pending_batch:
                persist_outcome = False
                try:
                    with self._notification_lock:
                        # A callback may synchronously request provider shutdown or
                        # replace the active session. Do not start another callback
                        # after that ownership transition.
                        with self._status_lock:
                            if (self._stop.is_set() or self._session_id != session_id
                                    or self._session_generation != session_generation):
                                batch_outcome = "shutdown_requested"
                                break
                        # A prior operation may have removed this item while the
                        # retry lock was released for durable checkpointing.
                        if delivery_key not in self._notification_pending_admissions:
                            continue
                        self._notification_retry_attempts += 1
                        self._notification_retry_last_attempt_at = retry_timestamp
                        try:
                            # Consumer code receives a disposable copy. The queued
                            # payload remains immutable across explicit rejections.
                            callback_event = _deserialize_pending_event(event)
                            admitted = self.on_event(callback_event)
                        except Exception:
                            # Exceptions have ambiguous side effects; never retry them.
                            persist_outcome = True
                            self._notification_pending_admissions.pop(delivery_key, None)
                            self._notification_callback_errors += 1
                            self._notification_rejected += 1
                            self._notification_retry_last_outcome = "callback_error"
                            callback_error_seen = True
                            self._remember_notification_delivery(delivery_key, fingerprint)
                            batch_outcome = "callback_error"
                        except BaseException:
                            # Fatal host exceptions still have ambiguous side
                            # effects. Mark this delivery terminal and checkpoint
                            # it before propagating to the worker restart boundary.
                            persist_outcome = True
                            self._notification_pending_admissions.pop(delivery_key, None)
                            self._notification_callback_errors += 1
                            self._notification_rejected += 1
                            self._notification_retry_last_outcome = "callback_error"
                            self._remember_notification_delivery(delivery_key, fingerprint)
                            batch_outcome = "callback_error"
                            raise
                        else:
                            if admitted is False or admitted is EventAdmissionOutcome.RETRY:
                                self._notification_retry_last_outcome = "backpressured"
                                batch_outcome = "backpressured"
                                break
                            persist_outcome = True
                            self._notification_pending_admissions.pop(delivery_key, None)
                            self._remember_notification_delivery(delivery_key, fingerprint)
                            if admitted is EventAdmissionOutcome.REJECTED:
                                self._notification_rejected += 1
                                self._notification_retry_last_outcome = "terminal_rejection"
                                batch_outcome = "terminal_rejection"
                            else:
                                self._notification_admitted += 1
                                self._notification_retry_admitted += 1
                                self._notification_retry_last_success_at = retry_timestamp
                                self._notification_retry_last_outcome = "admitted"
                                retried += 1
                                batch_outcome = "admitted"
                except BaseException:
                    # Even an internal bookkeeping failure after removal must
                    # persist the partial terminal transition before propagating.
                    # Force bypasses the normal dirty-storage cooldown: this
                    # checkpoint is the only protection against replay after restart.
                    if persist_outcome:
                        try:
                            self._persist_connection_history(force=True)
                        except BaseException:
                            # Preserve the original callback/bookkeeping failure.
                            # The persistence method has already latched degraded
                            # storage health; replacing the triggering exception
                            # would hide the failure that caused this boundary.
                            pass
                    raise

                # Commit each terminal callback outcome before invoking the next
                # consumer. A process crash during a later callback therefore
                # cannot replay all earlier successful deliveries from this batch.
                if persist_outcome:
                    # Do not execute another consumer callback until this
                    # terminal transition is durable. Otherwise a later
                    # delivery could produce side effects while an earlier
                    # delivery is still replayable after a process crash.
                    if not self._persist_connection_history(force=True):
                        batch_outcome = "storage_error"
                        break

            if callback_error_seen and batch_outcome not in {"backpressured", "storage_error"}:
                batch_outcome = "callback_error"
        finally:
            with self._notification_lock:
                self._notification_retry_active = False
                batch_pending = len(self._notification_pending_admissions)

        if include_outcome:
            return retried, batch_outcome, batch_pending
        return retried

    def _serve(self, sock, *, expected_session_id=None, expected_session_generation=None):
        # Production passes the exact generation that welcomed this socket. The
        # optional fallback keeps direct internal/test callers compatible; it
        # must never be used by the socket lifecycle that owns a real session.
        if expected_session_id is None or expected_session_generation is None:
            with self._status_lock:
                session_id = self._session_id
                session_generation = self._session_generation
        else:
            session_id = expected_session_id
            session_generation = expected_session_generation
        if not self._session_matches(session_id, session_generation):
            return
        self._last_activity = self._clock()
        next_retry_check = self._clock() + 1.0
        next_notification_retry = self._clock() + 1.0
        notification_retry_delay = 1.0
        prefer_required = True
        while not self._stop.is_set():
            if not self._session_matches(session_id, session_generation):
                return
            now = self._clock()
            # The clock is injectable host code and may synchronously trigger
            # lifecycle changes. Do not let a stale socket perform any retry
            # work after that callback replaces the active session.
            if not self._session_matches(session_id, session_generation):
                return
            self._retry_pending_connection_history(now)
            if now >= next_notification_retry:
                retried_notifications = self._retry_pending_notification_admissions(
                    session_id=session_id, session_generation=session_generation,
                )
                # Admission callbacks are host code and may synchronously
                # replace the session. Do not let this reader proceed to socket
                # I/O or recovery scheduling after that handoff.
                if not self._session_matches(session_id, session_generation):
                    return
                with self._notification_lock:
                    pending_notifications = len(self._notification_pending_admissions)
                if pending_notifications and retried_notifications <= 0:
                    notification_retry_delay = min(30.0, notification_retry_delay * 2.0)
                else:
                    notification_retry_delay = 1.0
                # The loop timestamp is already monotonic and validated by
                # the scheduler; avoid a second clock read after callback work.
                next_notification_retry = now + notification_retry_delay
            # Retry callbacks above are application/host work and can block.
            # Re-sample immediately before socket I/O so time spent in those
            # callbacks cannot carry an expired session into another read.
            if not self._session_matches(session_id, session_generation):
                return
            read_started_at = self._clock()
            if not self._session_matches(session_id, session_generation):
                return
            if read_started_at - self._last_activity >= self._keepalive_timeout:
                raise TwitchEventSubTransientError("Twitch EventSub keepalive deadline expired.")
            frame = self._read_json(sock)
            # Reading may block while a reconnect publishes a new generation.
            # Re-check before admitting the decoded frame to application code.
            if not self._session_matches(session_id, session_generation):
                return
            if frame is not None:
                try:
                    self._handle_frame(
                        frame, expected_session_id=session_id,
                        expected_session_generation=session_generation,
                    )
                except (TwitchEventSubError, KeyError, TypeError, ValueError, AttributeError, OverflowError):
                    # A malformed individual notification is not a broken
                    # WebSocket session. Drop it, record a bounded rejection,
                    # and keep the healthy transport alive for later events.
                    try:
                        rejected_at = self._clock()
                        if (isinstance(rejected_at, bool)
                                or not isinstance(rejected_at, (int, float))
                                or not math.isfinite(rejected_at)):
                            rejected_at = None
                    except Exception:
                        rejected_at = None
                    with self._notification_lock:
                        with self._status_lock:
                            if (self._stop.is_set()
                                    or self._session_id != session_id
                                    or self._session_generation != session_generation):
                                return
                            if rejected_at is not None:
                                self._last_activity = float(rejected_at)
                        self._notification_rejected += 1
                    self._persist_connection_history()
            if not self._session_matches(session_id, session_generation):
                return
            with self._status_lock:
                manual_retry = self._optional_retry_wakeup.is_set()
                if manual_retry:
                    self._optional_retry_wakeup.clear()
            now = self._clock()
            if not self._session_matches(session_id, session_generation):
                return
            required_due = self._required_chat_retry_due(now)
            optional_due = self._optional_subscription_retry_due(now)
            if not (manual_retry or required_due or optional_due or now >= next_retry_check):
                continue
            # One recovery unit per turn prevents a slow contract from starving
            # the other queue. Optional turns process one family at a time.
            selected_queue = ""
            if required_due and optional_due:
                if prefer_required:
                    selected_queue = "required"
                    self._retry_required_chat_subscription(
                        expected_session_id=session_id,
                        expected_session_generation=session_generation,
                    )
                else:
                    selected_queue = "optional"
                    self._schedule_optional_subscription_recovery(
                        session_id=session_id, session_generation=session_generation,
                    )
                prefer_required = not prefer_required
                with self._status_lock:
                    self._retry_scheduler_metrics["alternations"] += 1
            elif required_due:
                selected_queue = "required"
                self._retry_required_chat_subscription(
                    expected_session_id=session_id,
                    expected_session_generation=session_generation,
                )
            elif optional_due or manual_retry:
                selected_queue = "optional"
                self._schedule_optional_subscription_recovery(
                    session_id=session_id, session_generation=session_generation,
                )
            if not self._session_matches(session_id, session_generation):
                return
            if selected_queue == "required":
                with self._status_lock:
                    if (self._session_id != session_id
                            or self._session_generation != session_generation
                            or self._stop.is_set()):
                        return
                    self._retry_scheduler_metrics["required_runs"] += 1
                    self._retry_scheduler_metrics["last_queue"] = "required"
            # Reuse the loop's validated monotonic sample. Recovery callbacks
            # are host/provider code; another clock call here could trigger
            # lifecycle changes or strand the worker on a clock exception.
            next_retry_check = now + 1.0

    def _run(self, on_status=None):
        self._worker_context.on_status = on_status or self.on_status
        import random
        backoff = 1.0
        next_url = EVENTSUB_URL
        self._set_state("connecting")
        while not self._stop.is_set():
            candidate = None
            session_started_at = None
            try:
                candidate = self._connect(next_url)
                if not self._publish_socket(candidate):
                    break
                self._set_state("awaiting_welcome")
                session_id, timeout = self._welcome(candidate)
                if self._stop.is_set():
                    break
                # Both fresh sessions and reconnect URLs must finish full
                # subscription reconciliation before the socket is advertised.
                self._set_state("subscribing")
                self._keepalive_timeout = timeout
                with self._status_lock:
                    expected_generation = self._session_generation + 1
                self._subscribe(session_id)
                if self._stop.is_set():
                    break
                if not self._session_is_ready(session_id, expected_generation):
                    raise TwitchEventSubTransientError(
                        "EventSub session did not reach readiness after reconciliation."
                    )
                if not self._set_state(
                        "connected", expected_session_id=session_id,
                        expected_session_generation=expected_generation):
                    raise TwitchEventSubTransientError(
                        "EventSub session ownership changed before connected publication."
                    )
                # A fresh session is now fully reconciled and serving. Clear
                # any prior handoff error so diagnostics reflect current
                # recovery state; retain the cumulative failure counter.
                with self._status_lock:
                    if (self._session_id != session_id
                            or self._session_generation != expected_generation
                            or self._stop.is_set()):
                        raise TwitchEventSubTransientError(
                            "EventSub session ownership changed after reconciliation."
                        )
                    self._last_handoff_error = ""
                session_started_at = self._clock()
                if not self._session_matches(session_id, expected_generation):
                    raise TwitchEventSubTransientError(
                        "EventSub session ownership changed before serving."
                    )
                next_url = EVENTSUB_URL
                self._serve(
                    candidate, expected_session_id=session_id,
                    expected_session_generation=expected_generation,
                )
                # A peer-initiated clean close can return normally rather than
                # raising a transport exception. Treat a genuinely stable
                # session the same as a stable session that later errors.
                if session_started_at is not None:
                    if self._clock() - session_started_at >= 30.0:
                        self._set_state(
                            "reconnecting", "EventSub session closed; reconnecting.",
                        )
                        backoff = 1.0
                    elif not self._stop.is_set():
                        # A short clean close is still a failed session. Apply
                        # backoff here too; otherwise normal peer closes can
                        # create a tight reconnect loop without raising.
                        self._set_state("reconnecting", "EventSub session closed; reconnecting.")
                        self._wait(min(30.0, backoff) + random.random() * 0.25)
                        backoff = min(30.0, backoff * 2)
            except _ReconnectRequested as reconnect:
                # A reconnect signal can race with stop() after _serve exits.
                # Do not open a replacement transport once shutdown is visible.
                if self._stop.is_set():
                    break
                self._set_state("reconnecting")
                replacement = None
                try:
                    replacement = self._connect(reconnect.url)
                    # Publication and stop's socket capture share a lock: a
                    # late connect can never publish after shutdown captured
                    # the previous socket.
                    if not self._publish_socket(replacement):
                        break
                    new_id, timeout = self._welcome(replacement, old_socket=candidate, deadline_seconds=24.0)
                    if self._stop.is_set():
                        break
                    # Twitch transfers the existing subscription set to the
                    # reconnect target. Adopt its new session identity without
                    # issuing duplicate subscription API requests during the
                    # 30-second handoff grace window.
                    expected_generation = self._adopt_reconnected_session(new_id)
                    if expected_generation is None or self._stop.is_set():
                        break
                    if not self._session_is_ready(new_id, expected_generation):
                        raise TwitchEventSubTransientError(
                            "EventSub handoff session did not reach readiness after reconciliation."
                        )
                    old = candidate
                    candidate = replacement
                    replacement = None
                    # _subscribe() already published the new session ID and
                    # generation atomically with its readiness transition.
                    self._keepalive_timeout = timeout
                    # Retire through the shared close fence. If stop() has
                    # already started closing this socket, it observes that
                    # in-flight attempt and does not issue a duplicate close.
                    self._retire_socket(old)
                    if not self._set_state(
                            "connected", expected_session_id=new_id,
                            expected_session_generation=expected_generation):
                        raise TwitchEventSubTransientError(
                            "EventSub handoff ownership changed before connected publication."
                        )
                    with self._status_lock:
                        if (self._session_id != new_id
                                or self._session_generation != expected_generation
                                or self._stop.is_set()):
                            raise TwitchEventSubTransientError(
                                "EventSub handoff ownership changed after reconciliation."
                            )
                        self._last_handoff_error = ""
                    session_started_at = self._clock()
                    if not self._session_matches(new_id, expected_generation):
                        raise TwitchEventSubTransientError(
                            "EventSub handoff ownership changed before serving."
                        )
                    next_url = EVENTSUB_URL
                    self._serve(
                        candidate, expected_session_id=new_id,
                        expected_session_generation=expected_generation,
                    )
                    # A peer-initiated clean close can return normally rather than
                    # raising a transport exception. Treat a genuinely stable
                    # session the same as a stable session that later errors.
                    if session_started_at is not None:
                        if self._clock() - session_started_at >= 30.0:
                            self._set_state(
                                "reconnecting", "EventSub handoff session closed; reconnecting.",
                            )
                            backoff = 1.0
                        elif not self._stop.is_set():
                            self._set_state("reconnecting", "EventSub handoff session closed; reconnecting.")
                            self._wait(min(30.0, backoff) + random.random() * 0.25)
                            backoff = min(30.0, backoff * 2)
                except _ReconnectRequested as reconnect_again:
                    # A replacement session can itself request another
                    # handoff. Carry its URL into the outer worker loop rather
                    # than treating the protocol signal as a failed welcome.
                    # Repeated handoff requests must still be rate-limited:
                    # otherwise a server repeatedly retiring replacement
                    # sessions can spin through connect/welcome cycles without
                    # ever reaching the normal transport-failure backoff.
                    if not self._stop.is_set():
                        self._set_state("reconnecting")
                        if self._session_stable_for_backoff(session_started_at):
                            backoff = 1.0
                        self._wait(min(30.0, backoff) + random.random() * 0.25)
                        backoff = min(30.0, backoff * 2)
                        next_url = reconnect_again.url
                except TwitchEventSubAuthenticationError:
                    if not self._stop.is_set():
                        self._set_state("authorization_error")
                        self._request_stop()
                except Exception as exc:
                    # Keep only the exception class: provider text may contain
                    # credentials or other sensitive response details.
                    with self._status_lock:
                        self._last_handoff_error = type(exc).__name__[:80]
                        self._handoff_failure_count += 1
                    # A failed handoff must not escape the worker thread. Drop
                    # the old session and fall back to a fresh session URL.
                    # This restores transport availability, not lost events.
                    if not self._stop.is_set():
                        self._set_state("reconnecting", "EventSub handoff failed: " + type(exc).__name__[:80])
                        if self._session_stable_for_backoff(session_started_at):
                            backoff = 1.0
                        next_url = EVENTSUB_URL
                        self._wait(min(30.0, backoff) + random.random() * 0.25)
                        backoff = min(30.0, backoff * 2)
                except BaseException as exc:
                    # Fatal failures from injected socket/session integrations
                    # are still isolated to this attempt. Never expose their
                    # text in status diagnostics or strand the worker.
                    with self._status_lock:
                        self._last_handoff_error = type(exc).__name__[:80]
                        self._handoff_failure_count += 1
                    if not self._stop.is_set():
                        self._set_state("reconnecting", "EventSub handoff integration failed.")
                        if self._session_stable_for_backoff(session_started_at):
                            backoff = 1.0
                        next_url = EVENTSUB_URL
                        self._wait(min(30.0, backoff) + random.random() * 0.25)
                        backoff = min(30.0, backoff * 2)
                finally:
                    if replacement is not None:
                        self._retire_socket(replacement)
            except TwitchEventSubAuthenticationError:
                if not self._stop.is_set():
                    self._set_state("authorization_error")
                    self._request_stop()
            except Exception as exc:
                if not self._stop.is_set():
                    # Preserve a safe diagnostic category and the source frame
                    # for the dashboard. Never expose exception messages, which
                    # may contain provider response data, URLs, or credentials.
                    import traceback
                    frames = traceback.extract_tb(exc.__traceback__)
                    origin = frames[-1] if frames else None
                    location = (
                        f" at {Path(origin.filename).name}:{origin.lineno} ({origin.name})"
                        if origin is not None else ""
                    )
                    safe_diagnostic = getattr(exc, "safe_diagnostic", "")
                    if (not isinstance(safe_diagnostic, str)
                            or len(safe_diagnostic) > 32
                            or not safe_diagnostic.replace("_", "").isalnum()):
                        safe_diagnostic = ""
                    diagnostic_suffix = (
                        f" [{safe_diagnostic}]" if safe_diagnostic else ""
                    )
                    self._set_state(
                        "reconnecting",
                        "EventSub connection attempt failed: "
                        + type(exc).__name__[:80] + location[:120]
                        + diagnostic_suffix,
                    )
                    # A reconnect URL is a one-shot handoff target. If its
                    # connection or welcome fails, retry from Twitch's fresh
                    # EventSub endpoint rather than reusing an expired URL.
                    next_url = EVENTSUB_URL
                    if self._session_stable_for_backoff(session_started_at):
                        backoff = 1.0
                    self._wait(min(30.0, backoff) + random.random() * 0.25)
                    backoff = min(30.0, backoff * 2)
            except BaseException:
                # Socket factories and provider integrations may raise fatal
                # exceptions. Contain them at the worker boundary, report only
                # a fixed safe diagnostic and retry through normal backoff.
                if not self._stop.is_set():
                    self._set_state("reconnecting", "EventSub transport integration failed.")
                    next_url = EVENTSUB_URL
                    if self._session_stable_for_backoff(session_started_at):
                        backoff = 1.0
                    self._wait(min(30.0, backoff) + random.random() * 0.25)
                    backoff = min(30.0, backoff * 2)
            finally:
                if candidate is not None:
                    self._retire_socket(candidate)
        # Preserve terminal authorization states for diagnostics. A plain
        # stopped state would hide why the worker exited and could make a
        # revoked connection look like an ordinary user shutdown. Likewise,
        # the worker exiting is not equivalent to completed shutdown while
        # socket-close workers or owned sockets still need cleanup.
        if self.state not in {"authorization_revoked", "authorization_error"}:
            with self._socket_lock:
                cleanup_pending = bool(self._sockets) or any(
                    worker.is_alive() for worker in self._pending_socket_closes
                )
            with self._status_lock:
                optional_worker = self._optional_recovery_thread
                optional_recovery_pending = (
                    optional_worker is not None
                    and optional_worker is not threading.current_thread()
                    and optional_worker.is_alive()
                )
            cleanup_pending = cleanup_pending or optional_recovery_pending
            if self._stop.is_set() and cleanup_pending:
                self._set_state(
                    "stopping",
                    "EventSub worker exited; socket cleanup is still pending.",
                )
            else:
                self._set_state("stopped")


class _ReconnectRequested(Exception):
    def __init__(self, url):
        self.url = url

# Explicit reverse index for EventSub revocations. Required chat is intentionally
# absent: its revocation is handled by the required-subscription recovery path.
EVENTSUB_REVOCATION_FAMILY_BY_TYPE = {
    CHAT_NOTIFICATION_TYPE: "chat_notifications",
    FOLLOW_EVENT_TYPE: "follows",
    RAID_EVENT_TYPE: "raids",
    **{event_type: "stream_lifecycle" for event_type in STREAM_EVENT_TYPES},
    REWARD_REDEMPTION_TYPE: "reward_redemptions",
    REWARD_REDEMPTION_UPDATE_TYPE: "reward_redemptions",
    **{event_type: "channel_subscriptions" for event_type in SUBSCRIPTION_EVENT_TYPES},
    **{event_type: "automod_messages" for event_type in AUTOMOD_MESSAGE_EVENT_TYPES},
    **{event_type: "moderation" for event_type in BAN_EVENT_TYPES},
    AD_BREAK_BEGIN_TYPE: "ad_breaks",
    **{event_type: "moderator_roles" for event_type in MODERATOR_ROLE_EVENT_TYPES},
    **{event_type: "vips" for event_type in VIP_EVENT_TYPES},
    **{event_type: "shield_mode" for event_type in SHIELD_MODE_EVENT_TYPES},
    **{event_type: "suspicious_users" for event_type in SUSPICIOUS_USER_EVENT_TYPES},
    **{event_type: "unban_requests" for event_type in UNBAN_REQUEST_EVENT_TYPES},
    **{event_type: "warnings" for event_type in WARNING_EVENT_TYPES},
    **{event_type: "chat_clears" for event_type in CHAT_CLEAR_EVENT_TYPES},
    CHAT_MESSAGE_DELETE_TYPE: "chat_message_delete",
    **{event_type: "chat_message_moderation" for event_type in CHAT_MESSAGE_MODERATION_EVENT_TYPES},
    CHAT_SETTINGS_UPDATE_TYPE: "chat_settings",
    **{event_type: "shared_chat" for event_type in SHARED_CHAT_EVENT_TYPES},
    **{event_type: "guest_star" for event_type in GUEST_STAR_EVENT_TYPES},
    **{event_type: "shoutouts" for event_type in SHOUTOUT_EVENT_TYPES},
    CHANNEL_UPDATE_TYPE: "channel_updates",
    **{event_type: "charity" for event_type in CHARITY_EVENT_TYPES},
    **{event_type: "goals" for event_type in GOAL_EVENT_TYPES},
    **{event_type: "predictions" for event_type in PREDICTION_EVENT_TYPES},
    **{event_type: "polls" for event_type in POLL_EVENT_TYPES},
    CHEER_EVENT_TYPE: "cheers",
    **{event_type: "hype_train" for event_type in HYPE_TRAIN_EVENT_TYPES},
}

