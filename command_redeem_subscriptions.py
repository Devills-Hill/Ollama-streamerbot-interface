"""Plan opt-in native command/redeem event subscriptions from verified catalogs.

This pure planner never opens a socket or mutates saved user preferences. It only
adds the documented Command.Triggered subscription when an enabled command
profile exists and the connected instance's validated GetEvents catalog lists
that exact category/event pair. Redeem subscriptions remain blocked until a
separate typed event contract is accepted.
"""
from __future__ import annotations

from typing import Any


def _event_names(event_catalog: Any, category: str) -> set[str]:
    if not isinstance(event_catalog, dict):
        raise ValueError("validated event catalog must be an object")
    matches = [entries for key, entries in event_catalog.items()
               if isinstance(key, str) and key.casefold() == category.casefold()]
    if len(matches) != 1 or not isinstance(matches[0], list):
        return set()
    names: set[str] = set()
    for entry in matches[0]:
        name = entry if isinstance(entry, str) else entry.get("name") if isinstance(entry, dict) else None
        if isinstance(name, str) and name.strip():
            names.add(name.strip().casefold())
    return names


def plan_native_command_subscriptions(current: Any, profiles: Any,
                                      event_catalog: Any) -> dict[str, list[str]]:
    """Return a merged subscription map; never enable a response/reaction policy."""
    if not isinstance(current, dict) or not current:
        raise ValueError("current subscriptions must be a non-empty object")
    if not isinstance(profiles, list):
        raise ValueError("profiles must be a list")
    result: dict[str, list[str]] = {}
    for category, names in current.items():
        if not isinstance(category, str) or not category.strip() or not isinstance(names, list):
            raise ValueError("current subscriptions contain an invalid category")
        if any(not isinstance(name, str) or not name.strip() for name in names):
            raise ValueError("current subscriptions contain an invalid event name")
        result[category] = list(dict.fromkeys(names))
    active_commands = [p for p in profiles if isinstance(p, dict)
                       and p.get("kind") == "command" and p.get("enabled") is True
                       and p.get("mode") != "observe_only"]
    if not active_commands:
        return result
    if "triggered" not in _event_names(event_catalog, "Command"):
        raise ValueError("connected Streamer.bot catalog does not advertise Command.Triggered")
    category = next((key for key in result if key.casefold() == "command"), "Command")
    names = result.setdefault(category, [])
    if not any(name.casefold() == "triggered" for name in names):
        names.append("Triggered")
    return result
