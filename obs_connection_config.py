"""Secure OBS WebSocket configuration shared by the dashboard and runtime."""
from __future__ import annotations

import json
import os
import socket
import stat
import tempfile
from pathlib import Path

DEFAULT_PORT = 4455
_MAX_PASSWORD_BYTES = 4096


def _secret_path(data_dir: Path) -> Path:
    return Path(data_dir) / "obs-websocket-secret"


def read_obs_password(data_dir: Path) -> str:
    path = _secret_path(data_dir)
    if path.is_symlink():
        raise ValueError("OBS credential storage must not be a symbolic link.")
    try:
        info = path.stat()
    except FileNotFoundError:
        return os.environ.get("OBS_WEBSOCKET_PASSWORD", "")
    if not stat.S_ISREG(info.st_mode) or info.st_size > _MAX_PASSWORD_BYTES:
        raise ValueError("OBS credential storage is invalid.")
    os.chmod(path, 0o600)
    return path.read_text(encoding="utf-8")


def save_obs_password(data_dir: Path, password: str | None, *, clear: bool = False) -> None:
    path = _secret_path(data_dir)
    if path.is_symlink():
        raise ValueError("OBS credential storage must not be a symbolic link.")
    if clear:
        path.unlink(missing_ok=True)
        return
    if password is None:
        return
    if not isinstance(password, str) or len(password.encode("utf-8")) > _MAX_PASSWORD_BYTES:
        raise ValueError("OBS password must be at most 4096 UTF-8 bytes.")
    Path(data_dir).mkdir(mode=0o700, parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=".obs-secret-", dir=data_dir)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(password)
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(temporary, 0o600)
        os.replace(temporary, path)
        os.chmod(path, 0o600)
    except Exception:
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise


def obs_password_revision(data_dir: Path) -> str:
    """Return a non-secret revision token for compare-and-save credential updates."""
    path = _secret_path(data_dir)
    if path.is_symlink():
        raise ValueError("OBS credential storage must not be a symbolic link.")
    try:
        info = path.stat()
    except FileNotFoundError:
        return "environment" if os.environ.get("OBS_WEBSOCKET_PASSWORD", "") else "none"
    if not stat.S_ISREG(info.st_mode) or info.st_size > _MAX_PASSWORD_BYTES:
        raise ValueError("OBS credential storage is invalid.")
    return f"dashboard:{info.st_dev}:{info.st_ino}:{info.st_mtime_ns}:{info.st_size}"

def obs_connection_config(settings: dict, data_dir: Path) -> dict:
    raw_host = settings.get("obs_websocket_host")
    if raw_host is None or raw_host == "":
        raw_host = os.environ.get("OBS_WEBSOCKET_HOST", "")
    if not isinstance(raw_host, str):
        raise ValueError("OBS WebSocket host must be text.")
    host = raw_host.strip()
    raw_port = settings.get("obs_websocket_port", os.environ.get("OBS_WEBSOCKET_PORT", DEFAULT_PORT))
    if isinstance(raw_port, bool) or not (type(raw_port) is int or (
            isinstance(raw_port, str) and raw_port.isascii() and raw_port.isdecimal())):
        raise ValueError("OBS WebSocket port must be a decimal integer between 1 and 65535.")
    port = int(raw_port)
    if not 1 <= port <= 65535:
        raise ValueError("OBS WebSocket port must be between 1 and 65535.")
    if host:
        host, port = validate_obs_endpoint(host, port)
    password = read_obs_password(data_dir)
    secret_path = _secret_path(data_dir)
    if secret_path.is_symlink():
        raise ValueError("OBS credential storage must not be a symbolic link.")
    password_source = "dashboard" if secret_path.exists() else ("environment" if password else "none")
    return {
        "host": host,
        "port": port,
        "password": password,
        "password_configured": bool(password),
        "password_source": password_source,
        "source": "dashboard" if settings.get("obs_websocket_host") or settings.get("obs_websocket_port") else "environment/default",
    }


def validate_obs_endpoint(host: object, port: object) -> tuple[str, int]:
    if not isinstance(host, str) or len(host.strip()) > 253:
        raise ValueError("Enter a valid OBS host name or IP address.")
    clean_host = host.strip()
    if not clean_host or any(char.isspace() for char in clean_host) or any(char in clean_host for char in "/\\\\@"):
        raise ValueError("Enter a valid OBS host name or IP address.")
    if isinstance(port, bool):
        raise ValueError("OBS WebSocket port must be between 1 and 65535.")
    try:
        clean_port = int(port)
    except (TypeError, ValueError) as exc:
        raise ValueError("OBS WebSocket port must be between 1 and 65535.") from exc
    if not 1 <= clean_port <= 65535:
        raise ValueError("OBS WebSocket port must be between 1 and 65535.")
    return clean_host, clean_port


def test_obs_connection(host: str, port: int, password: str) -> dict:
    from obs_stream_status import query_obs_stream_status
    state = query_obs_stream_status(host=host, port=port, password=password, timeout=4.0)
    return {"connected": True, "stream_state": state}
