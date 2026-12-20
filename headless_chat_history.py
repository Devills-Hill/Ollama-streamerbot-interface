"""Transcript policy, record-shaping, and bounded file-diagnostic helpers."""

import json
import math
import os
from collections.abc import Mapping


def chat_history_policy(environ: Mapping[str, str] | None = None) -> tuple[int, int]:
    """Return bounded transcript rotation size and inactivity retention days."""
    values = os.environ if environ is None else environ
    try:
        max_bytes = int(values.get("CHAT_HISTORY_MAX_BYTES", str(10 * 1024 * 1024)))
    except (TypeError, ValueError):
        max_bytes = 10 * 1024 * 1024
    try:
        retention_days = int(values.get("CHAT_HISTORY_RETENTION_DAYS", "0"))
    except (TypeError, ValueError):
        retention_days = 0
    return min(max(max_bytes, 1024 * 1024), 100 * 1024 * 1024), min(max(retention_days, 0), 3650)


def decode_chat_history_tail(tail: bytes, limit: int = 200) -> list[dict[str, str]]:
    """Decode bounded, schema-valid prompt context from a transcript byte tail."""
    if not isinstance(tail, bytes) or isinstance(limit, bool) or not isinstance(limit, int):
        return []
    bounded_limit = min(max(limit, 0), 200)
    if bounded_limit == 0:
        return []
    history: list[dict[str, str]] = []
    for line in tail.decode("utf-8", errors="replace").splitlines():
        try:
            item = json.loads(line)
        except (TypeError, ValueError):
            continue
        if not isinstance(item, dict):
            continue
        role = item.get("role")
        content = item.get("content")
        timestamp = item.get("timestamp")
        if (
            isinstance(role, str) and role in {"user", "assistant"}
            and isinstance(content, str) and 0 < len(content) <= 1000
            and isinstance(timestamp, (int, float)) and not isinstance(timestamp, bool)
            and 0 <= timestamp <= 8640000000000 and math.isfinite(timestamp)
        ):
            history.append({"role": role, "content": content})
    return history[-bounded_limit:]


def build_chat_history_entry(
    role: str, username: str, login: str, message: str, timestamp: float,
) -> dict[str, object] | None:
    """Shape one bounded public chat transcript record."""
    if (
        not isinstance(role, str) or role not in {"user", "assistant"}
        or not isinstance(message, str) or not message.strip()
        or not isinstance(timestamp, (int, float)) or isinstance(timestamp, bool)
        or not 0 <= timestamp <= 8640000000000 or not math.isfinite(timestamp)
    ):
        return None
    safe_username = str(username or "")[:100]
    safe_login = str(login or "")[:100]
    content = f"{safe_username}: {message}" if role == "user" else message
    return {
        "timestamp": float(timestamp),
        "role": role,
        "username": safe_username,
        "login": safe_login,
        "content": content[:1000],
    }

def chat_history_file_sizes(active_path, backup_path) -> tuple[int, int]:
    """Return bounded regular-file sizes without following transcript symlinks."""
    import stat

    sizes = []
    for path in (active_path, backup_path):
        try:
            info = path.lstat()
            if stat.S_ISLNK(info.st_mode) or not stat.S_ISREG(info.st_mode):
                sizes.append(0)
            else:
                sizes.append(min(info.st_size, 100 * 1024 * 1024))
        except OSError:
            sizes.append(0)
    return sizes[0], sizes[1]
