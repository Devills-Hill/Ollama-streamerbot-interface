"""Non-destructive first-run setup and recovery overview."""
from __future__ import annotations

import json
import os
import re
import secrets
import stat
from datetime import datetime, timezone
from pathlib import Path


VALID_PERSONALITY_PRESETS = {"Balanced companion", "Quiet observer"}


def _state_path(data_dir: Path) -> Path:
    return Path(data_dir) / "setup-state.json"


def _open_state_directory(data_dir: Path, *, create: bool = False) -> int:
    root = Path(data_dir)
    if create:
        root.mkdir(parents=True, exist_ok=True)
    flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0)
    descriptor = os.open(root, flags)
    if not stat.S_ISDIR(os.fstat(descriptor).st_mode):
        os.close(descriptor)
        raise ValueError("Setup state directory must be a real directory.")
    return descriptor


def read_setup_state(data_dir: Path) -> dict:
    directory_fd = -1
    descriptor = -1
    try:
        directory_fd = _open_state_directory(data_dir)
        flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
        descriptor = os.open("setup-state.json", flags, dir_fd=directory_fd)
        metadata = os.fstat(descriptor)
        if not stat.S_ISREG(metadata.st_mode) or metadata.st_size > 65536:
            return {"completed": False}
        raw = os.read(descriptor, 65537)
        if len(raw) > 65536:
            return {"completed": False}
        value = json.loads(raw.decode("utf-8"))
        if (
            isinstance(value, dict)
            and type(value.get("schema_version")) is int
            and value.get("schema_version") == 1
            and isinstance(value.get("completed"), bool)
        ):
            if not value["completed"]:
                return value
            completed_at = value.get("completed_at")
            if not isinstance(completed_at, str) or not completed_at.strip():
                return {"completed": False}
            try:
                parsed = datetime.fromisoformat(completed_at.replace("Z", "+00:00"))
            except ValueError:
                return {"completed": False}
            if parsed.tzinfo is None or parsed.utcoffset() != timezone.utc.utcoffset(parsed):
                return {"completed": False}
            return value
    except (OSError, ValueError, TypeError):
        pass
    finally:
        if descriptor >= 0:
            os.close(descriptor)
        if directory_fd >= 0:
            os.close(directory_fd)
    return {"completed": False}


def mark_setup_complete(data_dir: Path) -> dict:
    directory_fd = _open_state_directory(data_dir, create=True)
    payload = {
        "schema_version": 1, "completed": True,
        "completed_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    temporary = None
    descriptor = -1
    try:
        for _ in range(10):
            candidate = f".setup-state-{secrets.token_hex(8)}.tmp"
            try:
                descriptor = os.open(
                    candidate, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600,
                    dir_fd=directory_fd,
                )
                temporary = candidate
                break
            except FileExistsError:
                continue
        if descriptor < 0 or temporary is None:
            raise OSError("Unable to allocate a unique setup-state temporary file.")
        os.fchmod(descriptor, 0o600)
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            descriptor = -1
            json.dump(payload, handle)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(
            temporary, "setup-state.json",
            src_dir_fd=directory_fd, dst_dir_fd=directory_fd,
        )
        temporary = None
        os.fsync(directory_fd)
    except Exception:
        if descriptor >= 0:
            os.close(descriptor)
        if temporary is not None:
            try:
                os.unlink(temporary, dir_fd=directory_fd)
            except OSError:
                pass
        raise
    finally:
        os.close(directory_fd)
    return payload


def reopen_setup(data_dir: Path) -> None:
    try:
        directory_fd = _open_state_directory(data_dir)
    except FileNotFoundError:
        return
    try:
        try:
            os.unlink("setup-state.json", dir_fd=directory_fd)
        except FileNotFoundError:
            pass
        os.fsync(directory_fd)
    finally:
        os.close(directory_fd)


def build_setup_overview(
    data_dir: Path, settings: dict, llama: dict, streamerbot: dict,
    runtime: dict, capabilities: dict, hardware: dict | None = None,
    obs: dict | None = None, emergency_stop: bool = False,
) -> dict:
    data_dir = Path(data_dir)
    settings = settings if isinstance(settings, dict) else {}
    runtime = runtime if isinstance(runtime, dict) else {}
    state = read_setup_state(data_dir)
    try:
        existing = any((data_dir / name).exists() for name in (
            "settings.json", "viewer_memory.json", "character_continuity.json",
            "model-selection.json", "chat_history.jsonl",
        ))
    except OSError:
        existing = True
    selected_event_keys = set()
    try:
        events = json.loads(settings.get("event_response_events_json", "{}"))
        if isinstance(events, dict) and len(events) <= 64:
            for source, items in events.items():
                if (
                    not isinstance(source, str) or not source.strip() or len(source) > 64
                    or not isinstance(items, list) or len(items) > 256
                ):
                    continue
                source_key = source.strip().casefold()
                selected_event_keys.update(
                    (source_key, name.strip().casefold())
                    for name in items
                    if isinstance(name, str) and name.strip() and len(name) <= 128
                )
    except (TypeError, ValueError):
        pass
    selected_events = len(selected_event_keys)
    llama = llama if isinstance(llama, dict) else {}
    model_ready = llama.get("connected") is True
    if model_ready:
        model_detail = "A model is loaded and ready."
    elif llama.get("state") == "loading":
        model_detail = "llama.cpp is reachable and loading model weights. Wait for its health check to report ready."
    elif llama.get("reachable") is True:
        model_detail = "llama.cpp is reachable but has not confirmed a loaded model. Select a GGUF model in Model Management and retry."
    elif llama.get("state") == "checking":
        model_detail = "The llama.cpp health check timed out. Check that the local inference service is responsive, then refresh preflight."
    else:
        model_detail = "The local inference service is not ready. Check its status and selected GGUF model in Model Management, then refresh preflight."
    streamerbot = streamerbot if isinstance(streamerbot, dict) else {}
    streamerbot_tcp_ready = streamerbot.get("connected") is True
    streamerbot_ready = runtime.get("connected") is True
    if streamerbot_ready:
        streamerbot_detail = "Authenticated WebSocket connected and subscriptions acknowledged."
    elif streamerbot_tcp_ready:
        streamerbot_detail = "The Streamer.bot TCP endpoint is reachable, but the authenticated WebSocket session or subscriptions are not ready. Open Streamer.bot settings and complete the connection setup."
    elif streamerbot.get("connected") is False:
        streamerbot_detail = "The configured Streamer.bot TCP endpoint is unreachable. Verify the host, port and Streamer.bot WebSocket server before reconnecting."
    else:
        streamerbot_detail = "The Streamer.bot connection could not be confirmed. Review the host, port and authenticated WebSocket status in Streamer.bot settings."
    obs = obs if isinstance(obs, dict) else {}
    obs_configured = obs.get("configured") is True
    obs_configuration_valid = obs.get("configuration_valid") is not False
    obs_connected = obs.get("connected") is True
    hardware_info = hardware.get("hardware", {}) if isinstance(hardware, dict) else {}
    cpu_info = hardware_info.get("cpu", {}) if isinstance(hardware_info, dict) else {}
    gpu_info = hardware_info.get("gpu", {}) if isinstance(hardware_info, dict) else {}
    gpu_available = gpu_info.get("available") is True
    hardware_detail = (
        f"{cpu_info.get('model', 'CPU unknown')} · {cpu_info.get('logical_cores', 'unknown')} logical cores; "
        + (f"{gpu_info.get('name')} · {gpu_info.get('memory_mb')} MiB" if gpu_available else "GPU details not exposed; review the System hardware panel.")
    )
    bot_login = settings.get("bot_login")
    bot_login_ready = isinstance(bot_login, str) and re.fullmatch(r"[A-Za-z0-9_]{1,25}", bot_login) is not None
    event_reactions_enabled = settings.get("event_reactions_enabled") is True
    event_reactions_ready = event_reactions_enabled and selected_events > 0
    event_reactions_detail = (
        f"{selected_events} response event(s) selected and event reactions are enabled."
        if event_reactions_ready else
        f"{selected_events} response event(s) selected, but event reactions are disabled."
        if selected_events else
        "Optional; choose response events and explicitly enable event reactions if desired."
    )
    memory_enabled = (settings.get("viewer_memory_enabled") is True
                      or settings.get("stream_memory_enabled") is True)
    personality_preset = settings.get("personality_preset", "Balanced companion")
    custom_instructions = settings.get("custom_instructions", "")
    character_ready = (
        isinstance(personality_preset, str) and personality_preset in VALID_PERSONALITY_PRESETS
    ) or (
        isinstance(custom_instructions, str) and bool(custom_instructions.strip())
    )
    steps = [
        {"id": "hardware", "title": "Hardware and inference allocation",
         "state": "ready" if gpu_available else "optional",
         "detail": hardware_detail, "tab": "system", "required": False},
        {"id": "inference", "title": "Local inference and model", "state": "ready" if model_ready else "attention",
         "detail": model_detail,
         "tab": "models", "required": True},
        {"id": "character", "title": "Companion identity", "state": "ready" if character_ready else "attention",
         "detail": "Character preset and owner guidance are available." if character_ready else "Review the Personality tab and character guidance.",
         "tab": "personality", "required": True},
        {"id": "twitch", "title": "Twitch bot identity", "state": "ready" if bot_login_ready else "attention",
         "detail": "Bot login is configured." if bot_login_ready else "Set the Twitch bot login on the Streamer.bot tab.",
         "tab": "streamerbot", "required": True},
        {"id": "streamerbot", "title": "Streamer.bot connection", "state": "ready" if streamerbot_ready else "attention",
         "detail": streamerbot_detail,
         "tab": "streamerbot", "required": True},
        {"id": "obs", "title": "OBS WebSocket connection", "state": "ready" if obs_connected else ("attention" if obs_configured or not obs_configuration_valid else "optional"),
         "detail": "OBS WebSocket is reachable; stream status was read without changing OBS state." if obs_connected else ("OBS connection settings could not be validated. Review the host, port and saved password in Connections before relying on OBS stream-state integration." if not obs_configuration_valid else ("OBS host and port are configured, but the WebSocket check failed. Open Connections and use Test connection to review the endpoint and password." if obs_configured else "Optional; configure the OBS WebSocket host and port if you want OBS stream-state integration.")),
         "tab": "streamerbot", "required": False},
        {"id": "events", "title": "Event reactions", "state": "ready" if event_reactions_ready else "optional",
         "detail": event_reactions_detail,
         "tab": "streamerbot", "required": False},
        {"id": "memory", "title": "Viewer memory and continuity", "state": "ready" if memory_enabled else "optional",
         "detail": "Memory features are enabled." if memory_enabled else "Optional; memory is currently disabled.",
         "tab": "memory", "required": False},
        {"id": "event_preview", "title": "Offline event-reaction preview",
         "state": "ready" if model_ready else "optional",
         "detail": "A synthetic OBS scene-change reaction can be previewed locally without sending an event to Streamer.bot, writing viewer history or changing live stream state.",
         "tab": "system", "required": False},
        {"id": "offline", "title": "Offline safety preview", "state": "ready" if settings.get("offline_mode") is True else "optional",
         "detail": "Offline Test Mode is enabled; outbound chat/actions are suppressed." if settings.get("offline_mode") is True else "Recommended before going live; enable Offline Test Mode to preview events safely.",
         "tab": "system", "required": False},
    ]
    required_ready = all(step["state"] == "ready" for step in steps if step["required"])
    warnings = [step["detail"] for step in steps if step["required"] and step["state"] != "ready"]
    live_blockers = list(warnings)
    if settings.get("offline_mode") is True:
        live_blockers.append("Offline Test Mode is enabled; disable it before allowing live outbound chat or actions.")
    if emergency_stop:
        live_blockers.append("Emergency stop is active; clear it in Safety → Emergency stop before enabling outbound effects.")
    go_live_ready = required_ready and settings.get("offline_mode") is not True and not emergency_stop
    return {
        "existing_installation": existing,
        "completed": state.get("completed") is True,
        "completed_at": state.get("completed_at", ""),
        "required_ready": required_ready,
        "go_live_ready": go_live_ready,
        "live_blockers": live_blockers,
        "steps": steps,
        "warnings": warnings,
        "non_destructive": True,
        "note": "The wizard guides and checks configuration; it does not overwrite existing settings, send public messages or execute actions.",
    }
