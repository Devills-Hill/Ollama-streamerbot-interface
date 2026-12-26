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
MAX_REVISION = 2**63 - 1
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
        def unique_object(pairs):
            result = {}
            for name, value in pairs:
                if name in result:
                    raise ValueError("Watcher registry contains duplicate JSON keys.")
                result[name] = value
            return result
        document = json.loads(
            raw.decode("utf-8"), object_pairs_hook=unique_object,
            parse_constant=lambda value: (_ for _ in ()).throw(ValueError("Watcher registry contains an invalid number.")),
        )
        if (not isinstance(document, dict) or set(document) != {"schema_version", "revision", "watchers"}
                or type(document.get("schema_version")) is not int or document["schema_version"] != 1
                or type(document.get("revision")) is not int or not 0 <= document["revision"] <= MAX_REVISION
                or not isinstance(document.get("watchers"), list)
                or len(document["watchers"]) > MAX_WATCHERS):
            raise ValueError("Watcher registry is invalid.")
        watchers = [self._validate_watcher(item) for item in document["watchers"]]
        ids = [item["id"] for item in watchers]
        names = [item["name"].casefold() for item in watchers]
        if len(ids) != len(set(ids)) or len(names) != len(set(names)):
            raise ValueError("Watcher registry contains duplicate IDs or names.")
        return {"schema_version": 1, "revision": document["revision"], "watchers": watchers}

    @staticmethod
    def _next_revision(revision: int) -> int:
        if type(revision) is not int or not 0 <= revision < MAX_REVISION:
            raise ValueError("Watcher registry revision limit has been reached.")
        return revision + 1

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
                directory_flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_CLOEXEC", 0)
                directory_fd = os.open(self.path.parent, directory_flags)
                try:
                    os.fsync(directory_fd)
                finally:
                    os.close(directory_fd)
            except OSError as exc:
                # The replacement is already visible. Do not report a normal
                # success when its directory entry durability is uncertain.
                raise RuntimeError(
                    "Watcher registry replacement is visible, but directory durability "
                    "could not be confirmed; reload the registry before retrying."
                ) from exc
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
        if type(expected_revision) is not int or not 0 <= expected_revision <= MAX_REVISION:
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
            updated = {"schema_version": 1, "revision": self._next_revision(document["revision"]),
                       "watchers": sorted(watchers, key=lambda item: (item["name"].casefold(), item["id"]))}
            self._write_locked(updated)
            return updated


    def import_legacy_triggers(self, definitions: Any, expected_revision: Any) -> dict[str, Any]:
        """Import enabled trigger-derived watcher sources without changing actions."""
        if type(expected_revision) is not int or not 0 <= expected_revision <= MAX_REVISION:
            raise ValueError("Expected watcher registry revision is invalid.")
        if not isinstance(definitions, dict) or not isinstance(definitions.get("actions"), list):
            raise ValueError("Legacy action definitions are invalid.")
        candidates: dict[tuple[str, str, str], dict[str, Any]] = {}
        trigger_types = {"file.folder.changed", "file.folder.created",
                         "file.folder.deleted", "file.folder.renamed"}
        for action in definitions["actions"]:
            if not isinstance(action, dict) or action.get("enabled") is not True:
                continue
            options = action.get("options", {})
            if not isinstance(options, dict) or options.get("enabled") is not True:
                continue
            for trigger in action.get("triggers", []):
                if not isinstance(trigger, dict) or trigger.get("enabled") is not True:
                    continue
                if trigger.get("type") not in trigger_types:
                    continue
                config = trigger.get("config", {})
                if not isinstance(config, dict):
                    continue
                name = config.get("watcher_name", "default")
                path, pattern = config.get("path"), config.get("filter", "*")
                if not isinstance(name, str) or name.strip().casefold() == "any":
                    continue
                try:
                    candidate = self._validate_watcher({
                        "id": "legacy-import", "name": name.strip(), "path": path,
                        "filter": pattern, "enabled": True})
                except (TypeError, ValueError):
                    continue
                candidates[(candidate["name"].casefold(), candidate["path"], candidate["filter"])] = candidate
        with self._lock:
            document = self._read_locked()
            if document["revision"] != expected_revision:
                raise RuntimeError("conflict")
            watchers = list(document["watchers"])
            by_name = {item["name"].casefold(): item for item in watchers}
            existing_keys = {(item["name"].casefold(), item["path"], item["filter"]) for item in watchers}
            imported = skipped = 0
            import hashlib
            for key, candidate in sorted(candidates.items()):
                if key in existing_keys:
                    skipped += 1
                    continue
                base = candidate["name"]
                chosen = base
                suffix = 2
                while chosen.casefold() in by_name:
                    tail = f" ({suffix})"
                    chosen = base[:80-len(tail)].rstrip() + tail
                    suffix += 1
                identity_seed = key[0] + "\\0" + key[1] + "\\0" + key[2]
                used_ids = {item["id"] for item in watchers}
                identity = hashlib.sha256(identity_seed.encode("utf-8")).hexdigest()[:24]
                collision = 0
                while "legacy-" + identity in used_ids:
                    collision += 1
                    identity = hashlib.sha256((identity_seed + "\\0" + str(collision)).encode("utf-8")).hexdigest()[:24]
                normalized = self._validate_watcher({
                    "id": "legacy-" + identity, "name": chosen,
                    "path": candidate["path"], "filter": candidate["filter"], "enabled": True})
                if len(watchers) >= MAX_WATCHERS:
                    raise ValueError("Watcher registry is full; no legacy watchers were imported.")
                watchers.append(normalized)
                by_name[chosen.casefold()] = normalized
                existing_keys.add(key)
                imported += 1
            if imported == 0:
                return {**document, "imported": 0, "skipped": skipped}
            updated = {"schema_version": 1, "revision": self._next_revision(document["revision"]),
                       "watchers": sorted(watchers, key=lambda item: (item["name"].casefold(), item["id"]))}
            self._write_locked(updated)
            return {**updated, "imported": imported, "skipped": skipped}

    def delete(self, watcher_id: Any, expected_revision: Any) -> dict[str, Any]:
        if not isinstance(watcher_id, str) or not _ID_RE.fullmatch(watcher_id):
            raise ValueError("Watcher ID is invalid.")
        if type(expected_revision) is not int or not 0 <= expected_revision <= MAX_REVISION:
            raise ValueError("Expected watcher registry revision is invalid.")
        with self._lock:
            document = self._read_locked()
            if document["revision"] != expected_revision:
                raise RuntimeError("conflict")
            watchers = [item for item in document["watchers"] if item["id"] != watcher_id]
            if len(watchers) == len(document["watchers"]):
                raise KeyError(watcher_id)
            updated = {"schema_version": 1, "revision": self._next_revision(document["revision"]), "watchers": watchers}
            self._write_locked(updated)
            return updated
