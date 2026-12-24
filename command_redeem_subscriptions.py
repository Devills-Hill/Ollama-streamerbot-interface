"""Fail-closed planner for native Command.Triggered subscriptions."""
from __future__ import annotations

from typing import Any


def _has_command_triggered(event_catalog: Any) -> bool:
    """Accept the exact validated GetEvents shape: category -> event descriptors."""
    if not isinstance(event_catalog, dict) or len(event_catalog) > 100:
        return False
    matches = []
    for category, entries in event_catalog.items():
        if not isinstance(category, str) or not isinstance(entries, list):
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
    for source, events in configured.items():
        if (not isinstance(source, str) or not isinstance(events, list)
                or any(not isinstance(event, str) for event in events)):
            raise ValueError("Configured subscriptions contain an invalid category or event list.")
        planned[source] = list(events)
    enabled = isinstance(profiles, list) and any(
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
