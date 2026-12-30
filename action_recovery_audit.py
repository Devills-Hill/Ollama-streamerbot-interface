"""Independent hash-chained audit trail for native invocation journal recovery."""
from __future__ import annotations

from contextlib import contextmanager

import errno
import hashlib
import hmac
import json
import os
import re
import stat
import threading
from datetime import datetime, timezone
from pathlib import Path

MAX_RECORDS = 5000
MAX_BYTES = 4 * 1024 * 1024
GENESIS = "0" * 64


def _canonical(value: dict) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def _validate_json_nesting(payload: bytes, *, max_depth: int = 64) -> None:
    """Reject excessive JSON container nesting before invoking the JSON decoder."""
    depth = 0
    in_string = False
    escaped = False
    for byte in payload:
        if in_string:
            if escaped:
                escaped = False
            elif byte == 0x5C:
                escaped = True
            elif byte == 0x22:
                in_string = False
            continue
        if byte == 0x22:
            in_string = True
        elif byte in (0x5B, 0x7B):
            depth += 1
            if depth > max_depth:
                raise ValueError("JSON nesting exceeds the supported depth.")
        elif byte in (0x5D, 0x7D):
            depth -= 1
            if depth < 0:
                raise ValueError("JSON container nesting is malformed.")


class RecoveryAuditIntegrityError(ValueError):
    pass



class _AnchorStoreLock:
    """Re-entrant thread and process lock shared by all anchor-store instances."""
    _registry_guard = threading.Lock()
    _registry: dict[str, tuple[threading.RLock, threading.local]] = {}

    def __init__(self, path: Path):
        self.path = path
        key = os.path.abspath(os.fspath(path))
        with self._registry_guard:
            state = self._registry.get(key)
            if state is None:
                state = (threading.RLock(), threading.local())
                self._registry[key] = state
        self._thread_lock, self._local = state

    def __enter__(self):
        self._thread_lock.acquire()
        depth = getattr(self._local, "depth", 0)
        if depth:
            self._local.depth = depth + 1
            return self
        fd = None
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            fd = os.open(self.path, os.O_RDWR | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0), 0o600)
            info = os.fstat(fd)
            if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1
                    or (os.name == "posix" and
                        (info.st_uid != os.geteuid() or stat.S_IMODE(info.st_mode) & 0o077))):
                raise OSError("Recovery checkpoint anchor lock is unsafe.")
            if os.name == "posix":
                import fcntl
                fcntl.flock(fd, fcntl.LOCK_EX)
            else:
                import msvcrt
                if info.st_size == 0:
                    os.write(fd, b"0")
                    os.fsync(fd)
                os.lseek(fd, 0, os.SEEK_SET)
                msvcrt.locking(fd, msvcrt.LK_LOCK, 1)

            # Confirm the pathname still identifies the locked inode after
            # acquiring the OS lock. A replaced/unlinked lock path would split
            # cooperating processes across different lock objects.
            opened = os.fstat(fd)
            current = self.path.lstat()
            if (not stat.S_ISREG(current.st_mode)
                    or (opened.st_dev, opened.st_ino) != (current.st_dev, current.st_ino)
                    or opened.st_nlink != 1 or current.st_nlink != 1
                    or (os.name == "posix" and
                        (opened.st_uid != os.geteuid() or current.st_uid != os.geteuid()
                         or stat.S_IMODE(opened.st_mode) & 0o077
                         or stat.S_IMODE(current.st_mode) & 0o077))):
                raise OSError("Recovery checkpoint anchor lock path changed while acquiring the lock.")
            self._local.fd = fd
            self._local.depth = 1
            return self
        except BaseException:
            if fd is not None:
                os.close(fd)
            self._thread_lock.release()
            raise

    def __exit__(self, exc_type, exc, tb):
        depth = getattr(self._local, "depth", 0)
        if depth <= 0:
            self._thread_lock.release()
            raise RuntimeError("Recovery checkpoint anchor lock is unbalanced.")
        depth -= 1
        self._local.depth = depth
        try:
            if depth == 0:
                fd = self._local.fd
                try:
                    if os.name == "posix":
                        import fcntl
                        fcntl.flock(fd, fcntl.LOCK_UN)
                    else:
                        import msvcrt
                        os.lseek(fd, 0, os.SEEK_SET)
                        msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
                finally:
                    os.close(fd)
                    del self._local.fd
                    del self._local.depth
        finally:
            self._thread_lock.release()


class RecoveryAuditAnchorStore:
    """Durable monotonic mirror of an operator/receiver-trusted checkpoint.

    Keep this file separate from both the audit chain and delivery outbox so
    restoring either store alone cannot roll back the remembered chain head.
    Retain an exported copy outside the application data directory as well.
    """

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.history_path = self.path.with_name(self.path.name + ".history.jsonl")
        self._lock = _AnchorStoreLock(self.path.with_name(self.path.name + ".lock"))
        self._degraded = False

    def _read_history_locked(self) -> list[dict]:
        try:
            info = self.history_path.lstat()
        except FileNotFoundError:
            return []
        if (stat.S_ISLNK(info.st_mode) or not stat.S_ISREG(info.st_mode)
                or info.st_nlink != 1 or stat.S_IMODE(info.st_mode) & 0o077
                or (os.name == "posix" and info.st_uid != os.geteuid())
                or info.st_size > 2 * 1024 * 1024):
            raise RecoveryAuditIntegrityError("Recovery checkpoint history file is unsafe or oversized.")
        fd = os.open(self.history_path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
        try:
            opened = os.fstat(fd)
            if (opened.st_dev, opened.st_ino, opened.st_size, opened.st_mtime_ns, opened.st_ctime_ns) != (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns):
                raise RecoveryAuditIntegrityError("Recovery checkpoint history changed before reading.")
            payload = b""
            while len(payload) <= 2 * 1024 * 1024:
                part = os.read(fd, 65536)
                if not part:
                    break
                payload += part
            after = os.fstat(fd)
            if len(payload) != opened.st_size or len(payload) > 2 * 1024 * 1024 or (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns) != (opened.st_dev, opened.st_ino, opened.st_size, opened.st_mtime_ns, opened.st_ctime_ns):
                raise RecoveryAuditIntegrityError("Recovery checkpoint history changed during reading.")
        finally:
            os.close(fd)
        if payload and not payload.endswith(b"\n"):
            raise RecoveryAuditIntegrityError("Recovery checkpoint history has an incomplete final record.")
        def reject_duplicate_keys(pairs):
            result = {}
            for key, value in pairs:
                if key in result:
                    raise ValueError("Duplicate JSON object key.")
                result[key] = value
            return result

        records, previous = [], GENESIS
        for sequence, line in enumerate(payload.splitlines(), 1):
            try:
                _validate_json_nesting(line)
                entry = json.loads(line, object_pairs_hook=reject_duplicate_keys)
                if not isinstance(entry, dict) or set(entry) != {"sequence", "previous_hash", "pinned_at", "checkpoint", "hash"}:
                    raise ValueError
                if type(entry["sequence"]) is not int or entry["sequence"] != sequence or entry["previous_hash"] != previous:
                    raise ValueError
                _parse_anchor_timestamp(entry["pinned_at"])
                checkpoint = entry["checkpoint"]
                if not isinstance(checkpoint, dict) or set(checkpoint) != {"schema_version", "sequence", "head", "created_at", "checkpoint_id"}:
                    raise ValueError
                unsigned_checkpoint = {key: checkpoint[key] for key in ("schema_version", "sequence", "head", "created_at")}
                if (type(checkpoint["schema_version"]) is not int or checkpoint["schema_version"] != 1
                        or type(checkpoint["sequence"]) is not int or not 0 <= checkpoint["sequence"] <= MAX_RECORDS
                        or not re.fullmatch(r"[0-9a-f]{64}", checkpoint["head"])
                        or not re.fullmatch(r"[0-9a-f]{64}", checkpoint["checkpoint_id"])
                        or hashlib.sha256(_canonical(unsigned_checkpoint)).hexdigest() != checkpoint["checkpoint_id"]):
                    raise ValueError
                unsigned = {key: entry[key] for key in ("sequence", "previous_hash", "pinned_at", "checkpoint")}
                digest = hashlib.sha256(_canonical(unsigned)).hexdigest()
                if entry["hash"] != digest or (records and checkpoint["sequence"] <= records[-1]["checkpoint"]["sequence"]):
                    raise ValueError
            except (ValueError, TypeError, KeyError, json.JSONDecodeError, RecursionError) as exc:
                raise RecoveryAuditIntegrityError(f"Recovery checkpoint history failed at entry {sequence}.") from exc
            records.append(entry)
            previous = digest
        return records

    def export_history(self) -> dict:
        with self._lock:
            records = self._read_history_locked()
        document = {"schema_version": 1, "record_count": len(records), "head": records[-1]["hash"] if records else GENESIS, "records": records}
        document["history_sha256"] = hashlib.sha256(_canonical(document)).hexdigest()
        return document

    @staticmethod
    def verify_exported_history(document: dict) -> dict:
        """Validate a portable checkpoint-history export without importing it."""
        required = {"schema_version", "record_count", "head", "records", "history_sha256"}
        if not isinstance(document, dict) or set(document) != required:
            raise ValueError("Checkpoint history export schema is invalid.")
        if len(_canonical(document)) > 2 * 1024 * 1024:
            raise ValueError("Checkpoint history export exceeds its size limit.")
        if type(document["schema_version"]) is not int or document["schema_version"] != 1:
            raise ValueError("Checkpoint history export version is unsupported.")
        records = document["records"]
        if (type(document["record_count"]) is not int or not 0 <= document["record_count"] <= 4096
                or not isinstance(records, list) or len(records) != document["record_count"]):
            raise ValueError("Checkpoint history record count is invalid.")
        if not isinstance(document["head"], str) or not re.fullmatch(r"[0-9a-f]{64}", document["head"]):
            raise ValueError("Checkpoint history head is invalid.")
        if not isinstance(document["history_sha256"], str) or not re.fullmatch(r"[0-9a-f]{64}", document["history_sha256"]):
            raise ValueError("Checkpoint history export fingerprint is invalid.")
        unsigned_document = {key: value for key, value in document.items() if key != "history_sha256"}
        if not hmac.compare_digest(hashlib.sha256(_canonical(unsigned_document)).hexdigest(), document["history_sha256"]):
            raise ValueError("Checkpoint history export fingerprint does not match.")
        previous, last_checkpoint_sequence = GENESIS, -1
        for index, entry in enumerate(records, 1):
            if not isinstance(entry, dict) or set(entry) != {"sequence", "previous_hash", "pinned_at", "checkpoint", "hash"}:
                raise ValueError(f"Checkpoint history entry {index} has unsupported fields.")
            if type(entry["sequence"]) is not int or entry["sequence"] != index or entry["previous_hash"] != previous:
                raise ValueError(f"Checkpoint history entry {index} breaks sequence or hash linkage.")
            _parse_anchor_timestamp(entry["pinned_at"])
            checkpoint = entry["checkpoint"]
            if not isinstance(checkpoint, dict) or set(checkpoint) != {"schema_version", "sequence", "head", "created_at", "checkpoint_id"}:
                raise ValueError(f"Checkpoint history entry {index} has an invalid checkpoint.")
            if (type(checkpoint["schema_version"]) is not int or checkpoint["schema_version"] != 1
                    or type(checkpoint["sequence"]) is not int or not 0 <= checkpoint["sequence"] <= MAX_RECORDS
                    or checkpoint["sequence"] <= last_checkpoint_sequence
                    or not isinstance(checkpoint["head"], str) or not re.fullmatch(r"[0-9a-f]{64}", checkpoint["head"])
                    or not isinstance(checkpoint["checkpoint_id"], str) or not re.fullmatch(r"[0-9a-f]{64}", checkpoint["checkpoint_id"])):
                raise ValueError(f"Checkpoint history entry {index} checkpoint fields are invalid.")
            _parse_anchor_timestamp(checkpoint["created_at"])
            unsigned_checkpoint = {key: checkpoint[key] for key in ("schema_version", "sequence", "head", "created_at")}
            if not hmac.compare_digest(hashlib.sha256(_canonical(unsigned_checkpoint)).hexdigest(), checkpoint["checkpoint_id"]):
                raise ValueError(f"Checkpoint history entry {index} checkpoint fingerprint does not match.")
            unsigned_entry = {key: entry[key] for key in ("sequence", "previous_hash", "pinned_at", "checkpoint")}
            digest = hashlib.sha256(_canonical(unsigned_entry)).hexdigest()
            if not isinstance(entry["hash"], str) or not hmac.compare_digest(digest, entry["hash"]):
                raise ValueError(f"Checkpoint history entry {index} hash does not match.")
            previous, last_checkpoint_sequence = digest, checkpoint["sequence"]
        if document["head"] != previous:
            raise ValueError("Checkpoint history export head does not match its final entry.")
        return {"status": "verified", "record_count": len(records), "head": previous,
                "latest_checkpoint_sequence": records[-1]["checkpoint"]["sequence"] if records else None,
                "authenticity": "unverified_unkeyed_hash_chain", "imported": False, "mutation_performed": False}

    def inspect_history(self, audit_store: "RecoveryAuditStore") -> dict:
        """Read-only reconciliation of rotation history, active anchor and audit chain."""
        with self._lock:
            if self._degraded:
                return {"status": "unavailable", "history_valid": False, "anchor_status": "degraded"}
            try:
                records = self._read_history_locked()
                anchor = self._read_locked()
            except (OSError, RecoveryAuditIntegrityError):
                return {"status": "history_or_anchor_unavailable", "history_valid": False,
                        "anchor_status": "unavailable", "replayed": False}
        try:
            checkpoint_results = audit_store.verify_checkpoints([entry["checkpoint"] for entry in records])
        except (OSError, ValueError, RecoveryAuditIntegrityError):
            checkpoint_results = []
        matched_entries = sum(1 for result in checkpoint_results if result.get("matched") is True)
        mismatched_entries = [
            records[index]["sequence"]
            for index in range(len(records))
            if index >= len(checkpoint_results) or checkpoint_results[index].get("matched") is not True
        ]
        anchor_checkpoint = anchor["checkpoint"] if anchor else None
        tail = records[-1]["checkpoint"] if records else None
        anchor_history_sequence = None
        if anchor_checkpoint:
            for entry in records:
                candidate = entry["checkpoint"]
                if (candidate["sequence"] == anchor_checkpoint["sequence"]
                        and candidate["checkpoint_id"] == anchor_checkpoint["checkpoint_id"]):
                    anchor_history_sequence = entry["sequence"]
                    break
        if mismatched_entries:
            status = "audit_chain_mismatch"
        elif not records and not anchor:
            status = "empty"
        elif not records and anchor:
            status = "legacy_anchor_not_in_history"
        elif records and not anchor:
            status = "prepared_rotation_anchor_missing"
        elif anchor_history_sequence is None:
            status = "active_anchor_not_in_history"
        elif tail["checkpoint_id"] == anchor_checkpoint["checkpoint_id"]:
            status = "synchronized"
        elif tail["sequence"] > anchor_checkpoint["sequence"]:
            status = "prepared_rotation_pending_anchor_replace"
        else:
            status = "history_tail_behind_active_anchor"
        return {
            "status": status,
            "history_valid": True,
            "history_entries": len(records),
            "history_head": records[-1]["hash"] if records else GENESIS,
            "history_tail_checkpoint_sequence": tail["sequence"] if tail else None,
            "active_anchor_sequence": anchor_checkpoint["sequence"] if anchor_checkpoint else None,
            "active_anchor_history_entry": anchor_history_sequence,
            "audit_matched_entries": matched_entries,
            "audit_mismatched_entry_sequences": mismatched_entries[:100],
            "audit_mismatch_count": len(mismatched_entries),
            "replayed": False,
            "mutation_performed": False,
        }

    def _append_history_locked(self, checkpoint: dict) -> None:
        records = self._read_history_locked()
        if records and checkpoint["sequence"] <= records[-1]["checkpoint"]["sequence"]:
            if checkpoint["sequence"] == records[-1]["checkpoint"]["sequence"] and checkpoint["checkpoint_id"] == records[-1]["checkpoint"]["checkpoint_id"]:
                return
            raise RecoveryAuditIntegrityError("Checkpoint history cannot move backwards or fork.")
        if len(records) >= 4096:
            raise OSError("Recovery checkpoint history capacity reached; export and archive history before rotation.")
        previous = records[-1]["hash"] if records else GENESIS
        entry = {"sequence": len(records) + 1, "previous_hash": previous,
                 "pinned_at": datetime.now(timezone.utc).isoformat(), "checkpoint": dict(checkpoint)}
        entry["hash"] = hashlib.sha256(_canonical(entry)).hexdigest()
        encoded = _canonical(entry) + b"\n"
        current_size = self.history_path.stat().st_size if self.history_path.exists() else 0
        if current_size + len(encoded) > 2 * 1024 * 1024:
            raise OSError("Recovery checkpoint history size limit reached; export and archive history before rotation.")
        self.history_path.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(self.history_path, os.O_WRONLY | os.O_APPEND | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0), 0o600)
        try:
            info = os.fstat(fd)
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or (os.name == "posix" and (info.st_uid != os.geteuid() or stat.S_IMODE(info.st_mode) & 0o077)):
                raise OSError("Recovery checkpoint history ownership or permissions are unsafe.")
            view = memoryview(encoded)
            while view:
                written = os.write(fd, view)
                if written <= 0:
                    raise OSError("Recovery checkpoint history append was incomplete.")
                view = view[written:]
            os.fsync(fd)
        finally:
            os.close(fd)
        directory_fd = os.open(self.history_path.parent, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0))
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)

    def _read_locked(self) -> dict | None:
        if self._degraded:
            raise RecoveryAuditIntegrityError("Recovery checkpoint anchor requires a fresh process after a persistence error.")
        try:
            before = self.path.lstat()
        except FileNotFoundError:
            return None
        if stat.S_ISLNK(before.st_mode) or not stat.S_ISREG(before.st_mode):
            raise RecoveryAuditIntegrityError("Recovery checkpoint anchor path is unsafe.")
        if (stat.S_IMODE(before.st_mode) & 0o077 or before.st_size > 8192
                or before.st_nlink != 1
                or (os.name == "posix" and before.st_uid != os.geteuid())):
            raise RecoveryAuditIntegrityError("Recovery checkpoint anchor ownership, permissions or size are unsafe.")
        fd = os.open(self.path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
        try:
            opened = os.fstat(fd)
            if (opened.st_dev, opened.st_ino, opened.st_size, opened.st_mtime_ns, opened.st_ctime_ns) != (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns):
                raise RecoveryAuditIntegrityError("Recovery checkpoint anchor changed before reading.")
            chunks = []
            remaining = 8193
            while remaining:
                chunk = os.read(fd, min(4096, remaining))
                if not chunk:
                    break
                chunks.append(chunk)
                remaining -= len(chunk)
            payload = b"".join(chunks)
            after = os.fstat(fd)
            if len(payload) != opened.st_size or len(payload) > 8192 or (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns) != (opened.st_dev, opened.st_ino, opened.st_size, opened.st_mtime_ns, opened.st_ctime_ns):
                raise RecoveryAuditIntegrityError("Recovery checkpoint anchor changed during reading.")
        finally:
            os.close(fd)
        try:
            _validate_json_nesting(payload)
            document = json.loads(payload)
            if not isinstance(document, dict) or set(document) != {"schema_version", "checkpoint", "pinned_at"}:
                raise ValueError
            if type(document["schema_version"]) is not int or document["schema_version"] != 1:
                raise ValueError
            _parse_anchor_timestamp(document["pinned_at"])
            checkpoint = document["checkpoint"]
            if not isinstance(checkpoint, dict) or set(checkpoint) != {"schema_version", "sequence", "head", "created_at", "checkpoint_id"}:
                raise ValueError
            sequence = checkpoint["sequence"]
            if type(checkpoint["schema_version"]) is not int or checkpoint["schema_version"] != 1 or type(sequence) is not int or not 0 <= sequence <= MAX_RECORDS:
                raise ValueError
            for key in ("head", "checkpoint_id"):
                if not isinstance(checkpoint[key], str) or not re.fullmatch(r"[0-9a-f]{64}", checkpoint[key]):
                    raise ValueError
            _parse_anchor_timestamp(checkpoint["created_at"])
            unsigned = {key: checkpoint[key] for key in ("schema_version", "sequence", "head", "created_at")}
            if hashlib.sha256(_canonical(unsigned)).hexdigest() != checkpoint["checkpoint_id"]:
                raise ValueError
        except (ValueError, TypeError, KeyError, json.JSONDecodeError, RecursionError) as exc:
            raise RecoveryAuditIntegrityError("Recovery checkpoint anchor document is invalid.") from exc
        return document

    def _active_fingerprint(self) -> dict:
        try:
            before = self.path.lstat()
        except FileNotFoundError:
            return {"exists": False, "sha256": None, "size_bytes": 0}
        if stat.S_ISLNK(before.st_mode) or not stat.S_ISREG(before.st_mode):
            raise RecoveryAuditIntegrityError("Recovery checkpoint anchor path is unsafe.")
        if (stat.S_IMODE(before.st_mode) & 0o077 or before.st_size > 8192
                or before.st_nlink != 1
                or (os.name == "posix" and before.st_uid != os.geteuid())):
            raise RecoveryAuditIntegrityError("Recovery checkpoint anchor ownership, permissions or size are unsafe.")
        fd = os.open(self.path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
        try:
            opened = os.fstat(fd)
            if (opened.st_dev, opened.st_ino, opened.st_size, opened.st_mtime_ns, opened.st_ctime_ns) != (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns):
                raise RecoveryAuditIntegrityError("Recovery checkpoint anchor changed before reading.")
            chunks = []
            remaining = 8193
            while remaining:
                chunk = os.read(fd, min(4096, remaining))
                if not chunk:
                    break
                chunks.append(chunk)
                remaining -= len(chunk)
            payload = b"".join(chunks)
            after = os.fstat(fd)
            identity = lambda item: (item.st_dev, item.st_ino, item.st_size, item.st_mtime_ns, item.st_ctime_ns)
            if len(payload) != opened.st_size or len(payload) > 8192 or identity(after) != identity(opened):
                raise RecoveryAuditIntegrityError("Recovery checkpoint anchor changed during reading.")
        finally:
            os.close(fd)
        return {"exists": True, "sha256": hashlib.sha256(payload).hexdigest(),
                "size_bytes": len(payload), "device": before.st_dev, "inode": before.st_ino,
                "mtime_ns": before.st_mtime_ns, "ctime_ns": before.st_ctime_ns,
                "payload": payload}

    def preview_restore(self, checkpoint: dict, audit_store: "RecoveryAuditStore") -> dict:
        verified = audit_store.verify_checkpoint(checkpoint)
        if verified.get("matched") is not True or verified.get("checkpoint_is_current") is not True:
            raise RecoveryAuditIntegrityError("External checkpoint must match the current local audit head.")
        with self._lock:
            if self._degraded:
                raise RecoveryAuditIntegrityError("Anchor restoration requires a fresh process after a persistence failure.")
            history = self._read_history_locked()
            if history and checkpoint["sequence"] < history[-1]["checkpoint"]["sequence"]:
                raise RecoveryAuditIntegrityError("External checkpoint is older than the retained rotation-history tail.")
            try:
                self._read_locked()
            except RecoveryAuditIntegrityError:
                pass
            else:
                raise RecoveryAuditIntegrityError("Anchor restoration is only available when the active anchor is unavailable.")
            active = self._active_fingerprint()
        preview_material = {
            "checkpoint_id": checkpoint["checkpoint_id"],
            "active_exists": active["exists"],
            "active_sha256": active["sha256"],
            "active_size": active["size_bytes"],
        }
        preview_id = hashlib.sha256(_canonical(preview_material)).hexdigest()
        return {"preview_id": preview_id, "checkpoint_sequence": checkpoint["sequence"],
                "checkpoint_head": checkpoint["head"], "active_anchor_exists": active["exists"],
                "active_anchor_sha256": active["sha256"], "active_anchor_size_bytes": active["size_bytes"],
                "evidence_required": active["exists"], "restart_required": True, "replayed": False}

    def restore(self, checkpoint: dict, preview_id: str, audit_store: "RecoveryAuditStore",
                confirmed: bool = False) -> dict:
        if confirmed is not True or not isinstance(preview_id, str) or not re.fullmatch(r"[0-9a-f]{64}", preview_id):
            raise ValueError("Exact anchor restore confirmation and preview identifier are required.")
        with self._lock:
            preview = self.preview_restore(checkpoint, audit_store)
            if not hmac.compare_digest(preview["preview_id"], preview_id):
                raise RecoveryAuditIntegrityError("Anchor restore preview is stale.")
            active = self._active_fingerprint()
            evidence = {"status": "not_present"}
            if active["exists"]:
                evidence = preserve_unavailable_anchor_evidence(self.path, evidence_key=preview_id)
                if evidence.get("status") != "preserved":
                    raise OSError("Active anchor evidence could not be durably preserved.")
            # Preserve the externally verified checkpoint in rotation history
            # before installing it as the active anchor.
            self._append_history_locked(checkpoint)
            current = self._active_fingerprint()
            if (current["exists"] != active["exists"] or current["sha256"] != active["sha256"]
                    or current["size_bytes"] != active["size_bytes"]):
                raise RecoveryAuditIntegrityError("Active anchor changed after evidence preservation.")
            document = {"schema_version": 1, "checkpoint": dict(checkpoint),
                        "pinned_at": datetime.now(timezone.utc).isoformat()}
            encoded = _canonical(document) + b"\n"
            if len(encoded) > 8192:
                raise ValueError("Recovery checkpoint anchor exceeds its size limit.")
            temp_name = None
            parent_fd = None
            try:
                self.path.parent.mkdir(parents=True, exist_ok=True)
                parent_before = self.path.parent.lstat()
                if stat.S_ISLNK(parent_before.st_mode) or not stat.S_ISDIR(parent_before.st_mode):
                    raise OSError("Recovery anchor parent directory is unsafe.")
                parent_fd = os.open(self.path.parent, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0))
                parent_opened = os.fstat(parent_fd)
                if (parent_opened.st_dev, parent_opened.st_ino) != (parent_before.st_dev, parent_before.st_ino):
                    raise OSError("Recovery anchor parent changed while opening.")
                temp_name = self.path.name + "." + os.urandom(8).hex() + ".restore.tmp"
                fd = os.open(temp_name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0), 0o600, dir_fd=parent_fd)
                try:
                    view = memoryview(encoded)
                    while view:
                        written = os.write(fd, view)
                        if written <= 0:
                            raise OSError("Anchor restore write was incomplete.")
                        view = view[written:]
                    os.fsync(fd)
                finally:
                    os.close(fd)
                latest = self._active_fingerprint()
                if (latest["exists"] != active["exists"] or latest["sha256"] != active["sha256"]
                        or latest["size_bytes"] != active["size_bytes"]):
                    raise RecoveryAuditIntegrityError("Active anchor changed immediately before replacement.")
                parent_latest = self.path.parent.lstat()
                if (stat.S_ISLNK(parent_latest.st_mode) or
                        (parent_latest.st_dev, parent_latest.st_ino) != (parent_opened.st_dev, parent_opened.st_ino)):
                    raise OSError("Recovery anchor parent path changed before replacement.")
                os.replace(temp_name, self.path.name, src_dir_fd=parent_fd, dst_dir_fd=parent_fd)
                temp_name = None
                parent_after = self.path.parent.lstat()
                if (stat.S_ISLNK(parent_after.st_mode) or
                        (parent_after.st_dev, parent_after.st_ino) != (parent_opened.st_dev, parent_opened.st_ino)):
                    raise OSError("Recovery anchor parent path changed during replacement.")
                os.fsync(parent_fd)
            except OSError:
                self._degraded = True
                raise
            finally:
                if temp_name is not None and parent_fd is not None:
                    try:
                        os.unlink(temp_name, dir_fd=parent_fd)
                    except FileNotFoundError:
                        pass
                    except OSError:
                        self._degraded = True
                if parent_fd is not None:
                    os.close(parent_fd)
            return {"restored": True, "anchor": self.snapshot(), "evidence": evidence,
                    "restart_required": True, "replayed": False}

    def _history_fingerprint_locked(self) -> dict:
        try:
            info = self.history_path.lstat()
        except FileNotFoundError:
            return {"exists": False, "sha256": None, "size_bytes": 0}
        if (stat.S_ISLNK(info.st_mode) or not stat.S_ISREG(info.st_mode)
                or info.st_nlink != 1 or stat.S_IMODE(info.st_mode) & 0o077
                or (os.name == "posix" and info.st_uid != os.geteuid())
                or info.st_size > 2 * 1024 * 1024):
            raise RecoveryAuditIntegrityError("Recovery checkpoint history file is unsafe.")
        fd = os.open(self.history_path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
        try:
            opened = os.fstat(fd)
            if (opened.st_dev, opened.st_ino, opened.st_size, opened.st_mtime_ns, opened.st_ctime_ns) != (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns):
                raise RecoveryAuditIntegrityError("Recovery checkpoint history changed before recovery.")
            chunks = []
            while True:
                chunk = os.read(fd, 65536)
                if not chunk:
                    break
                chunks.append(chunk)
            payload = b"".join(chunks)
            after = os.fstat(fd)
            if len(payload) != opened.st_size or (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns) != (opened.st_dev, opened.st_ino, opened.st_size, opened.st_mtime_ns, opened.st_ctime_ns):
                raise RecoveryAuditIntegrityError("Recovery checkpoint history changed during recovery.")
        finally:
            os.close(fd)
        return {"exists": True, "sha256": hashlib.sha256(payload).hexdigest(),
                "size_bytes": len(payload), "device": info.st_dev, "inode": info.st_ino}

    def preview_interrupted_rotation(self, audit_store: "RecoveryAuditStore") -> dict:
        """Create a deterministic, file-state-bound preview for a prepared rotation."""
        with self._lock:
            if self._degraded:
                raise RecoveryAuditIntegrityError("Checkpoint anchor storage is degraded.")
            records = self._read_history_locked()
            if not records:
                raise RecoveryAuditIntegrityError("There is no retained checkpoint history to recover.")
            anchor = self._read_locked()
            active = self._active_fingerprint()
            history_fp = self._history_fingerprint_locked()
        reconciliation = self.inspect_history(audit_store)
        if reconciliation.get("status") not in {"prepared_rotation_pending_anchor_replace", "prepared_rotation_anchor_missing"}:
            raise RecoveryAuditIntegrityError("Only a verified interrupted checkpoint rotation can be recovered.")
        tail = records[-1]["checkpoint"]
        verification = audit_store.verify_checkpoint(tail)
        if verification.get("matched") is not True or verification.get("checkpoint_is_current") is not True:
            raise RecoveryAuditIntegrityError("History tail is not the current verified audit-chain head.")
        if anchor is not None:
            current = anchor["checkpoint"]
            if current["sequence"] >= tail["sequence"]:
                raise RecoveryAuditIntegrityError("Active anchor is not older than the prepared history tail.")
        material = {
            "operation": "complete_prepared_checkpoint_rotation",
            "active": {key: active.get(key) for key in ("exists", "sha256", "size_bytes", "device", "inode", "mtime_ns", "ctime_ns")},
            "history": history_fp,
            "history_head": records[-1]["hash"],
            "history_entry_sequence": records[-1]["sequence"],
            "checkpoint_id": tail["checkpoint_id"],
            "audit_sequence": verification.get("current_sequence"),
            "audit_head": verification.get("current_head"),
        }
        preview_id = hashlib.sha256(_canonical(material)).hexdigest()
        return {
            "preview_id": preview_id, "status": reconciliation["status"],
            "checkpoint_sequence": tail["sequence"], "checkpoint_id": tail["checkpoint_id"],
            "history_entry_sequence": records[-1]["sequence"], "history_head": records[-1]["hash"],
            "active_anchor_exists": active["exists"], "active_anchor_sha256": active["sha256"],
            "evidence_preservation_required": active["exists"],
            "proposed_action": "preserve_existing_anchor_evidence_then_install_verified_history_tail",
            "confirmation": "RECOVER_PREPARED_CHECKPOINT_ROTATION",
            "restart_required": True, "replayed": False, "mutation_performed": False,
        }

    def recover_interrupted_rotation(self, preview_id: str, audit_store: "RecoveryAuditStore",
                                     confirmed: bool = False) -> dict:
        if confirmed is not True or not isinstance(preview_id, str) or not re.fullmatch(r"[0-9a-f]{64}", preview_id):
            raise ValueError("Exact recovery confirmation and preview identifier are required.")
        with self._lock:
            preview = self.preview_interrupted_rotation(audit_store)
            if not hmac.compare_digest(preview["preview_id"], preview_id):
                raise RecoveryAuditIntegrityError("Prepared-rotation recovery preview is stale.")
            records = self._read_history_locked()
            checkpoint = dict(records[-1]["checkpoint"])
            active = self._active_fingerprint()
            evidence = {"status": "not_present"}
            if active["exists"]:
                evidence = preserve_unavailable_anchor_evidence(self.path, evidence_key=preview_id)
                if evidence.get("status") != "preserved":
                    raise OSError("Original checkpoint anchor evidence could not be preserved.")
            latest = self._active_fingerprint()
            identity_keys = ("exists", "sha256", "size_bytes", "device", "inode", "mtime_ns", "ctime_ns")
            if tuple(latest.get(key) for key in identity_keys) != tuple(active.get(key) for key in identity_keys):
                raise RecoveryAuditIntegrityError("Active checkpoint anchor changed during evidence preservation.")
            # Recheck the audit head after evidence preservation and immediately before replacement.
            verified = audit_store.verify_checkpoint(checkpoint)
            if verified.get("matched") is not True or verified.get("checkpoint_is_current") is not True:
                raise RecoveryAuditIntegrityError("Prepared checkpoint ceased to match the current audit head.")
            document = {"schema_version": 1, "checkpoint": checkpoint,
                        "pinned_at": datetime.now(timezone.utc).isoformat()}
            encoded = _canonical(document) + b"\n"
            temp = None
            try:
                self.path.parent.mkdir(parents=True, exist_ok=True)
                parent_info = self.path.parent.lstat()
                if stat.S_ISLNK(parent_info.st_mode) or not stat.S_ISDIR(parent_info.st_mode):
                    raise OSError("Checkpoint anchor parent is unsafe.")
                temp = self.path.with_name(self.path.name + "." + os.urandom(8).hex() + ".recover.tmp")
                fd = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0), 0o600)
                try:
                    view = memoryview(encoded)
                    while view:
                        written = os.write(fd, view)
                        if written <= 0:
                            raise OSError("Checkpoint anchor recovery write was incomplete.")
                        view = view[written:]
                    os.fsync(fd)
                finally:
                    os.close(fd)
                final_state = self._active_fingerprint()
                if tuple(final_state.get(key) for key in identity_keys) != tuple(active.get(key) for key in identity_keys):
                    raise RecoveryAuditIntegrityError("Checkpoint anchor changed immediately before recovery replacement.")
                os.replace(temp, self.path)
                temp = None
                directory_fd = os.open(self.path.parent, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0))
                try:
                    os.fsync(directory_fd)
                finally:
                    os.close(directory_fd)
                installed = self._read_locked()
                if installed is None or installed["checkpoint"]["checkpoint_id"] != checkpoint["checkpoint_id"]:
                    raise OSError("Recovered checkpoint anchor failed read-back verification.")
            except OSError:
                self._degraded = True
                raise
            finally:
                if temp is not None:
                    try:
                        temp.unlink()
                    except FileNotFoundError:
                        pass
                    except OSError:
                        self._degraded = True
            return {"recovered": True, "anchor": self.snapshot(), "evidence": evidence,
                    "history_preserved": True, "restart_required": True, "replayed": False}

    def snapshot(self) -> dict:
        with self._lock:
            if self._degraded:
                return {"status": "degraded", "sequence": None, "head": None,
                        "checkpoint_id": None, "pinned_at": None}
            try:
                document = self._read_locked()
            except RecoveryAuditIntegrityError:
                return {"status": "unavailable", "sequence": None, "head": None,
                        "checkpoint_id": None, "pinned_at": None}
        return {
            "status": "pinned" if document else "not_pinned",
            "sequence": document["checkpoint"]["sequence"] if document else None,
            "head": document["checkpoint"]["head"] if document else None,
            "checkpoint_id": document["checkpoint"]["checkpoint_id"] if document else None,
            "pinned_at": document["pinned_at"] if document else None,
        }

    def verify(self, audit_store: "RecoveryAuditStore") -> dict:
        with self._lock:
            if self._degraded:
                return {"status": "unavailable", "matched": False, "sequence": None}
            try:
                document = self._read_locked()
            except RecoveryAuditIntegrityError:
                return {"status": "unavailable", "matched": False, "sequence": None}
        if document is None:
            return {"status": "not_pinned", "matched": True, "sequence": None}
        result = audit_store.verify_checkpoint(document["checkpoint"])
        current = result.get("checkpoint_is_current") is True
        return {
            "status": ("mismatch" if not result["matched"] else
                       "verified" if current else "stale"),
            "matched": result["matched"],
            "checkpoint_is_current": current,
            "sequence": document["checkpoint"]["sequence"],
            "current_sequence": result["current_sequence"],
            "records_since_checkpoint": max(0, result["current_sequence"] - document["checkpoint"]["sequence"]),
            "checkpoint_id": document["checkpoint"]["checkpoint_id"],
        }

    def pin(self, checkpoint: dict, audit_store: "RecoveryAuditStore") -> dict:
        verified = audit_store.verify_checkpoint(checkpoint)
        if verified["matched"] is not True:
            raise RecoveryAuditIntegrityError("Checkpoint does not match the active recovery audit chain.")
        if verified.get("checkpoint_is_current") is not True:
            raise RecoveryAuditIntegrityError(
                "Only a checkpoint matching the current recovery audit head can be newly pinned or rotated."
            )
        with self._lock:
            history = self._read_history_locked()
            if history and checkpoint["sequence"] < history[-1]["checkpoint"]["sequence"]:
                raise RecoveryAuditIntegrityError("Checkpoint cannot move behind the retained rotation-history tail.")
            current = self._read_locked()
            sequence = checkpoint["sequence"]
            if current is not None:
                previous = current["checkpoint"]
                if sequence < previous["sequence"]:
                    raise RecoveryAuditIntegrityError("A checkpoint anchor cannot move backwards.")
                if sequence == previous["sequence"]:
                    if checkpoint["head"] != previous["head"]:
                        raise RecoveryAuditIntegrityError("A checkpoint anchor cannot fork at the same sequence.")
                    return self.snapshot()
            # Preserve the new checkpoint in the append-only history before
            # replacing the single-current-anchor document.
            self._append_history_locked(checkpoint)
            document = {
                "schema_version": 1,
                "checkpoint": dict(checkpoint),
                "pinned_at": datetime.now(timezone.utc).isoformat(),
            }
            encoded = _canonical(document) + b"\n"
            if len(encoded) > 8192:
                raise ValueError("Recovery checkpoint anchor exceeds its size limit.")
            temp = None
            try:
                self.path.parent.mkdir(parents=True, exist_ok=True)
                parent_info = self.path.parent.lstat()
                if stat.S_ISLNK(parent_info.st_mode) or not stat.S_ISDIR(parent_info.st_mode):
                    raise OSError("Recovery checkpoint anchor parent is unsafe.")
                candidate_temp = self.path.with_name(self.path.name + "." + os.urandom(8).hex() + ".tmp")
                fd = os.open(candidate_temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0), 0o600)
                temp = candidate_temp
                try:
                    view = memoryview(encoded)
                    while view:
                        written = os.write(fd, view)
                        if written <= 0:
                            raise OSError("Recovery checkpoint anchor write was incomplete.")
                        view = view[written:]
                    os.fsync(fd)
                finally:
                    os.close(fd)
                os.replace(temp, self.path)
                temp = None
                directory_fd = os.open(self.path.parent, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0))
                try:
                    if not stat.S_ISDIR(os.fstat(directory_fd).st_mode):
                        raise OSError("Recovery checkpoint anchor parent is unsafe.")
                    os.fsync(directory_fd)
                finally:
                    os.close(directory_fd)
            except OSError:
                self._degraded = True
                raise
            finally:
                if temp is not None:
                    try:
                        temp.unlink()
                    except FileNotFoundError:
                        pass
                    except OSError:
                        self._degraded = True
            return self.snapshot()




def _validate_recovery_archive(archive: dict) -> dict:
    if not isinstance(archive, dict) or set(archive) != {
        "schema_version", "exported_at", "record_count", "head", "records", "archive_sha256"
    }:
        raise ValueError("Recovery audit archive schema is invalid.")
    if len(_canonical(archive)) > MAX_BYTES:
        raise ValueError("Recovery audit archive exceeds its size limit.")
    if type(archive["schema_version"]) is not int or archive["schema_version"] != 1:
        raise ValueError("Recovery audit archive version is unsupported.")
    _parse_anchor_timestamp(archive["exported_at"])
    records = archive["records"]
    if not isinstance(records, list) or len(records) > MAX_RECORDS or type(archive["record_count"]) is not int or archive["record_count"] != len(records):
        raise ValueError("Recovery audit archive record count is invalid.")
    if not isinstance(archive["head"], str) or not re.fullmatch(r"[0-9a-f]{64}", archive["head"]):
        raise ValueError("Recovery audit archive head is invalid.")
    previous = GENESIS
    normalized = []
    for sequence, entry in enumerate(records, 1):
        if not isinstance(entry, dict) or set(entry) != {"sequence", "previous_hash", "timestamp", "event", "metadata", "hash"}:
            raise ValueError("Recovery audit archive record schema is invalid.")
        if type(entry["sequence"]) is not int or entry["sequence"] != sequence or entry["previous_hash"] != previous:
            raise ValueError("Recovery audit archive sequence is discontinuous.")
        _parse_anchor_timestamp(entry["timestamp"])
        if not isinstance(entry["event"], str) or not re.fullmatch(r"native_action_invocation_[a-z0-9_]{1,48}", entry["event"]):
            raise ValueError("Recovery audit archive event is invalid.")
        metadata = RecoveryAuditStore._safe_metadata(entry["metadata"])
        unsigned_record = {key: entry[key] for key in ("sequence", "previous_hash", "timestamp", "event", "metadata")}
        digest = hashlib.sha256(_canonical(unsigned_record)).hexdigest()
        if entry["hash"] != digest or metadata != entry["metadata"]:
            raise RecoveryAuditIntegrityError(f"Recovery audit archive integrity failed at record {sequence}.")
        previous = digest
        normalized.append(entry)
    if previous != archive["head"]:
        raise RecoveryAuditIntegrityError("Recovery audit archive head does not match its records.")
    unsigned = {key: archive[key] for key in ("schema_version", "exported_at", "record_count", "head", "records")}
    expected = hashlib.sha256(_canonical(unsigned)).hexdigest()
    if not isinstance(archive["archive_sha256"], str) or not hmac.compare_digest(expected, archive["archive_sha256"]):
        raise RecoveryAuditIntegrityError("Recovery audit archive fingerprint does not match its contents.")
    return {"records": normalized, "head": previous, "record_count": len(normalized),
            "archive_sha256": expected}


def preserve_unavailable_audit_evidence(path: str | Path) -> dict:
    """Preserve the exact bounded active audit bytes without following or modifying the source."""
    source = Path(path)
    directory = source.parent / "recovery-audit-chain-recovery"
    name = None
    try:
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        directory_fd = os.open(directory, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0))
        try:
            dstat = os.fstat(directory_fd)
            if not stat.S_ISDIR(dstat.st_mode) or stat.S_IMODE(dstat.st_mode) & 0o077:
                raise PermissionError("Audit evidence directory is unsafe.")
            source_fd = os.open(source, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
            try:
                before = os.fstat(source_fd)
                if not stat.S_ISREG(before.st_mode) or before.st_size > MAX_BYTES or stat.S_IMODE(before.st_mode) & 0o077:
                    raise ValueError("Active audit source is unsafe or oversized.")
                chunks, remaining = [], MAX_BYTES + 1
                while remaining:
                    part = os.read(source_fd, min(65536, remaining))
                    if not part:
                        break
                    chunks.append(part)
                    remaining -= len(part)
                after = os.fstat(source_fd)
                identity = lambda x: (x.st_dev, x.st_ino, x.st_size, x.st_mtime_ns, x.st_ctime_ns, stat.S_IMODE(x.st_mode))
                payload = b"".join(chunks)
                if identity(before) != identity(after) or len(payload) != before.st_size or len(payload) > MAX_BYTES:
                    raise OSError("Active audit changed during evidence preservation.")
            finally:
                os.close(source_fd)
            name = "recovery-audit-chain-" + os.urandom(8).hex() + ".evidence"
            fd = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0), 0o600, dir_fd=directory_fd)
            try:
                view = memoryview(payload)
                while view:
                    n = os.write(fd, view)
                    if n <= 0:
                        raise OSError("Audit evidence write was incomplete.")
                    view = view[n:]
                os.fsync(fd)
            finally:
                os.close(fd)
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
        return {"status": "preserved", "filename": name, "size_bytes": len(payload),
                "sha256": hashlib.sha256(payload).hexdigest(), "source_unchanged": True}
    except FileNotFoundError:
        return {"status": "not_present", "source_unchanged": True}
    except Exception as exc:
        if name:
            try:
                (directory / name).unlink()
            except OSError:
                pass
        return {"status": "not_preserved", "category": "source_unsafe" if isinstance(exc, (ValueError, PermissionError)) else "preservation_failed",
                "source_unchanged": True}


class RecoveryAuditArchiveRecovery:
    """Preview-bound restoration of a complete chain proven by the independent anchor."""

    def __init__(self, path: str | Path, anchor: RecoveryAuditAnchorStore):
        self.path = Path(path)
        self.anchor = anchor
        self._lock = threading.RLock()
        self._restart_required = False
        self._degraded = False

    def _active_fingerprint(self) -> dict:
        try:
            before = self.path.lstat()
        except FileNotFoundError:
            return {"exists": False, "sha256": None, "size_bytes": 0}
        if stat.S_ISLNK(before.st_mode) or not stat.S_ISREG(before.st_mode) or before.st_size > MAX_BYTES or stat.S_IMODE(before.st_mode) & 0o077:
            raise RecoveryAuditIntegrityError("Active recovery audit path is unsafe.")
        fd = os.open(self.path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
        try:
            opened = os.fstat(fd)
            if (opened.st_dev, opened.st_ino, opened.st_size, opened.st_mtime_ns, opened.st_ctime_ns) != (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns):
                raise RecoveryAuditIntegrityError("Active recovery audit changed before inspection.")
            chunks, remaining = [], MAX_BYTES + 1
            while remaining:
                part = os.read(fd, min(65536, remaining))
                if not part:
                    break
                chunks.append(part)
                remaining -= len(part)
            payload = b"".join(chunks)
            after = os.fstat(fd)
            if len(payload) != opened.st_size or len(payload) > MAX_BYTES or (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns) != (opened.st_dev, opened.st_ino, opened.st_size, opened.st_mtime_ns, opened.st_ctime_ns):
                raise RecoveryAuditIntegrityError("Active recovery audit changed during inspection.")
        finally:
            os.close(fd)
        return {"exists": True, "sha256": hashlib.sha256(payload).hexdigest(), "size_bytes": len(payload)}

    def preview_restore(self, archive: dict, external_checkpoint: dict) -> dict:
        validated = _validate_recovery_archive(archive)
        with self.anchor._lock:
            anchor_document = self.anchor._read_locked()
        if anchor_document is None:
            raise RecoveryAuditIntegrityError("A separately pinned trusted checkpoint is required.")
        trusted = anchor_document["checkpoint"]
        if not isinstance(external_checkpoint, dict) or external_checkpoint != trusted:
            raise RecoveryAuditIntegrityError("External checkpoint does not match the independently pinned trust anchor.")
        sequence = trusted["sequence"]
        observed = GENESIS if sequence == 0 else (
            validated["records"][sequence - 1]["hash"] if sequence <= validated["record_count"] else None
        )
        if observed != trusted["head"] or validated["record_count"] != sequence or validated["head"] != trusted["head"]:
            raise RecoveryAuditIntegrityError("Candidate archive must end exactly at the independently trusted checkpoint; unanchored tail records are not restored.")
        active = self._active_fingerprint()
        try:
            active_store = RecoveryAuditStore(self.path)
            active_store.snapshot(limit=1)
        except RecoveryAuditIntegrityError:
            pass
        else:
            active_verification = active_store.verify_checkpoint(trusted)
            if active_verification.get("matched") is True:
                raise RecoveryAuditIntegrityError("Active audit chain already contains the trusted checkpoint; replacing it is not permitted by this recovery workflow.")
        material = {"archive_sha256": validated["archive_sha256"], "trusted_checkpoint_id": trusted["checkpoint_id"],
                    "active_exists": active["exists"], "active_sha256": active["sha256"], "active_size": active["size_bytes"]}
        preview_id = hashlib.sha256(_canonical(material)).hexdigest()
        return {"preview_id": preview_id, "archive_sha256": validated["archive_sha256"],
                "record_count": validated["record_count"], "head": validated["head"],
                "trusted_sequence": sequence, "trusted_head": trusted["head"],
                "active_audit_exists": active["exists"], "active_audit_sha256": active["sha256"],
                "active_audit_size_bytes": active["size_bytes"], "evidence_required": active["exists"],
                "restart_required": True, "replayed": False}

    def restore(self, archive: dict, external_checkpoint: dict, preview_id: str, confirmed: bool = False) -> dict:
        if confirmed is not True or not isinstance(preview_id, str) or not re.fullmatch(r"[0-9a-f]{64}", preview_id):
            raise ValueError("Exact recovery audit restore confirmation and preview identifier are required.")
        with self._lock, self.anchor._lock:
            if self._degraded or self._restart_required:
                raise RecoveryAuditIntegrityError("Audit restore requires a fresh process.")
            preview = self.preview_restore(archive, external_checkpoint)
            if not hmac.compare_digest(preview["preview_id"], preview_id):
                raise RecoveryAuditIntegrityError("Recovery audit restore preview is stale.")
            active = self._active_fingerprint()
            evidence = preserve_unavailable_audit_evidence(self.path) if active["exists"] else {"status": "not_present"}
            if active["exists"] and evidence.get("status") != "preserved":
                raise OSError("Active audit evidence could not be durably preserved.")
            latest = self._active_fingerprint()
            if (latest["exists"], latest["sha256"], latest["size_bytes"]) != (active["exists"], active["sha256"], active["size_bytes"]):
                raise RecoveryAuditIntegrityError("Active audit changed after evidence preservation.")
            validated = _validate_recovery_archive(archive)
            payload = b"".join(_canonical(record) + b"\n" for record in validated["records"])
            if len(payload) > MAX_BYTES:
                raise ValueError("Restored recovery audit exceeds its storage limit.")
            parent_fd = None
            temp_name = None
            try:
                self.path.parent.mkdir(parents=True, exist_ok=True)
                parent_before = self.path.parent.lstat()
                if stat.S_ISLNK(parent_before.st_mode) or not stat.S_ISDIR(parent_before.st_mode):
                    raise OSError("Recovery audit parent directory is unsafe.")
                parent_fd = os.open(self.path.parent, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0))
                parent_opened = os.fstat(parent_fd)
                if (parent_opened.st_dev, parent_opened.st_ino) != (parent_before.st_dev, parent_before.st_ino):
                    raise OSError("Recovery audit parent changed while opening.")
                temp_name = self.path.name + "." + os.urandom(8).hex() + ".restore.tmp"
                fd = os.open(temp_name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0), 0o600, dir_fd=parent_fd)
                try:
                    view = memoryview(payload)
                    while view:
                        n = os.write(fd, view)
                        if n <= 0:
                            raise OSError("Recovery audit restore write was incomplete.")
                        view = view[n:]
                    os.fsync(fd)
                finally:
                    os.close(fd)
                latest = self._active_fingerprint()
                if (latest["exists"], latest["sha256"], latest["size_bytes"]) != (active["exists"], active["sha256"], active["size_bytes"]):
                    raise RecoveryAuditIntegrityError("Active audit changed immediately before replacement.")
                parent_latest = self.path.parent.lstat()
                if stat.S_ISLNK(parent_latest.st_mode) or (parent_latest.st_dev, parent_latest.st_ino) != (parent_opened.st_dev, parent_opened.st_ino):
                    raise OSError("Recovery audit parent changed before replacement.")
                os.replace(temp_name, self.path.name, src_dir_fd=parent_fd, dst_dir_fd=parent_fd)
                temp_name = None
                parent_after = self.path.parent.lstat()
                if stat.S_ISLNK(parent_after.st_mode) or (parent_after.st_dev, parent_after.st_ino) != (parent_opened.st_dev, parent_opened.st_ino):
                    raise OSError("Recovery audit parent changed during replacement.")
                os.fsync(parent_fd)
            except OSError:
                self._degraded = True
                raise
            finally:
                if temp_name is not None and parent_fd is not None:
                    try:
                        os.unlink(temp_name, dir_fd=parent_fd)
                    except OSError:
                        self._degraded = True
                if parent_fd is not None:
                    os.close(parent_fd)
            self._restart_required = True
            return {"restored": True, "record_count": validated["record_count"], "head": validated["head"],
                    "evidence": evidence, "restart_required": True, "replayed": False}


def preserve_unavailable_anchor_evidence(path: str | Path, evidence_key: str | None = None) -> dict:
    """Preserve a bounded damaged anchor; an evidence key makes retries idempotent."""
    source = Path(path)
    directory = source.parent / "recovery-audit-anchor-recovery"
    temporary_name = None
    try:
        if evidence_key is not None and (not isinstance(evidence_key, str) or not re.fullmatch(r"[0-9a-f]{64}", evidence_key)):
            raise ValueError("Anchor evidence idempotency key is invalid.")
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        directory_fd = os.open(directory, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0))
        try:
            directory_info = os.fstat(directory_fd)
            if (not stat.S_ISDIR(directory_info.st_mode)
                    or (os.name == "posix" and (directory_info.st_uid != os.geteuid() or stat.S_IMODE(directory_info.st_mode) & 0o077))):
                raise PermissionError("Anchor evidence directory ownership or permissions are unsafe.")
            source_fd = os.open(source, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
            try:
                before = os.fstat(source_fd)
                if (not stat.S_ISREG(before.st_mode) or before.st_size > 8192 or before.st_nlink != 1
                        or (os.name == "posix" and (before.st_uid != os.geteuid() or stat.S_IMODE(before.st_mode) & 0o077))):
                    raise ValueError("Anchor source is not a private, owned, bounded regular file.")
                chunks = []
                remaining = 8193
                while remaining:
                    chunk = os.read(source_fd, min(4096, remaining))
                    if not chunk:
                        break
                    chunks.append(chunk)
                    remaining -= len(chunk)
                after = os.fstat(source_fd)
                identity = lambda item: (item.st_dev, item.st_ino, item.st_size, item.st_mtime_ns, item.st_ctime_ns, stat.S_IMODE(item.st_mode))
                if identity(before) != identity(after):
                    raise OSError("Anchor source changed during preservation.")
                payload = b"".join(chunks)
                if len(payload) != before.st_size or len(payload) > 8192:
                    raise ValueError("Anchor source size is invalid.")
            finally:
                os.close(source_fd)

            digest = hashlib.sha256(payload).hexdigest()
            if evidence_key is None:
                name = ("recovery-audit-anchor-" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")
                        + "-" + os.urandom(8).hex() + ".evidence")
            else:
                name = "recovery-audit-anchor-" + evidence_key + "-" + digest + ".evidence"

            def verify_existing() -> bool:
                try:
                    existing_fd = os.open(name, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0), dir_fd=directory_fd)
                except FileNotFoundError:
                    return False
                try:
                    info = os.fstat(existing_fd)
                    if (not stat.S_ISREG(info.st_mode) or info.st_nlink not in (1, 2) or info.st_size != len(payload)
                            or (os.name == "posix" and (info.st_uid != os.geteuid() or stat.S_IMODE(info.st_mode) & 0o077))):
                        raise OSError("Existing recovery evidence has unsafe metadata.")
                    existing_chunks = []
                    while True:
                        chunk = os.read(existing_fd, 4096)
                        if not chunk:
                            break
                        existing_chunks.append(chunk)
                    existing_payload = b"".join(existing_chunks)
                    after_info = os.fstat(existing_fd)
                    if (len(existing_payload) != info.st_size or hashlib.sha256(existing_payload).hexdigest() != digest
                            or existing_payload != payload
                            or (after_info.st_dev, after_info.st_ino, after_info.st_size, after_info.st_mtime_ns, after_info.st_ctime_ns)
                            != (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)):
                        raise OSError("Existing recovery evidence does not match the source anchor.")
                    if info.st_nlink == 2:
                        matching_temps = []
                        for candidate in os.listdir(directory_fd):
                            if not candidate.startswith(".anchor-evidence-") or not candidate.endswith(".tmp"):
                                continue
                            try:
                                temp_info = os.stat(candidate, dir_fd=directory_fd, follow_symlinks=False)
                            except FileNotFoundError:
                                continue
                            if (temp_info.st_dev, temp_info.st_ino) == (info.st_dev, info.st_ino):
                                matching_temps.append(candidate)
                        if len(matching_temps) != 1:
                            raise OSError("Evidence has an unexplained additional hard link.")
                        os.unlink(matching_temps[0], dir_fd=directory_fd)
                        os.fsync(directory_fd)
                    elif info.st_nlink != 1:
                        raise OSError("Evidence hard-link count is invalid.")
                    return True
                finally:
                    os.close(existing_fd)

            if verify_existing():
                return {"status": "preserved", "filename": name, "size_bytes": len(payload),
                        "sha256": digest, "source_unchanged": True, "already_preserved": True}

            temporary_name = ".anchor-evidence-" + os.urandom(12).hex() + ".tmp"
            temp_fd = os.open(temporary_name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0), 0o600, dir_fd=directory_fd)
            try:
                view = memoryview(payload)
                while view:
                    written = os.write(temp_fd, view)
                    if written <= 0:
                        raise OSError("Anchor evidence copy was incomplete.")
                    view = view[written:]
                os.fsync(temp_fd)
            finally:
                os.close(temp_fd)
            # Hard-link publication is atomic and refuses to replace an existing evidence record.
            try:
                os.link(temporary_name, name, src_dir_fd=directory_fd, dst_dir_fd=directory_fd, follow_symlinks=False)
            except FileExistsError:
                if not verify_existing():
                    raise OSError("Evidence destination appeared but could not be verified.")
            os.fsync(directory_fd)
            os.unlink(temporary_name, dir_fd=directory_fd)
            temporary_name = None
            os.fsync(directory_fd)
            return {"status": "preserved", "filename": name, "size_bytes": len(payload),
                    "sha256": digest, "source_unchanged": True, "already_preserved": False}
        finally:
            if temporary_name is not None:
                try:
                    os.unlink(temporary_name, dir_fd=directory_fd)
                except OSError:
                    pass
            os.close(directory_fd)
    except FileNotFoundError:
        return {"status": "not_present", "source_unchanged": True}
    except Exception as exc:
        category = "source_unsafe" if isinstance(exc, (ValueError, PermissionError)) or (isinstance(exc, OSError) and exc.errno == errno.ELOOP) else "preservation_failed"
        return {"status": "not_preserved", "category": category, "source_unchanged": True}



def _parse_anchor_timestamp(value: str) -> datetime:
    if not isinstance(value, str) or not 1 <= len(value) <= 64:
        raise ValueError("Invalid checkpoint anchor timestamp.")
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("Checkpoint anchor timestamp must include a timezone.")
    return parsed


class RecoveryAuditStore:
    """Append-only, independently stored hash chain; never silently repairs a damaged tail."""

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.lock_path = self.path.with_name(self.path.name + ".lock")
        self._lock = threading.RLock()
        self._degraded_reason: str | None = None
        self._restore_restart_required = False

    @contextmanager
    def _guard(self):
        """Serialize audit-chain reads and appends across threads and processes."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._lock:
            fd = os.open(
                self.lock_path,
                os.O_RDWR | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0),
                0o600,
            )
            locked = False
            try:
                info = os.fstat(fd)
                if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                    raise OSError("Recovery audit lock is unsafe.")
                if os.name == "posix":
                    if info.st_uid != os.geteuid() or stat.S_IMODE(info.st_mode) & 0o077:
                        raise OSError("Recovery audit lock ownership or permissions are unsafe.")
                    import fcntl
                    fcntl.flock(fd, fcntl.LOCK_EX)
                    locked = True
                else:
                    import msvcrt
                    if info.st_size == 0:
                        os.write(fd, b"0")
                        os.fsync(fd)
                    os.lseek(fd, 0, os.SEEK_SET)
                    msvcrt.locking(fd, msvcrt.LK_LOCK, 1)
                    locked = True
                yield
            finally:
                try:
                    if locked:
                        if os.name == "posix":
                            import fcntl
                            fcntl.flock(fd, fcntl.LOCK_UN)
                        else:
                            import msvcrt
                            os.lseek(fd, 0, os.SEEK_SET)
                            msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
                finally:
                    os.close(fd)

    @staticmethod
    def _safe_metadata(metadata: dict | None) -> dict:
        if metadata is None:
            metadata = {}
        if not isinstance(metadata, dict) or len(metadata) > 12:
            raise ValueError("Recovery audit metadata is invalid.")
        allowed = {"filename", "sha256", "preview_id", "active_sha256", "backup_filename",
                   "backup_sha256", "candidate_filename", "candidate_sha256", "outcome",
                   "error_category", "replayed"}
        if set(metadata) - allowed:
            raise ValueError("Recovery audit metadata contains unsupported fields.")
        result = {}
        for key, value in metadata.items():
            if key == "replayed":
                if value is not False:
                    raise ValueError("Recovery audit replay marker must be false.")
                result[key] = False
                continue
            if not isinstance(value, str) or not 1 <= len(value) <= 160:
                raise ValueError("Recovery audit metadata value is invalid.")
            if key.endswith("sha256") or key == "preview_id":
                if len(value) != 64 or any(ch not in "0123456789abcdef" for ch in value):
                    raise ValueError("Recovery audit digest is invalid.")
            if key.endswith("filename") and (Path(value).name != value or any(ch not in "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_.-" for ch in value)):
                raise ValueError("Recovery audit filename is invalid.")
            result[key] = value
        return result

    def _read_locked(self) -> dict:
        try:
            before = self.path.lstat()
        except FileNotFoundError:
            return {"status": "healthy", "records": [], "head": GENESIS, "next_sequence": 1, "file_identity": None}
        if stat.S_ISLNK(before.st_mode) or not stat.S_ISREG(before.st_mode):
            raise RecoveryAuditIntegrityError("Recovery audit path is not a regular file.")
        if stat.S_IMODE(before.st_mode) & 0o077:
            raise RecoveryAuditIntegrityError("Recovery audit permissions are unsafe.")
        if before.st_size > MAX_BYTES:
            raise RecoveryAuditIntegrityError("Recovery audit exceeds its size limit.")
        fd = os.open(self.path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
        try:
            opened = os.fstat(fd)
            if (opened.st_dev, opened.st_ino, opened.st_size, opened.st_mtime_ns, opened.st_ctime_ns) != (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns):
                raise RecoveryAuditIntegrityError("Recovery audit changed before reading.")
            chunks = []
            remaining = MAX_BYTES + 1
            while remaining:
                chunk = os.read(fd, min(65536, remaining))
                if not chunk:
                    break
                chunks.append(chunk)
                remaining -= len(chunk)
            payload = b"".join(chunks)
            after = os.fstat(fd)
            if len(payload) > MAX_BYTES or (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns) != (opened.st_dev, opened.st_ino, opened.st_size, opened.st_mtime_ns, opened.st_ctime_ns) or len(payload) != opened.st_size:
                raise RecoveryAuditIntegrityError("Recovery audit changed during reading.")
        finally:
            os.close(fd)
        if payload and not payload.endswith(b"\n"):
            raise RecoveryAuditIntegrityError("Recovery audit has an incomplete final record.")
        records = []
        previous = GENESIS
        lines = payload.splitlines()
        if len(lines) > MAX_RECORDS:
            raise RecoveryAuditIntegrityError("Recovery audit record limit exceeded.")
        for sequence, line in enumerate(lines, 1):
            try:
                entry = json.loads(line)
                if not isinstance(entry, dict) or set(entry) != {"sequence", "previous_hash", "timestamp", "event", "metadata", "hash"}:
                    raise ValueError
                if (not isinstance(entry["sequence"], int) or isinstance(entry["sequence"], bool)
                        or entry["sequence"] != sequence or entry["previous_hash"] != previous):
                    raise ValueError
                if not isinstance(entry["timestamp"], str) or not 1 <= len(entry["timestamp"]) <= 64:
                    raise ValueError
                if not isinstance(entry["event"], str) or not re.fullmatch(r"native_action_invocation_[a-z0-9_]{1,48}", entry["event"]):
                    raise ValueError
                metadata = self._safe_metadata(entry["metadata"])
                unsigned = {key: entry[key] for key in ("sequence", "previous_hash", "timestamp", "event", "metadata")}
                digest = hashlib.sha256(_canonical(unsigned)).hexdigest()
                if entry["hash"] != digest or metadata != entry["metadata"]:
                    raise ValueError
            except (ValueError, TypeError, KeyError, json.JSONDecodeError, RecursionError) as exc:
                raise RecoveryAuditIntegrityError(f"Recovery audit chain failed at record {sequence}.") from exc
            previous = digest
            records.append(entry)
        return {"status": "healthy", "records": records, "head": previous, "next_sequence": len(records) + 1,
                "file_identity": (opened.st_dev, opened.st_ino, opened.st_size, opened.st_mtime_ns,
                                  opened.st_ctime_ns, stat.S_IMODE(opened.st_mode))}

    def append(self, event: str, metadata: dict | None = None) -> dict:
        if not isinstance(event, str) or not event.startswith("native_action_invocation_") or len(event) > 64:
            raise ValueError("Unsupported recovery audit event.")
        safe = self._safe_metadata(metadata)
        with self._guard():
            if self._restore_restart_required:
                raise RecoveryAuditIntegrityError("Recovery audit writes require a fresh process after archive restoration.")
            if self._degraded_reason is not None:
                raise RecoveryAuditIntegrityError("Recovery audit writes are blocked after an uncertain persistence failure.")
            snapshot = self._read_locked()
            records = snapshot["records"]
            if len(records) >= MAX_RECORDS:
                raise OSError("Recovery audit capacity reached; operator intervention required.")
            record = {
                "sequence": snapshot["next_sequence"],
                "previous_hash": snapshot["head"],
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "event": event,
                "metadata": safe,
            }
            record["hash"] = hashlib.sha256(_canonical(record)).hexdigest()
            encoded = _canonical(record) + b"\n"
            identity = snapshot["file_identity"]
            current_size = identity[2] if identity is not None else 0
            if current_size + len(encoded) > MAX_BYTES:
                raise OSError("Recovery audit capacity reached; operator intervention required.")
            self.path.parent.mkdir(parents=True, exist_ok=True)
            flags = os.O_WRONLY | os.O_APPEND | getattr(os, "O_NOFOLLOW", 0)
            created = identity is None
            if created:
                fd = os.open(self.path, flags | os.O_CREAT | os.O_EXCL, 0o600)
            else:
                fd = os.open(self.path, flags)
            try:
                info = os.fstat(fd)
                if not stat.S_ISREG(info.st_mode) or stat.S_IMODE(info.st_mode) & 0o077:
                    raise RecoveryAuditIntegrityError("Recovery audit file is unsafe.")
                actual_identity = (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns,
                                   info.st_ctime_ns, stat.S_IMODE(info.st_mode))
                if (actual_identity != identity if identity is not None else info.st_size != 0):
                    raise RecoveryAuditIntegrityError("Recovery audit changed before append.")
                os.fchmod(fd, 0o600)
                view = memoryview(encoded)
                try:
                    while view:
                        written = os.write(fd, view)
                        if written <= 0:
                            raise OSError("Recovery audit append was incomplete.")
                        view = view[written:]
                    os.fsync(fd)
                    if created:
                        directory_fd = os.open(self.path.parent, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0))
                        try:
                            if not stat.S_ISDIR(os.fstat(directory_fd).st_mode):
                                raise OSError("Recovery audit parent is not a directory.")
                            os.fsync(directory_fd)
                        finally:
                            os.close(directory_fd)
                except OSError as exc:
                    self._degraded_reason = type(exc).__name__
                    raise
            finally:
                os.close(fd)
            return {"sequence": record["sequence"], "hash": record["hash"]}

    def require_restart_after_restore(self) -> None:
        """Block this process from appending until the restored chain is reloaded."""
        with self._lock:
            self._restore_restart_required = True

    def archive_only_assessments_snapshot(
        self, idempotency_keys: list[str]
    ) -> dict:
        """Return assessments and their exact verified audit-chain boundary atomically."""
        if (not isinstance(idempotency_keys, list) or len(idempotency_keys) > 50000
                or any(not isinstance(key, str) or not 1 <= len(key) <= 128
                       for key in idempotency_keys)):
            raise ValueError("Archive assessment lookup identities are invalid.")
        digests = {
            hashlib.sha256(key.encode("utf-8")).hexdigest()
            for key in idempotency_keys
        }
        with self._guard():
            # Assessments and the chain boundary come from one verified read.
            snapshot = self._read_locked()
            latest: dict[str, dict] = {}
            if digests:
                for record in snapshot["records"]:
                    if record["event"] != "native_action_invocation_archive_only_assessed":
                        continue
                    metadata = record["metadata"]
                    digest = metadata.get("candidate_sha256")
                    if digest not in digests:
                        continue
                    latest[digest] = {
                        "assessment": metadata.get("outcome"),
                        "archive_sha256": metadata.get("sha256"),
                        "audit_sequence": record["sequence"],
                        "audit_hash": record["hash"],
                        "recorded_at": record["timestamp"],
                        "assertion_verified": False,
                    }
            return {
                "assessments": latest,
                "audit_sequence": snapshot["next_sequence"] - 1,
                "audit_head": snapshot["head"],
            }

    def archive_only_assessments(self, idempotency_keys: list[str]) -> dict[str, dict]:
        """Return the latest audit assessment for a bounded set of hashed identities."""
        return self.archive_only_assessments_snapshot(idempotency_keys)["assessments"]

    @staticmethod
    def archive_only_assessments_from_archive(
        archive: dict, idempotency_keys: list[str], *,
        trusted_checkpoint: dict | None = None,
        max_sequence: int | None = None,
    ) -> dict[str, dict]:
        """Verify a portable chain and extract assertions no later than a trusted checkpoint."""
        validated = _validate_recovery_archive(archive)
        if (not isinstance(idempotency_keys, list) or len(idempotency_keys) > 50000
                or any(not isinstance(key, str) or not 1 <= len(key) <= 128
                       for key in idempotency_keys)):
            raise ValueError("Archive assessment lookup identities are invalid.")
        if max_sequence is not None and (
            type(max_sequence) is not int or not 0 <= max_sequence <= validated["record_count"]
        ):
            raise ValueError("Archive assessment sequence boundary is invalid.")
        trusted_sequence = max_sequence
        if trusted_checkpoint is not None:
            if type(trusted_checkpoint) is not dict or set(trusted_checkpoint) != {
                "schema_version", "sequence", "head", "created_at", "checkpoint_id"
            }:
                raise ValueError("Trusted recovery checkpoint schema is invalid.")
            sequence = trusted_checkpoint["sequence"]
            if (type(trusted_checkpoint["schema_version"]) is not int
                    or trusted_checkpoint["schema_version"] != 1
                    or type(sequence) is not int or not 0 <= sequence <= validated["record_count"]
                    or not isinstance(trusted_checkpoint["head"], str)
                    or not re.fullmatch(r"[0-9a-f]{64}", trusted_checkpoint["head"])
                    or not isinstance(trusted_checkpoint["checkpoint_id"], str)
                    or not re.fullmatch(r"[0-9a-f]{64}", trusted_checkpoint["checkpoint_id"])):
                raise ValueError("Trusted recovery checkpoint fields are invalid.")
            _parse_anchor_timestamp(trusted_checkpoint["created_at"])
            unsigned_checkpoint = {
                key: trusted_checkpoint[key]
                for key in ("schema_version", "sequence", "head", "created_at")
            }
            expected_id = hashlib.sha256(_canonical(unsigned_checkpoint)).hexdigest()
            if not hmac.compare_digest(expected_id, trusted_checkpoint["checkpoint_id"]):
                raise RecoveryAuditIntegrityError("Trusted recovery checkpoint fingerprint is invalid.")
            observed_head = GENESIS if sequence == 0 else validated["records"][sequence - 1]["hash"]
            if not hmac.compare_digest(observed_head, trusted_checkpoint["head"]):
                raise RecoveryAuditIntegrityError("Portable audit archive does not contain the trusted checkpoint prefix.")
            if trusted_sequence is not None and sequence < trusted_sequence:
                raise ValueError("Trusted recovery checkpoint does not cover the requested audit boundary.")
            trusted_sequence = sequence if trusted_sequence is None else min(trusted_sequence, sequence)
        digests = {hashlib.sha256(key.encode("utf-8")).hexdigest() for key in idempotency_keys}
        latest = {}
        for record in validated["records"]:
            if trusted_sequence is not None and record["sequence"] > trusted_sequence:
                break
            if record["event"] != "native_action_invocation_archive_only_assessed":
                continue
            metadata = record["metadata"]
            digest = metadata.get("candidate_sha256")
            if digest not in digests:
                continue
            latest[digest] = {
                "assessment": metadata.get("outcome"),
                "archive_sha256": metadata.get("sha256"),
                "audit_sequence": record["sequence"],
                "audit_hash": record["hash"],
                "recorded_at": record["timestamp"],
                "assertion_verified": False,
            }
        return latest

    def export_archive(self, checkpoint: dict | None = None) -> dict:
        """Export a verified chain archive, optionally ending at a trusted checkpoint."""
        with self._guard():
            state = self._read_locked()
        records = state["records"]
        if checkpoint is not None:
            verification = self.verify_checkpoint(checkpoint)
            if verification.get("matched") is not True:
                raise RecoveryAuditIntegrityError("Requested archive checkpoint does not match the local chain.")
            records = records[:checkpoint["sequence"]]
            archive_head = checkpoint["head"]
        else:
            archive_head = state["head"]
        unsigned = {
            "schema_version": 1,
            "exported_at": datetime.now(timezone.utc).isoformat(),
            "record_count": len(records),
            "head": archive_head,
            "records": records,
        }
        return {**unsigned, "archive_sha256": hashlib.sha256(_canonical(unsigned)).hexdigest()}

    def export_checkpoint(self) -> dict:
        """Return a portable external anchor for the current verified chain head."""
        with self._guard():
            state = self._read_locked()
        unsigned = {
            "schema_version": 1,
            "sequence": state["next_sequence"] - 1,
            "head": state["head"],
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        return {**unsigned, "checkpoint_id": hashlib.sha256(_canonical(unsigned)).hexdigest()}

    def verify_checkpoints(self, checkpoints: list[dict]) -> list[dict]:
        """Verify a bounded batch against one immutable audit-chain read."""
        if not isinstance(checkpoints, list) or len(checkpoints) > 4096:
            raise ValueError("Checkpoint verification batch exceeds its limit.")
        with self._guard():
            state = self._read_locked()
        results = []
        for checkpoint in checkpoints:
            if not isinstance(checkpoint, dict) or set(checkpoint) != {
                "schema_version", "sequence", "head", "created_at", "checkpoint_id"
            }:
                raise ValueError("Checkpoint document has unsupported fields.")
            sequence = checkpoint["sequence"]
            if (type(checkpoint["schema_version"]) is not int or checkpoint["schema_version"] != 1
                    or type(sequence) is not int or sequence < 0 or sequence > MAX_RECORDS):
                raise ValueError("Checkpoint schema or sequence is invalid.")
            if any(not isinstance(checkpoint[key], str) or not re.fullmatch(r"[0-9a-f]{64}", checkpoint[key])
                   for key in ("head", "checkpoint_id")):
                raise ValueError("Checkpoint digest is invalid.")
            _parse_anchor_timestamp(checkpoint["created_at"])
            unsigned = {key: checkpoint[key] for key in ("schema_version", "sequence", "head", "created_at")}
            expected_id = hashlib.sha256(_canonical(unsigned)).hexdigest()
            if not hmac.compare_digest(checkpoint["checkpoint_id"], expected_id):
                raise ValueError("Checkpoint fingerprint does not match.")
            observed = GENESIS if sequence == 0 else (
                state["records"][sequence - 1]["hash"] if sequence <= len(state["records"]) else None
            )
            matched = observed == checkpoint["head"]
            results.append({
                "status": "verified" if matched else "mismatch",
                "matched": matched,
                "checkpoint_sequence": sequence,
                "current_sequence": len(state["records"]),
                "checkpoint_is_current": matched and sequence == len(state["records"]),
                "observed_hash": observed,
                "checkpoint_head": checkpoint["head"],
                "checkpoint_id": checkpoint["checkpoint_id"],
                "replayed": False,
            })
        return results

    def verify_checkpoint(self, checkpoint: dict) -> dict:
        """Verify an externally retained checkpoint against this chain prefix."""
        if not isinstance(checkpoint, dict) or set(checkpoint) != {
            "schema_version", "sequence", "head", "created_at", "checkpoint_id"
        }:
            raise ValueError("Checkpoint document has unsupported fields.")
        sequence = checkpoint["sequence"]
        if (type(checkpoint["schema_version"]) is not int or checkpoint["schema_version"] != 1
                or type(sequence) is not int or sequence < 0 or sequence > MAX_RECORDS):
            raise ValueError("Checkpoint schema or sequence is invalid.")
        for key in ("head", "checkpoint_id"):
            value = checkpoint[key]
            if not isinstance(value, str) or len(value) != 64 or any(ch not in "0123456789abcdef" for ch in value):
                raise ValueError("Checkpoint digest is invalid.")
        if not isinstance(checkpoint["created_at"], str) or not 1 <= len(checkpoint["created_at"]) <= 64:
            raise ValueError("Checkpoint timestamp is invalid.")
        try:
            created_at = datetime.fromisoformat(checkpoint["created_at"].replace("Z", "+00:00"))
        except ValueError as exc:
            raise ValueError("Checkpoint timestamp is invalid.") from exc
        if created_at.tzinfo is None or created_at.utcoffset() is None:
            raise ValueError("Checkpoint timestamp must include a timezone.")
        unsigned = {key: checkpoint[key] for key in ("schema_version", "sequence", "head", "created_at")}
        expected_id = hashlib.sha256(_canonical(unsigned)).hexdigest()
        if checkpoint["checkpoint_id"] != expected_id:
            raise ValueError("Checkpoint fingerprint does not match its contents.")
        with self._guard():
            state = self._read_locked()
        if sequence == 0:
            observed = GENESIS
        elif sequence <= len(state["records"]):
            observed = state["records"][sequence - 1]["hash"]
        else:
            observed = None
        matched = observed == checkpoint["head"]
        return {
            "status": "verified" if matched else "mismatch",
            "matched": matched,
            "checkpoint_sequence": sequence,
            "current_sequence": len(state["records"]),
            "checkpoint_is_current": matched and sequence == len(state["records"]),
            "observed_hash": observed,
            "checkpoint_head": checkpoint["head"],
            "current_head": state["head"],
            "checkpoint_id": checkpoint["checkpoint_id"],
            "replayed": False,
        }

    def snapshot(self, limit: int = 100) -> dict:
        bounded = max(1, min(int(limit), 100))
        with self._guard():
            state = self._read_locked()
        records = state["records"][-bounded:]
        return {
            "status": state["status"],
            "records": [{"timestamp": item["timestamp"], "event": item["event"],
                         "metadata": item["metadata"], "sequence": item["sequence"],
                         "hash": item["hash"], "previous_hash": item["previous_hash"]}
                        for item in records],
            "retained": len(state["records"]),
            "head": state["head"],
            "integrity": "verified",
            "write_state": "degraded" if self._degraded_reason is not None else "healthy",
            "write_error_category": self._degraded_reason,
            "replayed": False,
        }
