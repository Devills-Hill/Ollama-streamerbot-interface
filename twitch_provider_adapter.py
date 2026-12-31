"""Native Twitch provider adapter composing EventSub input and Helix chat output."""
from __future__ import annotations
from pathlib import Path

from datetime import datetime, timedelta
from typing import Callable
from itertools import islice
import re
import copy
import hashlib
import json
import math
import threading
import time
from urllib.parse import urlencode, urlsplit

import requests

from provider_contracts import (Capability, DeliveryResult, EventAdmissionOutcome, NormalizedEvent, OutboundMessage,
                                ProviderIdentity, ProviderLifecycleState, ProviderResourceIdentity,
                                ViewerIdentity)
from twitch_chat_sender import TwitchChatSender
from twitch_eventsub import (TwitchEventSubSubscriptionClient, TwitchEventSubWebSocketClient,
                             STREAM_EVENT_TYPES, STREAM_ONLINE_TYPE, STREAM_OFFLINE_TYPE,
                             AD_BREAK_BEGIN_TYPE, CHEER_EVENT_TYPE, HYPE_TRAIN_EVENT_TYPES, POLL_EVENT_TYPES, PREDICTION_EVENT_TYPES, GOAL_EVENT_TYPES, CHARITY_EVENT_TYPES, CHANNEL_UPDATE_TYPE, STREAM_MARKER_TYPE, SHOUTOUT_EVENT_TYPES, SHARED_CHAT_EVENT_TYPES, CHAT_SETTINGS_UPDATE_TYPE, MODERATOR_ROLE_EVENT_TYPES, VIP_EVENT_TYPES, SHIELD_MODE_EVENT_TYPES, SUSPICIOUS_USER_EVENT_TYPES, UNBAN_REQUEST_EVENT_TYPES, WARNING_EVENT_TYPES, CHAT_CLEAR_EVENT_TYPES, CHAT_MESSAGE_DELETE_TYPE)
from twitch_user_oauth import TwitchUserOAuthClient, TwitchUserOAuthTransientError
from twitch_credentials import read_twitch_credentials
from twitch_moderation import TwitchModerationClient, MODERATION_SCOPE
from twitch_http import read_bounded_json
from twitch_redemption_status import TwitchRedemptionStatusStore

SUBSCRIPTIONS_URL = "https://api.twitch.tv/helix/subscriptions"
FOLLOWERS_URL = "https://api.twitch.tv/helix/channels/followers"


_RFC3339_TIMESTAMP_RE = re.compile(
    r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})$"
)


def _valid_twitch_reward_id(value: object) -> bool:
    """Accept canonical Twitch custom reward UUIDs and legacy numeric IDs."""
    return isinstance(value, str) and (
        re.fullmatch(r"[0-9]{1,64}", value) is not None
        or re.fullmatch(
            r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[1-8][0-9a-fA-F]{3}-[89abAB][0-9a-fA-F]{3}-[0-9a-fA-F]{12}",
            value,
        ) is not None
    )


def _validate_twitch_rfc3339_timestamp(value: object, *, field: str) -> None:
    """Reject ambiguous/non-RFC3339 timestamps at the native Twitch boundary."""
    if not isinstance(value, str) or not _RFC3339_TIMESTAMP_RE.fullmatch(value):
        raise ValueError(f"Normalized Twitch {field} timestamp is invalid.")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        raise ValueError(f"Normalized Twitch {field} timestamp is invalid.") from None
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError(f"Normalized Twitch {field} timestamp must include a timezone.")


def _twitch_resource_key(account_id: str, resource_type: str, resource_id: str) -> str:
    """Return a canonical provider-neutral key for a Twitch-owned resource."""
    return ProviderResourceIdentity(
        provider="twitch", platform="twitch", account_id=account_id,
        resource_type=resource_type, resource_id=resource_id,
    ).key


def _runtime_actor_identity(event: NormalizedEvent, expected_user_id: str) -> dict | None:
    """Expose stable actor identity only when event and payload identities agree."""
    identity = event.actor_identity
    if identity is None or identity.user_id != expected_user_id:
        return None
    return {
        "provider": identity.provider,
        "platform": identity.platform,
        "account_id": identity.account_id,
        "actor_id": identity.user_id,
        "key": identity.key,
    }


def _runtime_notice_participant(
    event: NormalizedEvent, notice_data: dict, role: str,
) -> dict | None:
    """Map a notice recipient/gifter without treating display names as identity."""
    anonymous_key = f"{role}_is_anonymous"
    anonymous = notice_data.get(anonymous_key, False)
    if not isinstance(anonymous, bool):
        raise ValueError(f"Normalized Twitch {role} identity has an invalid anonymous flag.")
    if role == "gifter" and anonymous:
        return None
    id_key, login_key, name_key = (
        f"{role}_user_id", f"{role}_user_login", f"{role}_user_name"
    )
    user_id = notice_data.get(id_key)
    login = notice_data.get(login_key)
    display_name = notice_data.get(name_key)
    supplied = any(key in notice_data for key in (id_key, login_key, name_key))
    if user_id is None:
        if supplied:
            raise ValueError(f"Normalized Twitch {role} identity is missing its user ID.")
        return None
    if (not isinstance(user_id, str) or not user_id.strip() or len(user_id) > 32
            or any(ord(char) < 33 or ord(char) == 127 for char in user_id)):
        raise ValueError(f"Normalized Twitch {role} identity has an invalid user ID.")
    for key, value in ((login_key, login), (name_key, display_name)):
        if value is not None and (
                not isinstance(value, str) or not value.strip() or len(value) > 100
                or any(ord(char) < 32 or ord(char) == 127 for char in value)):
            raise ValueError(f"Normalized Twitch {role} identity has an invalid {key}.")
    identity = ViewerIdentity(
        provider="twitch", platform="twitch", account_id=event.account_id or event.channel_id,
        user_id=user_id, login=login, display_name=display_name,
    )
    return {
        "userId": user_id, "userLogin": login, "userName": display_name,
        "identity": {
            "provider": identity.provider, "platform": identity.platform,
            "account_id": identity.account_id, "actor_id": identity.user_id,
            "key": identity.key,
        },
    }


def _normalized_twitch_event_to_runtime(event: NormalizedEvent) -> dict:
    """Map reviewed Twitch chat and lifecycle contracts into the runtime event envelope."""
    if not isinstance(event, NormalizedEvent):
        raise TypeError("event must be a NormalizedEvent.")
    if event.provider != "twitch" or event.platform != "twitch":
        raise ValueError("Only normalized Twitch events are supported.")
    if not isinstance(event.channel_id, str) or not event.channel_id.strip():
        raise ValueError("Normalized Twitch events require a broadcaster channel identity.")
    if event.account_id is not None and event.account_id != event.channel_id:
        raise ValueError("Normalized Twitch event account does not match its broadcaster channel.")
    if event.event_type in {"automod.message.hold", "automod.message.update"}:
        data = event.data
        message = data.get("message")
        required_identity = ("user_id", "moderator_user_id", "message_id")
        optional_identity = ("user_login", "user_name", "moderator_user_login",
                             "moderator_user_name", "broadcaster_user_login",
                             "broadcaster_user_name")
        if (data.get("broadcaster_user_id") != event.channel_id
                or any(not isinstance(data.get(key), str) or not data[key].strip()
                       for key in required_identity)
                or not isinstance(message, dict)
                or not isinstance(message.get("text"), str) or not message["text"].strip()
                or any(data.get(key) is not None and
                       (not isinstance(data.get(key), str) or not data[key].strip())
                       for key in optional_identity)):
            raise ValueError("Normalized Twitch AutoMod event has incomplete message or participant identity.")
        held = event.event_type == "automod.message.hold"
        if held:
            level, category, held_at = data.get("level"), data.get("category"), data.get("held_at")
            if (isinstance(level, bool) or not isinstance(level, int)
                    or not 0 <= level <= 4 or not isinstance(category, str)
                    or not category.strip() or not isinstance(held_at, str) or not held_at.strip()):
                raise ValueError("Normalized Twitch AutoMod hold details are incomplete.")
            _validate_twitch_rfc3339_timestamp(held_at, field="AutoMod hold")
        else:
            status = data.get("status")
            if type(status) is not str or status not in {"approved", "denied"}:
                raise ValueError("Normalized Twitch AutoMod decision is invalid.")
        return {
            "timestamp": event.occurred_at, "source": "Twitch",
            "type": "AutoModMessageHeld" if held else "AutoModMessageModerationUpdated",
            "delivery_id": event.delivery_id,
            "data": {
                "actor_id": event.actor_id,
                "user": {"userId": data["user_id"], "userLogin": data.get("user_login"),
                         "userName": data.get("user_name")},
                "moderator": {"userId": data["moderator_user_id"],
                              "userLogin": data.get("moderator_user_login"),
                              "userName": data.get("moderator_user_name")},
                "broadcaster": {"userId": event.channel_id,
                                "userLogin": data.get("broadcaster_user_login"),
                                "userName": data.get("broadcaster_user_name")},
                "messageId": data.get("message_id"), "message": data["message"],
                "level": data.get("level"), "category": data.get("category"),
                "heldAt": data.get("held_at"), "status": data.get("status"),
                "meta": {"provider": "twitch", "delivery_id": event.delivery_id,
                         "channel_id": event.channel_id, "account_id": event.account_id},
            },
        }
    if event.event_type in {"channel.chat.user_message_hold", "channel.chat.user_message_update"}:
        data = event.data
        message = data.get("message")
        required_identity = ("user_id", "user_login", "user_name",
                             "broadcaster_user_login", "broadcaster_user_name", "message_id")
        if (data.get("broadcaster_user_id") != event.channel_id
                or any(not isinstance(data.get(key), str) or not data[key].strip()
                       for key in required_identity)
                or not isinstance(message, dict)
                or not isinstance(message.get("text"), str)):
            raise ValueError("Normalized Twitch held-message event has incomplete message or participant identity.")
        is_update = event.event_type == "channel.chat.user_message_update"
        if is_update and (not isinstance(data.get("status"), str)
                or data["status"] not in {"approved", "denied"}):
            raise ValueError("Normalized Twitch held-message moderation status is invalid.")
        return {"timestamp": event.occurred_at, "source": "Twitch",
            "type": "ChatMessageHeld" if not is_update else "ChatMessageModerationUpdated",
            "delivery_id": event.delivery_id, "data": {
                "actor_id": event.actor_id,
                "user": {"userId": data["user_id"], "userLogin": data["user_login"], "userName": data["user_name"]},
                "messageId": data["message_id"], "message": message,
                "status": data.get("status"),
                "broadcaster": {"userId": event.channel_id, "userLogin": data["broadcaster_user_login"],
                                "userName": data["broadcaster_user_name"]},
                "meta": {"provider": "twitch", "delivery_id": event.delivery_id,
                         "channel_id": event.channel_id, "account_id": event.account_id}}}
    if event.event_type == "channel.chat.notification":
        data = event.data
        anonymous = data.get("chatter_is_anonymous")
        badges = data.get("badges", [])
        notice_data = data.get("notice_data", {})
        message = data.get("message")
        if (data.get("broadcaster_user_id") != event.channel_id
                or any(not isinstance(data.get(key), str) or not data[key].strip()
                       for key in ("broadcaster_user_login", "broadcaster_user_name", "notice_type"))
                or not isinstance(data.get("system_message"), str)
                or not isinstance(anonymous, bool)
                or not isinstance(badges, list)
                or any(not isinstance(badge, dict) for badge in badges)
                or not isinstance(notice_data, dict)
                or (message is not None and not isinstance(message, dict))):
            raise ValueError("Normalized Twitch chat notice is incomplete or malformed.")
        if not anonymous and any(
                not isinstance(data.get(key), str) or not data[key].strip()
                for key in ("chatter_user_id", "chatter_user_login", "chatter_user_name")):
            raise ValueError("Normalized Twitch chat notice has incomplete chatter identity.")
        chatter_user_id = data.get("chatter_user_id")
        if (not anonymous and event.actor_id is not None
                and event.actor_id != chatter_user_id):
            raise ValueError(
                "Normalized Twitch chat notice actor does not match the chatter identity."
            )
        if not anonymous:
            for key in ("chatter_user_id", "chatter_user_login", "chatter_user_name"):
                value = data[key]
                if (len(value) > (32 if key.endswith("_id") else 100)
                        or any(ord(char) < 32 or ord(char) == 127 for char in value)):
                    raise ValueError(
                        f"Normalized Twitch chat notice has an invalid {key}."
                    )
        source_id = data.get("source_broadcaster_user_id")
        if source_id is not None and any(
                not isinstance(data.get(key), str) or not data[key].strip()
                for key in ("source_broadcaster_user_login", "source_broadcaster_user_name")):
            raise ValueError("Normalized Twitch chat notice has incomplete source broadcaster identity.")
        normalized_badges = []
        if len(badges) > 100:
            raise ValueError("Normalized Twitch chat notice has too many badges.")
        for badge in badges:
            if (not isinstance(badge.get("set_id"), str)
                    or not badge["set_id"].strip() or len(badge["set_id"]) > 64
                    or not isinstance(badge.get("id"), str)
                    or not badge["id"].strip() or len(badge["id"]) > 64
                    or not isinstance(badge.get("info", ""), str)
                    or len(badge.get("info", "")) > 256):
                raise ValueError("Normalized Twitch chat notice has invalid badge metadata.")
            normalized_badges.append({
                "set_id": badge["set_id"], "id": badge["id"],
                "info": badge.get("info", ""),
            })
        color = data.get("color")
        if (color is not None and (not isinstance(color, str) or len(color) > 16
                or (color and (len(color) != 7 or not color.startswith("#")
                    or any(char not in "0123456789abcdefABCDEF" for char in color[1:]))))):
            raise ValueError("Normalized Twitch chat notice has invalid chatter color.")
        chatter = {
            "userId": data.get("chatter_user_id"),
            "userLogin": data.get("chatter_user_login"),
            "userName": data.get("chatter_user_name"),
            "isAnonymous": data.get("chatter_is_anonymous"),
            "badges": normalized_badges,
            "color": color,
        }
        chatter_identity = _runtime_actor_identity(event, data.get("chatter_user_id"))
        if chatter_identity is not None:
            chatter["identity"] = chatter_identity
        runtime_notice_data = copy.deepcopy(notice_data)
        # Keep subscription-specific fields in a stable, discoverable namespace
        # while retaining the provider's original notice_data keys unchanged.
        subscription_notice_types = {
            "sub", "resub", "sub_gift", "community_sub_gift",
            "gift_paid_upgrade", "prime_paid_upgrade",
            "shared_chat_sub", "shared_chat_resub", "shared_chat_sub_gift",
            "shared_chat_community_sub_gift", "shared_chat_gift_paid_upgrade",
            "shared_chat_prime_paid_upgrade",
        }
        notice_type = data.get("notice_type")
        normalized_notice_type = notice_type.casefold() if isinstance(notice_type, str) else None
        subscription_notice_data = notice_data
        upgrade_metadata = None
        nested_notice_metadata = None
        nested_notice_key = None
        if normalized_notice_type in subscription_notice_types and normalized_notice_type.startswith("shared_chat_"):
            nested_notice_key = normalized_notice_type
            nested_notice_metadata = notice_data.get(nested_notice_key)
            if not isinstance(nested_notice_metadata, dict):
                raise ValueError(
                    "Normalized Twitch shared-chat subscription notice metadata is invalid."
                )
            subscription_notice_data = dict(notice_data)
            for key, value in nested_notice_metadata.items():
                if key in subscription_notice_data and subscription_notice_data[key] != value:
                    raise ValueError(
                        f"Normalized Twitch shared-chat subscription has conflicting {key} metadata."
                    )
                subscription_notice_data[key] = value
                if key in runtime_notice_data and runtime_notice_data[key] != value:
                    raise ValueError(
                        f"Normalized Twitch shared-chat runtime has conflicting {key} metadata."
                    )
                runtime_notice_data[key] = value
        pay_it_forward_notice_types = {
            "pay_it_forward", "community_pay_it_forward", "shared_chat_pay_it_forward",
        }
        pay_it_forward_metadata = None
        if normalized_notice_type in pay_it_forward_notice_types:
            nested_notice_key = normalized_notice_type
            pay_it_forward_metadata = notice_data.get(nested_notice_key)
            if not isinstance(pay_it_forward_metadata, dict):
                raise ValueError("Normalized Twitch pay-it-forward metadata is invalid.")
            if nested_notice_key:
                for key, value in pay_it_forward_metadata.items():
                    if key in runtime_notice_data and runtime_notice_data[key] != value:
                        raise ValueError(
                            f"Normalized Twitch pay-it-forward metadata has conflicting {key}."
                        )
                    runtime_notice_data[key] = value
            anonymous_gifter = pay_it_forward_metadata.get("gifter_is_anonymous")
            if not isinstance(anonymous_gifter, bool):
                raise ValueError("Normalized Twitch pay-it-forward gifter anonymity is invalid.")
            gifter_fields = ("gifter_user_id", "gifter_user_login", "gifter_user_name")
            if anonymous_gifter:
                if any(pay_it_forward_metadata.get(key) is not None for key in gifter_fields):
                    raise ValueError("Anonymous Twitch pay-it-forward cannot expose gifter identity.")
                for key in gifter_fields:
                    runtime_notice_data.pop(key, None)
            elif any(
                not isinstance(pay_it_forward_metadata.get(key), str)
                or not pay_it_forward_metadata[key].strip()
                for key in gifter_fields
            ):
                raise ValueError("Twitch pay-it-forward notice is missing gifter identity.")
            else:
                for key in gifter_fields:
                    value = pay_it_forward_metadata[key]
                    if key in runtime_notice_data and runtime_notice_data[key] != value:
                        raise ValueError(
                            f"Normalized Twitch pay-it-forward metadata has conflicting {key}."
                        )
                    runtime_notice_data[key] = value
        if normalized_notice_type in {
                "gift_paid_upgrade", "shared_chat_gift_paid_upgrade"}:
            upgrade_metadata = nested_notice_metadata if nested_notice_metadata is not None else notice_data.get(
                "gift_paid_upgrade"
            )
        elif normalized_notice_type in {
                "prime_paid_upgrade", "shared_chat_prime_paid_upgrade"}:
            upgrade_metadata = nested_notice_metadata if nested_notice_metadata is not None else notice_data.get(
                "prime_paid_upgrade"
            )
        upgrade_notice_types = {
            "gift_paid_upgrade", "shared_chat_gift_paid_upgrade",
            "prime_paid_upgrade", "shared_chat_prime_paid_upgrade",
        }
        if normalized_notice_type in upgrade_notice_types:
            if not isinstance(upgrade_metadata, dict):
                raise ValueError("Normalized Twitch subscription upgrade metadata is invalid.")
            if normalized_notice_type in {
                    "gift_paid_upgrade", "shared_chat_gift_paid_upgrade"}:
                anonymous = upgrade_metadata.get("gifter_is_anonymous")
                if not isinstance(anonymous, bool):
                    raise ValueError(
                        "Normalized Twitch gift upgrade has invalid gifter anonymity metadata."
                    )
                identity_fields = (
                    "gifter_user_id", "gifter_user_login", "gifter_user_name",
                )
                if anonymous:
                    if any(upgrade_metadata.get(key) is not None for key in identity_fields):
                        raise ValueError(
                            "Anonymous Twitch gift upgrade cannot expose gifter identity."
                        )
                elif any(
                        not isinstance(upgrade_metadata.get(key), str)
                        or not upgrade_metadata[key].strip()
                        for key in identity_fields):
                    raise ValueError(
                        "Named Twitch gift upgrade is missing valid gifter identity."
                    )
            elif (
                    not isinstance(upgrade_metadata.get("sub_tier"), str)
                    or upgrade_metadata["sub_tier"] not in {"1000", "2000", "3000"}):
                raise ValueError("Normalized Twitch Prime upgrade has invalid sub_tier.")
        if upgrade_metadata is not None:
            if nested_notice_metadata is None:
                subscription_notice_data = dict(notice_data)
            for key, value in upgrade_metadata.items():
                if key in subscription_notice_data and subscription_notice_data[key] != value:
                    raise ValueError(
                        f"Normalized Twitch subscription upgrade has conflicting {key} metadata."
                    )
                subscription_notice_data[key] = value
        if normalized_notice_type in subscription_notice_types:
            subscription_details = {}
            integer_fields = {
                "cumulative_months", "streak_months", "gift_months",
                "mass_gift_count", "sender_count", "total",
            }
            for key in (
                "sub_tier", "cumulative_months", "streak_months", "gift_months",
                "mass_gift_count", "sender_count", "total", "is_prime",
                "gifter_is_anonymous",
            ):
                if key not in subscription_notice_data:
                    continue
                value = subscription_notice_data[key]
                if key in integer_fields and (
                    isinstance(value, bool) or not isinstance(value, int) or value < 0
                ):
                    raise ValueError(
                        f"Normalized Twitch subscription notice has invalid {key}."
                    )
                if key in {"is_prime", "gifter_is_anonymous"} and not isinstance(value, bool):
                    raise ValueError(
                        f"Normalized Twitch subscription notice has invalid {key}."
                    )
                if key == "sub_tier" and (
                        not isinstance(value, str) or value not in {"1000", "2000", "3000"}
                ):
                    raise ValueError(
                        "Normalized Twitch subscription notice has invalid sub_tier."
                    )
                subscription_details[key] = value
            subscription_details["notice_type"] = normalized_notice_type
            subscription_details["event_type"] = "channel.chat.notification"
            subscription_details["is_upgrade"] = normalized_notice_type in {
                "gift_paid_upgrade", "prime_paid_upgrade",
                "shared_chat_gift_paid_upgrade", "shared_chat_prime_paid_upgrade",
            }
            subscription_details["is_gift"] = normalized_notice_type in {
                "sub_gift", "community_sub_gift",
                "shared_chat_sub_gift", "shared_chat_community_sub_gift",
            }
            if normalized_notice_type in {"gift_paid_upgrade", "shared_chat_gift_paid_upgrade"}:
                subscription_details["upgrade_type"] = "paid"
            elif normalized_notice_type in {"prime_paid_upgrade", "shared_chat_prime_paid_upgrade"}:
                subscription_details["upgrade_type"] = "prime"
            if subscription_details["is_gift"]:
                subscription_details["is_gift"] = True
            if subscription_details:
                runtime_notice_data["subscription"] = subscription_details
        if upgrade_metadata is not None:
            # Expose the upgrade's gifter/plan details at the same normalized
            # level consumed by participant mapping, while retaining the
            # original nested EventSub object under its notice-type key.
            for key in (
                "gifter_is_anonymous", "gifter_user_id", "gifter_user_login",
                "gifter_user_name", "sub_tier",
            ):
                if key in upgrade_metadata:
                    runtime_notice_data[key] = upgrade_metadata[key]
        if runtime_notice_data.get("gifter_is_anonymous") is True:
            for key in ("gifter_user_id", "gifter_user_login", "gifter_user_name"):
                runtime_notice_data.pop(key, None)
        for role in ("recipient", "gifter", "subscriber"):
            participant = _runtime_notice_participant(event, runtime_notice_data, role)
            if participant is not None:
                runtime_notice_data[role] = participant
        if normalized_notice_type in subscription_notice_types:
            recipient = runtime_notice_data.get("recipient")
            subscriber = runtime_notice_data.get("subscriber")
            if recipient is not None and subscriber is not None:
                # Both names describe the subscriber. Reject conflicting
                # aliases rather than silently choosing one identity.
                for field in ("userId", "userLogin", "userName"):
                    left, right = recipient.get(field), subscriber.get(field)
                    if left is not None and right is not None and (
                            (left != right if field == "userId" else
                             left.casefold() != right.casefold())
                            if isinstance(left, str) and isinstance(right, str)
                            else left != right):
                        raise ValueError(
                            "Twitch subscription recipient and subscriber identities conflict."
                        )
                runtime_notice_data["subscriber"] = copy.deepcopy(recipient)
            elif recipient is not None:
                runtime_notice_data["subscriber"] = copy.deepcopy(recipient)
            elif subscriber is not None:
                runtime_notice_data["recipient"] = copy.deepcopy(subscriber)
            elif normalized_notice_type in {
                    "gift_paid_upgrade", "prime_paid_upgrade",
                    "shared_chat_gift_paid_upgrade", "shared_chat_prime_paid_upgrade",
            }:
                # Upgrade notices are emitted by the subscriber. When Twitch
                # omits explicit recipient aliases, the validated chatter is
                # the authoritative subscriber identity.
                if (not isinstance(chatter.get("userId"), str)
                        or not chatter["userId"].strip()
                        or chatter.get("isAnonymous") is True):
                    raise ValueError(
                        "Twitch subscription upgrade notice is missing subscriber identity."
                    )
                runtime_notice_data["subscriber"] = copy.deepcopy(chatter)
                runtime_notice_data["recipient"] = copy.deepcopy(chatter)
        return {"timestamp": event.occurred_at, "source": "Twitch", "type": "ChatNotification",
            "delivery_id": event.delivery_id, "data": {
                "actor_id": event.actor_id,
                "broadcaster": {"userId": event.channel_id, "userLogin": data.get("broadcaster_user_login"),
                                "userName": data.get("broadcaster_user_name")},
                "chatter": chatter,
                "notice_type": data["notice_type"], "system_message": data["system_message"],
                "message": data.get("message"), "message_id": data.get("message_id"),
                "color": data.get("color"), "badges": data.get("badges", []),
                "notice_data": runtime_notice_data,
                "source_broadcaster": {"userId": data.get("source_broadcaster_user_id"),
                    "userLogin": data.get("source_broadcaster_user_login"), "userName": data.get("source_broadcaster_user_name")}
                    if data.get("source_broadcaster_user_id") is not None else None,
                "source_message_id": data.get("source_message_id"), "is_source_only": data.get("is_source_only"),
                "meta": {"provider": "twitch", "delivery_id": event.delivery_id,
                         "channel_id": event.channel_id, "account_id": event.account_id}}}
    if event.event_type == AD_BREAK_BEGIN_TYPE:
        data = dict(event.data)
        if data.get("broadcaster_user_id") != event.channel_id:
            raise ValueError("Normalized Twitch ad-break event has an invalid broadcaster identity.")
        duration = data.get("duration_seconds")
        automatic = data.get("is_automatic")
        started_at = data.get("started_at")
        if (isinstance(duration, bool) or not isinstance(duration, int)
                or not 0 <= duration <= 86400 or not isinstance(automatic, bool)
                or not isinstance(started_at, str) or not started_at.strip()):
            raise ValueError("Normalized Twitch ad-break event is incomplete.")
        requester = {
            "id": data.get("requester_user_id"),
            "login": data.get("requester_user_login"),
            "name": data.get("requester_user_name"),
        }
        requester_identity = _runtime_actor_identity(event, requester.get("id"))
        if requester_identity is not None:
            requester["identity"] = requester_identity
        broadcaster = {
            "id": event.channel_id,
            "login": data.get("broadcaster_user_login"),
            "name": data.get("broadcaster_user_name"),
        }
        return {
            "timestamp": event.occurred_at, "source": "Twitch", "type": "AdBreakStarting",
            "delivery_id": event.delivery_id,
            "data": {
                "lengthSeconds": duration, "isAutomatic": automatic,
                "createdAt": started_at, "requestor": requester,
                "broadcaster": broadcaster,
                "meta": {"provider": "twitch", "delivery_id": event.delivery_id,
                         "channel_id": event.channel_id, "account_id": event.account_id},
            },
        }
    if event.event_type in {"channel.ban", "channel.unban"}:
        data = dict(event.data)
        if data.get("broadcaster_user_id") != event.channel_id:
            raise ValueError("Normalized Twitch moderation event has an invalid broadcaster identity.")
        required = ("user_id", "user_login", "user_name", "moderator_user_id",
                    "moderator_user_login", "moderator_user_name")
        if any(not isinstance(data.get(key), str) or not data[key].strip() for key in required):
            raise ValueError("Normalized Twitch moderation event has incomplete participant identity.")
        for key in ("broadcaster_user_login", "broadcaster_user_name"):
            value = data.get(key)
            if value is not None and (
                    not isinstance(value, str) or not value.strip() or len(value) > 100):
                raise ValueError("Normalized Twitch moderation event has invalid broadcaster identity.")
        is_ban = event.event_type == "channel.ban"
        if is_ban:
            if (not isinstance(data.get("reason"), str)
                    or isinstance(data.get("is_permanent"), bool) is False
                    or ("banned_at" not in data)
                    or (data["is_permanent"] and data.get("ends_at") is not None)
                    or (not data["is_permanent"] and not isinstance(data.get("ends_at"), str))):
                raise ValueError("Normalized Twitch ban event has invalid ban semantics.")
        elif any(data.get(key) is not None
                 for key in ("reason", "is_permanent", "ends_at", "banned_at")):
            raise ValueError("Normalized Twitch unban event contains fabricated ban details.")
        user = {"userId": data["user_id"], "userLogin": data["user_login"], "userName": data["user_name"]}
        moderator = {"userId": data["moderator_user_id"], "userLogin": data["moderator_user_login"], "userName": data["moderator_user_name"]}
        broadcaster = {
            "userId": event.channel_id,
            "userLogin": data.get("broadcaster_user_login"),
            "userName": data.get("broadcaster_user_name"),
        }
        runtime_data = {
            "user": user, "moderator": moderator, "broadcaster": broadcaster,
            "reason": data.get("reason"),
            "is_permanent": data.get("is_permanent"),
            "ends_at": data.get("ends_at"),
            "banned_at": data.get("banned_at"),
            "meta": {"provider": "twitch", "delivery_id": event.delivery_id,
                     "channel_id": event.channel_id, "account_id": event.account_id},
        }
        return {"timestamp": event.occurred_at, "source": "Twitch",
                "type": "Ban" if is_ban else "Unban",
                "delivery_id": event.delivery_id, "data": runtime_data}
    if event.event_type == "channel.follow":
        data = event.data
        if data.get("broadcaster_user_id") != event.channel_id:
            raise ValueError("Normalized Twitch follow event has an invalid broadcaster identity.")
        user_id, login, display = data.get("user_id"), data.get("user_login"), data.get("user_name")
        followed_at = data.get("followed_at")
        if not all(isinstance(value, str) and value.strip() for value in (user_id, login, display)):
            raise ValueError("Normalized Twitch follow event has incomplete follower identity.")
        _validate_twitch_rfc3339_timestamp(followed_at, field="follow")
        return {
            "timestamp": event.occurred_at, "source": "Twitch", "type": "Follow",
            "delivery_id": event.delivery_id,
            "data": {
                "broadcaster": {
                    "userId": event.channel_id,
                    "userLogin": data.get("broadcaster_user_login"),
                    "userName": data.get("broadcaster_user_name"),
                },
                "user": {"userId": user_id, "userLogin": login, "userName": display, **({"identity": _runtime_actor_identity(event, user_id)} if _runtime_actor_identity(event, user_id) is not None else {})},
                "followed_at": followed_at,
                "meta": {"provider": "twitch", "delivery_id": event.delivery_id,
                         "channel_id": event.channel_id, "account_id": event.account_id},
            },
        }
    if event.event_type == STREAM_MARKER_TYPE:
        data = dict(event.data)
        marker_id = data.get("id")
        description = data.get("description")
        position = data.get("position_seconds")
        created_at = data.get("created_at")
        if (
            data.get("broadcaster_user_id") != event.channel_id
            or not isinstance(marker_id, str) or not marker_id.strip()
            or len(marker_id) > 256
            or any(ord(char) < 32 or 0xD800 <= ord(char) <= 0xDFFF for char in marker_id)
            or not isinstance(description, str) or len(description) > 140
            or any(ord(char) < 32 or 0xD800 <= ord(char) <= 0xDFFF for char in description)
            or isinstance(position, bool) or not isinstance(position, int)
            or not 0 <= position <= 2**31 - 1
            or not isinstance(created_at, str) or created_at != event.occurred_at
        ):
            raise ValueError("Normalized Twitch stream marker is incomplete or invalid.")
        try:
            parsed_created_at = datetime.fromisoformat(created_at.replace("Z", "+00:00"))
        except (ValueError, AttributeError):
            raise ValueError("Normalized Twitch stream marker has an invalid creation timestamp.") from None
        if parsed_created_at.tzinfo is None or parsed_created_at.utcoffset() is None:
            raise ValueError("Normalized Twitch stream marker timestamp must include a timezone.")
        marker_url = data.get("url")
        if marker_url is not None:
            if not isinstance(marker_url, str) or not marker_url.startswith("https://") or len(marker_url) > 2048:
                raise ValueError("Normalized Twitch stream marker URL is invalid.")
            try:
                parts = urlsplit(marker_url)
                port = parts.port
            except (TypeError, ValueError):
                raise ValueError("Normalized Twitch stream marker URL is invalid.") from None
            if (not parts.hostname or parts.username is not None or parts.password is not None
                    or parts.fragment or port not in (None, 443)
                    or any(ord(char) < 32 or 0xD800 <= ord(char) <= 0xDFFF for char in marker_url)):
                raise ValueError("Normalized Twitch stream marker URL is invalid.")
        return {"timestamp": event.occurred_at, "source": "Twitch", "type": "StreamMarker",
                "delivery_id": event.delivery_id,
                "data": {**data, "actor_id": event.actor_id, "meta": {"provider": "twitch", "delivery_id": event.delivery_id,
                    "channel_id": event.channel_id, "account_id": event.account_id}}}
    if event.event_type == CHANNEL_UPDATE_TYPE:
        data = dict(event.data)
        required_text = ("broadcaster_user_login", "broadcaster_user_name",
                         "title", "language", "category_id", "category_name")
        labels = data.get("content_classification_labels")
        text_limits = {
            "broadcaster_user_login": 64, "broadcaster_user_name": 128,
            "title": 500, "language": 32, "category_id": 64, "category_name": 256,
        }
        if (
            data.get("broadcaster_user_id") != event.channel_id
            or any(
                not isinstance(data.get(key), str)
                or len(data[key]) > maximum
                or (key in {"broadcaster_user_login", "broadcaster_user_name"}
                    and not data[key].strip())
                or any(ord(char) < 32 or 0xD800 <= ord(char) <= 0xDFFF for char in data[key])
                for key, maximum in text_limits.items()
            )
            or not isinstance(labels, list) or len(labels) > 100
            or any(
                not isinstance(label, str) or not label.strip() or len(label) > 128
                or any(ord(char) < 32 or 0xD800 <= ord(char) <= 0xDFFF for char in label)
                for label in labels
            )
        ):
            raise ValueError("Normalized Twitch channel update has incomplete or invalid broadcaster, channel, or classification metadata.")
        return {"timestamp": event.occurred_at, "source": "Twitch", "type": "ChannelUpdate",
                "delivery_id": event.delivery_id,
                "data": {**data, "actor_id": event.actor_id, "meta": {"provider": "twitch", "delivery_id": event.delivery_id,
                    "channel_id": event.channel_id, "account_id": event.account_id}}}
    if event.event_type == CHAT_MESSAGE_DELETE_TYPE:
        data = dict(event.data)
        required = ("broadcaster_user_login", "broadcaster_user_name",
                    "target_user_id", "target_user_login", "target_user_name", "message_id")
        if (data.get("broadcaster_user_id") != event.channel_id
                or any(not isinstance(data.get(key), str) or not data[key].strip()
                       for key in required)):
            raise ValueError("Normalized Twitch message-delete event has incomplete broadcaster, target or message identity.")
        return {"timestamp": event.occurred_at, "source": "Twitch",
            "type": "ChatMessageDeleted", "delivery_id": event.delivery_id,
            "data": {**data, "actor_id": event.actor_id, "meta": {"provider": "twitch", "delivery_id": event.delivery_id,
                "channel_id": event.channel_id, "account_id": event.account_id}}}
    if event.event_type in CHAT_CLEAR_EVENT_TYPES:
        data = dict(event.data)
        is_user_clear = event.event_type == "channel.chat.clear_user_messages"
        required = ["broadcaster_user_login", "broadcaster_user_name"]
        if is_user_clear:
            required.extend(("target_user_id", "target_user_login", "target_user_name"))
        if (data.get("broadcaster_user_id") != event.channel_id
                or any(not isinstance(data.get(key), str) or not data[key].strip()
                       for key in required)):
            raise ValueError("Normalized Twitch chat-clear event has incomplete broadcaster or target identity.")
        return {"timestamp": event.occurred_at, "source": "Twitch",
            "type": "ChatMessagesCleared" if is_user_clear else "ChatCleared",
            "delivery_id": event.delivery_id,
            "data": {"event_type": event.event_type.rsplit(".", 1)[-1], **data, "actor_id": event.actor_id,
                "meta": {"provider": "twitch", "delivery_id": event.delivery_id,
                    "channel_id": event.channel_id, "account_id": event.account_id}}}
    if event.event_type in WARNING_EVENT_TYPES:
        data = dict(event.data)
        is_send = event.event_type == "channel.warning.send"
        required = ("broadcaster_user_login", "broadcaster_user_name",
                    "user_id", "user_login", "user_name")
        if is_send:
            required += ("moderator_user_id", "moderator_user_login", "moderator_user_name")
            if (data.get("reason") is None and data.get("chat_rules_cited") is None):
                raise ValueError("Normalized Twitch warning-send event has no warning details.")
        if (data.get("broadcaster_user_id") != event.channel_id
                or any(not isinstance(data.get(key), str) or not data[key].strip()
                       for key in required)):
            raise ValueError("Normalized Twitch warning event has incomplete broadcaster, target or moderator identity.")
        participants = {
            "broadcaster": {"userId": data["broadcaster_user_id"],
                "userLogin": data["broadcaster_user_login"],
                "userName": data["broadcaster_user_name"]},
            "user": {"userId": data["user_id"], "userLogin": data["user_login"],
                "userName": data["user_name"]},
        }
        if is_send:
            participants["moderator"] = {
                "userId": data["moderator_user_id"],
                "userLogin": data["moderator_user_login"],
                "userName": data["moderator_user_name"],
            }
        return {"timestamp": event.occurred_at, "source": "Twitch",
            "type": "ChannelWarningSent" if is_send else "ChannelWarningAcknowledged", "delivery_id": event.delivery_id,
            "data": {"event_type": event.event_type.rsplit(".", 1)[-1], **data, "actor_id": event.actor_id,
                **participants,
                "meta": {"provider": "twitch", "delivery_id": event.delivery_id, "channel_id": event.channel_id, "account_id": event.account_id}}}
    if event.event_type in UNBAN_REQUEST_EVENT_TYPES:
        data = dict(event.data)
        is_create = event.event_type.endswith(".create")
        required = ("broadcaster_user_login", "broadcaster_user_name",
                    "user_id", "user_login", "user_name")
        if not is_create:
            required += ("moderator_user_id", "moderator_user_login", "moderator_user_name")
        if (data.get("broadcaster_user_id") != event.channel_id
                or not isinstance(data.get("request_id"), str)
                or not data["request_id"].strip()
                or any(not isinstance(data.get(key), str) or not data[key].strip()
                       for key in required)):
            raise ValueError("Normalized Twitch unban-request event has incomplete participant identity.")
        if not is_create and (not isinstance(data.get("status"), str) or data["status"] not in {"approved", "denied"}):
            raise ValueError("Normalized Twitch unban-request resolution has an invalid status.")
        participants = {
            "broadcaster": {"userId": data["broadcaster_user_id"],
                "userLogin": data["broadcaster_user_login"],
                "userName": data["broadcaster_user_name"]},
            "user": {"userId": data["user_id"], "userLogin": data["user_login"],
                "userName": data["user_name"]},
        }
        if not is_create:
            participants["moderator"] = {
                "userId": data["moderator_user_id"],
                "userLogin": data["moderator_user_login"],
                "userName": data["moderator_user_name"],
            }
        return {"timestamp": event.occurred_at, "source": "Twitch",
                "type": "UnbanRequestCreated" if is_create else "UnbanRequestResolved",
                "delivery_id": event.delivery_id,
                "data": {"event_type": event.event_type.rsplit(".", 1)[-1], **data, "actor_id": event.actor_id,
                    **participants,
                    "meta": {"provider": "twitch", "delivery_id": event.delivery_id,
                        "channel_id": event.channel_id, "account_id": event.account_id}}}
    if event.event_type in SUSPICIOUS_USER_EVENT_TYPES:
        data = dict(event.data)
        is_message = event.event_type.endswith(".message")
        required = ("broadcaster_user_login", "broadcaster_user_name",
                    "user_id", "user_login", "user_name")
        if not is_message:
            required += ("moderator_user_id", "moderator_user_login", "moderator_user_name")
        status = data.get("low_trust_status")
        allowed_statuses = {"active_monitoring", "restricted"} if is_message else {
            "active_monitoring", "restricted", "no_treatment"}
        if (data.get("broadcaster_user_id") != event.channel_id
                or any(not isinstance(data.get(key), str) or not data[key].strip()
                       for key in required)
                or not isinstance(status, str) or status not in allowed_statuses):
            raise ValueError("Normalized Twitch suspicious-user event has incomplete identity or status.")
        if is_message:
            message = data.get("message")
            if (not isinstance(message, dict)
                    or not isinstance(message.get("message_id"), str)
                    or not message["message_id"].strip()
                    or not isinstance(message.get("text"), str)):
                raise ValueError("Normalized Twitch suspicious-user message is incomplete.")
        participants = {
            "broadcaster": {"userId": data["broadcaster_user_id"],
                "userLogin": data["broadcaster_user_login"],
                "userName": data["broadcaster_user_name"]},
            "user": {"userId": data["user_id"], "userLogin": data["user_login"],
                "userName": data["user_name"]},
        }
        if not is_message:
            participants["moderator"] = {
                "userId": data["moderator_user_id"],
                "userLogin": data["moderator_user_login"],
                "userName": data["moderator_user_name"],
            }
        return {"timestamp": event.occurred_at, "source": "Twitch",
                "type": "SuspiciousUserMessage" if is_message else "SuspiciousUserUpdate",
                "delivery_id": event.delivery_id,
                "data": {"event_type": event.event_type.rsplit(".", 1)[-1], **data, "actor_id": event.actor_id,
                    **participants,
                    "meta": {"provider": "twitch", "delivery_id": event.delivery_id,
                        "channel_id": event.channel_id, "account_id": event.account_id}}}
    if event.event_type in SHIELD_MODE_EVENT_TYPES:
        data = dict(event.data)
        if (data.get("broadcaster_user_id") != event.channel_id
                or any(not isinstance(data.get(key), str) or not data[key].strip()
                       for key in ("broadcaster_user_login", "broadcaster_user_name",
                                   "moderator_user_id", "moderator_user_login", "moderator_user_name"))):
            raise ValueError("Normalized Twitch Shield Mode event has incomplete broadcaster or moderator identity.")
        active = event.event_type == "channel.shield_mode.begin"
        return {"timestamp": event.occurred_at, "source": "Twitch",
                "type": "ShieldModeBegin" if active else "ShieldModeEnd",
                "delivery_id": event.delivery_id,
                "data": {"active": active, "actor_id": event.actor_id, "broadcaster": {
                    "userId": data["broadcaster_user_id"], "userLogin": data["broadcaster_user_login"],
                    "userName": data["broadcaster_user_name"]}, "moderator": {
                    "userId": data["moderator_user_id"], "userLogin": data["moderator_user_login"],
                    "userName": data["moderator_user_name"]},
                    "started_at": data.get("started_at"), "ended_at": data.get("ended_at"),
                    "meta": {"provider": "twitch", "delivery_id": event.delivery_id,
                        "channel_id": event.channel_id, "account_id": event.account_id}}}
    if event.event_type in VIP_EVENT_TYPES:
        data = dict(event.data)
        if (data.get("broadcaster_user_id") != event.channel_id
                or any(not isinstance(data.get(key), str) or not data[key].strip()
                       for key in ("broadcaster_user_login", "broadcaster_user_name",
                                   "user_id", "user_login", "user_name"))):
            raise ValueError("Normalized Twitch VIP role event has incomplete broadcaster or participant identity.")
        added = event.event_type == "channel.vip.add"
        return {"timestamp": event.occurred_at, "source": "Twitch",
                "type": "VIPAdded" if added else "VIPRemoved",
                "delivery_id": event.delivery_id,
                "data": {"actor_id": event.actor_id, "user": {"userId": data["user_id"], "userLogin": data["user_login"],
                    "userName": data["user_name"]}, "broadcaster": {
                    "userId": data["broadcaster_user_id"], "userLogin": data["broadcaster_user_login"],
                    "userName": data["broadcaster_user_name"]},
                    "meta": {"provider": "twitch", "delivery_id": event.delivery_id,
                        "channel_id": event.channel_id, "account_id": event.account_id}}}
    if event.event_type in MODERATOR_ROLE_EVENT_TYPES:
        data = dict(event.data)
        if (data.get("broadcaster_user_id") != event.channel_id
                or any(not isinstance(data.get(key), str) or not data[key].strip()
                       for key in ("broadcaster_user_login", "broadcaster_user_name",
                                   "user_id", "user_login", "user_name"))):
            raise ValueError("Normalized Twitch moderator role event has incomplete broadcaster or participant identity.")
        added = event.event_type == "channel.moderator.add"
        return {"timestamp": event.occurred_at, "source": "Twitch",
                "type": "ModeratorAdded" if added else "ModeratorRemoved",
                "delivery_id": event.delivery_id,
                "data": {"actor_id": event.actor_id, "user": {"userId": data["user_id"], "userLogin": data["user_login"],
                    "userName": data["user_name"]}, "broadcaster": {
                    "userId": data["broadcaster_user_id"], "userLogin": data["broadcaster_user_login"],
                    "userName": data["broadcaster_user_name"]},
                    "meta": {"provider": "twitch", "delivery_id": event.delivery_id,
                        "channel_id": event.channel_id, "account_id": event.account_id}}}
    if event.event_type == CHAT_SETTINGS_UPDATE_TYPE:
        data = dict(event.data)
        if data.get("broadcaster_user_id") != event.channel_id:
            raise ValueError("Normalized Twitch chat settings event has an invalid broadcaster identity.")
        return {"timestamp": event.occurred_at, "source": "Twitch", "type": "ChatSettings",
                "delivery_id": event.delivery_id,
                "data": {**data, "actor_id": event.actor_id, "meta": {"provider": "twitch", "delivery_id": event.delivery_id,
                    "channel_id": event.channel_id, "account_id": event.account_id}}}
    if event.event_type in SHARED_CHAT_EVENT_TYPES:
        data = dict(event.data)
        required = ("broadcaster_user_login", "broadcaster_user_name", "host_broadcaster_user_id",
                    "host_broadcaster_user_login", "host_broadcaster_user_name", "session_id")
        if (data.get("broadcaster_user_id") != event.channel_id
                or any(not isinstance(data.get(key), str) or not data[key].strip() for key in required)):
            raise ValueError("Normalized Twitch shared chat event has incomplete channel or session identity.")
        if event.event_type in {"channel.shared_chat.begin", "channel.shared_chat.update"}:
            participants = data.get("participants")
            if not isinstance(participants, list) or not participants or len(participants) > 100:
                raise ValueError("Normalized Twitch shared chat participants are invalid.")
            participant_ids = set()
            for participant in participants:
                if not isinstance(participant, dict):
                    raise ValueError("Normalized Twitch shared chat participant identity is invalid.")
                participant_id = participant.get("broadcaster_user_id")
                if (not isinstance(participant_id, str) or not participant_id.strip()
                        or participant_id in participant_ids
                        or any(not isinstance(participant.get(key), str) or not participant[key].strip()
                               for key in ("broadcaster_user_login", "broadcaster_user_name"))):
                    raise ValueError("Normalized Twitch shared chat participant identity is invalid.")
                participant_ids.add(participant_id)
            if not {data["broadcaster_user_id"], data["host_broadcaster_user_id"]}.issubset(participant_ids):
                raise ValueError("Normalized Twitch shared chat participants omit the broadcaster or host.")
        return {"timestamp": event.occurred_at, "source": "Twitch", "type": "SharedChat",
                "delivery_id": event.delivery_id,
                "data": {"event_type": event.event_type.rsplit(".", 1)[-1], **data, "actor_id": event.actor_id,
                         "meta": {"provider": "twitch", "delivery_id": event.delivery_id,
                                  "channel_id": event.channel_id, "account_id": event.account_id}}}
    if event.event_type in SHOUTOUT_EVENT_TYPES:
        data = dict(event.data)
        common_identity = ("broadcaster_user_login", "broadcaster_user_name")
        participant_identity = (
            ("to_broadcaster_user_id", "to_broadcaster_user_login", "to_broadcaster_user_name",
             "moderator_user_id", "moderator_user_login", "moderator_user_name")
            if event.event_type == "channel.shoutout.create"
            else ("from_broadcaster_user_id", "from_broadcaster_user_login", "from_broadcaster_user_name")
        )
        viewer_count = data.get("viewer_count")
        participant_fields = (*common_identity, *participant_identity)
        if (
            data.get("broadcaster_user_id") != event.channel_id
            or any(
                not isinstance(data.get(key), str) or not data[key].strip()
                or len(data[key]) > 256
                or any(ord(char) < 32 or 0xD800 <= ord(char) <= 0xDFFF for char in data[key])
                for key in participant_fields
            )
            or isinstance(viewer_count, bool) or not isinstance(viewer_count, int)
            or not 0 <= viewer_count <= 10_000_000
        ):
            raise ValueError("Normalized Twitch shoutout event has incomplete identity or viewer count.")
        try:
            shoutout_at = datetime.fromisoformat(event.occurred_at.replace("Z", "+00:00"))
        except (ValueError, AttributeError):
            raise ValueError("Normalized Twitch shoutout event has an invalid timestamp.") from None
        if shoutout_at.tzinfo is None or shoutout_at.utcoffset() is None:
            raise ValueError("Normalized Twitch shoutout timestamp must include a timezone.")
        for key in ("cooldown_ends_at", "target_cooldown_ends_at"):
            cooldown = data.get(key)
            if cooldown is None:
                continue
            if not isinstance(cooldown, str) or len(cooldown) > 64:
                raise ValueError("Normalized Twitch shoutout cooldown timestamp is invalid.")
            try:
                cooldown_at = datetime.fromisoformat(cooldown.replace("Z", "+00:00"))
            except ValueError:
                raise ValueError("Normalized Twitch shoutout cooldown timestamp is invalid.") from None
            if cooldown_at.tzinfo is None or cooldown_at.utcoffset() is None or cooldown_at < shoutout_at:
                raise ValueError("Normalized Twitch shoutout cooldown cannot precede its start timestamp.")
        return {"timestamp": event.occurred_at, "source": "Twitch", "type": "Shoutout", "delivery_id": event.delivery_id,
                "data": {"event_type": event.event_type.rsplit(".", 1)[-1], **data, "actor_id": event.actor_id,
                         "meta": {"provider": "twitch", "delivery_id": event.delivery_id, "channel_id": event.channel_id, "account_id": event.account_id}}}
    if event.event_type in CHARITY_EVENT_TYPES:
        data = event.data
        if data.get("broadcaster_user_id") != event.channel_id or not isinstance(data.get("id"), str):
            raise ValueError("Normalized Twitch charity event is incomplete.")
        return {"timestamp": event.occurred_at, "source": "Twitch",
                "type": "CharityDonation" if event.event_type.endswith(".donate") else "CharityCampaign",
                "delivery_id": event.delivery_id,
                "data": {"event_type": event.event_type.rsplit(".", 1)[-1], **data, "actor_id": event.actor_id,
                         "meta": {"provider": "twitch", "delivery_id": event.delivery_id,
                                  "channel_id": event.channel_id, "account_id": event.account_id}}}
    if event.event_type in GOAL_EVENT_TYPES:
        data = event.data
        if (data.get("broadcaster_user_id") != event.channel_id
                or not isinstance(data.get("id"), str) or not data["id"].strip()
                or isinstance(data.get("current_amount"), bool)
                or not isinstance(data.get("current_amount"), int) or data["current_amount"] < 0
                or isinstance(data.get("target_amount"), bool)
                or not isinstance(data.get("target_amount"), int) or data["target_amount"] <= 0):
            raise ValueError("Normalized Twitch goal event has invalid identity or amounts.")
        return {"timestamp": event.occurred_at, "source": "Twitch", "type": "Goal",
                "delivery_id": event.delivery_id,
                "data": {"event_type": event.event_type.rsplit(".", 1)[-1], **data,
                         "meta": {"provider": "twitch", "delivery_id": event.delivery_id,
                                  "channel_id": event.channel_id, "account_id": event.account_id}}}
    if event.event_type in PREDICTION_EVENT_TYPES:
        data = event.data
        if data.get("broadcaster_user_id") != event.channel_id or not isinstance(data.get("id"), str) or not isinstance(data.get("outcomes"), list):
            raise ValueError("Normalized Twitch prediction event is incomplete.")
        return {"timestamp": event.occurred_at, "source": "Twitch", "type": "Prediction",
                "delivery_id": event.delivery_id,
                "data": {"event_type": event.event_type.rsplit(".", 1)[-1], **data,
                         "meta": {"provider": "twitch", "delivery_id": event.delivery_id,
                                  "channel_id": event.channel_id, "account_id": event.account_id}}}
    if event.event_type in POLL_EVENT_TYPES:
        data = event.data
        if data.get("broadcaster_user_id") != event.channel_id or not isinstance(data.get("id"), str) or not isinstance(data.get("choices"), list):
            raise ValueError("Normalized Twitch poll event is incomplete.")
        return {"timestamp": event.occurred_at, "source": "Twitch", "type": "Poll", "delivery_id": event.delivery_id,
                "data": {"event_type": event.event_type.rsplit(".", 1)[-1], **data,
                         "meta": {"provider": "twitch", "delivery_id": event.delivery_id,
                                  "channel_id": event.channel_id, "account_id": event.account_id}}}
    if event.event_type in HYPE_TRAIN_EVENT_TYPES:
        data = event.data
        if data.get("broadcaster_user_id") != event.channel_id or not isinstance(data.get("id"), str):
            raise ValueError("Normalized Twitch Hype Train event is incomplete.")
        return {"timestamp": event.occurred_at, "source": "Twitch", "type": "HypeTrain",
                "delivery_id": event.delivery_id,
                "data": {"event_type": event.event_type.rsplit(".", 1)[-1], **data,
                         "meta": {"provider": "twitch", "delivery_id": event.delivery_id,
                                  "channel_id": event.channel_id, "account_id": event.account_id}}}
    if event.event_type == CHEER_EVENT_TYPE:
        data = event.data
        bits, message, anonymous = data.get("bits"), data.get("message"), data.get("is_anonymous")
        if (data.get("broadcaster_user_id") != event.channel_id or isinstance(bits, bool)
                or not isinstance(bits, int) or not 1 <= bits <= 10000000
                or not isinstance(message, str) or not isinstance(anonymous, bool)):
            raise ValueError("Normalized Twitch cheer event is incomplete or invalid.")
        user_id, login, name = data.get("user_id"), data.get("user_login"), data.get("user_name")
        if anonymous:
            if any(value is not None for value in (user_id, login, name)):
                raise ValueError("Anonymous Twitch cheer contains a user identity.")
            user = None
        else:
            if not all(isinstance(value, str) and value.strip() for value in (user_id, login, name)):
                raise ValueError("Twitch cheer has incomplete cheerer identity.")
            user = {"userId": user_id, "userLogin": login, "userName": name}
            identity = _runtime_actor_identity(event, user_id)
            if identity is not None:
                user["identity"] = identity
        return {"timestamp": event.occurred_at, "source": "Twitch", "type": "Cheer",
                "delivery_id": event.delivery_id,
                "data": {"broadcaster": {"userId": event.channel_id,
                                     "userLogin": data.get("broadcaster_user_login"),
                                     "userName": data.get("broadcaster_user_name")},
                         "user": user, "bits": bits, "message": message, "is_anonymous": anonymous,
                         "meta": {"provider": "twitch", "delivery_id": event.delivery_id,
                                  "channel_id": event.channel_id, "account_id": event.account_id}}}
    if event.event_type == "channel.raid":
        data = event.data
        if data.get("to_broadcaster_user_id") != event.channel_id:
            raise ValueError("Normalized Twitch raid event has an invalid target broadcaster.")
        source_id = data.get("from_broadcaster_user_id")
        source_login = data.get("from_broadcaster_user_login")
        source_name = data.get("from_broadcaster_user_name")
        viewers = data.get("viewers")
        target_login = data.get("to_broadcaster_user_login")
        target_name = data.get("to_broadcaster_user_name")
        shared_chat = data.get("shared_chat", False)
        raid_notice_type = data.get("raid_notice_type")
        source_identity = (data.get("source_broadcaster_user_id"),
                           data.get("source_broadcaster_user_login"),
                           data.get("source_broadcaster_user_name"))
        source_identity_present = any(value is not None for value in source_identity)
        if (not all(isinstance(value, str) and value.strip()
                    for value in (source_id, source_login, source_name,
                                  target_login, target_name))
                or source_id == event.channel_id
                or isinstance(viewers, bool) or not isinstance(viewers, int)
                or viewers < 0 or viewers > 10000000
                or not isinstance(shared_chat, bool)
                or (raid_notice_type is not None and (
                    not isinstance(raid_notice_type, str) or not raid_notice_type.strip()
                ))
                or (source_identity_present and not all(
                    isinstance(value, str) and value.strip() for value in source_identity))):
            raise ValueError("Normalized Twitch raid event has incomplete broadcaster identity or viewer count.")
        return {
            "timestamp": event.occurred_at, "source": "Twitch", "type": "Raid",
            "delivery_id": event.delivery_id,
            "data": {
                "from_broadcaster": {"userId": source_id, "userLogin": source_login, "userName": source_name, **({"identity": _runtime_actor_identity(event, source_id)} if _runtime_actor_identity(event, source_id) is not None else {})},
                "to_broadcaster": {
                    "userId": event.channel_id,
                    "userLogin": target_login,
                    "userName": target_name,
                },
                "broadcaster": {
                    "userId": event.channel_id,
                    "userLogin": target_login,
                    "userName": target_name,
                },
                "to_broadcaster_login": data.get("to_broadcaster_user_login"),
                "to_broadcaster_name": data.get("to_broadcaster_user_name"),
                "viewers": viewers,
                "shared_chat": shared_chat,
                "raid_notice_type": data.get("raid_notice_type"),
                "source_broadcaster": (
                    {"userId": data.get("source_broadcaster_user_id"),
                     "userLogin": data.get("source_broadcaster_user_login"),
                     "userName": data.get("source_broadcaster_user_name")}
                    if isinstance(data.get("source_broadcaster_user_id"), str)
                    and isinstance(data.get("source_broadcaster_user_login"), str)
                    and isinstance(data.get("source_broadcaster_user_name"), str)
                    else None
                ),
                "meta": {"provider": "twitch", "delivery_id": event.delivery_id, "channel_id": event.channel_id, "account_id": event.account_id},
            },
        }
    if event.event_type == "channel.reward_redemption_update":
        update_status = event.data.get("status") if isinstance(event.data, dict) else None
        if not isinstance(update_status, str) or update_status not in {
                "unknown", "unfulfilled", "fulfilled", "canceled"}:
            raise ValueError("Twitch redemption update status is unsupported.")
        mapped = normalized_twitch_event_to_runtime(NormalizedEvent(
            provider=event.provider, platform=event.platform,
            event_type="channel.reward_redemption", channel_id=event.channel_id,
            account_id=event.account_id, actor_id=event.actor_id, occurred_at=event.occurred_at,
            delivery_id=event.delivery_id, data=event.data,
        ))
        mapped["type"] = "RewardRedemptionUpdate"
        mapped["data"]["meta"]["event_type"] = "channel.reward_redemption_update"
        return mapped
    if event.event_type == "channel.reward_redemption":
        data = dict(event.data)
        if data.get("broadcaster_user_id") != event.channel_id:
            raise ValueError("Normalized Twitch reward redemption has an invalid broadcaster identity.")
        user_id, login, display = data.get("user_id"), data.get("user_login"), data.get("user_name")
        reward = data.get("reward")
        redemption_id, status = data.get("redemption_id"), data.get("status")
        user_input = data.get("user_input", "")
        if (not all(isinstance(value, str) and value.strip() for value in (user_id, login, display))
                or not isinstance(reward, dict)):
            raise ValueError("Normalized Twitch reward redemption is incomplete.")
        if (not isinstance(redemption_id, str) or not redemption_id.strip()
                or len(redemption_id) > 64
                or any(ord(char) < 32 or ord(char) == 127
                       or 0xD800 <= ord(char) <= 0xDFFF for char in redemption_id)
                or not isinstance(status, str)
                or status not in {"unknown", "unfulfilled", "fulfilled", "canceled"}
                or not isinstance(user_input, str) or len(user_input) > 500):
            raise ValueError("Normalized Twitch reward redemption lifecycle data is invalid.")
        reward_id = reward.get("id")
        if not _valid_twitch_reward_id(reward_id):
            raise ValueError("Normalized Twitch reward redemption has an invalid reward identity.")
        return {
            "timestamp": event.occurred_at, "source": "Twitch", "type": "RewardRedemption",
            "delivery_id": event.delivery_id,
            "data": {
                "redemption": data,
                "broadcaster": {
                    "userId": event.channel_id,
                    "userLogin": data.get("broadcaster_user_login"),
                    "userName": data.get("broadcaster_user_name"),
                },
                "user": {
                    "userId": user_id, "userLogin": login, "userName": display,
                    **({"identity": _runtime_actor_identity(event, user_id)}
                       if _runtime_actor_identity(event, user_id) is not None else {}),
                },
                "reward": dict(reward),
                "user_input": data.get("user_input", ""),
                "meta": {"provider": "twitch", "delivery_id": event.delivery_id,
                         "channel_id": event.channel_id, "account_id": event.account_id},
            },
        }
    if event.event_type in {
        "channel.subscribe", "channel.subscription.gift",
        "channel.subscription.message", "channel.subscription.end",
    }:
        data = dict(event.data)
        if data.get("broadcaster_user_id") != event.channel_id:
            raise ValueError("Normalized Twitch subscription event has an invalid broadcaster identity.")
        payload_actor_id = data.get("user_id")
        anonymous_gift = (
            event.event_type == "channel.subscription.gift"
            and data.get("is_anonymous") is True
        )
        if event.event_type == "channel.subscription.gift":
            anonymous_flag = data.get("is_anonymous", False)
            if not isinstance(anonymous_flag, bool):
                raise ValueError("Normalized Twitch subscription gift has an invalid anonymous flag.")
            if anonymous_gift:
                if payload_actor_id is not None or event.actor_id is not None:
                    raise ValueError("Anonymous Twitch subscription gifts cannot expose a gifter identity.")
            elif (not isinstance(payload_actor_id, str) or not payload_actor_id.strip()
                    or len(payload_actor_id) > 32
                    or any(ord(char) < 33 or ord(char) == 127 for char in payload_actor_id)):
                raise ValueError("Normalized Twitch subscription gift has an invalid gifter identity.")
            else:
                for key in ("user_login", "user_name"):
                    value = data.get(key)
                    if value is not None and (
                            not isinstance(value, str) or not value.strip() or len(value) > 100
                            or any(ord(char) < 32 or ord(char) == 127 for char in value)):
                        raise ValueError(
                            f"Normalized Twitch subscription gift has an invalid {key}."
                        )
        elif (not isinstance(payload_actor_id, str) or not payload_actor_id.strip()
                or len(payload_actor_id) > 32
                or any(ord(char) < 33 or ord(char) == 127 for char in payload_actor_id)):
            raise ValueError("Normalized Twitch subscription event has an invalid participant identity.")
        if not anonymous_gift:
            if event.actor_id != payload_actor_id:
                raise ValueError(
                    "Normalized Twitch subscription actor does not match the provider payload user."
                )
            for key in ("user_login", "user_name"):
                value = data.get(key)
                if value is not None and (
                        not isinstance(value, str) or not value.strip() or len(value) > 100
                        or any(ord(char) < 32 or ord(char) == 127 for char in value)):
                    raise ValueError(
                        f"Normalized Twitch subscription event has an invalid {key}."
                    )
        tier = data.get("tier")
        if not isinstance(tier, str) or tier not in {"1000", "2000", "3000"}:
            raise ValueError("Normalized Twitch subscription event has an invalid subscription tier.")
        if event.event_type == "channel.subscription.gift":
            # EventSub gift notifications are aggregate batch events; they do
            # not identify individual recipients. Never accept recipient or
            # subscriber aliases here, since doing so would imply attribution
            # the provider event does not establish.
            recipient_fields = (
                "recipient_user_id", "recipient_user_login", "recipient_user_name",
                "subscriber_user_id", "subscriber_user_login", "subscriber_user_name",
            )
            if any(field in data and data[field] is not None for field in recipient_fields):
                raise ValueError(
                    "Aggregate Twitch subscription gift cannot include recipient identity."
                )
            gift_total = data.get("total")
            if (isinstance(gift_total, bool) or not isinstance(gift_total, int)
                    or gift_total < 1 or gift_total > 10_000_000):
                raise ValueError("Normalized Twitch subscription gift has an invalid total.")
            cumulative_total = data.get("cumulative_total")
            if cumulative_total is not None and (
                    isinstance(cumulative_total, bool)
                    or not isinstance(cumulative_total, int)
                    or cumulative_total < gift_total
                    or cumulative_total > 10_000_000):
                raise ValueError(
                    "Normalized Twitch subscription gift has an invalid cumulative total."
                )
        subscription = dict(data)
        for flag_name in ("is_prime", "is_free_trial"):
            if flag_name in data:
                if event.event_type != "channel.subscribe":
                    raise ValueError(
                        f"Twitch {flag_name} is only valid on channel.subscribe events."
                    )
                if type(data[flag_name]) is not bool:
                    raise ValueError(
                        f"Normalized Twitch subscribe event has an invalid {flag_name} flag."
                    )
                subscription[flag_name] = data[flag_name]
        subscription["event_type"] = event.event_type
        subscription["notice_type"] = {
            "channel.subscribe": "sub",
            "channel.subscription.gift": "sub_gift",
            "channel.subscription.message": "resub",
            "channel.subscription.end": "sub_end",
        }[event.event_type]
        supplied_gift_flag = data.get("is_gift")
        if supplied_gift_flag is not None and not isinstance(supplied_gift_flag, bool):
            raise ValueError("Normalized Twitch subscription event has an invalid is_gift flag.")
        if (event.event_type == "channel.subscription.gift"
                and supplied_gift_flag is False):
            raise ValueError("Twitch subscription gift event cannot be marked as non-gift.")
        subscription["is_gift"] = (
            True if event.event_type == "channel.subscription.gift"
            else supplied_gift_flag if supplied_gift_flag is not None else False
        )
        if event.event_type == "channel.subscription.gift":
            subscription["gifter_is_anonymous"] = anonymous_gift
        subscription["is_upgrade"] = False
        subscription["is_resubscription_notice"] = (
            event.event_type == "channel.subscription.message"
        )
        # This is a chat resubscription notice, not an automatic billing
        # renewal signal; Twitch does not emit this EventSub type for every
        # recurring renewal.
        subscription["is_renewal"] = False
        if event.event_type == "channel.subscription.message":
            for required_month in ("cumulative_months", "duration_months"):
                month_value = data.get(required_month)
                if (isinstance(month_value, bool) or not isinstance(month_value, int)
                        or month_value < 1 or month_value > 10_000_000):
                    raise ValueError(
                        f"Normalized Twitch resubscription notice has an invalid {required_month}."
                    )
            streak_months = data.get("streak_months")
            if streak_months is not None and streak_months > data["cumulative_months"]:
                raise ValueError(
                    "Normalized Twitch resubscription streak exceeds cumulative months."
                )
        subscription["is_ended"] = event.event_type == "channel.subscription.end"
        subscription["is_active"] = not subscription["is_ended"]
        for month_field in ("duration_months", "cumulative_months", "streak_months"):
            if month_field in data:
                month_value = data[month_field]
                if (isinstance(month_value, bool) or not isinstance(month_value, int)
                        or month_value < 0):
                    raise ValueError(
                        f"Normalized Twitch subscription event has an invalid {month_field}."
                    )
                subscription[month_field] = month_value
        if event.event_type == "channel.subscription.gift":
            if not anonymous_gift:
                subscription["gifter_user_id"] = data.get("user_id")
            else:
                for identity_field in (
                    "user_id", "user_login", "user_name",
                    "gifter_user_id", "gifter_user_login", "gifter_user_name",
                ):
                    subscription.pop(identity_field, None)
        else:
            subscription["subscriber_user_id"] = data.get("user_id")
        actor_identity = _runtime_actor_identity(event, data.get("user_id"))
        if actor_identity is not None:
            subscription["actor_identity"] = actor_identity
        return {
            "timestamp": event.occurred_at, "source": "Twitch", "type": "Subscription",
            "delivery_id": event.delivery_id,
            "data": {
                "subscription": subscription,
                "broadcaster": {
                    "userId": event.channel_id,
                    "userLogin": data.get("broadcaster_user_login"),
                    "userName": data.get("broadcaster_user_name"),
                },
                "meta": {"provider": "twitch", "delivery_id": event.delivery_id,
                         "channel_id": event.channel_id, "account_id": event.account_id, "event_type": event.event_type},
            },
        }
    if event.event_type in {"automod.message.hold", "automod.message.update"}:
        data = dict(event.data)
        if data.get("broadcaster_user_id") != event.channel_id:
            raise ValueError("Normalized Twitch AutoMod event has an invalid broadcaster identity.")
        required = ("moderator_user_id", "user_id", "message_id")
        optional_identity = ("moderator_user_login", "moderator_user_name",
                             "user_login", "user_name",
                             "broadcaster_user_login", "broadcaster_user_name")
        if (any(not isinstance(data.get(key), str) or not data[key].strip() for key in required)
                or any(data.get(key) is not None and
                       (not isinstance(data.get(key), str) or not data[key].strip())
                       for key in optional_identity)):
            raise ValueError("Normalized Twitch AutoMod event has incomplete participant identity.")
        message = data.get("message")
        if (not isinstance(message, dict)
                or not isinstance(message.get("text"), str)
                or not message["text"].strip()):
            raise ValueError("Normalized Twitch AutoMod event has an invalid message body.")
        if event.event_type == "automod.message.hold":
            level = data.get("level")
            held_at = data.get("held_at")
            if (not isinstance(held_at, str) or not held_at.strip()
                    or isinstance(level, bool) or not isinstance(level, int)
                    or not 0 <= level <= 4
                    or not isinstance(data.get("category"), str)
                    or not data["category"].strip()):
                raise ValueError("Normalized Twitch AutoMod hold is incomplete.")
            _validate_twitch_rfc3339_timestamp(held_at, field="AutoMod hold")
        elif not isinstance(data.get("status"), str) or data["status"] not in {"approved", "denied"}:
            raise ValueError("Normalized Twitch AutoMod decision is invalid.")
        return {
            "timestamp": event.occurred_at, "source": "Twitch",
            "type": "AutoModMessageHold" if event.event_type.endswith(".hold") else "AutoModMessageUpdate",
            "delivery_id": event.delivery_id,
            "data": {"automod": data,
                "broadcaster": {
                    "userId": event.channel_id,
                    "userLogin": data.get("broadcaster_user_login"),
                    "userName": data.get("broadcaster_user_name"),
                },
                "user": {"userId": data["user_id"], "userLogin": data.get("user_login"), "userName": data.get("user_name")},
                "moderator": {"userId": data["moderator_user_id"], "userLogin": data.get("moderator_user_login"), "userName": data.get("moderator_user_name")},
                "meta": {"provider": "twitch", "delivery_id": event.delivery_id,
                         "channel_id": event.channel_id, "account_id": event.account_id,
                         "event_type": event.event_type}},
        }
    if event.event_type in {
            "channel.guest_star_session.begin", "channel.guest_star_session.end",
            "channel.guest_star_guest.update", "channel.guest_star_settings.update"}:
        data = dict(event.data)
        if data.get("broadcaster_user_id") != event.channel_id:
            raise ValueError("Normalized Twitch Guest Star event has an invalid broadcaster identity.")
        settings_update = event.event_type == "channel.guest_star_settings.update"
        if settings_update:
            required = ("is_moderator_send_live_enabled", "is_browser_source_audio_enabled",
                        "slot_count", "group_layout")
            if (any(type(data.get(key)) is not bool for key in required[:2])
                    or isinstance(data.get("slot_count"), bool)
                    or not isinstance(data.get("slot_count"), int)
                    or not 1 <= data["slot_count"] <= 6
                    or type(data.get("group_layout")) is not str
                    or data["group_layout"] not in {
                        "tiled", "screenshare", "horizontal_top", "horizontal_bottom",
                        "vertical_left", "vertical_right"}):
                raise ValueError("Normalized Twitch Guest Star settings are incomplete.")
        else:
            session_id = data.get("session_id")
            if not isinstance(session_id, str) or not session_id.strip() or len(session_id) > 256:
                raise ValueError("Normalized Twitch Guest Star session identity is invalid.")
        guest_id = data.get("guest_user_id")
        if event.event_type == "channel.guest_star_guest.update" and guest_id is not None and (
                not isinstance(guest_id, str) or not guest_id.isascii()
                or not guest_id.isdigit() or len(guest_id) > 64):
            raise ValueError("Normalized Twitch Guest Star guest identity is invalid.")
        if guest_id is not None and (not isinstance(guest_id, str) or not guest_id.isascii()
                                     or not guest_id.isdigit() or len(guest_id) > 64):
            raise ValueError("Normalized Twitch Guest Star guest identity is invalid.")
        if event.event_type == "channel.guest_star_session.end":
            host_id = data.get("host_user_id")
            if (not isinstance(host_id, str) or not host_id.isascii()
                    or not host_id.isdigit() or len(host_id) > 64):
                raise ValueError("Normalized Twitch Guest Star session host identity is required and must be valid.")
        for key in ("broadcaster_user_login", "broadcaster_user_name",
                    "guest_user_login", "guest_user_name", "slot_id", "state"):
            value = data.get(key)
            if value is not None and (not isinstance(value, str) or len(value) > 256):
                raise ValueError("Normalized Twitch Guest Star metadata is invalid.")
        return {
            "timestamp": event.occurred_at, "source": "Twitch",
            "type": {
                "channel.guest_star_session.begin": "GuestStarSessionStarted",
                "channel.guest_star_session.end": "GuestStarSessionEnded",
                "channel.guest_star_guest.update": "GuestStarGuestUpdated",
                "channel.guest_star_settings.update": "GuestStarSettingsUpdated",
            }[event.event_type],
            "delivery_id": event.delivery_id,
            "data": {**data, "actor_id": event.actor_id,
                "broadcaster": {
                    "userId": event.channel_id,
                    "userLogin": data.get("broadcaster_user_login"),
                    "userName": data.get("broadcaster_user_name"),
                },
                **({"guest": {
                    "userId": data.get("guest_user_id"),
                    "userLogin": data.get("guest_user_login"),
                    "userName": data.get("guest_user_name"),
                }} if data.get("guest_user_id") is not None else {}),
                "meta": {"provider": "twitch", "platform": "twitch",
                    "event_type": event.event_type, "delivery_id": event.delivery_id,
                    "channel_id": event.channel_id, "account_id": event.account_id}},
        }
    if event.event_type in {
            "channel.shared_chat.begin", "channel.shared_chat.update",
            "channel.shared_chat.end"}:
        data = dict(event.data)
        if not isinstance(data.get("session_id"), str) or not data["session_id"].strip() or len(data["session_id"]) > 256:
            raise ValueError("Normalized Twitch Shared Chat session identity is invalid.")
        for prefix in ("broadcaster", "host_broadcaster"):
            user_id = data.get(f"{prefix}_user_id")
            login = data.get(f"{prefix}_user_login")
            name = data.get(f"{prefix}_user_name")
            if (not isinstance(user_id, str) or not user_id.isascii()
                    or not user_id.isdigit() or len(user_id) > 64
                    or not isinstance(login, str) or not login or len(login) > 256
                    or not isinstance(name, str) or not name or len(name) > 256):
                raise ValueError("Normalized Twitch Shared Chat channel identity is invalid.")
        participants = data.get("participants")
        if event.event_type in {"channel.shared_chat.begin", "channel.shared_chat.update"}:
            if not isinstance(participants, list) or not 1 <= len(participants) <= 100:
                raise ValueError("Normalized Twitch Shared Chat participants are invalid.")
        elif participants is not None and (not isinstance(participants, list) or len(participants) > 100):
            raise ValueError("Normalized Twitch Shared Chat participants are invalid.")
        normalized_participants = []
        for participant in participants or []:
            if not isinstance(participant, dict):
                raise ValueError("Normalized Twitch Shared Chat participant is invalid.")
            participant_id = participant.get("broadcaster_user_id")
            participant_login = participant.get("broadcaster_user_login")
            participant_name = participant.get("broadcaster_user_name")
            if (not isinstance(participant_id, str) or not participant_id.isascii()
                    or not participant_id.isdigit() or len(participant_id) > 64
                    or not isinstance(participant_login, str) or not participant_login
                    or len(participant_login) > 256
                    or not isinstance(participant_name, str) or not participant_name
                    or len(participant_name) > 256):
                raise ValueError("Normalized Twitch Shared Chat participant identity is invalid.")
            normalized_participants.append({
                **participant,
                "broadcaster": {
                    "userId": participant_id,
                    "userLogin": participant_login,
                    "userName": participant_name,
                },
            })
        return {
            "timestamp": event.occurred_at, "source": "Twitch",
            "type": {
                "channel.shared_chat.begin": "SharedChatSessionStarted",
                "channel.shared_chat.update": "SharedChatParticipantsUpdated",
                "channel.shared_chat.end": "SharedChatSessionEnded",
            }[event.event_type],
            "delivery_id": event.delivery_id,
            "data": {**data, "actor_id": event.actor_id,
                "participants": normalized_participants if participants is not None else None,
                "broadcaster": {
                    "userId": data["broadcaster_user_id"],
                    "userLogin": data["broadcaster_user_login"],
                    "userName": data["broadcaster_user_name"],
                },
                "host_broadcaster": {
                    "userId": data["host_broadcaster_user_id"],
                    "userLogin": data["host_broadcaster_user_login"],
                    "userName": data["host_broadcaster_user_name"],
                },
                "meta": {"provider": "twitch", "platform": "twitch",
                    "event_type": event.event_type, "delivery_id": event.delivery_id,
                    "channel_id": event.channel_id, "account_id": event.account_id}},
        }
    lifecycle_types = {
        **{kind: "HypeTrain" + suffix for kind, suffix in {
            "channel.hype_train.begin": "Started",
            "channel.hype_train.progress": "Progress",
            "channel.hype_train.end": "Ended",
        }.items()},
        **{kind: "Poll" + suffix for kind, suffix in {
            "channel.poll.begin": "Started", "channel.poll.progress": "Progress",
            "channel.poll.end": "Ended",
        }.items()},
        **{kind: "Prediction" + suffix for kind, suffix in {
            "channel.prediction.begin": "Started", "channel.prediction.progress": "Progress",
            "channel.prediction.lock": "Locked", "channel.prediction.end": "Ended",
        }.items()},
        **{kind: "Goal" + suffix for kind, suffix in {
            "channel.goal.begin": "Started", "channel.goal.progress": "Progress",
            "channel.goal.end": "Ended",
        }.items()},
        **{kind: "CharityCampaign" + suffix for kind, suffix in {
            "channel.charity_campaign.start": "Started",
            "channel.charity_campaign.progress": "Progress",
            "channel.charity_campaign.stop": "Stopped",
            "channel.charity_campaign.donate": "Donation",
        }.items()},
    }
    if event.event_type in (HYPE_TRAIN_EVENT_TYPES | POLL_EVENT_TYPES |
                            PREDICTION_EVENT_TYPES | GOAL_EVENT_TYPES | CHARITY_EVENT_TYPES):
        data = dict(event.data)
        if data.get("broadcaster_user_id") != event.channel_id:
            raise ValueError("Normalized Twitch channel event has an invalid broadcaster identity.")
        # Normalizers guarantee the family-specific schema; retain the complete
        # bounded payload so actions can use all native event fields.
        return {
            "timestamp": event.occurred_at, "source": "Twitch",
            "type": lifecycle_types[event.event_type],
            "delivery_id": event.delivery_id,
            "data": {**data, "actor_id": event.actor_id,
                "broadcaster": {
                    "userId": event.channel_id,
                    "userLogin": data.get("broadcaster_user_login"),
                    "userName": data.get("broadcaster_user_name"),
                },
                "meta": {"provider": "twitch", "platform": "twitch",
                    "event_type": event.event_type, "delivery_id": event.delivery_id,
                    "channel_id": event.channel_id, "account_id": event.account_id}},
        }
    if event.event_type in STREAM_EVENT_TYPES:
        expected = "StreamOnline" if event.event_type == STREAM_ONLINE_TYPE else "StreamOffline"
        data = dict(event.data)
        text_fields = ("broadcaster_user_login", "broadcaster_user_name", "stream_id")
        if (
            data.get("broadcaster_user_id") != event.channel_id
            or any(
                not isinstance(data.get(key), str) or not data[key].strip()
                or len(data[key]) > 256
                or any(ord(char) < 32 or 0xD800 <= ord(char) <= 0xDFFF for char in data[key])
                for key in text_fields
            )
        ):
            raise ValueError("Normalized Twitch lifecycle event has invalid broadcaster or stream identity.")
        if event.event_type == STREAM_ONLINE_TYPE:
            stream_type = data.get("stream_type")
            started_at = data.get("started_at")
            if (
                not isinstance(stream_type, str)
                or stream_type not in {"live", "playlist", "watch_party", "premiere", "rerun"}
            ):
                raise ValueError("Normalized Twitch stream-online event has an invalid stream type.")
            if not isinstance(started_at, str) or started_at != event.occurred_at:
                raise ValueError("Normalized Twitch stream-online event has inconsistent start time.")
            try:
                parsed_start = datetime.fromisoformat(started_at.replace("Z", "+00:00"))
            except (ValueError, AttributeError):
                raise ValueError("Normalized Twitch stream-online event has an invalid start time.") from None
            if parsed_start.tzinfo is None or parsed_start.utcoffset() is None:
                raise ValueError("Normalized Twitch stream-online start time must include a timezone.")
        else:
            if "stream_type" in data or "started_at" in data:
                raise ValueError("Normalized Twitch stream-offline event contains online-only fields.")
            offline_at = event.occurred_at
            try:
                parsed_offline = datetime.fromisoformat(offline_at.replace("Z", "+00:00"))
            except (ValueError, AttributeError):
                raise ValueError("Normalized Twitch stream-offline event has an invalid timestamp.") from None
            if parsed_offline.tzinfo is None or parsed_offline.utcoffset() is None:
                raise ValueError("Normalized Twitch stream-offline timestamp must include a timezone.")
        return {
            "timestamp": event.occurred_at, "source": "Twitch", "type": expected,
            "delivery_id": event.delivery_id,
            "data": {
                "broadcaster": {
                    "userId": event.channel_id,
                    "userLogin": data.get("broadcaster_user_login"),
                    "userName": data.get("broadcaster_user_name"),
                },
                "meta": {"provider": "twitch", "delivery_id": event.delivery_id,
                         "channel_id": event.channel_id, "account_id": event.account_id},
                "stream": data,
            },
        }
    if event.event_type != "channel.chat.message":
        raise ValueError("Unsupported normalized Twitch event type.")
    data = event.data
    text = data.get("message")
    user_id = data.get("user_id")
    login = data.get("user_login")
    display_name = data.get("user_name")
    if (not isinstance(text, str) or not text.strip() or len(text) > 500
            or not isinstance(user_id, str) or not user_id):
        raise ValueError("Normalized Twitch chat event is incomplete or exceeds Twitch message limits.")
    message_id = data.get("message_id")
    if (not isinstance(message_id, str) or not message_id or len(message_id) > 256
            or any(ord(char) < 33 or ord(char) == 127
                   or 0xD800 <= ord(char) <= 0xDFFF for char in message_id)):
        raise ValueError("Normalized Twitch chat message identity is missing or invalid.")
    if event.actor_id is not None and event.actor_id != user_id:
        raise ValueError("Normalized Twitch chat event actor does not match the chatter identity.")
    if login is not None and not isinstance(login, str):
        raise ValueError("Normalized Twitch login is invalid.")
    if display_name is not None and not isinstance(display_name, str):
        raise ValueError("Normalized Twitch display name is invalid.")
    twitch_message_type = data.get("twitch_message_type")
    if twitch_message_type is not None and twitch_message_type not in {
        "text", "channel_points_highlighted", "channel_points_sub_only",
        "power_ups_message_effect", "power_ups_gigantified_emote",
    }:
        raise ValueError("Normalized Twitch chat message type is invalid.")
    first_message = data.get("chatter_is_first_time")
    if first_message is None:
        first_message = data.get("first_message")
    if first_message is not None and type(first_message) is not bool:
        raise ValueError("Normalized Twitch first-message flag is invalid.")
    fragments = data.get("message_fragments", [])
    if not isinstance(fragments, list) or len(fragments) > 100:
        raise ValueError("Normalized Twitch chat fragments are invalid.")
    for fragment in fragments:
        if type(fragment) is not dict:
            raise ValueError("Normalized Twitch chat fragment is invalid.")
        fragment_type, fragment_text = fragment.get("type"), fragment.get("text")
        if (fragment_type not in {"text", "cheermote", "emote", "mention"}
                or not isinstance(fragment_text, str) or len(fragment_text) > 4096
                or any(ord(char) < 32 and char not in "\\t\\n\\r" or ord(char) == 127
                       or 0xD800 <= ord(char) <= 0xDFFF for char in fragment_text)):
            raise ValueError("Normalized Twitch chat fragment type or text is invalid.")
        metadata_key = {
            "cheermote": "cheermote", "emote": "emote", "mention": "mention",
        }.get(fragment_type)
        if metadata_key is not None:
            metadata = fragment.get(metadata_key)
            if type(metadata) is not dict:
                raise ValueError("Normalized Twitch chat fragment metadata is invalid.")
            if metadata_key == "cheermote":
                if (not isinstance(metadata.get("prefix"), str) or not metadata["prefix"]
                        or type(metadata.get("bits")) is not int or metadata["bits"] < 1
                        or type(metadata.get("tier")) is not int or metadata["tier"] < 1):
                    raise ValueError("Normalized Twitch cheermote metadata is invalid.")
            elif metadata_key == "emote":
                if not isinstance(metadata.get("id"), str) or not metadata["id"]:
                    raise ValueError("Normalized Twitch emote metadata is invalid.")
                for key in ("emote_set_id", "owner_id"):
                    if key in metadata and not isinstance(metadata[key], str):
                        raise ValueError("Normalized Twitch emote metadata is invalid.")
                if ("format" in metadata and
                        (not isinstance(metadata["format"], list)
                         or any(not isinstance(item, str) for item in metadata["format"]))):
                    raise ValueError("Normalized Twitch emote formats are invalid.")
            elif not isinstance(metadata.get("user_id"), str) or not metadata["user_id"]:
                raise ValueError("Normalized Twitch mention metadata is invalid.")
    try:
        if len(json.dumps(fragments, ensure_ascii=False, allow_nan=False).encode("utf-8")) > 16_384:
            raise ValueError("Normalized Twitch chat fragments exceed the supported size.")
    except (TypeError, ValueError, UnicodeError, RecursionError):
        raise ValueError("Normalized Twitch chat fragments are invalid.") from None
    bits = data.get("bits")
    if bits is not None and (type(bits) is not int or not 1 <= bits <= 2_147_483_647):
        raise ValueError("Normalized Twitch chat cheer bits are invalid.")
    reply = data.get("reply")
    runtime_reply = {}
    if reply is not None:
        reply_fields = (
            ("parent_message_id", 256, False),
            ("parent_user_id", 32, False),
            ("parent_user_login", 256, False),
            ("parent_user_name", 256, False),
            ("parent_message_body", 5000, True),
            ("thread_message_id", 256, False),
            ("thread_user_id", 32, False),
        )
        if type(reply) is not dict:
            raise ValueError("Normalized Twitch chat reply context is invalid.")
        for field, maximum, allow_empty in reply_fields:
            value = reply.get(field)
            if (not isinstance(value, str) or len(value) > maximum
                    or (not allow_empty and not value.strip())
                    or any(ord(char) < 32 or ord(char) == 127
                           or 0xD800 <= ord(char) <= 0xDFFF for char in value)):
                raise ValueError("Normalized Twitch chat reply context is incomplete or invalid.")
        runtime_reply = {
            "parentMessageId": reply["parent_message_id"],
            "parentUserId": reply["parent_user_id"],
            "parentUserLogin": reply["parent_user_login"],
            "parentUserName": reply["parent_user_name"],
            "parentMessageBody": reply["parent_message_body"],
            "threadMessageId": reply["thread_message_id"],
            "threadUserId": reply["thread_user_id"],
        }
    user = {"userId": user_id}
    if login:
        user["userLogin"] = login
    if display_name:
        user["userName"] = display_name
    roles = data.get("roles", [])
    allowed_roles = {"broadcaster", "moderator", "vip", "subscriber", "founder"}
    if (not isinstance(roles, list) or len(roles) > 16
            or any(not isinstance(role, str) or role not in allowed_roles for role in roles)):
        raise ValueError("Normalized Twitch chat roles are invalid.")
    # Canonicalize role evidence once at the provider boundary. Preserve only
    # the supported lower-case Twitch role vocabulary and remove duplicates;
    # absent roles remain an empty list and never imply subscriber privileges.
    user["roles"] = sorted(set(roles))
    badges = data.get("badges", [])
    if (type(badges) is not list or len(badges) > 100
            or any(type(badge) is not dict
                   or not isinstance(badge.get("set_id"), str)
                   or not isinstance(badge.get("id"), str)
                   or not isinstance(badge.get("info", ""), str)
                   for badge in badges)):
        raise ValueError("Normalized Twitch chat badges are invalid.")
    user["badges"] = [
        {"set_id": badge["set_id"], "id": badge["id"],
         "info": badge.get("info", "")}
        for badge in badges
    ]
    color = data.get("color")
    if (color is not None and (not isinstance(color, str) or len(color) > 16
            or (color and (len(color) != 7 or not color.startswith("#")
                or any(char not in "0123456789abcdefABCDEF" for char in color[1:]))))):
        raise ValueError("Normalized Twitch chat color is invalid.")
    if color is not None:
        user["color"] = color
    actor_identity = _runtime_actor_identity(event, user_id)
    if actor_identity is not None:
        user["identity"] = actor_identity
    return {
        "timestamp": event.occurred_at,
        "source": "Twitch",
        "type": "ChatMessage",
        "delivery_id": event.delivery_id,
        "data": {
            "message": {
                "text": text, "message_id": message_id,
                "fragments": copy.deepcopy(fragments),
                **({"bits": bits} if bits is not None else {}),
                "message_type": "chat",
                **({"twitch_message_type": twitch_message_type}
                   if twitch_message_type is not None else {}),
            },
            "reply": runtime_reply,
            "user": user,
            "first_message": first_message,
            "meta": {"provider": "twitch", "delivery_id": event.delivery_id,
                     "channel_id": event.channel_id, "account_id": event.account_id},
        },
    }


def normalized_twitch_event_to_runtime(event: NormalizedEvent) -> dict:
    """Return a runtime envelope with consistent, canonical Twitch event metadata."""
    runtime = _normalized_twitch_event_to_runtime(event)
    data = runtime.get("data")
    if not isinstance(data, dict):
        raise ValueError("Normalized Twitch runtime payload must contain an object data field.")
    # The specialized mapper may retain nested dictionaries from the immutable
    # normalized event. Copy every object this boundary enriches so producing
    # a runtime envelope never mutates the source EventSub record.
    try:
        data = copy.deepcopy(data)
    except RecursionError:
        raise ValueError("Normalized Twitch runtime payload exceeds the supported nesting depth.") from None
    runtime["data"] = data
    # Every native event gets the same broadcaster identity at the runtime
    # boundary, including event families whose specialized mapper only emits
    # flat EventSub fields. Keep specialized display fields when available.
    broadcaster = data.get("broadcaster")
    if broadcaster is None:
        broadcaster = {}
        data["broadcaster"] = broadcaster
    elif not isinstance(broadcaster, dict):
        raise ValueError("Normalized Twitch broadcaster identity must be an object.")
    else:
        broadcaster = dict(broadcaster)
        data["broadcaster"] = broadcaster
    existing_broadcaster_id = broadcaster.get("userId")
    if (existing_broadcaster_id is not None
            and existing_broadcaster_id != event.channel_id):
        raise ValueError("Normalized Twitch broadcaster identity does not match event channel.")
    broadcaster["userId"] = event.channel_id
    for target_key, source_key in (
        ("userLogin", "broadcaster_user_login"),
        ("userName", "broadcaster_user_name"),
    ):
        value = broadcaster.get(target_key)
        if value is None:
            value = data.get(source_key)
            if value is not None:
                broadcaster[target_key] = value
        if value is not None and (
                not isinstance(value, str) or not value.strip() or len(value) > 256):
            raise ValueError("Normalized Twitch broadcaster display identity is invalid.")

    meta = data.get("meta")
    if meta is None:
        meta = {}
    elif not isinstance(meta, dict):
        raise ValueError("Normalized Twitch runtime metadata must be an object.")
    else:
        meta = dict(meta)
    meta.update({
        "provider": "twitch",
        "platform": "twitch",
        "event_type": event.event_type,
        "delivery_id": event.delivery_id,
        "channel_id": event.channel_id,
        "account_id": event.account_id,
    })
    data["meta"] = meta
    # The normalized event envelope is the single source of truth for actor
    # attribution. Apply it after every specialized mapper so no event family
    # can omit the actor or let provider payload fields spoof it.
    data["actor_id"] = event.actor_id
    return runtime


class NativeTwitchProviderAdapter:
    """Provider lifecycle boundary; callbacks must enqueue and return promptly."""

    PROVIDER_KEY = "twitch"

    def __init__(
        self,
        *,
        data_dir,
        broadcaster_user_id: str,
        on_event: Callable[[NormalizedEvent], bool | EventAdmissionOutcome | None],
        on_status=None,
        oauth_client: TwitchUserOAuthClient | None = None,
        broadcaster_oauth_client=None,
        subscription_client=None,
        websocket_client=None,
        chat_sender=None,
        moderation_oauth_client=None,
        moderation_client=None,
        redemption_status_store=None,
        redemption_reconcile_interval: int = 300,
    ):
        if not isinstance(broadcaster_user_id, str) or not broadcaster_user_id.strip() or len(broadcaster_user_id) > 256:
            raise ValueError("A verified Twitch broadcaster user ID is required.")
        if not callable(on_event):
            raise ValueError("A normalized event callback is required.")
        self.data_dir = data_dir
        # Serialize complete adapter connect/disconnect transactions.
        self._lifecycle_lock = threading.RLock()
        if type(redemption_reconcile_interval) is not int or not 30 <= redemption_reconcile_interval <= 86400:
            raise ValueError("Redemption reconciliation interval must be 30 to 86400 seconds.")
        self._redemption_reconcile_interval = redemption_reconcile_interval
        self._redemption_reconcile_cursor = 0
        self._redemption_reconcile_item_cursors: dict[str, int] = {}
        self._redemption_reconcile_stop = threading.Event()
        self._redemption_reconcile_thread = None
        self._redemption_reconcile_lock = threading.RLock()
        # A checkpoint represents one API work unit; only one reconciliation
        # pass may inspect, apply and clear it at a time.
        self._redemption_reconcile_run_lock = threading.Lock()
        self._redemption_reconcile_health = {
            "state": "stopped", "last_run": None, "last_successful_run": None,
            "next_run_at": None, "runs_completed": 0, "consecutive_failures": 0,
            "last_result": None,
        }
        self._redemption_status_store = redemption_status_store or TwitchRedemptionStatusStore(
            Path(data_dir) / "twitch_redemption_status.json"
        )
        # Serialize delivery admission so concurrent duplicate EventSub frames
        # cannot both reach the runtime callback before their IDs are recorded.
        self._event_delivery_lock = threading.RLock()
        # A callback may enqueue successfully while the subsequent ledger
        # write fails. Retain the original event so EventSub retries finish
        # persistence without enqueueing a second execution.
        self._pending_redemption_deliveries: dict[str, NormalizedEvent] = {}
        self._pending_redemption_delivery_limit = 1024
        self._redemption_recovery_lock = threading.RLock()
        self._redemption_recovery_health = {
            "last_attempt_at": None, "last_success_at": None,
            "pending": 0, "recovered": 0, "failed": 0,
            "failure_types": {}, "last_error": None,
        }
        self.broadcaster_user_id = broadcaster_user_id.strip()
        self.on_event = on_event
        self.on_status = on_status or (lambda _state, _detail="": None)
        self.oauth = oauth_client or TwitchUserOAuthClient(data_dir)
        self.broadcaster_oauth = broadcaster_oauth_client
        credentials = read_twitch_credentials(data_dir)
        if credentials is None:
            raise ValueError("Twitch application credentials are not configured.")
        self.client_id = credentials["client_id"]
        self._subscription_client = subscription_client or TwitchEventSubSubscriptionClient(
            self.client_id, self.oauth
        )
        self._broadcaster_subscription_client = None
        self._moderator_subscription_client = None
        self._chat_sender = chat_sender or TwitchChatSender(
            self.client_id, self.oauth, self.broadcaster_user_id,
            broadcaster_token_provider=self.broadcaster_oauth,
            metrics_path=Path(data_dir) / "twitch-chat-delivery-metrics.json",
        )
        self._moderation_oauth = moderation_oauth_client
        self._moderation_client = moderation_client or (
            TwitchModerationClient(data_dir, self.broadcaster_user_id, moderation_oauth_client)
            if moderation_oauth_client is not None else None
        )
        self._raid_client = (
            TwitchModerationClient(data_dir, self.broadcaster_user_id, broadcaster_oauth_client)
            if broadcaster_oauth_client is not None else None
        )
        self._websocket = websocket_client
        self._broadcaster_websocket = None
        self._reward_catalog_lock = threading.RLock()
        self._reward_catalog_cache: list[dict] = []
        self._reward_catalog_cached_at = 0.0
        self._lifecycle_reporter = None
        self._identity = ProviderIdentity(
            provider=self.PROVIDER_KEY,
            platform="twitch",
            account_id=self.broadcaster_user_id,
        )
        self._recover_pending_redemption_deliveries()

    @property
    def identity(self) -> ProviderIdentity:
        return self._identity

    def _persist_redemption_delivery(self, event: NormalizedEvent) -> None:
        data = event.data if isinstance(event.data, dict) else {}
        reward = data.get("reward")
        if not isinstance(reward, dict):
            raise ValueError("Twitch redemption event is missing its reward identity.")
        kind = ("creation" if event.event_type == "channel.reward_redemption"
                else "update")
        timestamp = event.occurred_at or ""
        common = {
            "broadcaster_id": self.broadcaster_user_id,
            "redemption_id": data.get("redemption_id"),
            "reward_id": reward.get("id"),
            "status": data.get("status"),
            "delivery_id": event.delivery_id,
        }
        self._redemption_status_store.stage_pending_delivery(
            kind=kind, broadcaster_id=common["broadcaster_id"],
            redemption_id=common["redemption_id"], reward_id=common["reward_id"],
            status=common["status"], delivery_id=event.delivery_id,
            updated_at=timestamp,
        )
        # Apply the state mutation, acknowledge the delivery and remove the
        # pending journal entry in one durable write. A crash can therefore
        # leave either the staged event or the fully committed event, never an
        # applied state with an unacknowledged journal entry.
        self._redemption_status_store.commit_pending_delivery(event.delivery_id)

    def _recover_pending_redemption_deliveries(self) -> int:
        """Retry in-memory admissions and the durable journal in bounded batches."""
        attempted_at = datetime.now().astimezone().isoformat()
        # A runtime queue admission can succeed before the durable redemption
        # journal write fails. EventSub treats a callback exception as an
        # ambiguous terminal outcome and checkpoints its delivery ID, so that
        # event will not necessarily be replayed. Keep the original payload in
        # memory and retry it here instead of relying on a provider retry.
        memory_recovered = 0
        with self._event_delivery_lock:
            memory_batch = list(islice(
                self._pending_redemption_deliveries.items(), 1024,
            ))
            for delivery_id, pending_event in memory_batch:
                try:
                    self._persist_redemption_delivery(pending_event)
                except Exception:
                    # Retain the original event for the next reconciliation
                    # cycle. Durable journal recovery below may still complete
                    # a partially successful stage/commit operation.
                    continue
                self._pending_redemption_deliveries.pop(delivery_id, None)
                memory_recovered += 1

        try:
            # Do not nest the recovery lock with the event-delivery lock:
            # _receive_normalized_event may call this method re-entrantly while
            # holding the event lock, so a reverse lock order would deadlock.
            with self._redemption_recovery_lock:
                recovery = self._redemption_status_store.recover_pending_deliveries(limit=1024)

            # If a memory retry staged successfully but its commit failed, the
            # durable journal may have completed it in this pass. Remove that
            # in-memory copy once the delivery is durable.
            memory_failures = {}
            durable_pending_ids = set(self._redemption_status_store.pending_deliveries())
            with self._event_delivery_lock:
                for delivery_id in list(islice(
                        self._pending_redemption_deliveries, 1024)):
                    try:
                        committed = self._redemption_status_store.has_delivery(delivery_id)
                    except Exception as exc:
                        name = type(exc).__name__[:64]
                        memory_failures[name] = memory_failures.get(name, 0) + 1
                        continue
                    if committed:
                        self._pending_redemption_deliveries.pop(delivery_id, None)
                    elif delivery_id not in durable_pending_ids:
                        # If the durable journal still owns this delivery,
                        # recover_pending_deliveries already accounts for its
                        # failed commit. Do not count the same failure twice.
                        memory_failures["PersistenceError"] = (
                            memory_failures.get("PersistenceError", 0) + 1
                        )

            recovered = memory_recovered + sum(
                outcome not in {"missing", "duplicate", "error"}
                for outcome in recovery["results"]
            )
            failed = recovery["failed"] + sum(memory_failures.values())
            failure_types = dict(recovery["failure_types"])
            for name, count in memory_failures.items():
                failure_types[name] = failure_types.get(name, 0) + count
            with self._redemption_recovery_lock:
                self._redemption_recovery_health.update({
                    "last_attempt_at": attempted_at,
                    "last_success_at": (datetime.now().astimezone().isoformat()
                                        if failed == 0 else
                                        self._redemption_recovery_health["last_success_at"]),
                    "pending": self._pending_redemption_delivery_count(),
                    "recovered": recovered,
                    "failed": failed,
                    "failure_types": failure_types,
                    "last_error": next(iter(failure_types), None) if failed else None,
                })
            return recovered
        except Exception as exc:
            try:
                pending = self._pending_redemption_delivery_count()
            except Exception:
                pending = None
            with self._redemption_recovery_lock:
                self._redemption_recovery_health.update({
                    "last_attempt_at": attempted_at,
                    "pending": pending,
                    "failed": max(1, self._redemption_recovery_health["failed"]),
                    "failure_types": {type(exc).__name__[:64]: 1},
                    "last_error": type(exc).__name__[:64],
                })
            return 0

    def _pending_redemption_delivery_count(self) -> int:
        """Count unique pending IDs across durable and in-memory recovery state."""
        durable_ids = set(self._redemption_status_store.pending_deliveries())
        with self._event_delivery_lock:
            memory_ids = set(self._pending_redemption_deliveries)
        return len(durable_ids | memory_ids)

    def redemption_delivery_recovery_health(self) -> dict:
        """Return a detached, identity-free recovery diagnostic snapshot."""
        with self._redemption_recovery_lock:
            snapshot = copy.deepcopy(self._redemption_recovery_health)
        try:
            snapshot["pending"] = self._pending_redemption_delivery_count()
        except Exception as exc:
            snapshot["pending"] = None
            snapshot["last_error"] = type(exc).__name__[:64]
        return snapshot

    def retry_pending_redemption_recovery(self) -> dict:
        """Retry pending journal entries and return the updated diagnostic snapshot."""
        self._recover_pending_redemption_deliveries()
        return self.redemption_delivery_recovery_health()

    def _receive_normalized_event(self, event: NormalizedEvent) -> bool | EventAdmissionOutcome | None:
        """Admit verified events and recover persistence without duplicate enqueue."""
        if (not isinstance(event, NormalizedEvent)
                or event.provider != self.PROVIDER_KEY
                or event.platform != "twitch"
                or event.account_id != self.broadcaster_user_id
                or event.channel_id != self.broadcaster_user_id):
            return EventAdmissionOutcome.REJECTED
        with self._event_delivery_lock:
            if event.event_type in {"channel.reward_redemption", "channel.reward_redemption_update"}:
                pending = self._pending_redemption_deliveries.get(event.delivery_id)
                if pending is not None:
                    # Use the exact payload already admitted to the runtime;
                    # never let a retry with a reused ID change its meaning.
                    self._persist_redemption_delivery(pending)
                    self._pending_redemption_deliveries.pop(event.delivery_id, None)
                    return
                if event.delivery_id in self._redemption_status_store.pending_deliveries():
                    # Already admitted by an earlier process; only finish the
                    # durable status commit, never enqueue the retry twice.
                    self._recover_pending_redemption_deliveries()
                    return
                if self._redemption_status_store.has_delivery(event.delivery_id):
                    return
                data = event.data if isinstance(event.data, dict) else {}
                reward = data.get("reward")
                if not isinstance(reward, dict):
                    raise ValueError("Twitch redemption event is missing its reward identity.")
                common = {
                    "broadcaster_id": self.broadcaster_user_id,
                    "redemption_id": data.get("redemption_id"),
                    "reward_id": reward.get("id"),
                    "status": data.get("status"),
                    "delivery_id": event.delivery_id,
                }
                if event.event_type == "channel.reward_redemption":
                    self._redemption_status_store.validate_creation(
                        **common, created_at=event.occurred_at or "",
                    )
                else:
                    self._redemption_status_store.validate_update(
                        **common, updated_at=event.occurred_at or "",
                    )
                if len(self._pending_redemption_deliveries) >= self._pending_redemption_delivery_limit:
                    raise RuntimeError("Twitch redemption persistence recovery is at capacity.")
                # Reserve the original payload before callback admission. If
                # callback raises, remove it; if ledger persistence raises,
                # retain it for the next EventSub retry.
                self._pending_redemption_deliveries[event.delivery_id] = event
                try:
                    admitted = self.on_event(event)
                except BaseException:
                    self._pending_redemption_deliveries.pop(event.delivery_id, None)
                    raise
                if admitted is False or admitted is EventAdmissionOutcome.RETRY:
                    # This is an explicit no-admission result, not an ambiguous
                    # callback failure. Release the reservation and let EventSub
                    # retain the delivery for a bounded retry when queue capacity
                    # becomes available.
                    self._pending_redemption_deliveries.pop(event.delivery_id, None)
                    return admitted
                if admitted is EventAdmissionOutcome.REJECTED:
                    # A terminal scope/session/payload rejection is not an
                    # accepted redemption. Do not write its status or delivery
                    # marker; EventSub will durably deduplicate the rejection.
                    self._pending_redemption_deliveries.pop(event.delivery_id, None)
                    return admitted
                self._persist_redemption_delivery(event)
                self._pending_redemption_deliveries.pop(event.delivery_id, None)
                return

            # Serialize every normalized event admission, not only
            # redemption deliveries. This prevents a concurrent lifecycle or
            # chat callback from overtaking a redemption callback while its
            # durable admission journal is being committed.
            # Preserve the transport's explicit no-admission signal. Raising
            # here would make EventSub classify a known queue rejection as an
            # ambiguous callback failure and permanently deduplicate the event.
            return self.on_event(event)

    @property
    def is_connected(self) -> bool:
        # Lifecycle readiness is deliberately stricter than transport-worker
        # liveness. Reconnecting/handoff means the worker still exists, but
        # the provider is not currently ready to accept event/output work.
        return self._websocket is not None and self._websocket.state == "connected"

    @property
    def state(self) -> str:
        return self._websocket.state if self._websocket is not None else "stopped"

    def diagnostics(self) -> dict[str, object]:
        """Expose only bounded EventSub and chat-delivery operational counters."""
        def chat_delivery_cooldown() -> dict[str, object]:
            reader = getattr(self._chat_sender, "cooldown_health", None)
            try:
                raw = reader() if callable(reader) else {}
            except BaseException:
                raw = {}
            remaining = raw.get("remaining_seconds") if isinstance(raw, dict) else None
            if (isinstance(remaining, bool) or not isinstance(remaining, (int, float))
                    or not 0 <= remaining <= 86400 or not math.isfinite(remaining)):
                return {"active": False, "remaining_seconds": 0.0}
            return {
                "active": raw.get("active") is True and remaining > 0,
                "remaining_seconds": round(float(remaining), 1),
            }

        def chat_delivery_metrics() -> dict[str, int]:
            reader = getattr(self._chat_sender, "delivery_health", None)
            try:
                raw = reader() if callable(reader) else {}
            except BaseException:
                raw = {}
            names = ("attempts", "sent", "rejected", "retryable_failure",
                     "permanent_failure", "unknown")
            result = {}
            for name in names:
                value = raw.get(name) if isinstance(raw, dict) else None
                result[name] = value if type(value) is int and 0 <= value <= 2147483647 else 0
            return result

        websocket = self._websocket
        diagnostic_reader = getattr(websocket, "diagnostics", None)
        if not callable(diagnostic_reader):
            return {
                "chat_delivery_cooldown": chat_delivery_cooldown(),
                "chat_delivery_metrics": chat_delivery_metrics(),
                "transport": "eventsub",
                "state": "unavailable",
                "worker_alive": False,
                "registered_socket_count": 0,
                "pending_socket_close_count": 0,
                "socket_close_error_count": 0,
                "socket_close_error": "",
                "socket_close_error_types": [],
                "shutdown_detail": "none",
            }
        try:
            snapshot = diagnostic_reader()
        except BaseException:
            return {
                "chat_delivery_cooldown": chat_delivery_cooldown(),
                "chat_delivery_metrics": chat_delivery_metrics(),
                "transport": "eventsub",
                "state": "unavailable",
                "worker_alive": False,
                "registered_socket_count": 0,
                "pending_socket_close_count": 0,
                "socket_close_error_count": 0,
                "socket_close_error": "",
                "socket_close_error_types": [],
                "shutdown_detail": "diagnostics_unavailable",
            }
        if not isinstance(snapshot, dict):
            snapshot = {}
        broadcaster_worker = self._broadcaster_websocket
        broadcaster_reader = getattr(broadcaster_worker, "diagnostics", None)
        if callable(broadcaster_reader):
            try:
                broadcaster_snapshot = broadcaster_reader()
            except BaseException:
                broadcaster_snapshot = {}
            if isinstance(broadcaster_snapshot, dict):
                snapshot = dict(snapshot)
                for field in ("optional_subscription_status",
                              "optional_subscription_retry_state",
                              "optional_subscription_retry_details"):
                    primary = snapshot.get(field)
                    secondary = broadcaster_snapshot.get(field)
                    merged = dict(primary) if isinstance(primary, dict) else {}
                    if isinstance(secondary, dict):
                        merged.update(secondary)
                    snapshot[field] = merged
                for field, limit in (("optional_recovery_history", 32),
                                     ("optional_recovery_history_archive", 128),
                                     ("subscription_revocations", 32)):
                    primary = snapshot.get(field)
                    secondary = broadcaster_snapshot.get(field)
                    left = primary if isinstance(primary, list) else []
                    right = secondary if isinstance(secondary, list) else []
                    snapshot[field] = (left + right)[-limit:]
                snapshot["broadcaster_subscriptions_status"] = (
                    broadcaster_snapshot.get("broadcaster_subscriptions_status", "unknown")
                )
                snapshot["broadcaster_subscriptions_error"] = (
                    broadcaster_snapshot.get("broadcaster_subscriptions_error", "")
                )
                snapshot["broadcaster_eventsub_state"] = broadcaster_snapshot.get("state", "unknown")
                snapshot["broadcaster_eventsub_worker_alive"] = (
                    broadcaster_snapshot.get("worker_alive") is True
                )
        state = snapshot.get("state")
        if (not isinstance(state, str)
                or state not in {"connecting", "awaiting_welcome", "subscribing", "connected",
                                 "reconnecting", "stopping", "stopped",
                                 "authorization_revoked", "authorization_error"}):
            state = "unknown"
        shutdown_detail = snapshot.get("shutdown_detail")
        if (not isinstance(shutdown_detail, str)
                or shutdown_detail not in {"socket_close_pending", "socket_close_failed",
                                           "worker_stopping", "stopped", "none"}):
            shutdown_detail = "unknown"
        def bounded_count(name):
            value = snapshot.get(name)
            return value if type(value) is int and 0 <= value <= 1024 else 0
        close_error_count = bounded_count("socket_close_error_count")
        raw_types = snapshot.get("socket_close_error_types", [])
        if isinstance(raw_types, (list, tuple)):
            close_error_types = sorted({
                item for item in raw_types
                if isinstance(item, str) and item.isalnum() and len(item) <= 80
            })[:16]
        else:
            close_error_types = []
        legacy_error = snapshot.get("socket_close_error")
        if (not isinstance(legacy_error, str) or len(legacy_error) > 80
                or not legacy_error.isalnum()):
            legacy_error = ""
        # A partial/older diagnostic producer may expose only the legacy
        # scalar. Never let a positive failure count become an empty summary.
        if close_error_count and not close_error_types:
            close_error_types = [legacy_error or "UnknownError"]
        if not close_error_count:
            close_error_types = []
            legacy_error = ""
        elif legacy_error not in close_error_types:
            legacy_error = close_error_types[0]
        raw_connection_history = snapshot.get("connection_history")
        connection_states = {
            "connecting", "awaiting_welcome", "subscribing", "connected",
            "reconnecting", "stopping", "stopped", "authorization_revoked",
            "authorization_error", "unavailable", "unknown", "error",
            "failed", "connection_error",
        }
        connection_history = []
        if isinstance(raw_connection_history, list):
            for item in raw_connection_history[-64:]:
                if not isinstance(item, dict):
                    continue
                at, previous, current, category = (
                    item.get("at"), item.get("from"), item.get("to"), item.get("category"),
                )
                if (isinstance(at, str) and 0 < len(at) <= 40
                        and not any(ord(char) < 32 for char in at)
                        and isinstance(previous, str) and previous in connection_states
                        and isinstance(current, str) and current in connection_states
                        and isinstance(category, str)
                        and category in {"authorization", "connection", "recovered",
                                         "lifecycle", "transport", "state_change"}):
                    connection_history.append({
                        "at": at, "from": previous, "to": current, "category": category,
                    })
        raw_connection_duration = snapshot.get("connection_duration")
        connection_duration = {}
        if isinstance(raw_connection_duration, dict):
            current_state = raw_connection_duration.get("state")
            if isinstance(current_state, str) and current_state in connection_states:
                connection_duration["state"] = current_state
                state_since = raw_connection_duration.get("state_since")
                if isinstance(state_since, str) and 0 < len(state_since) <= 40 and not any(ord(char) < 32 for char in state_since):
                    connection_duration["state_since"] = state_since
                for field in ("state_duration_seconds", "session_uptime_seconds", "outage_duration_seconds"):
                    value = raw_connection_duration.get(field)
                    if value is None or (type(value) in (int, float) and 0 <= value <= 315360000 and math.isfinite(value)):
                        connection_duration[field] = round(float(value), 1) if value is not None else None
        raw_connection_reliability = snapshot.get("connection_reliability")
        connection_reliability = {}
        if isinstance(raw_connection_reliability, dict):
            reliability_valid = True
            for field in ("sample_sessions", "sample_outages", "history_window"):
                value = raw_connection_reliability.get(field)
                if type(value) is not int or not 0 <= value <= 64:
                    reliability_valid = False
                    break
                connection_reliability[field] = value
            for field in ("average_session_uptime_seconds", "average_outage_seconds", "longest_outage_seconds"):
                value = raw_connection_reliability.get(field)
                if value is None:
                    connection_reliability[field] = None
                elif type(value) in (int, float) and 0 <= value <= 315360000 and math.isfinite(value):
                    connection_reliability[field] = round(float(value), 1)
                else:
                    reliability_valid = False
                    break
            if not reliability_valid:
                connection_reliability = {}
        connection_storage = snapshot.get("connection_history_storage")
        if not isinstance(connection_storage, dict):
            connection_storage = {}
        connection_storage_status = connection_storage.get("status")
        if (not isinstance(connection_storage_status, str)
                or connection_storage_status not in {"ready", "healthy", "degraded"}):
            connection_storage_status = "unknown"
        connection_storage_failures = connection_storage.get("failures")
        if type(connection_storage_failures) is not int or not 0 <= connection_storage_failures <= 2147483647:
            connection_storage_failures = 0
        return {
            "connection_history": connection_history,
            "connection_duration": connection_duration,
            "connection_reliability": connection_reliability,
            "connection_transition_count": (
                snapshot.get("connection_transition_count")
                if type(snapshot.get("connection_transition_count")) is int
                and 0 <= snapshot.get("connection_transition_count") <= 2147483647 else 0
            ),
            "connection_history_storage": {
                "status": connection_storage_status,
                "failures": connection_storage_failures,
                "dirty": connection_storage.get("dirty") is True,
            },
            "chat_delivery_cooldown": chat_delivery_cooldown(),
                "chat_delivery_metrics": chat_delivery_metrics(),
            "transport": "eventsub",
            "state": state,
            "worker_alive": snapshot.get("worker_alive") is True,
            "broadcaster_eventsub_state": (
                snapshot.get("broadcaster_eventsub_state")
                if isinstance(snapshot.get("broadcaster_eventsub_state"), str)
                and snapshot.get("broadcaster_eventsub_state") in {
                    "connecting", "awaiting_welcome", "subscribing", "connected",
                    "reconnecting", "stopping", "stopped", "authorization_revoked",
                    "authorization_error", "unknown",
                } else "not_configured"
            ),
            "broadcaster_eventsub_worker_alive": (
                snapshot.get("broadcaster_eventsub_worker_alive") is True
            ),
            "registered_socket_count": bounded_count("registered_socket_count"),
            "pending_socket_close_count": bounded_count("pending_socket_close_count"),
            "socket_close_error_count": close_error_count,
            "socket_close_error": legacy_error,
            "socket_close_error_types": close_error_types,
            "shutdown_detail": shutdown_detail,
            "last_handoff_error": (
                snapshot.get("last_handoff_error")
                if isinstance(snapshot.get("last_handoff_error"), str)
                and snapshot.get("last_handoff_error").isalnum()
                and len(snapshot.get("last_handoff_error")) <= 80 else ""
            ),
            "handoff_failure_count": bounded_count("handoff_failure_count"),
            "optional_subscription_status": (
                snapshot.get("optional_subscription_status")
                if isinstance(snapshot.get("optional_subscription_status"), dict) else {}
            ),
            "optional_subscription_retry_state": (
                snapshot.get("optional_subscription_retry_state")
                if isinstance(snapshot.get("optional_subscription_retry_state"), dict) else {}
            ),
            "broadcaster_subscriptions_status": (
                snapshot.get("broadcaster_subscriptions_status")
                if isinstance(snapshot.get("broadcaster_subscriptions_status"), str)
                and snapshot.get("broadcaster_subscriptions_status") in {
                    "enabled", "partial", "unavailable", "not_configured"
                } else "unknown"
            ),
            "broadcaster_subscriptions_error": (
                snapshot.get("broadcaster_subscriptions_error")
                if isinstance(snapshot.get("broadcaster_subscriptions_error"), str)
                and len(snapshot.get("broadcaster_subscriptions_error")) <= 160 else ""
            ),
            "required_subscription_status": (
                dict(snapshot.get("required_subscription_status"))
                if isinstance(snapshot.get("required_subscription_status"), dict) else {
                    "status": "unknown", "reason": "",
                }
            ),
            "required_chat_retry_state": (
                dict(snapshot.get("required_chat_retry_state"))
                if isinstance(snapshot.get("required_chat_retry_state"), dict) else {
                    "attempts": 0, "status": "unknown",
                }
            ),
            "required_chat_next_retry_in": (
                snapshot.get("retry_scheduler", {}).get("required_next_retry_in")
                if isinstance(snapshot.get("retry_scheduler"), dict)
                and type(snapshot.get("retry_scheduler", {}).get("required_next_retry_in")) in {int, float}
                and 0 <= snapshot.get("retry_scheduler", {}).get("required_next_retry_in") <= 3600
                else None
            ),
            "retry_scheduler": (
                dict(snapshot.get("retry_scheduler"))
                if isinstance(snapshot.get("retry_scheduler"), dict) else {
                    "required_queued": 0, "optional_queued": 0,
                    "required_next_retry_in": None, "optional_next_retry_in": None,
                    "metrics": {},
                }
            ),
            "optional_subscription_retry_details": {
                str(key)[:256]: dict(value)
                for key, value in islice(snapshot.get("optional_subscription_retry_details", {}).items(), 128)
                if isinstance(key, str) and isinstance(value, dict)
            } if isinstance(snapshot.get("optional_subscription_retry_details"), dict) else {},
            "optional_recovery_history": (
                [dict(item) for item in snapshot.get("optional_recovery_history", [])[-32:]
                 if isinstance(item, dict)]
                if isinstance(snapshot.get("optional_recovery_history"), list) else []
            ),
            "optional_recovery_history_archive": (
                [dict(item) for item in snapshot.get("optional_recovery_history_archive", [])[-128:]
                 if isinstance(item, dict)]
                if isinstance(snapshot.get("optional_recovery_history_archive"), list) else []
            ),
            "subscription_revocations": [
                {
                    "type": item.get("type", "")[:160],
                    "status": item.get("status", "")[:40],
                    "family": item.get("family", "")[:80],
                    "resolved": item.get("resolved") is True,
                    "resolved_at": (
                        round(item.get("resolved_at"), 3)
                        if isinstance(item.get("resolved_at"), (int, float))
                        and not isinstance(item.get("resolved_at"), bool)
                        and math.isfinite(item.get("resolved_at"))
                        and item.get("resolved_at") >= 0 else None
                    ),
                    "recovery_action": (
                        item.get("recovery_action")
                        if isinstance(item.get("recovery_action"), str)
                        and item.get("recovery_action") in {
                            "reauthorize_account", "restore_subscription_access",
                            "restore_moderator_access", "update_subscription_version",
                            "automatic_retry", "manual_review",
                        } else "manual_review"
                    ),
                    "retry": {
                        "status": event_recovery.get(
                            f"{item.get('family')}:{item.get('type')}", {}
                        ).get("status", "idle"),
                        "attempts": event_recovery.get(
                            f"{item.get('family')}:{item.get('type')}", {}
                        ).get("attempts", 0),
                        "last": event_recovery.get(
                            f"{item.get('family')}:{item.get('type')}", {}
                        ).get("last", {"outcome": "none", "at": None, "duration_ms": None}),
                    },
                }
                for item in snapshot.get("subscription_revocations", [])[-32:]
                if isinstance(item, dict)
                and isinstance(item.get("type"), str)
                and isinstance(item.get("status"), str)
                and isinstance(item.get("family"), str)
            ] if isinstance(snapshot.get("subscription_revocations"), list) else [],
            "redemption_recovery": {
                "checkpoint_count": (
                    snapshot.get("notifications", {}).get("redemption_recovery_checkpoint_count", 0)
                    if isinstance(snapshot.get("notifications"), dict) else 0
                ),
                "interrupted_count": (
                    snapshot.get("notifications", {}).get("redemption_recovery_interrupted_count", 0)
                    if isinstance(snapshot.get("notifications"), dict) else 0
                ),
                "resumed_count": (
                    snapshot.get("notifications", {}).get("redemption_recovery_resumed_count", 0)
                    if isinstance(snapshot.get("notifications"), dict) else 0
                ),
                "rewards": [
                    {
                        "reward_id": reward_id[:128],
                        "first_seen": progress.get("first_seen"),
                        "last_seen": progress.get("last_seen"),
                        "interrupted": progress.get("interrupted") is True,
                    }
                    for reward_id, progress in islice(
                        snapshot.get("notifications", {}).get("redemption_recovery_progress", {}).items(), 20
                    )
                    if isinstance(reward_id, str) and isinstance(progress, dict)
                ] if isinstance(snapshot.get("notifications"), dict)
                  and isinstance(snapshot.get("notifications", {}).get("redemption_recovery_progress"), dict)
                  else [],
            },
        }

    def runtime_health(self) -> dict[str, object]:
        """Return a compact combined view of Twitch transport and recovery health."""
        transport_diagnostics = self.diagnostics()
        websocket = self._websocket
        reader = getattr(websocket, "diagnostics", None)
        try:
            snapshot = reader() if callable(reader) else {}
        except BaseException:
            snapshot = {}
        if not isinstance(snapshot, dict):
            snapshot = {}
        notifications = snapshot.get("notifications")
        if not isinstance(notifications, dict):
            notifications = {}
        inventory = snapshot.get("subscription_inventory")
        if not isinstance(inventory, dict):
            inventory = {}
        required_status = snapshot.get("required_subscription_status")
        if not isinstance(required_status, dict):
            required_status = {}
        retry_scheduler = snapshot.get("retry_scheduler")
        if not isinstance(retry_scheduler, dict):
            retry_scheduler = {}
        scheduler_metrics = retry_scheduler.get("metrics")
        if not isinstance(scheduler_metrics, dict):
            scheduler_metrics = {}
        raw_optional_worker_errors = scheduler_metrics.get("optional_worker_errors")
        optional_worker_errors = (
            raw_optional_worker_errors
            if type(raw_optional_worker_errors) is int
            and 0 <= raw_optional_worker_errors <= 2**31 - 1 else 0
        )
        optional_worker_last_error = scheduler_metrics.get("last_optional_worker_error")
        if (not isinstance(optional_worker_last_error, str)
                or len(optional_worker_last_error) > 80
                or not optional_worker_last_error.isascii()
                or not optional_worker_last_error.replace("_", "").isalnum()):
            optional_worker_last_error = ""
        retry_details = snapshot.get("optional_subscription_retry_details")
        if not isinstance(retry_details, dict):
            retry_details = {}
        optional_history = snapshot.get("optional_recovery_history")
        if not isinstance(optional_history, list):
            optional_history = []
        required_history = snapshot.get("required_chat_recovery_history")
        if not isinstance(required_history, list):
            required_history = []

        def bounded_count(value: object, maximum: int = 100_000) -> int:
            return value if type(value) is int and 0 <= value <= maximum else 0

        def count(name: str, maximum: int = 1_000_000_000) -> int:
            value = notifications.get(name)
            return value if type(value) is int and 0 <= value <= maximum else 0

        storage = snapshot.get("connection_history_storage")
        if not isinstance(storage, dict):
            storage = {}
        storage_status = storage.get("status")
        if not isinstance(storage_status, str) or storage_status not in {"ready", "healthy", "degraded"}:
            storage_status = "unknown"
        storage_dirty = storage.get("dirty") is True
        storage_retry_pending = storage.get("retry_pending") is True
        storage_failures = bounded_count(storage.get("failures"), 2**31 - 1)

        raw_overflow = notifications.get("pending_admission_overflow_by_type")
        overflow_by_type = {}
        if isinstance(raw_overflow, dict):
            for event_type, value in islice(raw_overflow.items(), 32):
                if (isinstance(event_type, str) and len(event_type) <= 160
                        and type(value) is int and 0 <= value <= 1_000_000_000):
                    overflow_by_type[event_type] = value
        retry_status_counts = {
            "scheduled": 0, "manual_pending": 0, "running": 0,
            "blocked": 0, "exhausted": 0, "stopped": 0,
        }
        for detail in islice(retry_details.values(), 256):
            if (isinstance(detail, dict) and isinstance(detail.get("status"), str)
                    and detail["status"] in retry_status_counts):
                retry_status_counts[detail["status"]] += 1
        outcome_counts = {"recovered": 0, "failed": 0, "blocked": 0}
        for record in optional_history[-32:]:
            if (isinstance(record, dict) and isinstance(record.get("result"), str)
                    and record["result"] in outcome_counts):
                outcome_counts[record["result"]] += 1
        def latest_recovery(records: list[object]) -> dict[str, object]:
            for record in reversed(records[-32:]):
                if (not isinstance(record, dict) or not isinstance(record.get("result"), str)
                    or record["result"] not in {"recovered", "failed", "blocked"}):
                    continue
                at = record.get("recorded_at", record.get("at"))
                if (isinstance(at, bool) or not isinstance(at, (int, float))
                        or not math.isfinite(at) or at < 0):
                    at = None
                duration = record.get("duration_ms")
                if (isinstance(duration, bool) or not isinstance(duration, (int, float))
                        or not math.isfinite(duration) or duration < 0 or duration > 3_600_000):
                    duration = None
                return {
                    "outcome": record["result"],
                    "at": round(at, 3) if at is not None else None,
                    "duration_ms": round(duration, 1) if duration is not None else None,
                }
            return {"outcome": "none", "at": None, "duration_ms": None}

        required_last = latest_recovery(required_history)
        optional_last = latest_recovery(optional_history)

        def revocation_last(item: dict[str, object]) -> dict[str, object]:
            family = item.get("family")
            event_type = item.get("type")
            records = required_history if family == "required" else optional_history
            matching = [
                record for record in records
                if isinstance(record, dict)
                and record.get("family") == family
                and record.get("event_type") == event_type
            ]
            return latest_recovery(matching)
        event_recovery: dict[str, dict[str, object]] = {}
        for detail in list(retry_details.values())[:256]:
            if not isinstance(detail, dict):
                continue
            family = detail.get("family")
            event_type = detail.get("event_type")
            status = detail.get("status")
            if (not isinstance(family, str) or not family or len(family) > 80
                    or not isinstance(event_type, str) or not event_type or len(event_type) > 160
                    or not isinstance(status, str)
                    or status not in {"scheduled", "manual_pending", "running", "blocked", "exhausted", "stopped"}):
                continue
            key = f"{family}:{event_type}"
            event_recovery[key] = {
                "family": family, "event_type": event_type, "status": status,
                "attempts": bounded_count(detail.get("attempts"), 5),
            }
        for record in optional_history[-32:]:
            if not isinstance(record, dict):
                continue
            family = record.get("family")
            event_type = record.get("event_type")
            result = record.get("result")
            if (not isinstance(family, str) or not family or len(family) > 80
                    or not isinstance(event_type, str) or not event_type or len(event_type) > 160
                    or not isinstance(result, str)
                    or result not in {"recovered", "failed", "blocked"}):
                continue
            key = f"{family}:{event_type}"
            item = event_recovery.setdefault(key, {
                "family": family, "event_type": event_type, "status": "unknown", "attempts": 0,
            })
            item["last"] = latest_recovery([record])

        reconciliation = self.redemption_reconciliation_health()
        last_result = reconciliation.get("last_result", {})
        recovery_issues = (
            [item for item in last_result.get("recovery_issues", [])[:8]
             if isinstance(item, str) and item in {
                 "overflow_recovery", "pending_delivery_recovery",
             }]
            if isinstance(last_result, dict)
            and isinstance(last_result.get("recovery_issues"), list) else []
        )
        chat_cooldown_reader = getattr(self._chat_sender, "cooldown_health", None)
        try:
            chat_cooldown = chat_cooldown_reader() if callable(chat_cooldown_reader) else {}
        except BaseException:
            chat_cooldown = {}
        if not isinstance(chat_cooldown, dict):
            chat_cooldown = {}
        cooldown_remaining = chat_cooldown.get("remaining_seconds")
        cooldown_valid = not (
            isinstance(cooldown_remaining, bool)
            or not isinstance(cooldown_remaining, (int, float))
            or not math.isfinite(cooldown_remaining)
            or not 0 <= cooldown_remaining <= 86400
        )
        if not cooldown_valid:
            # Keep the provider contract compatible with the dashboard's
            # strict validator: malformed optional diagnostics must not make
            # the entire native Twitch health snapshot disappear.
            cooldown_remaining = 0.0
        cooldown_active = chat_cooldown.get("active") is True and cooldown_valid and cooldown_remaining > 0

        return {
            "chat_delivery_cooldown": {
                "active": cooldown_active,
                "remaining_seconds": round(cooldown_remaining, 1)
                if cooldown_remaining is not None else None,
            },
            "transport": transport_diagnostics.get("transport", "eventsub"),
            "transport_diagnostics": transport_diagnostics,
            "redemption_reconciliation": reconciliation,
            "recovery_summary": {
                "state": reconciliation.get("state", "unavailable"),
                "issues": recovery_issues,
                "last_successful_run": reconciliation.get("last_successful_run"),
                "next_run_at": reconciliation.get("next_run_at"),
                "consecutive_failures": reconciliation.get("consecutive_failures", 0),
            },
            "subscription_recovery": {
                "required_chat_status": (
                    required_status.get("status")
                    if isinstance(required_status.get("status"), str)
                    and required_status.get("status") in {"enabled", "unavailable"}
                    else "unknown"
                ),
                "optional_unavailable": bounded_count(inventory.get("unavailable")),
                "optional_retry_queued": bounded_count(retry_scheduler.get("optional_queued")),
                "required_retry_status": (
                    retry_scheduler.get("required_status")
                    if isinstance(retry_scheduler.get("required_status"), str)
                    and retry_scheduler.get("required_status") in {
                        "idle", "scheduled", "manual_pending", "running",
                        "blocked", "exhausted", "stopped",
                    } else "unknown"
                ),
            },
            "recovery_history_storage": {
                "status": storage_status,
                "configured": storage_status != "unknown",
                "dirty": storage_dirty,
                "retry_pending": storage_retry_pending,
                "failures": storage_failures,
            },
            "subscription_revocations": [
                {
                    "type": item.get("type", "")[:160],
                    "status": item.get("status", "")[:40],
                    "family": item.get("family", "")[:80],
                    "recovery_action": (
                        item.get("recovery_action")
                        if isinstance(item.get("recovery_action"), str)
                        and item.get("recovery_action") in {
                            "reauthorize_account", "restore_subscription_access",
                            "restore_moderator_access", "update_subscription_version",
                            "automatic_retry", "manual_review",
                        } else "manual_review"
                    ),
                    "resolved": item.get("resolved") is True,
                    "resolved_at": (
                        item.get("resolved_at")
                        if type(item.get("resolved_at")) in {int, float}
                        and math.isfinite(item.get("resolved_at"))
                        and item.get("resolved_at") >= 0 else None
                    ),
                    "retry": {
                        "status": (
                            (retry_details.get(f"{item.get('family')}:{item.get('type')}", {}).get("status")
                             if isinstance(retry_details.get(f"{item.get('family')}:{item.get('type')}"), dict)
                             else None)
                            if item.get("family") != "required"
                            else (
                                snapshot.get("required_chat_retry_state", {}).get("status")
                                if isinstance(snapshot.get("required_chat_retry_state"), dict) else None
                            )
                        ) or "unknown",
                        "attempts": bounded_count(
                            (
                                retry_details.get(f"{item.get('family')}:{item.get('type')}", {}).get("attempts")
                                if isinstance(retry_details.get(f"{item.get('family')}:{item.get('type')}"), dict)
                                else 0
                            ) if item.get("family") != "required" else (
                                snapshot.get("required_chat_retry_state", {}).get("attempts", 0)
                                if isinstance(snapshot.get("required_chat_retry_state"), dict) else 0
                            ), 5
                        ),
                        "last": revocation_last(item),
                    },
                }
                for item in transport_diagnostics.get("subscription_revocations", [])[-16:]
                if isinstance(item, dict)
                and isinstance(item.get("type"), str)
                and isinstance(item.get("status"), str)
                and isinstance(item.get("family"), str)
            ] if isinstance(transport_diagnostics.get("subscription_revocations"), list) else [],
            "subscription_recovery_worker": {
                "errors": optional_worker_errors,
                "last_error": optional_worker_last_error,
            },
            "subscription_recovery_detail": {
                "retry_status_counts": retry_status_counts,
                "recent_outcomes": outcome_counts,
                "required_last": required_last,
                "optional_last": optional_last,
                "by_event_type": list(event_recovery.values())[:64],
            },
            "notification_admission": {
                "admitted": count("admitted"),
                "rejected": count("rejected"),
                "callback_errors": count("callback_errors"),
                "duplicates_suppressed": count("duplicates_suppressed"),
                "pending_admissions": count("pending_admissions", 64),
                "pending_admission_limit": count("pending_admission_limit", 64),
                "pending_admission_overflow": count("pending_admission_overflow"),
                "pending_admission_overflow_by_type": overflow_by_type,
                "retry_attempts": count("retry_attempts"),
                "retry_admitted": count("retry_admitted"),
                "retry_last_outcome": (
                    notifications.get("retry_last_outcome")
                    if isinstance(notifications.get("retry_last_outcome"), str)
                    and notifications.get("retry_last_outcome") in {
                        "idle", "admitted", "backpressured", "callback_error",
                        "terminal_rejection",
                    } else "unknown"
                ),
                "retry_last_attempt_at": (
                    round(notifications["retry_last_attempt_at"], 3)
                    if type(notifications.get("retry_last_attempt_at")) in {int, float}
                    and math.isfinite(notifications["retry_last_attempt_at"])
                    and notifications["retry_last_attempt_at"] >= 0 else None
                ),
                "retry_last_success_at": (
                    round(notifications["retry_last_success_at"], 3)
                    if type(notifications.get("retry_last_success_at")) in {int, float}
                    and math.isfinite(notifications["retry_last_success_at"])
                    and notifications["retry_last_success_at"] >= 0 else None
                ),
                "pending_admission_batch_size": count("pending_admission_batch_size", 64),
                "storage_status": (
                    notifications.get("storage_status")
                    if isinstance(notifications.get("storage_status"), str)
                    and notifications.get("storage_status") in {"ready", "disabled", "degraded"}
                    else "unknown"
                ),
                "storage_pending": notifications.get("storage_pending") is True,
            },
            "redemption_delivery_recovery": self.redemption_delivery_recovery_health(),
        }

    def retry_optional_subscriptions(self, family=None, event_type=None, required_chat=False) -> dict[str, object]:
        """Schedule targeted recovery on the owning bot or broadcaster socket."""
        scheduled = 0
        reasons = []
        workers = [self._websocket, self._broadcaster_websocket]
        for worker in workers:
            if worker is None or (required_chat and worker is self._broadcaster_websocket):
                continue
            if worker.state != "connected":
                reasons.append("session_not_active")
                continue
            retry = getattr(worker, "retry_optional_subscriptions", None)
            if not callable(retry):
                reasons.append("recovery_unavailable")
                continue
            try:
                result = retry(
                    family=family, event_type=event_type,
                    required_chat=required_chat if worker is self._websocket else False,
                )
            except BaseException:
                reasons.append("recovery_unavailable")
                continue
            if type(result) is dict:
                count = result.get("scheduled")
                if type(count) is int and 0 <= count <= 1024:
                    scheduled += count
                reason = result.get("reason")
                if isinstance(reason, str) and len(reason) <= 64:
                    reasons.append(reason)
            else:
                reasons.append("recovery_unavailable")
        return {
            "scheduled": min(2048, scheduled),
            "reason": "scheduled" if scheduled else (reasons[0] if reasons else "session_not_active"),
        }

    def retry_pending_eventsub_deliveries(self) -> dict[str, object]:
        """Drain bounded retained notification batches from both user sessions."""
        total_retried = 0
        total_pending = 0
        reasons = []
        for websocket in (self._websocket, self._broadcaster_websocket):
            if websocket is None:
                continue
            worker_pending = 0
            retry = getattr(websocket, "retry_pending_notification_admissions", None)
            if not callable(retry):
                reasons.append("recovery_unavailable")
                continue
            for _ in range(4):
                if self._redemption_reconcile_stop.is_set():
                    reasons.append("shutdown_requested")
                    break
                try:
                    result = retry()
                except BaseException:
                    reasons.append("recovery_unavailable")
                    break
                if type(result) is not dict:
                    reasons.append("invalid_recovery_result")
                    break
                current_retried = result.get("retried")
                current_pending = result.get("pending")
                current_reason = result.get("reason")
                if (type(current_retried) is not int or current_retried < 0
                        or type(current_pending) is not int or current_pending < 0
                        or type(current_reason) is not str):
                    reasons.append("invalid_recovery_result")
                    break
                total_retried += current_retried
                worker_pending = current_pending
                reasons.append(current_reason)
                if current_pending == 0:
                    break
                if current_reason not in {"batch_limit", "pending"} or current_retried == 0:
                    break
            total_pending = min(1_000_000, total_pending + worker_pending)
        reason = "drained" if total_pending == 0 and total_retried else (
            reasons[0] if reasons else "session_not_active"
        )
        return {
            "retried": min(4096, total_retried),
            "pending": total_pending,
            "reason": reason,
        }

    def set_lifecycle_reporter(self, reporter: Callable[[ProviderLifecycleState], bool]) -> None:
        """Capture the registry reporter for the next provider lifecycle operation."""
        if not callable(reporter):
            raise TypeError("A callable operation-bound lifecycle reporter is required.")
        self._lifecycle_reporter = reporter

    def connect(self) -> None:
        with self._lifecycle_lock:
            self._connect_locked()

    def _connect_locked(self) -> None:
        try:
            status = self.oauth.store.status()
        except Exception:
            status = None
        bot_user_id = status.get("user_id") if isinstance(status, dict) else None
        scopes = status.get("scopes") if isinstance(status, dict) else None
        if (not isinstance(status, dict) or status.get("connected") is not True
                or not isinstance(bot_user_id, str) or not bot_user_id.strip()
                or not isinstance(scopes, list)
                or any(not isinstance(scope, str) for scope in scopes)):
            raise RuntimeError("A valid Twitch bot account grant is required before starting native chat.")
        from twitch_user_oauth import REQUIRED_CHAT_SCOPES
        if not REQUIRED_CHAT_SCOPES.issubset(set(scopes)):
            raise RuntimeError("The Twitch bot account is missing required chat permissions.")
        broadcaster_subscription_client = None
        moderator_subscription_client = None
        if self.broadcaster_oauth is not None:
            try:
                broadcaster_status = self.broadcaster_oauth.store.status()
            except Exception:
                broadcaster_status = None
            if (isinstance(broadcaster_status, dict)
                    and broadcaster_status.get("connected") is True
                    and broadcaster_status.get("user_id") == self.broadcaster_user_id
                    and isinstance(broadcaster_status.get("scopes"), list)
                    and all(isinstance(scope, str) for scope in broadcaster_status["scopes"])
                    and isinstance(broadcaster_status.get("missing_required_scopes", []), list)
                    and not broadcaster_status.get("missing_required_scopes", [])):
                broadcaster_subscription_client = TwitchEventSubSubscriptionClient(
                    self.client_id, self.broadcaster_oauth,
                    expected_user_id=self.broadcaster_user_id,
                )
        # The moderator grant is a separate OAuth token. It may share the
        # broadcaster socket only when it represents that same Twitch user;
        # EventSub forbids mixing different user identities in one session.
        if self._moderation_oauth is not None:
            try:
                moderator_status = self._moderation_oauth.store.status()
            except Exception:
                moderator_status = None
            if (isinstance(moderator_status, dict)
                    and moderator_status.get("connected") is True
                    and moderator_status.get("user_id") == self.broadcaster_user_id
                    and isinstance(moderator_status.get("scopes"), list)
                    and all(isinstance(scope, str) for scope in moderator_status["scopes"])):
                moderator_subscription_client = TwitchEventSubSubscriptionClient(
                    self.client_id, self._moderation_oauth,
                    expected_user_id=self.broadcaster_user_id,
                )
        self._moderator_subscription_client = moderator_subscription_client
        # A Twitch WebSocket session can only contain subscriptions created
        # by one Twitch user. Keep bot and broadcaster authorizations on
        # independent sockets, while both callbacks feed the same runtime.
        self._broadcaster_subscription_client = broadcaster_subscription_client
        if self._websocket is None:
            self._websocket = TwitchEventSubWebSocketClient(
                broadcaster_user_id=self.broadcaster_user_id,
                bot_user_id=bot_user_id,
                subscription_client=self._subscription_client,
                broadcaster_subscription_client=None,
                on_event=self._receive_normalized_event,
                on_status=self.on_status,
                history_path=Path(self.data_dir) / "twitch_eventsub_connection_history.json",
                defer_broadcaster_optional=broadcaster_subscription_client is not None,
            )
        elif self._websocket.bot_user_id != bot_user_id:
            raise RuntimeError("The authorized Twitch bot identity changed; rebuild the provider adapter.")
        else:
            self._websocket.broadcaster_subscription_client = None
            self._websocket.defer_broadcaster_optional = broadcaster_subscription_client is not None

        # Bind every EventSub Helix subscription client to the identity
        # that owns its WebSocket session. This prevents a re-authorized
        # different account from creating subscriptions on an old session.
        bind_subscription_identity = getattr(self._subscription_client, "bind_user_identity", None)
        if callable(bind_subscription_identity):
            bind_subscription_identity(bot_user_id)

        # Keep Helix chat sends on the same bot identity as this EventSub
        # session. The sender re-checks this pin both before and after token
        # refresh, preventing a re-authorized different account from replying
        # while the socket still subscribes under the previous bot user ID.
        bind_bot_identity = getattr(self._chat_sender, "bind_bot_identity", None)
        if callable(bind_bot_identity):
            bind_bot_identity(bot_user_id)

        if broadcaster_subscription_client is not None:
            if self._broadcaster_websocket is None:
                self._broadcaster_websocket = TwitchEventSubWebSocketClient(
                    broadcaster_user_id=self.broadcaster_user_id,
                    bot_user_id=self.broadcaster_user_id,
                    subscription_client=broadcaster_subscription_client,
                    broadcaster_subscription_client=broadcaster_subscription_client,
                    on_event=self._receive_normalized_event,
                    on_status=lambda *_args, **_kwargs: None,
                    history_path=Path(self.data_dir) / "twitch_eventsub_broadcaster_connection_history.json",
                    broadcaster_only=True,
                    moderator_subscription_client=moderator_subscription_client,
                )
            else:
                self._broadcaster_websocket.bot_user_id = self.broadcaster_user_id
                self._broadcaster_websocket.subscription_client = broadcaster_subscription_client
                self._broadcaster_websocket.broadcaster_subscription_client = broadcaster_subscription_client
                self._broadcaster_websocket.moderator_subscription_client = moderator_subscription_client
        elif self._broadcaster_websocket is not None:
            if not self._broadcaster_websocket.stop():
                raise RuntimeError("The Twitch broadcaster EventSub worker did not stop cleanly.")
            self._broadcaster_websocket = None
        reporter = self._lifecycle_reporter

        def worker_status(state, detail=""):
            try:
                self.on_status(state, detail)
            except BaseException:
                pass
            if reporter is None:
                return
            if state == "connected":
                reporter(ProviderLifecycleState.CONNECTED)
            elif state == "reconnecting":
                reporter(ProviderLifecycleState.RECONNECTING)
            elif state in {"connecting", "awaiting_welcome", "subscribing"}:
                reporter(ProviderLifecycleState.CONNECTING)
            elif state in {"stopped", "authorization_revoked", "authorization_error"}:
                reporter(ProviderLifecycleState.REGISTERED if state == "stopped"
                         else ProviderLifecycleState.ERROR)

        self._websocket.start(on_status=worker_status)
        # Retain the operation reporter until shutdown completes. The worker
        # callback captures the same reporter, while the retained reference lets
        # ProviderRegistry retry a failed disconnect without losing lifecycle
        # ownership or its reporting boundary.
        try:
            if self._broadcaster_websocket is not None:
                self._broadcaster_websocket.start()
            self._start_redemption_reconciliation()
        except BaseException as startup_error:
            # EventSub and redemption reconciliation form one provider
            # lifecycle. If the second worker cannot start, do not leave the
            # first worker running behind a failed connect operation.
            rollback_errors = []
            try:
                self._stop_redemption_reconciliation()
            except BaseException as rollback_error:
                rollback_errors.append(rollback_error)
            try:
                if self._broadcaster_websocket is not None and not self._broadcaster_websocket.stop():
                    rollback_errors.append(RuntimeError("Broadcaster EventSub worker did not stop cleanly."))
            except BaseException as rollback_error:
                rollback_errors.append(rollback_error)
            try:
                if not self._websocket.stop():
                    rollback_errors.append(RuntimeError("EventSub worker did not stop cleanly."))
            except BaseException as rollback_error:
                rollback_errors.append(rollback_error)
            if rollback_errors:
                raise RuntimeError(
                    "Twitch reconciliation startup failed and provider rollback did not stop cleanly."
                ) from startup_error
            if reporter is not None:
                reporter(ProviderLifecycleState.REGISTERED)
            raise

    def _start_redemption_reconciliation(self) -> None:
        with self._redemption_reconcile_lock:
            existing_worker = self._redemption_reconcile_thread
            if existing_worker is not None and existing_worker.is_alive():
                if self._redemption_reconcile_stop.is_set():
                    # A prior lifecycle is still unwinding. Reporting startup
                    # success here would leave the new connection without its
                    # required reconciliation worker.
                    raise RuntimeError(
                        "The previous Twitch redemption reconciliation worker is still stopping."
                    )
                return
            self._redemption_reconcile_stop.clear()
            self._redemption_reconcile_health.update(
                state="waiting",
                next_run_at=datetime.now().astimezone().isoformat(),
            )
            worker = threading.Thread(
                target=self._redemption_reconciliation_loop,
                name="twitch-redemption-reconciliation", daemon=True,
            )
            self._redemption_reconcile_thread = worker
            try:
                worker.start()
            except BaseException:
                # Thread.start() can fail (for example, during interpreter
                # shutdown or resource exhaustion). Do not leave a phantom
                # worker reference or a scheduler stuck in its waiting state.
                self._redemption_reconcile_thread = None
                self._redemption_reconcile_stop.set()
                self._redemption_reconcile_health.update(
                    state="stopped", next_run_at=None,
                )
                raise

    def _notify_redemption_reconciliation_status(self, status: str, payload) -> None:
        # Serialize callback admission with shutdown publication. The lock is
        # reentrant because status observers may synchronously disconnect the
        # provider or query its health.
        with self._redemption_reconcile_lock:
            if self._redemption_reconcile_stop.is_set():
                return
            try:
                self.on_status(status, payload)
            except BaseException:
                pass

    def _redemption_reconciliation_loop(self) -> None:
        try:
            self._run_redemption_reconciliation()
        finally:
            # The worker itself may initiate disconnect from a status callback.
            # In that case the stopper cannot join itself; publish the terminal
            # state only when this thread is actually leaving its run loop.
            with self._redemption_reconcile_lock:
                if self._redemption_reconcile_thread is threading.current_thread():
                    self._redemption_reconcile_health.update(
                        state="stopped", next_run_at=None,
                    )
                    self._redemption_reconcile_thread = None

    def _run_redemption_reconciliation(self) -> None:
        # Reconcile once immediately after startup so redemptions changed while
        # the bot was offline are repaired without waiting a full interval.
        first_run = True
        wait_seconds = self._redemption_reconcile_interval
        while first_run or not self._redemption_reconcile_stop.wait(wait_seconds):
            first_run = False
            if self._redemption_reconcile_stop.is_set():
                return
            started_at = datetime.now().astimezone()
            with self._redemption_reconcile_lock:
                # The stop signal may be published after the loop's optimistic
                # check but before this state transition. Recheck under the same
                # lock used by shutdown so a stopping worker never re-enters
                # the syncing state or begins a new reconciliation cycle.
                if self._redemption_reconcile_stop.is_set():
                    return
                self._redemption_reconcile_health.update(
                    state="syncing", last_run=started_at.isoformat(),
                    next_run_at=None,
                )
            recovery_results = {}

            def plain_count(value):
                return value if type(value) is int and 0 <= value <= 1_000_000_000 else None

            def normalize_recovery_summary(kind, value):
                if type(value) is not dict:
                    return {"reason": "invalid_recovery_result"}
                reason = value.get("reason")
                reason_valid = type(reason) is str and len(reason) <= 64
                normalized = {
                    "reason": reason if reason_valid else "invalid_recovery_reason",
                    "invalid_summary": not reason_valid,
                }
                count_fields = (
                    ("checked", "recovered", "outside_recovery_window",
                     "rewards_available", "rewards_scanned", "pages_scanned",
                     "overflow_observed")
                    if kind == "overflow_recovery" else ("pending", "retried")
                )
                required_count_fields = (
                    ("checked", "recovered") if kind == "overflow_recovery"
                    else ("pending", "retried")
                )
                for field in count_fields:
                    if field not in value:
                        if field in required_count_fields:
                            normalized["invalid_summary"] = True
                        continue
                    count = plain_count(value.get(field))
                    if count is None:
                        normalized["invalid_summary"] = True
                    else:
                        normalized[field] = count
                if kind == "overflow_recovery":
                    if "partial" in value:
                        partial = value.get("partial")
                        if type(partial) is bool:
                            normalized["partial"] = partial
                        else:
                            normalized["invalid_summary"] = True
                    if "partial_reasons" in value:
                        reasons = value.get("partial_reasons")
                        if (type(reasons) is list and len(reasons) <= 32
                                and all(type(item) is str and len(item) <= 64 for item in reasons)):
                            normalized["partial_reasons"] = list(reasons)
                            if reasons and normalized.get("partial") is not True:
                                normalized["invalid_summary"] = True
                        else:
                            normalized["invalid_summary"] = True
                return normalized

            try:
                # Run bounded repair work before the authoritative Helix scan:
                # a transient Helix failure must not starve retained EventSub
                # delivery retries or overflow-history recovery.
                def recover_durable_redemption_deliveries():
                    # Drain a bounded number of journal pages per cycle. A
                    # single 1,024-entry page per interval can leave a large
                    # outage backlog waiting for many hours, while an
                    # unbounded drain could starve EventSub and Helix work.
                    pending = None
                    failed = None
                    retried = 0
                    for _ in range(4):
                        if self._redemption_reconcile_stop.is_set():
                            break
                        health = self.retry_pending_redemption_recovery()
                        current_pending = health.get("pending")
                        current_recovered = health.get("recovered")
                        current_failed = health.get("failed")
                        if (type(current_pending) is not int or current_pending < 0
                                or type(current_recovered) is not int or current_recovered < 0
                                or type(current_failed) is not int or current_failed < 0):
                            return {"reason": "invalid_recovery_result"}
                        pending, failed = current_pending, current_failed
                        retried += current_recovered
                        # Stop on a failed page or no progress. The next
                        # periodic cycle will retry without spinning on the
                        # same poison record.
                        if pending == 0 or failed > 0 or current_recovered == 0:
                            break
                    if pending is None or failed is None:
                        return {"reason": "interrupted", "pending": 0, "retried": retried}
                    return {
                        "reason": "completed" if pending == 0 and failed == 0 else "pending",
                        "pending": pending, "retried": retried,
                    }

                for recovery_key, recovery in (
                    ("durable_delivery_recovery", recover_durable_redemption_deliveries),
                    ("overflow_recovery", self.recover_overflowed_reward_redemptions),
                    ("pending_delivery_recovery", self.retry_pending_eventsub_deliveries),
                ):
                    # Shutdown is a hard boundary between independent repair
                    # operations. Do not start another API workflow once the
                    # provider has begun disconnecting.
                    if self._redemption_reconcile_stop.is_set():
                        return
                    try:
                        recovery_result = recovery()
                        recovery_results[recovery_key] = normalize_recovery_summary(
                            recovery_key, recovery_result,
                        )
                    except Exception as recovery_error:
                        recovery_results[recovery_key] = {
                            "reason": "recovery_failed",
                            "error": type(recovery_error).__name__,
                        }
                # The authoritative Helix scan is a separate API workflow.
                # A stop requested by pending-delivery recovery must prevent
                # this next request just as it prevents the next recovery pass.
                if self._redemption_reconcile_stop.is_set():
                    return
                raw_result = self.reconcile_reward_redemptions()
                helix_result_valid = type(raw_result) is dict
                result = {"result": "invalid_reconciliation_result"}
                if helix_result_valid:
                    result = {}
                    helix_summary_invalid = False
                    for field in (
                        "checked", "reconciled", "unchanged",
                        "stale_ignored", "not_in_status_filter", "missing",
                    ):
                        if field not in raw_result:
                            continue
                        count = plain_count(raw_result.get(field))
                        if count is None:
                            helix_summary_invalid = True
                        else:
                            result[field] = count
                    if "checked" not in result:
                        helix_summary_invalid = True
                    if helix_summary_invalid:
                        result["invalid_summary"] = True
                        helix_result_valid = False
                        result["result"] = "invalid_reconciliation_result"
                result.update(recovery_results)
                # A malformed Helix result is not a successful reconciliation:
                # keep health degraded and retry with the normal bounded backoff.
                recovery_issues = (
                    [] if helix_result_valid else ["helix_reconciliation"]
                )
                overflow_result = recovery_results.get("overflow_recovery", {})
                overflow_reason = (
                    overflow_result.get("reason") if type(overflow_result) is dict else None
                )
                if (type(overflow_result) is not dict
                        or overflow_result.get("invalid_summary") is True
                        or overflow_result.get("partial") is True
                        or type(overflow_reason) is not str
                        or overflow_reason not in {
                            "completed", "no_recoverable_overflow",
                        }):
                    recovery_issues.append("overflow_recovery")
                durable_result = recovery_results.get("durable_delivery_recovery", {})
                durable_reason = (
                    durable_result.get("reason") if type(durable_result) is dict else None
                )
                durable_pending = (
                    durable_result.get("pending") if type(durable_result) is dict else None
                )
                if (type(durable_result) is not dict
                        or durable_reason != "completed"
                        or type(durable_pending) is not int or durable_pending != 0):
                    recovery_issues.append("durable_delivery_recovery")
                pending_result = recovery_results.get("pending_delivery_recovery", {})
                pending_reason = (
                    pending_result.get("reason") if type(pending_result) is dict else None
                )
                pending_count = (
                    pending_result.get("pending") if type(pending_result) is dict else None
                )
                retried_count = (
                    pending_result.get("retried") if type(pending_result) is dict else None
                )
                if (type(pending_result) is not dict
                        or type(pending_reason) is not str
                        or pending_reason not in {"completed", "drained"}
                        or type(pending_count) is not int or pending_count < 0
                        or type(retried_count) is not int or retried_count < 0
                        or pending_count > 0):
                    recovery_issues.append("pending_delivery_recovery")
                if recovery_issues:
                    result["recovery_issues"] = recovery_issues
                # A stop may arrive while the authoritative Helix request is
                # in flight. Do not publish a completed cycle or status event
                # after shutdown has been requested.
                if self._redemption_reconcile_stop.is_set():
                    return
                completed_at = datetime.now().astimezone()
                with self._redemption_reconcile_lock:
                    # Make stop publication and cycle accounting atomic. A
                    # disconnect that wins this lock discards the in-flight
                    # result rather than recording a completed run afterward.
                    if self._redemption_reconcile_stop.is_set():
                        return
                    health = self._redemption_reconcile_health
                    stopping = False
                    failures = (
                        min(1_000_000_000, health["consecutive_failures"] + 1)
                        if recovery_issues else 0
                    )
                    wait_seconds = (
                        min(3600, self._redemption_reconcile_interval *
                            (2 ** min(failures - 1, 4)))
                        if recovery_issues else self._redemption_reconcile_interval
                    )
                    health.update(
                        state=("stopping" if stopping else
                               "degraded" if recovery_issues else "healthy"),
                        last_successful_run=(
                            completed_at.isoformat() if not recovery_issues
                            else health["last_successful_run"]
                        ),
                        next_run_at=(None if stopping else
                            (completed_at + timedelta(seconds=wait_seconds)).isoformat()),
                        runs_completed=min(1_000_000_000, health["runs_completed"] + 1),
                        consecutive_failures=failures,
                        last_result=copy.deepcopy(result),
                    )
                # Status observers receive a detached payload: they must not
                # be able to mutate nested health state through shared objects.
                self._notify_redemption_reconciliation_status(
                    "redemption_reconciliation_degraded" if recovery_issues
                    else "redemption_reconciliation", copy.deepcopy(result),
                )
            except Exception as exc:
                completed_at = datetime.now().astimezone()
                with self._redemption_reconcile_lock:
                    # Exceptions raised by callbacks after disconnect begins
                    # are shutdown fallout, not a failed reconciliation cycle.
                    if self._redemption_reconcile_stop.is_set():
                        return
                    health = self._redemption_reconcile_health
                    stopping = False
                    failures = min(1_000_000_000, health["consecutive_failures"] + 1)
                    wait_seconds = min(
                        3600,
                        self._redemption_reconcile_interval * (2 ** min(failures - 1, 4)),
                    )
                    health.update(
                        state="stopping" if stopping else "degraded",
                        next_run_at=(None if stopping else
                            (completed_at + timedelta(seconds=wait_seconds)).isoformat()),
                        runs_completed=min(1_000_000_000, health["runs_completed"] + 1),
                        consecutive_failures=failures,
                        last_result={
                            "error": "PermissionError" if isinstance(exc, PermissionError) else type(exc).__name__,
                            "recovery": dict(recovery_results),
                        },
                    )
                self._notify_redemption_reconciliation_status(
                    "redemption_reconciliation_degraded", type(exc).__name__,
                )

    def redemption_reconciliation_health(self) -> dict:
        with self._redemption_reconcile_lock:
            # The health payload contains nested recovery summaries and lists.
            # Return a detached snapshot so dashboard/API callers cannot mutate
            # the worker's internal status through a shallow copy.
            return copy.deepcopy(self._redemption_reconcile_health)

    def _stop_redemption_reconciliation(self) -> None:
        # Callback admission and stop publication share the same reentrant
        # lock: once shutdown is visible, no new observer callback can start.
        with self._redemption_reconcile_lock:
            self._redemption_reconcile_stop.set()
            worker = self._redemption_reconcile_thread
            self._redemption_reconcile_health.update(state="stopping", next_run_at=None)
        if worker is threading.current_thread():
            # The loop's finally block publishes stopped after this callback
            # returns and the worker is genuinely exiting.
            return
        if worker is not None:
            worker.join(timeout=20)
            if worker.is_alive():
                raise RuntimeError("The Twitch redemption reconciliation worker did not stop cleanly.")
        with self._redemption_reconcile_lock:
            self._redemption_reconcile_health.update(state="stopped", next_run_at=None)
            if worker is self._redemption_reconcile_thread:
                self._redemption_reconcile_thread = None

    def disconnect(self) -> None:
        with self._lifecycle_lock:
            self._disconnect_locked()

    def _disconnect_locked(self) -> None:
        # Both workers belong to one provider lifecycle. Always attempt both
        # shutdowns, even if one worker times out or raises during cleanup.
        shutdown_errors = []
        try:
            self._stop_redemption_reconciliation()
        except BaseException as exc:
            shutdown_errors.append(exc)
        try:
            if (self._broadcaster_websocket is not None
                    and not self._broadcaster_websocket.stop()):
                shutdown_errors.append(
                    RuntimeError("The Twitch broadcaster EventSub worker did not stop cleanly.")
                )
        except BaseException as exc:
            shutdown_errors.append(exc)
        try:
            if self._websocket is not None and not self._websocket.stop():
                shutdown_errors.append(
                    RuntimeError("The Twitch bot EventSub worker did not stop cleanly.")
                )
        except BaseException as exc:
            shutdown_errors.append(exc)
        if shutdown_errors:
            # Keep the lifecycle reporter attached while any shutdown remains
            # incomplete; ProviderRegistry can retry the whole operation.
            raise RuntimeError(
                "A Twitch provider worker did not stop cleanly."
            ) from shutdown_errors[0]
        reporter = self._lifecycle_reporter
        self._lifecycle_reporter = None
        if reporter is not None:
            reporter(ProviderLifecycleState.REGISTERED)

    def get_subscriber_count(self, broadcaster_id: str) -> int:
        """Read the authorized broadcaster's total subscriber count without retaining user records."""
        if (not isinstance(broadcaster_id, str)
                or re.fullmatch(r"[0-9]{1,32}", broadcaster_id) is None
                or broadcaster_id != self.broadcaster_user_id):
            raise ValueError("A matching numeric Twitch broadcaster ID is required.")
        token = self._broadcaster_access_token(
            "channel:read:subscriptions",
            "The broadcaster grant lacks subscriber-read authorization.",
        )
        try:
            response = requests.get(
                SUBSCRIPTIONS_URL,
                params={"broadcaster_id": broadcaster_id, "first": 1},
                headers={"Authorization": "Bearer " + token, "Client-Id": self.client_id},
                timeout=(5, 15), stream=True,
            )
        except requests.Timeout:
            raise RuntimeError("Twitch subscriber lookup timed out.") from None
        except requests.RequestException:
            raise RuntimeError("Twitch subscriber lookup could not reach the API.") from None
        try:
            if response.status_code == 401:
                raise PermissionError("Twitch rejected the broadcaster authorization.")
            if response.status_code == 403:
                raise PermissionError("Twitch denied access to subscriber information.")
            if response.status_code == 429:
                raise RuntimeError("Twitch subscriber lookup is rate limited.")
            if response.status_code in (408, 425) or response.status_code >= 500:
                raise RuntimeError("Twitch subscriber service is temporarily unavailable.")
            if response.status_code != 200:
                raise RuntimeError("Twitch rejected the subscriber lookup.")
            try:
                payload = read_bounded_json(response, max_bytes=1_048_576)
            except (ValueError, TypeError):
                raise RuntimeError("Twitch subscriber lookup returned invalid or oversized data.") from None
            except requests.RequestException:
                raise RuntimeError("Twitch subscriber lookup response was interrupted.") from None
        finally:
            response.close()
        if (not isinstance(payload, dict) or not isinstance(payload.get("data"), list)
                or len(payload["data"]) > 1 or type(payload.get("total")) is not int
                or not 0 <= payload["total"] <= 100_000_000
                or payload["total"] < len(payload["data"])):
            raise RuntimeError("Twitch subscriber lookup returned an invalid response.")
        return payload["total"]

    def get_recent_subscribers(
        self, broadcaster_id: str, *, first: int = 20, after: str | None = None,
    ) -> dict[str, object]:
        """Return one bounded page of minimized subscriber identities."""
        if (not isinstance(broadcaster_id, str)
                or re.fullmatch(r"[0-9]{1,32}", broadcaster_id) is None
                or broadcaster_id != self.broadcaster_user_id):
            raise ValueError("A matching numeric Twitch broadcaster ID is required.")
        if type(first) is not int or not 1 <= first <= 100:
            raise ValueError("Subscriber page size must be an integer from 1 to 100.")
        if after is not None and (
            not isinstance(after, str) or not 1 <= len(after) <= 512
            or any(ord(char) < 33 or ord(char) > 126 for char in after)
        ):
            raise ValueError("A valid Twitch pagination cursor is required.")
        token = self._broadcaster_access_token(
            "channel:read:subscriptions",
            "The broadcaster grant lacks subscriber-read authorization.",
        )
        params = {"broadcaster_id": broadcaster_id, "first": first}
        if after is not None:
            params["after"] = after
        try:
            response = requests.get(
                SUBSCRIPTIONS_URL, params=params,
                headers={"Authorization": "Bearer " + token, "Client-Id": self.client_id},
                timeout=(5, 15), stream=True,
            )
        except requests.Timeout:
            raise RuntimeError("Twitch recent-subscriber lookup timed out.") from None
        except requests.RequestException:
            raise RuntimeError("Twitch recent-subscriber lookup could not reach the API.") from None
        try:
            if response.status_code == 401:
                raise PermissionError("Twitch rejected the broadcaster subscriber authorization.")
            if response.status_code == 403:
                raise PermissionError("Twitch denied access to subscriber information.")
            if response.status_code == 429:
                raise RuntimeError("Twitch subscriber lookup is rate limited.")
            if response.status_code in (408, 425) or response.status_code >= 500:
                raise RuntimeError("Twitch subscriber service is temporarily unavailable.")
            if response.status_code != 200:
                raise RuntimeError("Twitch rejected the recent-subscriber lookup.")
            try:
                payload = read_bounded_json(response, max_bytes=1_048_576)
            except (ValueError, TypeError):
                raise RuntimeError("Twitch recent-subscriber lookup returned invalid or oversized data.") from None
            except requests.RequestException:
                raise RuntimeError("Twitch recent-subscriber response was interrupted.") from None
        finally:
            response.close()
        if (not isinstance(payload, dict) or not isinstance(payload.get("data"), list)
                or len(payload["data"]) > first or type(payload.get("total")) is not int
                or not 0 <= payload["total"] <= 100_000_000
                or payload["total"] < len(payload["data"])
                or not isinstance(payload.get("pagination"), dict)):
            raise RuntimeError("Twitch recent-subscriber lookup returned an invalid response.")
        cursor = payload["pagination"].get("cursor")
        if payload["total"] > len(payload["data"]) and cursor is None:
            raise RuntimeError("Twitch recent-subscriber pagination is incomplete.")
        if cursor is not None and (
            not isinstance(cursor, str) or not 1 <= len(cursor) <= 512
            or any(ord(char) < 33 or ord(char) > 126 for char in cursor)
            or cursor == after
        ):
            raise RuntimeError("Twitch recent-subscriber pagination cursor is invalid.")
        subscribers = []
        seen = set()
        for item in payload["data"]:
            if not isinstance(item, dict):
                raise RuntimeError("Twitch recent-subscriber lookup returned an invalid record.")
            user_id, login, name = item.get("user_id"), item.get("user_login"), item.get("user_name")
            tier, is_gift = item.get("tier"), item.get("is_gift")
            if (item.get("broadcaster_id") != broadcaster_id
                    or not isinstance(user_id, str) or re.fullmatch(r"[0-9]{1,32}", user_id) is None
                    or user_id in seen or not isinstance(login, str)
                    or re.fullmatch(r"[A-Za-z0-9_]{1,25}", login) is None
                    or not isinstance(name, str) or not 1 <= len(name) <= 100
                    or any(ord(char) < 32 or ord(char) == 127 for char in name)
                    or not isinstance(tier, str) or tier not in {"1000", "2000", "3000"}
                    or type(is_gift) is not bool):
                raise RuntimeError("Twitch recent-subscriber lookup returned an invalid record.")
            seen.add(user_id)
            subscribers.append({"user_id": user_id, "login": login, "name": name,
                                "tier": tier, "is_gift": is_gift})
        return {"subscribers": subscribers, "total": payload["total"], "next_cursor": cursor}

    def get_follower_count(self, broadcaster_id: str) -> int:
        """Read only Twitch's aggregate follower total using the broadcaster's own grant."""
        if (not isinstance(broadcaster_id, str)
                or re.fullmatch(r"[0-9]{1,32}", broadcaster_id) is None
                or broadcaster_id != self.broadcaster_user_id):
            raise ValueError("A matching numeric Twitch broadcaster ID is required.")
        token = self._broadcaster_access_token(
            "moderator:read:followers",
            "The broadcaster grant lacks follower-read authorization.",
        )
        try:
            response = requests.get(
                FOLLOWERS_URL, params={"broadcaster_id": broadcaster_id, "first": 1},
                headers={"Authorization": "Bearer " + token, "Client-Id": self.client_id},
                timeout=(5, 15), stream=True,
            )
        except requests.Timeout:
            raise RuntimeError("Twitch follower lookup timed out.") from None
        except requests.RequestException:
            raise RuntimeError("Twitch follower lookup could not reach the API.") from None
        try:
            if response.status_code == 401:
                raise PermissionError("Twitch rejected the broadcaster follower authorization.")
            if response.status_code == 403:
                raise PermissionError("Twitch denied access to follower information.")
            if response.status_code == 429:
                raise RuntimeError("Twitch follower lookup is rate limited.")
            if response.status_code in (408, 425) or response.status_code >= 500:
                raise RuntimeError("Twitch follower service is temporarily unavailable.")
            if response.status_code != 200:
                raise RuntimeError("Twitch rejected the follower lookup.")
            try:
                payload = read_bounded_json(response, max_bytes=1_048_576)
            except (ValueError, TypeError):
                raise RuntimeError("Twitch follower lookup returned invalid or oversized data.") from None
            except requests.RequestException:
                raise RuntimeError("Twitch follower lookup response was interrupted.") from None
        finally:
            response.close()
        if (not isinstance(payload, dict) or not isinstance(payload.get("data"), list)
                or len(payload["data"]) > 1 or type(payload.get("total")) is not int
                or not 0 <= payload["total"] <= 100_000_000
                or payload["total"] < len(payload["data"])):
            raise RuntimeError("Twitch follower lookup returned an invalid response.")
        return payload["total"]

    def get_latest_follower(self, broadcaster_id: str) -> dict[str, str] | None:
        """Return the newest follower's minimized public identity and follow timestamp."""
        if (not isinstance(broadcaster_id, str)
                or re.fullmatch(r"[0-9]{1,32}", broadcaster_id) is None
                or broadcaster_id != self.broadcaster_user_id):
            raise ValueError("A matching numeric Twitch broadcaster ID is required.")
        token = self._broadcaster_access_token(
            "moderator:read:followers",
            "The broadcaster grant lacks follower-read authorization.",
        )
        try:
            response = requests.get(
                FOLLOWERS_URL, params={"broadcaster_id": broadcaster_id, "first": 1},
                headers={"Authorization": "Bearer " + token, "Client-Id": self.client_id},
                timeout=(5, 15), stream=True,
            )
        except requests.Timeout:
            raise RuntimeError("Twitch latest-follower lookup timed out.") from None
        except requests.RequestException:
            raise RuntimeError("Twitch latest-follower lookup could not reach the API.") from None
        try:
            if response.status_code == 401:
                raise PermissionError("Twitch rejected the broadcaster follower authorization.")
            if response.status_code == 403:
                raise PermissionError("Twitch denied access to follower information.")
            if response.status_code == 429:
                raise RuntimeError("Twitch follower lookup is rate limited.")
            if response.status_code in (408, 425) or response.status_code >= 500:
                raise RuntimeError("Twitch follower service is temporarily unavailable.")
            if response.status_code != 200:
                raise RuntimeError("Twitch rejected the follower lookup.")
            try:
                payload = read_bounded_json(response, max_bytes=1_048_576)
            except (ValueError, TypeError):
                raise RuntimeError("Twitch follower lookup returned invalid or oversized data.") from None
            except requests.RequestException:
                raise RuntimeError("Twitch follower lookup response was interrupted.") from None
        finally:
            response.close()
        if (not isinstance(payload, dict) or not isinstance(payload.get("data"), list)
                or len(payload["data"]) > 1 or type(payload.get("total")) is not int
                or not 0 <= payload["total"] <= 100_000_000
                or payload["total"] < len(payload["data"])
                or (payload["total"] > 0 and not payload["data"])):
            raise RuntimeError("Twitch follower lookup returned an invalid response.")
        if not payload["data"]:
            return None
        item = payload["data"][0]
        followed_at = item.get("followed_at") if isinstance(item, dict) else None
        if (not isinstance(item, dict)
                or not isinstance(item.get("user_id"), str)
                or re.fullmatch(r"[0-9]{1,32}", item["user_id"]) is None
                or not isinstance(item.get("user_login"), str)
                or re.fullmatch(r"[A-Za-z0-9_]{1,25}", item["user_login"]) is None
                or not isinstance(item.get("user_name"), str)
                or not 1 <= len(item["user_name"]) <= 100
                or any(ord(char) < 32 or 0x7f <= ord(char) <= 0x9f
                       or 0xd800 <= ord(char) <= 0xdfff for char in item["user_name"])
                or not isinstance(followed_at, str) or len(followed_at) > 64):
            raise RuntimeError("Twitch follower lookup returned an invalid record.")
        try:
            parsed_followed_at = datetime.fromisoformat(followed_at.replace("Z", "+00:00"))
        except ValueError:
            raise RuntimeError("Twitch follower timestamp is invalid.") from None
        if parsed_followed_at.tzinfo is None:
            raise RuntimeError("Twitch follower timestamp has no timezone.")
        return {"user_id": item["user_id"], "login": item["user_login"],
                "name": item["user_name"], "followed_at": followed_at}

    def get_recent_followers(
        self, broadcaster_id: str, *, first: int = 20, after: str | None = None,
    ) -> dict[str, object]:
        """Return one bounded page of minimized follower identities."""
        if (not isinstance(broadcaster_id, str)
                or re.fullmatch(r"[0-9]{1,32}", broadcaster_id) is None
                or broadcaster_id != self.broadcaster_user_id):
            raise ValueError("A matching numeric Twitch broadcaster ID is required.")
        if type(first) is not int or not 1 <= first <= 100:
            raise ValueError("Follower page size must be an integer from 1 to 100.")
        if after is not None and (
            not isinstance(after, str) or not 1 <= len(after) <= 512
            or any(ord(char) < 33 or ord(char) > 126 for char in after)
        ):
            raise ValueError("A valid Twitch pagination cursor is required.")
        token = self._broadcaster_access_token(
            "moderator:read:followers",
            "The broadcaster grant lacks follower-read authorization.",
        )
        params = {"broadcaster_id": broadcaster_id, "first": first}
        if after is not None:
            params["after"] = after
        try:
            response = requests.get(
                FOLLOWERS_URL, params=params,
                headers={"Authorization": "Bearer " + token, "Client-Id": self.client_id},
                timeout=(5, 15), stream=True,
            )
        except requests.Timeout:
            raise RuntimeError("Twitch recent-follower lookup timed out.") from None
        except requests.RequestException:
            raise RuntimeError("Twitch recent-follower lookup could not reach the API.") from None
        try:
            if response.status_code == 401:
                raise PermissionError("Twitch rejected the broadcaster follower authorization.")
            if response.status_code == 403:
                raise PermissionError("Twitch denied access to follower information.")
            if response.status_code == 429:
                raise RuntimeError("Twitch follower lookup is rate limited.")
            if response.status_code in (408, 425) or response.status_code >= 500:
                raise RuntimeError("Twitch follower service is temporarily unavailable.")
            if response.status_code != 200:
                raise RuntimeError("Twitch rejected the recent-follower lookup.")
            try:
                payload = read_bounded_json(response, max_bytes=1_048_576)
            except (ValueError, TypeError):
                raise RuntimeError("Twitch recent-follower lookup returned invalid or oversized data.") from None
            except requests.RequestException:
                raise RuntimeError("Twitch recent-follower response was interrupted.") from None
        finally:
            response.close()
        if (not isinstance(payload, dict) or not isinstance(payload.get("data"), list)
                or len(payload["data"]) > first or type(payload.get("total")) is not int
                or not 0 <= payload["total"] <= 100_000_000
                or payload["total"] < len(payload["data"])
                or not isinstance(payload.get("pagination"), dict)):
            raise RuntimeError("Twitch recent-follower lookup returned an invalid response.")
        cursor = payload["pagination"].get("cursor")
        if payload["total"] > len(payload["data"]) and cursor is None:
            raise RuntimeError("Twitch recent-follower pagination is incomplete.")
        if cursor is not None and (
            not isinstance(cursor, str) or not 1 <= len(cursor) <= 512
            or any(ord(char) < 33 or ord(char) > 126 for char in cursor)
            or cursor == after
        ):
            raise RuntimeError("Twitch recent-follower pagination cursor is invalid.")
        followers = []
        seen = set()
        for item in payload["data"]:
            if not isinstance(item, dict):
                raise RuntimeError("Twitch recent-follower lookup returned an invalid record.")
            user_id, login, name, followed_at = (
                item.get("user_id"), item.get("user_login"),
                item.get("user_name"), item.get("followed_at"),
            )
            if (not isinstance(user_id, str) or re.fullmatch(r"[0-9]{1,32}", user_id) is None
                    or user_id in seen or not isinstance(login, str)
                    or re.fullmatch(r"[A-Za-z0-9_]{1,25}", login) is None
                    or not isinstance(name, str) or not 1 <= len(name) <= 100
                    or any(ord(c) < 32 or 0x7f <= ord(c) <= 0x9f
                           or 0xd800 <= ord(c) <= 0xdfff for c in name)
                    or not isinstance(followed_at, str) or len(followed_at) > 64):
                raise RuntimeError("Twitch recent-follower lookup returned an invalid record.")
            try:
                parsed = datetime.fromisoformat(followed_at.replace("Z", "+00:00"))
            except ValueError:
                raise RuntimeError("Twitch follower timestamp is invalid.") from None
            if parsed.tzinfo is None:
                raise RuntimeError("Twitch follower timestamp has no timezone.")
            seen.add(user_id)
            followers.append({
                "user_id": user_id, "login": login, "name": name, "followed_at": followed_at,
            })
        return {"followers": followers, "total": payload["total"], "next_cursor": cursor}

    def get_follow_info(self, broadcaster_id: str, user_id: str) -> dict[str, str] | None:
        """Return one user's follow relationship using the matching broadcaster grant."""
        if (not isinstance(broadcaster_id, str) or re.fullmatch(r"[0-9]{1,32}", broadcaster_id) is None
                or broadcaster_id != self.broadcaster_user_id or not isinstance(user_id, str)
                or re.fullmatch(r"[0-9]{1,32}", user_id) is None):
            raise ValueError("Matching numeric Twitch broadcaster and target IDs are required.")
        token = self._broadcaster_access_token(
            "moderator:read:followers",
            "The broadcaster grant lacks follower-read authorization.",
        )
        try:
            response = requests.get(FOLLOWERS_URL,
                params={"broadcaster_id": broadcaster_id, "user_id": user_id, "first": 1},
                headers={"Authorization": "Bearer " + token, "Client-Id": self.client_id},
                timeout=(5, 15), stream=True)
        except requests.Timeout:
            raise RuntimeError("Twitch follow relationship lookup timed out.") from None
        except requests.RequestException:
            raise RuntimeError("Twitch follow relationship lookup could not reach the API.") from None
        try:
            if response.status_code == 401:
                raise PermissionError("Twitch rejected the broadcaster follower authorization.")
            if response.status_code == 403:
                raise PermissionError("Twitch denied access to follower information.")
            if response.status_code == 429:
                raise RuntimeError("Twitch follower lookup is rate limited.")
            if response.status_code in (408, 425) or response.status_code >= 500:
                raise RuntimeError("Twitch follower service is temporarily unavailable.")
            if response.status_code != 200:
                raise RuntimeError("Twitch rejected the follow relationship lookup.")
            try:
                payload = read_bounded_json(response, max_bytes=1_048_576)
            except (ValueError, TypeError):
                raise RuntimeError("Twitch follow relationship lookup returned invalid data.") from None
            except requests.RequestException:
                raise RuntimeError("Twitch follow relationship response was interrupted.") from None
        finally:
            response.close()
        if (not isinstance(payload, dict) or not isinstance(payload.get("data"), list)
                or len(payload["data"]) > 1 or type(payload.get("total")) is not int
                or not 0 <= payload["total"] <= 100_000_000 or payload["total"] < len(payload["data"])):
            raise RuntimeError("Twitch follow relationship lookup returned an invalid response.")
        if not payload["data"]:
            # Helix total is the channel-wide follower total, not the count
            # matching the optional user_id filter. An empty filtered page
            # therefore means this target is not following even when total > 0.
            return None
        item = payload["data"][0]
        followed_at = item.get("followed_at") if isinstance(item, dict) else None
        if (not isinstance(item, dict) or item.get("user_id") != user_id
                or not isinstance(item.get("user_login"), str)
                or re.fullmatch(r"[A-Za-z0-9_]{1,25}", item["user_login"]) is None
                or not isinstance(item.get("user_name"), str) or not 1 <= len(item["user_name"]) <= 100
                or any(ord(char) < 32 or 0x7f <= ord(char) <= 0x9f
                       or 0xd800 <= ord(char) <= 0xdfff for char in item["user_name"])
                or not isinstance(followed_at, str) or len(followed_at) > 64):
            raise RuntimeError("Twitch follow relationship record is invalid.")
        try:
            parsed = datetime.fromisoformat(followed_at.replace("Z", "+00:00"))
        except ValueError:
            raise RuntimeError("Twitch follow timestamp is invalid.") from None
        if parsed.tzinfo is None:
            raise RuntimeError("Twitch follow timestamp has no timezone.")
        return {"user_id": user_id, "login": item["user_login"], "name": item["user_name"], "followed_at": followed_at}

    def reconcile_reward_redemptions(self, *, batch_size: int = 50) -> dict[str, int]:
        """Serialize complete reconciliation passes around the durable checkpoint."""
        with self._redemption_reconcile_run_lock:
            return self._reconcile_reward_redemptions_locked(batch_size=batch_size)

    def _reconcile_reward_redemptions_locked(self, *, batch_size: int = 50) -> dict[str, int]:
        """Reconcile locally tracked redemption states against authoritative Twitch Helix data."""
        if type(batch_size) is not int or not 1 <= batch_size <= 50:
            raise ValueError("Redemption reconciliation batch size must be 1 to 50.")
        # Only unresolved redemptions need reconciliation; terminal states
        # are immutable for this recovery path and should not consume API quota.
        tracked = self._redemption_status_store.tracked(status="unfulfilled")
        checkpoint = self._redemption_status_store.reconciliation_checkpoint()
        if not tracked and checkpoint is None:
            with self._redemption_reconcile_lock:
                self._redemption_reconcile_item_cursors.clear()
            return {
                "checked": 0, "reconciled": 0, "refreshed": 0, "unchanged": 0,
                "stale_ignored": 0, "unordered": 0,
                "not_in_status_filter": 0, "missing": 0,
            }
        # This worker only reads redemption state from Helix. Requiring the
        # manage scope here incorrectly disables reconciliation for a valid
        # read-only broadcaster grant; mutation endpoints enforce manage scope
        # independently at their own boundaries.
        token = self._broadcaster_access_token(
            {"channel:read:redemptions"},
            "The broadcaster grant lacks redemption-read authorization.",
        )
        # Resume an interrupted batch before reserving new round-robin work.
        if checkpoint is not None:
            grouped = {checkpoint["reward_id"]: checkpoint["redemption_ids"]}
        else:
            grouped = {}
            for item in tracked:
                grouped.setdefault(item["reward_id"], []).append(item["redemption_id"])
            reward_ids = sorted(grouped)
            with self._redemption_reconcile_lock:
                active_reward_ids = set(reward_ids)
                for stale_reward_id in set(self._redemption_reconcile_item_cursors) - active_reward_ids:
                    self._redemption_reconcile_item_cursors.pop(stale_reward_id, None)
                if reward_ids:
                    last_reward_id = self._redemption_status_store.reconciliation_last_reward_id()
                    next_reward_index = next(
                        (index for index, candidate in enumerate(reward_ids)
                         if last_reward_id is None or candidate > last_reward_id),
                        0,
                    )
                    reward_id = reward_ids[next_reward_index]
                    self._redemption_reconcile_cursor = next_reward_index + 1
                    redemption_ids = sorted(grouped[reward_id])
                    # Durable per-reward rotation prevents a large backlog from
                    # restarting at its first IDs after every process restart.
                    offset = self._redemption_status_store.reconciliation_cursor(
                        reward_id) % len(redemption_ids)
                    batch_count = min(batch_size, len(redemption_ids))
                    batch = [
                        redemption_ids[(offset + index) % len(redemption_ids)]
                        for index in range(batch_count)
                    ]
                    grouped = {reward_id: batch}
                else:
                    grouped = {}
                    self._redemption_reconcile_item_cursors.clear()
            if grouped:
                selected_reward_id, selected_ids = next(iter(grouped.items()))
                self._redemption_status_store.save_reconciliation_checkpoint(
                    reward_id=selected_reward_id, redemption_ids=selected_ids,
                    next_offset=(offset + len(selected_ids)) % len(redemption_ids),
                    last_reward_id=selected_reward_id,
                )
                # Publish the in-memory reservation only after its durable
                # checkpoint commits. A storage failure must leave selection
                # state untouched so the next attempt cannot skip this batch.
                with self._redemption_reconcile_lock:
                    self._redemption_reconcile_item_cursors[selected_reward_id] = (
                        offset + len(selected_ids)) % len(redemption_ids)
        result = {
            "checked": 0, "reconciled": 0, "refreshed": 0, "unchanged": 0,
            "stale_ignored": 0, "unordered": 0,
            "not_in_status_filter": 0, "missing": 0,
        }
        for reward_id, redemption_ids in grouped.items():
            # A persisted checkpoint is an immutable API work unit; a caller
            # changing batch_size during retry must not silently drop IDs.
            batch = list(redemption_ids) if checkpoint is not None else redemption_ids[:batch_size]
            params = [
                ("broadcaster_id", self.broadcaster_user_id),
                ("reward_id", reward_id),
            ]
            params.extend(("id", redemption_id) for redemption_id in batch)
            # Timestamp the observation before issuing the request. If an
            # EventSub update lands while Helix is in flight, its newer event
            # timestamp must win when this response is eventually applied.
            observed_at = datetime.now().astimezone().isoformat()
            try:
                response = requests.get(
                    "https://api.twitch.tv/helix/channel_points/custom_rewards/redemptions",
                    params=params,
                    headers={"Authorization": "Bearer " + token,
                             "Client-Id": self.client_id},
                    timeout=(5, 15), stream=True,
                )
            except requests.Timeout:
                raise RuntimeError("Twitch redemption reconciliation timed out.") from None
            except requests.RequestException:
                raise RuntimeError("Twitch redemption reconciliation could not reach the API.") from None
            try:
                if response.status_code == 401:
                    raise PermissionError("Twitch rejected the broadcaster redemption authorization.")
                if response.status_code == 403:
                    raise PermissionError("Twitch denied access to redemption history.")
                if response.status_code == 429:
                    raise RuntimeError("Twitch redemption reconciliation is rate limited.")
                if response.status_code in (408, 425) or response.status_code >= 500:
                    raise RuntimeError("Twitch redemption service is temporarily unavailable.")
                if response.status_code != 200:
                    raise RuntimeError("Twitch rejected the redemption reconciliation request.")
                payload = read_bounded_json(response, max_bytes=512 * 1024)
            except (ValueError, TypeError):
                raise RuntimeError("Twitch redemption reconciliation returned invalid data.") from None
            except requests.RequestException:
                raise RuntimeError("Twitch redemption response was interrupted.") from None
            finally:
                response.close()
            records = payload.get("data") if isinstance(payload, dict) else None
            if not isinstance(records, list) or len(records) > len(batch):
                raise RuntimeError("Twitch redemption reconciliation response is invalid.")
            # Validate the complete Helix page before mutating any local state.
            # The checkpoint remains intact if even the final record is malformed.
            found = set()
            validated_records = []
            for item in records:
                if not isinstance(item, dict):
                    raise RuntimeError("Twitch returned an invalid redemption record.")
                redemption_id = item.get("id")
                reward = item.get("reward")
                status = item.get("status")
                if (item.get("broadcaster_id") != self.broadcaster_user_id
                        or not isinstance(redemption_id, str) or not redemption_id
                        or redemption_id not in batch or redemption_id in found
                        or not isinstance(reward, dict) or reward.get("id") != reward_id
                        or not isinstance(status, str)
                        or status.lower() not in {"unfulfilled", "fulfilled", "canceled"}):
                    raise RuntimeError("Twitch returned mismatched redemption identity or status.")
                found.add(redemption_id)
                validated_records.append((redemption_id, status.lower()))
            outcomes = self._redemption_status_store.reconcile_status_batch(
                broadcaster_id=self.broadcaster_user_id, reward_id=reward_id,
                records=[
                    {"redemption_id": redemption_id, "status": status,
                     "updated_at": observed_at}
                    for redemption_id, status in validated_records
                ],
            )
            result["not_in_status_filter"] += len(batch) - len(found)
            for redemption_id, applied in outcomes:
                result["checked"] += 1
                if applied == "unknown":
                    result["missing"] += 1
                elif applied == "reconciled":
                    result["reconciled"] += 1
                elif applied == "refreshed":
                    result["refreshed"] += 1
                elif applied == "unchanged":
                    result["unchanged"] += 1
                elif applied == "stale":
                    result["stale_ignored"] += 1
                elif applied == "unordered":
                    result["unordered"] += 1
        self._redemption_status_store.clear_reconciliation_checkpoint()
        return result

    def _broadcaster_grant_with_scope(self, required_scopes: set[str]) -> dict | None:
        """Return the verified broadcaster grant only when its store and scopes are valid."""
        oauth = self.broadcaster_oauth
        if oauth is None:
            return None
        try:
            grant = oauth.store.status()
        except Exception:
            return None
        scopes = grant.get("scopes") if isinstance(grant, dict) else None
        if (not isinstance(grant, dict) or grant.get("connected") is not True
                or grant.get("user_id") != self.broadcaster_user_id
                or not isinstance(scopes, list)
                or any(not isinstance(scope, str) for scope in scopes)
                or not required_scopes.intersection(scopes)):
            return None
        return grant

    def _broadcaster_access_token(self, required_scope: str | set[str], denial_message: str) -> str:
        """Return a usable token only for the matching connected broadcaster grant."""
        required_scopes = {required_scope} if isinstance(required_scope, str) else required_scope
        if self._broadcaster_grant_with_scope(required_scopes) is None:
            raise PermissionError(denial_message)
        try:
            token = self.broadcaster_oauth.get_valid_access_token()
        except TwitchUserOAuthTransientError:
            raise ConnectionError(
                "Twitch broadcaster authorization is temporarily unavailable."
            ) from None
        except Exception:
            raise PermissionError("The Twitch broadcaster access token is unavailable.") from None
        if not isinstance(token, str) or not token.strip():
            raise PermissionError("The Twitch broadcaster access token is unavailable.")
        return token

    def capabilities(self) -> list[Capability]:
        bot_chat_state = "unknown"
        bot_chat_reason = "Bot chat authorization has not been confirmed."
        try:
            bot_grant = self.oauth.store.status()
        except Exception:
            bot_grant = None
        if isinstance(bot_grant, dict):
            bot_scopes = bot_grant.get("scopes")
            bot_user_id = bot_grant.get("user_id")
            if bot_grant.get("connected") is not True:
                bot_chat_state = "unsupported"
                bot_chat_reason = "The Twitch bot account is not connected."
            elif (not isinstance(bot_user_id, str) or not bot_user_id.strip()
                  or len(bot_user_id) > 256
                  or not isinstance(bot_scopes, (list, tuple))
                  or any(not isinstance(scope, str) for scope in bot_scopes)):
                bot_chat_state = "unknown"
                bot_chat_reason = "Twitch bot authorization metadata is incomplete."
            elif "user:write:chat" not in bot_scopes:
                bot_chat_state = "unsupported"
                bot_chat_reason = "The Twitch bot account is missing the user:write:chat scope."
            elif self._chat_sender is None or not callable(getattr(self._chat_sender, "send_chat", None)):
                bot_chat_state = "unsupported"
                bot_chat_reason = "The native Twitch chat sender is unavailable."
            else:
                bot_chat_state = "supported"
                bot_chat_reason = "The connected Twitch bot account has user:write:chat and a native Helix sender."
        else:
            bot_chat_state = "unknown"
            bot_chat_reason = "Twitch bot authorization status could not be verified."

        required_chat_status = (
            getattr(self._websocket, "required_subscription_status", {})
            if self._websocket is not None else {}
        )
        required_chat_state = (
            required_chat_status.get("status")
            if isinstance(required_chat_status, dict) else None
        )
        if required_chat_state == "enabled":
            chat_receive_state = "supported"
            chat_receive_reason = "The required Twitch chat EventSub subscription is active."
        elif required_chat_state == "unavailable":
            chat_receive_state = "unsupported"
            chat_receive_reason = "The required Twitch chat EventSub subscription is unavailable; inspect Twitch authorization and retry subscription recovery."
        else:
            chat_receive_state = "unknown"
            chat_receive_reason = "The required Twitch chat EventSub subscription has not been confirmed."
        optional_status = (
            getattr(self._websocket, "optional_subscription_status", {})
            if self._websocket is not None else {}
        )
        def subscription_capability(name):
            item = optional_status.get(name) if isinstance(optional_status, dict) else None
            state = item.get("status") if isinstance(item, dict) else None
            if state == "enabled":
                return "supported"
            if state == "unavailable":
                return "unsupported"
            return "unknown"

        redemption_authorized = self._broadcaster_grant_with_scope({
            "channel:read:redemptions",
        }) is not None

        moderation_state = "unsupported"
        moderation_reason = "Native Twitch moderation is not configured."
        if self._moderation_oauth is not None:
            try:
                moderation_grant = self._moderation_oauth.store.status()
            except Exception:
                moderation_grant = None
                moderation_state = "unknown"
                moderation_reason = "Twitch moderator authorization status could not be verified."
            if isinstance(moderation_grant, dict):
                if moderation_grant.get("connected") is not True:
                    moderation_state = "unsupported"
                    moderation_reason = "The Twitch moderator account is not connected."
                else:
                    moderation_scopes = moderation_grant.get("scopes")
                    moderator_user_id = moderation_grant.get("user_id")
                    if (not isinstance(moderation_scopes, list)
                            or any(not isinstance(scope, str) for scope in moderation_scopes)
                            or not isinstance(moderator_user_id, str)
                            or not moderator_user_id.isascii()
                            or not moderator_user_id.isdecimal()
                            or not 1 <= len(moderator_user_id) <= 32):
                        moderation_state = "unknown"
                        moderation_reason = "Twitch moderator authorization metadata is incomplete."
                    elif MODERATION_SCOPE not in moderation_scopes:
                        moderation_state = "unsupported"
                        moderation_reason = "The Twitch moderator account is missing moderator:manage:banned_users."
                    elif (self._moderation_client is None
                          or not all(callable(getattr(self._moderation_client, method, None))
                                     for method in ("timeout_user", "ban_user", "unban_user"))):
                        moderation_state = "unsupported"
                        moderation_reason = "The native Twitch moderation client is missing required operations."
                    else:
                        moderation_state = "supported"
                        moderation_reason = "The connected moderator grant and native timeout, ban and unban operations are available."
            elif moderation_grant is not None:
                moderation_state = "unknown"
                moderation_reason = "Twitch moderator authorization metadata is malformed."


        return [
            Capability("chat.receive", chat_receive_state, chat_receive_reason),
            Capability("chat.send", bot_chat_state, bot_chat_reason),
            Capability("chat.reply", bot_chat_state, bot_chat_reason + " Replies additionally require a verified triggering message ID."),
            Capability("chat.notifications", subscription_capability("chat_notifications"), "Structured Twitch chat notices are subscribed separately; Shared Chat raid notices become raid events, not AI chat input."),
            Capability("stream.lifecycle", subscription_capability("stream_lifecycle"), "Availability reflects the latest EventSub stream lifecycle subscription attempt."),
            Capability("channel.follow", subscription_capability("follows"), "Availability reflects the latest EventSub follow subscription attempt."),
            Capability("channel.raid", subscription_capability("raids"), "Availability reflects the latest EventSub raid subscription attempt."),
            Capability("channel.ad_break.begin", subscription_capability("ad_breaks"), "Requires the broadcaster Twitch grant with channel:read:ads; availability reflects the latest EventSub ad-break subscription attempt. Reconnect the broadcaster grant if this scope is missing."),
            Capability("channel.subscription", subscription_capability("channel_subscriptions"), "Availability reflects the latest broadcaster channel-subscription EventSub attempt and matching broadcaster grant."),
            Capability("channel.subscriber_count", "supported" if self._broadcaster_grant_with_scope({"channel:read:subscriptions"}) is not None else "unsupported", "Reads only Twitch Helix total; requires the connected broadcaster grant with channel:read:subscriptions. Individual subscriber records are not retained."),
            Capability("channel.reward_redemption", subscription_capability("reward_redemptions"), "Availability reflects the latest Channel Points redemption EventSub attempt and matching broadcaster grant."),
            Capability("channel.reward_redemption.reconciliation",
                       "degraded" if self.redemption_reconciliation_health()["state"] == "degraded"
                       else ("supported" if redemption_authorized else "unsupported"),
                       "Background Helix reconciliation runs every configured interval while connected; inspect redemption_reconciliation_health() for the last result."),
            Capability("chat.moderation", moderation_state,
                       moderation_reason + " Twitch verifies channel moderator membership when an operation is requested."),
        ]

    @staticmethod
    def _validate_custom_reward_fields(fields: dict, *, creating: bool) -> dict:
        """Validate the deliberately supported, side-effecting custom reward fields."""
        if not isinstance(fields, dict):
            raise ValueError("Reward fields must be an object.")
        allowed = {
            "title", "cost", "prompt", "is_enabled", "is_user_input_required",
            "is_paused", "background_color", "should_redemptions_skip_request_queue",
            "is_max_per_stream_enabled", "max_per_stream",
            "is_max_per_user_per_stream_enabled", "max_per_user_per_stream",
            "is_global_cooldown_enabled", "global_cooldown_seconds",
        }
        if creating:
            allowed.discard("is_paused")
        if not fields or set(fields) - allowed:
            raise ValueError("Reward fields are empty or contain unsupported properties.")
        result = dict(fields)
        if creating and not {"title", "cost"}.issubset(result):
            raise ValueError("Creating a reward requires a title and point cost.")
        if "title" in result and (
            not isinstance(result["title"], str) or not result["title"].strip()
            or len(result["title"]) > 45
        ):
            raise ValueError("Reward title must contain 1 to 45 characters.")
        if "cost" in result and (
            isinstance(result["cost"], bool) or not isinstance(result["cost"], int)
            or not 1 <= result["cost"] <= 1_000_000_000
        ):
            raise ValueError("Reward cost must be between 1 and 1,000,000,000 points.")
        if "prompt" in result and (
            not isinstance(result["prompt"], str) or len(result["prompt"]) > 200
        ):
            raise ValueError("Reward prompt must be at most 200 characters.")
        for key in ("is_enabled", "is_user_input_required", "is_paused",
                    "should_redemptions_skip_request_queue"):
            if key in result and not isinstance(result[key], bool):
                raise ValueError(f"{key} must be a boolean.")
        for enabled_key in ("is_max_per_stream_enabled", "is_max_per_user_per_stream_enabled",
                            "is_global_cooldown_enabled"):
            if enabled_key in result and not isinstance(result[enabled_key], bool):
                raise ValueError(f"{enabled_key} must be a boolean.")
        for enabled_key, value_key in (
            ("is_max_per_stream_enabled", "max_per_stream"),
            ("is_max_per_user_per_stream_enabled", "max_per_user_per_stream"),
            ("is_global_cooldown_enabled", "global_cooldown_seconds"),
        ):
            if (enabled_key in result) != (value_key in result):
                raise ValueError(f"{enabled_key} and {value_key} must be updated together.")
            if value_key in result and (
                isinstance(result[value_key], bool) or not isinstance(result[value_key], int)
                or result[value_key] < 1 or result[value_key] > 1_000_000_000
            ):
                raise ValueError(f"{value_key} must be a positive whole number.")
        if "background_color" in result and (
            not isinstance(result["background_color"], str)
            or not re.fullmatch(r"#[0-9A-Fa-f]{6}", result["background_color"])
        ):
            raise ValueError("Reward background color must be a six-digit hex color.")
        if result.get("is_user_input_required") is True and not result.get("prompt", "").strip():
            raise ValueError("A prompt is required when viewer input is enabled.")
        return result

    def _mutate_custom_reward(self, method: str, fields: dict, reward_id: str | None = None) -> dict:
        if method not in {"POST", "PATCH"}:
            raise ValueError("Unsupported reward operation.")
        if method == "PATCH" and not _valid_twitch_reward_id(reward_id):
            raise ValueError("A valid reward ID is required.")
        body = self._validate_custom_reward_fields(fields, creating=method == "POST")
        token = self._broadcaster_access_token(
            "channel:manage:redemptions",
            "The broadcaster reward-management grant is unavailable.",
        )
        credentials = read_twitch_credentials(self.data_dir)
        if credentials is None:
            raise ConnectionError("Twitch application credentials are unavailable.")
        params = {"broadcaster_id": self.broadcaster_user_id}
        if reward_id is not None:
            params["id"] = reward_id
        try:
            response = requests.request(
                method, "https://api.twitch.tv/helix/channel_points/custom_rewards",
                params=params, json=body,
                headers={"Authorization": "Bearer " + token,
                         "Client-Id": credentials["client_id"], "Content-Type": "application/json"},
                timeout=(5, 15), stream=True,
            )
        except requests.Timeout:
            raise ConnectionError(
                "Twitch reward change timed out; its outcome may be unknown."
            ) from None
        except requests.RequestException:
            raise ConnectionError(
                "Twitch reward change could not reach the API; its outcome may be unknown."
            ) from None
        try:
            expected_status = 200
            if response.status_code != expected_status:
                raise ConnectionError("Twitch reward change was not confirmed.")
            payload = read_bounded_json(response, max_bytes=128 * 1024)
        except (ValueError, TypeError):
            raise ConnectionError("Twitch reward change returned an invalid acknowledgement.") from None
        finally:
            response.close()
        records = payload.get("data") if isinstance(payload, dict) else None
        if not isinstance(records, list) or len(records) != 1 or not isinstance(records[0], dict):
            raise ConnectionError("Twitch reward change could not be confirmed.")
        item = records[0]
        confirmed_id, title, cost = item.get("id"), item.get("title"), item.get("cost")
        if (item.get("broadcaster_id") != self.broadcaster_user_id
                or not _valid_twitch_reward_id(confirmed_id)
                or (reward_id is not None and confirmed_id != reward_id)
                or not isinstance(title, str) or not title.strip()
                or isinstance(cost, bool) or not isinstance(cost, int) or cost < 1):
            raise ConnectionError("Twitch reward acknowledgement failed identity validation.")
        with self._reward_catalog_lock:
            self._reward_catalog_cached_at = 0.0
            self._reward_catalog_cache = []
        return {
            "id": confirmed_id, "profile_id": f"twitch:{self.broadcaster_user_id}:redeem:{confirmed_id}",
            "resource_identity": _twitch_resource_key(self.broadcaster_user_id, "channel_point_reward", confirmed_id),
            "title": title[:45], "cost": cost,
            "is_enabled": item.get("is_enabled") is True,
            "is_user_input_required": item.get("is_user_input_required") is True,
            "prompt": item.get("prompt", "")[:200] if isinstance(item.get("prompt", ""), str) else "",
            "is_paused": item.get("is_paused") is True,
            "is_in_stock": item.get("is_in_stock") is True,
            "background_color": item.get("background_color", "#9147FF")[:7] if isinstance(item.get("background_color", "#9147FF"), str) else "#9147FF",
            "should_redemptions_skip_request_queue": item.get("should_redemptions_skip_request_queue") is True,
            "max_per_stream_setting": item.get("max_per_stream_setting") if isinstance(item.get("max_per_stream_setting"), dict) else {"is_enabled": False, "max_per_stream": 0},
            "max_per_user_per_stream_setting": item.get("max_per_user_per_stream_setting") if isinstance(item.get("max_per_user_per_stream_setting"), dict) else {"is_enabled": False, "max_per_user_per_stream": 0},
            "global_cooldown_setting": item.get("global_cooldown_setting") if isinstance(item.get("global_cooldown_setting"), dict) else {"is_enabled": False, "global_cooldown_seconds": 0},
        }

    def create_custom_reward(self, fields: dict) -> dict:
        """Create a reward using the connected broadcaster's manage grant."""
        return self._mutate_custom_reward("POST", fields)

    def update_custom_reward(self, reward_id: str, fields: dict) -> dict:
        """Update a reward created by this application; Twitch enforces ownership."""
        return self._mutate_custom_reward("PATCH", fields, reward_id)

    def delete_custom_reward(self, reward_id: str) -> bool:
        """Delete a reward only after confirming it belongs to this application."""
        if not _valid_twitch_reward_id(reward_id):
            raise ValueError("A valid reward ID is required.")
        rewards = self.list_custom_rewards(force_refresh=True)
        if not any(item.get("id") == reward_id for item in rewards):
            raise PermissionError("The reward is not manageable by this application.")
        token = self._broadcaster_access_token(
            "channel:manage:redemptions",
            "The broadcaster reward-management grant is unavailable.",
        )
        credentials = read_twitch_credentials(self.data_dir)
        if credentials is None:
            raise ConnectionError("Twitch application credentials are unavailable.")
        try:
            response = requests.request(
                "DELETE", "https://api.twitch.tv/helix/channel_points/custom_rewards",
                params={"broadcaster_id": self.broadcaster_user_id, "id": reward_id},
                headers={"Authorization": "Bearer " + token,
                         "Client-Id": credentials["client_id"]},
                timeout=(5, 15), stream=True,
            )
        except requests.Timeout:
            raise ConnectionError(
                "Twitch reward deletion timed out; its outcome may be unknown."
            ) from None
        except requests.RequestException:
            raise ConnectionError(
                "Twitch reward deletion could not reach the API; its outcome may be unknown."
            ) from None
        try:
            if response.status_code != 204:
                raise ConnectionError("Twitch reward deletion was not confirmed.")
        finally:
            response.close()
        with self._reward_catalog_lock:
            self._reward_catalog_cached_at = 0.0
            self._reward_catalog_cache = []
        return True

    def list_custom_rewards(self, *, force_refresh: bool = False) -> list[dict]:
        """Discover channel point rewards using the broadcaster's read grant."""
        token = self._broadcaster_access_token(
            {"channel:read:redemptions", "channel:manage:redemptions"},
            "The broadcaster reward-discovery grant is unavailable.",
        )
        with self._reward_catalog_lock:
            if (not force_refresh and self._reward_catalog_cached_at
                    and time.monotonic() - self._reward_catalog_cached_at < 60):
                return copy.deepcopy(self._reward_catalog_cache)
        credentials = read_twitch_credentials(self.data_dir)
        if credentials is None:
            raise ConnectionError("Twitch application credentials are unavailable.")
        rewards = []
        seen = set()
        seen_cursors = set()
        cursor = None
        for _page in range(20):
            params = {
                "broadcaster_id": self.broadcaster_user_id,
                "only_manageable_rewards": "true",
                "first": 50,
            }
            if cursor is not None:
                params["after"] = cursor
            try:
                response = requests.get(
                    "https://api.twitch.tv/helix/channel_points/custom_rewards",
                    params=params,
                    headers={"Authorization": "Bearer " + token,
                             "Client-Id": credentials["client_id"]},
                    timeout=(5, 15), stream=True,
                )
            except requests.Timeout:
                raise ConnectionError("Twitch reward discovery timed out.") from None
            except requests.RequestException:
                raise ConnectionError("Twitch reward discovery could not reach the API.") from None
            try:
                if response.status_code == 401:
                    raise PermissionError("Twitch rejected the broadcaster reward-discovery grant.")
                if response.status_code == 403:
                    raise PermissionError("Twitch denied channel-point reward discovery.")
                if response.status_code != 200:
                    raise ConnectionError("Twitch reward discovery is unavailable.")
                payload = read_bounded_json(response, max_bytes=1024 * 1024)
            except (ValueError, TypeError):
                raise ConnectionError("Twitch reward discovery returned invalid data.") from None
            finally:
                response.close()
            records = payload.get("data") if isinstance(payload, dict) else None
            pagination = payload.get("pagination", {}) if isinstance(payload, dict) else None
            next_cursor = pagination.get("cursor") if isinstance(pagination, dict) else None
            if (not isinstance(records, list) or len(records) > 50
                    or not isinstance(pagination, dict)
                    or (next_cursor is not None and (
                        not isinstance(next_cursor, str) or not next_cursor
                        or len(next_cursor) > 512
                        or any(ord(char) < 33 or ord(char) > 126 for char in next_cursor)
                    ))):
                raise ConnectionError("Twitch reward discovery returned an invalid result set.")
            for item in records:
                if not isinstance(item, dict):
                    raise ConnectionError("Twitch reward discovery returned a malformed record.")
                reward_id, title, cost = item.get("id"), item.get("title"), item.get("cost")
                if (item.get("broadcaster_id") != self.broadcaster_user_id
                        or not _valid_twitch_reward_id(reward_id)
                        or reward_id in seen or not isinstance(title, str) or not title.strip()
                        or len(title) > 256 or isinstance(cost, bool) or not isinstance(cost, int)
                        or cost < 1):
                    raise ConnectionError("Twitch reward discovery returned an invalid reward.")
                seen.add(reward_id)
                rewards.append({
                    "id": reward_id,
                    "profile_id": f"twitch:{self.broadcaster_user_id}:redeem:{reward_id}",
                    "resource_identity": _twitch_resource_key(
                        self.broadcaster_user_id, "channel_point_reward", reward_id),
                    "title": title[:160], "cost": cost,
                    "is_enabled": item.get("is_enabled") is True,
                    "is_user_input_required": item.get("is_user_input_required") is True,
                    "prompt": item.get("prompt", "")[:500]
                        if isinstance(item.get("prompt", ""), str) else "",
                    "is_paused": item.get("is_paused") is True,
                    "is_in_stock": item.get("is_in_stock") is True,
                    "background_color": item.get("background_color", "#9147FF")[:7]
                        if isinstance(item.get("background_color", "#9147FF"), str) else "#9147FF",
                    "should_redemptions_skip_request_queue":
                        item.get("should_redemptions_skip_request_queue") is True,
                    "max_per_stream_setting": item.get("max_per_stream_setting")
                        if isinstance(item.get("max_per_stream_setting"), dict)
                        else {"is_enabled": False, "max_per_stream": 0},
                    "max_per_user_per_stream_setting": item.get("max_per_user_per_stream_setting")
                        if isinstance(item.get("max_per_user_per_stream_setting"), dict)
                        else {"is_enabled": False, "max_per_user_per_stream": 0},
                    "global_cooldown_setting": item.get("global_cooldown_setting")
                        if isinstance(item.get("global_cooldown_setting"), dict)
                        else {"is_enabled": False, "global_cooldown_seconds": 0},
                })
            if next_cursor is None:
                break
            if next_cursor in seen_cursors or len(rewards) >= 1000:
                raise ConnectionError("Twitch reward discovery pagination exceeded its safety bound.")
            seen_cursors.add(next_cursor)
            cursor = next_cursor
        else:
            raise ConnectionError("Twitch reward discovery exceeded its page limit.")
        with self._reward_catalog_lock:
            self._reward_catalog_cache = copy.deepcopy(rewards)
            self._reward_catalog_cached_at = time.monotonic()
        return copy.deepcopy(rewards)

    def list_custom_reward_redemptions(self, reward_id: str, *, status: str = "UNFULFILLED",
                                       first: int = 50) -> list[dict]:
        """Backward-compatible first-page list of bounded reward redemptions."""
        return self.list_custom_reward_redemptions_page(
            reward_id, status=status, first=first,
        )["redemptions"]

    def list_custom_reward_redemptions_page(self, reward_id: str, *, status: str | None = "UNFULFILLED",
                                            first: int = 50, after: str | None = None,
                                            redemption_id: str | None = None,
                                            sort: str = "OLDEST") -> dict:
        """List one bounded Helix redemption page and its opaque continuation cursor."""
        if (not _valid_twitch_reward_id(reward_id)
                or (status is not None and (
                    not isinstance(status, str)
                    or status not in {"UNFULFILLED", "FULFILLED", "CANCELED"}
                ))
                or isinstance(first, bool) or not isinstance(first, int) or not 1 <= first <= 50
                or not isinstance(sort, str) or sort not in {"OLDEST", "NEWEST"}
                or (after is not None and (not isinstance(after, str) or not after or len(after) > 512
                    or any(ord(char) < 33 or ord(char) > 126 for char in after)))
                or (redemption_id is not None and (
                    not isinstance(redemption_id, str)
                    or not re.fullmatch(r"[!-~]{1,64}", redemption_id, flags=re.ASCII)))):
            raise ValueError("Reward redemption query is invalid.")
        token = self._broadcaster_access_token(
            "channel:read:redemptions",
            "The broadcaster redemption-read grant is unavailable.",
        ) if self._broadcaster_grant_with_scope({"channel:read:redemptions"}) else self._broadcaster_access_token(
            "channel:manage:redemptions",
            "The broadcaster redemption-read grant is unavailable.",
        )
        credentials = read_twitch_credentials(self.data_dir)
        if credentials is None:
            raise ConnectionError("Twitch application credentials are unavailable.")
        try:
            response = requests.get(
                "https://api.twitch.tv/helix/channel_points/custom_rewards/redemptions",
                params={"broadcaster_id": self.broadcaster_user_id, "reward_id": reward_id,
                        "first": first,
                        **({"sort": sort} if sort != "OLDEST" else {}),
                        **({"status": status} if status is not None else {}),
                        **({"after": after} if after else {}),
                        **({"id": redemption_id} if redemption_id else {})},
                headers={"Authorization": "Bearer " + token,
                         "Client-Id": credentials["client_id"]},
                timeout=(5, 15), stream=True,
            )
        except requests.Timeout:
            raise ConnectionError("Twitch redemption lookup timed out.") from None
        except requests.RequestException:
            raise ConnectionError("Twitch redemption lookup could not reach the API.") from None
        try:
            if response.status_code == 401:
                raise PermissionError("Twitch rejected the broadcaster redemption authorization.")
            if response.status_code == 403:
                raise PermissionError("Twitch denied access to redemption history.")
            if response.status_code == 429:
                raise ConnectionError("Twitch redemption lookup is rate limited; try again shortly.")
            if response.status_code in (408, 425) or response.status_code >= 500:
                raise ConnectionError("Twitch redemption service is temporarily unavailable.")
            if response.status_code != 200:
                raise ConnectionError("Twitch redemption lookup was rejected.")
            payload = read_bounded_json(response, max_bytes=512 * 1024)
        except (ValueError, TypeError):
            raise ConnectionError("Twitch redemption lookup returned invalid data.") from None
        except requests.RequestException:
            raise ConnectionError("Twitch redemption response was interrupted.") from None
        finally:
            response.close()
        records = payload.get("data") if isinstance(payload, dict) else None
        pagination = payload.get("pagination", {}) if isinstance(payload, dict) else None
        next_cursor = pagination.get("cursor") if isinstance(pagination, dict) else None
        if (not isinstance(records, list) or len(records) > first
                or not isinstance(pagination, dict)
                or (next_cursor is not None and (not isinstance(next_cursor, str)
                    or not next_cursor or len(next_cursor) > 512
                    or any(ord(char) < 33 or ord(char) > 126 for char in next_cursor)
                    or next_cursor == after))):
            raise ConnectionError("Twitch redemption lookup returned an invalid result set.")
        result = []
        seen = set()
        for item in records:
            if not isinstance(item, dict):
                raise ConnectionError("Twitch redemption record is malformed.")
            redemption_id = item.get("id")
            reward = item.get("reward")
            reward_title = reward.get("title") if isinstance(reward, dict) else None
            reward_prompt = reward.get("prompt") if isinstance(reward, dict) else None
            reward_cost = reward.get("cost") if isinstance(reward, dict) else None
            # Helix redemption records expose these identity fields at
            # the top level (unlike the nested EventSub payload shape).
            user_id = item.get("user_id")
            user_name = item.get("user_name")
            user_login = item.get("user_login")
            user_input = item.get("user_input", "")
            redeemed_at = item.get("redeemed_at")
            try:
                parsed_redeemed_at = (
                    datetime.fromisoformat(redeemed_at.replace("Z", "+00:00"))
                    if isinstance(redeemed_at, str) else None
                )
                valid_redeemed_at = (
                    parsed_redeemed_at is not None
                    and parsed_redeemed_at.tzinfo is not None
                    and parsed_redeemed_at.utcoffset() is not None
                )
            except (TypeError, ValueError, OverflowError):
                valid_redeemed_at = False
            if (item.get("broadcaster_id") != self.broadcaster_user_id
                    or not isinstance(redemption_id, str) or not redemption_id or len(redemption_id) > 256
                    or any(ord(char) < 33 or ord(char) > 126 for char in redemption_id)
                    or redemption_id in seen or not isinstance(reward, dict)
                    or reward.get("id") != reward_id
                    or not isinstance(reward_title, str) or not reward_title.strip() or len(reward_title) > 256
                    or not isinstance(reward_prompt, str) or len(reward_prompt) > 1000
                    or isinstance(reward_cost, bool) or not isinstance(reward_cost, int)
                    or not 1 <= reward_cost <= 1_000_000_000
                    or not isinstance(user_id, str) or not user_id.isdigit() or len(user_id) > 64
                    or not isinstance(user_name, str) or len(user_name) > 80
                    or not isinstance(user_login, str) or len(user_login) > 80
                    or not isinstance(user_input, str) or len(user_input) > 500
                    or any(ord(char) < 32 and char not in "\t\r\n" for char in user_input)
                    or not isinstance(redeemed_at, str) or len(redeemed_at) > 64
                    or not valid_redeemed_at
                    or item.get("status") not in {"UNFULFILLED", "FULFILLED", "CANCELED"}
                    or (status is not None and item.get("status") != status)):
                raise ConnectionError("Twitch redemption record failed validation.")
            seen.add(redemption_id)
            result.append({
                "id": redemption_id, "broadcaster_id": item["broadcaster_id"],
                "reward_id": reward_id,
                "reward_title": reward_title, "reward_prompt": reward_prompt,
                "reward_cost": reward_cost,
                "resource_identity": _twitch_resource_key(self.broadcaster_user_id, "channel_point_redemption", redemption_id),
                "reward_identity": _twitch_resource_key(self.broadcaster_user_id, "channel_point_reward", reward_id),
                "user_id": user_id,
                "user_name": user_name,
                "user_login": user_login,
                "user_input": user_input,
                "status": item.get("status"),
                "redeemed_at": redeemed_at,
            })
        return {"redemptions": result, "next_cursor": next_cursor}

    def recover_overflowed_reward_redemptions(self, *, max_rewards: int = 20,
                                                first: int = 50) -> dict[str, int | str | bool | list[str]]:
        """Recover currently-unfulfilled reward redemptions after EventSub overflow.

        Twitch exposes redemption history but not a replay API for arbitrary
        EventSub messages. This bounded scan only recovers still-unfulfilled
        redemptions for rewards owned by this application.
        """
        if type(max_rewards) is not int or not 1 <= max_rewards <= 50:
            raise ValueError("Reward recovery limit must be 1 to 50.")
        if type(first) is not int or not 1 <= first <= 50:
            raise ValueError("Reward recovery page size must be 1 to 50.")
        websocket = self._websocket
        diagnostic_reader = getattr(websocket, "diagnostics", None)
        if not callable(diagnostic_reader):
            return {"checked": 0, "recovered": 0, "reason": "diagnostics_unavailable"}
        snapshot = diagnostic_reader()
        notifications = snapshot.get("notifications") if isinstance(snapshot, dict) else None
        overflow_types = notifications.get("pending_admission_overflow_by_type") if isinstance(
            notifications, dict) else None
        overflow_count = overflow_types.get(
            "channel.channel_points_custom_reward_redemption.add", 0
        ) if isinstance(overflow_types, dict) else 0
        overflow_first_seen = notifications.get(
            "pending_admission_overflow_first_seen_by_type", {}
        ) if isinstance(notifications, dict) else {}
        first_seen = overflow_first_seen.get(
            "channel.channel_points_custom_reward_redemption.add"
        ) if isinstance(overflow_first_seen, dict) else None
        overflow_last_seen = notifications.get(
            "pending_admission_overflow_last_seen_by_type", {}
        ) if isinstance(notifications, dict) else {}
        last_seen = overflow_last_seen.get(
            "channel.channel_points_custom_reward_redemption.add"
        ) if isinstance(overflow_last_seen, dict) else None
        if isinstance(overflow_count, bool) or not isinstance(overflow_count, int) or overflow_count < 1:
            return {"checked": 0, "recovered": 0, "reason": "no_recoverable_overflow"}
        if (isinstance(first_seen, bool) or not isinstance(first_seen, int)
                or first_seen < 1 or isinstance(last_seen, bool)
                or not isinstance(last_seen, int) or last_seen < first_seen):
            return {"checked": 0, "recovered": 0, "reason": "recovery_window_unavailable"}
        rewards = self.list_custom_rewards(force_refresh=True)
        checked = recovered = outside_window = 0
        rewards_scanned = pages_scanned = 0
        partial_reasons = []
        shutdown_requested = False
        if len(rewards) > max_rewards:
            partial_reasons.append("reward_limit")
        # Persist a stable reward-ID cursor so bounded batches continue fairly
        # after process restarts and reward catalog ordering changes.
        ordered_rewards = sorted(
            rewards, key=lambda item: item.get("id", "") if isinstance(item, dict) else ""
        )
        reward_count = len(ordered_rewards)
        last_reward_id = self._redemption_status_store.overflow_recovery_last_reward_id()
        start_index = next(
            (index for index, item in enumerate(ordered_rewards)
             if last_reward_id is None or item.get("id", "") > last_reward_id),
            0,
        )
        selected_rewards = (
            ordered_rewards[start_index:] + ordered_rewards[:start_index]
        )[:max_rewards]
        for reward in selected_rewards:
            reward_id = reward.get("id") if isinstance(reward, dict) else None
            if not _valid_twitch_reward_id(reward_id):
                # Reject malformed catalog identities before using them as
                # recovery cursors or passing them to Helix history queries.
                partial_reasons.append("invalid_reward_record")
                continue
            rewards_scanned += 1
            # Keep the durable reward cursor on this reward until its history
            # is fully scanned. The per-reward pagination checkpoint resumes
            # partial pages; advancing the catalog cursor early would defer a
            # partial reward until the entire catalog wrapped around.
            reward_complete = True
            progress_map = notifications.get("redemption_recovery_progress", {}) if isinstance(
                notifications, dict) else {}
            saved_progress = progress_map.get(reward_id) if isinstance(progress_map, dict) else None
            if (isinstance(saved_progress, dict)
                    and saved_progress.get("first_seen") == first_seen
                    and saved_progress.get("last_seen") == last_seen
                    and isinstance(saved_progress.get("cursor"), str)):
                cursor = saved_progress["cursor"]
            else:
                cursor = None
                setter = getattr(websocket, "set_redemption_recovery_progress", None)
                if callable(setter):
                    setter(reward_id, None)
            seen_cursors = {cursor} if cursor is not None else set()
            # Bound recovery to at most 250 redemptions per reward per run.
            # Helix sorts newest-first, so an older-than-window record ends
            # pagination for this reward.
            for _page_index in range(5):
                if self._redemption_reconcile_stop.is_set():
                    shutdown_requested = True
                    partial_reasons.append("shutdown_requested")
                    break
                page = self.list_custom_reward_redemptions_page(
                    reward_id, status="UNFULFILLED", first=first,
                    after=cursor, sort="NEWEST",
                )
                pages_scanned += 1
                stop_reward = False
                for redemption in page.get("redemptions", []):
                    if self._redemption_reconcile_stop.is_set():
                        shutdown_requested = True
                        partial_reasons.append("shutdown_requested")
                        break
                    checked += 1
                    redemption_id = redemption["id"]
                    try:
                        redeemed_timestamp = datetime.fromisoformat(
                            redemption["redeemed_at"].replace("Z", "+00:00")
                        ).timestamp()
                    except (TypeError, ValueError, OverflowError):
                        continue
                    # Replay only the bounded interval in which queue loss
                    # was observed, with a five-minute clock-skew allowance.
                    if redeemed_timestamp < first_seen - 300:
                        outside_window += 1
                        stop_reward = True
                        break
                    if redeemed_timestamp > last_seen + 300:
                        outside_window += 1
                        continue
                    if self._redemption_status_store.get(
                            self.broadcaster_user_id, redemption_id) is not None:
                        continue
                    delivery_id = "helix-recovery:" + hashlib.sha256(
                        redemption_id.encode("utf-8")).hexdigest()
                    event = NormalizedEvent(
                        provider="twitch", platform="twitch",
                        event_type="channel.reward_redemption",
                        channel_id=self.broadcaster_user_id,
                        account_id=self.broadcaster_user_id,
                        actor_id=redemption["user_id"],
                        occurred_at=redemption["redeemed_at"],
                        delivery_id=delivery_id,
                        data={
                            "broadcaster_user_id": self.broadcaster_user_id,
                            "redemption_id": redemption_id,
                            "user_id": redemption["user_id"],
                            "user_login": redemption["user_login"],
                            "user_name": redemption["user_name"],
                            "user_input": redemption["user_input"],
                            "status": "unfulfilled",
                            "redeemed_at": redemption["redeemed_at"],
                            "reward": {
                                "id": reward_id, "title": redemption["reward_title"],
                                "prompt": redemption["reward_prompt"],
                                "cost": redemption["reward_cost"],
                            },
                            "recovered_from": "twitch_helix_redemption_history",
                        },
                    )
                    self._receive_normalized_event(event)
                    recovered += 1
                if shutdown_requested:
                    # Do not advance the durable cursor: this page was only
                    # partially admitted and must be replayed after reconnect.
                    break
                if stop_reward:
                    setter = getattr(websocket, "set_redemption_recovery_progress", None)
                    if callable(setter):
                        setter(reward_id, None)
                    break
                next_cursor = page.get("next_cursor")
                if next_cursor is None:
                    setter = getattr(websocket, "set_redemption_recovery_progress", None)
                    if callable(setter):
                        setter(reward_id, None)
                    break
                if (not isinstance(next_cursor, str) or not next_cursor
                        or len(next_cursor) > 512
                        or any(ord(char) < 33 or ord(char) > 126 for char in next_cursor)
                        or next_cursor in seen_cursors):
                    partial_reasons.append("invalid_or_repeated_cursor")
                    reward_complete = False
                    break
                seen_cursors.add(next_cursor)
                cursor = next_cursor
                setter = getattr(websocket, "set_redemption_recovery_progress", None)
                if not callable(setter) or not setter(reward_id, {
                    "cursor": cursor, "first_seen": first_seen, "last_seen": last_seen,
                }):
                    partial_reasons.append("resume_state_unavailable")
                    reward_complete = False
                    break
            else:
                # A cursor remains after the fifth page: this reward's
                # history is not fully scanned in this bounded run.
                partial_reasons.append("page_limit")
                reward_complete = False
            if shutdown_requested:
                # The current reward may only be partially admitted. Leave the
                # durable reward cursor on the previous completed reward so
                # restart replays this reward before moving on.
                break
            if reward_complete:
                self._redemption_status_store.save_overflow_recovery_last_reward_id(
                    reward_id
                )
        return {
            "checked": checked, "recovered": recovered,
            "outside_recovery_window": outside_window,
            "reason": "partial" if partial_reasons else "completed",
            "partial": bool(partial_reasons),
            "partial_reasons": partial_reasons,
            "rewards_available": len(rewards),
            "rewards_scanned": rewards_scanned,
            "pages_scanned": pages_scanned,
            "overflow_observed": min(overflow_count, 2**31 - 1),
        }

    def recover_custom_reward_redemption(self, reward_id: str, redemption_id: str) -> dict:
        """Resolve an ambiguous mutation by querying each authoritative Helix state."""
        if (not _valid_twitch_reward_id(reward_id)
                or not isinstance(redemption_id, str)
                or not re.fullmatch(r"[!-~]{1,64}", redemption_id, flags=re.ASCII)):
            raise ValueError("Reward redemption identity is invalid.")
        # A recovery result describes the state observed by this operation,
        # not the time at which its final response happens to arrive.
        observed_at = datetime.now().astimezone().isoformat()
        for state in ("UNFULFILLED", "FULFILLED", "CANCELED"):
            page = self.list_custom_reward_redemptions_page(
                reward_id, status=state, first=1, redemption_id=redemption_id,
            )
            records = page.get("redemptions") if isinstance(page, dict) else None
            if (not isinstance(records, list) or len(records) > 1
                    or any(not isinstance(item, dict)
                           or item.get("broadcaster_id") != self.broadcaster_user_id
                           or item.get("id") != redemption_id
                           or item.get("reward_id") != reward_id
                           or item.get("status") != state
                           for item in records)):
                raise ConnectionError("Twitch redemption recovery returned a mismatched identity or state.")
            if records:
                confirmed = state.lower()
                applied = self._redemption_status_store.record_confirmed_status(
                    broadcaster_id=self.broadcaster_user_id,
                    redemption_id=redemption_id, reward_id=reward_id,
                    status=confirmed, updated_at=observed_at,
                )
                identity = _twitch_resource_key(
                    self.broadcaster_user_id, "channel_point_redemption", redemption_id)
                if applied in {"stale", "unordered"}:
                    current = self._redemption_status_store.get(
                        self.broadcaster_user_id, redemption_id)
                    return {
                        "redemption_id": redemption_id, "reward_id": reward_id,
                        "status": current["status"].upper() if current else "UNKNOWN",
                        "confirmed": True, "state_current": False,
                        "stale": applied == "stale", "unordered": applied == "unordered",
                        "resource_identity": identity,
                    }
                return {
                    "redemption_id": redemption_id, "reward_id": reward_id,
                    "status": state, "confirmed": True, "state_current": True,
                    "resource_identity": identity,
                }
        return {"redemption_id": redemption_id, "reward_id": reward_id,
                "status": "UNKNOWN", "confirmed": False}

    def update_custom_reward_redemption(self, reward_id: str, redemption_id: str,
                                        status: str) -> dict:
        """Fulfil or cancel one redemption; never retries an ambiguous mutation."""
        if (not _valid_twitch_reward_id(reward_id)
                or not isinstance(redemption_id, str)
                or not re.fullmatch(r"[!-~]{1,64}", redemption_id, flags=re.ASCII)
                or not isinstance(status, str) or status not in {"FULFILLED", "CANCELED"}):
            raise ValueError("Reward redemption update is invalid.")
        token = self._broadcaster_access_token(
            "channel:manage:redemptions",
            "The broadcaster redemption-management grant is unavailable.",
        )
        credentials = read_twitch_credentials(self.data_dir)
        if credentials is None:
            raise ConnectionError("Twitch application credentials are unavailable.")
        # Fence this mutation acknowledgement against newer EventSub updates
        # that may arrive while Twitch is processing the PATCH.
        observed_at = datetime.now().astimezone().isoformat()
        try:
            response = requests.patch(
                "https://api.twitch.tv/helix/channel_points/custom_rewards/redemptions",
                params={"broadcaster_id": self.broadcaster_user_id, "reward_id": reward_id,
                        "id": redemption_id},
                json={"status": status},
                headers={"Authorization": "Bearer " + token,
                         "Client-Id": credentials["client_id"], "Content-Type": "application/json"},
                timeout=(5, 15), stream=True,
            )
        except requests.Timeout:
            raise ConnectionError("Twitch redemption update timed out; its outcome may be unknown.") from None
        except requests.RequestException:
            raise ConnectionError("Twitch redemption update could not reach the API; its outcome may be unknown.") from None
        try:
            if response.status_code != 200:
                raise ConnectionError("Twitch redemption status update was not confirmed.")
            payload = read_bounded_json(response, max_bytes=128 * 1024)
        except (ValueError, TypeError):
            raise ConnectionError("Twitch redemption update returned an invalid acknowledgement.") from None
        except requests.RequestException:
            raise ConnectionError("Twitch redemption update response was interrupted; its outcome may be unknown.") from None
        finally:
            response.close()
        records = payload.get("data") if isinstance(payload, dict) else None
        if (not isinstance(records, list) or len(records) != 1
                or not isinstance(records[0], dict)
                or records[0].get("broadcaster_id") != self.broadcaster_user_id
                or records[0].get("id") != redemption_id
                or not isinstance(records[0].get("reward"), dict)
                or records[0]["reward"].get("id") != reward_id
                or records[0].get("status") != status):
            raise ConnectionError("Twitch redemption status update could not be confirmed.")
        applied = self._redemption_status_store.record_confirmed_status(
            broadcaster_id=self.broadcaster_user_id, redemption_id=redemption_id,
            reward_id=reward_id, status=status.lower(),
            updated_at=observed_at,
        )
        if applied in {"stale", "unordered"}:
            # A newer EventSub delivery may have committed while PATCH was in
            # flight. The Helix acknowledgement confirms the mutation, but it
            # must not be presented as the current local state when our
            # timestamp fence deliberately retained that newer observation.
            current = self._redemption_status_store.get(
                self.broadcaster_user_id, redemption_id)
            return {
                "redemption_id": redemption_id, "reward_id": reward_id,
                "status": current["status"].upper() if current else "UNKNOWN",
                "confirmed": True, "state_current": False,
                "stale": applied == "stale",
                "unordered": applied == "unordered",
                "resource_identity": _twitch_resource_key(
                    self.broadcaster_user_id, "channel_point_redemption", redemption_id),
                "reward_identity": _twitch_resource_key(
                    self.broadcaster_user_id, "channel_point_reward", reward_id),
            }
        return {"redemption_id": redemption_id, "reward_id": reward_id, "status": status,
                "confirmed": True, "state_current": True,
                "resource_identity": _twitch_resource_key(self.broadcaster_user_id, "channel_point_redemption", redemption_id),
                "reward_identity": _twitch_resource_key(self.broadcaster_user_id, "channel_point_reward", reward_id)}

    def resolve_reward_permission(self, permission: str, user_id: str) -> bool:
        """Resolve redemption roles against Twitch's authenticated Helix role APIs.

        The reward EventSub payload itself carries no badge/role evidence.
        Subscription, VIP and moderator membership lookups all require the
        broadcaster-owned grant: Helix Get Moderators requires the broadcaster
        identity and moderation:read (or channel:manage:moderators). The
        separate moderator grant is for moderator-scoped EventSub/actions, not
        for querying the broadcaster's moderator list. Fail closed on errors.
        """
        if (not isinstance(permission, str)
                or permission not in {"subscriber", "vip", "moderator", "broadcaster"}
                or not isinstance(user_id, str) or not user_id.isdigit()
                or len(user_id) > 32):
            return False
        if user_id == self.broadcaster_user_id:
            return True

        credentials = read_twitch_credentials(self.data_dir)
        if credentials is None:
            raise ConnectionError("Twitch application credentials are unavailable.")

        def lookup(oauth, required_scope: str | tuple[str, ...], endpoint: str, *,
                   expected_user_id: str | None = None) -> bool:
            required_scopes = ((required_scope,) if isinstance(required_scope, str)
                               else required_scope)
            if (not isinstance(required_scopes, tuple) or not required_scopes
                    or any(not isinstance(scope, str) or not scope for scope in required_scopes)):
                raise PermissionError("The required Twitch role authorization is unavailable.")
            if oauth is None:
                raise PermissionError("The required Twitch role authorization is unavailable.")
            status = oauth.store.status()
            scopes = status.get("scopes", []) if isinstance(status, dict) else []
            token_user_id = status.get("user_id") if isinstance(status, dict) else None
            if (not isinstance(status, dict)
                    or status.get("connected") is not True
                    or not isinstance(scopes, list)
                    or any(not isinstance(scope, str) for scope in scopes)
                    or not any(scope in scopes for scope in required_scopes)
                    or not isinstance(token_user_id, str)
                    or re.fullmatch(r"[0-9]{1,32}", token_user_id) is None
                    or (expected_user_id is not None and token_user_id != expected_user_id)):
                raise PermissionError("The required Twitch role authorization is unavailable.")
            try:
                token = oauth.get_valid_access_token()
            except Exception:
                raise PermissionError("The required Twitch role access token is unavailable.") from None
            if not isinstance(token, str) or not token.strip():
                raise PermissionError("The required Twitch role access token is unavailable.")
            try:
                response = requests.get(
                    endpoint,
                    params={"broadcaster_id": self.broadcaster_user_id, "user_id": user_id},
                    headers={"Authorization": "Bearer " + token,
                             "Client-Id": credentials["client_id"]},
                    timeout=(5, 15), stream=True,
                )
            except requests.Timeout:
                raise ConnectionError("Twitch role lookup timed out.") from None
            except requests.RequestException:
                raise ConnectionError("Twitch role lookup could not reach the API.") from None
            try:
                if response.status_code != 200:
                    raise ConnectionError("Twitch role lookup was not authorized or is unavailable.")
                payload = read_bounded_json(response, max_bytes=256 * 1024)
            except (ValueError, TypeError):
                raise ConnectionError("Twitch role lookup returned invalid data.") from None
            finally:
                response.close()
            records = payload.get("data") if isinstance(payload, dict) else None
            if not isinstance(records, list) or len(records) > 1:
                raise ConnectionError("Twitch role lookup returned an invalid result set.")
            if not records:
                return False
            record = records[0]
            return isinstance(record, dict) and record.get("user_id") == user_id

        if permission in {"subscriber", "vip"}:
            scope = ("channel:read:subscriptions" if permission == "subscriber"
                     else "channel:read:vips")
            endpoint = ("https://api.twitch.tv/helix/subscriptions" if permission == "subscriber"
                        else "https://api.twitch.tv/helix/channels/vips")
            # Subscription/VIP evidence must be queried with the broadcaster's
            # own grant. A valid token for another account is not sufficient,
            # even if it happens to carry the requested scope.
            if lookup(
                self.broadcaster_oauth, scope, endpoint,
                expected_user_id=self.broadcaster_user_id,
            ):
                return True
        if permission == "moderator":
            if lookup(
                self.broadcaster_oauth, ("moderation:read", "channel:manage:moderators"),
                "https://api.twitch.tv/helix/moderation/moderators",
                expected_user_id=self.broadcaster_user_id,
            ):
                return True
        return False

    def send_chat(self, message: OutboundMessage) -> DeliveryResult:
        try:
            result = self._chat_sender.send_chat(message)
        except Exception:
            # The adapter cannot know whether an injected/custom sender failed
            # before or after publishing. Preserve the provider contract and
            # avoid automatic retries that could duplicate a public message.
            return DeliveryResult(
                "twitch", "twitch", "unknown",
                detail="Twitch chat sender failed; delivery outcome is unknown.",
            )
        if not isinstance(result, DeliveryResult):
            # A malformed sender response is equally ambiguous: do not let an
            # integration defect escape into the runtime retry machinery.
            return DeliveryResult(
                "twitch", "twitch", "unknown",
                detail="Twitch chat sender returned an invalid delivery result.",
            )
        return result


    def create_shoutout(self, target_user_id: str) -> DeliveryResult:
        if self._moderation_client is None:
            return DeliveryResult("twitch", "twitch", "permanent_failure",
                                  detail="Dedicated Twitch moderator authorization is not connected.")
        return self._moderation_client.create_shoutout(target_user_id)


    def create_raid(self, target_user_id: str) -> DeliveryResult:
        if self._raid_client is None:
            return DeliveryResult("twitch", "twitch", "permanent_failure",
                                  detail="Twitch broadcaster authorization is not connected.")
        return self._raid_client.create_raid(target_user_id)

    def cancel_raid(self) -> DeliveryResult:
        if self._raid_client is None:
            return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Twitch broadcaster authorization is not connected.")
        return self._raid_client.cancel_raid()


    def send_announcement(self, message: str, color: str = "primary") -> DeliveryResult:
        if self._moderation_client is None:
            return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Dedicated Twitch moderation authorization is not connected.")
        return self._moderation_client.send_announcement(message, color)

    def delete_chat_message(self, message_id: str) -> DeliveryResult:
        if self._moderation_client is None:
            return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Dedicated Twitch moderation authorization is not connected.")
        return self._moderation_client.delete_chat_message(message_id)

    def clear_chat(self) -> DeliveryResult:
        if self._moderation_client is None:
            return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Dedicated Twitch moderation authorization is not connected.")
        return self._moderation_client.clear_chat()

    def get_pinned_chat_message(self) -> dict | DeliveryResult:
        if self._moderation_client is None:
            return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Dedicated Twitch moderation authorization is not connected.")
        return self._moderation_client.get_pinned_chat_message()

    def pin_chat_message(self, message_id: str, duration_seconds: int | None = None) -> DeliveryResult:
        if self._moderation_client is None:
            return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Dedicated Twitch moderation authorization is not connected.")
        return self._moderation_client.pin_chat_message(message_id, duration_seconds)

    def update_pinned_chat_message(self, message_id: str, duration_seconds: int | None = None) -> DeliveryResult:
        if self._moderation_client is None:
            return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Dedicated Twitch moderation authorization is not connected.")
        return self._moderation_client.update_pinned_chat_message(message_id, duration_seconds)

    def unpin_chat_message(self, message_id: str) -> DeliveryResult:
        if self._moderation_client is None:
            return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Dedicated Twitch moderation authorization is not connected.")
        return self._moderation_client.unpin_chat_message(message_id)

    def add_blocked_term(self, term: str) -> DeliveryResult:
        if self._moderation_client is None:
            return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Dedicated Twitch moderation authorization is not connected.")
        return self._moderation_client.add_blocked_term(term)

    def remove_blocked_term(self, term_id: str) -> DeliveryResult:
        if self._moderation_client is None:
            return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Dedicated Twitch moderation authorization is not connected.")
        return self._moderation_client.remove_blocked_term(term_id)

    def manage_automod_message(self, message_id: str, action: str) -> DeliveryResult:
        if self._moderation_client is None:
            return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Dedicated Twitch moderation authorization is not connected.")
        return self._moderation_client.manage_automod_message(message_id, action)

    def set_automod_settings(self, settings: dict) -> DeliveryResult:
        if self._moderation_client is None:
            return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Dedicated Twitch moderation authorization is not connected.")
        return self._moderation_client.set_automod_settings(settings)

    def set_shield_mode(self, enabled: bool) -> DeliveryResult:
        if self._moderation_client is None:
            return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Dedicated Twitch moderation authorization is not connected.")
        return self._moderation_client.set_shield_mode(enabled)

    def set_slow_mode(self, enabled: bool, wait_time: int = 30) -> DeliveryResult:
        if self._moderation_client is None:
            return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Dedicated Twitch moderation authorization is not connected.")
        return self._moderation_client.set_slow_mode(enabled, wait_time)

    def set_chat_mode(self, mode: str, enabled: bool, duration: int = 0) -> DeliveryResult:
        if self._moderation_client is None:
            return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Dedicated Twitch moderation authorization is not connected.")
        return self._moderation_client.set_chat_mode(mode, enabled, duration)

    def set_chat_color(self, color: str) -> DeliveryResult:
        if self._moderation_client is None:
            return DeliveryResult("twitch", "twitch", "permanent_failure", detail="Dedicated Twitch moderation authorization is not connected.")
        return self._moderation_client.set_chat_color(color)

    def timeout_user(self, user_id: str, duration_seconds: int, reason: str = "") -> DeliveryResult:
        if self._moderation_client is None:
            return DeliveryResult("twitch", "twitch", "permanent_failure",
                                  detail="Dedicated Twitch moderation authorization is not connected.")
        return self._moderation_client.timeout_user(user_id, duration_seconds, reason)


    def ban_user(self, user_id: str, reason: str = "") -> DeliveryResult:
        if self._moderation_client is None:
            return DeliveryResult("twitch", "twitch", "permanent_failure",
                                  detail="Dedicated moderation authorization is not connected.")
        return self._moderation_client.ban_user(user_id, reason)

    def unban_user(self, user_id: str) -> DeliveryResult:
        if self._moderation_client is None:
            return DeliveryResult("twitch", "twitch", "permanent_failure",
                                  detail="Dedicated moderation authorization is not connected.")
        return self._moderation_client.unban_user(user_id)
