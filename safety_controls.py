"""Durable global outbound safety interlock."""
from __future__ import annotations

import json
import os
import tempfile
import threading
from pathlib import Path

OUTBOUND_EFFECT_LOCK = threading.RLock()
_STATE_FILE = "emergency-stop.json"


def emergency_stop_active(data_dir: Path) -> bool:
    path = Path(data_dir) / _STATE_FILE
    try:
        if path.is_symlink():
            return True
        payload = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(payload, dict) or payload.get("schema_version") != 1:
            return True
        enabled = payload.get("enabled")
        if not isinstance(enabled, bool):
            return True
        return enabled
    except FileNotFoundError:
        return False
    except (OSError, ValueError, TypeError):
        # Fail closed if a persisted safety state exists but cannot be trusted.
        return True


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
