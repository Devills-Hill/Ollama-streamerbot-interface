"""Safe, no-output observer for native Streamer.bot command events.

This is deliberately an observation boundary, not a dispatch adapter: the
documented Command.Triggered schema has no verified delivery/idempotency key.
No inference, random roll, queue admission, action, or public output occurs here.
"""
from __future__ import annotations

from typing import Any

from command_redeem_catalog import normalize_command_catalog, resolve_discovered_command_profile
from command_redeem_dispatch import validate_command_triggered


def observe_command_event(event_data: Any, discovered_commands: Any,
                          profiles: Any) -> dict[str, Any]:
    """Validate and correlate one command event without retaining provider text."""
    if not isinstance(profiles, list):
        return {"status": "invalid_profiles"}
    try:
        event = validate_command_triggered(event_data)
        catalog = normalize_command_catalog(discovered_commands)
    except (TypeError, ValueError):
        return {"status": "invalid_event_or_catalog"}
    if not event.get("command"):
        return {"status": "missing_command_label"}
    profile = resolve_discovered_command_profile(event, discovered_commands, profiles)
    if profile is None:
        return {"status": "unmatched_or_ambiguous"}
    return {
        "status": "matched",
        "profile_id": profile.get("id"),
        "enabled": profile.get("enabled") is True,
        "mode": profile.get("mode"),
        "catalog_identity_source": next(
            (item["identity_source"] for item in catalog
             if item["name"].casefold() == event["command"].casefold()),
            "unknown",
        ),
        "delivery_identity": "unverified",
        "output_performed": False,
    }
