"""Persistent, bounded registry for shared native file/folder watchers.

Watcher roots are always relative to the action-files sandbox. This store does
not grant access to arbitrary host paths; runtime observation still enforces
descriptor-relative no-follow traversal.
"""
from __future__ import annotations

import json
import os
import re
import tempfile
import threading
from pathlib import Path
from typing import Any

MAX_WATCHERS = 100
_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9:_-]{0,127}$")
_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 _.-]{0,79}$")


class FileWatcherRegistry:
    """Atomic JSON store with optimistic revision checks and strict schemas."""

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self._lock = threading.RLock()
        self.path.parent.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def _validate_watcher(value: Any) -> dict[str, Any]:
        if not isinstance(value, dict) or set(value) != {"id", "name", "path", "filter", "enabled"}:
            raise ValueError("Watcher requires id, name, path, filter and enabled fields.")
        watcher_id, name = value["id"], value["name"]
        path, pattern, enabled = value["path"], value["filter"], value["enabled"]
        if not isinstance(watcher_id, str) or not _ID_RE.fullmatch(watcher_id):
            raise ValueError("Watcher ID is invalid.")
        if not isinstance(name, str) or not _NAME_RE.fullmatch(name.strip()):
            raise ValueError("Watcher name must be 1-80 safe characters.")
        if name.strip().casefold() == "any":
            raise ValueError("Any is reserved as a trigger selector and cannot be a watcher name.")
        if not isinstance(path, str) or not path.strip() or len(path) > 512:
            raise ValueError("Watcher path is invalid.")
        normalized = path.strip().replace("\\", "/")
        if (normalized.startswith("/") or re.match(r"^[A-Za-z]:", normalized)
                or any(part in {"", ".", ".."} for part in normalized.split("/"))):
            raise ValueError("Watcher path must remain inside data/action-files.")
        if not isinstance(pattern, str) or not pattern or len(pattern) > 128:
            raise ValueError("Watcher filter must contain 1-128 characters.")
        if any(ord(ch) < 32 or ord(ch) == 127 for ch in pattern):
            raise ValueError("Watcher filter contains unsupported characters.")
        if type(enabled) is not bool:
            raise ValueError("Watcher enabled must be boolean.")
        return {"id": watcher_id, "name": name.strip(), "path": normalized,
                "filter": pattern, "enabled": enabled}

    def _read_locked(self) -> dict[str, Any]:
        try:
            raw = self.path.read_bytes()
        except FileNotFoundError:
            return {"schema_version": 1, "revision": 0, "watchers": []}
        if len(raw) > 512 * 1024:
            raise ValueError("Watcher registry exceeds its size limit.")
        document = json.loads(raw.decode("utf-8"))
        if (not isinstance(document, dict) or set(document) != {"schema_version", "revision", "watchers"}
                or document.get("schema_version") != 1
                or type(document.get("revision")) is not int or document["revision"] < 0
                or not isinstance(document.get("watchers"), list)
                or len(document["watchers"]) > MAX_WATCHERS):
            raise ValueError("Watcher registry is invalid.")
        watchers = [self._validate_watcher(item) for item in document["watchers"]]
        ids = [item["id"] for item in watchers]
        names = [item["name"].casefold() for item in watchers]
        if len(ids) != len(set(ids)) or len(names) != len(set(names)):
            raise ValueError("Watcher registry contains duplicate IDs or names.")
        return {"schema_version": 1, "revision": document["revision"], "watchers": watchers}

    def _write_locked(self, document: dict[str, Any]) -> None:
        encoded = (json.dumps(document, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")
        if len(encoded) > 512 * 1024:
            raise ValueError("Watcher registry exceeds its size limit.")
        fd, temporary = tempfile.mkstemp(prefix=f".{self.path.name}.", suffix=".tmp", dir=self.path.parent)
        try:
            with os.fdopen(fd, "wb") as stream:
                stream.write(encoded)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, self.path)
            try:
                directory_fd = os.open(self.path.parent, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
                try:
                    os.fsync(directory_fd)
                finally:
                    os.close(directory_fd)
            except OSError:
                pass
        except BaseException:
            try:
                os.unlink(temporary)
            except OSError:
                pass
            raise

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return self._read_locked()

    def save(self, watcher: Any, expected_revision: Any) -> dict[str, Any]:
        normalized = self._validate_watcher(watcher)
        if type(expected_revision) is not int or expected_revision < 0:
            raise ValueError("Expected watcher registry revision is invalid.")
        with self._lock:
            document = self._read_locked()
            if document["revision"] != expected_revision:
                raise RuntimeError("conflict")
            watchers = list(document["watchers"])
            existing = next((i for i, item in enumerate(watchers) if item["id"] == normalized["id"]), None)
            if any(item["name"].casefold() == normalized["name"].casefold()
                   and item["id"] != normalized["id"] for item in watchers):
                raise ValueError("A watcher with that name already exists.")
            if existing is None:
                if len(watchers) >= MAX_WATCHERS:
                    raise ValueError("Watcher registry is full.")
                watchers.append(normalized)
            else:
                watchers[existing] = normalized
            updated = {"schema_version": 1, "revision": document["revision"] + 1,
                       "watchers": sorted(watchers, key=lambda item: (item["name"].casefold(), item["id"]))}
            self._write_locked(updated)
            return updated

    def delete(self, watcher_id: Any, expected_revision: Any) -> dict[str, Any]:
        if not isinstance(watcher_id, str) or not _ID_RE.fullmatch(watcher_id):
            raise ValueError("Watcher ID is invalid.")
        if type(expected_revision) is not int or expected_revision < 0:
            raise ValueError("Expected watcher registry revision is invalid.")
        with self._lock:
            document = self._read_locked()
            if document["revision"] != expected_revision:
                raise RuntimeError("conflict")
            watchers = [item for item in document["watchers"] if item["id"] != watcher_id]
            if len(watchers) == len(document["watchers"]):
                raise KeyError(watcher_id)
            updated = {"schema_version": 1, "revision": document["revision"] + 1, "watchers": watchers}
            self._write_locked(updated)
            return updated
