"""Named, secret-free configuration profiles for the LocalCast AI companion."""
from __future__ import annotations

import json
import os
import re
import stat
import threading
import uuid
from functools import wraps
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

SCHEMA_VERSION = 1
MAX_PROFILE_FILE_BYTES = 1024 * 1024
MAX_PROFILE_MARKER_BYTES = 64 * 1024
PROFILE_FIELDS = {
    "model", "custom_instructions", "personality_state", "personality_preset",
    "personality_intensity", "trait_curiosity", "trait_humour", "trait_enthusiasm",
    "trait_sarcasm", "trait_friendliness", "trait_eccentricity", "response_length",
    "humour_level", "temperature", "top_p", "top_k", "repeat_penalty", "num_ctx",
    "num_predict", "context_messages", "inference_timeout", "max_pending_replies",
    "send_platform", "chat_output_enabled", "stream_events_json",
    "event_response_events_json", "deduplicate_events", "event_dedup_window_seconds",
    "event_reactions_enabled", "event_reaction_cooldown_seconds",
    "event_reaction_max_per_hour", "proactive_enabled", "proactive_quiet_period_seconds",
    "proactive_cooldown_seconds", "proactive_max_per_hour", "stream_memory_enabled",
    "stream_memory_max_topics", "viewer_memory_enabled", "viewer_memory_retention_days",
    "action_execution_enabled", "action_allowlist_json", "action_cooldown_seconds",
    "offline_mode",
}
RESTART_KEYS = {"stream_events_json"}

_PROFILE_STORE_LOCK = threading.RLock()


def _serialize_profile_mutation(function):
    """Serialize profile-store mutations across their complete read/modify/write."""
    @wraps(function)
    def wrapped(*args, **kwargs):
        with _PROFILE_STORE_LOCK:
            return function(*args, **kwargs)
    return wrapped

BUILTIN_PROFILE_TEMPLATES = {
    "Normal Streaming": {
        "description": "Balanced default chat behaviour with outbound replies enabled and optional reactions/proactive messages disabled.",
        "settings": {
            "chat_output_enabled": True, "offline_mode": False, "event_reactions_enabled": False,
            "proactive_enabled": False, "temperature": 0.75, "top_p": 0.9, "top_k": 40,
            "repeat_penalty": 1.1, "num_predict": 180, "context_messages": 20,
        },
    },
    "Quiet Stream": {
        "description": "Short, thoughtful replies with reduced humour and no proactive or event reactions.",
        "settings": {
            "chat_output_enabled": True, "offline_mode": False, "personality_state": "thoughtful",
            "personality_intensity": 45, "humour_level": 25, "response_length": "concise",
            "num_predict": 100, "event_reactions_enabled": False, "proactive_enabled": False,
        },
    },
    "High Energy": {
        "description": "More enthusiastic and playful character delivery without enabling external actions.",
        "settings": {
            "chat_output_enabled": True, "offline_mode": False, "personality_preset": "Balanced companion",
            "personality_intensity": 90, "trait_enthusiasm": 95, "trait_humour": 75,
            "trait_eccentricity": 75, "event_reactions_enabled": False,
            "proactive_enabled": False, "action_execution_enabled": False,
        },
    },
    "Offline Testing": {
        "description": "Dry-run event and chat previews; outbound chat is disabled and Streamer.bot actions remain disabled.",
        "settings": {
            "offline_mode": True, "chat_output_enabled": False, "event_reactions_enabled": True,
            "proactive_enabled": False, "action_execution_enabled": False,
            "event_reaction_max_per_hour": 2,
        },
    },
    "Low Resource": {
        "description": "Conservative context and response limits to reduce inference load; hardware/backend selection is unchanged.",
        "settings": {
            "num_ctx": 4096, "num_predict": 100, "context_messages": 8,
            "max_pending_replies": 10, "proactive_enabled": False,
            "event_reactions_enabled": False, "stream_memory_enabled": False,
        },
    },
    "CPU-only Fallback": {
        "description": "Uses CPU inference with zero GPU layers while preserving the current CPU thread, context and parallel settings. The configured NVIDIA container runtime is still required by this deployment.",
        "settings": {
            "num_predict": 120, "context_messages": 12, "max_pending_replies": 10,
            "proactive_enabled": False, "event_reactions_enabled": False,
        },
    },
}


def template_hardware_settings(name: str, current_hardware: dict) -> dict:
    """Return safe hardware settings for a built-in profile template."""
    if name != "CPU-only Fallback":
        return dict(current_hardware)
    if not isinstance(current_hardware, dict):
        raise ValueError("Current hardware settings are unavailable.")
    return {
        **current_hardware,
        "tuning_mode": "manual",
        "backend_mode": "cpu",
        "gpu_layers": 0,
    }


def _open_profiles_directory(data_dir: Path, *, root_fd: int | None = None) -> int:
    if root_fd is None:
        root = Path(data_dir)
        root.mkdir(parents=True, exist_ok=True)
        flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0)
        root_fd = os.open(root, flags)
        owns_root_fd = True
    else:
        flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0)
        owns_root_fd = False
    try:
        if not stat.S_ISDIR(os.fstat(root_fd).st_mode):
            raise ValueError("Application-data path must be a real directory.")
        try:
            os.mkdir("profiles", mode=0o700, dir_fd=root_fd)
        except FileExistsError:
            pass
        profiles_fd = -1
        try:
            profiles_fd = os.open("profiles", flags, dir_fd=root_fd)
            if not stat.S_ISDIR(os.fstat(profiles_fd).st_mode):
                raise ValueError("Profiles path must be a real directory.")
            os.fchmod(profiles_fd, 0o700)
            return profiles_fd
        except Exception:
            if profiles_fd >= 0:
                os.close(profiles_fd)
            raise
    finally:
        if owns_root_fd:
            os.close(root_fd)


def _atomic_json_at(directory_fd: int, filename: str, payload: dict, *, replace: bool = True) -> None:
    temporary = f".profile-{uuid.uuid4().hex}.tmp"
    descriptor = -1
    try:
        descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600, dir_fd=directory_fd)
        os.fchmod(descriptor, 0o600)
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            descriptor = -1
            json.dump(payload, handle, ensure_ascii=False, indent=2, sort_keys=True)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        if replace:
            os.replace(temporary, filename, src_dir_fd=directory_fd, dst_dir_fd=directory_fd)
        else:
            os.link(temporary, filename, src_dir_fd=directory_fd, dst_dir_fd=directory_fd, follow_symlinks=False)
            os.unlink(temporary, dir_fd=directory_fd)
        os.fsync(directory_fd)
    except Exception:
        if descriptor >= 0:
            os.close(descriptor)
        try:
            os.unlink(temporary, dir_fd=directory_fd)
        except OSError:
            pass
        raise


def _read_profile_json_at(directory_fd: int, filename: str, max_bytes: int) -> dict:
    """Read bounded JSON from a pinned regular file without following links or blocking on FIFOs."""
    flags = (os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
             | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_CLOEXEC", 0))
    descriptor = -1
    try:
        descriptor = os.open(filename, flags, dir_fd=directory_fd)
        if not stat.S_ISREG(os.fstat(descriptor).st_mode):
            raise ValueError("Profile data file must be a regular file.")
        with os.fdopen(descriptor, "rb") as handle:
            descriptor = -1
            payload = handle.read(max_bytes + 1)
        if len(payload) > max_bytes:
            raise ValueError("Profile data file exceeds the maximum supported size.")
        decoded = payload.decode("utf-8")
        value = json.loads(decoded)
        if not isinstance(value, dict):
            raise ValueError("Profile data file must contain a JSON object.")
        return value
    except (OSError, ValueError, UnicodeError, json.JSONDecodeError) as error:
        raise ValueError("Profile data file is unavailable, oversized, unreadable or contains invalid JSON.") from error
    finally:
        if descriptor >= 0:
            os.close(descriptor)


def _read_profile_at(directory_fd: int, identifier: str) -> dict:
    try:
        profile = _read_profile_json_at(directory_fd, f"{identifier}.json", MAX_PROFILE_FILE_BYTES)
    except ValueError as error:
        raise ValueError("Profile file is unavailable, oversized, unreadable or contains invalid JSON.") from error
    if (not isinstance(profile, dict) or type(profile.get("schema_version")) is not int
            or profile.get("schema_version") != SCHEMA_VERSION
            or profile.get("id") != identifier
            or not _is_utc_timestamp(profile.get("created_at"))
            or not _is_utc_timestamp(profile.get("updated_at"))
            or not isinstance(profile.get("settings"), dict)
            or set(profile["settings"]) - PROFILE_FIELDS
            or not isinstance(profile.get("hardware", {}), dict)
            or set(profile.get("hardware", {})) - {"tuning_mode", "backend_mode", "cpu_threads", "gpu_layers", "context_size", "parallel"}
            or not isinstance(profile.get("character_profile", {}), dict)
            or not isinstance(profile.get("model_parameters", {}), dict)):
        raise ValueError("Profile file is invalid or unsupported.")
    profile["name"] = _clean_name(profile.get("name"))
    profile.setdefault("hardware", {})
    if isinstance(profile["hardware"], dict) and "parallel" not in profile["hardware"] and set(profile["hardware"]) == {"tuning_mode", "backend_mode", "cpu_threads", "gpu_layers", "context_size"}:
        profile["hardware"]["parallel"] = 1
    profile.setdefault("character_profile", {})
    profile.setdefault("model_parameters", {})
    return profile

def _clean_name(name: object) -> str:
    if not isinstance(name, str):
        raise ValueError("Profile name must be text.")
    value = " ".join(name.split())
    if not value or len(value) > 48 or any(ord(char) < 32 for char in value):
        raise ValueError("Profile name must contain 1–48 printable characters.")
    return value


def _is_utc_timestamp(value: object) -> bool:
    if not isinstance(value, str) or not value.strip():
        return False
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return False
    return parsed.tzinfo is not None and parsed.utcoffset() == timezone.utc.utcoffset(parsed)


def _profile_id(value: object) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"[a-f0-9]{12}", value):
        raise ValueError("Profile ID is invalid.")
    return value


def _open_data_directory(data_dir: Path) -> int:
    root = Path(data_dir)
    root.mkdir(parents=True, exist_ok=True)
    flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0)
    descriptor = os.open(root, flags)
    if not stat.S_ISDIR(os.fstat(descriptor).st_mode):
        os.close(descriptor)
        raise ValueError("Application-data path must be a real directory.")
    return descriptor


def _read_profile_marker_at(directory_fd: int) -> str | None:
    """Read the last-applied marker relative to a pinned data directory."""
    try:
        payload = _read_profile_json_at(directory_fd, "active-profile.json", MAX_PROFILE_MARKER_BYTES)
        if type(payload.get("schema_version")) is not int:
            return None
        if payload.get("schema_version") != SCHEMA_VERSION:
            return None
        profile_id = payload.get("profile_id")
        return profile_id if isinstance(profile_id, str) and re.fullmatch(r"[a-f0-9]{12}", profile_id) else None
    except (OSError, ValueError, UnicodeError):
        return None
    finally:
        if descriptor >= 0:
            os.close(descriptor)


def _validated_settings(settings: object, validator: Callable[[object], dict]) -> dict:
    if not isinstance(settings, dict) or not settings:
        raise ValueError("A profile must contain at least one supported setting.")
    unknown = set(settings) - PROFILE_FIELDS
    if unknown:
        raise ValueError("Profiles cannot contain unsupported or secret settings: " + ", ".join(sorted(unknown)))
    return validator(settings)


@_serialize_profile_mutation
def create_profile(data_dir: Path, name: str, settings: dict,
                   validator: Callable[[object], dict], profile_id: str | None = None,
                   hardware_settings: dict | None = None,
                   hardware_validator: Callable[[object], dict] | None = None,
                   character_profile: dict | None = None,
                   character_validator: Callable[[object], dict] | None = None,
                   model_parameters: dict | None = None,
                   model_parameters_validator: Callable[[object], dict] | None = None) -> dict:
    directory_fd = _open_profiles_directory(data_dir)
    try:
        clean_name = _clean_name(name)
        clean_settings = _validated_settings(settings, validator)
        clean_hardware = hardware_validator(hardware_settings) if hardware_settings is not None and hardware_validator else {}
        if hardware_settings is not None and hardware_validator is None:
            raise ValueError("Hardware profile settings require the hardware validator.")
        clean_character = character_validator(character_profile) if character_profile is not None and character_validator else {}
        if character_profile is not None and character_validator is None:
            raise ValueError("Character profile settings require the character validator.")
        clean_model_parameters = model_parameters_validator(model_parameters) if model_parameters is not None and model_parameters_validator else {}
        if model_parameters is not None and model_parameters_validator is None:
            raise ValueError("Model-specific parameters require the model parameter validator.")
        identifier = _profile_id(profile_id) if profile_id else uuid.uuid4().hex[:12]
        filename = f"{identifier}.json"
        try:
            os.stat(filename, dir_fd=directory_fd, follow_symlinks=False)
        except FileNotFoundError:
            pass
        else:
            raise FileExistsError("Profile ID already exists.")
        now = datetime.now(timezone.utc).isoformat(timespec="microseconds")
        profile = {
            "schema_version": SCHEMA_VERSION, "id": identifier, "name": clean_name,
            "created_at": now, "updated_at": now, "settings": clean_settings,
            "hardware": clean_hardware, "character_profile": clean_character,
            "model_parameters": clean_model_parameters,
        }
        _atomic_json_at(directory_fd, filename, profile, replace=False)
        return profile
    finally:
        os.close(directory_fd)


def read_profile(data_dir: Path, profile_id: str) -> dict:
    identifier = _profile_id(profile_id)
    directory_fd = _open_profiles_directory(data_dir)
    try:
        return _read_profile_at(directory_fd, identifier)
    finally:
        os.close(directory_fd)


def list_profiles(data_dir: Path) -> list[dict]:
    data_fd = _open_data_directory(data_dir)
    directory_fd = -1
    try:
        active = _read_profile_marker_at(data_fd)
        directory_fd = _open_profiles_directory(data_dir, root_fd=data_fd)
        results = []
        for filename in sorted(os.listdir(directory_fd)):
            if not re.fullmatch(r"[a-f0-9]{12}\.json", filename):
                continue
            try:
                profile = _read_profile_at(directory_fd, filename[:-5])
                results.append({
                    "id": profile["id"], "name": profile["name"],
                    "created_at": profile.get("created_at", ""),
                    "updated_at": profile.get("updated_at", ""),
                    "setting_count": len(profile["settings"]),
                    "hardware_setting_count": len(profile.get("hardware", {})),
                    "character_field_count": len(profile.get("character_profile", {})),
                    "model_override_count": len(profile.get("model_parameters", {})),
                    "last_applied": profile["id"] == active,
                    # Retain the v1 API field for existing clients; it means last applied, not live config equality.
                    "active": profile["id"] == active,
                })
            except (OSError, ValueError, TypeError, json.JSONDecodeError):
                continue
        return results
    finally:
        if directory_fd >= 0:
            os.close(directory_fd)
        os.close(data_fd)


@_serialize_profile_mutation
def save_profile(data_dir: Path, profile_id: str, name: str, settings: dict,
                 validator: Callable[[object], dict],
                 hardware_settings: dict | None = None,
                 hardware_validator: Callable[[object], dict] | None = None,
                 character_profile: dict | None = None,
                 character_validator: Callable[[object], dict] | None = None,
                 model_parameters: dict | None = None,
                 model_parameters_validator: Callable[[object], dict] | None = None) -> dict:
    identifier = _profile_id(profile_id)
    directory_fd = _open_profiles_directory(data_dir)
    try:
        existing = _read_profile_at(directory_fd, identifier)
        clean_settings = _validated_settings(settings, validator)
        clean_hardware = existing.get("hardware", {})
        if hardware_settings is not None:
            if hardware_validator is None:
                raise ValueError("Hardware profile settings require the hardware validator.")
            clean_hardware = hardware_validator(hardware_settings)
        clean_character = existing.get("character_profile", {})
        if character_profile is not None:
            if character_validator is None:
                raise ValueError("Character profile settings require the character validator.")
            clean_character = character_validator(character_profile)
        clean_model_parameters = existing.get("model_parameters", {})
        if model_parameters is not None:
            if model_parameters_validator is None:
                raise ValueError("Model-specific parameters require the model parameter validator.")
            clean_model_parameters = model_parameters_validator(model_parameters)
        updated = {
            **existing, "name": _clean_name(name), "settings": clean_settings,
            "hardware": clean_hardware, "character_profile": clean_character,
            "model_parameters": clean_model_parameters,
            "updated_at": datetime.now(timezone.utc).isoformat(timespec="microseconds"),
        }
        _atomic_json_at(directory_fd, f"{identifier}.json", updated)
        return updated
    finally:
        os.close(directory_fd)


@_serialize_profile_mutation
def duplicate_profile(data_dir: Path, profile_id: str, name: str,
                      validator: Callable[[object], dict],
                      hardware_validator: Callable[[object], dict] | None = None,
                      character_validator: Callable[[object], dict] | None = None,
                      model_parameters_validator: Callable[[object], dict] | None = None) -> dict:
    source = read_profile(data_dir, profile_id)
    hardware = source.get("hardware", {})
    character_profile = source.get("character_profile", {})
    model_parameters = source.get("model_parameters", {})
    if hardware and hardware_validator is None:
        raise ValueError("Duplicating hardware settings requires the hardware validator.")
    if character_profile and character_validator is None:
        raise ValueError("Duplicating character profile settings requires the character validator.")
    if model_parameters and model_parameters_validator is None:
        raise ValueError("Duplicating model-specific parameters requires the model parameter validator.")
    return create_profile(
        data_dir, name, source["settings"], validator,
        hardware_settings=hardware if hardware else None,
        hardware_validator=hardware_validator,
        character_profile=character_profile if character_profile else None,
        character_validator=character_validator,
        model_parameters=model_parameters if model_parameters else None,
        model_parameters_validator=model_parameters_validator,
    )


@_serialize_profile_mutation
def delete_profile(data_dir: Path, profile_id: str, confirmation: str) -> None:
    identifier = _profile_id(profile_id)
    if confirmation != f"DELETE PROFILE {identifier}":
        raise PermissionError("Type the exact DELETE PROFILE <id> confirmation.")
    data_fd = _open_data_directory(data_dir)
    directory_fd = -1
    try:
        directory_fd = _open_profiles_directory(data_dir, root_fd=data_fd)
        _read_profile_at(directory_fd, identifier)
        os.unlink(f"{identifier}.json", dir_fd=directory_fd)
        os.fsync(directory_fd)
        if _read_profile_marker_at(data_fd) == identifier:
            try:
                os.unlink("active-profile.json", dir_fd=data_fd)
                os.fsync(data_fd)
            except FileNotFoundError:
                pass
    finally:
        if directory_fd >= 0:
            os.close(directory_fd)
        os.close(data_fd)


@_serialize_profile_mutation
def clear_active_profile(data_dir: Path) -> None:
    data_fd = _open_data_directory(data_dir)
    try:
        try:
            os.unlink("active-profile.json", dir_fd=data_fd)
            os.fsync(data_fd)
        except FileNotFoundError:
            pass
    finally:
        os.close(data_fd)


@_serialize_profile_mutation
def set_active_profile(data_dir: Path, profile_id: str) -> None:
    identifier = _profile_id(profile_id)
    data_fd = _open_data_directory(data_dir)
    profiles_fd = -1
    try:
        # Validate and publish beneath the same pinned data-directory generation.
        profiles_fd = _open_profiles_directory(data_dir, root_fd=data_fd)
        _read_profile_at(profiles_fd, identifier)
        _atomic_json_at(data_fd, "active-profile.json", {
            "schema_version": SCHEMA_VERSION, "profile_id": identifier,
            "updated_at": datetime.now(timezone.utc).isoformat(timespec="microseconds"),
        })
    finally:
        if profiles_fd >= 0:
            os.close(profiles_fd)
        os.close(data_fd)


def validate_profile_settings(settings: dict, current_settings: dict,
                              validator: Callable[..., dict]) -> dict:
    """Validate a profile without allowing it to grant Central Permissions."""
    candidate = validator(settings, current_settings=current_settings)
    if not isinstance(candidate, dict):
        raise ValueError("Profile settings validator returned an invalid result.")
    # Proactive output is a separately managed master permission, not a
    # transferable behaviour preference. Only Central Permissions may change it.
    if "proactive_enabled" in current_settings:
        candidate["proactive_enabled"] = current_settings["proactive_enabled"]
    return candidate


def profile_apply_summary(current: dict, candidate: dict,
                          current_hardware: dict | None = None,
                          candidate_hardware: dict | None = None,
                          current_character_profile: dict | None = None,
                          candidate_character_profile: dict | None = None,
                          current_model_parameters: dict | None = None,
                          candidate_model_parameters: dict | None = None) -> dict:
    changed = sorted(key for key, value in candidate.items() if current.get(key) != value)
    hardware_changed = sorted(
        key for key, value in (candidate_hardware or {}).items()
        if (current_hardware or {}).get(key) != value
    )
    restart = sorted((set(changed) & RESTART_KEYS) | set(hardware_changed))
    return {
        "changed_keys": changed,
        "hardware_changed_keys": hardware_changed,
        "character_profile_changed": (candidate_character_profile is not None
                                      and candidate_character_profile != current_character_profile),
        "model_parameters_changed": (candidate_model_parameters is not None
                                    and candidate_model_parameters != current_model_parameters),
        "model_reload_required": "model" in changed,
        "restart_required_keys": restart,
        "restart_dependency_services": {
            key: ("llama.cpp inference service" if key == "model" or key in hardware_changed else "chatbot runtime")
            for key in restart
        },
        "takes_effect": ("after llama.cpp/chatbot runtime restart" if restart else
                         "after the selected model is reloaded" if "model" in changed else
                         "on subsequent inference requests for affected models" if candidate_model_parameters is not None
                         and candidate_model_parameters != current_model_parameters else
                         "on subsequent runtime operations"),
    }
