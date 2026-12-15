"""Versioned, secret-filtered configuration export/import."""
from __future__ import annotations

from datetime import datetime, timezone

SCHEMA_VERSION = 1
SENSITIVE_FRAGMENTS = ("password", "token", "secret", "authorization", "stream_url")
RESTART_SETTING_KEYS = {"model", "num_ctx", "stream_events_json"}
HARDWARE_KEYS = {"tuning_mode", "backend_mode", "cpu_threads", "gpu_layers", "context_size"}


def export_configuration(settings: dict, hardware: dict) -> dict:
    safe = {
        key: value for key, value in settings.items()
        if not any(fragment in key.casefold() for fragment in SENSITIVE_FRAGMENTS)
    }
    return {
        "schema_version": SCHEMA_VERSION,
        "exported_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "settings": safe,
        "hardware": {key: value for key, value in hardware.items() if key in HARDWARE_KEYS},
        "excluded": ["Streamer.bot WebSocket URL and credentials", "dashboard authentication token", "runtime logs"],
    }


def validate_configuration_import(payload: object, settings_validator, hardware_validator) -> dict:
    if not isinstance(payload, dict) or set(payload) - {"schema_version", "exported_at", "settings", "hardware", "excluded"}:
        raise ValueError("Configuration package contains unsupported fields.")
    if payload.get("schema_version") != SCHEMA_VERSION:
        raise ValueError("Configuration package version is unsupported.")
    settings = payload.get("settings")
    hardware = payload.get("hardware")
    if not isinstance(settings, dict) or not settings:
        raise ValueError("Configuration package has no settings.")
    if any(any(fragment in key.casefold() for fragment in SENSITIVE_FRAGMENTS) for key in settings if isinstance(key, str)):
        raise ValueError("Configuration package contains connection secrets or excluded settings.")
    if not isinstance(hardware, dict) or set(hardware) != HARDWARE_KEYS:
        raise ValueError("Configuration package has invalid or incomplete hardware settings.")
    return {
        "settings": settings_validator(settings),
        "hardware": hardware_validator(hardware),
    }


def import_summary(current_settings: dict, candidate_settings: dict,
                   current_hardware: dict, candidate_hardware: dict) -> dict:
    changed = sorted(key for key, value in candidate_settings.items() if current_settings.get(key) != value)
    hardware_changed = sorted(key for key, value in candidate_hardware.items() if current_hardware.get(key) != value)
    restart = sorted((set(changed) & RESTART_SETTING_KEYS) | set(hardware_changed))
    return {
        "changed_settings": changed,
        "changed_hardware": hardware_changed,
        "restart_required": restart,
        "requires_runtime_restart": bool(restart),
    }
