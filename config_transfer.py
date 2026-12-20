"""Versioned, secret-filtered configuration export/import."""
from __future__ import annotations

from datetime import datetime, timezone

from character_profile import default_character_profile
import hashlib
import json

SCHEMA_VERSION = 1
SENSITIVE_FRAGMENTS = ("password", "token", "secret", "authorization", "stream_url", "api_key", "private_key", "credential", "cookie")
RESTART_SETTING_KEYS = {"bot_login", "stream_events_json"}
HARDWARE_KEYS = {"tuning_mode", "backend_mode", "cpu_threads", "gpu_layers", "context_size", "parallel"}


def _is_sensitive_key(key: object) -> bool:
    if not isinstance(key, str):
        return True
    # Compare compact alphanumeric forms so camelCase, acronym-style and
    # punctuation-separated spellings cannot evade the same secret policy.
    compact = "".join(character for character in key.casefold() if character.isalnum())
    return any(
        "".join(character for character in fragment if character.isalnum()) in compact
        for fragment in SENSITIVE_FRAGMENTS
    )


def _redact_sensitive(value):
    """Recursively remove secret-bearing fields from exported structured data."""
    if isinstance(value, dict):
        return {
            key: _redact_sensitive(item)
            for key, item in value.items()
            if not _is_sensitive_key(key)
        }
    if isinstance(value, list):
        return [_redact_sensitive(item) for item in value]
    if isinstance(value, tuple):
        return [_redact_sensitive(item) for item in value]
    return value


def _contains_sensitive_key(value) -> bool:
    if isinstance(value, dict):
        return any(_is_sensitive_key(key) or _contains_sensitive_key(item)
                   for key, item in value.items())
    if isinstance(value, (list, tuple)):
        return any(_contains_sensitive_key(item) for item in value)
    return False



def configuration_fingerprint(settings: dict, hardware: dict, character_profile: dict,
                              model_parameters: dict) -> str:
    """Return an opaque digest for the exact saved configuration reviewed by an import preview."""
    snapshot = {
        "settings": settings,
        "hardware": hardware,
        "character_profile": character_profile,
        "model_parameters": model_parameters,
    }
    encoded = json.dumps(snapshot, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def export_configuration(settings: dict, hardware: dict, character_profile: dict, model_parameters: dict | None = None) -> dict:
    safe = _redact_sensitive(settings)
    return {
        "schema_version": SCHEMA_VERSION,
        "exported_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "settings": safe,
        "hardware": _redact_sensitive({key: value for key, value in hardware.items() if key in HARDWARE_KEYS}),
        "character_profile": _redact_sensitive({
            key: value for key, value in character_profile.items()
            if isinstance(character_profile, dict) and key in default_character_profile()
        }) if isinstance(character_profile, dict) else {},
        "model_parameters": _redact_sensitive(model_parameters or {}),
        "excluded": ["Streamer.bot WebSocket URL and credentials", "dashboard authentication token", "network allowlist", "runtime logs"],
    }


def validate_configuration_import(payload: object, settings_validator, hardware_validator, character_validator, model_parameters_validator) -> dict:
    if not isinstance(payload, dict) or set(payload) - {"schema_version", "exported_at", "settings", "hardware", "character_profile", "model_parameters", "excluded"}:
        raise ValueError("Configuration package contains unsupported fields.")
    schema_version = payload.get("schema_version")
    if type(schema_version) is not int or schema_version != SCHEMA_VERSION:
        raise ValueError("Configuration package version is unsupported.")
    settings = payload.get("settings")
    hardware = payload.get("hardware")
    if _contains_sensitive_key(payload):
        raise ValueError("Configuration package contains connection secrets or excluded settings.")
    if isinstance(hardware, dict) and "parallel" not in hardware and set(hardware) == HARDWARE_KEYS - {"parallel"}:
        hardware = {**hardware, "parallel": 1}
    if not isinstance(settings, dict) or not settings:
        raise ValueError("Configuration package has no settings.")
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
