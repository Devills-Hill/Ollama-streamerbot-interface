"""Provider-neutral event-to-action trigger matching.

Only normalized, validated provider events enter this module. Trigger filters are
intentionally small and exact; unsupported trigger semantics never match.
"""
from __future__ import annotations

from collections import OrderedDict
from datetime import datetime
import json
import re
import shlex
import threading
from typing import Any, Mapping
from urllib.parse import urlsplit

from action_execution import ExecutionContext
from provider_contracts import NormalizedEvent

def _is_rfc3339_timestamp(value: object) -> bool:
    if not isinstance(value, str) or not re.fullmatch(
            r"\d{4}-\d{2}-\d{2}[Tt]\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:[Zz]|[+-]\d{2}:\d{2})",
            value, flags=re.ASCII):
        return False
    try:
        normalized = value[:-1] + "+00:00" if value[-1:] in {"Z", "z"} else value
        parsed = datetime.fromisoformat(normalized)
    except ValueError:
        return False
    return parsed.tzinfo is not None and parsed.utcoffset() is not None

 
def _parse_rfc3339_timestamp(value: str) -> datetime:
    """Parse a validated RFC3339 timestamp, including lowercase UTC markers."""
    normalized = value[:-1] + "+00:00" if value[-1:] in {"Z", "z"} else value
    return datetime.fromisoformat(normalized)


EVENT_TRIGGER_TYPES = {
    "channel.chat.message": {"chat.message", "chat.command"},
    # Compatibility alias emitted by older chat providers and integrations.
    "chat.message": {"chat.message", "chat.command"},
    "channel.follow": {"channel.follow"},
    "channel.subscribe": {"channel.subscription", "channel.subscription.gift_subscription", "channel.chat.notification"},
    "channel.subscription.gift": {"channel.subscription", "channel.chat.notification", "channel.subscription.gift_bomb"},
    "channel.subscription.message": {"channel.subscription", "channel.chat.notification"},
    "channel.subscription.end": {"channel.subscription"},
    "channel.subscription.community_gift": {"channel.subscription"},
    "channel.subscription.gift_upgrade": {"channel.subscription"},
    "channel.subscription.prime_upgrade": {"channel.subscription"},
    "channel.subscription": {"channel.subscription"},
    "channel.raid": {"channel.raid"},
    "channel.chat.notification": {"channel.chat.notification", "channel.subscription.pay_it_forward"},
    "channel.chat.user_message_hold": {"channel.chat.message_moderation"},
    "channel.chat.user_message_update": {"channel.chat.message_moderation"},
    "automod.message.hold": {"twitch.automod.message.hold"},
    "automod.message.update": {"twitch.automod.message.update"},
    "channel.cheer": {"channel.cheer"},
    "channel.hype_train.begin": {"channel.hype_train"},
    "channel.hype_train.progress": {"channel.hype_train"},
    "channel.hype_train.end": {"channel.hype_train"},
    "channel.poll.begin": {"channel.poll"},
    "channel.poll.progress": {"channel.poll"},
    "channel.poll.end": {"channel.poll"},
    "channel.prediction.begin": {"channel.prediction"},
    "channel.prediction.progress": {"channel.prediction"},
    "channel.prediction.lock": {"channel.prediction"},
    "channel.prediction.end": {"channel.prediction"},
    "channel.goal.begin": {"channel.goal"},
    "channel.goal.progress": {"channel.goal"},
    "channel.goal.end": {"channel.goal"},
    "channel.charity_campaign.start": {"channel.charity"},
    "channel.charity_campaign.progress": {"channel.charity"},
    "channel.charity_campaign.stop": {"channel.charity"},
    "channel.charity_campaign.donate": {"channel.charity"},
    "channel.update": {"channel.update"},
    "channel.stream.marker.create": {"channel.stream_marker"},
    "channel.stream_marker": {"channel.stream_marker"},
    "channel.shoutout.create": {"channel.shoutout"},
    "channel.shoutout.receive": {"channel.shoutout"},
    "channel.guest_star_session.begin": {"channel.guest_star"},
    "channel.guest_star_session.end": {"channel.guest_star"},
    "channel.guest_star_guest.update": {"channel.guest_star"},
    "channel.guest_star_settings.update": {"channel.guest_star"},
    "channel.shared_chat.begin": {"channel.shared_chat"},
    "channel.shared_chat.update": {"channel.shared_chat"},
    "channel.shared_chat.end": {"channel.shared_chat"},
    "channel.chat_settings.update": {"channel.chat_settings"},
    "channel.moderator.add": {"channel.moderator"},
    "channel.moderator.remove": {"channel.moderator"},
    "channel.vip.add": {"channel.vip"},
    "channel.vip.remove": {"channel.vip"},
    "channel.shield_mode.begin": {"channel.shield_mode"},
    "channel.shield_mode.end": {"channel.shield_mode"},
    "channel.suspicious_user.message": {"channel.suspicious_user"},
    "channel.suspicious_user.update": {"channel.suspicious_user"},
    "channel.unban_request.create": {"channel.unban_request"},
    "channel.unban_request.resolve": {"channel.unban_request"},
    "channel.chat.clear": {"channel.chat.clear"},
    "channel.chat.clear_user_messages": {"channel.chat.clear"},
    "channel.chat.message_delete": {"channel.chat.message_delete"},
    "channel.warning.send": {"channel.warning"},
    "channel.warning.acknowledge": {"channel.warning"},
    "channel.stream_marker": {"channel.stream_marker"},
    "automod.message.hold": {"twitch.automod.message.hold"},
    "automod.message.update": {"twitch.automod.message.update"},
    "channel.reward_redemption": {"channel.reward_redemption"},
    "channel.reward_redemption_update": {"channel.reward_redemption_update"},
    "channel.ad_break.begin": {"channel.ad_break.begin"},
    "channel.ban": {"channel.ban"},
    "channel.unban": {"channel.unban"},
    "quote.added": {"quote.added"},
    "quote.shown": {"quote.shown"},
    "custom.event": {"custom.event"},
    "sub_counter.rollover": {"sub_counter.rollover"},
    "global.variable.changed": {
        "global.variable.changed", "global.variable.created",
        "global.variable.updated", "global.variable.deleted",
        "user.global.variable.updated",
    },
    "global.variable.created": {"global.variable.changed"},
    "global.variable.updated": {"global.variable.changed"},
    "global.variable.deleted": {"global.variable.changed"},
    "user.global.variable.updated": {"global.variable.changed"},
    "stream.online": {"stream.online"},
    "stream.offline": {"stream.offline"},
    "obs.connected": {"obs.connected"},
    "obs.disconnected": {"obs.disconnected"},
    "obs.streaming.started": {"obs.streaming.started"},
    "obs.streaming.stopped": {"obs.streaming.stopped"},
    "obs.recording.started": {"obs.recording.started"},
    "obs.recording.stopped": {"obs.recording.stopped"},
    "obs.scene.changed": {"obs.scene.changed"},
    "obs.event": {"obs.event"},
    "obs.vendor_event": {"obs.vendor_event"},
}

def _valid_obs_identifier(value: Any, *, maximum: int = 256) -> bool:
    return (
        type(value) is str and 0 < len(value) <= maximum and bool(value.strip())
        and not any(
            ord(char) < 32 or ord(char) == 127
            or 0xD800 <= ord(char) <= 0xDFFF
            for char in value
        )
    )


def _valid_obs_property_key(value: Any) -> bool:
    if type(value) is not str or not 1 <= len(value) <= 128:
        return False
    if value.startswith("obsEvent."):
        return False
    # OBS properties may be nested paths. Validate every segment separately
    # so empty segments and overlong components cannot create ambiguous paths.
    return all(
        1 <= len(segment) <= 64
        and bool(re.fullmatch(r"[A-Za-z0-9_-]+", segment, flags=re.ASCII))
        for segment in value.split(".")
    )


def _project_obs_mapping(value: Mapping[str, Any], *, depth: int = 0) -> dict[str, Any]:
    """Project bounded, safe OBS properties for Action template contexts."""
    if depth > 4:
        return {}
    projected: dict[str, Any] = {}
    for scanned, (key, item) in enumerate(value.items()):
        if scanned >= 512 or len(projected) >= 128:
            break
        if not _valid_obs_property_key(key):
            continue
        if isinstance(item, Mapping):
            nested = _project_obs_mapping(item, depth=depth + 1)
            if nested:
                projected[key] = nested
        elif type(item) is list:
            safe_items = [
                child for child in item[:32]
                if _valid_obs_event_value(child)
            ]
            if safe_items:
                projected[key] = safe_items
        elif _valid_obs_event_value(item):
            projected[key] = item
    return projected


def _valid_obs_event_value(value: Any) -> bool:
    """OBS event filters support bounded JSON scalar values with exact types."""
    if type(value) is str:
        return len(value) <= 500 and not any(
            0xD800 <= ord(char) <= 0xDFFF for char in value
        )
    if type(value) is bool or value is None:
        return True
    if type(value) is int:
        return -(2 ** 53) <= value <= 2 ** 53
    if type(value) is float:
        import math
        return math.isfinite(value)
    return False


MAX_SEEN_DELIVERIES = 2048

_SENSITIVE_EVENT_KEY_MARKERS = (
    "token", "secret", "password", "authorization", "authentication",
    "authcontext", "authheader", "authtoken", "bearer", "apikey",
    "privatekey", "signingkey", "signature", "cookie", "credential",
    "rawpayload", "providerdebug", "debug", "headers",
)


def _valid_unique_string_options(value: Any, allowed: set[str]) -> bool:
    """Validate an enum list without hashing untrusted JSON values."""
    if not isinstance(value, list) or not value or len(value) > len(allowed):
        return False
    if any(not isinstance(item, str) or item not in allowed for item in value):
        return False
    return len(set(value)) == len(value)


def _is_twitch_user_id(value: Any) -> bool:
    """Accept only canonical ASCII decimal Twitch user identities."""
    return type(value) is str and 1 <= len(value) <= 32 and all("0" <= char <= "9" for char in value)




def _twitch_chat_bits(data: Mapping[str, Any]) -> Any:
    """Read cheer bits across native EventSub and runtime chat envelopes."""
    bits = data.get("bits")
    if bits is not None:
        return bits
    cheer = data.get("cheer")
    if isinstance(cheer, Mapping) and cheer.get("bits") is not None:
        return cheer.get("bits")
    # EventSub's ChatMessage adapter keeps the original message object under
    # message_data while exposing its text as the runtime-facing "message".
    # Read that nested bits field too, otherwise minimum/maximum cheer filters
    # silently reject real Twitch chat events even though the provider supplied
    # the cheer metadata.
    for key in ("message_data", "message"):
        nested = data.get(key)
        if isinstance(nested, Mapping) and nested.get("bits") is not None:
            return nested.get("bits")
    return None


def _is_valid_twitch_identity_filter_config(config: Mapping[str, Any],
                                                id_key: str, login_key: str,
                                                name_key: str | None = None) -> bool:
    """Validate configured identity filter values without requiring event-side fields."""
    if id_key in config and not _is_twitch_user_id(config[id_key]):
        return False
    if login_key in config and (
            not isinstance(config[login_key], str)
            or not re.fullmatch(r"[A-Za-z0-9_]{1,25}", config[login_key], flags=re.ASCII)):
        return False
    if name_key is not None and name_key in config and (
            not isinstance(config[name_key], str)
            or not config[name_key].strip() or len(config[name_key]) > 100
            or any(ord(char) < 32 or ord(char) == 127 for char in config[name_key])):
        return False
    return True


def _matches_twitch_identity_filter(config: Mapping[str, Any], event: NormalizedEvent,
                                    id_key: str, login_key: str,
                                    name_key: str | None = None) -> bool:
    """Validate Twitch identity filters and compare login/display names case-insensitively."""
    if event.provider != "twitch":
        return False
    if (
        event.event_type in {"channel.chat.message", "chat.message"}
        and any(key in config for key in (id_key, login_key, name_key) if key is not None)
    ):
        # A chat identity filter must bind the payload's chatter to the
        # normalized envelope actor. Matching only user_id/user_login from
        # payload data would allow inconsistent normalized events to pass.
        payload_actor_id = event.data.get("user_id")
        if (
            not _is_twitch_user_id(payload_actor_id)
            or not _is_twitch_user_id(event.actor_id)
            or event.actor_id != payload_actor_id
        ):
            return False
    if id_key in config and (
            not _is_twitch_user_id(config[id_key])
            or event.data.get(id_key) != config[id_key]):
        return False
    if login_key in config and (
            not isinstance(config[login_key], str)
            or not re.fullmatch(r"[A-Za-z0-9_]{1,25}", config[login_key], flags=re.ASCII)
            or not isinstance(event.data.get(login_key), str)
            or event.data[login_key].casefold() != config[login_key].casefold()):
        return False
    if name_key is not None and name_key in config and (
            not isinstance(config[name_key], str)
            or not config[name_key].strip() or len(config[name_key]) > 100
            or any(ord(char) < 32 or ord(char) == 127 for char in config[name_key])
            or not isinstance(event.data.get(name_key), str)
            or not event.data[name_key].strip() or len(event.data[name_key]) > 100
            or any(ord(char) < 32 or ord(char) == 127 for char in event.data[name_key])
            or event.data[name_key].casefold() != config[name_key].casefold()):
        return False
    return True


def _safe_event_data(value: Any) -> Any:
    """Detach event payloads while excluding credentials and diagnostic internals."""
    if isinstance(value, Mapping):
        safe: dict[str, Any] = {}
        for key, item in value.items():
            if not isinstance(key, str):
                continue
            normalized = re.sub(r"[^a-z0-9]", "", key.casefold())
            if normalized == "auth" or any(
                marker in normalized for marker in _SENSITIVE_EVENT_KEY_MARKERS
            ):
                continue
            safe[key] = _safe_event_data(item)
        return safe
    if isinstance(value, list):
        return [_safe_event_data(item) for item in value]
    return value


TWITCH_NATIVE_TRIGGER_TYPES = frozenset({
    "channel.follow", "channel.subscription", "channel.subscription.gift_subscription",
    "channel.subscription.gift_bomb", "channel.subscription.pay_it_forward",
    "channel.raid",
    "channel.chat.notification", "channel.chat.message_moderation",
    "channel.chat.message_delete", "channel.chat.clear",
    "channel.warning", "channel.unban_request", "channel.suspicious_user",
    "channel.moderator", "channel.vip", "channel.shield_mode",
    "channel.chat_settings", "channel.shared_chat", "channel.shoutout", "channel.guest_star",
    "channel.cheer", "channel.hype_train", "channel.poll",
    "stream.online", "stream.offline",
    "channel.prediction", "channel.goal", "channel.charity",
    "channel.update", "channel.stream_marker", "channel.ad_break.begin",
    "channel.reward_redemption", "channel.reward_redemption_update",
    "channel.ban", "channel.unban", "twitch.automod.message.hold",
    "twitch.automod.message.update",
})


class NativeActionTriggerRouter:
    """Match enabled action triggers and create bounded per-event contexts."""

    def __init__(self, *, max_seen_deliveries: int = MAX_SEEN_DELIVERIES):
        if isinstance(max_seen_deliveries, bool) or not isinstance(max_seen_deliveries, int) or not 1 <= max_seen_deliveries <= 100_000:
            raise ValueError("Delivery retention must be between 1 and 100000.")
        self.max_seen_deliveries = max_seen_deliveries
        self._seen: OrderedDict[str, None] = OrderedDict()
        # Claims remain pinned until queue admission commits or explicitly fails.
        # Committed delivery history is evictable; in-flight claims are not.
        self._inflight: set[str] = set()
        self._seen_lock = threading.Lock()

    @staticmethod
    def _matches(trigger: Mapping[str, Any], event: NormalizedEvent) -> bool:
        accepted = EVENT_TRIGGER_TYPES.get(event.event_type, set())
        trigger_type = trigger.get("type")
        if not isinstance(trigger_type, str) or trigger_type not in accepted:
            return False
        # Older integrations may emit the generic subscription envelope with
        # an explicit is_gift flag instead of a normalized subtype. Preserve
        # that compatibility only when subtype metadata is absent; if supplied,
        # it must be one of the known normalized EventSub subtypes.
        if event.provider == "twitch" and event.event_type == "channel.subscription":
            subtype = event.data.get("event_type")
            supported_subtypes = {
                "channel.subscribe", "channel.subscription.gift",
                "channel.subscription.message", "channel.subscription.end",
                "channel.subscription.community_gift",
                "channel.subscription.gift_upgrade",
                "channel.subscription.prime_upgrade",
            }
            if subtype is not None and (
                    not isinstance(subtype, str) or subtype not in supported_subtypes):
                return False
            if subtype is None and type(event.data.get("is_gift")) is not bool:
                return False
        raw_config = trigger.get("config", {})
        # Validate before alias triggers copy/modify their configuration.
        # dict(None) and dict(non-mappings) otherwise escape the matcher as
        # TypeError instead of safely rejecting malformed saved definitions.
        if not isinstance(raw_config, Mapping):
            return False
        # Dedicated gift triggers are narrow aliases over the real EventSub
        # contracts: recipient gifts arrive as channel.subscribe with is_gift,
        # while a Gift Bomb is the channel.subscription.gift batch event.
        if trigger_type == "channel.subscription.gift_subscription":
            if (event.event_type != "channel.subscribe"
                    or ("event_types" in raw_config
                        and raw_config["event_types"] != ["channel.subscribe"])):
                return False
            trigger = dict(trigger)
            trigger["type"] = "channel.subscription"
            config = dict(raw_config)
            config["is_gift"] = True
            config["event_types"] = ["channel.subscribe"]
            trigger["config"] = config
        elif trigger_type == "channel.subscription.gift_bomb":
            if (event.event_type != "channel.subscription.gift"
                    or ("event_types" in raw_config
                        and raw_config["event_types"] != ["channel.subscription.gift"])):
                return False
            total = event.data.get("total")
            if isinstance(total, bool) or not isinstance(total, int) or total < 2:
                return False
            trigger = dict(trigger)
            trigger["type"] = "channel.subscription"
            config = dict(raw_config)
            config["event_types"] = ["channel.subscription.gift"]
            config.setdefault("minimum_gifts", 2)
            trigger["config"] = config
        # These trigger contracts are sourced from Twitch EventSub and must
        # never match a similarly named event emitted by another provider.
        if trigger_type in TWITCH_NATIVE_TRIGGER_TYPES and event.provider != "twitch":
            return False
        if event.provider == "twitch" and event.event_type in {
                "channel.moderator.add", "channel.moderator.remove",
                "channel.vip.add", "channel.vip.remove"}:
            broadcaster_id = event.data.get("broadcaster_user_id")
            user_id = event.data.get("user_id")
            if (not _is_twitch_user_id(broadcaster_id)
                    or not isinstance(event.channel_id, str)
                    or event.channel_id != broadcaster_id
                    or not isinstance(event.account_id, str)
                    or event.account_id != broadcaster_id
                    or not _is_twitch_user_id(user_id)
                    or event.actor_id is not None):
                return False
        config = trigger.get("config", {})
        common_keys = {"platform", "channel_id", "account_id", "actor_id"}
        obs_keys = {"connection_id", "scene_name", "event_name", "vendor_name", "vendor_event_type"}
        if trigger.get("type") == "chat.message":
            allowed = common_keys | {"broadcaster_user_id", "message_contains", "message_starts_with", "message_ends_with", "message_equals", "message_not_contains", "minimum_bits", "maximum_bits", "first_message", "required_roles", "excluded_roles", "minimum_length", "maximum_length", "minimum_words", "maximum_words", "user_id", "user_login", "user_name"}
        elif trigger.get("type") == "chat.command":
            allowed = common_keys | {
                "command", "commands", "case_sensitive", "required_roles", "excluded_roles",
                "arguments_contains", "arguments_equals", "arguments_starts_with", "arguments_ends_with",
                "minimum_arguments", "maximum_arguments", "argument_index", "argument_equals",
                "named_argument_equals", "named_argument_exists", "named_argument_defaults",
                "positional_argument_defaults", "broadcaster_user_id", "user_id", "user_login", "user_name",
            }
        elif trigger.get("type") == "custom.event":
            allowed = common_keys | {"event_name"}
        elif trigger.get("type") == "sub_counter.rollover":
            allowed = common_keys | {"minimum_crossings", "maximum_crossings", "minimum_rollover_count"}
        elif trigger.get("type") in {"global.variable.changed", "global.variable.created",
                                     "global.variable.updated", "global.variable.deleted",
                                     "user.global.variable.updated"}:
            allowed = {"name", "scope", "operation", "persisted", "user_platform", "user_id"}
        elif trigger.get("type") in {"twitch.automod.message.hold", "twitch.automod.message.update"}:
            allowed = common_keys | {"broadcaster_user_id", "broadcaster_user_login", "broadcaster_user_name", "user_id", "user_login", "user_name", "category", "level", "status", "message_contains", "message_equals", "message_starts_with", "message_ends_with", "message_not_contains"}
        elif trigger.get("type") == "channel.subscription.pay_it_forward":
            allowed = common_keys
        elif trigger.get("type") == "channel.subscription":
            allowed = common_keys | {
                "broadcaster_user_id", "broadcaster_user_login", "broadcaster_user_name",
                "tier", "is_gift", "event_types", "user_id", "user_login", "user_name",
                "recipient_user_id", "recipient_user_login", "recipient_user_name",
                "subscriber_user_id", "subscriber_user_login", "subscriber_user_name",
                "gifter_user_id", "gifter_user_login", "gifter_user_name",
                "minimum_gifts", "maximum_gifts", "minimum_cumulative_months", "maximum_cumulative_months", "minimum_duration_months", "minimum_streak_months",
            }
        elif trigger.get("type") == "channel.raid":
            allowed = common_keys | {"minimum_viewers", "maximum_viewers", "source_channel_id", "source_channel_login", "source_channel_name", "target_channel_id", "target_channel_login", "target_channel_name"}
        elif trigger.get("type") == "channel.chat.notification":
            allowed = common_keys | {
                "notice_type", "notice_types", "message_contains", "system_message_contains", "anonymous",
                "tier", "is_gift", "is_upgrade", "upgrade_type",
                "subscriber_user_id", "subscriber_user_login", "subscriber_user_name",
                "gifter_user_id", "gifter_user_login", "gifter_user_name",
            }
        elif trigger.get("type") == "channel.chat.message_moderation":
            allowed = common_keys | {"event_types", "status", "user_id", "user_login", "user_name", "message_contains", "message_not_contains", "message_equals", "message_starts_with", "message_ends_with"}
        elif trigger.get("type") == "channel.chat.message_delete":
            allowed = common_keys | {"target_user_id", "target_user_login", "target_user_name", "message_id"}
        elif trigger.get("type") == "channel.chat.clear":
            allowed = common_keys | {"event_types", "target_user_id", "target_user_login", "target_user_name"}
        elif trigger.get("type") == "channel.warning":
            allowed = common_keys | {"broadcaster_user_id", "broadcaster_user_login", "broadcaster_user_name", "user_id", "user_login", "user_name", "moderator_user_id", "moderator_user_login", "moderator_user_name", "event_types", "message_contains", "message_not_contains", "message_equals", "message_starts_with", "message_ends_with", "reason_contains", "reason_not_contains", "reason_equals", "reason_starts_with", "reason_ends_with"}
        elif trigger.get("type") == "channel.unban_request":
            allowed = common_keys | {"event_types", "status", "user_id", "user_login",
                "message_contains", "message_not_contains", "message_equals",
                "message_starts_with", "message_ends_with", "resolution_contains",
                "resolution_not_contains", "resolution_equals", "resolution_starts_with",
                "resolution_ends_with", "moderator_user_id", "moderator_user_login", "moderator_user_name"}
        elif trigger.get("type") == "channel.suspicious_user":
            allowed = common_keys | {"broadcaster_user_id", "broadcaster_user_login", "broadcaster_user_name",
                "event_types", "low_trust_status", "user_id", "user_login", "user_name",
                "message_contains", "message_not_contains", "message_equals",
                "message_starts_with", "message_ends_with", "classification",
                "classifications_any", "classifications_all", "classifications_none",
                "ban_evasion_evaluation"}
        elif trigger.get("type") == "channel.shield_mode":
            allowed = common_keys | {"event_types", "moderator_user_id", "moderator_user_login", "moderator_user_name"}
        elif trigger.get("type") in {"channel.moderator", "channel.vip"}:
            allowed = common_keys | {"event_types", "user_id", "user_login", "user_name"}
        elif trigger.get("type") == "channel.chat_settings":
            allowed = common_keys | {"emote_mode", "follower_mode", "follower_mode_duration_minutes",
                "slow_mode", "slow_mode_wait_time_seconds", "subscriber_mode", "unique_chat_mode",
                "non_moderator_chat_delay", "non_moderator_chat_delay_duration_seconds"}
        elif trigger.get("type") == "channel.guest_star":
            allowed = common_keys | {"event_types", "session_id", "guest_user_id", "guest_user_name", "state", "slot_id", "group_layout", "slot_count", "is_moderator_send_live_enabled", "is_browser_source_audio_enabled"}
        elif trigger.get("type") == "channel.shared_chat":
            allowed = common_keys | {"event_types", "host_broadcaster_user_id", "host_broadcaster_user_login", "host_broadcaster_user_name", "participant_user_id", "participant_user_login", "participant_user_name", "minimum_participants"}
        elif trigger.get("type") == "channel.shoutout":
            allowed = common_keys | {"event_types", "minimum_viewers", "maximum_viewers", "from_broadcaster_user_id", "from_broadcaster_user_login", "from_broadcaster_user_name", "to_broadcaster_user_id", "to_broadcaster_user_login", "to_broadcaster_user_name", "moderator_user_id", "moderator_user_login", "moderator_user_name"}
        elif trigger.get("type") == "channel.cheer":
            allowed = common_keys | {"broadcaster_user_id", "broadcaster_user_login", "broadcaster_user_name", "minimum_bits", "maximum_bits", "message_contains", "user_id", "user_login", "user_name"}
        elif trigger.get("type") == "channel.hype_train":
            allowed = common_keys | {"broadcaster_user_id", "broadcaster_user_login", "broadcaster_user_name", "event_types", "minimum_level", "maximum_level", "minimum_total", "maximum_total", "contribution_user_id", "contribution_user_name", "contribution_type", "minimum_contribution_total"}
        elif trigger.get("type") == "channel.poll":
            allowed = common_keys | {"broadcaster_user_id", "broadcaster_user_login", "broadcaster_user_name", "event_types", "minimum_votes", "maximum_votes", "status", "choice_id", "choice_title_contains", "minimum_choice_votes", "maximum_choice_votes"}
        elif trigger.get("type") == "channel.prediction":
            allowed = common_keys | {"broadcaster_user_id", "broadcaster_user_login", "broadcaster_user_name", "event_types", "minimum_points", "maximum_points", "minimum_users", "maximum_users", "winning_outcome_id", "outcome_id", "outcome_title_contains", "minimum_outcome_points", "maximum_outcome_points", "minimum_outcome_users", "maximum_outcome_users"}
        elif trigger.get("type") == "channel.goal":
            allowed = common_keys | {"broadcaster_user_id", "broadcaster_user_login", "broadcaster_user_name", "event_types", "goal_type", "minimum_amount", "maximum_amount", "minimum_progress_percent", "maximum_progress_percent"}
        elif trigger.get("type") == "channel.update":
            allowed = common_keys | {"broadcaster_user_id", "broadcaster_user_login", "broadcaster_user_name", "category_id", "category_name", "language", "title_contains", "title_equals", "title_starts_with", "title_ends_with", "content_label", "content_labels"}
        elif trigger.get("type") in {"stream.online", "stream.offline"}:
            allowed = common_keys | {"broadcaster_user_id", "broadcaster_user_login", "broadcaster_user_name", "stream_id", "stream_type"}
        elif trigger.get("type") == "channel.stream_marker":
            allowed = common_keys | {"description_contains", "minimum_position_seconds", "maximum_position_seconds", "broadcaster_user_id", "broadcaster_user_login", "broadcaster_user_name", "user_id", "user_login", "user_name"}
        elif trigger.get("type") == "channel.charity":
            allowed = common_keys | {"broadcaster_user_id", "broadcaster_user_login", "broadcaster_user_name", "event_types", "campaign_id", "currency", "minimum_amount", "maximum_amount", "user_id", "user_login", "user_name"}
        elif trigger.get("type") in {"quote.added", "quote.shown"}:
            allowed = common_keys | {"quote_id", "quote_contains"}
        elif trigger.get("type") == "custom.event":
            allowed = common_keys | {"event_name"}
        elif trigger.get("type") == "channel.follow":
            allowed = common_keys | {"broadcaster_user_id", "broadcaster_user_login", "broadcaster_user_name", "user_id", "user_login", "user_name"}
        elif trigger.get("type") in {"channel.ban", "channel.unban"}:
            allowed = common_keys | {"user_id", "user_login", "moderator_user_id",
                "moderator_user_login", "moderator_user_name", "reason_contains", "reason_not_contains",
                "reason_equals", "reason_starts_with", "reason_ends_with", "is_permanent"}
        elif trigger.get("type") == "channel.ad_break.begin":
            allowed = common_keys | {"minimum_duration_seconds", "maximum_duration_seconds", "is_automatic", "broadcaster_user_id", "broadcaster_user_login", "broadcaster_user_name", "requester_user_id", "requester_user_login", "requester_user_name"}
        elif trigger.get("type") == "channel.shared_chat":
            allowed = common_keys | {
                "event_types", "host_broadcaster_user_id", "host_broadcaster_user_login",
                "host_broadcaster_user_name", "participant_user_id", "participant_user_login",
                "participant_user_name", "minimum_participants",
            }
        elif trigger.get("type", "").startswith("obs."):
            allowed = {"connection_id"}
            if trigger.get("type") == "obs.scene.changed":
                allowed |= {"scene_name"}
            elif trigger.get("type") == "obs.event":
                allowed |= {"event_name", "event_property", "event_value"}
            elif trigger.get("type") == "obs.vendor_event":
                allowed |= {"vendor_name", "vendor_event_type"}
        elif trigger.get("type") in {"channel.reward_redemption", "channel.reward_redemption_update"}:
            reward_keys = {"reward_id", "redemption_id", "reward_title", "status", "minimum_cost",
                           "maximum_cost", "user_input_contains", "user_input_equals",
                           "user_input_starts_with", "user_input_ends_with", "user_id",
                           "user_login", "user_name"}
            allowed = common_keys | reward_keys
        else:
            allowed = common_keys
        if not isinstance(config, Mapping) or set(config) - allowed:
            return False
        if trigger.get("type") in {"chat.message", "chat.command"} and "broadcaster_user_id" in config:
            broadcaster_id = config["broadcaster_user_id"]
            if (event.provider != "twitch"
                    or not _is_twitch_user_id(broadcaster_id)
                    or event.data.get("broadcaster_user_id") != broadcaster_id
                    or event.channel_id != broadcaster_id
                    or event.account_id != broadcaster_id):
                return False
        # A present filter must be a meaningful value. Treating null/empty
        # values as an omitted filter can silently broaden a saved trigger.
        for key in ("platform", "channel_id", "account_id", "actor_id"):
            if key in config and (
                    not isinstance(config[key], str) or not config[key] or len(config[key]) > 256
                    or any(ord(char) < 32 or ord(char) == 127 for char in config[key])):
                return False
        # Common scope keys are real filters, not merely validated UI values.
        # In particular, account_id must compare against the event's explicit
        # account identity and must never fall back to channel_id.
        for key, actual in (
            ("platform", event.platform),
            ("channel_id", event.channel_id),
            ("account_id", event.account_id),
            ("actor_id", event.actor_id),
        ):
            if key in config and actual != config[key]:
                return False
        for key in ("message_contains", "message_starts_with", "message_ends_with", "message_equals", "message_not_contains"):
            if key in config and (
                    not isinstance(config[key], str) or not config[key] or len(config[key]) > 500):
                return False
        if trigger.get("type") in {"quote.added", "quote.shown"}:
            if "quote_id" in config and (type(config["quote_id"]) is not int or config["quote_id"] <= 0):
                return False
            if "quote_contains" in config and (
                    not isinstance(config["quote_contains"], str) or not config["quote_contains"]):
                return False
            quote = event.data.get("quote")
            if not isinstance(quote, Mapping):
                return False
            if "quote_id" in config and quote.get("id") != config["quote_id"]:
                return False
            if "quote_contains" in config:
                quote_text = quote.get("text")
                if (not isinstance(quote_text, str)
                        or config["quote_contains"].casefold() not in quote_text.casefold()):
                    return False
        if trigger.get("type") == "chat.command":
            if "user_id" in config and not _is_twitch_user_id(config["user_id"]):
                return False
            if "user_login" in config and (
                    not isinstance(config["user_login"], str)
                    or not re.fullmatch(r"[A-Za-z0-9_]{1,25}", config["user_login"], flags=re.ASCII)):
                return False
            if "user_name" in config and (
                    not isinstance(config["user_name"], str) or not config["user_name"].strip()
                    or len(config["user_name"]) > 25
                    or any(ord(char) < 32 or ord(char) == 127 for char in config["user_name"])):
                return False
            for key in ("arguments_contains", "arguments_equals",
                        "arguments_starts_with", "arguments_ends_with"):
                if key in config and (
                        not isinstance(config[key], str) or not config[key]
                        or len(config[key]) > 500):
                    return False
        if trigger.get("type") == "chat.command":
            for key in ("minimum_arguments", "maximum_arguments", "argument_index"):
                value = config.get(key)
                limit = 99 if key == "argument_index" else 100
                if key in config and (
                        isinstance(value, bool) or not isinstance(value, int)
                        or value < 0 or value > limit):
                    return False
            if ("minimum_arguments" in config and "maximum_arguments" in config
                    and config["minimum_arguments"] > config["maximum_arguments"]):
                return False
            if ("argument_index" in config) != ("argument_equals" in config):
                return False
            if "argument_equals" in config and (
                    not isinstance(config["argument_equals"], str)
                    or not config["argument_equals"] or len(config["argument_equals"]) > 256):
                return False
            if "command" in config and "commands" in config:
                return False
            if "commands" in config:
                aliases = config["commands"]
                if (not isinstance(aliases, list) or not aliases or len(aliases) > 25
                        or any(not isinstance(item, str)
                               or not re.fullmatch(r"[^A-Za-z0-9_\s]{1,8}[A-Za-z0-9_-]{1,120}", item, flags=re.ASCII)
                               for item in aliases)
                        or len({item.casefold() for item in aliases}) != len(aliases)):
                    return False
        if trigger.get("type") == "chat.command":
            if "named_argument_equals" in config:
                named_equals = config["named_argument_equals"]
                if (not isinstance(named_equals, Mapping) or len(named_equals) > 25
                        or any(not isinstance(key, str)
                               or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_-]{0,63}", key, flags=re.ASCII)
                               or not isinstance(value, str) or len(value) > 256
                               for key, value in named_equals.items())
                        or len({key.casefold() for key in named_equals}) != len(named_equals)):
                    return False
            if "named_argument_exists" in config:
                named_exists = config["named_argument_exists"]
                if (not isinstance(named_exists, list) or not named_exists
                        or len(named_exists) > 25
                        or any(not isinstance(key, str)
                               or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_-]{0,63}", key, flags=re.ASCII)
                               for key in named_exists)
                        or len({key.casefold() for key in named_exists}) != len(named_exists)):
                    return False
        if trigger.get("type") == "custom.event":
            configured_name = config.get("event_name")
            delivered_name = event.data.get("event_name")
            if (
                    not isinstance(configured_name, str)
                    or not configured_name.strip()
                    or len(configured_name) > 128
                    or any(ord(char) < 32 or ord(char) == 127 for char in configured_name)
                    or not isinstance(delivered_name, str)
                    or not delivered_name.strip()
                    or len(delivered_name) > 128
                    or any(ord(char) < 32 or ord(char) == 127 for char in delivered_name)):
                return False
        if trigger.get("type", "").startswith("obs."):
            for key in ("connection_id", "scene_name", "event_name", "vendor_name", "vendor_event_type"):
                if key in config and not _valid_obs_identifier(config[key]):
                    return False
        if trigger.get("type") == "channel.ad_break.begin":
            if event.provider != "twitch":
                return False
            for key in ("minimum_duration_seconds", "maximum_duration_seconds"):
                value = config.get(key)
                if key in config and (
                        isinstance(value, bool) or not isinstance(value, int)
                        or not 0 <= value <= 86400):
                    return False
            if ("minimum_duration_seconds" in config and "maximum_duration_seconds" in config
                    and config["minimum_duration_seconds"] > config["maximum_duration_seconds"]):
                return False
            if "is_automatic" in config and type(config["is_automatic"]) is not bool:
                return False
            duration = event.data.get("duration_seconds")
            if (isinstance(duration, bool) or not isinstance(duration, int)
                    or not 0 <= duration <= 86400):
                return False
            broadcaster_id = event.data.get("broadcaster_user_id")
            if (not _is_twitch_user_id(broadcaster_id)
                    or not isinstance(event.channel_id, str)
                    or event.channel_id != broadcaster_id
                    or not isinstance(event.account_id, str)
                    or event.account_id != broadcaster_id):
                return False
            if not _matches_twitch_identity_filter(
                    config, event, "broadcaster_user_id", "broadcaster_user_login",
                    "broadcaster_user_name"):
                return False
            if not _matches_twitch_identity_filter(
                    config, event, "requester_user_id", "requester_user_login",
                    "requester_user_name"):
                return False
            if "is_automatic" in event.data and type(event.data["is_automatic"]) is not bool:
                return False
            requester_id = event.data.get("requester_user_id")
            if requester_id is not None:
                if not _is_twitch_user_id(requester_id) or event.actor_id != requester_id:
                    return False
            elif event.actor_id is not None:
                # The EventSub normalizer has no actor when Twitch omits the
                # optional requester; don't allow an unrelated actor to be
                # smuggled into the normalized envelope.
                return False
            for key in ("broadcaster_user_login", "requester_user_login"):
                if key in event.data and event.data[key] is not None and (
                        not isinstance(event.data[key], str)
                        or not re.fullmatch(r"[A-Za-z0-9_]{1,25}", event.data[key], flags=re.ASCII)):
                    return False
            for key in ("broadcaster_user_name", "requester_user_name"):
                if key in event.data and event.data[key] is not None:
                    name = event.data[key]
                    if (not isinstance(name, str) or not name.strip() or len(name) > 100
                            or any(ord(char) < 32 or ord(char) == 127 for char in name)):
                        return False
            started_at = event.data.get("started_at")
            if not _is_rfc3339_timestamp(started_at):
                return False
            try:
                started_at_dt = datetime.fromisoformat(
                    started_at[:-1] + "+00:00" if started_at[-1:] in {"Z", "z"} else started_at)
            except ValueError:
                return False
            for key in ("cooldown_ends_at", "target_cooldown_ends_at"):
                if key in event.data:
                    cooldown = event.data[key]
                    if cooldown is not None:
                        if not _is_rfc3339_timestamp(cooldown):
                            return False
                        try:
                            cooldown_dt = datetime.fromisoformat(
                                cooldown[:-1] + "+00:00" if cooldown[-1:] in {"Z", "z"} else cooldown)
                        except ValueError:
                            return False
                        if cooldown_dt < started_at_dt:
                            return False
            if ("minimum_duration_seconds" in config or "maximum_duration_seconds" in config):
                if isinstance(duration, bool) or not isinstance(duration, int) or not 0 <= duration <= 86400:
                    return False
                if ("minimum_duration_seconds" in config
                        and duration < config["minimum_duration_seconds"]):
                    return False
                if ("maximum_duration_seconds" in config
                        and duration > config["maximum_duration_seconds"]):
                    return False
            if "is_automatic" in event.data and type(event.data["is_automatic"]) is not bool:
                return False
            if ("is_automatic" in config
                    and event.data.get("is_automatic") is not config["is_automatic"]):
                return False
        if trigger.get("type") == "channel.shoutout":
            # EventSub shoutout create/receive envelopes have different identity
            # directions. Validate the complete provider contract before filters
            # so malformed timestamps or mixed-direction payloads cannot fire.
            if event.provider != "twitch" or event.event_type not in {
                    "channel.shoutout.create", "channel.shoutout.receive"}:
                return False
            broadcaster_id = event.data.get("broadcaster_user_id")
            if (not _is_twitch_user_id(broadcaster_id)
                    or event.channel_id != broadcaster_id
                    or event.account_id != broadcaster_id):
                return False
            for key in ("broadcaster_user_login",):
                if (not isinstance(event.data.get(key), str)
                        or not re.fullmatch(r"[A-Za-z0-9_]{1,25}", event.data[key], flags=re.ASCII)):
                    return False
            for key in ("broadcaster_user_name",):
                value = event.data.get(key)
                if (not isinstance(value, str) or not value.strip() or len(value) > 100
                        or any(ord(char) < 32 or ord(char) == 127 for char in value)):
                    return False
            viewers = event.data.get("viewer_count")
            if isinstance(viewers, bool) or not isinstance(viewers, int) or not 0 <= viewers <= 2_147_483_647:
                return False
            started_at = event.data.get("started_at")
            if not _is_rfc3339_timestamp(started_at):
                return False
            started_at_dt = _parse_rfc3339_timestamp(started_at)
            for key in ("cooldown_ends_at", "target_cooldown_ends_at"):
                if key in event.data and event.data[key] is not None:
                    cooldown = event.data[key]
                    if not _is_rfc3339_timestamp(cooldown):
                        return False
                    if _parse_rfc3339_timestamp(cooldown) < started_at_dt:
                        return False
            if event.event_type == "channel.shoutout.create":
                if any(key in event.data for key in (
                        "from_broadcaster_user_id", "from_broadcaster_user_login",
                        "from_broadcaster_user_name")):
                    return False
                moderator_id = event.data.get("moderator_user_id")
                if (not _is_twitch_user_id(moderator_id)
                        or event.actor_id != moderator_id):
                    return False
                for key in ("moderator_user_login", "to_broadcaster_user_login"):
                    value = event.data.get(key)
                    if (not isinstance(value, str)
                            or not re.fullmatch(r"[A-Za-z0-9_]{1,25}", value, flags=re.ASCII)):
                        return False
                for key in ("moderator_user_name", "to_broadcaster_user_name"):
                    value = event.data.get(key)
                    if (not isinstance(value, str) or not value.strip() or len(value) > 100
                            or any(ord(char) < 32 or ord(char) == 127 for char in value)):
                        return False
                if not _is_twitch_user_id(event.data.get("to_broadcaster_user_id")):
                    return False
            else:
                if any(key in event.data for key in (
                        "moderator_user_id", "moderator_user_login", "moderator_user_name",
                        "to_broadcaster_user_id", "to_broadcaster_user_login",
                        "to_broadcaster_user_name")):
                    return False
                source_id = event.data.get("from_broadcaster_user_id")
                # For a received shoutout the source broadcaster is the actor.
                # The EventSub normalizer deliberately carries that identity in
                # actor_id; rejecting every non-null actor would drop all real
                # channel.shoutout.receive notifications.
                if not _is_twitch_user_id(source_id) or event.actor_id != source_id:
                    return False
                for key in ("from_broadcaster_user_login",):
                    value = event.data.get(key)
                    if (not isinstance(value, str)
                            or not re.fullmatch(r"[A-Za-z0-9_]{1,25}", value, flags=re.ASCII)):
                        return False
                value = event.data.get("from_broadcaster_user_name")
                if (not isinstance(value, str) or not value.strip() or len(value) > 100
                        or any(ord(char) < 32 or ord(char) == 127 for char in value)):
                    return False
            if not _matches_twitch_identity_filter(
                    config, event, "broadcaster_user_id", "broadcaster_user_login",
                    "broadcaster_user_name"):
                return False
            all_directional_identity_filters = (
                ("to_broadcaster_user_id", "to_broadcaster_user_login", "to_broadcaster_user_name"),
                ("from_broadcaster_user_id", "from_broadcaster_user_login", "from_broadcaster_user_name"),
                ("moderator_user_id", "moderator_user_login", "moderator_user_name"),
            )
            active_directional_filters = (
                {
                    ("to_broadcaster_user_id", "to_broadcaster_user_login", "to_broadcaster_user_name"),
                    ("moderator_user_id", "moderator_user_login", "moderator_user_name"),
                }
                if event.event_type == "channel.shoutout.create"
                else {
                    ("from_broadcaster_user_id", "from_broadcaster_user_login", "from_broadcaster_user_name"),
                }
            )
            for id_key, login_key, name_key in all_directional_identity_filters:
                if not _is_valid_twitch_identity_filter_config(
                        config, id_key, login_key, name_key):
                    return False
                if ((id_key, login_key, name_key) in active_directional_filters
                        and not _matches_twitch_identity_filter(
                            config, event, id_key, login_key, name_key)):
                    return False
            for key in ("minimum_viewers", "maximum_viewers"):
                value = config.get(key)
                if key in config and (isinstance(value, bool) or not isinstance(value, int)
                        or not 0 <= value <= 2_147_483_647):
                    return False
            if ("minimum_viewers" in config and "maximum_viewers" in config
                    and config["minimum_viewers"] > config["maximum_viewers"]):
                return False
            if ("minimum_viewers" in config and viewers < config["minimum_viewers"]
                    or "maximum_viewers" in config and viewers > config["maximum_viewers"]):
                return False
        if trigger.get("type") == "channel.cheer":
            if event.provider != "twitch" or event.event_type != "channel.cheer":
                return False
            for key in ("minimum_bits", "maximum_bits"):
                value = config.get(key)
                if key in config and (isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= 10000000):
                    return False
            if "minimum_bits" in config and "maximum_bits" in config and config["minimum_bits"] > config["maximum_bits"]:
                return False
            if "message_contains" in config and (not isinstance(config["message_contains"], str) or not config["message_contains"] or len(config["message_contains"]) > 500):
                return False
            bits, message = event.data.get("bits"), event.data.get("message")
            if (isinstance(bits, bool) or not isinstance(bits, int) or not 1 <= bits <= 10_000_000
                    or not isinstance(message, str) or len(message) > 5000
                    or any(ord(char) == 0 for char in message)
                    or ("minimum_bits" in config and bits < config["minimum_bits"])
                    or ("maximum_bits" in config and bits > config["maximum_bits"])
                    or ("message_contains" in config and config["message_contains"].casefold() not in message.casefold())):
                return False
            broadcaster_id = event.data.get("broadcaster_user_id")
            if (not _is_twitch_user_id(broadcaster_id)
                    or not isinstance(event.channel_id, str)
                    or event.channel_id != broadcaster_id
                    or not isinstance(event.account_id, str)
                    or event.account_id != broadcaster_id):
                return False
            if "user_id" in event.data and event.data["user_id"] is not None and not _is_twitch_user_id(event.data["user_id"]):
                return False
            anonymous = event.data.get("is_anonymous")
            if type(anonymous) is not bool:
                return False
            identity_keys = ("user_id", "user_login", "user_name")
            if anonymous:
                if event.actor_id is not None or any(event.data.get(key) is not None for key in identity_keys):
                    return False
            elif (not _is_twitch_user_id(event.data.get("user_id"))
                    or event.actor_id != event.data.get("user_id")
                    or not isinstance(event.data.get("user_login"), str)
                    or not re.fullmatch(r"[A-Za-z0-9_]{1,25}", event.data["user_login"], flags=re.ASCII)
                    or not isinstance(event.data.get("user_name"), str)
                    or not event.data["user_name"].strip() or len(event.data["user_name"]) > 100
                    or any(ord(char) < 32 or 0xD800 <= ord(char) <= 0xDFFF for char in event.data["user_name"])):
                return False
            for login_key in ("broadcaster_user_login", "user_login"):
                if login_key in event.data and event.data[login_key] is not None and (
                        not isinstance(event.data[login_key], str)
                        or not re.fullmatch(r"[A-Za-z0-9_]{1,25}",
                                            event.data[login_key], flags=re.ASCII)):
                    return False
            for name_key in ("broadcaster_user_name", "user_name"):
                if name_key in event.data and event.data[name_key] is not None:
                    display_name = event.data[name_key]
                    if (not isinstance(display_name, str) or not display_name.strip()
                            or len(display_name) > 100
                            or any(ord(char) < 32 or ord(char) == 127 for char in display_name)):
                        return False
            if not _matches_twitch_identity_filter(
                    config, event, "broadcaster_user_id", "broadcaster_user_login",
                    "broadcaster_user_name"):
                return False
            if not _matches_twitch_identity_filter(config, event, "user_id", "user_login", "user_name"):
                return False
            if any(key in config for key in (
                    "recipient_user_id", "recipient_user_login", "recipient_user_name")):
                notice_data = event.data.get("notice_data")
                recipient_data = (
                    notice_data.get("recipient") if isinstance(notice_data, Mapping) else None
                )
                if not isinstance(recipient_data, Mapping):
                    recipient_data = {
                        "userId": notice_data.get("recipient_user_id"),
                        "userLogin": notice_data.get("recipient_user_login"),
                        "userName": notice_data.get("recipient_user_name"),
                    } if isinstance(notice_data, Mapping) else {}
                recipient_id = recipient_data.get("userId")
                recipient_login = recipient_data.get("userLogin")
                recipient_name = recipient_data.get("userName")
                if "recipient_user_id" in config and (
                        not _is_twitch_user_id(config["recipient_user_id"])
                        or not _is_twitch_user_id(recipient_id)
                        or recipient_id != config["recipient_user_id"]):
                    return False
                if "recipient_user_login" in config and (
                        not isinstance(config["recipient_user_login"], str)
                        or not re.fullmatch(r"[A-Za-z0-9_]{1,25}", config["recipient_user_login"], flags=re.ASCII)
                        or not isinstance(recipient_login, str)
                        or recipient_login.casefold() != config["recipient_user_login"].casefold()):
                    return False
                if "recipient_user_name" in config and (
                        not isinstance(config["recipient_user_name"], str)
                        or not config["recipient_user_name"].strip()
                        or len(config["recipient_user_name"]) > 100
                        or any(ord(char) < 32 or ord(char) == 127 for char in config["recipient_user_name"])
                        or not isinstance(recipient_name, str)
                        or recipient_name.casefold() != config["recipient_user_name"].casefold()):
                    return False
            if "user_name" in config:
                expected_name = config["user_name"]
                actual_name = event.data.get("user_name")
                if (not isinstance(expected_name, str) or not expected_name.strip()
                        or len(expected_name) > 100
                        or any(ord(char) < 32 or ord(char) == 127 for char in expected_name)
                        or not isinstance(actual_name, str) or not actual_name.strip()
                        or len(actual_name) > 100
                        or any(ord(char) < 32 or ord(char) == 127 for char in actual_name)
                        or expected_name.casefold() != actual_name.casefold()):
                    return False
        if trigger.get("type") == "channel.follow":
            if event.provider != "twitch":
                return False
            broadcaster_id = event.data.get("broadcaster_user_id")
            user_id = event.data.get("user_id")
            if (not _is_twitch_user_id(broadcaster_id)
                    or not _is_twitch_user_id(user_id)
                    or not isinstance(event.channel_id, str)
                    or event.channel_id != broadcaster_id):
                return False
            for key in ("broadcaster_user_login", "user_login"):
                value = event.data.get(key)
                if (not isinstance(value, str)
                        or not re.fullmatch(r"[A-Za-z0-9_]{1,25}", value, flags=re.ASCII)):
                    return False
            for key in ("broadcaster_user_name", "user_name"):
                value = event.data.get(key)
                if (not isinstance(value, str) or not value.strip()
                        or len(value) > 100 or any(ord(char) < 32 or ord(char) == 127 for char in value)):
                    return False
            if not _is_rfc3339_timestamp(event.data.get("followed_at")):
                return False
            if not _matches_twitch_identity_filter(
                    config, event, "broadcaster_user_id", "broadcaster_user_login",
                    "broadcaster_user_name"):
                return False
            if not _matches_twitch_identity_filter(config, event, "user_id", "user_login"):
                return False
            if "user_name" in config:
                expected_name = config["user_name"]
                actual_name = event.data.get("user_name")
                if (not isinstance(expected_name, str) or not expected_name.strip()
                        or len(expected_name) > 100
                        or any(ord(char) < 32 or ord(char) == 127 for char in expected_name)
                        or not isinstance(actual_name, str) or not actual_name.strip()
                        or len(actual_name) > 100
                        or any(ord(char) < 32 or ord(char) == 127 for char in actual_name)
                        or expected_name.casefold() != actual_name.casefold()):
                    return False
        if trigger.get("type") == "channel.subscription":
            if event.provider != "twitch" or event.event_type not in {
                "channel.subscription",  # validated legacy normalized envelope
                "channel.subscribe", "channel.subscription.gift",
                "channel.subscription.message", "channel.subscription.end",
                "channel.subscription.community_gift",
                "channel.subscription.gift_upgrade",
                "channel.subscription.prime_upgrade",
            }:
                return False
            broadcaster_id = event.data.get("broadcaster_user_id")
            if (not _is_twitch_user_id(broadcaster_id)
                    or not isinstance(event.channel_id, str)
                    or event.channel_id != broadcaster_id):
                return False
            for key in ("broadcaster_user_login",):
                value = event.data.get(key)
                if value is not None and (
                        not isinstance(value, str)
                        or not re.fullmatch(r"[A-Za-z0-9_]{1,25}", value, flags=re.ASCII)):
                    return False
            broadcaster_name = event.data.get("broadcaster_user_name")
            if broadcaster_name is not None and (
                    not isinstance(broadcaster_name, str) or not broadcaster_name.strip()
                    or len(broadcaster_name) > 100
                    or any(ord(char) < 32 or ord(char) == 127 for char in broadcaster_name)):
                return False
            if not _matches_twitch_identity_filter(
                    config, event, "broadcaster_user_id", "broadcaster_user_login",
                    "broadcaster_user_name"):
                return False

            # Gift batches identify the gifter using Twitch's dedicated
            # gifter_* fields. Other subscription lifecycle events identify
            # the subscriber in user_* fields. Never infer identity from the
            # actor envelope when the payload omits it.
            # Twitch uses user_* for the actor in channel.subscribe and
            # channel.subscription.gift (where that actor is the gifter).
            # gifter_* is a separate optional tenure identity on resub messages.
            identity_keys = ("user_id", "user_login", "user_name")
            identity_config = ("user_id", "user_login", "user_name")
            if any(key in config for key in identity_config):
                if not _matches_twitch_identity_filter(
                        config, event, *identity_keys):
                    return False
            identity_id = event.data.get("user_id")
            if identity_id is not None and (
                    not _is_twitch_user_id(identity_id)
                    or event.actor_id != identity_id):
                return False
            for key in identity_keys[1:]:
                value = event.data.get(key)
                if value is not None and key.endswith("_login") and (
                        not isinstance(value, str)
                        or not re.fullmatch(r"[A-Za-z0-9_]{1,25}", value, flags=re.ASCII)):
                    return False
                if value is not None and key.endswith("_name") and (
                        not isinstance(value, str) or not value.strip() or len(value) > 100
                        or any(ord(char) < 32 or ord(char) == 127 for char in value)):
                    return False
            if any(key in config for key in (
                    "gifter_user_id", "gifter_user_login", "gifter_user_name")):
                gift_batch = event.event_type in {
                    "channel.subscription.gift",
                    "channel.subscription.community_gift",
                }
                explicit_gifter_identity = any(
                    key in event.data for key in (
                        "gifter_user_id", "gifter_user_login", "gifter_user_name",
                    )
                )
                if gift_batch and not explicit_gifter_identity:
                    # Twitch's native gift-batch EventSub schema names the
                    # gifter with user_id/user_login/user_name. These are not
                    # recipient identities; map the gifter filter to them.
                    gifter_filter = {
                        actual: config[logical]
                        for logical, actual in (
                            ("gifter_user_id", "user_id"),
                            ("gifter_user_login", "user_login"),
                            ("gifter_user_name", "user_name"),
                        )
                        if logical in config
                    }
                    if not _matches_twitch_identity_filter(
                            gifter_filter, event, "user_id", "user_login", "user_name"):
                        return False
                elif not _matches_twitch_identity_filter(
                        config, event, "gifter_user_id", "gifter_user_login",
                        "gifter_user_name"):
                    return False

        if trigger.get("type") == "channel.subscription.pay_it_forward":
            notice_type = event.data.get("notice_type")
            if (event.provider != "twitch" or event.event_type != "channel.chat.notification"
                    or not isinstance(notice_type, str)
                    or notice_type not in {"pay_it_forward", "community_pay_it_forward", "shared_chat_pay_it_forward"}):
                return False
        if trigger.get("type") == "channel.subscription" and "tier" in config and (
                not isinstance(config["tier"], str) or config["tier"] not in {"1000", "2000", "3000"}):
            return False
        if trigger.get("type") == "channel.subscription" and "is_gift" in config and (
                not isinstance(config["is_gift"], bool)):
            return False
        if (trigger.get("type") == "channel.subscription"
                and event.event_type == "channel.subscription"
                and event.data.get("event_type") is None
                and config.get("is_gift") is not event.data.get("is_gift")):
            return False
        if trigger.get("type") == "channel.subscription":
            for key in ("minimum_gifts", "maximum_gifts"):
                value = config.get(key)
                if key in config and (isinstance(value, bool) or not isinstance(value, int)
                                      or not 1 <= value <= 10_000_000):
                    return False
            if ("minimum_gifts" in config and "maximum_gifts" in config
                    and config["minimum_gifts"] > config["maximum_gifts"]):
                return False
            if "minimum_gifts" in config or "maximum_gifts" in config:
                if event.event_type != "channel.subscription.gift":
                    return False
                gift_total = event.data.get("total")
                if (isinstance(gift_total, bool) or not isinstance(gift_total, int)
                        or not 1 <= gift_total <= 10_000_000
                        or "minimum_gifts" in config and gift_total < config["minimum_gifts"]
                        or "maximum_gifts" in config and gift_total > config["maximum_gifts"]):
                    return False
        if trigger.get("type") == "channel.subscription":
            month_filters = ("minimum_cumulative_months", "maximum_cumulative_months",
                            "minimum_duration_months", "minimum_streak_months")
            for key in month_filters:
                value = config.get(key)
                if key in config and (isinstance(value, bool) or not isinstance(value, int)
                                      or not 1 <= value <= 10_000_000):
                    return False
            if ("minimum_cumulative_months" in config
                    and "maximum_cumulative_months" in config
                    and config["minimum_cumulative_months"] > config["maximum_cumulative_months"]):
                return False
            if any(key in config for key in month_filters):
                if event.event_type != "channel.subscription.message":
                    return False
                for key in month_filters:
                    if key in config:
                        field = key.removeprefix("minimum_").removeprefix("maximum_")
                        actual = event.data.get(field)
                        if (isinstance(actual, bool) or not isinstance(actual, int)
                                or actual < 1 or actual > 10_000_000):
                            return False
                        if key.startswith("minimum_") and actual < config[key]:
                            return False
                        if key.startswith("maximum_") and actual > config[key]:
                            return False
        if trigger.get("type") == "channel.subscription" and "event_types" in config:
            supported_event_types = {
                "channel.subscribe", "channel.subscription.gift",
                "channel.subscription.message", "channel.subscription.end",
                "channel.subscription.community_gift",
                "channel.subscription.gift_upgrade",
                "channel.subscription.prime_upgrade",
            }
            configured_event_types = config["event_types"]
            if (not isinstance(configured_event_types, list) or not configured_event_types
                    or len(configured_event_types) > len(supported_event_types)
                    or any(not isinstance(item, str) or item not in supported_event_types
                           for item in configured_event_types)
                    or len(set(configured_event_types)) != len(configured_event_types)
                    or event.event_type not in configured_event_types):
                return False
        if trigger.get("type") == "channel.chat.message_moderation":
            if event.provider != "twitch":
                return False
            broadcaster_id = event.data.get("broadcaster_user_id")
            moderated_user_id = event.data.get("user_id")
            if (not _is_twitch_user_id(broadcaster_id)
                    or not isinstance(event.channel_id, str)
                    or event.channel_id != broadcaster_id
                    or not isinstance(event.account_id, str)
                    or event.account_id != broadcaster_id
                    or not _is_twitch_user_id(moderated_user_id)
                    or event.actor_id != moderated_user_id):
                return False
            for key in ("broadcaster_user_login", "user_login"):
                value = event.data.get(key)
                if value is not None and (not isinstance(value, str)
                        or not re.fullmatch(r"[A-Za-z0-9_]{1,25}", value, flags=re.ASCII)):
                    return False
            for key in ("broadcaster_user_name", "user_name"):
                value = event.data.get(key)
                if value is not None and (not isinstance(value, str) or not value.strip()
                        or len(value) > 100 or any(ord(char) < 32 or ord(char) == 127 for char in value)):
                    return False
            message_id = event.data.get("message_id")
            message_payload = event.data.get("message")
            message_text = message_payload.get("text") if isinstance(message_payload, Mapping) else None
            if (not isinstance(message_id, str) or not message_id or len(message_id) > 128
                    or any(ord(char) < 33 or ord(char) == 127 for char in message_id)
                    or not isinstance(message_text, str) or len(message_text) > 5000
                    or "\\x00" in message_text):
                return False
            if "held_at" in event.data and not _is_rfc3339_timestamp(event.data["held_at"]):
                return False
            configured = config.get("event_types")
            event_type_aliases = {
                "channel.chat.user_message_hold": {"hold", "channel.chat.user_message_hold"},
                "channel.chat.user_message_update": {"update", "channel.chat.user_message_update"},
            }
            if "event_types" in config and (
                    not isinstance(configured, list) or not configured
                    or len(configured) > 2
                    or any(not isinstance(item, str) or item not in {"hold", "update",
                        "channel.chat.user_message_hold", "channel.chat.user_message_update"} for item in configured)
                    or len(set(configured)) != len(configured)):
                return False
            if "event_types" in config and not (
                    event_type_aliases.get(event.event_type, set()) & set(configured)):
                return False
            kind = "hold" if event.event_type == "channel.chat.user_message_hold" else "update"
            if "status" in config and (kind != "update" or not isinstance(config["status"], str)
                    or config["status"] not in {"approved", "denied", "invalid"}
                    or event.data.get("status") != config["status"]):
                return False
            if not _matches_twitch_identity_filter(
                    config, event, "user_id", "user_login", "user_name"):
                return False
            text_message = event.data.get("message")
            text = text_message.get("text") if isinstance(text_message, Mapping) else None
            message_filter_keys = (
                "message_contains", "message_not_contains", "message_equals",
                "message_starts_with", "message_ends_with")
            if any(key in config for key in message_filter_keys):
                if any(key in config and (
                        not isinstance(config[key], str) or not config[key]
                        or len(config[key]) > 500) for key in message_filter_keys):
                    return False
                if not isinstance(text, str):
                    return False
                folded_text = text.casefold()
                if "message_contains" in config and config["message_contains"].casefold() not in folded_text:
                    return False
                if "message_equals" in config and folded_text != config["message_equals"].casefold():
                    return False
                if ("message_starts_with" in config
                        and not folded_text.startswith(config["message_starts_with"].casefold())):
                    return False
                if ("message_ends_with" in config
                        and not folded_text.endswith(config["message_ends_with"].casefold())):
                    return False
                if ("message_not_contains" in config
                        and config["message_not_contains"].casefold() in folded_text):
                    return False
        if trigger.get("type") == "channel.chat.notification":
            if event.provider != "twitch":
                return False
            if "notice_type" in config and (
                    not isinstance(config["notice_type"], str) or not config["notice_type"]
                    or len(config["notice_type"]) > 64
                    or event.data.get("notice_type") != config["notice_type"]):
                return False
            if "notice_types" in config and (
                    not _valid_unique_string_options(config["notice_types"], {"sub", "resub", "sub_gift", "community_sub_gift", "gift_paid_upgrade", "prime_paid_upgrade", "pay_it_forward", "community_pay_it_forward", "unraid", "announcement", "bits_badge_tier", "charity_donation", "watch_streak", "modiversary", "gifted_drops_summary", "raid", "shared_chat_sub", "shared_chat_resub", "shared_chat_sub_gift", "shared_chat_community_sub_gift", "shared_chat_gift_paid_upgrade", "shared_chat_prime_paid_upgrade", "shared_chat_pay_it_forward", "shared_chat_announcement", "shared_chat_modiversary", "shared_chat_gifted_drops_summary"})
                    or event.data.get("notice_type") not in config["notice_types"]):
                return False
            if "anonymous" in config and not isinstance(config["anonymous"], bool):
                return False
            if "anonymous" in config and event.data.get("chatter_is_anonymous") is not config["anonymous"]:
                return False
            notice_data = event.data.get("notice_data")
            if not isinstance(notice_data, Mapping):
                notice_data = {}
            notice_payload = notice_data.get(event.data.get("notice_type"))
            if not isinstance(notice_payload, Mapping):
                notice_payload = notice_data
            subscription = notice_payload.get("subscription")
            if not isinstance(subscription, Mapping):
                subscription = notice_payload
            if "tier" in config:
                tier = subscription.get("sub_tier", notice_payload.get("sub_tier"))
                if (not isinstance(config["tier"], str)
                        or config["tier"] not in {"1000", "2000", "3000"}
                        or tier != config["tier"]):
                    return False
            for flag in ("is_gift", "is_upgrade"):
                if flag in config:
                    if not isinstance(config[flag], bool):
                        return False
                    actual_flag = subscription.get(flag, notice_payload.get(flag))
                    if not isinstance(actual_flag, bool) or actual_flag is not config[flag]:
                        return False
            if "upgrade_type" in config:
                upgrade_type = config["upgrade_type"]
                if (not isinstance(upgrade_type, str)
                        or upgrade_type not in {"paid", "prime"}
                        or subscription.get("upgrade_type") != upgrade_type):
                    return False
            for role in ("subscriber", "gifter"):
                for suffix, payload_key in (
                    ("user_id", "userId"), ("user_login", "userLogin"),
                    ("user_name", "userName"),
                ):
                    filter_key = f"{role}_{suffix}"
                    if filter_key not in config:
                        continue
                    participant = notice_data.get(role)
                    if role == "subscriber" and not isinstance(participant, Mapping):
                        participant = notice_payload.get("subscriber", notice_payload.get("recipient"))
                    if not isinstance(participant, Mapping):
                        prefix = "recipient" if role == "subscriber" else "gifter"
                        flat_value = notice_payload.get(f"{prefix}_{suffix}")
                        participant = {payload_key: flat_value} if flat_value is not None else {}
                    if not isinstance(participant, Mapping):
                        return False
                    actual = participant.get(payload_key)
                    expected = config[filter_key]
                    if suffix == "user_id":
                        if not _is_twitch_user_id(expected) or not _is_twitch_user_id(actual) or actual != expected:
                            return False
                    elif suffix == "user_login":
                        if (not isinstance(expected, str)
                                or not re.fullmatch(r"[A-Za-z0-9_]{1,25}", expected, flags=re.ASCII)
                                or not isinstance(actual, str)
                                or actual.casefold() != expected.casefold()):
                            return False
                    elif (not isinstance(expected, str) or not expected.strip()
                            or len(expected) > 100
                            or any(ord(char) < 32 or ord(char) == 127 for char in expected)
                            or not isinstance(actual, str) or actual.casefold() != expected.casefold()):
                        return False
            for key, field in (("message_contains", "message"), ("system_message_contains", "system_message")):
                if key in config:
                    needle, actual = config[key], event.data.get(field)
                    if field == "message" and isinstance(actual, Mapping):
                        actual = actual.get("text")
                    if (not isinstance(needle, str) or not needle or len(needle) > 500
                            or not isinstance(actual, str) or needle.casefold() not in actual.casefold()):
                        return False
        if trigger.get("type") in {"twitch.automod.message.hold", "twitch.automod.message.update"}:
            if event.provider != "twitch":
                return False
            # Recheck the broadcaster and affected viewer at the trigger boundary.
            # Provider adapters validate these too, but normalized events can also
            # be supplied by internal/test integrations and must remain channel-scoped.
            broadcaster_id = event.data.get("broadcaster_user_id")
            user_id = event.data.get("user_id")
            if (not _is_twitch_user_id(broadcaster_id)
                    or broadcaster_id != event.channel_id
                    or not _is_twitch_user_id(user_id)
                    or user_id != event.actor_id):
                return False
            if not _matches_twitch_identity_filter(
                    config, event, "broadcaster_user_id", "broadcaster_user_login",
                    "broadcaster_user_name"):
                return False
            if not _matches_twitch_identity_filter(
                    config, event, "user_id", "user_login", "user_name"):
                return False
            for key in ("category", "status"):
                if key in config and (not isinstance(config[key], str) or not config[key] or len(config[key]) > 128):
                    return False
            for key in ("message_contains", "message_equals", "message_starts_with", "message_ends_with", "message_not_contains"):
                if key in config and (
                        not isinstance(config[key], str) or not config[key] or len(config[key]) > 500):
                    return False
            if "level" in config and (type(config["level"]) is not int or not 0 <= config["level"] <= 100):
                return False
            if trigger.get("type") == "twitch.automod.message.update" and event.event_type != "automod.message.update":
                return False
            if trigger.get("type") == "twitch.automod.message.hold" and event.event_type != "automod.message.hold":
                return False
            common_fields = {
                "broadcaster_user_id", "broadcaster_user_login", "broadcaster_user_name",
                "moderator_user_id", "moderator_user_login", "moderator_user_name",
                "user_id", "user_login", "user_name", "message_id", "message",
            }
            if not common_fields.issubset(event.data):
                return False
            for key in ("broadcaster_user_id", "moderator_user_id", "user_id"):
                if not _is_twitch_user_id(event.data.get(key)):
                    return False
            for key in ("broadcaster_user_login", "moderator_user_login", "user_login"):
                if (not isinstance(event.data.get(key), str)
                        or not re.fullmatch(r"[A-Za-z0-9_]{1,25}", event.data[key], flags=re.ASCII)):
                    return False
            for key in ("broadcaster_user_name", "moderator_user_name", "user_name"):
                name = event.data.get(key)
                if (not isinstance(name, str) or not name.strip() or len(name) > 256
                        or any(ord(char) < 32 or 0xD800 <= ord(char) <= 0xDFFF for char in name)):
                    return False
            message_id = event.data.get("message_id")
            message = event.data.get("message")
            if (not isinstance(message_id, str) or not message_id.strip() or len(message_id) > 256
                    or any(ord(char) < 32 or 0xD800 <= ord(char) <= 0xDFFF for char in message_id)
                    or not isinstance(message, Mapping)
                    or not isinstance(message.get("text"), str)
                    or len(message["text"]) > 5000
                    or any((ord(char) < 32 and char not in "\\t\\n\\r")
                           or 0xD800 <= ord(char) <= 0xDFFF for char in message["text"])):
                return False
            if event.event_type == "automod.message.hold":
                level = event.data.get("level")
                category = event.data.get("category")
                if ("status" in event.data or type(level) is not int or not 0 <= level <= 100
                        or not isinstance(category, str) or not category or len(category) > 128
                        or any(ord(char) < 32 or 0xD800 <= ord(char) <= 0xDFFF for char in category)):
                    return False
            else:
                status = event.data.get("status")
                # Status is optional context, not a routing prerequisite. Keep the
                # moderation event routable when an upstream payload contains a
                # malformed optional value; context projection below omits it.
                if ("level" in event.data or "category" in event.data
                        or (isinstance(status, str) and status not in {"approved", "denied"})
                        or not _is_rfc3339_timestamp(event.data.get("held_at"))):
                    return False
            if "status" in config and event.data.get("status") != config["status"]:
                return False
            if "category" in config and event.data.get("category") != config["category"]:
                return False
            if "level" in config and event.data.get("level") != config["level"]:
                return False
            message_filters = ("message_contains", "message_equals", "message_starts_with",
                                "message_ends_with", "message_not_contains")
            if any(key in config for key in message_filters):
                message = event.data.get("message")
                text = message.get("text") if isinstance(message, Mapping) else None
                if not isinstance(text, str):
                    return False
                folded_text = text.casefold()
                if "message_contains" in config and config["message_contains"].casefold() not in folded_text:
                    return False
                if "message_equals" in config and folded_text != config["message_equals"].casefold():
                    return False
                if "message_starts_with" in config and not folded_text.startswith(config["message_starts_with"].casefold()):
                    return False
                if "message_ends_with" in config and not folded_text.endswith(config["message_ends_with"].casefold()):
                    return False
                if "message_not_contains" in config and config["message_not_contains"].casefold() in folded_text:
                    return False
        if trigger.get("type") in {"channel.ban", "channel.unban"}:
            if event.provider != "twitch" or event.event_type != trigger.get("type"):
                return False
            broadcaster_id = event.data.get("broadcaster_user_id")
            if (not _is_twitch_user_id(broadcaster_id)
                    or not isinstance(event.channel_id, str)
                    or event.channel_id != broadcaster_id):
                return False
            target_user_id = event.data.get("user_id")
            if not _is_twitch_user_id(target_user_id) or event.actor_id != target_user_id:
                return False
            for key in ("moderator_user_id",):
                if key in event.data and event.data[key] is not None and not _is_twitch_user_id(event.data[key]):
                    return False
            for key in ("broadcaster_user_login", "user_login", "moderator_user_login"):
                if key in event.data and event.data[key] is not None and (
                        not isinstance(event.data[key], str)
                        or not re.fullmatch(r"[A-Za-z0-9_]{1,25}", event.data[key], flags=re.ASCII)):
                    return False
            for key in ("broadcaster_user_name", "user_name", "moderator_user_name"):
                if key in event.data and event.data[key] is not None:
                    name = event.data[key]
                    if (not isinstance(name, str) or not name.strip() or len(name) > 100
                            or any(ord(char) < 32 or ord(char) == 127 for char in name)):
                        return False
            for timestamp_key in ("banned_at", "ends_at"):
                if timestamp_key in event.data and event.data[timestamp_key] is not None and not _is_rfc3339_timestamp(
                        event.data[timestamp_key]):
                    return False
            if "is_permanent" in event.data and type(event.data["is_permanent"]) is not bool:
                return False
            if not _matches_twitch_identity_filter(config, event, "user_id", "user_login"):
                return False
            if not _matches_twitch_identity_filter(
                    config, event, "moderator_user_id", "moderator_user_login", "moderator_user_name"):
                return False
            reason_filters = ("reason_contains", "reason_not_contains", "reason_equals",
                              "reason_starts_with", "reason_ends_with")
            for key in reason_filters:
                if key in config and (
                        not isinstance(config[key], str) or not config[key] or len(config[key]) > 500):
                    return False
            if any(key in config for key in reason_filters):
                reason = event.data.get("reason")
                if not isinstance(reason, str) or len(reason) > 500:
                    return False
                normalized_reason = reason.casefold()
                for key in reason_filters:
                    if key not in config:
                        continue
                    needle = config[key].casefold()
                    if key == "reason_contains" and needle not in normalized_reason:
                        return False
                    if key == "reason_not_contains" and needle in normalized_reason:
                        return False
                    if key == "reason_equals" and normalized_reason != needle:
                        return False
                    if key == "reason_starts_with" and not normalized_reason.startswith(needle):
                        return False
                    if key == "reason_ends_with" and not normalized_reason.endswith(needle):
                        return False
            if "is_permanent" in config:
                permanent = event.data.get("is_permanent")
                if type(permanent) is not bool or config["is_permanent"] is not permanent:
                    return False
        if trigger.get("type") == "channel.chat.message_delete":
            if event.provider != "twitch":
                return False
            broadcaster_id = event.data.get("broadcaster_user_id")
            if (not _is_twitch_user_id(broadcaster_id)
                    or not isinstance(event.channel_id, str)
                    or event.channel_id != broadcaster_id):
                return False
            if not _is_twitch_user_id(event.data.get("target_user_id")):
                return False
            for key in ("broadcaster_user_login", "target_user_login"):
                if key in event.data and (
                        not isinstance(event.data[key], str)
                        or not re.fullmatch(r"[A-Za-z0-9_]{1,25}", event.data[key], flags=re.ASCII)):
                    return False
            target_name = event.data.get("target_user_name")
            if target_name is not None and (
                    not isinstance(target_name, str) or not target_name.strip()
                    or len(target_name) > 100
                    or any(ord(char) < 32 or ord(char) == 127 for char in target_name)):
                return False
            message_id_value = event.data.get("message_id")
            if (not isinstance(message_id_value, str) or not message_id_value
                    or len(message_id_value) > 128
                    or any(ord(char) < 33 or ord(char) == 127 for char in message_id_value)):
                return False
            if not _matches_twitch_identity_filter(
                    config, event, "target_user_id", "target_user_login",
                    "target_user_name"):
                return False
            if "message_id" in config:
                message_id = config["message_id"]
                if (not isinstance(message_id, str) or not message_id
                        or len(message_id) > 128
                        or event.data.get("message_id") != message_id):
                    return False
        if trigger.get("type") == "channel.chat.clear":
            if event.provider != "twitch":
                return False
            broadcaster_id = event.data.get("broadcaster_user_id")
            if (not _is_twitch_user_id(broadcaster_id)
                    or not isinstance(event.channel_id, str)
                    or event.channel_id != broadcaster_id):
                return False
            if event.event_type in {"channel.chat.clear_user_messages", "clear_user_messages"}:
                if not _is_twitch_user_id(event.data.get("target_user_id")):
                    return False
            elif event.event_type not in {"channel.chat.clear", "clear"}:
                return False
            for key in ("broadcaster_user_login", "target_user_login"):
                if key in event.data and event.data[key] is not None and (
                        not isinstance(event.data[key], str)
                        or not re.fullmatch(r"[A-Za-z0-9_]{1,25}", event.data[key], flags=re.ASCII)):
                    return False
            target_name = event.data.get("target_user_name")
            if target_name is not None and (
                    not isinstance(target_name, str) or not target_name.strip()
                    or len(target_name) > 100
                    or any(ord(char) < 32 or ord(char) == 127 for char in target_name)):
                return False
            event_types = config.get("event_types")
            supported_clear_types = {"clear", "clear_user_messages",
                "channel.chat.clear", "channel.chat.clear_user_messages"}
            if "event_types" in config and (
                    not _valid_unique_string_options(event_types, supported_clear_types)
                    or not ({event.event_type, event.event_type.rsplit(".", 1)[-1]} & set(event_types))):
                return False
            if not _matches_twitch_identity_filter(
                    config, event, "target_user_id", "target_user_login",
                    "target_user_name"):
                return False
        if trigger.get("type") == "channel.warning":
            for key in ("reason_contains", "reason_not_contains", "reason_equals",
                        "reason_starts_with", "reason_ends_with"):
                if key in config and (
                        not isinstance(config[key], str) or not config[key] or len(config[key]) > 500):
                    return False
            if event.provider != "twitch":
                return False
            broadcaster_id = event.data.get("broadcaster_user_id")
            target_user_id = event.data.get("user_id")
            if (not _is_twitch_user_id(broadcaster_id)
                    or not isinstance(event.channel_id, str)
                    or event.channel_id != broadcaster_id
                    or not isinstance(event.account_id, str)
                    or event.account_id != broadcaster_id
                    or not _is_twitch_user_id(target_user_id)
                    or event.actor_id != target_user_id):
                return False
            for key in ("moderator_user_id",):
                if key in event.data and event.data[key] is not None and not _is_twitch_user_id(event.data[key]):
                    return False
            for key in ("broadcaster_user_login", "user_login", "moderator_user_login"):
                if key in event.data and event.data[key] is not None and (
                        not isinstance(event.data[key], str)
                        or not re.fullmatch(r"[A-Za-z0-9_]{1,25}", event.data[key], flags=re.ASCII)):
                    return False
            for key in ("broadcaster_user_name", "user_name", "moderator_user_name"):
                if key in event.data and event.data[key] is not None:
                    name = event.data[key]
                    if (not isinstance(name, str) or not name.strip() or len(name) > 100
                            or any(ord(char) < 32 or ord(char) == 127 for char in name)):
                        return False
            message_value = event.data.get("message")
            if isinstance(message_value, Mapping):
                if set(message_value) - {"text"}:
                    return False
                message_value = message_value.get("text")
            for value in (message_value, event.data.get("message_text"), event.data.get("reason")):
                if value is not None and (
                        not isinstance(value, str) or len(value) > 5000
                        or any(ord(char) == 0 for char in value)):
                    return False
            for key in ("sent_at", "acknowledged_at"):
                value = event.data.get(key)
                if value is not None and (
                        not isinstance(value, str) or len(value) > 64
                        or not _is_rfc3339_timestamp(value)):
                    return False
            configured = config.get("event_types")
            supported_warning_types = {"send", "acknowledge",
                "channel.warning.send", "channel.warning.acknowledge"}
            if "event_types" in config and not _valid_unique_string_options(
                    configured, supported_warning_types):
                return False
            kind = "send" if event.event_type == "channel.warning.send" else "acknowledge"
            if "event_types" in config and not ({kind, event.event_type} & set(configured)):
                return False
            if not _matches_twitch_identity_filter(
                    config, event, "broadcaster_user_id", "broadcaster_user_login",
                    "broadcaster_user_name"):
                return False
            if not _matches_twitch_identity_filter(
                    config, event, "user_id", "user_login", "user_name"):
                return False
            if any(key in config for key in (
                    "moderator_user_id", "moderator_user_login", "moderator_user_name")):
                if event.event_type != "channel.warning.acknowledge" or not _matches_twitch_identity_filter(
                        config, event, "moderator_user_id", "moderator_user_login",
                        "moderator_user_name"):
                    return False
            message_filter_keys = ("message_contains", "message_not_contains",
                                   "message_equals", "message_starts_with", "message_ends_with")
            if any(key in config for key in message_filter_keys):
                message = event.data.get("message")
                if isinstance(message, Mapping):
                    message = message.get("text")
                if message is None:
                    message = event.data.get("message_text", event.data.get("text"))
                if not isinstance(message, str):
                    return False
                folded_message = message.casefold()
                if ("message_contains" in config
                        and config["message_contains"].casefold() not in folded_message):
                    return False
                if ("message_not_contains" in config
                        and config["message_not_contains"].casefold() in folded_message):
                    return False
                if ("message_equals" in config
                        and folded_message != config["message_equals"].casefold()):
                    return False
                if ("message_starts_with" in config
                        and not folded_message.startswith(config["message_starts_with"].casefold())):
                    return False
                if ("message_ends_with" in config
                        and not folded_message.endswith(config["message_ends_with"].casefold())):
                    return False
            reason_filter_keys = ("reason_contains", "reason_not_contains",
                                  "reason_equals", "reason_starts_with", "reason_ends_with")
            if any(key in config for key in reason_filter_keys):
                reason = event.data.get("reason")
                if not isinstance(reason, str):
                    return False
                folded_reason = reason.casefold()
                if ("reason_contains" in config
                        and config["reason_contains"].casefold() not in folded_reason):
                    return False
                if ("reason_not_contains" in config
                        and config["reason_not_contains"].casefold() in folded_reason):
                    return False
                if ("reason_equals" in config
                        and folded_reason != config["reason_equals"].casefold()):
                    return False
                if ("reason_starts_with" in config
                        and not folded_reason.startswith(config["reason_starts_with"].casefold())):
                    return False
                if ("reason_ends_with" in config
                        and not folded_reason.endswith(config["reason_ends_with"].casefold())):
                    return False
        checks = {
            "platform": event.platform,
            "channel_id": event.channel_id,
            # Twitch channel_id is the broadcaster/account scope when older
            # normalized envelopes omit the newer explicit account_id field.
            "account_id": (
                event.account_id
                if event.account_id is not None
                else (event.channel_id if event.provider == "twitch" else None)
            ),
            "actor_id": event.actor_id,
        }
        for key, actual in checks.items():
            expected = config.get(key)
            if expected is not None and expected != actual:
                return False
        if trigger.get("type") in {"global.variable.changed", "global.variable.created",
                                   "global.variable.updated", "global.variable.deleted",
                                   "user.global.variable.updated"}:
            expected_scope = ("user" if trigger.get("type") == "user.global.variable.updated" else
                              ("global" if trigger.get("type") in {"global.variable.created", "global.variable.updated", "global.variable.deleted"} else None))
            expected_operation = {
                "global.variable.created": "created",
                "global.variable.updated": "updated",
                "global.variable.deleted": "deleted",
                "user.global.variable.updated": "updated",
            }.get(trigger.get("type"))
            variable_name = event.data.get("name")
            variable_scope = event.data.get("scope")
            variable_operation = event.data.get("operation")
            variable_persisted = event.data.get("persisted")
            if (
                    not isinstance(variable_name, str)
                    or not variable_name.strip()
                    or len(variable_name) > 256
                    or any(ord(char) < 32 or ord(char) == 127 for char in variable_name)
                    or not isinstance(variable_scope, str)
                    or variable_scope not in {"global", "user"}
                    or not isinstance(variable_operation, str)
                    or variable_operation not in {"created", "updated", "deleted"}
                    or not isinstance(variable_persisted, bool)):
                return False
            if expected_scope is not None and variable_scope != expected_scope:
                return False
            if expected_operation is not None and variable_operation != expected_operation:
                return False
            if "persisted" in config and not isinstance(config["persisted"], bool):
                return False
            if "name" in config and config["name"] != event.data.get("name"):
                return False
            if "scope" in config and config["scope"] != event.data.get("scope"):
                return False
            if "operation" in config and config["operation"] != event.data.get("operation"):
                return False
            if "persisted" in config and config["persisted"] is not event.data.get("persisted"):
                return False
            identity = event.data.get("user_identity")
            if trigger.get("type") == "user.global.variable.updated":
                if (
                        not isinstance(identity, Mapping)
                        or not _valid_obs_identifier(identity.get("platform"), maximum=64)
                        or not _valid_obs_identifier(identity.get("actor_id"), maximum=256)
                ):
                    return False
                if "user_platform" in config and config["user_platform"] != identity.get("platform"):
                    return False
                if "user_id" in config and config["user_id"] != identity.get("actor_id"):
                    return False
            elif "user_platform" in config or "user_id" in config:
                return False
        if trigger.get("type") == "sub_counter.rollover":
            crossings = event.data.get("crossings")
            rollover_count = event.data.get("rollover_count")
            if (event.provider != "local" or event.platform != "twitch"
                    or event.channel_id is None or event.data.get("channel_id") != event.channel_id
                    or isinstance(crossings, bool) or not isinstance(crossings, int) or crossings < 1
                    or isinstance(rollover_count, bool) or not isinstance(rollover_count, int) or rollover_count < 1):
                return False
            if "minimum_crossings" in config and crossings < config["minimum_crossings"]:
                return False
            if "maximum_crossings" in config and crossings > config["maximum_crossings"]:
                return False
            if "minimum_rollover_count" in config and rollover_count < config["minimum_rollover_count"]:
                return False
        if trigger.get("type") == "custom.event" and config.get("event_name") != event.data.get("event_name"):
            return False
        if trigger.get("type", "").startswith("obs."):
            if "connection_id" in config and config["connection_id"] != event.data.get("connection_id"):
                return False
            if trigger.get("type") == "obs.scene.changed":
                current_scene = event.data.get("scene_name")
                if not _valid_obs_identifier(current_scene):
                    return False
                previous_scene = event.data.get("previous_scene_name")
                if previous_scene is not None and not _valid_obs_identifier(previous_scene):
                    return False
                if "scene_name" in config and config["scene_name"] != current_scene:
                    return False
            if trigger.get("type") == "obs.event":
                event_name = config.get("event_name")
                if (
                    not isinstance(event_name, str) or not event_name or len(event_name) > 256
                    or any(ord(char) < 32 or ord(char) == 127
                           or 0xD800 <= ord(char) <= 0xDFFF for char in event_name)
                ):
                    return False
                actual_event_name = event.data.get("event_name")
                if actual_event_name is None:
                    actual_event_name = event.data.get("obs_event_name")
                if (not _valid_obs_identifier(actual_event_name)
                        or config["event_name"] != actual_event_name):
                    return False
                if ("event_property" in config) != ("event_value" in config):
                    return False
                if "event_property" in config and not _valid_obs_event_value(config.get("event_value")):
                    return False
                if "event_property" in config:
                    path = config["event_property"]
                    if ((
                            not isinstance(path, str) or not path or len(path) > 256
                            or any(
                                not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", part, flags=re.ASCII)
                                for part in path.split(".")
                            )
                    )):
                        return False
                    properties = event.data.get("obs_event")
                    if not isinstance(properties, Mapping) or path not in properties:
                        return False
                    actual_value = properties[path]
                    expected_value = config["event_value"]
                    # Python considers True == 1; event filters must preserve
                    # the JSON scalar type rather than conflating booleans/numbers.
                    if type(actual_value) is not type(expected_value) or actual_value != expected_value:
                        return False
            if trigger.get("type") == "obs.vendor_event":
                actual_vendor = event.data.get("vendor_name")
                actual_type = event.data.get("vendor_event_type")
                if (not _valid_obs_identifier(actual_vendor)
                        or not _valid_obs_identifier(actual_type)):
                    return False
                if "vendor_name" in config and config["vendor_name"] != actual_vendor:
                    return False
                if "vendor_event_type" in config and config["vendor_event_type"] != actual_type:
                    return False
        message_filters = ("message_contains", "message_starts_with", "message_ends_with", "message_equals", "message_not_contains")
        if any(key in config for key in message_filters) and trigger.get("type") != "channel.warning":
            if any(key in config and (
                    not isinstance(config[key], str) or not config[key]
                    or len(config[key]) > 500) for key in message_filters):
                return False
            text = event.data.get("message")
            if isinstance(text, Mapping):
                text = text.get("text")
            if text is None:
                text = event.data.get("message_text", event.data.get("text"))
            if not isinstance(text, str):
                return False
            folded_text = text.casefold()
            if "message_contains" in config and config["message_contains"].casefold() not in folded_text:
                return False
            if "message_starts_with" in config and not folded_text.startswith(config["message_starts_with"].casefold()):
                return False
            if "message_ends_with" in config and not folded_text.endswith(config["message_ends_with"].casefold()):
                return False
            if "message_equals" in config and folded_text != config["message_equals"].casefold():
                return False
            if "message_not_contains" in config and config["message_not_contains"].casefold() in folded_text:
                return False
        if trigger.get("type") in {"chat.message", "chat.command"}:
            if "required_roles" in config or "excluded_roles" in config:
                supported_roles = {
                    "broadcaster", "moderator", "vip", "subscriber", "founder", "viewer",
                }
                actual_roles = event.data.get("roles")
                if (not isinstance(actual_roles, list) or len(actual_roles) > 16
                        or any(not isinstance(role, str) or role not in supported_roles - {"viewer"}
                               for role in actual_roles)
                        or len(set(actual_roles)) != len(actual_roles)):
                    return False
                # Role badges are only authoritative when the event is
                # bound to the broadcaster/channel identity. Never let a
                # forged or cross-channel badge grant an action permission.
                actor_id = event.data.get("user_id")
                broadcaster_id = event.data.get("broadcaster_user_id")
                identity_valid = (
                    _is_twitch_user_id(actor_id)
                    and _is_twitch_user_id(broadcaster_id)
                    and _is_twitch_user_id(event.actor_id)
                    and event.actor_id == actor_id
                    and isinstance(event.channel_id, str)
                    and event.channel_id == broadcaster_id
                    and isinstance(event.account_id, str)
                    and event.account_id == broadcaster_id
                )
                if not identity_valid:
                    return False
                effective_roles = set(actual_roles)
                if "broadcaster" in effective_roles and actor_id != broadcaster_id:
                    effective_roles.discard("broadcaster")
                # Twitch Founder badges identify founding subscribers.
                if "founder" in effective_roles:
                    effective_roles.add("subscriber")
                if not effective_roles:
                    effective_roles.add("viewer")
                for key in ("required_roles", "excluded_roles"):
                    if key not in config:
                        continue
                    selected_roles = config[key]
                    if (not isinstance(selected_roles, list) or not selected_roles
                            or len(selected_roles) > len(supported_roles)
                            or any(not isinstance(role, str) or role not in supported_roles
                                   for role in selected_roles)
                            or len(set(selected_roles)) != len(selected_roles)):
                        return False
                    if key == "required_roles" and not set(selected_roles).issubset(effective_roles):
                        return False
                    if key == "excluded_roles" and set(selected_roles).intersection(effective_roles):
                        return False
        if trigger.get("type") == "chat.message":
            if event.provider == "twitch":
                # Bind every configured chatter identity filter directly to
                # the normalized EventSub actor. This guard belongs at the
                # chat trigger boundary as well as in the shared identity
                # helper so no future helper reuse can bypass actor matching.
                if any(key in config for key in ("user_id", "user_login", "user_name")):
                    payload_actor_id = event.data.get("user_id")
                    if (not _is_twitch_user_id(payload_actor_id)
                            or not _is_twitch_user_id(event.actor_id)
                            or event.actor_id != payload_actor_id):
                        return False
                if not _matches_twitch_identity_filter(config, event, "user_id", "user_login"):
                    return False
                if "user_name" in config and (
                        not isinstance(config["user_name"], str) or not config["user_name"]
                        or len(config["user_name"]) > 25
                        or any(ord(char) < 32 or ord(char) == 127 for char in config["user_name"])
                        or event.data.get("user_name") != config["user_name"]):
                    return False
            else:
                for key, limit in (("user_id", 32), ("user_login", 25), ("user_name", 25)):
                    if key in config and (
                            not isinstance(config[key], str) or not config[key]
                            or len(config[key]) > limit
                            or any(ord(char) < 32 or ord(char) == 127 for char in config[key])):
                        return False
                    if key in config and event.data.get(key) != config[key]:
                        return False
            for key, limit in (("minimum_length", 4096), ("maximum_length", 4096),
                               ("minimum_words", 2048), ("maximum_words", 2048)):
                value = config.get(key)
                if key in config and (
                        isinstance(value, bool) or not isinstance(value, int)
                        or value < 0 or value > limit):
                    return False
            if ("minimum_length" in config and "maximum_length" in config
                    and config["minimum_length"] > config["maximum_length"]):
                return False
            if ("minimum_words" in config and "maximum_words" in config
                    and config["minimum_words"] > config["maximum_words"]):
                return False
            if any(key in config for key in ("minimum_length", "maximum_length",
                                             "minimum_words", "maximum_words")):
                message = event.data.get("message")
                if message is None:
                    message = event.data.get("text")
                if not isinstance(message, str):
                    return False
                length = len(message)
                words = len(message.split())
                if "minimum_length" in config and length < config["minimum_length"]:
                    return False
                if "maximum_length" in config and length > config["maximum_length"]:
                    return False
                if "minimum_words" in config and words < config["minimum_words"]:
                    return False
                if "maximum_words" in config and words > config["maximum_words"]:
                    return False
            if "first_message" in config:
                expected_first_message = config["first_message"]
                actual_first_message = event.data.get("first_message")
                if actual_first_message is None:
                    actual_first_message = event.data.get("chatter_is_first_time")
                if (not isinstance(expected_first_message, bool)
                        or not isinstance(actual_first_message, bool)
                        or actual_first_message is not expected_first_message):
                    return False
            for key in ("minimum_bits", "maximum_bits"):
                value = config.get(key)
                if key in config and (
                        isinstance(value, bool) or not isinstance(value, int)
                        or value < 0 or value > 2_147_483_647):
                    return False
            if ("minimum_bits" in config and "maximum_bits" in config
                    and config["minimum_bits"] > config["maximum_bits"]):
                return False
            if "minimum_bits" in config or "maximum_bits" in config:
                bits = _twitch_chat_bits(event.data)
                if isinstance(bits, bool) or not isinstance(bits, int) or bits < 0:
                    return False
                if "minimum_bits" in config and bits < config["minimum_bits"]:
                    return False
                if "maximum_bits" in config and bits > config["maximum_bits"]:
                    return False
        if trigger.get("type") == "chat.command":
            if (any(key in config for key in ("user_id", "user_login", "user_name"))
                    and not _matches_twitch_identity_filter(
                        config, event, "user_id", "user_login", "user_name",
                    )):
                return False
            # Native Twitch EventSub stores the normalized chat body in message.
            # Keep text as a compatibility fallback for older provider fixtures.
            text = event.data.get("message")
            if text is None:
                text = event.data.get("text")
            command = config.get("command")
            aliases = config.get("commands")
            if ("case_sensitive" in config and not isinstance(config["case_sensitive"], bool)):
                return False
            if (("command" in config) == ("commands" in config)):
                return False
            configured_commands = [command] if "command" in config else aliases
            if (not isinstance(text, str) or not isinstance(configured_commands, list)
                    or not configured_commands
                    or any(not isinstance(item, str)
                           or not re.fullmatch(r"[^A-Za-z0-9_\s]{1,8}[A-Za-z0-9_-]{1,120}", item)
                           for item in configured_commands)
                    or len(configured_commands) > 25
                    or len({item.casefold() for item in configured_commands}) != len(configured_commands)):
                return False
            actual = text.strip().split(maxsplit=1)[0] if text.strip() else ""
            # Command triggers accept bounded punctuation prefixes, matching
            # the configurable prefix used by native Twitch command dispatch.
            if not re.fullmatch(r"[^A-Za-z0-9_\s]{1,8}[A-Za-z0-9_-]{1,120}", actual, flags=re.ASCII):
                return False
            if config.get("case_sensitive") is True:
                if actual not in configured_commands:
                    return False
            elif actual.casefold() not in {item.casefold() for item in configured_commands}:
                return False
            arguments = text.strip()[len(actual):].strip()
            folded_arguments = arguments.casefold()
            if "arguments_contains" in config and config["arguments_contains"].casefold() not in folded_arguments:
                return False
            if "arguments_equals" in config and folded_arguments != config["arguments_equals"].casefold():
                return False
            if "arguments_starts_with" in config and not folded_arguments.startswith(config["arguments_starts_with"].casefold()):
                return False
            if "arguments_ends_with" in config and not folded_arguments.endswith(config["arguments_ends_with"].casefold()):
                return False
            try:
                # Shell-style tokenization keeps quoted multi-word arguments
                # together and rejects incomplete quoting rather than silently
                # dispatching a different argument layout.
                argument_tokens = shlex.split(arguments, comments=False, posix=True)
            except ValueError:
                return False
            argument_count = len(argument_tokens)
            if "minimum_arguments" in config and argument_count < config["minimum_arguments"]:
                return False
            if "maximum_arguments" in config and argument_count > config["maximum_arguments"]:
                return False
            if "argument_index" in config:
                index = config["argument_index"]
                if index >= argument_count or argument_tokens[index].casefold() != config["argument_equals"].casefold():
                    return False
            named_arguments = {}
            for token in argument_tokens:
                key, separator, value = token.partition("=")
                if separator and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_-]{0,63}", key, flags=re.ASCII):
                    named_arguments[key.casefold()] = value
            for key, expected_value in config.get("named_argument_equals", {}).items():
                actual_value = named_arguments.get(key.casefold())
                if actual_value is None or actual_value.casefold() != expected_value.casefold():
                    return False
            required_named = {key.casefold() for key in config.get("named_argument_exists", [])}
            if not required_named.issubset(named_arguments):
                return False
        if trigger.get("type") == "channel.raid":
            if event.provider != "twitch" or event.event_type != "channel.raid":
                return False
            source_id = event.data.get("from_broadcaster_user_id", event.data.get("source_channel_id"))
            target_id = event.data.get("to_broadcaster_user_id", event.data.get("target_channel_id"))
            if (not _is_twitch_user_id(source_id) or not _is_twitch_user_id(target_id)
                    or source_id == target_id or event.channel_id != target_id
                    or event.account_id != target_id or event.actor_id != source_id):
                return False
            for native_key, legacy_key in (
                ("from_broadcaster_user_id", "source_channel_id"),
                ("to_broadcaster_user_id", "target_channel_id"),
                ("from_broadcaster_user_login", "source_channel_login"),
                ("to_broadcaster_user_login", "target_channel_login"),
                ("from_broadcaster_user_name", "source_channel_name"),
                ("to_broadcaster_user_name", "target_channel_name"),
            ):
                native_value, legacy_value = event.data.get(native_key), event.data.get(legacy_key)
                if native_value is not None and legacy_value is not None and native_value != legacy_value:
                    return False
            for role, native_prefix, legacy_prefix, expected_id in (
                ("source", "from_broadcaster", "source_channel", source_id),
                ("target", "to_broadcaster", "target_channel", target_id),
            ):
                login = event.data.get(f"{native_prefix}_user_login", event.data.get(f"{legacy_prefix}_login"))
                name = event.data.get(f"{native_prefix}_user_name", event.data.get(f"{legacy_prefix}_name"))
                for suffix, value in (("login", login), ("name", name)):
                    if value is not None and (
                            not isinstance(value, str) or not value.strip()
                            or len(value) > (25 if suffix == "login" else 100)
                            or any(ord(char) < 32 or ord(char) == 127 for char in value)
                            or suffix == "login" and not re.fullmatch(r"[A-Za-z0-9_]{1,25}", value, flags=re.ASCII)):
                        return False
                for key, actual in (
                    (f"{role}_channel_id", expected_id),
                    (f"{role}_channel_login", login),
                    (f"{role}_channel_name", name),
                ):
                    if key not in config:
                        continue
                    expected = config[key]
                    if key.endswith("_id"):
                        if not _is_twitch_user_id(expected) or expected != actual:
                            return False
                    elif key.endswith("_login"):
                        if (not isinstance(expected, str)
                                or not re.fullmatch(r"[A-Za-z0-9_]{1,25}", expected, flags=re.ASCII)
                                or not isinstance(actual, str) or expected.casefold() != actual.casefold()):
                            return False
                    elif (not isinstance(expected, str) or not expected.strip() or len(expected) > 100
                          or any(ord(char) < 32 or ord(char) == 127 for char in expected)
                          or not isinstance(actual, str) or expected.casefold() != actual.casefold()):
                        return False
            viewers = event.data.get("viewers")
            if (isinstance(viewers, bool) or not isinstance(viewers, int)
                    or not 0 <= viewers <= 10_000_000):
                return False
            for key in ("minimum_viewers", "maximum_viewers"):
                value = config.get(key)
                if key in config and (
                        isinstance(value, bool) or not isinstance(value, int)
                        or not 0 <= value <= 10_000_000):
                    return False
            if ("minimum_viewers" in config and "maximum_viewers" in config
                    and config["minimum_viewers"] > config["maximum_viewers"]):
                return False
            if "minimum_viewers" in config and viewers < config["minimum_viewers"]:
                return False
            if "maximum_viewers" in config and viewers > config["maximum_viewers"]:
                return False
        if trigger.get("type") == "channel.hype_train":
            if event.provider != "twitch" or event.event_type not in {
                    "channel.hype_train.begin", "channel.hype_train.progress",
                    "channel.hype_train.end"}:
                return False
            broadcaster_id = event.data.get("broadcaster_user_id")
            if (not _is_twitch_user_id(broadcaster_id)
                    or event.channel_id != broadcaster_id
                    or event.account_id != broadcaster_id
                    or event.actor_id is not None):
                return False
            if not _matches_twitch_identity_filter(
                    config, event, "broadcaster_user_id", "broadcaster_user_login",
                    "broadcaster_user_name"):
                return False
            for key in ("started_at", "expires_at", "cooldown_end_time"):
                value = event.data.get(key)
                if value is not None and (
                        not isinstance(value, str) or len(value) > 64
                        or not _is_rfc3339_timestamp(value)):
                    return False
            event_kind = event.event_type.rsplit(".", 1)[-1]
            event_types = config.get("event_types")
            if "event_types" in config and (
                    not _valid_unique_string_options(event_types, {"begin", "progress", "end"})
                    or event_kind not in event_types):
                return False
            for key in ("level", "total"):
                event_value = event.data.get(key)
                maximum_event_value = 10_000_000_000 if key == "total" else 10**15
                if key in event.data and (
                        isinstance(event_value, bool)
                        or not isinstance(event_value, int)
                        or not 0 <= event_value <= maximum_event_value):
                    return False
            for key in ("minimum_level", "maximum_level", "minimum_total", "maximum_total"):
                value = config.get(key)
                if key in config and (isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= 500_000_000):
                    return False
            for minimum_key, maximum_key in (("minimum_level", "maximum_level"),
                                             ("minimum_total", "maximum_total")):
                if (minimum_key in config and maximum_key in config
                        and config[minimum_key] > config[maximum_key]):
                    return False
            for field, minimum_key, maximum_key in (
                    ("level", "minimum_level", "maximum_level"),
                    ("total", "minimum_total", "maximum_total")):
                if minimum_key not in config and maximum_key not in config:
                    continue
                value = event.data.get(field)
                maximum_event_value = 10_000_000_000 if field == "total" else 10**15
                if (isinstance(value, bool) or not isinstance(value, int)
                        or not 0 <= value <= maximum_event_value
                        or minimum_key in config and value < config[minimum_key]
                        or maximum_key in config and value > config[maximum_key]):
                    return False
            contributions = event.data.get("top_contributions")
            if "top_contributions" in event.data:
                if (not isinstance(contributions, list) or len(contributions) > 1000
                        or any(not isinstance(item, Mapping)
                               or not isinstance(item.get("type"), str)
                               or item.get("type") not in {"bits", "subscription", "other"}
                               or isinstance(item.get("total"), bool)
                               or not isinstance(item.get("total"), int)
                               or not 0 <= item["total"] <= 10_000_000_000
                               or not _is_twitch_user_id(item.get("user_id"))
                               or not isinstance(item.get("user_login"), str)
                               or not re.fullmatch(r"[A-Za-z0-9_]{1,25}",
                                                   item["user_login"], flags=re.ASCII)
                               or not isinstance(item.get("user_name"), str)
                               or not item["user_name"].strip()
                               or len(item["user_name"]) > 100
                               or any(ord(char) < 32 or ord(char) == 127
                                      for char in item["user_name"])
                               for item in contributions)):
                    return False
            contribution_filters = {"contribution_user_id", "contribution_user_name",
                                    "contribution_type", "minimum_contribution_total"} & set(config)
            if contribution_filters:
                if not isinstance(contributions, list) or not contributions or len(contributions) > 1000:
                    return False
                user_id = config.get("contribution_user_id")
                contribution_name = config.get("contribution_user_name")
                contribution_type = config.get("contribution_type")
                minimum_contribution = config.get("minimum_contribution_total")
                if "contribution_user_name" in config and (
                        not isinstance(contribution_name, str) or not contribution_name.strip()
                        or len(contribution_name) > 100
                        or any(ord(char) < 32 or ord(char) == 127 for char in contribution_name)):
                    return False
                if "contribution_user_id" in config and not _is_twitch_user_id(user_id):
                    return False
                if "contribution_type" in config and (
                        not isinstance(contribution_type, str)
                        or contribution_type not in {"bits", "subscription", "other"}):
                    return False
                if "minimum_contribution_total" in config and (
                        isinstance(minimum_contribution, bool)
                        or not isinstance(minimum_contribution, int)
                        or not 0 <= minimum_contribution <= 10**15):
                    return False
                def contribution_matches(item):
                    if not isinstance(item, Mapping):
                        return False
                    total = item.get("total")
                    item_user_id = item.get("user_id")
                    item_type = item.get("type")
                    if (not _is_twitch_user_id(item_user_id)
                            or not isinstance(item_type, str)
                            or item_type not in {"bits", "subscription", "other"}
                            or isinstance(total, bool) or not isinstance(total, int)
                            or not 0 <= total <= 500_000_000):
                        return False
                    return (
                        ("contribution_user_id" not in config or item_user_id == user_id)
                        and ("contribution_user_name" not in config
                             or isinstance(item.get("user_name"), str)
                             and item["user_name"].casefold() == contribution_name.casefold())
                        and ("contribution_type" not in config or item_type == contribution_type)
                        and ("minimum_contribution_total" not in config
                             or total >= minimum_contribution)
                    )
                if not any(contribution_matches(item) for item in contributions):
                    return False
        if trigger.get("type") == "channel.unban_request":
            if event.provider != "twitch":
                return False
            broadcaster_id = event.data.get("broadcaster_user_id")
            request_user_id = event.data.get("user_id")
            if (not _is_twitch_user_id(broadcaster_id)
                    or not isinstance(event.channel_id, str)
                    or event.channel_id != broadcaster_id
                    or not isinstance(event.account_id, str)
                    or event.account_id != broadcaster_id
                    or not _is_twitch_user_id(request_user_id)):
                return False
            event_kind = event.event_type.rsplit(".", 1)[-1]
            expected_actor_id = (
                event.data.get("moderator_user_id") if event_kind == "resolve"
                else request_user_id
            )
            if not _is_twitch_user_id(expected_actor_id) or event.actor_id != expected_actor_id:
                return False
            for key in ("moderator_user_id",):
                value = event.data.get(key)
                if value is not None and not _is_twitch_user_id(value):
                    return False
            for key in ("broadcaster_user_login", "user_login", "moderator_user_login"):
                value = event.data.get(key)
                if value is not None and (not isinstance(value, str)
                        or not re.fullmatch(r"[A-Za-z0-9_]{1,25}", value, flags=re.ASCII)):
                    return False
            for key in ("broadcaster_user_name", "user_name", "moderator_user_name"):
                value = event.data.get(key)
                if value is not None and (not isinstance(value, str) or not value.strip()
                        or len(value) > 100 or any(ord(char) < 32 or ord(char) == 127 for char in value)):
                    return False
            for key in ("text", "resolution_text"):
                value = event.data.get(key)
                if value is not None and (not isinstance(value, str) or len(value) > 5000 or "\\x00" in value):
                    return False
            if "status" in event.data and (
                    not isinstance(event.data["status"], str)
                    or event.data["status"] not in {
                        "pending", "approved", "denied", "canceled"}):
                return False
            for key in ("created_at", "resolved_at"):
                value = event.data.get(key)
                if value is not None and not _is_rfc3339_timestamp(value):
                    return False
            kind = event.event_type.rsplit(".", 1)[-1]
            kinds = config.get("event_types")
            if "event_types" in config and (
                    not _valid_unique_string_options(kinds, {"create", "resolve"})
                    or kind not in kinds):
                return False
            status = event.data.get("status")
            if "status" in config and (
                    not isinstance(config["status"], str)
                    or config["status"] not in {"pending", "approved", "denied", "canceled"}
                    or status != config["status"]):
                return False
            if not _matches_twitch_identity_filter(config, event, "user_id", "user_login"):
                return False
            for prefix, field, expected_kind in (
                    ("message", "text", "create"),
                    ("resolution", "resolution_text", "resolve")):
                filter_keys = tuple(prefix + suffix for suffix in (
                    "_contains", "_not_contains", "_equals", "_starts_with", "_ends_with"))
                for key in filter_keys:
                    if key in config and (
                            not isinstance(config[key], str) or not config[key]
                            or len(config[key]) > 500):
                        return False
                if any(key in config for key in filter_keys):
                    value = event.data.get(field)
                    if (kind != expected_kind or not isinstance(value, str)
                            or len(value) > 5000):
                        return False
                    normalized_value = value.casefold()
                    for key in filter_keys:
                        if key not in config:
                            continue
                        needle = config[key].casefold()
                        if key.endswith("_contains") and not key.endswith("_not_contains") and needle not in normalized_value:
                            return False
                        if key.endswith("_not_contains") and needle in normalized_value:
                            return False
                        if key.endswith("_equals") and normalized_value != needle:
                            return False
                        if key.endswith("_starts_with") and not normalized_value.startswith(needle):
                            return False
                        if key.endswith("_ends_with") and not normalized_value.endswith(needle):
                            return False
            moderator_filter_keys = ("moderator_user_id", "moderator_user_login", "moderator_user_name")
            if any(key in config for key in moderator_filter_keys):
                if kind != "resolve" or not _matches_twitch_identity_filter(
                        config, event, "moderator_user_id", "moderator_user_login", "moderator_user_name"):
                    return False
        if trigger.get("type") == "channel.suspicious_user":
            if event.provider != "twitch":
                return False
            broadcaster_id = event.data.get("broadcaster_user_id")
            redemption_user_id = event.data.get("user_id")
            if (not _is_twitch_user_id(broadcaster_id)
                    or not isinstance(event.channel_id, str)
                    or event.channel_id != broadcaster_id
                    or not isinstance(event.account_id, str)
                    or event.account_id != broadcaster_id
                    or not _is_twitch_user_id(redemption_user_id)
                    or event.actor_id != redemption_user_id):
                return False
            for key in ("broadcaster_user_login", "user_login"):
                value = event.data.get(key)
                if value is not None and (not isinstance(value, str)
                        or not re.fullmatch(r"[A-Za-z0-9_]{1,25}", value, flags=re.ASCII)):
                    return False
            for key in ("broadcaster_user_name", "user_name"):
                value = event.data.get(key)
                if value is not None and (not isinstance(value, str) or not value.strip()
                        or len(value) > 100 or any(ord(char) < 32 or ord(char) == 127 for char in value)):
                    return False
            if "low_trust_status" in event.data and (
                    not isinstance(event.data["low_trust_status"], str)
                    or event.data["low_trust_status"] not in {
                        "active_monitoring", "restricted", "no_treatment"}
                    or (event.event_type.endswith(".message")
                        and event.data["low_trust_status"] == "no_treatment")):
                return False
            supported_types = {"manually_added", "ban_evader", "banned_in_shared_channel"}
            if "types" in event.data and (
                    not isinstance(event.data["types"], list)
                    or len(event.data["types"]) > len(supported_types)
                    or any(not isinstance(item, str) or item not in supported_types
                           for item in event.data["types"])):
                return False
            if "ban_evasion_evaluation" in event.data and (
                    not isinstance(event.data["ban_evasion_evaluation"], str)
                    or event.data["ban_evasion_evaluation"] not in {"possible", "likely", "unknown"}):
                return False
            if ("shared_ban_channel_ids" in event.data
                    and event.data["shared_ban_channel_ids"] is not None
                    and (not isinstance(event.data["shared_ban_channel_ids"], list)
                         or len(event.data["shared_ban_channel_ids"]) > 500
                         or any(not _is_twitch_user_id(item)
                                for item in event.data["shared_ban_channel_ids"]))):
                return False
            kind = event.event_type.rsplit(".", 1)[-1]
            kinds = config.get("event_types")
            if "event_types" in config and (
                    not _valid_unique_string_options(kinds, {"message", "update"})
                    or kind not in kinds):
                return False
            status = config.get("low_trust_status")
            if "low_trust_status" in config and (
                    not isinstance(status, str)
                    or status not in {"active_monitoring", "restricted", "no_treatment"}
                    or event.data.get("low_trust_status") != status):
                return False
            if not _matches_twitch_identity_filter(
                    config, event, "broadcaster_user_id", "broadcaster_user_login",
                    "broadcaster_user_name"):
                return False
            if not _matches_twitch_identity_filter(
                    config, event, "user_id", "user_login", "user_name"):
                return False
            message_filter_keys = (
                "message_contains", "message_not_contains", "message_equals",
                "message_starts_with", "message_ends_with",
            )
            if any(key in config for key in message_filter_keys):
                message = event.data.get("message")
                if isinstance(message, Mapping):
                    message = message.get("text")
                if message is None:
                    message = event.data.get("message_text", event.data.get("text"))
                if (not isinstance(message, str) or len(message) > 5000
                        or any(not isinstance(config[key], str) or not config[key]
                               or len(config[key]) > 500 for key in message_filter_keys
                               if key in config)):
                    return False
                folded_message = message.casefold()
                for key in message_filter_keys:
                    if key not in config:
                        continue
                    needle = config[key].casefold()
                    if key == "message_contains" and needle not in folded_message:
                        return False
                    if key == "message_not_contains" and needle in folded_message:
                        return False
                    if key == "message_equals" and folded_message != needle:
                        return False
                    if key == "message_starts_with" and not folded_message.startswith(needle):
                        return False
                    if key == "message_ends_with" and not folded_message.endswith(needle):
                        return False
            classifications = event.data.get("types")
            if "ban_evasion_evaluation" in config and (
                    not isinstance(config["ban_evasion_evaluation"], str)
                    or config["ban_evasion_evaluation"] not in {"possible", "likely", "unknown"}
                    or event.data.get("ban_evasion_evaluation") != config["ban_evasion_evaluation"]):
                return False
            if "classification" in config:
                classification = config["classification"]
                if (not isinstance(classification, str) or classification not in supported_types
                        or not isinstance(classifications, list)
                        or classification not in classifications):
                    return False
            for key in ("classifications_any", "classifications_all", "classifications_none"):
                if key not in config:
                    continue
                required = config[key]
                if (not isinstance(required, list) or not required or len(required) > len(supported_types)
                        or any(not isinstance(item, str) or item not in supported_types
                               for item in required)
                        or len(set(required)) != len(required)
                        or not isinstance(classifications, list)):
                    return False
                present = set(classifications)
                selected = set(required)
                if key == "classifications_any" and not (present & selected):
                    return False
                if key == "classifications_all" and not selected.issubset(present):
                    return False
                if key == "classifications_none" and (present & selected):
                    return False
        if trigger.get("type") in {"channel.moderator", "channel.vip", "channel.shield_mode"}:
            if event.provider != "twitch":
                return False
            is_shield = trigger.get("type") == "channel.shield_mode"
            expected_suffixes = {"begin", "end"} if is_shield else {"add", "remove"}
            suffix = event.event_type.rsplit(".", 1)[-1]
            if suffix not in expected_suffixes:
                return False
            broadcaster_id = event.data.get("broadcaster_user_id")
            if (not _is_twitch_user_id(broadcaster_id)
                    or not isinstance(event.channel_id, str)
                    or event.channel_id != broadcaster_id):
                return False
            identity_id_key = "moderator_user_id" if is_shield else "user_id"
            identity_id = event.data.get(identity_id_key)
            if not _is_twitch_user_id(identity_id):
                return False
            # Shield-mode events are moderator-initiated. Bind the normalized
            # actor identity to the EventSub moderator to prevent spoofed actors.
            if is_shield and event.actor_id != identity_id:
                return False
            identity_login_keys = (
                ("moderator_user_login",) if is_shield else ("user_login",)
            )
            identity_name_keys = (
                ("moderator_user_name",) if is_shield else ("user_name",)
            )
            for key in ("broadcaster_user_login",) + identity_login_keys:
                value = event.data.get(key)
                if value is not None and (not isinstance(value, str)
                        or not re.fullmatch(r"[A-Za-z0-9_]{1,25}", value, flags=re.ASCII)):
                    return False
            for key in ("broadcaster_user_name",) + identity_name_keys:
                value = event.data.get(key)
                if value is not None and (not isinstance(value, str) or not value.strip()
                        or len(value) > 100 or any(ord(char) < 32 or ord(char) == 127 for char in value)):
                    return False
            for key in (("started_at", "ended_at") if is_shield else ("created_at",)):
                value = event.data.get(key)
                if value is not None and not _is_rfc3339_timestamp(value):
                    return False
            event_types = config.get("event_types")
            allowed_event_types = (
                {"begin", "end"} if trigger.get("type") == "channel.shield_mode"
                else {"add", "remove"}
            )
            if "event_types" in config and not _valid_unique_string_options(
                    event_types, allowed_event_types):
                return False
            if "event_types" in config and event.event_type.rsplit(".", 1)[-1] not in event_types:
                return False
            id_key, login_key, name_key = (
                ("moderator_user_id", "moderator_user_login", "moderator_user_name")
                if trigger.get("type") == "channel.shield_mode"
                else ("user_id", "user_login", "user_name")
            )
            if not _matches_twitch_identity_filter(config, event, id_key, login_key, name_key):
                return False
        if trigger.get("type") == "channel.chat_settings":
            if event.provider != "twitch" or event.event_type != "channel.chat_settings.update":
                return False
            broadcaster_id = event.data.get("broadcaster_user_id")
            if (not _is_twitch_user_id(broadcaster_id)
                    or not isinstance(event.channel_id, str)
                    or event.channel_id != broadcaster_id):
                return False
            moderator_id = event.data.get("moderator_user_id")
            if moderator_id is not None and not _is_twitch_user_id(moderator_id):
                return False
            for key in ("broadcaster_user_login", "moderator_user_login"):
                value = event.data.get(key)
                if value is not None and (not isinstance(value, str)
                        or not re.fullmatch(r"[A-Za-z0-9_]{1,25}", value, flags=re.ASCII)):
                    return False
            for key in ("broadcaster_user_name", "moderator_user_name"):
                value = event.data.get(key)
                if value is not None and (not isinstance(value, str) or not value.strip()
                        or len(value) > 100 or any(ord(char) < 32 or ord(char) == 127 for char in value)):
                    return False
            for key in ("emote_mode", "follower_mode", "slow_mode", "subscriber_mode", "unique_chat_mode", "non_moderator_chat_delay"):
                if key in event.data and type(event.data[key]) is not bool:
                    return False
            duration_modes = {
                "follower_mode_duration_minutes": "follower_mode",
                "slow_mode_wait_time_seconds": "slow_mode",
                "non_moderator_chat_delay_duration_seconds": "non_moderator_chat_delay",
            }
            for key, mode_key in duration_modes.items():
                if key not in event.data:
                    continue
                duration = event.data[key]
                if duration is None:
                    # Twitch may return null for a disabled duration-based mode.
                    if event.data.get(mode_key) is not False:
                        return False
                elif type(duration) is not int or not 0 <= duration <= 86400:
                    return False
            for key in ("emote_mode", "follower_mode", "slow_mode", "subscriber_mode", "unique_chat_mode", "non_moderator_chat_delay"):
                if key in config and not isinstance(config[key], bool):
                    return False
                if key in config and event.data.get(key) is not config[key]:
                    return False
            for key in ("follower_mode_duration_minutes", "slow_mode_wait_time_seconds", "non_moderator_chat_delay_duration_seconds"):
                if key in config and (type(config[key]) is not int or not 0 <= config[key] <= 86400):
                    return False
                if key in config and event.data.get(key) != config[key]:
                    return False
        if trigger.get("type") == "channel.guest_star":
            if event.provider != "twitch" or event.event_type not in {
                    "channel.guest_star_session.begin",
                    "channel.guest_star_session.end", "channel.guest_star_guest.update",
                    "channel.guest_star_settings.update"}:
                return False
            broadcaster_id = event.data.get("broadcaster_user_id")
            session_id = event.data.get("session_id")
            settings_event = event.event_type == "channel.guest_star_settings.update"
            # The EventSub normalizer attributes guest-update events to
            # the guest subject and session-end events to the host subject;
            # moderator_user_id remains separate participant metadata.
            expected_actor_id = (
                event.data.get("guest_user_id")
                if event.event_type == "channel.guest_star_guest.update"
                else event.data.get("host_user_id")
                if event.event_type == "channel.guest_star_session.end"
                else None
            )
            if (not _is_twitch_user_id(broadcaster_id)
                    or event.channel_id != broadcaster_id
                    or event.account_id != broadcaster_id
                    or event.actor_id != expected_actor_id
                    or (not settings_event and (
                        not isinstance(session_id, str) or not session_id or len(session_id) > 256))):
                return False
            kind = event.event_type.removeprefix("channel.guest_star_")
            kind = kind.removeprefix("session.") if kind.startswith("session.") else kind
            configured = config.get("event_types")
            if "event_types" in config and (
                    not _valid_unique_string_options(
                        configured, {"begin", "end", "guest.update", "settings.update"})
                    or kind not in configured):
                return False
            if "session_id" in config and (
                    not isinstance(config["session_id"], str)
                    or config["session_id"] != session_id):
                return False
            if event.event_type == "channel.guest_star_settings.update":
                for key in ("is_moderator_send_live_enabled", "is_browser_source_audio_enabled"):
                    if type(event.data.get(key)) is not bool:
                        return False
                    if key in config and type(config[key]) is not bool:
                        return False
                    if key in config and event.data[key] is not config[key]:
                        return False
                slots = event.data.get("slot_count")
                if isinstance(slots, bool) or not isinstance(slots, int) or not 1 <= slots <= 6:
                    return False
                if "slot_count" in config and (
                        isinstance(config["slot_count"], bool)
                        or not isinstance(config["slot_count"], int)
                        or slots != config["slot_count"]):
                    return False
                layout = event.data.get("group_layout")
                if (not isinstance(layout, str)
                        or layout not in {"tiled", "screenshare", "horizontal_top",
                                          "horizontal_bottom", "vertical_left", "vertical_right"}):
                    return False
                if "group_layout" in config and (
                        not isinstance(config["group_layout"], str)
                        or config["group_layout"] not in {"tiled", "screenshare", "horizontal_top",
                            "horizontal_bottom", "vertical_left", "vertical_right"}
                        or layout != config["group_layout"]):
                    return False
            guest_id = event.data.get("guest_user_id")
            if guest_id is not None and not _is_twitch_user_id(guest_id):
                return False
            if "guest_user_id" in config and (
                    not _is_twitch_user_id(config["guest_user_id"])
                    or guest_id != config["guest_user_id"]):
                return False
            if "guest_user_name" in config:
                expected_name = config["guest_user_name"]
                actual_name = event.data.get("guest_user_name")
                if (not isinstance(expected_name, str) or not expected_name.strip()
                        or len(expected_name) > 100
                        or any(ord(char) < 32 or ord(char) == 127 for char in expected_name)
                        or not isinstance(actual_name, str) or not actual_name.strip()
                        or len(actual_name) > 100
                        or any(ord(char) < 32 or ord(char) == 127 for char in actual_name)
                        or actual_name.casefold() != expected_name.casefold()):
                    return False
            for key in ("state", "slot_id"):
                value = event.data.get(key)
                if value is not None and (
                        not isinstance(value, str) or not value or len(value) > 256
                        or any(ord(char) < 32 or ord(char) == 127 for char in value)):
                    return False
                if key in config and (
                        not isinstance(config[key], str) or not config[key]
                        or event.data.get(key) != config[key]):
                    return False
        if trigger.get("type") == "channel.shared_chat":
            if event.provider != "twitch":
                return False
            if event.event_type not in {
                    "channel.shared_chat.begin", "channel.shared_chat.update",
                    "channel.shared_chat.end"}:
                return False
            broadcaster_id = event.data.get("broadcaster_user_id")
            if (not _is_twitch_user_id(broadcaster_id)
                    or not isinstance(event.channel_id, str)
                    or event.channel_id != broadcaster_id):
                return False
            for key in ("broadcaster_user_login", "host_broadcaster_user_login"):
                value = event.data.get(key)
                if value is not None and (not isinstance(value, str)
                        or not re.fullmatch(r"[A-Za-z0-9_]{1,25}", value, flags=re.ASCII)):
                    return False
            for key in ("broadcaster_user_name", "host_broadcaster_user_name"):
                value = event.data.get(key)
                if value is not None and (not isinstance(value, str) or not value.strip()
                        or len(value) > 100 or any(ord(char) < 32 or ord(char) == 127 for char in value)):
                    return False
            if "host_broadcaster_user_id" in event.data and not _is_twitch_user_id(
                    event.data["host_broadcaster_user_id"]):
                return False
            if "started_at" in event.data and not _is_rfc3339_timestamp(event.data["started_at"]):
                return False
            kind = event.event_type.rsplit(".", 1)[-1]
            kinds = config.get("event_types")
            if "event_types" in config and (
                    not _valid_unique_string_options(kinds, {"begin", "update", "end"})
                    or kind not in kinds):
                return False
            if not _matches_twitch_identity_filter(
                    config, event, "host_broadcaster_user_id", "host_broadcaster_user_login", "host_broadcaster_user_name"):
                return False
            if "participant_user_id" in config:
                if not _is_twitch_user_id(config["participant_user_id"]):
                    return False
            if "participant_user_login" in config and (
                    not isinstance(config["participant_user_login"], str)
                    or not re.fullmatch(r"[A-Za-z0-9_]{1,25}", config["participant_user_login"], flags=re.ASCII)):
                return False
            if "participant_user_name" in config and (
                    not isinstance(config["participant_user_name"], str)
                    or not config["participant_user_name"].strip()
                    or len(config["participant_user_name"]) > 100
                    or any(ord(char) < 32 or ord(char) == 127 for char in config["participant_user_name"])):
                return False
            if "host_broadcaster_user_id" in event.data and not _is_twitch_user_id(
                    event.data["host_broadcaster_user_id"]):
                return False
            if "host_broadcaster_user_login" in event.data and (
                    not isinstance(event.data["host_broadcaster_user_login"], str)
                    or not re.fullmatch(r"[A-Za-z0-9_]{1,25}",
                                        event.data["host_broadcaster_user_login"], flags=re.ASCII)):
                return False
            if "participants" in event.data:
                participants_payload = event.data["participants"]
                if (not isinstance(participants_payload, list) or not participants_payload or len(participants_payload) > 100
                        or any(not isinstance(item, Mapping)
                               or ("broadcaster_user_id" in item
                                   and not _is_twitch_user_id(item["broadcaster_user_id"]))
                               or ("broadcaster_user_login" in item
                                   and (not isinstance(item["broadcaster_user_login"], str)
                                        or not re.fullmatch(r"[A-Za-z0-9_]{1,25}",
                                            item["broadcaster_user_login"], flags=re.ASCII)))
                               or ("broadcaster_user_name" in item
                                   and (not isinstance(item["broadcaster_user_name"], str)
                                        or not item["broadcaster_user_name"].strip()
                                        or len(item["broadcaster_user_name"]) > 100
                                        or any(ord(char) < 32 or ord(char) == 127
                                               for char in item["broadcaster_user_name"])))
                               for item in participants_payload)):
                    return False
            if ("participant_user_id" in config or "participant_user_login" in config
                    or "participant_user_name" in config):
                participants = event.data.get("participants")
                if not isinstance(participants, list):
                    return False
                def participant_matches(participant):
                    if not isinstance(participant, Mapping):
                        return False
                    if "participant_user_id" in config and (
                            participant.get("broadcaster_user_id") != config["participant_user_id"]):
                        return False
                    if "participant_user_login" in config and (
                            not isinstance(participant.get("broadcaster_user_login"), str)
                            or participant["broadcaster_user_login"].casefold()
                            != config["participant_user_login"].casefold()):
                        return False
                    if "participant_user_name" in config and (
                            not isinstance(participant.get("broadcaster_user_name"), str)
                            or participant["broadcaster_user_name"].casefold()
                            != config["participant_user_name"].casefold()):
                        return False
                    return True
                if not any(participant_matches(item) for item in participants):
                    return False
            if "minimum_participants" in config:
                minimum, participants = config["minimum_participants"], event.data.get("participants")
                if (isinstance(minimum, bool) or not isinstance(minimum, int)
                        or not 1 <= minimum <= 10_000_000
                        or not isinstance(participants, list)
                        or len(participants) > 10_000_000 or len(participants) < minimum):
                    return False
        if trigger.get("type") == "channel.shoutout":
            if event.provider != "twitch":
                return False
            if event.event_type not in {"channel.shoutout.create", "channel.shoutout.receive"}:
                return False
            kind = event.event_type.rsplit(".", 1)[-1]
            kinds = config.get("event_types")
            if "event_types" in config and (
                    not _valid_unique_string_options(kinds, {"create", "receive"})
                    or kind not in kinds):
                return False
            viewers = event.data.get("viewer_count")
            if (isinstance(viewers, bool) or not isinstance(viewers, int)
                    or not 0 <= viewers <= 10_000_000):
                return False
            broadcaster_id = event.data.get("broadcaster_user_id")
            if (not _is_twitch_user_id(broadcaster_id)
                    or not isinstance(event.channel_id, str)
                    or event.channel_id != broadcaster_id):
                return False
            directional_id = "to_broadcaster_user_id" if kind == "create" else "from_broadcaster_user_id"
            if not _is_twitch_user_id(event.data.get(directional_id)):
                return False
            if kind == "create":
                required_fields = {
                    "moderator_user_id", "moderator_user_login", "moderator_user_name",
                    "to_broadcaster_user_id", "to_broadcaster_user_login",
                    "to_broadcaster_user_name", "started_at",
                }
                forbidden_fields = {
                    "from_broadcaster_user_id", "from_broadcaster_user_login",
                    "from_broadcaster_user_name",
                }
            else:
                required_fields = {
                    "from_broadcaster_user_id", "from_broadcaster_user_login",
                    "from_broadcaster_user_name", "started_at",
                }
                forbidden_fields = {
                    "moderator_user_id", "moderator_user_login", "moderator_user_name",
                    "to_broadcaster_user_id", "to_broadcaster_user_login",
                    "to_broadcaster_user_name", "cooldown_ends_at",
                    "target_cooldown_ends_at",
                }
            if (not required_fields.issubset(event.data)
                    or any(key in event.data for key in forbidden_fields)):
                return False
            for id_key, login_key in (
                    ("broadcaster_user_id", "broadcaster_user_login"),
                    ("from_broadcaster_user_id", "from_broadcaster_user_login"),
                    ("to_broadcaster_user_id", "to_broadcaster_user_login"),
                    ("moderator_user_id", "moderator_user_login")):
                if id_key in event.data and not _is_twitch_user_id(event.data[id_key]):
                    return False
                if login_key in event.data and (
                        not isinstance(event.data[login_key], str)
                        or not re.fullmatch(r"[A-Za-z0-9_]{1,25}",
                                            event.data[login_key], flags=re.ASCII)):
                    return False
            for name_key in ("broadcaster_user_name", "from_broadcaster_user_name",
                             "to_broadcaster_user_name", "moderator_user_name"):
                if name_key in event.data:
                    display_name = event.data[name_key]
                    if (not isinstance(display_name, str) or not display_name.strip()
                            or len(display_name) > 100
                            or any(ord(char) < 32 or ord(char) == 127 for char in display_name)):
                        return False
            if not _is_rfc3339_timestamp(event.data.get("started_at")):
                return False
            if kind == "create":
                started_at = _parse_rfc3339_timestamp(event.data["started_at"])
                for cooldown_key in ("cooldown_ends_at", "target_cooldown_ends_at"):
                    if cooldown_key not in event.data or event.data[cooldown_key] is None:
                        continue
                    cooldown_value = event.data[cooldown_key]
                    if not _is_rfc3339_timestamp(cooldown_value):
                        return False
                    if _parse_rfc3339_timestamp(cooldown_value) < started_at:
                        return False
            for key in ("minimum_viewers", "maximum_viewers"):
                value = config.get(key)
                if key in config and (
                        isinstance(value, bool) or not isinstance(value, int)
                        or not 0 <= value <= 10_000_000):
                    return False
            if ("minimum_viewers" in config and "maximum_viewers" in config
                    and config["minimum_viewers"] > config["maximum_viewers"]):
                return False
            if ("minimum_viewers" in config and viewers < config["minimum_viewers"]
                    or "maximum_viewers" in config and viewers > config["maximum_viewers"]):
                return False
            # Source identity exists only on receive events; target and
            # moderator identities exist only on create events. Apply each
            # configured filter to its own event direction so one trigger can
            # safely subscribe to both variants without making either variant
            # impossible to match.
            directional_identities = (
                (("to_broadcaster_user_id", "to_broadcaster_user_login", "to_broadcaster_user_name"),
                 ("moderator_user_id", "moderator_user_login", "moderator_user_name"))
                if kind == "create" else
                (("from_broadcaster_user_id", "from_broadcaster_user_login", "from_broadcaster_user_name"),)
            )
            for id_key, login_key, name_key in directional_identities:
                if not _matches_twitch_identity_filter(config, event, id_key, login_key, name_key):
                    return False
        if trigger.get("type") == "channel.update":
            if event.provider != "twitch" or event.event_type != "channel.update":
                return False
            broadcaster_id = event.data.get("broadcaster_user_id")
            if (not _is_twitch_user_id(broadcaster_id)
                    or event.channel_id != broadcaster_id
                    or event.account_id != broadcaster_id
                    or event.actor_id is not None):
                return False
            if not _matches_twitch_identity_filter(
                    config, event, "broadcaster_user_id", "broadcaster_user_login",
                    "broadcaster_user_name"):
                return False
            for key in ("broadcaster_user_login",):
                value = event.data.get(key)
                if value is not None and (not isinstance(value, str)
                        or not re.fullmatch(r"[A-Za-z0-9_]{1,25}", value, flags=re.ASCII)):
                    return False
            for key in ("broadcaster_user_name",):
                value = event.data.get(key)
                if value is not None and (not isinstance(value, str) or not value.strip()
                        or len(value) > 100 or any(ord(char) < 32 or ord(char) == 127 for char in value)):
                    return False
            # Validate every supplied channel metadata field, even when no
            # optional title/category filters are configured.
            if "category_id" in event.data and (
                    not isinstance(event.data["category_id"], str)
                    or not re.fullmatch(r"[0-9]{1,32}", event.data["category_id"], flags=re.ASCII)):
                return False
            if "category_name" in event.data and (
                    not isinstance(event.data["category_name"], str)
                    or len(event.data["category_name"]) > 100
                    or any(ord(char) < 32 or ord(char) == 127 for char in event.data["category_name"])):
                return False
            if "language" in event.data and (
                    not isinstance(event.data["language"], str)
                    or not re.fullmatch(r"[A-Za-z0-9-]{2,25}", event.data["language"], flags=re.ASCII)):
                return False
            for key in ("category_id", "category_name", "language"):
                if key in config and (not isinstance(config[key], str) or event.data.get(key) != config[key]):
                    return False
            title = event.data.get("title")
            if "title" in event.data and (
                    not isinstance(title, str) or len(title) > 140
                    or any(ord(char) < 32 or ord(char) == 127 for char in title)):
                return False
            if "content_classification_labels" in event.data:
                labels_payload = event.data["content_classification_labels"]
                if (not isinstance(labels_payload, list) or len(labels_payload) > 10
                        or any(not isinstance(item, str) or not item or len(item) > 100
                               or any(ord(char) < 32 or ord(char) == 127 for char in item)
                               for item in labels_payload)
                        or len(set(labels_payload)) != len(labels_payload)):
                    return False
            for key in ("title_contains", "title_equals", "title_starts_with", "title_ends_with"):
                if key in config:
                    needle = config[key]
                    if (not isinstance(needle, str) or not needle or len(needle) > 500
                            or not isinstance(title, str)):
                        return False
                    actual, expected = title.casefold(), needle.casefold()
                    if (key == "title_contains" and expected not in actual
                            or key == "title_equals" and expected != actual
                            or key == "title_starts_with" and not actual.startswith(expected)
                            or key == "title_ends_with" and not actual.endswith(expected)):
                        return False
            if "content_label" in config:
                label = config["content_label"]
                labels = event.data.get("content_classification_labels")
                if (not isinstance(label, str) or not label or len(label) > 100
                        or not isinstance(labels, list)
                        or any(not isinstance(item, str) for item in labels)
                        or label not in labels):
                    return False
            if "content_labels" in config:
                required = config["content_labels"]
                labels = event.data.get("content_classification_labels")
                if (not isinstance(required, list) or not required or len(required) > 10
                        or any(not isinstance(item, str) or not item or len(item) > 100
                               for item in required)
                        or len(set(required)) != len(required)
                        or not isinstance(labels, list)
                        or any(not isinstance(item, str) for item in labels)
                        or not set(required).issubset(labels)):
                    return False
        if trigger.get("type") in {"stream.online", "stream.offline"}:
            if event.provider != "twitch" or event.event_type != trigger.get("type"):
                return False
            broadcaster_id = event.data.get("broadcaster_user_id")
            if (not _is_twitch_user_id(broadcaster_id)
                    or not isinstance(event.channel_id, str)
                    or event.channel_id != broadcaster_id
                    or event.account_id != broadcaster_id
                    or event.actor_id is not None):
                return False
            broadcaster_login = event.data.get("broadcaster_user_login")
            if broadcaster_login is not None and (
                    not isinstance(broadcaster_login, str)
                    or not re.fullmatch(r"[A-Za-z0-9_]{1,25}", broadcaster_login, flags=re.ASCII)):
                return False
            broadcaster_name = event.data.get("broadcaster_user_name")
            if broadcaster_name is not None and (
                    not isinstance(broadcaster_name, str) or not broadcaster_name.strip()
                    or len(broadcaster_name) > 100
                    or any(ord(char) < 32 or ord(char) == 127 for char in broadcaster_name)):
                return False
            if not _matches_twitch_identity_filter(
                    config, event, "broadcaster_user_id", "broadcaster_user_login",
                    "broadcaster_user_name"):
                return False
            stream_id = event.data.get("stream_id")
            if stream_id is not None and (
                    not isinstance(stream_id, str)
                    or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", stream_id, flags=re.ASCII)):
                return False
            if event.event_type == "stream.online":
                if not stream_id:
                    return False
                stream_type = event.data.get("stream_type")
                if (not isinstance(stream_type, str)
                        or stream_type not in {"live", "playlist", "watch_party", "premiere", "rerun"}):
                    return False
                started_at = event.data.get("started_at")
                if not _is_rfc3339_timestamp(started_at):
                    return False
            else:
                if "stream_type" in event.data or "started_at" in event.data:
                    return False
                if "ended_at" in event.data and not _is_rfc3339_timestamp(event.data["ended_at"]):
                    return False
            if "stream_id" in config and (
                    event.event_type != "stream.online"
                    or event.data.get("stream_id") != config["stream_id"]):
                return False
            if "stream_type" in config and (
                    event.event_type != "stream.online"
                    or event.data.get("stream_type") != config["stream_type"]):
                return False
        if trigger.get("type") == "channel.stream_marker":
            if event.provider != "twitch" or event.event_type not in {
                    "channel.stream_marker", "channel.stream.marker.create"}:
                return False
            broadcaster_id = event.data.get("broadcaster_user_id")
            if (not _is_twitch_user_id(broadcaster_id)
                    or not isinstance(event.channel_id, str)
                    or event.channel_id != broadcaster_id):
                return False
            if not _matches_twitch_identity_filter(
                    config, event, "broadcaster_user_id", "broadcaster_user_login",
                    "broadcaster_user_name"):
                return False
            if not _matches_twitch_identity_filter(
                    config, event, "user_id", "user_login", "user_name"):
                return False
            required_marker_fields = {"id", "description", "position_seconds", "created_at"}
            if not required_marker_fields.issubset(event.data):
                return False
            description = event.data.get("description")
            position = event.data.get("position_seconds")
            if "id" in event.data and (
                    not isinstance(event.data["id"], str) or not event.data["id"]
                    or len(event.data["id"]) > 256
                    or any(ord(char) < 32 or 0xD800 <= ord(char) <= 0xDFFF for char in event.data["id"])):
                return False
            if "created_at" in event.data and not _is_rfc3339_timestamp(event.data["created_at"]):
                return False
            marker_url = event.data.get("url")
            if marker_url is not None:
                if (not isinstance(marker_url, str) or not marker_url
                        or len(marker_url) > 2048
                        or any(ord(char) < 32 or 0xD800 <= ord(char) <= 0xDFFF for char in marker_url)
                        or not marker_url.startswith("https://")):
                    return False
                try:
                    url_parts = urlsplit(marker_url)
                    url_port = url_parts.port
                except (TypeError, ValueError):
                    return False
                if (not url_parts.hostname or url_parts.username is not None
                        or url_parts.password is not None or url_parts.fragment
                        or url_port not in (None, 443)):
                    return False
            if "user_id" in event.data and not _is_twitch_user_id(event.data["user_id"]):
                return False
            if "user_login" in event.data and (
                    not isinstance(event.data["user_login"], str)
                    or not re.fullmatch(r"[A-Za-z0-9_]{1,25}",
                                        event.data["user_login"], flags=re.ASCII)):
                return False
            if "user_name" in event.data and (
                    not isinstance(event.data["user_name"], str)
                    or not event.data["user_name"].strip() or len(event.data["user_name"]) > 100
                    or any(ord(char) < 32 or 0xD800 <= ord(char) <= 0xDFFF for char in event.data["user_name"])):
                return False
            if "description" in event.data and (
                    not isinstance(description, str) or len(description) > 140
                    or any(ord(char) < 32 or 0xD800 <= ord(char) <= 0xDFFF for char in description)):
                return False
            if "position_seconds" in event.data and (
                    isinstance(position, bool) or not isinstance(position, int)
                    or not 0 <= position <= 2**31 - 1):
                return False
            if "description_contains" in config and (
                    not isinstance(description, str)
                    or not isinstance(config["description_contains"], str)
                    or not config["description_contains"]
                    or len(config["description_contains"]) > 500
                    or config["description_contains"].casefold() not in description.casefold()):
                return False
            for key in ("minimum_position_seconds", "maximum_position_seconds"):
                if key in config and (
                        isinstance(config[key], bool) or not isinstance(config[key], int)
                        or not 0 <= config[key] <= 2**31 - 1):
                    return False
            if ("minimum_position_seconds" in config and "maximum_position_seconds" in config
                    and config["minimum_position_seconds"] > config["maximum_position_seconds"]):
                return False
            if "minimum_position_seconds" in config or "maximum_position_seconds" in config:
                if (isinstance(position, bool) or not isinstance(position, int)
                        or not 0 <= position <= 2**31 - 1):
                    return False
                if ("minimum_position_seconds" in config
                        and position < config["minimum_position_seconds"]):
                    return False
                if ("maximum_position_seconds" in config
                        and position > config["maximum_position_seconds"]):
                    return False
        if trigger.get("type") == "channel.charity":
            if event.provider != "twitch" or event.event_type not in {
                    "channel.charity_campaign.start", "channel.charity_campaign.progress",
                    "channel.charity_campaign.stop", "channel.charity_campaign.donate"}:
                return False
            kind = event.event_type.rsplit(".", 1)[-1]
            broadcaster_id = event.data.get("broadcaster_user_id")
            if (not _is_twitch_user_id(broadcaster_id)
                    or not isinstance(event.channel_id, str)
                    or event.channel_id != broadcaster_id):
                return False
            if not _matches_twitch_identity_filter(
                    config, event, "broadcaster_user_id", "broadcaster_user_login",
                    "broadcaster_user_name"):
                return False
            # Campaign lifecycle events use Twitch's campaign ID in both
            # fields for compatibility. Donation events instead use "id" for
            # the donation record and "campaign_id" for its parent campaign.
            # Comparing those two values would silently drop every real donation.
            if kind == "donate":
                campaign_id = event.data.get("campaign_id")
                if "campaign_id" not in event.data:
                    return False
            else:
                campaign_id = event.data.get("campaign_id", event.data.get("id"))
                if ("campaign_id" in event.data and "id" in event.data
                        and event.data.get("campaign_id") != event.data.get("id")):
                    return False
            if (not isinstance(campaign_id, str) or not campaign_id.strip()
                    or len(campaign_id) > 256 or any(ord(char) < 32 or ord(char) == 127 for char in campaign_id)):
                return False
            if "campaign_id" in config and (
                    not isinstance(config["campaign_id"], str)
                    or not config["campaign_id"].strip()
                    or campaign_id != config["campaign_id"]):
                return False
            for key in ("broadcaster_user_name", "charity_name"):
                value = event.data.get(key)
                if value is not None and (not isinstance(value, str) or not value.strip()
                        or len(value) > 200 or any(ord(char) < 32 or ord(char) == 127 for char in value)):
                    return False
            if kind == "donate":
                donor_id = event.data.get("user_id")
                if (not _is_twitch_user_id(donor_id)
                        or (event.actor_id is not None and event.actor_id != donor_id)):
                    return False
                for key in ("user_login",):
                    value = event.data.get(key)
                    if value is not None and (not isinstance(value, str)
                            or not re.fullmatch(r"[A-Za-z0-9_]{1,25}", value, flags=re.ASCII)):
                        return False
                value = event.data.get("user_name")
                if value is not None and (not isinstance(value, str) or not value.strip()
                        or len(value) > 100 or any(ord(char) < 32 or ord(char) == 127 for char in value)):
                    return False
            kinds = config.get("event_types")
            if "event_types" in config and (
                not _valid_unique_string_options(kinds, {"start", "progress", "stop", "donate"})
                or kind not in kinds
            ):
                return False
            amount_key = ("amount" if kind == "donate" else
                          "target_amount" if kind == "start" else "current_amount")
            amount = event.data.get(amount_key)
            if not isinstance(amount, Mapping):
                return False
            if (isinstance(amount.get("value"), bool)
                    or not isinstance(amount.get("value"), int)
                    or not 0 <= amount["value"] <= 10**15
                    or not isinstance(amount.get("currency"), str)
                    or not re.fullmatch(r"[A-Z]{3}", amount["currency"], flags=re.ASCII)):
                return False
            primary_decimals = amount.get("decimal_places")
            if ("decimal_places" in amount
                    and (isinstance(primary_decimals, bool)
                         or not isinstance(primary_decimals, int)
                         or not 0 <= primary_decimals <= 4)):
                return False
            if kind == "donate" and "current_amount" in event.data:
                current_amount = event.data["current_amount"]
                if (not isinstance(current_amount, Mapping)
                        or isinstance(current_amount.get("value"), bool)
                        or not isinstance(current_amount.get("value"), int)
                        or not 0 <= current_amount["value"] <= 10**15
                        or current_amount.get("currency") != amount.get("currency")):
                    return False
            for optional_amount_key in (("current_amount", "target_amount") if kind == "donate"
                                         else ("target_amount",)):
                if optional_amount_key in event.data:
                    optional_amount = event.data[optional_amount_key]
                    if (not isinstance(optional_amount, Mapping)
                            or isinstance(optional_amount.get("value"), bool)
                            or not isinstance(optional_amount.get("value"), int)
                            or not 0 <= optional_amount["value"] <= 10**15
                            or not isinstance(optional_amount.get("currency"), str)
                            or not re.fullmatch(r"[A-Z]{3}", optional_amount["currency"], flags=re.ASCII)):
                        return False
                    decimals = optional_amount.get("decimal_places")
                    if ("decimal_places" in optional_amount
                            and (isinstance(decimals, bool) or not isinstance(decimals, int)
                                 or not 0 <= decimals <= 4)):
                        return False
                    primary_decimals = amount.get("decimal_places")
                    if ("decimal_places" in optional_amount and "decimal_places" in amount
                            and decimals != primary_decimals):
                        return False
            if "currency" in config and (
                    not isinstance(config["currency"], str)
                    or not re.fullmatch(r"[A-Z]{3}", config["currency"], flags=re.ASCII)
                    or not isinstance(amount, Mapping)
                    or amount.get("currency") != config["currency"]):
                return False
            for key in ("minimum_amount", "maximum_amount"):
                value = config.get(key)
                if key in config and (isinstance(value, bool) or not isinstance(value, int)
                        or not 0 <= value <= 100_000_000):
                    return False
            if ("minimum_amount" in config and "maximum_amount" in config
                    and config["minimum_amount"] > config["maximum_amount"]):
                return False
            if "minimum_amount" in config or "maximum_amount" in config:
                actual = amount.get("value") if isinstance(amount, Mapping) else None
                if (isinstance(actual, bool) or not isinstance(actual, int)
                        or not 0 <= actual <= 10**15
                        or ("minimum_amount" in config and actual < config["minimum_amount"])
                        or ("maximum_amount" in config and actual > config["maximum_amount"])):
                    return False
            if "user_id" in config or "user_login" in config or "user_name" in config:
                if (kind != "donate" or event.provider != "twitch"
                        or not _matches_twitch_identity_filter(
                            config, event, "user_id", "user_login", "user_name")):
                    return False
        if trigger.get("type") == "channel.goal":
            if event.provider != "twitch" or event.event_type not in {"channel.goal.begin", "channel.goal.progress", "channel.goal.end"}:
                return False
            broadcaster_id = event.data.get("broadcaster_user_id")
            if (not _is_twitch_user_id(broadcaster_id)
                    or event.channel_id != broadcaster_id
                    or event.account_id != broadcaster_id
                    or event.actor_id is not None):
                return False
            for timestamp_field in ("started_at", "ended_at"):
                timestamp_value = event.data.get(timestamp_field)
                if timestamp_value is not None and not _is_rfc3339_timestamp(timestamp_value):
                    return False
            if not _matches_twitch_identity_filter(
                    config, event, "broadcaster_user_id", "broadcaster_user_login",
                    "broadcaster_user_name"):
                return False
            kind = event.event_type.rsplit(".", 1)[-1]
            kinds = config.get("event_types")
            if "event_types" in config and (
                not _valid_unique_string_options(kinds, {"begin", "progress", "end"})
                or kind not in kinds
            ):
                return False
            required_goal_fields = {
                "id", "type", "description", "current_amount", "target_amount", "started_at",
            }
            if not required_goal_fields.issubset(event.data):
                return False
            if (not isinstance(event.data.get("id"), str) or not event.data["id"]
                    or len(event.data["id"]) > 256
                    or any(ord(char) < 32 or ord(char) == 127 for char in event.data["id"])
                    or not isinstance(event.data.get("description"), str)
                    or len(event.data["description"]) > 500
                    or any(ord(char) < 32 or ord(char) == 127 for char in event.data["description"])):
                return False
            if not _is_rfc3339_timestamp(event.data["started_at"]):
                return False
            started = _parse_rfc3339_timestamp(event.data["started_at"])
            if kind == "end":
                if "ended_at" not in event.data or not _is_rfc3339_timestamp(event.data["ended_at"]):
                    return False
                ended = _parse_rfc3339_timestamp(event.data["ended_at"])
                if ended < started:
                    return False
            elif "ended_at" in event.data:
                return False
            for amount_key in ("current_amount", "target_amount"):
                if amount_key in event.data:
                    amount_value = event.data[amount_key]
                    if (isinstance(amount_value, bool) or not isinstance(amount_value, int)
                            or not 0 <= amount_value <= 1_000_000_000
                            or (amount_key == "target_amount" and amount_value == 0)):
                        return False
            if "type" in event.data and (
                    not isinstance(event.data["type"], str) or not event.data["type"]
                    or len(event.data["type"]) > 128
                    or any(ord(char) < 33 or ord(char) == 127 for char in event.data["type"])):
                return False
            if "goal_type" in config:
                goal_type = config["goal_type"]
                actual_goal_type = event.data.get("type")
                if (not isinstance(goal_type, str) or not goal_type
                        or len(goal_type) > 128
                        or any(ord(char) < 33 or ord(char) == 127 for char in goal_type)
                        or not isinstance(actual_goal_type, str)
                        or actual_goal_type != goal_type):
                    return False
            for key in ("minimum_amount", "maximum_amount"):
                value = config.get(key)
                if key in config and (isinstance(value, bool) or not isinstance(value, int)
                        or not 0 <= value <= 1_000_000_000):
                    return False
            if ("minimum_amount" in config and "maximum_amount" in config
                    and config["minimum_amount"] > config["maximum_amount"]):
                return False
            if "minimum_amount" in config or "maximum_amount" in config:
                current = event.data.get("current_amount")
                if (isinstance(current, bool) or not isinstance(current, int)
                        or not 0 <= current <= 1_000_000_000
                        or ("minimum_amount" in config and current < config["minimum_amount"])
                        or ("maximum_amount" in config and current > config["maximum_amount"])):
                    return False
            for key in ("minimum_progress_percent", "maximum_progress_percent"):
                threshold = config.get(key)
                if key in config and (isinstance(threshold, bool) or not isinstance(threshold, int)
                        or not 0 <= threshold <= 100):
                    return False
            if ("minimum_progress_percent" in config and "maximum_progress_percent" in config
                    and config["minimum_progress_percent"] > config["maximum_progress_percent"]):
                return False
            if "minimum_progress_percent" in config or "maximum_progress_percent" in config:
                current, target = event.data.get("current_amount"), event.data.get("target_amount")
                if (isinstance(current, bool) or not isinstance(current, int)
                        or not 0 <= current <= 10_000_000_000
                        or isinstance(target, bool) or not isinstance(target, int)
                        or not 1 <= target <= 10_000_000_000
                        or ("minimum_progress_percent" in config
                            and current * 100 < target * config["minimum_progress_percent"])
                        or ("maximum_progress_percent" in config
                            and current * 100 > target * config["maximum_progress_percent"])):
                    return False
        if trigger.get("type") == "channel.prediction":
            if event.provider != "twitch" or event.event_type not in {"channel.prediction.begin", "channel.prediction.progress", "channel.prediction.lock", "channel.prediction.end"}:
                return False
            broadcaster_id = event.data.get("broadcaster_user_id")
            if (not _is_twitch_user_id(broadcaster_id)
                    or event.channel_id != broadcaster_id
                    or event.account_id != broadcaster_id
                    or event.actor_id is not None):
                return False
            kind = event.event_type.rsplit(".", 1)[-1]
            prediction_id, prediction_title = event.data.get("id"), event.data.get("title")
            if (not isinstance(prediction_id, str) or not prediction_id or len(prediction_id) > 256
                    or any(ord(char) < 32 or ord(char) == 127 for char in prediction_id)
                    or not isinstance(prediction_title, str) or not prediction_title
                    or len(prediction_title) > 500
                    or any(ord(char) < 32 or ord(char) == 127 for char in prediction_title)):
                return False
            if (not _is_rfc3339_timestamp(event.data.get("started_at"))
                    or not _is_rfc3339_timestamp(event.data.get("locks_at"))):
                return False
            started = _parse_rfc3339_timestamp(event.data["started_at"])
            locks = _parse_rfc3339_timestamp(event.data["locks_at"])
            if locks < started:
                return False
            if kind in {"lock", "end"}:
                if not _is_rfc3339_timestamp(event.data.get("locked_at")):
                    return False
                locked = _parse_rfc3339_timestamp(event.data["locked_at"])
                if locked < locks:
                    return False
            elif "locked_at" in event.data:
                return False
            if kind == "end":
                if not _is_rfc3339_timestamp(event.data.get("ended_at")):
                    return False
                ended = _parse_rfc3339_timestamp(event.data["ended_at"])
                if ended < locked:
                    return False
            elif any(field in event.data for field in ("ended_at", "winning_outcome_id", "top_predictors")):
                return False
            if not _matches_twitch_identity_filter(
                    config, event, "broadcaster_user_id", "broadcaster_user_login",
                    "broadcaster_user_name"):
                return False
            kind = event.event_type.rsplit(".", 1)[-1]
            kinds = config.get("event_types")
            if "event_types" in config and (
                    not _valid_unique_string_options(kinds, {"begin", "progress", "lock", "end"})
                    or kind not in kinds):
                return False
            outcomes_payload = event.data.get("outcomes")
            if (not isinstance(outcomes_payload, list)
                    or not 2 <= len(outcomes_payload) <= 10):
                return False
            outcome_ids = set()
            for outcome_payload in outcomes_payload:
                if not isinstance(outcome_payload, Mapping):
                    return False
                outcome_id = outcome_payload.get("id")
                outcome_title = outcome_payload.get("title")
                if (not isinstance(outcome_id, str) or not outcome_id
                        or len(outcome_id) > 256
                        or any(ord(char) < 32 or ord(char) == 127 for char in outcome_id)
                        or outcome_id in outcome_ids):
                    return False
                outcome_ids.add(outcome_id)
                if (not isinstance(outcome_title, str) or not outcome_title
                        or len(outcome_title) > 100
                        or any(ord(char) < 32 or ord(char) == 127 for char in outcome_title)):
                    return False
                if outcome_payload.get("color") not in {"BLUE", "PINK"}:
                    return False
                points, users = outcome_payload.get("channel_points"), outcome_payload.get("users")
                if (isinstance(points, bool) or not isinstance(points, int)
                        or not 0 <= points <= 1_000_000_000_000
                        or isinstance(users, bool) or not isinstance(users, int)
                        or not 0 <= users <= 100_000_000 or points < users):
                    return False
                if set(outcome_payload) != {"id", "title", "color", "channel_points", "users"}:
                    return False
            if kind == "end":
                if "winning_outcome_id" not in event.data or "top_predictors" not in event.data:
                    return False
                winning_payload_id = event.data["winning_outcome_id"]
                if winning_payload_id is not None and (
                        not isinstance(winning_payload_id, str) or not winning_payload_id
                        or len(winning_payload_id) > 256
                        or any(ord(char) < 32 or ord(char) == 127 for char in winning_payload_id)):
                    return False
                if winning_payload_id is not None and winning_payload_id not in outcome_ids:
                    return False
                predictors = event.data["top_predictors"]
                if not isinstance(predictors, list) or len(predictors) > 10:
                    return False
                for predictor in predictors:
                    if not isinstance(predictor, Mapping):
                        return False
                    user_id, login, name = (predictor.get("user_id"), predictor.get("user_login"),
                                            predictor.get("user_name"))
                    used, won = predictor.get("channel_points_used"), predictor.get("channel_points_won")
                    if (not _is_twitch_user_id(user_id)
                            or not isinstance(login, str)
                            or not re.fullmatch(r"[A-Za-z0-9_]{1,25}", login, flags=re.ASCII)
                            or not isinstance(name, str) or not name or len(name) > 128
                            or isinstance(used, bool) or not isinstance(used, int)
                            or not 0 <= used <= 1_000_000_000_000
                            or isinstance(won, bool) or not isinstance(won, int)
                            or not 0 <= won <= 1_000_000_000_000
                            or set(predictor) != {"user_id", "user_login", "user_name",
                                                  "channel_points_used", "channel_points_won"}):
                        return False
            elif any(field in event.data for field in ("winning_outcome_id", "top_predictors")):
                return False
            if "winning_outcome_id" in config:
                winning_id = config["winning_outcome_id"]
                if (kind != "end" or not isinstance(winning_id, str) or not winning_id
                        or len(winning_id) > 256
                        or any(ord(char) < 32 or ord(char) == 127 for char in winning_id)
                        or not isinstance(event.data.get("winning_outcome_id"), str)
                        or event.data.get("winning_outcome_id") != winning_id):
                    return False
            for dimension, field in (("points", "channel_points"), ("users", "users")):
                minimum_key, maximum_key = "minimum_" + dimension, "maximum_" + dimension
                dimension_limit = 1_000_000_000_000 if dimension == "points" else 100_000_000
                for key in (minimum_key, maximum_key):
                    value = config.get(key)
                    if key in config and (isinstance(value, bool) or not isinstance(value, int)
                            or not 0 <= value <= dimension_limit):
                        return False
                if (minimum_key in config and maximum_key in config
                        and config[minimum_key] > config[maximum_key]):
                    return False
                if minimum_key in config or maximum_key in config:
                    totals = [item.get(field) for item in event.data.get("outcomes", []) if isinstance(item, Mapping)]
                    if (not totals or any(isinstance(v, bool) or not isinstance(v, int)
                            or not 0 <= v <= dimension_limit for v in totals)
                            or (minimum_key in config and max(totals) < config[minimum_key])
                            or (maximum_key in config and max(totals) > config[maximum_key])):
                        return False
            outcome_filters = {"outcome_id", "outcome_title_contains",
                               "minimum_outcome_points", "maximum_outcome_points",
                               "minimum_outcome_users", "maximum_outcome_users"} & set(config)
            if outcome_filters:
                outcomes = event.data.get("outcomes")
                if not isinstance(outcomes, list) or not outcomes:
                    return False
                outcome_id = config.get("outcome_id")
                title_contains = config.get("outcome_title_contains")
                minimum_points = config.get("minimum_outcome_points")
                maximum_points = config.get("maximum_outcome_points")
                minimum_users = config.get("minimum_outcome_users")
                maximum_users = config.get("maximum_outcome_users")
                if "outcome_id" in config and (
                        not isinstance(outcome_id, str) or not outcome_id or len(outcome_id) > 256
                        or any(ord(char) < 32 or ord(char) == 127 for char in outcome_id)):
                    return False
                if "outcome_title_contains" in config and (
                        not isinstance(title_contains, str) or not title_contains or len(title_contains) > 100
                        or any(ord(char) < 32 or ord(char) == 127 for char in title_contains)):
                    return False
                for key, value in (("minimum_outcome_points", minimum_points),
                                   ("maximum_outcome_points", maximum_points),
                                   ("minimum_outcome_users", minimum_users),
                                   ("maximum_outcome_users", maximum_users)):
                    if key in config and (isinstance(value, bool) or not isinstance(value, int)
                            or not 0 <= value <= 10_000_000_000):
                        return False
                if (("minimum_outcome_points" in config and "maximum_outcome_points" in config
                     and minimum_points > maximum_points)
                        or ("minimum_outcome_users" in config and "maximum_outcome_users" in config
                            and minimum_users > maximum_users)):
                    return False
                def outcome_matches(outcome):
                    if not isinstance(outcome, Mapping):
                        return False
                    points, users = outcome.get("channel_points"), outcome.get("users")
                    return (
                        ("outcome_id" not in config or outcome.get("id") == outcome_id)
                        and ("outcome_title_contains" not in config
                             or isinstance(outcome.get("title"), str)
                             and title_contains.casefold() in outcome["title"].casefold())
                        and ("minimum_outcome_points" not in config
                             or isinstance(points, int) and not isinstance(points, bool)
                             and 0 <= points <= 10_000_000_000 and points >= minimum_points)
                        and (not ({"minimum_outcome_users", "maximum_outcome_users"} & set(config))
                             or isinstance(users, int) and not isinstance(users, bool)
                             and 0 <= users <= 10_000_000_000
                             and ("minimum_outcome_users" not in config or users >= minimum_users)
                             and ("maximum_outcome_users" not in config or users <= maximum_users))
                        and (not ({"minimum_outcome_points", "maximum_outcome_points"} & set(config))
                             or isinstance(points, int) and not isinstance(points, bool)
                             and 0 <= points <= 10_000_000_000
                             and ("minimum_outcome_points" not in config or points >= minimum_points)
                             and ("maximum_outcome_points" not in config or points <= maximum_points))
                    )
                if not any(outcome_matches(outcome) for outcome in outcomes):
                    return False
        if trigger.get("type") == "channel.poll":
            if event.provider != "twitch" or event.event_type not in {"channel.poll.begin", "channel.poll.progress", "channel.poll.end"}:
                return False
            broadcaster_id = event.data.get("broadcaster_user_id")
            if (not _is_twitch_user_id(broadcaster_id)
                    or event.channel_id != broadcaster_id
                    or event.account_id != broadcaster_id
                    or event.actor_id is not None):
                return False
            if not _matches_twitch_identity_filter(
                    config, event, "broadcaster_user_id", "broadcaster_user_login",
                    "broadcaster_user_name"):
                return False
            poll_id, poll_title = event.data.get("id"), event.data.get("title")
            if (not isinstance(poll_id, str) or not poll_id or len(poll_id) > 256
                    or any(ord(char) < 32 or ord(char) == 127 for char in poll_id)
                    or not isinstance(poll_title, str) or not poll_title or len(poll_title) > 500
                    or any(ord(char) < 32 or ord(char) == 127 for char in poll_title)):
                return False
            kind = event.event_type.rsplit(".", 1)[-1]
            poll_event_types = {"begin", "progress", "end"}
            if "event_types" in config and (
                    not _valid_unique_string_options(config["event_types"], poll_event_types)
                    or kind not in config["event_types"]):
                return False
            expected_statuses = {"ACTIVE"} if kind in {"begin", "progress"} else {"COMPLETED", "ARCHIVED"}
            if event.data.get("status") not in expected_statuses:
                return False
            if "status" in config and event.data["status"] != config["status"]:
                return False
            for timestamp_field in ("started_at", "ends_at"):
                if not _is_rfc3339_timestamp(event.data.get(timestamp_field)):
                    return False
            started = _parse_rfc3339_timestamp(event.data["started_at"])
            ends = _parse_rfc3339_timestamp(event.data["ends_at"])
            if ends < started:
                return False
            if kind == "end":
                if not _is_rfc3339_timestamp(event.data.get("ended_at")):
                    return False
                ended = _parse_rfc3339_timestamp(event.data["ended_at"])
                if ended < started:
                    return False
                if "winning_vote_id" not in event.data:
                    return False
                winner = event.data["winning_vote_id"]
                if winner is not None and (not isinstance(winner, str) or not winner
                        or len(winner) > 256 or any(ord(char) < 32 or ord(char) == 127 for char in winner)):
                    return False
            elif any(field in event.data for field in ("ended_at", "winning_vote_id")):
                return False
            for voting_field in ("bits_voting", "channel_points_voting"):
                voting = event.data.get(voting_field)
                if not isinstance(voting, Mapping):
                    return False
                enabled, amount = voting.get("is_enabled"), voting.get("amount_per_vote")
                if (not isinstance(enabled, bool) or isinstance(amount, bool)
                        or not isinstance(amount, int) or not 0 <= amount <= 1_000_000
                        or (enabled and amount < 1) or (not enabled and amount != 0)
                        or set(voting) != {"is_enabled", "amount_per_vote"}):
                    return False
            total_votes = event.data.get("total_votes")
            if (isinstance(total_votes, bool) or not isinstance(total_votes, int)
                    or not 0 <= total_votes <= 500_000_000):
                return False
            event_choices = event.data.get("choices")
            if not isinstance(event_choices, list) or not 2 <= len(event_choices) <= 5:
                return False
            choice_ids, choice_total = set(), 0
            for event_choice in event_choices:
                if not isinstance(event_choice, Mapping):
                    return False
                choice_id, choice_title = event_choice.get("id"), event_choice.get("title")
                if (not isinstance(choice_id, str) or not choice_id or len(choice_id) > 256
                        or any(ord(char) < 32 or ord(char) == 127 for char in choice_id)
                        or choice_id in choice_ids
                        or not isinstance(choice_title, str) or not choice_title or len(choice_title) > 100
                        or any(ord(char) < 32 or ord(char) == 127 for char in choice_title)
                        or set(event_choice) != {"id", "title", "votes", "channel_points_votes", "bits_votes"}):
                    return False
                choice_ids.add(choice_id)
                counts = [event_choice.get(field) for field in ("votes", "channel_points_votes", "bits_votes")]
                if any(isinstance(value, bool) or not isinstance(value, int)
                       or not 0 <= value <= 100_000_000 for value in counts):
                    return False
                votes, points, bits = counts
                if points + bits > votes:
                    return False
                choice_total += votes
            if choice_total != total_votes:
                return False
            if kind == "end" and event.data["winning_vote_id"] is not None and event.data["winning_vote_id"] not in choice_ids:
                return False
            for key in ("minimum_votes", "maximum_votes"):
                value = config.get(key)
                if key in config and (isinstance(value, bool) or not isinstance(value, int)
                        or not 0 <= value <= 500_000_000):
                    return False
            if ("minimum_votes" in config and "maximum_votes" in config
                    and config["minimum_votes"] > config["maximum_votes"]):
                return False
            if "minimum_votes" in config or "maximum_votes" in config:
                total = event.data.get("total_votes")
                if (isinstance(total, bool) or not isinstance(total, int)
                        or not 0 <= total <= 500_000_000
                        or ("minimum_votes" in config and total < config["minimum_votes"])
                        or ("maximum_votes" in config and total > config["maximum_votes"])):
                    return False
            choice_filters = {"choice_id", "choice_title_contains", "minimum_choice_votes", "maximum_choice_votes"} & set(config)
            if choice_filters:
                choices = event.data.get("choices")
                if not isinstance(choices, list) or not choices:
                    return False
                choice_id = config.get("choice_id")
                title_contains = config.get("choice_title_contains")
                minimum_choice_votes = config.get("minimum_choice_votes")
                maximum_choice_votes = config.get("maximum_choice_votes")
                if "choice_id" in config and (
                        not isinstance(choice_id, str) or not choice_id or len(choice_id) > 256
                        or any(ord(char) < 32 or ord(char) == 127 for char in choice_id)):
                    return False
                if "choice_title_contains" in config and (
                        not isinstance(title_contains, str) or not title_contains or len(title_contains) > 100
                        or any(ord(char) < 32 or ord(char) == 127 for char in title_contains)):
                    return False
                for key, value in (("minimum_choice_votes", minimum_choice_votes),
                                   ("maximum_choice_votes", maximum_choice_votes)):
                    if key in config and (isinstance(value, bool) or not isinstance(value, int)
                            or not 0 <= value <= 100_000_000):
                        return False
                if ("minimum_choice_votes" in config and "maximum_choice_votes" in config
                        and minimum_choice_votes > maximum_choice_votes):
                    return False
                def choice_matches(choice):
                    if not isinstance(choice, Mapping):
                        return False
                    votes = choice.get("votes")
                    return (
                        ("choice_id" not in config or choice.get("id") == choice_id)
                        and ("choice_title_contains" not in config
                             or isinstance(choice.get("title"), str)
                             and title_contains.casefold() in choice["title"].casefold())
                        and (not ({"minimum_choice_votes", "maximum_choice_votes"} & set(config))
                             or isinstance(votes, int) and not isinstance(votes, bool)
                             and 0 <= votes <= 10_000_000_000
                             and ("minimum_choice_votes" not in config or votes >= minimum_choice_votes)
                             and ("maximum_choice_votes" not in config or votes <= maximum_choice_votes))
                    )
                if not any(choice_matches(choice) for choice in choices):
                    return False
        if trigger.get("type") == "channel.subscription":
            if event.provider != "twitch":
                return False
            tier = event.data.get("tier")
            if "tier" in event.data and (
                    not isinstance(tier, str) or tier not in {"1000", "2000", "3000"}):
                return False
            # Validate broadcaster scope and all optional identity fields
            # whenever supplied, including anonymous gift event variants.
            broadcaster_id = event.data.get("broadcaster_user_id")
            if (not _is_twitch_user_id(broadcaster_id)
                    or not isinstance(event.channel_id, str)
                    or event.channel_id != broadcaster_id):
                return False
            if not _matches_twitch_identity_filter(
                    config, event, "broadcaster_user_id", "broadcaster_user_login",
                    "broadcaster_user_name"):
                return False
            subscription_types = {
                "channel.subscribe", "channel.subscription.gift",
                "channel.subscription.message", "channel.subscription.end",
                "channel.subscription.community_gift",
                "channel.subscription.gift_upgrade",
                "channel.subscription.prime_upgrade",
            }
            # The normalized envelope is authoritative when it carries a
            # specific subtype. Legacy generic envelopes may carry the subtype
            # in data.event_type; unrelated payload strings cannot override it.
            subscription_event_type = event.event_type
            if event.event_type == "channel.subscription":
                if "event_type" in event.data:
                    candidate_type = event.data["event_type"]
                    if not isinstance(candidate_type, str) or candidate_type not in subscription_types:
                        return False
                    subscription_event_type = candidate_type
            gift_event = subscription_event_type in {
                "channel.subscription.gift", "channel.subscription.community_gift",
            }
            anonymous_gift = gift_event and event.data.get("is_anonymous") is True
            if gift_event:
                gifter_identity = tuple(event.data.get(key) for key in (
                    "user_id", "user_login", "user_name",
                ))
                if anonymous_gift:
                    # Twitch explicitly sends null user_* fields and no
                    # normalized actor for anonymous gift batches.
                    if any(value is not None for value in gifter_identity) or event.actor_id is not None:
                        return False
                elif (
                    not _is_twitch_user_id(gifter_identity[0])
                    or event.actor_id != gifter_identity[0]
                    or not isinstance(gifter_identity[1], str)
                    or not re.fullmatch(r"[A-Za-z0-9_]{1,25}", gifter_identity[1], flags=re.ASCII)
                    or not isinstance(gifter_identity[2], str)
                    or not gifter_identity[2].strip() or len(gifter_identity[2]) > 100
                    or any(ord(char) < 32 or ord(char) == 127 for char in gifter_identity[2])
                ):
                    return False
            # The optional gifter_* tuple is nullable when Twitch has no
            # separate tenure-gifter identity. Validate every supplied value.
            for identity_key in ("user_id", "gifter_user_id"):
                value = event.data.get(identity_key)
                if value is not None and not _is_twitch_user_id(value):
                    return False
            for login_key in ("user_login", "broadcaster_user_login", "gifter_user_login"):
                value = event.data.get(login_key)
                if value is None:
                    if login_key == "broadcaster_user_login" and login_key in event.data:
                        return False
                    if login_key == "user_login" and login_key in event.data and not anonymous_gift:
                        return False
                    continue
                if (not isinstance(value, str)
                        or not re.fullmatch(r"[A-Za-z0-9_]{1,25}", value, flags=re.ASCII)):
                    return False
            for name_key in ("user_name", "broadcaster_user_name", "gifter_user_name"):
                display_name = event.data.get(name_key)
                if display_name is None:
                    if name_key == "broadcaster_user_name" and name_key in event.data:
                        return False
                    if name_key == "user_name" and name_key in event.data and not anonymous_gift:
                        return False
                    continue
                if (not isinstance(display_name, str) or not display_name.strip()
                        or len(display_name) > 100
                        or any(ord(char) < 32 or ord(char) == 127 for char in display_name)):
                    return False
            for counter_field in (
                    "cumulative_months", "streak_months", "duration_months",
                    "total", "cumulative_total"):
                if counter_field in event.data:
                    counter_value = event.data[counter_field]
                    if (isinstance(counter_value, bool)
                            or not isinstance(counter_value, int)
                            or not 0 <= counter_value <= 10_000_000_000):
                        return False
            # A subscription message carries positive cumulative/duration
            # month counts. Optional streak, when supplied, is also positive
            # and cannot exceed cumulative months. Keep matcher and projection
            # acceptance identical so route() never reports a false match.
            if subscription_event_type == "channel.subscription.message":
                cumulative = event.data.get("cumulative_months")
                duration = event.data.get("duration_months")
                streak = event.data.get("streak_months")
                if (type(cumulative) is not int or not 1 <= cumulative <= 10_000_000
                        or type(duration) is not int or not 1 <= duration <= 10_000_000
                        or (streak is not None and
                            (type(streak) is not int or not 0 <= streak <= cumulative))):
                    return False
            configured_event_types = config.get("event_types")
            if "event_types" in config and (
                    not _valid_unique_string_options(configured_event_types, subscription_types)
                    or subscription_event_type not in configured_event_types):
                return False
            is_gift = subscription_event_type in {
                "channel.subscription.gift",
                "channel.subscription.community_gift",
                "channel.subscription.gift_upgrade",
                "channel.subscription.prime_upgrade",
            }
            if "is_gift" in event.data:
                supplied_is_gift = event.data["is_gift"]
                if not isinstance(supplied_is_gift, bool):
                    return False
                # channel.subscribe is the provider's new-subscription event;
                # its is_gift flag distinguishes a recipient's gifted sub from
                # a self-paid/Prime subscription. Other event types have an
                # authoritative lifecycle classification of their own.
                if subscription_event_type == "channel.subscribe":
                    is_gift = supplied_is_gift
                elif subscription_event_type in subscription_types:
                    if supplied_is_gift is not is_gift:
                        return False
                else:
                    is_gift = supplied_is_gift
            if "tier" in config and (
                    not isinstance(config["tier"], str)
                    or config["tier"] not in {"1000", "2000", "3000"}
                    or tier != config["tier"]):
                return False
            if "is_gift" in config and is_gift is not config["is_gift"]:
                return False
            if "user_id" in config or "user_login" in config:
                if event.provider != "twitch" or not _matches_twitch_identity_filter(
                        config, event, "user_id", "user_login"):
                    return False
            # EventSub's subscription.gift and subscription.community_gift
            # identify the gifter as user_id. Neither payload identifies each
            # recipient, so recipient/subscriber filters must fail closed.
            participant_roles = {
                "subscriber": (
                    ("recipient_user_id", "recipient_user_login", "recipient_user_name"),
                    ("subscriber_user_id", "subscriber_user_login", "subscriber_user_name"),
                ),
                "gifter": (("gifter_user_id", "gifter_user_login", "gifter_user_name"),),
            }
            gift_event = subscription_event_type in {
                "channel.subscription.gift",
                "channel.subscription.community_gift",
            }
            for role, filter_groups in participant_roles.items():
                if role == "subscriber" and gift_event:
                    participant = None
                elif role == "gifter" and not gift_event:
                    participant = None
                elif role == "gifter":
                    # Prefer the explicit normalized gifter tuple; older
                    # gift envelopes use the event's user_* tuple.
                    participant = {
                        "userId": event.data.get("gifter_user_id", event.data.get("user_id")),
                        "userLogin": event.data.get("gifter_user_login", event.data.get("user_login")),
                        "userName": event.data.get("gifter_user_name", event.data.get("user_name")),
                    }
                else:
                    participant = {
                        "userId": event.data.get("user_id"),
                        "userLogin": event.data.get("user_login"),
                        "userName": event.data.get("user_name"),
                    }
                for group in filter_groups:
                    for key in group:
                        if key not in config:
                            continue
                        expected = config[key]
                        field = {"user_id": "userId", "user_login": "userLogin",
                                 "user_name": "userName"}[key.removeprefix(role + "_").removeprefix("recipient_")]
                        actual = participant.get(field) if isinstance(participant, Mapping) else None
                        if field == "userId":
                            if not _is_twitch_user_id(expected) or not _is_twitch_user_id(actual) or actual != expected:
                                return False
                        elif field == "userLogin":
                            if (not isinstance(expected, str)
                                    or not re.fullmatch(r"[A-Za-z0-9_]{1,25}", expected, flags=re.ASCII)
                                    or not isinstance(actual, str)
                                    or actual.casefold() != expected.casefold()):
                                return False
                        elif (not isinstance(expected, str) or not expected.strip()
                                or len(expected) > 100
                                or any(ord(char) < 32 or ord(char) == 127 for char in expected)
                                or not isinstance(actual, str) or actual.casefold() != expected.casefold()):
                            return False
            if "user_name" in config:
                expected_name = config["user_name"]
                actual_name = event.data.get("user_name")
                if (not isinstance(expected_name, str) or not expected_name.strip()
                        or len(expected_name) > 100
                        or any(ord(char) < 32 or ord(char) == 127 for char in expected_name)
                        or not isinstance(actual_name, str) or not actual_name.strip()
                        or len(actual_name) > 100
                        or any(ord(char) < 32 or ord(char) == 127 for char in actual_name)
                        or expected_name.casefold() != actual_name.casefold()):
                    return False
        if event.event_type in {"channel.reward_redemption", "channel.reward_redemption_update"}:
            if event.provider != "twitch":
                return False
            # Twitch redemption update notifications must identify the
            # redemption being reconciled; never route an anonymous update.
            if event.event_type == "channel.reward_redemption_update":
                redemption_id = event.data.get("redemption_id")
                if (not isinstance(redemption_id, str)
                        or not redemption_id.strip() or len(redemption_id) > 64):
                    return False
            required_fields = {
                "redemption_id", "broadcaster_user_id", "broadcaster_user_login",
                "broadcaster_user_name", "user_id", "user_login", "user_name",
                "user_input", "status", "redeemed_at", "reward",
            }
            if not required_fields.issubset(event.data):
                return False
            broadcaster_id = event.data.get("broadcaster_user_id")
            redemption_user_id = event.data.get("user_id")
            if (not _is_twitch_user_id(broadcaster_id)
                    or not isinstance(event.channel_id, str)
                    or event.channel_id != broadcaster_id
                    or not isinstance(event.account_id, str)
                    or event.account_id != broadcaster_id
                    or not _is_twitch_user_id(redemption_user_id)
                    or event.actor_id != redemption_user_id):
                return False
            for key in ("broadcaster_user_login", "user_login"):
                if (not isinstance(event.data[key], str)
                        or not re.fullmatch(r"[A-Za-z0-9_]{1,25}", event.data[key], flags=re.ASCII)):
                    return False
            for key in ("broadcaster_user_name", "user_name"):
                name = event.data[key]
                if (not isinstance(name, str) or not name.strip() or len(name) > 256
                        or any(ord(char) < 32 or 0xD800 <= ord(char) <= 0xDFFF for char in name)):
                    return False
            redemption_id = event.data.get("redemption_id")
            if (not isinstance(redemption_id, str)
                    or not re.fullmatch(r"[!-~]{1,64}", redemption_id, flags=re.ASCII)):
                return False
            if not _is_rfc3339_timestamp(event.data["redeemed_at"]):
                return False
            reward = event.data.get("reward")
            if not isinstance(reward, Mapping) or not {"id", "title", "prompt", "cost"}.issubset(reward):
                return False
            reward_id, reward_title, reward_prompt = (
                reward.get("id"), reward.get("title"), reward.get("prompt")
            )
            cost = reward.get("cost")
            status = event.data.get("status")
            if (not isinstance(reward_id, str)
                    or not re.fullmatch(r"(?:[0-9]{1,64}|[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[1-8][0-9a-fA-F]{3}-[89abAB][0-9a-fA-F]{3}-[0-9a-fA-F]{12})", reward_id, flags=re.ASCII)
                    or not isinstance(reward_title, str) or not reward_title.strip() or len(reward_title) > 45
                    or not isinstance(reward_prompt, str) or len(reward_prompt) > 1000
                    or isinstance(cost, bool) or not isinstance(cost, int) or not 1 <= cost <= 10_000_000
                    or not isinstance(status, str)
                    or status.casefold() not in {"unfulfilled", "fulfilled", "canceled"}):
                return False
            # The add event may be fulfilled when the reward skips the request
            # queue. Cancellation is only actionable on the update event.
            if (event.event_type == "channel.reward_redemption"
                    and status.casefold() not in {"unfulfilled", "fulfilled"}):
                return False
            if (event.event_type == "channel.reward_redemption_update"
                    and status.casefold() not in {"fulfilled", "canceled"}):
                return False
            if (not isinstance(event.data["user_input"], str)
                    or len(event.data["user_input"]) > 500):
                return False
            for key, actual in (("reward_id", reward_id),
                                ("reward_title", reward_title),
                                ("status", status.casefold())):
                expected = config.get(key)
                if key not in config:
                    continue
                if (key == "reward_id" and (
                        not isinstance(expected, str)
                        or not re.fullmatch(r"(?:[0-9]{1,64}|[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[1-8][0-9a-fA-F]{3}-[89abAB][0-9a-fA-F]{3}-[0-9a-fA-F]{12})", expected, flags=re.ASCII)
                )):
                    return False
                if (key == "reward_title" and (
                        not isinstance(expected, str) or not expected.strip() or len(expected) > 45
                )):
                    return False
                if key == "status":
                    if (not isinstance(expected, str) or not expected.strip()
                            or expected.casefold() not in {"unfulfilled", "fulfilled", "canceled"}):
                        return False
                    if expected.casefold() != actual:
                        return False
                elif expected != actual:
                    return False
            if "redemption_id" in config:
                expected_redemption_id = config["redemption_id"]
                actual_redemption_id = event.data.get("redemption_id")
                if (not isinstance(expected_redemption_id, str)
                        or not re.fullmatch(r"[!-~]{1,64}", expected_redemption_id, flags=re.ASCII)
                        or actual_redemption_id != expected_redemption_id):
                    return False
            if not _matches_twitch_identity_filter(config, event, "user_id", "user_login"):
                return False
            if "user_name" in config:
                expected_user_name = config["user_name"]
                actual_user_name = event.data.get("user_name")
                if (not isinstance(expected_user_name, str)
                        or not expected_user_name.strip() or len(expected_user_name) > 25
                        or not isinstance(actual_user_name, str)
                        or actual_user_name.casefold() != expected_user_name.casefold()):
                    return False
            for key in ("minimum_cost", "maximum_cost"):
                value = config.get(key)
                if key in config and (
                        isinstance(value, bool) or not isinstance(value, int)
                        or not 0 <= value <= 10_000_000):
                    return False
            if ("minimum_cost" in config and "maximum_cost" in config
                    and config["minimum_cost"] > config["maximum_cost"]):
                return False
            if ("minimum_cost" in config or "maximum_cost" in config) and (
                    isinstance(cost, bool) or not isinstance(cost, int)
                    or not 0 <= cost <= 10_000_000):
                return False
            if "minimum_cost" in config and cost < config["minimum_cost"]:
                return False
            if "maximum_cost" in config and cost > config["maximum_cost"]:
                return False
            input_filters = (
                ("user_input_contains", lambda value, needle: needle in value),
                ("user_input_equals", lambda value, needle: value == needle),
                ("user_input_starts_with", lambda value, needle: value.startswith(needle)),
                ("user_input_ends_with", lambda value, needle: value.endswith(needle)),
            )
            if any(key in config for key, _ in input_filters):
                user_input = event.data.get("user_input")
                if not isinstance(user_input, str):
                    return False
                folded_input = user_input.casefold()
                for key, matcher in input_filters:
                    if key not in config:
                        continue
                    needle = config[key]
                    if (not isinstance(needle, str) or not needle
                            or not matcher(folded_input, needle.casefold())):
                        return False
        return True

    def route(self, event: NormalizedEvent, definitions: list[dict[str, Any]]) -> list[tuple[str, ExecutionContext]]:
        if not isinstance(event, NormalizedEvent):
            raise ValueError("Only normalized provider events can be routed.")
        # NormalizedEvent guarantees JSON shape, not that every provider field
        # belongs in action templates. Strip credentials and adapter diagnostics
        # once at the shared event-to-action boundary, including nested payloads.
        safe_data = _safe_event_data(event.data)
        if safe_data != event.data:
            event = NormalizedEvent(
                provider=event.provider, platform=event.platform,
                event_type=event.event_type, channel_id=event.channel_id,
                account_id=event.account_id, actor_id=event.actor_id,
                occurred_at=event.occurred_at, delivery_id=event.delivery_id,
                data=safe_data, version=event.version,
            )
        if not isinstance(definitions, list):
            raise ValueError("Action definitions must be a list.")
        # EventSub's provider adapter and the trigger router both expose the
        # same canonical metadata contract. The router is fed NormalizedEvent
        # objects directly, so attach metadata here as well rather than relying
        # on a separate provider-to-legacy-envelope conversion.
        event_payload = dict(event.data)
        # Expose canonical actor attribution inside the event object as well as
        # at the top level of the execution context. Never trust a payload copy
        # of actor_id: it may be absent, stale, or provider-supplied.
        event_payload["actor_id"] = event.actor_id
        event_payload["broadcaster_id"] = (
            event.channel_id if event.provider == "twitch" else None
        )
        broadcaster_matches_channel = (
            event.provider == "twitch"
            and event.data.get("broadcaster_user_id") == event.channel_id
        )
        actor_identity_context = (
            {
                "provider": event.actor_identity.provider,
                "platform": event.actor_identity.platform,
                "account_id": event.actor_identity.account_id,
                "actor_id": event.actor_identity.user_id,
                "key": event.actor_identity.key,
            }
            if event.actor_identity is not None else None
        )
        event_payload["actor_identity"] = actor_identity_context
        event_payload["broadcaster_login"] = (
            event.data.get("broadcaster_user_login") if broadcaster_matches_channel else None
        )
        event_payload["broadcaster_name"] = (
            event.data.get("broadcaster_user_name") if broadcaster_matches_channel else None
        )
        existing_meta = event_payload.get("meta")
        event_meta = dict(existing_meta) if isinstance(existing_meta, Mapping) else {}
        event_meta.update({
            "provider": event.provider,
            "platform": event.platform,
            "event_type": event.event_type,
            "delivery_id": event.delivery_id,
            "channel_id": event.channel_id,
            "account_id": event.account_id,
            "actor_id": event.actor_id,
            "broadcaster_id": (
                event.channel_id if event.provider == "twitch" else None
            ),
        })
        # actor_identity is part of the canonical metadata envelope. Preserve
        # an explicit null when the normalized event has no authoritative actor
        # identity, matching the top-level and event payload contracts.
        event_meta["actor_identity"] = actor_identity_context
        if "broadcaster_user_login" in event.data:
            # Preserve explicit null when a supplied broadcaster identity fails
            # channel-scope validation; omit fields the provider never supplied.
            event_meta["broadcaster_login"] = (
                event.data.get("broadcaster_user_login") if broadcaster_matches_channel else None
            )
        if "broadcaster_user_name" in event.data:
            event_meta["broadcaster_name"] = (
                event.data.get("broadcaster_user_name") if broadcaster_matches_channel else None
            )
        event_payload["meta"] = event_meta
        arguments = {
            "event": event_payload,
            "event_meta": dict(event_meta),
            "event_type": event.event_type,
            "platform": event.platform,
            "provider": event.provider,
            "channel_id": event.channel_id,
            # Twitch channel_id is the authoritative broadcaster scope. Names
            # are exposed only when the payload's broadcaster ID agrees with
            # that scope; this prevents unrelated payload fields from
            # impersonating the channel owner.
            "broadcaster_id": event.channel_id if event.provider == "twitch" else None,
            "broadcaster_login": (
                event.data.get("broadcaster_user_login")
                if event.provider == "twitch"
                and event.data.get("broadcaster_user_id") == event.channel_id
                else None
            ),
            "broadcaster_name": (
                event.data.get("broadcaster_user_name")
                if event.provider == "twitch"
                and event.data.get("broadcaster_user_id") == event.channel_id
                else None
            ),
            # Preserve the Twitch legacy envelope contract: older EventSub
            # fixtures may carry broadcaster scope only in channel_id. Never
            # infer account identity for other providers.
            "account_id": (
                event.account_id
                if event.account_id is not None
                else (event.channel_id if event.provider == "twitch" else None)
            ),
            "actor_id": event.actor_id,
            # Carry the canonical shared identity contract into execution.
            # Unlike the compatibility account_id above, this is present only
            # when the event supplied an authoritative account_id and actor_id.
            "actor_identity": actor_identity_context,
            "occurred_at": event.occurred_at,
            "delivery_id": event.delivery_id,
        }
        matches: list[tuple[str, ExecutionContext]] = []
        for action in definitions:
            if not isinstance(action, Mapping) or action.get("enabled") is not True:
                continue
            options = action.get("options")
            action_id = action.get("id")
            if (not isinstance(options, Mapping) or options.get("enabled") is not True
                    or not isinstance(action_id, str) or not action_id):
                continue
            triggers = action.get("triggers", [])
            if not isinstance(triggers, list):
                continue
            matched_trigger_definitions = [
                trigger for trigger in triggers
                if isinstance(trigger, Mapping) and trigger.get("enabled") is True
                and self._matches(trigger, event)
            ]
            matched_trigger_types = sorted({
                trigger.get("type") for trigger in matched_trigger_definitions
            })
            if matched_trigger_types:
                action_arguments = {**arguments, "matched_trigger_types": matched_trigger_types}
                if event.event_type == "global.variable.changed":
                    # Preserve the typed JSON values from the validated global
                    # store; do not stringify or synthesize missing old values.
                    global_fields = {
                        "globalVariableName": event.data.get("name"),
                        "globalVariableScope": event.data.get("scope"),
                        "globalVariableOperation": event.data.get("operation"),
                        "globalVariablePersisted": event.data.get("persisted"),
                        "globalVariableOldValue": event.data.get("old_value"),
                        "globalVariableNewValue": event.data.get("new_value"),
                        "globalVariableUserIdentity": event.data.get("user_identity"),
                    }
                    global_argument_sources = {
                        "globalVariableName": "name",
                        "globalVariableScope": "scope",
                        "globalVariableOperation": "operation",
                        "globalVariablePersisted": "persisted",
                        "globalVariableOldValue": "old_value",
                        "globalVariableNewValue": "new_value",
                        "globalVariableUserIdentity": "user_identity",
                    }
                    action_arguments.update({
                        key: global_fields[key] for key, source in global_argument_sources.items()
                        if source in event.data
                    })
                    # Preserve historical Core trigger variable names as aliases.
                    legacy_fields = {
                        "global.name": event.data.get("name"),
                        "global.persisted": event.data.get("persisted"),
                        "global.lastWrite": event.occurred_at,
                    }
                    if "new_value" in event.data:
                        legacy_fields["global.value"] = event.data.get("new_value")
                        legacy_fields["global.newValue"] = event.data.get("new_value")
                    if "old_value" in event.data:
                        legacy_fields["global.oldValue"] = event.data.get("old_value")
                    if isinstance(event.data.get("user_identity"), Mapping):
                        legacy_identity = event.data["user_identity"]
                        if legacy_identity.get("actor_id") is not None:
                            legacy_fields["global.userId"] = legacy_identity["actor_id"]
                        if legacy_identity.get("platform") is not None:
                            legacy_fields["global.userType"] = legacy_identity["platform"]
                    action_arguments.update(legacy_fields)
                if event.provider == "obs":
                    obs_identity = {
                        "obsConnectionId": event.data.get("connection_id"),
                        "obsEventName": event.data.get("event_name") or event.data.get("obs_event_name"),
                        "obsEventIntent": event.data.get("event_intent"),
                        "obsSceneName": event.data.get("scene_name"),
                        "obsSceneUuid": event.data.get("scene_uuid"),
                        "obsPreviousSceneName": event.data.get("previous_scene_name"),
                        "obsVendorName": event.data.get("vendor_name"),
                        "obsVendorEventType": event.data.get("vendor_event_type"),
                    }
                    action_arguments.update({
                        key: value for key, value in obs_identity.items()
                        if (key == "obsEventIntent"
                            and type(value) is int and 0 <= value <= 2_147_483_647)
                        or (key != "obsEventIntent" and _valid_obs_identifier(value))
                    })
                    if isinstance(event.data.get("obs_event"), Mapping):
                        flattened_obs = event.data["obs_event"]
                        action_arguments["obsEventData"] = _project_obs_mapping(flattened_obs)
                        # Streamer.bot exposes generic OBS event properties as
                        # individual obsEvent.* variables, not only a nested map.
                        # Keep the flat template namespace scalar-only and
                        # bounded. Structured values remain available through
                        # obsEventData without creating arbitrary template paths.
                        flattened_count = 0
                        for scanned, (key, value) in enumerate(flattened_obs.items()):
                            if scanned >= 512 or flattened_count >= 128:
                                break
                            if not _valid_obs_property_key(key) or not _valid_obs_event_value(value):
                                continue
                            action_arguments[f"obsEvent.{key}"] = value
                            flattened_count += 1
                    if isinstance(event.data.get("vendor_data"), Mapping):
                        action_arguments["obsVendorData"] = _project_obs_mapping(event.data["vendor_data"])
                if event.event_type == "channel.chat.message":
                    # EventSub v1 supplies a bounded subset of the documented
                    # TwitchChat/TwitchBroadcaster/TwitchUser contracts. Values
                    # that require local history or unavailable message parsing
                    # are deliberately omitted rather than synthesized.
                    raw_chat_roles = event.data.get("roles")
                    allowed_chat_roles = {
                        "broadcaster", "moderator", "vip", "subscriber", "founder",
                    }
                    # A malformed or absent badge collection is unknown role
                    # evidence, not an empty badge collection. Only a genuine,
                    # bounded empty list establishes the viewer role.
                    chat_roles_valid = (
                        isinstance(raw_chat_roles, list)
                        and len(raw_chat_roles) <= 16
                        and all(isinstance(item, str) and item in allowed_chat_roles
                                for item in raw_chat_roles)
                        and len(raw_chat_roles) == len(set(raw_chat_roles))
                    )
                    chat_roles = set(raw_chat_roles) if chat_roles_valid else set()
                    actor_id = event.data.get("user_id")
                    broadcaster_id = event.data.get("broadcaster_user_id")
                    # EventSub chat must be scoped to the channel carried by
                    # the normalized envelope. Do not project identity or
                    # elevated roles when either numeric identity is malformed
                    # or the payload's broadcaster conflicts with that scope.
                    identity_valid = (
                        _is_twitch_user_id(actor_id)
                        and _is_twitch_user_id(broadcaster_id)
                        and _is_twitch_user_id(event.actor_id)
                        and event.actor_id == actor_id
                        and isinstance(event.channel_id, str)
                        and event.channel_id == broadcaster_id
                    )
                    if not identity_valid:
                        chat_roles.clear()
                    if "broadcaster" in chat_roles and actor_id != broadcaster_id:
                        chat_roles.discard("broadcaster")
                    # Streamer.bot Twitch role levels: viewer=0,
                    # subscriber=1, VIP=2, moderator=3, broadcaster=4.
                    # A valid chatter without an elevated badge is an ordinary
                    # viewer, not a subscriber.
                    role = (
                        4 if "broadcaster" in chat_roles else (
                            3 if "moderator" in chat_roles else (
                                2 if "vip" in chat_roles else (
                                    1 if {"subscriber", "founder"}.intersection(chat_roles) else 0
                                )
                            )
                        )
                    ) if identity_valid and chat_roles_valid else None
                    chat_identity = {
                        "broadcastUser": event.data.get("broadcaster_user_name") if identity_valid else None,
                        "broadcastUserName": event.data.get("broadcaster_user_login") if identity_valid else None,
                        "broadcastUserId": broadcaster_id if identity_valid else None,
                        "user": (event.data.get("user_name") or event.data.get("user")) if identity_valid else None,
                        "userName": event.data.get("user_login") if identity_valid else None,
                        "userId": actor_id if identity_valid else None,
                        "userType": "twitch" if identity_valid else None,
                        "internal": False,
                        "msgId": event.data.get("message_id"),
                        "message": event.data.get("message"),
                        "rawInput": event.data.get("message"),
                        "role": role,
                        "color": event.data.get("color"),
                        "firstMessage": event.data.get(
                            "first_message", event.data.get("chatter_is_first_time")
                        ),
                        "bits": _twitch_chat_bits(event.data),
                    }
                    # Chat EventSub fragments carry the emote, mention and
                    # cheermote identities that are absent from plain message
                    # text. Expose a bounded JSON value so Native Actions can
                    # inspect them without trusting arbitrary nested payloads.
                    message_data = event.data.get("message_data")
                    if not isinstance(message_data, Mapping):
                        message_data = {}
                    fragments = message_data.get("fragments", [])
                    if isinstance(fragments, list) and len(fragments) <= 100:
                        try:
                            encoded_fragments = json.dumps(
                                fragments, ensure_ascii=False, allow_nan=False,
                                separators=(",", ":"),
                            )
                            if len(encoded_fragments.encode("utf-8")) <= 8_192:
                                chat_identity["messageFragments"] = encoded_fragments
                                chat_identity["messageFragmentCount"] = len(fragments)
                        except (TypeError, ValueError, UnicodeError):
                            pass
                    message_type = message_data.get("message_type")
                    if isinstance(message_type, str) and message_type in {"chat", "whisper"}:
                        chat_identity["messageType"] = message_type
                    twitch_message_type = message_data.get("twitch_message_type")
                    if isinstance(twitch_message_type, str) and twitch_message_type in {
                        "text", "channel_points_highlighted", "channel_points_sub_only",
                        "power_ups_message_effect", "power_ups_gigantified_emote",
                    }:
                        chat_identity["twitchMessageType"] = twitch_message_type
                    # Reply context is a separate Twitch EventSub object.
                    # Project only a complete, bounded context; never synthesize
                    # parent identity from the current chatter.
                    reply = event.data.get("reply")
                    if isinstance(reply, Mapping):
                        reply_fields = (
                            ("parentMessageId", "parent_message_id", 256, False),
                            ("parentUserId", "parent_user_id", 32, False),
                            ("parentUserLogin", "parent_user_login", 256, False),
                            ("parentUserName", "parent_user_name", 256, False),
                            ("parentMessageBody", "parent_message_body", 5000, True),
                            ("threadMessageId", "thread_message_id", 256, False),
                            ("threadUserId", "thread_user_id", 32, False),
                        )
                        safe_reply = {}
                        for output_key, input_key, maximum, allow_empty in reply_fields:
                            value = reply.get(output_key, reply.get(input_key))
                            if (not isinstance(value, str) or len(value) > maximum
                                    or (not allow_empty and not value.strip())
                                    or any(ord(char) < 32 or ord(char) == 127
                                           or 0xD800 <= ord(char) <= 0xDFFF for char in value)):
                                safe_reply = {}
                                break
                            safe_reply[output_key] = value
                        if safe_reply:
                            chat_identity.update({
                                f"reply{key[0].upper()}{key[1:]}": value
                                for key, value in safe_reply.items()
                            })
                    action_arguments.update({
                        key: value for key, value in chat_identity.items()
                        if (isinstance(value, str) and value)
                        or (key in {"internal", "firstMessage"} and type(value) is bool)
                        or (key in {"role", "bits", "messageFragmentCount"}
                            and type(value) is int and value >= 0)
                    })
                    # Expose parsed command fields only for matched command
                    # triggers and valid punctuation-prefixed tokens. Ordinary
                    # chat remains unchanged.
                    if "chat.command" in matched_trigger_types:
                        raw_text = event.data.get("message")
                        if raw_text is None:
                            raw_text = event.data.get("text")
                        if isinstance(raw_text, str) and len(raw_text) <= 500:
                            command_parts = raw_text.strip().split(None, 1)
                            command_token = command_parts[0] if command_parts else ""
                            command_match = re.fullmatch(
                                r"([^A-Za-z0-9_\s]{1,8})([A-Za-z0-9_-]{1,120})",
                                command_token, flags=re.ASCII,
                            )
                            if command_match:
                                command_arguments = command_parts[1] if len(command_parts) > 1 else ""
                                try:
                                    argument_tokens = shlex.split(
                                        command_arguments, comments=False, posix=True,
                                    )
                                except ValueError:
                                    # The trigger matcher rejects malformed
                                    # quoting, so this is a defensive guard.
                                    argument_tokens = []
                                named_arguments = {}
                                named_argument_values = {}
                                named_argument_original_keys = {}
                                positional_arguments = []
                                for token in argument_tokens:
                                    key, separator, value = token.partition("=")
                                    if (separator and re.fullmatch(
                                        r"[A-Za-z_][A-Za-z0-9_-]{0,63}", key,
                                        flags=re.ASCII,
                                    )):
                                        normalized_key = key.casefold()
                                        named_arguments[normalized_key] = value
                                        named_argument_values.setdefault(normalized_key, []).append(value)
                                        named_argument_original_keys.setdefault(normalized_key, key)
                                    else:
                                        positional_arguments.append(token)
                                matched_command_aliases = []
                                matched_command_alias_indexes = []
                                matched_command_trigger_ids = []
                                for matched_trigger in matched_trigger_definitions:
                                    if matched_trigger.get("type") != "chat.command":
                                        continue
                                    matched_config = matched_trigger.get("config", {})
                                    configured = (
                                        [matched_config["command"]]
                                        if isinstance(matched_config.get("command"), str)
                                        else matched_config.get("commands", [])
                                    )
                                    case_sensitive = matched_config.get("case_sensitive") is True
                                    for alias_index, configured_alias in enumerate(configured):
                                        if (isinstance(configured_alias, str) and (
                                            configured_alias == command_token if case_sensitive
                                            else configured_alias.casefold() == command_token.casefold()
                                        )):
                                            matched_command_aliases.append(configured_alias)
                                            matched_command_alias_indexes.append(alias_index)
                                            matched_command_trigger_ids.append(matched_trigger.get("id"))
                                            break
                                action_arguments.update({
                                    "command": command_token,
                                    "commandPrefix": command_match.group(1),
                                    "commandName": command_match.group(2),
                                    "commandMatchedAlias": (
                                        matched_command_aliases[0] if matched_command_aliases else command_token
                                    ),
                                    # Index is relative to the configured alias list
                                    # of the first matching trigger, not the list of
                                    # triggers that happened to match this delivery.
                                    "commandAliasIndex": (
                                        matched_command_alias_indexes[0]
                                        if matched_command_alias_indexes else 0
                                    ),
                                    "commandMatchedAliases": matched_command_aliases,
                                    "commandTriggerIds": [
                                        trigger_id for trigger_id in matched_command_trigger_ids
                                        if isinstance(trigger_id, str)
                                    ],
                                    "arguments": command_arguments,
                                    "argumentTokens": argument_tokens,
                                    "argumentCount": len(argument_tokens),
                                    "firstArgument": argument_tokens[0] if argument_tokens else "",
                                    "lastArgument": argument_tokens[-1] if argument_tokens else "",
                                    "namedArguments": named_arguments,
                                    "namedArgumentValues": named_argument_values,
                                    "namedArgumentOriginalKeys": named_argument_original_keys,
                                    "namedArgumentDuplicateKeys": [
                                        key for key, values in named_argument_values.items()
                                        if len(values) > 1
                                    ],
                                    "namedArgumentCount": len(named_arguments),
                                    "namedArgumentKeys": list(named_arguments),
                                    "positionalArguments": positional_arguments,
                                    "positionalArgumentCount": len(positional_arguments),
                                })
                                # Defaults are applied only to the resolved view;
                                # preserve supplied arguments separately for callers
                                # that need to distinguish omitted from explicit values.
                                named_defaults = {}
                                for matched_trigger in matched_trigger_definitions:
                                    if matched_trigger.get("type") != "chat.command":
                                        continue
                                    trigger_defaults = matched_trigger.get("config", {}).get(
                                        "named_argument_defaults", {}
                                    )
                                    for default_key, default_value in trigger_defaults.items():
                                        named_defaults.setdefault(default_key, default_value)
                                resolved_named_arguments = dict(named_defaults)
                                resolved_named_arguments.update(named_arguments)
                                positional_defaults = []
                                for matched_trigger in matched_trigger_definitions:
                                    if matched_trigger.get("type") != "chat.command":
                                        continue
                                    configured_defaults = matched_trigger.get("config", {}).get(
                                        "positional_argument_defaults", []
                                    )
                                    if len(configured_defaults) > len(positional_defaults):
                                        positional_defaults.extend(
                                            [None] * (len(configured_defaults) - len(positional_defaults))
                                        )
                                    for default_index, default_value in enumerate(configured_defaults):
                                        if positional_defaults[default_index] is None:
                                            positional_defaults[default_index] = default_value
                                resolved_positional_arguments = list(positional_arguments)
                                if len(resolved_positional_arguments) < len(positional_defaults):
                                    resolved_positional_arguments.extend(
                                        positional_defaults[len(resolved_positional_arguments):]
                                    )
                                action_arguments.update({
                                    "resolvedNamedArguments": resolved_named_arguments,
                                    "namedArgumentDefaultKeys": [
                                        key for key in named_defaults if key not in named_arguments
                                    ],
                                    "namedArgumentProvidedKeys": list(named_arguments),
                                    "resolvedPositionalArguments": resolved_positional_arguments,
                                    "positionalArgumentDefaultIndexes": [
                                        index for index in range(len(positional_defaults))
                                        if index >= len(positional_arguments)
                                        and positional_defaults[index] is not None
                                    ],
                                    "positionalArgumentProvidedCount": len(positional_arguments),
                                })
                elif event.event_type == "channel.follow":
                    # Native follow events expose broadcaster and user identity.
                    # Populate only fields supplied and validated by EventSub;
                    # do not invent affiliation, subscription or moderation state.
                    broadcaster_id = event.data.get("broadcaster_user_id")
                    actor_id = event.data.get("user_id")
                    broadcaster_valid = (
                        _is_twitch_user_id(broadcaster_id)
                        and isinstance(event.channel_id, str)
                        and event.channel_id == broadcaster_id
                    )
                    actor_valid = (
                        _is_twitch_user_id(actor_id)
                    )
                    follow_identity = {
                        "broadcastUser": event.data.get("broadcaster_user_name") if broadcaster_valid else None,
                        "broadcastUserName": event.data.get("broadcaster_user_login") if broadcaster_valid else None,
                        "broadcastUserId": broadcaster_id if broadcaster_valid else None,
                        "user": event.data.get("user_name") if actor_valid and broadcaster_valid else None,
                        "userName": event.data.get("user_login") if actor_valid and broadcaster_valid else None,
                        "userId": actor_id if actor_valid and broadcaster_valid else None,
                        "userType": "twitch" if actor_valid and broadcaster_valid else None,
                    }
                    action_arguments.update({
                        key: value for key, value in follow_identity.items()
                        if isinstance(value, str) and value
                    })
                elif event.event_type in {
                    "channel.subscription", "channel.subscribe", "channel.subscription.gift",
                    "channel.subscription.community_gift",
                    "channel.subscription.message", "channel.subscription.end",
                    "channel.subscription.gift_upgrade",
                    "channel.subscription.prime_upgrade",
                }:
                    # Subscription EventSub records identify the broadcaster
                    # and, where Twitch supplies one, the subscriber/gifter.
                    # Anonymous gifts intentionally expose no fabricated user.
                    # Generic subscription envelopes carry the concrete
                    # EventSub subtype in data.event_type. Keep all projections
                    # keyed to that subtype.
                    subscription_subtype = event.event_type
                    if subscription_subtype == "channel.subscription":
                        candidate_subtype = event.data.get("event_type")
                        if isinstance(candidate_subtype, str):
                            subscription_subtype = candidate_subtype
                    broadcaster_id = event.data.get("broadcaster_user_id")
                    actor_id = event.data.get("user_id")
                    actor_login = event.data.get("user_login")
                    actor_name = event.data.get("user_name")
                    broadcaster_valid = (
                        _is_twitch_user_id(broadcaster_id)
                        and isinstance(event.channel_id, str)
                        and event.channel_id == broadcaster_id
                    )
                    tier = event.data.get("tier")
                    # Legacy generic subscription envelopes may omit tier.
                    # The matcher rejects an invalid supplied tier; absence is
                    # valid and simply leaves tier-derived action variables unset.
                    if (not broadcaster_valid or event.account_id != broadcaster_id
                            or not all(isinstance(event.data.get(key), str)
                                       and event.data[key].strip()
                                       and len(event.data[key]) <= 256
                                       and not any(ord(ch) < 32 or 0xD800 <= ord(ch) <= 0xDFFF
                                                   for ch in event.data[key])
                                       for key in ("broadcaster_user_login", "broadcaster_user_name"))):
                        continue
                    if subscription_subtype in {
                        "channel.subscribe", "channel.subscription.end",
                        "channel.subscription.message", "channel.subscription.gift_upgrade",
                        "channel.subscription.prime_upgrade",
                    }:
                        if (not _is_twitch_user_id(actor_id) or event.actor_id != actor_id
                                or not all(isinstance(event.data.get(key), str)
                                           and event.data[key].strip() and len(event.data[key]) <= 256
                                           and not any(ord(ch) < 32 or 0xD800 <= ord(ch) <= 0xDFFF
                                                       for ch in event.data[key])
                                           for key in ("user_login", "user_name"))):
                            continue
                    elif subscription_subtype in {
                        "channel.subscription.gift", "channel.subscription.community_gift",
                    }:
                        anonymous = event.data.get("is_anonymous")
                        if not isinstance(anonymous, bool):
                            continue
                        # Twitch's native gift-batch EventSub schema uses
                        # user_id/user_login/user_name for the gifter. Accept
                        # the explicit normalized gifter tuple when present,
                        # otherwise use that documented primary actor tuple.
                        gifter_id = event.data.get("gifter_user_id", actor_id)
                        gifter_login = event.data.get("gifter_user_login", actor_login)
                        gifter_name = event.data.get("gifter_user_name", actor_name)
                        if anonymous:
                            if gifter_id is not None or event.actor_id is not None:
                                continue
                            actor_id = None
                            actor_login = None
                            actor_name = None
                        elif (
                            not _is_twitch_user_id(gifter_id)
                            or event.actor_id != gifter_id
                            or not all(
                                isinstance(value, str)
                                and value.strip()
                                and len(value) <= 256
                                and not any(
                                    ord(ch) < 32 or 0xD800 <= ord(ch) <= 0xDFFF
                                    for ch in value
                                )
                                for value in (gifter_login, gifter_name)
                            )
                        ):
                            continue
                        else:
                            actor_id = gifter_id
                            actor_login = gifter_login
                            actor_name = gifter_name
                        gifts = event.data.get("total")
                        if type(gifts) is not int or not 1 <= gifts <= 10_000_000:
                            continue
                        cumulative = event.data.get("cumulative_total")
                        if (cumulative is not None and
                                (type(cumulative) is not int or cumulative < gifts or cumulative > 10_000_000)):
                            continue
                    if any(
                        optional_flag in event.data
                        and event.data[optional_flag] is not None
                        and not isinstance(event.data[optional_flag], bool)
                        for optional_flag in ("is_free_trial", "is_prime", "gifter_is_sub_tenure")
                    ):
                        continue
                    gifter_identity_fields = ("gifter_user_id", "gifter_user_login", "gifter_user_name")
                    gifter_identity_values = tuple(event.data.get(key) for key in gifter_identity_fields)
                    if any(value is not None for value in gifter_identity_values):
                        if (not _is_twitch_user_id(gifter_identity_values[0])
                                or not all(isinstance(value, str) and value.strip() and len(value) <= 256
                                           and not any(ord(ch) < 32 or 0xD800 <= ord(ch) <= 0xDFFF
                                                       for ch in value)
                                           for value in gifter_identity_values[1:])):
                            continue
                    if event.data.get("gifter_is_sub_tenure") is True and not all(
                            value is not None for value in gifter_identity_values):
                        continue
                    if subscription_subtype in {"channel.subscribe", "channel.subscription.end"}:
                        if not isinstance(event.data.get("is_gift"), bool):
                            continue
                    elif subscription_subtype == "channel.subscription.message":
                        cumulative = event.data.get("cumulative_months")
                        duration = event.data.get("duration_months")
                        streak = event.data.get("streak_months")
                        message = event.data.get("message")
                        if (type(cumulative) is not int or not 1 <= cumulative <= 10_000_000
                                or type(duration) is not int or not 1 <= duration <= 10_000_000
                                or (streak is not None and
                                    (type(streak) is not int or not 1 <= streak <= cumulative))
                                or not isinstance(message, Mapping)
                                or not isinstance(message.get("text"), str)
                                or len(message["text"]) > 5000):
                            continue
                    actor_valid = _is_twitch_user_id(actor_id)
                    anonymous_community_gift = (
                        subscription_subtype == "channel.subscription.community_gift"
                        and event.data.get("is_anonymous") is True
                    )
                    # Twitch's anonymous flag applies to the batch gifter,
                    # whose identity is the event actor. Do not leak that
                    # identity through the generic subscriber variables.
                    actor_identity_valid = actor_valid and not anonymous_community_gift
                    subscription_identity = {
                        "broadcastUser": event.data.get("broadcaster_user_name") if broadcaster_valid else None,
                        "broadcastUserName": event.data.get("broadcaster_user_login") if broadcaster_valid else None,
                        "broadcastUserId": broadcaster_id if broadcaster_valid else None,
                        "user": actor_name if actor_identity_valid and broadcaster_valid else None,
                        "userName": actor_login if actor_identity_valid and broadcaster_valid else None,
                        "userId": actor_id if actor_identity_valid and broadcaster_valid else None,
                        "userType": "twitch" if actor_identity_valid and broadcaster_valid else None,
                    }
                    action_arguments.update({
                        key: value for key, value in subscription_identity.items()
                        if isinstance(value, str) and value
                    })
                    # Expose only page-local subscription values that are
                    # directly represented by the validated EventSub payload.
                    # Twitch tier codes are translated to the documented
                    # Streamer.bot labels; no Prime status is inferred.
                    subscription_fields: dict[str, Any] = {}
                    tier = event.data.get("tier")
                    tier_labels = {"1000": "tier 1", "2000": "tier 2", "3000": "tier 3"}
                    subscription_event_types = {
                        "channel.subscribe", "channel.subscription.gift",
                        "channel.subscription.community_gift",
                        "channel.subscription.message", "channel.subscription.end",
                        "channel.subscription.gift_upgrade",
                        "channel.subscription.prime_upgrade",
                    }
                    if subscription_subtype in subscription_event_types:
                        subscription_fields["subscriptionEventType"] = subscription_subtype
                        # Expose lifecycle semantics as explicit booleans. These
                        # describe the EventSub notification itself, not a guess
                        # about the viewer's historical subscription state.
                        if subscription_subtype == "channel.subscribe":
                            subscription_fields["subscriptionStarted"] = True
                            for flag_name, variable_name in (
                                ("is_prime", "isPrime"),
                                ("is_free_trial", "isFreeTrial"),
                            ):
                                flag_value = event.data.get(flag_name)
                                if type(flag_value) is bool:
                                    subscription_fields[variable_name] = flag_value
                        elif subscription_subtype == "channel.subscription.message":
                            subscription_fields["isResubscription"] = True
                    if subscription_subtype in {
                        "channel.subscription.gift", "channel.subscription.community_gift",
                    }:
                        subscription_fields["isGift"] = True
                        if subscription_subtype == "channel.subscription.community_gift":
                            subscription_fields["isCommunityGift"] = True
                    elif subscription_subtype in {
                        "channel.subscription.gift_upgrade", "channel.subscription.prime_upgrade",
                    }:
                        subscription_fields["isGiftUpgrade"] = (
                            subscription_subtype == "channel.subscription.gift_upgrade"
                        )
                        subscription_fields["isPrimeUpgrade"] = (
                            subscription_subtype == "channel.subscription.prime_upgrade"
                        )
                    if isinstance(tier, str) and tier in tier_labels:
                        subscription_fields["tier"] = tier_labels[tier]
                        subscription_fields["subscriptionTier"] = int(tier)
                    # A standard subscribe notification can identify the
                    # gifter separately from the recipient. Gift-batch events
                    # identify the gifter as the primary event actor instead.
                    supplied_is_gift = event.data.get("is_gift")
                    if type(supplied_is_gift) is bool:
                        subscription_fields["isGift"] = supplied_is_gift
                    gifter_id = event.data.get("gifter_user_id")
                    gifter_login = event.data.get("gifter_user_login")
                    gifter_name = event.data.get("gifter_user_name")
                    if subscription_subtype in {
                        "channel.subscription.gift", "channel.subscription.community_gift",
                    }:
                        gifter_id = gifter_id if gifter_id is not None else actor_id
                        gifter_login = gifter_login if gifter_login is not None else actor_login
                        gifter_name = gifter_name if gifter_name is not None else actor_name
                    gifter_is_anonymous = event.data.get("gifter_is_anonymous")
                    if subscription_subtype == "channel.subscription.gift_upgrade" and type(gifter_is_anonymous) is bool:
                        subscription_fields["anonymous"] = gifter_is_anonymous
                    if (
                        _is_twitch_user_id(gifter_id) and broadcaster_valid
                        and not (subscription_subtype == "channel.subscription.gift_upgrade" and gifter_is_anonymous is True)
                    ):
                        subscription_fields["gifterId"] = gifter_id
                        if isinstance(gifter_login, str) and re.fullmatch(
                                r"[A-Za-z0-9_]{1,25}", gifter_login, flags=re.ASCII):
                            subscription_fields["gifterName"] = gifter_login
                        if isinstance(gifter_name, str) and gifter_name.strip() and len(gifter_name) <= 100:
                            subscription_fields["gifter"] = gifter_name
                    # In a community-gift batch, Twitch's primary
                    # user identity is the gifter (unlike a single gift event,
                    # which can separately identify its recipient and gifter).
                    if subscription_subtype == "channel.subscription.community_gift" and actor_identity_valid and broadcaster_valid:
                        subscription_fields["gifterId"] = actor_id
                        actor_login = event.data.get("user_login")
                        actor_name = event.data.get("user_name")
                        if isinstance(actor_login, str) and re.fullmatch(
                                r"[A-Za-z0-9_]{1,25}", actor_login, flags=re.ASCII):
                            subscription_fields["gifterName"] = actor_login
                        if isinstance(actor_name, str) and actor_name.strip() and len(actor_name) <= 100:
                            subscription_fields["gifter"] = actor_name
                    # The subscriber is the event actor for subscribe,
                    # resubscription-message and subscription-end records.
                    # Gift notifications identify the gifter, not a recipient,
                    # so subscriber-state variables must not be assigned there.
                    subscriber_lifecycle_types = {
                        "channel.subscribe", "channel.subscription.message",
                        "channel.subscription.end", "channel.subscription.gift_upgrade",
                        "channel.subscription.prime_upgrade",
                    }
                    if subscription_subtype in subscriber_lifecycle_types:
                        # Lifecycle state comes from the EventSub subtype,
                        # not optional tier metadata. Keep it available even
                        # when Twitch omits or changes the tier field.
                        is_subscription_end = subscription_subtype == "channel.subscription.end"
                        subscription_fields["isSubscribed"] = not is_subscription_end
                        if is_subscription_end:
                            subscription_fields["subscriptionEnded"] = True
                        elif subscription_subtype in {
                            "channel.subscription.gift_upgrade",
                            "channel.subscription.prime_upgrade",
                        }:
                            # Both upgrade notifications confirm the viewer
                            # is moving from a gifted/Prime benefit to a paid
                            # subscription. Do not infer the original start date.
                            subscription_fields["subscriptionUpgraded"] = True
                        if isinstance(tier, str) and tier in tier_labels:
                            months_subscribed = event.data.get("cumulative_months")
                            if type(months_subscribed) is int and months_subscribed >= 0:
                                subscription_fields["monthsSubscribed"] = months_subscribed
                    if subscription_subtype in {
                        "channel.subscription.gift",
                        "channel.subscription.community_gift",
                    }:
                        # Both gift-batch EventSub variants carry the gift
                        # count, cumulative channel total and anonymity flag.
                        # The event actor is the gifter; Twitch does not supply
                        # an individual recipient for a community gift batch.
                        anonymous = event.data.get("is_anonymous")
                        gifts = event.data.get("total")
                        cumulative_gifts = event.data.get("cumulative_total")
                        if type(anonymous) is bool:
                            subscription_fields["anonymous"] = anonymous
                        if type(gifts) is int and gifts >= 1:
                            subscription_fields["totalGifts"] = gifts
                        if type(cumulative_gifts) is int and cumulative_gifts >= 0:
                            subscription_fields["totalSubsGifted"] = cumulative_gifts
                    elif subscription_subtype == "channel.subscription.message":
                        streak = event.data.get("streak_months")
                        cumulative = event.data.get("cumulative_months")
                        duration = event.data.get("duration_months")
                        message = event.data.get("message")
                        if type(streak) is int and streak >= 0:
                            subscription_fields["monthStreak"] = streak
                        if type(cumulative) is int and cumulative >= 1:
                            subscription_fields["cumulative"] = cumulative
                        if type(duration) is int and duration >= 1:
                            subscription_fields["multiMonthDuration"] = duration
                            subscription_fields["isMultiMonth"] = duration > 1
                        if isinstance(message, Mapping) and isinstance(message.get("text"), str):
                            subscription_fields["message"] = message["text"]
                            subscription_fields["rawInput"] = message["text"]
                            # Twitch emote offsets are zero-based, inclusive
                            # positions into the original message text. Keep
                            # only complete, bounded records for template use.
                            emotes = message.get("emotes")
                            if isinstance(emotes, list) and len(emotes) <= 100:
                                safe_emotes = []
                                for emote in emotes:
                                    if not isinstance(emote, Mapping):
                                        continue
                                    emote_id = emote.get("id")
                                    start = emote.get("begin")
                                    end = emote.get("end")
                                    if (
                                        isinstance(emote_id, str)
                                        and re.fullmatch(r"[A-Za-z0-9_-]{1,64}", emote_id, flags=re.ASCII)
                                        and type(start) is int and type(end) is int
                                        and 0 <= start <= end < len(message["text"])
                                    ):
                                        safe_emotes.append({
                                            "id": emote_id, "begin": start, "end": end,
                                            "text": message["text"][start:end + 1],
                                        })
                                if safe_emotes:
                                    subscription_fields["messageEmotes"] = safe_emotes
                    action_arguments.update(subscription_fields)
                elif event.event_type == "channel.ad_break.begin":
                    # Ad-break EventSub identifies the broadcaster and may
                    # identify the user who requested the break. Do not
                    # synthesize requester identity when Twitch omits it.
                    broadcaster_id = event.data.get("broadcaster_user_id")
                    requester_id = event.data.get("requester_user_id")
                    broadcaster_valid = (
                        _is_twitch_user_id(broadcaster_id)
                        and isinstance(event.channel_id, str)
                        and event.channel_id == broadcaster_id
                        and event.account_id == broadcaster_id
                    )
                    requester_valid = (
                        _is_twitch_user_id(requester_id)
                        and event.actor_id == requester_id
                    )
                    # EventSub's actor is the optional ad-break requester.
                    # Reject identity drift rather than exposing mismatched data.
                    if (not broadcaster_valid
                            or (requester_id is None and event.actor_id is not None)
                            or (requester_id is not None and not requester_valid)):
                        continue
                    ad_break_identity = {
                        "broadcastUser": event.data.get("broadcaster_user_name") if broadcaster_valid else None,
                        "broadcastUserName": event.data.get("broadcaster_user_login") if broadcaster_valid else None,
                        "broadcastUserId": broadcaster_id if broadcaster_valid else None,
                        "user": event.data.get("requester_user_name") if requester_valid and broadcaster_valid else None,
                        "userName": event.data.get("requester_user_login") if requester_valid and broadcaster_valid else None,
                        "userId": requester_id if requester_valid and broadcaster_valid else None,
                        "userType": "twitch" if requester_valid and broadcaster_valid else None,
                        "duration": event.data.get("duration_seconds"),
                        "startedAt": event.data.get("started_at"),
                        "isAutomatic": event.data.get("is_automatic"),
                    }
                    action_arguments.update({
                        key: value for key, value in ad_break_identity.items()
                        if (isinstance(value, str) and value)
                        or (key == "duration" and type(value) is int and 0 <= value <= 86400)
                        or (key == "isAutomatic" and type(value) is bool)
                    })
                elif event.event_type in {"stream.online", "stream.offline"}:
                    # Stream lifecycle events identify the broadcaster and
                    # carry the original stream metadata. They do not identify
                    # a viewer actor, so only broadcaster/stream fields apply.
                    broadcaster_id = event.data.get("broadcaster_user_id")
                    broadcaster_valid = (
                        _is_twitch_user_id(broadcaster_id)
                        and isinstance(event.channel_id, str)
                        and event.channel_id == broadcaster_id
                    )
                    stream_identity = {
                        "broadcastUser": event.data.get("broadcaster_user_name") if broadcaster_valid else None,
                        "broadcastUserName": event.data.get("broadcaster_user_login") if broadcaster_valid else None,
                        "broadcastUserId": broadcaster_id if broadcaster_valid else None,
                        "streamId": event.data.get("stream_id"),
                        "streamType": event.data.get("stream_type"),
                        "startedAt": event.data.get("started_at"),
                    }
                    action_arguments.update({
                        key: value for key, value in stream_identity.items()
                        if isinstance(value, str) and value
                    })
                elif event.event_type in {"channel.shoutout.create", "channel.shoutout.receive"}:
                    # Shoutout create identifies the target channel; receive
                    # identifies the broadcaster being shouted out. Preserve
                    # the event's direction rather than swapping identities.
                    broadcaster_id = event.data.get("broadcaster_user_id")
                    broadcaster_valid = (
                        _is_twitch_user_id(broadcaster_id)
                        and isinstance(event.channel_id, str)
                        and event.channel_id == broadcaster_id
                    )
                    target_id = event.data.get("to_broadcaster_user_id")
                    target_valid = _is_twitch_user_id(target_id) and broadcaster_valid
                    moderator_id = event.data.get("moderator_user_id")
                    moderator_valid = _is_twitch_user_id(moderator_id) and broadcaster_valid
                    source_id = event.data.get("from_broadcaster_user_id")
                    source_login = event.data.get("from_broadcaster_user_login")
                    source_name = event.data.get("from_broadcaster_user_name")
                    source_valid = (
                        _is_twitch_user_id(source_id) and broadcaster_valid
                        and isinstance(source_login, str)
                        and re.fullmatch(r"[A-Za-z0-9_]{1,25}", source_login, flags=re.ASCII)
                        and isinstance(source_name, str) and source_name.strip()
                        and len(source_name) <= 100
                        and not any(ord(char) < 32 or ord(char) == 127
                                    or 0xD800 <= ord(char) <= 0xDFFF for char in source_name)
                    )
                    shoutout_fields = {
                        "broadcastUser": event.data.get("broadcaster_user_name") if broadcaster_valid else None,
                        "broadcastUserName": event.data.get("broadcaster_user_login") if broadcaster_valid else None,
                        "broadcastUserId": broadcaster_id if broadcaster_valid else None,
                        "shoutoutTargetId": target_id if target_valid else None,
                        "shoutoutTargetName": event.data.get("to_broadcaster_user_name") if target_valid else None,
                        "shoutoutTargetLogin": event.data.get("to_broadcaster_user_login") if target_valid else None,
                        "moderatorId": moderator_id if moderator_valid else None,
                        "moderatorName": event.data.get("moderator_user_name") if moderator_valid else None,
                        "moderatorLogin": event.data.get("moderator_user_login") if moderator_valid else None,
                        "shoutoutSourceId": source_id if source_valid else None,
                        "shoutoutSourceName": source_name if source_valid else None,
                        "shoutoutSourceLogin": source_login if source_valid else None,
                    }
                    viewers = event.data.get("viewer_count")
                    if type(viewers) is int and 0 <= viewers <= 2_147_483_647:
                        shoutout_fields["viewers"] = viewers
                    started_at = event.data.get("started_at")
                    if isinstance(started_at, str) and 0 < len(started_at) <= 64:
                        shoutout_fields["startedAt"] = started_at
                    if event.event_type == "channel.shoutout.create" and target_valid:
                        shoutout_fields.update({
                            "userId": target_id,
                            "user": event.data.get("to_broadcaster_user_name"),
                            "userName": event.data.get("to_broadcaster_user_login"),
                            "userType": "twitch",
                        })
                    elif event.event_type == "channel.shoutout.receive" and source_valid:
                        shoutout_fields.update({
                            "userId": source_id,
                            "user": source_name,
                            "userName": source_login,
                            "userType": "twitch",
                        })
                    action_arguments.update({
                        key: value for key, value in shoutout_fields.items()
                        if (isinstance(value, str) and value)
                        or (key == "viewers" and type(value) is int)
                    })
                elif event.event_type == "channel.raid":
                    # Incoming raids use the same common Twitch identity
                    # variables, with the destination as broadcaster and the
                    # source channel as the event user. The legacy trigger's
                    # page-local variable is the validated viewer count.
                    destination_id = event.data.get("to_broadcaster_user_id")
                    source_id = event.data.get("from_broadcaster_user_id")
                    destination_valid = (
                        _is_twitch_user_id(destination_id)
                        and isinstance(event.channel_id, str)
                        and event.channel_id == destination_id
                    )
                    source_valid = (
                        _is_twitch_user_id(source_id)
                    )
                    raid_identity = {
                        "raidNoticeType": (
                            event.data.get("raid_notice_type")
                            if isinstance(event.data.get("raid_notice_type"), str)
                            and event.data.get("raid_notice_type") in {"raid", "shared_chat_raid"}
                            else None
                        ),
                        "isSharedChatRaid": event.data.get("shared_chat") if type(event.data.get("shared_chat")) is bool else None,
                        "broadcastUser": (
                            event.data.get("to_broadcaster_user_name")
                            if destination_valid and isinstance(event.data.get("to_broadcaster_user_name"), str)
                            and 0 < len(event.data["to_broadcaster_user_name"]) <= 100 else None
                        ),
                        "broadcastUserName": (
                            event.data.get("to_broadcaster_user_login")
                            if destination_valid and isinstance(event.data.get("to_broadcaster_user_login"), str)
                            and re.fullmatch(r"[A-Za-z0-9_]{1,25}", event.data["to_broadcaster_user_login"], flags=re.ASCII) else None
                        ),
                        "broadcastUserId": destination_id if destination_valid else None,
                        "user": (
                            event.data.get("from_broadcaster_user_name")
                            if source_valid and destination_valid and isinstance(event.data.get("from_broadcaster_user_name"), str)
                            and 0 < len(event.data["from_broadcaster_user_name"]) <= 100 else None
                        ),
                        "userName": (
                            event.data.get("from_broadcaster_user_login")
                            if source_valid and destination_valid and isinstance(event.data.get("from_broadcaster_user_login"), str)
                            and re.fullmatch(r"[A-Za-z0-9_]{1,25}", event.data["from_broadcaster_user_login"], flags=re.ASCII) else None
                        ),
                        "userId": source_id if source_valid and destination_valid else None,
                        "userType": "twitch" if source_valid and destination_valid else None,
                        "viewers": event.data.get("viewers"),
                    }
                    action_arguments.update({
                        key: value for key, value in raid_identity.items()
                        if (isinstance(value, str) and value)
                        or (key == "viewers" and type(value) is int and 0 <= value <= 2_147_483_647)
                        or (key == "isSharedChatRaid" and type(value) is bool)
                    })
                elif event.event_type == "channel.chat.notification":
                    # Chat-notification EventSub records can represent
                    # anonymous notices; publish chatter identity only when
                    # Twitch supplies a valid ID and matching broadcaster.
                    broadcaster_id = event.data.get("broadcaster_user_id")
                    chatter_id = event.data.get("chatter_user_id")
                    broadcaster_valid = (
                        _is_twitch_user_id(broadcaster_id)
                        and isinstance(event.channel_id, str)
                        and event.channel_id == broadcaster_id
                    )
                    chatter_valid = _is_twitch_user_id(chatter_id) and broadcaster_valid
                    notification_fields = {
                        "broadcastUser": event.data.get("broadcaster_user_name") if broadcaster_valid else None,
                        "broadcastUserName": event.data.get("broadcaster_user_login") if broadcaster_valid else None,
                        "broadcastUserId": broadcaster_id if broadcaster_valid else None,
                        "user": event.data.get("chatter_user_name") if chatter_valid else None,
                        "userName": event.data.get("chatter_user_login") if chatter_valid else None,
                        "userId": chatter_id if chatter_valid else None,
                        "userType": "twitch" if chatter_valid else None,
                        "noticeType": event.data.get("notice_type"),
                        "systemMessage": event.data.get("system_message"),
                    }
                    message = event.data.get("message")
                    if isinstance(message, Mapping):
                        message_text = message.get("text")
                        if isinstance(message_text, str) and len(message_text) <= 5000:
                            notification_fields["message"] = message_text
                            notification_fields["rawInput"] = message_text
                    anonymous = event.data.get("chatter_is_anonymous")
                    if type(anonymous) is bool:
                        notification_fields["isAnonymous"] = anonymous
                    action_arguments.update({
                        key: value for key, value in notification_fields.items()
                        if isinstance(value, str) and value
                    })
                    if type(anonymous) is bool:
                        action_arguments["isAnonymous"] = anonymous

                    # EventSub notice-specific metadata is optional and varies
                    # by notice type. Publish only bounded, correctly typed
                    # fields; recipient identity is never inferred for batches.
                    notice_type = event.data.get("notice_type")
                    notice = event.data.get("notice_data", event.data.get("notice"))
                    if isinstance(notice, Mapping):
                        notice_fields = {}
                        notice_flag_names = {
                            "sub_gift": "isGift",
                            "community_sub_gift": "isCommunityGift",
                            "shared_chat_sub_gift": "isGift",
                            "shared_chat_community_sub_gift": "isCommunityGift",
                            "gift_paid_upgrade": "isGiftUpgrade",
                            "shared_chat_gift_paid_upgrade": "isGiftUpgrade",
                            "prime_paid_upgrade": "isPrimeUpgrade",
                            "shared_chat_prime_paid_upgrade": "isPrimeUpgrade",
                            "resub": "isResubscription",
                            "shared_chat_resub": "isResubscription",
                            "raid": "isRaid",
                            "unraid": "isUnraid",
                            "announcement": "isAnnouncement",
                            "shared_chat_announcement": "isAnnouncement",
                            "charity_donation": "isCharityDonation",
                            "watch_streak": "isWatchStreak",
                            "modiversary": "isModiversary",
                            "shared_chat_modiversary": "isModiversary",
                            "gifted_drops_summary": "isGiftedDropsSummary",
                            "shared_chat_gifted_drops_summary": "isGiftedDropsSummary",
                            "bits_badge_tier": "isBitsBadgeTier",
                        }
                        notice_flag = notice_flag_names.get(notice_type)
                        if notice_flag is not None:
                            notice_fields[notice_flag] = True
                        if notice_type in {
                            "sub", "resub", "shared_chat_sub", "shared_chat_resub",
                            "gift_paid_upgrade", "prime_paid_upgrade",
                            "shared_chat_gift_paid_upgrade", "shared_chat_prime_paid_upgrade",
                        }:
                            notice_fields["isSubscribed"] = True
                        if notice_type in {
                                "pay_it_forward", "community_pay_it_forward",
                                "shared_chat_pay_it_forward"}:
                            notice_fields["isPayItForward"] = True
                            if notice_type == "community_pay_it_forward":
                                notice_fields["isCommunityPayItForward"] = True
                            elif notice_type == "shared_chat_pay_it_forward":
                                notice_fields["isSharedChatPayItForward"] = True
                        # Twitch's EventSub envelope stores each notice's
                        # fields under a key named by notice_type (sub_gift,
                        # resub, charity_donation, etc.).
                        notice_payload = notice.get(notice_type)
                        if not isinstance(notice_payload, Mapping):
                            notice_payload = notice
                        subscription = notice_payload.get("subscription")
                        if not isinstance(subscription, Mapping):
                            subscription = notice_payload
                        tier = subscription.get("sub_tier", notice_payload.get("sub_tier"))
                        if type(tier) is str and tier in {"1000", "2000", "3000"}:
                            notice_fields["subscriptionTier"] = tier
                            notice_fields["tier"] = {"1000": "tier 1", "2000": "tier 2", "3000": "tier 3"}[tier]
                        for source, target in (
                            ("is_gift", "isGift"),
                            ("gifter_is_anonymous", "gifterIsAnonymous"),
                            ("cumulative_months", "cumulativeMonths"),
                            ("streak_months", "streakMonths"),
                            ("duration_months", "durationMonths"),
                            ("total", "totalGifts"),
                            ("cumulative_total", "cumulativeTotalGifts"),
                            ("viewer_count", "viewers"),
                        ):
                            value = subscription.get(source, notice_payload.get(source))
                            if target.endswith("Anonymous") or target == "isGift":
                                if type(value) is bool:
                                    notice_fields[target] = value
                            elif type(value) is int and 0 <= value <= 2_147_483_647:
                                notice_fields[target] = value
                        recipient = notice_payload.get("subscriber")
                        if not isinstance(recipient, Mapping):
                            recipient = notice_payload.get("recipient")
                        if not isinstance(recipient, Mapping):
                            recipient = {}
                        recipient_id = recipient.get("userId", notice_payload.get("recipient_user_id"))
                        recipient_login = recipient.get("userLogin", notice_payload.get("recipient_user_login"))
                        recipient_name = recipient.get("userName", notice_payload.get("recipient_user_name"))
                        recipient_identity_valid = (
                            _is_twitch_user_id(recipient_id)
                            and isinstance(recipient_login, str)
                            and re.fullmatch(r"[A-Za-z0-9_]{1,25}", recipient_login, flags=re.ASCII)
                            and isinstance(recipient_name, str)
                            and recipient_name.strip() and len(recipient_name) <= 100
                            and not any(ord(char) < 32 or ord(char) == 127
                                        or 0xD800 <= ord(char) <= 0xDFFF
                                        for char in recipient_name)
                            and broadcaster_valid
                        )
                        # Recipient identity is an atomic Twitch tuple. Never
                        # publish an ID while dropping an invalid login/name.
                        if recipient_identity_valid:
                            notice_fields.update({
                                "recipientId": recipient_id,
                                "recipientName": recipient_name,
                                "recipientLogin": recipient_login,
                            })
                        gifter = notice_payload.get("gifter")
                        if not isinstance(gifter, Mapping):
                            gifter = {}
                        gifter_id = gifter.get("userId", notice_payload.get("gifter_user_id"))
                        gifter_login = gifter.get("userLogin", notice_payload.get("gifter_user_login"))
                        gifter_name = gifter.get("userName", notice_payload.get("gifter_user_name"))
                        gifter_is_anonymous = notice_payload.get("gifter_is_anonymous")
                        chatter_gifts = {
                            "sub_gift", "community_sub_gift",
                            "shared_chat_sub_gift", "shared_chat_community_sub_gift",
                        }
                        if notice_type in chatter_gifts:
                            chatter_is_anonymous = event.data.get("chatter_is_anonymous")
                            if chatter_is_anonymous is True:
                                # For these notices the chatter is the gifter;
                                # an anonymous chatter must never be replaced
                                # by an identity nested in malformed notice data.
                                gifter_is_anonymous = True
                                gifter_id = gifter_login = gifter_name = None
                            elif gifter_id is None and gifter_login is None and gifter_name is None:
                                gifter_is_anonymous = chatter_is_anonymous
                                gifter_id = event.data.get("chatter_user_id")
                                gifter_login = event.data.get("chatter_user_login")
                                gifter_name = event.data.get("chatter_user_name")
                        if type(gifter_is_anonymous) is bool:
                            notice_fields["gifterIsAnonymous"] = gifter_is_anonymous
                        gifter_identity_valid = (
                            gifter_is_anonymous is not True
                            and _is_twitch_user_id(gifter_id)
                            and isinstance(gifter_login, str)
                            and re.fullmatch(r"[A-Za-z0-9_]{1,25}", gifter_login, flags=re.ASCII)
                            and isinstance(gifter_name, str)
                            and gifter_name.strip() and len(gifter_name) <= 100
                            and not any(ord(char) < 32 or ord(char) == 127
                                        or 0xD800 <= ord(char) <= 0xDFFF
                                        for char in gifter_name)
                            and (notice_type not in chatter_gifts or event.actor_id == gifter_id)
                            and broadcaster_valid
                        )
                        if gifter_identity_valid:
                            notice_fields.update({
                                "gifterId": gifter_id,
                                "gifter": gifter_name,
                                "gifterName": gifter_login,
                            })
                        notice_message = notice_payload.get("message")
                        if isinstance(notice_message, Mapping):
                            text = notice_message.get("text")
                            if isinstance(text, str) and len(text) <= 5000:
                                notice_fields["message"] = text
                                notice_fields["rawInput"] = text
                        charity_amount = notice_payload.get("amount") if isinstance(notice_payload.get("amount"), Mapping) else notice_payload.get("charity_amount")
                        if isinstance(charity_amount, Mapping):
                            amount = charity_amount.get("value")
                            decimals = charity_amount.get("decimal_places")
                            currency = charity_amount.get("currency")
                            if (type(amount) is int and 0 <= amount <= 2_147_483_647
                                    and type(decimals) is int and 0 <= decimals <= 6
                                    and isinstance(currency, str) and re.fullmatch(r"[A-Z]{3}", currency, flags=re.ASCII)):
                                notice_fields.update({
                                    "charityAmount": amount,
                                    "charityAmountDecimalPlaces": decimals,
                                    "charityCurrency": currency,
                                })
                        charity_name = notice_payload.get("charity_name")
                        if isinstance(charity_name, str) and 0 < len(charity_name) <= 200:
                            notice_fields["charityName"] = charity_name
                        charity_description = notice_payload.get("charity_description")
                        if isinstance(charity_description, str) and len(charity_description) <= 1000:
                            notice_fields["charityDescription"] = charity_description
                        charity_logo = notice_payload.get("charity_logo")
                        if isinstance(charity_logo, str) and len(charity_logo) <= 2048 and charity_logo.startswith("https://"):
                            notice_fields["charityLogo"] = charity_logo
                        if notice_type == "charity_donation":
                            donor_id = notice_payload.get("user_id")
                            donor_login = notice_payload.get("user_login")
                            donor_name = notice_payload.get("user_name")
                            if _is_twitch_user_id(donor_id) and broadcaster_valid:
                                notice_fields["charityDonorId"] = donor_id
                                if isinstance(donor_login, str) and re.fullmatch(r"[A-Za-z0-9_]{1,25}", donor_login, flags=re.ASCII):
                                    notice_fields["charityDonorLogin"] = donor_login
                                if isinstance(donor_name, str) and 0 < len(donor_name) <= 100:
                                    notice_fields["charityDonorName"] = donor_name
                        # Only raid notices describe a raiding broadcaster.
                        # Other notice subtypes (charity donations, modiversary,
                        # watch streaks, etc.) also carry user_id, but that is
                        # not raid identity and must not leak into raid variables.
                        raid_user_id = notice_payload.get("user_id") if notice_type == "raid" else None
                        if _is_twitch_user_id(raid_user_id) and broadcaster_valid:
                            raid_login = notice_payload.get("user_login")
                            raid_name = notice_payload.get("user_name")
                            notice_fields.update({
                                "raidUserId": raid_user_id,
                                "raidUserLogin": raid_login if isinstance(raid_login, str) and re.fullmatch(r"[A-Za-z0-9_]{1,25}", raid_login, flags=re.ASCII) else None,
                                "raidUserName": raid_name if isinstance(raid_name, str) and 0 < len(raid_name) <= 100 else None,
                            })
                        if notice_type == "bits_badge_tier":
                            badge_tier = notice_payload.get("tier")
                            if type(badge_tier) is int and 0 <= badge_tier <= 2_147_483_647:
                                notice_fields["bitsBadgeTier"] = badge_tier
                        # Additional first-class chat notice payloads.
                        # Each value is copied only after validating its type
                        # and size; absent optional fields stay absent.
                        if notice_type in {"watch_streak"}:
                            for source, target in (("streak", "watchStreak"), ("total", "watchStreakTotal")):
                                value = notice_payload.get(source)
                                if type(value) is int and 0 <= value <= 2_147_483_647:
                                    notice_fields[target] = value
                        if notice_type in {"modiversary", "shared_chat_modiversary"}:
                            mod_user_id = notice_payload.get("user_id")
                            if _is_twitch_user_id(mod_user_id) and broadcaster_valid:
                                notice_fields["modiversaryUserId"] = mod_user_id
                                mod_login = notice_payload.get("user_login")
                                mod_name = notice_payload.get("user_name")
                                if isinstance(mod_login, str) and re.fullmatch(r"[A-Za-z0-9_]{1,25}", mod_login, flags=re.ASCII):
                                    notice_fields["modiversaryUserLogin"] = mod_login
                                if isinstance(mod_name, str) and 0 < len(mod_name) <= 100:
                                    notice_fields["modiversaryUserName"] = mod_name
                            for source, target in (("months", "modiversaryMonths"), ("streak_months", "modiversaryMonths")):
                                value = notice_payload.get(source)
                                if type(value) is int and 0 <= value <= 1200:
                                    notice_fields[target] = value
                                    break
                        if notice_type in {"gifted_drops_summary", "shared_chat_gifted_drops_summary"}:
                            campaign_id = notice_payload.get("campaign_id")
                            if isinstance(campaign_id, str) and 0 < len(campaign_id) <= 256:
                                notice_fields["giftedDropsCampaignId"] = campaign_id
                            total_drops = notice_payload.get("total_drops")
                            if type(total_drops) is int and 0 <= total_drops <= 2_147_483_647:
                                notice_fields["giftedDropsTotal"] = total_drops
                            drop_gifter_id = notice_payload.get("gifter_user_id")
                            if _is_twitch_user_id(drop_gifter_id) and broadcaster_valid:
                                notice_fields["giftedDropsGifterId"] = drop_gifter_id
                                drop_gifter_login = notice_payload.get("gifter_user_login")
                                drop_gifter_name = notice_payload.get("gifter_user_name")
                                if isinstance(drop_gifter_login, str) and re.fullmatch(r"[A-Za-z0-9_]{1,25}", drop_gifter_login, flags=re.ASCII):
                                    notice_fields["giftedDropsGifterLogin"] = drop_gifter_login
                                if isinstance(drop_gifter_name, str) and 0 < len(drop_gifter_name) <= 100:
                                    notice_fields["giftedDropsGifterName"] = drop_gifter_name
                        announcement_color = notice_payload.get("color")
                        if (isinstance(announcement_color, str)
                                and announcement_color in {"primary", "blue", "green", "orange", "purple"}):
                            notice_fields["announcementColor"] = announcement_color
                        action_arguments.update({
                            key: value for key, value in notice_fields.items()
                            if value is not None
                        })
                elif event.event_type in {"channel.reward_redemption", "channel.reward_redemption_update"}:
                    # Reward-redemption pages declare TwitchBroadcaster and
                    # TwitchUser common identity plus reward-specific fields.
                    # EventSub v1 supplies identity, redemption text/status,
                    # timestamp and reward definition, but not Streamer.bot's
                    # historical counters or all reward configuration fields.
                    reward = event.data.get("reward")
                    if isinstance(reward, Mapping):
                        actor_id = event.data.get("user_id")
                        broadcaster_id = event.data.get("broadcaster_user_id")
                        identity_valid = (
                            _is_twitch_user_id(actor_id)
                            and _is_twitch_user_id(broadcaster_id)
                            and len(broadcaster_id) <= 32
                            and isinstance(event.channel_id, str)
                            and event.channel_id == broadcaster_id
                        )
                        reward_id = reward.get("id")
                        redemption_id = event.data.get("redemption_id")
                        redemption_status = event.data.get("status")
                        if isinstance(redemption_status, str):
                            normalized_redemption_status = redemption_status.lower()
                            if normalized_redemption_status in {"unfulfilled", "fulfilled", "canceled"}:
                                reward_status_flags = {
                                    "redemptionUnfulfilled": normalized_redemption_status == "unfulfilled",
                                    "redemptionFulfilled": normalized_redemption_status == "fulfilled",
                                    "redemptionCanceled": normalized_redemption_status == "canceled",
                                }
                                action_arguments.update(reward_status_flags)
                                action_arguments.update({
                                    "redemptionIsUnfulfilled": normalized_redemption_status == "unfulfilled",
                                    "redemptionIsFulfilled": normalized_redemption_status == "fulfilled",
                                    "redemptionIsCanceled": normalized_redemption_status == "canceled",
                                    "redemptionStatusIsTerminal": normalized_redemption_status in {"fulfilled", "canceled"},
                                    "redemptionStatusNormalized": normalized_redemption_status,
                                })
                        if event.event_type == "channel.reward_redemption":
                            action_arguments["redemptionAdded"] = True
                            action_arguments["redemptionEventType"] = "add"
                        elif event.event_type == "channel.reward_redemption_update":
                            action_arguments["redemptionStatusUpdated"] = True
                            action_arguments["redemptionEventType"] = "update"
                            status_updated_at = event.data.get("status_updated_at") or event.occurred_at
                            if isinstance(status_updated_at, str) and len(status_updated_at) <= 64:
                                action_arguments.update({
                                    "redemptionStatusUpdatedAt": status_updated_at,
                                    "statusUpdatedAt": status_updated_at,
                                    "status_updated_at": status_updated_at,
                                })
                        redeemed_at = event.data.get("redeemed_at")
                        if isinstance(redeemed_at, str) and len(redeemed_at) <= 64:
                            action_arguments.update({
                                "redemptionRedeemedAt": redeemed_at,
                                "redeemedAt": redeemed_at,
                                "redeemed_at": redeemed_at,
                            })
                        reward_cost = reward.get("cost")
                        user_input = event.data.get("user_input")
                        if isinstance(user_input, str) and len(user_input) <= 500:
                            action_arguments.update({
                                "redemptionHasUserInput": bool(user_input.strip()),
                                "redemptionUserInputLength": len(user_input),
                                "redemptionInputIsEmpty": not bool(user_input.strip()),
                            })
                        # Publish stable snake_case event fields alongside the
                        # Streamer.bot-compatible names so templates and native
                        # actions can consume one consistent redemption context.
                        reward_identity = {
                            "rewardId": reward_id,
                            "reward_id": reward_id,
                            "twitchRewardId": reward_id,
                            "rewardName": reward.get("title"),
                            "rewardTitle": reward.get("title"),
                            "reward_title": reward.get("title"),
                            "rewardPrompt": reward.get("prompt"),
                            "reward_prompt": reward.get("prompt"),
                            "rewardCost": reward_cost,
                            "reward_cost": reward_cost,
                            "redemptionId": redemption_id,
                            "redemption_id": redemption_id,
                            "twitchRedemptionId": redemption_id,
                            "rewardStatus": redemption_status,
                            "redemptionStatus": redemption_status,
                            "redemption_status": redemption_status,
                            "twitchRedemptionStatus": redemption_status,
                            "redemptionCost": reward_cost,
                            "redemption_cost": reward_cost,
                            "twitchRedemptionCost": reward_cost,
                            "userInput": user_input,
                            "user_input": user_input,
                            "twitchRedemptionUserInput": user_input,
                            "rawInput": user_input,
                            "broadcastUser": event.data.get("broadcaster_user_name") if identity_valid else None,
                            "broadcastUserName": event.data.get("broadcaster_user_login") if identity_valid else None,
                            "broadcastUserId": broadcaster_id if identity_valid else None,
                            "broadcaster_user_name": event.data.get("broadcaster_user_name") if identity_valid else None,
                            "broadcaster_user_login": event.data.get("broadcaster_user_login") if identity_valid else None,
                            "broadcaster_user_id": broadcaster_id if identity_valid else None,
                            "user": event.data.get("user_name") if identity_valid else None,
                            "userName": event.data.get("user_login") if identity_valid else None,
                            "userId": actor_id if identity_valid else None,
                            "user_name": event.data.get("user_name") if identity_valid else None,
                            "user_login": event.data.get("user_login") if identity_valid else None,
                            "user_id": actor_id if identity_valid else None,
                            "userType": "twitch" if identity_valid else None,
                        }
                        action_arguments.update({
                            key: value for key, value in reward_identity.items()
                            if (isinstance(value, str) and value)
                            or (key in {
                                "rewardCost", "reward_cost", "redemptionCost",
                                "redemption_cost", "twitchRedemptionCost",
                            } and type(value) is int and 0 <= value <= 2_147_483_647)
                        })
                if event.provider == "twitch" and event.event_type in {
                    "channel.ban", "channel.unban",
                    "channel.chat.message_delete", "channel.chat.clear",
                    "channel.chat.clear_user_messages",
                    "channel.warning.send", "channel.warning.acknowledge",
                }:
                    broadcaster_id = event.data.get("broadcaster_user_id")
                    broadcaster_valid = (
                        _is_twitch_user_id(broadcaster_id)
                        and isinstance(event.channel_id, str)
                        and event.channel_id == broadcaster_id
                    )
                    moderation_fields = {
                        "broadcastUserId": broadcaster_id if broadcaster_valid else None,
                        "broadcastUser": event.data.get("broadcaster_user_name") if broadcaster_valid else None,
                        "broadcastUserName": event.data.get("broadcaster_user_login") if broadcaster_valid else None,
                    }
                    moderation_fields["moderationEventType"] = event.event_type
                    event_flags = {
                        "channel.ban": ("userBanned", True),
                        "channel.unban": ("userUnbanned", True),
                        "channel.chat.message_delete": ("messageDeleted", True),
                        "channel.chat.clear": ("chatCleared", True),
                        "channel.chat.clear_user_messages": ("userMessagesCleared", True),
                        "channel.warning.send": ("warningSent", True),
                        "channel.warning.acknowledge": ("warningAcknowledged", True),
                    }
                    flag = event_flags.get(event.event_type)
                    if flag:
                        moderation_fields[flag[0]] = flag[1]
                    warning_reason = event.data.get("reason")
                    if event.event_type == "channel.warning.send" and isinstance(warning_reason, str) and len(warning_reason) <= 5000 and not any(ord(ch) == 0 for ch in warning_reason):
                        moderation_fields["warningReason"] = warning_reason
                    acknowledged = event.data.get("is_acknowledged")
                    if event.event_type == "channel.warning.acknowledge" and type(acknowledged) is bool:
                        moderation_fields["warningAcknowledged"] = acknowledged
                    target_id = event.data.get("user_id", event.data.get("target_user_id"))
                    target_valid = _is_twitch_user_id(target_id) and broadcaster_valid
                    if target_valid:
                        target_name = event.data.get("user_name", event.data.get("target_user_name"))
                        target_login = event.data.get("user_login", event.data.get("target_user_login"))
                        moderation_fields.update({
                            "userId": target_id,
                            "user": target_name if isinstance(target_name, str) and 0 < len(target_name) <= 100 else None,
                            "userName": target_login if isinstance(target_login, str) and re.fullmatch(r"[A-Za-z0-9_]{1,25}", target_login, flags=re.ASCII) else None,
                            "userType": "twitch",
                            "targetUserId": target_id,
                            "targetUserName": target_name if isinstance(target_name, str) and 0 < len(target_name) <= 100 else None,
                            "targetUserLogin": target_login if isinstance(target_login, str) and re.fullmatch(r"[A-Za-z0-9_]{1,25}", target_login, flags=re.ASCII) else None,
                        })
                    moderator_id = event.data.get("moderator_user_id")
                    if _is_twitch_user_id(moderator_id) and broadcaster_valid:
                        moderator_name = event.data.get("moderator_user_name")
                        moderator_login = event.data.get("moderator_user_login")
                        moderation_fields.update({
                            "moderatorId": moderator_id,
                            "moderatorName": moderator_name if isinstance(moderator_name, str) and 0 < len(moderator_name) <= 100 else None,
                            "moderatorLogin": moderator_login if isinstance(moderator_login, str) and re.fullmatch(r"[A-Za-z0-9_]{1,25}", moderator_login, flags=re.ASCII) else None,
                        })
                    for source, target in (
                        ("reason", "reason"), ("banned_at", "bannedAt"),
                        ("ends_at", "endsAt"), ("message_id", "messageId"),
                    ):
                        value = event.data.get(source)
                        if isinstance(value, str) and 0 < len(value) <= 5000:
                            moderation_fields[target] = value
                    if type(event.data.get("is_permanent")) is bool:
                        moderation_fields["isPermanent"] = event.data["is_permanent"]
                        if event.event_type == "channel.ban":
                            moderation_fields["isTimeout"] = not event.data["is_permanent"]
                    message = event.data.get("message")
                    if isinstance(message, Mapping):
                        text = message.get("text")
                        if isinstance(text, str) and len(text) <= 5000:
                            moderation_fields["message"] = text
                            moderation_fields["rawInput"] = text
                    rules = event.data.get("chat_rules_cited")
                    if isinstance(rules, list) and len(rules) <= 100 and all(
                        isinstance(rule, str) and 0 < len(rule) <= 500 for rule in rules
                    ):
                        moderation_fields["chatRulesCited"] = list(rules)
                    action_arguments.update({
                        key: value for key, value in moderation_fields.items()
                        if value is not None
                    })
                if event.provider == "twitch" and event.event_type in {
                    "automod.message.hold", "automod.message.update",
                    "channel.suspicious_user.message", "channel.suspicious_user.update",
                    "channel.unban_request.create", "channel.unban_request.resolve",
                }:
                    broadcaster_id = event.data.get("broadcaster_user_id")
                    channel_valid = (
                        _is_twitch_user_id(broadcaster_id)
                        and isinstance(event.channel_id, str)
                        and event.channel_id == broadcaster_id
                    )
                    moderation_context = {
                        "broadcastUserId": broadcaster_id if channel_valid else None,
                        "broadcastUser": event.data.get("broadcaster_user_name") if channel_valid else None,
                        "broadcastUserName": event.data.get("broadcaster_user_login") if channel_valid else None,
                    }
                    user_id = event.data.get("user_id")
                    user_valid = channel_valid and _is_twitch_user_id(user_id)
                    if user_valid:
                        login = event.data.get("user_login")
                        name = event.data.get("user_name")
                        moderation_context.update({
                            "userId": user_id, "userType": "twitch",
                            "user": name if isinstance(name, str) and 0 < len(name) <= 100 else None,
                            "userName": login if isinstance(login, str) and re.fullmatch(r"[A-Za-z0-9_]{1,25}", login, flags=re.ASCII) else None,
                        })
                    if event.event_type in {"automod.message.hold", "automod.message.update"}:
                        moderation_context["automodMessageHeld"] = (
                            event.event_type == "automod.message.hold"
                        )
                        moderation_context["automodMessageUpdated"] = (
                            event.event_type == "automod.message.update"
                        )
                        category = event.data.get("category")
                        level = event.data.get("level")
                        status = event.data.get("status")
                        if isinstance(category, str) and re.fullmatch(r"[A-Z_]{1,64}", category, flags=re.ASCII):
                            moderation_context["automodCategory"] = category
                        if type(level) is int and 0 <= level <= 100:
                            moderation_context["automodLevel"] = level
                        if isinstance(status, str) and status in {"approved", "denied", "invalid"}:
                            moderation_context["automodStatus"] = status
                        message_id = event.data.get("message_id")
                        if isinstance(message_id, str) and re.fullmatch(r"[A-Za-z0-9_-]{1,128}", message_id, flags=re.ASCII):
                            moderation_context["messageId"] = message_id
                        message = event.data.get("message")
                        if isinstance(message, Mapping):
                            message_text = message.get("text")
                            if isinstance(message_text, str) and len(message_text) <= 5000 and not any(ord(ch) == 0 for ch in message_text):
                                moderation_context["automodMessageText"] = message_text
                                moderation_context["message"] = message_text
                                moderation_context["rawInput"] = message_text
                        held_at = event.data.get("held_at")
                        if isinstance(held_at, str) and len(held_at) <= 64 and _is_rfc3339_timestamp(held_at):
                            moderation_context["automodHeldAt"] = held_at
                        if isinstance(status, str) and status in {"approved", "denied", "invalid"}:
                            moderation_context["automodDecision"] = status
                            moderation_context["automodApproved"] = status == "approved"
                            moderation_context["automodDenied"] = status == "denied"
                            moderation_context["automodInvalid"] = status == "invalid"
                    if event.event_type in {
                            "channel.suspicious_user.update", "channel.suspicious_user.message"}:
                        status = event.data.get("low_trust_status")
                        if isinstance(status, str) and status in {
                                "active_monitoring", "restricted", "no_treatment"}:
                            moderation_context["lowTrustStatus"] = status
                            moderation_context["isLowTrust"] = status in {"active_monitoring", "restricted"}
                            moderation_context["isActiveMonitoring"] = status == "active_monitoring"
                            moderation_context["isRestricted"] = status == "restricted"
                            moderation_context["hasNoLowTrust"] = status == "no_treatment"
                        if event.event_type == "channel.suspicious_user.update":
                            moderation_context["suspiciousUserStatusUpdated"] = True
                            for source, target in (
                                    ("moderator_user_id", "moderatorUserId"),
                                    ("moderator_user_login", "moderatorUserLogin"),
                                    ("moderator_user_name", "moderatorUserName")):
                                value = event.data.get(source)
                                if isinstance(value, str) and value:
                                    moderation_context[target] = value
                        else:
                            shared = event.data.get("shared_ban_channel_ids")
                            if shared is None:
                                shared_channel_ids = []
                            elif isinstance(shared, list) and len(shared) <= 500 and all(
                                    _is_twitch_user_id(item) for item in shared):
                                shared_channel_ids = list(dict.fromkeys(shared))
                            else:
                                shared_channel_ids = None
                            if shared_channel_ids is not None:
                                moderation_context["sharedBanChannelIds"] = shared_channel_ids
                                moderation_context["sharedBanChannelCount"] = len(shared_channel_ids)
                                moderation_context["hasSharedBanChannels"] = bool(shared_channel_ids)
                            types = event.data.get("types")
                            supported_types = {"manually_added", "ban_evader", "banned_in_shared_channel"}
                            if isinstance(types, list) and len(types) <= len(supported_types) and all(
                                    isinstance(item, str) and item in supported_types for item in types):
                                suspicious_types = list(dict.fromkeys(types))
                                moderation_context["suspiciousUserTypes"] = suspicious_types
                                moderation_context["suspiciousUserTypeCount"] = len(suspicious_types)
                                moderation_context["hasSuspiciousUserTypes"] = bool(suspicious_types)
                            evaluation = event.data.get("ban_evasion_evaluation")
                            if isinstance(evaluation, str) and evaluation in {"possible", "likely", "unknown"}:
                                moderation_context["banEvasionEvaluation"] = evaluation
                            moderation_context["suspiciousUserMessage"] = True
                            message = event.data.get("message")
                            if isinstance(message, Mapping):
                                content = message.get("text")
                                if isinstance(content, str) and len(content) <= 5000:
                                    moderation_context["message"] = content
                                    moderation_context["rawInput"] = content
                    if event.event_type in {"channel.unban_request.create", "channel.unban_request.resolve"}:
                        request_id = event.data.get("id", event.data.get("request_id"))
                        status = event.data.get("status")
                        text_value = event.data.get("text")
                        moderator_id = event.data.get("moderator_id")
                        if isinstance(request_id, str) and 0 < len(request_id) <= 128:
                            moderation_context["unbanRequestId"] = request_id
                        if event.event_type == "channel.unban_request.create":
                            moderation_context["unbanRequestCreated"] = True
                        else:
                            moderation_context["unbanRequestResolved"] = True
                        if isinstance(status, str) and status in {"pending", "approved", "denied"}:
                            moderation_context["unbanRequestStatus"] = status
                            if event.event_type == "channel.unban_request.resolve":
                                moderation_context["unbanRequestApproved"] = status == "approved"
                                moderation_context["unbanRequestDenied"] = status == "denied"
                        if isinstance(text_value, str) and len(text_value) <= 5000:
                            moderation_context["unbanRequestText"] = text_value
                            moderation_context["message"] = text_value
                            moderation_context["rawInput"] = text_value
                        if _is_twitch_user_id(moderator_id) and channel_valid:
                            moderation_context["moderatorId"] = moderator_id
                    action_arguments.update({
                        key: value for key, value in moderation_context.items()
                        if value is not None
                    })
                if event.provider == "twitch" and event.event_type in {
                    "channel.moderator.add", "channel.moderator.remove",
                    "channel.vip.add", "channel.vip.remove",
                }:
                    broadcaster_id = event.data.get("broadcaster_user_id")
                    user_id = event.data.get("user_id")
                    scope_valid = (
                        _is_twitch_user_id(broadcaster_id)
                        and isinstance(event.channel_id, str)
                        and event.channel_id == broadcaster_id
                        and event.account_id == broadcaster_id
                        and event.actor_id is None
                        and _is_twitch_user_id(user_id)
                    )
                    membership = "moderator" if ".moderator." in event.event_type else "vip"
                    operation = event.event_type.rsplit(".", 1)[-1]
                    fields = {
                        "broadcastUserId": broadcaster_id if scope_valid else None,
                        "broadcastUser": event.data.get("broadcaster_user_name") if scope_valid else None,
                        "broadcastUserName": event.data.get("broadcaster_user_login") if scope_valid else None,
                        "userId": user_id if scope_valid else None,
                        "userType": "twitch" if scope_valid else None,
                        "membershipType": membership,
                        "membershipAction": operation,
                        "isModerator": (operation == "add") if scope_valid and membership == "moderator" else None,
                        "isVip": (operation == "add") if scope_valid and membership == "vip" else None,
                    }
                    login = event.data.get("user_login")
                    name = event.data.get("user_name")
                    if scope_valid:
                        if isinstance(login, str) and re.fullmatch(r"[A-Za-z0-9_]{1,25}", login, flags=re.ASCII):
                            fields["userName"] = login
                        if isinstance(name, str) and 0 < len(name) <= 100:
                            fields["user"] = name
                    action_arguments.update({
                        key: value for key, value in fields.items()
                        if value is not None
                    })
                if event.provider == "twitch" and event.event_type == "channel.chat_settings.update":
                    broadcaster_id = event.data.get("broadcaster_user_id")
                    moderator_id = event.data.get("moderator_user_id")
                    scope_valid = (
                        _is_twitch_user_id(broadcaster_id)
                        and isinstance(event.channel_id, str)
                        and event.channel_id == broadcaster_id
                    )
                    fields = {
                        "chatSettingsUpdated": True,
                        "chatSettingsEventType": "update",
                        "broadcastUserId": broadcaster_id if scope_valid else None,
                        "broadcastUser": event.data.get("broadcaster_user_name") if scope_valid else None,
                        "broadcastUserName": event.data.get("broadcaster_user_login") if scope_valid else None,
                    }
                    if scope_valid and _is_twitch_user_id(moderator_id):
                        fields["moderatorId"] = moderator_id
                        login = event.data.get("moderator_user_login")
                        name = event.data.get("moderator_user_name")
                        if isinstance(login, str) and re.fullmatch(r"[A-Za-z0-9_]{1,25}", login, flags=re.ASCII):
                            fields["moderatorLogin"] = login
                        if isinstance(name, str) and 0 < len(name) <= 100 and not any(ord(c) < 32 or ord(c) == 127 for c in name):
                            fields["moderatorName"] = name
                    for source, target in (
                        ("emote_mode", "emoteMode"),
                        ("follower_mode", "followerMode"),
                        ("slow_mode", "slowMode"),
                        ("subscriber_mode", "subscriberMode"),
                        ("unique_chat_mode", "uniqueChatMode"),
                        ("non_moderator_chat_delay", "nonModeratorChatDelay"),
                    ):
                        value = event.data.get(source)
                        if type(value) is bool:
                            fields[target] = value
                    for source, target in (
                        ("follower_mode_duration", "followerModeDurationMinutes"),
                        ("slow_mode_wait_time", "slowModeWaitTimeSeconds"),
                        ("non_moderator_chat_delay_duration", "nonModeratorChatDelaySeconds"),
                    ):
                        value = event.data.get(source)
                        if type(value) is int and 0 <= value <= 86400:
                            fields[target] = value
                    action_arguments.update({key: value for key, value in fields.items() if value is not None})
                if event.provider == "twitch" and event.event_type in {
                    "channel.shield_mode.begin", "channel.shield_mode.end",
                }:
                    broadcaster_id = event.data.get("broadcaster_user_id")
                    moderator_id = event.data.get("moderator_user_id")
                    scope_valid = (
                        _is_twitch_user_id(broadcaster_id)
                        and isinstance(event.channel_id, str)
                        and event.channel_id == broadcaster_id
                    )
                    shield_started = event.event_type.endswith(".begin")
                    fields = {
                        "broadcastUserId": broadcaster_id if scope_valid else None,
                        "broadcastUser": event.data.get("broadcaster_user_name") if scope_valid else None,
                        "broadcastUserName": event.data.get("broadcaster_user_login") if scope_valid else None,
                        "shieldModeActive": shield_started,
                        "shieldModeAction": event.event_type.rsplit(".", 1)[-1],
                        "shieldModeStarted": shield_started,
                        "shieldModeEnded": not shield_started,
                    }
                    if scope_valid and _is_twitch_user_id(moderator_id):
                        fields["moderatorId"] = moderator_id
                        moderator_login = event.data.get("moderator_user_login")
                        moderator_name = event.data.get("moderator_user_name")
                        if isinstance(moderator_login, str) and re.fullmatch(r"[A-Za-z0-9_]{1,25}", moderator_login, flags=re.ASCII):
                            fields["moderatorLogin"] = moderator_login
                        if isinstance(moderator_name, str) and 0 < len(moderator_name) <= 100:
                            fields["moderatorName"] = moderator_name
                    for source, target in (("started_at", "shieldModeStartedAt"), ("ended_at", "shieldModeEndedAt")):
                        value = event.data.get(source)
                        if isinstance(value, str) and 0 < len(value) <= 64:
                            fields[target] = value
                    action_arguments.update({key: value for key, value in fields.items() if value is not None})
                if event.event_type in {"quote.added", "quote.shown"}:
                    quote = event.data.get("quote")
                    if not isinstance(quote, Mapping):
                        continue
                    action_arguments.update({
                        "quote": quote.get("text", ""),
                        "quoteId": str(quote.get("id", "")),
                        "quoteUserId": quote.get("author_id", ""),
                        "quoteUser": quote.get("author", ""),
                        "quotePlatform": quote.get("platform", ""),
                        "quoteGame": quote.get("game", ""),
                        "quoteTime": quote.get("timestamp", ""),
                    })
                matches.append((action_id, ExecutionContext(arguments=action_arguments)))

        key = event.deduplication_key
        if key is not None and matches:
            # Reserve the complete set atomically. Evict only committed history;
            # never evict a claim while its queue admission is still in flight.
            claimed: list[tuple[str, ExecutionContext]] = []
            with self._seen_lock:
                candidates = [
                    (action_id, context,
                     json.dumps([key, action_id], ensure_ascii=False, separators=(",", ":")))
                    for action_id, context in matches
                ]
                # Multiple enabled definitions can share an action ID in
                # a malformed/stale snapshot. Capacity is per delivery/action
                # identity, not per duplicate definition row.
                new_keys = list(dict.fromkeys(
                    claim_key for _, _, claim_key in candidates
                    if claim_key not in self._seen
                ))
                while len(self._seen) + len(new_keys) > self.max_seen_deliveries:
                    evictable = next((item for item in self._seen if item not in self._inflight), None)
                    if evictable is None:
                        raise RuntimeError("Provider delivery claim capacity is temporarily exhausted.")
                    del self._seen[evictable]
                for action_id, context, claim_key in candidates:
                    if claim_key in self._seen:
                        self._seen.move_to_end(claim_key)
                        continue
                    self._seen[claim_key] = None
                    self._inflight.add(claim_key)
                    claimed.append((action_id, context))
            matches = claimed
        return matches

    def commit_claim(self, event: NormalizedEvent, action_id: str) -> None:
        """Make a successful queue-admission claim eligible for bounded LRU eviction."""
        claim_key = self._claim_key(event, action_id)
        if claim_key is None:
            return
        with self._seen_lock:
            self._inflight.discard(claim_key)
            if claim_key in self._seen:
                self._seen.move_to_end(claim_key)

    @staticmethod
    def _claim_key(event: NormalizedEvent, action_id: str) -> str | None:
        if not isinstance(event, NormalizedEvent) or not isinstance(action_id, str) or not action_id:
            return None
        key = event.deduplication_key
        if key is None:
            return None
        return json.dumps([key, action_id], ensure_ascii=False, separators=(",", ":"))

    def release_claim(self, event: NormalizedEvent, action_id: str) -> None:
        """Release one delivery/action claim when queue admission did not succeed."""
        claim_key = self._claim_key(event, action_id)
        if claim_key is None:
            return
        with self._seen_lock:
            self._inflight.discard(claim_key)
            self._seen.pop(claim_key, None)
