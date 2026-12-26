"""Privacy-safe, read-only diagnostics aggregation for the dashboard."""
from __future__ import annotations

from collections import deque
from datetime import datetime, timezone
import json
import math
import os
import re
from pathlib import Path
import shutil
import stat
from typing import Any
from urllib.parse import urlsplit


def _safe_nonnegative_int(value: Any) -> int:
    """Accept only already-typed nonnegative counters from runtime snapshots."""
    return value if isinstance(value, int) and not isinstance(value, bool) and value >= 0 else 0


def _memory_pressure_exceeded(current: Any, limit: Any) -> bool:
    """Compare container memory pressure without lossy or overflowing float division."""
    if (
        isinstance(current, bool) or not isinstance(current, int) or current < 0
        or isinstance(limit, bool) or not isinstance(limit, int) or limit <= 0
    ):
        return False
    return current * 10 > limit * 9


def _safe_timestamp(value: Any, fallback: str) -> str:
    """Expose only bounded ISO-8601 timestamps, never arbitrary metadata text."""
    if not isinstance(value, str) or not value or len(value) > 64:
        return fallback
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return fallback
    return value if parsed.tzinfo is not None and parsed.utcoffset() is not None else fallback


def _safe_component_error(value: Any) -> str:
    if not isinstance(value, str) or not value:
        return ""
    # Do not return exception text: it can contain private paths, URLs or tokens.
    prefix = value.split(":", 1)[0].strip()
    return prefix[:80] if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*(?:Error|Exception)", prefix) else "RuntimeError"


def _safe_connection_target(value: Any) -> str:
    """Expose only a connection host/port; never echo URL credentials or paths."""
    if not isinstance(value, str) or not value.strip() or len(value) > 2048:
        return "configured" if value else ""
    candidate = value.strip()
    try:
        parsed = urlsplit(candidate if "://" in candidate else f"//{candidate}")
        host = parsed.hostname
        if not host:
            return "configured"
        port = parsed.port
    except ValueError:
        return "configured"
    safe_host = f"[{host}]" if ":" in host and not host.startswith("[") else host
    return f"{safe_host}:{port}" if port is not None else safe_host



def _safe_hardware_label(value: Any, fallback: str) -> str:
    """Keep useful hardware labels without exposing arbitrary metadata or secrets."""
    if not isinstance(value, str):
        return fallback
    candidate = value.strip()
    if (
        not candidate or len(candidate) > 120
        or any(ord(char) < 32 or ord(char) == 127 for char in candidate)
        or any(marker in candidate.casefold() for marker in (
            "://", "token", "password", "secret", "credential", "authorization", "api_key", "private_key", "bearer"
        ))
        or any(char in candidate for char in "=@")
    ):
        return fallback
    return candidate


def _safe_inference_summary(value: Any) -> dict | None:
    """Expose tuning values without leaking selected hardware UUIDs or unknown fields."""
    if not isinstance(value, dict):
        return None
    summary = {}
    allowed_values = {
        "backend_mode": {"auto", "cpu", "cuda"},
        "tuning_mode": {"automatic", "manual"},
    }
    for key, allowed in allowed_values.items():
        item = value.get(key)
        if isinstance(item, str) and item in allowed:
            summary[key] = item
    for key in ("context_size", "cpu_threads", "gpu_layers", "parallel"):
        item = value.get(key)
        if isinstance(item, int) and not isinstance(item, bool) and item >= 0:
            summary[key] = item
    return summary


def _resource_snapshot(data_dir: Path, model_dir: Path) -> dict:
    resources: dict[str, Any] = {}
    try:
        load_average = os.getloadavg()[0]
        resources["load_average_1m"] = (
            round(load_average, 2)
            if isinstance(load_average, (int, float))
            and not isinstance(load_average, bool)
            and math.isfinite(load_average)
            and load_average >= 0
            else None
        )
    except (AttributeError, OSError, TypeError, ValueError, OverflowError):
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
            raw = path.read_text(encoding="ascii")
            if raw.endswith("\n"):
                raw = raw[:-1]
            if raw == "max" and name == "container_memory_limit_bytes":
                value = None
            elif len(raw) <= 20 and re.fullmatch(r"[0-9]+", raw):
                value = int(raw)
                if value > 18446744073709551615:
                    value = None
                if name == "container_memory_limit_bytes" and value == 0:
                    value = None
            else:
                value = None
            resources[name] = value
        except (OSError, ValueError):
            resources[name] = None
    return resources


def _recent_audit_events(audit_file: Path, limit: int = 20, max_bytes: int = 256 * 1024) -> list[dict]:
    """Read only a bounded tail of the audit log; diagnostics must stay cheap on long-lived installs."""
    if isinstance(limit, bool) or not isinstance(limit, int):
        limit = 20
    if isinstance(max_bytes, bool) or not isinstance(max_bytes, int):
        max_bytes = 256 * 1024
    limit = min(max(limit, 0), 100)
    max_bytes = min(max(max_bytes, 1), 1024 * 1024)
    if limit == 0:
        return []
    events = deque(maxlen=limit)
    flags = os.O_RDONLY | getattr(os, "O_CLOEXEC", 0) | getattr(os, "O_NOFOLLOW", 0)
    descriptor = None
    try:
        descriptor = os.open(audit_file, flags)
        info = os.fstat(descriptor)
        if not stat.S_ISREG(info.st_mode):
            return []
        start = max(0, info.st_size - max_bytes)
        with os.fdopen(descriptor, "rb") as handle:
            descriptor = None
            handle.seek(start)
            raw = handle.read(max_bytes)
        if start:
            # The first line may begin before the bounded tail; discard it.
            newline = raw.find(b"\n")
            if newline < 0:
                return []
            raw = raw[newline + 1:]
        for line in raw.splitlines():
            if not line or len(line) > 16 * 1024:
                continue
            try:
                record = json.loads(line)
            except (ValueError, TypeError, UnicodeDecodeError):
                continue
            if not isinstance(record, dict):
                continue
            event = record.get("event")
            timestamp = record.get("timestamp")
            # Audit event names are identifiers, not a free-form metadata channel.
            # Reject arbitrary text so private values cannot enter the safe report.
            if not isinstance(event, str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_.-]{0,79}", event):
                continue
            safe_timestamp = ""
            if isinstance(timestamp, str) and len(timestamp) <= 64:
                try:
                    parsed_timestamp = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
                    if parsed_timestamp.tzinfo is not None:
                        safe_timestamp = timestamp
                except ValueError:
                    pass
            events.append({"timestamp": safe_timestamp, "event": event})
    except (OSError, ValueError):
        return []
    finally:
        if descriptor is not None:
            os.close(descriptor)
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
    analytics: dict | None = None,
    hardware: dict | None = None,
) -> dict:
    runtime = runtime if isinstance(runtime, dict) else {}
    llama = llama if isinstance(llama, dict) else {}
    streamerbot = streamerbot if isinstance(streamerbot, dict) else {}
    capabilities = capabilities if isinstance(capabilities, dict) else {}
    caps = capabilities.get("capabilities", {})
    if not isinstance(caps, dict):
        caps = {}
    capability_states = {}
    for name, value in caps.items():
        if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_.-]{0,63}", name) or not isinstance(value, dict):
            continue
        status = value.get("status", "unknown")
        if not isinstance(status, str) or status not in {
            "ok", "ready", "supported", "unsupported", "unauthorized",
            "degraded", "failed", "unknown",
        }:
            continue
        capability_states[name] = status
    llama_ready = llama.get("connected") is True
    streamerbot_reachable = streamerbot.get("connected") is True
    runtime_running = runtime.get("running") is True
    runtime_connected = runtime.get("connected") is True
    provider_health = runtime.get("provider_registry", [])
    if not isinstance(provider_health, list):
        provider_health = []
    native_provider_states = []
    for provider in provider_health[:64]:
        if not isinstance(provider, dict):
            continue
        provider_name = provider.get("provider")
        state = provider.get("state")
        if (isinstance(provider_name, str) and provider_name.casefold() not in {"streamerbot", "streamer.bot", "compatibility"}
                and isinstance(state, str) and state in {"registered", "connecting", "connected", "reconnecting", "handoff", "disconnecting", "error"}):
            error_detail = provider.get("last_error_detail")
            if not isinstance(error_detail, dict):
                error_detail = {}
            error_category = error_detail.get("category")
            if error_category not in {
                "authentication", "authorization", "rate_limit", "unavailable",
                "invalid_request", "conflict", "internal",
            }:
                error_category = ""
            error_code = error_detail.get("code")
            if (not isinstance(error_code, str)
                    or not re.fullmatch(r"[A-Za-z0-9_.-]{1,96}", error_code)):
                error_code = ""
            retryable = error_detail.get("retryable")
            row = {
                "provider": provider_name[:64],
                "platform": provider.get("platform")[:64] if isinstance(provider.get("platform"), str) else "unknown",
                "state": state,
                "ownership_retained": provider.get("ownership_retained") is True,
                "last_operation": provider.get("last_operation") if isinstance(provider.get("last_operation"), str) and provider.get("last_operation") in {"register", "connect", "disconnect", "unregister"} else "unknown",
                "last_error": _safe_component_error(provider.get("last_error")),
                "error_category": error_category,
                "error_code": error_code,
                "error_retryable": retryable if type(retryable) is bool else None,
            }
            transport = provider.get("adapter_diagnostics")
            if isinstance(transport, dict) and transport.get("transport") == "eventsub":
                transport_state = transport.get("state")
                shutdown_detail = transport.get("shutdown_detail")
                worker_alive = transport.get("worker_alive")
                registered = transport.get("registered_socket_count")
                pending = transport.get("pending_socket_close_count")
                if (transport_state in {"connecting", "awaiting_welcome", "subscribing",
                                        "connected", "reconnecting", "stopping", "stopped",
                                        "authorization_revoked", "authorization_error",
                                        "unavailable", "unknown"}
                        and shutdown_detail in {"socket_close_pending", "worker_stopping",
                                                "stopped", "none", "unknown"}
                        and type(worker_alive) is bool
                        and type(registered) is int and 0 <= registered <= 1024
                        and type(pending) is int and 0 <= pending <= 1024):
                    row["transport_diagnostics"] = {
                        "transport": "eventsub",
                        "state": transport_state,
                        "worker_alive": worker_alive,
                        "registered_socket_count": registered,
                        "pending_socket_close_count": pending,
                        "shutdown_detail": shutdown_detail,
                    }
            native_provider_states.append(row)
    native_provider_connected = any(item["state"] == "connected" for item in native_provider_states)
    native_provider_failures = [item for item in native_provider_states if item["state"] == "error"]
    provider_connected = native_provider_connected or streamerbot_reachable

    # Capability discovery is provider-owned code. Publish only validated
    # identifiers and closed state labels; omit free-form reasons entirely.
    provider_capability_rows = runtime.get("provider_capabilities", [])
    if not isinstance(provider_capability_rows, list):
        provider_capability_rows = []
    native_capability_providers = []
    capability_totals = {"supported": 0, "unsupported": 0, "unknown": 0}
    failed_capability_inventories = 0
    for provider in provider_capability_rows[:64]:
        if not isinstance(provider, dict):
            continue
        provider_name = provider.get("provider")
        platform_name = provider.get("platform")
        account_id = provider.get("account_id")
        if (not isinstance(provider_name, str) or not provider_name or len(provider_name) > 64
                or not isinstance(platform_name, str) or not platform_name or len(platform_name) > 48
                or not isinstance(account_id, str) or not account_id or len(account_id) > 256):
            continue
        inventory_status = provider.get("status")
        if inventory_status not in {"available", "failed"}:
            inventory_status = "failed"
        safe_capabilities = []
        if inventory_status == "available":
            raw_capabilities = provider.get("capabilities", [])
            if not isinstance(raw_capabilities, list):
                inventory_status = "failed"
            else:
                for capability in raw_capabilities[:128]:
                    if not isinstance(capability, dict):
                        continue
                    name = capability.get("name")
                    state = capability.get("state")
                    if (not isinstance(name, str) or not name or len(name) > 80
                            or state not in {"supported", "unsupported", "unknown"}):
                        continue
                    safe_capabilities.append({"name": name, "state": state})
                    capability_totals[state] += 1
        if inventory_status == "failed":
            failed_capability_inventories += 1
        native_capability_providers.append({
            "provider": provider_name,
            "platform": platform_name,
            "account_id": account_id,
            "status": inventory_status,
            "capabilities": safe_capabilities,
        })
    components = {
        "backend": {"state": "healthy", "detail": "Dashboard API is responding."},
        "llama_cpp": {
            "state": "ready" if llama_ready else (
                llama.get("state") if isinstance(llama.get("state"), str) and llama.get("state") in {"unavailable", "disconnected", "error", "starting", "loading", "stopped"} else "unavailable"
            ),
            "reachable": llama.get("reachable") is True,
            "model_count": len(llama.get("models", [])) if isinstance(llama.get("models"), list) else 0,
        },
        "streamerbot_socket": {
            "state": "connected" if streamerbot_reachable else ("optional_disconnected" if native_provider_connected else "disconnected"),
            "required": not native_provider_connected,
            "target": _safe_connection_target(streamerbot.get("target", "")),
        },
        "chatbot_runtime": {
            "state": "connected" if runtime_running and (runtime_connected or native_provider_connected) else (
                "running_disconnected" if runtime_running else "stopped"
            ),
            "provider_connected": provider_connected,
            "offline_mode": runtime.get("offline_mode") is True,
            "capability_status": runtime.get("capability_status") if isinstance(runtime.get("capability_status"), str) and runtime.get("capability_status") in {"ok", "ready", "supported", "unsupported", "unauthorized", "degraded", "failed", "unknown"} else "unknown",
            "handled_events": _safe_nonnegative_int(runtime.get("handled_events")),
            "replies_sent": _safe_nonnegative_int(runtime.get("replies_sent")),
            "dropped_events": _safe_nonnegative_int(runtime.get("dropped_events")),
            "generation_active": runtime.get("generation_active") is True,
            "context_messages": _safe_nonnegative_int(runtime.get("conversation_context_messages")),
            "context_characters": _safe_nonnegative_int(runtime.get("conversation_context_characters")),
            "stream_memory_topics": _safe_nonnegative_int(runtime.get("stream_memory_topics")),
            "transcript_bytes": _safe_nonnegative_int(runtime.get("transcript_bytes")),
            "last_error_type": _safe_component_error(runtime.get("last_error")),
            "event_queue": {
                "depth": _safe_nonnegative_int(runtime.get("event_queue_depth")),
                "capacity": _safe_nonnegative_int(runtime.get("event_queue_capacity")),
                "primary_depth": _safe_nonnegative_int(runtime.get("event_queue_primary_depth")),
                "primary_capacity": _safe_nonnegative_int(runtime.get("event_queue_primary_capacity")),
                "overflow_depth": _safe_nonnegative_int(runtime.get("event_queue_overflow_depth")),
                "overflow_capacity": _safe_nonnegative_int(runtime.get("event_queue_overflow_capacity")),
                "utilization_percent": 0.0,
                "pressure": "unknown",
                "saturated": False,
            },
            "overflow_admitted_events": _safe_nonnegative_int(runtime.get("overflow_admitted_events")),
            "overflow_dropped_events": _safe_nonnegative_int(runtime.get("overflow_dropped_events")),
            "stale_connection_events": _safe_nonnegative_int(runtime.get("stale_connection_events")),
            "event_consumer_errors": _safe_nonnegative_int(runtime.get("event_consumer_errors")),
            "event_execution": {
                "failures": consumer_errors,
                "failure_types": consumer_error_types,
            },
            "output_delivery": {"observed": 0, "sent": 0, "retryable_failure": 0,
                                "permanent_failure": 0, "unknown": 0, "rejected": 0},
        },
        "native_providers": {
            "state": "degraded" if native_provider_failures else (
                "connected" if native_provider_connected else ("degraded" if native_provider_states else "unavailable")
            ),
            "providers": native_provider_states,
            "failures": {
                "count": len(native_provider_failures),
                "retryable": sum(item["error_retryable"] is True for item in native_provider_failures),
                "non_retryable": sum(item["error_retryable"] is False for item in native_provider_failures),
                "unclassified": sum(not item["error_category"] for item in native_provider_failures),
            },
        },
        "native_provider_capabilities": {
            "state": "degraded" if failed_capability_inventories else (
                "available" if native_capability_providers else "unavailable"
            ),
            "provider_count": len(native_capability_providers),
            "failed_inventories": failed_capability_inventories,
            "totals": capability_totals,
            "providers": native_capability_providers,
        },
        "streamerbot_capabilities": {
            "state": capabilities.get("status") if isinstance(capabilities.get("status"), str) and capabilities.get("status") in {"ok", "ready", "degraded", "failed", "unknown"} else "unknown",
            "endpoints": capability_states,
        },
        "native_actions": {"state": "unknown", "scheduler": {}, "history": {}, "timers": {}},
    }
    # Runtime snapshots are treated as untrusted diagnostic input. Publish only
    # validated counters and fixed status labels; never echo provider detail text.
    queue_depth = _safe_nonnegative_int(runtime.get("event_queue_depth"))
    queue_capacity = _safe_nonnegative_int(runtime.get("event_queue_capacity"))
    queue_ratio = (queue_depth / queue_capacity) if queue_capacity else 0.0
    reported_utilization = runtime.get("event_queue_utilization")
    if (isinstance(reported_utilization, (int, float))
            and not isinstance(reported_utilization, bool)
            and math.isfinite(reported_utilization)
            and 0.0 <= reported_utilization <= 1.0):
        queue_ratio = float(reported_utilization)
    queue_pressure = runtime.get("event_queue_pressure")
    if not isinstance(queue_pressure, str) or queue_pressure not in {
        "normal", "primary_full", "overflowing", "saturated",
    }:
        queue_pressure = (
            "saturated" if queue_capacity and queue_depth >= queue_capacity
            else "overflowing" if _safe_nonnegative_int(runtime.get("event_queue_overflow_depth")) > 0
            else "primary_full" if _safe_nonnegative_int(runtime.get("event_queue_primary_capacity")) > 0
                and _safe_nonnegative_int(runtime.get("event_queue_primary_depth")) >= _safe_nonnegative_int(runtime.get("event_queue_primary_capacity"))
            else "normal" if queue_capacity else "unknown"
        )
    consumer_errors = _safe_nonnegative_int(runtime.get("event_consumer_errors"))
    raw_consumer_types = runtime.get("event_consumer_error_types", {})
    if not isinstance(raw_consumer_types, dict):
        raw_consumer_types = {}
    consumer_error_types: dict[str, int] = {}
    for error_name, count in list(raw_consumer_types.items())[:12]:
        if isinstance(error_name, str) and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,63}", error_name):
            safe_count = _safe_nonnegative_int(count)
            if safe_count:
                consumer_error_types[error_name] = safe_count
    overflow_dropped = _safe_nonnegative_int(runtime.get("overflow_dropped_events"))
    output_rows = runtime.get("output_diagnostics", [])
    if not isinstance(output_rows, list):
        output_rows = []
    output_counts = {"observed": 0, "sent": 0, "retryable_failure": 0,
                     "permanent_failure": 0, "unknown": 0, "rejected": 0}
    allowed_output_reasons = {
        "provider_confirmed", "provider_rejected", "provider_exception",
        "provider_capability_exception", "authorization_blocked",
        "provider_disconnected", "provider_unsupported",
        "provider_changed_before_delivery", "provider_changed_before_moderation",
    }
    reason_counts: dict[str, int] = {}
    kind_counts: dict[str, dict[str, int]] = {}
    for row in output_rows[-50:]:
        if not isinstance(row, dict):
            continue
        state = row.get("status")
        if not isinstance(state, str) or state not in {
            "sent", "retryable_failure", "permanent_failure", "unknown", "rejected",
        }:
            continue
        output_counts["observed"] += 1
        output_counts[state] += 1
        reason = row.get("reason")
        if isinstance(reason, str) and reason in allowed_output_reasons:
            reason_counts[reason] = reason_counts.get(reason, 0) + 1
        kind = row.get("kind")
        if isinstance(kind, str) and kind in {
            "chat", "event", "proactive", "action_chat", "command_redeem", "moderation",
        }:
            counts = kind_counts.setdefault(kind, {
                "observed": 0, "sent": 0, "retryable_failure": 0,
                "permanent_failure": 0, "unknown": 0, "rejected": 0,
            })
            counts["observed"] += 1
            counts[state] += 1
    output_counts["reason_counts"] = reason_counts
    output_counts["by_kind"] = kind_counts
    components["chatbot_runtime"]["output_delivery"] = output_counts
    components["chatbot_runtime"]["event_queue"]["utilization_percent"] = round(queue_ratio * 100, 1)
    components["chatbot_runtime"]["event_queue"]["pressure"] = queue_pressure
    components["chatbot_runtime"]["event_queue"]["saturated"] = queue_pressure == "saturated"
    action_health = runtime.get("native_actions", {})
    if not isinstance(action_health, dict):
        action_health = {}
    action_scheduler = action_health.get("scheduler", {})
    action_scheduler = action_scheduler if isinstance(action_scheduler, dict) else {}
    action_history = action_health.get("history", {})
    action_history = action_history if isinstance(action_history, dict) else {}
    action_timers = action_health.get("timers", {})
    action_timers = action_timers if isinstance(action_timers, dict) else {}
    action_queues = action_scheduler.get("queues", [])
    if not isinstance(action_queues, list):
        action_queues = []
    safe_action_queues = []
    def safe_seconds(value: Any) -> float:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return 0.0
        try:
            number = float(value)
        except (OverflowError, TypeError, ValueError):
            return 0.0
        return round(number, 2) if math.isfinite(number) and number >= 0 else 0.0
    for item in action_queues[:64]:
        if not isinstance(item, dict):
            continue
        queue_id = item.get("id")
        queue_status = item.get("status")
        if not isinstance(queue_id, str) or not re.fullmatch(r"[A-Za-z0-9_.-]{1,64}", queue_id):
            continue
        if not isinstance(queue_status, str) or queue_status not in {"idle", "pending", "busy", "paused", "full"}:
            queue_status = "unknown"
        safe_action_queues.append({
            "id": queue_id, "status": queue_status,
            "capacity": _safe_nonnegative_int(item.get("capacity")),
            "pending": _safe_nonnegative_int(item.get("pending")),
            "running": _safe_nonnegative_int(item.get("running")),
            "workers": _safe_nonnegative_int(item.get("workers")),
            "pending_capacity_percent": min(100.0, safe_seconds(item.get("pending_capacity_percent"))),
            "oldest_pending_age_seconds": safe_seconds(item.get("oldest_pending_age_seconds")),
            "oldest_running_age_seconds": safe_seconds(item.get("oldest_running_age_seconds")),
        })
    scheduler_status = action_scheduler.get("status")
    if not isinstance(scheduler_status, str) or scheduler_status not in {"running", "stopped", "stopping", "degraded", "unavailable"}:
        scheduler_status = "unavailable"
    history_status = action_history.get("status")
    if history_status not in {"healthy", "degraded", "not_configured", "not_checked", "unknown"}:
        history_status = "unknown"
    history_storage = action_history.get("storage", {})
    history_storage = history_storage if isinstance(history_storage, dict) else {}
    history_storage_status = history_storage.get("status")
    if history_storage_status not in {"healthy", "degraded", "not_initialized", "unknown"}:
        history_storage_status = "unknown"
    history_storage_category = history_storage.get("category")
    if not isinstance(history_storage_category, str) or not re.fullmatch(r"[a-z_]{1,48}", history_storage_category):
        history_storage_category = None
    timer_status = action_timers.get("status")
    if timer_status not in {"running", "stopped", "unknown"}:
        timer_status = "unknown"
    timer_error = action_timers.get("last_error")
    action_summary = {
        "state": scheduler_status,
        "pending_jobs": _safe_nonnegative_int(action_scheduler.get("pending_jobs")),
        "running_jobs": _safe_nonnegative_int(action_scheduler.get("running_jobs")),
        "paused_queues": _safe_nonnegative_int(action_scheduler.get("paused_queues")),
        "worker_threads_alive": _safe_nonnegative_int(action_scheduler.get("worker_threads_alive")),
        "worker_threads_expected": _safe_nonnegative_int(action_scheduler.get("worker_threads_expected")),
        "shutdown_incomplete": action_scheduler.get("shutdown_incomplete") is True,
        "journal_degraded": action_scheduler.get("invocation_journal_degraded") is True,
        "journal_recovery_requires_restart": action_scheduler.get("invocation_journal_recovery_requires_restart") is True,
        "oldest_pending_age_seconds": safe_seconds(action_scheduler.get("oldest_pending_age_seconds")),
        "oldest_running_age_seconds": safe_seconds(action_scheduler.get("oldest_running_age_seconds")),
        "queues": safe_action_queues,
        "history_status": history_status,
        "history_storage_status": history_storage_status,
        "history_storage_category": history_storage_category,
        "timer_status": timer_status,
        "timer_tracked_triggers": _safe_nonnegative_int(action_timers.get("tracked_triggers")),
        "timer_skipped_overlaps": _safe_nonnegative_int(action_timers.get("skipped_overlaps")),
        "timer_error": isinstance(timer_error, str) and bool(timer_error.strip()),
    }
    components["native_actions"] = action_summary
    action_degraded = (
        scheduler_status in {"degraded", "stopping", "unavailable"}
        or action_summary["shutdown_incomplete"] or action_summary["journal_degraded"]
        or action_summary["journal_recovery_requires_restart"]
        or history_status == "degraded" or history_storage_status == "degraded"
        or action_summary["timer_error"]
        or (runtime_running and action_summary["timer_tracked_triggers"] > 0 and timer_status != "running")
        or action_summary["worker_threads_alive"] < action_summary["worker_threads_expected"]
        or any(item["status"] == "full" or item["oldest_pending_age_seconds"] >= 120
               or item["oldest_running_age_seconds"] >= 300 for item in safe_action_queues)
    )
    warnings = []
    if not llama_ready:
        warnings.append("llama.cpp is not reporting a loaded model. Check model selection and inference-container readiness.")
    if not streamerbot_reachable and not native_provider_connected:
        warnings.append("No native provider is connected and the Streamer.bot compatibility WebSocket is unreachable. Connect a supported provider or check the compatibility endpoint.")
    if failed_capability_inventories:
        warnings.append("One or more native provider capability inventories could not be collected. Treat affected capabilities as unknown until provider discovery recovers.")
    elif not streamerbot_reachable and native_provider_connected:
        warnings.append("Streamer.bot compatibility is disconnected; native provider connectivity is active, so Streamer.bot is not required for the current runtime.")
    if runtime_running and not (runtime_connected or native_provider_connected):
        warnings.append("The chatbot runtime is running but no event provider is connected; review native provider lifecycle and compatibility connection status.")
    if native_provider_failures:
        warnings.append(
            "One or more native providers reported lifecycle errors. Review each provider's error category/code and retryability before reconnecting or changing credentials."
        )
    if not runtime_running:
        warnings.append("The chatbot runtime is stopped. Start it only when you are ready for normal event handling.")
    if runtime.get("last_error"):
        warnings.append("The runtime has recorded an error. The error type is shown without exposing private message contents.")
    if action_degraded:
        warnings.append("Native Actions health is degraded; inspect scheduler workers/queues, invocation journal, execution-history storage and timer lifecycle.")
    elif action_summary["pending_jobs"] or action_summary["running_jobs"]:
        warnings.append("Native Actions has queued or running work; inspect per-queue pressure and oldest-job age if execution appears delayed.")
    if queue_pressure in {"primary_full", "overflowing", "saturated"}:
        warnings.append({
            "primary_full": "The primary normalized event queue is full. Inspect consumer throughput and overflow-buffer use.",
            "overflowing": "The normalized event queue is using its overflow buffer. Inspect slow consumers and event bursts.",
            "saturated": "The normalized event queue is saturated. New provider events may be dropped; reduce event workload or restore consumer throughput.",
        }[queue_pressure])
    elif queue_capacity and queue_ratio >= 0.8:
        warnings.append("The normalized event queue is at least 80% full. Reduce event workload or inspect slow consumers before capacity is exhausted.")
    if overflow_dropped:
        warnings.append("The event overflow buffer has dropped events. Review event bursts, consumer throughput and provider backpressure.")
    if consumer_errors:
        warnings.append("The event consumer has recorded handler failures. Review safe runtime diagnostics and affected automation definitions.")
    if output_counts["permanent_failure"] or output_counts["retryable_failure"] or output_counts["unknown"] or output_counts["rejected"]:
        warnings.append("Recent outbound delivery attempts include failures or blocked/unknown outcomes. Review output delivery diagnostics and provider authorization/capabilities.")
    hardware_data = hardware.get("hardware", {}) if isinstance(hardware, dict) else {}
    if not isinstance(hardware_data, dict):
        hardware_data = {}
    cpu = hardware_data.get("cpu", {})
    memory = hardware_data.get("memory", {})
    gpu = hardware_data.get("gpu", {})
    cpu = cpu if isinstance(cpu, dict) else {}
    memory = memory if isinstance(memory, dict) else {}
    gpu = gpu if isinstance(gpu, dict) else {}

    def hardware_counter(source: dict, key: str) -> int | None:
        value = source.get(key)
        return value if isinstance(value, int) and not isinstance(value, bool) and value >= 0 else None

    gpu_source = gpu.get("source", "unknown")
    if not isinstance(gpu_source, str) or gpu_source not in {
        "unknown",
        "read-only host nvidia-smi inventory",
        "run bash docker-detect-gpus.sh",
    }:
        gpu_source = "unknown"
    hardware_summary = {
        "cpu_model": _safe_hardware_label(cpu.get("model", "unknown"), "unknown"),
        "logical_cores": hardware_counter(cpu, "logical_cores"),
        "memory_total_bytes": hardware_counter(memory, "total_bytes"),
        "container_memory_limit_bytes": hardware_counter(memory, "container_limit_bytes"),
        "gpu_available": gpu.get("available") is True,
        "gpu_name": _safe_hardware_label(gpu.get("name", "not exposed"), "not exposed"),
        "gpu_memory_mb": hardware_counter(gpu, "memory_mb"),
        "gpu_source": gpu_source,
        "desired_inference": _safe_inference_summary(hardware.get("desired")) if isinstance(hardware, dict) else None,
        "applied_inference": _safe_inference_summary(hardware.get("applied")) if isinstance(hardware, dict) else None,
        "restart_required": hardware.get("restart_required") is True if isinstance(hardware, dict) else False,
    }
    resources = _resource_snapshot(Path(data_dir), Path(model_dir))
    totals = analytics.get("totals", {}) if isinstance(analytics, dict) else {}
    if not isinstance(totals, dict):
        totals = {}

    def metric(name: str) -> int:
        value = totals.get(name, 0)
        return value if isinstance(value, int) and not isinstance(value, bool) and value >= 0 else 0

    inference_requests = metric("inference_requests")
    inference_successes = metric("inference_successes")
    inference_failures = metric("inference_failures")
    # Outcome counters describe disjoint terminal results within the request
    # total. Reject an internally inconsistent pair rather than publishing
    # impossible success/failure rates or triggering a false bottleneck.
    if inference_successes + inference_failures > inference_requests:
        inference_successes = 0
        inference_failures = 0
    average_latency = metric("inference_ms_average")
    maximum_latency = metric("inference_ms_max")
    # The mean latency cannot exceed the maximum observed latency. Treat a
    # contradictory pair as unavailable instead of displaying impossible
    # performance data or producing a misleading latency bottleneck.
    if average_latency > maximum_latency:
        average_latency = 0
        maximum_latency = 0
    def speed_metric(name: str):
        value = totals.get(name)
        if isinstance(value, bool) or not isinstance(value, (int, float)) or value < 0:
            return None
        try:
            numeric = float(value)
        except (OverflowError, ValueError):
            return None
        return round(numeric, 2) if math.isfinite(numeric) else None
    prompt_speed = speed_metric("prompt_tokens_per_second")
    completion_speed = speed_metric("completion_tokens_per_second")
    period_days = analytics.get("period_days", 14) if isinstance(analytics, dict) else 14
    if isinstance(period_days, bool) or not isinstance(period_days, int) or not 1 <= period_days <= 3650:
        period_days = 14
    inference_metrics = {
        "period_days": period_days,
        "requests": inference_requests,
        "successes": inference_successes,
        "failures": inference_failures,
        "average_latency_ms": average_latency,
        "maximum_latency_ms": maximum_latency,
        "prompt_tokens": metric("prompt_tokens"),
        "completion_tokens": metric("completion_tokens"),
        "token_count": metric("token_count"),
        "token_reports": metric("token_reports"),
        "prompt_tokens_per_second": prompt_speed,
        "completion_tokens_per_second": completion_speed,
        "available": inference_requests > 0,
        "note": "Aggregate metrics are available only when usage analytics is enabled; token counts depend on llama.cpp reporting usage.",
    }
    bottlenecks = []
    if inference_requests and average_latency >= 10000:
        bottlenecks.append("Average inference latency is at least 10 seconds; review model size, context, CPU/GPU offload and available memory.")
    if inference_requests >= 5 and inference_failures * 10 >= inference_requests:
        bottlenecks.append("At least 10% of recorded inference requests failed; review model readiness, memory pressure and recent runtime errors.")
    generated_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    issues = []
    def add_issue(
        component: str, severity: str, title: str, detail: str, remediation: str,
        observed_at: str | None = None, possible_cause: str | None = None,
    ) -> None:
        issue = {
            "observed_at": _safe_timestamp(observed_at, generated_at),
            "component": component, "severity": severity, "title": title,
            "detail": detail, "remediation": remediation,
        }
        if isinstance(possible_cause, str) and possible_cause.strip():
            issue["possible_cause"] = possible_cause.strip()[:500]
        issues.append(issue)
    if action_degraded:
        add_issue("Native Actions", "warning", "Native Actions scheduler is degraded",
                  "The scheduler reports a worker, queue, shutdown or invocation-journal health problem.",
                  "Inspect queue pressure and worker availability; resolve journal persistence/recovery problems before relying on durable invocation guarantees.")

    stalled_action_queues = [
        item for item in safe_action_queues
        if (item["pending"] > 0 and item["oldest_pending_age_seconds"] >= 120)
        or (item["running"] > 0 and item["oldest_running_age_seconds"] >= 300)
    ]
    if stalled_action_queues:
        queue_details = []
        for item in stalled_action_queues[:8]:
            parts = [
                f'{item["id"]}: {item["pending"]} pending, {item["running"]} running'
            ]
            if item["pending"] > 0 and item["oldest_pending_age_seconds"] >= 120:
                parts.append(f'oldest pending {item["oldest_pending_age_seconds"]:.2f}s')
            if item["running"] > 0 and item["oldest_running_age_seconds"] >= 300:
                parts.append(f'oldest running {item["oldest_running_age_seconds"]:.2f}s')
            queue_details.append("; ".join(parts))
        add_issue(
            "Native Actions queues", "warning", "Native Actions queue work is stalled",
            "One or more queues have pending work waiting at least 120 seconds or running work lasting at least 300 seconds. "
            + " ".join(queue_details),
            "Inspect the named queue's worker allocation, blocking/paused state and action execution history. "
            "Resolve the slow or blocked action before increasing concurrency; verify that external side effects are not being repeated.",
        )
    if history_status == "degraded" or history_storage_status == "degraded":
        category = history_storage_category or "history_persistence"
        add_issue("Native Actions history", "warning", "Native Actions execution history is degraded",
                  "Execution-history writes or the history storage preflight report a persistence problem; action execution outcomes are not changed by history failures.",
                  "Inspect the history file, directory permissions and available disk space. Preserve existing history before attempting repair.",
                  possible_cause="The history document may be unreadable, unsafe, unwritable or unavailable.")
    if action_summary["timer_error"] or (
        runtime_running and action_summary["timer_tracked_triggers"] > 0 and timer_status != "running"
    ):
        add_issue("Native Actions timers", "warning", "Native Actions timer scheduler is unavailable",
                  "One or more timer triggers are configured but the timer worker is stopped or reports an error.",
                  "Review timer lifecycle diagnostics and restart the runtime after correcting the underlying scheduler error.")
    if not llama_ready:
        add_issue("llama.cpp", "error", "Inference model is not ready",
                  "The local inference endpoint is not reporting a loaded model.",
                  "Check the selected GGUF, model volume availability and llama.cpp readiness before starting the chatbot runtime.",
                  possible_cause="The model may not have been loaded, the selected file may be unavailable, or the inference service may not be ready.")
    if not streamerbot_reachable and not native_provider_connected:
        add_issue("Event providers", "warning", "No event provider is connected",
                  "No native provider is connected and the Streamer.bot compatibility WebSocket is unreachable.",
                  "Connect a supported native provider, or configure and start Streamer.bot if compatibility mode is intended.",
                  possible_cause="Native provider credentials, lifecycle startup, compatibility endpoint routing or network policy may be preventing event intake.")
    elif not streamerbot_reachable and native_provider_connected:
        add_issue("Streamer.bot compatibility", "info", "Compatibility adapter is disconnected",
                  "Native provider connectivity is active; the optional Streamer.bot compatibility endpoint is not connected.",
                  "No action is required unless Streamer.bot compatibility is intentionally in use.")
    for provider in native_provider_states:
        if provider["state"] == "error":
            add_issue("Native provider", "warning", "Native provider lifecycle failed",
                      f"{provider['provider']} ({provider['platform']}) reports a lifecycle error.",
                      "Review provider credentials, account selection and the provider's safe lifecycle diagnostic; reconnect only after correcting the cause.")
    if runtime_running and not (runtime_connected or native_provider_connected):
        add_issue("Chatbot runtime", "warning", "Runtime has no connected event provider",
                  "The chatbot runtime is running but neither a native provider nor Streamer.bot compatibility is connected.",
                  "Review native provider lifecycle and compatibility connection status.",
                  possible_cause="Provider startup, authentication, subscription negotiation or network connectivity may be failing.")
    if not runtime_running:
        add_issue("Chatbot runtime", "info", "Runtime is stopped",
                  "No event processing is currently active.",
                  "Start the runtime only when ready to receive live events; use Offline Test Mode for safe previews.")
    recent_errors = []
    if queue_capacity and (queue_pressure in {"primary_full", "overflowing", "saturated"} or queue_ratio >= 0.8):
        primary_depth = _safe_nonnegative_int(runtime.get("event_queue_primary_depth"))
        primary_capacity = _safe_nonnegative_int(runtime.get("event_queue_primary_capacity"))
        overflow_depth = _safe_nonnegative_int(runtime.get("event_queue_overflow_depth"))
        overflow_capacity = _safe_nonnegative_int(runtime.get("event_queue_overflow_capacity"))
        queue_detail = (
            f"Normalized-event queue pressure is {queue_pressure}: "
            f"{queue_depth}/{queue_capacity} total slots occupied "
            f"({primary_depth}/{primary_capacity} primary; "
            f"{overflow_depth}/{overflow_capacity} overflow)."
        )
        queue_remediation = (
            "The queue is saturated; new events may be dropped. Restore consumer throughput and reduce event bursts before increasing capacity."
            if queue_pressure == "saturated" else
            "The overflow buffer is active. Inspect slow event consumers and expensive automation work before the queue saturates."
            if queue_pressure == "overflowing" else
            "The primary queue is full. Inspect consumer throughput and event-processing latency before overflow capacity is consumed."
            if queue_pressure == "primary_full" else
            "Inspect slow event consumers and expensive automation work; reduce burst load before capacity is exhausted."
        )
        add_issue("Event intake", "error" if queue_pressure == "saturated" else "warning",
                  "Normalized-event queue under pressure", queue_detail, queue_remediation)
    if overflow_dropped:
        add_issue("Event intake", "error", "Events dropped under backpressure",
                  f"The event overflow buffer has dropped {overflow_dropped} event(s). Dropped events cannot be recovered from this counter.",
                  "Inspect consumer throughput, queue sizing and provider burst behavior; reduce event bursts and restore processing capacity.")
    if consumer_errors:
        failure_type_summary = ", ".join(
            f"{name}: {count}" for name, count in sorted(consumer_error_types.items())
        )
        failure_detail = (
            f"The runtime recorded {consumer_errors} event-consumer handler failure(s); raw exception text is withheld."
        )
        if failure_type_summary:
            failure_detail += " Exception classes: " + failure_type_summary + "."
        add_issue("Event execution", "warning", "Event consumer handler failures observed",
                  failure_detail,
                  "Review the named exception classes in the affected event handlers and safe runtime logs, then correct the failing automation. Check whether failures recur after remediation.")
    delivery_failures = output_counts["retryable_failure"] + output_counts["permanent_failure"] + output_counts["unknown"] + output_counts["rejected"]
    if delivery_failures:
        reason_summary = ", ".join(
            f"{reason}: {count}" for reason, count in sorted(reason_counts.items())
            if count > 0
        )
        kind_summary = ", ".join(
            f"{kind}: {counts['retryable_failure'] + counts['permanent_failure'] + counts['unknown'] + counts['rejected']} failed"
            for kind, counts in sorted(kind_counts.items())
            if counts["retryable_failure"] + counts["permanent_failure"] + counts["unknown"] + counts["rejected"] > 0
        )
        delivery_detail = (
            f"{delivery_failures} of the retained {output_counts['observed']} output outcomes were not confirmed as sent."
        )
        if reason_summary:
            delivery_detail += " Safe failure reasons: " + reason_summary + "."
        if kind_summary:
            delivery_detail += " Affected output kinds: " + kind_summary + "."
        add_issue("Output delivery", "warning", "Outbound delivery failures observed",
                  delivery_detail,
                  "Review the affected output kinds and fixed failure reasons. Restore provider connectivity, required capabilities or output authorization before retrying ambiguous deliveries.")
    if runtime.get("last_error"):
        error_type = _safe_component_error(runtime.get("last_error")) or "RuntimeError"
        error_timestamp = runtime.get("last_error_at")
        add_issue("Chatbot runtime", "warning", "Recent runtime error observed",
                  "The runtime reports error type: " + error_type + ". Raw exception text is intentionally withheld.",
                  "Review the component status and recent audit events. If it persists, capture a fresh diagnostic report.",
                  observed_at=error_timestamp,
                  possible_cause="A transient dependency failure, connection interruption or malformed runtime event may have triggered the exception; raw exception text is intentionally withheld.")
        recent_errors.append({
            "observed_at": _safe_timestamp(error_timestamp, generated_at),
            "component": "Chatbot runtime",
            "severity": "warning",
            "error_type": error_type,
            "detail": "Raw exception text is intentionally withheld.",
            "remediation": "Review component status and recent safe audit events; capture a fresh report if the error persists.",
        })
    data_disk = resources.get("application_data_disk")
    if isinstance(data_disk, dict) and data_disk.get("free_bytes", 0) < 5 * 1024**3:
        add_issue("Application storage", "warning", "Low application-data disk space",
                  "Less than 5 GiB is free on the application-data filesystem.",
                  "Review backup retention and host storage capacity. Do not delete model or data volumes as a quick fix.",
                  possible_cause="Verified backups or other application data may be consuming available filesystem space; inspect usage before removing anything.")
    memory_limit = resources.get("container_memory_limit_bytes")
    memory_current = resources.get("container_memory_current_bytes")
    if _memory_pressure_exceeded(memory_current, memory_limit):
        add_issue("Backend resources", "warning", "Container memory pressure",
                  "Backend container memory use is above 90% of its visible limit.",
                  "Review model/context settings and recent workload. Avoid increasing context or parallel inference until memory headroom is restored.",
                  possible_cause="The active workload, model/context settings or queued requests may be consuming most of the backend container's memory limit.")
    overall = "healthy" if (llama_ready and provider_connected and runtime_running and not (queue_capacity and queue_ratio >= 0.8) and not overflow_dropped and not consumer_errors and not delivery_failures and not action_degraded) else "degraded"
    return {
        "generated_at": generated_at,
        "overall": overall,
        "components": components,
        "resources": resources,
        "hardware": hardware_summary,
        "inference_metrics": inference_metrics,
        "bottlenecks": bottlenecks,
        "recent_errors": recent_errors,
        "recent_events": _recent_audit_events(Path(audit_file)),
        "issues": issues,
        "warnings": warnings,
        "privacy": "Diagnostic output excludes credentials, tokens, viewer identifiers, chat text and raw exception messages.",
        "read_only": True,
    }
