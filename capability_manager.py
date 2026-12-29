"""Versioned read-only capability registry and dependency/status explanation."""
from __future__ import annotations

import json
import math

from capability_contracts import builtin_capability_manifests

_BUILTIN_MANIFESTS = {item["id"]: item for item in builtin_capability_manifests()}


MANIFEST_VERSION = 1

# A capability is presented as supported only when both an implementation
# boundary and a dedicated regression-test module are explicitly registered.
_IMPLEMENTATION_EVIDENCE = {
    "local-inference": {"module": "llama_runtime.py", "tests": "tests/test_llama_runtime.py"},
    "model-manager": {"module": "model_manager.py", "tests": "tests/test_model_manager.py"},
    "native-twitch-connection": {"module": "streamerbot_connection.py", "tests": "tests/test_streamerbot_connection.py"},
    "twitch-chat-output": {"module": "headless_runtime.py", "tests": "tests/test_headless_runtime.py"},
    "event-reactions": {"module": "headless_runtime.py", "tests": "tests/test_headless_runtime.py"},
    "obs-events": {"module": "headless_runtime.py", "tests": "tests/test_headless_runtime.py"},
    "native-actions": {"module": "headless_runtime.py", "tests": "tests/test_headless_runtime.py"},
    "viewer-memory": {"module": "viewer_memory.py", "tests": "tests/test_viewer_memory.py"},
    "stream-memory": {"module": "headless_runtime.py", "tests": "tests/test_headless_runtime.py"},
    "proactive-messages": {"module": "headless_runtime.py", "tests": "tests/test_headless_runtime.py"},
    "offline-test": {"module": "headless_runtime.py", "tests": "tests/test_headless_runtime.py"},
    "emergency-stop": {"module": "safety_controls.py", "tests": "tests/test_safety_controls.py"},
}


def capability_support_evidence(identifier: str) -> dict | None:
    manifest = _BUILTIN_MANIFESTS.get(identifier)
    evidence = _IMPLEMENTATION_EVIDENCE.get(identifier)
    if not manifest or manifest.get("supported", True) is not True or not evidence:
        return None
    return dict(evidence)


def capability_is_supported(identifier: str) -> bool:
    return capability_support_evidence(identifier) is not None


_MAX_SETTINGS_JSON_BYTES = 64 * 1024
_MAX_SETTINGS_JSON_NODES = 4096
_MAX_EVENT_COUNT = 4096


def _bounded_json(value: object, default: object) -> object:
    if isinstance(value, str):
        if len(value.encode("utf-8", errors="replace")) > _MAX_SETTINGS_JSON_BYTES:
            return default
        try:
            value = json.loads(value)
        except (TypeError, ValueError, RecursionError):
            return default
    if not isinstance(value, (dict, list)):
        return default
    pending = [(value, 0)]
    nodes = 0
    while pending:
        current, depth = pending.pop()
        nodes += 1
        if nodes > _MAX_SETTINGS_JSON_NODES or depth > 8:
            return default
        if isinstance(current, dict):
            if len(current) > 512 or any(not isinstance(key, str) or len(key) > 128 for key in current):
                return default
            pending.extend((child, depth + 1) for child in current.values())
        elif isinstance(current, list):
            if len(current) > 512:
                return default
            pending.extend((child, depth + 1) for child in current)
        elif not (current is None or type(current) in (str, int, float, bool)):
            return default
        elif isinstance(current, float) and not math.isfinite(current):
            return default
        elif isinstance(current, str) and len(current) > 4096:
            return default
    return value


def _json_list(value: object) -> list:
    result = _bounded_json(value, [])
    if not isinstance(result, list) or len(result) > 256:
        return []
    if any(not isinstance(item, str) or not item or len(item) > 128 for item in result):
        return []
    return result


def _event_count(value: object) -> int:
    result = _bounded_json(value, {})
    if isinstance(result, dict):
        collections = result.values()
    elif isinstance(result, list):
        collections = (result,)
    else:
        return 0
    total = 0
    for collection in collections:
        if isinstance(collection, list):
            total += len(collection)
            if total >= _MAX_EVENT_COUNT:
                return _MAX_EVENT_COUNT
    return total


def build_capability_manifest(
    settings: dict, llama: dict, streamerbot: dict, runtime: dict,
    discovery: dict, emergency_stop: bool,
) -> dict:
    inference_ready = llama.get("connected") is True
    bot_ready = runtime.get("connected") is True
    offline = settings.get("offline_mode") is True
    chat_permission = settings.get("chat_output_enabled", True) is True
    action_permission = settings.get("action_execution_enabled") is True
    event_permission = settings.get("event_reactions_enabled") is True
    action_ids = _json_list(settings.get("action_allowlist_json", "[]"))
    event_count = _event_count(settings.get("stream_events_json", "{}"))
    selected_response_count = _event_count(settings.get("event_response_events_json", "{}"))
    discovered = discovery.get("capabilities", {}) if isinstance(discovery, dict) else {}
    # Bound work before sorting; discovery is informational and must not let an
    # unexpectedly large provider payload monopolize manifest generation.
    discovered_names = []
    if isinstance(discovered, dict):
        for key in discovered:
            discovered_names.append(str(key)[:128])
            if len(discovered_names) == 100:
                break
    names = sorted(discovered_names)
    items = []

    def add(
        identifier, title, enabled, available, dependencies, control, description,
        blocked=None, *, configured=True, disconnected=False, blocked_by_policy=False, permission_scope="read-only",
        health_state="healthy", last_successful_operation=None,
    ):
        manifest = _BUILTIN_MANIFESTS.get(identifier, {})
        supported = capability_is_supported(identifier)
        if not supported:
            state = "unsupported"
        elif health_state == "unhealthy":
            state = "unhealthy"
        elif not configured:
            state = "not_configured"
        elif not enabled:
            state = "disabled"
        elif blocked_by_policy:
            state = "blocked"
        elif disconnected and not available:
            state = "disconnected"
        elif not available:
            state = "unavailable"
        else:
            state = "active"
        items.append({
            "id": identifier,
            "manifest_version": manifest.get("schema_version", MANIFEST_VERSION),
            "capability_version": manifest.get("version", "unknown"),
            "capability_type": manifest.get("type", "unknown"),
            "compatibility": manifest.get("compatibility", {}),
            "required_permissions": manifest.get("permissions", []),
            "title": title,
            "state": state,
            "supported": supported,
            "implementation_evidence": capability_support_evidence(identifier) or {},
            "configured": bool(configured),
            "enabled": bool(enabled),
            "available": bool(available),
            "health": health_state,
            "dependencies": dependencies,
            "control": control,
            "permission_scope": permission_scope,
            "last_successful_operation": last_successful_operation,
            "description": description,
            "blocked_reason": blocked or "",
        })

    add("local-inference", "Local llama.cpp inference", True, inference_ready, [],
        "Models", "Local model server readiness and loaded model availability.",
        "llama.cpp is not reporting a ready loaded model." if not inference_ready else "",
        permission_scope="local inference; no external output")
    add("model-manager", "GGUF model manager", True, True, [],
        "Models", "Repository inspection, GGUF downloads, integrity checks and model selection.",
        permission_scope="model-volume writes through the bounded model manager")
    add("twitch-chat-output", "Native Twitch chat output", chat_permission,
        inference_ready and bot_ready and not emergency_stop and not offline,
        ["local-inference", "native-twitch-connection"], "Central permissions",
        "Replies are sent only when chat output is allowed, runtime is connected and no safety override is active.",
        "Emergency stop is active." if emergency_stop else ("Offline Test Mode is active." if offline else "Inference or native Twitch connection is unavailable."),
        configured=bool(str(settings.get("bot_login", "saint_prototype_nr5")).strip()) and bool(str(settings.get("send_platform", "twitch")).strip()),
        permission_scope="public chat messages; gated by central permission and emergency stop",
        disconnected=not bot_ready, blocked_by_policy=emergency_stop or offline)
    streamerbot_health = "unhealthy" if streamerbot.get("connected") is True and discovery.get("status") == "failed" else "healthy"
    add("native-twitch-connection", "Streamer.bot connection", True,
        streamerbot.get("connected") is True, [], "Streamer.bot",
        "Authenticated WebSocket and subscription readiness.",
        "Streamer.bot WebSocket is not reachable or authenticated.",
        configured=True, disconnected=streamerbot.get("connected") is not True,
        permission_scope="read integration state; outbound actions are separately gated",
        health_state=streamerbot_health)
    add("event-reactions", "Native Twitch event reactions", event_permission and selected_response_count > 0,
        bot_ready and event_count > 0 and (offline or (not emergency_stop and chat_permission)),
        ["native-twitch-connection"], "Central permissions",
        f"{selected_response_count} response event(s) configured; {event_count} subscribed event(s).",
        "Emergency stop is active." if emergency_stop else "Enable event reactions and select response events.",
        configured=event_count > 0 and selected_response_count > 0,
        permission_scope="selected event-triggered local inference; outbound effects remain separately gated",
        disconnected=not bot_ready, blocked_by_policy=emergency_stop)
    add("obs-events", "OBS event integration", event_count > 0 and bot_ready,
        bot_ready and event_count > 0, ["native-twitch-connection"], "Streamer.bot",
        "OBS and other subscribed events are delivered through Streamer.bot.",
        "No event subscriptions are configured." if event_count == 0 else "Streamer.bot is disconnected.",
        configured=event_count > 0, disconnected=not bot_ready,
        permission_scope="read subscribed OBS/Streamer.bot events")
    add("native-actions", "Allowlisted Streamer.bot actions", action_permission and bool(action_ids),
        bot_ready and bool(action_ids) and not emergency_stop and not offline,
        ["native-twitch-connection"], "Central permissions",
        f"{len(action_ids)} allowlisted action(s); each execution requires explicit confirmation.",
        "Emergency stop or Offline Test Mode blocks actions." if emergency_stop or offline else "No allowlisted actions or Streamer.bot connection.",
        configured=bool(action_ids), disconnected=not bot_ready,
        permission_scope="explicit allowlisted actions only; typed confirmation required",
        blocked_by_policy=emergency_stop or offline)
    add("viewer-memory", "Viewer memory", settings.get("viewer_memory_enabled") is True,
        True, [], "Central permissions", "Owner-controlled viewer memory with configured retention.",
        permission_scope="per-viewer memory writes; owner-controlled and retention-limited")
    add("stream-memory", "Temporary stream memory", settings.get("stream_memory_enabled") is True,
        True, [], "Central permissions", "Ephemeral stream topic and context memory.",
        permission_scope="anonymous temporary stream context")
    add("proactive-messages", "Proactive messages", settings.get("proactive_enabled") is True,
        inference_ready and bot_ready and chat_permission and not offline and not emergency_stop,
        ["local-inference", "native-twitch-connection", "twitch-chat-output"], "Central permissions",
        "Rate-limited proactive chat output; disabled by default.",
        "Blocked by chat output, Offline Test Mode or emergency stop." if not chat_permission or offline or emergency_stop else "Inference or native Twitch connection is unavailable.",
        permission_scope="public proactive chat; rate-limited and independently permission-gated",
        disconnected=not bot_ready, blocked_by_policy=emergency_stop or offline or not chat_permission)
    add("offline-test", "Offline Test Mode", offline, True, [], "System",
        "Local previews and event reactions without public chat or external actions.",
        permission_scope="local preview only; no external effects")
    add("emergency-stop", "Global emergency stop", emergency_stop, True, [], "System",
        "Persistent operator override blocking all outbound chat and external actions.",
        permission_scope="global outbound-effect override")

    catalogue = []
    for item in _BUILTIN_MANIFESTS.values():
        entry = dict(item)
        entry["supported"] = capability_is_supported(item["id"])
        entry["implementation_evidence"] = capability_support_evidence(item["id"]) or {}
        catalogue.append(entry)
    return {
        "manifest_version": MANIFEST_VERSION,
        "manifest_catalogue": catalogue,
        "discovery_status": discovery.get("status", "unknown") if isinstance(discovery, dict) else "unknown",
        "discovered_capability_names": names,
        "capabilities": items,
        "safe_to_inspect": True,
        "execution_policy": "Capabilities are descriptive metadata only; no manifest can invoke shell commands or grant permissions.",
    }
