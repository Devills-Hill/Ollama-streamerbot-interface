"""Saved, secret-free prompt drafts for the owner-only prompt laboratory."""
from __future__ import annotations

import json
import os
import re
import tempfile
import uuid
from datetime import datetime, timezone
from pathlib import Path

SCHEMA_VERSION = 1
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


def create_prompt_draft(data_dir: Path, name: str, overrides: dict) -> dict:
    directory = _directory(data_dir)
    clean_name, clean_overrides = _clean(name, overrides)
    identifier = uuid.uuid4().hex[:12]
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    result = {
        "schema_version": SCHEMA_VERSION, "id": identifier, "name": clean_name,
        "created_at": now, "updated_at": now, "overrides": clean_overrides,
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
    return result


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
                "field_count": len(draft["overrides"]),
            })
        except (OSError, ValueError, TypeError, json.JSONDecodeError):
            continue
    return result


def delete_prompt_draft(data_dir: Path, draft_id: str, confirmation: str) -> None:
    directory = _directory(data_dir)
    identifier = _id(draft_id)
    if confirmation != f"DELETE PROMPT {identifier}":
        raise PermissionError("Type the exact DELETE PROMPT <id> confirmation.")
    read_prompt_draft(data_dir, identifier)
    (directory / f"{identifier}.json").unlink()
