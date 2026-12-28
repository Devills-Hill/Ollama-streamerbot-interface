"""Fail-closed planner for native Command.Triggered subscriptions."""
from __future__ import annotations

from typing import Any

from command_redeem_catalog import normalize_command_catalog
from command_redeem_profiles import validate_profile


def _valid_subscription_name(value: Any, maximum: int) -> bool:
    """Require canonical printable provider identifiers, not whitespace aliases."""
    return (
        type(value) is str
        and 1 <= len(value) <= maximum
        and value == value.strip()
        and all(32 <= ord(character) <= 126 for character in value)
    )


def _has_command_triggered(event_catalog: Any) -> bool:
    """Accept the exact validated GetEvents shape: category -> event descriptors."""
    if not isinstance(event_catalog, dict) or len(event_catalog) > 100:
        return False
    matches = []
    seen_categories: set[str] = set()
    total_entries = 0
    for category, entries in event_catalog.items():
        if (not _valid_subscription_name(category, 80)
                or not isinstance(entries, list) or len(entries) > 1000):
            return False
        folded_category = category.casefold()
        if folded_category in seen_categories:
            # Case-variant duplicate categories make capability discovery
            # ambiguous; do not subscribe based on a partial interpretation.
            return False
        seen_categories.add(folded_category)
        total_entries += len(entries)
        if total_entries > 10000:
            return False
        if category.casefold() == "command":
            for entry in entries:
                if isinstance(entry, str):
                    name = entry
                elif isinstance(entry, dict):
                    name = entry.get("name")
                else:
                    return False
                if not _valid_subscription_name(name, 120):
                    return False
                if name.casefold() == "triggered":
                    matches.append(name)
    return len(matches) == 1


def plan_native_command_subscriptions(
    configured: dict[str, list[str]],
    profiles: list[dict[str, Any]],
    event_catalog: Any,
    command_catalog: Any = ...,
) -> dict[str, list[str]]:
    """Preserve configured subscriptions and add command trigger only when needed."""
    if not isinstance(configured, dict):
        raise ValueError("Configured subscriptions must be an object.")
    planned: dict[str, list[str]] = {}
    if len(configured) > 100:
        raise ValueError("Configured subscriptions exceed the supported category limit.")
    seen_sources: set[str] = set()
    for source, events in configured.items():
        if (not _valid_subscription_name(source, 80)
                or not isinstance(events, list) or len(events) > 1000
                or any(not _valid_subscription_name(event, 120)
                       for event in events)):
            raise ValueError("Configured subscriptions contain an invalid category or event list.")
        folded_source = source.casefold()
        if folded_source in seen_sources:
            raise ValueError("Configured subscriptions contain duplicate category names.")
        seen_sources.add(folded_source)
        seen_events: set[str] = set()
        for event in events:
            folded_event = event.casefold()
            if folded_event in seen_events:
                raise ValueError("Configured subscriptions contain duplicate event names.")
            seen_events.add(folded_event)
        planned[source] = list(events)
    if not isinstance(profiles, list) or len(profiles) > 2000:
        return planned
    enabled_profiles = [
        profile for profile in profiles
        if isinstance(profile, dict)
        and profile.get("kind") == "command"
        and profile.get("enabled") is True
        and type(profile.get("mode")) is str
        and profile["mode"] in {"ai_prompt", "fixed_template", "built_in"}
    ]
    if command_catalog is not ...:
        # In the live adapter path, do not subscribe for stale enabled drafts
        # whose provider command was deleted or whose identity no longer exists.
        if not isinstance(command_catalog, list):
            return planned
        try:
            discovered = normalize_command_catalog(command_catalog)
        except (TypeError, ValueError):
            return planned
        available_ids = {item["profile_id"].casefold() for item in discovered}
        available_names = {item["name"].casefold() for item in discovered
                           if item["identity_source"] == "name_fallback"}
        ready_profiles: list[dict[str, Any]] = []
        for candidate in enabled_profiles:
            try:
                profile = validate_profile(candidate)
            except (TypeError, ValueError):
                continue
            if not profile["enabled"] or profile["kind"] != "command":
                continue
            if (profile["id"].casefold() in available_ids
                    or (profile["display_name"].casefold() in available_names
                        and profile["identity_scope"] == "legacy_unscoped")):
                ready_profiles.append(profile)
        enabled_profiles = ready_profiles
    if not enabled_profiles or not _has_command_triggered(event_catalog):
        return planned
    source = next((key for key in planned if key.casefold() == "command"), "Command")
    current = planned.setdefault(source, [])
    if not any(item.casefold() == "triggered" for item in current):
        current.append("Triggered")
    return planned
