"""Fail-closed orchestration for provider-neutral native command/redeem dispatch.

Provider adapters supply verified delivery identity and normalized context.
The runtime owns output transport and final side-effect authorization; this
service validates, queues, gates and prepares retry-stable event-scoped values.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
import threading
import time
from datetime import datetime
from typing import Any, Callable

from command_redeem_profiles import EventRollStore, validate_profile
from command_redeem_catalog import resolve_discovered_command_profile
from command_redeem_dispatch import build_command_context
from command_redeem_queue import BoundedDispatchQueue, DispatchEnvelope
from command_redeem_runtime import DispatchGate
from command_redeem_history import CommandRedeemHistoryStore
from command_redeem_dedupe import DedupeCapacityError, DurableDispatchDedupeStore
from provider_contracts import DeliveryResult

MAX_COMMAND_REDEEM_PROFILES = 2000


def normalize_twitch_command_prefix(value: Any) -> str:
    """Return one prefix accepted by both Twitch command admission and chat suppression."""
    if (type(value) is not str or not 1 <= len(value) <= 8
            or any(not 33 <= ord(char) <= 126 or char.isalnum()
                   for char in value)):
        return "!"
    return value

def _valid_twitch_reward_id(value: Any) -> bool:
    """Accept Twitch UUID reward IDs and pre-UUID numeric local IDs."""
    return type(value) is str and (
        re.fullmatch(r"[0-9]{1,64}", value) is not None
        or re.fullmatch(
            r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[1-8][0-9a-fA-F]{3}-[89abAB][0-9a-fA-F]{3}-[0-9a-fA-F]{12}",
            value,
        ) is not None
    )


def _valid_delivery_identity(value: Any) -> bool:
    """Accept only canonical, bounded UTF-8 provider delivery identities."""
    if (type(value) is not str or not value or value != value.strip()):
        return False
    try:
        encoded = value.encode("utf-8", errors="strict")
    except UnicodeEncodeError:
        return False
    return (
        len(encoded) <= 256
        and not any(
            ord(char) < 32 or ord(char) == 127
            or 0xD800 <= ord(char) <= 0xDFFF
            for char in value
        )
    )




def _valid_rfc3339_timestamp(value: Any) -> bool:
    """Accept only the RFC3339 timestamp shape emitted by Twitch EventSub."""
    if type(value) is not str or len(value) > 64 or not re.fullmatch(
        r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}"
        r"(?:\.[0-9]+)?(?:Z|[+-](?:[01][0-9]|2[0-3]):[0-5][0-9])",
        value,
    ):
        return False
    try:
        parsed = datetime.fromisoformat(
            value[:-1] + "+00:00" if value.endswith("Z") else value
        )
    except ValueError:
        return False
    return parsed.tzinfo is not None and parsed.utcoffset() is not None


def _normalize_untrusted_input(value: str) -> str:
    """Bound and redact links/contact details before text reaches prompts/history."""
    value = " ".join(value.strip().split())
    value = re.sub(r"https?://\S+|www\.\S+", "[link]", value, flags=re.IGNORECASE)
    value = re.sub(r"(?<![@\w.-])(?:[A-Za-z0-9-]+\.)+[A-Za-z]{2,}(?:/[^\s<>.,;:!?)]*)?", "[link]", value)
    return re.sub(r"\b[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}\b", "[email]", value)


def dispatch_persistence_warnings(diagnostics: Any) -> list[str]:
    """Return stable, non-sensitive readiness warnings for dispatch persistence."""
    if not isinstance(diagnostics, dict):
        return ["dispatch_diagnostics_unavailable"]
    warnings = []
    history = diagnostics.get("history_status")
    if history == "degraded":
        warnings.append("dispatch_history_degraded")
    elif type(history) is not str or history not in {"enabled", "disabled"}:
        warnings.append("dispatch_history_unavailable")
    dedupe = diagnostics.get("dedupe_status")
    if dedupe == "degraded":
        warnings.append("dispatch_dedupe_degraded")
    elif dedupe != "healthy":
        warnings.append("dispatch_dedupe_unavailable")
    if "dedupe_retained" in diagnostics or "dedupe_retention_limit" in diagnostics:
        retained = diagnostics.get("dedupe_retained")
        limit = diagnostics.get("dedupe_retention_limit")
        if (type(retained) is not int or retained < 0
                or type(limit) is not int or limit < 1 or retained > limit):
            warnings.append("dispatch_dedupe_metrics_unavailable")
        elif retained >= limit:
            # At capacity the bounded store must evict old claims on the next
            # admission. Surface the replay-risk boundary before it is crossed.
            warnings.append("dispatch_dedupe_retention_exhausted")
    return warnings


def dispatch_queue_warnings(diagnostics: Any) -> list[str]:
    """Explain queue pressure using only bounded aggregate counters."""
    if not isinstance(diagnostics, dict):
        return ["dispatch_queue_metrics_unavailable"]
    depth = diagnostics.get("queue_depth")
    capacity = diagnostics.get("queue_capacity")
    dropped = diagnostics.get("queue_dropped")
    valid_count = lambda value: type(value) is int and value >= 0
    if not all(valid_count(value) for value in (depth, capacity, dropped)) or capacity < 1 or depth > capacity:
        return ["dispatch_queue_metrics_unavailable"]
    warnings = []
    if dropped:
        warnings.append("dispatch_queue_events_dropped")
    if depth * 100 >= capacity * 80:
        warnings.append("dispatch_queue_near_capacity")
    return warnings


def dispatch_worker_warnings(diagnostics: Any) -> list[str]:
    """Surface degraded worker health without exposing exception messages."""
    if not isinstance(diagnostics, dict):
        return ["dispatch_worker_metrics_unavailable"]
    health = diagnostics.get("worker_health")
    errors = diagnostics.get("worker_error_count")
    if type(health) is not str or health not in {"healthy", "degraded"} or type(errors) is not int or errors < 0:
        return ["dispatch_worker_metrics_unavailable"]
    warnings = []
    if health == "degraded":
        warnings.append("dispatch_worker_health_degraded")
    if errors:
        warnings.append("dispatch_worker_errors_observed")
    # Full diagnostics snapshots also expose lifecycle/backlog state. Keep
    # compatibility with older/minimal snapshots, but validate the pair when
    # either field is supplied so a stopped consumer cannot hide queued work.
    if "worker_status" in diagnostics or "queue_depth" in diagnostics:
        status = diagnostics.get("worker_status")
        depth = diagnostics.get("queue_depth")
        if type(status) is not str or status not in {"running", "stopping", "stopped"} or type(depth) is not int or depth < 0:
            return ["dispatch_worker_metrics_unavailable"]
        if status == "stopped" and depth:
            warnings.append("dispatch_workers_stopped_with_pending_events")
    return warnings


class NativeDispatchService:
    def __init__(self, *, queue_size: int = 128, dedupe_entries: int = 5000,
                 gate: DispatchGate | None = None,
                 roll_store: EventRollStore | None = None,
                 history_store: CommandRedeemHistoryStore | None = None,
                 dedupe_store: DurableDispatchDedupeStore | None = None):
        self.queue = BoundedDispatchQueue(maxsize=queue_size, dedupe_entries=dedupe_entries)
        self.gate = gate or DispatchGate()
        # RNG is opt-in and must use the persistent event-roll store. A profile
        # with configured sources fails closed if the caller did not provide it.
        self.roll_store = roll_store
        self.history_store = history_store
        self.dedupe_store = dedupe_store
        self._history_error = False
        # Serialize optional history writes with their health-state updates so
        # an older slow success cannot erase a newer concurrent failure.
        self._history_status_lock = threading.RLock()
        self._dedupe_error = False
        # Serialize store operations with health-state updates. Without this,
        # one worker's successful claim can erase another worker's failure.
        self._dedupe_status_lock = threading.RLock()
        self._worker_lock = threading.RLock()
        self._workers: list[threading.Thread] = []
        self._worker_stop = threading.Event()
        self._worker_draining = False
        self._worker_handler: Callable[[DispatchEnvelope], Any] | None = None
        self._worker_permission_resolver: Callable[[str, dict[str, Any]], bool] | None = None
        self._diagnostic_lock = threading.RLock()
        self._profile_diagnostics: dict[str, dict[str, Any]] = {}
        # One-shot operator recovery grants are held only in memory and only
        # for deliveries proven to have failed before the handler boundary.
        self._safe_retry_grants: dict[str, tuple[str, str, float, dict[str, Any], dict[str, Any], str]] = {}
        self._safe_retry_inflight: set[str] = set()
        self._safe_retry_expired_count = 0
        self._safe_retry_evicted_count = 0
        self._worker_error_count = 0
        self._worker_last_error_type: str | None = None
        self._worker_last_error_at: float | None = None
        self._worker_last_success_at: float | None = None
        self._worker_health_degraded = False
        # A successful event cannot mask a consumer that exited unexpectedly;
        # clear this latch only when an operator starts a replacement pool.
        self._worker_failure_latched = False

    def _record_diagnostic(self, profile: Any, outcome: str, *, retry_after_seconds: float | None = None) -> None:
        """Keep bounded, privacy-safe per-profile operational counters in memory."""
        # This is an observability boundary: malformed caller data must never
        # turn a completed/failed dispatch into a worker exception. Require
        # plain JSON-like values before hashing, comparing or concatenating.
        if type(profile) is not dict:
            return
        if retry_after_seconds is not None:
            invalid_retry_after = (
                isinstance(retry_after_seconds, bool)
                or type(retry_after_seconds) not in {int, float}
                or retry_after_seconds < 0
                or retry_after_seconds > 86400
                or (type(retry_after_seconds) is float
                    and not math.isfinite(retry_after_seconds))
            )
            if invalid_retry_after:
                retry_after_seconds = None
        kind, profile_id = profile.get("kind"), profile.get("id")
        if (type(kind) is not str or kind not in {"command", "redeem"}
                or type(profile_id) is not str or not 1 <= len(profile_id) <= 200
                or profile_id != profile_id.strip()
                or any(ord(character) < 32 or ord(character) == 127
                       or 0xD800 <= ord(character) <= 0xDFFF
                       for character in profile_id)
                or type(outcome) is not str or not 1 <= len(outcome) <= 80):
            return
        key = kind + ":" + profile_id
        with self._diagnostic_lock:
            item = self._profile_diagnostics.setdefault(key, {
                "kind": kind, "profile_id": profile_id, "admitted": 0,
                "dispatched": 0, "output_blocked": 0,
                "suppressed": 0, "failed": 0,
                "last_outcome": "never", "last_seen_at": None,
                "last_provider_retry_after_seconds": None,
            })
            if len(self._profile_diagnostics) > 2000:
                # The newly inserted entry has no timestamp until below, so
                # exclude it from eviction candidates. Otherwise it sorts as
                # the oldest (None -> 0) and the map can grow without bound.
                candidates = (candidate for candidate in self._profile_diagnostics
                              if candidate != key)
                oldest = min(candidates,
                             key=lambda candidate: self._profile_diagnostics[candidate]["last_seen_at"] or 0)
                self._profile_diagnostics.pop(oldest, None)
            if outcome == "admitted":
                item["admitted"] += 1
            elif outcome == "dispatched_to_handler":
                item["dispatched"] += 1
            elif outcome == "output_blocked":
                item["output_blocked"] += 1
            elif outcome in {"handler_failed", "rng_failed", "rng_unavailable", "reservation_lost", "durable_dedupe_release_failed", "queue_dedupe_release_failed", "dispatch_internal_error"}:
                item["failed"] += 1
            else:
                item["suppressed"] += 1
            item["last_outcome"] = outcome
            retry_after = None
            if outcome == "output_blocked" and type(retry_after_seconds) in (int, float):
                try:
                    candidate = float(retry_after_seconds)
                    if math.isfinite(candidate) and candidate >= 0:
                        retry_after = min(candidate, 3600.0)
                except (OverflowError, ValueError):
                    retry_after = None
            item["last_provider_retry_after_seconds"] = retry_after
            guidance = {
                "output_blocked": "The response was not confirmed delivered. Check the configured output destination, provider connection and transport status before retrying.",
                "handler_failed": "Delivery may have produced an external side effect. Check provider chat/history before manually retrying to avoid duplicates.",
                "rng_failed": "Persistent random-value storage failed before delivery. Check storage availability, then allow the provider to retry.",
                "rng_unavailable": "This profile requires persistent random values but no roll store is available. Configure the roll store before retrying.",
                "reservation_lost": "The cooldown/rate-limit reservation could not be committed after handler execution. Review delivery history before retrying.",
                "durable_dedupe_release_failed": "The durable duplicate-suppression claim could not be released. Check dedupe storage health; automatic retry is intentionally blocked.",
                "queue_dedupe_release_failed": "The in-memory duplicate-suppression claim could not be released after a pre-delivery failure. Automatic retry is blocked; review recovery before replay.",
                "dispatch_internal_error": "An internal dispatch step failed before its outcome could be classified. The delivery remains suppressed because the side-effect boundary is uncertain; inspect worker diagnostics before retrying.",
            }
            item["last_outcome_guidance"] = guidance.get(
                outcome, "Review the last outcome and current profile/provider readiness."
            )
            # Only failures known to occur before the external side-effect
            # boundary are marked retry-safe. Ambiguous delivery outcomes must
            # be reviewed against provider history to avoid duplicate output.
            item["retry_safety"] = (
                "safe_after_repair" if outcome in {"rng_failed", "rng_unavailable"}
                else "manual_review" if outcome in {
                    "output_blocked", "handler_failed", "reservation_lost",
                    "durable_dedupe_release_failed", "queue_dedupe_release_failed", "dispatch_internal_error",
                } else "not_applicable"
            )
            item["last_seen_at"] = time.time()

    def retry_safe_delivery(self, provider_event_id: str, raw_profile: Any = None,
                            context: Any = None) -> tuple[bool, str]:
        """Re-admit one delivery after a confirmed pre-handler failure."""
        if not _valid_delivery_identity(provider_event_id):
            return False, "delivery_identity_missing"
        event_id = provider_event_id.strip()
        now = time.monotonic()
        with self._diagnostic_lock:
            if event_id in self._safe_retry_inflight:
                return False, "safe_retry_in_progress"
            for expired_id in [
                key for key, grant in self._safe_retry_grants.items()
                if grant[2] <= now and key not in self._safe_retry_inflight
            ]:
                self._safe_retry_grants.pop(expired_id, None)
                self._safe_retry_expired_count += 1
            grant = self._safe_retry_grants.get(event_id)
            if grant is None:
                return False, "safe_retry_not_authorized"
            self._safe_retry_inflight.add(event_id)
            retained_profile, retained_context = grant[3], grant[4]
        try:
            if raw_profile is None:
                raw_profile = retained_profile
            # Recovery may use an updated profile with the same stable identity
            # after repairing configuration, but it must replay the original
            # event payload. Never let a caller replace viewer/reward data while
            # reusing the one-shot grant for a previously admitted delivery.
            if context is not None and (type(context) is not dict or context != retained_context):
                return False, "safe_retry_context_mismatch"
            context = retained_context
            try:
                profile = validate_profile(raw_profile)
            except (TypeError, ValueError):
                return False, "invalid_profile"
            if (profile.get("kind") != grant[0]
                    or str(profile.get("id", "")).casefold() != grant[1].casefold()):
                return False, "safe_retry_profile_mismatch"
            if not isinstance(context, dict):
                return False, "safe_retry_payload_unavailable"
            if profile.get("random_values") and self.roll_store is None:
                return False, "rng_unavailable"
            accepted, reason = self.submit(event_id, profile, context)
            if accepted or reason in {"duplicate", "invalid_profile", "event_profile_kind_mismatch",
                                      "invalid_context", "context_too_large"}:
                with self._diagnostic_lock:
                    self._safe_retry_grants.pop(event_id, None)
            return accepted, reason
        finally:
            with self._diagnostic_lock:
                self._safe_retry_inflight.discard(event_id)

    def safe_retry_candidate(self, event_id: str) -> dict[str, Any] | None:
        """Look up one retry grant by exact event ID, independent of list limits."""
        if not _valid_delivery_identity(event_id):
            raise ValueError("A valid provider event id is required.")
        now = time.monotonic()
        with self._diagnostic_lock:
            grant = self._safe_retry_grants.get(event_id)
            if grant is None:
                return None
            if grant[2] <= now and event_id not in self._safe_retry_inflight:
                self._safe_retry_grants.pop(event_id, None)
                self._safe_retry_expired_count += 1
                return None
            profile = grant[3]
            if not isinstance(profile, dict):
                return None
            return {
                "provider_event_id": event_id,
                "event_fingerprint": hashlib.sha256(event_id.encode("utf-8")).hexdigest()[:24],
                "kind": grant[0],
                "profile_id": grant[1],
                "display_name": str(profile.get("display_name", ""))[:100],
                "expires_in_seconds": max(0, min(600, int(grant[2] - now))),
                "in_progress": event_id in self._safe_retry_inflight,
                "reason": (grant[5] if len(grant) > 5 and grant[5] in {"rng_failed", "rng_unavailable"} else "pre_delivery_failure"),
            }

    def safe_retry_candidates(self, *, limit: int = 100) -> list[dict[str, Any]]:
        """Return bounded operator-visible metadata for currently safe retries."""
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 100:
            raise ValueError("limit must be between 1 and 100.")
        now = time.monotonic()
        candidates: list[dict[str, Any]] = []
        with self._diagnostic_lock:
            for event_id, grant in list(self._safe_retry_grants.items()):
                if grant[2] <= now and event_id not in self._safe_retry_inflight:
                    self._safe_retry_grants.pop(event_id, None)
                    self._safe_retry_expired_count += 1
                    continue
                profile = grant[3]
                if not isinstance(profile, dict):
                    continue
                candidates.append({
                    "provider_event_id": event_id,
                    "event_fingerprint": hashlib.sha256(event_id.encode("utf-8")).hexdigest()[:24],
                    "kind": grant[0],
                    "profile_id": grant[1],
                    "display_name": str(profile.get("display_name", ""))[:100],
                    "expires_in_seconds": max(0, min(600, int(grant[2] - now))),
                    "in_progress": event_id in self._safe_retry_inflight,
                    "reason": (grant[5] if len(grant) > 5 and grant[5] in {"rng_failed", "rng_unavailable"} else "pre_delivery_failure"),
                })
            candidates.sort(key=lambda item: item["expires_in_seconds"])
            return candidates[:limit]

    def diagnostics_snapshot(self) -> dict[str, Any]:
        """Return bounded counters and persistence health without event identities."""
        dedupe_snapshot = None
        dedupe_status = "disabled"
        if self.dedupe_store is not None:
            with self._dedupe_status_lock:
                try:
                    dedupe_snapshot = self.dedupe_store.snapshot()
                    if type(dedupe_snapshot) is not dict:
                        raise ValueError("Invalid durable dedupe snapshot.")
                    revision = dedupe_snapshot.get("revision")
                    retained = dedupe_snapshot.get("retained")
                    retention_limit = dedupe_snapshot.get("retention_limit")
                    valid_counter = lambda value: (
                        type(value) is int and value >= 0
                    )
                    if (not valid_counter(revision)
                            or not valid_counter(retained)
                            or type(retention_limit) is not int
                            or retention_limit < 1 or retained > retention_limit):
                        raise ValueError("Invalid durable dedupe snapshot.")
                    dedupe_status = "degraded" if self._dedupe_error else "healthy"
                    # A valid read verifies the store is accessible again.
                    # Keep this snapshot degraded if any operation failed since
                    # the previous health check; clear the latch for the next one.
                    self._dedupe_error = False
                except Exception:
                    self._dedupe_error = True
                    dedupe_status = "degraded"
        # Capture lifecycle state under its owning lock before taking the
        # diagnostics lock. Never nest these locks: worker paths may update
        # diagnostics after releasing the lifecycle lock.
        with self._worker_lock:
            worker_count = sum(worker.is_alive() for worker in self._workers)
            worker_draining = self._worker_draining
        with self._history_status_lock:
            history_status = ("degraded" if self._history_error else
                              "enabled" if self.history_store else "disabled")
        with self._diagnostic_lock:
            retry_now = time.monotonic()
            expired_retry_ids = [
                key for key, grant in self._safe_retry_grants.items()
                if grant[2] <= retry_now and key not in self._safe_retry_inflight
            ]
            for expired_id in expired_retry_ids:
                self._safe_retry_grants.pop(expired_id, None)
                self._safe_retry_expired_count += 1
            retry_expiries = [grant[2] - retry_now for grant in self._safe_retry_grants.values()]
            items = sorted(self._profile_diagnostics.values(),
                           key=lambda item: (item["kind"], item["profile_id"]))
            result = {"profiles": [dict(item) for item in items[:2000]],
                      "tracked_profiles": len(items),
                      "queue_depth": self.queue.size,
                      "queue_capacity": self.queue.capacity,
                      "queue_dropped": self.queue.dropped,
                      "worker_count": worker_count,
                      "worker_status": ("stopping" if worker_draining else
                                        "running" if worker_count else "stopped"),
                      "worker_error_count": self._worker_error_count,
                      "worker_health": "degraded" if self._worker_health_degraded else "healthy",
                      "worker_last_success_at": self._worker_last_success_at,
                      "worker_last_error_type": self._worker_last_error_type,
                      "worker_last_error_at": self._worker_last_error_at,
                      "safe_retry_grants": len(retry_expiries),
                      "safe_retry_expiring_within_60s": sum(1 for remaining in retry_expiries if remaining <= 60),
                      "safe_retry_next_expiry_seconds": (round(min(retry_expiries), 1) if retry_expiries else None),
                      "safe_retry_expired_total": self._safe_retry_expired_count,
                      "safe_retry_evicted_total": self._safe_retry_evicted_count,
                      "history_status": history_status,
                      "dedupe_status": dedupe_status}
            if isinstance(dedupe_snapshot, dict):
                for key in ("revision", "retained", "retention_limit"):
                    value = dedupe_snapshot.get(key)
                    if isinstance(value, int) and not isinstance(value, bool) and value >= 0:
                        result["dedupe_" + key] = value
            return result

    @property
    def worker_count(self) -> int:
        with self._worker_lock:
            return sum(worker.is_alive() for worker in self._workers)

    def wait_for_capacity(self, *, timeout: float = 0.25) -> bool:
        """Wait for one dispatch slot without holding the worker lifecycle lock."""
        return self.queue.wait_for_capacity(timeout=timeout)

    @property
    def worker_shutdown_pending(self) -> bool:
        """Whether a prior worker generation or its admitted backlog still owns dispatch."""
        with self._worker_lock:
            return (
                self._worker_draining
                or any(worker.is_alive() for worker in self._workers)
                or self.queue.size > 0
            )

    @property
    def worker_generation_shutdown_pending(self) -> bool:
        """Whether a prior consumer generation still needs explicit finalization."""
        with self._worker_lock:
            return self._worker_draining or any(
                worker.is_alive() for worker in self._workers
            )

    def start_workers(self, handler: Callable[[DispatchEnvelope], Any], *,
                      workers: int = 1,
                      permission_resolver: Callable[[str, dict[str, Any]], bool] | None = None) -> int:
        """Start bounded daemon consumers; event admission remains non-blocking."""
        if not callable(handler):
            raise ValueError("handler must be callable.")
        if isinstance(workers, bool) or not isinstance(workers, int) or not 1 <= workers <= 16:
            raise ValueError("workers must be between 1 and 16.")
        with self._worker_lock:
            if self._worker_draining or any(worker.is_alive() for worker in self._workers):
                # A timed-out shutdown retains lifecycle ownership even if its
                # consumers exit immediately afterward. Require stop_workers()
                # to finalize that generation before a new one can be started.
                raise RuntimeError("Command/redeem workers are already running or stopping.")
            self._worker_stop.clear()
            self._worker_draining = False
            self._worker_handler = handler
            self._worker_permission_resolver = permission_resolver
            try:
                self._workers = [
                    threading.Thread(
                        target=self._worker_loop,
                        name=f"command-redeem-dispatch-{index + 1}",
                        daemon=True,
                    )
                    for index in range(workers)
                ]
            except BaseException:
                # Construction is a separate failure point from Thread.start().
                # No consumer has been launched yet, so restore a fully stopped
                # service and release handler references before propagating.
                self._workers = []
                self._worker_stop.set()
                self._worker_draining = False
                self._worker_handler = None
                self._worker_permission_resolver = None
                raise
            starting_workers = list(self._workers)
            # A newly requested pool is the explicit recovery action. Reset
            # before launching threads so an immediate fatal exit cannot be
            # overwritten by the startup caller after Thread.start() returns.
            with self._diagnostic_lock:
                self._worker_failure_latched = False
                self._worker_health_degraded = False
            try:
                for worker in starting_workers:
                    worker.start()
            except BaseException as exc:
                # A partial startup must not leave an orphan consumer running
                # beside a runtime whose startup transaction is being rolled
                # back. Publish stop while holding the lock, then join outside
                # it because worker entry acquires the same lock.
                self._worker_draining = True
                self._worker_stop.set()
                started_workers = [item for item in starting_workers if item.is_alive()]
                # Starting a replacement generation cleared the previous
                # health latch. A partial launch is itself a worker-pool
                # failure, even when rollback successfully stops every thread.
                with self._diagnostic_lock:
                    self._worker_error_count += 1
                    self._worker_last_error_type = type(exc).__name__[:80]
                    self._worker_last_error_at = time.time()
                    self._worker_failure_latched = True
                    self._worker_health_degraded = True
                startup_failure = exc
            else:
                return len(starting_workers)

        deadline = time.monotonic() + 1.0
        for worker in started_workers:
            worker.join(max(0.0, deadline - time.monotonic()))
        with self._worker_lock:
            self._workers = [worker for worker in started_workers if worker.is_alive()]
            if not self._workers:
                self._worker_draining = False
                self._worker_handler = None
                self._worker_permission_resolver = None
        raise startup_failure.with_traceback(startup_failure.__traceback__)

    def _worker_loop(self) -> None:
        try:
            while True:
                with self._worker_lock:
                    stopping = self._worker_stop.is_set()
                    handler = self._worker_handler
                    resolver = self._worker_permission_resolver
                if stopping and self.queue.size == 0:
                    return
                if handler is None:
                    return
                try:
                    self.run_one(handler, permission_resolver=resolver, timeout=0.1)
                except Exception as exc:
                    # A consumer must not take down its siblings for ordinary
                    # dispatch failures. Keep only bounded error metadata.
                    with self._diagnostic_lock:
                        self._worker_error_count += 1
                        self._worker_last_error_type = type(exc).__name__[:80]
                        self._worker_last_error_at = time.time()
                        self._worker_health_degraded = True
                    continue
        except BaseException as exc:
            # Process-control exceptions intentionally terminate this worker.
            # Publish the lost-consumer state so diagnostics cannot report a
            # healthy pool while admitted events are left without capacity.
            with self._diagnostic_lock:
                self._worker_error_count += 1
                self._worker_last_error_type = type(exc).__name__[:80]
                self._worker_last_error_at = time.time()
                self._worker_failure_latched = True
                self._worker_health_degraded = True
            raise

    def stop_workers(self, *, timeout: float = 5.0) -> bool:
        """Stop consumers after draining admitted work; False means timeout."""
        if (isinstance(timeout, bool) or not isinstance(timeout, (int, float))
                or timeout < 0 or (isinstance(timeout, float) and not math.isfinite(timeout))):
            raise ValueError("timeout must be a finite non-negative number.")
        # threading.join() rejects values above TIMEOUT_MAX on some platforms.
        # Clamp very large finite integers/floats to the platform limit.
        timeout = min(timeout, threading.TIMEOUT_MAX)
        with self._worker_lock:
            workers = list(self._workers)
            if not workers:
                # Events may be admitted before consumers are started. Do not
                # report a successful drain while those items remain queued.
                return self.queue.size == 0
            self._worker_draining = True
            self._worker_stop.set()
        deadline = time.monotonic() + float(timeout)
        current_thread = threading.current_thread()
        for worker in workers:
            # A dispatch handler may request shutdown from inside its own
            # consumer. Python forbids joining the current thread; signal the
            # drain and let this consumer exit after the handler returns.
            if worker is current_thread:
                continue
            worker.join(max(0.0, deadline - time.monotonic()))
        threads_stopped = all(not worker.is_alive() for worker in workers)
        with self._worker_lock:
            self._workers = [worker for worker in workers if worker.is_alive()]
            if threads_stopped:
                self._worker_draining = False
                self._worker_handler = None
                self._worker_permission_resolver = None
        # A dead consumer generation is not a successful drain if it left
        # admitted work behind. Keep the queue visible to the caller so startup
        # can explicitly create a replacement generation without losing events.
        return threads_stopped and self.queue.size == 0

    def submit(self, provider_event_id: str, raw_profile: Any,
               context: Any) -> tuple[bool, str]:
        # Serialize admission against graceful shutdown. Once draining begins,
        # no late event may be queued after the final worker observes an empty queue.
        with self._worker_lock:
            if self._worker_draining:
                return False, "workers_stopping"
            return self._submit_locked(provider_event_id, raw_profile, context)

    def _release_durable_claim(self, provider_event_id: str) -> bool:
        """Release a pre-handler claim, retrying one ambiguous/transient failure."""
        if self.dedupe_store is None:
            return True
        with self._dedupe_status_lock:
            released = False
            operation_failed = False
            for _attempt in range(2):
                try:
                    released = self.dedupe_store.release(provider_event_id) is True
                except BaseException:
                    # A storage adapter may raise after its atomic update has
                    # committed. Treat that as ambiguous and retry the
                    # idempotent release rather than leaking the claim.
                    released = False
                if not released:
                    operation_failed = True
                if released:
                    break
            # A successful retry restores delivery safety, but it does not
            # erase evidence that durable storage briefly failed. Keep the
            # health latch set until diagnostics verifies the store snapshot.
            if operation_failed:
                self._dedupe_error = True
            return released

    def _submit_locked(self, provider_event_id: str, raw_profile: Any,
               context: Any) -> tuple[bool, str]:
        if not _valid_delivery_identity(provider_event_id):
            return False, "delivery_identity_missing"
        if type(raw_profile) is not dict:
            return False, "invalid_profile"
        try:
            profile = validate_profile(raw_profile)
        except (TypeError, ValueError):
            return False, "invalid_profile"
        # Enabled state is an execution gate, not merely a dashboard hint.
        # Enforce it at the final admission boundary so every provider path
        # (including direct/native callers) fails closed consistently.
        if profile["enabled"] is not True:
            return False, "profile_disabled"
        if type(context) is not dict:
            return False, "invalid_context"
        if context.get("kind") != profile["kind"]:
            return False, "event_profile_kind_mismatch"
        try:
            encoded = json.dumps(context, ensure_ascii=False, allow_nan=False)
            encoded_size = len(encoded.encode("utf-8", errors="strict"))
        except (TypeError, ValueError, UnicodeEncodeError, RecursionError):
            return False, "invalid_context"
        if encoded_size > 16 * 1024:
            return False, "context_too_large"
        # Freeze the validated JSON payload before durable claim and queue
        # admission. This prevents caller-owned nested mappings/lists from
        # changing between validation and the queue's later deepcopy, and
        # ensures workers receive only the exact JSON data that was measured.
        try:
            context = json.loads(encoded)
        except (TypeError, ValueError, RecursionError):
            return False, "invalid_context"
        # Persist the provider delivery claim before queue admission and,
        # critically, before any worker can invoke a handler. If durable state
        # is corrupt or unavailable, fail closed rather than risk replay.
        claimed = False
        if self.dedupe_store is not None:
            with self._dedupe_status_lock:
                try:
                    claimed = self.dedupe_store.claim(provider_event_id)
                except DedupeCapacityError:
                    # Capacity exhaustion is explicit backpressure, not store
                    # corruption. Preserve existing replay protection.
                    return False, "durable_dedupe_capacity_exhausted"
                except BaseException:
                    # claim() can fail after its atomic rename (for example,
                    # directory fsync failure). No queue admission or handler
                    # side effect has happened yet, so reconcile the ambiguous
                    # claim by releasing it. If storage remains unavailable,
                    # _release_durable_claim() fails closed and leaves the
                    # retained claim in place.
                    self._dedupe_error = True
                    self._release_durable_claim(provider_event_id)
                    return False, "durable_dedupe_unavailable"
                if not claimed:
                    return False, "duplicate"
        accepted, reason = self.queue.submit(provider_event_id, profile, context)
        if not accepted and reason == "invalid_envelope":
            reason = "invalid_context"
        if not accepted and claimed:
            released = self._release_durable_claim(provider_event_id)
            if not released:
                # A retained claim is safer than admitting a potentially
                # duplicate delivery; report degraded persistence explicitly.
                return False, "durable_dedupe_release_failed"
        outcome = "admitted" if accepted else (reason if reason in {"queue_full", "duplicate", "invalid_profile"} else "suppressed")
        self._record_diagnostic(profile, outcome)
        if self.history_store is not None:
            with self._history_status_lock:
                try:
                    self.history_store.append(profile, provider_event_id, outcome)
                    self._history_error = False
                except Exception:
                    # History is an optional post-admission adapter. Ordinary
                    # persistence failures must not change the authoritative
                    # queue-admission result. Process-control exceptions are
                    # deliberately allowed to propagate after admission.
                    self._history_error = True
        return accepted, reason

    def submit_command_event(self, provider_delivery_id: str, raw_event: Any,
                            command_catalog: Any, profiles: Any) -> tuple[bool, str]:
        """Resolve a validated command event and enqueue its native profile.

        The delivery identity must come from the provider transport. The
        Streamer.bot command resource ID is deliberately not substituted for
        a delivery ID; callers without a documented delivery identity fail
        closed rather than inventing deduplication semantics.
        """
        if not _valid_delivery_identity(provider_delivery_id):
            return False, "delivery_identity_missing"
        if type(profiles) is not list or len(profiles) > MAX_COMMAND_REDEEM_PROFILES:
            return False, "invalid_profiles"
        try:
            profile = resolve_discovered_command_profile(
                raw_event, command_catalog, profiles
            )
            if profile is None:
                return False, "unmatched_or_ambiguous"
            context = build_command_context(raw_event)
            context["provider_delivery_id"] = provider_delivery_id.strip()
            context["profile_id"] = profile.get("id", "")
        except (TypeError, ValueError):
            return False, "malformed_event_or_catalog"
        return self.submit(provider_delivery_id.strip(), profile, context)

    def submit_normalized_twitch_event(self, event: Any, profiles: Any, *,
                                        status_store: Any = None,
                                        command_prefix: str = "!",
                                        runtime_generation: int | None = None) -> tuple[bool, str]:
        """Route normalized Twitch chat/reward events into native dispatch.

        Chat/status use the EventSub delivery ID; reward execution is
        deduplicated separately by broadcaster-scoped redemption identity.
        """
        try:
            provider, platform = event.provider, event.platform
            event_type, channel_id = event.event_type, event.channel_id
            account_id, delivery_id, data = event.account_id, event.delivery_id, event.data
            normalized_actor_id = getattr(event, "actor_id", None)
        except (AttributeError, TypeError):
            return False, "invalid_normalized_event"
        if (provider != "twitch" or platform != "twitch"
                or type(event_type) is not str
                or type(channel_id) is not str
                or not re.fullmatch(r"[0-9]{1,64}", channel_id)
                or (account_id is not None and account_id != channel_id)
                or not _valid_delivery_identity(delivery_id)
                or type(data) is not dict):
            return False, "invalid_normalized_event"
        if (event_type in {"channel.chat.message", "channel.reward_redemption",
                           "channel.reward_redemption_update"}
                and account_id != channel_id):
            return False, "account_identity_mismatch"
        if event_type == "channel.chat.message":
            if data.get("broadcaster_user_id") != channel_id:
                return False, "broadcaster_identity_mismatch"
            payload_actor_id = data.get("user_id")
            if normalized_actor_id is not None and normalized_actor_id != payload_actor_id:
                return False, "actor_identity_mismatch"
            # EventSub chat messages always identify the chatter by login.
            # Keep the lower-level direct dispatch API backward-compatible,
            # but do not admit an incomplete normalized provider event whose
            # identity cannot be represented consistently in templates/history.
            chatter_login = data.get("user_login")
            if (type(chatter_login) is not str
                    or not re.fullmatch(r"[A-Za-z0-9_]{1,25}", chatter_login)):
                return False, "invalid_actor_login"
            message_id = data.get("message_id")
            if message_id is not None and not _valid_delivery_identity(message_id):
                return False, "invalid_message_identity"
            context = {
                "channel": channel_id, "user_id": data.get("user_id"),
                "message_id": message_id,
                "user": data.get("user_name", data.get("user", "")),
                "user_name": data.get("user_name", data.get("user", "")),
                "user_login": chatter_login,
                "roles": data.get("roles", []),
                "runtime_generation": runtime_generation,
            }
            return self.submit_twitch_chat_command_event(
                delivery_id, data.get("message"), context, profiles,
                command_prefix=command_prefix,
            )
        if event_type in {"channel.reward_redemption", "channel.reward_redemption_update"}:
            if data.get("broadcaster_user_id") != channel_id:
                return False, "broadcaster_identity_mismatch"
            payload_actor_id = data.get("user_id")
            if normalized_actor_id is not None and normalized_actor_id != payload_actor_id:
                return False, "actor_identity_mismatch"
            status = data.get("status")
            if event_type == "channel.reward_redemption" and status not in {"unfulfilled", "fulfilled"}:
                return False, "non_actionable_status_ignored"
            reward = data.get("reward")
            if type(reward) is not dict:
                return False, "invalid_reward"
            context = {
                "channel": channel_id,
                "provider_redemption_id": data.get("redemption_id"),
                "redeemer_user_id": data.get("user_id"),
                "user_id": data.get("user_id"),
                "redeemer_login": data.get("user_login", ""),
                "redeemer_display_name": data.get("user_name", ""),
                "user": data.get("user_name", ""),
                "input": data.get("user_input", ""),
                "redeemed_at": data.get("redeemed_at", ""),
                "runtime_generation": runtime_generation,
            }
            if event_type == "channel.reward_redemption":
                return self.submit_twitch_reward_event(delivery_id, reward, context, profiles)
            if status_store is None:
                return False, "redemption_status_storage_unavailable"
            context["status"] = data.get("status")
            context["updated_at"] = getattr(event, "occurred_at", "")
            return self.sync_twitch_reward_status(
                delivery_id, {"id": reward.get("id")}, context, status_store,
            )
        return False, "unsupported_event_type"

    def submit_twitch_chat_command_event(self, provider_delivery_id: str, message: Any,
                                          context: Any, profiles: Any, *,
                                          command_prefix: str = "!") -> tuple[bool, str]:
        """Resolve a native Twitch chat command by exact saved command label.

        Twitch EventSub message IDs are the delivery identity. Command resource
        IDs and message text are never promoted to delivery identity.
        """
        if not _valid_delivery_identity(provider_delivery_id):
            return False, "delivery_identity_missing"
        if (type(command_prefix) is not str or not 1 <= len(command_prefix) <= 8
                or any(not 33 <= ord(char) <= 126 or char.isalnum()
                       for char in command_prefix)):
            return False, "invalid_command_prefix"
        if (type(message) is not str or not message.strip() or len(message) > 500
                or any(ord(char) < 32 or ord(char) == 127
                       or 0xD800 <= ord(char) <= 0xDFFF for char in message)):
            return False, "invalid_message"
        if type(profiles) is not list or len(profiles) > MAX_COMMAND_REDEEM_PROFILES:
            return False, "invalid_profiles"
        parts = message.strip().split(None, 1)
        command = parts[0]
        if not command.startswith(command_prefix) or len(command) > 160:
            return False, "not_a_command"
        if type(context) is not dict:
            return False, "invalid_context"
        channel_id = context.get("channel")
        if type(channel_id) is not str or not re.fullmatch(r"[0-9]{1,64}", channel_id):
            return False, "account_identity_missing"
        # EventSub's verified chat actor is the identity used by permission
        # resolution and per-user cooldowns. Never admit a command with an
        # absent/malformed actor (which would otherwise share an empty key).
        actor_id = context.get("user_id")
        if type(actor_id) is not str or not re.fullmatch(r"[0-9]{1,32}", actor_id):
            return False, "actor_identity_missing"
        roles = context.get("roles", [])
        allowed_roles = {"broadcaster", "moderator", "vip", "subscriber", "founder"}
        if (type(roles) is not list or len(roles) > 16
                or any(type(role) is not str or role not in allowed_roles for role in roles)):
            return False, "invalid_actor_roles"
        # Project only the provider fields consumed by templates, permissions
        # and runtime fencing. Never let arbitrary provider metadata flow into
        # AI prompts, history or action handlers.
        display_name = context.get("user", "")
        if (type(display_name) is not str or len(display_name) > 120
                or any(ord(char) < 32 or ord(char) == 127
                       or 0xD800 <= ord(char) <= 0xDFFF for char in display_name)):
            return False, "invalid_actor_name"
        message_id = context.get("message_id")
        if message_id is not None and not _valid_delivery_identity(message_id):
            return False, "invalid_message_identity"
        user_login = context.get("user_login", "")
        if (type(user_login) is not str or len(user_login) > 25
                or (user_login and not re.fullmatch(r"[A-Za-z0-9_]{1,25}", user_login))):
            return False, "invalid_actor_login"
        runtime_generation = context.get("runtime_generation")
        if (runtime_generation is not None
                and (type(runtime_generation) is not int or not 0 <= runtime_generation <= 2_147_483_647)):
            return False, "invalid_runtime_generation"
        command_key = command[len(command_prefix):].casefold()
        if not re.fullmatch(r"[a-z0-9_-]{1,120}", command_key):
            return False, "invalid_command_name"
        canonical_id = f"twitch:{channel_id}:command:{command_key}"
        matches = [
            item for item in profiles
            if type(item) is dict
            and type(item.get("kind")) is str and item["kind"] == "command"
            and type(item.get("id")) is str and item["id"] == canonical_id
            and type(item.get("display_name")) is str
            and 1 <= len(item["display_name"]) <= 160
            and item["display_name"] == item["display_name"].strip()
            and not any(ord(char) < 32 or ord(char) == 127
                        or 0xD800 <= ord(char) <= 0xDFFF
                        for char in item["display_name"])
            and item["display_name"].casefold() == command.casefold()
        ]
        if len(matches) != 1:
            return False, "unmatched_or_ambiguous"
        if (type(matches[0].get("mode")) is not str
                or matches[0]["mode"] not in {"fixed_template", "ai_prompt", "built_in"}):
            return False, "unsupported_mode"
        normalized_roles = list(dict.fromkeys(roles))
        event_context = {
            "channel": channel_id,
            "broadcaster_user_id": channel_id,
            "actor_id": actor_id,
            "user_id": actor_id,
            "user": _normalize_untrusted_input(display_name),
            "user_name": _normalize_untrusted_input(display_name),
            "user_login": user_login.casefold(),
            "user_role": next((role for role in (
                "broadcaster", "moderator", "vip", "subscriber", "founder"
            ) if role in normalized_roles), "viewer"),
            "user_subscribed": "subscriber" in normalized_roles or "founder" in normalized_roles,
            "event_type": "channel.chat.message",
            "command_resource_id": canonical_id,
            "roles": normalized_roles,
        }
        if runtime_generation is not None:
            event_context["runtime_generation"] = runtime_generation
        event_context.update({
            "kind": "command",
            "command": command,
            "input": _normalize_untrusted_input(parts[1]) if len(parts) > 1 else "",
            "provider_delivery_id": provider_delivery_id.strip(),
        })
        if message_id is not None:
            event_context["message_id"] = message_id
        return self.submit(provider_delivery_id.strip(), matches[0], event_context)

    def submit_twitch_reward_event(self, provider_delivery_id: str, reward: Any,
                                   context: Any, profiles: Any) -> tuple[bool, str]:
        """Resolve a reward using its stable Twitch reward-definition ID."""
        if not _valid_delivery_identity(provider_delivery_id):
            return False, "delivery_identity_missing"
        if type(reward) is not dict:
            return False, "invalid_reward"
        reward_id = reward.get("id")
        # Twitch custom reward IDs are UUIDs, not numeric counters. Keep the
        # historical numeric form readable for existing local profiles while
        # accepting canonical UUIDs from the real Helix/EventSub API.
        if not _valid_twitch_reward_id(reward_id):
            return False, "reward_identity_missing"
        # This service is a domain boundary and must not rely solely on an
        # upstream adapter having validated the reward. Keep the reward fields
        # typed and bounded before they enter templates, AI context or history.
        reward_title = reward.get("title")
        reward_cost = reward.get("cost")
        if (type(reward_title) is not str or not reward_title.strip()
                or len(reward_title) > 300
                or any(ord(char) < 32 or ord(char) == 127
                       or 0xD800 <= ord(char) <= 0xDFFF for char in reward_title)):
            return False, "invalid_reward_title"
        if (type(reward_cost) is not int or not 1 <= reward_cost <= 2_147_483_647):
            return False, "invalid_reward_cost"
        if type(profiles) is not list or len(profiles) > MAX_COMMAND_REDEEM_PROFILES:
            return False, "invalid_profiles"
        if type(context) is not dict:
            return False, "invalid_context"
        channel_id = context.get("channel")
        if type(channel_id) is not str or not re.fullmatch(r"[0-9]{1,64}", channel_id):
            return False, "account_identity_missing"
        canonical_id = f"twitch:{channel_id}:redeem:{reward_id}"
        matches = [
            item for item in profiles
            if type(item) is dict
            and type(item.get("kind")) is str and item["kind"] == "redeem"
            and type(item.get("id")) is str and item["id"] == canonical_id
        ]
        if len(matches) != 1:
            return False, "unmatched_or_ambiguous"
        if (type(matches[0].get("mode")) is not str
                or matches[0]["mode"] not in {"fixed_template", "ai_prompt", "built_in"}):
            return False, "unsupported_mode"
        redemption_id = context.get("provider_redemption_id")
        # Preserve the provider's opaque redemption key exactly; it is also
        # the idempotency identity for this side effect.
        redemption_event_prefix = f"twitch:{channel_id}:redemption:"
        if (not _valid_delivery_identity(redemption_id)
                or len(redemption_event_prefix) + len(redemption_id) > 256):
            return False, "redemption_identity_missing"
        redeemer_id = context.get("redeemer_user_id", context.get("user_id"))
        if type(redeemer_id) is not str or not re.fullmatch(r"[0-9]{1,32}", redeemer_id):
            return False, "redeemer_identity_missing"
        context_user_id = context.get("user_id")
        if context_user_id is not None and context_user_id != redeemer_id:
            return False, "redeemer_identity_mismatch"

        redeemed_at = context.get("redeemed_at", "")
        redeemer_login = context.get("redeemer_login", "")
        redeemer_name = context.get("redeemer_display_name", context.get("user", ""))
        user_input = context.get("input", "")
        for value, maximum, error in (
            (redeemed_at, 64, "invalid_redemption_timestamp"),
            (redeemer_login, 64, "invalid_redeemer_identity"),
            (redeemer_name, 120, "invalid_redeemer_identity"),
            (user_input, 500, "invalid_redemption_input"),
        ):
            if (type(value) is not str or len(value) > maximum
                    or any(ord(char) < 32 or ord(char) == 127
                           or 0xD800 <= ord(char) <= 0xDFFF for char in value)):
                return False, error
        if redeemer_login and not re.fullmatch(r"[A-Za-z0-9_]{1,25}", redeemer_login):
            return False, "invalid_redeemer_identity"
        if redeemed_at and not _valid_rfc3339_timestamp(redeemed_at):
            return False, "invalid_redemption_timestamp"

        # Construct a fresh allowlisted context instead of copying provider
        # metadata. Tokens, raw payloads and adapter diagnostics must never
        # enter command templates, AI prompts, history or action handlers.
        event_context = {
            "kind": "redeem",
            "event_type": "channel.reward_redemption",
            "channel": channel_id,
            "reward_resource_id": reward_id,
            "reward": _normalize_untrusted_input(reward_title),
            "reward_cost": reward_cost,
            "provider_delivery_id": provider_delivery_id.strip(),
            "provider_redemption_id": redemption_id,
            "broadcaster_user_id": channel_id,
            "actor_id": redeemer_id,
            "user_id": redeemer_id,
            "user": _normalize_untrusted_input(redeemer_name),
            "redeemer_user_id": redeemer_id,
            "redeemer_login": redeemer_login.casefold(),
            "redeemer_display_name": _normalize_untrusted_input(redeemer_name),
            "redeemed_at": redeemed_at,
            "input": _normalize_untrusted_input(user_input),
        }
        runtime_generation = context.get("runtime_generation")
        if runtime_generation is not None:
            if type(runtime_generation) is not int or not 0 <= runtime_generation <= 2_147_483_647:
                return False, "invalid_runtime_generation"
            event_context["runtime_generation"] = runtime_generation
        # EventSub delivery IDs change when Twitch redelivers the same reward.
        # Claim the broadcaster-scoped redemption identity instead, so a retry
        # under a fresh transport delivery ID cannot execute the reward twice.
        redemption_event_id = f"twitch:{channel_id}:redemption:{redemption_id}"
        return self.submit(redemption_event_id, matches[0], event_context)

    def sync_twitch_reward_status(self, provider_delivery_id: str, reward: Any,
                                   context: Any, status_store: Any) -> tuple[bool, str]:
        """Persist a Twitch redemption update without invoking a redeem handler."""
        if not _valid_delivery_identity(provider_delivery_id):
            return False, "delivery_identity_missing"
        if type(context) is not dict:
            return False, "invalid_context"
        broadcaster_id = context.get("channel")
        if type(broadcaster_id) is not str or not re.fullmatch(r"[0-9]{1,64}", broadcaster_id):
            return False, "account_identity_missing"
        if type(reward) is not dict:
            return False, "invalid_reward"
        reward_id = reward.get("id")
        if not _valid_twitch_reward_id(reward_id):
            return False, "reward_identity_missing"
        redemption_id = context.get("provider_redemption_id")
        status = context.get("status", context.get("reward_status"))
        updated_at = context.get("updated_at", context.get("redeemed_at", ""))
        runtime_generation = context.get("runtime_generation")
        if (runtime_generation is not None
                and (type(runtime_generation) is not int
                     or not 0 <= runtime_generation <= 2_147_483_647)):
            return False, "invalid_runtime_generation"
        if (type(updated_at) is not str or len(updated_at) > 64
                or any(ord(char) < 32 or ord(char) == 127
                       or 0xD800 <= ord(char) <= 0xDFFF for char in updated_at)):
            return False, "invalid_redemption_update"
        if updated_at and not _valid_rfc3339_timestamp(updated_at):
            return False, "invalid_redemption_update"
        if type(status) is not str or status not in {"unknown", "unfulfilled", "fulfilled", "canceled"}:
            return False, "invalid_redemption_update"
        if type(broadcaster_id) is not str or not re.fullmatch(r"[0-9]{1,64}", broadcaster_id):
            return False, "account_identity_missing"
        redemption_event_prefix = f"twitch:{broadcaster_id}:redemption:"
        if (not _valid_delivery_identity(redemption_id)
                or len(redemption_event_prefix) + len(redemption_id) > 256):
            return False, "redemption_identity_missing"
        try:
            result = status_store.apply_update(
                broadcaster_id=broadcaster_id,
                redemption_id=redemption_id,
                reward_id=reward_id,
                status=status,
                delivery_id=provider_delivery_id,
                updated_at=updated_at,
            )
        except (TypeError, ValueError):
            return False, "invalid_redemption_update"
        except BaseException:
            # Status persistence is an external adapter boundary. A fatal
            # adapter exception must not escape the EventSub callback/runtime;
            # the provider can safely redeliver because the store owns
            # delivery-idempotency for this update.
            return False, "redemption_status_storage_unavailable"
        if result == "duplicate":
            return False, "duplicate"
        if result == "stale":
            return True, "stale_update_ignored"
        if result == "unordered":
            # The store retained a newer timestamped state and recorded this
            # delivery for deduplication. Acknowledge it rather than retrying
            # an event whose ordering cannot be established.
            return True, "unordered_update_ignored"
        if result != "applied":
            return False, "redemption_status_storage_unavailable"
        return True, "status_synchronized"

    def run_one(self, handler: Callable[[DispatchEnvelope], Any], *,
                permission_resolver: Callable[[str, dict[str, Any]], bool] | None = None,
                timeout: float = 0.0) -> tuple[bool, str]:
        """Consume one queued event; only eligible items reach the supplied handler."""
        outcome = {"reason": "empty", "profile": None, "retry_profile": None,
                   "retry_context": None, "retry_after_seconds": None}
        result_event_id = None

        def process(envelope: DispatchEnvelope) -> str:
            nonlocal result_event_id
            result_event_id = envelope.provider_event_id
            outcome["profile"] = {"kind": envelope.profile.get("kind"), "id": envelope.profile.get("id")}
            # Retain bounded, validated event data for an operator-triggered
            # one-shot retry. These copies are never exposed in diagnostics.
            outcome["retry_profile"] = json.loads(json.dumps(envelope.profile, allow_nan=False))
            outcome["retry_context"] = json.loads(json.dumps(envelope.context, allow_nan=False))
            accepted, reason, reservation = self.gate.reserve(
                envelope.profile, envelope.context,
                permission_resolver=permission_resolver,
            )
            if not accepted:
                outcome["reason"] = reason
                return reason
            try:
                if envelope.profile["random_values"]:
                    if self.roll_store is None:
                        outcome["reason"] = "rng_unavailable"
                        return "rng_unavailable"
                    try:
                        # Ignore caller-supplied random_values: only this service
                        # attaches authoritative, retry-stable rolls.
                        envelope.context["random_values"] = self.roll_store.values_for_event(
                            envelope.profile, envelope.provider_event_id
                        )
                    except BaseException:
                        # The persistent roll store is an adapter boundary too.
                        # A process-control exception must not terminate a
                        # dispatch worker after the event has been safely
                        # claimed but before the provider handler is invoked.
                        outcome["reason"] = "rng_failed"
                        return "rng_failed"
                else:
                    envelope.context["random_values"] = {}
                try:
                    handler_result = handler(envelope)
                except BaseException:
                    # Provider handlers are an isolation boundary. Even
                    # process-control exceptions from an adapter must not kill
                    # a dispatch worker or bypass queue acknowledgement; the
                    # external side effect may already have happened, so retain
                    # the delivery claim and report an ambiguous failure.
                    outcome["reason"] = "handler_failed"
                    return "handler_failed"
                # Provider adapters return an explicit DeliveryResult.
                # Never treat a non-empty result object as success merely because
                # it is truthy: only a confirmed "sent" outcome commits cooldown.
                if isinstance(handler_result, DeliveryResult):
                    if handler_result.status == "unknown":
                        # The provider may have accepted the request before the
                        # connection failed. Preserve the dedupe claim and require
                        # operator review; automatic replay could duplicate output.
                        outcome["reason"] = "handler_failed"
                        return "handler_failed"
                    if handler_result.status != "sent":
                        # Retry delay is advisory only; retain dedupe until a durable scheduler exists.
                        if handler_result.status == "retryable_failure":
                            outcome["retry_after_seconds"] = handler_result.retry_after_seconds
                        outcome["reason"] = "output_blocked"
                        return "output_blocked"
                elif handler_result is False:
                    # Preserve the established legacy contract: None means the
                    # handler completed normally; only an explicit False declines.
                    outcome["reason"] = "output_blocked"
                    return "output_blocked"
                if not self.gate.commit(reservation):
                    outcome["reason"] = "reservation_lost"
                    return "reservation_lost"
                outcome["reason"] = "dispatched_to_handler"
                return "dispatched_to_handler"
            finally:
                # A committed token has already been removed; release is then a
                # harmless no-op. Every failure path restores its throttle budget.
                self.gate.release(reservation)
    
        consumed, result = self.queue.process_one_available(
            process,
            profile_key=lambda envelope: (
                str(envelope.profile.get("kind", "")).casefold(),
                str(envelope.profile.get("id", "")).casefold(),
            ),
            timeout=timeout,
        )
        if not consumed:
            return False, "empty"
        # BoundedDispatchQueue deliberately contains processor exceptions so a
        # consumer survives. The service callback always returns a string, so
        # None here unambiguously means an unexpected exception escaped our
        # dispatch state machine. Surface it instead of silently recording a
        # successful queue acknowledgement as an ordinary suppression.
        if result is None:
            result = "dispatch_internal_error"
            with self._diagnostic_lock:
                self._worker_error_count += 1
                self._worker_last_error_type = "DispatchProcessorError"
                self._worker_last_error_at = time.time()
                self._worker_health_degraded = True
        elif result == "dispatched_to_handler":
            # Only a confirmed completed dispatch proves the consumer has
            # recovered from an unexpected worker/processor exception. A later
            # suppressed or failed item must not erase the degraded signal.
            with self._diagnostic_lock:
                self._worker_last_success_at = time.time()
                self._worker_health_degraded = self._worker_failure_latched
        # Only failures before the handler boundary are safe to retry. Once a
        # handler is invoked, it may have performed an external side effect even
        # if it raises or the throttle reservation cannot be committed. Retain the
        # delivery ID for those ambiguous outcomes to suppress duplicate effects.
        retryable = {"rng_unavailable", "rng_failed"}
        if result in retryable:
            # These outcomes occur before the handler boundary, so the provider
            # may safely retry the same delivery. Release the durable claim
            # before the in-memory queue fingerprint; if persistence cannot
            # confirm the release, retain both claims and fail closed.
            durable_released = True
            if self.dedupe_store is not None:
                # A release can fail after its atomic rename (for example,
                # directory fsync failure) or during a transient storage fault.
                # release() is idempotent, so make one bounded recovery attempt
                # before permanently suppressing this otherwise-safe delivery.
                durable_released = self._release_durable_claim(result_event_id)
                if not durable_released:
                    result = "durable_dedupe_release_failed"
            if durable_released:
                queue_released = self.queue.release_event_id(result_event_id)
                if not queue_released:
                    # Do not advertise a safe retry when the in-memory
                    # fingerprint still blocks re-admission.
                    result = "queue_dedupe_release_failed"
                if queue_released and result_event_id and outcome.get("profile") is not None:
                    profile = outcome["profile"]
                    kind, profile_id = profile.get("kind"), profile.get("id")
                    if (kind in {"command", "redeem"} and isinstance(profile_id, str)
                            and 1 <= len(profile_id) <= 200):
                        with self._diagnostic_lock:
                            now = time.monotonic()
                            for expired_id in [key for key, grant in self._safe_retry_grants.items()
                                               if grant[2] <= now and key not in self._safe_retry_inflight]:
                                self._safe_retry_grants.pop(expired_id, None)
                                self._safe_retry_expired_count += 1
                            if len(self._safe_retry_grants) >= 512:
                                evictable = [
                                    key for key in self._safe_retry_grants
                                    if key not in self._safe_retry_inflight
                                ]
                                if evictable:
                                    oldest_id = min(
                                        evictable,
                                        key=lambda key: self._safe_retry_grants[key][2],
                                    )
                                    self._safe_retry_grants.pop(oldest_id, None)
                                    self._safe_retry_evicted_count += 1
                                else:
                                    # Never revoke a grant while its retry is
                                    # being submitted. If every retained grant
                                    # is in flight, drop only this new grant.
                                    self._safe_retry_evicted_count += 1
                                    evictable = None
                            else:
                                evictable = True
                            if evictable is not None:
                                self._safe_retry_grants[result_event_id] = (
                                    kind, profile_id, now + 600.0,
                                    outcome.get("retry_profile"), outcome.get("retry_context"),
                                    str(result)[:80],
                                )
        processed_profile = outcome.get("profile")
        if processed_profile is not None:
            self._record_diagnostic(processed_profile, str(result),
                                    retry_after_seconds=outcome.get("retry_after_seconds"))
            if self.history_store is not None and result != "empty":
                try:
                    self.history_store.append(processed_profile, result_event_id or "",
                                              str(result) if str(result) in {"dispatched_to_handler", "handler_failed", "output_blocked", "rng_failed", "rng_unavailable", "reservation_lost", "durable_dedupe_release_failed", "queue_dedupe_release_failed", "dispatch_internal_error"} else "suppressed")
                    self._history_error = False
                except Exception:
                    self._history_error = True
        return result == "dispatched_to_handler", str(result)