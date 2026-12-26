"""Fail-closed planner for native Command.Triggered subscriptions."""
from __future__ import annotations

from typing import Any


def _has_command_triggered(event_catalog: Any) -> bool:
    """Accept the exact validated GetEvents shape: category -> event descriptors."""
    if not isinstance(event_catalog, dict) or len(event_catalog) > 100:
        return False
    matches = []
    seen_categories: set[str] = set()
    total_entries = 0
    for category, entries in event_catalog.items():
        if (type(category) is not str or not category or len(category) > 80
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
                if not isinstance(name, str):
                    return False
                if name.casefold() == "triggered":
                    matches.append(name)
    return len(matches) == 1


def plan_native_command_subscriptions(
    configured: dict[str, list[str]],
    profiles: list[dict[str, Any]],
    event_catalog: Any,
) -> dict[str, list[str]]:
    """Preserve configured subscriptions and add command trigger only when needed."""
    if not isinstance(configured, dict):
        raise ValueError("Configured subscriptions must be an object.")
    planned: dict[str, list[str]] = {}
    if len(configured) > 100:
        raise ValueError("Configured subscriptions exceed the supported category limit.")
    seen_sources: set[str] = set()
    for source, events in configured.items():
        if (type(source) is not str or not source or len(source) > 80
                or not isinstance(events, list) or len(events) > 1000
                or any(type(event) is not str or not event or len(event) > 120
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
    enabled = any(
        isinstance(profile, dict)
        and profile.get("kind") == "command"
        and profile.get("enabled") is True
        and profile.get("mode") in {"ai_prompt", "fixed_template", "built_in"}
        for profile in profiles
    )
    if not enabled or not _has_command_triggered(event_catalog):
        return planned
    source = next((key for key in planned if key.casefold() == "command"), "Command")
    current = planned.setdefault(source, [])
    if not any(item.casefold() == "triggered" for item in current):
        current.append("Triggered")
    return planned
