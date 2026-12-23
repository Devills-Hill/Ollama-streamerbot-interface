"""Fail-closed eligibility and bounded throttling for native command/redeem events.

This module deliberately has no transport or inference dependencies. The caller must
supply an independently validated event and a permission decision derived from a
verified provider-role contract. Unknown role semantics are never guessed here.
"""
from __future__ import annotations

import threading
import time
from collections import deque
from typing import Any, Callable


class DispatchGate:
    """In-process profile/user cooldown and per-minute burst gate.

    The gate is intentionally conservative: missing user identity cannot satisfy a
    non-zero per-user cooldown, and a configured permission policy requires an
    explicit trusted resolver. It does not claim cross-process exactly-once safety.
    """

    def __init__(self, *, clock: Callable[[], float] = time.monotonic,
                 max_profiles: int = 2000, max_users: int = 10000):
        self._clock = clock
        self._max_profiles = max_profiles
        self._max_users = max_users
        self._lock = threading.RLock()
        self._profile_last: dict[str, float] = {}
        self._user_last: dict[tuple[str, str], float] = {}
        self._profile_events: dict[str, deque[float]] = {}

    @staticmethod
    def _key(profile: dict[str, Any]) -> str:
        return str(profile.get("kind", "")) + ":" + str(profile.get("id", "")).casefold()

    def evaluate(self, profile: dict[str, Any], context: dict[str, Any], *,
                 permission_resolver: Callable[[str, dict[str, Any]], bool] | None = None,
                 now: float | None = None) -> tuple[bool, str]:
        """Return (accepted, reason); no state is consumed for rejected events."""
        if not isinstance(profile, dict) or not isinstance(context, dict):
            return False, "invalid_context"
        if profile.get("enabled") is not True:
            return False, "disabled"
        if profile.get("mode") == "observe_only":
            return False, "observe_only"
        permission = profile.get("permission", "everyone")
        if permission != "everyone":
            if permission_resolver is None:
                return False, "permission_unverified"
            try:
                allowed = permission_resolver(permission, context)
            except Exception:
                return False, "permission_unverified"
            if allowed is not True:
                return False, "permission_denied"
        profile_key = self._key(profile)
        user_id = context.get("user_id")
        per_user = profile.get("per_user_cooldown_seconds", 0)
        if per_user and (not isinstance(user_id, str) or not user_id.strip()):
            return False, "user_identity_missing"
        timestamp = self._clock() if now is None else now
        cooldown = profile.get("cooldown_seconds", 0)
        limit = profile.get("rate_limit_per_minute", 1)
        if (isinstance(timestamp, bool) or not isinstance(timestamp, (int, float))
                or isinstance(cooldown, bool) or not isinstance(cooldown, int) or cooldown < 0
                or isinstance(per_user, bool) or not isinstance(per_user, int) or per_user < 0
                or isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 120):
            return False, "invalid_policy"
        with self._lock:
            last = self._profile_last.get(profile_key)
            if last is not None and timestamp - last < cooldown:
                return False, "cooldown"
            if per_user:
                user_key = (profile_key, user_id.strip()[:256])
                user_last = self._user_last.get(user_key)
                if user_last is not None and timestamp - user_last < per_user:
                    return False, "per_user_cooldown"
            events = self._profile_events.setdefault(profile_key, deque())
            while events and timestamp - events[0] >= 60:
                events.popleft()
            if len(events) >= limit:
                return False, "rate_limit"
            # Bound memory before committing the accepted event.
            if profile_key not in self._profile_last and len(self._profile_last) >= self._max_profiles:
                oldest = next(iter(self._profile_last))
                self._profile_last.pop(oldest, None)
                self._profile_events.pop(oldest, None)
                for key in [key for key in self._user_last if key[0] == oldest]:
                    self._user_last.pop(key, None)
            if per_user and len(self._user_last) >= self._max_users:
                self._user_last.pop(next(iter(self._user_last)))
            self._profile_last[profile_key] = timestamp
            if per_user:
                self._user_last[(profile_key, user_id.strip()[:256])] = timestamp
            events.append(timestamp)
            return True, "accepted"
