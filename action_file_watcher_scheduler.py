"""Bounded file/folder watcher scheduler confined to the native action-files root.

Each enabled watcher trigger owns a sandbox-relative file or directory path. The
scheduler never accepts host-absolute paths, follows no symlinks, and bounds
its scan depth, entries, file reads and submitted events.
"""
from __future__ import annotations

import fnmatch
try:
    import fcntl
except ImportError:
    fcntl = None
import hashlib
import hmac
import json
import secrets
import logging
import math
import os
import re
import stat
import threading
import time
from typing import Any, Callable, Mapping
from urllib.parse import quote

from action_execution import ExecutionContext


class NativeActionFileWatcherScheduler:
    MAX_DEPTH = 8
    MAX_ENTRIES = 2000
    MAX_EVENTS_PER_TICK = 100
    MAX_FILE_BYTES = 1_000_000

    def __init__(self, definitions: Any, file_root: Any, submit: Callable[..., str],
                 *, registry: Any | None = None, poll_seconds: float = 0.75):
        if not callable(getattr(definitions, "snapshot", None)) or not callable(submit):
            raise ValueError("File watcher dependencies are invalid.")
        if file_root is not None and not hasattr(file_root, "parts"):
            raise ValueError("File watcher root must be a pathlib Path.")
        if isinstance(poll_seconds, bool) or not isinstance(poll_seconds, (int, float)) or not 0.25 <= poll_seconds <= 5:
            raise ValueError("File watcher polling interval is out of bounds.")
        if registry is not None and not callable(getattr(registry, "snapshot", None)):
            raise ValueError("File watcher registry must provide snapshot().")
        self.definitions = definitions
        self.registry = registry
        self.file_root = file_root.resolve(strict=False) if file_root is not None else None
        self.submit = submit
        self.poll_seconds = float(poll_seconds)
        self._lock = threading.RLock()
        self._tick_lock = threading.Lock()
        # Serializes the final generation check with queue admission and Stop.
        self._admission_lock = threading.Lock()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._safety: Callable[[], bool] | None = None
        self._root_fd: int | None = None
        self._generation = 0
        self._snapshots: dict[tuple[str, str, str], dict[str, tuple[int, int, int, int]]] = {}
        self._checkpoint_path = (self.file_root.parent / ".action-file-watcher-checkpoint.json") if self.file_root is not None else None
        self._checkpoint_revision = 0
        self._outbox_path = (self.file_root.parent / ".action-file-watcher-outbox.json") if self.file_root is not None else None
        self._outbox_revision = 0
        self._outbox_records: dict[str, dict[str, Any]] = {}
        self._process_lock_fd: int | None = None
        self._process_lock_path = (self.file_root.parent / ".action-file-watcher.lock") if self.file_root is not None else None
        self._outbox_recovered_unknown = 0
        self._last_error = ""
        self._events_submitted = 0
        self._events_rejected = 0

    def _open_state_directory(self) -> int:
        """Open the trusted state directory and return a pinned directory descriptor."""
        if self._process_lock_path is None:
            raise RuntimeError("Watcher state directory is unavailable.")
        parent = self._process_lock_path.parent
        if not parent.is_absolute():
            raise RuntimeError("Watcher state directory must be absolute.")
        directory = getattr(os, "O_DIRECTORY", 0)
        nofollow = getattr(os, "O_NOFOLLOW", 0)
        if (
            not directory
            or not nofollow
            or not hasattr(os, "supports_dir_fd")
            or os.open not in os.supports_dir_fd
            or os.rename not in os.supports_dir_fd
            or os.stat not in os.supports_dir_fd
            or os.unlink not in os.supports_dir_fd
        ):
            raise RuntimeError("Safe watcher state-directory operations are unavailable.")
        flags = os.O_RDONLY | directory | nofollow | getattr(os, "O_CLOEXEC", 0)
        fd = os.open(os.path.sep, flags)
        try:
            root_info = os.fstat(fd)
            if os.name == "posix" and stat.S_IMODE(root_info.st_mode) & 0o022 and not root_info.st_mode & stat.S_ISVTX:
                raise RuntimeError("Watcher state ancestor is writable by other users.")
            for component in parent.parts[1:]:
                nxt = os.open(component, flags, dir_fd=fd)
                os.close(fd)
                fd = nxt
                info = os.fstat(fd)
                if not stat.S_ISDIR(info.st_mode):
                    raise RuntimeError("Watcher state path contains a non-directory component.")
                if os.name == "posix" and stat.S_IMODE(info.st_mode) & 0o022 and not info.st_mode & stat.S_ISVTX:
                    raise RuntimeError("Watcher state ancestor is writable by other users.")
            info = os.fstat(fd)
            if (not stat.S_ISDIR(info.st_mode)
                    or (os.name == "posix" and
                        (info.st_uid != os.geteuid() or stat.S_IMODE(info.st_mode) & 0o022))):
                raise RuntimeError("Watcher state directory is not runtime-owned or is writable by other users.")
            path_info = os.stat(parent, follow_symlinks=False)
            if ((path_info.st_dev, path_info.st_ino) != (info.st_dev, info.st_ino)
                    or not stat.S_ISDIR(path_info.st_mode)):
                raise RuntimeError("Watcher state directory changed during validation.")
            result, fd = fd, -1
            return result
        finally:
            if fd >= 0:
                os.close(fd)

    def _validate_state_directory(self) -> None:
        """Validate watcher state directory ancestors without retaining a descriptor."""
        fd = self._open_state_directory()
        os.close(fd)

    def _read_state_file(self, name: str, limit: int, label: str) -> bytes | None:
        """Read a private state file through one pinned directory descriptor."""
        directory_fd = self._open_state_directory()
        file_fd = -1
        try:
            try:
                file_fd = os.open(
                    name, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
                    | getattr(os, "O_CLOEXEC", 0) | getattr(os, "O_NONBLOCK", 0),
                    dir_fd=directory_fd)
            except FileNotFoundError:
                return None
            before = os.fstat(file_fd)
            if (not stat.S_ISREG(before.st_mode) or before.st_nlink != 1
                    or before.st_size > limit
                    or (os.name == "posix" and
                        (before.st_uid != os.geteuid() or stat.S_IMODE(before.st_mode) & 0o077))):
                raise ValueError(f"{label} is unsafe or oversized.")
            chunks = []
            total = 0
            while total <= limit:
                chunk = os.read(file_fd, min(65536, limit + 1 - total))
                if not chunk:
                    break
                chunks.append(chunk)
                total += len(chunk)
            raw = b"".join(chunks)
            after = os.fstat(file_fd)
            try:
                current = os.stat(name, dir_fd=directory_fd, follow_symlinks=False)
            except OSError as exc:
                raise ValueError(f"{label} path changed while being read.") from exc
            identity_before = (before.st_dev, before.st_ino, before.st_size,
                               before.st_mtime_ns, before.st_ctime_ns)
            identity_after = (after.st_dev, after.st_ino, after.st_size,
                              after.st_mtime_ns, after.st_ctime_ns)
            identity_path = (current.st_dev, current.st_ino)
            if (len(raw) != before.st_size or len(raw) > limit
                    or identity_after != identity_before
                    or identity_path != identity_before[:2]
                    or not stat.S_ISREG(current.st_mode) or current.st_nlink != 1
                    or (os.name == "posix" and
                        (current.st_uid != os.geteuid() or stat.S_IMODE(current.st_mode) & 0o077))):
                raise ValueError(f"{label} changed while being read.")
            return raw
        finally:
            if file_fd >= 0:
                os.close(file_fd)
            os.close(directory_fd)

    def _acquire_process_lock(self) -> None:
        """Enforce one watcher owner using a lock inode in the pinned state directory."""
        if self._process_lock_fd is not None or self._process_lock_path is None:
            return
        if fcntl is None:
            raise RuntimeError("Cross-process watcher state locking is unavailable.")
        directory_fd = self._open_state_directory()
        fd = -1
        try:
            flags = (os.O_RDWR | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0)
                     | getattr(os, "O_CLOEXEC", 0) | getattr(os, "O_NONBLOCK", 0))
            fd = os.open(self._process_lock_path.name, flags, 0o600, dir_fd=directory_fd)
            info = os.fstat(fd)
            if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1
                    or (os.name == "posix" and
                        (info.st_uid != os.geteuid() or stat.S_IMODE(info.st_mode) & 0o077))):
                raise RuntimeError("Watcher process lock file is unsafe.")
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as exc:
                raise RuntimeError("Another process already owns this file-watcher state directory.") from exc
            # Verify the locked inode through the same pinned directory, not
            # through a path that could resolve to a substituted parent.
            path_info = os.stat(self._process_lock_path.name, dir_fd=directory_fd,
                                follow_symlinks=False)
            locked_info = os.fstat(fd)
            if ((path_info.st_dev, path_info.st_ino) != (locked_info.st_dev, locked_info.st_ino)
                    or not stat.S_ISREG(path_info.st_mode) or path_info.st_nlink != 1
                    or (os.name == "posix" and
                        (path_info.st_uid != os.geteuid() or stat.S_IMODE(path_info.st_mode) & 0o077))):
                raise RuntimeError("Watcher process lock path changed or became unsafe during acquisition.")
            self._process_lock_fd = fd
            fd = -1
        finally:
            if fd >= 0:
                os.close(fd)
            os.close(directory_fd)

    def _release_process_lock(self) -> None:
        fd = self._process_lock_fd
        self._process_lock_fd = None
        if fd is not None:
            try:
                fcntl.flock(fd, fcntl.LOCK_UN)
            finally:
                os.close(fd)

    def _open_root(self) -> int:
        directory = getattr(os, "O_DIRECTORY", 0)
        nofollow = getattr(os, "O_NOFOLLOW", 0)
        if not directory or not nofollow or self.file_root is None or not self.file_root.is_absolute():
            raise RuntimeError("Safe descriptor-relative file watching is unavailable.")
        flags = os.O_RDONLY | directory | nofollow | getattr(os, "O_CLOEXEC", 0)
        fd = os.open(os.path.sep, flags)
        try:
            for part in self.file_root.parts[1:]:
                nxt = os.open(part, flags, dir_fd=fd)
                if not stat.S_ISDIR(os.fstat(nxt).st_mode):
                    os.close(nxt)
                    raise RuntimeError("Watcher root contains a non-directory component.")
                os.close(fd)
                fd = nxt
            return fd
        except BaseException:
            os.close(fd)
            raise

    def _load_checkpoint(self):
        if self._checkpoint_path is None:
            return {}
        raw = self._read_state_file(
            self._checkpoint_path.name, 2_000_000, "Watcher checkpoint")
        if raw is None:
            return {}
        def unique_object(pairs):
            result = {}
            for name, value in pairs:
                if name in result:
                    raise ValueError("Watcher checkpoint contains duplicate keys.")
                result[name] = value
            return result
        doc = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_object,
                         parse_constant=lambda value: (_ for _ in ()).throw(ValueError("Invalid checkpoint number.")))
        if (not isinstance(doc, dict) or set(doc) != {"schema_version", "revision", "sources"}
                or type(doc["schema_version"]) is not int or doc["schema_version"] != 1
                or type(doc["revision"]) is not int
                or not 0 <= doc["revision"] <= (2**63 - 1) or not isinstance(doc["sources"], list)
                or len(doc["sources"]) > 256):
            raise ValueError("Watcher checkpoint schema is invalid.")
        restored = {}
        count = 0
        for source in doc["sources"]:
            if not isinstance(source, dict) or set(source) != {"selector", "path", "filter", "entries"}:
                raise ValueError("Watcher checkpoint source is invalid.")
            key_values = (source["selector"], source["path"], source["filter"])
            if not all(isinstance(part, str) and part and len(part) <= 512 for part in key_values):
                raise ValueError("Watcher checkpoint key is invalid.")
            selector, source_path, source_filter = key_values
            if (selector not in {"default", "Any"}
                    and (selector.strip() != selector
                         or selector.casefold() == "any"
                         or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 _.-]{0,79}", selector))):
                raise ValueError("Watcher checkpoint selector is invalid.")
            try:
                if "/".join(self._parts(source_path)) != source_path:
                    raise ValueError("Non-canonical source path.")
            except ValueError as exc:
                raise ValueError("Watcher checkpoint source path is invalid.") from exc
            if (not source_filter or len(source_filter) > 128
                    or any(ord(char) < 32 or ord(char) == 127 for char in source_filter)):
                raise ValueError("Watcher checkpoint filter is invalid.")
            key = key_values
            entries = {}
            if not isinstance(source["entries"], list):
                raise ValueError("Watcher checkpoint entries are invalid.")
            for entry in source["entries"]:
                if (not isinstance(entry, list) or len(entry) != 5 or not isinstance(entry[0], str)
                        or not entry[0] or len(entry[0]) > 4096
                        or any(type(value) is not int for value in entry[1:])
                        or any(value < 0 or value > (1 << 63) - 1 for value in entry[1:4])
                        or entry[4] < -(1 << 63) or entry[4] > (1 << 63) - 1):
                    raise ValueError("Watcher checkpoint entry is invalid.")
                relative_entry = entry[0]
                try:
                    if "/".join(self._parts(relative_entry)) != relative_entry:
                        raise ValueError("Non-canonical entry path.")
                except ValueError as exc:
                    raise ValueError("Watcher checkpoint entry path is invalid.") from exc
                if relative_entry != source_path and not relative_entry.startswith(source_path.rstrip("/") + "/"):
                    raise ValueError("Watcher checkpoint entry is outside its source path.")
                if relative_entry in entries:
                    raise ValueError("Watcher checkpoint contains duplicate file paths.")
                entries[entry[0]] = tuple(entry[1:])
            count += len(entries)
            if count > self.MAX_ENTRIES * 256 or key in restored:
                raise ValueError("Watcher checkpoint capacity or uniqueness check failed.")
            restored[key] = entries
        self._checkpoint_revision = doc["revision"]
        return restored


    MAX_OUTBOX_RECORDS = 4096
    MAX_OUTBOX_BYTES = 2_000_000

    @classmethod
    def _validate_outbox_paths(cls, watcher_path: str, file_path: str) -> None:
        """Require canonical sandbox-relative paths and bind each file to its watcher root."""
        try:
            watcher_parts = cls._parts(watcher_path)
            file_parts = cls._parts(file_path)
        except (TypeError, ValueError) as exc:
            raise ValueError("Watcher outbox paths are invalid.") from exc
        canonical_watcher = "/".join(watcher_parts)
        canonical_file = "/".join(file_parts)
        if (canonical_watcher != watcher_path or canonical_file != file_path
                or (canonical_file != canonical_watcher
                    and not canonical_file.startswith(canonical_watcher + "/"))):
            raise ValueError("Watcher outbox file path is outside its canonical watcher root.")

    def _load_outbox(self) -> None:
        """Load bounded delivery evidence; unresolved pre-crash admissions become unknown."""
        if self._outbox_path is None:
            return
        raw = self._read_state_file(
            self._outbox_path.name, self.MAX_OUTBOX_BYTES, "Watcher delivery outbox")
        if raw is None:
            self._outbox_records = {}
            self._outbox_revision = 0
            return

        def unique_object(pairs):
            result = {}
            for key, value in pairs:
                if key in result:
                    raise ValueError("Watcher delivery outbox contains duplicate JSON keys.")
                result[key] = value
            return result

        document = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_object,
                              parse_constant=lambda value: (_ for _ in ()).throw(ValueError("Invalid outbox number.")))
        if (not isinstance(document, dict) or set(document) != {"schema_version", "revision", "records"}
                or type(document["schema_version"]) is not int or document["schema_version"] != 1
                or type(document["revision"]) is not int or not 0 <= document["revision"] <= (2**63 - 1)
                or not isinstance(document["records"], list)
                or len(document["records"]) > self.MAX_OUTBOX_RECORDS
                or document["revision"] < len(document["records"])):
            raise ValueError("Watcher delivery outbox schema or capacity is invalid.")
        records = {}
        allowed = {"event_id", "action_id", "trigger_id", "event_type", "path", "file_path",
                   "change_type", "status", "job_id", "created_at_ns", "reviewed_at_ns"}
        for record in document["records"]:
            if not isinstance(record, dict) or frozenset(record) not in {frozenset(allowed), frozenset(allowed - {"reviewed_at_ns"})}:
                raise ValueError("Watcher delivery outbox record schema is invalid.")
            record.setdefault("reviewed_at_ns", None)
            text_fields = ("action_id", "trigger_id", "event_type", "path", "file_path", "change_type")
            safe_text = all(
                isinstance(record[key], str) and 0 < len(record[key]) <= 4096
                and not any(ord(char) < 32 or ord(char) == 127
                            or 0xD800 <= ord(char) <= 0xDFFF for char in record[key])
                for key in text_fields
            )
            event_changes = {
                "file.folder.changed": "Changed", "file.folder.created": "Created",
                "file.folder.deleted": "Deleted", "file.folder.renamed": "Renamed",
            }
            if safe_text:
                self._validate_outbox_paths(record["path"], record["file_path"])
            if (not isinstance(record["event_id"], str)
                    or not re.fullmatch(r"file-watcher:[0-9a-f]{64}", record["event_id"])
                    or not safe_text
                    or record["event_type"] not in event_changes
                    or record["change_type"] != event_changes.get(record["event_type"])
                    or not isinstance(record["status"], str)
                    or record["status"] not in {"pending", "admitted", "outcome_unknown", "reviewed_unknown"}
                    or (record["job_id"] is not None and
                        (not isinstance(record["job_id"], str) or not record["job_id"] or len(record["job_id"]) > 256))
                    or type(record["created_at_ns"]) is not int
                    or not 0 <= record["created_at_ns"] <= (2**63 - 1)
                    or (record["reviewed_at_ns"] is not None and
                        (type(record["reviewed_at_ns"]) is not int
                         or not record["created_at_ns"] <= record["reviewed_at_ns"] <= (2**63 - 1)))
                    or (record["status"] == "reviewed_unknown") != (record["reviewed_at_ns"] is not None)
                    or (record["status"] == "admitted") != (record["job_id"] is not None)
                    or record["event_id"] in records):
                raise ValueError("Watcher delivery outbox record is invalid or duplicated.")
            records[record["event_id"]] = dict(record)
        self._outbox_revision = document["revision"]
        self._outbox_records = records
        changed = False
        for record in records.values():
            if record["status"] == "pending":
                record["status"] = "outcome_unknown"
                changed = True
                self._outbox_recovered_unknown += 1
        if changed:
            self._save_outbox()

    @staticmethod
    def _write_state_temp(directory_fd: int, prefix: str, encoded: bytes) -> str:
        """Create and fsync a private temporary file relative to a pinned directory."""
        flags = (os.O_WRONLY | os.O_CREAT | os.O_EXCL
                 | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_CLOEXEC", 0))
        for _ in range(8):
            name = prefix + secrets.token_hex(16) + ".tmp"
            try:
                fd = os.open(name, flags, 0o600, dir_fd=directory_fd)
            except FileExistsError:
                continue
            try:
                if hasattr(os, "fchmod"):
                    os.fchmod(fd, 0o600)
                view = memoryview(encoded)
                while view:
                    written = os.write(fd, view)
                    if written <= 0:
                        raise OSError("Short write while persisting watcher state.")
                    view = view[written:]
                os.fsync(fd)
                info = os.fstat(fd)
                if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1
                        or (os.name == "posix" and
                            (info.st_uid != os.geteuid() or stat.S_IMODE(info.st_mode) & 0o077))):
                    raise RuntimeError("Watcher state temporary file is unsafe.")
                return name
            except BaseException:
                try:
                    os.unlink(name, dir_fd=directory_fd)
                except OSError:
                    pass
                raise
            finally:
                os.close(fd)
        raise RuntimeError("Unable to allocate a unique watcher state temporary file.")

    def _save_outbox(self) -> None:
        if self._outbox_path is None:
            return
        if len(self._outbox_records) > self.MAX_OUTBOX_RECORDS:
            raise ValueError("Watcher delivery outbox is full; new events fail closed.")
        if type(self._outbox_revision) is not int or not 0 <= self._outbox_revision < (2**63 - 1):
            raise ValueError("Watcher outbox revision capacity is exhausted.")
        document = {"schema_version": 1, "revision": self._outbox_revision + 1,
                    "records": [self._outbox_records[key] for key in sorted(self._outbox_records)]}
        encoded = (json.dumps(document, separators=(",", ":"), ensure_ascii=True) + "\n").encode("utf-8")
        if len(encoded) > self.MAX_OUTBOX_BYTES:
            raise ValueError("Watcher delivery outbox byte capacity is exhausted.")
        self._validate_state_directory()
        self._outbox_path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        directory_fd = self._open_state_directory()
        temporary_name = ""
        try:
            # Creation, write, verification and replacement all stay relative
            # to the same pinned directory descriptor; no pathname temp window.
            temporary_name = self._write_state_temp(
                directory_fd, ".action-file-watcher-outbox-", encoded)
            target_name = self._outbox_path.name
            temp_info = os.stat(temporary_name, dir_fd=directory_fd, follow_symlinks=False)
            if not stat.S_ISREG(temp_info.st_mode) or temp_info.st_nlink != 1:
                raise RuntimeError("Watcher outbox temporary file is unsafe.")
            os.replace(temporary_name, target_name,
                       src_dir_fd=directory_fd, dst_dir_fd=directory_fd)
            temporary_name = ""
            self._outbox_revision += 1
            os.fsync(directory_fd)
        except BaseException:
            if temporary_name:
                try:
                    os.unlink(temporary_name, dir_fd=directory_fd)
                except OSError:
                    pass
            raise
        finally:
            os.close(directory_fd)

    def _record_outbox_pending(self, event_id: str, action_id: str, trigger_id: str,
                               event_type: str, path: str, file_path: str, change_type: str) -> bool | None:
        with self._lock:
            existing = self._outbox_records.get(event_id)
            if existing is not None:
                if existing["status"] == "admitted":
                    return True
                if existing["status"] in {"outcome_unknown", "reviewed_unknown"}:
                    # Reviewed unknown records remain permanent no-replay tombstones.
                    return None
                # A pending record created in this process may be retried with
                # the same durable idempotency key after a known queue rejection.
                return False
            if len(self._outbox_records) >= self.MAX_OUTBOX_RECORDS:
                raise ValueError("Watcher delivery outbox record capacity is exhausted.")
            self._outbox_records[event_id] = {
                "event_id": event_id, "action_id": action_id, "trigger_id": trigger_id,
                "event_type": event_type, "path": path, "file_path": file_path,
                "change_type": change_type, "status": "pending", "job_id": None,
                "created_at_ns": time.time_ns(), "reviewed_at_ns": None,
            }
            previous_revision = self._outbox_revision
            try:
                self._save_outbox()
            except BaseException:
                # A failure after os.replace is an ambiguous durability result:
                # retain the pending identity in memory if the visible ledger
                # revision advanced, so this process cannot forget its intent.
                if self._outbox_revision == previous_revision:
                    self._outbox_records.pop(event_id, None)
                raise
            return False

    def export_outbox(self) -> dict[str, Any]:
        """Return a checksummed, read-only snapshot for off-host retention."""
        with self._lock:
            records = [dict(self._outbox_records[key]) for key in sorted(self._outbox_records)]
            payload = {"schema_version": 1, "source_revision": self._outbox_revision,
                       "exported_at_ns": time.time_ns(), "record_count": len(records),
                       "records": records}
            canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"),
                                   ensure_ascii=True).encode("utf-8")
            return {**payload, "sha256": hashlib.sha256(canonical).hexdigest()}

    @classmethod
    def verify_outbox_export(cls, document: Any) -> dict[str, Any]:
        """Validate a portable watcher export without importing or mutating state."""
        if not isinstance(document, dict) or set(document) != {
                "schema_version", "source_revision", "exported_at_ns",
                "record_count", "records", "sha256"}:
            raise ValueError("Watcher outbox export schema is invalid.")
        if (type(document["schema_version"]) is not int or document["schema_version"] != 1
                or type(document["source_revision"]) is not int
                or not 0 <= document["source_revision"] <= (2**63 - 1)
                or type(document["exported_at_ns"]) is not int
                or not 0 <= document["exported_at_ns"] <= (2**63 - 1)
                or type(document["record_count"]) is not int or document["record_count"] < 0
                or not isinstance(document["records"], list)
                or len(document["records"]) > cls.MAX_OUTBOX_RECORDS
                or document["record_count"] != len(document["records"])
                or document["source_revision"] < document["record_count"]
                or not isinstance(document["sha256"], str)
                or not re.fullmatch(r"[0-9a-f]{64}", document["sha256"])):
            raise ValueError("Watcher outbox export metadata or bounds are invalid.")
        allowed = {"event_id", "action_id", "trigger_id", "event_type", "path", "file_path",
                   "change_type", "status", "job_id", "created_at_ns", "reviewed_at_ns"}
        seen = set()
        for record in document["records"]:
            if (not isinstance(record, dict)
                    or frozenset(record) not in {frozenset(allowed), frozenset(allowed - {"reviewed_at_ns"})}):
                raise ValueError("Watcher outbox export record schema is invalid.")
            reviewed_at = record.get("reviewed_at_ns")
            text_fields = ("action_id", "trigger_id", "event_type", "path", "file_path", "change_type")
            safe_text = all(
                isinstance(record[key], str) and 0 < len(record[key]) <= 4096
                and not any(ord(char) < 32 or ord(char) == 127
                            or 0xD800 <= ord(char) <= 0xDFFF for char in record[key])
                for key in text_fields
            )
            event_changes = {
                "file.folder.changed": "Changed", "file.folder.created": "Created",
                "file.folder.deleted": "Deleted", "file.folder.renamed": "Renamed",
            }
            if safe_text:
                cls._validate_outbox_paths(record["path"], record["file_path"])
            if (not isinstance(record["event_id"], str)
                    or not re.fullmatch(r"file-watcher:[0-9a-f]{64}", record["event_id"])
                    or not safe_text
                    or record["event_type"] not in event_changes
                    or record["change_type"] != event_changes.get(record["event_type"])
                    or not isinstance(record["status"], str)
                    or record["status"] not in {"pending", "admitted", "outcome_unknown", "reviewed_unknown"}
                    or (record["job_id"] is not None and
                        (not isinstance(record["job_id"], str) or not record["job_id"] or len(record["job_id"]) > 256))
                    or type(record["created_at_ns"]) is not int
                    or not 0 <= record["created_at_ns"] <= (2**63 - 1)
                    or (reviewed_at is not None and
                        (type(reviewed_at) is not int
                         or not record["created_at_ns"] <= reviewed_at <= (2**63 - 1)))
                    or (record["status"] == "reviewed_unknown") != (reviewed_at is not None)
                    or (record["status"] == "admitted") != (record["job_id"] is not None)
                    or record["event_id"] in seen):
                raise ValueError("Watcher outbox export contains an invalid or duplicate record.")
            seen.add(record["event_id"])
        payload = {key: value for key, value in document.items() if key != "sha256"}
        canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"),
                               ensure_ascii=True).encode("utf-8")
        if len(canonical) + 80 > cls.MAX_OUTBOX_BYTES:
            raise ValueError("Watcher outbox export exceeds its byte limit.")
        digest = hashlib.sha256(canonical).hexdigest()
        if not hmac.compare_digest(digest, document["sha256"]):
            raise ValueError("Watcher outbox export checksum does not match.")
        return {"valid": True, "schema_version": 1, "source_revision": document["source_revision"],
                "exported_at_ns": document["exported_at_ns"], "record_count": document["record_count"],
                "sha256": digest, "authority": "checksum_only_not_authenticated",
                "imported": False, "state_changed": False, "replay_authorized": False}

    def preview_outbox_reconciliation(self, document: Any) -> dict[str, Any]:
        """Compare a verified portable export with this ledger; never merge or mutate."""
        verified = self.verify_outbox_export(document)
        with self._lock:
            local = {key: dict(value) for key, value in self._outbox_records.items()}
            local_revision = self._outbox_revision
        imported = {record["event_id"]: dict(record) for record in document["records"]}
        categories = {"identical": 0, "local_ahead": 0, "export_only": 0,
                      "local_only": 0, "conflict": 0}
        details = []
        immutable = ("event_id", "action_id", "trigger_id", "event_type", "path",
                     "file_path", "change_type", "created_at_ns")
        def status_relation(exported, current):
            if exported == current:
                return "identical"
            allowed = {
                "pending": {"admitted", "outcome_unknown", "reviewed_unknown"},
                "outcome_unknown": {"reviewed_unknown"},
            }
            return "local_ahead" if current in allowed.get(exported, set()) else "conflict"
        for event_id in sorted(set(imported) | set(local)):
            exported_record = imported.get(event_id)
            local_record = local.get(event_id)
            if exported_record is None:
                category = "local_only"
            elif local_record is None:
                category = "export_only"
            elif any(exported_record[key] != local_record[key] for key in immutable):
                category = "conflict"
            else:
                category = status_relation(exported_record["status"], local_record["status"])
                if category == "identical":
                    if (exported_record.get("job_id") != local_record.get("job_id")
                            or exported_record.get("reviewed_at_ns") != local_record.get("reviewed_at_ns")):
                        category = "conflict"
            categories[category] += 1
            if len(details) < 100 and category != "identical":
                details.append({"event_id": event_id, "classification": category,
                                "export_status": exported_record.get("status") if exported_record else None,
                                "local_status": local_record.get("status") if local_record else None})
        return {
            "valid": True, "export_sha256": verified["sha256"],
            "export_source_revision": document["source_revision"],
            "export_record_count": document["record_count"],
            "local_revision": local_revision, "local_record_count": len(local),
            "classifications": categories, "details": details,
            "details_truncated": (sum(categories.values()) - categories["identical"]) > len(details),
            "authority": "checksum_only_not_authenticated",
            "preview_only": True, "imported": False, "state_changed": False,
            "replay_authorized": False,
            "warning": "Matching hashes do not authenticate export provenance. This comparison is not execution reconciliation."
        }

    def review_unknown_outcome(self, event_id: str, confirmation: str) -> dict[str, Any]:
        """Record operator review without asserting delivery or authorizing replay."""
        if confirmation != "ACKNOWLEDGE_UNKNOWN_WITHOUT_REPLAY":
            raise ValueError("Exact watcher outcome acknowledgement is required.")
        if not isinstance(event_id, str) or not re.fullmatch(r"file-watcher:[0-9a-f]{64}", event_id):
            raise ValueError("Watcher event identity is invalid.")
        with self._lock:
            record = self._outbox_records.get(event_id)
            if record is None:
                raise KeyError("Watcher event identity was not found.")
            if record["status"] == "reviewed_unknown":
                return {"reviewed": True, "status": "reviewed_unknown", "event_id": event_id}
            if record["status"] != "outcome_unknown":
                raise RuntimeError("Only unresolved unknown outcomes can be reviewed.")
            record["status"] = "reviewed_unknown"
            # Wall-clock adjustments must never create evidence that violates
            # the persisted invariant reviewed_at_ns >= created_at_ns.
            record["reviewed_at_ns"] = max(time.time_ns(), record["created_at_ns"])
            previous_revision = self._outbox_revision
            try:
                self._save_outbox()
            except BaseException:
                # Roll back only when replacement did not advance the visible
                # ledger revision; otherwise retain the committed in-memory view.
                if self._outbox_revision == previous_revision:
                    record["status"] = "outcome_unknown"
                    record["reviewed_at_ns"] = None
                raise
            return {"reviewed": True, "status": record["status"], "event_id": event_id}

    def _mark_outbox_admitted(self, event_id: str, job_id: str) -> None:
        if not isinstance(job_id, str) or not job_id or len(job_id) > 256:
            raise ValueError("Watcher queue returned an invalid job identity.")
        with self._lock:
            record = self._outbox_records.get(event_id)
            if record is None:
                raise RuntimeError("Watcher outbox admission record disappeared.")
            previous_status = record["status"]
            previous_job_id = record["job_id"]
            previous_revision = self._outbox_revision
            record["status"] = "admitted"
            record["job_id"] = job_id
            try:
                self._save_outbox()
            except BaseException:
                # If replacement advanced the visible ledger revision, retain
                # the admitted receipt in memory. A failed directory fsync
                # leaves crash durability uncertain, but must not erase a
                # queue admission that may already have happened.
                if self._outbox_revision == previous_revision:
                    record["status"] = previous_status
                    record["job_id"] = previous_job_id
                raise

    def _save_checkpoint(self, snapshots):
        if self._checkpoint_path is None:
            return
        if len(snapshots) > 256 or sum(len(items) for items in snapshots.values()) > self.MAX_ENTRIES * 256:
            raise ValueError("Watcher checkpoint capacity is exhausted.")
        sources = []
        for (selector, path, pattern), entries in sorted(snapshots.items()):
            sources.append({"selector": selector, "path": path, "filter": pattern,
                            "entries": [[name, *meta] for name, meta in sorted(entries.items())]})
        if type(self._checkpoint_revision) is not int or not 0 <= self._checkpoint_revision < (2**63 - 1):
            raise ValueError("Watcher checkpoint revision capacity is exhausted.")
        document = {"schema_version": 1, "revision": self._checkpoint_revision + 1, "sources": sources}
        encoded = (json.dumps(document, separators=(",", ":"), ensure_ascii=True) + "\n").encode("utf-8")
        if len(encoded) > 2_000_000:
            raise ValueError("Watcher checkpoint exceeds its byte limit.")
        self._validate_state_directory()
        self._checkpoint_path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        directory_fd = self._open_state_directory()
        temporary_name = ""
        try:
            temporary_name = self._write_state_temp(
                directory_fd, ".action-file-watcher-", encoded)
            target_name = self._checkpoint_path.name
            temp_info = os.stat(temporary_name, dir_fd=directory_fd, follow_symlinks=False)
            if not stat.S_ISREG(temp_info.st_mode) or temp_info.st_nlink != 1:
                raise RuntimeError("Watcher checkpoint temporary file is unsafe.")
            os.replace(temporary_name, target_name,
                       src_dir_fd=directory_fd, dst_dir_fd=directory_fd)
            temporary_name = ""
            self._checkpoint_revision += 1
            os.fsync(directory_fd)
        except BaseException:
            if temporary_name:
                try:
                    os.unlink(temporary_name, dir_fd=directory_fd)
                except OSError:
                    pass
            raise
        finally:
            os.close(directory_fd)

    def start(self, safety_check: Callable[[], bool]) -> None:
        if self.file_root is None:
            return
        if not callable(safety_check):
            raise ValueError("A file watcher runtime safety check is required.")
        with self._lock:
            if self._thread and self._thread.is_alive():
                if self._stop.is_set():
                    raise RuntimeError("File watcher is still stopping.")
                return
            self._acquire_process_lock()
            try:
                restored_snapshots = self._load_checkpoint()
                self._load_outbox()
                if self._root_fd is None:
                    self._root_fd = self._open_root()
                self._generation += 1
                self._stop.clear()
                self._safety = safety_check
                self._snapshots = restored_snapshots
                self._thread = threading.Thread(target=self._run, name="native-action-file-watchers", daemon=True)
                try:
                    self._thread.start()
                except BaseException:
                    self._thread = None
                    self._stop.set()
                    os.close(self._root_fd)
                    self._root_fd = None
                    raise
            except BaseException:
                if self._root_fd is not None:
                    os.close(self._root_fd)
                    self._root_fd = None
                self._release_process_lock()
                raise

    @staticmethod
    def _parts(value: Any) -> tuple[str, ...]:
        if not isinstance(value, str) or not value.strip() or len(value) > 512:
            raise ValueError("Watcher path is invalid.")
        normalized = value.strip().replace("\\", "/")
        parts = normalized.split("/")
        if (normalized.startswith("/") or re.match(r"^[A-Za-z]:", normalized)
                or any(part in {"", ".", ".."} for part in parts)):
            raise ValueError("Watcher path must be sandbox-relative.")
        return tuple(parts)

    def _open_path(self, parts: tuple[str, ...]) -> tuple[int, os.stat_result]:
        with self._lock:
            parent = self._root_fd
            if parent is None or self._stop.is_set():
                raise RuntimeError("File watcher is stopping.")
            owned = False
            try:
                for part in parts[:-1]:
                    nxt = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | getattr(os, "O_CLOEXEC", 0), dir_fd=parent)
                    if owned:
                        os.close(parent)
                    parent, owned = nxt, True
                fd = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW | getattr(os, "O_CLOEXEC", 0) | getattr(os, "O_NONBLOCK", 0), dir_fd=parent)
            finally:
                if owned:
                    os.close(parent)
        try:
            info = os.fstat(fd)
            if not (stat.S_ISDIR(info.st_mode) or stat.S_ISREG(info.st_mode)):
                raise ValueError("Watcher target must be a regular file or directory.")
            return fd, info
        except BaseException:
            os.close(fd)
            raise

    def _scan(self, relative: str, pattern: str) -> dict[str, tuple[int, int, int, int]]:
        parts = self._parts(relative)
        fd, info = self._open_path(parts)
        result: dict[str, tuple[int, int, int, int]] = {}
        scanned_entries = 0
        try:
            if stat.S_ISREG(info.st_mode):
                if fnmatch.fnmatchcase(parts[-1], pattern):
                    result["/".join(parts)] = (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns)
                return result
            base = "/".join(parts)
            def walk(dir_fd: int, prefix: str, depth: int) -> None:
                if depth > self.MAX_DEPTH or self._stop.is_set():
                    return
                with os.scandir(dir_fd) as entries:
                    for entry in entries:
                        if self._stop.is_set():
                            return
                        # Bound all directory entries examined, not only
                        # matching files; otherwise a directory containing
                        # millions of non-matching names bypasses MAX_ENTRIES.
                        if scanned_entries >= self.MAX_ENTRIES:
                            raise ValueError("Watcher scan exceeded its entry limit.")
                        scanned_entries += 1
                        name = entry.name
                        if name in {".", ".."} or "/" in name or "\x00" in name:
                            continue
                        rel = prefix + "/" + name
                        meta = entry.stat(follow_symlinks=False)
                        if stat.S_ISLNK(meta.st_mode):
                            continue
                        if stat.S_ISREG(meta.st_mode):
                            if fnmatch.fnmatchcase(name, pattern):
                                result[rel] = (meta.st_dev, meta.st_ino, meta.st_size, meta.st_mtime_ns)
                        elif stat.S_ISDIR(meta.st_mode) and depth < self.MAX_DEPTH:
                            child = os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | getattr(os, "O_CLOEXEC", 0), dir_fd=dir_fd)
                            try:
                                walk(child, rel, depth + 1)
                            finally:
                                os.close(child)
            walk(fd, base, 1)
            return result
        finally:
            os.close(fd)

    def _content_fingerprint(self, relative_file: str, metadata: tuple[int, int, int, int]) -> str | None:
        """Hash bounded changed-file bytes for event identity without retaining content.

        Metadata remains the fallback for files too large to read. The descriptor
        is checked before and after the read so a concurrent replacement cannot
        silently bind a digest to a different observed file version.
        """
        try:
            parts = self._parts(relative_file)
            fd, info = self._open_path(parts)
            try:
                observed = (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns)
                if not stat.S_ISREG(info.st_mode) or observed != metadata or info.st_size > self.MAX_FILE_BYTES:
                    return None
                digest = hashlib.sha256()
                total = 0
                while total <= self.MAX_FILE_BYTES:
                    chunk = os.read(fd, min(65536, self.MAX_FILE_BYTES + 1 - total))
                    if not chunk:
                        break
                    digest.update(chunk)
                    total += len(chunk)
                after = os.fstat(fd)
                if (total != info.st_size or total > self.MAX_FILE_BYTES
                        or (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns)
                        != observed):
                    return None
                return digest.hexdigest()
            finally:
                os.close(fd)
        except (OSError, RuntimeError, TypeError, ValueError):
            return None

    def _read_changed_file(self, watcher_path: str, relative_file: str,
                           metadata: tuple[int, int, int, int]) -> dict[str, Any]:
        # Only project a bounded UTF-8 snapshot that still matches the version
        # observed by the directory scan. Concurrent writes/replacements must
        # not expose line variables from a different file version.
        try:
            parts = self._parts(relative_file)
            fd, info = self._open_path(parts)
            try:
                observed = (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns)
                if not stat.S_ISREG(info.st_mode) or observed != metadata:
                    return {}
                if info.st_size > self.MAX_FILE_BYTES:
                    return {"fileSize": info.st_size, "empty": info.st_size == 0, "lineCount": 0}
                raw = bytearray()
                while len(raw) <= self.MAX_FILE_BYTES:
                    chunk = os.read(fd, min(65536, self.MAX_FILE_BYTES + 1 - len(raw)))
                    if not chunk:
                        break
                    raw.extend(chunk)
                after = os.fstat(fd)
                if (len(raw) != info.st_size or len(raw) > self.MAX_FILE_BYTES
                        or (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns) != observed):
                    return {}
                # The descriptor may still refer to an unlinked/renamed inode.
                # Re-resolve the sandbox path and require it to name that same
                # file version before publishing content under the path's name.
                current_fd, current_info = self._open_path(parts)
                try:
                    current = (current_info.st_dev, current_info.st_ino,
                               current_info.st_size, current_info.st_mtime_ns)
                    if not stat.S_ISREG(current_info.st_mode) or current != observed:
                        return {}
                finally:
                    os.close(current_fd)
                lines = bytes(raw).decode("utf-8", errors="strict").splitlines()
                values: dict[str, Any] = {
                    "fileSize": info.st_size, "empty": info.st_size == 0, "lineCount": len(lines)
                }
                for index, line in enumerate(lines[:1000], 1):
                    values[f"line{index}"] = line[:8192]
                    values[f"lineEscaped{index}"] = quote(line[:8192], safe="")
                return values
            finally:
                os.close(fd)
        except (OSError, RuntimeError, UnicodeDecodeError, TypeError, ValueError):
            return {}

    def _submit_event(self, action_id: str, trigger_id: str, trigger_type: str,
                      config: Mapping[str, Any], watcher_path: str, file_path: str,
                      change_type: str, old_path: str | None, metadata: tuple[int, int, int, int],
                      safety: Callable[[], bool], generation: int, source_watcher_name: str,
                      event_identity: str) -> bool:
        if self._stop.is_set():
            return False
        try:
            if safety() is not True:
                return False
        except BaseException:
            return False
        watcher_name = source_watcher_name
        pattern = config.get("filter", "*")
        args: dict[str, Any] = {
            "event_type": trigger_type, "matched_trigger_types": [trigger_type],
            "trigger_id": trigger_id, "watcherName": watcher_name,
            "watcherFolder": watcher_path, "watcherFilter": pattern,
            "fullPath": file_path, "fileName": file_path.rsplit("/", 1)[-1],
            "changeType": change_type, "eventId": event_identity,
        }
        if change_type == "Changed":
            args.update(self._read_changed_file(watcher_path, file_path, metadata))
        if old_path is not None:
            args["oldFullPath"] = old_path
            args["oldFilename"] = old_path.rsplit("/", 1)[-1]
        def guarded(base=safety, expected=generation):
            with self._lock:
                current = expected == self._generation and not self._stop.is_set()
            if not current:
                return False
            try:
                return base() is True
            except BaseException:
                return False
        try:
            outbox_state = self._record_outbox_pending(event_identity, action_id, trigger_id,
                                                          trigger_type, watcher_path, file_path, change_type)
            if outbox_state is True:
                return True
            if outbox_state is None:
                return False
            # Stop and queue admission share one fence: once Stop returns,
            # no retired-generation event can enter the runtime queue.
            with self._admission_lock:
                with self._lock:
                    current = generation == self._generation and not self._stop.is_set()
                if not current:
                    return False
                job_id = self.submit(action_id, safety_check=guarded,
                                     context=ExecutionContext(arguments=args),
                                     idempotency_key=event_identity)
            self._mark_outbox_admitted(event_identity, job_id)
            with self._lock:
                self._events_submitted += 1
            return True
        except BaseException:
            with self._lock:
                self._events_rejected += 1
            return False

    def _run(self) -> None:
        while not self._stop.wait(self.poll_seconds):
            try:
                self._tick()
            except BaseException as exc:
                with self._lock:
                    self._last_error = type(exc).__name__
                logging.getLogger("native_actions.file_watchers").warning(
                    "File watcher iteration failed (%s).", type(exc).__name__
                )

    def _tick(self) -> None:
        with self._tick_lock:
            with self._lock:
                if self._stop.is_set() or self._safety is None:
                    return
                safety, generation = self._safety, self._generation
            snapshot = self.definitions.snapshot()
            source_actions = list(snapshot.get("actions", []))
            if self.registry is not None:
                registry_document = self.registry.snapshot()
                registered = [item for item in registry_document.get("watchers", [])
                              if isinstance(item, Mapping) and item.get("enabled") is True]
                if registered:
                    source_actions = [{
                        "id": "_shared_file_watcher_registry",
                        "enabled": True,
                        "options": {"enabled": True},
                        "triggers": [{
                            "id": item["id"],
                            "type": "file.folder.changed",
                            "enabled": True,
                            "config": {"path": item["path"], "filter": item["filter"],
                                       "watcher_name": item["name"]},
                        } for item in registered],
                    }]
            active: set[tuple[str, str, str]] = set()
            processed_sources: set[tuple[str, str, str]] = set()
            named_source_keys: set[tuple[str, str]] = set()
            for candidate_action in source_actions:
                if not isinstance(candidate_action, Mapping) or candidate_action.get("enabled") is not True:
                    continue
                candidate_options = candidate_action.get("options", {})
                if not isinstance(candidate_options, Mapping) or candidate_options.get("enabled") is not True:
                    continue
                for candidate_trigger in candidate_action.get("triggers", []):
                    if not isinstance(candidate_trigger, Mapping) or candidate_trigger.get("enabled") is not True:
                        continue
                    candidate_config = candidate_trigger.get("config", {})
                    if (candidate_trigger.get("type") in {"file.folder.changed", "file.folder.created",
                            "file.folder.deleted", "file.folder.renamed"} and isinstance(candidate_config, Mapping)
                            and candidate_config.get("watcher_name", "default") != "Any"
                            and isinstance(candidate_config.get("path"), str)
                            and isinstance(candidate_config.get("filter", "*"), str)):
                        named_source_keys.add((candidate_config["path"], candidate_config.get("filter", "*")))
            submitted = 0
            budget_exhausted = False
            for action in source_actions:
                if self._stop.is_set():
                    break
                if submitted >= self.MAX_EVENTS_PER_TICK:
                    budget_exhausted = True
                    break
                if not isinstance(action, Mapping) or action.get("enabled") is not True:
                    continue
                options = action.get("options", {})
                if not isinstance(options, Mapping) or options.get("enabled") is not True:
                    continue
                action_id = action.get("id")
                if not isinstance(action_id, str):
                    continue
                for trigger in action.get("triggers", []):
                    if self._stop.is_set():
                        break
                    if submitted >= self.MAX_EVENTS_PER_TICK:
                        budget_exhausted = True
                        break
                    if not isinstance(trigger, Mapping) or trigger.get("enabled") is not True:
                        continue
                    trigger_type = trigger.get("type")
                    if trigger_type not in {"file.folder.changed", "file.folder.created", "file.folder.deleted", "file.folder.renamed"}:
                        continue
                    trigger_id, config = trigger.get("id"), trigger.get("config", {})
                    if not isinstance(trigger_id, str) or not isinstance(config, Mapping):
                        continue
                    path, pattern = config.get("path"), config.get("filter", "*")
                    source_selector = config.get("watcher_name", "default")
                    if not isinstance(path, str) or not isinstance(pattern, str) or len(pattern) > 128:
                        continue
                    if source_selector == "Any" and (path, pattern) in named_source_keys:
                        continue
                    key = (str(source_selector), path, pattern)
                    active.add(key)
                    if key in processed_sources:
                        continue
                    processed_sources.add(key)
                    try:
                        current = self._scan(path, pattern)
                        with self._lock:
                            previous = self._snapshots.get(key)
                        # Establish a baseline on first enable; never replay existing files.
                        if previous is None:
                            with self._lock:
                                updated = dict(self._snapshots)
                                updated[key] = current
                                self._save_checkpoint(updated)
                                self._snapshots = updated
                            continue
                        old_by_identity = {(v[0], v[1]): name for name, v in previous.items()}
                        new_by_identity = {(v[0], v[1]): name for name, v in current.items()}
                        renamed = [(old_by_identity[identity], new_by_identity[identity], current[new_by_identity[identity]])
                                   for identity in old_by_identity.keys() & new_by_identity.keys()
                                   if old_by_identity[identity] != new_by_identity[identity]]
                        renamed_old = {old for old, _, _ in renamed}
                        renamed_new = {new for _, new, _ in renamed}
                        events = []
                        for old, new, meta in renamed:
                            events.append(("file.folder.renamed", "Renamed", new, old, meta))
                        for name, meta in current.items():
                            if name not in previous and name not in renamed_new:
                                events.append(("file.folder.created", "Created", name, None, meta))
                            elif name in previous and previous[name] != meta and name not in renamed_new:
                                events.append(("file.folder.changed", "Changed", name, None, meta))
                        for name, meta in previous.items():
                            if name not in current and name not in renamed_old:
                                events.append(("file.folder.deleted", "Deleted", name, None, meta))
                        admission_complete = True
                        for event_type, change, name, old, meta in events:
                            # A watcher definition is a source; trigger selectors
                            # subscribe to it by exact name or the reserved Any value.
                            targets = []
                            for target_action in snapshot.get("actions", []):
                                if not isinstance(target_action, Mapping) or target_action.get("enabled") is not True:
                                    continue
                                target_options = target_action.get("options", {})
                                if not isinstance(target_options, Mapping) or target_options.get("enabled") is not True:
                                    continue
                                target_action_id = target_action.get("id")
                                if not isinstance(target_action_id, str):
                                    continue
                                for target in target_action.get("triggers", []):
                                    if not isinstance(target, Mapping) or target.get("enabled") is not True:
                                        continue
                                    if target.get("type") != event_type:
                                        continue
                                    target_id, target_config = target.get("id"), target.get("config", {})
                                    if not isinstance(target_id, str) or not isinstance(target_config, Mapping):
                                        continue
                                    if target_config.get("path") != path or target_config.get("filter", "*") != pattern:
                                        continue
                                    selector = target_config.get("watcher_name", "default")
                                    if source_selector != "Any" and selector not in {source_selector, "Any"}:
                                        continue
                                    targets.append((target_action_id, target_id, target_config))
                            for target_action_id, target_id, target_config in targets:
                                if submitted >= self.MAX_EVENTS_PER_TICK:
                                    admission_complete = False
                                    break
                                content_fingerprint = (
                                    self._content_fingerprint(name, meta)
                                    if change in {"Changed", "Created", "Renamed"} else None
                                )
                                identity_payload = json.dumps([
                                    source_selector, path, pattern, event_type, name, old,
                                    list(meta), content_fingerprint, target_action_id, target_id,
                                ], ensure_ascii=True, separators=(",", ":"))
                                event_identity = "file-watcher:" + hashlib.sha256(identity_payload.encode("utf-8")).hexdigest()
                                if self._submit_event(target_action_id, target_id, event_type, target_config,
                                                      path, name, change, old, meta, safety, generation,
                                                      source_selector, event_identity):
                                    submitted += 1
                                else:
                                    # Keep the old source snapshot so every matching
                                    # selector can retry after queue/safety recovery.
                                    admission_complete = False
                                    break
                            if not admission_complete:
                                break
                        if admission_complete:
                            with self._lock:
                                updated = dict(self._snapshots)
                                updated[key] = current
                                # Persist only after every matching action accepted its job.
                                self._save_checkpoint(updated)
                                self._snapshots = updated
                    except (OSError, RuntimeError, TypeError, ValueError) as exc:
                        with self._lock:
                            self._last_error = type(exc).__name__
            with self._lock:
                if not self._stop.is_set() and not budget_exhausted:
                    retained = {key: value for key, value in self._snapshots.items() if key in active}
                    if retained != self._snapshots:
                        self._save_checkpoint(retained)
                        self._snapshots = retained

    def stop(self, *, timeout: float = 2.0) -> bool:
        if (isinstance(timeout, bool) or not isinstance(timeout, (int, float))
                or (isinstance(timeout, float) and not math.isfinite(timeout)) or timeout < 0):
            raise ValueError("File watcher stop timeout must be a finite non-negative number.")
        with self._admission_lock:
            with self._lock:
                thread = self._thread
                self._stop.set()
        if thread and thread is not threading.current_thread():
            thread.join(max(0.0, min(timeout, 5.0)))
        stopped = not thread or not thread.is_alive()
        with self._lock:
            if stopped:
                self._thread = None
                self._snapshots.clear()
                self._safety = None
                if self._root_fd is not None:
                    os.close(self._root_fd)
                    self._root_fd = None
                self._release_process_lock()
        return stopped

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            thread = self._thread
            running = bool(thread and thread.is_alive() and not self._stop.is_set())
            return {
                "status": "running" if running else ("disabled" if self.file_root is None else "stopped"),
                "tracked_triggers": len(self._snapshots),
                "checkpoint_revision": self._checkpoint_revision,
                "checkpoint_status": "enabled" if self._checkpoint_path is not None else "disabled",
                "outbox_revision": self._outbox_revision,
                "outbox_records": len(self._outbox_records),
                "outbox_pending": sum(item["status"] == "pending" for item in self._outbox_records.values()),
                "outbox_admitted": sum(item["status"] == "admitted" for item in self._outbox_records.values()),
                "outbox_outcome_unknown": sum(item["status"] == "outcome_unknown" for item in self._outbox_records.values()),
                "outbox_reviewed_unknown": sum(item["status"] == "reviewed_unknown" for item in self._outbox_records.values()),
                "outbox_recovered_unknown": self._outbox_recovered_unknown,
                "outbox_capacity": self.MAX_OUTBOX_RECORDS,
                "outbox_full": len(self._outbox_records) >= self.MAX_OUTBOX_RECORDS,
                "outbox_review_required": sum(item["status"] == "outcome_unknown" for item in self._outbox_records.values()),
                "outbox_recent": [
                    {key: item[key] for key in ("event_id", "action_id", "trigger_id", "event_type",
                                                  "file_path", "change_type", "status", "job_id", "created_at_ns", "reviewed_at_ns")}
                    for item in sorted(self._outbox_records.values(),
                                       key=lambda value: value["created_at_ns"], reverse=True)[:100]
                ],
                "events_submitted": self._events_submitted,
                "events_rejected": self._events_rejected,
                "last_error": self._last_error,
                "poll_seconds": self.poll_seconds,
                "max_depth": self.MAX_DEPTH,
                "max_entries": self.MAX_ENTRIES,
            }
