"""Durable, bounded outbox for external invocation-audit checkpoints."""
from __future__ import annotations

import json
import hashlib
import hmac
import os
import re
import stat
import tempfile
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path

MAX_BYTES = 256 * 1024
MAX_HISTORY = 100
MAX_CHECKPOINT_SEQUENCE = 5000

# The outbox is a single-writer component. Hold an advisory process lock for
# the lifetime of the process; never unlink the lock file (which would permit
# inode-split locking during concurrent startup).
_OUTBOX_PROCESS_LOCKS = {}
_OUTBOX_PROCESS_LOCKS_GUARD = threading.RLock()
_OUTBOX_ACTIVE_INSTANCES = set()
_OUTBOX_INSTANCES = {}


def _acquire_outbox_process_lock(path):
    lock_path = Path(path).with_name("recovery-checkpoint-outbox.lock")
    key = str(lock_path.absolute())
    with _OUTBOX_PROCESS_LOCKS_GUARD:
        if key in _OUTBOX_PROCESS_LOCKS:
            return _OUTBOX_PROCESS_LOCKS[key]
        lock_path.parent.mkdir(parents=True, exist_ok=True)
        flags = os.O_RDWR | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0)
        fd = os.open(lock_path, flags, 0o600)
        try:
            info = os.fstat(fd)
            if not stat.S_ISREG(info.st_mode):
                raise OSError("Outbox process lock is not a regular file.")
            if os.name == "posix":
                if info.st_uid != os.geteuid() or info.st_nlink != 1:
                    raise OSError("Outbox process lock ownership or link count is unsafe.")
                if stat.S_IMODE(info.st_mode) & 0o077:
                    raise OSError("Outbox process lock permissions are too broad.")
                import fcntl
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            else:
                import msvcrt
                os.lseek(fd, 0, os.SEEK_SET)
                msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
        except Exception:
            os.close(fd)
            raise
        _OUTBOX_PROCESS_LOCKS[key] = fd
        return fd

MAX_ATTEMPTS = 12
BASE_BACKOFF_SECONDS = 5
MAX_BACKOFF_SECONDS = 3600


def _utcnow():
    return datetime.now(timezone.utc)


def _parse_time(value):
    if not isinstance(value, str) or len(value) > 64:
        raise ValueError("Invalid outbox timestamp.")
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("Outbox timestamp must include a timezone.")
    return parsed.astimezone(timezone.utc)


def _validate_checkpoint(value):
    if not isinstance(value, dict) or set(value) != {"schema_version", "sequence", "head", "created_at", "checkpoint_id"}:
        raise ValueError("Invalid checkpoint document.")
    if value["schema_version"] != 1 or isinstance(value["schema_version"], bool):
        raise ValueError("Unsupported checkpoint schema.")
    if not isinstance(value["sequence"], int) or isinstance(value["sequence"], bool) or value["sequence"] < 0 or value["sequence"] > MAX_CHECKPOINT_SEQUENCE:
        raise ValueError("Invalid checkpoint sequence.")
    for key in ("head", "checkpoint_id"):
        if not isinstance(value[key], str) or not re.fullmatch(r"[0-9a-f]{64}", value[key]):
            raise ValueError("Invalid checkpoint fingerprint.")
    _parse_time(value["created_at"])
    unsigned = {key: value[key] for key in ("schema_version", "sequence", "head", "created_at")}
    expected_id = hashlib.sha256(
        json.dumps(unsigned, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    ).hexdigest()
    if not hmac.compare_digest(value["checkpoint_id"], expected_id):
        raise ValueError("Checkpoint identifier does not match its contents.")
    return dict(value)


def inspect_pre_restore_evidence(directory, limit=16):
    """Inventory pre-restore evidence names and metadata without opening contents."""
    root = Path(directory)
    if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 64:
        raise ValueError("Evidence inventory limit is invalid.")
    try:
        before = root.lstat()
    except FileNotFoundError:
        return {"status": "clear", "items": [], "count": 0, "truncated": False}
    except OSError:
        return {"status": "unavailable", "items": [], "count": None, "truncated": False,
                "category": "recovery_directory_unavailable"}
    if stat.S_ISLNK(before.st_mode) or not stat.S_ISDIR(before.st_mode):
        return {"status": "unavailable", "items": [], "count": None, "truncated": False,
                "category": "unsafe_recovery_directory"}
    if os.name == "posix" and stat.S_IMODE(before.st_mode) & 0o077:
        return {"status": "unavailable", "items": [], "count": None, "truncated": False,
                "category": "recovery_directory_permissions"}
    flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0)
    try:
        directory_fd = os.open(root, flags)
    except OSError:
        return {"status": "unavailable", "items": [], "count": None, "truncated": False,
                "category": "recovery_directory_unavailable"}
    items = []
    count = 0
    truncated = False
    try:
        opened = os.fstat(directory_fd)
        if (not stat.S_ISDIR(opened.st_mode)
                or (opened.st_dev, opened.st_ino) != (before.st_dev, before.st_ino)):
            return {"status": "unavailable", "items": [], "count": None, "truncated": False,
                    "category": "recovery_directory_changed"}
        if os.name == "posix" and stat.S_IMODE(opened.st_mode) & 0o077:
            return {"status": "unavailable", "items": [], "count": None, "truncated": False,
                    "category": "recovery_directory_permissions"}
        # scandir owns and closes a descriptor passed as its path; use a
        # duplicate so the pinned descriptor remains valid for no-follow stat.
        scan_fd = os.dup(directory_fd)
        try:
            entries = os.scandir(scan_fd)
        except Exception:
            os.close(scan_fd)
            raise
        try:
            with entries:
                for entry in entries:
                    name = entry.name
                    if not re.fullmatch(r"recovery-checkpoint-outbox-pre-restore-[0-9a-f]{16}\.evidence", name):
                        continue
                    try:
                        info = os.stat(name, dir_fd=directory_fd, follow_symlinks=False)
                    except FileNotFoundError:
                        # The entry may have been removed after scandir yielded it.
                        continue
                    except OSError:
                        # Do not report a clean inventory when a matching entry
                        # could not be inspected for a reason other than removal.
                        raise
                    if not stat.S_ISREG(info.st_mode):
                        continue
                    count += 1
                    if len(items) < limit:
                        items.append({
                            "filename": name,
                            "size_bytes": info.st_size,
                            "modified_at": datetime.fromtimestamp(info.st_mtime, timezone.utc).isoformat(),
                            "category": "preserved_pre_restore_evidence_unverified",
                        })
                    else:
                        truncated = True
        except OSError:
            return {"status": "unavailable", "items": [], "count": None, "truncated": False,
                    "category": "recovery_directory_scan_failed"}
        return {"status": "detected" if count else "clear", "items": items, "count": count,
                "truncated": truncated}
    finally:
        os.close(directory_fd)


def inspect_interrupted_restore_temps(directory, limit=16, scan_limit=4096):
    """Read-only, bounded metadata inventory of abandoned outbox restore temporary files."""
    root = Path(directory)
    display_limit = limit
    if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 64:
        raise ValueError("Restore temporary inventory limit is invalid.")
    if not isinstance(scan_limit, int) or isinstance(scan_limit, bool) or not 1 <= scan_limit <= 10000:
        raise ValueError("Restore temporary scan limit is invalid.")
    inventory_limits = {"display_limit": display_limit, "scan_limit": scan_limit}
    try:
        before = root.lstat()
    except FileNotFoundError:
        return {"status": "clear", "items": [], "count": 0, "truncated": False, "scanned_entries": 0, **inventory_limits}
    except OSError:
        return {"status": "unavailable", "items": [], "count": None, "truncated": False,
                "category": "data_directory_unavailable", **inventory_limits}
    if stat.S_ISLNK(before.st_mode) or not stat.S_ISDIR(before.st_mode):
        return {"status": "unavailable", "items": [], "count": None, "truncated": False,
                "category": "unsafe_data_directory", **inventory_limits}
    flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0)
    try:
        directory_fd = os.open(root, flags)
    except OSError:
        return {"status": "unavailable", "items": [], "count": None, "truncated": False,
                "category": "data_directory_unavailable", **inventory_limits}
    items = []
    count = 0
    scanned_entries = 0
    truncated = False
    scan_fd = -1
    try:
        opened = os.fstat(directory_fd)
        if (not stat.S_ISDIR(opened.st_mode)
                or (opened.st_dev, opened.st_ino) != (before.st_dev, before.st_ino)):
            return {"status": "unavailable", "items": [], "count": None, "truncated": False,
                    "category": "data_directory_changed", **inventory_limits}
        scan_fd = os.dup(directory_fd)
        try:
            entries = os.scandir(scan_fd)
        except Exception:
            os.close(scan_fd)
            scan_fd = -1
            raise
        with entries:
            for entry in entries:
                if scanned_entries >= scan_limit:
                    truncated = True
                    break
                scanned_entries += 1
                name = entry.name
                if not re.fullmatch(r"\.recovery-checkpoint-outbox-restore-[0-9a-f]{32}\.tmp", name):
                    continue
                try:
                    info = os.stat(name, dir_fd=directory_fd, follow_symlinks=False)
                except FileNotFoundError:
                    # Concurrent removal after enumeration is harmless.
                    continue
                except OSError:
                    # An uninspectable matching entry makes the inventory incomplete.
                    raise
                if not stat.S_ISREG(info.st_mode):
                    continue
                count += 1
                if len(items) < limit:
                    items.append({
                        "filename": name,
                        "size_bytes": info.st_size,
                        "modified_at": datetime.fromtimestamp(info.st_mtime, timezone.utc).isoformat(),
                        "category": "abandoned_restore_temporary_unverified",
                    })
                else:
                    truncated = True
        current = root.lstat()
        if (stat.S_ISLNK(current.st_mode) or not stat.S_ISDIR(current.st_mode)
                or (current.st_dev, current.st_ino) != (opened.st_dev, opened.st_ino)):
            return {"status": "unavailable", "items": [], "count": None, "truncated": False,
                    "category": "data_directory_changed", **inventory_limits}
    except OSError:
        return {"status": "unavailable", "items": [], "count": None, "truncated": False,
                "category": "data_directory_scan_failed", **inventory_limits}
    finally:
        cleanup_failed = False
        if scan_fd >= 0:
            try:
                os.close(scan_fd)
            except OSError:
                cleanup_failed = True
        try:
            os.close(directory_fd)
        except OSError:
            cleanup_failed = True
    if cleanup_failed:
        return {"status": "unavailable", "items": [], "count": None, "truncated": False,
                "category": "descriptor_cleanup_failed", **inventory_limits}
    return {"status": "detected" if count else "clear", "items": items, "count": count,
            "truncated": truncated, "scanned_entries": scanned_entries, **inventory_limits}


class RecoveryCheckpointOutbox:
    """Persist the newest checkpoint and bounded delivery-attempt history."""

    def __new__(cls, path, max_attempts=MAX_ATTEMPTS):
        key = str(Path(path).absolute())
        with _OUTBOX_PROCESS_LOCKS_GUARD:
            existing = _OUTBOX_INSTANCES.get(key)
            if existing is not None:
                return existing
            instance = super().__new__(cls)
            _OUTBOX_INSTANCES[key] = instance
            return instance

    def __init__(self, path, max_attempts=MAX_ATTEMPTS):
        if getattr(self, "_initialized", False):
            return
        self.path = Path(path)
        self.max_attempts = max(1, min(int(max_attempts), 100))
        self._process_lock_key = str(self.path.absolute())
        lock_path_key = str(self.path.with_name("recovery-checkpoint-outbox.lock").absolute())
        lock_fd = None
        try:
            with _OUTBOX_PROCESS_LOCKS_GUARD:
                if self._process_lock_key in _OUTBOX_ACTIVE_INSTANCES:
                    raise BlockingIOError("This process already owns an outbox instance for the data path.")
                lock_fd = _acquire_outbox_process_lock(self.path)
                self._process_lock_fd = lock_fd
                _OUTBOX_ACTIVE_INSTANCES.add(self._process_lock_key)
            self._lock = threading.RLock()
            self._inflight = False
            self._inflight_checkpoint_id = None
            self._inflight_entry = None
            self._restore_restart_required = False
            self._restore_degraded = False
            self._storage_degraded = False
            self._delivery_outcome_uncertain = False
            self._checkpoint_integrity_degraded = False
            self._document = self._load()
            self._initialized = True
        except Exception:
            with _OUTBOX_PROCESS_LOCKS_GUARD:
                _OUTBOX_ACTIVE_INSTANCES.discard(self._process_lock_key)
                _OUTBOX_INSTANCES.pop(self._process_lock_key, None)
                if lock_fd is not None and _OUTBOX_PROCESS_LOCKS.get(lock_path_key) == lock_fd:
                    _OUTBOX_PROCESS_LOCKS.pop(lock_path_key, None)
                    try:
                        os.close(lock_fd)
                    except OSError:
                        pass
            raise

    @staticmethod
    def _empty():
        return {"schema_version": 1, "revision": 0, "pending": None, "history": []}

    def _load(self):
        try:
            flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
            fd = os.open(self.path, flags)
        except FileNotFoundError:
            return self._empty()
        try:
            info = os.fstat(fd)
            if not stat.S_ISREG(info.st_mode) or info.st_size > MAX_BYTES:
                raise ValueError("Outbox file is unsafe or oversized.")
            if os.name == "posix" and stat.S_IMODE(info.st_mode) & 0o077:
                raise ValueError("Outbox permissions are too broad.")
            with os.fdopen(fd, "rb") as handle:
                fd = -1
                raw = handle.read(MAX_BYTES + 1)
        finally:
            if fd >= 0:
                os.close(fd)
        if len(raw) > MAX_BYTES:
            raise ValueError("Outbox file is oversized.")
        doc = json.loads(raw.decode("utf-8"))
        if not isinstance(doc, dict) or set(doc) != {"schema_version", "revision", "pending", "history"}:
            raise ValueError("Outbox schema is invalid.")
        if doc["schema_version"] != 1 or isinstance(doc["schema_version"], bool):
            raise ValueError("Outbox schema version is unsupported.")
        if not isinstance(doc["revision"], int) or isinstance(doc["revision"], bool) or doc["revision"] < 0:
            raise ValueError("Outbox revision is invalid.")
        if not isinstance(doc["history"], list) or len(doc["history"]) > MAX_HISTORY:
            raise ValueError("Outbox history is invalid.")
        if doc["pending"] is not None:
            self._validate_entry(doc["pending"])
            if doc["pending"]["state"] != "pending":
                raise ValueError("Active outbox entry must be pending.")
        for entry in doc["history"]:
            self._validate_entry(entry)
            if entry["state"] == "pending":
                raise ValueError("Outbox history cannot contain pending entries.")
        return doc

    @staticmethod
    def _validate_entry(entry):
        if not isinstance(entry, dict) or set(entry) != {"checkpoint", "attempts", "next_attempt_at", "state", "last_error_category", "updated_at"}:
            raise ValueError("Outbox entry schema is invalid.")
        _validate_checkpoint(entry["checkpoint"])
        if not isinstance(entry["attempts"], int) or isinstance(entry["attempts"], bool) or not 0 <= entry["attempts"] <= 100000:
            raise ValueError("Outbox attempt count is invalid.")
        _parse_time(entry["next_attempt_at"])
        _parse_time(entry["updated_at"])
        if entry["state"] not in {"pending", "delivered", "exhausted"}:
            raise ValueError("Outbox state is invalid.")
        if entry["state"] == "pending" and entry["attempts"] >= 100:
            raise ValueError("Pending outbox item exceeded the maximum configured attempt bound.")
        if entry["last_error_category"] is not None and entry["last_error_category"] not in {
            "timeout", "network_error", "receiver_rejected", "receiver_unavailable", "redirect_rejected", "storage_error", "acknowledgement_missing", "acknowledgement_mismatch", "unknown"
        }:
            raise ValueError("Outbox error category is invalid.")

    def _save(self):
        if self._storage_degraded:
            raise OSError("Checkpoint outbox persistence is degraded; restart and inspect on-disk state.")
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            payload = (json.dumps(self._document, sort_keys=True, separators=(",", ":")) + "\n").encode()
            if len(payload) > MAX_BYTES:
                raise ValueError("Outbox capacity exceeded.")
            fd, temp_name = tempfile.mkstemp(prefix=".recovery-checkpoint-outbox-", dir=str(self.path.parent))
            try:
                if os.name == "posix":
                    os.fchmod(fd, 0o600)
                with os.fdopen(fd, "wb") as handle:
                    fd = -1
                    handle.write(payload)
                    handle.flush()
                    os.fsync(handle.fileno())
                os.replace(temp_name, self.path)
                if os.name == "posix":
                    dfd = os.open(self.path.parent, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
                    try:
                        os.fsync(dfd)
                    finally:
                        os.close(dfd)
            finally:
                if fd >= 0:
                    os.close(fd)
                try:
                    os.unlink(temp_name)
                except FileNotFoundError:
                    pass
        except Exception:
            # A failed persistence boundary leaves memory and disk potentially
            # divergent. Never continue delivery or mutation in this process.
            self._storage_degraded = True
            raise

    def enqueue(self, checkpoint):
        checkpoint = _validate_checkpoint(checkpoint)
        with self._lock:
            if self._restore_degraded or self._storage_degraded or self._checkpoint_integrity_degraded:
                raise OSError("Checkpoint outbox persistence is degraded; restart and inspect recovery evidence.")
            pending = self._document["pending"]
            if pending:
                pending_checkpoint = pending["checkpoint"]
                if pending_checkpoint["sequence"] == checkpoint["sequence"]:
                    if pending_checkpoint["head"] != checkpoint["head"]:
                        raise ValueError("Conflicting checkpoint heads share the same sequence.")
                    # created_at participates in checkpoint_id, so a fresh
                    # export of the same chain head can have a different ID.
                    return False
                if pending_checkpoint["sequence"] > checkpoint["sequence"]:
                    return False
            delivered = [
                item["checkpoint"] for item in self._document["history"]
                if item["state"] == "delivered"
            ]
            if delivered:
                latest_delivered = max(delivered, key=lambda item: item["sequence"])
                if checkpoint["sequence"] == latest_delivered["sequence"]:
                    if checkpoint["head"] == latest_delivered["head"]:
                        return False
                    raise ValueError("Conflicting checkpoint heads share the latest delivered sequence.")
                if checkpoint["sequence"] < latest_delivered["sequence"]:
                    return False
            now = _utcnow().isoformat()
            self._document["pending"] = {
                "checkpoint": checkpoint, "attempts": 0, "next_attempt_at": now,
                "state": "pending", "last_error_category": None, "updated_at": now,
            }
            self._document["revision"] += 1
            self._save()
            return True

    def claim_due(self, now=None):
        with self._lock:
            if self._inflight or self._restore_restart_required or self._restore_degraded or self._storage_degraded or self._checkpoint_integrity_degraded:
                return None
            entry = self._document["pending"]
            if entry is None or entry["state"] != "pending":
                return None
            if _parse_time(entry["next_attempt_at"]) > (now or _utcnow()):
                return None
            self._inflight = True
            self._inflight_checkpoint_id = entry["checkpoint"]["checkpoint_id"]
            self._inflight_entry = dict(entry)
            return dict(entry["checkpoint"])

    def finish_attempt(self, success, error_category=None, now=None):
        with self._lock:
            if not self._inflight or self._inflight_entry is None:
                raise RuntimeError("No checkpoint delivery is in flight.")
            entry = dict(self._inflight_entry)
            inflight_id = self._inflight_checkpoint_id
            self._inflight = False
            self._inflight_checkpoint_id = None
            self._inflight_entry = None
            entry["attempts"] += 1
            current = now or _utcnow()
            entry["updated_at"] = current.astimezone(timezone.utc).isoformat()
            entry["last_error_category"] = None if success else (
                error_category if error_category in {"timeout", "network_error", "receiver_rejected", "receiver_unavailable", "redirect_rejected", "storage_error", "acknowledgement_missing", "acknowledgement_mismatch"} else "unknown"
            )
            if success:
                entry["state"] = "delivered"
            elif entry["attempts"] >= self.max_attempts:
                entry["state"] = "exhausted"
            else:
                entry["state"] = "pending"
                delay = min(MAX_BACKOFF_SECONDS, BASE_BACKOFF_SECONDS * (2 ** min(entry["attempts"] - 1, 10)))
                entry["next_attempt_at"] = (current + timedelta(seconds=delay)).astimezone(timezone.utc).isoformat()

            pending = self._document["pending"]
            if pending is not None and pending["checkpoint"]["checkpoint_id"] == inflight_id:
                self._document["pending"] = None if entry["state"] in {"delivered", "exhausted"} else entry
            if entry["state"] in {"delivered", "exhausted"}:
                # A terminal result belongs in durable history even when the
                # completed attempt still matches the current pending slot.
                # The previous elif silently discarded normal successful
                # deliveries, losing the evidence used by recovery and dedupe.
                self._document["history"].append(entry)
                if len(self._document["history"]) > MAX_HISTORY:
                    delivered_entries = [
                        item for item in self._document["history"]
                        if item["state"] == "delivered"
                    ]
                    latest_delivered_entry = max(
                        delivered_entries,
                        key=lambda item: item["checkpoint"]["sequence"],
                        default=None,
                    )
                    retained = self._document["history"]
                    if latest_delivered_entry is not None:
                        retained = [
                            item for item in retained
                            if item is not latest_delivered_entry
                        ][-(MAX_HISTORY - 1):] + [latest_delivered_entry]
                    else:
                        retained = retained[-MAX_HISTORY:]
                    self._document["history"] = retained
            # A newer pending checkpoint is never overwritten by an older
            # in-flight attempt completing out of order.
            self._document["revision"] += 1
            try:
                self._save()
            except OSError:
                self._delivery_outcome_uncertain = True
                raise


    def requeue_exhausted(self, checkpoint_id, confirmed=False):
        if confirmed is not True:
            raise ValueError("Explicit operator confirmation is required.")
        if not isinstance(checkpoint_id, str) or not re.fullmatch(r"[0-9a-f]{64}", checkpoint_id):
            raise ValueError("Checkpoint identifier is invalid.")
        with self._lock:
            if self._restore_degraded or self._storage_degraded:
                raise OSError("Checkpoint outbox persistence is degraded.")
            if self._document["pending"] is not None:
                raise RuntimeError("A checkpoint is already pending.")
            match = next((item for item in reversed(self._document["history"])
                          if item["checkpoint"]["checkpoint_id"] == checkpoint_id and item["state"] == "exhausted"), None)
            if match is None:
                raise ValueError("No matching exhausted checkpoint was found.")
            latest_delivered_sequence = max(
                (
                    item["checkpoint"]["sequence"] for item in self._document["history"]
                    if item["state"] == "delivered"
                ),
                default=-1,
            )
            if match["checkpoint"]["sequence"] <= latest_delivered_sequence:
                raise ValueError("An older or already delivered checkpoint cannot be requeued.")
            now = _utcnow().isoformat()
            self._document["pending"] = {
                "checkpoint": dict(match["checkpoint"]), "attempts": 0,
                "next_attempt_at": now, "state": "pending",
                "last_error_category": None, "updated_at": now,
            }
            self._document["revision"] += 1
            self._save()
            return {"queued": True, "checkpoint_id": checkpoint_id, "sequence": match["checkpoint"]["sequence"]}


    @staticmethod
    def _canonical(document):
        return json.dumps(document, sort_keys=True, separators=(",", ":")).encode("utf-8")

    @classmethod
    def _validate_document(cls, doc):
        if not isinstance(doc, dict) or set(doc) != {"schema_version", "revision", "pending", "history"}:
            raise ValueError("Outbox schema is invalid.")
        if doc["schema_version"] != 1 or isinstance(doc["schema_version"], bool):
            raise ValueError("Outbox schema version is unsupported.")
        if not isinstance(doc["revision"], int) or isinstance(doc["revision"], bool) or doc["revision"] < 0:
            raise ValueError("Outbox revision is invalid.")
        if not isinstance(doc["history"], list) or len(doc["history"]) > MAX_HISTORY:
            raise ValueError("Outbox history is invalid.")
        if doc["pending"] is not None:
            cls._validate_entry(doc["pending"])
            if doc["pending"]["state"] != "pending":
                raise ValueError("Active outbox entry must be pending.")
        for entry in doc["history"]:
            cls._validate_entry(entry)
            if entry["state"] == "pending":
                raise ValueError("Outbox history cannot contain pending entries.")
        latest_delivered_sequence = max(
            (
                entry["checkpoint"]["sequence"] for entry in doc["history"]
                if entry["state"] == "delivered"
            ),
            default=-1,
        )
        if doc["pending"] is not None and doc["pending"]["checkpoint"]["sequence"] <= latest_delivered_sequence:
            raise ValueError("Pending checkpoint cannot be older than or equal to delivered history.")
        return json.loads(json.dumps(doc))

    def export_backup(self):
        import hashlib
        with self._lock:
            if self._restore_degraded or self._storage_degraded:
                raise OSError("Checkpoint outbox persistence is degraded; restart and inspect on-disk state.")
            document = self._validate_document(self._document)
            backup = {
                "schema_version": 1,
                "exported_at": _utcnow().isoformat(),
                "document": document,
                "document_sha256": hashlib.sha256(self._canonical(document)).hexdigest(),
            }
            backup["backup_id"] = hashlib.sha256(self._canonical(backup)).hexdigest()
            if len(self._canonical(backup)) + 1 > MAX_BYTES:
                raise ValueError("Outbox backup exceeds the export size limit.")
            return backup

    @classmethod
    def _validate_backup(cls, backup):
        import hashlib
        import hmac
        if not isinstance(backup, dict) or set(backup) != {"schema_version", "exported_at", "document", "document_sha256", "backup_id"}:
            raise ValueError("Outbox backup envelope is invalid.")
        if backup["schema_version"] != 1 or isinstance(backup["schema_version"], bool):
            raise ValueError("Outbox backup schema is unsupported.")
        _parse_time(backup["exported_at"])
        document = cls._validate_document(backup["document"])
        digest = hashlib.sha256(cls._canonical(document)).hexdigest()
        if not isinstance(backup["document_sha256"], str) or not hmac.compare_digest(digest, backup["document_sha256"]):
            raise ValueError("Outbox backup document checksum does not match.")
        unsigned = {key: value for key, value in backup.items() if key != "backup_id"}
        backup_id = hashlib.sha256(cls._canonical(unsigned)).hexdigest()
        if not isinstance(backup["backup_id"], str) or not hmac.compare_digest(backup_id, backup["backup_id"]):
            raise ValueError("Outbox backup identifier does not match.")
        if len(cls._canonical(backup)) + 1 > MAX_BYTES:
            raise ValueError("Outbox backup exceeds the import size limit.")
        return document, backup_id

    def preview_restore(self, backup):
        import hashlib
        document, backup_id = self._validate_backup(backup)
        with self._lock:
            if self._restore_degraded or self._storage_degraded:
                raise OSError("Checkpoint outbox persistence is degraded; restart and inspect on-disk state.")
            active_hash = hashlib.sha256(self._canonical(self._document)).hexdigest()
            material = {"backup_id": backup_id, "active_sha256": active_hash, "active_revision": self._document["revision"]}
            preview_id = hashlib.sha256(self._canonical(material)).hexdigest()
            return {
                "preview_id": preview_id, "backup_id": backup_id,
                "active_revision": self._document["revision"], "backup_revision": document["revision"],
                "active_pending": self._document["pending"] is not None,
                "backup_pending": document["pending"] is not None,
                "backup_history_count": len(document["history"]),
                "backup_history_states": {
                    state: sum(1 for entry in document["history"] if entry["state"] == state)
                    for state in ("delivered", "exhausted")
                },
                "active_sha256": active_hash,
                "restore_sha256": hashlib.sha256(self._canonical(document)).hexdigest(),
                "replayed": False,
            }

    def _read_active_bytes(self):
        try:
            fd = os.open(self.path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
        except FileNotFoundError:
            if self._document != self._empty():
                raise RuntimeError("Active outbox file disappeared after startup.")
            return None
        try:
            before = os.fstat(fd)
            if not stat.S_ISREG(before.st_mode) or before.st_size > MAX_BYTES:
                raise OSError("Active outbox file is unsafe or oversized.")
            if os.name == "posix" and stat.S_IMODE(before.st_mode) & 0o077:
                raise OSError("Active outbox permissions are too broad.")
            with os.fdopen(fd, "rb") as handle:
                fd = -1
                raw = handle.read(MAX_BYTES + 1)
                after = os.fstat(handle.fileno())
            if (len(raw) > MAX_BYTES or len(raw) != before.st_size
                    or (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns)
                    != (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns)):
                raise OSError("Active outbox changed while being preserved.")
            loaded = self._validate_document(json.loads(raw.decode("utf-8")))
            if self._canonical(loaded) != self._canonical(self._document):
                raise RuntimeError("Active outbox differs from its verified in-memory snapshot.")
            return raw
        finally:
            if fd >= 0:
                os.close(fd)

    def _save_restore_document_pinned(self, document):
        """Install a restored outbox through a pinned parent-directory descriptor."""
        import secrets
        parent = self.path.parent
        parent.mkdir(parents=True, exist_ok=True)
        flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0)
        directory_fd = os.open(parent, flags)
        temp_name = ".recovery-checkpoint-outbox-restore-" + secrets.token_hex(16) + ".tmp"
        fd = -1
        replaced = False
        try:
            pinned = os.fstat(directory_fd)
            if not stat.S_ISDIR(pinned.st_mode):
                raise OSError("Checkpoint outbox parent is not a directory.")
            payload = (json.dumps(document, sort_keys=True, separators=(",", ":")) + "\n").encode()
            if len(payload) > MAX_BYTES:
                raise ValueError("Outbox capacity exceeded.")
            fd = os.open(temp_name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0),
                         0o600, dir_fd=directory_fd)
            if os.name == "posix":
                os.fchmod(fd, 0o600)
            with os.fdopen(fd, "wb") as handle:
                fd = -1
                handle.write(payload)
                handle.flush()
                os.fsync(handle.fileno())
            current_fd = os.open(parent, flags)
            try:
                current = os.fstat(current_fd)
                if (pinned.st_dev, pinned.st_ino) != (current.st_dev, current.st_ino):
                    raise OSError("Checkpoint outbox parent changed before replacement.")
            finally:
                os.close(current_fd)
            os.replace(temp_name, self.path.name, src_dir_fd=directory_fd, dst_dir_fd=directory_fd)
            replaced = True
            current_fd = os.open(parent, flags)
            try:
                current = os.fstat(current_fd)
                if (pinned.st_dev, pinned.st_ino) != (current.st_dev, current.st_ino):
                    raise OSError("Checkpoint outbox parent changed after replacement.")
            finally:
                os.close(current_fd)
            os.fsync(directory_fd)
        finally:
            try:
                if fd >= 0:
                    os.close(fd)
                if not replaced:
                    try:
                        os.unlink(temp_name, dir_fd=directory_fd)
                    except FileNotFoundError:
                        pass
            finally:
                # A failed owned-temp cleanup must not leak the pinned
                # directory descriptor. Preserve the cleanup exception.
                os.close(directory_fd)

    def restore_backup(self, backup, preview_id, confirmed=False):
        import hashlib
        import hmac
        import secrets
        if confirmed is not True:
            raise ValueError("Explicit operator confirmation is required.")
        if not isinstance(preview_id, str) or not re.fullmatch(r"[0-9a-f]{64}", preview_id):
            raise ValueError("Restore preview identifier is invalid.")
        document, _ = self._validate_backup(backup)
        with self._lock:
            if self._restore_degraded or self._storage_degraded:
                raise OSError("Checkpoint outbox persistence is degraded; restart and inspect on-disk state.")
            if self._inflight:
                raise RuntimeError("Checkpoint delivery is in flight; wait for it to finish before restoring.")
            preview = self.preview_restore(backup)
            if not hmac.compare_digest(preview["preview_id"], preview_id):
                raise RuntimeError("Outbox restore preview is stale.")
            active_bytes = self._read_active_bytes()
            backup_name = None
            if active_bytes is not None:
                recovery_dir = self.path.parent / "recovery-checkpoint-outbox-recovery"
                recovery_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
                if recovery_dir.is_symlink() or not recovery_dir.is_dir():
                    raise OSError("Outbox recovery directory is unsafe.")
                if os.name == "posix":
                    os.chmod(recovery_dir, 0o700)
                backup_name = "recovery-checkpoint-outbox-pre-restore-" + secrets.token_hex(8) + ".evidence"
                backup_path = recovery_dir / backup_name
                fd = os.open(backup_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0), 0o600)
                try:
                    with os.fdopen(fd, "wb") as handle:
                        fd = -1
                        handle.write(active_bytes)
                        handle.flush()
                        os.fsync(handle.fileno())
                finally:
                    if fd >= 0:
                        os.close(fd)
                if os.name == "posix":
                    dfd = os.open(recovery_dir, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0))
                    try:
                        os.fsync(dfd)
                    finally:
                        os.close(dfd)
                if self._read_active_bytes() != active_bytes:
                    raise RuntimeError("Active outbox changed after its evidence backup was written.")
            writer = object.__new__(type(self))
            writer.path = self.path
            writer._document = document
            writer._storage_degraded = False
            try:
                writer._save_restore_document_pinned(document)
            except OSError:
                # The replacement may be visible even when directory fsync
                # fails. Keep this process fail-closed until a fresh startup
                # validates the on-disk document.
                self._restore_restart_required = True
                self._restore_degraded = True
                raise
            self._document = document
            self._inflight = False
            self._inflight_checkpoint_id = None
            self._inflight_entry = None
            self._restore_restart_required = True
            return {
                "restored": True, "revision": document["revision"],
                "active_backup": ({
                    "filename": backup_name, "size_bytes": len(active_bytes),
                    "sha256": hashlib.sha256(active_bytes).hexdigest(),
                } if active_bytes is not None else None),
                "replayed": False, "restart_required": True,
            }

    def verify_against_audit(self, verifier, trusted_checkpoint=None):
        """Cross-check retained delivery state against both the local chain and pinned receiver acknowledgement."""
        if not callable(verifier):
            raise ValueError("A checkpoint verifier is required.")
        with self._lock:
            if self._restore_degraded or self._storage_degraded or self._checkpoint_integrity_degraded:
                return {"status": "unavailable", "verified": 0, "mismatches": 0}
            checkpoints = []
            pending = self._document["pending"]
            if pending is not None:
                checkpoints.append(pending["checkpoint"])
            checkpoints.extend(entry["checkpoint"] for entry in self._document["history"])
            verified = 0
            for checkpoint in checkpoints:
                try:
                    result = verifier(checkpoint)
                except Exception:
                    result = None
                if not isinstance(result, dict) or result.get("status") != "verified" or result.get("matched") is not True:
                    self._checkpoint_integrity_degraded = True
                    return {"status": "mismatch", "verified": verified, "mismatches": 1,
                            "checkpoint_sequence": checkpoint["sequence"], "reason": "checkpoint_not_in_local_chain"}
                verified += 1
            if trusted_checkpoint is None and any(entry["state"] == "delivered" for entry in self._document["history"]):
                self._checkpoint_integrity_degraded = True
                return {"status": "mismatch", "verified": verified, "mismatches": 1,
                        "reason": "delivered_history_without_trusted_anchor"}
            if trusted_checkpoint is not None:
                try:
                    anchor_result = verifier(trusted_checkpoint)
                except Exception:
                    anchor_result = None
                if not isinstance(anchor_result, dict) or anchor_result.get("status") != "verified" or anchor_result.get("matched") is not True:
                    self._checkpoint_integrity_degraded = True
                    return {"status": "mismatch", "verified": verified, "mismatches": 1,
                            "reason": "trusted_anchor_not_in_local_chain"}
                anchor_sequence = trusted_checkpoint["sequence"]
                delivered = [entry["checkpoint"] for entry in self._document["history"] if entry["state"] == "delivered"]
                if any(item["sequence"] > anchor_sequence for item in delivered):
                    self._checkpoint_integrity_degraded = True
                    return {"status": "mismatch", "verified": verified, "mismatches": 1,
                            "reason": "delivered_checkpoint_ahead_of_trusted_anchor"}
                if pending is not None and pending["checkpoint"]["sequence"] <= anchor_sequence:
                    pending_checkpoint = pending["checkpoint"]
                    if pending_checkpoint != trusted_checkpoint:
                        self._checkpoint_integrity_degraded = True
                        return {"status": "mismatch", "verified": verified, "mismatches": 1,
                                "reason": "pending_checkpoint_behind_or_forked_from_trusted_anchor"}
                    # The anchor is written only after a matching durable receiver
                    # acknowledgement. A crash between pinning and outbox completion
                    # leaves this exact checkpoint pending; retire it without resending.
                    completed = dict(pending)
                    completed["state"] = "delivered"
                    completed["last_error_category"] = None
                    completed["updated_at"] = _utcnow().isoformat()
                    self._document["pending"] = None
                    self._document["history"].append(completed)
                    if len(self._document["history"]) > MAX_HISTORY:
                        self._document["history"] = self._document["history"][-MAX_HISTORY:]
                    self._document["revision"] += 1
                    try:
                        self._save()
                    except OSError:
                        self._checkpoint_integrity_degraded = True
                        return {"status": "unavailable", "verified": verified, "mismatches": 0,
                                "reason": "anchor_acknowledgement_reconciliation_persistence_failed"}
                    return {"status": "verified", "verified": verified, "mismatches": 0,
                            "pending_reconciled_as_delivered": True}
            return {"status": "verified", "verified": verified, "mismatches": 0,
                    "pending_reconciled_as_delivered": False}

    def mark_checkpoint_integrity_degraded(self):
        with self._lock:
            self._checkpoint_integrity_degraded = True

    def snapshot(self):
        with self._lock:
            pending = self._document["pending"]
            return {
                "status": "degraded" if (self._restore_degraded or self._storage_degraded or self._checkpoint_integrity_degraded) else "healthy",
                "storage_degraded": self._storage_degraded,
                "checkpoint_integrity_degraded": self._checkpoint_integrity_degraded,
                "delivery_outcome_uncertain": self._delivery_outcome_uncertain,
                "process_lock": "held",
                "revision": self._document["revision"],
                "pending": dict(pending) if pending else None,
                "history": [dict(item) for item in self._document["history"][-20:]],
                "history_retained": len(self._document["history"]),
                "max_attempts": self.max_attempts,
                "in_flight": self._inflight,
                "restart_required": self._restore_restart_required,
                "recovery_required": self._restore_degraded,
            }

 
class UnavailableRecoveryCheckpointOutbox:
    """Fail-closed sentinel that keeps dashboard diagnostics available."""

    def __init__(self, category, path=None):
        self.category = category if category in {"storage_unavailable", "integrity_or_schema_error"} else "unavailable"
        self.path = Path(path) if path is not None else None
        self._process_lock_fd = None
        self._process_lock_error = None
        self._process_lock_key = str(self.path.absolute()) if self.path is not None else None
        if self.path is not None:
            try:
                with _OUTBOX_PROCESS_LOCKS_GUARD:
                    if self._process_lock_key in _OUTBOX_ACTIVE_INSTANCES:
                        raise BlockingIOError("This process already owns an outbox instance for the data path.")
                    self._process_lock_fd = _acquire_outbox_process_lock(self.path)
                    _OUTBOX_ACTIVE_INSTANCES.add(self._process_lock_key)
            except OSError:
                self._process_lock_error = "process_lock_unavailable"
        self._restore_restart_required = False
        self._restore_degraded = False
        self._lock = threading.RLock()

    def enqueue(self, checkpoint):
        raise OSError("Recovery checkpoint outbox is unavailable.")

    def verify_against_audit(self, verifier, trusted_checkpoint=None):
        return {"status": "unavailable", "verified": 0, "mismatches": 0}

    def claim_due(self, now=None):
        return None

    def finish_attempt(self, success, error_category=None, now=None):
        raise OSError("Recovery checkpoint outbox is unavailable.")

    def requeue_exhausted(self, checkpoint_id, confirmed=False):
        raise OSError("Recovery checkpoint outbox is unavailable.")

    def export_backup(self):
        raise OSError("Recovery checkpoint outbox is unavailable.")

    def _open_parent_directory(self):
        if self.path is None:
            raise OSError("Recovery checkpoint outbox path is unavailable.")
        flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0)
        fd = os.open(self.path.parent, flags)
        info = os.fstat(fd)
        if not stat.S_ISDIR(info.st_mode):
            os.close(fd)
            raise OSError("Checkpoint outbox parent is not a directory.")
        return fd

    def _assert_parent_path_still_pinned(self, parent_fd):
        current_fd = self._open_parent_directory()
        try:
            pinned = os.fstat(parent_fd)
            current = os.fstat(current_fd)
            if (pinned.st_dev, pinned.st_ino) != (current.st_dev, current.st_ino):
                raise OSError("Checkpoint outbox parent directory changed during recovery.")
        finally:
            os.close(current_fd)

    def _active_snapshot(self, parent_fd=None):
        import hashlib
        if self.path is None:
            raise OSError("Recovery checkpoint outbox path is unavailable.")
        owned_parent = parent_fd is None
        if owned_parent:
            parent_fd = self._open_parent_directory()
        fd = -1
        try:
            try:
                fd = os.open(
                    self.path.name,
                    os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0),
                    dir_fd=parent_fd,
                )
            except FileNotFoundError:
                return None, {"exists": False, "sha256": None, "size_bytes": 0}
            before = os.fstat(fd)
            if not stat.S_ISREG(before.st_mode) or before.st_size > MAX_BYTES:
                raise OSError("Active checkpoint outbox is unsafe or oversized.")
            if os.name == "posix" and stat.S_IMODE(before.st_mode) & 0o077:
                raise OSError("Active checkpoint outbox permissions are too broad.")
            with os.fdopen(fd, "rb") as handle:
                fd = -1
                raw = handle.read(MAX_BYTES + 1)
                after = os.fstat(handle.fileno())
            if (len(raw) > MAX_BYTES or len(raw) != before.st_size
                    or (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns)
                    != (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns)):
                raise OSError("Active checkpoint outbox changed during inspection.")
            return raw, {"exists": True, "sha256": hashlib.sha256(raw).hexdigest(), "size_bytes": len(raw)}
        finally:
            if fd >= 0:
                os.close(fd)
            if owned_parent:
                os.close(parent_fd)

    def preview_restore(self, backup):
        import hashlib
        document, backup_id = RecoveryCheckpointOutbox._validate_backup(backup)
        with self._lock:
            if self._restore_degraded or self._restore_restart_required:
                raise OSError("Outbox recovery already requires a fresh process.")
            raw, active = self._active_snapshot()
            material = {"backup_id": backup_id, "active": active, "active_state": "unavailable"}
            preview_id = hashlib.sha256(RecoveryCheckpointOutbox._canonical(material)).hexdigest()
            return {
                "preview_id": preview_id, "backup_id": backup_id,
                "active_revision": None, "backup_revision": document["revision"],
                "active_pending": None, "backup_pending": document["pending"] is not None,
                "backup_history_count": len(document["history"]),
                "backup_history_states": {
                    state: sum(1 for entry in document["history"] if entry["state"] == state)
                    for state in ("delivered", "exhausted")
                },
                "active_sha256": active["sha256"], "active_size_bytes": active["size_bytes"],
                "active_file_exists": active["exists"],
                "active_outbox_state": "unavailable",
                "restore_sha256": hashlib.sha256(RecoveryCheckpointOutbox._canonical(document)).hexdigest(),
                "replayed": False, "evidence_preservation_required": active["exists"],
            }

    def restore_backup(self, backup, preview_id, confirmed=False):
        import hashlib
        import hmac
        import secrets
        if confirmed is not True:
            raise ValueError("Explicit operator confirmation is required.")
        if not isinstance(preview_id, str) or not re.fullmatch(r"[0-9a-f]{64}", preview_id):
            raise ValueError("Restore preview identifier is invalid.")
        document, backup_id = RecoveryCheckpointOutbox._validate_backup(backup)
        payload = (json.dumps(document, sort_keys=True, separators=(",", ":")) + "\n").encode()
        if len(payload) > MAX_BYTES:
            raise ValueError("Restored outbox exceeds its storage limit.")
        with self._lock:
            if self.path is None or self._process_lock_error or self._restore_degraded or self._restore_restart_required:
                raise OSError("Outbox recovery cannot proceed while storage ownership is unavailable or restart is required.")
            parent_fd = self._open_parent_directory()
            recovery_fd = -1
            evidence_fd = -1
            temp_fd = -1
            temp_name = None
            evidence_name = None
            replaced = False
            try:
                active_bytes, active = self._active_snapshot(parent_fd)
                preview_material = {
                    "backup_id": backup_id,
                    "active": active,
                    "active_state": "unavailable",
                }
                expected_preview_id = hashlib.sha256(
                    RecoveryCheckpointOutbox._canonical(preview_material)
                ).hexdigest()
                if not hmac.compare_digest(expected_preview_id, preview_id):
                    raise RuntimeError("Unavailable outbox restore preview is stale.")
                if active_bytes is not None:
                    recovery_name = "recovery-checkpoint-outbox-recovery"
                    try:
                        os.mkdir(recovery_name, 0o700, dir_fd=parent_fd)
                        os.fsync(parent_fd)
                    except FileExistsError:
                        pass
                    recovery_fd = os.open(
                        recovery_name,
                        os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0),
                        dir_fd=parent_fd,
                    )
                    recovery_info = os.fstat(recovery_fd)
                    if not stat.S_ISDIR(recovery_info.st_mode):
                        raise OSError("Outbox recovery path is not a directory.")
                    if os.name == "posix" and stat.S_IMODE(recovery_info.st_mode) & 0o077:
                        raise OSError("Outbox recovery directory permissions are too broad.")
                    evidence_name = "recovery-checkpoint-outbox-pre-restore-" + secrets.token_hex(8) + ".evidence"
                    evidence_fd = os.open(
                        evidence_name,
                        os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0),
                        0o600,
                        dir_fd=recovery_fd,
                    )
                    view = memoryview(active_bytes)
                    while view:
                        written = os.write(evidence_fd, view)
                        if written <= 0:
                            raise OSError("Could not preserve active outbox evidence.")
                        view = view[written:]
                    os.fsync(evidence_fd)
                    os.close(evidence_fd)
                    evidence_fd = -1
                    os.fsync(recovery_fd)
                    if self._active_snapshot(parent_fd)[1] != active:
                        raise RuntimeError("Unavailable active outbox changed after evidence preservation.")

                candidate_temp_name = ".recovery-checkpoint-outbox-restore-" + secrets.token_hex(16) + ".tmp"
                temp_fd = os.open(
                    candidate_temp_name,
                    os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0),
                    0o600,
                    dir_fd=parent_fd,
                )
                temp_name = candidate_temp_name
                view = memoryview(payload)
                while view:
                    written = os.write(temp_fd, view)
                    if written <= 0:
                        raise OSError("Could not write restored checkpoint outbox.")
                    view = view[written:]
                os.fsync(temp_fd)
                os.close(temp_fd)
                temp_fd = -1
                if self._active_snapshot(parent_fd)[1] != active:
                    raise RuntimeError("Unavailable active outbox changed before installation.")
                self._assert_parent_path_still_pinned(parent_fd)
                os.replace(
                    temp_name, self.path.name,
                    src_dir_fd=parent_fd, dst_dir_fd=parent_fd,
                )
                replaced = True
                temp_name = None
                os.fsync(parent_fd)
                self._assert_parent_path_still_pinned(parent_fd)
            except OSError:
                if replaced:
                    self._restore_degraded = True
                    self._restore_restart_required = True
                raise
            finally:
                if evidence_fd >= 0:
                    os.close(evidence_fd)
                if temp_fd >= 0:
                    os.close(temp_fd)
                if temp_name is not None:
                    try:
                        os.unlink(temp_name, dir_fd=parent_fd)
                        os.fsync(parent_fd)
                    except FileNotFoundError:
                        pass
                    except OSError:
                        self._restore_degraded = True
                        self._restore_restart_required = True
                if recovery_fd >= 0:
                    os.close(recovery_fd)
                os.close(parent_fd)
            self._restore_restart_required = True
            return {
                "restored": True, "revision": document["revision"],
                "active_backup": ({
                    "filename": evidence_name, "size_bytes": len(active_bytes),
                    "sha256": hashlib.sha256(active_bytes).hexdigest(),
                } if active_bytes is not None else None),
                "replaced_unavailable_outbox": True,
                "replayed": False, "restart_required": True,
            }

    def snapshot(self):
        return {
            "status": "degraded" if self._restore_degraded else ("restored_restart_required" if self._restore_restart_required else "unavailable"),
            "category": self._process_lock_error or self.category,
            "process_lock": "unavailable" if self._process_lock_error else "held",
            "revision": None,
            "pending": None,
            "history": [],
            "history_retained": 0,
            "max_attempts": MAX_ATTEMPTS,
            "in_flight": False,
            "restart_required": self._restore_restart_required,
            "recovery_required": self._restore_degraded,
        }

