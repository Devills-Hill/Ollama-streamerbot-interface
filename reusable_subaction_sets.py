"""Reusable, validated native sub-action sets with revisioned persistence."""
from __future__ import annotations

import hashlib
from contextlib import contextmanager
import json
import os
import secrets
import stat
import tempfile
import threading
import time
from pathlib import Path
from typing import Any

from action_definitions import _validate_steps

MAX_SETS = 200
MAX_SET_BYTES = 256 * 1024
# A complete library must remain portable through the bounded import API.
MAX_BUNDLE_BYTES = MAX_SETS * MAX_SET_BYTES + 64 * 1024
PROCESS_LOCK_TIMEOUT_SECONDS = 3.0


def validate_subaction_set(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict) or set(value) - {"schema_version", "id", "name", "description", "category", "tags", "subactions"}:
        raise ValueError("Reusable sub-action set contains unsupported fields.")
    if value.get("schema_version", 1) != 1:
        raise ValueError("Unsupported reusable sub-action set schema version.")
    set_id, name = value.get("id"), value.get("name")
    description = value.get("description", "")
    if not isinstance(set_id, str) or not set_id or len(set_id) > 128 or not set_id.replace("-", "").replace("_", "").isalnum():
        raise ValueError("Reusable set ID is invalid.")
    if not isinstance(name, str) or not name.strip() or len(name) > 160:
        raise ValueError("Reusable set name must be 1–160 characters.")
    if not isinstance(description, str) or len(description) > 2000:
        raise ValueError("Reusable set description must be at most 2000 characters.")
    category = value.get("category", "General")
    tags = value.get("tags", [])
    if not isinstance(category, str) or not category.strip() or len(category.strip()) > 60:
        raise ValueError("Reusable set category must be 1–60 characters.")
    if (not isinstance(tags, list) or len(tags) > 20
            or any(not isinstance(tag, str) or not tag.strip() or len(tag.strip()) > 32 for tag in tags)):
        raise ValueError("Reusable set tags must contain at most 20 short text labels.")
    tags = list(dict.fromkeys(tag.strip().casefold() for tag in tags))
    steps = _validate_steps(value.get("subactions"))
    ids: list[str] = []
    def collect(items: list[dict[str, Any]]) -> None:
        for step in items:
            ids.append(step["id"].casefold())
            collect(step.get("children", []))
            collect(step.get("else_children", []))
    collect(steps)
    if len(ids) != len(set(ids)):
        raise ValueError("Reusable set sub-action IDs must be unique.")
    normalized = {"schema_version": 1, "id": set_id, "name": name.strip(),
                  "description": description.strip(), "category": category.strip(), "tags": tags, "subactions": steps}
    if len(json.dumps(normalized, ensure_ascii=False).encode("utf-8")) > MAX_SET_BYTES:
        raise ValueError("Reusable sub-action set exceeds the storage limit.")
    return normalized


class ReusableSubactionSetStore:
    """Atomic revision-checked CRUD store; sets are templates, never executable alone."""
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self._lock = threading.RLock()

    @contextmanager
    def _process_lock(self):
        """Serialize library reads and mutations across worker processes on POSIX."""
        if os.name != "posix":
            yield
            return
        lock_path = self.path.with_name(self.path.name + ".lock")
        lock_path.parent.mkdir(parents=True, exist_ok=True)
        flags = os.O_CREAT | os.O_RDWR | getattr(os, "O_NOFOLLOW", 0)
        descriptor = os.open(lock_path, flags, 0o600)
        try:
            info = os.fstat(descriptor)
            if not stat.S_ISREG(info.st_mode):
                raise ValueError("Reusable sub-action set lock is not a regular file.")
            if info.st_nlink != 1:
                raise ValueError("Reusable sub-action set lock has unsafe link count.")
            if hasattr(os, "geteuid") and info.st_uid != os.geteuid():
                raise ValueError("Reusable sub-action set lock has an unexpected owner.")
            os.fchmod(descriptor, 0o600)
            import fcntl
            deadline = time.monotonic() + PROCESS_LOCK_TIMEOUT_SECONDS
            while True:
                try:
                    fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    break
                except BlockingIOError:
                    if time.monotonic() >= deadline:
                        raise TimeoutError("Reusable sub-action storage is busy.")
                    time.sleep(min(0.05, max(0.0, deadline - time.monotonic())))
            try:
                yield
            finally:
                fcntl.flock(descriptor, fcntl.LOCK_UN)
        finally:
            os.close(descriptor)

    def _read(self) -> dict[str, Any]:
        try:
            info = self.path.lstat()
        except FileNotFoundError:
            return {"schema_version": 1, "revision": 0, "sets": []}
        except OSError as exc:
            raise ValueError("Reusable sub-action sets are unreadable.") from exc
        if not stat.S_ISREG(info.st_mode):
            raise ValueError("Reusable sub-action set file is not a regular file.")
        if info.st_size > MAX_BUNDLE_BYTES + 64 * 1024:
            raise ValueError("Reusable sub-action set file exceeds the storage limit.")
        if os.name == "posix" and info.st_mode & 0o077:
            raise ValueError("Reusable sub-action set file permissions are too broad.")
        try:
            descriptor = os.open(self.path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
            with os.fdopen(descriptor, "rb") as handle:
                current = os.fstat(handle.fileno())
                if (not stat.S_ISREG(current.st_mode)
                        or (current.st_dev, current.st_ino) != (info.st_dev, info.st_ino)):
                    raise ValueError("Reusable sub-action set file changed during inspection.")
                encoded = handle.read(MAX_BUNDLE_BYTES + 64 * 1024 + 1)
            if len(encoded) > MAX_BUNDLE_BYTES + 64 * 1024:
                raise ValueError("Reusable sub-action set file exceeds the storage limit.")
            raw = json.loads(encoded.decode("utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            raise ValueError("Reusable sub-action sets are unreadable.") from exc
        if (not isinstance(raw, dict) or raw.get("schema_version") != 1
                or isinstance(raw.get("revision"), bool) or not isinstance(raw.get("revision"), int)
                or raw["revision"] < 0 or not isinstance(raw.get("sets"), list)
                or len(raw["sets"]) > MAX_SETS):
            raise ValueError("Reusable sub-action set document is invalid.")
        sets = [validate_subaction_set(item) for item in raw["sets"]]
        ids = [item["id"].casefold() for item in sets]
        if len(ids) != len(set(ids)):
            raise ValueError("Reusable sub-action set IDs must be unique.")
        return {"schema_version": 1, "revision": raw["revision"], "sets": sets}

    @property
    def backup_path(self) -> Path:
        return self.path.with_name(self.path.name + ".last-good")

    def _atomic_write_bytes(self, destination: Path, payload: bytes) -> None:
        destination.parent.mkdir(parents=True, exist_ok=True)
        fd, temporary = tempfile.mkstemp(prefix=".native-subaction-sets-", dir=destination.parent)
        descriptor_owned = True
        try:
            os.fchmod(fd, 0o600)
            with os.fdopen(fd, "wb") as handle:
                descriptor_owned = False
                handle.write(payload)
                handle.flush()
                os.fsync(handle.fileno())
            # The temporary file already has mode 0600. Avoid fallible work after
            # replace that could report failure after the new file is published.
            os.replace(temporary, destination)
            try:
                directory_fd = os.open(destination.parent, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
                try:
                    os.fsync(directory_fd)
                finally:
                    os.close(directory_fd)
            except OSError:
                # The rename has committed. Directory fsync is best-effort on
                # filesystems/platforms that do not support it.
                pass
        finally:
            if descriptor_owned:
                try:
                    os.close(fd)
                except OSError:
                    pass
            try:
                os.unlink(temporary)
            except FileNotFoundError:
                pass

    def _atomic_create_bytes(self, destination: Path, payload: bytes) -> None:
        """Publish evidence without ever replacing an existing evidence file."""
        destination.parent.mkdir(parents=True, exist_ok=True)
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
        fd = os.open(destination, flags, 0o600)
        created = os.fstat(fd)
        descriptor_owned = True
        try:
            if os.name == "posix":
                os.fchmod(fd, 0o600)
            with os.fdopen(fd, "wb") as handle:
                descriptor_owned = False
                handle.write(payload)
                handle.flush()
                os.fsync(handle.fileno())
            try:
                directory_fd = os.open(destination.parent, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
                try:
                    os.fsync(directory_fd)
                finally:
                    os.close(directory_fd)
            except OSError:
                pass
        except BaseException:
            if descriptor_owned:
                try:
                    os.close(fd)
                except OSError:
                    pass
            try:
                current = destination.lstat()
                if (stat.S_ISREG(current.st_mode)
                        and (current.st_dev, current.st_ino) == (created.st_dev, created.st_ino)):
                    destination.unlink()
            except OSError:
                pass
            raise

    def _read_bounded_regular_bytes(self, source: Path) -> bytes:
        info = source.lstat()
        if not stat.S_ISREG(info.st_mode):
            raise ValueError("Reusable sub-action storage is not a regular file.")
        limit = MAX_BUNDLE_BYTES + 64 * 1024
        if info.st_size > limit:
            raise ValueError("Reusable sub-action storage exceeds the size limit.")
        descriptor = os.open(source, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
        with os.fdopen(descriptor, "rb") as handle:
            current = os.fstat(handle.fileno())
            if (not stat.S_ISREG(current.st_mode)
                    or (current.st_dev, current.st_ino) != (info.st_dev, info.st_ino)):
                raise ValueError("Reusable sub-action storage changed during inspection.")
            payload = handle.read(limit + 1)
        if len(payload) > limit:
            raise ValueError("Reusable sub-action storage exceeds the size limit.")
        return payload

    def _write(self, document: dict[str, Any], *, preserve_current: bool = True) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if preserve_current:
            try:
                previous = self._read_bounded_regular_bytes(self.path)
            except FileNotFoundError:
                previous = None
            if previous is not None:
                self._atomic_write_bytes(self.backup_path, previous)
        encoded = json.dumps(document, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        self._atomic_write_bytes(self.path, encoded)

    def recovery_preview(self) -> dict[str, Any]:
        with self._lock, self._process_lock():
            try:
                active_info = self.path.lstat()
                if not stat.S_ISREG(active_info.st_mode):
                    return {"active_status": "unsafe_file_type", "backup_status": "unknown", "recoverable": False}
                if active_info.st_size > MAX_BUNDLE_BYTES + 64 * 1024:
                    return {"active_status": "oversized", "backup_status": "unknown", "recoverable": False}
                if os.name == "posix" and active_info.st_mode & 0o077:
                    return {"active_status": "unsafe_permissions", "backup_status": "unknown", "recoverable": False}
                descriptor = os.open(self.path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
                with os.fdopen(descriptor, "rb") as handle:
                    current = os.fstat(handle.fileno())
                    if (not stat.S_ISREG(current.st_mode)
                            or (current.st_dev, current.st_ino) != (active_info.st_dev, active_info.st_ino)):
                        return {"active_status": "unreadable", "backup_status": "unknown", "recoverable": False}
                    active_bytes = handle.read(MAX_BUNDLE_BYTES + 64 * 1024 + 1)
                if len(active_bytes) > MAX_BUNDLE_BYTES + 64 * 1024:
                    return {"active_status": "oversized", "backup_status": "unknown", "recoverable": False}
                fingerprint = hashlib.sha256(active_bytes).hexdigest()
                try:
                    self._read()
                    active_status = "healthy"
                except (OSError, ValueError):
                    active_status = "corrupt"
            except FileNotFoundError:
                fingerprint = hashlib.sha256(b"").hexdigest()
                active_status = "missing"
            except OSError:
                return {"active_status": "unreadable", "backup_status": "unreadable", "recoverable": False}
            try:
                backup_info = self.backup_path.lstat()
            except FileNotFoundError:
                backup, backup_status = None, "missing"
            except OSError:
                backup, backup_status = None, "unreadable"
            else:
                if not stat.S_ISREG(backup_info.st_mode):
                    backup, backup_status = None, "unsafe_file_type"
                elif os.name == "posix" and backup_info.st_mode & 0o077:
                    backup, backup_status = None, "unsafe_permissions"
                elif backup_info.st_size > MAX_BUNDLE_BYTES + 64 * 1024:
                    backup, backup_status = None, "oversized"
                else:
                    try:
                        backup = ReusableSubactionSetStore(self.backup_path).snapshot()
                        backup_status = "healthy"
                    except OSError:
                        backup, backup_status = None, "unreadable"
                    except ValueError:
                        backup, backup_status = None, "corrupt"
            return {"active_status": active_status, "active_fingerprint": fingerprint,
                    "backup_status": backup_status, "backup_set_count": len(backup["sets"]) if backup else 0,
                    "backup_revision": backup["revision"] if backup else None,
                    "recoverable": active_status != "healthy" and backup_status == "healthy"}

    def restore_last_good(self, expected_fingerprint: Any, confirmation: Any) -> dict[str, Any]:
        if confirmation != "RESTORE_LAST_GOOD_REUSABLE_SETS":
            raise ValueError("Exact recovery confirmation is required.")
        if not isinstance(expected_fingerprint, str) or len(expected_fingerprint) != 64:
            raise ValueError("A valid active-file fingerprint is required.")
        with self._lock, self._process_lock():
            try:
                before = self.path.lstat()
            except FileNotFoundError:
                before = None
            except OSError as exc:
                raise ValueError("Active reusable-set storage cannot be fingerprinted.") from exc
            if before is None:
                active_bytes = b""
            else:
                if not stat.S_ISREG(before.st_mode) or before.st_size > MAX_BUNDLE_BYTES + 64 * 1024:
                    raise ValueError("Active reusable-set storage is not a bounded regular file.")
                if os.name == "posix" and before.st_mode & 0o077:
                    raise ValueError("Active reusable-set storage has unsafe permissions.")
                flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
                try:
                    descriptor = os.open(self.path, flags)
                    with os.fdopen(descriptor, "rb") as handle:
                        current = os.fstat(handle.fileno())
                        if not stat.S_ISREG(current.st_mode) or (current.st_dev, current.st_ino) != (before.st_dev, before.st_ino):
                            raise ValueError("Active reusable-set storage changed during recovery inspection.")
                        active_bytes = handle.read(MAX_BUNDLE_BYTES + 64 * 1024 + 1)
                except OSError as exc:
                    raise ValueError("Active reusable-set storage cannot be fingerprinted safely.") from exc
                if len(active_bytes) > MAX_BUNDLE_BYTES + 64 * 1024:
                    raise ValueError("Active reusable-set storage exceeds the recovery size limit.")
            fingerprint = hashlib.sha256(active_bytes).hexdigest()
            if not secrets.compare_digest(fingerprint, expected_fingerprint):
                raise RuntimeError("conflict")
            if before is not None:
                try:
                    self._read()
                except (OSError, ValueError):
                    pass
                else:
                    raise ValueError("Active reusable-set storage is healthy; recovery is not permitted.")
            backup = ReusableSubactionSetStore(self.backup_path).snapshot()
            encoded = json.dumps(backup, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
            evidence_path = None
            if before is not None:
                evidence_path = self.path.with_name(self.path.name + ".corrupt-" + fingerprint + ".evidence")
                try:
                    self._atomic_create_bytes(evidence_path, active_bytes)
                except FileExistsError:
                    try:
                        existing_evidence = self._read_bounded_regular_bytes(evidence_path)
                        if existing_evidence != active_bytes:
                            raise ValueError("Existing corruption evidence does not match; recovery aborted.")
                    except (OSError, ValueError) as exc:
                        raise ValueError("Existing corruption evidence cannot be verified; recovery aborted.") from exc
                except OSError as exc:
                    raise OSError("Corruption evidence could not be preserved; recovery aborted.") from exc
                try:
                    verified_evidence = self._read_bounded_regular_bytes(evidence_path)
                except (OSError, ValueError) as exc:
                    raise OSError("Corruption evidence verification failed; recovery aborted.") from exc
                if verified_evidence != active_bytes:
                    raise OSError("Corruption evidence verification failed; recovery aborted.")
            self._write(backup, preserve_current=False)
            return {"restored": True, "revision": backup["revision"], "set_count": len(backup["sets"]),
                    "restored_fingerprint": hashlib.sha256(encoded).hexdigest(),
                    "evidence_file": evidence_path.name if evidence_path else None,
                    "evidence_fingerprint": fingerprint if evidence_path else None}

    def inspect(self) -> dict[str, Any]:
        """Return bounded, non-content diagnostics without modifying damaged data."""
        with self._lock, self._process_lock():
            try:
                info = self.path.lstat()
            except FileNotFoundError:
                return {"status": "missing", "recoverable": False, "size_bytes": 0}
            except OSError:
                return {"status": "unreadable", "recoverable": False}
            if not stat.S_ISREG(info.st_mode):
                return {"status": "unsafe_file_type", "recoverable": False}
            details = {"size_bytes": info.st_size}
            if os.name == "posix":
                details["permissions"] = oct(info.st_mode & 0o777)
                if info.st_mode & 0o077:
                    return {"status": "unsafe_permissions", "recoverable": False, **details}
            if info.st_size > MAX_BUNDLE_BYTES + 64 * 1024:
                return {"status": "oversized", "recoverable": False, **details}
            try:
                document = self._read()
            except (OSError, ValueError):
                return {"status": "corrupt", "recoverable": False, **details}
            return {"status": "healthy", "recoverable": False,
                    "revision": document["revision"], "set_count": len(document["sets"]), **details}

    def snapshot(self) -> dict[str, Any]:
        with self._lock, self._process_lock():
            return self._read()

    def save(self, value: Any, expected_revision: Any) -> dict[str, Any]:
        item = validate_subaction_set(value)
        if isinstance(expected_revision, bool) or not isinstance(expected_revision, int) or expected_revision < 0:
            raise ValueError("expected_revision must be a non-negative integer.")
        with self._lock, self._process_lock():
            document = self._read()
            if document["revision"] != expected_revision:
                raise RuntimeError("conflict")
            items = [entry for entry in document["sets"] if entry["id"].casefold() != item["id"].casefold()]
            if len(items) == len(document["sets"]) and len(items) >= MAX_SETS:
                raise ValueError("Reusable sub-action set limit reached.")
            items.append(item)
            document = {"schema_version": 1, "revision": document["revision"] + 1, "sets": items}
            self._write(document)
            return document

    def delete(self, set_id: Any, expected_revision: Any) -> dict[str, Any]:
        if not isinstance(set_id, str) or not set_id:
            raise ValueError("Reusable set ID is invalid.")
        if isinstance(expected_revision, bool) or not isinstance(expected_revision, int) or expected_revision < 0:
            raise ValueError("expected_revision must be a non-negative integer.")
        with self._lock, self._process_lock():
            document = self._read()
            if document["revision"] != expected_revision:
                raise RuntimeError("conflict")
            items = [entry for entry in document["sets"] if entry["id"].casefold() != set_id.casefold()]
            if len(items) == len(document["sets"]):
                raise KeyError("set_not_found")
            document = {"schema_version": 1, "revision": document["revision"] + 1, "sets": items}
            self._write(document)
            return document


    def export_bundle(self) -> dict[str, Any]:
        """Return a portable, validated template-only package."""
        with self._lock, self._process_lock():
            document = self._read()
            bundle = {"format": "native-subaction-sets", "schema_version": 1,
                      "sets": document["sets"]}
            encoded = json.dumps(bundle, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
            if len(encoded) > MAX_BUNDLE_BYTES:
                raise ValueError("Reusable sub-action export exceeds the portable package limit.")
            return bundle

    def import_bundle(self, bundle: Any, expected_revision: Any, conflict: str = "skip") -> dict[str, Any]:
        """Validate an entire package before atomically merging it into the store."""
        if (not isinstance(bundle, dict) or set(bundle) != {"format", "schema_version", "sets"}
                or bundle.get("format") != "native-subaction-sets"
                or bundle.get("schema_version") != 1 or not isinstance(bundle.get("sets"), list)
                or len(bundle["sets"]) > MAX_SETS):
            raise ValueError("Reusable sub-action import package is invalid.")
        if conflict not in {"skip", "replace"}:
            raise ValueError("Import conflict mode must be skip or replace.")
        encoded_size = len(json.dumps(bundle, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
        if encoded_size > MAX_BUNDLE_BYTES:
            raise ValueError("Reusable sub-action import package exceeds the size limit.")
        incoming = [validate_subaction_set(item) for item in bundle["sets"]]
        incoming_ids = [item["id"].casefold() for item in incoming]
        if len(incoming_ids) != len(set(incoming_ids)):
            raise ValueError("Import package contains duplicate reusable set IDs.")
        if isinstance(expected_revision, bool) or not isinstance(expected_revision, int) or expected_revision < 0:
            raise ValueError("expected_revision must be a non-negative integer.")
        with self._lock, self._process_lock():
            current = self._read()
            if current["revision"] != expected_revision:
                raise RuntimeError("conflict")
            items = list(current["sets"])
            positions = {item["id"].casefold(): index for index, item in enumerate(items)}
            added = replaced = skipped = 0
            for item in incoming:
                key = item["id"].casefold()
                if key in positions:
                    if conflict == "replace":
                        # The existing case-insensitive ID is the library identity.
                        # Imported content may update the template, never rename its ID.
                        existing_id = items[positions[key]]["id"]
                        replacement = dict(item)
                        replacement["id"] = existing_id
                        items[positions[key]] = replacement
                        replaced += 1
                    else:
                        skipped += 1
                else:
                    positions[key] = len(items)
                    items.append(item)
                    added += 1
            if len(items) > MAX_SETS:
                raise ValueError("Import would exceed the reusable set limit.")
            if added or replaced:
                document = {"schema_version": 1, "revision": current["revision"] + 1, "sets": items}
                self._write(document)
            else:
                document = current
            return {"revision": document["revision"], "sets": document["sets"],
                    "imported": added, "replaced": replaced, "skipped": skipped}
