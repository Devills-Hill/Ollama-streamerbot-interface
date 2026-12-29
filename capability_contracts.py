"""Declarative, versioned capability contracts.

These Protocols describe internal boundaries only. Manifests are data, never
executable plugins: they cannot name entry points, shell commands or modules.
"""
from __future__ import annotations

import copy
import json
import math
import re
from typing import Any, Protocol, runtime_checkable

MANIFEST_SCHEMA_VERSION = 1
CAPABILITY_TYPES = {
    "inference_backend", "model_manager", "chat_platform", "event_source",
    "memory_provider", "action_handler", "operator_control",
}
ALLOWED_PERMISSIONS = {
    "inference.local", "models.read", "models.write", "chat.read", "chat.write",
    "events.read", "actions.execute", "memory.read", "memory.write",
    "settings.read", "settings.write", "safety.override",
}


@runtime_checkable
class InferenceBackend(Protocol):
    def health(self) -> dict[str, Any]: ...
    def generate(self, messages: list[dict[str, str]], settings: dict[str, Any]) -> dict[str, Any]: ...


@runtime_checkable
class ModelManager(Protocol):
    def list_models(self) -> list[dict[str, Any]]: ...
    def inspect_model(self, model_id: str) -> dict[str, Any]: ...


@runtime_checkable
class ChatPlatform(Protocol):
    def send_message(self, destination: str, message: str) -> dict[str, Any]: ...


@runtime_checkable
class EventSource(Protocol):
    def health(self) -> dict[str, Any]: ...
    def subscribe(self, events: list[str]) -> dict[str, Any]: ...


@runtime_checkable
class MemoryProvider(Protocol):
    def recall(self, scope: str, query: str) -> list[dict[str, Any]]: ...
    def store(self, scope: str, record: dict[str, Any]) -> None: ...


@runtime_checkable
class ActionHandler(Protocol):
    def list_actions(self) -> list[dict[str, Any]]: ...
    def execute(self, action_id: str, confirmation: str) -> dict[str, Any]: ...


def _validate_config_schema(schema: object) -> None:
    """Accept only bounded JSON data for declarative capability configuration."""
    if not isinstance(schema, dict) or len(schema) > 64:
        raise ValueError("Capability configuration schema must be a bounded declarative object.")
    pending = [(schema, 0)]
    node_count = 0
    while pending:
        item, depth = pending.pop()
        node_count += 1
        if node_count > 512 or depth > 8:
            raise ValueError("Capability configuration schema exceeds structural limits.")
        if isinstance(item, dict):
            if len(item) > 128:
                raise ValueError("Capability configuration schema object is too large.")
            for key, child in item.items():
                if not isinstance(key, str) or len(key) > 128:
                    raise ValueError("Capability configuration schema keys must be bounded strings.")
                pending.append((child, depth + 1))
        elif isinstance(item, list):
            if len(item) > 128:
                raise ValueError("Capability configuration schema array is too large.")
            pending.extend((child, depth + 1) for child in item)
        elif isinstance(item, str):
            if len(item) > 4096:
                raise ValueError("Capability configuration schema string is too large.")
        elif item is None or type(item) is bool:
            continue
        elif type(item) is int:
            if item.bit_length() > 4096:
                raise ValueError("Capability configuration schema integer is too large.")
        elif type(item) is float:
            if not math.isfinite(item):
                raise ValueError("Capability configuration schema numbers must be finite.")
        else:
            raise ValueError("Capability configuration schema must contain only JSON values.")
    try:
        encoded = json.dumps(schema, ensure_ascii=True, allow_nan=False, separators=(",", ":"))
    except (TypeError, ValueError, RecursionError, OverflowError) as exc:
        raise ValueError("Capability configuration schema is not valid bounded JSON data.") from exc
    if len(encoded) > 16 * 1024:
        raise ValueError("Capability configuration schema exceeds the 16 KiB limit.")

def validate_capability_manifest(value: object) -> dict:
    required = {
        "schema_version", "id", "version", "type", "dependencies",
        "config_schema", "compatibility", "permissions", "description", "supported",
    }
    if not isinstance(value, dict) or set(value) != required:
        raise ValueError("Capability manifest has missing or unsupported fields.")
    if type(value["schema_version"]) is not int or value["schema_version"] != MANIFEST_SCHEMA_VERSION:
        raise ValueError("Capability manifest schema version is unsupported.")
    if not isinstance(value["id"], str) or not re.fullmatch(r"[a-z][a-z0-9-]{1,63}", value["id"]):
        raise ValueError("Capability manifest ID is invalid.")
    if not isinstance(value["version"], str) or not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", value["version"]):
        raise ValueError("Capability version must use semantic version format.")
    if not isinstance(value["type"], str) or value["type"] not in CAPABILITY_TYPES:
        raise ValueError("Capability type is unsupported.")
    dependencies = value["dependencies"]
    if not isinstance(dependencies, list) or len(dependencies) > 20:
        raise ValueError("Capability dependencies must be a bounded list.")
    if any(not isinstance(item, str) or not re.fullmatch(r"[a-z][a-z0-9-]{1,63}", item) for item in dependencies):
        raise ValueError("Capability dependency ID is invalid.")
    if len(set(dependencies)) != len(dependencies):
        raise ValueError("Capability dependencies must be unique.")
    if value["id"] in dependencies:
        raise ValueError("A capability cannot depend on itself.")
    _validate_config_schema(value["config_schema"])
    compatibility = value["compatibility"]
    if not isinstance(compatibility, dict) or set(compatibility) != {"minimum_app_version", "maximum_app_version"}:
        raise ValueError("Capability compatibility declaration is invalid.")
    parsed_versions = {}
    for version_key in ("minimum_app_version", "maximum_app_version"):
        version_text = compatibility[version_key]
        if (
            not isinstance(version_text, str)
            or len(version_text) > 32
            or not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version_text)
        ):
            raise ValueError("Capability compatibility versions must use bounded semantic version format.")
        parsed_versions[version_key] = tuple(int(part) for part in version_text.split("."))
    if parsed_versions["minimum_app_version"] > parsed_versions["maximum_app_version"]:
        raise ValueError("Capability minimum app version cannot exceed its maximum.")
    permissions = value["permissions"]
    if not isinstance(permissions, list) or len(permissions) > len(ALLOWED_PERMISSIONS):
        raise ValueError("Capability permissions must be a bounded list.")
    if any(not isinstance(item, str) or item not in ALLOWED_PERMISSIONS for item in permissions) or len(set(permissions)) != len(permissions):
        raise ValueError("Capability requests an unknown or duplicate permission.")
    if not isinstance(value["description"], str) or not value["description"].strip() or len(value["description"]) > 240:
        raise ValueError("Capability description must contain 1–240 characters.")
    if not isinstance(value["supported"], bool):
        raise ValueError("Capability supported flag must be boolean.")
    return copy.deepcopy(value)


_BUILTIN = (
    ("local-inference", "1.0.0", "inference_backend", [], ["inference.local"], "Local llama.cpp inference; no external output."),
    ("model-manager", "1.0.0", "model_manager", [], ["models.read", "models.write"], "Bounded GGUF discovery, inspection and model-volume management."),
    ("native-twitch-connection", "1.0.0", "event_source", [], ["chat.read", "events.read"], "First-party Twitch OAuth, chat transport and EventSub subscriptions."),
    ("twitch-chat-output", "1.0.0", "chat_platform", ["local-inference", "native-twitch-connection"], ["chat.write"], "Permission-gated native Twitch chat output."),
    ("event-reactions", "1.0.0", "event_source", ["native-twitch-connection", "local-inference"], ["events.read", "inference.local", "chat.write"], "Selected native Twitch event-triggered local inference and chat response."),
    ("obs-events", "1.0.0", "event_source", [], ["events.read"], "Optional direct OBS WebSocket event integration."),
    ("native-actions", "1.0.0", "action_handler", [], ["actions.execute"], "First-party Actions, Triggers and Sub-Actions execution engine."),
    ("viewer-memory", "1.0.0", "memory_provider", [], ["memory.read", "memory.write"], "Owner-controlled, isolated per-viewer memory."),
    ("stream-memory", "1.0.0", "memory_provider", [], ["memory.read", "memory.write"], "Temporary anonymous stream context."),
    ("proactive-messages", "1.0.0", "chat_platform", ["local-inference", "native-twitch-connection", "twitch-chat-output"], ["inference.local", "chat.write"], "Rate-limited proactive native Twitch chat output."),
    ("offline-test", "1.0.0", "operator_control", ["local-inference"], ["inference.local"], "Local previews with external effects suppressed."),
    ("emergency-stop", "1.0.0", "operator_control", [], ["safety.override"], "Persistent outbound-effect override."),
)


def builtin_capability_manifests() -> list[dict]:
    manifests = []
    for identifier, version, kind, dependencies, permissions, description in _BUILTIN:
        manifests.append(validate_capability_manifest({
            "schema_version": MANIFEST_SCHEMA_VERSION,
            "id": identifier,
            "version": version,
            "type": kind,
            "dependencies": list(dependencies),
            "config_schema": {},
            "compatibility": {"minimum_app_version": "1.0.0", "maximum_app_version": "1.99.99"},
            "permissions": list(permissions),
            "description": description,
            "supported": True,
        }))
    ids = {item["id"] for item in manifests}
    for item in manifests:
        if any(dependency not in ids for dependency in item["dependencies"]):
            raise ValueError("Built-in capability manifest references an unknown dependency.")
    return manifests
