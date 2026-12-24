"""Deterministic, side-effect-free replay of normalized-event fixtures.

This harness deliberately stops at trigger matching. It has no provider adapters,
queue, executor, inference client or outbound sink.
"""
from __future__ import annotations

import json
from typing import Any

from action_trigger_router import NativeActionTriggerRouter
from provider_contracts import NormalizedEvent

MAX_FIXTURE_BYTES = 1024 * 1024
MAX_FIXTURE_EVENTS = 500
_FIXTURE_FIELDS = {
    "provider", "platform", "event_type", "channel_id", "actor_id",
    "occurred_at", "delivery_id", "data", "version",
}
_REQUIRED_FIELDS = {"provider", "platform", "event_type", "data"}


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Offline event fixture contains a duplicate JSON key.")
        result[key] = value
    return result


def parse_event_fixture(raw: str | bytes) -> list[NormalizedEvent]:
    """Parse a bounded version-1 JSON fixture into validated normalized events."""
    if isinstance(raw, bytes):
        if len(raw) > MAX_FIXTURE_BYTES:
            raise ValueError("Offline event fixture exceeds the size limit.")
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise ValueError("Offline event fixture must be UTF-8.") from exc
    elif isinstance(raw, str):
        try:
            encoded = raw.encode("utf-8")
        except UnicodeEncodeError as exc:
            raise ValueError("Offline event fixture must be valid UTF-8 text.") from exc
        if len(encoded) > MAX_FIXTURE_BYTES:
            raise ValueError("Offline event fixture exceeds the size limit.")
        text = raw
    else:
        raise ValueError("Offline event fixture must be text or bytes.")

    try:
        document = json.loads(text, object_pairs_hook=_unique_object)
    except (TypeError, ValueError) as exc:
        raise ValueError("Offline event fixture is not valid JSON.") from exc
    if not isinstance(document, dict) or set(document) != {"schema_version", "events"}:
        raise ValueError("Offline event fixture has an invalid document shape.")
    version = document.get("schema_version")
    events = document.get("events")
    if isinstance(version, bool) or version != 1 or not isinstance(events, list):
        raise ValueError("Offline event fixture version or events list is invalid.")
    if len(events) > MAX_FIXTURE_EVENTS:
        raise ValueError("Offline event fixture contains too many events.")

    parsed: list[NormalizedEvent] = []
    for index, item in enumerate(events):
        if (not isinstance(item, dict) or not _REQUIRED_FIELDS.issubset(item)
                or set(item) - _FIXTURE_FIELDS):
            raise ValueError(f"Offline event fixture entry {index} has an invalid shape.")
        try:
            parsed.append(NormalizedEvent(
                provider=item["provider"],
                platform=item["platform"],
                event_type=item["event_type"],
                channel_id=item.get("channel_id"),
                actor_id=item.get("actor_id"),
                occurred_at=item.get("occurred_at"),
                delivery_id=item.get("delivery_id"),
                data=item["data"],
                version=item.get("version", 1),
            ))
        except (TypeError, ValueError) as exc:
            raise ValueError(f"Offline event fixture entry {index} is invalid.") from exc
    return parsed


def replay_event_fixture(
    raw: str | bytes,
    definitions: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Return deterministic trigger matches without submitting or executing actions."""
    if not isinstance(definitions, list):
        raise ValueError("Action definitions must be a list.")
    events = parse_event_fixture(raw)
    router = NativeActionTriggerRouter()
    results: list[dict[str, Any]] = []
    for index, event in enumerate(events):
        matches = router.route(event, definitions)
        results.append({
            "event_index": index,
            "event_type": event.event_type,
            "delivery_id_present": event.delivery_id is not None,
            "matches": [
                {
                    "action_id": action_id,
                    "matched_trigger_types": context.lookup("matched_trigger_types").value,
                }
                for action_id, context in matches
            ],
        })
    return results
