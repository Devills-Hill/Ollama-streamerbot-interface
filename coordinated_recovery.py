"""Read-only validation and preview for coordinated recovery of audit trust stores."""
from __future__ import annotations

import hashlib
import hmac
import re
from datetime import datetime
from typing import Any

from action_recovery_audit import (
    RecoveryAuditIntegrityError,
    _canonical as _audit_canonical,
    _validate_recovery_archive,
)
from recovery_checkpoint_outbox import RecoveryCheckpointOutbox


def _validate_checkpoint(checkpoint: Any) -> dict:
    if not isinstance(checkpoint, dict) or set(checkpoint) != {
        "schema_version", "sequence", "head", "created_at", "checkpoint_id"
    }:
        raise ValueError("Checkpoint schema is invalid.")
    if type(checkpoint["schema_version"]) is not int or checkpoint["schema_version"] != 1:
        raise ValueError("Checkpoint version is invalid.")
    if type(checkpoint["sequence"]) is not int or not 0 <= checkpoint["sequence"] <= 5000:
        raise ValueError("Checkpoint sequence is invalid.")
    for key in ("head", "checkpoint_id"):
        if not isinstance(checkpoint[key], str) or not re.fullmatch(r"[0-9a-f]{64}", checkpoint[key]):
            raise ValueError("Checkpoint digest is invalid.")
    if not isinstance(checkpoint["created_at"], str) or not 1 <= len(checkpoint["created_at"]) <= 64:
        raise ValueError("Checkpoint timestamp is invalid.")
    parsed = datetime.fromisoformat(checkpoint["created_at"].replace("Z", "+00:00"))
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("Checkpoint timestamp must include a timezone.")
    unsigned = {key: checkpoint[key] for key in ("schema_version", "sequence", "head", "created_at")}
    expected = hashlib.sha256(_audit_canonical(unsigned)).hexdigest()
    if not hmac.compare_digest(expected, checkpoint["checkpoint_id"]):
        raise RecoveryAuditIntegrityError("Checkpoint content fingerprint does not match.")
    return dict(checkpoint)


def _assert_checkpoint_in_archive(checkpoint: dict, archive: dict) -> None:
    sequence = checkpoint["sequence"]
    if sequence > archive["record_count"]:
        raise RecoveryAuditIntegrityError("Outbox contains a checkpoint newer than the proposed trusted audit archive.")
    observed = "0" * 64 if sequence == 0 else archive["records"][sequence - 1]["hash"]
    if observed != checkpoint["head"]:
        raise RecoveryAuditIntegrityError("Outbox checkpoint does not belong to the proposed audit archive.")


def _build_coordinated_recovery_preview_locked(
    archive: dict,
    checkpoint: dict,
    outbox_backup: dict,
    *,
    audit_store,
    archive_recovery,
    anchor_store,
    outbox,
) -> dict:
    """Validate all proposed recovery objects together without modifying any store."""
    validated_archive = _validate_recovery_archive(archive)
    trusted = _validate_checkpoint(checkpoint)

    with anchor_store._lock:
        anchor_document = anchor_store._read_locked()
    if anchor_document is None or anchor_document.get("checkpoint") != trusted:
        raise RecoveryAuditIntegrityError("The supplied checkpoint does not exactly match the independently pinned anchor.")

    sequence = trusted["sequence"]
    archive_head = "0" * 64 if sequence == 0 else (
        validated_archive["records"][sequence - 1]["hash"]
        if sequence <= validated_archive["record_count"] else None
    )
    if (archive_head != trusted["head"] or validated_archive["record_count"] != sequence
            or validated_archive["head"] != trusted["head"]):
        raise RecoveryAuditIntegrityError("The audit archive must end exactly at the independently pinned checkpoint.")

    audit_active = archive_recovery._active_fingerprint()
    try:
        active_audit_check = audit_store.verify_checkpoint(trusted)
    except Exception:
        active_audit_check = {"matched": False}
    active_audit_usable = active_audit_check.get("matched") is True
    audit_action = "keep_existing" if active_audit_usable else "restore_from_archive"

    def verify_outbox_checkpoint(item_checkpoint: dict, state: str) -> None:
        if item_checkpoint["sequence"] <= sequence:
            _assert_checkpoint_in_archive(item_checkpoint, validated_archive)
            return
        if state == "delivered":
            raise RecoveryAuditIntegrityError("Delivered outbox history is newer than the independently trusted anchor.")
        if not active_audit_usable:
            raise RecoveryAuditIntegrityError("A checkpoint newer than the anchor cannot be proven because the active audit chain is unavailable.")
        observed = audit_store.verify_checkpoint(item_checkpoint)
        if observed.get("matched") is not True:
            raise RecoveryAuditIntegrityError("A newer outbox checkpoint does not match the healthy active audit chain.")

    outbox_document, backup_id = RecoveryCheckpointOutbox._validate_backup(outbox_backup)
    pending = outbox_document["pending"]
    history = outbox_document["history"]
    pending_reconciled = False
    checked = 0

    if pending is not None:
        pending_checkpoint = _validate_checkpoint(pending["checkpoint"])
        verify_outbox_checkpoint(pending_checkpoint, "pending")
        checked += 1
        if pending_checkpoint["sequence"] < sequence:
            raise RecoveryAuditIntegrityError("The proposed outbox has a pending checkpoint behind the trusted anchor.")
        if pending_checkpoint["sequence"] == sequence:
            if pending_checkpoint != trusted:
                raise RecoveryAuditIntegrityError("Pending checkpoint forks from the trusted anchor.")
            pending_reconciled = True

    for entry in history:
        item_checkpoint = _validate_checkpoint(entry["checkpoint"])
        verify_outbox_checkpoint(item_checkpoint, entry["state"])
        checked += 1

    outbox_state = outbox.snapshot()
    if outbox_state.get("process_lock") != "held":
        raise RecoveryAuditIntegrityError("Exclusive checkpoint outbox ownership is unavailable; coordinated recovery is blocked.")
    if outbox_state.get("in_flight"):
        raise RecoveryAuditIntegrityError("Checkpoint delivery is in flight; coordinated recovery preview is blocked.")
    outbox_preview = outbox.preview_restore(outbox_backup)
    # A healthy active outbox is authoritative: never replace it from an
    # older backup, because that could discard delivered history or pending work.
    # A backup is installed only to recover an unavailable outbox.
    outbox_action = "keep_existing" if outbox_state.get("status") == "healthy" else "replace_from_backup"

    plan = {
        "audit_chain": audit_action,
        "trusted_anchor": "keep_existing_verified",
        "checkpoint_outbox": outbox_action,
        "pending_checkpoint_reconciliation": (
            "mark_delivered_without_resend" if pending_reconciled else "not_required"
        ),
        "checkpoint_entries_verified": checked,
        "audit_records": validated_archive["record_count"],
        "trusted_sequence": sequence,
        "trusted_head": trusted["head"],
        "audit_archive_sha256": validated_archive["archive_sha256"],
        "outbox_backup_id": backup_id,
        "outbox_backup_revision": outbox_document["revision"],
        "outbox_history_count": len(history),
        "outbox_pending": pending is not None,
        "replayed": False,
        "restart_required": True,
    }
    active_outbox = {
        "status": outbox_state.get("status", "unavailable"),
        "revision": outbox_preview.get("active_revision"),
        "sha256": outbox_preview.get("active_sha256"),
        "file_exists": outbox_preview.get("active_file_exists"),
    }
    material = {
        "plan": plan,
        "active_audit": audit_active,
        "active_outbox": active_outbox,
        "anchor_checkpoint_id": trusted["checkpoint_id"],
        "outbox_preview_id": outbox_preview["preview_id"],
    }
    preview_id = hashlib.sha256(_audit_canonical(material)).hexdigest()
    return {
        "status": "ready",
        "preview_id": preview_id,
        "plan": plan,
        "active_state": {
            "audit_chain": audit_active,
            "trusted_anchor": anchor_store.snapshot(),
            "checkpoint_outbox": active_outbox,
        },
        "component_previews": {
            "outbox_preview_id": outbox_preview["preview_id"],
            "outbox_restore_sha256": outbox_preview["restore_sha256"],
        },
        "replayed": False,
        "restart_required": True,
    }


def build_coordinated_recovery_preview(
    archive: dict,
    checkpoint: dict,
    outbox_backup: dict,
    *,
    audit_store,
    archive_recovery,
    anchor_store,
    outbox,
) -> dict:
    """Take a consistent, read-only snapshot using the shared recovery lock order."""
    # Match the restore/worker order: archive recovery -> anchor -> outbox -> audit.
    # All locks are re-entrant because the component snapshot/preview methods
    # acquire their own lock internally.
    with archive_recovery._lock, anchor_store._lock, outbox._lock, audit_store._lock:
        return _build_coordinated_recovery_preview_locked(
            archive, checkpoint, outbox_backup,
            audit_store=audit_store,
            archive_recovery=archive_recovery,
            anchor_store=anchor_store,
            outbox=outbox,
        )


import json
import os
import secrets
import stat
import threading
from contextlib import contextmanager
from pathlib import Path

try:
    import fcntl
except ImportError:  # pragma: no cover - Windows
    fcntl = None

try:
    import msvcrt
except ImportError:  # pragma: no cover - POSIX
    msvcrt = None

_TRANSACTION_LOCK = threading.RLock()
_TRANSACTION_LOCAL = threading.local()
_TRANSACTION_MAX_BYTES = 16 * 1024
_TRANSACTION_STATES = {"applying", "completed", "failed"}
_PROCESS_BOOT_ID = secrets.token_hex(16)


@contextmanager
def _transaction_guard(marker_path: str | Path):
    """Serialize coordinated recovery transactions across backend processes.

    Nested acquisition by the owning thread reuses the already-held OS lock.
    Continuation calls the public preview operation while already holding this
    guard; opening and flocking the same lock file a second time would deadlock
    even though the in-process transaction lock is an RLock. Other threads and
    processes still contend on the OS lock.
    """
    target = Path(marker_path)
    lock_key = os.path.normcase(os.path.abspath(os.fspath(target)))
    held = getattr(_TRANSACTION_LOCAL, "held", None)
    if held is None:
        held = {}
        _TRANSACTION_LOCAL.held = held
    existing = held.get(lock_key)
    if existing is not None:
        existing["depth"] += 1
        try:
            yield
        finally:
            existing["depth"] -= 1
        return

    target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    lock_path = target.with_name(target.name + ".lock")
    flags = os.O_RDWR | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(lock_path, flags, 0o600)
    closed = False
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise OSError("Coordinated recovery lock file is unsafe.")
        if os.name == "posix" and (
            info.st_uid != os.geteuid() or stat.S_IMODE(info.st_mode) & 0o077
        ):
            raise OSError("Coordinated recovery lock file ownership or permissions are unsafe.")
        if fcntl is not None:
            fcntl.flock(fd, fcntl.LOCK_EX)
        elif msvcrt is not None:  # pragma: no cover - Windows
            if os.fstat(fd).st_size == 0:
                os.write(fd, b"0")
                os.fsync(fd)
            os.lseek(fd, 0, os.SEEK_SET)
            msvcrt.locking(fd, msvcrt.LK_LOCK, 1)
        else:  # pragma: no cover - unsupported platform
            raise OSError("No supported coordinated recovery process-lock primitive.")
        held[lock_key] = {"fd": fd, "depth": 1}
        try:
            yield
        finally:
            held.pop(lock_key, None)
            try:
                if fcntl is not None:
                    fcntl.flock(fd, fcntl.LOCK_UN)
                elif msvcrt is not None:  # pragma: no cover - Windows
                    os.lseek(fd, 0, os.SEEK_SET)
                    msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
            finally:
                closed = True
                os.close(fd)
    except BaseException:
        # Setup failures occur before the guarded body is entered; the normal
        # body-finalizer already closes the descriptor for every yielded path.
        if not closed:
            os.close(fd)
        raise


def _write_transaction_marker(path: str | Path, document: dict) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = _audit_canonical(document) + b"\n"
    if len(payload) > _TRANSACTION_MAX_BYTES:
        raise OSError("Coordinated recovery transaction marker exceeds its size limit.")
    parent = target.parent
    before = parent.lstat()
    if stat.S_ISLNK(before.st_mode) or not stat.S_ISDIR(before.st_mode):
        raise OSError("Coordinated recovery marker directory is unsafe.")
    parent_fd = os.open(parent, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0))
    temp_name = ".coordinated-recovery-" + secrets.token_hex(12) + ".tmp"
    try:
        opened = os.fstat(parent_fd)
        if (opened.st_dev, opened.st_ino) != (before.st_dev, before.st_ino):
            raise OSError("Coordinated recovery marker directory changed.")
        fd = os.open(temp_name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0), 0o600, dir_fd=parent_fd)
        try:
            view = memoryview(payload)
            while view:
                written = os.write(fd, view)
                if written <= 0:
                    raise OSError("Coordinated recovery marker write was incomplete.")
                view = view[written:]
            os.fsync(fd)
        finally:
            os.close(fd)
        latest = parent.lstat()
        if stat.S_ISLNK(latest.st_mode) or (latest.st_dev, latest.st_ino) != (opened.st_dev, opened.st_ino):
            raise OSError("Coordinated recovery marker directory changed before publication.")
        os.replace(temp_name, target.name, src_dir_fd=parent_fd, dst_dir_fd=parent_fd)
        temp_name = None
        os.fsync(parent_fd)
    finally:
        if temp_name is not None:
            try:
                os.unlink(temp_name, dir_fd=parent_fd)
                os.fsync(parent_fd)
            except OSError:
                pass
        os.close(parent_fd)


def read_coordinated_recovery_transaction(path: str | Path) -> dict:
    target = Path(path)
    try:
        before = target.lstat()
    except FileNotFoundError:
        return {"status": "clear", "restart_required": False, "transaction_id": None}
    if (stat.S_ISLNK(before.st_mode) or not stat.S_ISREG(before.st_mode)
            or before.st_nlink != 1 or before.st_size > _TRANSACTION_MAX_BYTES):
        return {"status": "unavailable", "restart_required": True, "category": "unsafe_or_oversized_marker"}
    if os.name == "posix" and (
        before.st_uid != os.geteuid() or stat.S_IMODE(before.st_mode) & 0o077
    ):
        return {"status": "unavailable", "restart_required": True, "category": "unsafe_marker_permissions"}
    try:
        fd = os.open(target, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    except OSError:
        return {"status": "unavailable", "restart_required": True, "category": "marker_unreadable"}
    try:
        opened = os.fstat(fd)
        if (opened.st_dev, opened.st_ino, opened.st_size, opened.st_mtime_ns, opened.st_ctime_ns) != (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns):
            raise OSError("Coordinated recovery marker changed during open.")
        raw = os.read(fd, _TRANSACTION_MAX_BYTES + 1)
        after = os.fstat(fd)
        if len(raw) != opened.st_size or len(raw) > _TRANSACTION_MAX_BYTES or (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns) != (opened.st_dev, opened.st_ino, opened.st_size, opened.st_mtime_ns, opened.st_ctime_ns):
            raise OSError("Coordinated recovery marker changed during read.")
    except OSError:
        return {"status": "unavailable", "restart_required": True, "category": "marker_unreadable"}
    finally:
        os.close(fd)
    try:
        document = json.loads(raw)
        if (not isinstance(document, dict)
                or document.get("schema_version") not in {1, 2}
                or (document["schema_version"] == 1 and set(document) != {"schema_version", "transaction_id", "preview_id", "boot_id", "status", "started_at", "updated_at", "components", "error_category"})
                or (document["schema_version"] == 2 and set(document) != {"schema_version", "transaction_id", "preview_id", "boot_id", "target", "status", "started_at", "updated_at", "components", "error_category"})
                or type(document["schema_version"]) is not int
                or not isinstance(document["transaction_id"], str) or not re.fullmatch(r"[0-9a-f]{32}", document["transaction_id"])
                or not isinstance(document["preview_id"], str) or not re.fullmatch(r"[0-9a-f]{64}", document["preview_id"])
                or not isinstance(document["boot_id"], str) or not re.fullmatch(r"[0-9a-f]{32}", document["boot_id"])
                or document["status"] not in _TRANSACTION_STATES
                or (document["schema_version"] == 2 and (
                    not isinstance(document["target"], dict)
                    or set(document["target"]) != {"archive_sha256", "checkpoint_id", "audit_action", "audit_active_sha256", "input_outbox_document_sha256", "installed_outbox_document_sha256"}
                    or any(not isinstance(document["target"][key], str) or not re.fullmatch(r"[0-9a-f]{64}", document["target"][key]) for key in ("archive_sha256", "checkpoint_id", "input_outbox_document_sha256", "installed_outbox_document_sha256"))
                    or document["target"]["audit_action"] not in {"keep_existing", "restore_from_archive"}
                    or (document["target"]["audit_action"] == "keep_existing" and (not isinstance(document["target"]["audit_active_sha256"], str) or not re.fullmatch(r"[0-9a-f]{64}", document["target"]["audit_active_sha256"])))
                    or (document["target"]["audit_action"] == "restore_from_archive" and document["target"]["audit_active_sha256"] is not None)
                ))
                or not isinstance(document["components"], dict)
                or set(document["components"]) != {"audit_chain", "checkpoint_outbox"}
                or any(value not in {"not_started", "kept", "installed", "verified"} for value in document["components"].values())
                or not isinstance(document["started_at"], str) or not isinstance(document["updated_at"], str)
                or document["error_category"] is not None and not isinstance(document["error_category"], str)):
            raise ValueError("Invalid coordinated recovery marker schema.")
        return {**document, "restart_required": document["status"] != "completed" or document["boot_id"] == _PROCESS_BOOT_ID}
    except (ValueError, TypeError, KeyError, json.JSONDecodeError):
        return {"status": "unavailable", "restart_required": True, "category": "marker_integrity_error"}


def apply_coordinated_recovery(
    archive: dict,
    checkpoint: dict,
    outbox_backup: dict,
    preview_id: str,
    *,
    confirmed: bool,
    marker_path: str | Path,
    audit_store,
    archive_recovery,
    anchor_store,
    outbox,
) -> dict:
    """Apply validated component restores under a durable incomplete-transaction gate.

    The marker deliberately remains incomplete if either component fails or the
    process crashes. This is not a globally atomic multi-file transaction.
    """
    if confirmed is not True or not isinstance(preview_id, str) or not re.fullmatch(r"[0-9a-f]{64}", preview_id):
        raise ValueError("Exact coordinated recovery confirmation and preview identifier are required.")
    with _TRANSACTION_LOCK, _transaction_guard(marker_path), archive_recovery._lock, anchor_store._lock, outbox._lock, audit_store._lock:
        prior = read_coordinated_recovery_transaction(marker_path)
        if prior["status"] not in {"clear", "completed"} or prior.get("restart_required") is True:
            raise RecoveryAuditIntegrityError("An earlier coordinated recovery transaction is incomplete; manual recovery is required.")
        preview = _build_coordinated_recovery_preview_locked(
            archive, checkpoint, outbox_backup,
            audit_store=audit_store, archive_recovery=archive_recovery,
            anchor_store=anchor_store, outbox=outbox,
        )
        if not hmac.compare_digest(preview["preview_id"], preview_id):
            raise RecoveryAuditIntegrityError("Coordinated recovery preview is stale.")
        now = datetime.now().astimezone().isoformat()
        transaction = {
            "schema_version": 2,
            "transaction_id": secrets.token_hex(16),
            "preview_id": preview_id,
            "boot_id": _PROCESS_BOOT_ID,
            "target": {
                "archive_sha256": archive["archive_sha256"],
                "checkpoint_id": checkpoint["checkpoint_id"],
                "audit_action": preview["plan"]["audit_chain"],
                "audit_active_sha256": (
                    (
                        archive_recovery._active_fingerprint()["sha256"]
                        or hashlib.sha256(b"coordinated-audit-file-absent").hexdigest()
                    )
                    if preview["plan"]["audit_chain"] == "keep_existing"
                    else None
                ),
                "input_outbox_document_sha256": outbox_backup["document_sha256"],
                "installed_outbox_document_sha256": (
                    outbox.export_backup()["document_sha256"]
                    if preview["plan"]["checkpoint_outbox"] == "keep_existing"
                    else outbox_backup["document_sha256"]
                ),
            },
            "status": "applying",
            "started_at": now,
            "updated_at": now,
            "components": {"audit_chain": "not_started", "checkpoint_outbox": "not_started"},
            "error_category": None,
        }
        _write_transaction_marker(marker_path, transaction)
        # Freeze further audit appends immediately after the durable transaction
        # intent is published. The caller must restart before normal operation.
        audit_store.require_restart_after_restore()
        try:
            if preview["plan"]["audit_chain"] == "restore_from_archive":
                audit_preview = archive_recovery.preview_restore(archive, checkpoint)
                archive_recovery.restore(archive, checkpoint, audit_preview["preview_id"], confirmed=True)
                transaction["components"]["audit_chain"] = "installed"
            else:
                transaction["components"]["audit_chain"] = "kept"
            transaction["updated_at"] = datetime.now().astimezone().isoformat()
            _write_transaction_marker(marker_path, transaction)

            if preview["plan"]["checkpoint_outbox"] == "replace_from_backup":
                outbox_preview = outbox.preview_restore(outbox_backup)
                outbox.restore_backup(outbox_backup, outbox_preview["preview_id"], confirmed=True)
                transaction["components"]["checkpoint_outbox"] = "installed"
            else:
                transaction["components"]["checkpoint_outbox"] = "kept"
            transaction["updated_at"] = datetime.now().astimezone().isoformat()
            transaction["status"] = "completed"
            _write_transaction_marker(marker_path, transaction)
        except Exception as exc:
            transaction["updated_at"] = datetime.now().astimezone().isoformat()
            transaction["error_category"] = "component_restore_failed"
            try:
                _write_transaction_marker(marker_path, transaction)
            except OSError:
                pass
            raise
        return {
            "status": "completed",
            "transaction_id": transaction["transaction_id"],
            "components": dict(transaction["components"]),
            "restart_required": True,
            "replayed": False,
            "atomic_across_files": False,
        }


def inspect_coordinated_recovery_transaction(
    marker_path: str | Path, *, audit_store, anchor_store, outbox
) -> dict:
    """Read-only operator diagnostics for a completed or interrupted transaction.

    This deliberately never changes component state, acknowledges a transaction,
    retries a restore, or starts delivery. Ambiguous component boundaries remain
    operator-review-required rather than being guessed from a partial marker.
    """
    transaction = read_coordinated_recovery_transaction(marker_path)
    anchor_state = {"status": "unavailable"}
    audit_state = {"status": "unavailable"}
    outbox_state = {"status": "unavailable"}
    try:
        anchor_state = anchor_store.snapshot()
        with anchor_store._lock:
            anchor_document = anchor_store._read_locked()
        if anchor_document is not None:
            checked = audit_store.verify_checkpoint(anchor_document["checkpoint"])
            audit_state = {
                "status": "verified" if checked.get("matched") is True else "mismatch",
                "sequence": anchor_document["checkpoint"]["sequence"],
                "head": anchor_document["checkpoint"]["head"],
            }
        else:
            audit_state = {"status": "not_pinned"}
    except Exception:
        audit_state = {"status": "unavailable"}
    try:
        outbox_snapshot = outbox.snapshot()
        outbox_state = {
            "status": outbox_snapshot.get("status", "unavailable"),
            "process_lock": outbox_snapshot.get("process_lock", "unknown"),
            "storage_degraded": bool(outbox_snapshot.get("storage_degraded")),
            "checkpoint_integrity_degraded": bool(outbox_snapshot.get("checkpoint_integrity_degraded")),
            "pending": outbox_snapshot.get("pending") is not None,
            "history_retained": outbox_snapshot.get("history_retained", 0),
        }
    except Exception:
        outbox_state = {"status": "unavailable"}
    if transaction.get("status") == "clear":
        disposition = "clear"
        guidance = "No coordinated recovery transaction is recorded."
    elif transaction.get("status") == "completed" and transaction.get("restart_required") is True:
        disposition = "restart_required"
        guidance = "The transaction completed in this process. Restart the backend; delivery and audit writes remain blocked until a fresh process validates all trust stores."
    elif transaction.get("status") == "completed":
        disposition = "completed"
        guidance = "The transaction completed in an earlier process. Confirm startup trust validation before resuming operations."
    elif transaction.get("status") == "applying":
        disposition = "operator_review_required"
        guidance = "The transaction may have stopped between a component replacement and its progress marker. Do not retry or edit the marker. Preserve all stores and evidence and compare the component states below before any deliberate recovery."
    else:
        disposition = "marker_unavailable"
        guidance = "The transaction marker cannot be trusted. Keep runtime and checkpoint delivery stopped; preserve the marker and all trust stores for manual investigation."
    components = transaction.get("components", {})
    return {
        "disposition": disposition,
        "transaction": transaction,
        "components": {
            "audit_chain": {
                "recorded_progress": components.get("audit_chain", "unknown"),
                "current_verification": audit_state,
            },
            "trusted_anchor": {
                "recorded_progress": "immutable",
                "current_verification": anchor_state,
            },
            "checkpoint_outbox": {
                "recorded_progress": components.get("checkpoint_outbox", "unknown"),
                "current_verification": outbox_state,
            },
        },
        "automatic_resume": False,
        "automatic_repair": False,
        "replayed": False,
        "guidance": guidance,
    }


def preview_coordinated_recovery_resolution(
    archive: dict,
    checkpoint: dict,
    outbox_backup: dict,
    *,
    marker_path: str | Path,
    audit_store,
    archive_recovery,
    anchor_store,
    outbox,
) -> dict:
    """Preview finalization only when both durable components already match the recorded target."""
    with _TRANSACTION_LOCK, _transaction_guard(marker_path), archive_recovery._lock, anchor_store._lock, outbox._lock, audit_store._lock:
        transaction = read_coordinated_recovery_transaction(marker_path)
        if transaction.get("status") != "applying" or transaction.get("boot_id") == _PROCESS_BOOT_ID:
            raise RecoveryAuditIntegrityError("Only an interrupted transaction from an earlier process can be resolved.")
        target = transaction.get("target")
        if not isinstance(target, dict):
            raise RecoveryAuditIntegrityError("This legacy transaction lacks target fingerprints and cannot be safely resolved automatically.")
        validated_archive = _validate_recovery_archive(archive)
        trusted = _validate_checkpoint(checkpoint)
        outbox_document, _ = RecoveryCheckpointOutbox._validate_backup(outbox_backup)
        if (validated_archive["archive_sha256"] != target["archive_sha256"]
                or trusted["checkpoint_id"] != target["checkpoint_id"]
                or outbox_backup["document_sha256"] != target["input_outbox_document_sha256"]):
            raise RecoveryAuditIntegrityError("Resolution inputs do not match the immutable targets recorded before the interrupted apply.")
        anchor_document = anchor_store._read_locked()
        if anchor_document is None or anchor_document.get("checkpoint") != trusted:
            raise RecoveryAuditIntegrityError("The trusted anchor no longer matches the recorded recovery checkpoint.")
        audit_verification = audit_store.verify_checkpoint(trusted)
        audit_fingerprint = archive_recovery._active_fingerprint()
        if target["audit_action"] == "keep_existing":
            audit_matches = (
                audit_verification.get("matched") is True
                and (audit_fingerprint.get("sha256") or hashlib.sha256(b"coordinated-audit-file-absent").hexdigest()) == target["audit_active_sha256"]
            )
        else:
            audit_matches = (
                audit_verification.get("matched") is True
                and audit_verification.get("current_sequence") == trusted["sequence"]
            )
        try:
            active_outbox = outbox.export_backup()
            active_outbox_sha256 = active_outbox["document_sha256"]
            active_outbox_revision = active_outbox["document"]["revision"]
        except Exception:
            active_outbox_sha256 = None
            active_outbox_revision = None
        outbox_matches = (
            isinstance(active_outbox_sha256, str)
            and hmac.compare_digest(active_outbox_sha256, target["installed_outbox_document_sha256"])
        )
        anchor_state = anchor_store.snapshot()
        ready = audit_matches and outbox_matches and anchor_state.get("status") == "pinned"
        material = {
            "transaction_id": transaction["transaction_id"],
            "target": target,
            "audit_fingerprint": audit_fingerprint,
            "audit_matches": audit_matches,
            "outbox_document_sha256": active_outbox_sha256,
            "outbox_revision": active_outbox_revision,
            "anchor_checkpoint_id": anchor_state.get("checkpoint_id"),
            "ready": ready,
        }
        resolution_id = hashlib.sha256(_audit_canonical(material)).hexdigest()
        return {
            "status": "ready" if ready else "blocked",
            "resolution_id": resolution_id,
            "transaction_id": transaction["transaction_id"],
            "components": {
                "audit_chain": {"matches_target": audit_matches, "status": "verified" if audit_matches else "mismatch"},
                "trusted_anchor": {"status": anchor_state.get("status"), "checkpoint_id": anchor_state.get("checkpoint_id")},
                "checkpoint_outbox": {
                    "matches_target": outbox_matches,
                    "status": "verified" if outbox_matches else "mismatch_or_unavailable",
                    "revision": active_outbox_revision,
                },
            },
            "automatic_resume": False,
            "automatic_repair": False,
            "replayed": False,
            "can_finalize_without_replacement": ready,
            "guidance": (
                "Both durable components match the exact targets recorded before interruption. You may explicitly finalize the transaction without replacing either component."
                if ready else
                "At least one component cannot be proven to match the recorded target. Do not finalize or retry apply. Preserve all stores and use a separately reviewed component-specific recovery procedure."
            ),
        }


def finalize_coordinated_recovery_resolution(
    archive: dict,
    checkpoint: dict,
    outbox_backup: dict,
    resolution_id: str,
    *,
    confirmed: bool,
    marker_path: str | Path,
    audit_store,
    archive_recovery,
    anchor_store,
    outbox,
) -> dict:
    if confirmed is not True or not isinstance(resolution_id, str) or not re.fullmatch(r"[0-9a-f]{64}", resolution_id):
        raise ValueError("Exact coordinated resolution confirmation and preview identifier are required.")
    with _TRANSACTION_LOCK, _transaction_guard(marker_path), archive_recovery._lock, anchor_store._lock, outbox._lock, audit_store._lock:
        preview = preview_coordinated_recovery_resolution(
            archive, checkpoint, outbox_backup, marker_path=marker_path,
            audit_store=audit_store, archive_recovery=archive_recovery,
            anchor_store=anchor_store, outbox=outbox,
        )
        if preview["status"] != "ready" or not hmac.compare_digest(preview["resolution_id"], resolution_id):
            raise RecoveryAuditIntegrityError("Resolution preview is blocked or stale.")
        transaction = read_coordinated_recovery_transaction(marker_path)
        # The reader adds restart_required as a derived API field; it is not
        # part of the durable marker schema and must not be persisted.
        transaction.pop("restart_required", None)
        transaction["status"] = "completed"
        transaction["boot_id"] = _PROCESS_BOOT_ID
        transaction["updated_at"] = datetime.now().astimezone().isoformat()
        transaction["components"] = {"audit_chain": "verified", "checkpoint_outbox": "verified"}
        transaction["error_category"] = None
        _write_transaction_marker(marker_path, transaction)
        audit_store.require_restart_after_restore()
        return {
            "status": "completed",
            "transaction_id": transaction["transaction_id"],
            "components": dict(transaction["components"]),
            "restart_required": True,
            "replacements_performed": False,
            "replayed": False,
        }


def preview_coordinated_recovery_continuation(
    archive: dict,
    checkpoint: dict,
    outbox_backup: dict,
    *,
    marker_path: str | Path,
    audit_store,
    archive_recovery,
    anchor_store,
    outbox,
) -> dict:
    """Preview repair of exactly one incomplete component; never retries a verified component."""
    with _TRANSACTION_LOCK, _transaction_guard(marker_path), archive_recovery._lock, anchor_store._lock, outbox._lock, audit_store._lock:
        transaction = read_coordinated_recovery_transaction(marker_path)
        if transaction.get("status") != "applying" or transaction.get("boot_id") == _PROCESS_BOOT_ID:
            raise RecoveryAuditIntegrityError("Continuation requires an interrupted transaction from an earlier process.")
        target = transaction.get("target")
        if not isinstance(target, dict):
            raise RecoveryAuditIntegrityError("Legacy transaction has no immutable component targets.")
        validated_archive = _validate_recovery_archive(archive)
        trusted = _validate_checkpoint(checkpoint)
        RecoveryCheckpointOutbox._validate_backup(outbox_backup)
        outbox_status = outbox.snapshot()
        if outbox_status.get("process_lock") != "held" or outbox_status.get("in_flight"):
            raise RecoveryAuditIntegrityError("Exclusive outbox ownership is required and delivery must not be in flight.")
        if (validated_archive["archive_sha256"] != target["archive_sha256"]
                or trusted["checkpoint_id"] != target["checkpoint_id"]
                or outbox_backup["document_sha256"] != target["input_outbox_document_sha256"]):
            raise RecoveryAuditIntegrityError("Continuation inputs do not match the original transaction targets.")
        anchor_document = anchor_store._read_locked()
        if anchor_document is None or anchor_document.get("checkpoint") != trusted:
            raise RecoveryAuditIntegrityError("Trusted anchor does not match the original transaction checkpoint.")

        audit_fingerprint = archive_recovery._active_fingerprint()
        if target["audit_action"] == "keep_existing":
            try:
                audit_verified = audit_store.verify_checkpoint(trusted).get("matched") is True
            except Exception:
                audit_verified = False
            audit_matches = (
                audit_verified
                and (audit_fingerprint.get("sha256") or hashlib.sha256(b"coordinated-audit-file-absent").hexdigest())
                    == target["audit_active_sha256"]
            )
        else:
            try:
                current_archive = audit_store.export_archive(trusted)
                current_verification = audit_store.verify_checkpoint(trusted)
                # export_archive() includes a fresh exported_at timestamp in
                # its digest, so its archive_sha256 is not stable across exports.
                # Compare the verified chain identity instead: exact trusted
                # sequence and head, with the checkpoint still current.
                audit_matches = (
                    current_archive.get("record_count") == trusted["sequence"]
                    and current_archive.get("head") == trusted["head"]
                    and current_verification.get("matched") is True
                    and current_verification.get("checkpoint_is_current") is True
                    and current_verification.get("current_sequence") == trusted["sequence"]
                    and current_verification.get("current_head") == trusted["head"]
                )
            except Exception:
                audit_matches = False

        try:
            active_outbox = outbox.export_backup()
            active_outbox_sha256 = active_outbox["document_sha256"]
            active_outbox_revision = active_outbox["document"]["revision"]
        except Exception:
            active_outbox_sha256 = None
            active_outbox_revision = None
        outbox_matches = (
            isinstance(active_outbox_sha256, str)
            and hmac.compare_digest(active_outbox_sha256, target["installed_outbox_document_sha256"])
        )

        repair_component = None
        if not audit_matches and outbox_matches and target["audit_action"] == "restore_from_archive":
            repair_component = "audit_chain"
        elif (audit_matches and not outbox_matches
              and target["installed_outbox_document_sha256"] == target["input_outbox_document_sha256"]):
            repair_component = "checkpoint_outbox"

        component_preview = None
        if repair_component == "audit_chain":
            component_preview = archive_recovery.preview_restore(archive, trusted)
        elif repair_component == "checkpoint_outbox":
            component_preview = outbox.preview_restore(outbox_backup)

        marker_digest = hashlib.sha256(_audit_canonical(transaction)).hexdigest()
        material = {
            "transaction_id": transaction["transaction_id"],
            "target": target,
            "marker_digest": marker_digest,
            "repair_component": repair_component,
            "audit_fingerprint": audit_fingerprint,
            "audit_matches": audit_matches,
            "outbox_sha256": active_outbox_sha256,
            "outbox_revision": active_outbox_revision,
            "component_preview_id": component_preview.get("preview_id") if component_preview else None,
        }
        continuation_id = hashlib.sha256(_audit_canonical(material)).hexdigest()
        if repair_component is None:
            if audit_matches and outbox_matches:
                disposition = "already_complete"
                guidance = "Both components already match the immutable targets. Use the separate finalization preview; no replacement is needed."
            else:
                disposition = "blocked"
                guidance = "Safe single-component continuation cannot be proven. Either multiple components differ, or the original transaction did not retain the required replacement document. Preserve evidence and do not retry."
        else:
            disposition = "ready"
            guidance = (
                "Only the checkpoint outbox differs; the audit chain and trusted anchor are verified. The preview permits restoring only the original outbox backup."
                if repair_component == "checkpoint_outbox" else
                "Only the audit chain differs; the outbox and trusted anchor are verified. The preview permits restoring only the original audit archive."
            )
        return {
            "status": disposition,
            "continuation_id": continuation_id,
            "transaction_id": transaction["transaction_id"],
            "repair_component": repair_component,
            "components": {
                "audit_chain": {"matches_target": audit_matches, "status": "verified" if audit_matches else "mismatch"},
                "trusted_anchor": {"status": "pinned", "checkpoint_id": trusted["checkpoint_id"]},
                "checkpoint_outbox": {
                    "matches_target": outbox_matches,
                    "status": "verified" if outbox_matches else "mismatch_or_unavailable",
                    "revision": active_outbox_revision,
                },
            },
            "component_preview_id": component_preview.get("preview_id") if component_preview else None,
            "automatic_resume": False,
            "automatic_repair": False,
            "replayed": False,
            "restart_required": True,
            "guidance": guidance,
        }


def continue_coordinated_recovery(
    archive: dict,
    checkpoint: dict,
    outbox_backup: dict,
    continuation_id: str,
    *,
    confirmed: bool,
    marker_path: str | Path,
    audit_store,
    archive_recovery,
    anchor_store,
    outbox,
) -> dict:
    if confirmed is not True or not isinstance(continuation_id, str) or not re.fullmatch(r"[0-9a-f]{64}", continuation_id):
        raise ValueError("Exact continuation confirmation and preview identifier are required.")
    with _TRANSACTION_LOCK, _transaction_guard(marker_path), archive_recovery._lock, anchor_store._lock, outbox._lock, audit_store._lock:
        preview = preview_coordinated_recovery_continuation(
            archive, checkpoint, outbox_backup, marker_path=marker_path,
            audit_store=audit_store, archive_recovery=archive_recovery,
            anchor_store=anchor_store, outbox=outbox,
        )
        if preview["status"] != "ready" or not hmac.compare_digest(preview["continuation_id"], continuation_id):
            raise RecoveryAuditIntegrityError("Continuation preview is blocked or stale.")
        transaction = read_coordinated_recovery_transaction(marker_path)
        # Strip the read-model field before rewriting the exact-schema marker.
        transaction.pop("restart_required", None)
        component = preview["repair_component"]
        if component == "audit_chain":
            result = archive_recovery.restore(
                archive, checkpoint, preview["component_preview_id"], confirmed=True
            )
            transaction["components"]["audit_chain"] = "installed"
        elif component == "checkpoint_outbox":
            result = outbox.restore_backup(
                outbox_backup, preview["component_preview_id"], confirmed=True
            )
            transaction["components"]["checkpoint_outbox"] = "installed"
        else:
            raise RecoveryAuditIntegrityError("No single safe component continuation is available.")
        transaction["boot_id"] = _PROCESS_BOOT_ID
        transaction["updated_at"] = datetime.now().astimezone().isoformat()
        transaction["error_category"] = None
        _write_transaction_marker(marker_path, transaction)
        if component == "audit_chain":
            audit_store.require_restart_after_restore()
        return {
            "status": "component_installed",
            "transaction_id": transaction["transaction_id"],
            "repaired_component": component,
            "component_result": result,
            "restart_required": True,
            "finalization_required_after_restart": True,
            "replayed": False,
        }
