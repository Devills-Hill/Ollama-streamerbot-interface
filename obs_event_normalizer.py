"""Bounded normalization of OBS WebSocket v5 events into shared provider events."""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from provider_contracts import NormalizedEvent

MAX_OBS_FLAT_FIELDS = 256
MAX_OBS_FLAT_DEPTH = 8
MAX_OBS_FLAT_TEXT = 4096
MAX_OBS_SOURCE_ENTRIES = 512
MAX_OBS_PROPERTY_PATH = 256


def _safe_text(value: Any, label: str, *, optional: bool = True) -> str | None:
    if value is None and optional:
        return None
    if not isinstance(value, str) or (not optional and not value) or len(value) > MAX_OBS_FLAT_TEXT:
        raise ValueError(f"OBS {label} is invalid.")
    if any(ord(char) < 32 or 0xD800 <= ord(char) <= 0xDFFF for char in value):
        raise ValueError(f"OBS {label} contains unsafe text.")
    return value


def flatten_obs_event_data(value: Mapping[str, Any]) -> dict[str, Any]:
    """Flatten nested event values with stable dotted keys and strict limits."""
    if not isinstance(value, Mapping):
        raise ValueError("OBS event data must be an object.")
    flattened: dict[str, Any] = {}
    pending: list[tuple[str, Any, int]] = []
    scanned_entries = 0

    def enqueue(mapping: Mapping[str, Any], prefix: str, depth: int) -> None:
        nonlocal scanned_entries
        items: list[tuple[str, Any, int]] = []
        for child_key, child_value in mapping.items():
            scanned_entries += 1
            if scanned_entries > MAX_OBS_SOURCE_ENTRIES:
                raise ValueError("OBS event contains too many source properties.")
            child = _safe_text(child_key, "event field name", optional=False)
            path = f"{prefix}.{child}" if prefix else child
            if len(path) > MAX_OBS_PROPERTY_PATH:
                raise ValueError("OBS event property path is too long.")
            items.append((path, child_value, depth))
        pending.extend(reversed(items))

    enqueue(value, "", 1)
    while pending:
        key, item, depth = pending.pop()
        if depth > MAX_OBS_FLAT_DEPTH:
            raise ValueError("OBS event data nesting is too deep to flatten.")
        if isinstance(item, Mapping):
            enqueue(item, key, depth + 1)
            continue
        if key in flattened:
            raise ValueError("OBS event flattening produced a duplicate field.")
        if len(flattened) >= MAX_OBS_FLAT_FIELDS:
            raise ValueError("OBS event contains too many flattened fields.")
        flattened[key] = item
    return flattened


def _event(
    event_type: str, connection_id: str, generation: int, sequence: int,
    data: dict[str, Any], *, occurred_at: str | None = None,
) -> NormalizedEvent:
    return NormalizedEvent(
        provider="obs", platform="obs", event_type=event_type,
        channel_id=connection_id, account_id=None, actor_id=None,
        occurred_at=occurred_at,
        delivery_id=f"obs:{connection_id}:{generation}:{sequence}:{event_type}",
        data={"connection_id": connection_id, "generation": generation, **data},
    )


def normalize_obs_transport_state(
    state: str, details: Mapping[str, Any], *, sequence: int,
) -> NormalizedEvent | None:
    if state not in {"connected", "reconnecting", "stopped"}:
        return None
    connection_id = _safe_text(details.get("connection_id"), "connection ID", optional=False)
    generation = details.get("generation", 0)
    if type(generation) is not int or generation < 0:
        generation = 0
    if state == "connected":
        return _event("obs.connected", connection_id, generation, sequence, {"state": "connected"})
    if state in {"reconnecting", "stopped"}:
        return _event("obs.disconnected", connection_id, generation, sequence, {"state": "disconnected"})
    return None


def normalize_obs_event(envelope: Mapping[str, Any], *, sequence: int) -> list[NormalizedEvent]:
    if not isinstance(envelope, Mapping) or envelope.get("version") != 1:
        raise ValueError("Unsupported OBS transport event envelope.")
    connection_id = _safe_text(envelope.get("connection_id"), "connection ID", optional=False)
    generation = envelope.get("generation")
    if type(generation) is not int or generation < 1:
        raise ValueError("OBS connection generation is invalid.")
    event_name = _safe_text(envelope.get("event_type"), "event type", optional=False)
    event_intent = envelope.get("event_intent")
    if type(event_intent) is not int or not 0 <= event_intent <= 2047:
        raise ValueError("OBS event intent is invalid.")
    event_data = envelope.get("event_data")
    if not isinstance(event_data, Mapping):
        raise ValueError("OBS event payload must be an object.")
    occurred_at = _safe_text(event_data.get("timestamp"), "event timestamp")
    base = {"obs_event_name": event_name, "event_intent": event_intent}
    output: list[NormalizedEvent] = []

    if event_name == "StreamStateChanged":
        state = _safe_text(event_data.get("outputState"), "stream state")
        active = event_data.get("outputActive")
        if type(active) is not bool:
            active = state == "OBS_WEBSOCKET_OUTPUT_STARTED"
        if state not in {None, "OBS_WEBSOCKET_OUTPUT_STARTED", "OBS_WEBSOCKET_OUTPUT_STOPPED"}:
            raise ValueError("OBS stream state is unknown.")
        if state is not None:
            active = state == "OBS_WEBSOCKET_OUTPUT_STARTED"
        output.append(_event("obs.streaming.started" if active else "obs.streaming.stopped",
                             connection_id, generation, sequence, {**base, **dict(event_data)}, occurred_at=occurred_at))
    elif event_name == "RecordStateChanged":
        state = _safe_text(event_data.get("outputState"), "recording state")
        active = event_data.get("outputActive")
        if type(active) is not bool:
            active = state == "OBS_WEBSOCKET_OUTPUT_STARTED"
        if state not in {None, "OBS_WEBSOCKET_OUTPUT_STARTED", "OBS_WEBSOCKET_OUTPUT_STOPPED"}:
            raise ValueError("OBS recording state is unknown.")
        if state is not None:
            active = state == "OBS_WEBSOCKET_OUTPUT_STARTED"
        output.append(_event("obs.recording.started" if active else "obs.recording.stopped",
                             connection_id, generation, sequence, {**base, **dict(event_data)}, occurred_at=occurred_at))
    elif event_name == "CurrentProgramSceneChanged":
        scene_name = _safe_text(event_data.get("sceneName"), "scene name", optional=False)
        scene_data = {**base, "scene_name": scene_name}
        scene_uuid = _safe_text(event_data.get("sceneUuid"), "scene UUID")
        if scene_uuid is not None:
            scene_data["scene_uuid"] = scene_uuid
        previous_scene = _safe_text(event_data.get("previousSceneName"), "previous scene name")
        if previous_scene is not None:
            scene_data["previous_scene_name"] = previous_scene
        output.append(_event("obs.scene.changed", connection_id, generation, sequence,
                             scene_data, occurred_at=occurred_at))
    elif event_name == "VendorEvent":
        vendor = _safe_text(event_data.get("vendorName"), "vendor name", optional=False)
        vendor_event = _safe_text(event_data.get("eventType"), "vendor event type", optional=False)
        vendor_data = event_data.get("eventData", {})
        if not isinstance(vendor_data, Mapping):
            raise ValueError("OBS vendor event payload must be an object.")
        output.append(_event("obs.vendor_event", connection_id, generation, sequence,
                             {**base, "vendor_name": vendor, "vendor_event_type": vendor_event,
                              "vendor_data": dict(vendor_data)}, occurred_at=occurred_at))
    flattened = flatten_obs_event_data(event_data)
    output.append(_event("obs.event", connection_id, generation, sequence,
                         {**base, "event_name": event_name,
                          "obs_event": flattened}, occurred_at=occurred_at))
    return output
