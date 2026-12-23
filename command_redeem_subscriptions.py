"""Fail-closed planner for native Command.Triggered subscriptions."""
from __future__ import annotations

from typing import Any


def plan_native_command_subscriptions(
    configured: dict[str, list[str]],
    profiles: list[dict[str, Any]],
    event_catalog: Any,
) -> dict[str, list[str]]:
    """Preserve configured subscriptions and add command trigger only when needed."""
    if not isinstance(configured, dict):
        raise ValueError("Configured subscriptions must be an object.")
    planned = {str(source): list(events) for source, events in configured.items()
               if isinstance(source, str) and isinstance(events, list)
               and all(isinstance(event, str) for event in events)}
    enabled = any(
        isinstance(profile, dict)
        and profile.get("kind") == "command"
        and profile.get("enabled") is True
        and profile.get("reaction_mode") != "observe_only"
        for profile in profiles if isinstance(profiles, list)
    ) if isinstance(profiles, list) else False
    if not enabled:
        return planned
    if not isinstance(event_catalog, list):
        return planned
    available = set()
    for entry in event_catalog:
        if isinstance(entry, dict):
            name = entry.get("name")
            if isinstance(name, str):
                available.add(name.casefold())
    if "command.triggered" not in available:
        return planned
    source = next((key for key in planned if key.casefold() == "command"), "Command")
    current = planned.setdefault(source, [])
    if not any(item.casefold() == "triggered" for item in current):
        current.append("Triggered")
    return planned
