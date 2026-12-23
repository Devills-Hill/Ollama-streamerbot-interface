"""Safe, no-output observer for validated native command events."""
from __future__ import annotations

from typing import Any

from command_redeem_catalog import resolve_discovered_command_profile


def observe_command_event(data: Any, commands: Any, profiles: Any) -> dict[str, Any]:
    """Correlate a command event with one saved profile; never dispatch or output."""
    if not isinstance(profiles, list):
        return {"status": "invalid_profiles"}
    if not isinstance(commands, list):
        return {"status": "catalog_unavailable"}
    try:
        profile = resolve_discovered_command_profile(data, commands, profiles)
    except (TypeError, ValueError):
        return {"status": "malformed_event_or_catalog"}
    if profile is None:
        return {"status": "unmatched_or_ambiguous"}
    return {
        "status": "matched",
        "profile_id": str(profile.get("id", ""))[:200],
        "enabled": profile.get("enabled") is True,
        "catalog_identity_source": "provider_id" if str(profile.get("id", "")).startswith(
            "streamerbot:command:"
        ) else "name_fallback",
    }
