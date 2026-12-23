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
    audit_action = "keep_existing" if active_audit_check.get("matched") is True else "restore_from_archive"

    outbox_document, backup_id = RecoveryCheckpointOutbox._validate_backup(outbox_backup)
    pending = outbox_document["pending"]
    history = outbox_document["history"]
    pending_reconciled = False
    checked = 0

    if pending is not None:
        pending_checkpoint = _validate_checkpoint(pending["checkpoint"])
        _assert_checkpoint_in_archive(pending_checkpoint, validated_archive)
        checked += 1
        if pending_checkpoint["sequence"] != sequence or pending_checkpoint != trusted:
            raise RecoveryAuditIntegrityError(
                "The proposed outbox has a pending checkpoint behind the trusted anchor; it cannot be safely reconciled."
            )
        pending_reconciled = True

    for entry in history:
        item_checkpoint = _validate_checkpoint(entry["checkpoint"])
        _assert_checkpoint_in_archive(item_checkpoint, validated_archive)
        checked += 1
        if entry["state"] == "delivered" and item_checkpoint["sequence"] > sequence:
            raise RecoveryAuditIntegrityError("Delivered outbox history is newer than the trusted anchor.")

    outbox_state = outbox.snapshot()
    if outbox_state.get("in_flight"):
        raise RecoveryAuditIntegrityError("Checkpoint delivery is in flight; coordinated recovery preview is blocked.")
    outbox_preview = outbox.preview_restore(outbox_backup)
    outbox_action = "replace_from_backup"
    if outbox_state.get("status") == "healthy":
        if outbox_preview.get("active_sha256") == outbox_preview.get("restore_sha256"):
            outbox_action = "keep_existing"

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
