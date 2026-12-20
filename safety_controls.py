"""Durable global outbound safety interlock."""
from __future__ import annotations

import json
import os
import stat
import tempfile
import threading
from pathlib import Path

OUTBOUND_EFFECT_LOCK = threading.RLock()
_STATE_FILE = "emergency-stop.json"
_MAX_STATE_BYTES = 16 * 1024


def emergency_stop_active(data_dir: Path) -> bool:
    """Read the interlock without following links, blocking on FIFOs or unbounded JSON."""
    directory_fd = -1
    descriptor = -1
    try:
        root = Path(data_dir)
        directory_flags = (os.O_RDONLY | getattr(os, "O_CLOEXEC", 0)
                           | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0))
        directory_fd = os.open(root, directory_flags)
        file_flags = (os.O_RDONLY | getattr(os, "O_CLOEXEC", 0)
                      | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0))
        try:
            descriptor = os.open(_STATE_FILE, file_flags, dir_fd=directory_fd)
        except FileNotFoundError:
            return False
        if not stat.S_ISREG(os.fstat(descriptor).st_mode):
            return True
        with os.fdopen(descriptor, "rb") as handle:
            descriptor = -1
            raw = handle.read(_MAX_STATE_BYTES + 1)
        if len(raw) > _MAX_STATE_BYTES:
            return True
        payload = json.loads(raw.decode("utf-8"))
        if (not isinstance(payload, dict) or set(payload) != {"schema_version", "enabled"}
                or type(payload.get("schema_version")) is not int
                or payload.get("schema_version") != 1):
            return True
        enabled = payload.get("enabled")
        return enabled if isinstance(enabled, bool) else True
    except (OSError, ValueError, TypeError, UnicodeError):
        # Fail closed if a persisted safety state exists but cannot be trusted.
        return True
    finally:
        if descriptor >= 0:
            os.close(descriptor)
        if directory_fd >= 0:
            os.close(directory_fd)


def set_emergency_stop(data_dir: Path, enabled: bool) -> dict:
    if not isinstance(enabled, bool):
        raise ValueError("Emergency-stop state must be a boolean.")
    root = Path(data_dir)
    root.mkdir(parents=True, exist_ok=True)
    path = root / _STATE_FILE
    with OUTBOUND_EFFECT_LOCK:
        if path.is_symlink():
            raise PermissionError("Emergency-stop state file must not be a symbolic link.")
        fd, temporary = tempfile.mkstemp(prefix=".emergency-stop-", suffix=".tmp", dir=root)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                json.dump({"schema_version": 1, "enabled": enabled}, handle, sort_keys=True)
                handle.write("\n")
                handle.flush()
                os.fsync(handle.fileno())
            os.chmod(temporary, 0o600)
            os.replace(temporary, path)
            try:
                directory_fd = os.open(root, os.O_RDONLY)
                try:
                    os.fsync(directory_fd)
                finally:
                    os.close(directory_fd)
            except OSError:
                pass
        except Exception:
            try:
                os.unlink(temporary)
            except OSError:
                pass
            raise
    return {"enabled": enabled, "persistent": True}
