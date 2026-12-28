"""Safe, no-output observer for validated native command events."""
from __future__ import annotations

from typing import Any

from command_redeem_catalog import normalize_command_catalog, resolve_discovered_command_profile
from command_redeem_dispatch import validate_command_triggered
from command_redeem_profiles import validate_profile


def observe_command_event(data: Any, commands: Any, profiles: Any) -> dict[str, Any]:
    """Correlate one event with a saved profile without dispatching or retaining text."""
    if type(profiles) is not list or len(profiles) > 2000:
        return {"status": "invalid_profiles"}
    if not isinstance(commands, list):
        return {"status": "catalog_unavailable"}
    try:
        event = validate_command_triggered(data)
        catalog = normalize_command_catalog(commands)
        profile = resolve_discovered_command_profile(event, commands, profiles)
    except (TypeError, ValueError):
        return {"status": "malformed_event_or_catalog"}
    if profile is None:
        return {"status": "unmatched_or_ambiguous"}
    try:
        # Observation is a readiness signal, so a matching ID alone is not
        # enough: prove the saved draft satisfies the same schema the live
        # dispatch path enforces before reporting it as usable.
        profile = validate_profile(profile)
    except (TypeError, ValueError):
        return {"status": "invalid_profile"}

    # Report provenance from the actual uniquely matched catalog entry. Do not
    # infer it from the saved profile ID: legacy drafts can have canonical IDs.
    provider_id = event.get("id")
    if provider_id:
        matches = [item for item in catalog
                   if item["provider_id"] and item["provider_id"].casefold() == provider_id.casefold()]
    else:
        label = event.get("command")
        matches = [item for item in catalog
                   if label and item["name"].casefold() == label.casefold()]
    if len(matches) != 1:
        return {"status": "unmatched_or_ambiguous"}
    command = matches[0]
    return {
        "status": "matched",
        "profile_id": str(profile.get("id", ""))[:200],
        "enabled": profile.get("enabled") is True,
        "catalog_identity_source": command["identity_source"],
        "delivery_identity": "unverified",
        "output_performed": False,
    }
