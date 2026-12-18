"""Saved, secret-free prompt drafts with bounded version history."""
from __future__ import annotations

import json
import os
import re
import tempfile
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path

SCHEMA_VERSION = 1
MAX_HISTORY = 10
MAX_DRAFTS = 100
_STORE_LOCK = threading.RLock()
PROMPT_DRAFT_STORE_LOCK = _STORE_LOCK


class PromptDraftConflict(Exception):
    """A prompt draft changed since the editor loaded its version."""

PROMPT_FIELDS = {
    "custom_instructions", "personality_state", "personality_preset",
    "personality_intensity", "trait_curiosity", "trait_humour", "trait_enthusiasm",
    "trait_sarcasm", "trait_friendliness", "trait_eccentricity",
    "response_length", "humour_level", "temperature", "top_p", "top_k",
    "repeat_penalty", "num_predict", "context_messages", "inference_timeout", "model",
}


def _directory(data_dir: Path) -> Path:
    directory = Path(data_dir) / "prompt-drafts"
    if directory.is_symlink():
        raise ValueError("Prompt draft directory must not be a symbolic link.")
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(directory, 0o700)
    return directory


def _id(value: object) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"[a-f0-9]{12}", value):
        raise ValueError("Prompt draft ID is invalid.")
    return value


def _clean(name: object, overrides: object) -> tuple[str, dict]:
    if not isinstance(name, str) or not name.strip() or len(name.strip()) > 48:
        raise ValueError("Prompt draft name must contain 1–48 characters.")
    if not isinstance(overrides, dict) or not overrides or set(overrides) - PROMPT_FIELDS:
        raise ValueError("Prompt draft contains unsupported or secret fields.")
    if "custom_instructions" in overrides and (
        not isinstance(overrides["custom_instructions"], str) or len(overrides["custom_instructions"]) > 4000
    ):
        raise ValueError("Prompt instructions must be text of at most 4000 characters.")
    return " ".join(name.split()), dict(overrides)


def _write(path: Path, payload: dict) -> None:
    fd, temporary = tempfile.mkstemp(prefix=".prompt-draft-", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False, indent=2, sort_keys=True)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(temporary, 0o600)
        os.replace(temporary, path)
    except Exception:
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise


def _history_entry(version: int, updated_at: str, name: str, overrides: dict) -> dict:
    return {"version": version, "updated_at": updated_at, "name": name, "overrides": dict(overrides)}


def _validated_history(value: object) -> list[dict]:
    if value is None:
        return []
    if not isinstance(value, list) or len(value) > MAX_HISTORY:
        raise ValueError("Prompt draft version history is invalid.")
    result = []
    for item in value:
        if not isinstance(item, dict) or set(item) != {"version", "updated_at", "name", "overrides"}:
            raise ValueError("Prompt draft history entry is invalid.")
        version = item["version"]
        if isinstance(version, bool) or not isinstance(version, int) or version < 1:
            raise ValueError("Prompt draft history version is invalid.")
        if not isinstance(item["updated_at"], str) or len(item["updated_at"]) > 64:
            raise ValueError("Prompt draft history timestamp is invalid.")
        name, overrides = _clean(item["name"], item["overrides"])
        result.append(_history_entry(version, item["updated_at"], name, overrides))
    return result


def create_prompt_draft(data_dir: Path, name: str, overrides: dict) -> dict:
    with _STORE_LOCK:
        directory = _directory(data_dir)
        clean_name, clean_overrides = _clean(name, overrides)
        existing = sum(1 for path in directory.glob("*.json")
                       if not path.is_symlink() and re.fullmatch(r"[a-f0-9]{12}\.json", path.name))
        if existing >= MAX_DRAFTS:
            raise ValueError(f"Prompt draft limit reached ({MAX_DRAFTS}). Delete an old draft before creating another.")
        identifier = uuid.uuid4().hex[:12]
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        result = {
            "schema_version": SCHEMA_VERSION, "id": identifier, "name": clean_name,
            "created_at": now, "updated_at": now, "version": 1,
            "history": [], "overrides": clean_overrides,
        }
        _write(directory / f"{identifier}.json", result)
        return result

def read_prompt_draft(data_dir: Path, draft_id: str) -> dict:
    directory = _directory(data_dir)
    identifier = _id(draft_id)
    path = directory / f"{identifier}.json"
    if path.is_symlink():
        raise ValueError("Prompt draft must not be a symbolic link.")
    result = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(result, dict) or result.get("schema_version") != SCHEMA_VERSION or result.get("id") != identifier:
        raise ValueError("Prompt draft is invalid or unsupported.")
    result["name"], result["overrides"] = _clean(result.get("name"), result.get("overrides"))
    version = result.get("version", 1)
    if isinstance(version, bool) or not isinstance(version, int) or version < 1:
        raise ValueError("Prompt draft version is invalid.")
    result["version"] = version
    result["history"] = _validated_history(result.get("history", []))
    return result


def _require_expected_version(current: dict, expected_version: object) -> None:
    if isinstance(expected_version, bool) or not isinstance(expected_version, int) or expected_version < 1:
        raise ValueError("A valid expected prompt-draft version is required. Reload the draft before changing it.")
    if current["version"] != expected_version:
        raise PromptDraftConflict(
            f"This prompt draft is now version {current['version']}; your editor loaded version {expected_version}. "
            "Reload it and review your changes before retrying."
        )


def update_prompt_draft(data_dir: Path, draft_id: str, name: str, overrides: dict, expected_version: int) -> dict:
    with _STORE_LOCK:
        current = read_prompt_draft(data_dir, draft_id)
        _require_expected_version(current, expected_version)
        clean_name, clean_overrides = _clean(name, overrides)
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        history = (current["history"] + [
            _history_entry(current["version"], current["updated_at"], current["name"], current["overrides"])
        ])[-MAX_HISTORY:]
        updated = {
            **current, "name": clean_name, "overrides": clean_overrides,
            "version": current["version"] + 1, "updated_at": now, "history": history,
        }
        _write(_directory(data_dir) / f"{current['id']}.json", updated)
        return updated

def restore_prompt_draft_version(data_dir: Path, draft_id: str, version: int, confirmation: str, expected_version: int) -> dict:
    with _STORE_LOCK:
        current = read_prompt_draft(data_dir, draft_id)
        _require_expected_version(current, expected_version)
        if confirmation != f"RESTORE PROMPT {current['id']} VERSION {version}":
            raise PermissionError("Type the exact RESTORE PROMPT <id> VERSION <version> confirmation.")
        if isinstance(version, bool) or not isinstance(version, int):
            raise ValueError("Prompt draft version must be an integer.")
        selected = next((item for item in current["history"] if item["version"] == version), None)
        if selected is None:
            raise LookupError("That prompt draft version is no longer available.")
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        history = (current["history"] + [
            _history_entry(current["version"], current["updated_at"], current["name"], current["overrides"])
        ])[-MAX_HISTORY:]
        restored = {
            **current, "name": selected["name"], "overrides": dict(selected["overrides"]),
            "version": current["version"] + 1, "updated_at": now, "history": history,
        }
        _write(_directory(data_dir) / f"{current['id']}.json", restored)
        return restored

def list_prompt_drafts(data_dir: Path) -> list[dict]:
    directory = _directory(data_dir)
    result = []
    for path in sorted(directory.glob("*.json")):
        if path.is_symlink() or not re.fullmatch(r"[a-f0-9]{12}\.json", path.name):
            continue
        try:
            draft = read_prompt_draft(data_dir, path.stem)
            result.append({
                "id": draft["id"], "name": draft["name"],
                "created_at": draft.get("created_at", ""),
                "updated_at": draft.get("updated_at", ""),
                "version": draft["version"],
                "history_count": len(draft["history"]),
                "field_count": len(draft["overrides"]),
            })
        except (OSError, ValueError, TypeError, json.JSONDecodeError):
            continue
    return result


def delete_prompt_draft(data_dir: Path, draft_id: str, confirmation: str, expected_version: int) -> None:
    with _STORE_LOCK:
        directory = _directory(data_dir)
        identifier = _id(draft_id)
        if confirmation != f"DELETE PROMPT {identifier}":
            raise PermissionError("Type the exact DELETE PROMPT <id> confirmation.")
        current = read_prompt_draft(data_dir, identifier)
        _require_expected_version(current, expected_version)
        (directory / f"{identifier}.json").unlink()

