"""Validation and normalization for the application's native provider subscriptions."""
from __future__ import annotations

import json
from typing import Any


def canonical_event_category(category: str) -> str:
    value = str(category or "").strip()
    if not value:
        return ""
    canonical = {"twitch": "Twitch", "youtube": "YouTube", "kick": "Kick"}.get(value.casefold())
    return canonical or value[:1].upper() + value[1:]


def parse_subscriptions(raw: str) -> dict[str, list[str]]:
    """Parse bounded subscription JSON and merge duplicate categories/events."""
    if not isinstance(raw, str):
        raise ValueError("Event subscriptions must be text no larger than 256 KiB.")
    # Reject by code-point count first: UTF-8 uses at least one byte per
    # character, so this avoids allocating an encoded copy of huge input.
    if len(raw) > 256 * 1024:
        raise ValueError("Event subscriptions must be text no larger than 256 KiB.")
    if len(raw.encode("utf-8", errors="replace")) > 256 * 1024:
        raise ValueError("Event subscriptions must be text no larger than 256 KiB.")
    try:
        value = json.loads(raw)
    except (json.JSONDecodeError, TypeError, RecursionError) as exc:
        raise ValueError(f"Event subscriptions must be valid bounded JSON: {exc}") from exc
    if not isinstance(value, dict) or not 1 <= len(value) <= 100:
        raise ValueError("Event subscriptions must be a JSON object with at most 100 categories.")
    cleaned: dict[str, list[str]] = {}
    total_names = 0
    for category, names in value.items():
        if (not isinstance(category, str) or not category.strip() or len(category) > 100
                or any(0xD800 <= ord(char) <= 0xDFFF for char in category)):
            raise ValueError("Every event category must have a valid non-empty name.")
        if (not isinstance(names, list) or len(names) > 1000
                or any(not isinstance(name, str) or not name.strip() or len(name) > 160
                       or any(0xD800 <= ord(char) <= 0xDFFF for char in name)
                       for name in names)):
            raise ValueError(f"Events for category {category!r} must be a bounded list of non-empty event names.")
        total_names += len(names)
        if total_names > 5000:
            raise ValueError("Event subscriptions may contain at most 5000 event names.")
        category_name = canonical_event_category(category)
        canonical = next((existing for existing in cleaned if existing.casefold() == category_name.casefold()), category_name)
        target = cleaned.setdefault(canonical, [])
        seen = {name.casefold() for name in target}
        for name in names:
            normalized = name.strip()
            if normalized.casefold() not in seen:
                target.append(normalized)
                seen.add(normalized.casefold())
    cleaned = {category: names for category, names in cleaned.items() if names}
    if not cleaned:
        raise ValueError("Choose at least one native event subscription.")
    return cleaned


def subscription_events(subscriptions: Any, category: str) -> list[str]:
    """Return a merged event list for a provider category, case-insensitively."""
    if not isinstance(subscriptions, dict) or not isinstance(category, str):
        return []
    return [
        name for key, names in subscriptions.items()
        if isinstance(key, str) and key.casefold() == category.casefold()
        and isinstance(names, list) for name in names if isinstance(name, str)
    ]
