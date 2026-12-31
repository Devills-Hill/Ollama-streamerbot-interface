"""Fail-closed eligibility and bounded throttling for native command/redeem events.

The gate supports reservations so failed downstream work does not consume cooldown
or rate-limit budget. Pending reservations still block concurrent events.
"""
from __future__ import annotations

import copy
import math
import threading
import time
from collections import deque
from typing import Any, Callable


def _finite_timestamp(value: Any) -> bool:
    """Reject booleans, non-numbers, non-finite values and oversized integers."""
    if type(value) not in (int, float):
        return False
    try:
        return math.isfinite(value)
    except (OverflowError, TypeError, ValueError):
        return False


class DispatchGate:
    """In-process profile/user cooldown and per-minute burst gate."""

    def __init__(self, *, clock: Callable[[], float] = time.monotonic,
                 max_profiles: int = 2000, max_users: int = 10000):
        if not callable(clock):
            raise ValueError("clock must be callable.")
        if (isinstance(max_profiles, bool) or not isinstance(max_profiles, int)
                or not 1 <= max_profiles <= 100_000):
            raise ValueError("max_profiles must be between 1 and 100000.")
        if (isinstance(max_users, bool) or not isinstance(max_users, int)
                or not 1 <= max_users <= 500_000):
            raise ValueError("max_users must be between 1 and 500000.")
        self._clock = clock
        self._max_profiles = max_profiles
        self._max_users = max_users
        self._lock = threading.RLock()
        self._profile_last: dict[str, tuple[float, object | None]] = {}
        self._user_last: dict[tuple[str, str], tuple[float, object | None]] = {}
        self._profile_events: dict[str, deque[tuple[float, object | None]]] = {}
        self._reservations: dict[object, tuple[str, tuple[str, str] | None,
                                               tuple[float, object | None] | None,
                                               tuple[float, object | None] | None]] = {}

    @staticmethod
    def _key(profile: dict[str, Any]) -> str | None:
        # This is a public policy boundary, not merely an internal helper:
        # malformed values must be rejected before set membership or string
        # operations can invoke hostile/unhashable objects.
        if type(profile) is not dict:
            return None
        kind, profile_id = profile.get("kind"), profile.get("id")
        if type(kind) is not str or kind not in {"command", "redeem"}:
            return None
        if type(profile_id) is not str:
            return None
        if (not profile_id or profile_id != profile_id.strip()
                or len(profile_id) > 200
                or any(ord(char) < 32 or ord(char) == 127
                       or 0xD800 <= ord(char) <= 0xDFFF
                       for char in profile_id)):
            return None
        return kind + ":" + profile_id.casefold()

    @staticmethod
    def _user_key(profile_key: str, user_id: Any) -> tuple[str, str] | None:
        # Never truncate provider identities: two distinct long IDs must not
        # collapse into one cooldown bucket. Reject malformed identities instead.
        if (type(user_id) is not str or not user_id or user_id != user_id.strip()
                or len(user_id) > 256
                or any(ord(char) < 32 or ord(char) == 127
                       or 0xD800 <= ord(char) <= 0xDFFF
                       for char in user_id)):
            return None
        return profile_key, user_id

    def reserve(self, profile: dict[str, Any], context: dict[str, Any], *,
                permission_resolver: Callable[[str, dict[str, Any]], bool] | None = None,
                now: float | None = None) -> tuple[bool, str, object | None]:
        """Reserve throttling capacity; caller must commit or release the token."""
        if type(profile) is not dict:
            return False, "invalid_profile", None
        if type(context) is not dict:
            return False, "invalid_context", None
        if profile.get("enabled") is not True:
            return False, "disabled", None
        mode = profile.get("mode", "observe_only")
        if type(mode) is not str or mode not in {"ai_prompt", "fixed_template", "built_in", "observe_only"}:
            return False, "invalid_policy", None
        if mode == "observe_only":
            return False, "observe_only", None
        profile_key = self._key(profile)
        if profile_key is None:
            return False, "invalid_profile_identity", None
        per_user = profile.get("per_user_cooldown_seconds", 0)
        cooldown = profile.get("cooldown_seconds", 0)
        limit = profile.get("rate_limit_per_minute", 1)
        if (type(cooldown) is not int or not 0 <= cooldown <= 86400
                or type(per_user) is not int or not 0 <= per_user <= 86400
                or type(limit) is not int or not 1 <= limit <= 120):
            return False, "invalid_policy", None
        try:
            timestamp = self._clock() if now is None else now
        except Exception:
            return False, "invalid_policy", None
        if not _finite_timestamp(timestamp):
            return False, "invalid_policy", None
        permission = profile.get("permission", "everyone")
        if (type(permission) is not str
                or permission not in {"everyone", "subscriber", "vip", "moderator", "broadcaster"}):
            return False, "invalid_policy", None
        if permission != "everyone":
            if permission_resolver is None:
                return False, "permission_unverified", None
            try:
                allowed = permission_resolver(permission, copy.deepcopy(context))
            except Exception:
                # Ordinary authorization failures deny dispatch. Process-control
                # exceptions must still reach the runtime shutdown boundary.
                return False, "permission_unverified", None
            if allowed is not True:
                return False, "permission_denied", None
        user_id = context.get("user_id")
        user_key = self._user_key(profile_key, user_id) if per_user > 0 else None
        if per_user > 0 and user_key is None:
            return False, "user_identity_missing", None
        with self._lock:
            # Keep one in-flight reservation per profile. This makes rollback
            # unambiguous even when configured cooldown is zero.
            if any(item[0] == profile_key for item in self._reservations.values()):
                return False, "in_flight", None
            last = self._profile_last.get(profile_key)
            if cooldown > 0 and last is not None and timestamp - last[0] < cooldown:
                return False, "cooldown", None
            if user_key is not None:
                user_last = self._user_last.get(user_key)
                if user_last is not None and timestamp - user_last[0] < per_user:
                    return False, "per_user_cooldown", None
            # Inspect an existing rate window without allocating state for a
            # profile that may subsequently be rejected for capacity.
            events = self._profile_events.get(profile_key)
            if events is not None:
                # The injected/monotonic clock can move backwards (for
                # example after a host clock source is replaced in-process).
                # Do not assume timestamps remain ordered in this deque:
                # stale entries behind a future-dated head must still expire.
                events = deque(
                    item for item in events if timestamp - item[0] < 60
                )
                if events:
                    self._profile_events[profile_key] = events
                else:
                    self._profile_events.pop(profile_key, None)
            if events is not None and len(events) >= limit:
                return False, "rate_limit", None

            # Bound the union of profile cooldown and rate-window keys. The
            # previous setdefault() above this gate could allocate an empty
            # deque for every rejected profile while all retained profiles
            # had in-flight reservations, allowing unbounded memory growth.
            retained_profiles = set(self._profile_last) | set(self._profile_events)
            if profile_key not in retained_profiles and len(retained_profiles) >= self._max_profiles:
                reserved_profiles = {item[0] for item in self._reservations.values()}
                eviction_order = list(self._profile_last) + [
                    key for key in self._profile_events if key not in self._profile_last
                ]
                oldest = next((key for key in eviction_order if key not in reserved_profiles), None)
                if oldest is None:
                    return False, "capacity", None
                self._profile_last.pop(oldest, None)
                self._profile_events.pop(oldest, None)
                for key in [key for key in self._user_last if key[0] == oldest]:
                    self._user_last.pop(key, None)
            if user_key is not None and user_key not in self._user_last and len(self._user_last) >= self._max_users:
                # Avoid evicting an in-flight user's reservation.
                evictable = next((key for key, value in self._user_last.items()
                                  if value[1] is None), None)
                if evictable is None:
                    return False, "capacity", None
                self._user_last.pop(evictable, None)

            # Allocate the rate-window deque only after every admission
            # capacity check has succeeded.
            events = self._profile_events.setdefault(profile_key, deque())
            token = object()
            previous_profile = self._profile_last.get(profile_key)
            previous_user = self._user_last.get(user_key) if user_key is not None else None
            self._profile_last[profile_key] = (float(timestamp), token)
            if user_key is not None:
                self._user_last[user_key] = (float(timestamp), token)
            events.append((float(timestamp), token))
            self._reservations[token] = (profile_key, user_key, previous_profile, previous_user)
            return True, "reserved", token

    def inspect(self, profile: dict[str, Any], context: dict[str, Any], *,
                permission_resolver: Callable[[str, dict[str, Any]], bool] | None = None,
                now: float | None = None) -> tuple[bool, str]:
        """Read current eligibility without reserving or mutating throttle state."""
        if type(profile) is not dict:
            return False, "invalid_profile"
        if type(context) is not dict:
            return False, "invalid_context"
        if profile.get("enabled") is not True:
            return False, "disabled"
        mode = profile.get("mode", "observe_only")
        if type(mode) is not str or mode not in {"ai_prompt", "fixed_template", "built_in", "observe_only"}:
            return False, "invalid_policy"
        if mode == "observe_only":
            return False, "observe_only"
        cooldown = profile.get("cooldown_seconds", 0)
        per_user = profile.get("per_user_cooldown_seconds", 0)
        limit = profile.get("rate_limit_per_minute", 1)
        if (type(cooldown) is not int or not 0 <= cooldown <= 86400
                or type(per_user) is not int or not 0 <= per_user <= 86400
                or type(limit) is not int or not 1 <= limit <= 120):
            return False, "invalid_policy"
        try:
            timestamp = self._clock() if now is None else now
        except Exception:
            return False, "invalid_policy"
        if not _finite_timestamp(timestamp):
            return False, "invalid_policy"
        profile_key = self._key(profile)
        if profile_key is None:
            return False, "invalid_profile_identity"
        permission = profile.get("permission", "everyone")
        if (type(permission) is not str
                or permission not in {"everyone", "subscriber", "vip", "moderator", "broadcaster"}):
            return False, "invalid_policy"
        if permission != "everyone":
            if permission_resolver is None:
                return False, "permission_unverified"
            try:
                if permission_resolver(permission, copy.deepcopy(context)) is not True:
                    return False, "permission_denied"
            except Exception:
                # Inspection fails closed for ordinary resolver errors, while
                # process-control exceptions remain visible to the caller.
                return False, "permission_unverified"
        user_id = context.get("user_id")
        user_key = self._user_key(profile_key, user_id) if per_user > 0 else None
        if per_user > 0 and user_key is None:
            return False, "user_identity_missing"
        with self._lock:
            if any(item[0] == profile_key for item in self._reservations.values()):
                return False, "in_flight"
            last = self._profile_last.get(profile_key)
            if cooldown > 0 and last is not None and timestamp - last[0] < cooldown:
                return False, "cooldown"
            if user_key is not None:
                user_last = self._user_last.get(user_key)
                if user_last is not None and timestamp - user_last[0] < per_user:
                    return False, "per_user_cooldown"
            events = self._profile_events.get(profile_key, ())
            # Match reserve(): a future-dated retained event (for example
            # after a wall-clock/test-clock rollback) still occupies capacity.
            # Inspection must never claim eligibility when admission will deny.
            recent = sum(1 for stamp, _ in events if timestamp - stamp < 60)
            if recent >= limit:
                return False, "rate_limit"

            # Inspection must predict the same admission result as reserve(),
            # including bounded-state capacity. It remains read-only: it only
            # determines whether an existing unreserved entry could be evicted.
            retained_profiles = set(self._profile_last) | set(self._profile_events)
            if profile_key not in retained_profiles and len(retained_profiles) >= self._max_profiles:
                reserved_profiles = {item[0] for item in self._reservations.values()}
                eviction_order = list(self._profile_last) + [
                    key for key in self._profile_events if key not in self._profile_last
                ]
                if not any(key not in reserved_profiles for key in eviction_order):
                    return False, "capacity"
            if (user_key is not None and user_key not in self._user_last
                    and len(self._user_last) >= self._max_users
                    and not any(value[1] is None for value in self._user_last.values())):
                return False, "capacity"
        return True, "eligible"

    def commit(self, token: object) -> bool:
        """Make a successful reservation permanent for cooldown/rate accounting."""
        if type(token) is not object:
            return False
        with self._lock:
            reservation = self._reservations.pop(token, None)
            if reservation is None:
                return False
            profile_key, user_key, _, _ = reservation
            current = self._profile_last.get(profile_key)
            if current is not None and current[1] is token:
                self._profile_last[profile_key] = (current[0], None)
            if user_key is not None:
                current_user = self._user_last.get(user_key)
                if current_user is not None and current_user[1] is token:
                    self._user_last[user_key] = (current_user[0], None)
            events = self._profile_events.get(profile_key)
            if events is not None:
                self._profile_events[profile_key] = deque(
                    (stamp, None if marker is token else marker)
                    for stamp, marker in events
                )
            return True

    def release(self, token: object) -> bool:
        """Roll back a failed reservation without disturbing committed history."""
        if type(token) is not object:
            return False
        with self._lock:
            reservation = self._reservations.pop(token, None)
            if reservation is None:
                return False
            profile_key, user_key, previous_profile, previous_user = reservation
            current = self._profile_last.get(profile_key)
            if current is not None and current[1] is token:
                if previous_profile is None:
                    self._profile_last.pop(profile_key, None)
                else:
                    self._profile_last[profile_key] = previous_profile
            if user_key is not None:
                current_user = self._user_last.get(user_key)
                if current_user is not None and current_user[1] is token:
                    if previous_user is None:
                        self._user_last.pop(user_key, None)
                    else:
                        self._user_last[user_key] = previous_user
            events = self._profile_events.get(profile_key)
            if events is not None:
                kept = deque((stamp, marker) for stamp, marker in events if marker is not token)
                if kept:
                    self._profile_events[profile_key] = kept
                else:
                    self._profile_events.pop(profile_key, None)
            return True

    def dispatch(self, profile: dict[str, Any], context: dict[str, Any],
                 handler: Callable[[dict[str, Any]], Any], *,
                 permission_resolver: Callable[[str, dict[str, Any]], bool] | None = None,
                 now: float | None = None) -> tuple[bool, str, Any]:
        """Run one handler under a reservation and account only successful work.

        The handler is invoked outside the gate lock. Exceptions roll back the
        reservation and are converted to a stable failure reason so provider
        callbacks cannot accidentally consume cooldown on failed work.
        """
        if not callable(handler):
            return False, "invalid_handler", None
        accepted, reason, token = self.reserve(
            profile, context, permission_resolver=permission_resolver, now=now
        )
        if not accepted:
            return False, reason, None
        try:
            result = handler(dict(context))
        except Exception:
            self.release(token)
            return False, "handler_failed", None
        except BaseException:
            # A process-level handler failure still aborts dispatch, but it
            # must not strand the reservation and permanently block this
            # command/redeem profile as "in_flight".
            self.release(token)
            raise
        if not self.commit(token):
            # This should only happen if external code invalidated the token;
            # do not report a successful dispatch whose accounting was lost.
            self.release(token)
            return False, "reservation_lost", None
        return True, "dispatched", result

    def evaluate(self, profile: dict[str, Any], context: dict[str, Any], *,
                 permission_resolver: Callable[[str, dict[str, Any]], bool] | None = None,
                 now: float | None = None) -> tuple[bool, str]:
        """Compatibility API: accepted checks are committed immediately."""
        accepted, reason, token = self.reserve(
            profile, context, permission_resolver=permission_resolver, now=now
        )
        if not accepted:
            return False, reason
        if not self.commit(token):
            # Do not report an accepted event when throttle accounting could
            # not be made permanent. Mirror dispatch()'s explicit lost-token
            # outcome rather than silently bypassing cooldown/rate limits.
            self.release(token)
            return False, "reservation_lost"
        return True, "accepted"
