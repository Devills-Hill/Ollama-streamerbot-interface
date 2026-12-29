### P1 Native Twitch chat uses one validated settings snapshot per routing phase — December 29, 2026

- Found redundant settings-provider reads inside the event handler: deduplication reloaded settings after the initial validated routing read, and chat parsing reloaded them again after command/redeem admission had already refreshed and validated them.
- These independent reads could fail between stages of a single event and could classify/deduplicate the same event against different settings snapshots. The chat-path read was outside the command/redeem error boundary.
- Deduplication now receives the validated routing snapshot. Native Twitch chat processing reuses its validated command-admission snapshot; other chat providers reuse the initial routing snapshot.
- Added `test_native_chat_reuses_validated_settings_snapshot_through_routing` to prove the ordinary native chat workflow completes with exactly the two intended settings reads and does not perform the redundant third lookup.
- State: IMPLEMENTED — NOT VERIFIED. The test runner is unavailable in this session; execute the focused test and related runtime suite on the development host before changing this to VERIFIED COMPLETE.

### P1 Native Twitch chat fails closed when routing settings are unavailable — December 29, 2026

- Found that `_handle_event()` deliberately lets native Twitch chat continue after the initial settings read fails so the command/redeem admission boundary can record a retryable diagnostic. However, the same path dispatched the chat event to Native Actions before reaching that boundary.
- Native Action dispatch is now skipped whenever the initial routing-settings lookup failed or returned a malformed value. Command/redeem admission still records the existing authorization diagnostic and returns before inference.
- Added a focused regression asserting that settings failure neither dispatches a Native Action nor exposes the private settings exception.
- State: IMPLEMENTED — NOT VERIFIED. The development host/test runner is not accessible in this session; the focused test and full runtime suite remain required.

### P0 Twitch provider adapter import blocker — December 29, 2026

- Fixed a malformed string literal in channel-point redemption input validation that prevented `twitch_provider_adapter.py` from importing. Because `headless_runtime.py` imports this adapter, the syntax error blocked collection of the runtime regression suite.
- Control-character validation now explicitly permits tab, carriage return and newline while rejecting other C0 control characters.
- Verified on the project host after pulling `7109f12f7`: adapter/runtime `py_compile` succeeded and `HeadlessRuntimeTests::test_native_addressed_chat_binds_fragments_and_message_id_for_reply_queue` passed (1 passed). This confirms the handler hands the incoming message ID and viewer identity to reply-queue admission; inference and outbound Twitch delivery remain unverified.

### P0 Native Twitch addressed-chat reply routing — December 29, 2026

- Fixed an unbound local in the ordinary chat path: the handler used `message_data` for fragments and the incoming message ID without first binding it from the EventSub payload.
- A valid non-command Twitch chat message could therefore raise before trigger evaluation, preventing addressed messages from entering the reply queue and preventing non-addressed messages from completing normal transcript/activity handling.
- The handler now binds the validated message object once and uses its fragments/message ID for trigger detection and threaded reply admission.
- Added a regression test that routes an addressed native Twitch message through the event handler and verifies viewer identity and the incoming message ID reach the reply queue.
- Focused test execution is pending.

### P1 Native Action membership conditions — December 29, 2026

- Fixed a valid-condition execution path that read the condition outcome before initialization. This raised `UnboundLocalError` before recording the first step, so membership-group conditions (including verified Twitch actor membership) failed with only the generic action error.
- Valid condition evaluation now begins from a deterministic successful outcome; invalid configuration and lookup/comparison failures still override it and fail closed.
- Unexpected engine exceptions now emit only their exception class to the native execution logger. Exception text and action/provider payloads are deliberately excluded.
- Regression coverage includes verified viewer identity flowing through dispatch into a membership resolver, and a separate assertion that unexpected exception diagnostics do not leak exception text.
- Verified on the project host after pulling `f22daf44d`: `MembershipGroupContainsActionTests::test_dispatch_event_carries_verified_viewer_identity_into_membership_resolver` passed (1 passed). The test confirms the dispatch context retains the verified Twitch actor identity and the membership condition completes.

### P1 Native Action announcement template interpolation — December 29, 2026

- Fixed Twitch chat announcement interpolation to pass the execution argument and variable scopes required by the shared template resolver.
- The previous call passed an ExecutionContext as a single scope and failed before the announcement provider was invoked; this also broke the existing interpolation/safety regression.
- Focused Native Action regression execution is pending.

### P1 Native Action moderation ban template interpolation — December 29, 2026

- Fixed the permanent moderation action to interpolate its reason using the execution context's argument and variable scopes, matching the timeout executor's contract.
- The previous two-argument call raised before invoking the provider callback, causing ban actions to report an unknown outcome without attempting the requested moderation operation.
- Existing regression coverage asserts that timeout, ban and unban each reach the provider exactly once and that fatal transport outcomes remain ambiguous/non-retryable. Focused test execution is pending.

"""Runtime-owned bridge from saved action definitions to bounded execution queues.

Reviewed local primitives, bounded nested-action invocation and guarded provider chat
output are registered. Provider delivery is injected by the runtime and rechecked
against its safety interlocks at the transport boundary.
"""
from __future__ import annotations

import logging
import json
import hashlib
import math
import os
import random
import re
import tempfile
import threading
import uuid
from pathlib import Path
from contextlib import contextmanager
import time
from datetime import datetime, timezone
from typing import Any, Callable, Mapping

from action_definitions import ActionDefinitionStore, _ALLOWED_SUBACTION_TYPES
from action_execution import ActionExecutionEngine, ActionExecutionStatus, ExecutionBudget, ExecutionContext, SubActionExecutorRegistry, StepExecutionOutcome, register_core_scope_executors
from action_history import ActionExecutionHistoryStore
from action_queue import ActionQueueScheduler, QueueSchedulerError, QueueFullError
from action_trigger_router import NativeActionTriggerRouter
from provider_contracts import DeliveryResult, NormalizedEvent, OutboundMessage
from execution_variables import ExecutionArgumentStack, ExecutionVariableScope, interpolate_template, VariableLookup
from action_timer_scheduler import NativeActionTimerScheduler
from action_file_tail_scheduler import NativeActionFileTailScheduler
from action_file_watcher_scheduler import NativeActionFileWatcherScheduler
from action_file_watcher_registry import FileWatcherRegistry
from action_input_prompts import InputPromptBroker
from action_global_variables import GlobalVariableStore
from action_local_signals import LocalSignalBroker
from action_quotes import QuoteStore
from action_points import InsufficientPointsError, PointsStore
from membership_groups import MembershipGroupStore
from sub_counter import SubCounterStore


def _resolve_action_file_path(root: Path, relative: str) -> Path:
    """Resolve a relative sandbox path and reject existing symlink components.

    This is a best-effort check, not a defense against a hostile process racing
    filesystem mutations between validation and use.
    """
    if not isinstance(relative, str) or not relative.strip() or len(relative) > 512:
        raise ValueError("Invalid action file path.")
    normalized = relative.strip().replace("\\", "/")
    parts = normalized.split("/")
    if (normalized.startswith("/") or re.match(r"^[A-Za-z]:", normalized)
            or any(part in {"", ".", ".."} for part in parts)):
        raise ValueError("Action file path escapes its sandbox.")
    root_path = root.resolve(strict=True)
    if not root_path.is_dir():
        raise ValueError("Action file root is unavailable.")
    candidate = root_path
    for part in parts:
        candidate = candidate / part
        if candidate.is_symlink():
            raise ValueError("Symbolic links are not allowed in action file paths.")
    resolved = candidate.resolve(strict=False)
    resolved.relative_to(root_path)
    return resolved


def _valid_pinned_chat_read_result(result: Any) -> bool:
    """Require a real boolean for the provider's pinned-message presence flag."""
    return isinstance(result, dict) and type(result.get("found")) is bool


def _valid_twitch_record_list(result: Any, *, maximum: int = 100) -> bool:
    """Bound lookup collections and reject malformed record entries."""
    return isinstance(result, list) and len(result) <= maximum and all(
        isinstance(item, Mapping) for item in result
    )


def _valid_twitch_schedule(result: Any) -> bool:
    """Require a bounded, structurally valid stream schedule response."""
    if not isinstance(result, Mapping):
        return False
    segments = result.get("segments")
    cursor = result.get("cursor")
    return (
        _valid_twitch_record_list(segments, maximum=25)
        and (cursor is None or isinstance(cursor, str) and len(cursor) <= 512)
    )


def _valid_twitch_follower_record(item: Any) -> dict[str, str] | None:
    """Normalize a follower record only when identity and timestamp are trustworthy."""
    if not isinstance(item, Mapping):
        return None
    user_id, login, name, followed_at = (
        item.get("user_id"), item.get("login"), item.get("name"), item.get("followed_at")
    )
    if (not isinstance(user_id, str) or re.fullmatch(r"[0-9]{1,32}", user_id) is None
            or not isinstance(login, str) or re.fullmatch(r"[A-Za-z0-9_]{1,25}", login) is None
            or not isinstance(name, str) or not 1 <= len(name) <= 100
            or any(ord(char) < 32 or ord(char) == 127
                   or 0xD800 <= ord(char) <= 0xDFFF for char in name)
            or not isinstance(followed_at, str) or not 1 <= len(followed_at) <= 64):
        return None
    try:
        parsed = datetime.fromisoformat(followed_at.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None or parsed.utcoffset() is None or parsed > datetime.now(parsed.tzinfo):
        return None
    return {"userId": user_id, "login": login, "name": name, "followedAt": followed_at}



def _valid_twitch_subscriber_record(item: Any) -> dict[str, Any] | None:
    """Normalize subscriber identity fields before exposing them to workflows."""
    if not isinstance(item, Mapping):
        return None
    user_id, login, name, tier, is_gift = (
        item.get("user_id"), item.get("login"), item.get("name"),
        item.get("tier"), item.get("is_gift")
    )
    if (not isinstance(user_id, str) or re.fullmatch(r"[0-9]{1,32}", user_id) is None
            or not isinstance(login, str) or re.fullmatch(r"[A-Za-z0-9_]{1,25}", login) is None
            or not isinstance(name, str) or not 1 <= len(name) <= 100
            or any(ord(char) < 32 or ord(char) == 127
                   or 0xD800 <= ord(char) <= 0xDFFF for char in name)
            or not isinstance(tier, str) or tier not in {"1000", "2000", "3000"}
            or type(is_gift) is not bool):
        return None
    return {"userId": user_id, "login": login, "name": name,
            "tier": tier, "isGift": is_gift}

def _valid_twitch_channel_info(info: Any, broadcaster_id: str) -> bool:
    """Validate public channel metadata before exposing it to action variables."""
    if info is None or getattr(info, "broadcaster_id", None) != broadcaster_id:
        return False
    text_limits = {
        "broadcaster_name": 120, "broadcaster_language": 32,
        "game_id": 64, "game_name": 120, "title": 500,
    }
    for field, maximum in text_limits.items():
        value = getattr(info, field, None)
        if (not isinstance(value, str) or len(value) > maximum
                or any(ord(char) < 32 or ord(char) == 127
                       or 0xD800 <= ord(char) <= 0xDFFF for char in value)):
            return False
    delay = getattr(info, "delay", None)
    if type(delay) is not int or not 0 <= delay <= 900:
        return False
    for field in ("tags", "content_classification_labels"):
        values = getattr(info, field, None)
        if (not isinstance(values, (list, tuple)) or len(values) > 100
                or any(not isinstance(value, str) or len(value) > 64
                       or any(ord(char) < 32 or ord(char) == 127
                              or 0xD800 <= ord(char) <= 0xDFFF for char in value)
                       for value in values)):
            return False
    return type(getattr(info, "is_branded_content", None)) is bool


def _twitch_delivery_confirmed(result: Any) -> bool:
    """Accept success only from the expected native Twitch transport."""
    return (
        isinstance(result, DeliveryResult)
        and isinstance(result.provider, str)
        and result.provider.casefold() == "twitch"
        and isinstance(result.platform, str)
        and result.platform.casefold() == "twitch"
        and result.status == "sent"
    )


def _safety_check_allows(safety_check: Any) -> bool:
    """Treat every failure from a runtime authorization callback as denial."""
    if not callable(safety_check):
        return False
    try:
        result = safety_check()
    except BaseException:
        # Safety callbacks are extension/runtime boundaries. Even fatal
        # callback failures must never bypass the final side-effect interlock.
        return False
    return result is True


class NativeActionService:
    def __init__(
        self,
        definitions: ActionDefinitionStore,
        history: ActionExecutionHistoryStore,
        *,
        scheduler: ActionQueueScheduler | None = None,
        invocation_journal: Any | None = None,
        executors: SubActionExecutorRegistry | None = None,
        chat_sender: Callable[[OutboundMessage, Callable[[], bool]], DeliveryResult] | None = None,
        moderation_timeout: Callable[[str, int, str, Callable[[], bool]], DeliveryResult] | None = None,
        moderation_action: Callable[[str, str, str, Callable[[], bool]], DeliveryResult] | None = None,
        membership_group_resolver: Callable[[str, Mapping[str, Any]], bool] | None = None,
        membership_group_members: Callable[[str], list[dict[str, Any]]] | None = None,
        membership_group_store: MembershipGroupStore | None = None,
        sub_counter_store: SubCounterStore | None = None,
        file_root: Path | None = None,
        file_watcher_registry: FileWatcherRegistry | None = None,
        input_prompt_broker: InputPromptBroker | None = None,
        global_variable_store: GlobalVariableStore | None = None,
        random_source_factory: Callable[[], Any] | None = None,
        twitch_user_profile_lookup: Callable[..., Any] | None = None,
        twitch_channel_info_lookup: Callable[..., Any] | None = None,
        twitch_creator_goals_lookup: Callable[..., Any] | None = None,
        twitch_charity_campaign_lookup: Callable[..., Any] | None = None,
        twitch_stream_schedule_lookup: Callable[..., Any] | None = None,
        twitch_viewer_count_lookup: Callable[..., Any] | None = None,
        twitch_subscriber_count_lookup: Callable[..., Any] | None = None,
        twitch_follower_count_lookup: Callable[..., Any] | None = None,
        twitch_latest_follower_lookup: Callable[..., Any] | None = None,
        twitch_follow_age_lookup: Callable[..., Any] | None = None,
        twitch_recent_followers_lookup: Callable[..., Any] | None = None,
        twitch_recent_subscribers_lookup: Callable[..., Any] | None = None,
        twitch_channel_title_update: Callable[..., Any] | None = None,
        twitch_poll_create: Callable[..., Any] | None = None,
        twitch_poll_end: Callable[..., Any] | None = None,
        twitch_prediction_create: Callable[..., Any] | None = None,
        twitch_prediction_end: Callable[..., Any] | None = None,
        twitch_channel_branded_content_update: Callable[..., Any] | None = None,
        twitch_content_classification_labels_update: Callable[..., Any] | None = None,
        twitch_channel_category_update: Callable[..., Any] | None = None,
        twitch_channel_language_update: Callable[..., Any] | None = None,
        twitch_channel_tags_update: Callable[..., Any] | None = None,
        twitch_clip_create: Callable[..., Any] | None = None,
        twitch_stream_marker_create: Callable[..., Any] | None = None,
        twitch_shoutout_create: Callable[..., Any] | None = None,
        twitch_raid_create: Callable[..., Any] | None = None,
        twitch_raid_cancel: Callable[..., Any] | None = None,
        twitch_chat_message_delete: Callable[..., Any] | None = None,
        twitch_chat_clear: Callable[..., Any] | None = None,
        twitch_pinned_chat_mutation: Callable[..., Any] | None = None,
        twitch_pinned_chat_read: Callable[..., Any] | None = None,
        twitch_chat_announcement_send: Callable[..., Any] | None = None,
        twitch_chat_slow_mode_update: Callable[..., Any] | None = None,
        twitch_chat_mode_update: Callable[..., Any] | None = None,
        twitch_chat_color_update: Callable[..., Any] | None = None,
        twitch_blocked_term_update: Callable[..., Any] | None = None,
        twitch_automod_settings_update: Callable[..., Any] | None = None,
        twitch_automod_message_manage: Callable[..., Any] | None = None,
        twitch_custom_rewards_lookup: Callable[..., Any] | None = None,
        twitch_custom_reward_update: Callable[..., Any] | None = None,
        twitch_custom_reward_create: Callable[..., Any] | None = None,
        twitch_custom_reward_delete: Callable[..., Any] | None = None,
        twitch_redemption_update: Callable[..., Any] | None = None,
        twitch_redemptions_lookup: Callable[..., Any] | None = None,
    ) -> None:
        if not callable(getattr(definitions, "snapshot", None)):
            raise ValueError("A native action definition store is required.")
        if not callable(getattr(history, "append", None)):
            raise ValueError("A native action history store is required.")
        self.definitions = definitions
        self.history = history
        if scheduler is not None and invocation_journal is not None:
            raise ValueError("Provide either a scheduler or an invocation journal, not both.")
        self._owns_scheduler = scheduler is None
        self._invocation_journal = invocation_journal
        self.scheduler = scheduler or ActionQueueScheduler(invocation_journal=invocation_journal)
        self._scheduler_lock = threading.RLock()
        self._lifecycle_lock = threading.RLock()
        self._scheduler_stopped = False
        definition_path = getattr(self.definitions, "path", Path("data/action_definitions.json"))
        self.points_store = PointsStore(Path(definition_path).parent / "action-points" / "points.json")
        if membership_group_store is not None and not isinstance(membership_group_store, MembershipGroupStore):
            raise ValueError("Membership group store must be a MembershipGroupStore.")
        if sub_counter_store is not None and not isinstance(sub_counter_store, SubCounterStore):
            raise ValueError("Sub-counter store must be a SubCounterStore.")
        self.membership_group_store = membership_group_store or MembershipGroupStore(
            Path(definition_path).parent / "membership-groups" / "groups.json")
        self.sub_counter_store = sub_counter_store or SubCounterStore(
            Path(definition_path).parent / "sub-counter" / "counters.json")
        self.executors = executors if executors is not None else SubActionExecutorRegistry()
        # The application-owned default registry includes only reviewed,
        # invocation-local Core primitives plus the separately guarded native
        # executors below. Injected registries remain caller-controlled.
        if executors is None:
            register_core_scope_executors(self.executors)
        self._register_safe_native_executors()
        self.engine = ActionExecutionEngine(self.executors, history_store=self.history)
        self.trigger_router = NativeActionTriggerRouter()
        # Serialize only callbacks for the same verified delivery identity.
        # Refcounts keep waiting callbacks attached to the same lock while
        # completed keys are removed, so this registry remains bounded by
        # concurrently active deliveries rather than lifetime traffic.
        self._event_dispatch_locks: dict[str, list[Any]] = {}
        self._event_dispatch_locks_guard = threading.Lock()
        self._max_concurrent_event_dispatch_keys = 256
        self._event_dispatch_lock_timeout_seconds = 5.0
        self.chat_sender = chat_sender
        self.moderation_timeout = moderation_timeout
        self.moderation_action = moderation_action
        if membership_group_resolver is not None and not callable(membership_group_resolver):
            raise ValueError("Membership group resolver must be callable.")
        self.membership_group_resolver = (
            membership_group_resolver
            if membership_group_resolver is not None
            else self._resolve_membership_group_condition
        )
        if membership_group_members is not None and not callable(membership_group_members):
            raise ValueError("Membership group member resolver must be callable.")
        self.membership_group_members = (
            membership_group_members
            if membership_group_members is not None
            else self._resolve_membership_group_members
        )
        if file_root is not None and not isinstance(file_root, Path):
            raise ValueError("Native action file root must be a pathlib Path.")
        self.file_root = file_root.resolve(strict=False) if file_root is not None else None
        self._file_io_lock = threading.RLock()
        if input_prompt_broker is not None and not isinstance(input_prompt_broker, InputPromptBroker):
            raise ValueError("Input prompt broker must be an InputPromptBroker.")
        self.input_prompt_broker = input_prompt_broker or InputPromptBroker()
        self.local_signal_broker = LocalSignalBroker()
        self.quote_store = QuoteStore(Path(definition_path).parent / "action-quotes" / "quotes.json")
        if global_variable_store is not None and not isinstance(global_variable_store, GlobalVariableStore):
            raise ValueError("Global variable store must be a GlobalVariableStore.")
        self.global_variable_store = global_variable_store or GlobalVariableStore(Path(definition_path).parent / "action-global-variables" / "globals.json")
        if random_source_factory is not None and not callable(random_source_factory):
            raise ValueError("Native action random source factory must be callable.")
        self.random_source_factory = random_source_factory or random.SystemRandom
        if twitch_user_profile_lookup is not None and not callable(twitch_user_profile_lookup):
            raise ValueError("Twitch user profile lookup must be callable.")
        self.twitch_user_profile_lookup = twitch_user_profile_lookup
        if twitch_channel_info_lookup is not None and not callable(twitch_channel_info_lookup):
            raise ValueError("Twitch channel information lookup must be callable.")
        self.twitch_channel_info_lookup = twitch_channel_info_lookup
        self.twitch_creator_goals_lookup = twitch_creator_goals_lookup
        if twitch_charity_campaign_lookup is not None and not callable(twitch_charity_campaign_lookup):
            raise ValueError("Twitch charity campaign lookup must be callable.")
        self.twitch_charity_campaign_lookup = twitch_charity_campaign_lookup
        if twitch_stream_schedule_lookup is not None and not callable(twitch_stream_schedule_lookup): raise ValueError("Twitch stream schedule lookup must be callable.")
        self.twitch_stream_schedule_lookup = twitch_stream_schedule_lookup
        if twitch_channel_title_update is not None and not callable(twitch_channel_title_update):
            raise ValueError("Twitch channel title updater must be callable.")
        self.twitch_channel_title_update = twitch_channel_title_update
        if twitch_poll_create is not None and not callable(twitch_poll_create): raise ValueError("Twitch poll creator must be callable.")
        self.twitch_poll_create = twitch_poll_create
        if twitch_poll_end is not None and not callable(twitch_poll_end): raise ValueError("Twitch poll terminator must be callable.")
        self.twitch_poll_end = twitch_poll_end
        for _name, _callback in (("prediction creator", twitch_prediction_create), ("prediction resolver", twitch_prediction_end)):
            if _callback is not None and not callable(_callback):
                raise ValueError(f"Twitch {_name} must be callable.")
        self.twitch_prediction_create = twitch_prediction_create
        self.twitch_prediction_end = twitch_prediction_end
        if twitch_channel_branded_content_update is not None and not callable(twitch_channel_branded_content_update): raise ValueError("Twitch branded-content updater must be callable.")
        self.twitch_channel_branded_content_update = twitch_channel_branded_content_update
        if twitch_content_classification_labels_update is not None and not callable(twitch_content_classification_labels_update): raise ValueError("Twitch content-classification updater must be callable.")
        self.twitch_content_classification_labels_update = twitch_content_classification_labels_update
        if twitch_channel_category_update is not None and not callable(twitch_channel_category_update): raise ValueError("Twitch channel category updater must be callable.")
        self.twitch_channel_category_update = twitch_channel_category_update
        if twitch_channel_language_update is not None and not callable(twitch_channel_language_update): raise ValueError("Twitch channel language updater must be callable.")
        self.twitch_channel_language_update = twitch_channel_language_update
        if twitch_channel_tags_update is not None and not callable(twitch_channel_tags_update): raise ValueError('Twitch channel tags updater must be callable.')
        self.twitch_channel_tags_update = twitch_channel_tags_update
        if twitch_clip_create is not None and not callable(twitch_clip_create): raise ValueError("Twitch clip creator must be callable.")
        self.twitch_clip_create = twitch_clip_create
        if twitch_stream_marker_create is not None and not callable(twitch_stream_marker_create): raise ValueError("Twitch stream marker creator must be callable.")
        self.twitch_stream_marker_create = twitch_stream_marker_create
        if twitch_shoutout_create is not None and not callable(twitch_shoutout_create):
            raise ValueError("Twitch shoutout creator must be callable.")
        self.twitch_shoutout_create = twitch_shoutout_create
        if twitch_raid_create is not None and not callable(twitch_raid_create):
            raise ValueError("Twitch raid creator must be callable.")
        self.twitch_raid_create = twitch_raid_create
        if twitch_raid_cancel is not None and not callable(twitch_raid_cancel): raise ValueError("Twitch raid canceller must be callable.")
        self.twitch_raid_cancel = twitch_raid_cancel
        if twitch_chat_message_delete is not None and not callable(twitch_chat_message_delete):
            raise ValueError("Twitch chat-message deleter must be callable.")
        self.twitch_chat_message_delete = twitch_chat_message_delete
        if twitch_chat_clear is not None and not callable(twitch_chat_clear):
            raise ValueError("Twitch chat clearer must be callable.")
        self.twitch_chat_clear = twitch_chat_clear
        if twitch_pinned_chat_mutation is not None and not callable(twitch_pinned_chat_mutation):
            raise ValueError("Twitch pinned-chat mutator must be callable.")
        self.twitch_pinned_chat_mutation = twitch_pinned_chat_mutation
        if twitch_pinned_chat_read is not None and not callable(twitch_pinned_chat_read):
            raise ValueError("Twitch pinned-chat reader must be callable.")
        self.twitch_pinned_chat_read = twitch_pinned_chat_read
        if twitch_chat_announcement_send is not None and not callable(twitch_chat_announcement_send):
            raise ValueError("Twitch announcement sender must be callable.")
        self.twitch_chat_announcement_send = twitch_chat_announcement_send
        if twitch_chat_slow_mode_update is not None and not callable(twitch_chat_slow_mode_update):
            raise ValueError("Twitch slow mode updater must be callable.")
        self.twitch_chat_slow_mode_update = twitch_chat_slow_mode_update
        if twitch_chat_mode_update is not None and not callable(twitch_chat_mode_update):
            raise ValueError("Twitch chat mode updater must be callable.")
        self.twitch_chat_mode_update = twitch_chat_mode_update
        if twitch_chat_color_update is not None and not callable(twitch_chat_color_update):
            raise ValueError("Twitch chat color updater must be callable.")
        self.twitch_chat_color_update = twitch_chat_color_update
        if twitch_blocked_term_update is not None and not callable(twitch_blocked_term_update):
            raise ValueError("Twitch blocked-term updater must be callable.")
        self.twitch_blocked_term_update = twitch_blocked_term_update
        if twitch_automod_settings_update is not None and not callable(twitch_automod_settings_update):
            raise ValueError("Twitch AutoMod settings updater must be callable.")
        self.twitch_automod_settings_update = twitch_automod_settings_update
        if twitch_automod_message_manage is not None and not callable(twitch_automod_message_manage):
            raise ValueError("Twitch AutoMod message manager must be callable.")
        self.twitch_automod_message_manage = twitch_automod_message_manage
        for _name, _callback in (("custom reward lookup", twitch_custom_rewards_lookup), ("custom reward updater", twitch_custom_reward_update), ("custom reward creator", twitch_custom_reward_create), ("custom reward deleter", twitch_custom_reward_delete), ("redemption updater", twitch_redemption_update), ("redemption lookup", twitch_redemptions_lookup)):
            if _callback is not None and not callable(_callback):
                raise ValueError(f"Twitch {_name} must be callable.")
        self.twitch_custom_rewards_lookup = twitch_custom_rewards_lookup
        self.twitch_custom_reward_update = twitch_custom_reward_update
        self.twitch_custom_reward_create = twitch_custom_reward_create
        self.twitch_custom_reward_delete = twitch_custom_reward_delete
        self.twitch_redemption_update = twitch_redemption_update
        self.twitch_redemptions_lookup = twitch_redemptions_lookup
        if twitch_viewer_count_lookup is not None and not callable(twitch_viewer_count_lookup):
            raise ValueError("Twitch viewer-count lookup must be callable.")
        self.twitch_viewer_count_lookup = twitch_viewer_count_lookup
        if twitch_subscriber_count_lookup is not None and not callable(twitch_subscriber_count_lookup):
            raise ValueError("Twitch subscriber-count lookup must be callable.")
        self.twitch_subscriber_count_lookup = twitch_subscriber_count_lookup
        if twitch_follower_count_lookup is not None and not callable(twitch_follower_count_lookup):
            raise ValueError("Twitch follower-count lookup must be callable.")
        self.twitch_follower_count_lookup = twitch_follower_count_lookup
        if twitch_latest_follower_lookup is not None and not callable(twitch_latest_follower_lookup):
            raise ValueError("Twitch latest-follower lookup must be callable.")
        self.twitch_latest_follower_lookup = twitch_latest_follower_lookup
        if twitch_follow_age_lookup is not None and not callable(twitch_follow_age_lookup):
            raise ValueError("Twitch follow-age lookup must be callable.")
        self.twitch_follow_age_lookup = twitch_follow_age_lookup
        if twitch_recent_followers_lookup is not None and not callable(twitch_recent_followers_lookup):
            raise ValueError("Twitch recent-followers lookup must be callable.")
        self.twitch_recent_followers_lookup = twitch_recent_followers_lookup
        if twitch_recent_subscribers_lookup is not None and not callable(twitch_recent_subscribers_lookup):
            raise ValueError("Twitch recent-subscribers lookup must be callable.")
        self.twitch_recent_subscribers_lookup = twitch_recent_subscribers_lookup
        self.timer_scheduler = NativeActionTimerScheduler(self.definitions, self.submit, active_check=lambda action_id: self.scheduler.is_action_active(action_id))
        self.file_tail_scheduler = NativeActionFileTailScheduler(self.definitions, self.file_root, self.submit)
        self.file_watcher_scheduler = NativeActionFileWatcherScheduler(self.definitions, self.file_root, self.submit, registry=file_watcher_registry)

    def _register_safe_native_executors(self) -> None:
        """Register native executors with shared runtime safety boundaries."""
        def execution_safety_check(context: ExecutionContext, cancellation: threading.Event,
                                   safety_check: Any):
            """Recheck cancellation and the root deadline at the final side-effect boundary."""
            budget = context.metadata.get("_native_action_execution_budget")

            def allowed() -> bool:
                if cancellation.is_set():
                    return False
                if isinstance(budget, ExecutionBudget) and time.monotonic() >= budget.deadline:
                    return False
                return _safety_check_allows(safety_check)

            return allowed

        def moderation_timeout(config: Mapping[str, Any], context: ExecutionContext, cancellation: threading.Event):
            if cancellation.is_set() or not callable(self.moderation_timeout):
                return StepExecutionOutcome("Moderation is unavailable or execution was cancelled.")
            snapshot = context.arguments.snapshot()
            actor_id = snapshot.get("actor_id")
            duration = config.get("duration_seconds")
            reason = config.get("reason", "")
            safety_check = context.metadata.get("_native_action_safety_check")
            if (not isinstance(actor_id, str) or not actor_id.strip() or len(actor_id) > 256
                    or isinstance(duration, bool) or not isinstance(duration, int)
                    or not 1 <= duration <= 1_209_600
                    or not isinstance(reason, str) or len(reason) > 500
                    or not callable(safety_check)
                    or not _safety_check_allows(safety_check)):
                return StepExecutionOutcome("Moderation target or runtime authorization is unavailable.")
            final_safety_check = execution_safety_check(context, cancellation, safety_check)
            try:
                rendered_reason = interpolate_template(reason, context.arguments, context.variables)
                if not final_safety_check():
                    return StepExecutionOutcome("Runtime safety interlocks no longer permit moderation.")
                result = self.moderation_timeout(actor_id, duration, rendered_reason, final_safety_check)
            except BaseException as exc:
                # The provider may have applied the operation before a fatal
                # transport interruption. Preserve ambiguity and never retry
                # a potentially duplicated moderation side effect.
                return StepExecutionOutcome(
                    "Moderation outcome is unknown "
                    f"({type(exc).__name__}); do not retry automatically."
                )
            if not _twitch_delivery_confirmed(result):
                detail = result.detail if isinstance(result, DeliveryResult) else "No verified delivery result."
                return StepExecutionOutcome(detail or "Twitch did not confirm the timeout.")
            return StepExecutionOutcome(result={
                "provider": result.provider, "platform": result.platform,
                "status": result.status, "deliveryId": result.delivery_id,
                "operation": "timeout", "durationSeconds": duration,
            }, has_result=True)

        def moderation_action(operation: str, config: Mapping[str, Any], context: ExecutionContext,
                              cancellation: threading.Event):
            if cancellation.is_set() or not callable(self.moderation_action):
                return StepExecutionOutcome("Moderation is unavailable or execution was cancelled.")
            arguments = context.arguments.snapshot()
            actor_id = arguments.get("actor_id")
            reason = config.get("reason", "")
            safety_check = context.metadata.get("_native_action_safety_check")
            # Permanent moderation must be an explicit chat-command action.
            # In particular, unban must not be reachable from an arbitrary event
            # (for example a follow, reward redemption, or timer trigger).
            command_context_valid = (
                arguments.get("event_type") == "channel.chat.message"
                and arguments.get("matched_trigger_types") == ["chat.command"]
            ) if operation in {"ban", "unban"} else True
            if (not isinstance(actor_id, str) or not actor_id.strip() or len(actor_id) > 256
                    or not isinstance(reason, str) or not command_context_valid
                    or not callable(safety_check) or not _safety_check_allows(safety_check)):
                return StepExecutionOutcome("Moderation target or runtime authorization is unavailable.")
            final_safety_check = execution_safety_check(context, cancellation, safety_check)
            try:
                rendered_reason = interpolate_template(reason, context) if operation == "ban" else ""
                if not final_safety_check():
                    return StepExecutionOutcome("Runtime safety interlocks no longer permit moderation.")
                result = self.moderation_action(operation, actor_id, rendered_reason, final_safety_check)
            except BaseException as exc:
                # The provider may have applied the operation before a fatal
                # transport interruption. Preserve ambiguity and never retry
                # a potentially duplicated moderation side effect.
                return StepExecutionOutcome(
                    "Moderation outcome is unknown "
                    f"({type(exc).__name__}); do not retry automatically."
                )
            if not _twitch_delivery_confirmed(result):
                detail = result.detail if isinstance(result, DeliveryResult) else "No verified delivery result."
                return StepExecutionOutcome(detail or "Twitch did not confirm the moderation operation.")
            return StepExecutionOutcome(result={
                "provider": result.provider, "platform": result.platform,
                "status": result.status, "deliveryId": result.delivery_id,
                "operation": operation,
            }, has_result=True)

        def moderation_ban(config: Mapping[str, Any], context: ExecutionContext, cancellation: threading.Event):
            return moderation_action("ban", config, context, cancellation)

        def moderation_unban(config: Mapping[str, Any], context: ExecutionContext, cancellation: threading.Event):
            return moderation_action("unban", config, context, cancellation)

        def twitch_shoutout(config: Mapping[str, Any], context: ExecutionContext,
                            cancellation: threading.Event):
            """Send a Twitch shoutout through the runtime's authenticated API adapter."""
            if cancellation.is_set() or not callable(self.twitch_shoutout_create):
                return StepExecutionOutcome("Twitch shoutout is unavailable or execution was cancelled.")
            arguments = context.arguments.snapshot()
            broadcaster_id = arguments.get("broadcaster_id")
            moderator_id = arguments.get("moderator_id")
            target_user_id = config.get("user_id")
            safety_check = context.metadata.get("_native_action_safety_check")
            if (not isinstance(broadcaster_id, str) or not broadcaster_id.isascii()
                    or not broadcaster_id.isdecimal() or not 1 <= len(broadcaster_id) <= 32
                    or not isinstance(moderator_id, str) or not moderator_id.isascii()
                    or not moderator_id.isdecimal() or not 1 <= len(moderator_id) <= 32
                    or not isinstance(target_user_id, str) or not target_user_id.isascii()
                    or not target_user_id.isdecimal() or not 1 <= len(target_user_id) <= 32
                    or target_user_id == broadcaster_id
                    or not callable(safety_check) or not _safety_check_allows(safety_check)):
                return StepExecutionOutcome("Shoutout target or runtime moderator authorization is unavailable.")
            final_safety_check = execution_safety_check(context, cancellation, safety_check)
            try:
                if not final_safety_check():
                    return StepExecutionOutcome("Runtime safety interlocks no longer permit shoutouts.")
                result = self.twitch_shoutout_create(
                    broadcaster_id, moderator_id, target_user_id, final_safety_check,
                )
            except BaseException as exc:
                return StepExecutionOutcome(
                    "Twitch shoutout outcome is unknown "
                    f"({type(exc).__name__}); do not retry automatically."
                )
            if not _twitch_delivery_confirmed(result):
                detail = result.detail if isinstance(result, DeliveryResult) else "No verified delivery result."
                return StepExecutionOutcome(detail or "Twitch did not confirm the shoutout.")
            return StepExecutionOutcome(result={
                "provider": result.provider, "platform": result.platform,
                "status": result.status, "deliveryId": result.delivery_id,
                "operation": "shoutout", "targetUserId": target_user_id,
            }, has_result=True)


        def twitch_raid(config: Mapping[str, Any], context: ExecutionContext,
                        cancellation: threading.Event):
            """Start a Twitch raid through the runtime's authenticated API adapter."""
            if cancellation.is_set() or not callable(self.twitch_raid_create):
                return StepExecutionOutcome("Twitch raid is unavailable or execution was cancelled.")
            arguments = context.arguments.snapshot()
            broadcaster_id = arguments.get("broadcaster_id")
            target_user_id = config.get("user_id")
            safety_check = context.metadata.get("_native_action_safety_check")
            if (not isinstance(broadcaster_id, str) or not broadcaster_id.strip()
                    or len(broadcaster_id) > 256
                    or not isinstance(target_user_id, str) or not target_user_id.isascii()
                    or not target_user_id.isdecimal() or not 1 <= len(target_user_id) <= 32
                    or target_user_id == broadcaster_id
                    or not callable(safety_check) or not _safety_check_allows(safety_check)):
                return StepExecutionOutcome("Raid target or runtime authorization is unavailable.")
            final_safety_check = execution_safety_check(context, cancellation, safety_check)
            try:
                if not final_safety_check():
                    return StepExecutionOutcome("Runtime safety interlocks no longer permit raids.")
                result = self.twitch_raid_create(
                    broadcaster_id, target_user_id, final_safety_check,
                )
            except BaseException as exc:
                return StepExecutionOutcome(
                    "Twitch raid outcome is unknown "
                    f"({type(exc).__name__}); do not retry automatically."
                )
            if not _twitch_delivery_confirmed(result):
                detail = result.detail if isinstance(result, DeliveryResult) else "No verified delivery result."
                return StepExecutionOutcome(detail or "Twitch did not confirm the raid.")
            return StepExecutionOutcome(result={
                "provider": result.provider, "platform": result.platform,
                "status": result.status, "deliveryId": result.delivery_id,
                "operation": "raid", "targetUserId": target_user_id,
            }, has_result=True)

        def twitch_raid_cancel(config: Mapping[str, Any], context: ExecutionContext, cancellation: threading.Event):
            """Cancel the active broadcaster's pending Twitch raid."""
            if cancellation.is_set() or not callable(self.twitch_raid_cancel): return StepExecutionOutcome("Twitch raid cancellation is unavailable or execution was cancelled.")
            broadcaster_id = context.arguments.snapshot().get("broadcaster_id")
            safety_check = context.metadata.get("_native_action_safety_check")
            if not isinstance(broadcaster_id, str) or not broadcaster_id.isascii() or not broadcaster_id.isdecimal() or not 1 <= len(broadcaster_id) <= 32 or not callable(safety_check) or not _safety_check_allows(safety_check):
                return StepExecutionOutcome("Raid broadcaster or runtime authorization is unavailable.")
            final_safety_check = execution_safety_check(context, cancellation, safety_check)
            try:
                if not final_safety_check(): return StepExecutionOutcome("Runtime safety interlocks no longer permit raid cancellation.")
                result = self.twitch_raid_cancel(broadcaster_id, final_safety_check)
            except BaseException as exc: return StepExecutionOutcome(f"Raid cancellation outcome is unknown ({type(exc).__name__}); check Twitch before retrying.")
            if not _twitch_delivery_confirmed(result):
                detail = result.detail if isinstance(result, DeliveryResult) else "No verified cancellation result."
                return StepExecutionOutcome(detail or "Twitch did not confirm raid cancellation.")
            return StepExecutionOutcome(result={"provider": result.provider, "platform": result.platform, "status": result.status, "deliveryId": result.delivery_id, "operation": "raid_cancelled"}, has_result=True)


        def twitch_chat_message_delete(config: Mapping[str, Any], context: ExecutionContext,
                                     cancellation: threading.Event):
            """Delete one explicitly configured Twitch chat message."""
            if cancellation.is_set() or not callable(self.twitch_chat_message_delete):
                return StepExecutionOutcome("Twitch chat deletion is unavailable or execution was cancelled.")
            arguments = context.arguments.snapshot()
            broadcaster_id = arguments.get("broadcaster_id")
            moderator_id = arguments.get("moderator_id")
            message_id = config.get("message_id")
            safety_check = context.metadata.get("_native_action_safety_check")
            if (not isinstance(broadcaster_id, str) or not broadcaster_id.strip()
                    or not isinstance(moderator_id, str) or not moderator_id.strip()
                    or not isinstance(message_id, str) or not message_id.isascii()
                    or not message_id.isdecimal() or len(message_id) > 32
                    or not callable(safety_check) or not _safety_check_allows(safety_check)):
                return StepExecutionOutcome("Chat message ID or runtime authorization is unavailable.")
            final_safety_check = execution_safety_check(context, cancellation, safety_check)
            try:
                if not final_safety_check():
                    return StepExecutionOutcome("Runtime safety interlocks no longer permit chat deletion.")
                result = self.twitch_chat_message_delete(
                    broadcaster_id, moderator_id, message_id, final_safety_check,
                )
            except BaseException as exc:
                return StepExecutionOutcome(
                    "Twitch chat deletion outcome is unknown "
                    f"({type(exc).__name__}); do not retry automatically."
                )
            if not _twitch_delivery_confirmed(result):
                detail = result.detail if isinstance(result, DeliveryResult) else "No verified delivery result."
                return StepExecutionOutcome(detail or "Twitch did not confirm chat deletion.")
            return StepExecutionOutcome(result={
                "provider": result.provider, "platform": result.platform,
                "status": result.status, "deliveryId": result.delivery_id,
                "operation": "chat_message_delete", "messageId": message_id,
            }, has_result=True)

        def twitch_chat_clear(config: Mapping[str, Any], context: ExecutionContext,
                              cancellation: threading.Event):
            """Clear channel chat only after an explicit destructive confirmation."""
            if cancellation.is_set() or not callable(self.twitch_chat_clear):
                return StepExecutionOutcome("Twitch chat clearing is unavailable or execution was cancelled.")
            arguments = context.arguments.snapshot()
            broadcaster_id, moderator_id = arguments.get("broadcaster_id"), arguments.get("moderator_id")
            safety_check = context.metadata.get("_native_action_safety_check")
            if (config.get("confirm") is not True
                    or not isinstance(broadcaster_id, str) or not broadcaster_id.isascii()
                    or not broadcaster_id.isdecimal() or not 1 <= len(broadcaster_id) <= 32
                    or not isinstance(moderator_id, str) or not moderator_id.isascii()
                    or not moderator_id.isdecimal() or not 1 <= len(moderator_id) <= 32
                    or not callable(safety_check) or not _safety_check_allows(safety_check)):
                return StepExecutionOutcome("Chat clear requires explicit confirmation and valid runtime moderator authorization.")
            final_safety_check = execution_safety_check(context, cancellation, safety_check)
            try:
                if not final_safety_check():
                    return StepExecutionOutcome("Runtime safety interlocks no longer permit chat clearing.")
                result = self.twitch_chat_clear(broadcaster_id, moderator_id, final_safety_check)
            except BaseException as exc:
                return StepExecutionOutcome(f"Twitch chat clear outcome is unknown ({type(exc).__name__}); do not retry automatically.")
            if not _twitch_delivery_confirmed(result):
                detail = result.detail if isinstance(result, DeliveryResult) else "No verified clear result."
                return StepExecutionOutcome(detail or "Twitch did not confirm chat clearing.")
            return StepExecutionOutcome(result={
                "provider": result.provider, "platform": result.platform,
                "status": result.status, "deliveryId": result.delivery_id,
                "operation": "chat_clear",
            }, has_result=True)

        def twitch_get_pinned_chat_message(config: Mapping[str, Any], context: ExecutionContext,
                                           cancellation: threading.Event):
            if cancellation.is_set() or not callable(self.twitch_pinned_chat_read):
                return StepExecutionOutcome("Twitch pinned-message read is unavailable or cancelled.")
            args = context.arguments.snapshot()
            broadcaster_id, moderator_id = args.get("broadcaster_id"), args.get("moderator_id")
            base = config.get("variable_name", "twitchPinnedMessage")
            if (not isinstance(base, str) or not base or len(base) > 64
                    or not (base[0].isalpha() or base[0] == "_")
                    or any(not (ch.isalnum() or ch == "_") for ch in base)
                    or not isinstance(broadcaster_id, str) or not broadcaster_id.isascii()
                    or not broadcaster_id.isdecimal() or not 1 <= len(broadcaster_id) <= 32
                    or not isinstance(moderator_id, str) or not moderator_id.isascii()
                    or not moderator_id.isdecimal() or not 1 <= len(moderator_id) <= 32
                    or set(config) - {"variable_name"}):
                return StepExecutionOutcome("Pinned-message read requires valid identities and an output variable name.")
            context.variables.set(base + "Found", False)
            try:
                result = self.twitch_pinned_chat_read(broadcaster_id, moderator_id)
            except BaseException as exc:
                return StepExecutionOutcome(f"Twitch pinned-message read failed ({type(exc).__name__}).")
            if isinstance(result, DeliveryResult):
                return StepExecutionOutcome(result.detail or "Twitch pinned-message read failed.")
            if not _valid_pinned_chat_read_result(result):
                return StepExecutionOutcome("Twitch returned an invalid pinned-message result.")
            context.variables.set(base, result)
            context.variables.set(base + "Found", result["found"])
            for key, value in result.items():
                if key != "found":
                    context.variables.set(base + key[0].upper() + key[1:], value)
            context.variables.set("twitchPinnedMessage", result)
            context.variables.set("twitchPinnedMessageFound", result["found"])
            return StepExecutionOutcome(result=result, has_result=True)

        def twitch_pinned_chat_mutation(operation: str):
            def execute(config: Mapping[str, Any], context: ExecutionContext, cancellation: threading.Event):
                if cancellation.is_set() or not callable(self.twitch_pinned_chat_mutation):
                    return StepExecutionOutcome("Twitch pinned-message operation is unavailable or cancelled.")
                args = context.arguments.snapshot()
                broadcaster_id, moderator_id = args.get("broadcaster_id"), args.get("moderator_id")
                message_id, duration = config.get("message_id"), config.get("duration_seconds")
                safety_check = context.metadata.get("_native_action_safety_check")
                if (not isinstance(broadcaster_id, str) or not broadcaster_id.isascii()
                        or not broadcaster_id.isdecimal() or not 1 <= len(broadcaster_id) <= 32
                        or not isinstance(moderator_id, str) or not moderator_id.isascii()
                        or not moderator_id.isdecimal() or not 1 <= len(moderator_id) <= 32
                        or not isinstance(message_id, str) or not message_id.isascii()
                        or not message_id.strip() or len(message_id) > 256
                        or any(ord(char) < 33 or ord(char) == 127 for char in message_id)
                        or (duration is not None and (isinstance(duration, bool) or not isinstance(duration, int) or not 30 <= duration <= 1800))
                        or not callable(safety_check) or not _safety_check_allows(safety_check)):
                    return StepExecutionOutcome("Pinned-message configuration or moderator authorization is invalid.")
                final_check = execution_safety_check(context, cancellation, safety_check)
                try:
                    if not final_check():
                        return StepExecutionOutcome("Runtime safety interlocks no longer permit this pinned-message operation.")
                    result = self.twitch_pinned_chat_mutation(operation, broadcaster_id, moderator_id, message_id, duration, final_check)
                except BaseException as exc:
                    return StepExecutionOutcome(f"Twitch pinned-message outcome is unknown ({type(exc).__name__}); do not retry automatically.")
                if not _twitch_delivery_confirmed(result):
                    detail = result.detail if isinstance(result, DeliveryResult) else "No verified Twitch acknowledgement."
                    return StepExecutionOutcome(detail or "Twitch did not confirm the pinned-message operation.")
                output = {
                    "provider": result.provider, "platform": result.platform,
                    "status": result.status, "deliveryId": result.delivery_id,
                    "operation": operation, "messageId": message_id,
                }
                base = config.get("variable_name", "twitchPinnedMessage")
                if isinstance(base, str) and base and len(base) <= 64:
                    context.variables.set(base, output)
                    context.variables.set(base + "Succeeded", True)
                    context.variables.set(base + "Outcome", "sent")
                return StepExecutionOutcome(result=output, has_result=True)
            return execute

        def twitch_chat_announcement_send(config: Mapping[str, Any], context: ExecutionContext,
                                          cancellation: threading.Event):
            if cancellation.is_set() or not callable(self.twitch_chat_announcement_send):
                return StepExecutionOutcome("Twitch announcements are unavailable or execution was cancelled.")
            arguments = context.arguments.snapshot()
            broadcaster_id, moderator_id = arguments.get("broadcaster_id"), arguments.get("moderator_id")
            raw_message, color = config.get("message"), config.get("color", "primary")
            safety_check = context.metadata.get("_native_action_safety_check")
            if (not isinstance(broadcaster_id, str) or not broadcaster_id.isascii() or not broadcaster_id.isdecimal() or not 1 <= len(broadcaster_id) <= 32
                    or not isinstance(moderator_id, str) or not moderator_id.isascii() or not moderator_id.isdecimal() or not 1 <= len(moderator_id) <= 32
                    or not isinstance(raw_message, str) or not raw_message.strip() or len(raw_message) > 500
                    or color not in {"primary", "blue", "green", "orange", "purple"}
                    or not callable(safety_check) or not _safety_check_allows(safety_check)):
                return StepExecutionOutcome("Announcement text or runtime authorization is unavailable.")
            final_safety_check = execution_safety_check(context, cancellation, safety_check)
            try:
                message = interpolate_template(raw_message, context)
                if not message.strip() or len(message) > 500 or not final_safety_check():
                    return StepExecutionOutcome("Runtime safety or announcement validation rejected the operation.")
                result = self.twitch_chat_announcement_send(
                    broadcaster_id, moderator_id, message, color, final_safety_check,
                )
            except BaseException as exc:
                return StepExecutionOutcome(f"Twitch announcement outcome is unknown ({type(exc).__name__}); do not retry automatically.")
            if not _twitch_delivery_confirmed(result):
                detail = result.detail if isinstance(result, DeliveryResult) else "No verified delivery result."
                return StepExecutionOutcome(detail or "Twitch did not confirm the announcement.")
            return StepExecutionOutcome(result={
                "provider": result.provider, "platform": result.platform,
                "status": result.status, "operation": "chat_announcement", "color": color,
            }, has_result=True)
        def twitch_chat_slow_mode(config: Mapping[str, Any], context: ExecutionContext,
                                  cancellation: threading.Event):
            if cancellation.is_set() or not callable(self.twitch_chat_slow_mode_update):
                return StepExecutionOutcome("Twitch slow mode control is unavailable or execution was cancelled.")
            arguments = context.arguments.snapshot()
            broadcaster_id, moderator_id = arguments.get("broadcaster_id"), arguments.get("moderator_id")
            enabled, wait_time = config.get("enabled"), config.get("wait_time", 30)
            safety_check = context.metadata.get("_native_action_safety_check")
            if (not isinstance(broadcaster_id, str) or not broadcaster_id.isascii() or not broadcaster_id.isdecimal() or not 1 <= len(broadcaster_id) <= 32
                    or not isinstance(moderator_id, str) or not moderator_id.isascii() or not moderator_id.isdecimal() or not 1 <= len(moderator_id) <= 32
                    or not isinstance(enabled, bool)
                    or isinstance(wait_time, bool) or not isinstance(wait_time, int)
                    or not 3 <= wait_time <= 120
                    or not callable(safety_check) or not _safety_check_allows(safety_check)):
                return StepExecutionOutcome("Slow mode settings or runtime authorization are invalid.")
            final_safety_check = execution_safety_check(context, cancellation, safety_check)
            try:
                if not final_safety_check():
                    return StepExecutionOutcome("Runtime safety interlocks no longer permit slow mode changes.")
                result = self.twitch_chat_slow_mode_update(
                    broadcaster_id, moderator_id, enabled, wait_time, final_safety_check,
                )
            except BaseException as exc:
                return StepExecutionOutcome(f"Twitch slow mode update outcome is unknown ({type(exc).__name__}); do not retry automatically.")
            if not _twitch_delivery_confirmed(result):
                detail = result.detail if isinstance(result, DeliveryResult) else "No verified delivery result."
                return StepExecutionOutcome(detail or "Twitch did not confirm the slow mode update.")
            return StepExecutionOutcome(result={
                "provider": result.provider, "platform": result.platform,
                "status": result.status, "operation": "chat_slow_mode",
                "enabled": enabled, "waitTime": wait_time if enabled else None,
            }, has_result=True)

        def twitch_blocked_term(operation: str):
            def execute(config: Mapping[str, Any], context: ExecutionContext, cancellation: threading.Event):
                if cancellation.is_set() or not callable(self.twitch_blocked_term_update):
                    return StepExecutionOutcome("Twitch blocked-term control is unavailable or execution was cancelled.")
                arguments = context.arguments.snapshot()
                broadcaster_id, moderator_id = arguments.get("broadcaster_id"), arguments.get("moderator_id")
                value = config.get("term" if operation == "add" else "term_id")
                safety_check = context.metadata.get("_native_action_safety_check")
                if (not isinstance(broadcaster_id, str) or not broadcaster_id.isascii() or not broadcaster_id.isdecimal() or not 1 <= len(broadcaster_id) <= 32
                        or not isinstance(moderator_id, str) or not moderator_id.isascii() or not moderator_id.isdecimal() or not 1 <= len(moderator_id) <= 32
                        or not isinstance(value, str) or not value.strip() or len(value) > 500
                        or (operation == "delete" and (
                            not value.isascii() or not value.isdecimal() or not 1 <= len(value) <= 64
                        ))
                        or (operation == "add" and any(ord(char) < 32 or ord(char) == 127 for char in value))
                        or not callable(safety_check) or not _safety_check_allows(safety_check)):
                    return StepExecutionOutcome("Blocked term or runtime authorization is invalid.")
                final_safety_check = execution_safety_check(context, cancellation, safety_check)
                try:
                    if not final_safety_check():
                        return StepExecutionOutcome("Runtime safety interlocks no longer permit blocked-term changes.")
                    result = self.twitch_blocked_term_update(
                        broadcaster_id, moderator_id, operation, value, final_safety_check,
                    )
                except BaseException as exc:
                    return StepExecutionOutcome(f"Blocked term update outcome is unknown ({type(exc).__name__}); do not retry automatically.")
                if not _twitch_delivery_confirmed(result):
                    detail = result.detail if isinstance(result, DeliveryResult) else "No verified delivery result."
                    return StepExecutionOutcome(detail or "Twitch did not confirm the blocked-term update.")
                return StepExecutionOutcome(result={
                    "provider": result.provider, "platform": result.platform,
                    "status": result.status, "operation": f"blocked_term_{operation}",
                }, has_result=True)
            return execute

        def twitch_automod_message(config: Mapping[str, Any], context: ExecutionContext, cancellation: threading.Event):
            if cancellation.is_set() or not callable(self.twitch_automod_message_manage):
                return StepExecutionOutcome("Twitch AutoMod message control is unavailable or execution was cancelled.")
            arguments = context.arguments.snapshot()
            broadcaster_id, moderator_id = arguments.get("broadcaster_id"), arguments.get("moderator_id")
            message_id, decision = config.get("message_id"), config.get("decision")
            safety_check = context.metadata.get("_native_action_safety_check")
            if (not isinstance(broadcaster_id, str) or not broadcaster_id.isascii() or not broadcaster_id.isdecimal() or not 1 <= len(broadcaster_id) <= 32
                    or not isinstance(moderator_id, str) or not moderator_id.isascii() or not moderator_id.isdecimal() or not 1 <= len(moderator_id) <= 32
                    or not isinstance(message_id, str) or not message_id.isascii() or not 1 <= len(message_id) <= 256 or any(ord(char) < 33 or ord(char) == 127 for char in message_id)
                    or decision not in ("ALLOW", "DENY")
                    or not callable(safety_check) or not _safety_check_allows(safety_check)):
                return StepExecutionOutcome("Held AutoMod message or runtime authorization is invalid.")
            final_safety_check = execution_safety_check(context, cancellation, safety_check)
            try:
                if not final_safety_check():
                    return StepExecutionOutcome("Runtime safety interlocks no longer permit AutoMod decisions.")
                result = self.twitch_automod_message_manage(broadcaster_id, moderator_id, message_id, decision, final_safety_check)
            except BaseException as exc:
                return StepExecutionOutcome(f"AutoMod decision outcome is unknown ({type(exc).__name__}); do not retry automatically.")
            if not _twitch_delivery_confirmed(result):
                detail = result.detail if isinstance(result, DeliveryResult) else "No verified delivery result."
                return StepExecutionOutcome(detail or "Twitch did not confirm the AutoMod decision.")
            return StepExecutionOutcome(result={"provider": result.provider, "platform": result.platform,
                "status": result.status, "operation": "automod_message", "decision": decision}, has_result=True)

        def twitch_automod_settings(config: Mapping[str, Any], context: ExecutionContext, cancellation: threading.Event):
            if cancellation.is_set() or not callable(self.twitch_automod_settings_update):
                return StepExecutionOutcome("Twitch AutoMod settings control is unavailable or execution was cancelled.")
            arguments = context.arguments.snapshot()
            broadcaster_id, moderator_id = arguments.get("broadcaster_id"), arguments.get("moderator_id")
            settings = config.get("settings")
            fields = {"overall_level", "disability", "aggression", "sexuality_sex_or_gender",
                      "misogyny", "bullying", "swearing", "race_ethnicity_or_religion", "sex_based_terms"}
            if (not isinstance(broadcaster_id, str) or not broadcaster_id.isascii() or not broadcaster_id.isdecimal() or not 1 <= len(broadcaster_id) <= 32
                    or not isinstance(moderator_id, str) or not moderator_id.isascii() or not moderator_id.isdecimal() or not 1 <= len(moderator_id) <= 32
                    or not isinstance(settings, Mapping) or not settings or set(settings) - fields
                    or any(isinstance(v, bool) or not isinstance(v, int) or not 0 <= v <= 4 for v in settings.values())
                    or (("overall_level" in settings and len(settings) != 1)
                        or ("overall_level" not in settings and set(settings) != fields - {"overall_level"}))):
                return StepExecutionOutcome("AutoMod settings or runtime authorization are invalid.")
            safety_check = context.metadata.get("_native_action_safety_check")
            if not callable(safety_check) or not _safety_check_allows(safety_check):
                return StepExecutionOutcome("AutoMod settings or runtime authorization are invalid.")
            final_safety_check = execution_safety_check(context, cancellation, safety_check)
            try:
                if not final_safety_check():
                    return StepExecutionOutcome("Runtime safety interlocks no longer permit AutoMod changes.")
                result = self.twitch_automod_settings_update(broadcaster_id, moderator_id, dict(settings), final_safety_check)
            except BaseException as exc:
                return StepExecutionOutcome(f"AutoMod settings outcome is unknown ({type(exc).__name__}); do not retry automatically.")
            if not _twitch_delivery_confirmed(result):
                detail = result.detail if isinstance(result, DeliveryResult) else "No verified delivery result."
                return StepExecutionOutcome(detail or "Twitch did not confirm AutoMod settings.")
            return StepExecutionOutcome(result={"provider": result.provider, "platform": result.platform,
                "status": result.status, "operation": "automod_settings", "settings": dict(settings)}, has_result=True)

        def twitch_chat_color(config: Mapping[str, Any], context: ExecutionContext, cancellation: threading.Event):
            if cancellation.is_set() or not callable(self.twitch_chat_color_update):
                return StepExecutionOutcome("Twitch chat color control is unavailable or execution was cancelled.")
            color = config.get("color")
            allowed = {"blue", "blue_violet", "cadet_blue", "chocolate", "coral", "dodger_blue",
                       "firebrick", "golden_rod", "green", "hot_pink", "orange_red", "red",
                       "sea_green", "spring_green", "yellow_green"}
            safety_check = context.metadata.get("_native_action_safety_check")
            if (not isinstance(color, str) or color not in allowed or set(config) != {"color"}
                    or not callable(safety_check) or not _safety_check_allows(safety_check)):
                return StepExecutionOutcome("Chat color or runtime authorization is invalid.")
            final_safety_check = execution_safety_check(context, cancellation, safety_check)
            try:
                if not final_safety_check():
                    return StepExecutionOutcome("Runtime safety interlocks no longer permit chat color changes.")
                result = self.twitch_chat_color_update(color, final_safety_check)
            except BaseException as exc:
                return StepExecutionOutcome(f"Twitch chat color outcome is unknown ({type(exc).__name__}); do not retry automatically.")
            if not _twitch_delivery_confirmed(result):
                detail = result.detail if isinstance(result, DeliveryResult) else "No verified delivery result."
                return StepExecutionOutcome(detail or "Twitch did not confirm the chat color update.")
            return StepExecutionOutcome(result={"provider": result.provider, "platform": result.platform,
                "status": result.status, "operation": "chat_color", "color": color}, has_result=True)

        def twitch_chat_mode(mode: str):
            def execute(config: Mapping[str, Any], context: ExecutionContext, cancellation: threading.Event):
                if cancellation.is_set() or not callable(self.twitch_chat_mode_update):
                    return StepExecutionOutcome("Twitch chat mode control is unavailable or execution was cancelled.")
                arguments = context.arguments.snapshot()
                broadcaster_id, moderator_id = arguments.get("broadcaster_id"), arguments.get("moderator_id")
                enabled, duration = config.get("enabled"), config.get("duration", 0)
                safety_check = context.metadata.get("_native_action_safety_check")
                if (not isinstance(broadcaster_id, str) or not broadcaster_id.isascii() or not broadcaster_id.isdecimal() or not 1 <= len(broadcaster_id) <= 32
                        or not isinstance(moderator_id, str) or not moderator_id.isascii() or not moderator_id.isdecimal() or not 1 <= len(moderator_id) <= 32
                        or not isinstance(enabled, bool)
                        or isinstance(duration, bool) or not isinstance(duration, int)
                        or (mode == "follower" and not 0 <= duration <= 129600)
                        or (mode == "non_moderator_delay" and duration not in (2, 4, 6))
                        or (mode == "shield_mode" and duration != 0)
                        or not callable(safety_check) or not _safety_check_allows(safety_check)):
                    return StepExecutionOutcome("Chat mode settings or runtime authorization are invalid.")
                final_safety_check = execution_safety_check(context, cancellation, safety_check)
                try:
                    if not final_safety_check():
                        return StepExecutionOutcome("Runtime safety interlocks no longer permit chat mode changes.")
                    result = self.twitch_chat_mode_update(broadcaster_id, moderator_id, mode, enabled, duration, final_safety_check)
                except BaseException as exc:
                    return StepExecutionOutcome(f"Twitch chat mode update outcome is unknown ({type(exc).__name__}); do not retry automatically.")
                if not _twitch_delivery_confirmed(result):
                    detail = result.detail if isinstance(result, DeliveryResult) else "No verified delivery result."
                    return StepExecutionOutcome(detail or "Twitch did not confirm the chat mode update.")
                return StepExecutionOutcome(result={"provider": result.provider, "platform": result.platform,
                    "status": result.status, "operation": f"chat_{mode}_mode", "enabled": enabled,
                    "duration": duration if mode in {"follower", "non_moderator_delay"} and enabled else None}, has_result=True)
            return execute

        twitch_follower_mode = twitch_chat_mode("follower")
        twitch_subscriber_mode = twitch_chat_mode("subscriber")
        twitch_emote_mode = twitch_chat_mode("emote")
        twitch_unique_chat_mode = twitch_chat_mode("unique_chat")
        twitch_non_moderator_delay = twitch_chat_mode("non_moderator_delay")

        def file_presence(kind: str, config: Mapping[str, Any], context: ExecutionContext,
                          cancellation: threading.Event):
            if cancellation.is_set():
                return StepExecutionOutcome("Execution cancelled.")
            root = self.file_root
            relative = config.get("path")
            variable_name = config.get(
                "variable_name", "fileExists" if kind == "file.exists" else "folderExists",
            )
            if root is None:
                return StepExecutionOutcome("Native action file access is not configured.")
            if (not isinstance(relative, str) or not relative.strip() or len(relative) > 512
                    or any(ord(char) < 32 or ord(char) == 127 for char in relative)
                    or not isinstance(variable_name, str) or not variable_name.strip()
                    or len(variable_name) > 64):
                return StepExecutionOutcome("File or folder check configuration is invalid.")
            normalized = relative.strip().replace("\\", "/")
            parts = normalized.split("/")
            if (normalized.startswith("/") or re.match(r"^[A-Za-z]:", normalized)
                    or any(part in {"", ".", ".."} for part in parts)
                    or variable_name != variable_name.strip()):
                return StepExecutionOutcome("File and folder paths must stay inside the action-files directory.")
            try:
                target = _resolve_action_file_path(root, relative)
                exists = target.is_file() if kind == "file.exists" else target.is_dir()
                context.variables.set(variable_name, exists)
            except (OSError, RuntimeError, TypeError, ValueError):
                return StepExecutionOutcome("File or folder could not be inspected safely.")
            return StepExecutionOutcome(result={"kind": kind, "exists": exists}, has_result=True)

        def file_exists(config: Mapping[str, Any], context: ExecutionContext,
                        cancellation: threading.Event):
            return file_presence("file.exists", config, context, cancellation)

        def folder_exists(config: Mapping[str, Any], context: ExecutionContext,
                          cancellation: threading.Event):
            return file_presence("folder.exists", config, context, cancellation)

        def file_operation(kind: str, config: Mapping[str, Any], context: ExecutionContext,
                           cancellation: threading.Event):
            if cancellation.is_set():
                return StepExecutionOutcome("Execution cancelled.")
            root = self.file_root
            relative = config.get("path")
            if root is None:
                return StepExecutionOutcome("Native action file access is not configured.")
            if not isinstance(relative, str) or not relative.strip() or len(relative) > 512:
                return StepExecutionOutcome("File operation path is invalid.")
            normalized = relative.strip().replace("\\", "/")
            parts = normalized.split("/")
            if normalized.startswith("/") or re.match(r"^[A-Za-z]:", normalized) or any(part in {"", ".", ".."} for part in parts):
                return StepExecutionOutcome("File paths must stay inside the action-files directory.")
            try:
                target = _resolve_action_file_path(root, relative)
                if kind == "file.write":
                    content, append = config.get("content"), config.get("append", False)
                    interpolate = config.get("interpolate", True)
                    if (not isinstance(content, str) or len(content.encode("utf-8")) > 1_000_000
                            or not isinstance(append, bool) or not isinstance(interpolate, bool)):
                        return StepExecutionOutcome("File write configuration is invalid.")
                    if interpolate:
                        content = interpolate_template(content, context.arguments, context.variables)
                    if not isinstance(content, str) or len(content.encode("utf-8")) > 1_000_000:
                        return StepExecutionOutcome("Interpolated file content exceeds the 1 MB limit.")
                    encoded_content = content.encode("utf-8")
                    safety_check = context.metadata.get("_native_action_safety_check")
                    final_safety_check = execution_safety_check(context, cancellation, safety_check)
                    # Local file writes are side effects too: emergency-stop,
                    # cancellation and the root execution deadline apply at
                    # the same final boundary as provider output.
                    if not final_safety_check():
                        return StepExecutionOutcome("Runtime safety interlocks no longer permit file writes.")
                    # Serialize append read/modify/write and publish every
                    # write with an adjacent temporary file. A process
                    # interruption cannot leave a partially-written target.
                    with self._file_io_lock:
                        if not final_safety_check():
                            return StepExecutionOutcome("Runtime safety interlocks no longer permit file writes.")
                        # Directory creation is itself a persistent filesystem
                        # mutation; defer it until after the in-lock safety check.
                        target.parent.mkdir(parents=True, exist_ok=True)
                        existing = b""
                        if append and target.exists():
                            if target.is_symlink() or not target.is_file():
                                return StepExecutionOutcome("File write target is not a regular file.")
                            with target.open("rb") as source:
                                existing = source.read(1_000_001)
                            if len(existing) > 1_000_000:
                                return StepExecutionOutcome("File exceeds the 1 MB action-file limit.")
                            existing.decode("utf-8")
                        elif target.is_symlink() or (target.exists() and not target.is_file()):
                            return StepExecutionOutcome("File write target is not a regular file.")
                        combined = existing + encoded_content if append else encoded_content
                        if len(combined) > 1_000_000:
                            return StepExecutionOutcome("File exceeds the 1 MB action-file limit.")
                        temporary_path = None
                        try:
                            if not final_safety_check():
                                return StepExecutionOutcome("Runtime safety interlocks no longer permit file writes.")
                            with tempfile.NamedTemporaryFile(
                                mode="wb", prefix=".native-action-", suffix=".tmp",
                                dir=target.parent, delete=False,
                            ) as temporary:
                                temporary_path = Path(temporary.name)
                                temporary.write(combined)
                                temporary.flush()
                                os.fsync(temporary.fileno())
                            # Recheck after staging and immediately before the
                            # atomic publication point. If authorization was
                            # withdrawn, cleanup below removes the temp file.
                            if not final_safety_check():
                                return StepExecutionOutcome("Runtime safety interlocks no longer permit file writes.")
                            os.replace(temporary_path, target)
                            temporary_path = None
                        finally:
                            if temporary_path is not None:
                                try:
                                    temporary_path.unlink(missing_ok=True)
                                except OSError:
                                    pass
                    return StepExecutionOutcome(result={
                        "kind": kind, "path": normalized, "bytesWritten": len(combined),
                        "appended": append,
                    }, has_result=True)
                variable = config.get("variable_name", "fileLines" if kind == "file.read_lines" else "line" if kind == "file.read_line" else "fileLine")
                suffix_budget = 4 if kind == "file.read_lines" else 8 if kind == "file.read_random_line" else 0
                if not isinstance(variable, str) or not variable.strip() or len(variable) > 64 - suffix_budget:
                    return StepExecutionOutcome("File result variable name is invalid or too long for indexed outputs.")
                found_variable = count_variable = indices_variable = None
                if kind == "file.read_line":
                    found_variable = config.get("file_found_variable", "fileFound")
                    if (not isinstance(found_variable, str) or not found_variable.strip()
                            or len(found_variable) > 64 or found_variable == variable):
                        return StepExecutionOutcome("File-found result variable name is invalid.")
                parse_variables = config.get("parse_variables", False)
                auto_type = config.get("auto_type", False)
                if not isinstance(parse_variables, bool) or not isinstance(auto_type, bool):
                    return StepExecutionOutcome("File parsing options are invalid.")
                random_count = 1
                if kind == "file.read_lines":
                    found_variable = config.get("file_found_variable", "fileFound")
                    count_variable = config.get("line_count_variable", "lineCount")
                    if (not isinstance(found_variable, str) or not found_variable.strip() or len(found_variable) > 64
                            or not isinstance(count_variable, str) or not count_variable.strip() or len(count_variable) > 64
                            or found_variable == count_variable or found_variable == variable or count_variable == variable):
                        return StepExecutionOutcome("File result metadata variable names are invalid.")
                elif kind == "file.read_random_line":
                    random_count = config.get("count", 1)
                    indices_variable = config.get("indices_variable", "fileLineIndices")
                    found_variable = config.get("file_found_variable", "fileFound")
                    if (isinstance(random_count, bool) or not isinstance(random_count, int) or not 1 <= random_count <= 100
                            or not isinstance(indices_variable, str) or not indices_variable.strip() or len(indices_variable) > 64
                            or not isinstance(found_variable, str) or not found_variable.strip() or len(found_variable) > 64
                            or len({variable, indices_variable, found_variable}) != 3):
                        return StepExecutionOutcome("Random-line result configuration is invalid.")
                if not target.is_file():
                    if kind == "file.read_lines":
                        context.variables.set(found_variable, False)
                        context.variables.set(count_variable, 0)
                    elif kind == "file.read_random_line":
                        context.variables.set(found_variable, False)
                        context.variables.set(variable, [])
                        context.variables.set(indices_variable, [])
                    elif kind == "file.read_line":
                        context.variables.set(found_variable, False)
                    return StepExecutionOutcome("Requested action file does not exist.")
                if target.stat().st_size > 1_000_000:
                    return StepExecutionOutcome("Action file exceeds the 1 MB read limit.")
                with target.open("r", encoding="utf-8", newline="") as stream:
                    lines = stream.read().splitlines()
                if len(lines) > 10000:
                    return StepExecutionOutcome("Action file exceeds the 10000-line read limit.")
                def normalize_line(raw_line):
                    rendered = raw_line
                    if parse_variables:
                        rendered = re.sub(r"%([A-Za-z_][A-Za-z0-9_.-]{0,63})%", r"${\1}", rendered)
                        rendered = interpolate_template(rendered, context.arguments, context.variables)
                    if auto_type:
                        stripped = rendered.strip()
                        if stripped.lower() in {"true", "false"}:
                            return stripped.lower() == "true"
                        if re.fullmatch(r"[+-]?(?:0|[1-9][0-9]*)", stripped):
                            try:
                                return int(stripped)
                            except ValueError:
                                pass
                        if re.fullmatch(r"[+-]?(?:[0-9]+\.[0-9]*|\.[0-9]+)(?:[eE][+-]?[0-9]+)?", stripped):
                            try:
                                return float(stripped)
                            except ValueError:
                                pass
                    return rendered
                if kind == "file.read_lines":
                    value = [normalize_line(line) for line in lines]
                    context.variables.set(found_variable, True)
                    context.variables.set(count_variable, len(lines))
                elif kind == "file.read_random_line":
                    context.variables.set(found_variable, True)
                    if random_count > len(lines):
                        return StepExecutionOutcome("Random line count exceeds the number of available lines.")
                    source = context.metadata.get("_native_action_random")
                    if not callable(getattr(source, "sample", None)):
                        return StepExecutionOutcome("Random line selection source is unavailable.")
                    selected_indices = source.sample(range(len(lines)), random_count)
                    selected_lines = [normalize_line(lines[index]) for index in selected_indices]
                    value = selected_lines[0] if random_count == 1 else selected_lines
                    context.variables.set(indices_variable, selected_indices)
                else:
                    line_number = config.get("line_number", 1)
                    context.variables.set(found_variable, True)
                    if isinstance(line_number, bool) or not isinstance(line_number, int) or not 1 <= line_number <= 100000 or line_number > len(lines):
                        return StepExecutionOutcome("Requested file line does not exist.")
                    value = normalize_line(lines[line_number - 1])
                context.variables.set(variable, value)
                # Preserve the aggregate result while also exposing Core-style per-line variables.
                if kind == "file.read_lines":
                    for index, line_value in enumerate(value):
                        context.variables.set(f"{variable}{index}", line_value)
                elif kind == "file.read_random_line":
                    for index, line_value in enumerate(selected_lines):
                        suffix = str(index)
                        context.variables.set(f"{variable}{suffix}", line_value)
                        context.variables.set(f"{variable}Number{suffix}", selected_indices[index])
            except (OSError, UnicodeError, RuntimeError, TypeError, ValueError):
                return StepExecutionOutcome("Action file operation could not be completed safely.")
            return StepExecutionOutcome(result={
                "kind": kind, "path": normalized, "found": True,
                "lineCount": len(lines),
                "selectedCount": len(selected_lines) if kind == "file.read_random_line" else (
                    len(value) if kind == "file.read_lines" else 1
                ),
            }, has_result=True)

        def file_read_lines(config, context, cancellation):
            return file_operation("file.read_lines", config, context, cancellation)

        def file_read_random_line(config, context, cancellation):
            return file_operation("file.read_random_line", config, context, cancellation)

        def file_read_line(config, context, cancellation):
            return file_operation("file.read_line", config, context, cancellation)

        def file_write(config, context, cancellation):
            return file_operation("file.write", config, context, cancellation)

        def timer_state_operation(config, context, cancellation):
            safety_check = context.metadata.get("_native_action_safety_check")
            if not execution_safety_check(context, cancellation, safety_check)():
                return StepExecutionOutcome("Timer state change was blocked by runtime safety policy.")
            try:
                if not execution_safety_check(context, cancellation, safety_check)():
                    return StepExecutionOutcome("Timer state change was blocked by runtime safety policy.")
                self.definitions.set_timer_state(
                    config["action_id"], config["trigger_id"], config["state"],
                )
            except KeyError:
                return StepExecutionOutcome("Target action or timer trigger was not found.")
            except (OSError, RuntimeError, TypeError, ValueError):
                return StepExecutionOutcome("Target timer could not be updated safely.")
            return None

        def file_tail_state_operation(config, context, cancellation):
            safety_check = context.metadata.get("_native_action_safety_check")
            if not execution_safety_check(context, cancellation, safety_check)():
                return StepExecutionOutcome("File-tail state change was blocked by runtime safety policy.")
            try:
                if not execution_safety_check(context, cancellation, safety_check)():
                    return StepExecutionOutcome("File-tail state change was blocked by runtime safety policy.")
                self.definitions.set_file_tail_state(config["action_id"], config["trigger_id"], config["state"])
            except KeyError:
                return StepExecutionOutcome("Target action or file-tail trigger was not found.")
            except (OSError, RuntimeError, TypeError, ValueError):
                return StepExecutionOutcome("Target file-tail trigger could not be updated safely.")
            return None

        def trigger_state_operation(config, context, cancellation):
            safety_check = context.metadata.get("_native_action_safety_check")
            if not execution_safety_check(context, cancellation, safety_check)():
                return StepExecutionOutcome("Trigger state change was blocked by runtime safety policy.")
            try:
                if not execution_safety_check(context, cancellation, safety_check)():
                    return StepExecutionOutcome("Trigger state change was blocked by runtime safety policy.")
                self.definitions.set_trigger_state(
                    config["action_id"], config["trigger_id"], config["state"],
                )
            except KeyError:
                return StepExecutionOutcome("Target action or trigger was not found.")
            except (OSError, RuntimeError, TypeError, ValueError):
                return StepExecutionOutcome("Target trigger could not be updated safely.")
            return None

        def subaction_control_operation(config, context, cancellation):
            safety_check = context.metadata.get("_native_action_safety_check")
            if not execution_safety_check(context, cancellation, safety_check)():
                return StepExecutionOutcome("Sub-action change was blocked by runtime safety policy.")
            try:
                if not execution_safety_check(context, cancellation, safety_check)():
                    return StepExecutionOutcome("Sub-action change was blocked by runtime safety policy.")
                if config.get("_operation") == "state":
                    self.definitions.set_subaction_state(
                        config["action_id"], config["subaction_id"], config["state"],
                    )
                else:
                    self.definitions.set_subaction_weight(
                        config["action_id"], config["subaction_id"], config["weight"],
                    )
            except KeyError:
                return StepExecutionOutcome("Target action or sub-action was not found.")
            except (OSError, RuntimeError, TypeError, ValueError):
                return StepExecutionOutcome("Target sub-action could not be updated safely.")
            return None

        def action_state_operation(config, context, cancellation):
            if cancellation.is_set():
                return StepExecutionOutcome("Execution cancelled.")
            try:
                if config.get("_operation") == "get":
                    value = self.definitions.get_action_state(config["action_id"])
                    context.variables.set(config["variable_name"], value)
                else:
                    safety_check = context.metadata.get("_native_action_safety_check")
                    if not execution_safety_check(context, cancellation, safety_check)():
                        return StepExecutionOutcome("Action state change was blocked by runtime safety policy.")
                    self.definitions.set_action_state(config["action_id"], config["state"])
            except KeyError:
                return StepExecutionOutcome("Target native action was not found.")
            except (OSError, RuntimeError, TypeError, ValueError):
                return StepExecutionOutcome("Target native action state could not be updated safely.")
            return None

        def action_group_state_operation(config, context, cancellation):
            if cancellation.is_set():
                return StepExecutionOutcome("Execution cancelled.")
            try:
                if config.get("_operation") == "get":
                    result = self.definitions.get_action_group_state(config["group"])
                    context.variables.set(config["state_variable"], result["state"])
                    context.variables.set(config["enabled_variable"], result["enabled"])
                    context.variables.set(config["disabled_variable"], result["disabled"])
                else:
                    safety_check = context.metadata.get("_native_action_safety_check")
                    if not execution_safety_check(context, cancellation, safety_check)():
                        return StepExecutionOutcome("Action group state change was blocked by runtime safety policy.")
                    self.definitions.set_action_group_state(config["group"], config["state"])
            except KeyError:
                return StepExecutionOutcome("Target action group was not found.")
            except (OSError, RuntimeError, TypeError, ValueError):
                return StepExecutionOutcome("Target action group state could not be updated safely.")
            return None

        def get_operator_input(config: Mapping[str, Any], context: ExecutionContext, cancellation: threading.Event):
            if cancellation.is_set():
                return StepExecutionOutcome("Execution cancelled.")
            prompt = config.get("prompt")
            input_type = config.get("input_type")
            variable_name = config.get("variable_name")
            success_variable = config.get("success_variable")
            timeout_seconds = config.get("timeout_seconds", 30)
            required = config.get("required", True)
            placeholder = config.get("placeholder", "")
            choices = config.get("choices", [])
            if (not isinstance(prompt, str) or not prompt.strip() or len(prompt) > 500
                    or not isinstance(input_type, str) or input_type not in {"text", "number", "boolean", "choice"}
                    or not isinstance(variable_name, str) or not variable_name.strip() or len(variable_name) > 64
                    or not isinstance(success_variable, str) or not success_variable.strip()
                    or len(success_variable) > 64 or success_variable == variable_name
                    or isinstance(timeout_seconds, bool) or not isinstance(timeout_seconds, int)
                    or not 1 <= timeout_seconds <= 60 or not isinstance(required, bool)
                    or not isinstance(placeholder, str) or len(placeholder) > 120):
                return StepExecutionOutcome("Get Input configuration is invalid.")
            if input_type == "choice":
                if (not isinstance(choices, list) or not 1 <= len(choices) <= 20
                        or any(not isinstance(item, str) or not item.strip() or len(item) > 100 for item in choices)
                        or len(set(choices)) != len(choices)):
                    return StepExecutionOutcome("Get Input choices are invalid.")
            elif choices:
                return StepExecutionOutcome("Choices are only valid for choice input.")
            budget = context.metadata.get("_native_action_execution_budget")
            deadline = budget.deadline if isinstance(budget, ExecutionBudget) else time.monotonic() + timeout_seconds
            try:
                result = self.input_prompt_broker.request(
                    prompt=prompt, input_type=input_type, placeholder=placeholder,
                    required=required, choices=choices, timeout_seconds=timeout_seconds,
                    cancellation=cancellation, execution_deadline=deadline,
                )
            except (TypeError, ValueError):
                return StepExecutionOutcome("Get Input could not create a safe operator prompt.")
            status = result.get("status")
            if status == "answered":
                try:
                    context.variables.set(variable_name, result.get("value"))
                    context.variables.set(success_variable, True)
                except (TypeError, ValueError):
                    return StepExecutionOutcome("Get Input response could not be stored.")
                return StepExecutionOutcome(
                    result={"answered": True, "inputType": input_type, "value": result.get("value")},
                    has_result=True,
                )
            if status in {"timed_out", "operator_disconnected", "dismissed"}:
                try:
                    context.variables.set(success_variable, False)
                except (TypeError, ValueError):
                    return StepExecutionOutcome("Get Input result could not be stored.")
                return None
            if status == "cancelled" or cancellation.is_set():
                return StepExecutionOutcome("Execution cancelled.")
            if status == "capacity":
                return StepExecutionOutcome("The operator prompt queue is full.")
            return StepExecutionOutcome("Get Input did not complete.")

        def set_variable(config: Mapping[str, Any], context: ExecutionContext, cancellation: threading.Event):
            if cancellation.is_set():
                return StepExecutionOutcome("Execution cancelled.")
            if not isinstance(config, Mapping) or set(config) != {"name", "value"}:
                return StepExecutionOutcome("Variable assignment configuration is invalid.")
            name = config.get("name")
            if not isinstance(name, str) or not name.strip() or len(name) > 64 or "value" not in config:
                return StepExecutionOutcome("Variable assignment configuration is invalid.")
            try:
                context.variables.set(name, config["value"])
            except (TypeError, ValueError):
                return StepExecutionOutcome("Variable assignment value is invalid.")
            return None

        def global_user_identity(context: ExecutionContext):
            arguments = context.arguments.snapshot()
            identity = arguments.get("actor_identity")
            # User-global state consumes the shared ViewerIdentity contract,
            # not compatibility fields that may contain a channel fallback.
            # No provider/account/user dimension is inferred independently.
            if type(identity) is not dict or set(identity) != {
                "provider", "platform", "account_id", "actor_id", "key",
            }:
                return {}
            return {
                "provider": identity.get("provider"),
                "platform": identity.get("platform"),
                "account_id": identity.get("account_id"),
                "actor_id": identity.get("actor_id"),
            }

        def global_get(config: Mapping[str, Any], context: ExecutionContext, cancellation: threading.Event):
            if cancellation.is_set():
                return StepExecutionOutcome("Execution cancelled.")
            if (not isinstance(config, Mapping)
                    or set(config) - {"name", "scope", "persisted", "create_if_missing",
                                       "default_value", "variable_name", "found_variable"}
                    or not isinstance(config.get("name"), str)
                    or not isinstance(config.get("variable_name"), str)):
                return StepExecutionOutcome("Global variable read configuration is invalid.")
            try:
                found, value = self.global_variable_store.get(
                    config["name"], scope=config.get("scope", "global"), persisted=config.get("persisted", True),
                    user_identity=global_user_identity(context) if config.get("scope", "global") == "user" else None,
                    create_if_missing=config.get("create_if_missing", False), default_value=config.get("default_value"))
                context.variables.set(config["variable_name"], value if found else None)
                if config.get("found_variable"):
                    context.variables.set(config["found_variable"], found)
            except (KeyError, TypeError, ValueError, OSError, OverflowError):
                return StepExecutionOutcome("Global variable could not be read; verify scope, identity and store health.")
            return None

        def global_set(config: Mapping[str, Any], context: ExecutionContext, cancellation: threading.Event):
            if cancellation.is_set():
                return StepExecutionOutcome("Execution cancelled.")
            if (not isinstance(config, Mapping)
                    or set(config) - {"name", "value", "scope", "persisted", "mode"}
                    or not isinstance(config.get("name"), str)
                    or "value" not in config):
                return StepExecutionOutcome("Global variable write configuration is invalid.")
            safety_check = context.metadata.get("_native_action_safety_check")
            if config.get("persisted", True) and not execution_safety_check(context, cancellation, safety_check)():
                return StepExecutionOutcome("Persistent global update was blocked by runtime safety policy.")
            try:
                scope = config.get("scope", "global")
                persisted = config.get("persisted", True)
                identity = global_user_identity(context) if scope == "user" else None
                name = config["name"]
                found, previous = self.global_variable_store.get(
                    name, scope=scope, persisted=persisted, user_identity=identity,
                )
                if persisted and not execution_safety_check(context, cancellation, safety_check)():
                    return StepExecutionOutcome("Persistent global update was blocked by runtime safety policy.")
                updated = self.global_variable_store.set(
                    name, config.get("value"), scope=scope, persisted=persisted,
                    user_identity=identity, mode=config.get("mode", "set"))
                # A global-change-triggered action may update other globals, but
                # must not recursively fan out another global-change event.
                source_event_type = context.arguments.lookup("event_type")
                if (not (source_event_type.found and source_event_type.value == "global.variable.changed")
                        and (not found or previous != updated)):
                    event = NormalizedEvent(
                        provider="native", platform="local", event_type="global.variable.changed",
                        channel_id=None, actor_id=None, occurred_at=datetime.now(timezone.utc).isoformat(),
                        delivery_id=f"global-variable:{uuid.uuid4().hex}",
                        data={
                            "name": name, "scope": scope, "persisted": persisted,
                            "operation": "updated" if found else "created",
                            "old_value": previous if found else None, "new_value": updated,
                            **({"user_identity": identity} if identity is not None else {}),
                        },
                    )
                    self.dispatch_event(
                        event,
                        safety_check=execution_safety_check(context, cancellation, safety_check),
                    )
            except (KeyError, TypeError, ValueError, OSError, OverflowError):
                return StepExecutionOutcome("Global variable could not be updated; verify scope, identity and store health.")
            return None

        def global_delete(config: Mapping[str, Any], context: ExecutionContext, cancellation: threading.Event):
            if cancellation.is_set():
                return StepExecutionOutcome("Execution cancelled.")
            if (not isinstance(config, Mapping)
                    or set(config) - {"name", "scope", "persisted", "found_variable"}
                    or not isinstance(config.get("name"), str)
                    or not config.get("name")
                    or not isinstance(config.get("scope", "global"), str)
                    or config.get("scope", "global") not in {"global", "user"}
                    or not isinstance(config.get("persisted", True), bool)
                    or ("found_variable" in config
                        and (not isinstance(config["found_variable"], str) or not config["found_variable"]))):
                return StepExecutionOutcome("Global variable deletion configuration is invalid.")
            scope = config.get("scope", "global")
            persisted = config.get("persisted", True)
            safety_check = context.metadata.get("_native_action_safety_check")
            if persisted and not execution_safety_check(context, cancellation, safety_check)():
                return StepExecutionOutcome("Persistent global deletion was blocked by runtime safety policy.")
            try:
                identity = global_user_identity(context) if scope == "user" else None
                found, previous = self.global_variable_store.delete(
                    config["name"], scope=scope, persisted=persisted, user_identity=identity,
                )
                if found:
                    if persisted and not execution_safety_check(context, cancellation, safety_check)():
                        # The delete is already committed; report the state change rather than implying rollback.
                        return StepExecutionOutcome("Global variable was deleted, but trigger delivery was blocked by runtime safety policy.")
                    source_event_type = context.arguments.lookup("event_type")
                    if not (source_event_type.found and source_event_type.value == "global.variable.changed"):
                        event_data = {
                            "name": config["name"], "scope": scope, "persisted": persisted,
                            "operation": "deleted", "old_value": previous, "new_value": None,
                        }
                        if identity is not None:
                            event_data["user_identity"] = identity
                        event = NormalizedEvent(
                            provider="native", platform="local", event_type="global.variable.changed",
                            channel_id=None, actor_id=None, occurred_at=datetime.now(timezone.utc).isoformat(),
                            delivery_id=f"global-variable:{uuid.uuid4().hex}", data=event_data,
                        )
                        try:
                            self.dispatch_event(
                                event,
                                safety_check=execution_safety_check(context, cancellation, safety_check),
                            )
                        except (QueueSchedulerError, PermissionError, OSError) as exc:
                            return StepExecutionOutcome(
                                f"Global variable was deleted, but its trigger event was not fully admitted: {type(exc).__name__}."
                            )
                if config.get("found_variable"):
                    context.variables.set(config["found_variable"], found)
                return None
            except (KeyError, TypeError, ValueError, OSError, OverflowError):
                return StepExecutionOutcome("Global variable could not be deleted; verify scope, identity and store health.")

        def global_clear(config: Mapping[str, Any], context: ExecutionContext, cancellation: threading.Event, *, user: bool = False):
            if cancellation.is_set():
                return StepExecutionOutcome("Execution cancelled.")
            if not isinstance(config, Mapping) or config:
                return StepExecutionOutcome("Global variable clear configuration is invalid.")
            safety_check = context.metadata.get("_native_action_safety_check")
            if not execution_safety_check(context, cancellation, safety_check)():
                return StepExecutionOutcome("Global clear was blocked by runtime safety policy.")
            try:
                if not execution_safety_check(context, cancellation, safety_check)():
                    return StepExecutionOutcome("Global clear was blocked by runtime safety policy.")
                if user:
                    removed = self.global_variable_store.clear_non_persisted_user_globals_with_values()
                    entries = []
                    for user_key, name, old_value in removed:
                        try:
                            identity = json.loads(user_key)
                        except (TypeError, ValueError):
                            identity = None
                        entries.append((name, "user", old_value, identity))
                else:
                    removed = self.global_variable_store.clear_non_persisted_globals_with_values()
                    entries = [(name, "global", old_value, None) for name, old_value in removed]
                source_event_type = context.arguments.lookup("event_type")
                events_admitted = 0
                jobs_admitted = 0
                if not (source_event_type.found and source_event_type.value == "global.variable.changed"):
                    for index, (name, scope, old_value, identity) in enumerate(entries, start=1):
                        if cancellation.is_set():
                            return StepExecutionOutcome(
                                f"Cleared {len(entries)} non-persisted variables, but deletion-event delivery was cancelled "
                                f"after {events_admitted} of {len(entries)} events ({jobs_admitted} action jobs admitted)."
                            )
                        if not execution_safety_check(context, cancellation, safety_check)():
                            return StepExecutionOutcome(
                                f"Cleared {len(entries)} non-persisted variables, but runtime safety stopped deletion-event delivery "
                                f"after {events_admitted} of {len(entries)} events ({jobs_admitted} action jobs admitted)."
                            )
                        event_data = {
                            "name": name, "scope": scope, "persisted": False,
                            "operation": "deleted", "old_value": old_value, "new_value": None,
                        }
                        if identity is not None and isinstance(identity, list) and len(identity) == 4:
                            event_data["user_identity"] = {
                                "provider": identity[0], "platform": identity[1],
                                "account_id": identity[2], "actor_id": identity[3],
                            }
                        event = NormalizedEvent(
                            provider="native", platform="local", event_type="global.variable.changed",
                            channel_id=None, actor_id=None, occurred_at=datetime.now(timezone.utc).isoformat(),
                            delivery_id=f"global-variable:{uuid.uuid4().hex}", data=event_data,
                        )
                        try:
                            admitted = self.dispatch_event(
                                event,
                                safety_check=execution_safety_check(context, cancellation, safety_check),
                            )
                        except (QueueSchedulerError, PermissionError, OSError) as exc:
                            return StepExecutionOutcome(
                                f"Cleared {len(entries)} non-persisted variables, but deletion-event delivery stopped "
                                f"at event {index} of {len(entries)} ({events_admitted} complete events, "
                                f"{jobs_admitted} action jobs admitted): {type(exc).__name__}."
                            )
                        events_admitted += 1
                        jobs_admitted += len(admitted)
            except (TypeError, ValueError, OSError):
                return StepExecutionOutcome("Non-persisted global variables could not be cleared.")
            return None

        def set_argument(config: Mapping[str, Any], context: ExecutionContext, cancellation: threading.Event):
            if cancellation.is_set():
                return StepExecutionOutcome("Execution cancelled.")
            if not isinstance(config, Mapping) or set(config) != {"name", "value"}:
                return StepExecutionOutcome("Argument assignment configuration is invalid.")
            name = config.get("name")
            if not isinstance(name, str) or not name.strip() or len(name) > 64 or "value" not in config:
                return StepExecutionOutcome("Argument assignment configuration is invalid.")
            try:
                context.arguments.set(name, config["value"])
            except (TypeError, ValueError):
                return StepExecutionOutcome("Argument assignment value is invalid.")
            return None

        def increment_variable(config: Mapping[str, Any], context: ExecutionContext, cancellation: threading.Event):
            if cancellation.is_set():
                return StepExecutionOutcome("Execution cancelled.")
            if not isinstance(config, Mapping) or set(config) - {"name", "amount"}:
                return StepExecutionOutcome("Variable increment configuration is invalid.")
            name = config.get("name")
            amount = config.get("amount", 1)
            if not isinstance(name, str) or not name.strip() or len(name) > 64:
                return StepExecutionOutcome("Variable increment name is invalid.")
            try:
                context.variables.increment(name, amount)
            except (TypeError, ValueError, OverflowError):
                return StepExecutionOutcome("Variable increment configuration is invalid.")
            return None

        def random_number(config: Mapping[str, Any], context: ExecutionContext, cancellation: threading.Event):
            if cancellation.is_set():
                return StepExecutionOutcome("Execution cancelled.")
            if not isinstance(config, Mapping):
                return StepExecutionOutcome("Random number configuration is invalid.")
            mode = config.get("mode", "between")
            target = config.get("variable")
            if target is not None and (
                    not isinstance(target, str) or not target.strip() or len(target) > 64):
                return StepExecutionOutcome("Random number output variable is invalid.")
            source = context.metadata.get("_native_action_random")
            if mode == "float":
                if set(config) - {"mode", "variable"}:
                    return StepExecutionOutcome("Float random number configuration is invalid.")
                if not callable(getattr(source, "random", None)):
                    return StepExecutionOutcome("Random number source is unavailable.")
                try:
                    value = source.random()
                except Exception:
                    return StepExecutionOutcome("Random number source failed.")
                if (isinstance(value, bool) or not isinstance(value, (int, float))
                        or not math.isfinite(value) or not 0 <= value < 1):
                    return StepExecutionOutcome("Random number source returned an invalid float.")
                value = float(value)
                context.variables.set("randomFloat", value)
                context.variables.set("randomPercent", int(round(value * 100)))
                if target:
                    context.variables.set(target, value)
                return StepExecutionOutcome(result={"mode": "float", "value": value}, has_result=True)
            low, high = config.get("minimum"), config.get("maximum")
            if (mode != "between" or isinstance(low, bool) or not isinstance(low, int)
                    or isinstance(high, bool) or not isinstance(high, int)
                    or low > high or low < -1_000_000_000 or high > 1_000_000_000
                    or set(config) - {"mode", "minimum", "maximum", "variable"}):
                return StepExecutionOutcome("Random number configuration is invalid.")
            if not callable(getattr(source, "randint", None)):
                return StepExecutionOutcome("Random number source is unavailable.")
            try:
                value = source.randint(low, high)
            except Exception:
                return StepExecutionOutcome("Random number source failed.")
            if (isinstance(value, bool) or not isinstance(value, int)
                    or not low <= value <= high):
                return StepExecutionOutcome("Random number source returned an invalid integer.")
            context.variables.set("random_number", value)
            context.variables.set("randomNumber", value)
            if target:
                context.variables.set(target, value)
            return StepExecutionOutcome(result={"mode": "between", "value": value}, has_result=True)

        def delay(config: Mapping[str, Any], context: ExecutionContext, cancellation: threading.Event):
            if (not isinstance(config, Mapping)
                    or set(config) - {"milliseconds", "random", "to_milliseconds"}):
                return StepExecutionOutcome("Delay configuration is invalid.")
            milliseconds = config.get("milliseconds")
            random_delay = config.get("random", False)
            if isinstance(milliseconds, bool) or not isinstance(milliseconds, int) or not 0 <= milliseconds <= 3_600_000 or not isinstance(random_delay, bool):
                return StepExecutionOutcome("Delay configuration is invalid.")
            if random_delay:
                upper = config.get("to_milliseconds")
                if isinstance(upper, bool) or not isinstance(upper, int) or not milliseconds <= upper <= 3_600_000:
                    return StepExecutionOutcome("Random delay configuration is invalid.")
                source = context.metadata.get("_native_action_random")
                if not callable(getattr(source, "randint", None)):
                    return StepExecutionOutcome("Random delay source is unavailable.")
                milliseconds = source.randint(milliseconds, upper)
            elif "to_milliseconds" in config:
                return StepExecutionOutcome("Random delay upper bound requires random=true.")
            deadline = time.monotonic() + milliseconds / 1000
            budget = context.metadata.get("_native_action_execution_budget")
            if isinstance(budget, ExecutionBudget):
                deadline = min(deadline, budget.deadline)
            while True:
                if cancellation.is_set():
                    return StepExecutionOutcome("Execution cancelled.")
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    if isinstance(budget, ExecutionBudget) and time.monotonic() >= budget.deadline:
                        return StepExecutionOutcome("Execution time limit exceeded.")
                    return None
                cancellation.wait(min(remaining, 0.05))

        def write_log(config: Mapping[str, Any], context: ExecutionContext, cancellation: threading.Event):
            if cancellation.is_set():
                return StepExecutionOutcome("Execution cancelled.")
            template = config.get("message")
            level = config.get("level", "info")
            logging.addLevelName(5, "VERBOSE")
            levels = {
                "verbose": 5, "debug": logging.DEBUG, "info": logging.INFO,
                "warning": logging.WARNING, "error": logging.ERROR,
            }
            if not isinstance(template, str) or not template.strip() or len(template) > 2000 or level not in levels:
                return StepExecutionOutcome("Log write configuration is invalid.")
            try:
                message = interpolate_template(template, context.arguments, context.variables)
            except (TypeError, ValueError):
                return StepExecutionOutcome("Log message interpolation failed.")
            if len(message) > 2000 or cancellation.is_set():
                return StepExecutionOutcome("Log message exceeds the supported limit or execution was cancelled.")
            logging.getLogger("native_actions").log(levels[level], "%s", message)
            return None

        def run_nested_action(config: Mapping[str, Any], context: ExecutionContext, cancellation: threading.Event):
            if cancellation.is_set():
                return StepExecutionOutcome("Execution cancelled.")
            nested_id = config.get("action_id")
            if not isinstance(nested_id, str) or not nested_id:
                return StepExecutionOutcome("Nested action reference is invalid.")
            document = self.definitions.snapshot()
            nested = next((item for item in document["actions"] if item["id"] == nested_id), None)
            if nested is None or nested.get("enabled") is not True or nested.get("options", {}).get("enabled") is not True:
                return StepExecutionOutcome("Nested action is missing or disabled.")
            safety_check = context.metadata.get("_native_action_safety_check")
            if not callable(safety_check) or not _safety_check_allows(safety_check):
                return StepExecutionOutcome("Runtime safety interlocks no longer permit nested action execution.")
            arguments = config.get("arguments")
            if arguments is not None and not isinstance(arguments, Mapping):
                return StepExecutionOutcome("Nested action arguments are invalid.")
            try:
                child_context = context.child(arguments=arguments)
            except (TypeError, ValueError):
                return StepExecutionOutcome("Nested action context is invalid.")
            if config.get("run_immediately", True) is False:
                # Independent mode admits the selected snapshot and never waits
                # for asynchronous variable writes to complete.
                try:
                    self.submit_definition_snapshot(nested, safety_check=safety_check, context=child_context)
                except (KeyError, PermissionError, QueueSchedulerError, QueueFullError, OSError, TypeError, ValueError):
                    return StepExecutionOutcome("Nested action could not be admitted to its independent queue.")
                return None
            try:
                result = self.engine.execute(nested, context=child_context, cancellation=cancellation)
            except (TypeError, ValueError):
                return StepExecutionOutcome("Nested action context is invalid.")
            if result.status is not ActionExecutionStatus.COMPLETED:
                return StepExecutionOutcome("Nested action did not complete.")
            if cancellation.is_set() or not _safety_check_allows(safety_check):
                return StepExecutionOutcome("Nested action results were not returned because execution was cancelled or safety interlocks changed.")
            # Inline mode returns child-local writes only after successful completion.
            try:
                for variable_name, variable_value in child_context.variables.snapshot(include_parent=False).items():
                    context.variables.set(variable_name, variable_value)
            except (TypeError, ValueError):
                return StepExecutionOutcome("Nested action variables could not be returned to the calling action.")
            return None

        def send_chat(config: Mapping[str, Any], context: ExecutionContext,
                      cancellation: threading.Event, *, reply: bool = False):
            if cancellation.is_set():
                return StepExecutionOutcome("Execution cancelled.")
            if not callable(self.chat_sender):
                return StepExecutionOutcome("Native chat output is not available.")
            template = config.get("message")
            platform = "twitch" if reply else config.get("platform", "twitch")
            if not isinstance(template, str) or not template.strip() or len(template) > 1000:
                return StepExecutionOutcome("Chat message configuration is invalid.")
            if not isinstance(platform, str) or platform.casefold() not in {"twitch", "youtube", "kick"}:
                return StepExecutionOutcome("Chat output platform is invalid.")
            if platform.casefold() == "twitch" and len(template) > 500:
                return StepExecutionOutcome("Twitch chat messages cannot exceed 500 characters.")
            reply_parent_message_id = None
            if reply:
                if platform.casefold() != "twitch":
                    return StepExecutionOutcome("Native threaded replies are currently supported only on Twitch.")
                args = context.arguments.snapshot()
                event = args.get("event") if isinstance(args, Mapping) else None
                # A reply is valid only for a native Twitch chat-message event.
                # Bind the payload identity to the normalized event envelope so
                # a similarly shaped event from another provider/channel cannot
                # be used as a Twitch reply parent.
                if (not isinstance(args, Mapping)
                        or args.get("provider") != "twitch"
                        or args.get("platform") != "twitch"
                        or args.get("event_type") != "channel.chat.message"
                        or not isinstance(args.get("channel_id"), str)
                        or not re.fullmatch(r"[0-9]{1,32}", args.get("channel_id"), flags=re.ASCII)
                        or not isinstance(event, Mapping)):
                    return StepExecutionOutcome("The triggering event is not a verified Twitch chat message.")
                broadcaster_id = event.get("broadcaster_user_id")
                if (not isinstance(broadcaster_id, str)
                        or not re.fullmatch(r"[0-9]{1,32}", broadcaster_id, flags=re.ASCII)
                        or broadcaster_id != args.get("channel_id")):
                    return StepExecutionOutcome("The triggering chat message has no verified matching channel identity.")
                reply_parent_message_id = event.get("message_id")
                if (not isinstance(reply_parent_message_id, str)
                        or not reply_parent_message_id
                        or len(reply_parent_message_id) > 256
                        or not reply_parent_message_id.isascii()
                        or any(ord(char) < 33 or ord(char) > 126 for char in reply_parent_message_id)):
                    return StepExecutionOutcome("The triggering chat message has no verified reply identity.")
            try:
                message = interpolate_template(template, context.arguments, context.variables)
                if platform.casefold() == "twitch" and len(message) > 500:
                    return StepExecutionOutcome("Interpolated Twitch chat message exceeds 500 characters.")
                bot = config.get("bot", True)
                if not isinstance(bot, bool):
                    return StepExecutionOutcome("Chat sender selection is invalid.")
                outbound = OutboundMessage(
                    platform=platform, message=message, bot=bot, internal=False,
                    reply_parent_message_id=reply_parent_message_id,
                    allow_sender_fallback=config.get("allow_sender_fallback", False),
                    reply_channel_id=broadcaster_id if reply else None,
                )
            except (TypeError, ValueError):
                return StepExecutionOutcome("Chat message interpolation or validation failed.")
            safety_check = context.metadata.get("_native_action_safety_check")
            if not callable(safety_check) or not _safety_check_allows(safety_check) or cancellation.is_set():
                return StepExecutionOutcome("Runtime safety interlocks no longer permit chat output.")
            final_safety_check = execution_safety_check(context, cancellation, safety_check)
            if not final_safety_check():
                return StepExecutionOutcome("Runtime safety interlocks no longer permit chat output.")
            try:
                delivery = self.chat_sender(outbound, final_safety_check)
            except BaseException as exc:
                # The provider may have accepted the message before its
                # transport failed. Report an ambiguous outcome, not a
                # retryable failure, and keep fatal exceptions out of workers.
                return StepExecutionOutcome(
                    "Chat delivery outcome is unknown "
                    f"({type(exc).__name__}); do not retry automatically."
                )
            if (not isinstance(delivery, DeliveryResult)
                    or delivery.platform.casefold() != platform.casefold()
                    or (delivery.status == "sent"
                        and delivery.provider.casefold() != platform.casefold())):
                return StepExecutionOutcome("Chat provider returned a mismatched or invalid delivery result.")
            if delivery.status != "sent":
                detail = delivery.detail[:240].strip()
                retry = (
                    f" Retry after {delivery.retry_after_seconds:g} seconds."
                    if delivery.retry_after_seconds is not None else ""
                )
                suffix = f" {detail}" if detail else ""
                return StepExecutionOutcome(
                    f"Chat delivery was not confirmed ({delivery.status}).{suffix}{retry}"
                )
            return StepExecutionOutcome(result={
                "provider": delivery.provider, "platform": delivery.platform,
                "status": delivery.status, "deliveryId": delivery.delivery_id,
            }, has_result=True)

        def send_chat_reply(config: Mapping[str, Any], context: ExecutionContext,
                            cancellation: threading.Event):
            return send_chat(config, context, cancellation, reply=True)

        def queue_set_blocking_state(config: Mapping[str, Any], context: ExecutionContext,
                                     cancellation: threading.Event):
            safety_check = context.metadata.get("_native_action_safety_check")
            if not execution_safety_check(context, cancellation, safety_check)():
                return StepExecutionOutcome("Queue state change was blocked by runtime safety policy.")
            try:
                if not execution_safety_check(context, cancellation, safety_check)():
                    return StepExecutionOutcome("Queue state change was blocked by runtime safety policy.")
                self.scheduler.set_blocking_state(config.get("queue_id", "default"), config.get("state", "Enabled"))
            except (TypeError, ValueError):
                return StepExecutionOutcome("Action queue blocking state could not be changed; check the queue ID and state.")
            return None

        def queue_pause(config: Mapping[str, Any], context: ExecutionContext,
                        cancellation: threading.Event):
            safety_check = context.metadata.get("_native_action_safety_check")
            if not execution_safety_check(context, cancellation, safety_check)():
                return StepExecutionOutcome("Queue pause was blocked by runtime safety policy.")
            queue_id = config.get("queue_id", "default")
            clear_pending = config.get("clear_pending", False)
            try:
                if not execution_safety_check(context, cancellation, safety_check)():
                    return StepExecutionOutcome("Queue pause was blocked by runtime safety policy.")
                self.scheduler.pause(queue_id, clear_pending=clear_pending)
            except (TypeError, ValueError):
                return StepExecutionOutcome("Action queue could not be paused; check the queue ID and clear-pending setting.")
            return None

        def queue_resume(config: Mapping[str, Any], context: ExecutionContext,
                         cancellation: threading.Event):
            safety_check = context.metadata.get("_native_action_safety_check")
            if not execution_safety_check(context, cancellation, safety_check)():
                return StepExecutionOutcome("Queue resume was blocked by runtime safety policy.")
            queue_id = config.get("queue_id", "default")
            try:
                if not execution_safety_check(context, cancellation, safety_check)():
                    return StepExecutionOutcome("Queue resume was blocked by runtime safety policy.")
                self.scheduler.resume(queue_id)
            except (TypeError, ValueError):
                return StepExecutionOutcome("Action queue could not be resumed; check the queue ID.")
            return None

        def queue_clear(config: Mapping[str, Any], context: ExecutionContext,
                        cancellation: threading.Event):
            safety_check = context.metadata.get("_native_action_safety_check")
            if not execution_safety_check(context, cancellation, safety_check)():
                return StepExecutionOutcome("Queue clear was blocked by runtime safety policy.")
            queue_id = config.get("queue_id", "default")
            try:
                if not execution_safety_check(context, cancellation, safety_check)():
                    return StepExecutionOutcome("Queue clear was blocked by runtime safety policy.")
                self.scheduler.clear_pending(queue_id)
            except (TypeError, ValueError):
                return StepExecutionOutcome("Pending actions could not be cleared; check the queue ID.")
            return None

        def trigger_custom_event(config, context, cancellation):
            if cancellation.is_set():
                return StepExecutionOutcome("Execution cancelled.")
            if (not isinstance(config, Mapping)
                    or set(config) - {"event_name", "use_args"}
                    or not isinstance(config.get("event_name"), str)
                    or not config.get("event_name").strip()
                    or len(config.get("event_name")) > 128
                    or any(ord(char) < 32 or ord(char) == 127 for char in config.get("event_name"))
                    or not isinstance(config.get("use_args", False), bool)):
                return StepExecutionOutcome("Custom event configuration is invalid.")
            safety_check = context.metadata.get("_native_action_safety_check")
            allowed = execution_safety_check(context, cancellation, safety_check)
            if not allowed():
                return StepExecutionOutcome("Custom event dispatch was blocked by runtime safety policy.")
            event_name = config["event_name"].strip()
            if config.get("use_args") is True:
                arguments = context.arguments.snapshot()
                def replace_argument(match):
                    name = match.group(1)
                    found = context.variables.lookup(name)
                    if found.found:
                        value = found.value
                    elif name in arguments:
                        value = arguments[name]
                    else:
                        return match.group(0)
                    if value is None or isinstance(value, (dict, list, tuple, set)):
                        return ""
                    return str(value)
                event_name = re.sub(r"%([A-Za-z0-9_.-]{1,64})%", replace_argument, event_name)
            if not isinstance(event_name, str) or not event_name or len(event_name) > 128:
                return StepExecutionOutcome("Custom event name is invalid after argument replacement.")
            if any(ord(char) < 32 or ord(char) == 127 for char in event_name):
                return StepExecutionOutcome("Custom event name contains unsupported characters.")
            incoming_event = context.arguments.snapshot().get("event")
            depth = incoming_event.get("_custom_event_depth", 0) if isinstance(incoming_event, Mapping) else 0
            if isinstance(depth, bool) or not isinstance(depth, int) or not 0 <= depth < 8:
                return StepExecutionOutcome("Custom event recursion limit reached.")
            if not allowed():
                return StepExecutionOutcome("Runtime safety interlocks no longer permit custom event dispatch.")
            try:
                self.dispatch_event(
                    NormalizedEvent(
                        provider="localcast", platform="local", event_type="custom.event",
                        channel_id=None, account_id=None, actor_id=None, occurred_at=None,
                        delivery_id=None,
                        data={"event_name": event_name, "_custom_event_depth": depth + 1},
                    ),
                    safety_check=allowed,
                )
            except (TypeError, ValueError, PermissionError, QueueFullError, QueueSchedulerError):
                return StepExecutionOutcome("Custom event could not be dispatched.")
            context.variables.set("customEventName", event_name)
            context.variables.set("customEventDispatched", True)
            return StepExecutionOutcome(result={
                "name": event_name, "dispatched": True, "provider": "localcast",
                "eventType": "custom.event",
            }, has_result=True)

        def send_local_signal(config, context, cancellation):
            if cancellation.is_set():
                return StepExecutionOutcome("Execution cancelled.")
            if (not isinstance(config, Mapping)
                    or set(config) - {"name", "include_arguments", "arguments", "queue_signal"}
                    or not isinstance(config.get("name"), str)
                    or not config.get("name").strip()
                    or len(config.get("name")) > 128
                    or any(ord(char) < 32 or ord(char) == 127 for char in config.get("name"))
                    or not isinstance(config.get("include_arguments", False), bool)
                    or not isinstance(config.get("queue_signal", True), bool)
                    or not isinstance(config.get("arguments", {}), Mapping)):
                return StepExecutionOutcome("Local signal configuration is invalid.")
            safety_check = context.metadata.get("_native_action_safety_check")
            if not execution_safety_check(context, cancellation, safety_check)():
                return StepExecutionOutcome("Local signal dispatch was blocked by runtime safety policy.")
            try:
                payload = dict(context.arguments.snapshot()) if config.get("include_arguments") is True else {}
                # Explicitly selected arguments are always included, whether or
                # not the complete invocation argument frame is requested.
                payload.update(config.get("arguments", {}))
                # The broker's JSON encoder can coerce integer object keys to
                # strings; reject them here so result metadata is deterministic
                # and cannot fail after the signal has already been enqueued.
                if any(not isinstance(key, str) for key in payload):
                    return StepExecutionOutcome("Local signal payload keys must be text.")
                if not execution_safety_check(context, cancellation, safety_check)():
                    return StepExecutionOutcome("Local signal dispatch was blocked by runtime safety policy.")
                delivered = self.local_signal_broker.send(
                    config["name"], payload,
                    queue_if_unmatched=config.get("queue_signal", True),
                )
            except (TypeError, ValueError):
                return StepExecutionOutcome("Local signal configuration is invalid.")
            if not delivered:
                return StepExecutionOutcome("Local signal was not delivered (no waiter or queue capacity reached).")
            return StepExecutionOutcome(result={
                "name": config["name"].strip(), "delivered": True,
                "queuedWhenUnmatched": config.get("queue_signal", True),
                "payloadKeys": sorted(payload.keys()),
            }, has_result=True)

        def wait_local_signal(config, context, cancellation):
            if (not isinstance(config, Mapping)
                    or set(config) - {"name", "timeout_ms", "overwrite_variables"}
                    or not isinstance(config.get("name"), str)
                    or not config.get("name").strip()
                    or isinstance(config.get("timeout_ms"), bool)
                    or not isinstance(config.get("timeout_ms"), int)
                    or not 1 <= config.get("timeout_ms") <= 30_000
                    or not isinstance(config.get("overwrite_variables", True), bool)):
                return StepExecutionOutcome("Local signal wait configuration is invalid.")
            if cancellation.is_set():
                return StepExecutionOutcome("Execution cancelled.")
            try:
                payload = self.local_signal_broker.wait(
                    config["name"], config["timeout_ms"] / 1000.0, cancellation,
                )
            except (TypeError, ValueError):
                return StepExecutionOutcome("Local signal wait configuration is invalid.")
            if payload is None:
                if cancellation.is_set():
                    return StepExecutionOutcome("Execution cancelled while waiting for a local signal.")
                context.variables.set("signalTimeout", True)
                return StepExecutionOutcome("Local signal wait timed out.")
            try:
                updates = {}
                for key, value in payload.items():
                    if config.get("overwrite_variables", True) or not context.variables.lookup(key).found:
                        updates[key] = value
                # Validate and apply the complete signal payload and result markers
                # atomically so an invalid late key cannot leave partial variables.
                updates.update({
                    "signalTimeout": False,
                    "hasResult": True,
                    "signalName": config["name"],
                })
                context.variables.set_many(updates)
            except (TypeError, ValueError):
                return StepExecutionOutcome("Local signal arguments could not be assigned to execution variables.")
            return StepExecutionOutcome(result={
                "name": config["name"], "received": True, "payload": payload,
            }, has_result=True)

        def quote_outputs(context, quote):
            context.variables.set("quoteTimestamp", quote["timestamp"])
            try:
                quote_date = datetime.fromisoformat(quote["timestamp"].replace("Z", "+00:00")).astimezone()
                quote_time = quote_date.strftime("%x")
            except (TypeError, ValueError, OverflowError):
                quote_time = quote["timestamp"][:10]
            context.variables.set("quoteTime", quote_time)
            context.variables.set("quoteId", str(quote["id"]))
            context.variables.set("quoteUserId", quote["author_id"])
            context.variables.set("quoteUser", quote["author"])
            context.variables.set("quotePlatform", quote["platform"])
            context.variables.set("quoteGame", quote["game"])
            context.variables.set("quote", quote["text"])

        def add_quote(config, context, cancellation):
            if cancellation.is_set():
                return StepExecutionOutcome("Execution cancelled.")
            safety_check = context.metadata.get("_native_action_safety_check")
            if not execution_safety_check(context, cancellation, safety_check)():
                return StepExecutionOutcome("Quote creation was blocked by runtime safety policy.")
            try:
                arguments = context.arguments.snapshot()
                text = interpolate_template(config["quote"], context.arguments, context.variables)
                if not execution_safety_check(context, cancellation, safety_check)():
                    return StepExecutionOutcome("Quote creation was blocked by runtime safety policy.")
                author_id = arguments.get("actor_id") or arguments.get("user_id") or ""
                author = (arguments.get("display_name") or arguments.get("user_name")
                          or arguments.get("username") or arguments.get("user") or "")
                platform = arguments.get("platform") or ""
                game = arguments.get("game_name") or arguments.get("category_name") or arguments.get("game") or ""
                quote = self.quote_store.add(text, author_id=author_id, author=author,
                                             platform=platform, game=game)
                context.variables.set("success", True)
                quote_outputs(context, quote)
                # A quote-added trigger is a local domain event, not a provider
                # delivery. Do not recursively emit it from a quote-added action.
                if arguments.get("event_type") != "quote.added":
                    safety_check = context.metadata.get("_native_action_safety_check")
                    if callable(safety_check):
                        try:
                            quote_event = NormalizedEvent(
                                provider="localcast",
                                platform=platform or "localcast",
                                event_type="quote.added",
                                channel_id=arguments.get("channel_id"),
                                account_id=arguments.get("account_id") or None,
                                actor_id=author_id or None,
                                occurred_at=quote["timestamp"],
                                delivery_id=f"quote:{quote['id']}",
                                data={"quote": quote},
                            )
                            self.dispatch_event(quote_event, safety_check=safety_check)
                        except BaseException:
                            # Quote persistence is authoritative; a full or
                            # unavailable trigger queue must not undo the quote.
                            pass
            except (TypeError, ValueError, OSError):
                context.variables.set("success", False)
                return StepExecutionOutcome("Quote could not be stored.")
            return StepExecutionOutcome(result={
                "id": str(quote["id"]), "text": quote["text"],
                "author": quote["author"], "platform": quote["platform"],
                "game": quote["game"], "timestamp": quote["timestamp"],
            }, has_result=True)

        def delete_quote(config, context, cancellation):
            if cancellation.is_set():
                return StepExecutionOutcome("Execution cancelled.")
            safety_check = context.metadata.get("_native_action_safety_check")
            if not execution_safety_check(context, cancellation, safety_check)():
                return StepExecutionOutcome("Quote deletion was blocked by runtime safety policy.")
            quote_id = config["quote_id"]
            if not execution_safety_check(context, cancellation, safety_check)():
                return StepExecutionOutcome("Quote deletion was blocked by runtime safety policy.")
            try:
                deleted = self.quote_store.delete(quote_id)
            except (TypeError, ValueError, OSError):
                context.variables.set("success", False)
                context.variables.set("error", "Quote could not be deleted.")
                return StepExecutionOutcome("Quote could not be deleted.")
            context.variables.set("success", deleted)
            if deleted:
                context.variables.set("quoteId", str(quote_id))
                context.variables.set("error", "")
                return None
            context.variables.set("error", f"Unable to delete quote {quote_id}, it does not exist")
            return StepExecutionOutcome("Quote does not exist.")

        def get_quote(config, context, cancellation):
            if cancellation.is_set():
                return StepExecutionOutcome("Execution cancelled.")
            try:
                quote = self.quote_store.get(
                    quote_id=config.get("quote_id") if config.get("mode") == "specific" else None,
                    random_source=context.metadata.get("_native_action_random"),
                )
            except (TypeError, ValueError, OSError):
                return StepExecutionOutcome("Quote could not be retrieved.")
            if quote is None:
                # A missing quote is still a completed lookup result. Clear every
                # documented quote output so a previous successful lookup in the
                # same invocation cannot leave stale quote data visible.
                for variable_name in (
                    "quoteTimestamp", "quoteTime", "quoteId", "quoteUserId",
                    "quoteUser", "quotePlatform", "quoteGame", "quote",
                ):
                    context.variables.set(variable_name, "")
                context.variables.set("hasResult", False)
                return StepExecutionOutcome("No matching quote exists.")
            quote_outputs(context, quote)
            context.variables.set("hasResult", True)
            arguments = context.arguments.snapshot()
            # A Get Quote inside a Quote Shown action must not recursively
            # produce another Quote Shown event.
            if arguments.get("event_type") != "quote.shown":
                safety_check = context.metadata.get("_native_action_safety_check")
                if callable(safety_check):
                    try:
                        author_id = quote.get("author_id") or ""
                        platform = quote.get("platform") or arguments.get("platform") or "localcast"
                        shown_event = NormalizedEvent(
                            provider="localcast",
                            platform=platform,
                            event_type="quote.shown",
                            channel_id=arguments.get("channel_id"),
                            account_id=arguments.get("account_id") or None,
                            actor_id=author_id or None,
                            occurred_at=quote["timestamp"],
                            data={"quote": quote},
                        )
                        self.dispatch_event(shown_event, safety_check=safety_check)
                    except BaseException:
                        # Retrieval has succeeded; trigger admission must not
                        # turn a valid quote result into a failed Get Quote.
                        pass
            return StepExecutionOutcome(result={
                "id": str(quote["id"]), "text": quote["text"],
                "author": quote["author"], "platform": quote["platform"],
                "game": quote["game"], "timestamp": quote["timestamp"],
            }, has_result=True)

        def point_identity(config, context):
            arguments = context.arguments.snapshot()
            platform = interpolate_template(config.get("platform") or arguments.get("platform") or "", context.arguments, context.variables)
            user_id = interpolate_template(config.get("user_id") or arguments.get("actor_id") or "", context.arguments, context.variables)
            if not isinstance(platform, str) or not platform.strip() or not isinstance(user_id, str) or not user_id.strip():
                raise ValueError("Points operations require a platform and immutable user ID.")
            return platform.strip(), user_id.strip()

        def points_definition_get(config, context, cancellation):
            if cancellation.is_set(): return StepExecutionOutcome("Execution cancelled.")
            try:
                definition = self.points_store.get_definition(config["definition_id"])
                if definition is None: return StepExecutionOutcome("Points definition was not found.")
                context.variables.set("pointsDefinition", definition)
                context.variables.set("pointsDefinitionName", definition["name"])
                context.variables.set("pointsCurrency", definition["currency"])
                context.variables.set("pointsStartingBalance", definition["starting_balance"])
            except (KeyError, TypeError, ValueError, OSError):
                return StepExecutionOutcome("Points definition is unavailable.")
            return StepExecutionOutcome(result={"definition": definition}, has_result=True)

        def points_definition_reset(config, context, cancellation):
            if cancellation.is_set(): return StepExecutionOutcome("Execution cancelled.")
            if config.get("confirm_reset") is not True:
                return StepExecutionOutcome("Points definition reset requires explicit confirmation.")
            safety_check = context.metadata.get("_native_action_safety_check")
            if not execution_safety_check(context, cancellation, safety_check)():
                return StepExecutionOutcome("Points definition reset was blocked by runtime safety policy.")
            try:
                affected = self.points_store.reset_definition(config["definition_id"])
                context.variables.set("success", True)
                context.variables.set("pointsResetUsers", affected)
                context.variables.set("pointsDefinitionId", config["definition_id"])
            except (KeyError, TypeError, ValueError, OSError):
                context.variables.set("success", False)
                return StepExecutionOutcome("Points definition could not be reset.")
            return StepExecutionOutcome(result={"definitionId": config["definition_id"], "affectedUsers": affected}, has_result=True)

        def points_user_multiplier_get(config, context, cancellation):
            if cancellation.is_set(): return StepExecutionOutcome("Execution cancelled.")
            try:
                platform, user_id = point_identity(config, context)
                multiplier = self.points_store.get_user_multiplier(config["definition_id"], platform, user_id)
                context.variables.set(config.get("variable_name", "userMultiplier"), multiplier)
            except (KeyError, TypeError, ValueError, OSError):
                return StepExecutionOutcome("User multiplier is unavailable.")
            return StepExecutionOutcome(result={"definitionId": config["definition_id"], "multiplier": multiplier}, has_result=True)
        def points_user_multiplier_set(config, context, cancellation):
            if cancellation.is_set(): return StepExecutionOutcome("Execution cancelled.")
            safety_check = context.metadata.get("_native_action_safety_check")
            if not execution_safety_check(context, cancellation, safety_check)():
                return StepExecutionOutcome("User multiplier change was blocked by runtime safety policy.")
            try:
                platform, user_id = point_identity(config, context)
                multiplier = float(interpolate_template(str(config["multiplier"]), context.arguments, context.variables))
                if not execution_safety_check(context, cancellation, safety_check)():
                    return StepExecutionOutcome("User multiplier change was blocked by runtime safety policy.")
                self.points_store.set_user_multiplier(config["definition_id"], platform, user_id, multiplier)
            except (KeyError, TypeError, ValueError, OSError):
                return StepExecutionOutcome("User multiplier could not be updated.")
            return StepExecutionOutcome(result={"definitionId": config["definition_id"], "multiplier": multiplier}, has_result=True)

        def points_group_multiplier(config, context, cancellation, operation):
            if cancellation.is_set(): return StepExecutionOutcome("Execution cancelled.")
            try:
                definition_id = config["definition_id"]
                group = interpolate_template(config["group"], context.arguments, context.variables)
                if operation in {"set", "remove"}:
                    safety_check = context.metadata.get("_native_action_safety_check")
                    if not execution_safety_check(context, cancellation, safety_check)():
                        return StepExecutionOutcome("Group multiplier change was blocked by runtime safety policy.")
                if operation == "get":
                    multiplier = self.points_store.get_group_multiplier(definition_id, group)
                    context.variables.set(config.get("variable_name", "groupMultiplier"), multiplier)
                elif operation == "set":
                    multiplier = float(interpolate_template(str(config["multiplier"]), context.arguments, context.variables))
                    if not execution_safety_check(context, cancellation, safety_check)():
                        return StepExecutionOutcome("Group multiplier change was blocked by runtime safety policy.")
                    self.points_store.set_group_multiplier(definition_id, group, multiplier)
                else:
                    if not execution_safety_check(context, cancellation, safety_check)():
                        return StepExecutionOutcome("Group multiplier change was blocked by runtime safety policy.")
                    self.points_store.remove_group_multiplier(definition_id, group)
                    multiplier = None
            except (KeyError, TypeError, ValueError, OSError):
                return StepExecutionOutcome("Group multiplier operation failed.")
            return StepExecutionOutcome(result={"definitionId": definition_id, "group": group, "operation": operation, "multiplier": multiplier}, has_result=True)

        def membership_group_list(config, context, cancellation):
            if cancellation.is_set():
                return StepExecutionOutcome("Execution cancelled.")
            try:
                snapshot = self.membership_group_store.snapshot()
                groups = [
                    {"groupId": group_id, "name": group["name"], "memberCount": len(group["members"])}
                    for group_id, group in snapshot["groups"].items()
                ]
            except (KeyError, TypeError, ValueError, OSError):
                return StepExecutionOutcome("Membership groups could not be listed.")
            return StepExecutionOutcome(
                result={"revision": snapshot["revision"], "groups": groups, "count": len(groups)},
                has_result=True,
            )

        def membership_group_create(config, context, cancellation):
            if cancellation.is_set():
                return StepExecutionOutcome("Execution cancelled.")
            safety_check = context.metadata.get("_native_action_safety_check")
            if not execution_safety_check(context, cancellation, safety_check)():
                return StepExecutionOutcome("Membership group change was blocked by runtime safety policy.")
            try:
                group = self.membership_group_store.create_group(config["name"])
            except (KeyError, TypeError, ValueError, OSError):
                return StepExecutionOutcome("Membership group could not be created.")
            if cancellation.is_set() or not execution_safety_check(context, cancellation, safety_check)():
                return StepExecutionOutcome("Membership group was created but its result could not be published because execution was cancelled or safety changed.")
            return StepExecutionOutcome(result={
                "groupId": group["id"], "name": group["name"], "memberCount": group["member_count"],
            }, has_result=True)

        def membership_group_rename(config, context, cancellation):
            if cancellation.is_set():
                return StepExecutionOutcome("Execution cancelled.")
            safety_check = context.metadata.get("_native_action_safety_check")
            if not execution_safety_check(context, cancellation, safety_check)():
                return StepExecutionOutcome("Membership group change was blocked by runtime safety policy.")
            try:
                group = self.membership_group_store.rename_group(config["group_id"], config["name"])
            except (KeyError, TypeError, ValueError, OSError):
                return StepExecutionOutcome("Membership group could not be renamed.")
            if cancellation.is_set() or not execution_safety_check(context, cancellation, safety_check)():
                return StepExecutionOutcome("Membership group was renamed but its result could not be published because execution was cancelled or safety changed.")
            return StepExecutionOutcome(result={
                "groupId": group["id"], "name": group["name"], "memberCount": group["member_count"],
            }, has_result=True)

        def membership_group_delete(config, context, cancellation):
            if cancellation.is_set():
                return StepExecutionOutcome("Execution cancelled.")
            safety_check = context.metadata.get("_native_action_safety_check")
            if not execution_safety_check(context, cancellation, safety_check)():
                return StepExecutionOutcome("Membership group change was blocked by runtime safety policy.")
            try:
                deleted = self.membership_group_store.delete_group(config["group_id"])
            except (KeyError, TypeError, ValueError, OSError):
                return StepExecutionOutcome("Membership group could not be deleted.")
            if cancellation.is_set() or not execution_safety_check(context, cancellation, safety_check)():
                return StepExecutionOutcome("Membership group deletion completed but its result could not be published because execution was cancelled or safety changed.")
            return StepExecutionOutcome(result={"groupId": config["group_id"], "deleted": deleted}, has_result=True)

        def membership_group_member_change(config, context, cancellation, operation):
            if cancellation.is_set():
                return StepExecutionOutcome("Execution cancelled.")
            safety_check = context.metadata.get("_native_action_safety_check")
            if not execution_safety_check(context, cancellation, safety_check)():
                return StepExecutionOutcome("Membership group change was blocked by runtime safety policy.")
            identity = global_user_identity(context)
            if not all(isinstance(identity.get(key), str) and identity[key].strip()
                       for key in ("provider", "platform", "account_id", "actor_id")):
                return StepExecutionOutcome("Membership changes require a verified provider, account and invoking-user identity.")
            member = {
                "provider": identity["provider"], "platform": identity["platform"],
                "account_id": identity["account_id"], "user_id": identity["actor_id"],
            }
            try:
                group_id = config["group_id"]
                if not execution_safety_check(context, cancellation, safety_check)():
                    return StepExecutionOutcome("Membership group change was blocked by runtime safety policy.")
                changed = (
                    self.membership_group_store.add_member(group_id, member)
                    if operation == "add"
                    else self.membership_group_store.remove_member(group_id, member)
                )
            except (KeyError, TypeError, ValueError, OSError):
                return StepExecutionOutcome("Membership group member operation failed.")
            if cancellation.is_set() or not execution_safety_check(context, cancellation, safety_check)():
                return StepExecutionOutcome("Membership group member operation completed but its result could not be published because execution was cancelled or safety changed.")
            return StepExecutionOutcome(result={
                "groupId": group_id, "operation": operation, "changed": changed,
            }, has_result=True)

        def membership_group_add_member(config, context, cancellation):
            return membership_group_member_change(config, context, cancellation, "add")

        def membership_group_remove_member(config, context, cancellation):
            return membership_group_member_change(config, context, cancellation, "remove")

        def membership_group_contains(config, context, cancellation):
            """Query membership for the verified invoking user without mutating state."""
            if cancellation.is_set():
                return StepExecutionOutcome("Execution cancelled.")
            identity = global_user_identity(context)
            if not all(isinstance(identity.get(key), str) and identity[key].strip()
                       for key in ("provider", "platform", "account_id", "actor_id")):
                return StepExecutionOutcome("Membership lookup requires a verified provider, account and invoking-user identity.")
            member = {"provider": identity["provider"], "platform": identity["platform"],
                      "account_id": identity["account_id"], "user_id": identity["actor_id"]}
            try:
                group_id = config["group_id"]
                contains = self.membership_group_store.contains(group_id, member)
            except (KeyError, TypeError, ValueError, OSError):
                return StepExecutionOutcome("Membership group lookup failed.")
            if cancellation.is_set():
                return StepExecutionOutcome("Execution cancelled.")
            context.variables.set("membershipGroupContains", contains)
            context.variables.set("membershipGroupContainsFound", True)
            return StepExecutionOutcome(result={
                "groupId": group_id, "contains": contains,
                "provider": identity["provider"], "platform": identity["platform"],
                "accountId": identity["account_id"], "userId": identity["actor_id"],
            }, has_result=True)

        def membership_group_clear(config, context, cancellation):
            if cancellation.is_set():
                return StepExecutionOutcome("Execution cancelled.")
            safety_check = context.metadata.get("_native_action_safety_check")
            if not execution_safety_check(context, cancellation, safety_check)():
                return StepExecutionOutcome("Membership group change was blocked by runtime safety policy.")
            try:
                group_id = config["group_id"]
                if not execution_safety_check(context, cancellation, safety_check)():
                    return StepExecutionOutcome("Membership group change was blocked by runtime safety policy.")
                removed = self.membership_group_store.clear_members(group_id)
            except (KeyError, TypeError, ValueError, OSError):
                return StepExecutionOutcome("Membership group could not be cleared.")
            if cancellation.is_set() or not execution_safety_check(context, cancellation, safety_check)():
                return StepExecutionOutcome("Membership group clear completed but its result could not be published because execution was cancelled or safety changed.")
            context.variables.set("membershipGroupCleared", True)
            context.variables.set("membershipGroupRemovedCount", removed)
            return StepExecutionOutcome(result={"groupId": group_id, "cleared": True, "removedCount": removed}, has_result=True)

        def sub_counter_get(config, context, cancellation):
            if cancellation.is_set():
                return StepExecutionOutcome("Execution cancelled.")
            try:
                arguments = context.arguments.snapshot()
                channel_id = interpolate_template(
                    config.get("channel_id") or arguments.get("broadcaster_id") or arguments.get("channel_id") or "",
                    context.arguments, context.variables)
                if not isinstance(channel_id, str) or not channel_id.strip():
                    return StepExecutionOutcome("Sub-counter requires an explicit broadcaster/channel ID.")
                row = self.sub_counter_store.get(channel_id.strip())
                variable = config.get("variable_name", "subCounter")
                context.variables.set(variable, row["count"])
                context.variables.set("subCounter.count", row["count"])
                context.variables.set("subCounter.rollover", row["rollover"])
                context.variables.set("subCounter.rolloverCount", row["rollover_count"])
            except (KeyError, TypeError, ValueError, OSError):
                return StepExecutionOutcome("Sub-counter value is unavailable.")
            return StepExecutionOutcome(result=dict(row), has_result=True)

        def sub_counter_set(config, context, cancellation):
            if cancellation.is_set():
                return StepExecutionOutcome("Execution cancelled.")
            safety_check = context.metadata.get("_native_action_safety_check")
            if not execution_safety_check(context, cancellation, safety_check)():
                return StepExecutionOutcome("Sub-counter update was blocked by runtime safety policy.")
            try:
                arguments = context.arguments.snapshot()
                channel_id = interpolate_template(
                    config.get("channel_id") or arguments.get("broadcaster_id") or arguments.get("channel_id") or "",
                    context.arguments, context.variables)
                raw_count = interpolate_template(str(config["count"]), context.arguments, context.variables)
                if not isinstance(channel_id, str) or not channel_id.strip():
                    return StepExecutionOutcome("Sub-counter requires an explicit broadcaster/channel ID.")
                if isinstance(raw_count, bool):
                    return StepExecutionOutcome("Sub-counter count must be a non-negative integer.")
                count = int(raw_count)
                if str(count) != str(raw_count).strip() or count < 0 or count > 2_147_483_647:
                    return StepExecutionOutcome("Sub-counter count must be a non-negative integer.")
                if not execution_safety_check(context, cancellation, safety_check)():
                    return StepExecutionOutcome("Sub-counter update was blocked by runtime safety policy.")
                row = self.sub_counter_store.set_count(channel_id.strip(), count)
            except (KeyError, TypeError, ValueError, OSError, OverflowError):
                return StepExecutionOutcome("Sub-counter count could not be updated.")
            if cancellation.is_set() or not execution_safety_check(context, cancellation, safety_check)():
                return StepExecutionOutcome("Sub-counter was updated but its result could not be published because execution was cancelled or safety changed.")
            context.variables.set("success", True)
            context.variables.set(config.get("variable_name", "subCounter"), row["count"])
            context.variables.set("subCounter.count", row["count"])
            context.variables.set("subCounter.rollover", row["rollover"])
            context.variables.set("subCounter.rolloverCount", row["rollover_count"])
            return None

        def sub_counter_increment(config, context, cancellation):
            if cancellation.is_set():
                return StepExecutionOutcome("Execution cancelled.")
            safety_check = context.metadata.get("_native_action_safety_check")
            if not execution_safety_check(context, cancellation, safety_check)():
                return StepExecutionOutcome("Sub-counter increment was blocked by runtime safety policy.")
            try:
                arguments = context.arguments.snapshot()
                channel_id = interpolate_template(
                    config.get("channel_id") or arguments.get("broadcaster_id") or arguments.get("channel_id") or "",
                    context.arguments, context.variables)
                raw_amount = interpolate_template(str(config.get("amount", 1)), context.arguments, context.variables)
                raw_rollover = interpolate_template(str(config.get("rollover_at", 0)), context.arguments, context.variables)
                if not isinstance(channel_id, str) or not channel_id.strip():
                    return StepExecutionOutcome("Sub-counter requires an explicit broadcaster/channel ID.")
                amount = int(raw_amount)
                rollover_at = int(raw_rollover)
                if (str(amount) != str(raw_amount).strip() or amount < 1
                        or str(rollover_at) != str(raw_rollover).strip() or rollover_at < 0
                        or rollover_at == 1):
                    return StepExecutionOutcome("Sub-counter increment or rollover threshold is invalid.")
                if not execution_safety_check(context, cancellation, safety_check)():
                    return StepExecutionOutcome("Sub-counter increment was blocked by runtime safety policy.")
                row, rollover_crossings = self.sub_counter_store.increment_with_transition(channel_id.strip(), amount, rollover_at=rollover_at)
            except (KeyError, TypeError, ValueError, OSError, OverflowError):
                return StepExecutionOutcome("Sub-counter increment could not be applied.")
            if cancellation.is_set() or not execution_safety_check(context, cancellation, safety_check)():
                return StepExecutionOutcome("Sub-counter incremented but its result could not be published because execution was cancelled or safety changed.")
            context.variables.set("success", True)
            context.variables.set(config.get("variable_name", "subCounter"), row["count"])
            context.variables.set("subCounter.count", row["count"])
            context.variables.set("subCounter.rollover", row["rollover"])
            context.variables.set("subCounter.rolloverCount", row["rollover_count"])
            if rollover_crossings:
                rollover_event = NormalizedEvent(
                    provider="local", platform="twitch", event_type="sub_counter.rollover",
                    channel_id=channel_id.strip(), actor_id=None,
                    occurred_at=datetime.now(timezone.utc).isoformat(), delivery_id=str(uuid.uuid4()),
                    data={
                        "channel_id": channel_id.strip(), "count": row["count"],
                        "rollover": row["rollover"], "rollover_count": row["rollover_count"],
                        "rollover_threshold": rollover_at, "crossings": rollover_crossings,
                    },
                )
                try:
                    self.dispatch_event(rollover_event, safety_check=execution_safety_check(context, cancellation, safety_check))
                except (PermissionError, ValueError, RuntimeError):
                    return StepExecutionOutcome("Sub-counter incremented, but rollover trigger dispatch was blocked or unavailable.")
            return StepExecutionOutcome(result=dict(row), has_result=True)
        def points_leaderboard(config, context, cancellation):
            if cancellation.is_set(): return StepExecutionOutcome("Execution cancelled.")
            try:
                rows = self.points_store.leaderboard(config["definition_id"], config.get("count", 10),
                                                     config.get("offset", 0), config.get("platform"))
                context.variables.set("pointsLeaderboard", rows)
                context.variables.set("pointsLeaderboardCount", len(rows))
            except (KeyError, TypeError, ValueError, OSError):
                return StepExecutionOutcome("Points leaderboard is unavailable.")
            return StepExecutionOutcome(result={"definitionId": config["definition_id"], "count": len(rows), "entries": rows}, has_result=True)

        def points_define(config, context, cancellation):
            if cancellation.is_set(): return StepExecutionOutcome("Execution cancelled.")
            safety_check = context.metadata.get("_native_action_safety_check")
            if not execution_safety_check(context, cancellation, safety_check)():
                return StepExecutionOutcome("Points definition change was blocked by runtime safety policy.")
            try:
                definition = self.points_store.define(config["definition_id"], config["name"],
                                                      config["currency"], config.get("starting_balance", 0))
                context.variables.set("success", True)
                context.variables.set("pointsDefinitionId", config["definition_id"])
            except (KeyError, TypeError, ValueError, OSError):
                context.variables.set("success", False)
                return StepExecutionOutcome("Points definition could not be created.")
            return StepExecutionOutcome(result=definition, has_result=True)

        def points_get(config, context, cancellation):
            if cancellation.is_set(): return StepExecutionOutcome("Execution cancelled.")
            try:
                platform, user_id = point_identity(config, context)
                balance = self.points_store.get_balance(config["definition_id"], platform, user_id)
                context.variables.set(config.get("variable_name", "userPoints"), balance)
                context.variables.set("userPoints", balance)
            except (KeyError, TypeError, ValueError, OSError):
                return StepExecutionOutcome("Points balance is unavailable.")
            return StepExecutionOutcome(result={"definitionId": config["definition_id"], "platform": platform, "balance": balance}, has_result=True)

        def points_mutation(config, context, cancellation, operation):
            if cancellation.is_set(): return StepExecutionOutcome("Execution cancelled.")
            safety_check = context.metadata.get("_native_action_safety_check")
            allowed = execution_safety_check(context, cancellation, safety_check)
            if not allowed():
                return StepExecutionOutcome("Points mutation was blocked by runtime safety policy.")
            try:
                platform, user_id = point_identity(config, context)
                definition_id = config["definition_id"]
                if operation == "check":
                    balance = self.points_store.get_balance(definition_id, platform, user_id)
                    required = int(interpolate_template(str(config.get("amount", 0)), context.arguments, context.variables))
                    if required < 0: raise ValueError("Required points cannot be negative.")
                    enough = balance >= required
                    context.variables.set(config.get("variable_name", "userPoints"), balance)
                    context.variables.set("userPoints", balance)
                    context.variables.set("success", enough)
                    if not enough and config.get("break_on_failure", True):
                        return StepExecutionOutcome("User has insufficient points.")
                    return None
                if operation in {"reset", "delete"}:
                    if not allowed():
                        raise PermissionError("Runtime safety policy changed.")
                    balance = self.points_store.set_balance(definition_id, platform, user_id, 0, reason="native action reset")
                else:
                    amount_text = interpolate_template(str(config.get("amount", 0)), context.arguments, context.variables)
                    amount = int(amount_text)
                    if operation != "update" and amount < 0: raise ValueError("Points amount cannot be negative.")
                    if operation == "award":
                        if not allowed(): raise PermissionError("Runtime safety policy changed.")
                        arguments = context.arguments.snapshot()
                        group_names = self._resolve_points_membership_group_names(
                            arguments.get("provider"), platform, arguments.get("account_id"), user_id,
                        )
                        balance = self.points_store.award_with_multipliers(
                            definition_id, platform, user_id, amount, group_names=group_names,
                            reason="native action award",
                        )
                    elif operation == "spend":
                        if not allowed(): raise PermissionError("Runtime safety policy changed.")
                        try:
                            arguments = context.arguments.snapshot()
                            camel_redemption_id = arguments.get("redemptionId")
                            snake_redemption_id = arguments.get("redemption_id")
                            redemption_id = (
                                camel_redemption_id
                                if camel_redemption_id is not None
                                else snake_redemption_id
                            )
                            if (redemption_id is not None and snake_redemption_id is not None
                                    and redemption_id != snake_redemption_id):
                                raise ValueError("Conflicting Twitch redemption identities were supplied.")
                            operation_id = None
                            if redemption_id is not None:
                                provider = arguments.get("provider")
                                account_id = arguments.get("account_id")
                                if (provider != "twitch" or platform.casefold() != "twitch"
                                        or not isinstance(account_id, str) or not account_id.isascii()
                                        or not account_id.isdecimal()
                                        or not isinstance(redemption_id, str) or not redemption_id.strip()
                                        or len(redemption_id) > 256):
                                    raise ValueError("Twitch redemption spending requires verified broadcaster and redemption identities.")
                                transaction_identity = json.dumps(
                                    [provider, platform.casefold(), account_id, redemption_id.strip(), definition_id],
                                    ensure_ascii=True, separators=(",", ":"),
                                )
                                operation_id = "twitch-redemption:" + hashlib.sha256(
                                    transaction_identity.encode("utf-8")
                                ).hexdigest()
                            balance = self.points_store.spend(
                                definition_id, platform, user_id, amount,
                                operation_id=operation_id, reason="native action spend",
                            )
                        except InsufficientPointsError:
                            balance = self.points_store.get_balance(definition_id, platform, user_id)
                            context.variables.set(config.get("variable_name", "userPoints"), balance)
                            context.variables.set("userPoints", balance)
                            context.variables.set("success", False)
                            if config.get("break_on_failure", True):
                                return StepExecutionOutcome("User has insufficient points.")
                            return None
                    elif operation == "update":
                        if not allowed(): raise PermissionError("Runtime safety policy changed.")
                        balance = self.points_store.update(definition_id, platform, user_id, amount, reason="native action update")
                    else:
                        if not allowed(): raise PermissionError("Runtime safety policy changed.")
                        balance = self.points_store.set_balance(definition_id, platform, user_id, amount, reason="native action set")
                context.variables.set(config.get("variable_name", "userPoints"), balance)
                context.variables.set("userPoints", balance)
            except (KeyError, TypeError, ValueError, OSError, PermissionError):
                context.variables.set("success", False)
                return StepExecutionOutcome("Points operation could not be completed.")
            context.variables.set("success", True)
            return StepExecutionOutcome(result={"definitionId": definition_id, "operation": operation, "balance": balance, "success": True}, has_result=True)

        def points_award_group(config, context, cancellation):
            if cancellation.is_set(): return StepExecutionOutcome("Execution cancelled.")
            safety_check = context.metadata.get("_native_action_safety_check")
            allowed = execution_safety_check(context, cancellation, safety_check)
            if not allowed():
                return StepExecutionOutcome("Group points award was blocked by runtime safety policy.")
            try:
                arguments = context.arguments.snapshot()
                provider = arguments.get("provider")
                platform = arguments.get("platform")
                account_id = arguments.get("account_id")
                if not all(isinstance(value, str) and value.strip() for value in (provider, platform, account_id)):
                    raise ValueError("A verified provider, platform and account identity are required.")
                resolver = context.metadata.get("_native_action_membership_group_members")
                if resolver is None:
                    resolver = self.membership_group_members
                if not callable(resolver):
                    raise ValueError("Membership group inventory is unavailable.")
                group = resolver(config["group_id"])
                if not isinstance(group, list) or not 1 <= len(group) <= 1000:
                    raise ValueError("Membership group is empty or exceeds the bounded bulk-award size.")
                members = []
                for member in group:
                    if not isinstance(member, Mapping):
                        raise ValueError("Membership record is invalid.")
                    if (member.get("provider") != provider or member.get("platform") != platform
                            or member.get("account_id") != account_id):
                        raise ValueError("Group contains members outside the current provider account.")
                    user_id = member.get("user_id")
                    if not isinstance(user_id, str) or not user_id.strip():
                        raise ValueError("Group member has no immutable user ID.")
                    members.append((platform, user_id))
                amount = int(interpolate_template(str(config["amount"]), context.arguments, context.variables))
                if amount < 0:
                    raise ValueError("Group award amount cannot be negative.")
                # Recheck at the mutation boundary; one atomic store operation
                # either awards every selected member or none of them.
                if not allowed():
                    raise PermissionError("Runtime safety policy changed.")
                membership_snapshot = self.membership_group_store.snapshot()
                group_names_by_member = {}
                for member_platform, member_user_id in members:
                    group_names_by_member[(member_platform, member_user_id)] = [
                        candidate["name"]
                        for candidate in membership_snapshot["groups"].values()
                        if any(
                            stored.get("provider") == provider
                            and stored.get("platform") == platform
                            and stored.get("account_id") == account_id
                            and stored.get("user_id") == member_user_id
                            for stored in candidate["members"].values()
                        )
                    ]
                awarded = self.points_store.award_many(
                    config["definition_id"], members, amount,
                    group_names_by_member=group_names_by_member,
                    reason="native action membership group award",
                )
                context.variables.set(config.get("variable_name", "pointsAwardedUsers"), awarded)
                context.variables.set("pointsAwardedUsers", awarded)
                context.variables.set("pointsAwardAmount", amount)
                context.variables.set("success", True)
            except (KeyError, TypeError, ValueError, OSError, PermissionError):
                context.variables.set("success", False)
                return StepExecutionOutcome("Points group award could not be completed.")
            return StepExecutionOutcome(result={"definitionId": config["definition_id"], "awardedUsers": awarded, "amountPerUser": amount}, has_result=True)

        def points_transfer(config, context, cancellation):
            if cancellation.is_set(): return StepExecutionOutcome("Execution cancelled.")
            safety_check = context.metadata.get("_native_action_safety_check")
            if not execution_safety_check(context, cancellation, safety_check)():
                return StepExecutionOutcome("Points transfer was blocked by runtime safety policy.")
            try:
                arguments = context.arguments.snapshot()
                source_platform = interpolate_template(config.get("source_platform") or arguments.get("platform") or "", context.arguments, context.variables)
                target_platform = interpolate_template(config.get("target_platform") or source_platform, context.arguments, context.variables)
                source_id = interpolate_template(config["source_user_id"], context.arguments, context.variables)
                target_id = interpolate_template(config["target_user_id"], context.arguments, context.variables)
                amount = int(interpolate_template(str(config["amount"]), context.arguments, context.variables))
                # Transfer is an atomic persistent mutation. Recheck after
                # resolving every template and immediately before the ledger
                # transaction so an emergency-stop/deadline change cannot
                # slip through the initial admission check.
                if not execution_safety_check(context, cancellation, safety_check)():
                    raise PermissionError("Runtime safety policy changed.")
                source, target = self.points_store.transfer(config["definition_id"], source_platform, source_id, target_platform, target_id, amount)
                base = config.get("variable_name", "userPoints")
                context.variables.set(base + "Source", source)
                context.variables.set(base + "Target", target)
            except (KeyError, TypeError, ValueError, OSError, PermissionError):
                context.variables.set("success", False)
                return StepExecutionOutcome("Points transfer could not be completed.")
            context.variables.set("success", True)
            return StepExecutionOutcome(result={"definitionId": config["definition_id"], "sourceBalance": source, "targetBalance": target, "amount": amount}, has_result=True)

        def twitch_user_profile(config, context, cancellation):
            """Resolve one public Twitch profile through the runtime's gated Helix adapter."""
            context.variables.set(config.get("variable_name", "twitchUser") + "Found", False)
            if cancellation.is_set() or not callable(self.twitch_user_profile_lookup):
                return StepExecutionOutcome("Native Twitch user profile lookup is unavailable.")
            safety_check = context.metadata.get("_native_action_safety_check")
            if not execution_safety_check(context, cancellation, safety_check)():
                return StepExecutionOutcome("Runtime safety interlocks do not permit Twitch profile lookup.")
            try:
                selector = config.get("login") or config.get("user_id")
                selector = interpolate_template(selector, context.arguments, context.variables)
                if not isinstance(selector, str) or not selector.strip() or len(selector) > 256:
                    raise ValueError("Invalid Twitch profile selector.")
                if config.get("login"):
                    profile = self.twitch_user_profile_lookup(login=selector.strip())
                else:
                    profile = self.twitch_user_profile_lookup(user_id=selector.strip())
                if profile is None:
                    raise LookupError("Twitch user was not found.")
                values = {
                    "id": profile.user_id, "login": profile.login,
                    "displayName": profile.display_name,
                    "broadcasterType": profile.broadcaster_type,
                    "description": profile.description,
                    "profileImageUrl": profile.profile_image_url,
                    "offlineImageUrl": profile.offline_image_url,
                    "createdAt": profile.created_at,
                }
                base = config.get("variable_name", "twitchUser")
                context.variables.set(base, values)
                for key, value in values.items():
                    context.variables.set(base + key[0].upper() + key[1:], value)
                context.variables.set(base + "Found", True)
                context.variables.set("twitchUserFound", True)
            except PermissionError:
                context.variables.set(config.get("variable_name", "twitchUser") + "Found", False)
                context.variables.set("twitchUserFound", False)
                return StepExecutionOutcome("Native Twitch viewer lookup is disabled or unauthorized.")
            except (LookupError, TypeError, ValueError, OSError):
                context.variables.set(config.get("variable_name", "twitchUser") + "Found", False)
                context.variables.set("twitchUserFound", False)
                return StepExecutionOutcome("Twitch user profile could not be resolved.")
            return StepExecutionOutcome(result=values, has_result=True)

        def twitch_channel_viewer_count(config, context, cancellation):
            """Read the current live viewer count; offline channels report zero and isLive=false."""
            context.variables.set(config.get("variable_name", "twitchViewer") + "Found", False)
            if cancellation.is_set() or not callable(self.twitch_viewer_count_lookup):
                return StepExecutionOutcome("Native Twitch viewer-count lookup is unavailable.")
            safety_check = context.metadata.get("_native_action_safety_check")
            if not execution_safety_check(context, cancellation, safety_check)():
                return StepExecutionOutcome("Runtime safety interlocks do not permit Twitch viewer-count lookup.")
            try:
                broadcaster_id = config.get("broadcaster_id")
                if broadcaster_id:
                    broadcaster_id = interpolate_template(broadcaster_id, context.arguments, context.variables)
                else:
                    broadcaster_lookup = context.arguments.lookup("broadcaster_id")
                    channel_lookup = context.arguments.lookup("channel_id")
                    broadcaster_id = (broadcaster_lookup.value if broadcaster_lookup.found
                                      else channel_lookup.value if channel_lookup.found else None)
                if not isinstance(broadcaster_id, str) or not re.fullmatch(r"[0-9]{1,32}", broadcaster_id):
                    raise ValueError("A configured Twitch broadcaster ID is required.")
                result = self.twitch_viewer_count_lookup(broadcaster_id)
                text_fields = {
                    "stream_id": 256, "started_at": 80, "user_login": 64,
                    "user_name": 120, "game_id": 64, "game_name": 120,
                    "title": 500, "language": 32, "type": 16,
                }
                if (not isinstance(result, Mapping) or type(result.get("is_live")) is not bool
                        or type(result.get("viewer_count")) is not int
                        or not 0 <= result["viewer_count"] <= 100_000_000
                        or (not result["is_live"] and result["viewer_count"] != 0)):
                    raise ValueError("Twitch viewer-count response is invalid.")
                stream_values = {}
                for key, maximum in text_fields.items():
                    value = result.get(key, "")
                    if (not isinstance(value, str) or len(value) > maximum
                            or any(ord(char) < 32 or ord(char) == 127
                                   or 0xD800 <= ord(char) <= 0xDFFF for char in value)):
                        raise ValueError("Twitch stream metadata is invalid.")
                    stream_values[key] = value
                tags = result.get("tags", [])
                is_mature = result.get("is_mature", False)
                if (not isinstance(tags, list) or len(tags) > 100
                        or any(not isinstance(tag, str) or len(tag) > 64
                               or any(ord(char) < 32 or ord(char) == 127
                                      or 0xD800 <= ord(char) <= 0xDFFF for char in tag)
                               for tag in tags)
                        or type(is_mature) is not bool):
                    raise ValueError("Twitch stream metadata is invalid.")
                values = {
                    "isLive": result["is_live"], "viewerCount": result["viewer_count"],
                    "streamId": stream_values["stream_id"], "startedAt": stream_values["started_at"],
                    "userLogin": stream_values["user_login"], "userName": stream_values["user_name"],
                    "gameId": stream_values["game_id"], "gameName": stream_values["game_name"],
                    "title": stream_values["title"], "language": stream_values["language"],
                    "type": stream_values["type"], "tags": list(tags), "isMature": is_mature,
                }
                base = config.get("variable_name", "twitchViewer")
                context.variables.set(base, values)
                for key, value in values.items():
                    context.variables.set(base + key[0].upper() + key[1:], value)
                context.variables.set("twitchViewerCount", values["viewerCount"])
                context.variables.set("twitchStreamLive", values["isLive"])
                context.variables.set("twitchStreamTitle", values["title"])
                context.variables.set("twitchStreamGame", values["gameName"])
                context.variables.set("twitchStreamLanguage", values["language"])
                context.variables.set("twitchStreamStartedAt", values["startedAt"])
                context.variables.set("twitchStreamTags", values["tags"])
                context.variables.set("twitchStreamMature", values["isMature"])
                context.variables.set(base + "Found", True)
                context.variables.set("twitchViewerCountFound", True)
            except PermissionError:
                context.variables.set(config.get("variable_name", "twitchViewer") + "Found", False)
                context.variables.set("twitchViewerCountFound", False)
                return StepExecutionOutcome("Native Twitch viewer lookup is disabled or unauthorized.")
            except (LookupError, TypeError, ValueError, OSError, RuntimeError):
                context.variables.set(config.get("variable_name", "twitchViewer") + "Found", False)
                context.variables.set("twitchViewerCountFound", False)
                return StepExecutionOutcome("Twitch viewer count could not be resolved.")
            return StepExecutionOutcome(result=values, has_result=True)

        def twitch_channel_subscriber_count(config, context, cancellation):
            """Read the broadcaster-authorized total subscriber count into local variables."""
            context.variables.set(config.get("variable_name", "twitchSubscribers") + "Found", False)
            if cancellation.is_set() or not callable(self.twitch_subscriber_count_lookup):
                return StepExecutionOutcome("Native Twitch subscriber-count lookup is unavailable.")
            safety_check = context.metadata.get("_native_action_safety_check")
            if not execution_safety_check(context, cancellation, safety_check)():
                return StepExecutionOutcome("Runtime safety interlocks do not permit Twitch subscriber lookup.")
            try:
                broadcaster_id = config.get("broadcaster_id")
                if broadcaster_id:
                    broadcaster_id = interpolate_template(broadcaster_id, context.arguments, context.variables)
                else:
                    broadcaster_lookup = context.arguments.lookup("broadcaster_id")
                    channel_lookup = context.arguments.lookup("channel_id")
                    broadcaster_id = (broadcaster_lookup.value if broadcaster_lookup.found
                                      else channel_lookup.value if channel_lookup.found else None)
                if not isinstance(broadcaster_id, str) or not re.fullmatch(r"[0-9]{1,32}", broadcaster_id):
                    raise ValueError("A configured Twitch broadcaster ID is required.")
                count = self.twitch_subscriber_count_lookup(broadcaster_id)
                if type(count) is not int or not 0 <= count <= 100_000_000:
                    raise ValueError("Twitch subscriber-count response is invalid.")
                base = config.get("variable_name", "twitchSubscribers")
                context.variables.set(base, count)
                context.variables.set(base + "Count", count)
                context.variables.set("twitchSubscriberCount", count)
                context.variables.set(base + "Found", True)
                context.variables.set("twitchSubscriberCountFound", True)
            except PermissionError:
                context.variables.set(config.get("variable_name", "twitchSubscribers") + "Found", False)
                context.variables.set("twitchSubscriberCountFound", False)
                return StepExecutionOutcome("Native Twitch subscriber lookup is disabled or unauthorized.")
            except (LookupError, TypeError, ValueError, OSError, RuntimeError, ConnectionError):
                context.variables.set(config.get("variable_name", "twitchSubscribers") + "Found", False)
                context.variables.set("twitchSubscriberCountFound", False)
                return StepExecutionOutcome("Twitch subscriber count could not be resolved.")
            return StepExecutionOutcome(result=count, has_result=True)


        def twitch_channel_follower_count(config, context, cancellation):
            """Read the authorized broadcaster's aggregate follower count."""
            context.variables.set(config.get("variable_name", "twitchFollowers") + "Found", False)
            if cancellation.is_set() or not callable(self.twitch_follower_count_lookup):
                return StepExecutionOutcome("Native Twitch follower-count lookup is unavailable.")
            safety_check = context.metadata.get("_native_action_safety_check")
            if not execution_safety_check(context, cancellation, safety_check)():
                return StepExecutionOutcome("Runtime safety interlocks do not permit Twitch follower lookup.")
            try:
                broadcaster_id = config.get("broadcaster_id")
                if broadcaster_id:
                    broadcaster_id = interpolate_template(broadcaster_id, context.arguments, context.variables)
                else:
                    broadcaster_lookup = context.arguments.lookup("broadcaster_id")
                    channel_lookup = context.arguments.lookup("channel_id")
                    broadcaster_id = (broadcaster_lookup.value if broadcaster_lookup.found
                                      else channel_lookup.value if channel_lookup.found else None)
                if not isinstance(broadcaster_id, str) or not re.fullmatch(r"[0-9]{1,32}", broadcaster_id):
                    raise ValueError("A configured Twitch broadcaster ID is required.")
                count = self.twitch_follower_count_lookup(broadcaster_id)
                if type(count) is not int or not 0 <= count <= 100_000_000:
                    raise ValueError("Twitch follower-count response is invalid.")
                base = config.get("variable_name", "twitchFollowers")
                context.variables.set(base, count)
                context.variables.set(base + "Count", count)
                context.variables.set("twitchFollowerCount", count)
                context.variables.set(base + "Found", True)
                context.variables.set("twitchFollowerCountFound", True)
            except PermissionError:
                context.variables.set(config.get("variable_name", "twitchFollowers") + "Found", False)
                context.variables.set("twitchFollowerCountFound", False)
                return StepExecutionOutcome("Native Twitch follower lookup is disabled or unauthorized.")
            except (LookupError, TypeError, ValueError, OSError, RuntimeError):
                context.variables.set(config.get("variable_name", "twitchFollowers") + "Found", False)
                context.variables.set("twitchFollowerCountFound", False)
                return StepExecutionOutcome("Twitch follower count could not be resolved.")
            return StepExecutionOutcome(result=count, has_result=True)


        def twitch_latest_follower(config, context, cancellation):
            """Publish the latest follower's minimized public identity and timestamp."""
            context.variables.set(config.get("variable_name", "twitchLatestFollower") + "Found", False)
            if cancellation.is_set() or not callable(self.twitch_latest_follower_lookup):
                return StepExecutionOutcome("Native Twitch latest-follower lookup is unavailable.")
            safety_check = context.metadata.get("_native_action_safety_check")
            if not execution_safety_check(context, cancellation, safety_check)():
                return StepExecutionOutcome("Runtime safety interlocks do not permit Twitch follower lookup.")
            try:
                broadcaster_id = config.get("broadcaster_id")
                if broadcaster_id:
                    broadcaster_id = interpolate_template(broadcaster_id, context.arguments, context.variables)
                else:
                    b = context.arguments.lookup("broadcaster_id")
                    c = context.arguments.lookup("channel_id")
                    broadcaster_id = b.value if b.found else c.value if c.found else None
                if not isinstance(broadcaster_id, str) or not re.fullmatch(r"[0-9]{1,32}", broadcaster_id):
                    raise ValueError("A configured Twitch broadcaster ID is required.")
                follower = self.twitch_latest_follower_lookup(broadcaster_id)
                base = config.get("variable_name", "twitchLatestFollower")
                if follower is None:
                    context.variables.set(base, {})
                    context.variables.set(base + "Found", False)
                    context.variables.set("twitchLatestFollowerFound", False)
                    return StepExecutionOutcome(result=None, has_result=True)
                values = _valid_twitch_follower_record(follower)
                if values is None:
                    raise ValueError("Twitch latest-follower response is invalid.")
                context.variables.set(base, values)
                for key, value in values.items():
                    context.variables.set(base + key[0].upper() + key[1:], value)
                context.variables.set(base + "Found", True)
                context.variables.set("twitchLatestFollowerFound", True)
            except PermissionError:
                context.variables.set(config.get("variable_name", "twitchLatestFollower") + "Found", False)
                context.variables.set("twitchLatestFollowerFound", False)
                return StepExecutionOutcome("Native Twitch follower lookup is disabled or unauthorized.")
            except (LookupError, TypeError, ValueError, OSError, RuntimeError, ConnectionError):
                context.variables.set(config.get("variable_name", "twitchLatestFollower") + "Found", False)
                context.variables.set("twitchLatestFollowerFound", False)
                return StepExecutionOutcome("Twitch latest follower could not be resolved.")
            return StepExecutionOutcome(result=values, has_result=True)

        def twitch_recent_followers(config, context, cancellation):
            """Read one bounded page of followers and publish workflow variables."""
            base = config.get("variable_name", "twitchRecentFollowers")
            context.variables.set(base + "Found", False)
            if cancellation.is_set() or not callable(self.twitch_recent_followers_lookup):
                return StepExecutionOutcome("Native Twitch recent-follower lookup is unavailable.")
            safety_check = context.metadata.get("_native_action_safety_check")
            if not execution_safety_check(context, cancellation, safety_check)():
                return StepExecutionOutcome("Runtime safety interlocks do not permit Twitch follower lookup.")
            try:
                broadcaster_id = config.get("broadcaster_id")
                if broadcaster_id:
                    broadcaster_id = interpolate_template(broadcaster_id, context.arguments, context.variables)
                else:
                    b = context.arguments.lookup("broadcaster_id")
                    ch = context.arguments.lookup("channel_id")
                    broadcaster_id = b.value if b.found else ch.value if ch.found else None
                if not isinstance(broadcaster_id, str) or re.fullmatch(r"[0-9]{1,32}", broadcaster_id) is None:
                    raise ValueError("A configured Twitch broadcaster ID is required.")
                first = config.get("first", 20)
                if type(first) is str and first.isdecimal():
                    first = int(first)
                if type(first) is not int or not 1 <= first <= 100:
                    raise ValueError("Follower page size must be from 1 to 100.")
                cursor = config.get("after")
                if cursor:
                    cursor = interpolate_template(cursor, context.arguments, context.variables)
                else:
                    cursor = None
                if cursor is not None and (
                    not isinstance(cursor, str) or not 1 <= len(cursor) <= 512
                    or any(ord(char) < 33 or ord(char) > 126 for char in cursor)
                ):
                    raise ValueError("A valid Twitch pagination cursor is required.")
                page = self.twitch_recent_followers_lookup(broadcaster_id, first=first, after=cursor)
                if (not isinstance(page, Mapping) or not isinstance(page.get("followers"), list)
                        or len(page["followers"]) > first or type(page.get("total")) is not int
                        or page["total"] < len(page["followers"])):
                    raise ValueError("Twitch recent-follower response is invalid.")
                followers = []
                for item in page["followers"]:
                    if not isinstance(item, Mapping):
                        raise ValueError("Twitch follower record is invalid.")
                    user_id, login, name, followed_at = (
                        item.get("user_id"), item.get("login"), item.get("name"), item.get("followed_at")
                    )
                    normalized = _valid_twitch_follower_record(item)
                    if normalized is None:
                        raise ValueError("Twitch follower record is invalid.")
                    followers.append(normalized)
                next_cursor = page.get("next_cursor")
                if next_cursor is not None and (
                    not isinstance(next_cursor, str) or not 1 <= len(next_cursor) <= 512
                    or any(ord(char) < 33 or ord(char) > 126 for char in next_cursor)
                ):
                    raise ValueError("Twitch pagination cursor is invalid.")
                values = {"followers": followers, "count": len(followers),
                          "total": page["total"], "nextCursor": next_cursor or ""}
                context.variables.set(base, values)
                context.variables.set(base + "Followers", followers)
                context.variables.set(base + "Count", len(followers))
                context.variables.set(base + "Total", page["total"])
                context.variables.set(base + "NextCursor", next_cursor or "")
                context.variables.set(base + "Found", True)
                context.variables.set("twitchRecentFollowersFound", True)
                return StepExecutionOutcome(result=values, has_result=True)
            except PermissionError:
                return StepExecutionOutcome("Native Twitch follower lookup is disabled or unauthorized.")
            except (LookupError, TypeError, ValueError, OSError, RuntimeError, ConnectionError):
                return StepExecutionOutcome("Twitch recent followers could not be resolved.")

        def twitch_recent_subscribers(config, context, cancellation):
            """Read one bounded page of subscribers and publish workflow variables."""
            base = config.get("variable_name", "twitchRecentSubscribers")
            context.variables.set(base + "Found", False)
            if cancellation.is_set() or not callable(self.twitch_recent_subscribers_lookup):
                return StepExecutionOutcome("Native Twitch recent-subscriber lookup is unavailable.")
            safety_check = context.metadata.get("_native_action_safety_check")
            if not execution_safety_check(context, cancellation, safety_check)():
                return StepExecutionOutcome("Runtime safety interlocks do not permit Twitch subscriber lookup.")
            try:
                broadcaster_id = config.get("broadcaster_id")
                if broadcaster_id:
                    broadcaster_id = interpolate_template(broadcaster_id, context.arguments, context.variables)
                else:
                    b = context.arguments.lookup("broadcaster_id")
                    ch = context.arguments.lookup("channel_id")
                    broadcaster_id = b.value if b.found else ch.value if ch.found else None
                if not isinstance(broadcaster_id, str) or re.fullmatch(r"[0-9]{1,32}", broadcaster_id) is None:
                    raise ValueError("A configured Twitch broadcaster ID is required.")
                first = config.get("first", 20)
                if type(first) is str and first.isdecimal():
                    first = int(first)
                if type(first) is not int or not 1 <= first <= 100:
                    raise ValueError("Subscriber page size must be from 1 to 100.")
                cursor = config.get("after")
                if cursor:
                    cursor = interpolate_template(cursor, context.arguments, context.variables)
                else:
                    cursor = None
                if cursor is not None and (
                    not isinstance(cursor, str) or not 1 <= len(cursor) <= 512
                    or any(ord(char) < 33 or ord(char) > 126 for char in cursor)
                ):
                    raise ValueError("A valid Twitch pagination cursor is required.")
                page = self.twitch_recent_subscribers_lookup(broadcaster_id, first=first, after=cursor)
                if (not isinstance(page, Mapping) or not isinstance(page.get("subscribers"), list)
                        or len(page["subscribers"]) > first or type(page.get("total")) is not int
                        or not len(page["subscribers"]) <= page["total"] <= 1000000000):
                    raise ValueError("Twitch recent-subscriber response is invalid.")
                subscribers = []
                for item in page["subscribers"]:
                    normalized = _valid_twitch_subscriber_record(item)
                    if normalized is None:
                        raise ValueError("Twitch subscriber record is invalid.")
                    subscribers.append(normalized)
                next_cursor = page.get("next_cursor")
                if next_cursor is not None and (
                    not isinstance(next_cursor, str) or not 1 <= len(next_cursor) <= 512
                    or any(ord(char) < 33 or ord(char) > 126 for char in next_cursor)
                ):
                    raise ValueError("Twitch pagination cursor is invalid.")
                values = {"subscribers": subscribers, "count": len(subscribers),
                          "total": page["total"], "nextCursor": next_cursor or ""}
                context.variables.set(base, values)
                context.variables.set(base + "Subscribers", subscribers)
                context.variables.set(base + "Count", len(subscribers))
                context.variables.set(base + "Total", page["total"])
                context.variables.set(base + "NextCursor", next_cursor or "")
                context.variables.set(base + "Found", True)
                context.variables.set("twitchRecentSubscribersFound", True)
                return StepExecutionOutcome(result=values, has_result=True)
            except PermissionError:
                return StepExecutionOutcome("Native Twitch subscriber lookup is disabled or unauthorized.")
            except (LookupError, TypeError, ValueError, OSError, RuntimeError, ConnectionError):
                return StepExecutionOutcome("Twitch recent subscribers could not be resolved.")

        def twitch_follow_age(config, context, cancellation):
            """Resolve a target and publish deterministic Twitch follow-age outputs."""
            context.variables.set(config.get("variable_name", "followAge") + "Found", False)
            if cancellation.is_set() or not callable(self.twitch_follow_age_lookup):
                return StepExecutionOutcome("Native Twitch follow-age lookup is unavailable.")
            safety_check = context.metadata.get("_native_action_safety_check")
            if not execution_safety_check(context, cancellation, safety_check)():
                return StepExecutionOutcome("Runtime safety interlocks do not permit Twitch follower lookup.")
            base = config.get("variable_name", "followAge")
            try:
                broadcaster_id = config.get("broadcaster_id")
                if broadcaster_id:
                    broadcaster_id = interpolate_template(broadcaster_id, context.arguments, context.variables)
                else:
                    b = context.arguments.lookup("broadcaster_id")
                    ch = context.arguments.lookup("channel_id")
                    broadcaster_id = b.value if b.found else ch.value if ch.found else None
                if not isinstance(broadcaster_id, str) or re.fullmatch(r"[0-9]{1,32}", broadcaster_id) is None:
                    raise ValueError("A configured Twitch broadcaster ID is required.")
                source = config.get("target_source", "invoking_user")
                target = None
                if source == "variable":
                    found = context.variables.lookup(config.get("target_variable", "targetUser"))
                    target = found.value if found.found else None
                elif source == "input_token":
                    event_lookup = context.arguments.lookup("event")
                    event_data = event_lookup.value if event_lookup.found and isinstance(event_lookup.value, Mapping) else {}
                    for candidate in (event_data.get("text"), event_data.get("message"),
                                      context.arguments.lookup("input").value if context.arguments.lookup("input").found else None,
                                      context.arguments.lookup("input_text").value if context.arguments.lookup("input_text").found else None,
                                      context.arguments.lookup("raw_input").value if context.arguments.lookup("raw_input").found else None):
                        if isinstance(candidate, str) and candidate.strip():
                            tokens = candidate.strip().split()
                            matched = context.arguments.lookup("matched_trigger_types")
                            if (matched.found and isinstance(matched.value, list)
                                    and "chat.command" in matched.value and len(tokens) > 1):
                                tokens = tokens[1:]
                            target = tokens[0] if tokens else None
                            break
                else:
                    event_lookup = context.arguments.lookup("event")
                    event_data = event_lookup.value if event_lookup.found and isinstance(event_lookup.value, Mapping) else {}
                    actor = context.metadata.get("actor")
                    if isinstance(actor, Mapping):
                        target = actor.get("user_id") or actor.get("id") or actor.get("login") or actor.get("name")
                    if target is None:
                        target = event_data.get("user_id") or event_data.get("user_login") or event_data.get("user_name")
                    if target is None:
                        for key in ("actor_id", "user_id", "user_login", "username", "user_name", "user"):
                            found = context.arguments.lookup(key)
                            if found.found and isinstance(found.value, str) and found.value.strip():
                                target = found.value.strip()
                                break
                if isinstance(target, Mapping):
                    target = target.get("user_id") or target.get("id") or target.get("login") or target.get("name")
                if not isinstance(target, str) or not target.strip() or len(target.strip()) > 128:
                    raise ValueError("A valid follow-age target is required.")
                result = self.twitch_follow_age_lookup(broadcaster_id, target.strip().lstrip("@"))
                if not isinstance(result, Mapping) or type(result.get("is_following")) is not bool:
                    raise ValueError("Twitch follow-age response is invalid.")
                values = {"isFollowing": result["is_following"], "userId": result.get("user_id", ""),
                          "login": result.get("login", ""), "displayName": result.get("name", ""),
                          "followedAt": result.get("followed_at") or ""}
                if result["is_following"]:
                    timestamp = result.get("followed_at")
                    if not isinstance(timestamp, str) or len(timestamp) > 64:
                        raise ValueError("Twitch follow timestamp is invalid.")
                    followed = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
                    if followed.tzinfo is None:
                        raise ValueError("Twitch follow timestamp must include a timezone.")
                    now = datetime.now(followed.tzinfo)
                    if followed > now:
                        raise ValueError("Twitch follow timestamp is in the future.")
                    total_seconds = int((now - followed).total_seconds())
                    import calendar
                    years = now.year - followed.year
                    anniversary_day = min(followed.day, calendar.monthrange(followed.year + years, followed.month)[1])
                    anniversary = followed.replace(year=followed.year + years, day=anniversary_day)
                    if anniversary > now:
                        years -= 1
                        anniversary_day = min(followed.day, calendar.monthrange(followed.year + years, followed.month)[1])
                        anniversary = followed.replace(year=followed.year + years, day=anniversary_day)
                    months = (now.year - anniversary.year) * 12 + now.month - anniversary.month
                    month_year = anniversary.year + (anniversary.month - 1 + months) // 12
                    month_month = (anniversary.month - 1 + months) % 12 + 1
                    month_day = min(anniversary.day, calendar.monthrange(month_year, month_month)[1])
                    cursor = anniversary.replace(year=month_year, month=month_month, day=month_day)
                    if cursor > now:
                        months -= 1
                        month_year = anniversary.year + (anniversary.month - 1 + months) // 12
                        month_month = (anniversary.month - 1 + months) % 12 + 1
                        month_day = min(anniversary.day, calendar.monthrange(month_year, month_month)[1])
                        cursor = anniversary.replace(year=month_year, month=month_month, day=month_day)
                    remainder = int((now - cursor).total_seconds())
                    days, remainder = divmod(remainder, 86400)
                    hours, remainder = divmod(remainder, 3600)
                    minutes, seconds = divmod(remainder, 60)
                    age = {"years": years, "months": months, "days": days, "hours": hours, "minutes": minutes, "seconds": seconds}
                    values.update({"age": age, "totalDays": total_seconds // 86400,
                        "totalMinutes": total_seconds // 60, "totalSeconds": total_seconds,
                        "long": f"{years} years, {months} months, {days} days, {hours} hours, {minutes} minutes, {seconds} seconds",
                        "short": f"{years}y {months}mo {days}d {hours}h {minutes}m {seconds}s"})
                else:
                    values.update({"age": {"years": 0, "months": 0, "days": 0, "hours": 0, "minutes": 0, "seconds": 0},
                        "totalDays": 0, "totalMinutes": 0, "totalSeconds": 0, "long": "", "short": ""})
                context.variables.set(base, values)
                for key, value in values.items():
                    context.variables.set(base + key[0].upper() + key[1:], value)
                context.variables.set("isFollowing", values["isFollowing"])
                # Keep the action's success flag in the configured namespace as
                # well as the legacy global alias, matching the other lookup steps.
                context.variables.set(base + "Found", True)
                context.variables.set("followAgeFound", True)
            except PermissionError:
                context.variables.set(base + "Found", False)
                context.variables.set("followAgeFound", False)
                return StepExecutionOutcome("Native Twitch follower lookup is disabled or unauthorized.")
            except (LookupError, TypeError, ValueError, OSError, RuntimeError, ConnectionError):
                context.variables.set(base + "Found", False)
                context.variables.set("followAgeFound", False)
                return StepExecutionOutcome("Twitch follow age could not be resolved.")
            return StepExecutionOutcome(result=values, has_result=True)


        def twitch_creator_goals(config, context, cancellation):
            base = config.get("variable_name", "twitchGoals")
            context.variables.set(base + "Found", False)
            if cancellation.is_set() or not callable(self.twitch_creator_goals_lookup):
                return StepExecutionOutcome("Native Twitch creator goals lookup is unavailable.")
            safety_check = context.metadata.get("_native_action_safety_check")
            if not execution_safety_check(context, cancellation, safety_check)():
                return StepExecutionOutcome("Runtime safety interlocks do not permit Twitch creator goals lookup.")
            try:
                broadcaster_id = config.get("broadcaster_id")
                if broadcaster_id:
                    broadcaster_id = interpolate_template(broadcaster_id, context.arguments, context.variables)
                else:
                    lookup = context.arguments.lookup("broadcaster_id")
                    channel = context.arguments.lookup("channel_id")
                    broadcaster_id = lookup.value if lookup.found else channel.value if channel.found else None
                if not isinstance(broadcaster_id, str) or not broadcaster_id.isdigit() or len(broadcaster_id) > 32:
                    raise ValueError("A numeric broadcaster ID is required.")
                goals = self.twitch_creator_goals_lookup(broadcaster_id)
                if not _valid_twitch_record_list(goals, maximum=100):
                    raise ValueError("Twitch creator goals response is invalid.")
                context.variables.set(base, goals)
                context.variables.set(base + "Count", len(goals))
                context.variables.set(base + "Found", bool(goals))
                context.variables.set("twitchGoals", goals)
                context.variables.set("twitchGoalsCount", len(goals))
                return StepExecutionOutcome(result=goals, has_result=True)
            except (PermissionError, ValueError, LookupError, OSError, RuntimeError, ConnectionError) as exc:
                return StepExecutionOutcome(str(exc) or "Twitch creator goals lookup failed.")

        def twitch_charity_campaign(config, context, cancellation):
            """Read the active charity campaign without exposing the broadcaster token."""
            base = config.get("variable_name", "twitchCharityCampaign")
            context.variables.set(base + "Found", False)
            if cancellation.is_set() or not callable(self.twitch_charity_campaign_lookup):
                return StepExecutionOutcome("Native Twitch charity campaign lookup is unavailable.")
            safety_check = context.metadata.get("_native_action_safety_check")
            if not execution_safety_check(context, cancellation, safety_check)():
                return StepExecutionOutcome("Runtime safety interlocks do not permit Twitch charity campaign lookup.")
            try:
                broadcaster_id = config.get("broadcaster_id")
                if broadcaster_id:
                    broadcaster_id = interpolate_template(broadcaster_id, context.arguments, context.variables)
                else:
                    lookup = context.arguments.lookup("broadcaster_id")
                    channel = context.arguments.lookup("channel_id")
                    broadcaster_id = lookup.value if lookup.found else channel.value if channel.found else None
                if (not isinstance(broadcaster_id, str) or not broadcaster_id.isascii()
                        or not broadcaster_id.isdecimal() or not 1 <= len(broadcaster_id) <= 32):
                    raise ValueError("A numeric broadcaster ID is required.")
                campaign = self.twitch_charity_campaign_lookup(broadcaster_id)
                if campaign is None:
                    context.variables.set(base, {})
                    context.variables.set(base + "Found", False)
                    context.variables.set("twitchCharityCampaign", {})
                    context.variables.set("twitchCharityCampaignFound", False)
                    return StepExecutionOutcome(result=None, has_result=True)
                if not isinstance(campaign, Mapping) or campaign.get("broadcaster_id") != broadcaster_id:
                    raise ValueError("Twitch charity campaign response did not match the requested broadcaster.")
                context.variables.set(base, dict(campaign))
                for key, value in campaign.items():
                    if isinstance(key, str) and key:
                        suffix = "".join(part[:1].upper() + part[1:] for part in key.split("_") if part)
                        context.variables.set(base + suffix, value)
                context.variables.set(base + "Found", True)
                context.variables.set("twitchCharityCampaign", dict(campaign))
                context.variables.set("twitchCharityCampaignFound", True)
                return StepExecutionOutcome(result=dict(campaign), has_result=True)
            except (PermissionError, ValueError, LookupError, OSError, RuntimeError, ConnectionError) as exc:
                context.variables.set(base + "Found", False)
                return StepExecutionOutcome(str(exc) or "Twitch charity campaign lookup failed.")

        def twitch_stream_schedule(config, context, cancellation):
            base=config.get("variable_name","twitchSchedule");context.variables.set(base+"Found",False)
            if cancellation.is_set() or not callable(self.twitch_stream_schedule_lookup): return StepExecutionOutcome("Native Twitch stream schedule lookup is unavailable.")
            safety=context.metadata.get("_native_action_safety_check")
            if not execution_safety_check(context,cancellation,safety)(): return StepExecutionOutcome("Runtime safety interlocks do not permit Twitch stream schedule lookup.")
            try:
                bid=config.get("broadcaster_id")
                if bid: bid=interpolate_template(bid,context.arguments,context.variables)
                else:
                    found=context.arguments.lookup("broadcaster_id"); channel=context.arguments.lookup("channel_id");bid=found.value if found.found else channel.value if channel.found else None
                if not isinstance(bid,str) or not bid.isdigit() or len(bid)>32: raise ValueError("A numeric broadcaster ID is required.")
                cursor=config.get("cursor")
                if cursor: cursor=interpolate_template(cursor,context.arguments,context.variables)
                schedule=self.twitch_stream_schedule_lookup(bid,cursor)
                if not _valid_twitch_schedule(schedule):
                    raise ValueError("Twitch stream schedule response is invalid.")
                segments=schedule["segments"]
                context.variables.set(base,schedule);context.variables.set(base+"Segments",segments);context.variables.set(base+"Count",len(segments));context.variables.set(base+"Found",bool(segments));context.variables.set(base+"Cursor",schedule.get("cursor"))
                context.variables.set("twitchSchedule",schedule);context.variables.set("twitchScheduleSegments",segments);context.variables.set("twitchScheduleCount",len(segments));context.variables.set("twitchScheduleCursor",schedule.get("cursor"))
                return StepExecutionOutcome(result=schedule,has_result=True)
            except (PermissionError,ValueError,LookupError,OSError,RuntimeError,ConnectionError) as exc: return StepExecutionOutcome(str(exc) or "Twitch stream schedule lookup failed.")

        def twitch_channel_info(config, context, cancellation):
            """Fetch public broadcaster channel metadata and publish execution-local outputs."""
            context.variables.set(config.get("variable_name", "twitchChannel") + "Found", False)
            if cancellation.is_set() or not callable(self.twitch_channel_info_lookup):
                return StepExecutionOutcome("Native Twitch channel information lookup is unavailable.")
            safety_check = context.metadata.get("_native_action_safety_check")
            if not execution_safety_check(context, cancellation, safety_check)():
                return StepExecutionOutcome("Runtime safety interlocks do not permit Twitch channel lookup.")
            try:
                broadcaster_id = config.get("broadcaster_id")
                if broadcaster_id:
                    broadcaster_id = interpolate_template(broadcaster_id, context.arguments, context.variables)
                else:
                    broadcaster_lookup = context.arguments.lookup("broadcaster_id")
                    channel_lookup = context.arguments.lookup("channel_id")
                    broadcaster_id = (broadcaster_lookup.value if broadcaster_lookup.found
                                      else channel_lookup.value if channel_lookup.found else None)
                if not isinstance(broadcaster_id, str) or not broadcaster_id.isdigit() or len(broadcaster_id) > 32:
                    raise ValueError("A configured Twitch broadcaster ID is required.")
                info = self.twitch_channel_info_lookup(broadcaster_id)
                if info is None:
                    raise LookupError("Twitch channel was not found.")
                if not _valid_twitch_channel_info(info, broadcaster_id):
                    raise ValueError("Twitch channel information response is invalid.")
                values = {
                    "broadcasterId": info.broadcaster_id,
                    "broadcasterName": info.broadcaster_name,
                    "language": info.broadcaster_language,
                    "gameId": info.game_id, "gameName": info.game_name,
                    "title": info.title, "delay": info.delay,
                    "tags": list(info.tags),
                    "contentClassificationLabels": list(info.content_classification_labels),
                    "isBrandedContent": info.is_branded_content,
                }
                base = config.get("variable_name", "twitchChannel")
                context.variables.set(base, values)
                for key, value in values.items():
                    context.variables.set(base + key[0].upper() + key[1:], value)
                context.variables.set(base + "Found", True)
                context.variables.set("twitchChannelFound", True)
            except PermissionError:
                context.variables.set(config.get("variable_name", "twitchChannel") + "Found", False)
                context.variables.set("twitchChannelFound", False)
                return StepExecutionOutcome("Native Twitch viewer lookup is disabled or unauthorized.")
            except (LookupError, TypeError, ValueError, OSError, RuntimeError):
                context.variables.set(config.get("variable_name", "twitchChannel") + "Found", False)
                context.variables.set("twitchChannelFound", False)
                return StepExecutionOutcome("Twitch channel information could not be resolved.")
            return StepExecutionOutcome(result=values, has_result=True)




        def twitch_stream_marker_create(config,context,cancellation):
            context.variables.set("twitchStreamMarkerCreated",False)
            context.variables.set("twitchStreamMarkerOutcomeUnknown",False)
            if cancellation.is_set() or not callable(self.twitch_stream_marker_create): return StepExecutionOutcome("Native Twitch stream marker creation is unavailable.")
            safety=context.metadata.get("_native_action_safety_check")
            if not execution_safety_check(context,cancellation,safety)(): return StepExecutionOutcome("Runtime safety interlocks do not permit Twitch stream marker creation.")
            try:
                bid=config.get("broadcaster_id")
                if bid: bid=interpolate_template(bid,context.arguments,context.variables)
                else:
                    b=context.arguments.lookup("broadcaster_id"); c=context.arguments.lookup("channel_id"); bid=b.value if b.found else c.value if c.found else None
                if not isinstance(bid,str) or not bid.isdigit() or len(bid)>32: raise ValueError("A configured Twitch broadcaster ID is required.")
                description=interpolate_template(config.get("description",""),context.arguments,context.variables)
                result=self.twitch_stream_marker_create(bid,description)
            except PermissionError: return StepExecutionOutcome("The broadcaster account is missing channel:manage:broadcast.")
            except ValueError as exc: return StepExecutionOutcome(str(exc))
            except RuntimeError as exc:
                unknown=getattr(exc,"outcome_unknown",False) is True
                context.variables.set("twitchStreamMarkerOutcomeUnknown",unknown)
                if unknown: return StepExecutionOutcome("Stream marker outcome unknown. Inspect VOD markers before retrying.",result={"confirmed":False,"outcome_unknown":True},has_result=True)
                return StepExecutionOutcome("Twitch rejected stream marker creation.")
            marker_id = result.get("marker_id") if isinstance(result, dict) else None
            marker_user_id = result.get("user_id") if isinstance(result, dict) else None
            if (not isinstance(marker_id, str) or not marker_id or len(marker_id) > 128
                    or marker_user_id != bid):
                context.variables.set("twitchStreamMarkerOutcomeUnknown", True)
                return StepExecutionOutcome(
                    "Stream marker outcome unknown. Inspect VOD markers before retrying.",
                    result={"confirmed": False, "outcome_unknown": True}, has_result=True,
                )
            context.variables.set("twitchStreamMarkerCreated",True)
            values = {key: result[key] for key in ("marker_id", "created_at", "position_seconds", "description") if key in result}
            values.update({"confirmed": True, "broadcaster_id": bid, "outcome_unknown": False})
            return StepExecutionOutcome(result=values,has_result=True)

        def twitch_clip_create(config,context,cancellation):
            context.variables.set("twitchClipCreated",False)
            context.variables.set("twitchClipOutcomeUnknown",False)
            if cancellation.is_set() or not callable(self.twitch_clip_create): return StepExecutionOutcome("Native Twitch clip creation is unavailable.")
            safety=context.metadata.get("_native_action_safety_check")
            if not execution_safety_check(context,cancellation,safety)(): return StepExecutionOutcome("Runtime safety interlocks do not permit Twitch clip creation.")
            try:
                bid=config.get("broadcaster_id")
                if bid: bid=interpolate_template(bid,context.arguments,context.variables)
                else:
                    b=context.arguments.lookup("broadcaster_id"); c=context.arguments.lookup("channel_id"); bid=b.value if b.found else c.value if c.found else None
                if not isinstance(bid,str) or not bid.isdigit() or len(bid)>32: raise ValueError("A configured Twitch broadcaster ID is required.")
                result=self.twitch_clip_create(bid,config.get("has_delay",False))
            except PermissionError: return StepExecutionOutcome("The broadcaster account is missing clips:edit.")
            except ValueError as exc: return StepExecutionOutcome(str(exc))
            except RuntimeError as exc:
                unknown=getattr(exc,"outcome_unknown",False) is True
                context.variables.set("twitchClipOutcomeUnknown",unknown)
                if unknown: return StepExecutionOutcome("Clip creation outcome unknown. Check Twitch Clips before retrying.",result={"confirmed":False,"outcome_unknown":True},has_result=True)
                return StepExecutionOutcome("Twitch rejected clip creation.")
            clip_id = result.get("clip_id") if isinstance(result, dict) else None
            returned_broadcaster_id = result.get("broadcaster_id") if isinstance(result, dict) else None
            if (not isinstance(clip_id, str) or re.fullmatch(r"[A-Za-z0-9_-]{1,128}", clip_id) is None
                    or returned_broadcaster_id != bid):
                context.variables.set("twitchClipOutcomeUnknown", True)
                return StepExecutionOutcome(
                    "Clip creation outcome unknown. Check Twitch Clips before retrying.",
                    result={"confirmed": False, "outcome_unknown": True}, has_result=True,
                )
            context.variables.set("twitchClipCreated",True)
            values = {"clip_id": clip_id, "broadcaster_id": bid, "confirmed": True, "outcome_unknown": False}
            edit_url = result.get("edit_url")
            if isinstance(edit_url, str) and edit_url.startswith("https://clips.twitch.tv/") and len(edit_url) <= 2048:
                values["edit_url"] = edit_url
            return StepExecutionOutcome(result=values,has_result=True)

        def twitch_channel_set_language(config,context,cancellation):
            context.variables.set("twitchChannelLanguageUpdated",False)
            context.variables.set("twitchChannelLanguageOutcomeUnknown",False)
            if cancellation.is_set() or not callable(self.twitch_channel_language_update): return StepExecutionOutcome("Native Twitch channel language update is unavailable.")
            safety=context.metadata.get("_native_action_safety_check")
            if not execution_safety_check(context,cancellation,safety)(): return StepExecutionOutcome("Runtime safety interlocks do not permit Twitch channel updates.")
            try:
                bid=config.get("broadcaster_id")
                if bid: bid=interpolate_template(bid,context.arguments,context.variables)
                else:
                    b=context.arguments.lookup("broadcaster_id"); ch=context.arguments.lookup("channel_id"); bid=b.value if b.found else ch.value if ch.found else None
                language=interpolate_template(config.get("language",""),context.arguments,context.variables)
                if not isinstance(bid,str) or not bid.isdigit() or len(bid)>32: raise ValueError("A configured Twitch broadcaster ID is required.")
                result=self.twitch_channel_language_update(bid,language)
            except PermissionError: return StepExecutionOutcome("The broadcaster account is missing channel:manage:broadcast.")
            except ValueError as exc: return StepExecutionOutcome(str(exc))
            except RuntimeError as exc:
                unknown=getattr(exc,"outcome_unknown",False) is True
                context.variables.set("twitchChannelLanguageOutcomeUnknown",unknown)
                if unknown: return StepExecutionOutcome("Channel language outcome unknown. Verify Twitch before retrying.",result={"confirmed":False,"outcome_unknown":True},has_result=True)
                return StepExecutionOutcome("Twitch rejected the channel language update.")
            if result is not True:
                context.variables.set("twitchChannelLanguageOutcomeUnknown",True)
                return StepExecutionOutcome("Channel language outcome unknown. Verify Twitch before retrying.",result={"confirmed":False,"outcome_unknown":True},has_result=True)
            context.variables.set("twitchChannelLanguageUpdated",True)
            return StepExecutionOutcome(result={"confirmed":True,"broadcaster_id":bid,"language":language,"outcome_unknown":False},has_result=True)


        def twitch_channel_set_tags(config,context,cancellation):
            context.variables.set("twitchChannelTagsUpdated",False)
            context.variables.set("twitchChannelTagsOutcomeUnknown",False)
            if cancellation.is_set() or not callable(self.twitch_channel_tags_update): return StepExecutionOutcome("Native Twitch channel tag update is unavailable.")
            safety=context.metadata.get("_native_action_safety_check")
            if not execution_safety_check(context,cancellation,safety)(): return StepExecutionOutcome("Runtime safety interlocks do not permit Twitch channel updates.")
            try:
                bid=config.get("broadcaster_id")
                if bid: bid=interpolate_template(bid,context.arguments,context.variables)
                else:
                    b=context.arguments.lookup("broadcaster_id"); ch=context.arguments.lookup("channel_id"); bid=b.value if b.found else ch.value if ch.found else None
                tags=[interpolate_template(tag,context.arguments,context.variables) for tag in config.get("tags",[])]
                if not isinstance(bid,str) or not bid.isdigit() or len(bid)>32: raise ValueError("A configured Twitch broadcaster ID is required.")
                result=self.twitch_channel_tags_update(bid,tags)
            except PermissionError: return StepExecutionOutcome("The broadcaster account is missing channel:manage:broadcast.")
            except ValueError as exc: return StepExecutionOutcome(str(exc))
            except RuntimeError as exc:
                unknown=getattr(exc,"outcome_unknown",False) is True
                context.variables.set("twitchChannelTagsOutcomeUnknown",unknown)
                if unknown: return StepExecutionOutcome("Channel tag outcome unknown. Verify Twitch before retrying.",result={"confirmed":False,"outcome_unknown":True},has_result=True)
                return StepExecutionOutcome("Twitch rejected the channel tag update.")
            if result is not True:
                context.variables.set("twitchChannelTagsOutcomeUnknown",True)
                return StepExecutionOutcome("Channel tag outcome unknown. Verify Twitch before retrying.",result={"confirmed":False,"outcome_unknown":True},has_result=True)
            context.variables.set("twitchChannelTagsUpdated",True)
            return StepExecutionOutcome(result={"confirmed":True,"broadcaster_id":bid,"tags":tags,"outcome_unknown":False},has_result=True)


        def twitch_channel_set_category(config,context,cancellation):
            context.variables.set("twitchChannelCategoryUpdated",False)
            context.variables.set("twitchChannelCategoryOutcomeUnknown",False)
            if cancellation.is_set() or not callable(self.twitch_channel_category_update): return StepExecutionOutcome("Native Twitch channel category update is unavailable.")
            safety=context.metadata.get("_native_action_safety_check")
            if not execution_safety_check(context,cancellation,safety)(): return StepExecutionOutcome("Runtime safety interlocks do not permit Twitch channel updates.")
            try:
                bid=config.get("broadcaster_id")
                if bid: bid=interpolate_template(bid,context.arguments,context.variables)
                else:
                    b=context.arguments.lookup("broadcaster_id"); c=context.arguments.lookup("channel_id"); bid=b.value if b.found else c.value if c.found else None
                game=interpolate_template(config.get("game",""),context.arguments,context.variables)
                if not isinstance(bid,str) or not bid.isdigit() or len(bid)>32: raise ValueError("A configured Twitch broadcaster ID is required.")
                if not isinstance(game,str) or not game.strip() or len(game)>100: raise ValueError("A Twitch category name or canonical game ID is required.")
                result=self.twitch_channel_category_update(bid,game.strip())
            except PermissionError: return StepExecutionOutcome("The broadcaster account is missing channel:manage:broadcast.")
            except (LookupError,ValueError) as exc: return StepExecutionOutcome(str(exc))
            except RuntimeError as exc:
                unknown=getattr(exc,"outcome_unknown",False) is True
                context.variables.set("twitchChannelCategoryOutcomeUnknown",unknown)
                if unknown: return StepExecutionOutcome("Category outcome unknown. Verify Twitch before retrying.",result={"confirmed":False,"outcome_unknown":True},has_result=True)
                return StepExecutionOutcome("Twitch rejected the channel category update.")
            if result is not True:
                context.variables.set("twitchChannelCategoryOutcomeUnknown",True)
                return StepExecutionOutcome("Category outcome unknown. Verify Twitch before retrying.",result={"confirmed":False,"outcome_unknown":True},has_result=True)
            context.variables.set("twitchChannelCategoryUpdated",True)
            return StepExecutionOutcome(result={"confirmed":True,"broadcaster_id":bid,"outcome_unknown":False},has_result=True)


        def twitch_channel_set_branded_content(config,context,cancellation):
            context.variables.set("twitchBrandedContentUpdated",False)
            context.variables.set("twitchBrandedContentOutcomeUnknown",False)
            if cancellation.is_set() or not callable(self.twitch_channel_branded_content_update): return StepExecutionOutcome("Native Twitch branded-content update is unavailable.")
            safety=context.metadata.get("_native_action_safety_check")
            if not execution_safety_check(context,cancellation,safety)(): return StepExecutionOutcome("Runtime safety interlocks do not permit Twitch channel updates.")
            try:
                bid=config.get("broadcaster_id")
                if bid: bid=interpolate_template(bid,context.arguments,context.variables)
                else:
                    b=context.arguments.lookup("broadcaster_id"); ch=context.arguments.lookup("channel_id"); bid=b.value if b.found else ch.value if ch.found else None
                enabled=config.get("enabled")
                if not isinstance(bid,str) or not bid.isdigit() or len(bid)>32: raise ValueError("A configured Twitch broadcaster ID is required.")
                if type(enabled) is not bool: raise ValueError("Branded-content state must be explicitly enabled or disabled.")
                result=self.twitch_channel_branded_content_update(bid,enabled)
            except PermissionError: return StepExecutionOutcome("The broadcaster account is missing channel:manage:broadcast.")
            except ValueError as exc: return StepExecutionOutcome(str(exc))
            except RuntimeError as exc:
                unknown=getattr(exc,"outcome_unknown",False) is True
                context.variables.set("twitchBrandedContentOutcomeUnknown",unknown)
                if unknown: return StepExecutionOutcome("Branded-content update outcome unknown. Read the channel state before retrying.",result={"confirmed":False,"outcome_unknown":True},has_result=True)
                return StepExecutionOutcome("Twitch rejected the branded-content update.")
            if result is not True:
                context.variables.set("twitchBrandedContentOutcomeUnknown",True)
                return StepExecutionOutcome("Branded-content update outcome unknown. Read the channel state before retrying.",result={"confirmed":False,"outcome_unknown":True},has_result=True)
            context.variables.set("twitchBrandedContentUpdated",True)
            return StepExecutionOutcome(result={"confirmed":True,"broadcaster_id":bid,"is_branded_content":enabled,"outcome_unknown":False},has_result=True)

        def twitch_channel_set_content_classification_labels(config, context, cancellation):
            context.variables.set("twitchContentClassificationLabelsUpdated", False)
            context.variables.set("twitchContentClassificationLabelsOutcomeUnknown", False)
            if cancellation.is_set() or not callable(self.twitch_content_classification_labels_update):
                return StepExecutionOutcome("Native Twitch content-classification update is unavailable.")
            safety = context.metadata.get("_native_action_safety_check")
            if not execution_safety_check(context, cancellation, safety)():
                return StepExecutionOutcome("Runtime safety interlocks do not permit Twitch channel updates.")
            try:
                bid = config.get("broadcaster_id")
                if bid:
                    bid = interpolate_template(bid, context.arguments, context.variables)
                else:
                    b = context.arguments.lookup("broadcaster_id")
                    ch = context.arguments.lookup("channel_id")
                    bid = b.value if b.found else ch.value if ch.found else None
                labels = config.get("labels")
                if not isinstance(bid, str) or not bid.isdigit() or len(bid) > 32:
                    raise ValueError("A configured Twitch broadcaster ID is required.")
                if not isinstance(labels, dict) or not labels:
                    raise ValueError("At least one content-classification label state is required.")
                result = self.twitch_content_classification_labels_update(bid, labels)
            except PermissionError:
                return StepExecutionOutcome("The broadcaster account is missing channel:manage:broadcast.")
            except ValueError as exc:
                return StepExecutionOutcome(str(exc))
            except RuntimeError as exc:
                unknown = getattr(exc, "outcome_unknown", False) is True
                context.variables.set("twitchContentClassificationLabelsOutcomeUnknown", unknown)
                if unknown:
                    return StepExecutionOutcome(
                        "Content-classification update outcome unknown. Read channel state before retrying.",
                        result={"confirmed": False, "outcome_unknown": True}, has_result=True,
                    )
                return StepExecutionOutcome("Twitch rejected the content-classification update.")
            if result is not True:
                context.variables.set("twitchContentClassificationLabelsOutcomeUnknown", True)
                return StepExecutionOutcome(
                    "Content-classification update outcome unknown. Read channel state before retrying.",
                    result={"confirmed": False, "outcome_unknown": True}, has_result=True,
                )
            context.variables.set("twitchContentClassificationLabelsUpdated", True)
            return StepExecutionOutcome(
                result={"confirmed": True, "broadcaster_id": bid, "outcome_unknown": False},
                has_result=True,
            )

        def twitch_poll_end(config, context, cancellation):
            """Terminate one active poll with broadcaster identity and safety checks."""
            context.variables.set("twitchPollEnded", False)
            context.variables.set("twitchPollEndOutcomeUnknown", False)
            if cancellation.is_set() or not callable(self.twitch_poll_end):
                return StepExecutionOutcome("Native Twitch poll termination is unavailable.")
            safety = context.metadata.get("_native_action_safety_check")
            if not execution_safety_check(context, cancellation, safety)():
                return StepExecutionOutcome("Runtime safety interlocks do not permit Twitch poll termination.")
            try:
                b = context.arguments.lookup("broadcaster_id")
                ch = context.arguments.lookup("channel_id")
                bid = b.value if b.found else ch.value if ch.found else None
                poll_id = interpolate_template(config.get("poll_id", ""), context.arguments, context.variables)
                if not isinstance(bid, str) or not bid.isascii() or not bid.isdecimal() or not 1 <= len(bid) <= 32:
                    raise ValueError("A valid active Twitch broadcaster ID is required.")
                if not isinstance(poll_id, str) or re.fullmatch(r"[A-Za-z0-9_-]{1,128}", poll_id.strip()) is None:
                    raise ValueError("A valid Twitch poll ID is required.")
                if not execution_safety_check(context, cancellation, safety)():
                    return StepExecutionOutcome("Runtime safety interlocks no longer permit Twitch poll termination.")
                result = self.twitch_poll_end(bid, poll_id.strip())
            except PermissionError:
                return StepExecutionOutcome("The broadcaster account is missing channel:manage:polls.")
            except ValueError as exc:
                return StepExecutionOutcome(str(exc))
            except RuntimeError as exc:
                unknown = getattr(exc, "outcome_unknown", False) is True
                context.variables.set("twitchPollEndOutcomeUnknown", unknown)
                if unknown:
                    return StepExecutionOutcome("Poll termination outcome is unknown. Check Twitch before retrying.",
                        result={"confirmed": False, "outcome_unknown": True}, has_result=True)
                return StepExecutionOutcome("Twitch rejected poll termination.")
            if (not isinstance(result, dict) or result.get("poll_id") != poll_id.strip()
                    or result.get("broadcaster_id") != bid or result.get("status") != "TERMINATED"):
                context.variables.set("twitchPollEndOutcomeUnknown", True)
                return StepExecutionOutcome("Poll termination acknowledgement is invalid. Check Twitch before retrying.",
                    result={"confirmed": False, "outcome_unknown": True}, has_result=True)
            context.variables.set("twitchPollEnded", True)
            return StepExecutionOutcome(result={
                "confirmed": True, "broadcaster_id": bid, "poll_id": poll_id.strip(),
                "status": "TERMINATED", "outcome_unknown": False,
            }, has_result=True)


        def twitch_poll_create(config, context, cancellation):
            """Create a Twitch poll once, preserving ambiguous outcomes."""
            context.variables.set("twitchPollCreated", False)
            context.variables.set("twitchPollOutcomeUnknown", False)
            if cancellation.is_set() or not callable(self.twitch_poll_create):
                return StepExecutionOutcome("Native Twitch poll creation is unavailable.")
            safety = context.metadata.get("_native_action_safety_check")
            if not execution_safety_check(context, cancellation, safety)():
                return StepExecutionOutcome("Runtime safety interlocks do not permit Twitch poll creation.")
            try:
                b = context.arguments.lookup("broadcaster_id")
                ch = context.arguments.lookup("channel_id")
                bid = b.value if b.found else ch.value if ch.found else None
                title = interpolate_template(config.get("title", ""), context.arguments, context.variables)
                choices = [interpolate_template(choice, context.arguments, context.variables) for choice in config.get("choices", [])]
                duration = config.get("duration_seconds", 60)
                if not isinstance(bid, str) or not bid.isascii() or not bid.isdecimal() or not 1 <= len(bid) <= 32:
                    raise ValueError("A valid active Twitch broadcaster ID is required.")
                if not isinstance(title, str) or not title.strip() or len(title.strip()) > 60:
                    raise ValueError("Poll title must contain 1-60 characters.")
                if (not isinstance(choices, list) or not 2 <= len(choices) <= 5
                        or any(not isinstance(choice, str) or not choice.strip() or len(choice.strip()) > 25
                               or any(ord(ch) < 32 or ord(ch) == 127 or 0xD800 <= ord(ch) <= 0xDFFF for ch in choice)
                               for choice in choices)
                        or len({choice.strip().casefold() for choice in choices}) != len(choices)):
                    raise ValueError("A poll requires 2-5 distinct choices of 1-25 characters.")
                if isinstance(duration, bool) or not isinstance(duration, int) or not 15 <= duration <= 1800:
                    raise ValueError("Poll duration must be from 15 to 1800 seconds.")
                if not execution_safety_check(context, cancellation, safety)():
                    return StepExecutionOutcome("Runtime safety interlocks no longer permit Twitch poll creation.")
                result = self.twitch_poll_create(bid, title.strip(), choices, duration)
            except PermissionError:
                return StepExecutionOutcome("The broadcaster account is missing channel:manage:polls.")
            except ValueError as exc:
                return StepExecutionOutcome(str(exc))
            except RuntimeError as exc:
                unknown = getattr(exc, "outcome_unknown", False) is True
                context.variables.set("twitchPollOutcomeUnknown", unknown)
                if unknown:
                    return StepExecutionOutcome("Poll creation outcome is unknown. Check Twitch before retrying.",
                        result={"confirmed": False, "outcome_unknown": True}, has_result=True)
                return StepExecutionOutcome("Twitch rejected poll creation.")
            if (not isinstance(result, dict) or not isinstance(result.get("poll_id"), str)
                    or re.fullmatch(r"[A-Za-z0-9_-]{1,128}", result["poll_id"]) is None
                    or result.get("broadcaster_id") != bid or result.get("title") != title.strip()
                    or result.get("status") != "ACTIVE"):
                context.variables.set("twitchPollOutcomeUnknown", True)
                return StepExecutionOutcome("Poll creation acknowledgement is invalid. Check Twitch before retrying.",
                    result={"confirmed": False, "outcome_unknown": True}, has_result=True)
            context.variables.set("twitchPollCreated", True)
            return StepExecutionOutcome(result={
                "confirmed": True, "broadcaster_id": bid, "poll_id": result["poll_id"],
                "title": title.strip(), "status": "ACTIVE", "outcome_unknown": False,
            }, has_result=True)



        def twitch_prediction_create(config, context, cancellation):
            context.variables.set("twitchPredictionCreated", False)
            context.variables.set("twitchPredictionOutcomeUnknown", False)
            if cancellation.is_set() or not callable(self.twitch_prediction_create):
                return StepExecutionOutcome("Native Twitch prediction creation is unavailable.")
            safety = context.metadata.get("_native_action_safety_check")
            if not execution_safety_check(context, cancellation, safety)():
                return StepExecutionOutcome("Runtime safety interlocks do not permit prediction creation.")
            try:
                b = context.arguments.lookup("broadcaster_id"); ch = context.arguments.lookup("channel_id")
                bid = b.value if b.found else ch.value if ch.found else None
                title = interpolate_template(config.get("title", ""), context.arguments, context.variables)
                outcomes = [interpolate_template(x, context.arguments, context.variables) for x in config.get("outcomes", [])]
                window = config.get("prediction_window", 300)
                if not isinstance(bid, str) or not bid.isascii() or not bid.isdecimal() or not 1 <= len(bid) <= 32:
                    raise ValueError("A valid active Twitch broadcaster ID is required.")
                if not isinstance(title, str) or not title.strip() or len(title.strip()) > 45:
                    raise ValueError("Prediction title must contain 1-45 characters.")
                if (not isinstance(outcomes, list) or not 2 <= len(outcomes) <= 10
                    or any(not isinstance(x, str) or not x.strip() or len(x.strip()) > 25 for x in outcomes)
                    or len({x.strip().casefold() for x in outcomes}) != len(outcomes)):
                    raise ValueError("A prediction requires 2-10 distinct outcomes of 1-25 characters.")
                if isinstance(window, bool) or not isinstance(window, int) or not 30 <= window <= 1800:
                    raise ValueError("Prediction window must be from 30 to 1800 seconds.")
                if not execution_safety_check(context, cancellation, safety)():
                    return StepExecutionOutcome("Runtime safety interlocks no longer permit prediction creation.")
                result = self.twitch_prediction_create(bid, title.strip(), outcomes, window)
            except PermissionError:
                return StepExecutionOutcome("The broadcaster account is missing channel:manage:predictions.")
            except ValueError as exc:
                return StepExecutionOutcome(str(exc))
            except RuntimeError as exc:
                unknown = getattr(exc, "outcome_unknown", False) is True
                context.variables.set("twitchPredictionOutcomeUnknown", unknown)
                if unknown:
                    return StepExecutionOutcome("Prediction creation outcome is unknown. Check Twitch before retrying.", result={"confirmed": False, "outcome_unknown": True}, has_result=True)
                return StepExecutionOutcome("Twitch rejected prediction creation.")
            if (not isinstance(result, dict) or not isinstance(result.get("prediction_id"), str)
                    or re.fullmatch(r"[A-Za-z0-9_-]{1,128}", result["prediction_id"]) is None
                    or result.get("broadcaster_id") != bid or result.get("title") != title.strip()
                    or result.get("status") != "ACTIVE" or not isinstance(result.get("outcomes"), list)
                    or len(result["outcomes"]) != len(outcomes)):
                context.variables.set("twitchPredictionOutcomeUnknown", True)
                return StepExecutionOutcome("Prediction creation acknowledgement is invalid. Check Twitch before retrying.",
                    result={"confirmed": False, "outcome_unknown": True}, has_result=True)
            context.variables.set("twitchPredictionCreated", True)
            return StepExecutionOutcome(result={
                "confirmed": True, "broadcaster_id": bid, "prediction_id": result["prediction_id"],
                "title": title.strip(), "status": "ACTIVE", "outcomes": result["outcomes"],
                "outcome_unknown": False,
            }, has_result=True)

        def twitch_prediction_end(config, context, cancellation):
            context.variables.set("twitchPredictionEnded", False)
            context.variables.set("twitchPredictionOutcomeUnknown", False)
            if cancellation.is_set() or not callable(self.twitch_prediction_end):
                return StepExecutionOutcome("Native Twitch prediction resolution/cancellation is unavailable.")
            safety = context.metadata.get("_native_action_safety_check")
            if not execution_safety_check(context, cancellation, safety)():
                return StepExecutionOutcome("Runtime safety interlocks do not permit prediction update.")
            try:
                b = context.arguments.lookup("broadcaster_id"); ch = context.arguments.lookup("channel_id")
                bid = b.value if b.found else ch.value if ch.found else None
                pid = interpolate_template(config.get("prediction_id", ""), context.arguments, context.variables)
                cancel = config.get("cancel") is True
                outcome_id = interpolate_template(config.get("winning_outcome_id", ""), context.arguments, context.variables)
                if not isinstance(bid, str) or not bid.isascii() or not bid.isdecimal() or not 1 <= len(bid) <= 32:
                    raise ValueError("A valid active Twitch broadcaster ID is required.")
                if not isinstance(pid, str) or re.fullmatch(r"[A-Za-z0-9_-]{1,128}", pid.strip()) is None:
                    raise ValueError("A valid Twitch prediction ID is required.")
                if not cancel and (not isinstance(outcome_id, str) or re.fullmatch(r"[A-Za-z0-9_-]{1,128}", outcome_id.strip()) is None):
                    raise ValueError("A winning outcome ID is required to resolve the prediction.")
                if not execution_safety_check(context, cancellation, safety)():
                    return StepExecutionOutcome("Runtime safety interlocks no longer permit prediction update.")
                result = self.twitch_prediction_end(bid, pid.strip(), outcome_id.strip() if not cancel else None, cancel)
            except PermissionError:
                return StepExecutionOutcome("The broadcaster account is missing channel:manage:predictions.")
            except ValueError as exc:
                return StepExecutionOutcome(str(exc))
            except RuntimeError as exc:
                unknown = getattr(exc, "outcome_unknown", False) is True
                context.variables.set("twitchPredictionOutcomeUnknown", unknown)
                if unknown:
                    return StepExecutionOutcome("Prediction update outcome is unknown. Check Twitch before retrying.", result={"confirmed": False, "outcome_unknown": True}, has_result=True)
                return StepExecutionOutcome("Twitch rejected the prediction update.")
            expected_status = "CANCELED" if cancel else "RESOLVED"
            if (not isinstance(result, dict) or result.get("prediction_id") != pid.strip()
                    or result.get("broadcaster_id") != bid or result.get("status") != expected_status):
                context.variables.set("twitchPredictionOutcomeUnknown", True)
                return StepExecutionOutcome("Prediction update acknowledgement is invalid. Check Twitch before retrying.",
                    result={"confirmed": False, "outcome_unknown": True}, has_result=True)
            context.variables.set("twitchPredictionEnded", True)
            return StepExecutionOutcome(result={
                "confirmed": True, "broadcaster_id": bid, "prediction_id": pid.strip(),
                "status": expected_status, "outcome_unknown": False,
            }, has_result=True)

        def twitch_custom_rewards(config, context, cancellation):
            if cancellation.is_set() or not callable(self.twitch_custom_rewards_lookup):
                return StepExecutionOutcome("Twitch custom reward lookup is unavailable or cancelled.")
            args = context.arguments.snapshot()
            bid = args.get("broadcaster_id") or args.get("channel_id")
            manageable = config.get("manageable_only", False)
            base = config.get("variable_name", "twitchCustomRewards")
            if (not isinstance(bid, str) or not bid.isascii() or not bid.isdecimal()
                    or not isinstance(manageable, bool) or not isinstance(base, str)
                    or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,63}", base)
                    or set(config) - {"manageable_only", "variable_name"}):
                return StepExecutionOutcome("Custom reward lookup configuration is invalid.")
            try:
                result = self.twitch_custom_rewards_lookup(bid, only_manageable_rewards=manageable)
            except (PermissionError, ValueError, RuntimeError) as exc:
                return StepExecutionOutcome(str(exc)[:300] or "Twitch custom reward lookup failed.")
            if not isinstance(result, list):
                return StepExecutionOutcome("Twitch returned an invalid custom reward list.")
            context.variables.set(base, result)
            context.variables.set(base + "Count", len(result))
            return StepExecutionOutcome(result={"rewards": result, "count": len(result)}, has_result=True)

        def twitch_custom_reward_update(config, context, cancellation):
            context.variables.set("twitchCustomRewardUpdated", False)
            context.variables.set("twitchCustomRewardOutcomeUnknown", False)
            if cancellation.is_set() or not callable(self.twitch_custom_reward_update):
                return StepExecutionOutcome("Twitch custom reward editing is unavailable or cancelled.")
            args = context.arguments.snapshot()
            bid = args.get("broadcaster_id") or args.get("channel_id")
            reward_id = interpolate_template(config.get("reward_id", ""), context.arguments, context.variables)
            updates = config.get("updates")
            safety = context.metadata.get("_native_action_safety_check")
            if (not isinstance(bid, str) or not bid.isascii() or not bid.isdecimal()
                    or not isinstance(reward_id, str) or not reward_id.strip() or len(reward_id) > 128
                    or not isinstance(updates, dict) or not updates or set(config) - {"reward_id", "updates"}
                    or not execution_safety_check(context, cancellation, safety)()):
                return StepExecutionOutcome("Custom reward update configuration or runtime authorization is invalid.")
            try:
                result = self.twitch_custom_reward_update(bid, reward_id.strip(), updates)
            except (PermissionError, ValueError, RuntimeError) as exc:
                unknown = getattr(exc, "outcome_unknown", False) is True
                context.variables.set("twitchCustomRewardOutcomeUnknown", unknown)
                return StepExecutionOutcome(
                    "Custom reward update outcome is unknown; verify Twitch before retrying."
                    if unknown else (str(exc)[:300] or "Twitch rejected the custom reward update."),
                    result={"confirmed": False, "outcome_unknown": unknown}, has_result=True,
                )
            if not isinstance(result, dict) or result.get("id") != reward_id.strip():
                context.variables.set("twitchCustomRewardOutcomeUnknown", True)
                return StepExecutionOutcome(
                    "Twitch reward update acknowledgement did not match the requested reward; verify Twitch before retrying.",
                    result={"confirmed": False, "outcome_unknown": True}, has_result=True,
                )
            context.variables.set("twitchCustomRewardOutcomeUnknown", False)
            context.variables.set("twitchCustomRewardUpdated", True)
            return StepExecutionOutcome(result={"confirmed": True, "reward": result}, has_result=True)

        def twitch_custom_reward_delete(config, context, cancellation):
            context.variables.set("twitchCustomRewardDeleted", False)
            context.variables.set("twitchCustomRewardDeleteOutcomeUnknown", False)
            if cancellation.is_set() or not callable(self.twitch_custom_reward_delete):
                return StepExecutionOutcome("Twitch custom reward deletion is unavailable or cancelled.")
            args = context.arguments.snapshot()
            bid = args.get("broadcaster_id") or args.get("channel_id")
            reward_id = interpolate_template(config.get("reward_id", ""), context.arguments, context.variables)
            safety = context.metadata.get("_native_action_safety_check")
            if (not isinstance(bid, str) or not bid.isascii() or not bid.isdecimal()
                    or not isinstance(reward_id, str) or not reward_id.strip() or len(reward_id) > 128
                    or set(config) != {"reward_id"}
                    or not execution_safety_check(context, cancellation, safety)()):
                return StepExecutionOutcome("Custom reward deletion configuration or runtime authorization is invalid.")
            try:
                result = self.twitch_custom_reward_delete(bid, reward_id.strip())
            except (PermissionError, ValueError, RuntimeError) as exc:
                unknown = getattr(exc, "outcome_unknown", False) is True
                context.variables.set("twitchCustomRewardDeleteOutcomeUnknown", unknown)
                return StepExecutionOutcome(
                    "Custom reward deletion outcome is unknown; verify Twitch before retrying."
                    if unknown else (str(exc)[:300] or "Twitch rejected the custom reward deletion."),
                    result={"confirmed": False, "outcome_unknown": unknown}, has_result=True,
                )
            if result is not True:
                context.variables.set("twitchCustomRewardDeleteOutcomeUnknown", True)
                return StepExecutionOutcome(
                    "Twitch reward deletion acknowledgement was invalid; verify Twitch before retrying.",
                    result={"confirmed": False, "outcome_unknown": True}, has_result=True,
                )
            context.variables.set("twitchCustomRewardDeleteOutcomeUnknown", False)
            context.variables.set("twitchCustomRewardDeleted", True)
            return StepExecutionOutcome(
                result={"confirmed": True, "reward_id": reward_id.strip(), "outcome_unknown": False},
                has_result=True,
            )

        def twitch_custom_reward_create(config, context, cancellation):
            context.variables.set("twitchCustomRewardCreated", False)
            context.variables.set("twitchCustomRewardCreateOutcomeUnknown", False)
            if cancellation.is_set() or not callable(self.twitch_custom_reward_create):
                return StepExecutionOutcome("Twitch custom reward creation is unavailable or cancelled.")
            args = context.arguments.snapshot()
            bid = args.get("broadcaster_id") or args.get("channel_id")
            reward = config.get("reward")
            base = config.get("variable_name", "twitchCustomReward")
            safety = context.metadata.get("_native_action_safety_check")
            if (not isinstance(bid, str) or not bid.isascii() or not bid.isdecimal()
                    or not isinstance(reward, dict) or not isinstance(base, str)
                    or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,63}", base)
                    or set(config) - {"reward", "variable_name"}
                    or not execution_safety_check(context, cancellation, safety)()):
                return StepExecutionOutcome("Custom reward creation configuration or runtime authorization is invalid.")
            try:
                result = self.twitch_custom_reward_create(bid, reward)
            except (PermissionError, ValueError, RuntimeError) as exc:
                unknown = getattr(exc, "outcome_unknown", False) is True
                context.variables.set("twitchCustomRewardCreateOutcomeUnknown", unknown)
                return StepExecutionOutcome(
                    "Custom reward creation outcome is unknown; verify Twitch before retrying."
                    if unknown else (str(exc)[:300] or "Twitch rejected custom reward creation."),
                    result={"confirmed": False, "outcome_unknown": unknown}, has_result=True,
                )
            reward_id = result.get("id") if isinstance(result, dict) else None
            if (not isinstance(reward_id, str) or not reward_id.isascii()
                    or not reward_id.isdecimal() or not 1 <= len(reward_id) <= 64):
                # The create request has already crossed the network boundary. A
                # malformed acknowledgement cannot prove that Twitch rejected it;
                # mark it ambiguous so callers do not blindly create duplicates.
                context.variables.set("twitchCustomRewardCreateOutcomeUnknown", True)
                return StepExecutionOutcome(
                    "Twitch returned an invalid custom reward acknowledgement; verify Twitch before retrying.",
                    result={"confirmed": False, "outcome_unknown": True}, has_result=True,
                )
            context.variables.set(base, result)
            context.variables.set(base + "Id", result["id"])
            context.variables.set("twitchCustomRewardCreated", True)
            context.variables.set("twitchCustomRewardCreateOutcomeUnknown", False)
            return StepExecutionOutcome(result={"confirmed": True, "reward": result}, has_result=True)

        def twitch_redemptions_lookup(config, context, cancellation):
            if cancellation.is_set() or not callable(self.twitch_redemptions_lookup):
                return StepExecutionOutcome("Twitch redemption lookup is unavailable or cancelled.")
            args = context.arguments.snapshot()
            bid = args.get("broadcaster_id") or args.get("channel_id")
            reward_id = interpolate_template(config.get("reward_id", ""), context.arguments, context.variables)
            after = interpolate_template(config["after"], context.arguments, context.variables) if config.get("after") is not None else None
            redemption_id = (
                interpolate_template(config["redemption_id"], context.arguments, context.variables)
                if config.get("redemption_id") is not None else None
            )
            # Exact reconciliation must include terminal states by default.
            status = config.get("status", None if redemption_id is not None else "UNFULFILLED")
            first = config.get("first", 50)
            base = config.get("variable_name", "twitchRedemptions")
            if (not isinstance(bid, str) or not bid.isascii() or not bid.isdecimal()
                    or not isinstance(reward_id, str) or not reward_id.strip() or len(reward_id) > 256
                    or (status is not None and status not in ("UNFULFILLED", "FULFILLED", "CANCELED"))
                    or type(first) is not int or not 1 <= first <= 50
                    or (after is not None and (
                        not isinstance(after, str) or not after or len(after) > 512
                        or not after.isascii()
                        or any(ord(char) < 33 or ord(char) > 126 for char in after)))
                    or not isinstance(base, str) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,63}", base)
                    or (config.get("redemption_id") is not None and (
                        not isinstance(config.get("redemption_id"), str)
                        or not config["redemption_id"].strip()
                        or len(config["redemption_id"]) > 256
                        or not config["redemption_id"].isascii()
                        or any(ord(char) < 33 or ord(char) > 126
                               for char in config["redemption_id"])))
                    or set(config) - {"reward_id", "redemption_id", "status", "first", "after", "variable_name"}):
                return StepExecutionOutcome("Redemption lookup configuration is invalid.")
            if cancellation.is_set():
                return StepExecutionOutcome("Redemption lookup was cancelled.")
            try:
                lookup_options = {"status": status, "first": first, "after": after}
                # Exact identity reconciliation omits the status filter unless
                # the workflow explicitly supplies one.
                if redemption_id is not None:
                    lookup_options["redemption_id"] = redemption_id.strip()
                page = self.twitch_redemptions_lookup(
                    bid, reward_id.strip(), **lookup_options,
                )
            except (PermissionError, ValueError, RuntimeError, OSError) as exc:
                return StepExecutionOutcome(str(exc)[:300] or "Twitch redemption lookup failed.")
            if (not isinstance(page, dict) or not isinstance(page.get("redemptions"), list)
                    or len(page["redemptions"]) > first
                    or any(not isinstance(item, dict) for item in page["redemptions"])
                    or (page.get("next_cursor") is not None
                        and (not isinstance(page.get("next_cursor"), str)
                             or not page["next_cursor"]
                             or len(page["next_cursor"]) > 512
                             or not page["next_cursor"].isascii()
                             or any(ord(char) < 33 or ord(char) > 126
                                    for char in page["next_cursor"])))):
                return StepExecutionOutcome("Twitch returned an invalid redemption page.")
            redemptions = page["redemptions"]
            exact_lookup = redemption_id is not None
            if exact_lookup:
                # Helix exact-ID queries should return at most one record.
                # Verify both immutable identities before exposing it to a
                # workflow that may use the result to decide whether to debit
                # points or retry a fulfilment mutation.
                if len(redemptions) > 1:
                    return StepExecutionOutcome("Twitch returned multiple records for an exact redemption lookup.")
                if redemptions and (
                    redemptions[0].get("id") != redemption_id.strip()
                    or redemptions[0].get("reward_id") != reward_id.strip()
                ):
                    return StepExecutionOutcome("Twitch exact redemption lookup returned a mismatched identity.")
            found = bool(redemptions) if exact_lookup else None
            redemption = redemptions[0] if exact_lookup and redemptions else None
            context.variables.set(base, redemptions)
            context.variables.set(base + "Count", len(redemptions))
            context.variables.set(base + "NextCursor", page.get("next_cursor") or "")
            if exact_lookup:
                context.variables.set(base + "Found", found)
                context.variables.set(base + "Redemption", redemption or {})
            result = {"redemptions": redemptions, "count": len(redemptions), "cursor": page.get("next_cursor")}
            if exact_lookup:
                result.update({"found": found, "redemption": redemption})
            return StepExecutionOutcome(result=result, has_result=True)

        def twitch_redemption_reconcile(config, context, cancellation):
            """Reconcile a redemption to a requested terminal state without blind retries."""
            context.variables.set("twitchRedemptionReconciled", False)
            context.variables.set("twitchRedemptionOutcomeUnknown", False)
            if cancellation.is_set() or not callable(self.twitch_redemptions_lookup):
                return StepExecutionOutcome("Twitch redemption reconciliation is unavailable or cancelled.")
            args = context.arguments.snapshot()
            bid = args.get("broadcaster_id") or args.get("channel_id")
            reward_id = interpolate_template(config.get("reward_id", ""), context.arguments, context.variables)
            redemption_id = interpolate_template(config.get("redemption_id", ""), context.arguments, context.variables)
            desired = config.get("status")
            safety = context.metadata.get("_native_action_safety_check")
            if (not isinstance(bid, str) or not bid.isascii() or not bid.isdecimal() or len(bid) > 32
                    or not isinstance(reward_id, str) or not reward_id or len(reward_id) > 256
                    or not reward_id.isascii() or any(ord(char) < 33 or ord(char) > 126 for char in reward_id)
                    or not isinstance(redemption_id, str) or not redemption_id or len(redemption_id) > 256
                    or not redemption_id.isascii() or any(ord(char) < 33 or ord(char) > 126 for char in redemption_id)
                    or desired not in ("FULFILLED", "CANCELED")
                    or set(config) - {"reward_id", "redemption_id", "status"}
                    or not execution_safety_check(context, cancellation, safety)()):
                return StepExecutionOutcome("Redemption reconciliation configuration or authorization is invalid.")
            reward_id, redemption_id = reward_id.strip(), redemption_id.strip()
            try:
                page = self.twitch_redemptions_lookup(
                    bid, reward_id, status=None, first=1, after=None,
                    redemption_id=redemption_id,
                )
            except (PermissionError, ValueError, RuntimeError, OSError, ConnectionError, TimeoutError):
                return StepExecutionOutcome("Could not verify the current Twitch redemption state.")
            records = page.get("redemptions") if isinstance(page, dict) else None
            if (not isinstance(records, list) or len(records) != 1
                    or page.get("next_cursor") is not None
                    or not isinstance(records[0], dict)
                    or records[0].get("id") != redemption_id
                    or records[0].get("reward_id") != reward_id
                    or records[0].get("status") not in ("UNFULFILLED", "FULFILLED", "CANCELED")):
                return StepExecutionOutcome("Exact Twitch redemption identity or state could not be verified.")
            current = records[0]["status"]
            if current == desired:
                context.variables.set("twitchRedemptionReconciled", True)
                return StepExecutionOutcome(
                    result={"confirmed": True, "changed": False, "status": current,
                            "redemption": records[0]}, has_result=True,
                )
            if current != "UNFULFILLED":
                return StepExecutionOutcome(
                    "Redemption is already in a different terminal state; no mutation was attempted.",
                    result={"confirmed": False, "changed": False, "status": current}, has_result=True,
                )
            if not execution_safety_check(context, cancellation, safety)():
                return StepExecutionOutcome("Runtime safety policy changed before redemption update.")
            if not callable(self.twitch_redemption_update):
                return StepExecutionOutcome("Twitch redemption update is unavailable.")
            try:
                updated = self.twitch_redemption_update(bid, reward_id, redemption_id, desired)
            except (PermissionError, ValueError, RuntimeError, OSError, ConnectionError, TimeoutError):
                context.variables.set("twitchRedemptionOutcomeUnknown", True)
                return StepExecutionOutcome(
                    "Redemption update outcome is unknown; run reconciliation again to verify state.",
                    result={"confirmed": False, "outcome_unknown": True}, has_result=True,
                )
            if (not isinstance(updated, dict) or updated.get("confirmed") is not True
                    or updated.get("redemption_id") != redemption_id
                    or updated.get("reward_id") != reward_id
                    or updated.get("state_current") is False
                    or updated.get("status") != desired):
                context.variables.set("twitchRedemptionOutcomeUnknown", True)
                return StepExecutionOutcome(
                    "Redemption update was not authoritatively confirmed; reconcile again before retrying.",
                    result={"confirmed": False, "outcome_unknown": True}, has_result=True,
                )
            context.variables.set("twitchRedemptionReconciled", True)
            return StepExecutionOutcome(
                result={"confirmed": True, "changed": True, "status": desired,
                        "redemption": updated}, has_result=True,
            )

        def twitch_redemption_update(config, context, cancellation):
            context.variables.set("twitchRedemptionUpdated", False)
            context.variables.set("twitchRedemptionOutcomeUnknown", False)
            if cancellation.is_set() or not callable(self.twitch_redemption_update):
                return StepExecutionOutcome("Twitch redemption management is unavailable or cancelled.")
            args = context.arguments.snapshot()
            bid = args.get("broadcaster_id") or args.get("channel_id")
            reward_id = interpolate_template(config.get("reward_id", ""), context.arguments, context.variables)
            redemption_id = interpolate_template(config.get("redemption_id", ""), context.arguments, context.variables)
            status = config.get("status")
            safety = context.metadata.get("_native_action_safety_check")
            if (not isinstance(bid, str) or not bid.isascii() or not bid.isdecimal() or len(bid) > 32
                    or not isinstance(reward_id, str) or not reward_id or len(reward_id) > 128
                    or not reward_id.isascii() or any(ord(char) < 33 or ord(char) > 126 for char in reward_id)
                    or not isinstance(redemption_id, str) or not redemption_id or len(redemption_id) > 128
                    or not redemption_id.isascii() or any(ord(char) < 33 or ord(char) > 126 for char in redemption_id)
                    or status not in ("FULFILLED", "CANCELED")
                    or set(config) - {"reward_id", "redemption_id", "status"}
                    or not execution_safety_check(context, cancellation, safety)()):
                return StepExecutionOutcome("Redemption update configuration or runtime authorization is invalid.")
            try:
                result = self.twitch_redemption_update(bid, reward_id.strip(), redemption_id.strip(), status)
            except (PermissionError, ValueError, RuntimeError, OSError) as exc:
                # The adapter reports transport/acknowledgement failures as
                # ConnectionError. A lost response can follow a committed
                # Twitch mutation, so never present it as a definite failure
                # or encourage an automatic retry.
                unknown = (getattr(exc, "outcome_unknown", False) is True
                           or isinstance(exc, (ConnectionError, TimeoutError)))
                context.variables.set("twitchRedemptionOutcomeUnknown", unknown)
                return StepExecutionOutcome(
                    "Redemption update outcome is unknown; verify Twitch before retrying."
                    if unknown else (str(exc)[:300] or "Twitch rejected the redemption update."),
                    result={"confirmed": False, "outcome_unknown": unknown}, has_result=True,
                )
            if (not isinstance(result, dict) or result.get("confirmed") is not True
                    or result.get("redemption_id") != redemption_id.strip()
                    or result.get("reward_id") != reward_id.strip()
                    or result.get("state_current") is False
                    or result.get("status") != status):
                context.variables.set("twitchRedemptionOutcomeUnknown", True)
                return StepExecutionOutcome(
                    "Twitch redemption update acknowledgement did not match the requested redemption; verify Twitch before retrying.",
                    result={"confirmed": False, "outcome_unknown": True}, has_result=True,
                )
            context.variables.set("twitchRedemptionOutcomeUnknown", False)
            context.variables.set("twitchRedemptionUpdated", True)
            return StepExecutionOutcome(
                result={"confirmed": True, "status": status, "redemption": result}, has_result=True,
            )

        def twitch_channel_set_title(config, context, cancellation):
            """Update the authenticated broadcaster title without retrying ambiguous writes."""
            context.variables.set("twitchChannelTitleUpdated", False)
            context.variables.set("twitchChannelTitleOutcomeUnknown", False)
            if cancellation.is_set() or not callable(self.twitch_channel_title_update):
                return StepExecutionOutcome("Native Twitch channel title update is unavailable.")
            safety_check = context.metadata.get("_native_action_safety_check")
            if not execution_safety_check(context, cancellation, safety_check)():
                return StepExecutionOutcome("Runtime safety interlocks do not permit Twitch channel updates.")
            try:
                broadcaster_id = config.get("broadcaster_id")
                if broadcaster_id:
                    broadcaster_id = interpolate_template(broadcaster_id, context.arguments, context.variables)
                else:
                    broadcaster_lookup = context.arguments.lookup("broadcaster_id")
                    channel_lookup = context.arguments.lookup("channel_id")
                    broadcaster_id = (broadcaster_lookup.value if broadcaster_lookup.found
                                      else channel_lookup.value if channel_lookup.found else None)
                title = interpolate_template(config.get("title", ""), context.arguments, context.variables)
                if (not isinstance(broadcaster_id, str) or not broadcaster_id.isdigit()
                        or len(broadcaster_id) > 32):
                    raise ValueError("A configured Twitch broadcaster ID is required.")
                if not isinstance(title, str) or not title.strip() or len(title.strip()) > 140:
                    raise ValueError("A channel title must contain 1-140 characters.")
                acknowledged = self.twitch_channel_title_update(broadcaster_id, title.strip())
                if acknowledged is not True:
                    context.variables.set("twitchChannelTitleOutcomeUnknown", True)
                    return StepExecutionOutcome(
                        "Channel title update was dispatched but not explicitly acknowledged. Verify Twitch before retrying.",
                        result={"confirmed": False, "outcome_unknown": True}, has_result=True,
                    )
            except PermissionError:
                return StepExecutionOutcome("The broadcaster account is missing channel:manage:broadcast.")
            except ValueError as exc:
                return StepExecutionOutcome(str(exc))
            except RuntimeError as exc:
                unknown = getattr(exc, "outcome_unknown", False) is True
                context.variables.set("twitchChannelTitleOutcomeUnknown", unknown)
                if unknown:
                    return StepExecutionOutcome(
                        "Channel title outcome is unknown. Verify Twitch before retrying.",
                        result={"confirmed": False, "outcome_unknown": True}, has_result=True,
                    )
                return StepExecutionOutcome("Twitch rejected the channel title update.")
            context.variables.set("twitchChannelTitleUpdated", True)
            return StepExecutionOutcome(
                result={"confirmed": True, "broadcaster_id": broadcaster_id, "title": title.strip()},
                has_result=True,
            )

        def quote_count(config, context, cancellation):
            if cancellation.is_set():
                return StepExecutionOutcome("Execution cancelled.")
            try:
                context.variables.set("quoteCount", self.quote_store.count())
            except (TypeError, ValueError, OSError):
                return StepExecutionOutcome("Quote count is unavailable.")
            return None

        for kind, executor in (
            ("chat.send", send_chat),
            ("chat.reply", send_chat_reply),
            ("moderation.timeout", moderation_timeout),
            ("moderation.ban", moderation_ban),
            ("moderation.unban", moderation_unban),
            ("input.get", get_operator_input),
            ("global.get", global_get),
            ("global.set", global_set),
            ("global.delete", global_delete),
            ("global.clear_non_persisted", lambda config, context, cancellation: global_clear(config, context, cancellation)),
            ("global.clear_non_persisted_user", lambda config, context, cancellation: global_clear(config, context, cancellation, user=True)),
            ("variable.set", set_variable),
            ("argument.set", set_argument),
            ("variable.increment", increment_variable),
            ("random.number", random_number),
            ("delay", delay),
            ("action.run", run_nested_action),
            ("action.set_timer_state", timer_state_operation),
            ("action.set_file_tail_state", file_tail_state_operation),
            ("action.set_trigger_state", trigger_state_operation),
            ("action.set_subaction_state", lambda config, context, cancellation: subaction_control_operation({**config, "_operation": "state"}, context, cancellation)),
            ("action.set_subaction_weight", lambda config, context, cancellation: subaction_control_operation({**config, "_operation": "weight"}, context, cancellation)),
            ("action.get_state", lambda config, context, cancellation: action_state_operation({**config, "_operation": "get"}, context, cancellation)),
            ("action.set_state", lambda config, context, cancellation: action_state_operation({**config, "_operation": "set"}, context, cancellation)),
            ("action.get_group_state", lambda config, context, cancellation: action_group_state_operation({**config, "_operation": "get"}, context, cancellation)),
            ("action.set_group_state", lambda config, context, cancellation: action_group_state_operation({**config, "_operation": "set"}, context, cancellation)),
            ("log.write", write_log),
            ("file.exists", file_exists),
            ("folder.exists", folder_exists),
            ("file.read_lines", file_read_lines),
            ("file.read_random_line", file_read_random_line),
            ("file.read_line", file_read_line),
            ("file.write", file_write),
            ("queue.set_blocking_state", queue_set_blocking_state),
            ("queue.pause", queue_pause),
            ("queue.resume", queue_resume),
            ("queue.clear", queue_clear),
            ("event.custom", trigger_custom_event),
            ("signal.send", send_local_signal),
            ("signal.wait", wait_local_signal),
            ("quote.add", add_quote),
            ("quote.delete", delete_quote),
            ("quote.get", get_quote),
            ("quote.count", quote_count),
            ("twitch.user.profile", twitch_user_profile),
            ("twitch.channel.info", twitch_channel_info),
            ("twitch.channel.goals", twitch_creator_goals),
            ("twitch.charity.campaign.get", twitch_charity_campaign),
            ("twitch.channel.schedule", twitch_stream_schedule),
            ("twitch.channel.set_title", twitch_channel_set_title),
            ("twitch.channel_points.rewards.get", twitch_custom_rewards),
            ("twitch.channel_points.redemptions.get", twitch_redemptions_lookup),
            ("twitch.channel_points.reward.update", twitch_custom_reward_update),
            ("twitch.channel_points.reward.create", twitch_custom_reward_create),
            ("twitch.channel_points.reward.delete", twitch_custom_reward_delete),
            ("twitch.channel_points.redemption.reconcile", twitch_redemption_reconcile),
            ("twitch.channel_points.redemption.update", twitch_redemption_update),
            ("twitch.poll.create", twitch_poll_create),
            ("twitch.poll.end", twitch_poll_end),
            ("twitch.prediction.create", twitch_prediction_create),
            ("twitch.prediction.resolve", twitch_prediction_end),
            ("twitch.prediction.cancel", lambda config, context, cancellation: twitch_prediction_end({**config, "cancel": True}, context, cancellation)),
            ("twitch.channel.set_branded_content", twitch_channel_set_branded_content),
            ("twitch.channel.set_content_classification_labels", twitch_channel_set_content_classification_labels),
            ("twitch.channel.set_category", twitch_channel_set_category),
            ("twitch.channel.set_tags", twitch_channel_set_tags),
            ("twitch.channel.set_language", twitch_channel_set_language),
            ("twitch.clip.create", twitch_clip_create),
            ("twitch.stream_marker.create", twitch_stream_marker_create),
            ("twitch.shoutout.create", twitch_shoutout),
            ("twitch.raid.create", twitch_raid),
            ("twitch.raid.cancel", twitch_raid_cancel),
            ("twitch.chat.message.delete", twitch_chat_message_delete),
            ("twitch.chat.clear", twitch_chat_clear),
            ("twitch.chat.pin.get", twitch_get_pinned_chat_message),
            ("twitch.chat.pin", twitch_pinned_chat_mutation("pin")),
            ("twitch.chat.pin_duration.update", twitch_pinned_chat_mutation("update")),
            ("twitch.chat.unpin", twitch_pinned_chat_mutation("unpin")),
            ("twitch.chat.announcement.send", twitch_chat_announcement_send),
            ("twitch.chat.slow_mode.set", twitch_chat_slow_mode),
            ("twitch.chat.follower_mode.set", twitch_follower_mode),
            ("twitch.chat.subscriber_mode.set", twitch_subscriber_mode),
            ("twitch.chat.emote_mode.set", twitch_emote_mode),
            ("twitch.chat.unique_chat_mode.set", twitch_unique_chat_mode),
            ("twitch.chat.non_moderator_delay.set", twitch_non_moderator_delay),
            ("twitch.chat.color.set", twitch_chat_color),
            ("twitch.shield_mode.set", twitch_chat_mode("shield_mode")),
            ("twitch.moderation.blocked_term.add", twitch_blocked_term("add")),
            ("twitch.moderation.blocked_term.remove", twitch_blocked_term("remove")),
            ("twitch.moderation.automod_settings.set", twitch_automod_settings),
            ("twitch.moderation.automod_message.manage", twitch_automod_message),
            ("twitch.channel.viewer_count", twitch_channel_viewer_count),
            ("twitch.channel.subscriber_count", twitch_channel_subscriber_count),
            ("twitch.channel.follower_count", twitch_channel_follower_count),
            ("twitch.channel.latest_follower", twitch_latest_follower),
            ("twitch.channel.recent_followers", twitch_recent_followers),
            ("twitch.channel.recent_subscribers", twitch_recent_subscribers),
            ("twitch.channel.follow_age", twitch_follow_age),
            ("points.definition.create", points_define),
            ("points.definition.get", points_definition_get),
            ("points.definition.reset", points_definition_reset),
            ("points.user_multiplier.get", points_user_multiplier_get),
            ("points.user_multiplier.set", points_user_multiplier_set),
            ("points.group_multiplier.get", lambda config, context, cancellation: points_group_multiplier(config, context, cancellation, "get")),
            ("points.group_multiplier.set", lambda config, context, cancellation: points_group_multiplier(config, context, cancellation, "set")),
            ("points.group_multiplier.remove", lambda config, context, cancellation: points_group_multiplier(config, context, cancellation, "remove")),
            ("points.leaderboard", points_leaderboard),
            ("membership.group.list", membership_group_list),
            ("membership.group.create", membership_group_create),
            ("membership.group.rename", membership_group_rename),
            ("membership.group.delete", membership_group_delete),
            ("membership.group.add_member", membership_group_add_member),
            ("membership.group.remove_member", membership_group_remove_member),
            ("membership.group.contains", membership_group_contains),
            ("membership.group.clear", membership_group_clear),
            ("sub_counter.get", sub_counter_get),
            ("sub_counter.set", sub_counter_set),
            ("sub_counter.increment", sub_counter_increment),
            ("points.get", points_get),
            ("points.check", lambda config, context, cancellation: points_mutation(config, context, cancellation, "check")),
            ("points.award", lambda config, context, cancellation: points_mutation(config, context, cancellation, "award")),
            ("points.award_group", points_award_group),
            ("points.spend", lambda config, context, cancellation: points_mutation(config, context, cancellation, "spend")),
            ("points.set", lambda config, context, cancellation: points_mutation(config, context, cancellation, "set")),
            ("points.update", lambda config, context, cancellation: points_mutation(config, context, cancellation, "update")),
            ("points.reset", lambda config, context, cancellation: points_mutation(config, context, cancellation, "reset")),
            ("points.delete", lambda config, context, cancellation: points_mutation(config, context, cancellation, "delete")),
            ("points.transfer", points_transfer),
        ):
            if self.executors.get(kind) is None:
                self.executors.register(kind, executor)

    def _resolve_points_membership_group_names(
        self, provider: str, platform: str, account_id: str, user_id: str,
    ) -> list[str]:
        """Resolve points multiplier groups from the canonical account-scoped group store."""
        if not all(type(value) is str and value.strip() for value in (provider, platform, account_id, user_id)):
            raise ValueError("Verified account and viewer identity are required for points multipliers.")
        snapshot = self.membership_group_store.snapshot()
        return [
            group["name"]
            for group in snapshot["groups"].values()
            if any(
                member.get("provider") == provider
                and member.get("platform") == platform
                and member.get("account_id") == account_id
                and member.get("user_id") == user_id
                for member in group["members"].values()
            )
        ]

    def _resolve_membership_group_members(self, group_id: str) -> list[dict[str, Any]]:
        """Return a detached, bounded inventory from the application-owned group store."""
        snapshot = self.membership_group_store.snapshot()
        group = snapshot["groups"].get(group_id)
        if group is not None:
            return list(group["members"].values())
        raise KeyError("Membership group was not found.")

    def _resolve_membership_group_condition(
        self, group_id: str, arguments: Mapping[str, Any],
    ) -> bool:
        """Resolve a condition against the verified immutable viewer identity."""
        if not isinstance(arguments, Mapping):
            raise ValueError("Membership lookup requires verified viewer identity.")
        identity = arguments.get("actor_identity")
        required = {"provider", "platform", "account_id", "actor_id", "key"}
        if type(identity) is not dict or set(identity) != required:
            raise ValueError("Membership lookup requires verified viewer identity.")
        identity_fields = ("provider", "platform", "account_id", "actor_id")
        if not all(
            type(identity.get(key)) is str
            and identity[key].strip()
            and len(identity[key]) <= 256
            and not any(
                ord(char) < 32 or ord(char) == 127
                or 0xD800 <= ord(char) <= 0xDFFF
                for char in identity[key]
            )
            for key in identity_fields
        ):
            raise ValueError("Membership lookup requires verified viewer identity.")
        normalized = [identity[key].strip() for key in identity_fields]
        expected_key = json.dumps(normalized, ensure_ascii=False, separators=(",", ":"))
        if type(identity.get("key")) is not str or identity["key"] != expected_key:
            raise ValueError("Membership lookup requires verified viewer identity.")
        member = {
            "provider": normalized[0],
            "platform": normalized[1],
            "account_id": normalized[2],
            "user_id": normalized[3],
        }
        return self.membership_group_store.contains(group_id, member)

    def submit(
        self,
        action_id: str,
        *,
        safety_check: Callable[[], bool],
        context: ExecutionContext | None = None,
        idempotency_key: str | None = None,
    ) -> str:
        if not isinstance(action_id, str) or not action_id or len(action_id) > 128:
            raise ValueError("A valid native action id is required.")
        if not callable(safety_check):
            raise ValueError("A runtime safety check is required.")
        if not _safety_check_allows(safety_check):
            raise PermissionError("Runtime safety interlocks do not permit action execution.")
        document = self.definitions.snapshot()
        action = next((item for item in document["actions"] if item["id"] == action_id), None)
        if action is None:
            raise KeyError("Native action was not found.")
        return self._submit_definition(action, safety_check=safety_check, context=context, idempotency_key=idempotency_key)

    def submit_definition_snapshot(
        self,
        action: Mapping[str, Any],
        *,
        safety_check: Callable[[], bool],
        context: ExecutionContext | None = None,
        idempotency_key: str | None = None,
    ) -> str:
        """Queue the exact validated definition snapshot used by a guarded caller."""
        if not isinstance(action, Mapping):
            raise ValueError("A validated native action definition snapshot is required.")
        return self._submit_definition(action, safety_check=safety_check, context=context, idempotency_key=idempotency_key)

    def _submit_definition(
        self,
        action: Mapping[str, Any],
        *,
        safety_check: Callable[[], bool],
        context: ExecutionContext | None = None,
        idempotency_key: str | None = None,
        source_event_type: str | None = None,
    ) -> str:
        """Queue the exact validated definition snapshot selected by the caller."""
        action_id = action.get("id") if isinstance(action, Mapping) else None
        if not isinstance(action_id, str) or not action_id or len(action_id) > 128:
            raise ValueError("A valid native action definition is required.")
        if not callable(safety_check):
            raise ValueError("A runtime safety check is required.")
        if not _safety_check_allows(safety_check):
            raise PermissionError("Runtime safety interlocks do not permit action execution.")
        options = action.get("options")
        if (action.get("enabled") is not True or not isinstance(options, Mapping)
                or options.get("enabled") is not True):
            raise PermissionError("Native action is disabled.")
        queue_id = options.get("queue") or "default"
        if context is not None and not isinstance(context, ExecutionContext):
            raise ValueError("A valid execution context is required.")
        # Give every queued job independent argument, variable and metadata scopes.
        # Sharing the caller's context lets concurrent submissions overwrite runtime
        # callbacks/random state and leak mutations between invocations.
        frozen_context = (
            ExecutionContext(
                arguments=ExecutionArgumentStack(context.arguments.snapshot()),
                variables=ExecutionVariableScope(context.variables.snapshot()),
                metadata=dict(context.metadata),
            )
            if context is not None else ExecutionContext()
        )
        if not isinstance(frozen_context, ExecutionContext):
            raise ValueError("A valid execution context is required.")

        frozen_context.metadata["_native_action_safety_check"] = safety_check
        if "_native_action_random" not in frozen_context.metadata:
            source = self.random_source_factory()
            if not all(callable(getattr(source, method, None)) for method in ("random", "randint", "sample", "choices")):
                raise ValueError("Native action random source is invalid.")
            frozen_context.metadata["_native_action_random"] = source

        def resolve_persisted_global(name: str) -> VariableLookup:
            try:
                found, value = self.global_variable_store.get(name, scope="global", persisted=True)
                return VariableLookup(found, value if found else None, "persisted_global" if found else None)
            except (TypeError, ValueError, OSError, OverflowError):
                return VariableLookup(False)
        frozen_context.metadata["_native_action_persisted_global_resolver"] = resolve_persisted_global
        if self.membership_group_resolver is not None:
            frozen_context.metadata["_native_action_membership_group_resolver"] = self.membership_group_resolver
        if self.membership_group_members is not None:
            frozen_context.metadata["_native_action_membership_group_members"] = self.membership_group_members

        job_reference: list[str] = []
        def report_progress(progress: dict[str, Any]) -> None:
            if job_reference:
                self.scheduler.update_progress(job_reference[0], progress)
        frozen_context.metadata["_native_action_progress"] = report_progress

        def run(cancellation: threading.Event) -> Any:
            if not _safety_check_allows(safety_check):
                raise PermissionError("Runtime safety interlocks changed before execution.")
            return self.engine.execute(action, context=frozen_context, cancellation=cancellation)

        with self._scheduler_lock:
            if self._scheduler_stopped:
                raise QueueSchedulerError("Native action service is stopped.")
            # Authorization may be revoked while the action snapshot and
            # execution context are being prepared. Recheck at the serialized
            # queue-admission boundary so stale work never enters the queue.
            if not _safety_check_allows(safety_check):
                raise PermissionError("Runtime safety interlocks do not permit action execution.")
            job_id = self.scheduler.submit(
                action_id, run, queue_id=queue_id,
                allow_concurrent=options.get("concurrent") is True,
                idempotency_key=idempotency_key,
                source_event_type=source_event_type,
            )
            job_reference.append(job_id)
            return job_id

    @staticmethod
    def _offline_safe_definition(action: Mapping[str, Any] | None) -> bool:
        if not isinstance(action, Mapping):
            return False
        options = action.get("options")
        if not isinstance(options, Mapping) or options.get("offline_safe") is not True:
            return False
        safe_types = {"delay", "variable.set", "variable.increment", "argument.set", "random.number", "log.write", "file.exists", "folder.exists", "file.read_lines", "file.read_random_line", "file.read_line", "group", "condition", "flow.stop", "logic.break", "logic.while", "logic.loop-break", "logic.loop-continue", "comment", "logic.switch", "logic.case", "logic.default"}
        def safe_steps(steps: Any, depth: int = 0) -> bool:
            if not isinstance(steps, list) or depth > 12:
                return False
            for step in steps:
                if not isinstance(step, Mapping):
                    return False
                enabled = step.get("enabled", True)
                if type(enabled) is not bool:
                    return False
                if enabled is False:
                    continue
                step_type = step.get("type")
                if not isinstance(step_type, str) or step_type not in safe_types:
                    return False
                if step_type in {"group", "condition", "logic.while", "logic.switch", "logic.case", "logic.default"} and not safe_steps(step.get("children", []), depth + 1):
                    return False
                if step_type == "condition" and not safe_steps(step.get("else_children", []), depth + 1):
                    return False
            return True
        return safe_steps(action.get("subactions", []))

    @contextmanager
    def _event_dispatch_guard(self, event: NormalizedEvent):
        """Serialize retries for one delivery without blocking unrelated events."""
        key = event.deduplication_key
        if key is None:
            yield
            return
        with self._event_dispatch_locks_guard:
            entry = self._event_dispatch_locks.get(key)
            if entry is None:
                if len(self._event_dispatch_locks) >= self._max_concurrent_event_dispatch_keys:
                    raise QueueSchedulerError("Too many distinct provider deliveries are being dispatched concurrently.")
                entry = [threading.Lock(), 0]
                self._event_dispatch_locks[key] = entry
            entry[1] += 1
        lock = entry[0]
        try:
            acquired = lock.acquire(timeout=self._event_dispatch_lock_timeout_seconds)
        except BaseException:
            # Even an interrupted acquire must release the reference reserved
            # before waiting, otherwise this key can permanently consume a slot.
            with self._event_dispatch_locks_guard:
                entry[1] -= 1
                if entry[1] == 0 and self._event_dispatch_locks.get(key) is entry:
                    del self._event_dispatch_locks[key]
            raise
        if not acquired:
            with self._event_dispatch_locks_guard:
                entry[1] -= 1
                if entry[1] == 0 and self._event_dispatch_locks.get(key) is entry:
                    del self._event_dispatch_locks[key]
            raise QueueSchedulerError("The provider delivery is already being dispatched; retry shortly.")
        try:
            yield
        finally:
            lock.release()
            with self._event_dispatch_locks_guard:
                entry[1] -= 1
                if entry[1] == 0 and self._event_dispatch_locks.get(key) is entry:
                    del self._event_dispatch_locks[key]

    def dispatch_event(
        self,
        event: NormalizedEvent,
        *,
        safety_check: Callable[[], bool],
    ) -> list[str]:
        """Queue each enabled action matching one normalized provider event."""
        if not isinstance(event, NormalizedEvent):
            raise ValueError("A normalized provider event is required.")
        # A Twitch delivery ID is only safe for durable action idempotency when
        # it is bound to the broadcaster account that owns the channel. Do not
        # enqueue a real provider delivery under a missing/mismatched account:
        # the scheduler would otherwise omit its durable idempotency key and a
        # redelivery could execute the same action again.
        if (event.provider == "twitch" and event.delivery_id is not None
                and (event.account_id is None or event.account_id != event.channel_id)):
            raise ValueError("Twitch action delivery is not bound to its broadcaster account.")
        if not callable(safety_check) or not _safety_check_allows(safety_check):
            raise PermissionError("Runtime safety interlocks do not permit trigger execution.")
        with self._event_dispatch_guard(event):
            return self._dispatch_event_snapshot(event, safety_check=safety_check)

    def _dispatch_event_snapshot(
        self, event: NormalizedEvent, *, safety_check: Callable[[], bool],
    ) -> list[str]:
        definitions = self.definitions.snapshot()["actions"]
        # A corrupt or externally injected snapshot can contain duplicate action
        # IDs. The router claims by (delivery, action_id), while execution resolves
        # by ID; allowing duplicates could therefore match one row and execute a
        # different row. Fail closed for every ambiguous identity.
        id_counts: dict[str, int] = {}
        for item in definitions:
            if isinstance(item, Mapping) and isinstance(item.get("id"), str):
                action_id = item["id"]
                id_counts[action_id] = id_counts.get(action_id, 0) + 1
        definitions = [
            item for item in definitions
            if isinstance(item, Mapping)
            and isinstance(item.get("id"), str)
            and id_counts.get(item["id"]) == 1
        ]
        by_id = {item["id"]: item for item in definitions}
        if event.event_type == "stream.offline":
            # Apply lifecycle policy before delivery claims so rejected actions
            # cannot consume identities or suppress a later safe route.
            definitions = [item for item in definitions if self._offline_safe_definition(item)]
        matches = self.trigger_router.route(event, definitions)
        # Match and queue from one immutable-by-convention store snapshot.
        job_ids: list[str] = []
        for index, (action_id, context) in enumerate(matches):
            action = by_id.get(action_id)
            admitted = False
            try:
                if action is None:
                    raise KeyError("Matched native action disappeared from its definition snapshot.")
                delivery_key = event.deduplication_key
                idempotency_key = None
                if delivery_key is not None:
                    # The scheduler's invocation journal retains admission
                    # tombstones across process restarts. Hash the provider-scoped
                    # delivery identity together with the action ID into its
                    # bounded, opaque idempotency-key format.
                    identity = json.dumps(
                        [delivery_key, action_id], ensure_ascii=False,
                        separators=(",", ":"),
                    ).encode("utf-8")
                    idempotency_key = hashlib.sha256(identity).hexdigest()
                job_id = self._submit_definition(
                    action, safety_check=safety_check, context=context,
                    idempotency_key=idempotency_key,
                    source_event_type=event.event_type,
                )
                job_ids.append(job_id)
                admitted = True
                # A delivery becomes evictable only after queue admission has
                # returned its durable job identity. If claim finalization itself
                # fails, retain the current claim (fail closed): the job already
                # exists and releasing it would permit duplicate execution.
                self.trigger_router.commit_claim(event, action_id)
            except BaseException:
                # Release only claims whose queue admission definitely did not
                # succeed, plus all not-yet-attempted matches. An admitted job's
                # claim remains pinned if finalization failed ambiguously.
                first_unadmitted = index + 1 if admitted else index
                for pending_action_id, _ in matches[first_unadmitted:]:
                    self.trigger_router.release_claim(event, pending_action_id)
                raise
        return job_ids

    def shutdown(self, *, cancel_pending: bool = True, wait: bool = True, timeout: float = 5.0) -> None:
        if not isinstance(cancel_pending, bool) or not isinstance(wait, bool):
            raise ValueError("Shutdown flags must be booleans.")
        if isinstance(timeout, bool) or not isinstance(timeout, (int, float)):
            raise ValueError("Shutdown timeout must be a finite non-negative number.")
        if isinstance(timeout, float) and not math.isfinite(timeout):
            raise ValueError("Shutdown timeout must be a finite non-negative number.")
        if timeout < 0:
            raise ValueError("Shutdown timeout must be a finite non-negative number.")
        with self._lifecycle_lock:
            self.timer_scheduler.stop(timeout=min(timeout, 2.0))
            self.file_tail_scheduler.stop(timeout=min(timeout, 2.0))
            self.file_watcher_scheduler.stop(timeout=min(timeout, 2.0))
            self.local_signal_broker.clear()
            with self._scheduler_lock:
                self._scheduler_stopped = True
                scheduler = self.scheduler
            # Repeated shutdown calls are allowed to finish joining workers
            # after an earlier bounded wait timed out.
            scheduler.shutdown(cancel_pending=cancel_pending, wait=wait, timeout=timeout)

    def start(self, *, timer_safety_check: Callable[[], bool] | None = None) -> None:
        """Start execution workers and optionally the runtime-owned timer trigger loop."""
        with self._lifecycle_lock:
            recreated_scheduler = False
            with self._scheduler_lock:
                if self._scheduler_stopped:
                    if not self._owns_scheduler:
                        raise QueueSchedulerError("An injected scheduler must be replaced by its owner before restart.")
                    if not self.scheduler.is_stopped:
                        raise QueueSchedulerError("The previous scheduler still has workers shutting down.")
                    # Preserve the same startup-validated journal across an
                    # in-process runtime restart. In particular, an unavailable
                    # sentinel must never be replaced by an unjournaled scheduler.
                    self.scheduler = ActionQueueScheduler(invocation_journal=self._invocation_journal)
                    self._scheduler_stopped = False
                    recreated_scheduler = True
            if timer_safety_check is not None:
                try:
                    self.timer_scheduler.start(timer_safety_check)
                    self.file_tail_scheduler.start(timer_safety_check)
                    self.file_watcher_scheduler.start(timer_safety_check)
                except BaseException:
                    # Timer and file-tail startup are part of the service
                    # lifecycle. Roll back either worker if startup is partial.
                    try:
                        self.file_tail_scheduler.stop(timeout=2.0)
                    except BaseException:
                        pass
                    try:
                        self.file_watcher_scheduler.stop(timeout=2.0)
                    except BaseException:
                        pass
                    try:
                        self.timer_scheduler.stop(timeout=2.0)
                    except BaseException:
                        pass
                    # Do not leave a freshly recreated execution scheduler running
                    # after the timer component rejected the restart, even
                    # when a thread/extension boundary raises a fatal error.
                    if self._owns_scheduler and recreated_scheduler:
                        with self._scheduler_lock:
                            self._scheduler_stopped = True
                            scheduler = self.scheduler
                        try:
                            scheduler.shutdown(cancel_pending=True, wait=True, timeout=2.0)
                        except BaseException:
                            # Preserve the original startup failure; the
                            # scheduler remains marked stopped for later cleanup.
                            pass
                    # An injected scheduler belongs to its caller. A timer
                    # startup failure must not shut down that external owner.
                    raise

    def executor_capabilities(self) -> dict[str, Any]:
        """Report every advertised sub-action that the engine can actually run.

        Most operations are registered callables, but structured control-flow
        steps are interpreted directly by ActionExecutionEngine and deliberately
        do not live in the executor registry. Include those engine-native steps
        in the executable inventory so the editor does not falsely warn that
        valid groups, conditions, switches or loop controls cannot execute.
        """
        registered = set(self.executors.supported_types())
        engine_native = {
            "comment", "condition", "flow.stop", "group", "logic.break",
            "logic.case", "logic.default", "logic.loop-break",
            "logic.loop-continue", "logic.switch", "logic.while",
        }
        executable = registered | engine_native
        advertised = set(_ALLOWED_SUBACTION_TYPES)
        unsupported = advertised - executable
        return {
            "advertised_types": sorted(advertised),
            "registered_types": sorted(registered),
            "engine_native_types": sorted(engine_native),
            "executable_types": sorted(executable),
            "unsupported_types": sorted(unsupported),
            "unadvertised_registered_types": sorted(registered - advertised),
            "advertised_count": len(advertised),
            "registered_count": len(registered),
            "executable_count": len(advertised & executable),
            "unsupported_count": len(unsupported),
        }

    def health_snapshot(self) -> dict[str, Any]:
        queue_snapshot = self.scheduler.snapshot(include_completed=True)
        queues = queue_snapshot.get("queues", [])
        jobs = queue_snapshot.get("jobs", [])
        counts: dict[str, int] = {}
        for job in jobs:
            status = job.get("status", "unknown")
            counts[status] = counts.get(status, 0) + 1
        now = time.monotonic()
        pending_ages = [max(0.0, now - job["submitted_at_monotonic"]) for job in jobs if job.get("status") == "pending"]
        running_ages = [max(0.0, now - job["started_at_monotonic"]) for job in jobs if job.get("status") == "running" and isinstance(job.get("started_at_monotonic"), (int, float))]
        queue_health = []
        for queue in queues:
            queue_id = queue.get("id")
            queue_jobs = [job for job in jobs if job.get("queue_id") == queue_id]
            queue_pending_ages = [
                max(0.0, now - job["submitted_at_monotonic"])
                for job in queue_jobs
                if job.get("status") == "pending"
                and isinstance(job.get("submitted_at_monotonic"), (int, float))
            ]
            queue_running_ages = [
                max(0.0, now - job["started_at_monotonic"])
                for job in queue_jobs
                if job.get("status") == "running"
                and isinstance(job.get("started_at_monotonic"), (int, float))
            ]
            capacity = queue.get("capacity", 0)
            pending = queue.get("pending", 0)
            utilization = round((pending / capacity) * 100, 1) if isinstance(capacity, int) and capacity > 0 else 0.0
            if queue.get("paused") is True:
                queue_status = "paused"
            elif capacity > 0 and pending >= capacity:
                queue_status = "full"
            elif queue.get("running", 0):
                queue_status = "busy"
            elif pending:
                queue_status = "pending"
            else:
                queue_status = "idle"
            queue_health.append({
                "id": queue_id,
                "status": queue_status,
                "capacity": capacity,
                "pending": pending,
                "running": queue.get("running", 0),
                "workers": queue.get("workers", 0),
                "paused": queue.get("paused") is True,
                "pending_capacity_percent": utilization,
                "oldest_pending_age_seconds": round(max(queue_pending_ages, default=0.0), 3),
                "oldest_running_age_seconds": round(max(queue_running_ages, default=0.0), 3),
            })
        pending_total = sum(item.get("pending", 0) for item in queues)
        running_total = sum(item.get("running", 0) for item in queues)
        lifecycle = self.scheduler.lifecycle_snapshot()
        workers_alive = lifecycle["workers_alive"]
        retained = len(jobs)
        with self._scheduler_lock:
            service_stopped = self._scheduler_stopped
        scheduler_status = "stopped" if service_stopped and not lifecycle["shutdown_incomplete"] else ("stopping" if lifecycle["shutdown_incomplete"] else "running")
        degraded_reasons = []
        if lifecycle["shutdown_incomplete"]: degraded_reasons.append("shutdown_incomplete")
        if lifecycle["last_shutdown_wait_timed_out"]: degraded_reasons.append("shutdown_wait_timed_out")
        if lifecycle.get("invocation_journal_degraded"): degraded_reasons.append("invocation_journal_degraded")
        if lifecycle.get("invocation_journal_recovery_requires_restart"): degraded_reasons.append("invocation_journal_recovery_requires_restart")
        invocation_recovery = {
            "status": "disabled" if self._invocation_journal is None else "unavailable",
            "revision": None,
            "interrupted_count": 0,
            "unacknowledged_count": 0,
            "acknowledged_count": 0,
            "oldest_unacknowledged_age_seconds": 0.0,
            "status_counts": {},
        }
        if self._invocation_journal is not None:
            try:
                journal_snapshot = self._invocation_journal.snapshot()
                if isinstance(journal_snapshot, dict):
                    records = journal_snapshot.get("records", [])
                    status_counts: dict[str, int] = {}
                    if isinstance(records, list):
                        for record in records:
                            if isinstance(record, dict) and isinstance(record.get("status"), str):
                                state = record["status"]
                                status_counts[state] = status_counts.get(state, 0) + 1
                    recovery = journal_snapshot.get("recovery", {})
                    recovery = recovery if isinstance(recovery, dict) else {}
                    interrupted = status_counts.get("interrupted", 0)
                    unacknowledged_ages = []
                    acknowledged_interrupted = 0
                    if isinstance(records, list):
                        wall_now = datetime.now(timezone.utc)
                        for record in records:
                            if not isinstance(record, dict) or record.get("status") != "interrupted":
                                continue
                            if record.get("acknowledged_at"):
                                acknowledged_interrupted += 1
                                continue
                            stamp = record.get("updated_at")
                            if isinstance(stamp, str):
                                try:
                                    updated = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
                                    if updated.tzinfo is not None:
                                        unacknowledged_ages.append(max(0.0, (wall_now - updated.astimezone(timezone.utc)).total_seconds()))
                                except ValueError:
                                    pass
                    invocation_recovery = {
                        "status": journal_snapshot.get("status", "healthy"),
                        "revision": journal_snapshot.get("revision"),
                        "interrupted_count": interrupted,
                        "unacknowledged_count": recovery.get("unacknowledged_count", interrupted - acknowledged_interrupted),
                        "acknowledged_count": acknowledged_interrupted,
                        "oldest_unacknowledged_age_seconds": round(max(unacknowledged_ages, default=0.0), 3),
                        "status_counts": status_counts,
                    }
                    if interrupted:
                        degraded_reasons.append("interrupted_invocations_pending_review")
            except Exception:
                # Diagnostics must not expose journal contents or block queue health.
                invocation_recovery["status"] = "unavailable"
                degraded_reasons.append("invocation_journal_diagnostics_unavailable")
        if pending_ages and max(pending_ages) >= 120: degraded_reasons.append("pending_jobs_over_120_seconds")
        if running_ages and max(running_ages) >= 300: degraded_reasons.append("running_jobs_over_300_seconds")
        if workers_alive < len(self.scheduler._workers) and scheduler_status == "running": degraded_reasons.append("worker_threads_unavailable")
        if retained >= 1800: degraded_reasons.append("job_retention_near_capacity")
        return {
            "scheduler": {
                "status": "degraded" if degraded_reasons else scheduler_status,
                "lifecycle": scheduler_status,
                "degraded_reasons": degraded_reasons,
                "queue_count": len(queues),
                "pending_jobs": pending_total,
                "running_jobs": running_total,
                "paused_queues": sum(1 for item in queues if item.get("paused") is True),
                "oldest_pending_age_seconds": round(max(pending_ages, default=0.0), 3),
                "oldest_running_age_seconds": round(max(running_ages, default=0.0), 3),
                "pending_over_120_seconds": sum(1 for age in pending_ages if age >= 120),
                "running_over_300_seconds": sum(1 for age in running_ages if age >= 300),
                "worker_threads_alive": workers_alive,
                "worker_threads_expected": lifecycle["workers_expected"],
                "shutdown_incomplete": lifecycle["shutdown_incomplete"],
                "last_shutdown_wait_timed_out": lifecycle["last_shutdown_wait_timed_out"],
                "invocation_journal_enabled": lifecycle.get("invocation_journal_enabled", False),
                "invocation_journal_degraded": lifecycle.get("invocation_journal_degraded", False),
                "invocation_journal_recovery_requires_restart": lifecycle.get("invocation_journal_recovery_requires_restart", False),
                "invocation_recovery": invocation_recovery,
                "draining": lifecycle["draining"],
                "retained_job_records": retained,
                "retention_capacity": 2000,
                "retained_job_counts": counts,
                "queues": queue_health,
            },
            "history": self.engine.history_health(),
            "timers": self.timer_scheduler.snapshot(),
            "file_tails": self.file_tail_scheduler.snapshot(),
        }

    def interrupted_invocation_review_snapshot(self, *, page: int = 1, page_size: int = 50,
                                               cursor: str | None = None) -> dict[str, Any]:
        if self._invocation_journal is None:
            return {"status": "disabled", "records": [], "page": page,
                    "page_size": page_size, "total": 0, "has_more": False,
                    "next_cursor": None, "truncated": False, "replayed": False}
        return self._invocation_journal.interrupted_review_snapshot(
            page=page, page_size=page_size, cursor=cursor)

    def acknowledge_interrupted_invocations(self, references: list[str]) -> dict[str, Any]:
        if self._invocation_journal is None:
            raise RuntimeError("Durable invocation journal is unavailable.")
        return self._invocation_journal.acknowledge_interrupted_references(references)

    def snapshot(self, *, include_completed: bool = False) -> dict[str, Any]:
        if not isinstance(include_completed, bool):
            raise ValueError("Completed-job snapshot flag must be a boolean.")
        return self.scheduler.snapshot(include_completed=include_completed)

    def cancel(self, job_id: str) -> bool:
        return self.scheduler.cancel(job_id)


### P1 Dispatch shutdown backlog correctness — December 29, 2026

- Fixed `stop_workers()` returning success when all consumer threads had exited even though the bounded dispatch queue still contained admitted events. It now distinguishes thread termination from a completed drain and returns `False` whenever queued work remains. It still finalizes the dead generation so operators/runtime can start a replacement worker generation and process the retained backlog.
- Added a regression that simulates a dead consumer with an admitted queued event, asserts shutdown reports incomplete, then starts a replacement worker and verifies the event is processed exactly once.
- Commits: `8473253` (service), `56b7bcd` (test). Tests not executed.


### P1 Native Action timer scheduler shutdown regression — December 29, 2026

- Fixed `NativeActionTimerScheduler.stop()` joining its worker with an undefined `numeric_timeout` name. The method validates the supplied timeout and clamps it to five seconds, but the join path referenced a variable that did not exist, raising `NameError` during normal shutdown and lifecycle races.
- The existing concurrent start/shutdown regression and invalid/oversized shutdown timeout tests exercise this path; rerun the Native Action service suite after pulling this change.
- The December 29 full `tests/test_action_service.py` run remains red (88 failures, 158 passes, 106 passing subtests). The failures are not treated as one defect: further triage must separate production regressions from stale fixtures/assertions, and safety/identity checks must not be weakened to make tests pass.


### P1 Native Action service test-fixture corrections — December 29, 2026

- Corrected the service regression suite's missing module-level `ExecutionContext` import and updated two assertions to inspect the structured outcome's `error` field rather than a nonexistent `message` field.
- Corrected Twitch identity validation fixtures so the newline, tab and surrogate cases contain the actual invalid characters they are intended to test, rather than literal backslash escape text.
- These are test-harness corrections only; production identity validation and safety interlocks were not relaxed.


### P1 Native Action service terminal-job test polling — December 29, 2026

- Updated Native Action service tests that poll for job completion to request `snapshot(include_completed=True)`. The default snapshot intentionally omits terminal jobs; polling it could miss a fast completion and falsely report that no job was admitted or that a job never reached a terminal state.
- This is a test-observation correction. Production queue retention and the default active-job diagnostics contract remain unchanged.

### P1 Native Action ban interpolation regression coverage — December 29, 2026

- Added a focused service-level regression proving permanent ban reasons interpolate both event arguments and action variables before the native Twitch moderation callback.
- The test also asserts the immutable actor ID and fully rendered reason delivered to the provider.
- Commit: `fb624ae` (test). Focused test execution remains pending.

### P1 Native Action timer shutdown timeout regression coverage — December 29, 2026

- Added focused tests proving invalid timeout values are rejected without changing scheduler state.
- Added a regression proving arbitrarily large Python integer timeouts are clamped before the worker join, avoiding float-conversion overflow.
- Production shutdown behavior is unchanged; tests have been added but not executed.
- Commit: `ca5521d`.


### P1 Twitch identity validation — December 29, 2026

- Tightened the shared Twitch numeric-ID validator to reject zero-valued identities (`0`, `000000`) as well as malformed/non-ASCII values. This prevents a placeholder zero identity from reaching moderation authorization or transport paths.
- Added constructor regression coverage for zero-valued broadcaster IDs.
- Commits: `b4bdbdd` (runtime), `805242e` (test). Tests not executed in this environment.

### P1 Native Action redemption lookup identity validation — December 29, 2026

- Redemption lookup now validates the resolved redemption ID after template interpolation, rather than validating only the saved template expression.
- This prevents a trigger-supplied identity containing control characters from reaching the Twitch lookup callback.
- Added a regression test proving malformed interpolated identities are rejected before provider I/O; execution on the user's host is pending.


### P1 Twitch identity validator syntax correction — December 29, 2026

- Corrected a missing closing parenthesis introduced in the preceding numeric-ID hardening change. The validator edit would otherwise prevent `twitch_moderation.py` from importing; this correction restores valid module syntax.
- Commit: `af30f4e`. Python tests/import checks have not been executed in this environment.

### P1 Native Action shutdown timeout validation — December 29, 2026

- Reject shutdown timeouts larger than the platform's `threading.TIMEOUT_MAX` before lifecycle state or schedulers are changed.
- Python thread joins can raise `OverflowError` for out-of-range timeouts; validating only finiteness and non-negativity could leave the service marked stopped after an invalid request.
- Existing regression coverage checks that an oversized timeout is rejected without stopping the service; execution on the user's host is pending.


### P1 Twitch acknowledgement stream interruption handling — December 29, 2026

- Fixed four Twitch action paths (slow mode, chat color, chat mode, and unban) that failed to classify requests.RequestException raised while reading a successful HTTP acknowledgement. These paths now return an ambiguous unknown delivery result instead of leaking a transport exception after the action may already have succeeded.
- Added a regression for an interrupted unban response stream and verified the response cleanup expectation in the test.
- Commits: 2b5e004 (runtime), a6b2fcc (test). Tests not executed in this environment.

### P1 Native Action regression contract refresh — December 29, 2026

- Updated regression fixtures to use the documented `${name}` interpolation syntax, canonical membership identity keys, stable sub-action identifiers, and the revision document returned by definition saves.
- Updated tests to exercise typed execution outcomes and bounded signal-variable names rather than legacy `None` returns or invalid-name assumptions.
- Corrected queue-admission test doubles to accept the current idempotency/source-event arguments.
- The full service suite must be rerun after these fixture corrections; no passing status is inferred from edits alone.


### P1 Twitch acknowledgement JSON depth handling — December 29, 2026

- Hardened five successful-response parsers (raid acceptance, blocked-term creation, AutoMod settings, Shield Mode, and permanent ban) to classify Python JSON recursion failures as unverified/unknown outcomes. A bounded 16 KiB response can still be deeply nested enough to trigger RecursionError; that exception previously escaped the delivery contract after a side effect may have completed.
- Added a regression using a deeply nested permanent-ban acknowledgement and asserted an unknown result plus response cleanup.
- Commits: ed82d39 (runtime), 716ddbc (test). Tests not executed in this environment.


### P1 Chat reply definition round-trip diagnostics — December 29, 2026

- Improved the chat-reply definition validator's fail-closed error so it reports only the unsupported configuration key names (never their values). This is diagnostic instrumentation for the save/read round-trip failure exposed by the Native Action service suite; it is not a completion claim.
- Remaining verification: rerun the focused native chat-reply tests and use the reported key names to correct the schema or the stale fixture at the source. Keep the existing strict reply-parent identity checks intact.


### P1 Native threaded chat reply definition round-trip — December 29, 2026

- Fixed a production schema idempotency defect: the first validation pass normalized every chat output with `platform: "twitch"`, but the second validation pass for `chat.reply` rejected that same normalized field. As a result, a saved reply action could not be loaded for execution.
- The reply validator now accepts only Twitch as the platform, normalizes it consistently, and allows the normalized field on subsequent reads. Existing verified-parent-message requirements remain unchanged.
- Regression verification: rerun the two `native_chat_reply` service tests after pulling this commit; live Twitch delivery remains unverified.


### P1 Native Action service fixture contract corrections — December 29, 2026

- Corrected follow-event fixtures to carry valid RFC3339 timestamps. The trigger router intentionally rejects malformed or missing event timestamps; the previous `occurred_at=None` fixtures never exercised delivery deduplication or queue admission.
- Adjusted the transport safety regression to revoke authorization at the final sender-side check rather than before the transport callback is reached.
- Updated the sub-counter assertion to the store's documented rollover remainder semantics.
- Strengthened points-award fixtures with provider, platform, account, and actor identity; strengthened redemption-update acknowledgement fixtures to match the verified provider contract; and changed the reward-create fixture to use a canonical Twitch numeric reward ID.
- These are test-contract corrections only. The affected tests still need to be run on the development host before they can be considered verified.


### P1 Subscription lifecycle replay fixture identity — December 29, 2026

- Corrected the cross-event-type subscription replay regression fixture to use a real Twitch broadcaster/account ID, a numeric actor ID, and the broadcaster identity required by the Native Action subscription trigger contract.
- Added the Twitch subscription subtype fields used by the gift and resubscription payload variants. The test continues to assert one admission for the shared delivery identity; production validation and deduplication are unchanged.
- Focused verification pending on the development host.


### P1 Native Action event projection validation — December 29, 2026

- Fixed the trigger router's invalid-event projection path: malformed provider payloads now skip the affected action instead of returning a boolean from the list-returning router API and causing dispatch to fail with a type error.
- Strengthened the subscription lifecycle alias regression fixture with the required Twitch EventSub anonymity and subscription-message fields. This keeps validation strict while testing delivery-ID deduplication across lifecycle aliases.
- Verification pending: focused action-service regression batch on the developer's host.


### P0 Runtime regression-suite fixture repair — December 29, 2026

- The full `tests/test_headless_runtime.py` run completed with 149 failures, 239 passes and 98 passing subtests. Initial failure aggregation showed 34 failures caused by `CompatibilityDeduplicationScopeTests` lacking the shared runtime fixture and two failures caused by `NativeCommandRedeemAIPromptTests` lacking it.
- Added explicit `make_runtime()` helpers to those isolated test classes, delegating to the established `HeadlessRuntimeTests` fixture. This repairs test setup only; it does not change runtime authorization or provider lifecycle behavior.
- Other failures remain under investigation. In particular, legacy runtime action tests still reference the removed `execute_allowed_action` API, and provider-contract, settings-failure, and Twitch identity/scope failures require separate diagnosis. The 149-failure baseline is not considered resolved.

### P1 Runtime diagnostics survive settings backend failures — December 29, 2026

- Fixed a dashboard/diagnostics failure where `snapshot()` called the settings provider without an error boundary. A settings-store exception therefore broke the entire status snapshot, masking already-recorded command/redeem authorization failures.
- Snapshot collection now reads settings outside the runtime state lock, reports `offline_mode: null` when the setting cannot be verified, and exposes bounded `settings_available` / exception-class-only `settings_error` fields. It does not leak backend exception text or imply that offline mode is enabled or disabled.
- Added regression assertions to the AI command settings-failure test.
- Corrected the announcement mutation test fixture to include the explicit `moderator:manage:announcements` grant required by the production pre-dispatch authorization check. The runtime authorization guard remains strict.
- Project-host regression execution is pending.

- Twitch's current official API reference and scope table were checked for the moderation boundaries: announcements require `moderator:manage:announcements`, message deletion requires `moderator:manage:chat_messages`, and chat settings changes require `moderator:manage:chat_settings`. The affected regression fixtures now carry the matching grant; production checks are unchanged.


### Compatibility and Twitch authorization test maintenance (2026-12-29)

- Removed two compatibility-event admission tests that referenced a deleted helper class and a runtime admission method that no longer exists. These tests described a retired compatibility ingestion path, not the current native Twitch EventSub pipeline; they must not be used as evidence of a live admission regression.
- Updated the remaining native Twitch authorization fixtures in `CompatibilityDeduplicationScopeTests` to use numeric broadcaster IDs, matching Twitch's user-ID contract and the runtime's identity validation.
- Added the exact `moderator:manage:announcements` scope to the announcement test grant. Production authorization checks remain strict and unchanged.
- These are test-maintenance changes only. They do not establish live EventSub delivery, Ollama inference, or bot-account chat delivery. Focused tests still need to be rerun on the development host.


### P1 Reward redemption lookup authorization fixture (2026-12-29)

- The focused runtime batch exposed one remaining fixture omission: the redemption lookup adapter had no broadcaster OAuth grant, while the production read path correctly requires a current, connected broadcaster grant with either `channel:read:redemptions` or `channel:manage:redemptions`.
- Added a connected broadcaster grant carrying `channel:read:redemptions` to that test fixture. The runtime's scope and active-session checks were not weakened.
- The focused batch then needs to be rerun on the development host; no live Twitch API request was made by this fixture correction.

- Redemption lookup regression fixture: the cross-broadcaster rejection case now uses a syntactically valid numeric Twitch broadcaster ID, so it reaches the active-session identity fence and asserts the intended `PermissionError` rather than failing earlier input validation. This is a test-fixture correction; production validation remains strict.


- Redemption lookup session-fencing regression: the test expects `ConnectionError` when the active Twitch session is replaced during an in-flight Helix read. Pre-dispatch inactive-session checks remain `PermissionError`; post-dispatch results are discarded and reported as a connection/session-change failure. No live Twitch request was made.


### P1 Native Action file variable interpolation regression — December 29, 2026

- Added focused service regressions for `%variable%` expansion in both single-line and multi-line file reads, including the ordering of interpolation before automatic type normalization.
- These tests cover the corrected replacement-string escaping in the native file reader. Host execution is pending; no passing status is inferred from the commit.
- Commit: b75e1e1 (tests).


### P1 Native Action multiline file-read regression fixture correction — December 29, 2026

- Corrected the new multi-line file-read regression fixture to write an actual newline between records. The prior fixture used a literal backslash followed by `n in the file, so the reader correctly returned one string and the test incorrectly expected two parsed lines.
- Production file parsing was not changed for this test-fixture defect. The focused regression must be rerun on the development host; no pass is inferred from this commit.
- Commit: bfd3d9a (test).


### P1 Runtime action tests aligned with the Native Action service boundary — December 29, 2026

- The first fail-fast runtime traceback exposed six legacy tests still calling the removed `HeadlessChatbotRuntime.execute_allowed_action()` / Streamer.bot `DoAction` path. That path is not the V2 Native Actions execution architecture.
- Replaced those obsolete tests with runtime integration regressions for the current `submit_native_action()` boundary: an enabled action is admitted to and completed by the Native Action service while the stream/runtime interlocks permit it; disabling action execution rejects submission before queue admission.
- Queue concurrency, cooldown/idempotency and execution-boundary behavior remain covered at the Native Action service layer. This change does not restore the retired API or weaken runtime safety.
- Host execution is pending; this is a test-contract correction, not evidence that the full runtime suite passes.
- Commit: 3029534 (tests).


### P1 Addressed-chat inference diagnostic test setup — December 29, 2026

- The fail-fast runtime traceback exposed that the inference-failure and empty-response tests did not stub model discovery. Their minimal settings fixture omits a configured Ollama model, so model discovery failed before the mocked inference and response parsing were reached; both tests therefore tested model-discovery failure instead of their named scenarios.
- Updated both tests to provide a deterministic model ID and assert the intended inference/response-extraction calls occur. Production error classification and model discovery behavior are unchanged.
- Host verification is pending; this correction does not claim successful Ollama connectivity or live Twitch delivery.
- Commit: 27b9359 (tests).


### P1 Addressed-chat empty-response test uses canonical activity field — December 29, 2026

- The next fail-fast traceback reached the intended empty-response branch and confirmed its diagnostic, but the test then indexed `snapshot()["activity"]`. The runtime snapshot exposes the bounded activity timeline as `recent_activity`; other tests and the dashboard already use that canonical field.
- Corrected the regression assertion to read `recent_activity`. No production behavior was changed.
- Development-host verification remains pending; no full-suite or live Twitch success is inferred.


### P1 Addressed-chat inference exception test uses canonical activity field — December 29, 2026

- The next fail-fast run passed the empty-model-response regression and exposed the same stale snapshot key in the adjacent inference-exception test. Its diagnostic assertion already confirms `retryable_failure / ollama_inference_failed`; only the activity assertion incorrectly reads `activity` instead of `recent_activity`.
- Corrected the test fixture assertion only. Production inference error reporting was not changed.
- Host rerun pending.


### P1 Native Twitch chat reply tests honor the provider lifecycle contract — December 29, 2026

- The next fail-fast runtime traceback found a generic `unittest.mock.Mock` being registered as a provider adapter. `ProviderRegistry.register()` intentionally requires the runtime-checkable `ProviderAdapter` lifecycle contract (identity, connect, disconnect, capabilities and send_chat); a generic mock does not satisfy that boundary.
- Replaced the generic mocks in the reply-threading and rejected-delivery runtime tests with small concrete contract-conforming test adapters. Their `send_chat` methods remain observable mocks, preserving assertions about the outgoing reply-parent ID, channel ID and rejection diagnostics.
- Production registry validation was not weakened. Host verification is pending; this does not establish live Twitch delivery.
- Commit: 8d21bea (tests).


### P1 Superseded native Twitch connection callback regression uses current lifecycle API — December 29, 2026

- The next fail-fast runtime run found a stale test still invoking the removed Streamer.bot-era `_connection_status` callback. The runtime now fences native Twitch adapter lifecycle callbacks through `_native_twitch_status(..., generation=...)` and queue admission through the matching connection generation.
- Reworked the regression to deliver both stale `stopped` and `connected` callbacks plus a stale event from generation 1 while generation 2 is active, then verify the current connection/session is unchanged and generation-2 event admission still works.
- This is a test-contract correction; host verification is pending and no live Twitch connection is claimed.
- Commit: 02acc2f (tests).


### P1 Runtime lifecycle regressions migrated off retired Streamer.bot callback — December 29, 2026

- Follow-up source search found three more runtime tests calling the removed `_connection_status` method. Updated the status-callback failure test, reconnect/session invalidation test, and in-flight event-reaction connection-loss test to exercise `_native_twitch_status`, which is the current native EventSub lifecycle boundary.
- The stale-generation regression separately verifies old adapter callbacks and queued events cannot mutate the replacement connection.
- These are test-contract updates only; host test execution is pending and no live Twitch delivery is claimed.
- Commits: 02acc2f and be0861b (tests).

### P1 Runtime tests aligned with native Twitch capability ownership — December 29, 2026

- The next fail-fast runtime run exposed tests still calling the retired generic refresh_capabilities()/provider_adapter interface. Native Twitch capability discovery now occurs from the accepted _native_twitch_status("connected") lifecycle transition and is read through ProviderRegistry.capability_snapshot(); the old manual refresh path is not part of the current runtime contract.
- Removed seven tests that exclusively exercised the retired capability-refresh implementation, including its obsolete command-subscription retry scheduling assumptions. Retained the current retry-reset regression used by runtime shutdown.
- Corrected the connected-status regression: _native_twitch_status intentionally does not call the old runtime-level on_status callback because ProviderRegistry.connect() installs the generation-fenced lifecycle reporter. The test now verifies state transition and absence of duplicate notification rather than expecting the retired callback to fire.
- These are test-contract corrections only. The targeted and full runtime suites must be rerun on the development host; no live Twitch connection or delivery is claimed.
- Commit: 75b2d87 (tests).


### P1 Native Twitch event routing settings failure — December 29, 2026

- The fail-fast runtime suite exposed an uncaught settings-provider exception at the top of `_handle_event`, before the existing command/redeem admission guard could record its retryable authorization diagnostic. For native Twitch chat, routing now uses the safe online classification only long enough to reach that guarded admission boundary; if settings remain unavailable, the command/redeem path records the failure and returns without dispatch or addressed-chat inference.
- Other event classes are rejected when runtime settings cannot be read, because their online/offline route cannot be determined safely. Malformed/non-object settings are treated as unavailable. The exception detail is not exposed to the event payload or dashboard.
- Production fix committed; rerun the focused command-admission regression and the full runtime suite on the development host. No live Twitch delivery is claimed.

### Follow-up: settings failure must bypass duplicate-check lookup

- A failing settings provider was still called a second time by the duplicate-event check after the initial native-chat routing fallback, allowing the exception to escape before command admission could report it.
- Native Twitch chat now skips the settings-dependent duplicate check only when the initial routing-settings lookup has already failed. The native command/redeem admission boundary remains responsible for recording the retryable authorization diagnostic and rejecting the command; events whose routing settings cannot be classified still fail closed.
- Regression verification: pending host run. This is code-side handling only; no live Twitch delivery is claimed.

### Test fixture correction: provider lifecycle contract

- The concurrent-snapshot regression fixture registered a structural adapter without the required `send_chat(OutboundMessage) -> DeliveryResult` method. `ProviderRegistry` correctly rejected it under the runtime-checkable `ProviderAdapter` contract.
- Added the missing inert send method to the test adapter; production contract enforcement is unchanged. Host verification pending.

### Test fixture correction: stream conversation history

- The stream-history test relied on the retired `runtime.connection` mock to imply a working outbound transport. The runtime now requires its native Twitch adapter and a confirmed delivery result before treating a reply as publicly sent.
- The test's subject is history continuity, not transport delivery, so it now enables Offline Test Mode and verifies generated assistant turns remain in transient in-memory context without attempting a public send. Outbound authorization behavior is unchanged.
- Host verification pending; no live Twitch delivery is claimed.


### Regression-test correction: event reaction identity guidance

- Replaced obsolete fixed thank-you wording assertions with checks for schema-specific actor fields and separation of broadcaster/channel context from the actual participant.
- The event guidance is intentionally contract-oriented and does not prescribe canned social wording. Production event guidance and validation were not changed.
- Host verification pending; no live provider event reaction is claimed.
