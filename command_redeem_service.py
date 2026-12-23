"""Fail-closed orchestration for native command/redeem dispatch primitives.

This service is intentionally not wired to Streamer.bot or any output transport.
It validates persisted profile data before enqueue, then evaluates eligibility on
the consumer side so a full queue cannot consume cooldown/rate-limit state.
"""
from __future__ import annotations

import json
from typing import Any, Callable

from command_redeem_profiles import validate_profile
from command_redeem_queue import BoundedDispatchQueue, DispatchEnvelope
from command_redeem_runtime import DispatchGate


class NativeDispatchService:
    def __init__(self, *, queue_size: int = 128, dedupe_entries: int = 5000,
                 gate: DispatchGate | None = None):
        self.queue = BoundedDispatchQueue(maxsize=queue_size, dedupe_entries=dedupe_entries)
        self.gate = gate or DispatchGate()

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

    def run_one(self, handler: Callable[[DispatchEnvelope], Any], *,
                permission_resolver: Callable[[str, dict[str, Any]], bool] | None = None,
                timeout: float = 0.0) -> tuple[bool, str]:
        """Consume one queued event; only eligible items reach the supplied handler."""
        outcome = {"reason": "empty"}

        def process(envelope: DispatchEnvelope) -> str:
            accepted, reason = self.gate.evaluate(
                envelope.profile, envelope.context,
                permission_resolver=permission_resolver,
            )
            if not accepted:
                outcome["reason"] = reason
                return reason
            try:
                handler(envelope)
            except Exception:
                outcome["reason"] = "handler_failed"
                return "handler_failed"
            outcome["reason"] = "dispatched_to_handler"
            return "dispatched_to_handler"

        consumed, result = self.queue.process_one(process, timeout=timeout)
        if not consumed:
            return False, "empty"
        return result != "handler_failed" and result == "dispatched_to_handler", str(result)
