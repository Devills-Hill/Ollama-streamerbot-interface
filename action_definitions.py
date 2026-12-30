"""Versioned, validated native action definitions with atomic persistence.

Definitions describe workflows only. This module never executes actions or grants
permissions; execution is owned by a separate runtime service.
"""
from __future__ import annotations

import json
import hashlib
import errno
import hmac
import math
import os
import re
import tempfile
import threading
from pathlib import Path
from typing import Any

ACTION_STORE_SCHEMA_VERSION = 1
MAX_ACTIONS = 2000
MAX_ACTION_STORE_BACKUP_BYTES = 40 * 1024 * 1024
MAX_ACTION_STORE_FILE_BYTES = 64 * 1024 * 1024
MAX_ACTION_GROUP_PACKAGE_BYTES = 2 * 1024 * 1024
MAX_TRIGGERS_PER_ACTION = 64
MAX_SUBACTIONS_PER_ACTION = 500
MAX_NESTING_DEPTH = 12
_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9:_-]{0,127}$")
_NAME_MAX = 160
_ALLOWED_TRIGGER_TYPES = {
    "chat.message", "chat.command", "stream.online", "stream.offline",
    "channel.follow", "channel.subscription.pay_it_forward", "channel.subscription.gift_subscription", "channel.subscription.gift_bomb", "sub_counter.rollover", "channel.subscription", "channel.raid", "channel.chat.notification", "channel.chat.message_moderation", "channel.cheer", "channel.hype_train", "channel.poll", "channel.prediction", "channel.goal", "channel.charity", "channel.update", "channel.stream_marker", "channel.shoutout", "channel.guest_star", "channel.shared_chat", "channel.chat_settings", "channel.moderator", "channel.vip", "channel.shield_mode", "channel.suspicious_user", "channel.unban_request", "channel.warning", "channel.chat.clear", "channel.chat.message_delete", "twitch.automod.message.hold", "twitch.automod.message.update",
    "channel.reward_redemption", "channel.reward_redemption_update", "channel.ad_break.begin", "channel.ban", "channel.unban", "quote.added", "quote.shown", "custom.event", "global.variable.changed", "global.variable.created", "global.variable.updated", "global.variable.deleted", "user.global.variable.updated", "timer.interval", "file.tail", "file.folder.changed", "file.folder.created", "file.folder.deleted", "file.folder.renamed", "manual",
    "obs.connected", "obs.disconnected", "obs.streaming.started", "obs.streaming.stopped", "obs.recording.started", "obs.recording.stopped", "obs.scene.changed", "obs.event", "obs.vendor_event",
}
_ALLOWED_SUBACTION_TYPES = {
    "core.text.transform", "core.text.replace", "core.text.split", "core.text.join", "core.text.contains", "core.text.length", "core.text.slice", "core.text.starts-with", "core.text.ends-with", "core.text.pad",     "chat.send", "chat.reply", "moderation.timeout", "moderation.ban", "moderation.unban", "delay", "action.run", "variable.set",
    "variable.increment", "argument.set", "random.number", "core.arguments.get-argument", "core.arguments.get-or-default", "core.arguments.to-variable", "core.arguments.get-or-empty", "core.arguments.copy-or-default", "core.variables.get-or-default", "core.arguments.get-type", "core.arguments.exists", "core.arguments.copy-argument", "core.arguments.clear-arguments", "core.variables.get", "core.variables.get-type", "core.variables.exists", "core.variables.copy", "core.variables.delete", "core.json.object-keys", "core.json.object-from-entries", "core.json.object-values", "core.json.object-size", "core.json.object-has-key", "core.json.object-merge", "core.json.object-defaults", "core.json.object-rename", "core.json.object-pick", "core.json.object-omit", "core.json.object-entries", "core.json.get-path", "core.json.array-append", "core.json.set-path", "core.json.delete-path", "core.json.array-insert", "core.json.array-replace", "core.json.array-remove", "core.json.array-concat", "core.json.array-slice", "core.json.array-reverse", "core.json.array-flatten", "core.json.array-sort", "core.json.array-filter", "core.json.array-unique", "core.json.array-contains", "core.json.array-count", "core.json.array-index-of", "core.variables.toggle", "core.arguments.set-argument",
    "core.arguments.delete-argument", "core.variables.set", "core.variables.to-argument", "core.variables.increment", "core.variables.decrement", "core.variables.multiply", "core.variables.divide", "core.variables.modulo", "core.variables.absolute", "core.variables.power", "core.variables.round", "core.variables.truncate", "core.variables.floor", "core.variables.ceiling", "core.variables.clamp", "core.variables.minimum", "core.variables.maximum", "core.variables.random", "core.variables.increase-percentage", "core.variables.decrease-percentage", "core.variables.percentage-of", "core.variables.negate", "core.variables.square-root",
    "core.variables.clear", "log.write", "file.exists", "folder.exists", "file.read_lines", "file.read_random_line", "file.read_line", "file.write", "queue.pause", "queue.resume", "queue.clear", "queue.set_blocking_state", "group", "condition", "flow.stop", "logic.break", "logic.while", "logic.loop-break", "logic.loop-continue", "comment", "logic.switch", "logic.case", "logic.default", "input.get", "global.get", "global.set", "global.delete", "global.clear_non_persisted", "global.clear_non_persisted_user", "action.get_state", "action.set_state", "action.get_group_state", "action.set_group_state", "action.set_subaction_state", "action.set_subaction_weight", "action.set_trigger_state", "action.set_timer_state", "action.set_file_tail_state", "signal.send", "signal.wait", "event.custom", "quote.add", "quote.delete", "quote.get", "quote.count", "twitch.user.profile", "twitch.channel.info", "twitch.channel.goals", "twitch.charity.campaign.get", "twitch.channel.schedule", "twitch.channel.set_title", "twitch.channel.set_branded_content", "twitch.channel.set_content_classification_labels", "twitch.channel.set_category", "twitch.channel.set_tags", "twitch.channel.set_language", "twitch.chat.clear", "twitch.chat.message.delete", "twitch.chat.slow_mode.set", "twitch.chat.follower_mode.set", "twitch.chat.subscriber_mode.set", "twitch.shield_mode.set", "twitch.chat.emote_mode.set", "twitch.chat.unique_chat_mode.set", "twitch.chat.non_moderator_delay.set", "twitch.chat.color.set", "twitch.moderation.blocked_term.add", "twitch.moderation.blocked_term.remove", "twitch.moderation.automod_settings.set", "twitch.moderation.automod_message.manage", "twitch.chat.pin.get", "twitch.chat.pin", "twitch.chat.pin_duration.update", "twitch.chat.unpin", "twitch.chat.announcement.send", "twitch.clip.create", "twitch.stream_marker.create", "twitch.shoutout.create", "twitch.raid.create", "twitch.raid.cancel", "twitch.poll.create", "twitch.poll.end", "twitch.prediction.create", "twitch.prediction.resolve", "twitch.prediction.cancel", "twitch.channel.viewer_count", "twitch.channel.subscriber_count", "twitch.channel.follower_count", "twitch.channel.latest_follower", "twitch.channel.recent_followers", "twitch.channel.recent_subscribers", "twitch.channel.follow_age", "twitch.channel_points.rewards.get", "twitch.channel_points.redemptions.get", "twitch.channel_points.reward.update", "twitch.channel_points.reward.create", "twitch.channel_points.reward.delete", "twitch.channel_points.redemption.update", "twitch.channel_points.redemption.reconcile", "points.definition.create", "points.definition.get", "points.definition.reset", "points.get", "points.check", "points.award", "points.award_group", "points.spend", "points.set", "points.update", "points.reset", "points.delete", "points.transfer", "points.user_multiplier.get", "points.user_multiplier.set", "points.group_multiplier.get", "points.group_multiplier.set", "points.group_multiplier.remove", "points.leaderboard", "membership.group.list", "membership.group.create", "membership.group.rename", "membership.group.delete", "membership.group.add_member", "membership.group.remove_member", "membership.group.contains", "membership.group.clear", "sub_counter.get", "sub_counter.set", "sub_counter.increment",
}
_ALLOWED_ACTION_OPTIONS = {"enabled", "concurrent", "always_run", "exclude_from_history", "offline_safe", "random_weight", "queue"}
_ALLOWED_TRIGGER_FIELDS = {"id", "type", "enabled", "config"}
_ALLOWED_STEP_FIELDS = {"id", "type", "enabled", "name", "config", "children", "else_children", "weight"}


def _bounded_text(value: Any, label: str, maximum: int, *, allow_empty: bool = False) -> str:
    if not isinstance(value, str) or len(value) > maximum or (not allow_empty and not value.strip()):
        raise ValueError(f"{label} must be {'empty or ' if allow_empty else ''}text no longer than {maximum} characters.")
    return value.strip()


def _validate_id(value: Any, label: str) -> str:
    if not isinstance(value, str) or not _ID_RE.fullmatch(value):
        raise ValueError(f"{label} must be a stable identifier of 1-128 safe characters.")
    return value


def _validate_json_object(value: Any, label: str, *, max_bytes: int = 16_384) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ValueError(f"{label} must be an object.")
    try:
        encoded = json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
        encoded_size = len(encoded.encode("utf-8"))
    except (TypeError, ValueError, UnicodeError, RecursionError) as exc:
        raise ValueError(f"{label} must contain JSON-compatible values.") from exc
    if encoded_size > max_bytes:
        raise ValueError(f"{label} exceeds the supported size.")
    return json.loads(encoded)


def _validate_steps(value: Any, *, depth: int = 0, count: list[int] | None = None, ids: set[str] | None = None, parent_kind: str | None = None) -> list[dict[str, Any]]:
    if depth > MAX_NESTING_DEPTH:
        raise ValueError("Sub-action nesting exceeds the supported depth.")
    if count is None:
        count = [0]
    if ids is None:
        ids = set()
    if not isinstance(value, list):
        raise ValueError("Sub-actions must be an ordered list.")
    result: list[dict[str, Any]] = []
    for raw in value:
        count[0] += 1
        if count[0] > MAX_SUBACTIONS_PER_ACTION:
            raise ValueError("An action cannot contain more than 500 sub-actions.")
        if not isinstance(raw, dict) or set(raw) - _ALLOWED_STEP_FIELDS:
            raise ValueError("A sub-action contains unsupported fields.")
        step_id = _validate_id(raw.get("id"), "Sub-action id")
        normalized_step_id = step_id.casefold()
        if normalized_step_id in ids:
            raise ValueError("Sub-action ids must be unique within an action (case-insensitive).")
        ids.add(normalized_step_id)
        kind = raw.get("type")
        if not isinstance(kind, str) or kind not in _ALLOWED_SUBACTION_TYPES:
            raise ValueError("Unsupported sub-action type.")
        if kind in {"logic.case", "logic.default"} and parent_kind != "logic.switch":
            raise ValueError("Switch branches are only valid directly inside a Switch.")
        enabled = raw.get("enabled", True)
        if not isinstance(enabled, bool):
            raise ValueError("Sub-action enabled must be a boolean.")
        config = _validate_json_object(raw.get("config", {}), "Sub-action config")
        weight = raw.get("weight", 1)
        if isinstance(weight, bool) or not isinstance(weight, int) or not 1 <= weight <= 1_000_000:
            raise ValueError("Sub-action weight must be an integer from 1 to 1000000.")
        step = {"id": step_id, "type": kind, "enabled": enabled,
                "name": _bounded_text(raw.get("name", kind), "Sub-action name", _NAME_MAX),
                "config": config, "weight": weight}
        if kind in {"sub_counter.get", "sub_counter.set"}:
            channel_id = config.get("channel_id")
            if channel_id is not None:
                channel_id = _bounded_text(channel_id, "Sub-counter channel ID", 128)
            variable_name = config.get("variable_name", "subCounter")
            variable_name = _bounded_text(variable_name, "Sub-counter output variable", 64)
            if kind == "sub_counter.get" and "count" in config:
                raise ValueError("Sub-counter get does not accept a count.")
            if kind == "sub_counter.set":
                count = config.get("count")
                if isinstance(count, bool) or not isinstance(count, (int, str)):
                    raise ValueError("Sub-counter set requires an integer or variable expression.")
                if isinstance(count, int) and not 0 <= count <= 2_147_483_647:
                    raise ValueError("Sub-counter count is outside the supported range.")
                if isinstance(count, str) and (not count.strip() or len(count) > 128):
                    raise ValueError("Sub-counter count expression is invalid.")
            if set(config) - {"channel_id", "variable_name", "count"}:
                raise ValueError("Sub-counter action contains unsupported configuration fields.")
            config["variable_name"] = variable_name
            if channel_id is not None:
                config["channel_id"] = channel_id
            if kind == "sub_counter.set":
                config["count"] = count
        if kind == "twitch.charity.campaign.get":
            allowed = {"broadcaster_id", "variable_name"}
            if set(config) - allowed:
                raise ValueError("Twitch charity campaign lookup contains unsupported configuration fields.")
            broadcaster_id = config.get("broadcaster_id")
            if broadcaster_id is not None:
                broadcaster_id = _bounded_text(broadcaster_id, "Twitch charity broadcaster ID", 32)
                if not re.fullmatch(r"[0-9]{1,32}", broadcaster_id, flags=re.ASCII):
                    raise ValueError("Twitch charity broadcaster ID must contain 1 to 32 decimal digits.")
                config["broadcaster_id"] = broadcaster_id
            config["variable_name"] = _bounded_text(
                config.get("variable_name", "twitchCharityCampaign"),
                "Twitch charity campaign output variable", 64,
            )
        if kind == "membership.group.list":
            if config:
                raise ValueError("Membership group list does not accept configuration.")
        if kind == "membership.group.create":
            name = _bounded_text(config.get("name"), "Membership group name", 80)
            if set(config) != {"name"}:
                raise ValueError("Membership group create contains unsupported configuration fields.")
            config["name"] = name
        if kind in {"membership.group.rename", "membership.group.delete"}:
            group_id = _bounded_text(config.get("group_id"), "Membership group ID", 64)
            if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", group_id):
                raise ValueError("Membership group ID must be a stable URL-safe identifier.")
            expected = {"group_id", "name"} if kind == "membership.group.rename" else {"group_id"}
            if set(config) != expected:
                raise ValueError("Membership group operation contains unsupported configuration fields.")
            config["group_id"] = group_id
            if kind == "membership.group.rename":
                config["name"] = _bounded_text(config.get("name"), "Membership group name", 80)
        if kind in {"membership.group.add_member", "membership.group.remove_member"}:
            group_id = _bounded_text(config.get("group_id"), "Membership group ID", 64)
            if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", group_id):
                raise ValueError("Membership group ID must be a stable URL-safe identifier.")
            if set(config) != {"group_id"}:
                raise ValueError("Membership member operation accepts only a group ID; member identity comes from the verified triggering user.")
            config["group_id"] = group_id
        if kind == "membership.group.clear":
            group_id = _bounded_text(config.get("group_id"), "Membership group ID", 64)
            if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", group_id):
                raise ValueError("Membership group ID must be a stable URL-safe identifier.")
            if config.get("confirmation") != "CLEAR GROUP MEMBERS":
                raise ValueError("Clearing a membership group requires explicit confirmation.")
            if set(config) != {"group_id", "confirmation"}:
                raise ValueError("Membership group clear contains unsupported configuration fields.")
            config.update({"group_id": group_id, "confirmation": "CLEAR GROUP MEMBERS"})
        if kind == "input.get":
            prompt = _bounded_text(config.get("prompt"), "Get Input prompt", 500)
            input_type = config.get("input_type")
            variable_name = _bounded_text(config.get("variable_name"), "Get Input output variable", 64)
            success_variable = _bounded_text(config.get("success_variable", "inputSuccess"), "Get Input success variable", 64)
            timeout_seconds = config.get("timeout_seconds", 30)
            required = config.get("required", True)
            placeholder = config.get("placeholder", "")
            if not isinstance(input_type, str) or input_type not in {"text", "number", "boolean", "choice"}:
                raise ValueError("Get Input type must be text, number, boolean or choice.")
            if variable_name == success_variable:
                raise ValueError("Get Input value and success variables must be different.")
            if isinstance(timeout_seconds, bool) or not isinstance(timeout_seconds, int) or not 1 <= timeout_seconds <= 60:
                raise ValueError("Get Input timeout must be from 1 to 60 seconds.")
            if not isinstance(required, bool):
                raise ValueError("Get Input required must be boolean.")
            placeholder = _bounded_text(placeholder, "Get Input placeholder", 120, allow_empty=True)
            choices = config.get("choices", [])
            if input_type == "choice":
                if (not isinstance(choices, list) or not 1 <= len(choices) <= 20
                        or any(not isinstance(choice, str) or not choice.strip() or len(choice) > 100 for choice in choices)
                        or len(set(choices)) != len(choices)):
                    raise ValueError("Choice input requires 1 to 20 unique options of at most 100 characters.")
                config["choices"] = [choice.strip() for choice in choices]
            elif choices:
                raise ValueError("Choices are only supported for choice input.")
            if set(config) - {"prompt", "input_type", "variable_name", "success_variable", "timeout_seconds", "required", "placeholder", "choices"}:
                raise ValueError("Get Input contains unsupported configuration fields.")
            config.update({"prompt": prompt, "variable_name": variable_name,
                           "success_variable": success_variable, "timeout_seconds": timeout_seconds,
                           "required": required, "placeholder": placeholder})
            if input_type != "choice":
                config.pop("choices", None)
        if kind == "logic.switch":
            source, name = config.get("source"), config.get("name")
            if (not isinstance(source, str) or source not in {"variable", "argument"}
                    or not isinstance(name, str) or not name.strip() or name != name.strip() or len(name) > 64):
                raise ValueError("Switch requires a variable or argument name.")
            if set(config) != {"source", "name"}:
                raise ValueError("Switch contains unsupported configuration fields.")
        if kind == "logic.case":
            if set(config) != {"value"} or isinstance(config.get("value"), (dict, list)):
                raise ValueError("Switch case requires one JSON scalar value.")
            _validate_json_object({"value": config["value"]}, "Switch case value")
        if kind == "logic.default" and config:
            raise ValueError("Switch default branch does not accept configuration fields.")
        if kind == "logic.while":
            source, name, operator = config.get("source"), config.get("name"), config.get("operator")
            if (not isinstance(source, str) or source not in {"variable", "argument"}
                    or not isinstance(name, str) or not name.strip() or len(name) > 64):
                raise ValueError("While requires a variable or argument name.")
            if (not isinstance(operator, str)
                    or operator not in {"equals", "not_equals", "less_than", "greater_than"}
                    or "value" not in config):
                raise ValueError("While comparison is unsupported or missing a value.")
            maximum = config.get("max_iterations", 100)
            if isinstance(maximum, bool) or not isinstance(maximum, int) or not 1 <= maximum <= 1000:
                raise ValueError("While maximum iterations must be from 1 to 1000.")
            if not isinstance(config.get("ignore_case", False), bool):
                raise ValueError("While ignore_case must be boolean.")
            if set(config) - {"source", "name", "operator", "value", "max_iterations", "ignore_case"}:
                raise ValueError("While contains unsupported configuration fields.")
        if kind in {"flow.stop", "logic.break", "logic.loop-break", "logic.loop-continue"} and config:
            raise ValueError("Stop-flow does not accept configuration fields.")
        if kind == "comment":
            text = config.get("text")
            if not isinstance(text, str) or len(text) > 2000:
                raise ValueError("Comment requires text of at most 2000 characters.")
            if set(config) - {"text", "color"}:
                raise ValueError("Comment contains unsupported configuration fields.")
            color = config.get("color")
            if color is not None and (
                not isinstance(color, str)
                or re.fullmatch(r"#[0-9A-Fa-f]{6}", color) is None
            ):
                raise ValueError("Comment color must be a six-digit hexadecimal color.")
        if kind == "log.write":
            message = config.get("message")
            level = config.get("level", "info")
            if not isinstance(message, str) or not message.strip() or len(message) > 2000:
                raise ValueError("Log write requires a non-empty message of at most 2000 characters.")
            if not isinstance(level, str) or level not in {"verbose", "debug", "info", "warning", "error"}:
                raise ValueError("Log level must be verbose, debug, info, warning or error.")
            if set(config) - {"message", "level"}:
                raise ValueError("Log write contains unsupported configuration fields.")
        if kind == "chat.reply":
            message = config.get("message")
            if not isinstance(message, str) or not message.strip() or len(message) > 500:
                raise ValueError("Chat reply requires a non-empty message of at most 500 characters.")
            bot = config.get("bot", True)
            fallback = config.get("allow_sender_fallback", False)
            if not isinstance(bot, bool) or not isinstance(fallback, bool):
                raise ValueError("Chat sender and fallback selections must be booleans.")
            platform = config.get("platform", "twitch")
            if not isinstance(platform, str) or platform.casefold() != "twitch":
                raise ValueError("Native threaded replies are currently supported only on Twitch.")
            config.update({"platform": "twitch", "bot": bot, "allow_sender_fallback": fallback})
            unsupported = sorted(set(config) - {"message", "platform", "bot", "allow_sender_fallback"})
            if unsupported:
                raise ValueError(f"Chat reply contains unsupported configuration fields: {unsupported!r}.")
        if kind == "moderation.ban":
            reason = config.get("reason", "")
            if not isinstance(reason, str) or len(reason) > 500:
                raise ValueError("Ban reason must be text no longer than 500 characters.")
            if config.get("operator_confirmed") is not True:
                raise ValueError("Permanent ban requires explicit operator confirmation in the action definition.")
            if set(config) - {"reason", "operator_confirmed"}:
                raise ValueError("Ban contains unsupported configuration fields.")
        if kind == "moderation.unban" and config:
            raise ValueError("Unban does not accept configuration fields; its target comes from the triggering event.")
        if kind == "moderation.timeout":
            duration = config.get("duration_seconds")
            if isinstance(duration, bool) or not isinstance(duration, int) or not 1 <= duration <= 1_209_600:
                raise ValueError("Moderation timeout duration must be between 1 second and 14 days.")
            reason = config.get("reason", "")
            if not isinstance(reason, str) or len(reason) > 500:
                raise ValueError("Moderation timeout reason must be text no longer than 500 characters.")
            if set(config) - {"duration_seconds", "reason"}:
                raise ValueError("Moderation timeout contains unsupported configuration fields.")
        if kind == "chat.send":
            message = config.get("message")
            if not isinstance(message, str) or not message.strip() or len(message) > 1000:
                raise ValueError("Chat send requires a non-empty message of at most 1000 characters.")
            platform = config.get("platform", "twitch")
            if not isinstance(platform, str) or platform.casefold() not in {"twitch", "youtube", "kick"}:
                raise ValueError("Chat send platform is unsupported.")
            if platform.casefold() == "twitch" and len(message) > 500:
                raise ValueError("Twitch chat messages cannot exceed 500 characters.")
            bot = config.get("bot", True)
            fallback = config.get("allow_sender_fallback", False)
            if not isinstance(bot, bool) or not isinstance(fallback, bool):
                raise ValueError("Chat sender and fallback selections must be booleans.")
            config.update({"bot": bot, "allow_sender_fallback": fallback})
            if set(config) - {"message", "platform", "bot", "allow_sender_fallback"}:
                raise ValueError("Chat send contains unsupported configuration fields.")
        if kind in {"queue.pause", "queue.resume", "queue.clear"}:
            queue_id = config.get("queue_id", "default")
            if not isinstance(queue_id, str) or not re.fullmatch(r"(?:all|[A-Za-z0-9._-]{1,64})", queue_id):
                raise ValueError("Queue control requires a valid queue ID or all.")
            config["queue_id"] = queue_id
            if kind == "queue.pause":
                clear_pending = config.get("clear_pending", False)
                if not isinstance(clear_pending, bool):
                    raise ValueError("Queue pause clear_pending must be a boolean.")
                config["clear_pending"] = clear_pending
                allowed_queue_fields = {"queue_id", "clear_pending"}
            else:
                allowed_queue_fields = {"queue_id"}
            if set(config) - allowed_queue_fields:
                raise ValueError("Queue control contains unsupported configuration fields.")
        if kind == "queue.set_blocking_state":
            queue_id = config.get("queue_id", "default")
            if not isinstance(queue_id, str) or not re.fullmatch(r"[A-Za-z0-9._-]{1,64}", queue_id):
                raise ValueError("Queue blocking control requires an existing queue ID.")
            state = config.get("state", "Enabled")
            if not isinstance(state, str) or state not in {"Enabled", "Disabled", "Toggle"}:
                raise ValueError("Queue blocking state must be Enabled, Disabled or Toggle.")
            if set(config) - {"queue_id", "state"}:
                raise ValueError("Queue blocking control contains unsupported configuration fields.")
            config.update({"queue_id": queue_id, "state": state})
        if kind in {"file.exists", "folder.exists"}:
            path = config.get("path")
            if (not isinstance(path, str) or not path.strip() or len(path) > 512
                    or any(ord(char) < 32 or ord(char) == 127 for char in path)):
                raise ValueError("File and folder checks require a bounded relative path.")
            normalized_path = path.strip().replace("\\", "/")
            if (normalized_path.startswith("/") or re.match(r"^[A-Za-z]:", normalized_path)
                    or any(part in {"", ".", ".."} for part in normalized_path.split("/"))):
                raise ValueError("File and folder paths must stay inside the action-files directory.")
            variable_name = config.get("variable_name", "fileExists" if kind == "file.exists" else "folderExists")
            variable_name = _bounded_text(variable_name, "File result variable name", 64)
            if set(config) - {"path", "variable_name"}:
                raise ValueError("File and folder checks contain unsupported configuration fields.")
            config["path"] = normalized_path
            config["variable_name"] = variable_name
        if kind in {"file.read_lines", "file.read_random_line", "file.read_line", "file.write"}:
            path = config.get("path")
            if (not isinstance(path, str) or not path.strip() or len(path) > 512
                    or any(ord(char) < 32 or ord(char) == 127 for char in path)):
                raise ValueError("File operations require a bounded relative path.")
            normalized_path = path.strip().replace("\\", "/")
            if (normalized_path.startswith("/") or re.match(r"^[A-Za-z]:", normalized_path)
                    or any(part in {"", ".", ".."} for part in normalized_path.split("/"))):
                raise ValueError("File paths must stay inside the action-files directory.")
            allowed = {"path"}
            if kind in {"file.read_lines", "file.read_random_line", "file.read_line"}:
                variable = _bounded_text(config.get("variable_name", "fileLines" if kind == "file.read_lines" else "line" if kind == "file.read_line" else "fileLine"), "File result variable name", 64)
                suffix_budget = 4 if kind == "file.read_lines" else 8 if kind == "file.read_random_line" else 0
                if len(variable) > 64 - suffix_budget:
                    raise ValueError("File result variable name is too long for indexed outputs.")
                config["variable_name"] = variable
                allowed.add("variable_name")
                parse_variables = config.get("parse_variables", False)
                auto_type = config.get("auto_type", False)
                if not isinstance(parse_variables, bool) or not isinstance(auto_type, bool):
                    raise ValueError("File parsing and auto-typing options must be boolean.")
                config["parse_variables"] = parse_variables
                config["auto_type"] = auto_type
                allowed.update({"parse_variables", "auto_type"})
                if kind == "file.read_line":
                    line_number = config.get("line_number", 1)
                    if isinstance(line_number, bool) or not isinstance(line_number, int) or not 1 <= line_number <= 100000:
                        raise ValueError("File line number must be from 1 to 100000.")
                    found_variable = _bounded_text(
                        config.get("file_found_variable", "fileFound"),
                        "File found result variable", 64,
                    )
                    if found_variable == variable:
                        raise ValueError("File result and file-found variables must be distinct.")
                    config["line_number"] = line_number
                    config["file_found_variable"] = found_variable
                    allowed.update({"line_number", "file_found_variable"})
                if kind == "file.read_lines":
                    found_variable = _bounded_text(
                        config.get("file_found_variable", "fileFound"),
                        "File found result variable", 64,
                    )
                    count_variable = _bounded_text(
                        config.get("line_count_variable", "lineCount"),
                        "File line-count result variable", 64,
                    )
                    if found_variable == count_variable or found_variable == variable or count_variable == variable:
                        raise ValueError("File result metadata variables must be distinct.")
                    config["file_found_variable"] = found_variable
                    config["line_count_variable"] = count_variable
                    allowed.update({"file_found_variable", "line_count_variable"})
                if kind == "file.read_random_line":
                    count = config.get("count", 1)
                    if isinstance(count, bool) or not isinstance(count, int) or not 1 <= count <= 100:
                        raise ValueError("Random line count must be from 1 to 100.")
                    indices_variable = _bounded_text(config.get("indices_variable", "fileLineIndices"), "Random line indices variable", 64)
                    found_variable = _bounded_text(config.get("file_found_variable", "fileFound"), "File found result variable", 64)
                    if len({variable, indices_variable, found_variable}) != 3:
                        raise ValueError("Random-line result variables must be distinct.")
                    config.update({"count": count, "indices_variable": indices_variable, "file_found_variable": found_variable})
                    allowed.update({"count", "indices_variable", "file_found_variable"})
            else:
                content = config.get("content")
                append = config.get("append", False)
                interpolate = config.get("interpolate", True)
                if (not isinstance(content, str) or len(content.encode("utf-8")) > 1_000_000
                        or not isinstance(append, bool) or not isinstance(interpolate, bool)):
                    raise ValueError("File write content must be bounded UTF-8 text; append and interpolate must be boolean.")
                config["interpolate"] = interpolate
                allowed.update({"content", "append", "interpolate"})
            if set(config) - allowed:
                raise ValueError("File operation contains unsupported configuration fields.")
            config["path"] = normalized_path
        if kind == "twitch.channel_points.rewards.get":
            if set(config) - {"manageable_only", "variable_name"}:
                raise ValueError("Invalid custom reward lookup fields.")
            if "manageable_only" in config and not isinstance(config["manageable_only"], bool):
                raise ValueError("manageable_only must be a boolean.")
            if "variable_name" in config and (not isinstance(config["variable_name"], str) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,63}", config["variable_name"])):
                raise ValueError("Invalid custom reward output variable.")
        if kind == "twitch.channel_points.redemptions.get":
            if set(config) - {"reward_id", "redemption_id", "status", "first", "after", "variable_name"}:
                raise ValueError("Invalid redemption lookup fields.")
            reward_id = config.get("reward_id")
            redemption_id = config.get("redemption_id")
            status = config.get("status")
            first = config.get("first", 50)
            after = config.get("after")
            variable_name = config.get("variable_name", "twitchRedemptions")
            if (not isinstance(reward_id, str)
                    or not re.fullmatch(r"(?:[0-9]{1,64}|[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[1-8][0-9a-fA-F]{3}-[89abAB][0-9a-fA-F]{3}-[0-9a-fA-F]{12})", reward_id, flags=re.ASCII)
                    or (redemption_id is not None and (
                        not isinstance(redemption_id, str)
                        or not re.fullmatch(r"[!-~]{1,64}", redemption_id, flags=re.ASCII)))
                    or (status is not None and (not isinstance(status, str)
                        or status not in {"UNFULFILLED", "FULFILLED", "CANCELED"}))
                    or type(first) is not int or not 1 <= first <= 50
                    or (after is not None and (not isinstance(after, str) or not after or len(after) > 512
                        or any(ord(ch) < 33 or ord(ch) > 126 for ch in after)))
                    or not isinstance(variable_name, str)
                    or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,63}", variable_name)):
                raise ValueError("Redemption lookup requires a valid reward, optional exact ID/status, page size and output variable.")
            if redemption_id is not None:
                config["redemption_id"] = redemption_id.strip()
            if status is not None:
                config["status"] = status
            elif redemption_id is None:
                config["status"] = "UNFULFILLED"
            config.update({"first": first, "variable_name": variable_name})
        if kind == "twitch.channel_points.redemption.reconcile":
            if set(config) != {"reward_id", "redemption_id", "status"}:
                raise ValueError("Redemption reconciliation requires reward_id, redemption_id and status.")
            for key in ("reward_id", "redemption_id"):
                value = config.get(key)
                valid = (
                    re.fullmatch(r"(?:[0-9]{1,64}|[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[1-8][0-9a-fA-F]{3}-[89abAB][0-9a-fA-F]{3}-[0-9a-fA-F]{12})", value, flags=re.ASCII)
                    if key == "reward_id" else re.fullmatch(r"[!-~]{1,64}", value, flags=re.ASCII)
                ) if isinstance(value, str) else None
                if valid is None:
                    raise ValueError("Redemption reconciliation requires valid exact Twitch identities.")
                config[key] = value.strip()
            if config.get("status") not in ("FULFILLED", "CANCELED"):
                raise ValueError("Redemption reconciliation status must be FULFILLED or CANCELED.")
        if kind == "twitch.channel_points.reward.update":
            if (set(config) != {"reward_id", "updates"}
                    or not isinstance(config.get("reward_id"), str)
                    or not re.fullmatch(r"(?:[0-9]{1,64}|[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[1-8][0-9a-fA-F]{3}-[89abAB][0-9a-fA-F]{3}-[0-9a-fA-F]{12})", config["reward_id"], flags=re.ASCII)
                    or not isinstance(config.get("updates"), dict) or not config["updates"]):
                raise ValueError("Reward update requires reward_id and a non-empty updates object.")
        if kind == "twitch.channel_points.reward.delete":
            reward_id = config.get("reward_id")
            if (set(config) != {"reward_id"} or not isinstance(reward_id, str)
                    or not re.fullmatch(r"(?:[0-9]{1,64}|[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[1-8][0-9a-fA-F]{3}-[89abAB][0-9a-fA-F]{3}-[0-9a-fA-F]{12})", reward_id, flags=re.ASCII)):
                raise ValueError("Reward deletion requires one valid reward_id.")
            config["reward_id"] = reward_id.strip()
        if kind == "twitch.channel_points.reward.create":
            reward = config.get("reward")
            allowed_reward_fields = {"title", "cost", "prompt", "background_color", "is_enabled",
                "is_user_input_required", "is_max_per_stream_enabled", "max_per_stream",
                "is_max_per_user_per_stream_enabled", "max_per_user_per_stream",
                "is_global_cooldown_enabled", "global_cooldown_seconds"}
            if (set(config) - {"reward", "variable_name"} or not isinstance(reward, dict)
                    or set(reward) - allowed_reward_fields
                    or not isinstance(reward.get("title"), str) or not reward["title"].strip()
                    or len(reward["title"]) > 45
                    or any(ord(ch) < 32 or ord(ch) == 127 for ch in reward["title"])
                    or type(reward.get("cost")) is not int or not 1 <= reward["cost"] <= 1_000_000_000):
                raise ValueError("Reward creation requires a valid title, cost and supported reward fields.")
            if ("prompt" in reward and (not isinstance(reward["prompt"], str) or len(reward["prompt"]) > 200
                    or any(ord(ch) < 32 or ord(ch) == 127 for ch in reward["prompt"]))):
                raise ValueError("Reward prompt must be bounded plain text.")
            if ("background_color" in reward and (not isinstance(reward["background_color"], str)
                    or not re.fullmatch(r"#[0-9A-Fa-f]{6}", reward["background_color"]))):
                raise ValueError("Reward background_color must be a six-digit hex color.")
            for key in ("is_enabled", "is_user_input_required", "is_max_per_stream_enabled",
                        "is_max_per_user_per_stream_enabled", "is_global_cooldown_enabled"):
                if key in reward and type(reward[key]) is not bool:
                    raise ValueError(f"Reward {key} must be boolean.")
            for key in ("max_per_stream", "max_per_user_per_stream", "global_cooldown_seconds"):
                if key in reward and (type(reward[key]) is not int or not 0 <= reward[key] <= 31_536_000):
                    raise ValueError(f"Reward {key} must be a non-negative integer.")
            variable_name = config.get("variable_name", "twitchCustomReward")
            if not isinstance(variable_name, str) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,63}", variable_name):
                raise ValueError("Invalid custom reward output variable.")
            config["variable_name"] = variable_name
        if kind == "twitch.channel_points.redemption.update":
            if (set(config) != {"reward_id", "redemption_id", "status"}
                    or not isinstance(config.get("reward_id"), str)
                    or not re.fullmatch(r"(?:[0-9]{1,64}|[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[1-8][0-9a-fA-F]{3}-[89abAB][0-9a-fA-F]{3}-[0-9a-fA-F]{12})", config["reward_id"], flags=re.ASCII)
                    or not isinstance(config.get("redemption_id"), str)
                    or not re.fullmatch(r"[!-~]{1,64}", config["redemption_id"], flags=re.ASCII)
                    or config.get("status") not in ("FULFILLED", "CANCELED")):
                raise ValueError("Redemption update requires valid reward/redemption IDs and a terminal status.")
        if kind == "twitch.user.profile":
            login = config.get("login")
            user_id = config.get("user_id")
            if (bool(login) == bool(user_id)
                    or (login is not None and (not isinstance(login, str) or not login.strip() or len(login) > 64))
                    or (user_id is not None and (not isinstance(user_id, str) or not user_id.strip() or len(user_id) > 256))):
                raise ValueError("Twitch user profile requires exactly one bounded login or user ID.")
            variable_name = _bounded_text(config.get("variable_name", "twitchUser"), "Twitch profile output variable", 48)
            if set(config) - {"login", "user_id", "variable_name"}:
                raise ValueError("Twitch user profile contains unsupported configuration fields.")
            if login is not None: config["login"] = login.strip()
            if user_id is not None: config["user_id"] = user_id.strip()
            config["variable_name"] = variable_name
        if kind == "twitch.channel.viewer_count":
            broadcaster_id = config.get("broadcaster_id")
            if broadcaster_id is not None:
                broadcaster_id = _bounded_text(broadcaster_id, "Twitch broadcaster ID", 32)
                if re.fullmatch(r"[0-9]{1,32}", broadcaster_id) is None:
                    raise ValueError("Twitch broadcaster ID must be numeric.")
            variable_name = _bounded_text(config.get("variable_name", "twitchViewer"), "Twitch viewer-count output variable", 48)
            if set(config) - {"broadcaster_id", "variable_name"}:
                raise ValueError("Twitch viewer-count lookup contains unsupported configuration fields.")
            if broadcaster_id is not None:
                config["broadcaster_id"] = broadcaster_id
            config["variable_name"] = variable_name
        if kind == "twitch.channel.subscriber_count":
            broadcaster_id = config.get("broadcaster_id")
            if broadcaster_id is not None:
                broadcaster_id = _bounded_text(broadcaster_id, "Twitch broadcaster ID", 32)
                if re.fullmatch(r"[0-9]{1,32}", broadcaster_id) is None:
                    raise ValueError("Twitch broadcaster ID must be numeric.")
            variable_name = _bounded_text(config.get("variable_name", "twitchSubscribers"), "Twitch subscriber-count output variable", 48)
            if set(config) - {"broadcaster_id", "variable_name"}:
                raise ValueError("Twitch subscriber-count lookup contains unsupported configuration fields.")
            if broadcaster_id is not None:
                config["broadcaster_id"] = broadcaster_id
            config["variable_name"] = variable_name
        if kind == "twitch.channel.follower_count":
            broadcaster_id = config.get("broadcaster_id")
            if broadcaster_id is not None:
                broadcaster_id = _bounded_text(broadcaster_id, "Twitch broadcaster ID", 32)
                if re.fullmatch(r"[0-9]{1,32}", broadcaster_id) is None:
                    raise ValueError("Twitch broadcaster ID must be numeric.")
            variable_name = _bounded_text(config.get("variable_name", "twitchFollowers"), "Twitch follower-count output variable", 48)
            if set(config) - {"broadcaster_id", "variable_name"}:
                raise ValueError("Twitch follower-count lookup contains unsupported configuration fields.")
            if broadcaster_id is not None:
                config["broadcaster_id"] = broadcaster_id
            config["variable_name"] = variable_name
        if kind == "twitch.channel.latest_follower":
            broadcaster_id = config.get("broadcaster_id")
            if broadcaster_id is not None:
                broadcaster_id = _bounded_text(broadcaster_id, "Twitch broadcaster ID", 32)
                if re.fullmatch(r"[0-9]{1,32}", broadcaster_id) is None:
                    raise ValueError("Twitch broadcaster ID must be numeric.")
            variable_name = _bounded_text(config.get("variable_name", "twitchLatestFollower"), "Twitch latest-follower output variable", 48)
            if set(config) - {"broadcaster_id", "variable_name"}:
                raise ValueError("Twitch latest-follower lookup contains unsupported configuration fields.")
            if broadcaster_id is not None:
                config["broadcaster_id"] = broadcaster_id
            config["variable_name"] = variable_name
        if kind in {"twitch.channel.recent_followers", "twitch.channel.recent_subscribers"}:
            broadcaster_id = config.get("broadcaster_id")
            if broadcaster_id is not None:
                broadcaster_id = _bounded_text(broadcaster_id, "Twitch broadcaster ID", 32)
                if re.fullmatch(r"[0-9]{1,32}", broadcaster_id) is None:
                    raise ValueError("Twitch broadcaster ID must be numeric.")
            first = config.get("first", 20)
            if isinstance(first, str) and first.isdecimal():
                first = int(first)
            if type(first) is not int or not 1 <= first <= 100:
                raise ValueError("Twitch lookup page size must be from 1 to 100.")
            after = config.get("after")
            if after is not None:
                after = _bounded_text(after, "Twitch pagination cursor", 512)
                if any(ord(char) < 33 or ord(char) > 126 for char in after):
                    raise ValueError("Twitch pagination cursor contains unsupported characters.")
            variable_name = _bounded_text(
                config.get("variable_name", "twitchRecentFollowers" if kind.endswith("followers") else "twitchRecentSubscribers"),
                "Twitch lookup output variable", 48,
            )
            if set(config) - {"broadcaster_id", "first", "after", "variable_name"}:
                raise ValueError("Twitch recent lookup contains unsupported configuration fields.")
            if broadcaster_id is not None:
                config["broadcaster_id"] = broadcaster_id
            config["first"] = first
            if after is not None:
                config["after"] = after
            config["variable_name"] = variable_name
        if kind == "twitch.channel.follow_age":
            broadcaster_id = config.get("broadcaster_id")
            if broadcaster_id is not None:
                broadcaster_id = _bounded_text(broadcaster_id, "Twitch broadcaster ID", 32)
                if re.fullmatch(r"[0-9]{1,32}", broadcaster_id) is None:
                    raise ValueError("Twitch broadcaster ID must be numeric.")
            target_source = config.get("target_source", "invoking_user")
            if not isinstance(target_source, str) or target_source not in {"invoking_user", "input_token", "variable"}:
                raise ValueError("Twitch follow-age target source is invalid.")
            target_variable = _bounded_text(config.get("target_variable", "targetUser"), "Twitch follow-age target variable", 64)
            variable_name = _bounded_text(config.get("variable_name", "followAge"), "Twitch follow-age output variable", 48)
            if set(config) - {"broadcaster_id", "target_source", "target_variable", "variable_name"}:
                raise ValueError("Twitch follow-age lookup contains unsupported configuration fields.")
            if broadcaster_id is not None:
                config["broadcaster_id"] = broadcaster_id
            config["target_source"] = target_source
            config["target_variable"] = target_variable
            config["variable_name"] = variable_name
        if kind == "twitch.channel.info":
            broadcaster_id = config.get("broadcaster_id")
            if broadcaster_id is not None:
                broadcaster_id = _bounded_text(broadcaster_id, "Twitch broadcaster ID", 32)
                if re.fullmatch(r"[0-9]{1,32}", broadcaster_id) is None:
                    raise ValueError("Twitch broadcaster ID must be numeric.")
            variable_name = _bounded_text(config.get("variable_name", "twitchChannel"), "Twitch channel output variable", 48)
            if set(config) - {"broadcaster_id", "variable_name"}:
                raise ValueError("Twitch channel information contains unsupported configuration fields.")
            if broadcaster_id is not None:
                config["broadcaster_id"] = broadcaster_id
            config["variable_name"] = variable_name



        if kind == "twitch.channel.schedule":
            broadcaster_id = config.get("broadcaster_id")
            if broadcaster_id is not None:
                broadcaster_id = _bounded_text(broadcaster_id, "Twitch broadcaster ID", 32)
                if re.fullmatch(r"[0-9]{1,32}", broadcaster_id) is None:
                    raise ValueError("Twitch broadcaster ID must be numeric.")
            cursor = config.get("cursor")
            if cursor is not None:
                cursor = _bounded_text(cursor, "Twitch schedule pagination cursor", 512)
                if not cursor.isascii() or any(ord(ch) < 33 or ord(ch) > 126 for ch in cursor):
                    raise ValueError("Twitch schedule cursor must contain printable non-space ASCII characters.")
            variable_name = _bounded_text(config.get("variable_name", "twitchSchedule"), "Twitch schedule output variable", 48)
            if set(config) - {"broadcaster_id", "cursor", "variable_name"}:
                raise ValueError("Twitch stream schedule contains unsupported configuration fields.")
            if broadcaster_id is not None:
                config["broadcaster_id"] = broadcaster_id
            if cursor is not None:
                config["cursor"] = cursor
            config["variable_name"] = variable_name

        if kind == "twitch.chat.pin.get":
            if set(config) - {"variable_name"}:
                raise ValueError("Twitch pinned-message read contains unsupported configuration fields.")
            variable_name = _bounded_text(config.get("variable_name", "twitchPinnedMessage"), "Twitch pinned-message output variable", 64)
            if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", variable_name) is None:
                raise ValueError("Twitch pinned-message output variable must be a valid variable name.")
            config["variable_name"] = variable_name

        if kind in {"twitch.chat.pin", "twitch.chat.pin_duration.update", "twitch.chat.unpin"}:
            raw_message_id = config.get("message_id")
            if (not isinstance(raw_message_id, str) or not raw_message_id
                    or len(raw_message_id) > 256
                    or any(ord(ch) < 33 or ord(ch) == 127
                           or 0xD800 <= ord(ch) <= 0xDFFF for ch in raw_message_id)):
                raise ValueError("Twitch pinned chat message ID must not contain whitespace or control characters.")
            message_id = _bounded_text(raw_message_id, "Twitch pinned chat message ID", 256)
            variable_name = _bounded_text(config.get("variable_name", "twitchPinnedMessage"), "Twitch pinned-message output variable", 64)
            if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", variable_name) is None:
                raise ValueError("Twitch pinned-message output variable must be a valid variable name.")
            if any(ord(ch) < 33 or ord(ch) == 127 for ch in message_id):
                raise ValueError("Twitch message ID contains invalid characters.")
            duration = config.get("duration_seconds")
            if kind == "twitch.chat.unpin":
                if duration is not None or set(config) - {"message_id", "variable_name"}:
                    raise ValueError("Twitch unpin accepts only a message_id and optional output variable.")
            else:
                if duration is not None and (isinstance(duration, bool) or not isinstance(duration, int) or not 30 <= duration <= 1800):
                    raise ValueError("Twitch pinned-message duration must be between 30 and 1800 seconds.")
                if set(config) - {"message_id", "duration_seconds", "variable_name"}:
                    raise ValueError("Twitch pinned-message action contains unsupported fields.")
            config["message_id"] = message_id
            config["variable_name"] = variable_name
            if kind != "twitch.chat.unpin":
                config["duration_seconds"] = duration

        if kind == "twitch.shoutout.create":
            user_id = _bounded_text(config.get("user_id"), "Twitch shoutout target user ID", 32)
            if re.fullmatch(r"[0-9]{1,32}", user_id) is None:
                raise ValueError("Twitch shoutout target user ID must be numeric.")
            if set(config) != {"user_id"}:
                raise ValueError("Twitch shoutout accepts only a target user ID.")
            config["user_id"] = user_id

        if kind == "twitch.chat.message.delete":
            message_id = _bounded_text(config.get("message_id"), "Twitch chat message ID", 256)
            if any(ord(char) < 33 or ord(char) == 127 for char in message_id):
                raise ValueError("Twitch chat message ID must not contain whitespace or control characters.")
            if set(config) != {"message_id"}:
                raise ValueError("Twitch chat deletion accepts only a message ID.")
            config["message_id"] = message_id

        if kind == "twitch.chat.follower_mode.set":
            enabled = config.get("enabled")
            duration = config.get("duration", 0)
            if not isinstance(enabled, bool):
                raise ValueError("Twitch follower mode enabled must be a boolean.")
            if isinstance(duration, bool) or not isinstance(duration, int) or not 0 <= duration <= 129600:
                raise ValueError("Twitch follower mode duration must be an integer from 0 to 129600 minutes.")
            if set(config) - {"enabled", "duration"}:
                raise ValueError("Twitch follower mode contains unsupported configuration fields.")
            config.update({"enabled": enabled, "duration": duration})

        if kind in {"twitch.chat.subscriber_mode.set", "twitch.shield_mode.set"}:
            if not isinstance(config.get("enabled"), bool):
                raise ValueError("Twitch mode enabled must be a boolean.")
            if set(config) != {"enabled"}:
                raise ValueError("Twitch mode accepts only the enabled flag.")
            config["enabled"] = config["enabled"]

        if kind in {"twitch.chat.emote_mode.set", "twitch.chat.unique_chat_mode.set"}:
            if not isinstance(config.get("enabled"), bool) or set(config) != {"enabled"}:
                raise ValueError("Twitch emote/unique chat mode accepts only a boolean enabled flag.")

        if kind == "twitch.chat.color.set":
            color = config.get("color")
            allowed_colors = {"blue", "blue_violet", "cadet_blue", "chocolate", "coral", "dodger_blue",
                              "firebrick", "golden_rod", "green", "hot_pink", "orange_red", "red",
                              "sea_green", "spring_green", "yellow_green"}
            if not isinstance(color, str) or color not in allowed_colors or set(config) != {"color"}:
                raise ValueError("Twitch chat color must be one supported named color.")
            config["color"] = color

        if kind == "twitch.chat.non_moderator_delay.set":
            enabled = config.get("enabled")
            duration = config.get("duration", 2)
            if not isinstance(enabled, bool):
                raise ValueError("Twitch non-moderator delay enabled must be a boolean.")
            if isinstance(duration, bool) or not isinstance(duration, int) or duration not in {2, 4, 6}:
                raise ValueError("Twitch non-moderator delay must be 2, 4 or 6 seconds.")
            if set(config) - {"enabled", "duration"}:
                raise ValueError("Twitch non-moderator delay contains unsupported configuration fields.")
            config.update({"enabled": enabled, "duration": duration})

        if kind in {"twitch.moderation.blocked_term.add", "twitch.moderation.blocked_term.remove"}:
            field = "term" if kind.endswith(".add") else "term_id"
            value = _bounded_text(config.get(field), "Twitch blocked term" if field == "term" else "Twitch blocked-term ID", 500)
            if (any(ord(ch) < 32 or ord(ch) == 127 for ch in value)
                    or re.search(r"\\[nrt]", value, flags=re.IGNORECASE)):
                raise ValueError("Twitch blocked-term values must not contain control characters or escaped control sequences.")
            if set(config) != {field}:
                raise ValueError("Twitch blocked-term actions accept only their required value.")
            config[field] = value

        if kind == "twitch.moderation.automod_message.manage":
            message_id = _bounded_text(config.get("message_id"), "Twitch AutoMod message ID", 256)
            decision = config.get("decision")
            if not isinstance(decision, str) or decision not in {"ALLOW", "DENY"} or set(config) != {"message_id", "decision"}:
                raise ValueError("Twitch AutoMod message management requires a message ID and ALLOW or DENY decision.")
            if any(ord(ch) < 33 or ord(ch) == 127 for ch in message_id):
                raise ValueError("Twitch AutoMod message ID contains invalid characters.")
            config.update({"message_id": message_id, "decision": decision})

        if kind == "twitch.moderation.automod_settings.set":
            settings = config.get("settings")
            categories = {"disability", "aggression", "sexuality_sex_or_gender", "misogyny",
                          "bullying", "swearing", "race_ethnicity_or_religion", "sex_based_terms"}
            if not isinstance(settings, dict) or set(config) != {"settings"}:
                raise ValueError("Twitch AutoMod settings require one settings object.")
            keys = set(settings)
            if keys != {"overall_level"} and keys != categories:
                raise ValueError("AutoMod settings require overall_level alone or all eight category levels.")
            if any(isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= 4
                   for value in settings.values()):
                raise ValueError("Twitch AutoMod levels must be integers from 0 to 4.")
            config["settings"] = dict(settings)

        if kind == "twitch.chat.slow_mode.set":
            enabled = config.get("enabled")
            wait_time = config.get("wait_time", 30)
            if not isinstance(enabled, bool):
                raise ValueError("Twitch slow mode enabled must be a boolean.")
            if isinstance(wait_time, bool) or not isinstance(wait_time, int) or not 3 <= wait_time <= 120:
                raise ValueError("Twitch slow mode wait time must be an integer from 3 to 120 seconds.")
            if set(config) - {"enabled", "wait_time"}:
                raise ValueError("Twitch slow mode contains unsupported configuration fields.")
            config.update({"enabled": enabled, "wait_time": wait_time})

        if kind == "twitch.chat.clear":
            if config.get("confirm") is not True or set(config) != {"confirm"}:
                raise ValueError("Twitch chat clearing requires confirm=true and no other configuration fields.")
            config["confirm"] = True

        if kind == "twitch.chat.announcement.send":
            message = _bounded_text(config.get("message"), "Twitch announcement message", 500)
            color = config.get("color", "primary")
            if not isinstance(color, str) or color not in {"primary", "blue", "green", "orange", "purple"}:
                raise ValueError("Twitch announcement color is invalid.")
            if (any(ord(ch) < 32 or ord(ch) == 127 for ch in message)
                    or re.search(r"\\[nrt]", message, flags=re.IGNORECASE)):
                raise ValueError("Twitch announcement message must not contain control characters or escaped control sequences.")
            if set(config) - {"message", "color"}:
                raise ValueError("Twitch announcement contains unsupported configuration fields.")
            config["message"] = message
            config["color"] = color

        if kind == "twitch.stream_marker.create":
            bid=config.get("broadcaster_id")
            if bid is not None:
                bid=_bounded_text(bid,"Twitch broadcaster ID",32)
                if re.fullmatch(r"[0-9]{1,32}",bid) is None: raise ValueError("Twitch broadcaster ID must be numeric.")
            description=_bounded_text(config.get("description",""),"Twitch marker description",140,allow_empty=True)
            if any(ord(ch)<32 or ord(ch)==127 for ch in description): raise ValueError("Twitch marker description must not contain control characters.")
            if set(config)-{"broadcaster_id","description"}: raise ValueError("Twitch marker creation contains unsupported configuration fields.")
            if bid is not None: config["broadcaster_id"]=bid
            config["description"]=description
        if kind == "twitch.clip.create":
            bid=config.get("broadcaster_id")
            if bid is not None:
                bid=_bounded_text(bid,"Twitch broadcaster ID",32)
                if re.fullmatch(r"[0-9]{1,32}",bid) is None: raise ValueError("Twitch broadcaster ID must be numeric.")
            delay=config.get("has_delay",False)
            if not isinstance(delay,bool): raise ValueError("Twitch clip delay must be a boolean.")
            if set(config)-{"broadcaster_id","has_delay"}: raise ValueError("Twitch clip creation contains unsupported configuration fields.")
            if bid is not None: config["broadcaster_id"]=bid
            config["has_delay"]=delay
        if kind == "twitch.channel.set_category":
            bid=config.get("broadcaster_id")
            if bid is not None:
                bid=_bounded_text(bid,"Twitch broadcaster ID",32)
                if re.fullmatch(r"[0-9]{1,32}",bid) is None: raise ValueError("Twitch broadcaster ID must be numeric.")
            game=_bounded_text(config.get("game"),"Twitch category name or game ID",100)
            if any(ord(ch)<32 or ord(ch)==127 for ch in game): raise ValueError("Twitch category must not contain control characters.")
            if set(config)-{"broadcaster_id","game"}: raise ValueError("Twitch category update contains unsupported configuration fields.")
            if bid is not None: config["broadcaster_id"]=bid
            config["game"]=game

        if kind == "twitch.channel.set_language":
            bid=config.get("broadcaster_id")
            if bid is not None:
                bid=_bounded_text(bid,"Twitch broadcaster ID",32)
                if re.fullmatch(r"[0-9]{1,32}",bid) is None: raise ValueError("Twitch broadcaster ID must be numeric.")
            raw_language=config.get("language")
            language=_bounded_text(raw_language,"Twitch broadcaster language",3)
            if raw_language != language or re.fullmatch(r"[a-z]{2,3}",language) is None: raise ValueError("Twitch language must be a 2-3 letter lowercase code.")
            if set(config)-{"broadcaster_id","language"}: raise ValueError("Twitch language update contains unsupported configuration fields.")
            if bid is not None: config["broadcaster_id"]=bid
            config["language"]=language

        if kind == "twitch.channel.set_tags":
            bid=config.get("broadcaster_id")
            if bid is not None:
                bid=_bounded_text(bid,"Twitch broadcaster ID",32)
                if re.fullmatch(r"[0-9]{1,32}",bid) is None: raise ValueError("Twitch broadcaster ID must be numeric.")
            tags=config.get("tags")
            if not isinstance(tags, list) or len(tags) > 10:
                raise ValueError("Twitch channel tags require a list of 0 to 10 values.")
            if any(not isinstance(tag,str) or not tag.strip() or len(tag.strip())>25
                   or any(ord(ch)<32 or ord(ch)==127 or 0xD800<=ord(ch)<=0xDFFF for ch in tag)
                   or "\\" in tag
                   for tag in tags):
                raise ValueError("Each Twitch channel tag must be 1 to 25 characters without control characters.")
            normalized=[tag.strip() for tag in tags]
            if len({tag.casefold() for tag in normalized})!=len(normalized):
                raise ValueError("Duplicate Twitch channel tags are not allowed.")
            if set(config)-{"broadcaster_id","tags"}: raise ValueError("Twitch channel tag update contains unsupported configuration fields.")
            if bid is not None: config["broadcaster_id"]=bid
            config["tags"]=normalized
        if kind == "twitch.channel.set_branded_content":
            bid=config.get("broadcaster_id")
            if bid is not None:
                bid=_bounded_text(bid,"Twitch broadcaster ID",32)
                if re.fullmatch(r"[0-9]{1,32}",bid) is None: raise ValueError("Twitch broadcaster ID must be numeric.")
            if type(config.get("enabled")) is not bool: raise ValueError("Branded-content disclosure requires an explicit boolean enabled value.")
            if set(config)-{"broadcaster_id","enabled"}: raise ValueError("Branded-content update contains unsupported configuration fields.")
            if bid is not None: config["broadcaster_id"]=bid
        if kind == "twitch.channel.set_content_classification_labels":
            bid = config.get("broadcaster_id")
            if bid is not None:
                bid = _bounded_text(bid, "Twitch broadcaster ID", 32)
                if re.fullmatch(r"[0-9]{1,32}", bid) is None:
                    raise ValueError("Twitch broadcaster ID must be numeric.")
            labels = config.get("labels")
            allowed = {"DrugsIntoxication", "SexualThemes", "ViolentGraphic", "Gambling", "MatureGame", "Profanity"}
            if not isinstance(labels, dict) or len(labels) > len(allowed):
                raise ValueError("Content-classification labels must be an object containing supported label states.")
            if any(key not in allowed or type(value) is not bool for key, value in labels.items()):
                raise ValueError("Content-classification labels require supported IDs and boolean states.")
            if set(config) - {"broadcaster_id", "labels"}:
                raise ValueError("Content-classification update contains unsupported configuration fields.")
            if bid is not None:
                config["broadcaster_id"] = bid
            config["labels"] = labels
        if kind == "twitch.prediction.create":
            title = _bounded_text(config.get("title"), "Twitch prediction title", 45)
            outcomes = config.get("outcomes")
            window = config.get("prediction_window", 300)
            if (not title.strip() or any(ord(ch) < 32 or ord(ch) == 127 or 0xD800 <= ord(ch) <= 0xDFFF for ch in title)):
                raise ValueError("Twitch prediction title must contain 1-45 printable characters.")
            if (not isinstance(outcomes, list) or not 2 <= len(outcomes) <= 10
                    or any(not isinstance(value, str) or not value.strip() or len(value.strip()) > 25
                           or any(ord(ch) < 32 or ord(ch) == 127 or 0xD800 <= ord(ch) <= 0xDFFF for ch in value)
                           for value in outcomes)
                    or len({value.strip().casefold() for value in outcomes}) != len(outcomes)):
                raise ValueError("A Twitch prediction requires 2-10 distinct outcomes of 1-25 printable characters.")
            if isinstance(window, bool) or not isinstance(window, int) or not 30 <= window <= 1800:
                raise ValueError("Twitch prediction window must be from 30 to 1800 seconds.")
            if set(config) - {"title", "outcomes", "prediction_window"}:
                raise ValueError("Twitch prediction creation contains unsupported configuration fields.")
            config.update({"title": title.strip(), "outcomes": [value.strip() for value in outcomes],
                           "prediction_window": window})
        if kind in {"twitch.prediction.resolve", "twitch.prediction.cancel"}:
            prediction_id = _bounded_text(config.get("prediction_id"), "Twitch prediction ID", 128)
            if not prediction_id or any(ord(ch) < 33 or ord(ch) == 127 or 0xD800 <= ord(ch) <= 0xDFFF for ch in prediction_id):
                raise ValueError("A valid Twitch prediction ID is required.")
            if kind == "twitch.prediction.resolve":
                winning_id = _bounded_text(config.get("winning_outcome_id"), "Twitch winning outcome ID", 128)
                if not winning_id or any(ord(ch) < 33 or ord(ch) == 127 or 0xD800 <= ord(ch) <= 0xDFFF for ch in winning_id):
                    raise ValueError("A valid winning outcome ID is required.")
                if set(config) != {"prediction_id", "winning_outcome_id"}:
                    raise ValueError("Twitch prediction resolution requires only prediction and winning outcome IDs.")
                config["winning_outcome_id"] = winning_id
            elif set(config) != {"prediction_id"}:
                raise ValueError("Twitch prediction cancellation requires only a prediction ID.")
            config["prediction_id"] = prediction_id
        if kind == "twitch.poll.end":
            poll_id = _bounded_text(config.get("poll_id"), "Twitch poll ID", 128)
            if not poll_id or any(ord(ch) < 33 or ord(ch) == 127 or 0xD800 <= ord(ch) <= 0xDFFF for ch in poll_id):
                raise ValueError("A valid Twitch poll ID is required.")
            if set(config) != {"poll_id"}:
                raise ValueError("Twitch poll termination requires only a poll ID.")
            config["poll_id"] = poll_id
        if kind == "twitch.poll.create":
            title = _bounded_text(config.get("title"), "Twitch poll title", 60)
            choices = config.get("choices")
            duration = config.get("duration_seconds", 60)
            if (not isinstance(choices, list) or not 2 <= len(choices) <= 5
                    or any(not isinstance(choice, str) or not choice.strip() or len(choice.strip()) > 25
                           or any(ord(ch) < 32 or ord(ch) == 127 or 0xD800 <= ord(ch) <= 0xDFFF for ch in choice) for choice in choices)
                    or len({choice.strip().casefold() for choice in choices}) != len(choices)):
                raise ValueError("A Twitch poll requires 2-5 distinct choices of 1-25 printable characters.")
            if isinstance(duration, bool) or not isinstance(duration, int) or not 15 <= duration <= 1800:
                raise ValueError("Twitch poll duration must be from 15 to 1800 seconds.")
            if set(config) - {"title", "choices", "duration_seconds"}:
                raise ValueError("Twitch poll creation contains unsupported configuration fields.")
            config.update({"title": title, "choices": [choice.strip() for choice in choices],
                           "duration_seconds": duration})
        if kind == "twitch.channel.set_title":
            broadcaster_id = config.get("broadcaster_id")
            if broadcaster_id is not None:
                broadcaster_id = _bounded_text(broadcaster_id, "Twitch broadcaster ID", 32)
                if re.fullmatch(r"[0-9]{1,32}", broadcaster_id) is None:
                    raise ValueError("Twitch broadcaster ID must be numeric.")
            title = _bounded_text(config.get("title"), "Twitch channel title", 140)
            if any(ord(char) < 32 or ord(char) == 127 for char in title):
                raise ValueError("Twitch channel title must not contain control characters.")
            if set(config) - {"broadcaster_id", "title"}:
                raise ValueError("Twitch channel title update contains unsupported configuration fields.")
            if broadcaster_id is not None:
                config["broadcaster_id"] = broadcaster_id
            config["title"] = title
        if kind == "quote.add":
            quote = _bounded_text(config.get("quote"), "Quote text", 4_000)
            if set(config) != {"quote"}:
                raise ValueError("Add Quote contains unsupported configuration fields.")
            config["quote"] = quote
        if kind == "quote.delete":
            quote_id = config.get("quote_id")
            if isinstance(quote_id, bool) or not isinstance(quote_id, int) or not 1 <= quote_id < 2**63 - 1:
                raise ValueError("Delete Quote requires a positive numeric quote ID.")
            if config.get("confirmation") != "DELETE QUOTE":
                raise ValueError("Delete Quote requires the exact DELETE QUOTE confirmation.")
            if set(config) != {"quote_id", "confirmation"}:
                raise ValueError("Delete Quote contains unsupported configuration fields.")
        if kind == "quote.get":
            mode = config.get("mode", "random")
            if mode not in {"random", "specific"}:
                raise ValueError("Get Quote mode must be random or specific.")
            if mode == "specific":
                quote_id = config.get("quote_id")
                if isinstance(quote_id, bool) or not isinstance(quote_id, int) or not 1 <= quote_id < 2**63 - 1:
                    raise ValueError("Specific Get Quote requires a positive numeric quote ID.")
                config["quote_id"] = quote_id
            elif "quote_id" in config:
                raise ValueError("Random Get Quote does not accept a quote ID.")
            if set(config) - {"mode", "quote_id"}:
                raise ValueError("Get Quote contains unsupported configuration fields.")
            config["mode"] = mode
        if kind == "quote.count" and config:
            raise ValueError("Get Quote Count does not accept configuration fields.")
        if kind == "points.definition.create":
            definition_id = _bounded_text(config.get("definition_id"), "Points definition ID", 64)
            name = _bounded_text(config.get("name"), "Points definition name", 128)
            currency = _bounded_text(config.get("currency"), "Points currency", 64)
            starting = config.get("starting_balance", 0)
            if type(starting) is not int or not 0 <= starting <= 2**53 - 1:
                raise ValueError("Points starting balance must be a non-negative integer.")
            if set(config) - {"definition_id", "name", "currency", "starting_balance"}:
                raise ValueError("Points definition contains unsupported fields.")
            config.update({"definition_id": definition_id, "name": name, "currency": currency, "starting_balance": starting})
        if kind == "points.definition.get":
            definition_id = _bounded_text(config.get("definition_id"), "Points definition ID", 64)
            if set(config) != {"definition_id"}: raise ValueError("Get Points Definition contains unsupported fields.")
            config["definition_id"] = definition_id
        if kind == "points.definition.reset":
            definition_id = _bounded_text(config.get("definition_id"), "Points definition ID", 64)
            if config.get("confirm_reset") is not True:
                raise ValueError("Reset Points Definition requires explicit confirmation.")
            if set(config) != {"definition_id", "confirm_reset"}: raise ValueError("Reset Points Definition contains unsupported fields.")
            config["definition_id"] = definition_id
        if kind == "points.user_multiplier.get":
            definition_id = _bounded_text(config.get("definition_id"), "Points definition ID", 64)
            user_id = config.get("user_id")
            if user_id is not None: config["user_id"] = _bounded_text(user_id, "Points user ID", 256)
            if "platform" in config: config["platform"] = _bounded_text(config["platform"], "Points platform", 48)
            config["variable_name"] = _bounded_text(config.get("variable_name", "userMultiplier"), "Multiplier output variable", 64)
            if set(config) - {"definition_id", "user_id", "platform", "variable_name"}:
                raise ValueError("Get User Multiplier contains unsupported fields.")
        if kind == "points.user_multiplier.set":
            config["definition_id"] = _bounded_text(config.get("definition_id"), "Points definition ID", 64)
            user_id = config.get("user_id")
            if user_id is not None: config["user_id"] = _bounded_text(user_id, "Points user ID", 256)
            if "platform" in config: config["platform"] = _bounded_text(config["platform"], "Points platform", 48)
            multiplier = config.get("multiplier")
            if isinstance(multiplier, bool) or not isinstance(multiplier, (int, float, str)) or (isinstance(multiplier, str) and (not multiplier.strip() or len(multiplier) > 128)):
                raise ValueError("User multiplier must be a finite number or variable expression.")
            if isinstance(multiplier, (int, float)) and (not math.isfinite(multiplier) or not 0 <= multiplier <= 1000):
                raise ValueError("User multiplier must be between 0 and 1000.")
            config["multiplier"] = multiplier
            if set(config) - {"definition_id", "user_id", "platform", "multiplier"}:
                raise ValueError("Set User Multiplier contains unsupported fields.")
            config["definition_id"] = definition_id
        if kind in {"points.group_multiplier.get", "points.group_multiplier.set", "points.group_multiplier.remove"}:
            config["definition_id"] = _bounded_text(config.get("definition_id"), "Points definition ID", 64)
            config["group"] = _bounded_text(config.get("group"), "Points group", 128)
            allowed = {"definition_id", "group"}
            if kind == "points.group_multiplier.set":
                multiplier = config.get("multiplier")
                if isinstance(multiplier, bool) or not isinstance(multiplier, (int, float, str)) or (isinstance(multiplier, str) and (not multiplier.strip() or len(multiplier) > 128)):
                    raise ValueError("Group multiplier must be a finite number or variable expression.")
                if isinstance(multiplier, (int, float)) and (not math.isfinite(multiplier) or not 0 <= multiplier <= 1000):
                    raise ValueError("Group multiplier must be between 0 and 1000.")
                config["multiplier"] = multiplier
                allowed.add("multiplier")
            if kind == "points.group_multiplier.get":
                config["variable_name"] = _bounded_text(config.get("variable_name", "groupMultiplier"), "Multiplier output variable", 64)
                allowed.add("variable_name")
            if set(config) - allowed: raise ValueError("Group multiplier operation contains unsupported fields.")
        if kind == "points.leaderboard":
            config["definition_id"] = _bounded_text(config.get("definition_id"), "Points definition ID", 64)
            count = config.get("count", 10); offset = config.get("offset", 0)
            if type(count) is not int or not 1 <= count <= 100 or type(offset) is not int or not 0 <= offset <= 100000:
                raise ValueError("Leaderboard count or offset is outside supported bounds.")
            if "platform" in config: config["platform"] = _bounded_text(config["platform"], "Points platform", 48)
            config.update({"count": count, "offset": offset})
            if set(config) - {"definition_id", "count", "offset", "platform"}: raise ValueError("Leaderboard contains unsupported fields.")
        if kind == "points.award_group":
            definition_id = _bounded_text(config.get("definition_id"), "Points definition ID", 64)
            group_id = _bounded_text(config.get("group_id"), "Membership group ID", 64)
            amount = config.get("amount")
            if isinstance(amount, bool) or not isinstance(amount, (int, str)) or (isinstance(amount, str) and (not amount.strip() or len(amount) > 128)):
                raise ValueError("Group award amount must be an integer or bounded variable expression.")
            if isinstance(amount, int) and not 0 <= amount <= 2**53 - 1:
                raise ValueError("Group award amount is outside the supported range.")
            variable_name = _bounded_text(config.get("variable_name", "pointsAwardedUsers"), "Points output variable", 64)
            if set(config) - {"definition_id", "group_id", "amount", "variable_name"}:
                raise ValueError("Award Points to Group contains unsupported configuration fields.")
            config.update({"definition_id": definition_id, "group_id": group_id, "amount": amount, "variable_name": variable_name})
        if kind in {"points.get", "points.check", "points.award", "points.spend", "points.set", "points.update", "points.reset", "points.delete", "points.transfer"}:
            definition_id = _bounded_text(config.get("definition_id"), "Points definition ID", 64)
            if kind == "points.transfer":
                source_user_id = _bounded_text(config.get("source_user_id"), "Source user ID", 256)
                target_user_id = _bounded_text(config.get("target_user_id"), "Target user ID", 256)
                amount = config.get("amount")
                if isinstance(amount, bool) or not isinstance(amount, (int, str)) or (isinstance(amount, str) and (not amount.strip() or len(amount) > 128)):
                    raise ValueError("Points transfer amount must be an integer or bounded variable expression.")
                if isinstance(amount, int) and not (-(2**53 - 1) <= amount <= 2**53 - 1 if kind == "points.update" else 0 <= amount <= 2**53 - 1):
                    raise ValueError("Points transfer amount is outside the supported range.")
                config.update({"definition_id": definition_id, "source_user_id": source_user_id,
                               "target_user_id": target_user_id, "amount": amount})
                for key in ("source_platform", "target_platform"):
                    if key in config: config[key] = _bounded_text(config[key], key.replace("_", " ").title(), 48)
                variable_name = _bounded_text(config.get("variable_name", "userPoints"), "Points output variable", 64)
                config["variable_name"] = variable_name
                allowed = {"definition_id", "source_user_id", "target_user_id", "amount", "source_platform", "target_platform", "variable_name"}
            else:
                user_id = config.get("user_id")
                if user_id is not None: config["user_id"] = _bounded_text(user_id, "Points user ID", 256)
                if "platform" in config: config["platform"] = _bounded_text(config["platform"], "Points platform", 48)
                variable_name = _bounded_text(config.get("variable_name", "userPoints"), "Points output variable", 64)
                config["variable_name"] = variable_name
                allowed = {"definition_id", "user_id", "platform", "variable_name"}
                if kind not in {"points.get", "points.reset", "points.delete"}:
                    amount = config.get("amount")
                    if isinstance(amount, bool) or not isinstance(amount, (int, str)) or (isinstance(amount, str) and (not amount.strip() or len(amount) > 128)):
                        raise ValueError("Points amount must be an integer or bounded variable expression.")
                    if isinstance(amount, int) and not (-(2**53 - 1) <= amount <= 2**53 - 1 if kind == "points.update" else 0 <= amount <= 2**53 - 1):
                        raise ValueError("Points amount is outside the supported range.")
                    config["amount"] = amount
                    allowed.add("amount")
                if kind in {"points.check", "points.spend"}:
                    break_on_failure = config.get("break_on_failure", True)
                    if not isinstance(break_on_failure, bool):
                        raise ValueError("Points operation break_on_failure must be boolean.")
                    config["break_on_failure"] = break_on_failure
                    allowed.add("break_on_failure")
            if set(config) - allowed:
                raise ValueError("Points operation contains unsupported configuration fields.")
        if kind == "event.custom":
            event_name = _bounded_text(config.get("event_name"), "Custom event name", 128)
            if any(ord(char) < 32 or ord(char) == 127 for char in event_name):
                raise ValueError("Custom event name contains unsupported characters.")
            use_args = config.get("use_args", False)
            if not isinstance(use_args, bool):
                raise ValueError("Custom event Use Args must be a boolean.")
            if set(config) - {"event_name", "use_args"}:
                raise ValueError("Trigger Custom Event contains unsupported fields.")
            config.update({"event_name": event_name, "use_args": use_args})
        if kind in {"signal.send", "signal.wait"}:
            name = _bounded_text(config.get("name"), "Local signal name", 128)
            if any(ord(char) < 32 or ord(char) == 127 for char in name):
                raise ValueError("Local signal name contains unsupported characters.")
            if kind == "signal.send":
                include_arguments = config.get("include_arguments", False)
                arguments = config.get("arguments", {})
                payload = _validate_json_object(arguments, "Local signal arguments", max_bytes=8_192)
                queue_signal = config.get("queue_signal", True)
                if not isinstance(include_arguments, bool) or not isinstance(queue_signal, bool):
                    raise ValueError("Signal argument and queue options must be boolean.")
                if set(config) - {"name", "include_arguments", "arguments", "queue_signal"}:
                    raise ValueError("Send Local Signal contains unsupported configuration fields.")
                config.update({"name": name, "include_arguments": include_arguments,
                               "arguments": payload, "queue_signal": queue_signal})
            else:
                timeout = config.get("timeout_ms", 30_000)
                overwrite = config.get("overwrite_variables", True)
                if isinstance(timeout, bool) or not isinstance(timeout, int) or timeout < 1:
                    raise ValueError("Signal timeout must be a positive number of milliseconds.")
                timeout = min(timeout, 30_000)
                if not isinstance(overwrite, bool):
                    raise ValueError("Signal overwrite option must be boolean.")
                if set(config) - {"name", "timeout_ms", "overwrite_variables"}:
                    raise ValueError("Wait for Local Signal contains unsupported configuration fields.")
                config.update({"name": name, "timeout_ms": timeout, "overwrite_variables": overwrite})
        if kind == "delay":
            ms = config.get("milliseconds")
            random_delay = config.get("random", False)
            if isinstance(ms, bool) or not isinstance(ms, int) or not 0 <= ms <= 3_600_000:
                raise ValueError("Delay milliseconds must be an integer from 0 to 3600000.")
            if not isinstance(random_delay, bool):
                raise ValueError("Random delay must be a boolean.")
            if random_delay:
                upper = config.get("to_milliseconds")
                if isinstance(upper, bool) or not isinstance(upper, int) or not ms <= upper <= 3_600_000:
                    raise ValueError("Random delay upper bound must be an integer between the delay and 3600000 milliseconds.")
            elif "to_milliseconds" in config:
                raise ValueError("Random delay upper bound requires random=true.")
            if set(config) - {"milliseconds", "random", "to_milliseconds"}:
                raise ValueError("Delay contains unsupported configuration fields.")
        if kind == "random.number":
            mode = config.get("mode", "between")
            if not isinstance(mode, str) or mode not in {"between", "float"}:
                raise ValueError("Random number mode must be between or float.")
            if mode == "between":
                low, high = config.get("minimum"), config.get("maximum")
                if (any(isinstance(v, bool) or not isinstance(v, int) for v in (low, high))
                        or low > high or low < -1_000_000_000 or high > 1_000_000_000):
                    raise ValueError("Random number bounds must be ordered integers within the supported range.")
            elif set(config) & {"minimum", "maximum"}:
                raise ValueError("Float random mode does not accept integer bounds.")
            if set(config) - {"mode", "minimum", "maximum", "variable"}:
                raise ValueError("Random number contains unsupported configuration fields.")
        if kind == "variable.set":
            _bounded_text(config.get("name"), "Variable name", 64)
            if "value" not in config:
                raise ValueError("Variable set requires a value.")
            if set(config) != {"name", "value"}:
                raise ValueError("Variable set contains unsupported configuration fields.")
        if kind == "variable.increment":
            _bounded_text(config.get("name"), "Variable name", 64)
            amount = config.get("amount", 1)
            if (isinstance(amount, bool) or not isinstance(amount, (int, float))
                    or (isinstance(amount, float) and not math.isfinite(amount))):
                raise ValueError("Variable increment amount must be a finite number.")
            if set(config) - {"name", "amount"}:
                raise ValueError("Variable increment contains unsupported configuration fields.")
        if kind == "global.get":
            _bounded_text(config.get("name"), "Global variable name", 64)
            _bounded_text(config.get("variable_name"), "Global result variable", 64)
            scope, persisted, create = config.get("scope", "global"), config.get("persisted", True), config.get("create_if_missing", False)
            if not isinstance(scope, str) or scope not in {"global", "user"} or not isinstance(persisted, bool) or not isinstance(create, bool):
                raise ValueError("Global get scope or flags are invalid.")
            if "found_variable" in config:
                _bounded_text(config["found_variable"], "Global found variable", 64)
            if create and "default_value" not in config:
                raise ValueError("Global get default creation requires default_value.")
            if not create and "default_value" in config:
                raise ValueError("Global get default_value requires create_if_missing.")
            if set(config) - {"name", "variable_name", "found_variable", "scope", "persisted", "create_if_missing", "default_value"}:
                raise ValueError("Global get contains unsupported configuration fields.")
            if "default_value" in config:
                _validate_json_object({"value": config["default_value"]}, "Global default value")
        if kind == "global.set":
            _bounded_text(config.get("name"), "Global variable name", 64)
            scope, persisted, mode = config.get("scope", "global"), config.get("persisted", True), config.get("mode", "set")
            if (not isinstance(scope, str) or scope not in {"global", "user"}
                    or not isinstance(persisted, bool) or not isinstance(mode, str)
                    or mode not in {"set", "increment", "decrement"}):
                raise ValueError("Global set scope, persistence or mode is invalid.")
            if mode == "set":
                if "value" not in config:
                    raise ValueError("Global set mode requires a value.")
                _validate_json_object({"value": config["value"]}, "Global value")
            elif "value" in config:
                amount = config["value"]
                if isinstance(amount, bool) or not isinstance(amount, (int, float)) or (isinstance(amount, float) and not math.isfinite(amount)):
                    raise ValueError("Global increment/decrement amount must be finite numeric data.")
            if set(config) - {"name", "scope", "persisted", "mode", "value"}:
                raise ValueError("Global set contains unsupported configuration fields.")
        if kind == "global.delete":
            _bounded_text(config.get("name"), "Global variable name", 64)
            scope, persisted = config.get("scope", "global"), config.get("persisted", True)
            if not isinstance(scope, str) or scope not in {"global", "user"} or not isinstance(persisted, bool):
                raise ValueError("Global delete scope or persistence is invalid.")
            if "found_variable" in config:
                _bounded_text(config["found_variable"], "Global delete found variable", 64)
            if set(config) - {"name", "scope", "persisted", "found_variable"}:
                raise ValueError("Global delete contains unsupported configuration fields.")
        if kind in {"global.clear_non_persisted", "global.clear_non_persisted_user"} and config:
            raise ValueError("Global clear operations do not accept configuration.")
        if kind == "argument.set":
            _bounded_text(config.get("name"), "Argument name", 64)
            if "value" not in config:
                raise ValueError("Argument assignment requires a value.")
            _validate_json_object({"value": config["value"]}, "Argument assignment value")
            if set(config) != {"name", "value"}:
                raise ValueError("Argument assignment contains unsupported configuration fields.")
        if kind == "random.number" and "variable" in config:
            _bounded_text(config["variable"], "Random result variable", 64)
        if kind in {"action.set_subaction_state", "action.set_subaction_weight"}:
            _validate_id(config.get("action_id"), "Parent action id")
            _validate_id(config.get("subaction_id"), "Target sub-action id")
            if kind == "action.set_subaction_state":
                state = config.get("state", "Enabled")
                if not isinstance(state, str) or state not in {"Enabled", "Disabled", "Toggle"}:
                    raise ValueError("Sub-action state must be Enabled, Disabled or Toggle.")
                config["state"] = state
                expected = {"action_id", "subaction_id", "state"}
            else:
                weight = config.get("weight")
                if isinstance(weight, bool) or not isinstance(weight, int) or not 1 <= weight <= 1_000_000:
                    raise ValueError("Sub-action weight must be an integer from 1 to 1000000.")
                expected = {"action_id", "subaction_id", "weight"}
            if set(config) != expected:
                raise ValueError("Sub-action control contains unsupported configuration fields.")
        if kind == "action.set_timer_state":
            _validate_id(config.get("action_id"), "Parent action id")
            _validate_id(config.get("trigger_id"), "Target timer trigger id")
            state = config.get("state", "Enabled")
            if not isinstance(state, str) or state not in {"Enabled", "Disabled", "Toggle"}:
                raise ValueError("Timer state must be Enabled, Disabled or Toggle.")
            config["state"] = state
            if set(config) != {"action_id", "trigger_id", "state"}:
                raise ValueError("Timer state operation contains unsupported configuration fields.")
        if kind in {"action.set_trigger_state", "action.set_file_tail_state"}:
            _validate_id(config.get("action_id"), "Parent action id")
            _validate_id(config.get("trigger_id"), "Target trigger id")
            state = config.get("state", "Enabled")
            if not isinstance(state, str) or state not in {"Enabled", "Disabled", "Toggle"}:
                raise ValueError("Trigger state must be Enabled, Disabled or Toggle.")
            config["state"] = state
            if set(config) != {"action_id", "trigger_id", "state"}:
                raise ValueError("Trigger state operation contains unsupported configuration fields.")
        if kind in {"action.get_state", "action.set_state"}:
            _validate_id(config.get("action_id"), "Target action id")
            if kind == "action.get_state":
                config["variable_name"] = _bounded_text(config.get("variable_name", "actionState"), "Action state variable", 64)
                expected = {"action_id", "variable_name"}
            else:
                state = config.get("state")
                if not isinstance(state, str) or state not in {"Enabled", "Disabled", "Toggle"}:
                    raise ValueError("Action state must be Enabled, Disabled or Toggle.")
                expected = {"action_id", "state"}
            if set(config) != expected:
                raise ValueError("Action state operation contains unsupported configuration fields.")
        if kind in {"action.get_group_state", "action.set_group_state"}:
            config["group"] = _bounded_text(config.get("group"), "Action group", 80)
            if kind == "action.get_group_state":
                names = {
                    "state_variable": _bounded_text(config.get("state_variable", "actionGroupState"), "Action group state variable", 64),
                    "enabled_variable": _bounded_text(config.get("enabled_variable", "actionsEnabled"), "Enabled actions variable", 64),
                    "disabled_variable": _bounded_text(config.get("disabled_variable", "actionsDisabled"), "Disabled actions variable", 64),
                }
                if len(set(names.values())) != 3:
                    raise ValueError("Action group result variables must be distinct.")
                config.update(names)
                expected = {"group", *names}
            else:
                state = config.get("state")
                if not isinstance(state, str) or state not in {"Enabled", "Disabled", "Toggle"}:
                    raise ValueError("Action group state must be Enabled, Disabled or Toggle.")
                expected = {"group", "state"}
            if set(config) != expected:
                raise ValueError("Action group state operation contains unsupported configuration fields.")
        if kind == "action.run":
            _validate_id(config.get("action_id"), "Nested action id")
            if "arguments" in config:
                _validate_json_object(config["arguments"], "Nested action arguments", max_bytes=8_192)
            run_immediately = config.get("run_immediately", True)
            if not isinstance(run_immediately, bool):
                raise ValueError("Run Action Immediately must be a boolean.")
            config["run_immediately"] = run_immediately
            if set(config) - {"action_id", "arguments", "run_immediately"}:
                raise ValueError("Nested action contains unsupported configuration fields.")
        if kind in {"chat.send", "chat.reply"}:
            message = _bounded_text(config.get("message"), "Chat message", 4000)
            platform = config.get("platform", "twitch")
            if not isinstance(platform, str) or platform.casefold() not in {"twitch", "youtube", "kick"}:
                raise ValueError("Chat output platform is unsupported.")
            platform = platform.casefold()
            if platform == "twitch" and len(message) > 500:
                raise ValueError("Twitch chat messages cannot exceed 500 characters.")
            bot = config.get("bot", True)
            fallback = config.get("allow_sender_fallback", False)
            if not isinstance(bot, bool) or not isinstance(fallback, bool):
                raise ValueError("Chat sender and fallback selections must be booleans.")
            config.update({"platform": platform, "bot": bot, "allow_sender_fallback": fallback})
            if kind == "chat.reply" and platform != "twitch":
                raise ValueError("Native threaded replies are currently supported only on Twitch.")
            if set(config) - {"message", "platform", "bot", "allow_sender_fallback"}:
                raise ValueError("Chat sub-action contains unsupported configuration fields.")
        if kind == "group":
            random_selection = config.get("random", False)
            if not isinstance(random_selection, bool):
                raise ValueError("Group random selection must be a boolean.")
            config["random"] = random_selection
            if "children" not in raw:
                raise ValueError("Group sub-actions require an ordered children list.")
            step["children"] = _validate_steps(raw["children"], depth=depth + 1, count=count, ids=ids)
            if "else_children" in raw:
                raise ValueError("Only condition steps may define an else branch.")
        elif kind == "condition":
            source = config.get("source")
            operator = config.get("operator")
            operators = {"equals", "not_equals", "equals_ignore_case", "not_equals_ignore_case",
                         "contains", "contains_ignore_case", "regex_match", "greater_than",
                         "greater_or_equal", "less_than", "less_or_equal", "starts_with",
                         "starts_with_ignore_case", "ends_with", "ends_with_ignore_case",
                         "is_empty", "null_or_empty", "is_not_empty", "exists", "not_exists",
                         "one_of", "not_one_of", "one_of_ignore_case", "not_one_of_ignore_case",
                         "truthy", "falsy"}
            if source == "membership_group":
                if operator not in {"is_member", "is_not_member"}:
                    raise ValueError("Membership group conditions require a membership operator.")
                config["group_id"] = _bounded_text(config.get("group_id"), "Membership group ID", 64)
                expected_fields = {"source", "group_id", "operator"}
            else:
                name = _bounded_text(config.get("name"), "Condition value name", 64)
                if (not isinstance(source, str) or source not in {"variable", "argument"}
                        or not isinstance(operator, str) or operator not in operators):
                    raise ValueError("Condition source or operator is unsupported.")
                config["auto_type"] = config.get("auto_type", True)
                if type(config["auto_type"]) is not bool:
                    raise ValueError("Condition auto_type must be a boolean.")
                expected_fields = {"source", "name", "operator", "auto_type"} | (set() if operator in {"truthy", "falsy", "is_empty", "null_or_empty", "is_not_empty", "exists", "not_exists"} else {"value"})
            if set(config) != expected_fields:
                raise ValueError("Condition contains unsupported or missing configuration fields.")
            if "value" in config:
                _validate_json_object({"value": config["value"]}, "Condition comparison value")
                comparison = config["value"]
                if operator in {"one_of", "not_one_of", "one_of_ignore_case", "not_one_of_ignore_case"}:
                    if not isinstance(comparison, list) or len(comparison) > 100:
                        raise ValueError("Membership conditions require a list of at most 100 JSON scalar values.")
                    if any(isinstance(item, (dict, list)) for item in comparison):
                        raise ValueError("Membership condition values must be JSON scalars.")
                    if operator in {"one_of_ignore_case", "not_one_of_ignore_case"} and any(not isinstance(item, str) for item in comparison):
                        raise ValueError("Case-insensitive membership values must all be text.")
                elif isinstance(comparison, (dict, list)):
                    raise ValueError("Condition comparison value must be a JSON scalar.")
                if operator in {"equals_ignore_case", "not_equals_ignore_case"} and not isinstance(comparison, str):
                    raise ValueError("Case-insensitive equality requires a text comparison value.")
                if operator == "regex_match":
                    if not isinstance(comparison, str) or not comparison or len(comparison) > 256:
                        raise ValueError("Regex Match requires a non-empty pattern of at most 256 characters.")
                    angle_named_groups = re.findall(r"\(\?<([A-Za-z_][A-Za-z0-9_]*)>", comparison)
                    quote_named_groups = re.findall(r"\(\?'([A-Za-z_][A-Za-z0-9_]*)'", comparison)
                    if angle_named_groups and quote_named_groups:
                        raise ValueError("Regex Match cannot mix .NET named capture syntaxes.")
                    if re.search(r"\\[1-9]|\(\?(?:[=!]|<[=!])|\(\?>|\(\?\(", comparison):
                        raise ValueError("Regex construct is outside the supported safe subset.")
                    if re.search(r"\)(?:[*+?]|\{[0-9])", comparison):
                        raise ValueError("Quantified regex groups are not supported.")
                    pattern = re.sub(r"\(\?<([A-Za-z_][A-Za-z0-9_]*)>", r"(?P<\1>", comparison)
                    pattern = re.sub(r"\(\?'([A-Za-z_][A-Za-z0-9_]*)'", r"(?P<\1>", pattern)
                    try:
                        compiled = re.compile(pattern)
                    except re.error as exc:
                        raise ValueError("Regex Match pattern is invalid.") from exc
                    if compiled.groups > 32:
                        raise ValueError("Regex Match supports at most 32 capture groups.")
                if operator in {"contains_ignore_case", "starts_with_ignore_case", "ends_with_ignore_case"} and (not isinstance(comparison, str) or not comparison):
                    raise ValueError("Case-insensitive string conditions require a non-empty text value.")
            if "children" not in raw:
                raise ValueError("Condition sub-actions require an ordered children list.")
            step["children"] = _validate_steps(raw["children"], depth=depth + 1, count=count, ids=ids)
        elif kind == "logic.switch":
            if "children" not in raw or "else_children" in raw:
                raise ValueError("Switch requires an ordered children list of case/default branches.")
            branches = _validate_steps(raw["children"], depth=depth + 1, count=count, ids=ids, parent_kind="logic.switch")
            if not branches or any(branch["type"] not in {"logic.case", "logic.default"} for branch in branches):
                raise ValueError("Switch children must be case or default branches.")
            defaults = [index for index, branch in enumerate(branches) if branch["type"] == "logic.default"]
            if len(defaults) > 1 or (defaults and defaults[0] != len(branches) - 1):
                raise ValueError("Switch may contain one default branch, and it must be last.")
            seen_values = []
            for branch in branches:
                if branch["type"] == "logic.case":
                    value = branch["config"]["value"]
                    if any(type(value) is type(previous) and value == previous for previous in seen_values):
                        raise ValueError("Switch case values must be unique.")
                    seen_values.append(value)
            step["children"] = branches
        elif kind in {"logic.case", "logic.default"}:
            if "children" not in raw or "else_children" in raw:
                raise ValueError("Switch branches require children and do not accept an else branch.")
            step["children"] = _validate_steps(raw["children"], depth=depth + 1, count=count, ids=ids, parent_kind=kind)
        elif kind == "logic.while":
            if "children" not in raw or "else_children" in raw:
                raise ValueError("While requires children and does not accept an else branch.")
            step["children"] = _validate_steps(raw["children"], depth=depth + 1, count=count, ids=ids)
        elif "children" in raw:
            raise ValueError("Only group, condition, while, switch and switch branches may contain children.")
        if kind == "condition" and "else_children" in raw:
            step["else_children"] = _validate_steps(raw["else_children"], depth=depth + 1, count=count, ids=ids)
        elif kind != "condition" and "else_children" in raw:
            raise ValueError("Only condition steps may contain an else branch.")
        result.append(step)
    return result


def _validate_trigger_config(trigger_type: str, value: Any) -> dict[str, Any]:
    config = _validate_json_object(value, "Trigger config")
    common = {"platform", "channel_id", "account_id", "actor_id"}
    if trigger_type in {"channel.subscription.gift_subscription", "channel.subscription.gift_bomb"}:
        gift_trigger_type = trigger_type
        if gift_trigger_type == "channel.subscription.gift_subscription":
            allowed_gift_fields = common | {
                "tier", "recipient_user_id", "recipient_user_login", "recipient_user_name",
                "subscriber_user_id", "subscriber_user_login", "subscriber_user_name",
            }
            if set(config) - allowed_gift_fields:
                raise ValueError("Gift Subscription trigger accepts recipient and tier filters only.")
            config["is_gift"] = True
            config["event_types"] = ["channel.subscribe"]
        else:
            allowed_gift_fields = common | {
                "tier", "gifter_user_id", "gifter_user_login", "gifter_user_name",
                "minimum_gifts", "maximum_gifts",
            }
            if set(config) - allowed_gift_fields:
                raise ValueError("Gift Bomb trigger accepts gifter, tier and gift-count filters only.")
            config["event_types"] = ["channel.subscription.gift"]
            config.setdefault("minimum_gifts", 2)
        trigger_type = "channel.subscription"
    if trigger_type == "chat.message":
        # Accept the earlier draft key and normalize it to the canonical field.
        if "contains" in config:
            if "message_contains" in config:
                raise ValueError("Chat message trigger cannot define both contains and message_contains.")
            config["message_contains"] = config.pop("contains")
        allowed = common | {
            "message_contains", "message_starts_with", "message_ends_with",
            "message_equals", "message_not_contains", "minimum_bits", "maximum_bits",
            "first_message", "required_roles", "excluded_roles", "minimum_length",
            "maximum_length", "minimum_words", "maximum_words",
            "user_id", "user_login", "user_name",
        }
        if set(config) - allowed:
            raise ValueError("Chat message trigger contains unsupported fields.")
        for key, maximum in (("platform", 40), ("channel_id", 256), ("account_id", 256), ("actor_id", 256),
                             ("message_contains", 500), ("message_starts_with", 500),
                             ("message_ends_with", 500), ("message_equals", 500),
                             ("message_not_contains", 500), ("user_id", 32),
                             ("user_login", 25), ("user_name", 25)):
            if key in config:
                config[key] = _bounded_text(config[key], f"Trigger {key}", maximum)
        for key in ("minimum_bits", "maximum_bits", "minimum_length", "maximum_length",
                    "minimum_words", "maximum_words"):
            if key in config:
                value = config[key]
                limit = 2_147_483_647 if key.endswith("_bits") else (4096 if key.endswith("_length") else 2048)
                if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= limit:
                    raise ValueError(f"Chat message {key} must be a non-negative integer no greater than {limit}.")
        for minimum, maximum in (("minimum_bits", "maximum_bits"),
                                 ("minimum_length", "maximum_length"),
                                 ("minimum_words", "maximum_words")):
            if minimum in config and maximum in config and config[minimum] > config[maximum]:
                raise ValueError(f"Chat message {minimum} cannot exceed {maximum}.")
        if "first_message" in config and not isinstance(config["first_message"], bool):
            raise ValueError("Chat message first_message must be a boolean.")
        supported_roles = {"broadcaster", "moderator", "vip", "subscriber", "founder"}
        for key in ("required_roles", "excluded_roles"):
            if key in config:
                roles = config[key]
                if (not isinstance(roles, list) or not roles or len(roles) > len(supported_roles)
                        or any(not isinstance(role, str) or role not in supported_roles for role in roles)
                        or len(set(roles)) != len(roles)):
                    raise ValueError(f"Chat message {key} must contain unique supported roles.")
        return config
    if trigger_type == "chat.command":
        allowed = common | {"command", "commands", "case_sensitive", "required_roles",
                            "excluded_roles", "arguments_contains", "arguments_equals",
                            "arguments_starts_with", "arguments_ends_with",
                            "minimum_arguments", "maximum_arguments", "argument_index",
                            "argument_equals", "named_argument_equals",
                            "named_argument_exists", "named_argument_defaults",
                            "positional_argument_defaults", "user_id", "user_login", "user_name"}
        if set(config) - allowed:
            raise ValueError("Chat command trigger contains unsupported fields.")
        if ("command" in config) == ("commands" in config):
            raise ValueError("Chat command trigger requires exactly one command or commands list.")
        if "command" in config:
            config["command"] = _bounded_text(config["command"], "Trigger command", 128)
            commands = [config["command"]]
        else:
            commands = config["commands"]
            if (not isinstance(commands, list) or not commands or len(commands) > 25
                    or any(not isinstance(item, str)
                           or not re.fullmatch(r"[^A-Za-z0-9_\s]{1,8}[A-Za-z0-9_-]{1,120}", item)
                           for item in commands)
                    or len({item.casefold() for item in commands}) != len(commands)):
                raise ValueError("Chat command commands must be 1–25 unique valid command tokens.")
            config["commands"] = commands
        if any(not re.fullmatch(r"[^A-Za-z0-9_\s]{1,8}[A-Za-z0-9_-]{1,120}", item) for item in commands):
            raise ValueError("Chat command must use a bounded punctuation prefix and command name.")
        if "case_sensitive" in config and not isinstance(config["case_sensitive"], bool):
            raise ValueError("Chat command case_sensitive must be a boolean.")
        config.setdefault("case_sensitive", False)
        supported_roles = {"broadcaster", "moderator", "vip", "subscriber", "founder"}
        for key in ("required_roles", "excluded_roles"):
            if key in config:
                roles = config[key]
                if (not isinstance(roles, list) or not roles or len(roles) > len(supported_roles)
                        or any(not isinstance(role, str) or role not in supported_roles for role in roles)
                        or len(set(roles)) != len(roles)):
                    raise ValueError(f"Chat command {key} must contain unique supported roles.")
        for key in ("arguments_contains", "arguments_equals",
                    "arguments_starts_with", "arguments_ends_with"):
            if key in config:
                config[key] = _bounded_text(config[key], f"Trigger {key}", 500)
        for key in ("minimum_arguments", "maximum_arguments", "argument_index"):
            if key in config:
                value = config[key]
                limit = 99 if key == "argument_index" else 100
                if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= limit:
                    raise ValueError(f"Chat command {key} must be an integer between 0 and {limit}.")
        if ("minimum_arguments" in config and "maximum_arguments" in config
                and config["minimum_arguments"] > config["maximum_arguments"]):
            raise ValueError("Chat command minimum_arguments cannot exceed maximum_arguments.")
        if ("argument_index" in config) != ("argument_equals" in config):
            raise ValueError("Chat command argument_index and argument_equals must be configured together.")
        if "argument_equals" in config:
            config["argument_equals"] = _bounded_text(config["argument_equals"], "Trigger argument_equals", 256)
        if "named_argument_equals" in config:
            named_equals = config["named_argument_equals"]
            if not isinstance(named_equals, dict) or not named_equals or len(named_equals) > 20:
                raise ValueError("Chat command named_argument_equals must be a non-empty object with at most 20 entries.")
            validated_named = {}
            for key, value in named_equals.items():
                if (not isinstance(key, str) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_-]{0,63}", key, flags=re.ASCII)
                        or not isinstance(value, str) or len(value) > 256
                        or any(ord(char) < 32 or ord(char) == 127 for char in value)):
                    raise ValueError("Chat command named_argument_equals contains an invalid key or value.")
                folded_key = key.casefold()
                if folded_key in validated_named:
                    raise ValueError("Chat command named_argument_equals keys must be unique ignoring case.")
                validated_named[folded_key] = value
            config["named_argument_equals"] = validated_named
        if "named_argument_exists" in config:
            required_named = config["named_argument_exists"]
            if (not isinstance(required_named, list) or not required_named or len(required_named) > 20
                    or any(not isinstance(key, str) or not re.fullmatch(
                        r"[A-Za-z_][A-Za-z0-9_-]{0,63}", key, flags=re.ASCII,
                    ) for key in required_named)
                    or len({key.casefold() for key in required_named}) != len(required_named)):
                raise ValueError("Chat command named_argument_exists must contain 1–20 unique valid keys.")
            config["named_argument_exists"] = [key.casefold() for key in required_named]
        if "positional_argument_defaults" in config:
            positional_defaults = config["positional_argument_defaults"]
            if (not isinstance(positional_defaults, list) or len(positional_defaults) > 20
                    or any(not isinstance(value, str) or len(value) > 256
                           or any(ord(char) < 32 or ord(char) == 127 for char in value)
                           or "\\" in value
                           or re.search(r"\\[nrt]", value, flags=re.IGNORECASE)
                           for value in positional_defaults)):
                raise ValueError("Chat command positional_argument_defaults must be a list of at most 20 bounded strings.")
        if "named_argument_defaults" in config:
            defaults = config["named_argument_defaults"]
            if (not isinstance(defaults, dict) or len(defaults) > 20
                    or any(not isinstance(key, str) for key in defaults)
                    or len({key.casefold() for key in defaults}) != len(defaults)):
                raise ValueError("Chat command named_argument_defaults must contain at most 20 unique string keys.")
            validated_defaults = {}
            for key, value in defaults.items():
                if (not isinstance(key, str) or not re.fullmatch(
                    r"[A-Za-z_][A-Za-z0-9_-]{0,63}", key, flags=re.ASCII,
                ) or not isinstance(value, str) or len(value) > 256
                        or any(ord(char) < 32 or ord(char) == 127 for char in value)
                        or "\\" in value
                        or re.search(r"\\[nrt]", value, flags=re.IGNORECASE)):
                    raise ValueError("Chat command named_argument_defaults contains an invalid key or value.")
                folded_key = key.casefold()
                if folded_key in validated_defaults:
                    raise ValueError("Chat command named_argument_defaults keys must be unique ignoring case.")
                validated_defaults[folded_key] = value
            config["named_argument_defaults"] = validated_defaults
        for key, maximum in (
                ("platform", 40), ("channel_id", 256), ("account_id", 256),
                ("actor_id", 256), ("user_id", 32), ("user_login", 25), ("user_name", 25)):
            if key in config:
                config[key] = _bounded_text(config[key], f"Trigger {key}", maximum)
        if "user_id" in config and not re.fullmatch(r"[0-9]{1,32}", config["user_id"], flags=re.ASCII):
            raise ValueError("Chat command user_id must be a numeric Twitch identity.")
        if "user_login" in config:
            config["user_login"] = config["user_login"].casefold()
            if not re.fullmatch(r"[a-z0-9_]{1,25}", config["user_login"], flags=re.ASCII):
                raise ValueError("Chat command user_login is invalid.")
        return config
    if trigger_type in {"stream.online", "stream.offline"}:
        allowed = common | {"stream_id", "stream_type"}
        if set(config) - allowed:
            raise ValueError("Stream lifecycle trigger contains unsupported fields.")
        for key, maximum in (("platform", 40), ("channel_id", 256), ("account_id", 256),
                             ("actor_id", 256), ("stream_id", 128), ("stream_type", 16)):
            if key in config:
                config[key] = _bounded_text(config[key], f"Trigger {key}", maximum)
        if "stream_id" in config and not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", config["stream_id"], flags=re.ASCII):
            raise ValueError("Stream lifecycle stream_id is invalid.")
        if trigger_type == "stream.offline" and "stream_id" in config:
            raise ValueError("Stream-offline events do not include a stream ID filter.")
        if "stream_type" in config and config["stream_type"] not in {"live", "playlist", "watch_party", "premiere", "rerun"}:
            raise ValueError("Stream lifecycle stream_type is unsupported.")
        return config
    if trigger_type == "file.tail":
        if set(config) != {"path"}:
            raise ValueError("File-tail trigger requires only a sandbox-relative path.")
        path = _bounded_text(config.get("path"), "File-tail path", 512)
        normalized = path.replace("\\", "/")
        if normalized.startswith("/") or re.match(r"^[A-Za-z]:", normalized) or any(part in {"", ".", ".."} for part in normalized.split("/")):
            raise ValueError("File-tail path must stay inside the action-files directory.")
        config["path"] = normalized
        return config
    if trigger_type in {"file.folder.changed", "file.folder.created", "file.folder.deleted", "file.folder.renamed"}:
        allowed = {"path", "watcher_name", "filter"}
        if set(config) - allowed:
            raise ValueError("File/folder watcher contains unsupported configuration fields.")
        path = _bounded_text(config.get("path"), "Watcher path", 512)
        normalized = path.strip().replace("\\", "/")
        if normalized.startswith("/") or re.match(r"^[A-Za-z]:", normalized) or any(part in {"", ".", ".."} for part in normalized.split("/")):
            raise ValueError("Watcher path must stay inside the action-files directory.")
        config["path"] = normalized
        config["watcher_name"] = _bounded_text(config.get("watcher_name", "default"), "Watcher name", 80)
        config["filter"] = _bounded_text(config.get("filter", "*"), "Watcher filter", 128)
        if any(ord(ch) < 32 or ord(ch) == 127 for ch in config["filter"]):
            raise ValueError("Watcher filter contains unsupported characters.")
        return config
    if trigger_type == "timer.interval":
        if set(config) != {"interval_seconds"}:
            raise ValueError("Timer trigger requires only interval_seconds.")
        interval = config.get("interval_seconds")
        if isinstance(interval, bool) or not isinstance(interval, int) or not 5 <= interval <= 86400:
            raise ValueError("Timer interval must be an integer from 5 to 86400 seconds.")
        return config
    if trigger_type == "channel.follow":
        allowed = common | {"user_id", "user_login"}
        if set(config) - allowed:
            raise ValueError("Follow trigger config contains unsupported fields.")
        for key, maximum in (("platform", 40), ("channel_id", 256), ("account_id", 256),
                             ("actor_id", 256), ("user_id", 32), ("user_login", 25)):
            if key in config:
                config[key] = _bounded_text(config[key], f"Trigger {key}", maximum)
        if "user_id" in config and not re.fullmatch(r"[0-9]{1,32}", config["user_id"], flags=re.ASCII):
            raise ValueError("Follow user_id must be a Twitch numeric ID.")
        if "user_login" in config and not re.fullmatch(r"[A-Za-z0-9_]{1,25}", config["user_login"], flags=re.ASCII):
            raise ValueError("Follow user_login must be a Twitch login.")
        return config
    if trigger_type == "channel.raid":
        allowed = common | {"minimum_viewers", "maximum_viewers", "source_channel_id",
                            "source_channel_login", "target_channel_id", "target_channel_login"}
        if set(config) - allowed:
            raise ValueError("Raid trigger config contains unsupported fields.")
        for key, maximum in (("platform", 40), ("channel_id", 256), ("account_id", 256), ("actor_id", 256),
                             ("source_channel_id", 32), ("source_channel_login", 25),
                             ("target_channel_id", 32), ("target_channel_login", 25)):
            if key in config:
                config[key] = _bounded_text(config[key], f"Trigger {key}", maximum)
        for key in ("source_channel_id", "target_channel_id"):
            if key in config and not re.fullmatch(r"[0-9]{1,32}", config[key], flags=re.ASCII):
                raise ValueError(f"Raid {key} must be a Twitch numeric ID.")
        for key in ("source_channel_login", "target_channel_login"):
            if key in config and not re.fullmatch(r"[A-Za-z0-9_]{1,25}", config[key], flags=re.ASCII):
                raise ValueError(f"Raid {key} must be a Twitch login.")
        for key in ("minimum_viewers", "maximum_viewers"):
            if key in config:
                number = config[key]
                if isinstance(number, bool) or not isinstance(number, int) or not 0 <= number <= 10_000_000:
                    raise ValueError(f"Raid {key} must be an integer from 0 to 10000000.")
        if ("minimum_viewers" in config and "maximum_viewers" in config
                and config["minimum_viewers"] > config["maximum_viewers"]):
            raise ValueError("Raid minimum viewers cannot exceed maximum viewers.")
        return config
    if trigger_type == "channel.cheer":
        allowed = common | {"minimum_bits", "maximum_bits", "message_contains", "user_id", "user_login"}
        if set(config) - allowed:
            raise ValueError("Cheer trigger config contains unsupported fields.")
        for key, maximum in (("platform", 40), ("channel_id", 256), ("account_id", 256),
                             ("actor_id", 256), ("user_id", 32), ("user_login", 25)):
            if key in config:
                config[key] = _bounded_text(config[key], f"Trigger {key}", maximum)
        if "user_id" in config and not re.fullmatch(r"[0-9]{1,32}", config["user_id"], flags=re.ASCII):
            raise ValueError("Cheer user_id must be a Twitch numeric ID.")
        if "user_login" in config and not re.fullmatch(r"[A-Za-z0-9_]{1,25}", config["user_login"], flags=re.ASCII):
            raise ValueError("Cheer user_login must be a Twitch login.")
        for key in ("minimum_bits", "maximum_bits"):
            if key in config and (isinstance(config[key], bool) or not isinstance(config[key], int) or not 1 <= config[key] <= 10000000):
                raise ValueError(f"Cheer {key} must be an integer from 1 to 10000000.")
        if "minimum_bits" in config and "maximum_bits" in config and config["minimum_bits"] > config["maximum_bits"]:
            raise ValueError("Cheer minimum bits cannot exceed maximum bits.")
        if "message_contains" in config:
            config["message_contains"] = _bounded_text(config["message_contains"], "Cheer message filter", 500)
        return config
    if trigger_type == "channel.subscription":
        allowed = common | {"tier", "is_gift", "event_types", "user_id", "user_login", "user_name", "recipient_user_id", "recipient_user_login", "recipient_user_name", "subscriber_user_id", "subscriber_user_login", "subscriber_user_name", "gifter_user_id", "gifter_user_login", "gifter_user_name", "minimum_gifts", "maximum_gifts", "minimum_cumulative_months", "maximum_cumulative_months", "minimum_duration_months", "minimum_streak_months"}
        if set(config) - allowed:
            raise ValueError("Subscription trigger config contains unsupported fields.")
        for key, maximum in (("platform", 40), ("channel_id", 256), ("account_id", 256), ("actor_id", 256), ("user_id", 32), ("user_login", 25), ("user_name", 25), ("recipient_user_id", 32), ("recipient_user_login", 25), ("recipient_user_name", 100), ("subscriber_user_id", 32), ("subscriber_user_login", 25), ("subscriber_user_name", 100), ("gifter_user_id", 32), ("gifter_user_login", 25), ("gifter_user_name", 100), ("tier", 4)):
            if key in config:
                config[key] = _bounded_text(config[key], f"Trigger {key}", maximum)
        if "user_id" in config and not re.fullmatch(r"[0-9]{1,32}", config["user_id"], flags=re.ASCII):
            raise ValueError("Subscription user_id must be a Twitch numeric ID.")
        if "user_login" in config and not re.fullmatch(r"[A-Za-z0-9_]{1,25}", config["user_login"], flags=re.ASCII):
            raise ValueError("Subscription user_login must be a Twitch login.")
        for key in ("recipient_user_id", "subscriber_user_id", "gifter_user_id"):
            if key in config and not re.fullmatch(r"[0-9]{1,32}", config[key], flags=re.ASCII):
                raise ValueError(f"Subscription {key} must be a Twitch numeric ID.")
        for key in ("recipient_user_login", "subscriber_user_login", "gifter_user_login"):
            if key in config and not re.fullmatch(r"[A-Za-z0-9_]{1,25}", config[key], flags=re.ASCII):
                raise ValueError(f"Subscription {key} must be a Twitch login.")
        if "tier" in config and config["tier"] not in {"1000", "2000", "3000"}:
            raise ValueError("Subscription tier must be 1000, 2000 or 3000.")
        if "is_gift" in config and not isinstance(config["is_gift"], bool):
            raise ValueError("Subscription is_gift must be a boolean.")
        for key in ("minimum_gifts", "maximum_gifts"):
            if key in config and (isinstance(config[key], bool) or not isinstance(config[key], int)
                                  or not 1 <= config[key] <= 10_000_000):
                raise ValueError(f"Subscription {key} must be an integer from 1 to 10000000.")
        if ("minimum_gifts" in config and "maximum_gifts" in config
                and config["minimum_gifts"] > config["maximum_gifts"]):
            raise ValueError("Subscription minimum_gifts cannot exceed maximum_gifts.")
        for key in ("minimum_cumulative_months", "maximum_cumulative_months",
                    "minimum_duration_months", "minimum_streak_months"):
            if key in config and (isinstance(config[key], bool) or not isinstance(config[key], int)
                                  or not 1 <= config[key] <= 10_000_000):
                raise ValueError(f"Subscription {key} must be an integer from 1 to 10000000.")
        if ("minimum_cumulative_months" in config and "maximum_cumulative_months" in config
                and config["minimum_cumulative_months"] > config["maximum_cumulative_months"]):
            raise ValueError("Subscription minimum cumulative months cannot exceed maximum.")
        if "event_types" in config:
            event_types = config["event_types"]
            supported_types = {
                "channel.subscribe", "channel.subscription.gift",
                "channel.subscription.message", "channel.subscription.end",
                "channel.subscription.community_gift",
                "channel.subscription.gift_upgrade",
                "channel.subscription.prime_upgrade",
            }
            if (not isinstance(event_types, list) or not event_types
                    or len(event_types) > len(supported_types)
                    or any(not isinstance(item, str) or item not in supported_types
                           for item in event_types)
                    or len(set(event_types)) != len(event_types)):
                raise ValueError("Subscription event_types must be a unique non-empty list of supported Twitch subscription event types.")
            config["event_types"] = list(event_types)
        return config
    if trigger_type == "channel.chat.notification":
        allowed = common | {"notice_type", "notice_types", "message_contains", "system_message_contains", "anonymous", "tier", "is_gift", "is_upgrade", "upgrade_type", "subscriber_user_id", "subscriber_user_login", "subscriber_user_name", "gifter_user_id", "gifter_user_login", "gifter_user_name"}
        if set(config) - allowed:
            raise ValueError("Chat notification trigger contains unsupported fields.")
        for key, maximum in (("platform", 40), ("channel_id", 256),
                             ("account_id", 256), ("actor_id", 256),
                             ("notice_type", 64), ("message_contains", 500),
                             ("system_message_contains", 500), ("tier", 4),
                             ("subscriber_user_id", 32), ("subscriber_user_login", 25),
                             ("subscriber_user_name", 100), ("gifter_user_id", 32),
                             ("gifter_user_login", 25), ("gifter_user_name", 100)):
            if key in config:
                config[key] = _bounded_text(config[key], f"Chat notification {key}", maximum)
        if "notice_types" in config:
            supported_notices = {"sub", "resub", "sub_gift", "community_sub_gift", "gift_paid_upgrade", "prime_paid_upgrade", "pay_it_forward", "unraid", "announcement", "bits_badge_tier", "charity_donation", "watch_streak", "modiversary", "gifted_drops_summary", "raid", "shared_chat_sub", "shared_chat_resub", "shared_chat_sub_gift", "shared_chat_community_sub_gift", "shared_chat_gift_paid_upgrade", "shared_chat_prime_paid_upgrade", "shared_chat_pay_it_forward", "shared_chat_announcement", "shared_chat_modiversary", "shared_chat_gifted_drops_summary"}
            values = config["notice_types"]
            if (not isinstance(values, list) or not values
                    or len(values) > len(supported_notices)
                    or any(not isinstance(item, str) or item not in supported_notices for item in values)
                    or len(set(values)) != len(values)):
                raise ValueError("Chat notification notice_types must be a unique non-empty list of supported Twitch notice types.")
            config["notice_types"] = list(values)
        if "anonymous" in config and type(config["anonymous"]) is not bool:
            raise ValueError("Chat notification anonymous filter must be a boolean.")
        if "tier" in config and (not isinstance(config["tier"], str)
                                or config["tier"] not in {"1000", "2000", "3000"}):
            raise ValueError("Chat notification tier must be 1000, 2000 or 3000.")
        for key in ("is_gift", "is_upgrade"):
            if key in config and type(config[key]) is not bool:
                raise ValueError(f"Chat notification {key} filter must be a boolean.")
        if "upgrade_type" in config and (not isinstance(config["upgrade_type"], str)
                                        or config["upgrade_type"] not in {"paid", "prime"}):
            raise ValueError("Chat notification upgrade_type must be paid or prime.")
        for key in ("subscriber_user_id", "gifter_user_id"):
            if key in config and not re.fullmatch(r"[0-9]{1,32}", config[key], flags=re.ASCII):
                raise ValueError(f"Chat notification {key} must be a Twitch numeric ID.")
        for key in ("subscriber_user_login", "gifter_user_login"):
            if key in config and not re.fullmatch(r"[A-Za-z0-9_]{1,25}", config[key], flags=re.ASCII):
                raise ValueError(f"Chat notification {key} must be a Twitch login.")
        return config
    if trigger_type == "channel.chat.message_moderation":
        allowed = common | {"event_types", "status", "user_id", "user_login", "message_contains"}
        if set(config) - allowed:
            raise ValueError("Message moderation trigger contains unsupported fields.")
        supported = {"channel.chat.user_message_hold", "channel.chat.user_message_update"}
        if "event_types" in config:
            values = config["event_types"]
            if (not isinstance(values, list) or not values or len(values) > len(supported)
                    or any(not isinstance(item, str) or item not in supported for item in values)
                    or len(set(values)) != len(values)):
                raise ValueError("Message moderation event_types must be a unique non-empty list of supported event types.")
        if "status" in config and config["status"] not in {"approved", "denied", "invalid"}:
            raise ValueError("Message moderation status must be approved, denied or invalid.")
        for key, maximum in (("platform", 40), ("channel_id", 256), ("account_id", 256),
                             ("actor_id", 256), ("user_id", 32), ("user_login", 25),
                             ("message_contains", 500)):
            if key in config:
                config[key] = _bounded_text(config[key], f"Trigger {key}", maximum)
        if "user_id" in config and not re.fullmatch(r"[0-9]{1,32}", config["user_id"], flags=re.ASCII):
            raise ValueError("Message moderation user_id must be a Twitch numeric ID.")
        if "user_login" in config and not re.fullmatch(r"[A-Za-z0-9_]{1,25}", config["user_login"], flags=re.ASCII):
            raise ValueError("Message moderation user_login must be a Twitch login.")
        return config
    if trigger_type == "channel.chat.message_delete":
        allowed = common | {"target_user_id", "target_user_login", "message_id"}
        if set(config) - allowed:
            raise ValueError("Message delete trigger contains unsupported fields.")
        for key, maximum in (("platform", 40), ("channel_id", 256), ("account_id", 256),
                             ("actor_id", 256), ("target_user_id", 32), ("target_user_login", 25),
                             ("message_id", 128)):
            if key in config:
                config[key] = _bounded_text(config[key], f"Trigger {key}", maximum)
        if "target_user_id" in config and not re.fullmatch(r"[0-9]{1,32}", config["target_user_id"], flags=re.ASCII):
            raise ValueError("Message delete target_user_id must be a Twitch numeric ID.")
        if "target_user_login" in config and not re.fullmatch(r"[A-Za-z0-9_]{1,25}", config["target_user_login"], flags=re.ASCII):
            raise ValueError("Message delete target_user_login must be a Twitch login.")
        if "message_id" in config and not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", config["message_id"], flags=re.ASCII):
            raise ValueError("Message delete message_id is invalid.")
        return config
    if trigger_type == "channel.chat.clear":
        allowed = common | {"event_types", "target_user_id", "target_user_login"}
        if set(config) - allowed:
            raise ValueError("Chat clear trigger contains unsupported fields.")
        supported = {"channel.chat.clear", "channel.chat.clear_user_messages"}
        if "event_types" in config:
            values = config["event_types"]
            if (not isinstance(values, list) or not values or len(values) > len(supported)
                    or any(not isinstance(item, str) or item not in supported for item in values)
                    or len(set(values)) != len(values)):
                raise ValueError("Chat clear event_types must be a unique non-empty list of supported event types.")
        for key, maximum in (("platform", 40), ("channel_id", 256), ("account_id", 256),
                             ("actor_id", 256), ("target_user_id", 32), ("target_user_login", 25)):
            if key in config:
                config[key] = _bounded_text(config[key], f"Trigger {key}", maximum)
        if "target_user_id" in config and not re.fullmatch(r"[0-9]{1,32}", config["target_user_id"], flags=re.ASCII):
            raise ValueError("Chat clear target_user_id must be a Twitch numeric ID.")
        if "target_user_login" in config and not re.fullmatch(r"[A-Za-z0-9_]{1,25}", config["target_user_login"], flags=re.ASCII):
            raise ValueError("Chat clear target_user_login must be a Twitch login.")
        return config
    if trigger_type in {"channel.hype_train", "channel.poll", "channel.prediction", "channel.goal", "channel.charity"}:
        event_options = {
            "channel.hype_train": {"begin", "progress", "end"},
            "channel.poll": {"begin", "progress", "end"},
            "channel.prediction": {"begin", "progress", "lock", "end"},
            "channel.goal": {"begin", "progress", "end"},
            "channel.charity": {"start", "progress", "stop", "donate"},
        }[trigger_type]
        field_limits = {
            "channel.hype_train": {"contribution_user_id": 32, "contribution_type": 16},
            "channel.poll": {"status": 16, "choice_id": 256, "choice_title_contains": 100},
            "channel.prediction": {"winning_outcome_id": 256, "outcome_id": 256,
                "outcome_title_contains": 100},
            "channel.goal": {"goal_type": 64},
            "channel.charity": {"campaign_id": 256, "currency": 3, "user_id": 32, "user_login": 25},
        }[trigger_type]
        numeric_fields = {
            "channel.hype_train": ("minimum_level", "minimum_total", "minimum_contribution_total"),
            "channel.poll": ("minimum_votes", "minimum_choice_votes"),
            "channel.prediction": ("minimum_points", "minimum_users", "minimum_outcome_points", "minimum_outcome_users"),
            "channel.goal": ("minimum_amount", "minimum_progress_percent"),
            "channel.charity": ("minimum_amount", "maximum_amount"),
        }[trigger_type]
        allowed = common | {"event_types"} | set(field_limits) | set(numeric_fields)
        if set(config) - allowed:
            raise ValueError(f"{trigger_type} trigger contains unsupported fields.")
        if "event_types" in config:
            values = config["event_types"]
            if (not isinstance(values, list) or not values or len(values) > len(event_options)
                    or any(not isinstance(item, str) or item not in event_options for item in values)
                    or len(set(values)) != len(values)):
                raise ValueError(f"{trigger_type} event_types must be a unique non-empty list of supported event types.")
        for key, maximum in ((key, 256) for key in ("platform", "channel_id", "account_id", "actor_id")):
            if key in config:
                config[key] = _bounded_text(config[key], f"Trigger {key}", maximum)
        for key, maximum in field_limits.items():
            if key in config:
                config[key] = _bounded_text(config[key], f"{trigger_type} {key}", maximum)
        if "contribution_user_id" in config and not re.fullmatch(r"[0-9]{1,32}", config["contribution_user_id"], flags=re.ASCII):
            raise ValueError("Hype train contribution_user_id must be a Twitch numeric ID.")
        if "campaign_id" in config and trigger_type == "channel.charity" and not config["campaign_id"].strip():
            raise ValueError("Charity campaign_id must not be empty.")
        if "user_id" in config and trigger_type == "channel.charity" and not re.fullmatch(r"[0-9]{1,32}", config["user_id"], flags=re.ASCII):
            raise ValueError("Charity user_id must be a Twitch numeric ID.")
        if "user_login" in config and trigger_type == "channel.charity" and not re.fullmatch(r"[A-Za-z0-9_]{1,25}", config["user_login"], flags=re.ASCII):
            raise ValueError("Charity user_login must be a Twitch login.")
        if trigger_type == "channel.charity":
            if "currency" in config and not re.fullmatch(r"[A-Z]{3}", config["currency"], flags=re.ASCII):
                raise ValueError("Charity currency must be a three-letter uppercase currency code.")
            minimum_amount = config.get("minimum_amount")
            maximum_amount = config.get("maximum_amount")
            if minimum_amount is not None and maximum_amount is not None and minimum_amount > maximum_amount:
                raise ValueError("Charity minimum_amount must not exceed maximum_amount.")
        if "contribution_type" in config and config["contribution_type"] not in {"bits", "subscription", "other"}:
            raise ValueError("Hype train contribution_type is unsupported.")
        if "status" in config and trigger_type == "channel.poll" and config["status"] not in {"ACTIVE", "COMPLETED", "ARCHIVED"}:
            raise ValueError("Poll status is unsupported.")
        for key in numeric_fields:
            if key in config:
                value = config[key]
                maximum = 100 if key == "minimum_progress_percent" else 10_000_000_000
                if type(value) is not int or not 0 <= value <= maximum:
                    raise ValueError(f"{trigger_type} {key} must be a bounded non-negative integer.")
        return config
    if trigger_type in {"channel.shared_chat", "channel.shoutout"}:
        if trigger_type == "channel.shared_chat":
            supported = {"begin", "update", "end"}
            allowed = common | {"event_types", "host_broadcaster_user_id",
                "host_broadcaster_user_login", "participant_user_id",
                "participant_user_login", "minimum_participants"}
            identity_fields = ("host_broadcaster_user_id", "participant_user_id")
            login_fields = ("host_broadcaster_user_login", "participant_user_login")
            numeric_fields = ("minimum_participants",)
        else:
            supported = {"create", "receive"}
            allowed = common | {"event_types", "minimum_viewers",
                "from_broadcaster_user_id", "from_broadcaster_user_login",
                "to_broadcaster_user_id", "to_broadcaster_user_login",
                "moderator_user_id", "moderator_user_login"}
            identity_fields = ("from_broadcaster_user_id", "to_broadcaster_user_id", "moderator_user_id")
            login_fields = ("from_broadcaster_user_login", "to_broadcaster_user_login", "moderator_user_login")
            numeric_fields = ("minimum_viewers",)
        if set(config) - allowed:
            raise ValueError(f"{trigger_type} trigger contains unsupported fields.")
        if "event_types" in config:
            values = config["event_types"]
            if (not isinstance(values, list) or not values or len(values) > len(supported)
                    or any(not isinstance(item, str) or item not in supported for item in values)
                    or len(set(values)) != len(values)):
                raise ValueError(f"{trigger_type} event_types must be a unique non-empty list of supported event types.")
        for key, maximum in (("platform", 40), ("channel_id", 256),
                             ("account_id", 256), ("actor_id", 256)):
            if key in config:
                config[key] = _bounded_text(config[key], f"Trigger {key}", maximum)
        for key in identity_fields:
            if key in config:
                config[key] = _bounded_text(config[key], f"{trigger_type} {key}", 32)
                if not re.fullmatch(r"[0-9]{1,32}", config[key], flags=re.ASCII):
                    raise ValueError(f"{trigger_type} {key} must be a Twitch numeric ID.")
        for key in login_fields:
            if key in config:
                config[key] = _bounded_text(config[key], f"{trigger_type} {key}", 25)
                if not re.fullmatch(r"[A-Za-z0-9_]{1,25}", config[key], flags=re.ASCII):
                    raise ValueError(f"{trigger_type} {key} must be a Twitch login.")
        for key in numeric_fields:
            if key in config:
                value = config[key]
                if type(value) is not int or not 0 <= value <= 10_000_000:
                    raise ValueError(f"{trigger_type} {key} must be an integer from 0 to 10000000.")
        if trigger_type == "channel.shared_chat" and "minimum_participants" in config and config["minimum_participants"] < 1:
            raise ValueError("Shared chat minimum_participants must be at least 1.")
        return config
    if trigger_type in {"channel.update", "channel.stream_marker"}:
        if trigger_type == "channel.update":
            text_fields = ("category_id", "category_name", "language", "title_contains",
                           "title_equals", "title_starts_with", "title_ends_with", "content_label")
            allowed = common | set(text_fields) | {"content_labels"}
        else:
            text_fields = ("description_contains",)
            allowed = common | set(text_fields) | {"minimum_position_seconds", "maximum_position_seconds"}
        if set(config) - allowed:
            raise ValueError(f"{trigger_type} trigger contains unsupported fields.")
        for key, maximum in (("platform", 40), ("channel_id", 256),
                             ("account_id", 256), ("actor_id", 256)):
            if key in config:
                config[key] = _bounded_text(config[key], f"Trigger {key}", maximum)
        for key in text_fields:
            if key in config:
                config[key] = _bounded_text(config[key], f"{trigger_type} {key}", 500)
        if trigger_type == "channel.update" and "content_labels" in config:
            labels = config["content_labels"]
            if (not isinstance(labels, list) or not labels or len(labels) > 50
                    or any(not isinstance(item, str) or not item or len(item) > 64
                           or any(ord(char) < 32 or ord(char) == 127 for char in item)
                           or re.search(r"\\[nrt]", item, flags=re.IGNORECASE)
                           for item in labels)
                    or len(set(labels)) != len(labels)):
                raise ValueError("Channel update content_labels must be a unique non-empty list of bounded labels.")
        if trigger_type == "channel.stream_marker":
            for key in ("minimum_position_seconds", "maximum_position_seconds"):
                if key in config and (type(config[key]) is not int or not 0 <= config[key] <= 86400):
                    raise ValueError(f"Stream marker {key} must be an integer from 0 to 86400.")
            if ("minimum_position_seconds" in config and "maximum_position_seconds" in config
                    and config["minimum_position_seconds"] > config["maximum_position_seconds"]):
                raise ValueError("Stream marker minimum position cannot exceed maximum position.")
        return config
    if trigger_type == "channel.ad_break.begin":
        allowed = common | {"minimum_duration_seconds", "maximum_duration_seconds", "is_automatic"}
        if set(config) - allowed:
            raise ValueError("Ad-break trigger config contains unsupported fields.")
        for key, maximum in (("platform", 40), ("channel_id", 256),
                             ("account_id", 256), ("actor_id", 256)):
            if key in config:
                config[key] = _bounded_text(config[key], f"Trigger {key}", maximum)
        for key in ("minimum_duration_seconds", "maximum_duration_seconds"):
            if key in config and (type(config[key]) is not int or not 0 <= config[key] <= 86400):
                raise ValueError(f"Ad-break {key} must be an integer from 0 to 86400.")
        if ("minimum_duration_seconds" in config and "maximum_duration_seconds" in config
                and config["minimum_duration_seconds"] > config["maximum_duration_seconds"]):
            raise ValueError("Ad-break minimum duration cannot exceed maximum duration.")
        if "is_automatic" in config and type(config["is_automatic"]) is not bool:
            raise ValueError("Ad-break is_automatic must be a boolean.")
        return config
    if trigger_type in {"channel.ban", "channel.unban"}:
        allowed = common | {"user_id", "user_login", "moderator_user_id",
                            "moderator_user_login", "reason_contains", "is_permanent"}
        if set(config) - allowed:
            raise ValueError("Ban/unban trigger contains unsupported fields.")
        for key, maximum in (("platform", 40), ("channel_id", 256),
                             ("account_id", 256), ("actor_id", 256),
                             ("user_id", 32), ("moderator_user_id", 32),
                             ("user_login", 25), ("moderator_user_login", 25),
                             ("reason_contains", 500)):
            if key in config:
                config[key] = _bounded_text(config[key], f"Trigger {key}", maximum)
        for key in ("user_id", "moderator_user_id"):
            if key in config and not re.fullmatch(r"[0-9]{1,32}", config[key], flags=re.ASCII):
                raise ValueError(f"Ban/unban {key} must be a Twitch numeric ID.")
        for key in ("user_login", "moderator_user_login"):
            if key in config and not re.fullmatch(r"[A-Za-z0-9_]{1,25}", config[key], flags=re.ASCII):
                raise ValueError(f"Ban/unban {key} must be a Twitch login.")
        if "is_permanent" in config and type(config["is_permanent"]) is not bool:
            raise ValueError("Ban/unban is_permanent must be a boolean.")
        return config
    if trigger_type in {"channel.reward_redemption", "channel.reward_redemption_update"}:
        allowed = common | {"reward_id", "redemption_id", "reward_title", "status",
            "minimum_cost", "maximum_cost", "user_input_contains", "user_input_equals",
            "user_input_starts_with", "user_input_ends_with", "user_id", "user_login", "user_name"}
        if set(config) - allowed:
            raise ValueError("Reward redemption trigger contains unsupported fields.")
        for key, maximum in (("platform", 40), ("channel_id", 256),
                             ("account_id", 256), ("actor_id", 256),
                             ("reward_id", 64), ("redemption_id", 64),
                             ("reward_title", 45), ("status", 16),
                             ("user_id", 32), ("user_login", 25), ("user_name", 25),
                             ("user_input_contains", 500), ("user_input_equals", 500),
                             ("user_input_starts_with", 500), ("user_input_ends_with", 500)):
            if key in config:
                config[key] = _bounded_text(config[key], f"Trigger {key}", maximum)
        if "reward_id" in config and not re.fullmatch(
                r"(?:[0-9]{1,64}|[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[1-8][0-9a-fA-F]{3}-[89abAB][0-9a-fA-F]{3}-[0-9a-fA-F]{12})", config["reward_id"], flags=re.ASCII):
            raise ValueError("Reward redemption reward_id must be a Twitch reward ID.")
        if "redemption_id" in config and not re.fullmatch(
                r"[!-~]{1,64}", config["redemption_id"], flags=re.ASCII):
            raise ValueError("Reward redemption redemption_id must be a bounded provider ID.")
        for key in ("user_id",):
            if key in config and not re.fullmatch(r"[0-9]{1,32}", config[key], flags=re.ASCII):
                raise ValueError("Reward redemption user_id must be a Twitch numeric ID.")
        if "user_login" in config and not re.fullmatch(r"[A-Za-z0-9_]{1,25}", config["user_login"], flags=re.ASCII):
            raise ValueError("Reward redemption user_login must be a Twitch login.")
        if "status" in config:
            if not isinstance(config["status"], str):
                raise ValueError("Reward redemption status must be text.")
            config["status"] = config["status"].upper()
            if config["status"] not in {"UNFULFILLED", "FULFILLED", "CANCELED"}:
                raise ValueError("Reward redemption status is unsupported.")
        for key in ("minimum_cost", "maximum_cost"):
            if key in config and (type(config[key]) is not int or not 0 <= config[key] <= 10_000_000):
                raise ValueError(f"Reward redemption {key} must be an integer from 0 to 10000000.")
        if "minimum_cost" in config and "maximum_cost" in config and config["minimum_cost"] > config["maximum_cost"]:
            raise ValueError("Reward redemption minimum cost cannot exceed maximum cost.")
        return config
    if trigger_type == "channel.chat_settings":
        allowed = common | {
            "emote_mode", "follower_mode", "follower_mode_duration_minutes",
            "slow_mode", "slow_mode_wait_time_seconds", "subscriber_mode",
            "unique_chat_mode", "non_moderator_chat_delay",
            "non_moderator_chat_delay_duration_seconds",
        }
        if set(config) - allowed:
            raise ValueError("Chat settings trigger contains unsupported fields.")
        for key, maximum in (("platform", 40), ("channel_id", 256),
                             ("account_id", 256), ("actor_id", 256)):
            if key in config:
                config[key] = _bounded_text(config[key], f"Trigger {key}", maximum)
        for key in ("emote_mode", "follower_mode", "slow_mode", "subscriber_mode",
                    "unique_chat_mode", "non_moderator_chat_delay"):
            if key in config and not isinstance(config[key], bool):
                raise ValueError(f"Chat settings {key} must be a boolean.")
        for key in ("follower_mode_duration_minutes", "slow_mode_wait_time_seconds",
                    "non_moderator_chat_delay_duration_seconds"):
            if key in config and (type(config[key]) is not int or not 0 <= config[key] <= 86400):
                raise ValueError(f"Chat settings {key} must be an integer from 0 to 86400.")
        return config
    if trigger_type == "channel.suspicious_user":
        allowed = common | {"event_types", "low_trust_status", "user_id", "user_login",
                            "message_contains", "message_not_contains", "message_equals",
                            "message_starts_with", "message_ends_with", "classification",
                            "classifications_any", "classifications_all", "classifications_none",
                            "ban_evasion_evaluation"}
        if set(config) - allowed:
            raise ValueError("Suspicious-user trigger contains unsupported fields.")
        supported = {"message", "update"}
        if "event_types" in config:
            values = config["event_types"]
            if (not isinstance(values, list) or not values or len(values) > len(supported)
                    or any(not isinstance(item, str) or item not in supported for item in values)
                    or len(set(values)) != len(values)):
                raise ValueError("Suspicious-user event_types must be a unique non-empty list of supported event types.")
        for key, maximum in (("platform", 40), ("channel_id", 256), ("account_id", 256),
                             ("actor_id", 256), ("user_id", 32), ("user_login", 25),
                             ("message_contains", 500), ("message_not_contains", 500),
                             ("message_equals", 500), ("message_starts_with", 500),
                             ("message_ends_with", 500), ("classification", 64),
                             ("low_trust_status", 32), ("ban_evasion_evaluation", 16)):
            if key in config:
                config[key] = _bounded_text(config[key], f"Trigger {key}", maximum)
        if "user_id" in config and not re.fullmatch(r"[0-9]{1,32}", config["user_id"], flags=re.ASCII):
            raise ValueError("Suspicious-user user_id must be a Twitch numeric ID.")
        if "user_login" in config and not re.fullmatch(r"[A-Za-z0-9_]{1,25}", config["user_login"], flags=re.ASCII):
            raise ValueError("Suspicious-user user_login must be a Twitch login.")
        if "low_trust_status" in config and config["low_trust_status"] not in {"active_monitoring", "restricted", "no_treatment"}:
            raise ValueError("Suspicious-user low_trust_status is unsupported.")
        supported_classifications = {"manually_added", "ban_evader", "banned_in_shared_channel"}
        if "classification" in config and config["classification"] not in supported_classifications:
            raise ValueError("Suspicious-user classification is unsupported.")
        for key in ("classifications_any", "classifications_all", "classifications_none"):
            if key not in config:
                continue
            values = config[key]
            if (not isinstance(values, list) or not values or len(values) > len(supported_classifications)
                    or any(not isinstance(value, str) or value not in supported_classifications
                           for value in values)
                    or len(set(values)) != len(values)):
                raise ValueError(f"Suspicious-user {key} must contain unique supported Twitch classifications.")
        if "ban_evasion_evaluation" in config and config["ban_evasion_evaluation"] not in {
                "possible", "likely", "unknown"}:
            raise ValueError("Suspicious-user ban_evasion_evaluation is unsupported.")
        message_only_filters = {
            "message_contains", "message_not_contains", "message_equals",
            "message_starts_with", "message_ends_with", "classification",
            "classifications_any", "classifications_all", "classifications_none",
            "ban_evasion_evaluation",
        }
        if ("event_types" in config and "message" not in config["event_types"]
                and any(key in config for key in message_only_filters)):
            raise ValueError("Suspicious-user message/classification filters require the message event type.")
        return config
    if trigger_type in {"channel.moderator", "channel.vip"}:
        allowed = common | {"event_types", "user_id", "user_login"}
        if set(config) - allowed:
            raise ValueError("Moderator/VIP trigger contains unsupported fields.")
        supported = ({"channel.moderator.add", "channel.moderator.remove"}
                     if trigger_type == "channel.moderator"
                     else {"channel.vip.add", "channel.vip.remove"})
        if "event_types" in config:
            values = config["event_types"]
            if (not isinstance(values, list) or not values or len(values) > len(supported)
                    or any(not isinstance(item, str) or item not in supported for item in values)
                    or len(set(values)) != len(values)):
                raise ValueError("Moderator/VIP event_types must be a unique non-empty list of supported event types.")
        for key, maximum in (("platform", 40), ("channel_id", 256), ("account_id", 256),
                             ("actor_id", 256), ("user_id", 32), ("user_login", 25)):
            if key in config:
                config[key] = _bounded_text(config[key], f"Trigger {key}", maximum)
        if "user_id" in config and not re.fullmatch(r"[0-9]{1,32}", config["user_id"], flags=re.ASCII):
            raise ValueError("Moderator/VIP user_id must be a Twitch numeric ID.")
        if "user_login" in config and not re.fullmatch(r"[A-Za-z0-9_]{1,25}", config["user_login"], flags=re.ASCII):
            raise ValueError("Moderator/VIP user_login must be a Twitch login.")
        return config
    if trigger_type == "channel.shield_mode":
        allowed = common | {"event_types", "moderator_user_id", "moderator_user_login"}
        if set(config) - allowed:
            raise ValueError("Shield Mode trigger contains unsupported fields.")
        supported = {"channel.shield_mode.begin", "channel.shield_mode.end"}
        if "event_types" in config:
            values = config["event_types"]
            if (not isinstance(values, list) or not values or len(values) > len(supported)
                    or any(not isinstance(item, str) or item not in supported for item in values)
                    or len(set(values)) != len(values)):
                raise ValueError("Shield Mode event_types must be a unique non-empty list of supported event types.")
        for key, maximum in (("platform", 40), ("channel_id", 256), ("account_id", 256),
                             ("actor_id", 256), ("moderator_user_id", 32),
                             ("moderator_user_login", 25)):
            if key in config:
                config[key] = _bounded_text(config[key], f"Trigger {key}", maximum)
        if "moderator_user_id" in config and not re.fullmatch(r"[0-9]{1,32}", config["moderator_user_id"], flags=re.ASCII):
            raise ValueError("Shield Mode moderator_user_id must be a Twitch numeric ID.")
        if "moderator_user_login" in config and not re.fullmatch(r"[A-Za-z0-9_]{1,25}", config["moderator_user_login"], flags=re.ASCII):
            raise ValueError("Shield Mode moderator_user_login must be a Twitch login.")
        return config
    if trigger_type == "channel.unban_request":
        allowed = common | {
            "event_types", "user_id", "user_login", "message_contains",
            "resolution_contains", "moderator_user_id", "moderator_user_login",
        }
        if set(config) - allowed:
            raise ValueError("Unban-request trigger contains unsupported fields.")
        supported = {"channel.unban_request.create", "channel.unban_request.resolve"}
        if "event_types" in config:
            values = config["event_types"]
            if (not isinstance(values, list) or not values or len(values) > len(supported)
                    or any(not isinstance(item, str) or item not in supported for item in values)
                    or len(set(values)) != len(values)):
                raise ValueError("Unban-request event_types must be a unique non-empty list of supported event types.")
        for key, maximum in (("platform", 40), ("channel_id", 256), ("account_id", 256),
                             ("actor_id", 256), ("user_id", 32), ("user_login", 25),
                             ("message_contains", 500), ("resolution_contains", 500),
                             ("moderator_user_id", 32), ("moderator_user_login", 25)):
            if key in config:
                config[key] = _bounded_text(config[key], f"Trigger {key}", maximum)
        for key in ("user_id", "moderator_user_id"):
            if key in config and not re.fullmatch(r"[0-9]{1,32}", config[key], flags=re.ASCII):
                raise ValueError(f"Unban-request {key} must be a Twitch numeric ID.")
        for key in ("user_login", "moderator_user_login"):
            if key in config and not re.fullmatch(r"[A-Za-z0-9_]{1,25}", config[key], flags=re.ASCII):
                raise ValueError(f"Unban-request {key} must be a Twitch login.")
        if "moderator_user_id" in config or "moderator_user_login" in config:
            if "event_types" in config and "channel.unban_request.resolve" not in config["event_types"]:
                raise ValueError("Unban-request moderator filters require the resolve event.")
        return config
    if trigger_type == "channel.warning":
        allowed = common | {"event_types", "user_id", "user_login", "message_contains", "reason_contains"}
        if set(config) - allowed:
            raise ValueError("Warning trigger contains unsupported fields.")
        supported = {"channel.warning.send", "channel.warning.acknowledge"}
        if "event_types" in config:
            values = config["event_types"]
            if (not isinstance(values, list) or not values or len(values) > len(supported)
                    or any(not isinstance(item, str) or item not in supported for item in values)
                    or len(set(values)) != len(values)):
                raise ValueError("Warning event_types must be a unique non-empty list of supported event types.")
        for key, maximum in (("platform", 40), ("channel_id", 256), ("account_id", 256),
                             ("actor_id", 256), ("user_id", 32), ("user_login", 25),
                             ("message_contains", 500), ("reason_contains", 500)):
            if key in config:
                config[key] = _bounded_text(config[key], f"Trigger {key}", maximum)
        if "user_id" in config and not re.fullmatch(r"[0-9]{1,32}", config["user_id"], flags=re.ASCII):
            raise ValueError("Warning user_id must be a Twitch numeric ID.")
        if "user_login" in config and not re.fullmatch(r"[A-Za-z0-9_]{1,25}", config["user_login"], flags=re.ASCII):
            raise ValueError("Warning user_login must be a Twitch login.")
        return config
    if trigger_type in {"global.variable.changed", "global.variable.created", "global.variable.updated",
                        "global.variable.deleted", "user.global.variable.updated"}:
        allowed = {"name", "scope", "operation", "persisted", "user_platform", "user_id"}
        if set(config) - allowed:
            raise ValueError("Global-variable trigger config contains unsupported fields.")
        if "name" in config:
            config["name"] = _bounded_text(config["name"], "Global-variable name", 128)
        if "scope" in config and config["scope"] not in {"global", "user"}:
            raise ValueError("Global-variable scope must be global or user.")
        if "operation" in config and config["operation"] not in {"created", "updated", "deleted"}:
            raise ValueError("Global-variable operation must be created, updated or deleted.")
        if "persisted" in config and not isinstance(config["persisted"], bool):
            raise ValueError("Global-variable persisted filter must be a boolean.")
        if "user_platform" in config:
            config["user_platform"] = _bounded_text(config["user_platform"], "Global-variable user platform", 40)
        if "user_id" in config:
            config["user_id"] = _bounded_text(config["user_id"], "Global-variable user ID", 256)
        if trigger_type == "user.global.variable.updated":
            if config.get("scope", "user") != "user" or config.get("operation", "updated") != "updated":
                raise ValueError("User global-variable updated trigger has a fixed user scope and updated operation.")
            config["scope"] = "user"
            config["operation"] = "updated"
        elif trigger_type in {"global.variable.created", "global.variable.updated", "global.variable.deleted"}:
            expected_operation = {
                "global.variable.created": "created",
                "global.variable.updated": "updated",
                "global.variable.deleted": "deleted",
            }[trigger_type]
            if config.get("scope", "global") != "global" or config.get("operation", expected_operation) != expected_operation:
                raise ValueError("Application global-variable trigger has a fixed global scope and operation.")
            config["scope"] = "global"
            config["operation"] = expected_operation
            if "user_platform" in config or "user_id" in config:
                raise ValueError("User identity filters are only supported by the user global-variable updated trigger.")
        elif "user_platform" in config or "user_id" in config:
            raise ValueError("User identity filters are only supported by the user global-variable updated trigger.")
        return config
    if trigger_type.startswith("obs."):
        allowed = {"connection_id"}
        if trigger_type == "obs.scene.changed":
            allowed.add("scene_name")
        elif trigger_type == "obs.event":
            allowed |= {"event_name", "event_property", "event_value"}
        elif trigger_type == "obs.vendor_event":
            allowed |= {"vendor_name", "vendor_event_type"}
        if set(config) - allowed:
            raise ValueError("OBS trigger config contains unsupported fields.")
        if "connection_id" in config:
            config["connection_id"] = _bounded_text(config["connection_id"], "OBS connection ID", 256)
        for key in ("scene_name", "event_name", "vendor_name", "vendor_event_type"):
            if key in config:
                config[key] = _bounded_text(config[key], f"OBS {key}", 256)
        if trigger_type == "obs.event":
            if "event_name" not in config:
                raise ValueError("OBS event trigger requires an exact event name.")
            if ("event_property" in config) != ("event_value" in config):
                raise ValueError("OBS event property and value filters must be configured together.")
            if "event_property" in config:
                property_path = _bounded_text(config["event_property"], "OBS event property", 256)
                parts = property_path.split(".")
                if len(parts) > 8 or any(not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", part) for part in parts):
                    raise ValueError("OBS event property must be a safe dotted property path.")
                config["event_property"] = property_path
                config["event_value"] = _bounded_text(config["event_value"], "OBS event property value", 512, allow_empty=True)
        return config
    if trigger_type == "channel.subscription.pay_it_forward":
        if set(config) - common:
            raise ValueError("Pay It Forward trigger accepts only common channel identity filters.")
        for key, maximum in (("platform", 40), ("channel_id", 256), ("account_id", 256), ("actor_id", 256)):
            if key in config:
                config[key] = _bounded_text(config[key], f"Trigger {key}", maximum)
        return config
    if trigger_type == "sub_counter.rollover":
        allowed = common | {"minimum_crossings", "maximum_crossings", "minimum_rollover_count"}
        if set(config) - allowed:
            raise ValueError("Sub-counter rollover trigger contains unsupported fields.")
        for key in ("platform", "channel_id", "account_id", "actor_id"):
            if key in config:
                config[key] = _bounded_text(config[key], f"Trigger {key}", 256 if key != "platform" else 40)
        for key in ("minimum_crossings", "maximum_crossings", "minimum_rollover_count"):
            if key in config:
                value = config[key]
                if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= 2_147_483_647:
                    raise ValueError(f"Sub-counter {key} must be a positive bounded integer.")
        if ("minimum_crossings" in config and "maximum_crossings" in config
                and config["minimum_crossings"] > config["maximum_crossings"]):
            raise ValueError("Minimum rollover crossings cannot exceed maximum crossings.")
        return config
    if trigger_type == "custom.event":
        if set(config) != {"event_name"}:
            raise ValueError("Custom event trigger requires only event_name.")
        event_name = _bounded_text(config.get("event_name"), "Custom event name", 128)
        if any(ord(char) < 32 or ord(char) == 127 for char in event_name):
            raise ValueError("Custom event name contains unsupported characters.")
        return {"event_name": event_name}
    if trigger_type in {"channel.ad_break.begin", "quote.added", "quote.shown"}:
        quote_filters = {"quote_id", "quote_contains"} if trigger_type in {"quote.added", "quote.shown"} else set()
        if set(config) - (common | quote_filters):
            raise ValueError("Trigger config contains unsupported fields.")
        for key, maximum in (("platform", 40), ("channel_id", 256), ("account_id", 256), ("actor_id", 256)):
            if key in config:
                config[key] = _bounded_text(config[key], f"Trigger {key}", maximum)
        if "quote_id" in config:
            quote_id = config["quote_id"]
            if type(quote_id) is not int or not 1 <= quote_id <= 2**63 - 1:
                raise ValueError("Quote ID filter must be a positive integer.")
        if "quote_contains" in config:
            config["quote_contains"] = _bounded_text(config["quote_contains"], "Quote text filter", 500)
        return config
    if trigger_type in {"twitch.automod.message.hold", "twitch.automod.message.update"}:
        is_hold = trigger_type == "twitch.automod.message.hold"
        identity_fields = {
            "broadcaster_user_id", "broadcaster_user_login",
            "user_id", "user_login", "user_name",
        }
        message_fields = {
            "message_contains", "message_equals", "message_starts_with",
            "message_ends_with", "message_not_contains",
        }
        allowed = common | identity_fields | message_fields | ({"category", "level"} if is_hold else {"status"})
        if set(config) - allowed:
            raise ValueError("AutoMod trigger contains fields unsupported by its event type.")
        for key in ("platform", "channel_id", "account_id", "actor_id"):
            if key in config:
                config[key] = _bounded_text(config[key], f"Trigger {key}", 256 if key != "platform" else 40)
        for key in ("broadcaster_user_id", "user_id"):
            if key in config:
                config[key] = _bounded_text(config[key], f"AutoMod {key}", 32)
                if not re.fullmatch(r"[0-9]{1,32}", config[key], flags=re.ASCII):
                    raise ValueError(f"AutoMod {key} must be a decimal Twitch user ID.")
        for key in ("broadcaster_user_login", "user_login"):
            if key in config:
                config[key] = _bounded_text(config[key], f"AutoMod {key}", 25)
                if not re.fullmatch(r"[A-Za-z0-9_]{1,25}", config[key], flags=re.ASCII):
                    raise ValueError(f"AutoMod {key} must be a valid Twitch login.")
        if "user_name" in config:
            config["user_name"] = _bounded_text(config["user_name"], "AutoMod user name", 256)
        for key in message_fields:
            if key in config:
                config[key] = _bounded_text(config[key], f"AutoMod {key}", 500)
        if is_hold:
            if "category" in config:
                config["category"] = _bounded_text(config["category"], "AutoMod category", 128)
            if "level" in config:
                level = config["level"]
                if type(level) is not int or not 0 <= level <= 100:
                    raise ValueError("AutoMod level must be an integer from 0 to 100.")
        elif "status" in config and config["status"] not in {"approved", "denied"}:
            raise ValueError("AutoMod decision status must be approved or denied.")
        return config
    if trigger_type not in {"channel.reward_redemption", "channel.reward_redemption_update"}:
        return config
    allowed = common | {
        "reward_id", "redemption_id", "reward_title", "status", "minimum_cost",
        "maximum_cost", "user_input_contains", "user_input_equals",
        "user_input_starts_with", "user_input_ends_with",
        "user_id", "user_login", "user_name",
    }
    if set(config) - allowed:
        raise ValueError("Reward redemption trigger config contains unsupported fields.")
    for key, maximum in (("platform", 40), ("channel_id", 256), ("account_id", 256), ("actor_id", 256),
                         ("reward_id", 64), ("redemption_id", 64), ("reward_title", 45),
                         ("user_input_contains", 500), ("user_input_equals", 500),
                         ("user_input_starts_with", 500), ("user_input_ends_with", 500),
                         ("user_id", 32),
                         ("user_login", 25), ("user_name", 25)):
        if key in config:
            config[key] = _bounded_text(config[key], f"Trigger {key}", maximum)
    if "status" in config and (not isinstance(config["status"], str)
                               or config["status"] not in {"unfulfilled", "fulfilled", "canceled"}):
        raise ValueError("Reward redemption status filter is unsupported.")
    if "user_id" in config and not re.fullmatch(r"[0-9]{1,32}", config["user_id"]):
        raise ValueError("Reward redeemer user_id must be an ASCII decimal Twitch ID.")
    if "user_login" in config and not re.fullmatch(r"[A-Za-z0-9_]{1,25}", config["user_login"], flags=re.ASCII):
        raise ValueError("Reward redeemer login must be a valid Twitch login.")
    for key in ("minimum_cost", "maximum_cost"):
        if key in config:
            number = config[key]
            if isinstance(number, bool) or not isinstance(number, int) or not 0 <= number <= 10_000_000:
                raise ValueError(f"Reward redemption {key} must be an integer from 0 to 10000000.")
    if ("minimum_cost" in config and "maximum_cost" in config
            and config["minimum_cost"] > config["maximum_cost"]):
        raise ValueError("Reward redemption minimum cost cannot exceed maximum cost.")
    return config


def validate_action_definition(value: Any) -> dict[str, Any]:
    """Normalize one action definition and reject unknown or unsafe structure."""
    if not isinstance(value, dict):
        raise ValueError("An action definition must be an object.")
    allowed = {"schema_version", "id", "name", "group", "description", "enabled",
               "options", "triggers", "subactions"}
    if set(value) - allowed:
        raise ValueError("Action definition contains unsupported fields.")
    schema_version = value.get("schema_version", 1)
    if type(schema_version) is not int or schema_version != ACTION_STORE_SCHEMA_VERSION:
        raise ValueError("Unsupported action definition schema version.")
    action_id = _validate_id(value.get("id"), "Action id")
    name = _bounded_text(value.get("name"), "Action name", _NAME_MAX)
    group = _bounded_text(value.get("group", "Default"), "Action group", 80)
    description = _bounded_text(value.get("description", ""), "Description", 2000, allow_empty=True)
    enabled = value.get("enabled", False)
    if not isinstance(enabled, bool):
        raise ValueError("Action enabled must be a boolean.")
    options = value.get("options", {})
    if not isinstance(options, dict) or set(options) - _ALLOWED_ACTION_OPTIONS:
        raise ValueError("Action options contain unsupported fields.")
    normalized_options = {
        "enabled": options.get("enabled", enabled),
        "concurrent": options.get("concurrent", False),
        "always_run": options.get("always_run", False),
        "exclude_from_history": options.get("exclude_from_history", False),
        "offline_safe": options.get("offline_safe", False),
        "random_weight": options.get("random_weight", 1),
        "queue": options.get("queue", "default"),
    }
    for key in ("enabled", "concurrent", "always_run", "exclude_from_history", "offline_safe"):
        if not isinstance(normalized_options[key], bool):
            raise ValueError(f"Action option {key} must be a boolean.")
    weight = normalized_options["random_weight"]
    if isinstance(weight, bool) or not isinstance(weight, int) or not 1 <= weight <= 1_000_000:
        raise ValueError("Random action weight must be an integer from 1 to 1000000.")
    normalized_options["queue"] = _bounded_text(normalized_options["queue"], "Queue name", 80)
    triggers = value.get("triggers", [])
    if not isinstance(triggers, list) or len(triggers) > MAX_TRIGGERS_PER_ACTION:
        raise ValueError("Triggers must be a list of at most 64 entries.")
    normalized_triggers: list[dict[str, Any]] = []
    seen_trigger_ids: set[str] = set()
    for trigger in triggers:
        if not isinstance(trigger, dict) or set(trigger) - _ALLOWED_TRIGGER_FIELDS:
            raise ValueError("A trigger contains unsupported fields.")
        trigger_id = _validate_id(trigger.get("id"), "Trigger id")
        trigger_type = trigger.get("type")
        if not isinstance(trigger_type, str) or trigger_type not in _ALLOWED_TRIGGER_TYPES:
            raise ValueError("Unsupported trigger type.")
        if trigger_id.casefold() in seen_trigger_ids:
            raise ValueError("Trigger ids must be unique within an action.")
        seen_trigger_ids.add(trigger_id.casefold())
        trigger_enabled = trigger.get("enabled", True)
        if not isinstance(trigger_enabled, bool):
            raise ValueError("Trigger enabled must be a boolean.")
        normalized_triggers.append({"id": trigger_id, "type": trigger_type,
                                    "enabled": trigger_enabled,
                                    "config": _validate_trigger_config(trigger_type, trigger.get("config", {}))})
    steps = _validate_steps(value.get("subactions", []))
    def contains_permanent_ban(items: list[dict[str, Any]]) -> bool:
        for item in items:
            if item["type"] == "moderation.ban":
                return True
            for branch in ("children", "else_children"):
                nested = item.get(branch)
                if isinstance(nested, list) and contains_permanent_ban(nested):
                    return True
        return False
    if contains_permanent_ban(steps):
        active_triggers = [trigger for trigger in normalized_triggers if trigger["enabled"]]
        if (not active_triggers or any(trigger["type"] != "chat.command" for trigger in active_triggers)):
            raise ValueError("Permanent ban actions require explicit chat-command triggers only; broad event triggers are not allowed.")
    return {"schema_version": 1, "id": action_id, "name": name, "group": group,
            "description": description, "enabled": enabled, "options": normalized_options,
            "triggers": normalized_triggers, "subactions": steps}


def _canonical_package_digest(payload: dict[str, Any]) -> str:
    encoded = json.dumps(payload, ensure_ascii=False, sort_keys=True,
                         separators=(",", ":"), allow_nan=False).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _validated_group_package(bundle: Any) -> tuple[str, list[dict[str, Any]], bool]:
    base_fields = {"format", "schema_version", "group", "actions"}
    if not isinstance(bundle, dict) or set(bundle) not in (base_fields, base_fields | {"integrity"}):
        raise ValueError("Action group package has an invalid structure.")
    if (bundle.get("format") != "native-action-group"
            or isinstance(bundle.get("schema_version"), bool)
            or bundle.get("schema_version") != 1):
        raise ValueError("Unsupported action group package format or schema version.")
    try:
        package_size = len(json.dumps(bundle, ensure_ascii=False, sort_keys=True,
                                      separators=(",", ":"), allow_nan=False).encode("utf-8"))
    except (TypeError, ValueError, UnicodeError, RecursionError) as exc:
        raise ValueError("Action group package cannot be serialized.") from exc
    if package_size > MAX_ACTION_GROUP_PACKAGE_BYTES:
        raise ValueError("Action group package exceeds the supported 2 MiB size.")
    verified = False
    if "integrity" in bundle:
        integrity = bundle["integrity"]
        if (not isinstance(integrity, dict) or set(integrity) != {"algorithm", "digest"}
                or integrity.get("algorithm") != "sha256"
                or not isinstance(integrity.get("digest"), str)
                or not re.fullmatch(r"[0-9a-f]{64}", integrity["digest"])):
            raise ValueError("Action group package integrity metadata is invalid.")
        payload = {key: value for key, value in bundle.items() if key != "integrity"}
        try:
            expected = _canonical_package_digest(payload)
        except (TypeError, ValueError, UnicodeError, RecursionError) as exc:
            raise ValueError("Action group package cannot be canonicalized.") from exc
        if not hmac.compare_digest(expected, integrity["digest"]):
            raise ValueError("Action group package integrity check failed.")
        verified = True
    source_group = _bounded_text(bundle.get("group"), "Package group", 80)
    incoming_raw = bundle.get("actions")
    if not isinstance(incoming_raw, list) or not incoming_raw or len(incoming_raw) > MAX_ACTIONS:
        raise ValueError("Action group package must contain 1–2000 actions.")
    incoming = [validate_action_definition(item) for item in incoming_raw]
    if any(item["group"] != source_group for item in incoming):
        raise ValueError("Every packaged action must belong to the declared group.")
    ids = [item["id"].casefold() for item in incoming]
    if len(set(ids)) != len(ids):
        raise ValueError("Action group package contains duplicate action IDs.")
    return source_group, incoming, verified


def _validated_action_store_backup(bundle: Any) -> tuple[int, list[dict[str, Any]]]:
    fields = {"format", "schema_version", "revision", "actions", "integrity"}
    if not isinstance(bundle, dict) or set(bundle) != fields:
        raise ValueError("Action store backup has an invalid structure.")
    if (bundle.get("format") != "native-action-store-backup"
            or type(bundle.get("schema_version")) is not int
            or bundle.get("schema_version") != ACTION_STORE_SCHEMA_VERSION
            or isinstance(bundle.get("revision"), bool)
            or not isinstance(bundle.get("revision"), int) or bundle["revision"] < 0):
        raise ValueError("Unsupported action store backup format or revision.")
    integrity = bundle["integrity"]
    if (not isinstance(integrity, dict) or set(integrity) != {"algorithm", "digest"}
            or integrity.get("algorithm") != "sha256"
            or not isinstance(integrity.get("digest"), str)
            or not re.fullmatch(r"[0-9a-f]{64}", integrity["digest"])):
        raise ValueError("Action store backup integrity metadata is invalid.")
    try:
        encoded_size = len(json.dumps(bundle, ensure_ascii=False, sort_keys=True,
                                      separators=(",", ":"), allow_nan=False).encode("utf-8"))
    except (TypeError, ValueError, UnicodeError, RecursionError) as exc:
        raise ValueError("Action store backup cannot be serialized.") from exc
    if encoded_size > MAX_ACTION_STORE_BACKUP_BYTES:
        raise ValueError("Action store backup exceeds the supported size.")
    payload = {key: value for key, value in bundle.items() if key != "integrity"}
    try:
        expected_digest = _canonical_package_digest(payload)
    except (TypeError, ValueError, UnicodeError, RecursionError) as exc:
        raise ValueError("Action store backup cannot be canonicalized.") from exc
    if not hmac.compare_digest(expected_digest, integrity["digest"]):
        raise ValueError("Action store backup integrity check failed.")
    raw_actions = bundle["actions"]
    if not isinstance(raw_actions, list) or len(raw_actions) > MAX_ACTIONS:
        raise ValueError("Action store backup action list is invalid.")
    actions = [validate_action_definition(item) for item in raw_actions]
    ids = [item["id"].casefold() for item in actions]
    if len(set(ids)) != len(ids):
        raise ValueError("Action store backup contains duplicate action IDs.")
    return bundle["revision"], actions


class ActionDefinitionStore:
    """Atomic versioned action store with revision-checked CRUD operations."""

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self._lock = threading.RLock()

    def _read(self) -> dict[str, Any]:
        try:
            with self.path.open("rb") as handle:
                encoded = handle.read(MAX_ACTION_STORE_FILE_BYTES + 1)
        except FileNotFoundError:
            return {"schema_version": ACTION_STORE_SCHEMA_VERSION, "revision": 0, "actions": []}
        except OSError as exc:
            raise ValueError("Stored action definitions are unreadable.") from exc
        if len(encoded) > MAX_ACTION_STORE_FILE_BYTES:
            raise ValueError("Stored action definitions exceed the supported file size.")
        def reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
            result: dict[str, Any] = {}
            for key, value in pairs:
                if key in result:
                    raise ValueError("Stored action definitions contain duplicate JSON object keys.")
                result[key] = value
            return result

        try:
            def reject_nonstandard_constant(value: str) -> Any:
                raise ValueError(f"Stored action definitions contain non-standard JSON constant: {value}.")

            raw = json.loads(
                encoded.decode("utf-8"),
                object_pairs_hook=reject_duplicate_keys,
                parse_constant=reject_nonstandard_constant,
            )
        except (UnicodeError, json.JSONDecodeError, ValueError, RecursionError) as exc:
            raise ValueError("Stored action definitions are unreadable.") from exc
        if (not isinstance(raw, dict) or type(raw.get("schema_version")) is not int
                or raw.get("schema_version") != ACTION_STORE_SCHEMA_VERSION
                or isinstance(raw.get("revision"), bool) or not isinstance(raw.get("revision"), int)
                or raw["revision"] < 0 or not isinstance(raw.get("actions"), list)
                or len(raw["actions"]) > MAX_ACTIONS):
            raise ValueError("Stored action definition document is invalid.")
        actions = [validate_action_definition(item) for item in raw["actions"]]
        ids = [item["id"].casefold() for item in actions]
        if len(set(ids)) != len(ids):
            raise ValueError("Stored action definitions contain duplicate IDs.")
        return {"schema_version": ACTION_STORE_SCHEMA_VERSION, "revision": raw["revision"], "actions": actions}

    def _write(self, document: dict[str, Any]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd, temporary = tempfile.mkstemp(prefix=".native-actions-", dir=self.path.parent)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                json.dump(document, handle, ensure_ascii=False, indent=2, allow_nan=False)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary, self.path)
            # Persist the directory entry as well as file contents so the atomic
            # replacement survives a host crash on filesystems that support it.
            if os.name == "posix":
                directory_fd = None
                try:
                    directory_fd = os.open(self.path.parent, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
                    os.fsync(directory_fd)
                except OSError as exc:
                    unsupported = {errno.EINVAL, errno.EBADF}
                    unsupported.update(value for value in (
                        getattr(errno, "ENOTSUP", None),
                        getattr(errno, "EOPNOTSUPP", None),
                    ) if value is not None)
                    if exc.errno not in unsupported:
                        raise
                finally:
                    if directory_fd is not None:
                        os.close(directory_fd)
        finally:
            try:
                os.unlink(temporary)
            except FileNotFoundError:
                pass

    def export_group(self, group: Any) -> dict[str, Any]:
        group_name = _bounded_text(group, "Action group", 80)
        with self._lock:
            document = self._read()
            actions = [item for item in document["actions"] if item["group"] == group_name]
            if not actions:
                raise KeyError("group_not_found")
            package = {"format": "native-action-group", "schema_version": 1,
                       "group": group_name, "actions": actions}
            package["integrity"] = {"algorithm": "sha256",
                                    "digest": _canonical_package_digest(package)}
            encoded_size = len(json.dumps(package, ensure_ascii=False, sort_keys=True,
                                          separators=(",", ":"), allow_nan=False).encode("utf-8"))
            if encoded_size > MAX_ACTION_GROUP_PACKAGE_BYTES:
                raise ValueError("Action group package exceeds the supported 2 MiB export size.")
            return package

    def export_backup(self) -> dict[str, Any]:
        with self._lock:
            document = self._read()
            package = {"format": "native-action-store-backup", "schema_version": 1,
                       "revision": document["revision"], "actions": document["actions"]}
            package["integrity"] = {"algorithm": "sha256",
                                    "digest": _canonical_package_digest(package)}
            encoded_size = len(json.dumps(package, ensure_ascii=False, sort_keys=True,
                                          separators=(",", ":"), allow_nan=False).encode("utf-8"))
            if encoded_size > MAX_ACTION_STORE_BACKUP_BYTES:
                raise ValueError("Action store backup exceeds the supported export size.")
            return package

    def preview_backup_restore(self, bundle: Any, expected_revision: Any) -> dict[str, Any]:
        backup_revision, actions = _validated_action_store_backup(bundle)
        if (isinstance(expected_revision, bool) or not isinstance(expected_revision, int)
                or expected_revision < 0):
            raise ValueError("expected_revision must be a non-negative integer.")
        groups = {}
        for item in actions:
            group = item["group"]
            groups[group] = groups.get(group, 0) + 1
        with self._lock:
            document = self._read()
            if document["revision"] != expected_revision:
                raise RuntimeError("conflict")
        return {
            "valid": True,
            "integrity_verified": True,
            "backup_revision": backup_revision,
            "current_revision": expected_revision,
            "action_count": len(actions),
            "enabled_count": sum(1 for item in actions if item.get("enabled", True)),
            "disabled_count": sum(1 for item in actions if not item.get("enabled", True)),
            "groups": [{"name": name, "count": count} for name, count in sorted(groups.items(), key=lambda pair: pair[0].casefold())],
            "warning": "Restoration replaces the complete saved action collection. No actions are executed."
        }

    def restore_backup(self, bundle: Any, expected_revision: Any) -> dict[str, Any]:
        _, actions = _validated_action_store_backup(bundle)
        if (isinstance(expected_revision, bool) or not isinstance(expected_revision, int)
                or expected_revision < 0):
            raise ValueError("expected_revision must be a non-negative integer.")
        with self._lock:
            document = self._read()
            if document["revision"] != expected_revision:
                raise RuntimeError("conflict")
            restored = {"schema_version": ACTION_STORE_SCHEMA_VERSION,
                        "revision": document["revision"] + 1, "actions": actions}
            self._write(restored)
            return restored

    def preview_group_import(self, bundle: Any, *, conflict: str = "skip",
                              target_group: Any = None) -> dict[str, Any]:
        source_group, incoming, integrity_verified = _validated_group_package(bundle)
        if not isinstance(conflict, str) or conflict not in {"skip", "replace"}:
            raise ValueError("Conflict policy must be skip or replace.")
        destination = _bounded_text(target_group if target_group is not None else source_group,
                                    "Target group", 80)
        with self._lock:
            document = self._read()
            existing = {item["id"].casefold(): item for item in document["actions"]}
            added = replaced = skipped = 0
            summaries = []
            for item in incoming:
                current = existing.get(item["id"].casefold())
                outcome = "add" if current is None else ("replace" if conflict == "replace" else "skip")
                if outcome == "add":
                    added += 1
                elif outcome == "replace":
                    replaced += 1
                else:
                    skipped += 1
                summaries.append({
                    "id": item["id"], "name": item["name"], "outcome": outcome,
                    "trigger_count": len(item["triggers"]),
                    "subaction_count": len(item["subactions"]),
                    "enabled": item["enabled"],
                })
            if len(document["actions"]) + added > MAX_ACTIONS:
                raise ValueError("Import would exceed the maximum number of action definitions.")
            return {"valid": True, "revision": document["revision"], "source_group": source_group,
                    "target_group": destination, "conflict": conflict,
                    "action_count": len(incoming), "integrity_verified": integrity_verified,
                    "integrity_status": "verified" if integrity_verified else "legacy_unverified",
                    "imported": added, "replaced": replaced,
                    "skipped": skipped, "actions": summaries}

    def import_group(self, bundle: Any, expected_revision: Any, *,
                     conflict: str = "skip", target_group: Any = None) -> dict[str, Any]:
        source_group, incoming, integrity_verified = _validated_group_package(bundle)
        if not isinstance(conflict, str) or conflict not in {"skip", "replace"}:
            raise ValueError("Conflict policy must be skip or replace.")
        destination = _bounded_text(target_group if target_group is not None else source_group,
                                    "Target group", 80)
        if isinstance(expected_revision, bool) or not isinstance(expected_revision, int) or expected_revision < 0:
            raise ValueError("expected_revision must be a non-negative integer.")
        with self._lock:
            document = self._read()
            if document["revision"] != expected_revision:
                raise RuntimeError("conflict")
            existing = {item["id"].casefold(): index for index, item in enumerate(document["actions"])}
            added = replaced = skipped = 0
            result = list(document["actions"])
            for item in incoming:
                candidate = dict(item)
                candidate["group"] = destination
                index = existing.get(candidate["id"].casefold())
                if index is None:
                    if len(result) >= MAX_ACTIONS:
                        raise ValueError("Import would exceed the maximum number of action definitions.")
                    result.append(candidate)
                    existing[candidate["id"].casefold()] = len(result) - 1
                    added += 1
                elif conflict == "replace":
                    result[index] = candidate
                    replaced += 1
                else:
                    skipped += 1
            if added or replaced:
                document["actions"] = result
                document["revision"] += 1
                self._write(document)
            return {"revision": document["revision"], "actions": document["actions"],
                    "imported": added, "replaced": replaced, "skipped": skipped,
                    "group": destination, "integrity_verified": integrity_verified}


    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return self._read()

    def set_timer_state(self, action_id: Any, trigger_id: Any, state: Any) -> dict[str, Any]:
        """Enable, disable or toggle one timer.interval trigger atomically."""
        _validate_id(action_id, "Parent action id")
        _validate_id(trigger_id, "Target timer trigger id")
        if not isinstance(state, str) or state not in {"Enabled", "Disabled", "Toggle"}:
            raise ValueError("Timer state must be Enabled, Disabled or Toggle.")
        with self._lock:
            document = self._read()
            action = next((item for item in document["actions"]
                           if item["id"].casefold() == action_id.casefold()), None)
            if action is None:
                raise KeyError("action_not_found")
            matches = [trigger for trigger in action["triggers"]
                       if trigger["id"].casefold() == trigger_id.casefold()]
            if not matches:
                raise KeyError("trigger_not_found")
            if len(matches) != 1:
                raise ValueError("Timer trigger ID is ambiguous within the selected action.")
            target = matches[0]
            if target["type"] != "timer.interval":
                raise ValueError("Selected trigger is not a native interval timer.")
            enabled = not target["enabled"] if state == "Toggle" else state == "Enabled"
            if target["enabled"] != enabled:
                target["enabled"] = enabled
                document["revision"] += 1
                self._write(document)
            return {"revision": document["revision"], "action_id": action["id"],
                    "trigger_id": target["id"], "enabled": enabled}

    def set_file_tail_state(self, action_id: Any, trigger_id: Any, state: Any) -> dict[str, Any]:
        """Enable, disable or toggle one native file-tail trigger atomically."""
        _validate_id(action_id, "Parent action id")
        _validate_id(trigger_id, "Target file-tail trigger id")
        if not isinstance(state, str) or state not in {"Enabled", "Disabled", "Toggle"}:
            raise ValueError("File-tail state must be Enabled, Disabled or Toggle.")
        with self._lock:
            document = self._read()
            action = next((item for item in document["actions"] if item["id"].casefold() == action_id.casefold()), None)
            if action is None:
                raise KeyError("action_not_found")
            matches = [trigger for trigger in action["triggers"] if trigger["id"].casefold() == trigger_id.casefold()]
            if not matches:
                raise KeyError("trigger_not_found")
            if len(matches) != 1:
                raise ValueError("File-tail trigger ID is ambiguous within the selected action.")
            target = matches[0]
            if target["type"] != "file.tail":
                raise ValueError("Selected trigger is not a native file tail.")
            enabled = not target["enabled"] if state == "Toggle" else state == "Enabled"
            if target["enabled"] != enabled:
                target["enabled"] = enabled
                document["revision"] += 1
                self._write(document)
            return {"revision": document["revision"], "action_id": action["id"], "trigger_id": target["id"], "enabled": enabled}

    def set_trigger_state(self, action_id: Any, trigger_id: Any, state: Any) -> dict[str, Any]:
        """Enable, disable or toggle one uniquely identified trigger atomically."""
        _validate_id(action_id, "Parent action id")
        _validate_id(trigger_id, "Target trigger id")
        if not isinstance(state, str) or state not in {"Enabled", "Disabled", "Toggle"}:
            raise ValueError("Trigger state must be Enabled, Disabled or Toggle.")
        with self._lock:
            document = self._read()
            action = next((item for item in document["actions"]
                           if item["id"].casefold() == action_id.casefold()), None)
            if action is None:
                raise KeyError("action_not_found")
            matches = [trigger for trigger in action["triggers"]
                       if trigger["id"].casefold() == trigger_id.casefold()]
            if not matches:
                raise KeyError("trigger_not_found")
            if len(matches) != 1:
                raise ValueError("Trigger ID is ambiguous within the selected action.")
            target = matches[0]
            enabled = not target["enabled"] if state == "Toggle" else state == "Enabled"
            if target["enabled"] != enabled:
                target["enabled"] = enabled
                document["revision"] += 1
                self._write(document)
            return {"revision": document["revision"], "action_id": action["id"],
                    "trigger_id": target["id"], "enabled": enabled}

    def set_subaction_state(self, action_id: Any, subaction_id: Any, state: Any) -> dict[str, Any]:
        _validate_id(action_id, "Parent action id")
        _validate_id(subaction_id, "Target sub-action id")
        if not isinstance(state, str) or state not in {"Enabled", "Disabled", "Toggle"}:
            raise ValueError("Sub-action state must be Enabled, Disabled or Toggle.")
        with self._lock:
            document = self._read()
            action = next((item for item in document["actions"] if item["id"].casefold() == action_id.casefold()), None)
            if action is None:
                raise KeyError("action_not_found")
            matches = []
            def visit(steps):
                for step in steps:
                    if step["id"].casefold() == subaction_id.casefold():
                        matches.append(step)
                    visit(step.get("children", []))
                    visit(step.get("else_children", []))
            visit(action["subactions"])
            if not matches:
                raise KeyError("subaction_not_found")
            if len(matches) != 1:
                raise ValueError("Sub-action ID is ambiguous within the selected action.")
            target = matches[0]
            enabled = not target["enabled"] if state == "Toggle" else state == "Enabled"
            if target["enabled"] != enabled:
                target["enabled"] = enabled
                document["revision"] += 1
                self._write(document)
            return {"revision": document["revision"], "action_id": action["id"],
                    "subaction_id": target["id"], "enabled": enabled}

    def set_subaction_weight(self, action_id: Any, subaction_id: Any, weight: Any) -> dict[str, Any]:
        _validate_id(action_id, "Parent action id")
        _validate_id(subaction_id, "Target sub-action id")
        if isinstance(weight, bool) or not isinstance(weight, int) or not 1 <= weight <= 1_000_000:
            raise ValueError("Sub-action weight must be an integer from 1 to 1000000.")
        with self._lock:
            document = self._read()
            action = next((item for item in document["actions"] if item["id"].casefold() == action_id.casefold()), None)
            if action is None:
                raise KeyError("action_not_found")
            matches = []
            def visit(steps):
                for step in steps:
                    if step["id"].casefold() == subaction_id.casefold():
                        matches.append(step)
                    visit(step.get("children", []))
                    visit(step.get("else_children", []))
            visit(action["subactions"])
            if not matches:
                raise KeyError("subaction_not_found")
            if len(matches) != 1:
                raise ValueError("Sub-action ID is ambiguous within the selected action.")
            target = matches[0]
            if target["weight"] != weight:
                target["weight"] = weight
                document["revision"] += 1
                self._write(document)
            return {"revision": document["revision"], "action_id": action["id"],
                    "subaction_id": target["id"], "weight": weight}

    def get_action_state(self, action_id: Any) -> bool:
        _validate_id(action_id, "Target action id")
        with self._lock:
            action = next((item for item in self._read()["actions"]
                           if item["id"].casefold() == action_id.casefold()), None)
            if action is None:
                raise KeyError("action_not_found")
            return bool(action["enabled"] and action["options"]["enabled"])

    def set_action_state(self, action_id: Any, state: Any) -> dict[str, Any]:
        _validate_id(action_id, "Target action id")
        if not isinstance(state, str) or state not in {"Enabled", "Disabled", "Toggle"}:
            raise ValueError("Action state must be Enabled, Disabled or Toggle.")
        with self._lock:
            document = self._read()
            action = next((item for item in document["actions"]
                           if item["id"].casefold() == action_id.casefold()), None)
            if action is None:
                raise KeyError("action_not_found")
            enabled = not bool(action["enabled"] and action["options"]["enabled"]) if state == "Toggle" else state == "Enabled"
            if action["enabled"] != enabled or action["options"]["enabled"] != enabled:
                action["enabled"] = enabled
                action["options"]["enabled"] = enabled
                document["revision"] += 1
                self._write(document)
            return {"revision": document["revision"], "action_id": action["id"], "enabled": enabled}

    def get_action_group_state(self, group: Any) -> dict[str, Any]:
        name = _bounded_text(group, "Action group", 80)
        with self._lock:
            actions = [item for item in self._read()["actions"] if item["group"] == name]
            if not actions:
                raise KeyError("group_not_found")
            enabled = [item["id"] for item in actions if item["enabled"] and item["options"]["enabled"]]
            disabled = [item["id"] for item in actions if item["id"] not in enabled]
            state = 0 if not enabled else 1 if not disabled else 2
            return {"state": state, "enabled": enabled, "disabled": disabled}

    def set_action_group_state(self, group: Any, state: Any) -> dict[str, Any]:
        name = _bounded_text(group, "Action group", 80)
        if not isinstance(state, str) or state not in {"Enabled", "Disabled", "Toggle"}:
            raise ValueError("Action group state must be Enabled, Disabled or Toggle.")
        with self._lock:
            document = self._read()
            actions = [item for item in document["actions"] if item["group"] == name]
            if not actions:
                raise KeyError("group_not_found")
            changed = False
            for action in actions:
                current = bool(action["enabled"] and action["options"]["enabled"])
                enabled = not current if state == "Toggle" else state == "Enabled"
                if action["enabled"] != enabled or action["options"]["enabled"] != enabled:
                    action["enabled"] = enabled
                    action["options"]["enabled"] = enabled
                    changed = True
            if changed:
                document["revision"] += 1
                self._write(document)
            return {"revision": document["revision"], "group": name, "state": state,
                    "changed": changed, "action_count": len(actions)}

    def save_many(self, definitions: Any, expected_revision: Any) -> dict[str, Any]:
        """Validate and persist a set of action drafts in one revision-checked write."""
        if not isinstance(definitions, list) or len(definitions) > MAX_ACTIONS:
            raise ValueError("Action definitions must be a list of at most 2000 items.")
        if isinstance(expected_revision, bool) or not isinstance(expected_revision, int) or expected_revision < 0:
            raise ValueError("expected_revision must be a non-negative integer.")
        normalized = [validate_action_definition(item) for item in definitions]
        identifiers = [item["id"].casefold() for item in normalized]
        if len(set(identifiers)) != len(identifiers):
            raise ValueError("Action definitions contain duplicate IDs.")
        with self._lock:
            document = self._read()
            if document["revision"] != expected_revision:
                raise RuntimeError("conflict")
            actions = document["actions"]
            positions = {item["id"].casefold(): index for index, item in enumerate(actions)}
            additions = [item for item in normalized if item["id"].casefold() not in positions]
            if len(actions) + len(additions) > MAX_ACTIONS:
                raise ValueError("The maximum number of action definitions has been reached.")
            for item in normalized:
                key = item["id"].casefold()
                index = positions.get(key)
                if index is None:
                    positions[key] = len(actions)
                    actions.append(item)
                else:
                    actions[index] = item
            if normalized:
                document["revision"] += 1
                self._write(document)
            return document

    def save(self, definition: Any, expected_revision: Any) -> dict[str, Any]:
        normalized = validate_action_definition(definition)
        if isinstance(expected_revision, bool) or not isinstance(expected_revision, int) or expected_revision < 0:
            raise ValueError("expected_revision must be a non-negative integer.")
        with self._lock:
            document = self._read()
            if document["revision"] != expected_revision:
                raise RuntimeError("conflict")
            actions = document["actions"]
            index = next((i for i, item in enumerate(actions) if item["id"].casefold() == normalized["id"].casefold()), None)
            if index is None and len(actions) >= MAX_ACTIONS:
                raise ValueError("The maximum number of action definitions has been reached.")
            if index is None:
                actions.append(normalized)
            else:
                actions[index] = normalized
            document["revision"] += 1
            self._write(document)
            return document


    def duplicate(self, action_id: Any, new_id: Any, expected_revision: Any) -> dict[str, Any]:
        """Create a disabled copy with a fresh stable ID in one revision-checked write."""
        _validate_id(action_id, "Action id")
        _validate_id(new_id, "New action id")
        if isinstance(expected_revision, bool) or not isinstance(expected_revision, int) or expected_revision < 0:
            raise ValueError("expected_revision must be a non-negative integer.")
        with self._lock:
            document = self._read()
            if document["revision"] != expected_revision:
                raise RuntimeError("conflict")
            source = next((item for item in document["actions"]
                           if item["id"].casefold() == action_id.casefold()), None)
            if source is None:
                raise KeyError("action_not_found")
            if any(item["id"].casefold() == new_id.casefold() for item in document["actions"]):
                raise ValueError("The new action ID is already in use.")
            if len(document["actions"]) >= MAX_ACTIONS:
                raise ValueError("The maximum number of action definitions has been reached.")
            duplicate = json.loads(json.dumps(source, ensure_ascii=False, allow_nan=False))
            duplicate["id"] = new_id
            duplicate["name"] = _bounded_text(source["name"][:_NAME_MAX - 7] + " (Copy)",
                                               "Action name", _NAME_MAX)
            duplicate["enabled"] = False
            duplicate["options"]["enabled"] = False
            document["actions"].append(validate_action_definition(duplicate))
            document["revision"] += 1
            self._write(document)
            return document

    def delete(self, action_id: Any, expected_revision: Any) -> dict[str, Any]:
        _validate_id(action_id, "Action id")
        if isinstance(expected_revision, bool) or not isinstance(expected_revision, int) or expected_revision < 0:
            raise ValueError("expected_revision must be a non-negative integer.")
        with self._lock:
            document = self._read()
            if document["revision"] != expected_revision:
                raise RuntimeError("conflict")
            remaining = [item for item in document["actions"] if item["id"].casefold() != action_id.casefold()]
            if len(remaining) == len(document["actions"]):
                raise KeyError("action_not_found")
            document["actions"] = remaining
            document["revision"] += 1
            self._write(document)
            return document
