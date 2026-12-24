"""Fail-closed orchestration for native command/redeem dispatch primitives.

This service is intentionally not wired to Streamer.bot or any output transport.
It validates persisted profile data before enqueue, then evaluates eligibility on
the consumer side so a full queue cannot consume cooldown/rate-limit state.
"""
from __future__ import annotations

import json
from typing import Any, Callable

from command_redeem_profiles import EventRollStore, validate_profile
from command_redeem_catalog import resolve_discovered_command_profile
from command_redeem_dispatch import build_command_context
from command_redeem_queue import BoundedDispatchQueue, DispatchEnvelope
from command_redeem_runtime import DispatchGate


class NativeDispatchService:
    def __init__(self, *, queue_size: int = 128, dedupe_entries: int = 5000,
                 gate: DispatchGate | None = None,
                 roll_store: EventRollStore | None = None):
        self.queue = BoundedDispatchQueue(maxsize=queue_size, dedupe_entries=dedupe_entries)
        self.gate = gate or DispatchGate()
        # RNG is opt-in and must use the persistent event-roll store. A profile
        # with configured sources fails closed if the caller did not provide it.
        self.roll_store = roll_store

    def submit(self, provider_event_id: str, raw_profile: Any,
               context: Any) -> tuple[bool, str]:
        try:
            profile = validate_profile(raw_profile)
        except (TypeError, ValueError):
            return False, "invalid_profile"
        if not isinstance(context, dict) or context.get("kind") != profile["kind"]:
            return False, "event_profile_kind_mismatch"
        try:
            encoded = json.dumps(context, ensure_ascii=False, allow_nan=False)
        except (TypeError, ValueError):
            return False, "invalid_context"
        if len(encoded.encode("utf-8")) > 16 * 1024:
            return False, "context_too_large"
        return self.queue.submit(provider_event_id, profile, context)

    def submit_command_event(self, provider_delivery_id: str, raw_event: Any,
                            command_catalog: Any, profiles: Any) -> tuple[bool, str]:
        """Resolve a validated command event and enqueue its native profile.

        The delivery identity must come from the provider transport. The
        Streamer.bot command resource ID is deliberately not substituted for
        a delivery ID; callers without a documented delivery identity fail
        closed rather than inventing deduplication semantics.
        """
        if (not isinstance(provider_delivery_id, str)
                or not provider_delivery_id.strip()
                or len(provider_delivery_id) > 256
                or any(ord(char) < 32 for char in provider_delivery_id)):
            return False, "delivery_identity_missing"
        if not isinstance(profiles, list):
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

    def run_one(self, handler: Callable[[DispatchEnvelope], Any], *,
                permission_resolver: Callable[[str, dict[str, Any]], bool] | None = None,
                timeout: float = 0.0) -> tuple[bool, str]:
        """Consume one queued event; only eligible items reach the supplied handler."""
        outcome = {"reason": "empty"}
        result_event_id = None

        def process(envelope: DispatchEnvelope) -> str:
            nonlocal result_event_id
            result_event_id = envelope.provider_event_id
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
                    except Exception:
                        outcome["reason"] = "rng_failed"
                        return "rng_failed"
                else:
                    envelope.context["random_values"] = {}
                try:
                    handler(envelope)
                except BaseException:
                    # A fatal handler failure must not escape the dispatch boundary
                    # and terminate its consumer. The handler may already have caused
                    # an external effect, so report only an ambiguous failure and let
                    # the caller's delivery policy decide whether to retry.
                    outcome["reason"] = "handler_failed"
                    return "handler_failed"
                if not self.gate.commit(reservation):
                    outcome["reason"] = "reservation_lost"
                    return "reservation_lost"
                outcome["reason"] = "dispatched_to_handler"
                return "dispatched_to_handler"
            finally:
                # A committed token has already been removed; release is then a
                # harmless no-op. Every failure path restores its throttle budget.
                self.gate.release(reservation)

        consumed, result = self.queue.process_one(process, timeout=timeout)
        if not consumed:
            return False, "empty"
        # Eligibility suppressions are terminal for this delivery ID. Processing
        # failures are retryable: release dedupe so the provider can redeliver it.
        retryable = {"rng_unavailable", "rng_failed", "handler_failed",
                     "reservation_lost", None}
        if result in retryable:
            self.queue.release_event_id(result_event_id)
        return result == "dispatched_to_handler", str(result)
