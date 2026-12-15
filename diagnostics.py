"""Privacy-safe, read-only diagnostics aggregation for the dashboard."""
from __future__ import annotations

from collections import deque
from datetime import datetime, timezone
import os
from pathlib import Path
import shutil
import stat
from typing import Any


def _safe_component_error(value: Any) -> str:
    if not isinstance(value, str) or not value:
        return ""
    # Do not return exception text: it can contain private paths, URLs or tokens.
    return value.split(":", 1)[0][:80]


def _resource_snapshot(data_dir: Path, model_dir: Path) -> dict:
    resources: dict[str, Any] = {}
    try:
        resources["load_average_1m"] = round(os.getloadavg()[0], 2)
    except (AttributeError, OSError):
        resources["load_average_1m"] = None
    try:
        usage = shutil.disk_usage(data_dir)
        resources["application_data_disk"] = {
            "total_bytes": usage.total, "used_bytes": usage.used, "free_bytes": usage.free,
        }
    except OSError:
        resources["application_data_disk"] = None
    try:
        usage = shutil.disk_usage(model_dir)
        resources["model_disk"] = {
            "total_bytes": usage.total, "used_bytes": usage.used, "free_bytes": usage.free,
        }
    except OSError:
        resources["model_disk"] = None
    for name, path in (
        ("container_memory_current_bytes", Path("/sys/fs/cgroup/memory.current")),
        ("container_memory_limit_bytes", Path("/sys/fs/cgroup/memory.max")),
    ):
        try:
            raw = path.read_text(encoding="ascii").strip()
            resources[name] = None if raw == "max" else int(raw)
        except (OSError, ValueError):
            resources[name] = None
    return resources


def _recent_audit_events(audit_file: Path, limit: int = 20) -> list[dict]:
    events = deque(maxlen=limit)
    try:
        info = audit_file.lstat()
        if not stat.S_ISREG(info.st_mode) or audit_file.is_symlink():
            return []
        with audit_file.open("r", encoding="utf-8") as handle:
            for line in handle:
                try:
                    record = __import__("json").loads(line)
                except (ValueError, TypeError):
                    continue
                if not isinstance(record, dict):
                    continue
                event = record.get("event")
                timestamp = record.get("timestamp")
                if isinstance(event, str) and len(event) <= 80:
                    events.append({"timestamp": timestamp if isinstance(timestamp, str) else "", "event": event})
    except OSError:
        return []
    return list(events)


def build_diagnostics(
    *,
    runtime: dict | None,
    llama: dict,
    streamerbot: dict,
    capabilities: dict,
    data_dir: Path,
    model_dir: Path,
    audit_file: Path,
) -> dict:
    runtime = runtime if isinstance(runtime, dict) else {}
    caps = capabilities.get("capabilities", {}) if isinstance(capabilities, dict) else {}
    if not isinstance(caps, dict):
        caps = {}
    capability_states = {
        str(name): str(value.get("status", "unknown"))
        for name, value in caps.items() if isinstance(value, dict)
    }
    llama_ready = llama.get("connected") is True
    streamerbot_reachable = streamerbot.get("connected") is True
    runtime_running = runtime.get("running") is True
    runtime_connected = runtime.get("connected") is True
    components = {
        "backend": {"state": "healthy", "detail": "Dashboard API is responding."},
        "llama_cpp": {
            "state": "ready" if llama_ready else str(llama.get("state", "unavailable")),
            "reachable": llama.get("reachable") is True,
            "model_count": len(llama.get("models", [])) if isinstance(llama.get("models"), list) else 0,
        },
        "streamerbot_socket": {
            "state": "connected" if streamerbot_reachable else "disconnected",
            "target": str(streamerbot.get("target", ""))[:120],
        },
        "chatbot_runtime": {
            "state": "connected" if runtime_running and runtime_connected else (
                "running_disconnected" if runtime_running else "stopped"
            ),
            "offline_mode": runtime.get("offline_mode") is True,
            "capability_status": str(runtime.get("capability_status", "unknown"))[:40],
            "handled_events": int(runtime.get("handled_events", 0) or 0),
            "replies_sent": int(runtime.get("replies_sent", 0) or 0),
            "dropped_events": int(runtime.get("dropped_events", 0) or 0),
            "generation_active": runtime.get("generation_active") is True,
            "last_error_type": _safe_component_error(runtime.get("last_error")),
        },
        "streamerbot_capabilities": {
            "state": str(capabilities.get("status", "unknown"))[:40] if isinstance(capabilities, dict) else "unknown",
            "endpoints": capability_states,
        },
    }
    warnings = []
    if not llama_ready:
        warnings.append("llama.cpp is not reporting a loaded model. Check model selection and inference-container readiness.")
    if not streamerbot_reachable:
        warnings.append("The Streamer.bot WebSocket port is not reachable from the backend. Check the URL, host and port.")
    if runtime_running and not runtime_connected:
        warnings.append("The chatbot runtime is running but Streamer.bot is not connected; check authentication and reconnect status.")
    if not runtime_running:
        warnings.append("The chatbot runtime is stopped. Start it only when you are ready for normal event handling.")
    if runtime.get("last_error"):
        warnings.append("The runtime has recorded an error. The error type is shown without exposing private message contents.")
    states = [item["state"] for item in components.values()]
    overall = "healthy" if llama_ready and streamerbot_reachable and runtime_running and runtime_connected else "degraded"
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "overall": overall,
        "components": components,
        "resources": _resource_snapshot(Path(data_dir), Path(model_dir)),
        "recent_events": _recent_audit_events(Path(audit_file)),
        "warnings": warnings,
        "privacy": "Diagnostic output excludes credentials, tokens, viewer identifiers, chat text and raw exception messages.",
        "read_only": True,
    }
