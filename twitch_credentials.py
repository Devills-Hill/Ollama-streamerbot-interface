"""Secure storage for native Twitch application credentials.

Credentials are deliberately kept outside settings.json and browser-facing
configuration. Access tokens are short-lived and must not be persisted here.
"""
from __future__ import annotations

import json
import os
import stat
import tempfile
import unicodedata
from pathlib import Path
from typing import Any

_MAX_CREDENTIAL_BYTES = 16 * 1024
_SECRET_NAME = "twitch-app-credentials.json"


def _credential_path(data_dir: Path) -> Path:
    return Path(data_dir) / _SECRET_NAME


def _unique_json_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    """Reject duplicate JSON keys instead of silently accepting the last value."""
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Twitch credential storage contains duplicate fields.")
        result[key] = value
    return result


def _read_file(data_dir: Path) -> dict[str, str] | None:
    path = _credential_path(data_dir)
    flags = (os.O_RDONLY | getattr(os, "O_CLOEXEC", 0)
             | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0))
    try:
        descriptor = os.open(path, flags)
    except FileNotFoundError:
        return None
    except OSError as exc:
        raise ValueError("Twitch credential storage must be a regular, non-symlink file.") from exc
    try:
        info = os.fstat(descriptor)
        if not stat.S_ISREG(info.st_mode) or info.st_size > _MAX_CREDENTIAL_BYTES:
            raise ValueError("Twitch credential storage is invalid.")
        if stat.S_IMODE(info.st_mode) & 0o077:
            raise ValueError("Twitch credential storage permissions must be private.")
        with os.fdopen(descriptor, "rb") as handle:
            descriptor = -1
            raw = handle.read(_MAX_CREDENTIAL_BYTES + 1)
        if len(raw) > _MAX_CREDENTIAL_BYTES:
            raise ValueError("Twitch credential storage exceeds the size limit.")
        payload: Any = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_json_object)
        if not isinstance(payload, dict) or set(payload) != {"client_id", "client_secret"}:
            raise ValueError("Twitch credential storage has an invalid format.")
        return validate_twitch_credentials(payload)
    except (UnicodeDecodeError, json.JSONDecodeError, RecursionError) as exc:
        raise ValueError("Twitch credential storage is unreadable.") from exc
    finally:
        if descriptor >= 0:
            os.close(descriptor)


def validate_twitch_credentials(payload: object) -> dict[str, str]:
    if not isinstance(payload, dict) or set(payload) != {"client_id", "client_secret"}:
        raise ValueError("Provide only a Twitch client ID and client secret.")
    client_id = payload.get("client_id")
    client_secret = payload.get("client_secret")
    if not isinstance(client_id, str) or not client_id.strip() or len(client_id) > 256:
        raise ValueError("Twitch client ID must be non-empty bounded text.")
    if not isinstance(client_secret, str) or not client_secret.strip() or len(client_secret) > 4096:
        raise ValueError("Twitch client secret must be non-empty bounded text.")
    if any(unicodedata.category(char) == "Cc" for char in client_id + client_secret):
        raise ValueError("Twitch credentials must not contain control characters.")
    return {"client_id": client_id.strip(), "client_secret": client_secret.strip()}


def read_twitch_credentials(data_dir: Path, *, environ: dict[str, str] | None = None) -> dict[str, str] | None:
    """Read environment credentials first, then dashboard-managed credentials.

    Compose/.env is the recommended deployment source and must override any
    older dashboard-saved pair so operators can rotate credentials centrally.
    """
    source = os.environ if environ is None else environ
    client_id = source.get("TWITCH_CLIENT_ID", "")
    client_secret = source.get("TWITCH_CLIENT_SECRET", "")
    if client_id or client_secret:
        return validate_twitch_credentials({"client_id": client_id, "client_secret": client_secret})
    return _read_file(data_dir)


def save_twitch_credentials(data_dir: Path, payload: object, *, clear: bool = False) -> None:
    path = _credential_path(data_dir)
    if path.is_symlink():
        raise ValueError("Twitch credential storage must not be a symbolic link.")
    if clear:
        path.unlink(missing_ok=True)
        return
    credentials = validate_twitch_credentials(payload)
    encoded = (json.dumps(credentials, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8")
    if len(encoded) > _MAX_CREDENTIAL_BYTES:
        raise ValueError("Twitch credentials exceed the storage size limit.")
    Path(data_dir).mkdir(mode=0o700, parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=".twitch-credentials-", dir=data_dir)
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "wb") as handle:
            handle.write(encoded)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    except Exception:
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise


def twitch_credentials_revision(data_dir: Path) -> str:
    """Return a non-secret revision identifier; never return credential material."""
    path = _credential_path(data_dir)
    if path.is_symlink():
        raise ValueError("Twitch credential storage must not be a symbolic link.")
    try:
        info = path.stat(follow_symlinks=False)
    except FileNotFoundError:
        return "none"
    if not stat.S_ISREG(info.st_mode):
        raise ValueError("Twitch credential storage must be a regular file.")
    return f"dashboard:{info.st_dev}:{info.st_ino}:{info.st_mtime_ns}:{info.st_size}"
