"""Canonical command discovery matching without guessing event identity fields.

GetCommands exposes optional provider id and name. Command.Triggered exposes
command/name labels. Until live-instance evidence proves an ID is present in the
event, the adapter correlates by exact case-insensitive label against the
validated discovery catalog, then selects the canonical provider-ID profile.
"""
from __future__ import annotations

from typing import Any

from command_redeem_dispatch import validate_command_triggered
from command_redeem_profiles import streamerbot_command_profile_id


def normalize_command_catalog(entries: Any) -> list[dict[str, str]]:
    """Normalize documented GetCommands fields and preserve identity provenance."""
    if not isinstance(entries, list) or len(entries) > 10000:
        raise ValueError("GetCommands catalog must be a bounded list.")
    result: list[dict[str, str]] = []
    seen_ids: set[str] = set()
    seen_profile_ids: set[str] = set()
    for entry in entries:
        if not isinstance(entry, dict):
            raise ValueError("GetCommands catalog contains a malformed entry.")
        name, provider_id = entry.get("name"), entry.get("id")
        if (type(name) is not str or not name.strip() or len(name) > 140
                or any(ord(character) < 32 or ord(character) == 127
                       or 0xD800 <= ord(character) <= 0xDFFF for character in name)):
            # Name-fallback profile IDs embed the command label directly.
            # Do not silently truncate it into a different command identity.
            raise ValueError("GetCommands entry requires a valid name of at most 140 characters.")
        if provider_id is not None and (
            type(provider_id) is not str or not provider_id.strip() or len(provider_id) > 160
            or any(character not in "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789:_-"
                   for character in provider_id.strip())
        ):
            # Profile IDs have a strict ASCII identity alphabet. Reject rather
            # than allowing whitespace/Unicode to create an ID that ProfileStore
            # cannot validate or that collides after provider normalization.
            raise ValueError("GetCommands entry contains an invalid or oversized provider ID.")
        clean_name = " ".join(name.strip().split())
        clean_id = provider_id.strip() if isinstance(provider_id, str) else ""
        if clean_id:
            folded_id = clean_id.casefold()
            if folded_id in seen_ids:
                raise ValueError("GetCommands catalog contains duplicate provider IDs.")
            seen_ids.add(folded_id)
        profile_id = ("streamerbot:command:" + clean_id) if clean_id else streamerbot_command_profile_id("", clean_name)
        if profile_id.casefold() in seen_profile_ids:
            raise ValueError("GetCommands entries collide after canonical profile identity normalization.")
        seen_profile_ids.add(profile_id.casefold())
        result.append({
            "name": clean_name,
            "provider_id": clean_id,
            "profile_id": profile_id,
            "identity_source": "provider_id" if clean_id else "name_fallback",
        })
    return result


def resolve_discovered_command_profile(event_data: Any, catalog: Any,
                                       profiles: list[dict[str, Any]]) -> dict[str, Any] | None:
    """Resolve event label -> unique catalog entry -> canonical profile, fail closed."""
    if type(profiles) is not list or len(profiles) > 2000:
        raise ValueError("Command profiles must be a bounded list.")
    event = validate_command_triggered(event_data)
    commands = normalize_command_catalog(catalog)

    # Streamer.bot v0.2.7 documents command ID/name in WebSocket command
    # payloads. Root id is command-resource identity, NOT delivery identity.
    # If supplied but unmatched, never fall back to a potentially ambiguous label.
    provider_id = event.get("id")
    if provider_id:
        matches = [item for item in commands
                   if item["provider_id"] and item["provider_id"].casefold() == provider_id.casefold()]
    else:
        command_label = event.get("command")
        if not command_label:
            return None
        matches = [item for item in commands
                   if item["name"].casefold() == command_label.casefold()]
    if len(matches) != 1:
        return None
    command = matches[0]
    canonical_id = command["profile_id"]
    by_id = [p for p in profiles if isinstance(p, dict) and p.get("kind") == "command"
             and isinstance(p.get("id"), str)
             and p["id"].casefold() == canonical_id.casefold()]
    if len(by_id) == 1:
        return by_id[0]
    # Older drafts may have been created before a provider ID was available.
    if command["identity_source"] == "name_fallback":
        legacy = [p for p in profiles if isinstance(p, dict) and p.get("kind") == "command"
                  and isinstance(p.get("display_name"), str)
                  and p["display_name"].casefold() == command["name"].casefold()]
        return legacy[0] if len(legacy) == 1 else None
    return None
