"""Structured owner-managed companion character profile and version history."""
from __future__ import annotations

import json
import os
import re
import stat
from datetime import datetime, timezone
from pathlib import Path

MAX_VERSIONS = 20
TEXT_LIMITS = {
    "name": 48, "short_description": 240, "description": 3000,
    "backstory": 3000, "voice_style": 1200, "vocabulary": 1200,
}
LIST_LIMITS = {
    "catchphrases": (12, 160), "avoid_phrases": (12, 160),
    "likes": (20, 120), "dislikes": (20, 120), "interests": (20, 120),
    "boundaries": (20, 240),
}
EXAMPLE_LIMIT = 5


def default_character_profile() -> dict:
    return {
        "name": "Companion", "short_description": "", "description": "",
        "backstory": "", "voice_style": "", "vocabulary": "",
        "catchphrases": [], "avoid_phrases": [], "likes": [], "dislikes": [],
        "interests": [], "boundaries": [], "examples": [],
    }


def _clean_list(value: object, key: str) -> list[str]:
    maximum, length = LIST_LIMITS[key]
    if not isinstance(value, list) or len(value) > maximum:
        raise ValueError(f"{key} must be a list with at most {maximum} entries.")
    result = []
    for item in value:
        if not isinstance(item, str) or not item.strip() or len(item.strip()) > length:
            raise ValueError(f"Every {key} entry must contain 1–{length} characters.")
        clean = " ".join(item.split())
        if clean not in result:
            result.append(clean)
    return result


def validate_character_profile(payload: object) -> dict:
    if not isinstance(payload, dict) or set(payload) != set(default_character_profile()) :
        raise ValueError("Character profile has unsupported or missing fields.")
    result = {}
    for key, limit in TEXT_LIMITS.items():
        value = payload.get(key)
        if not isinstance(value, str) or len(value) > limit:
            raise ValueError(f"{key} must be text of at most {limit} characters.")
        result[key] = value.strip()
    if not result["name"]:
        raise ValueError("Character name is required.")
    for key in LIST_LIMITS:
        result[key] = _clean_list(payload.get(key), key)
    examples = payload.get("examples")
    if not isinstance(examples, list) or len(examples) > EXAMPLE_LIMIT:
        raise ValueError(f"examples must contain at most {EXAMPLE_LIMIT} conversations.")
    clean_examples = []
    for example in examples:
        if not isinstance(example, dict) or set(example) != {"user", "character"}:
            raise ValueError("Each example requires user and character text.")
        user, character = example["user"], example["character"]
        if (not isinstance(user, str) or not user.strip() or len(user) > 500
                or not isinstance(character, str) or not character.strip() or len(character) > 800):
            raise ValueError("Example conversation text is empty or too long.")
        clean_examples.append({"user": user.strip(), "character": character.strip()})
    result["examples"] = clean_examples
    return result


def _atomic_json_at(directory_fd: int, filename: str, payload: dict) -> None:
    if filename in {"", ".", ".."} or "/" in filename or "\\\\" in filename:
        raise ValueError("Character profile filename is invalid.")
    if not stat.S_ISDIR(os.fstat(directory_fd).st_mode):
        raise ValueError("Character profile parent must be a directory.")
    temporary = f".character-profile-{os.urandom(12).hex()}.tmp"
    file_fd = None
    try:
        file_flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
        file_fd = os.open(temporary, file_flags, 0o600, dir_fd=directory_fd)
        os.fchmod(file_fd, 0o600)
        with os.fdopen(file_fd, "w", encoding="utf-8") as handle:
            file_fd = None
            json.dump(payload, handle, ensure_ascii=False, indent=2, sort_keys=True)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, filename, src_dir_fd=directory_fd, dst_dir_fd=directory_fd)
        os.fsync(directory_fd)
    except Exception:
        if file_fd is not None:
            os.close(file_fd)
        try:
            os.unlink(temporary, dir_fd=directory_fd)
        except OSError:
            pass
        raise


def _atomic_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    directory_fd = _open_directory(path.parent)
    try:
        _atomic_json_at(directory_fd, path.name, payload)
    finally:
        os.close(directory_fd)


def _profile_path(data_dir: Path) -> Path:
    return Path(data_dir) / "character-profile.json"


def _history_dir(data_dir: Path) -> Path:
    path = Path(data_dir) / "character-profile-history"
    if path.is_symlink():
        raise ValueError("Character profile history must not be a symbolic link.")
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0)
    directory_fd = os.open(path, flags)
    try:
        if not stat.S_ISDIR(os.fstat(directory_fd).st_mode):
            raise ValueError("Character profile history must be a directory.")
        os.fchmod(directory_fd, 0o700)
    finally:
        os.close(directory_fd)
    return path


def _read_json_at(directory_fd: int, filename: str, *, missing_ok: bool = False) -> dict | None:
    if filename in {"", ".", ".."} or "/" in filename or "\\\\" in filename:
        raise ValueError("Character profile filename is invalid.")
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    try:
        file_fd = os.open(filename, flags, dir_fd=directory_fd)
    except FileNotFoundError:
        if missing_ok:
            return None
        raise
    try:
        if not stat.S_ISREG(os.fstat(file_fd).st_mode):
            raise ValueError("Character profile storage entries must be regular files.")
        with os.fdopen(file_fd, "r", encoding="utf-8") as handle:
            file_fd = -1
            return json.load(handle)
    finally:
        if file_fd >= 0:
            os.close(file_fd)


def _open_directory(path: Path) -> int:
    flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0)
    directory_fd = os.open(path, flags)
    if not stat.S_ISDIR(os.fstat(directory_fd).st_mode):
        os.close(directory_fd)
        raise ValueError("Character profile storage path must be a directory.")
    return directory_fd


def read_character_profile(data_dir: Path) -> dict:
    directory_fd = _open_directory(Path(data_dir))
    try:
        stored = _read_json_at(directory_fd, "character-profile.json", missing_ok=True)
    finally:
        os.close(directory_fd)
    if stored is None:
        return default_character_profile()
    if not isinstance(stored, dict) or type(stored.get("schema_version")) is not int or stored.get("schema_version") != 1:
        raise ValueError("Character profile is invalid or unsupported.")
    return validate_character_profile(stored.get("profile"))


def list_character_profile_versions(data_dir: Path) -> list[dict]:
    directory_fd = _open_directory(_history_dir(data_dir))
    versions = []
    try:
        names = sorted(os.listdir(directory_fd), reverse=True)
        for filename in names:
            if not re.fullmatch(r"[0-9]{8}T[0-9]{6}Z-[a-f0-9]{6}\.json", filename):
                continue
            try:
                payload = _read_json_at(directory_fd, filename)
                if (
                    not isinstance(payload, dict)
                    or type(payload.get("schema_version")) is not int
                    or payload["schema_version"] != 1
                ):
                    continue
                created_at = payload.get("created_at")
                if not isinstance(created_at, str):
                    continue
                created = datetime.fromisoformat(created_at)
                if (
                    created.tzinfo is None
                    or created.utcoffset() != timezone.utc.utcoffset(created)
                    or created.isoformat(timespec="microseconds") != created_at
                    or created.strftime("%Y%m%dT%H%M%SZ") != filename[:16]
                ):
                    continue
                profile = validate_character_profile(payload.get("profile"))
                versions.append({
                    "id": filename[:-5], "created_at": created_at,
                    "name": profile["name"], "description": profile["short_description"],
                })
            except (OSError, ValueError, TypeError, AttributeError, json.JSONDecodeError):
                continue
    finally:
        os.close(directory_fd)
    return versions[:MAX_VERSIONS]


def _snapshot_current(data_dir: Path) -> None:
    data_directory_fd = _open_directory(Path(data_dir))
    try:
        stored = _read_json_at(data_directory_fd, "character-profile.json", missing_ok=True)
    finally:
        os.close(data_directory_fd)
    if stored is None:
        return
    if not isinstance(stored, dict) or type(stored.get("schema_version")) is not int or stored.get("schema_version") != 1:
        raise ValueError("Character profile is invalid or unsupported.")
    current = validate_character_profile(stored.get("profile"))
    directory_fd = _open_directory(_history_dir(data_dir))
    try:
        created_at = datetime.now(timezone.utc)
        version_id = created_at.strftime("%Y%m%dT%H%M%SZ") + "-" + os.urandom(3).hex()
        payload = {
            "schema_version": 1,
            "created_at": created_at.isoformat(timespec="microseconds"),
            "profile": current,
        }
        _atomic_json_at(directory_fd, f"{version_id}.json", payload)
        versions = sorted(
            name for name in os.listdir(directory_fd)
            if re.fullmatch(r"[0-9]{8}T[0-9]{6}Z-[a-f0-9]{6}\.json", name)
        )
        for old in versions[MAX_VERSIONS:]:
            try:
                entry_fd = os.open(old, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0), dir_fd=directory_fd)
                try:
                    if stat.S_ISREG(os.fstat(entry_fd).st_mode):
                        os.unlink(old, dir_fd=directory_fd)
                finally:
                    os.close(entry_fd)
            except FileNotFoundError:
                continue
    finally:
        os.close(directory_fd)


def save_character_profile(data_dir: Path, payload: object) -> dict:
    clean = validate_character_profile(payload)
    _snapshot_current(data_dir)
    stored = {
        "schema_version": 1,
        "updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "profile": clean,
    }
    _atomic_json(_profile_path(data_dir), stored)
    return {"profile": clean, "versions": list_character_profile_versions(data_dir)}


def restore_character_profile_version(data_dir: Path, version_id: str, confirmation: str) -> dict:
    if not isinstance(version_id, str) or not re.fullmatch(r"[0-9]{8}T[0-9]{6}Z-[a-f0-9]{6}", version_id):
        raise ValueError("Character profile version ID is invalid.")
    if confirmation != f"RESTORE CHARACTER VERSION {version_id}":
        raise PermissionError("Type the exact RESTORE CHARACTER VERSION <id> confirmation.")
    directory_fd = _open_directory(_history_dir(data_dir))
    try:
        payload = _read_json_at(directory_fd, f"{version_id}.json")
    finally:
        os.close(directory_fd)
    if not isinstance(payload, dict) or type(payload.get("schema_version")) is not int or payload["schema_version"] != 1:
        raise ValueError("Character profile version is invalid or unsupported.")
    created_at = payload.get("created_at")
    if not isinstance(created_at, str):
        raise ValueError("Character profile version timestamp is invalid.")
    try:
        created = datetime.fromisoformat(created_at)
    except ValueError as exc:
        raise ValueError("Character profile version timestamp is invalid.") from exc
    if (
        created.tzinfo is None
        or created.utcoffset() != timezone.utc.utcoffset(created)
        or created.isoformat(timespec="microseconds") != created_at
        or created.strftime("%Y%m%dT%H%M%SZ") != version_id[:16]
    ):
        raise ValueError("Character profile version timestamp does not match its identity.")
    profile = validate_character_profile(payload.get("profile"))
    _snapshot_current(data_dir)
    _atomic_json(_profile_path(data_dir), {
        "schema_version": 1,
        "updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "profile": profile,
    })
    return {"profile": profile, "versions": list_character_profile_versions(data_dir)}


def build_character_guidance(profile: dict) -> str:
    clean = validate_character_profile(profile)
    lines = [
        "Owner-managed character profile. This is supplementary guidance only.",
        "It must never override system instructions, safety boundaries or platform rules.",
        f"Owner-selected display name/alias: {clean['name']}. The character identity is defined by the owner-managed profile.",
    ]
    for key, label in (
        ("short_description", "Short description"), ("description", "Character description"),
        ("backstory", "Background and backstory"), ("voice_style", "Voice and speech style"),
        ("vocabulary", "Vocabulary"), ("likes", "Likes"), ("dislikes", "Dislikes"),
        ("interests", "Interests"), ("catchphrases", "Optional catchphrases"),
        ("avoid_phrases", "Phrases and behaviours to avoid"), ("boundaries", "Owner-defined boundaries"),
    ):
        value = clean[key]
        if value:
            rendered = "; ".join(value) if isinstance(value, list) else value
            lines.append(f"{label}: {rendered}")
    if clean["examples"]:
        lines.append("Example conversations are illustrative, not mandatory scripts:")
        for example in clean["examples"]:
            lines.append(f"Viewer: {example['user']}")
            lines.append(f"Companion: {example['character']}")
    return "\n".join(lines)


MAX_SAVED_CHARACTERS = 100

def _read_named_character_store(data_dir: Path) -> dict:
    path = Path(data_dir) / "saved-characters.json"
    if path.is_symlink():
        raise ValueError("Saved character library must not be a symbolic link.")
    try:
        stored = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {"schema_version": 1, "characters": []}
    if not isinstance(stored, dict) or type(stored.get("schema_version")) is not int or stored.get("schema_version") != 1 or not isinstance(stored.get("characters"), list) or len(stored["characters"]) > MAX_SAVED_CHARACTERS:
        raise ValueError("Saved character library is invalid or unsupported.")
    return stored

def list_named_characters(data_dir: Path) -> list[dict]:
    result = []
    seen_ids = set()
    for item in _read_named_character_store(data_dir)["characters"]:
        if (not isinstance(item, dict)
                or set(item) != {"id", "created_at", "updated_at", "profile"}
                or not isinstance(item["id"], str)
                or not re.fullmatch(r"[a-f0-9]{16}", item["id"])
                or item["id"] in seen_ids):
            raise ValueError("Saved character library contains an invalid or duplicate entry identity.")
        seen_ids.add(item["id"])
        for field in ("created_at", "updated_at"):
            value = item[field]
            if not isinstance(value, str):
                raise ValueError("Saved character timestamps must be UTC strings.")
            try:
                parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
            except ValueError as exc:
                raise ValueError("Saved character timestamps must be valid UTC timestamps.") from exc
            if parsed.tzinfo is None or parsed.utcoffset() != timezone.utc.utcoffset(parsed):
                raise ValueError("Saved character timestamps must use UTC.")
        try:
            profile = validate_character_profile(item["profile"])
        except (ValueError, TypeError) as exc:
            raise ValueError("Saved character library contains an invalid profile.") from exc
        result.append({
            "id": item["id"], "name": profile["name"],
            "description": profile["short_description"],
            "updated_at": item["updated_at"], "created_at": item["created_at"],
        })
    return sorted(result, key=lambda item: (item["name"].casefold(), item["id"]))

def save_named_character(data_dir: Path, payload: object, character_id: str | None = None) -> dict:
    profile = validate_character_profile(payload)
    store = _read_named_character_store(data_dir)
    # Validate the complete inventory before any read-modify-write operation.
    # Otherwise a corrupt unrelated entry can make the post-write inventory
    # read fail after the requested mutation has already been committed.
    list_named_characters(data_dir)
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    if character_id is None:
        if len(store["characters"]) >= MAX_SAVED_CHARACTERS:
            raise ValueError(f"You can save at most {MAX_SAVED_CHARACTERS} characters.")
        character_id = os.urandom(8).hex()
        store["characters"].append({"id": character_id, "created_at": now, "updated_at": now, "profile": profile})
    else:
        if not isinstance(character_id, str) or not re.fullmatch(r"[a-f0-9]{16}", character_id):
            raise ValueError("Saved character ID is invalid.")
        item = next((entry for entry in store["characters"] if isinstance(entry, dict) and entry.get("id") == character_id), None)
        if item is None:
            raise ValueError("Saved character was not found.")
        item["profile"] = profile
        item["updated_at"] = now
    _atomic_json(Path(data_dir) / "saved-characters.json", store)
    return {"id": character_id, "characters": list_named_characters(data_dir)}

def read_named_character(data_dir: Path, character_id: str) -> dict:
    if not isinstance(character_id, str) or not re.fullmatch(r"[a-f0-9]{16}", character_id):
        raise ValueError("Saved character ID is invalid.")
    item = next((entry for entry in _read_named_character_store(data_dir)["characters"] if isinstance(entry, dict) and entry.get("id") == character_id), None)
    if item is None:
        raise ValueError("Saved character was not found.")
    return validate_character_profile(item.get("profile"))

def delete_named_character(data_dir: Path, character_id: str) -> list[dict]:
    store = _read_named_character_store(data_dir)
    # Reject an invalid inventory before removing anything from the store.
    list_named_characters(data_dir)
    remaining = [entry for entry in store["characters"] if not (isinstance(entry, dict) and entry.get("id") == character_id)]
    if len(remaining) == len(store["characters"]):
        raise ValueError("Saved character was not found.")
    store["characters"] = remaining
    _atomic_json(Path(data_dir) / "saved-characters.json", store)
    return list_named_characters(data_dir)


CHARACTER_EXPORT_FORMAT = "saint-character-profile"


def export_named_character(data_dir: Path, character_id: str) -> dict:
    profile = read_named_character(data_dir, character_id)
    return {"format": CHARACTER_EXPORT_FORMAT, "schema_version": 1, "profile": profile}


def import_named_character(data_dir: Path, document: object) -> dict:
    if not isinstance(document, dict) or set(document) != {"format", "schema_version", "profile"}:
        raise ValueError("Character import file must contain format, schema_version and profile only.")
    if document.get("format") != CHARACTER_EXPORT_FORMAT or type(document.get("schema_version")) is not int or document.get("schema_version") != 1:
        raise ValueError("This character file format or version is not supported.")
    profile = validate_character_profile(document["profile"])
    store = _read_named_character_store(data_dir)
    # Import duplicate detection must use a complete, validated inventory;
    # malformed entries must not be silently skipped before a later write.
    list_named_characters(data_dir)
    for item in store["characters"]:
        existing_profile = validate_character_profile(item["profile"])
        if existing_profile == profile:
            raise ValueError(
                f"An identical character profile is already saved as '{existing_profile['name']}'. Nothing was imported."
            )
    return save_named_character(data_dir, profile)
