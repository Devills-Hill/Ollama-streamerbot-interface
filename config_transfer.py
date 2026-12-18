"""Versioned, secret-filtered configuration export/import."""
from __future__ import annotations

from datetime import datetime, timezone

SCHEMA_VERSION = 1
SENSITIVE_FRAGMENTS = ("password", "token", "secret", "authorization", "stream_url")
RESTART_SETTING_KEYS = {"bot_login", "stream_events_json"}
HARDWARE_KEYS = {"tuning_mode", "backend_mode", "cpu_threads", "gpu_layers", "context_size", "parallel"}


def export_configuration(settings: dict, hardware: dict, character_profile: dict, model_parameters: dict | None = None) -> dict:
    safe = {
        key: value for key, value in settings.items()
        if not any(fragment in key.casefold() for fragment in SENSITIVE_FRAGMENTS)
    }
    return {
        "schema_version": SCHEMA_VERSION,
        "exported_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "settings": safe,
        "hardware": {key: value for key, value in hardware.items() if key in HARDWARE_KEYS},
        "character_profile": character_profile,
        "model_parameters": model_parameters or {},
        "excluded": ["Streamer.bot WebSocket URL and credentials", "dashboard authentication token", "network allowlist", "runtime logs"],
    }


def validate_configuration_import(payload: object, settings_validator, hardware_validator, character_validator, model_parameters_validator) -> dict:
    if not isinstance(payload, dict) or set(payload) - {"schema_version", "exported_at", "settings", "hardware", "character_profile", "model_parameters", "excluded"}:
        raise ValueError("Configuration package contains unsupported fields.")
    if payload.get("schema_version") != SCHEMA_VERSION:
        raise ValueError("Configuration package version is unsupported.")
    settings = payload.get("settings")
    hardware = payload.get("hardware")
    if isinstance(hardware, dict) and "parallel" not in hardware and set(hardware) == HARDWARE_KEYS - {"parallel"}:
        hardware = {**hardware, "parallel": 1}
    if not isinstance(settings, dict) or not settings:
        raise ValueError("Configuration package has no settings.")
    if any(any(fragment in key.casefold() for fragment in SENSITIVE_FRAGMENTS) for key in settings if isinstance(key, str)):
        raise ValueError("Configuration package contains connection secrets or excluded settings.")
    if not isinstance(hardware, dict) or set(hardware) != HARDWARE_KEYS:
        raise ValueError("Configuration package has invalid or incomplete hardware settings.")
    character_profile = payload.get("character_profile")
    if not isinstance(character_profile, dict):
        raise ValueError("Configuration package has no structured character profile.")
    model_parameters = payload.get("model_parameters")
    if not isinstance(model_parameters, dict):
        raise ValueError("Configuration package has no model-specific parameter map.")
    return {
        "settings": settings_validator(settings),
        "hardware": hardware_validator(hardware),
        "character_profile": character_validator(character_profile),
        "model_parameters": model_parameters_validator(model_parameters),
    }


def import_summary(current_settings: dict, candidate_settings: dict,
                   current_hardware: dict, candidate_hardware: dict,
                   current_character_profile: dict | None = None,
                   candidate_character_profile: dict | None = None,
                   current_model_parameters: dict | None = None,
                   candidate_model_parameters: dict | None = None) -> dict:
    changed = sorted(key for key, value in candidate_settings.items() if current_settings.get(key) != value)
    hardware_changed = sorted(key for key, value in candidate_hardware.items() if current_hardware.get(key) != value)
    restart = sorted((set(changed) & RESTART_SETTING_KEYS) | set(hardware_changed))
    return {
        "changed_settings": changed,
        "changed_hardware": hardware_changed,
        "restart_required": restart,
        "restart_dependency_services": {
            key: ("llama.cpp inference service" if key == "model" or key in hardware_changed else "chatbot runtime")
            for key in restart
        },
        "character_profile_changed": (candidate_character_profile is not None
                                      and candidate_character_profile != current_character_profile),
        "model_parameters_changed": (candidate_model_parameters is not None
                                     and candidate_model_parameters != current_model_parameters),
        "requires_runtime_restart": bool(restart),
        "model_reload_required": "model" in changed,
    }
