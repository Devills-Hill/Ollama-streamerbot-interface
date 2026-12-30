from __future__ import annotations

import hashlib
import json
import os
import stat
import threading
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

import action_invocation_journal as journal_module
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from action_invocation_journal import (ActionInvocationJournal, preserve_corrupt_journal_evidence, journal_restore_preview, restore_journal_evidence, create_journal_restore_candidate)


class IdempotencyArchiveClockRollbackTests(unittest.TestCase):
    def test_exported_at_covers_retained_records_after_clock_rollback(self):
        with tempfile.TemporaryDirectory() as directory:
            journal = ActionInvocationJournal(Path(directory) / "journal.json")
            with patch.object(journal_module, "_now", return_value="2099-01-01T00:00:00.000Z"):
                journal.record("archive-clock-job", "action", "default", "pending",
                               idempotency_key="archive-clock-key")
            with patch.object(journal_module, "_now", return_value="2000-01-01T00:00:00.000Z"):
                archive = journal.export_idempotency_archive()
            self.assertEqual(archive["exported_at"], "2099-01-01T00:00:00.000Z")
            self.assertEqual(journal.verify_idempotency_archive(archive)["status"], "verified")


class JournalTransitionClockRollbackTests(unittest.TestCase):
    def test_running_transition_survives_clock_rollback_and_restart(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "journal.json"
            journal = ActionInvocationJournal(path)
            with patch.object(journal_module, "_now", return_value="2099-01-01T00:00:00.000Z"):
                journal.record("clock-job", "action", "default", "pending")
            with patch.object(journal_module, "_now", return_value="2000-01-01T00:00:00.000Z"):
                journal.record("clock-job", "action", "default", "running")
                recovered = ActionInvocationJournal(path)
            record = next(item for item in recovered.snapshot()["records"]
                          if item["job_id"] == "clock-job")
            self.assertEqual(record["status"], "interrupted")
            self.assertEqual(record["created_at"], "2099-01-01T00:00:00.000Z")
            self.assertEqual(record["updated_at"], "2099-01-01T00:00:00.000Z")
            self.assertEqual(recovered.snapshot()["status"], "healthy")


class JournalIdentifierValidationTests(unittest.TestCase):
    def test_recovery_rejects_padded_action_and_queue_identifiers(self):
        for field in ("action_id", "queue_id"):
            doc = {
                "schema_version": journal_module.SCHEMA_VERSION,
                "revision": 1,
                "records": [{
                    "job_id": "job-1", "action_id": "action", "queue_id": "default",
                    "status": "pending", "created_at": "2026-01-01T00:00:00Z",
                    "updated_at": "2026-01-01T00:00:00Z",
                }],
            }
            doc["records"][0][field] = " padded "
            with self.subTest(field=field):
                with self.assertRaises(ValueError):
                    journal_module._validate_document(doc)



    def test_record_rejects_control_and_unencodable_identifier_text(self):
        invalid = ("bad\u0085id", "bad\u009fid", "bad\ud800id")
        with tempfile.TemporaryDirectory() as directory:
            journal = ActionInvocationJournal(Path(directory) / "journal.json")
            for index, value in enumerate(invalid):
                with self.subTest(value=repr(value)):
                    with self.assertRaises(ValueError):
                        journal.record(f"job-{index}", value, "default", "pending")
                    with self.assertRaises(ValueError):
                        journal.record(f"job-{index}", "valid-action", value, "pending")
            self.assertEqual(journal.snapshot()["records"], [])


class JournalIdempotencyKeyCanonicalizationTests(unittest.TestCase):
    def test_record_rejects_noncanonical_idempotency_keys(self):
        invalid = ("", " leading", "trailing ", "line\nbreak", "nul\x00key",
                   "bad\ud800key", "bad\u0085key", "bad\u009fkey", "x" * 257, 123, ["key"])
        with tempfile.TemporaryDirectory() as directory:
            journal = ActionInvocationJournal(Path(directory) / "journal.json")
            for index, key in enumerate(invalid):
                with self.subTest(key=repr(key)):
                    with self.assertRaises(ValueError):
                        journal.record(
                            f"invalid-key-{index}", "action", "default",
                            "pending", idempotency_key=key,
                        )
            self.assertEqual(journal.snapshot()["records"], [])

    def test_record_preserves_canonical_unicode_idempotency_key(self):
        with tempfile.TemporaryDirectory() as directory:
            journal = ActionInvocationJournal(Path(directory) / "journal.json")
            key = "twitch:delivery:é-東京"
            journal.record("unicode-key", "action", "default", "pending", idempotency_key=key)
            self.assertEqual(journal.find_by_idempotency_key(key)["job_id"], "unicode-key")


class JournalTimestampRepresentationTests(unittest.TestCase):
    def test_monotonic_timestamp_compares_instants_not_iso_strings(self):
        later = "2026-12-28 10:00:00+00:00"
        earlier = "2026-12-28T09:00:00Z"
        self.assertGreater(earlier, later)
        self.assertEqual(
            journal_module._monotonic_timestamp(earlier, later),
            later,
        )


class IdempotencyArchiveStatusMonotonicityTests(unittest.TestCase):
    @staticmethod
    def _configured_journal(root):
        active = root / "runtime" / "active.json"
        archive_path = root / "external" / "idempotency.json"
        archive_path.parent.mkdir(mode=0o700)
        # Bootstrap an empty external archive before the first keyed admission.
        # Startup must fail closed if an active keyed journal exists without its
        # corresponding archive; these tests exercise subsequent status merging.
        bootstrap = ActionInvocationJournal(active)
        empty_export = bootstrap.export_idempotency_archive()
        bootstrap.idempotency_archive_path = archive_path
        bootstrap.bootstrap_configured_idempotency_archive(empty_export)
        return ActionInvocationJournal(active, idempotency_archive_path=archive_path), archive_path

    def test_stale_local_snapshot_cannot_regress_terminal_archive_tombstone(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            journal, _archive_path = self._configured_journal(root)
            journal.record("monotonic-job", "action", "default", "pending",
                           idempotency_key="monotonic-key")

            stale_snapshot = journal._read()
            journal.record("monotonic-job", "action", "default", "running")
            journal.record("monotonic-job", "action", "default", "completed")
            journal._write_configured_idempotency_archive(stale_snapshot)

            archived = journal.find_by_idempotency_key("monotonic-key")
            self.assertEqual(archived["status"], "completed")
            self.assertGreaterEqual(archived["updated_at"], archived["created_at"])

    def test_conflicting_terminal_snapshot_fails_closed_without_replacing_archive(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            journal, archive_path = self._configured_journal(root)
            journal.record("conflict-job", "action", "default", "pending",
                           idempotency_key="conflict-key")
            journal.record("conflict-job", "action", "default", "running")
            journal.record("conflict-job", "action", "default", "completed")
            archive_before = archive_path.read_bytes()
            conflicting = journal._read()
            conflicting_record = next(
                item for item in conflicting["records"]
                if item["job_id"] == "conflict-job"
            )
            conflicting_record["status"] = "failed"

            with self.assertRaisesRegex(ValueError, "conflicting terminal outcomes"):
                journal._write_configured_idempotency_archive(conflicting)
            self.assertEqual(archive_path.read_bytes(), archive_before)
            self.assertEqual(
                journal.find_by_idempotency_key("conflict-key")["status"],
                "completed",
            )

    def test_running_archive_tombstone_cannot_regress_to_pending(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            journal, _archive_path = self._configured_journal(root)
            journal.record("running-job", "action", "default", "pending",
                           idempotency_key="running-key")

            stale_snapshot = journal._read()
            journal.record("running-job", "action", "default", "running")
            journal._write_configured_idempotency_archive(stale_snapshot)

            archived = journal.find_by_idempotency_key("running-key")
            self.assertEqual(archived["status"], "running")


class IdempotencyArchiveStatusFreshnessTests(unittest.TestCase):
    def test_verification_rejects_archive_exported_before_status_transition(self):
        with tempfile.TemporaryDirectory() as directory:
            journal = ActionInvocationJournal(Path(directory) / "journal.json")
            journal.record(
                "freshness-job", "freshness-action", "default",
                "pending", idempotency_key="freshness-key",
            )
            stale_export = journal.export_idempotency_archive()
            journal.record("freshness-job", "freshness-action", "default", "running")

            verification = journal.verify_idempotency_archive(stale_export)
            self.assertEqual(verification["status"], "incomplete")
            self.assertEqual(verification["mismatched_current_identities"], 1)
            self.assertFalse(verification["covers_current_identities"])

            current_export = journal.export_idempotency_archive()
            current_verification = journal.verify_idempotency_archive(current_export)
            self.assertEqual(current_verification["status"], "verified")
            self.assertTrue(current_verification["covers_current_identities"])


class StartupArchiveSynchronizationRetryTests(unittest.TestCase):
    def test_next_startup_repairs_archive_after_first_sync_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            active = root / "runtime" / "active.json"
            archive_path = root / "external" / "idempotency.json"
            archive_path.parent.mkdir(mode=0o700)
            bootstrap = ActionInvocationJournal(active)
            empty_export = bootstrap.export_idempotency_archive()
            bootstrap.idempotency_archive_path = archive_path
            bootstrap.bootstrap_configured_idempotency_archive(empty_export)
            journal = ActionInvocationJournal(active, idempotency_archive_path=archive_path)
            journal.record("retry-archive-job", "retry-action", "default", "pending",
                           idempotency_key="retry-key")
            journal.record("retry-archive-job", "retry-action", "default", "running")

            with patch.object(
                journal, "_write_configured_idempotency_archive",
                side_effect=OSError("injected archive storage failure"),
            ):
                with self.assertRaisesRegex(OSError, "archive storage failure"):
                    journal.reconcile_startup()

            self.assertEqual(
                next(item for item in journal.snapshot()["records"]
                     if item["job_id"] == "retry-archive-job")["status"],
                "interrupted",
            )
            recovered = journal.reconcile_startup()
            self.assertEqual(recovered["status"], "clear")
            self.assertEqual(recovered["interrupted_count"], 0)
            self.assertEqual(
                journal.find_by_idempotency_key("retry-key")["status"],
                "interrupted",
            )


class ExportedIdempotencyArchiveCanonicalIdentityTests(unittest.TestCase):
    def test_verification_rejects_noncanonical_archive_identifiers_with_valid_checksum(self):
        with tempfile.TemporaryDirectory() as directory:
            journal = ActionInvocationJournal(Path(directory) / "journal.json")
            journal.record("verify-job", "verify-action", "default", "pending",
                           idempotency_key="verify-key")
            archive = journal.export_idempotency_archive()
            archive["records"][0]["queue_id"] = " padded "
            payload = {key: archive[key] for key in (
                "schema_version", "source_journal_revision", "exported_at",
                "record_count", "records",
            )}
            canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"),
                                   ensure_ascii=True, allow_nan=False).encode("utf-8")
            archive["sha256"] = hashlib.sha256(canonical).hexdigest()
            with self.assertRaisesRegex(ValueError, "identifier"):
                journal.verify_idempotency_archive(archive)


class ExternalIdempotencyArchiveCanonicalIdentityTests(unittest.TestCase):
    def test_archive_sync_rejects_noncanonical_record_identifiers(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            active = root / "runtime" / "active.json"
            archive_path = root.parent / f"{root.name}-external" / "idempotency.json"
            archive_path.parent.mkdir(mode=0o700)
            bootstrap = ActionInvocationJournal(active)
            empty_export = bootstrap.export_idempotency_archive()
            bootstrap.idempotency_archive_path = archive_path
            bootstrap.bootstrap_configured_idempotency_archive(empty_export)
            journal = ActionInvocationJournal(active, idempotency_archive_path=archive_path)
            journal.record("archive-job", "archive-action", "default", "pending",
                           idempotency_key="archive-key")

            archive = journal._read_configured_idempotency_archive()
            archive["records"][0]["action_id"] = " padded "
            payload = {key: archive[key] for key in (
                "schema_version", "source_journal_revision", "exported_at",
                "record_count", "records",
            )}
            canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"),
                                   ensure_ascii=True, allow_nan=False).encode("utf-8")
            archive["sha256"] = hashlib.sha256(canonical).hexdigest()
            archive_path.write_text(json.dumps(archive), encoding="utf-8")
            archive_path.chmod(0o600)

            with self.assertRaisesRegex(ValueError, "identifier"):
                journal._write_configured_idempotency_archive(journal._read())


class StartupReconciliationArchiveSynchronizationTests(unittest.TestCase):
    def test_reconcile_startup_updates_configured_idempotency_archive(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            active = root / "runtime" / "active.json"
            archive_path = root / "external" / "idempotency.json"
            archive_path.parent.mkdir(mode=0o700)
            bootstrap = ActionInvocationJournal(active)
            empty_export = bootstrap.export_idempotency_archive()
            bootstrap.idempotency_archive_path = archive_path
            bootstrap.bootstrap_configured_idempotency_archive(empty_export)
            journal = ActionInvocationJournal(active, idempotency_archive_path=archive_path)
            journal.record("archive-job-1", "archive-action", "default", "pending",
                           idempotency_key="event-key-1")
            journal.record("archive-job-1", "archive-action", "default", "running")
            recovered = journal.reconcile_startup()
            self.assertEqual(recovered["status"], "recovered")
            self.assertEqual(recovered["interrupted_count"], 1)

            archive = journal._read_configured_idempotency_archive()
            self.assertEqual(archive["record_count"], 1)
            self.assertEqual(archive["records"][0]["idempotency_key"], "event-key-1")
            self.assertEqual(archive["records"][0]["status"], "interrupted")
            self.assertEqual(archive["records"][0]["job_id"], "archive-job-1")
            self.assertEqual(
                journal.find_by_idempotency_key("event-key-1")["status"],
                "interrupted",
            )


class CorruptJournalEvidenceDirectoryCloseTests(unittest.TestCase):
    def test_directory_close_failure_is_not_retried_after_ownership_release(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "corrupt-journal.json"
            source.write_bytes(b'{"schema_version":1,"revision":0,"records":[]}')
            recovery = root / "journal-recovery"
            real_open, real_close = os.open, os.close
            directory_fd = None
            close_attempts = 0

            def capture_directory(path, flags, *args, **kwargs):
                nonlocal directory_fd
                fd = real_open(path, flags, *args, **kwargs)
                if Path(path) == recovery:
                    directory_fd = fd
                return fd

            def close_directory_then_raise(fd):
                nonlocal close_attempts
                if fd == directory_fd:
                    close_attempts += 1
                    real_close(fd)
                    raise OSError("injected pinned directory close failure")
                return real_close(fd)

            with patch.object(journal_module.os, "open", side_effect=capture_directory):
                with patch.object(journal_module.os, "close", side_effect=close_directory_then_raise):
                    result = preserve_corrupt_journal_evidence(source)

            self.assertEqual(close_attempts, 1)
            self.assertEqual(result["status"], "not_preserved")
            self.assertEqual(len(list(recovery.glob("*.evidence"))), 1)


class CorruptJournalEvidenceDirectoryPinningTests(unittest.TestCase):
    def test_replaced_recovery_path_cannot_redirect_evidence_copy(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "corrupt-journal.json"
            source.write_bytes(b'{"schema_version":1,"revision":0,"records":[]}')
            recovery = root / "journal-recovery"
            recovery.mkdir(mode=0o700)
            pinned_location = root / "journal-recovery-pinned"
            outside = root / "outside"
            outside.mkdir(mode=0o700)
            real_open = os.open
            swapped = False

            def swap_recovery_path_after_pinning(path, flags, *args, **kwargs):
                nonlocal swapped
                if Path(path) == source and not swapped:
                    recovery.rename(pinned_location)
                    recovery.symlink_to(outside, target_is_directory=True)
                    swapped = True
                return real_open(path, flags, *args, **kwargs)

            with patch.object(journal_module.os, "open", side_effect=swap_recovery_path_after_pinning):
                result = preserve_corrupt_journal_evidence(source)

            self.assertTrue(swapped)
            self.assertEqual(result["status"], "preserved")
            copied = pinned_location / result["filename"]
            self.assertTrue(copied.is_file())
            self.assertEqual(copied.read_bytes(), source.read_bytes())
            self.assertEqual(list(outside.iterdir()), [])


class CorruptJournalEvidenceSourceStabilityTests(unittest.TestCase):
    @unittest.skipUnless(os.name == "posix" and hasattr(os, "fchmod"),
                         "POSIX descriptor metadata checks required")
    def test_source_mode_change_during_copy_rejects_evidence(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "corrupt-journal.json"
            original = b'{"schema_version":1,"revision":0,"records":[]}'
            source.write_bytes(original)
            real_open, real_read = os.open, os.read
            source_fd = None

            def capture_source_open(path, flags, *args, **kwargs):
                nonlocal source_fd
                fd = real_open(path, flags, *args, **kwargs)
                if Path(path) == source:
                    source_fd = fd
                return fd

            def change_source_mode_after_read(fd, size):
                data = real_read(fd, size)
                if fd == source_fd:
                    os.fchmod(fd, 0o400)
                return data

            with patch.object(journal_module.os, "open", side_effect=capture_source_open):
                with patch.object(journal_module.os, "read", side_effect=change_source_mode_after_read):
                    result = preserve_corrupt_journal_evidence(source)

            self.assertEqual(result["status"], "not_preserved")
            self.assertEqual(source.read_bytes(), original)
            self.assertFalse((root / "journal-recovery").exists())




class CorruptJournalEvidenceSourceCloseTests(unittest.TestCase):
    def test_source_read_error_is_not_masked_by_descriptor_close_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "corrupt-journal.json"
            original = b'{"schema_version":1,"revision":0,"records":[]}'
            source.write_bytes(original)
            real_open, real_close = os.open, os.close
            source_fd = None
            close_attempts = 0

            def capture_source_open(path, flags, *args, **kwargs):
                nonlocal source_fd
                fd = real_open(path, flags, *args, **kwargs)
                if Path(path) == source:
                    source_fd = fd
                return fd

            def fail_source_read(fd, size):
                if fd == source_fd:
                    raise ValueError("injected source read validation failure")
                return os.read(fd, size)

            def close_source_then_raise(fd):
                nonlocal close_attempts
                if fd == source_fd:
                    close_attempts += 1
                    real_close(fd)
                    raise OSError("injected source descriptor close failure")
                return real_close(fd)

            with patch.object(journal_module.os, "open", side_effect=capture_source_open):
                with patch.object(journal_module.os, "read", side_effect=fail_source_read):
                    with patch.object(journal_module.os, "close", side_effect=close_source_then_raise):
                        result = preserve_corrupt_journal_evidence(source)

            self.assertEqual(result["status"], "not_preserved")
            self.assertEqual(result["category"], "source_unsafe")
            self.assertEqual(close_attempts, 1)
            self.assertEqual(source.read_bytes(), original)
            recovery = root / "journal-recovery"
            self.assertTrue(not recovery.exists() or list(recovery.iterdir()) == [])


class CorruptJournalEvidenceDestinationCloseTests(unittest.TestCase):
    def test_destination_write_error_is_not_masked_by_descriptor_close_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "corrupt-journal.json"
            source.write_bytes(b'{"schema_version":1,"revision":0,"records":[]}')
            real_open, real_write, real_close = os.open, os.write, os.close
            destination_fd = None
            close_attempts = 0

            def capture_destination_open(path, flags, *args, **kwargs):
                nonlocal destination_fd
                fd = real_open(path, flags, *args, **kwargs)
                if kwargs.get("dir_fd") is not None:
                    destination_fd = fd
                return fd

            def fail_destination_write(fd, data):
                if fd == destination_fd:
                    raise OSError("injected evidence write failure")
                return real_write(fd, data)

            def close_destination_then_raise(fd):
                nonlocal close_attempts
                if fd == destination_fd:
                    close_attempts += 1
                    real_close(fd)
                    raise OSError("injected destination descriptor close failure")
                return real_close(fd)

            with patch.object(journal_module.os, "open", side_effect=capture_destination_open):
                with patch.object(journal_module.os, "write", side_effect=fail_destination_write):
                    with patch.object(journal_module.os, "close", side_effect=close_destination_then_raise):
                        result = preserve_corrupt_journal_evidence(source)

            self.assertEqual(result["status"], "not_preserved")
            self.assertEqual(result["category"], "preservation_failed")
            self.assertEqual(close_attempts, 1)
            self.assertEqual(list((root / "journal-recovery").iterdir()), [])
            self.assertEqual(source.read_bytes(), b'{"schema_version":1,"revision":0,"records":[]}')


class ActionInvocationJournalTests(unittest.TestCase):
    def test_independent_journal_instances_serialize_concurrent_transitions(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "invocations.json"
            stores = [ActionInvocationJournal(path) for _ in range(8)]

            def record_batch(index):
                store = stores[index]
                for offset in range(20):
                    job_id = f"worker-{index}-job-{offset}"
                    store.record(job_id, f"action-{index}", "default", "pending")
                    store.record(job_id, f"action-{index}", "default", "running")
                    store.record(job_id, f"action-{index}", "default", "completed")

            with ThreadPoolExecutor(max_workers=len(stores)) as executor:
                list(executor.map(record_batch, range(len(stores))))

            snapshot = ActionInvocationJournal(path).snapshot()
            self.assertEqual(snapshot["status"], "healthy")
            self.assertEqual(snapshot["retained"], 160)
            self.assertEqual({item["status"] for item in snapshot["records"]}, {"completed"})
            self.assertEqual(len({item["job_id"] for item in snapshot["records"]}), 160)

    def test_records_lifecycle_without_arguments_or_configuration(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "invocations.json"
            journal = ActionInvocationJournal(path)
            journal.record("job-1", "action-1", "default", "pending")
            journal.record("job-1", "action-1", "default", "running")
            journal.record("job-1", "action-1", "default", "completed")
            snapshot = journal.snapshot()
            self.assertEqual([r["status"] for r in snapshot["records"]], ["completed"])
            self.assertNotIn("arguments", path.read_text())
            if os.name == "posix":
                self.assertEqual(path.stat().st_mode & 0o777, 0o600)

    def test_startup_recovery_preserves_timestamp_order_when_clock_moves_backwards(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "invocations.json"
            with patch.object(journal_module, "_now", return_value="2099-01-01T00:00:00.000Z"):
                first = ActionInvocationJournal(path)
                first.record("future-job", "action", "default", "pending")
            with patch.object(journal_module, "_now", return_value="2000-01-01T00:00:00.000Z"):
                restarted = ActionInvocationJournal(path)
            record = next(item for item in restarted.snapshot()["records"]
                          if item["job_id"] == "future-job")
            self.assertEqual(record["status"], "interrupted")
            self.assertEqual(record["updated_at"], "2099-01-01T00:00:00.000Z")
            # A second process can still strictly read the recovered document.
            self.assertEqual(ActionInvocationJournal(path).snapshot()["status"], "healthy")


    def test_startup_marks_pending_and_running_interrupted_without_replay(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "invocations.json"
            first = ActionInvocationJournal(path)
            first.record("pending-1", "a", "default", "pending")
            first.record("running-1", "b", "alerts", "pending")
            first.record("running-1", "b", "alerts", "running")
            first.record("done-1", "c", "default", "pending")
            first.record("done-1", "c", "default", "running")
            first.record("done-1", "c", "default", "completed")
            restarted = ActionInvocationJournal(path)
            snap = restarted.snapshot()
            states = {r["job_id"]: r["status"] for r in snap["records"]}
            self.assertEqual(states["pending-1"], "interrupted")
            self.assertEqual(states["running-1"], "interrupted")
            self.assertEqual(states["done-1"], "completed")
            self.assertFalse(snap["recovery"]["replayed"])
            self.assertEqual(snap["recovery"]["interrupted_count"], 2)
            self.assertTrue(snap["recovery"]["initialization_complete"])
            self.assertTrue(snap["recovery"]["initialized_at"])
            self.assertEqual(snap["recovery"]["status"], "recovered")

    def test_rejects_invalid_transitions_and_mutating_terminal_records(self):
        with tempfile.TemporaryDirectory() as directory:
            journal = ActionInvocationJournal(Path(directory) / "journal.json")
            with self.assertRaises(ValueError):
                journal.record("x", "a", "default", "running")
            journal.record("x", "a", "default", "pending")
            journal.record("x", "a", "default", "running")
            journal.record("x", "a", "default", "failed")
            with self.assertRaises(ValueError):
                journal.record("x", "a", "default", "completed")

    def test_rejects_symlink_and_permissive_existing_file(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / "target.json"
            target.write_text(json.dumps({"schema_version": 1, "revision": 0, "records": []}))
            link = root / "link.json"
            try:
                link.symlink_to(target)
            except (OSError, NotImplementedError):
                self.skipTest("Symlinks unavailable")
            with self.assertRaises(ValueError):
                ActionInvocationJournal(link)
            if os.name == "posix":
                target.chmod(0o644)
                with self.assertRaises(PermissionError):
                    ActionInvocationJournal(target)




    def test_pending_invocation_can_be_marked_failed_before_runner_start(self):
        with tempfile.TemporaryDirectory() as directory:
            journal = ActionInvocationJournal(Path(directory) / "journal.json")
            journal.record("not-started", "action-a", "default", "pending")
            result = journal.record("not-started", "action-a", "default", "failed")
            self.assertEqual(result["status"], "failed")

    def test_operator_acknowledgement_is_metadata_only_and_never_replays(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "journal.json"
            journal = ActionInvocationJournal(path)
            journal.record("interrupted-1", "action-a", "default", "pending")
            restarted = ActionInvocationJournal(path)
            result = restarted.acknowledge_interrupted(["interrupted-1"])
            self.assertEqual(result["acknowledged"], ["interrupted-1"])
            self.assertFalse(result["replayed"])
            record = restarted.snapshot()["records"][0]
            self.assertEqual(record["status"], "interrupted")
            self.assertTrue(record["acknowledged_at"])
            repeated = restarted.acknowledge_interrupted(["interrupted-1"])
            self.assertEqual(repeated["revision"], result["revision"])
            self.assertEqual(ActionInvocationJournal(path).snapshot()["records"][0]["status"], "interrupted")

    def test_acknowledgement_rejects_noncanonical_job_identifiers(self):
        with tempfile.TemporaryDirectory() as directory:
            journal = ActionInvocationJournal(Path(directory) / "journal.json")
            for invalid in (" padded ", "bad\u0085id", "bad\ud800id"):
                with self.subTest(job_id=repr(invalid)):
                    with self.assertRaises(ValueError):
                        journal.acknowledge_interrupted([invalid])


    def test_operator_cannot_acknowledge_non_interrupted_or_unknown_invocations(self):
        with tempfile.TemporaryDirectory() as directory:
            journal = ActionInvocationJournal(Path(directory) / "journal.json")
            journal.record("pending-1", "action-a", "default", "pending")
            with self.assertRaises(ValueError):
                journal.acknowledge_interrupted(["pending-1"])
            with self.assertRaises(ValueError):
                journal.acknowledge_interrupted(["missing"])


    def test_retention_prunes_terminal_records_before_active_records(self):
        with tempfile.TemporaryDirectory() as directory:
            journal = ActionInvocationJournal(Path(directory) / "journal.json", max_records=2)
            journal.record("active", "action-a", "default", "pending")
            journal.record("finished", "action-b", "default", "pending")
            journal.record("finished", "action-b", "default", "running")
            journal.record("finished", "action-b", "default", "completed")
            journal.record("new", "action-c", "default", "pending")
            records = journal.snapshot()["records"]
            self.assertEqual({item["job_id"] for item in records}, {"active", "new"})
            self.assertEqual(next(item for item in records if item["job_id"] == "active")["status"], "pending")

    def test_retention_rejects_new_invocation_when_all_retained_records_are_active(self):
        with tempfile.TemporaryDirectory() as directory:
            journal = ActionInvocationJournal(Path(directory) / "journal.json", max_records=2)
            journal.record("active-a", "action-a", "default", "pending")
            journal.record("active-b", "action-b", "default", "pending")
            with self.assertRaises(ValueError):
                journal.record("active-c", "action-c", "default", "pending")
            self.assertEqual(journal.snapshot()["retained"], 2)



    def test_atomic_replace_failure_preserves_previous_durable_record(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "journal.json"
            journal = ActionInvocationJournal(path)
            journal.record("job-1", "action-a", "default", "pending")
            with patch("action_invocation_journal.os.replace", side_effect=OSError("replace failed")):
                with self.assertRaises(OSError):
                    journal.record("job-1", "action-a", "default", "running")
            recovered = ActionInvocationJournal(path)
            records = recovered.snapshot()["records"]
            self.assertEqual(records[0]["status"], "interrupted")
            self.assertFalse(recovered.snapshot()["recovery"]["replayed"])

    def test_directory_fsync_failure_after_replace_is_recovered_as_interrupted(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "journal.json"
            journal = ActionInvocationJournal(path)
            journal.record("job-1", "action-a", "default", "pending")
            real_fsync = os.fsync
            calls = {"count": 0}
            def fail_directory_sync(fd):
                calls["count"] += 1
                if calls["count"] == 2:
                    raise OSError("directory sync failed")
                return real_fsync(fd)
            with patch("action_invocation_journal.os.fsync", side_effect=fail_directory_sync):
                with self.assertRaises(OSError):
                    journal.record("job-1", "action-a", "default", "running")
            recovered = ActionInvocationJournal(path)
            record = recovered.snapshot()["records"][0]
            self.assertEqual(record["status"], "interrupted")
            self.assertFalse(recovered.snapshot()["recovery"]["replayed"])

    def test_file_fsync_failure_does_not_replace_previous_record(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "journal.json"
            journal = ActionInvocationJournal(path)
            journal.record("job-1", "action-a", "default", "pending")
            with patch("action_invocation_journal.os.fsync", side_effect=OSError("file sync failed")):
                with self.assertRaises(OSError):
                    journal.record("job-1", "action-a", "default", "running")
            recovered = ActionInvocationJournal(path)
            record = recovered.snapshot()["records"][0]
            self.assertEqual(record["status"], "interrupted")
            self.assertFalse(recovered.snapshot()["recovery"]["replayed"])



    def test_unavailable_journal_snapshot_exposes_safe_failure_category(self):
        from action_invocation_journal import UnavailableActionInvocationJournal
        journal = UnavailableActionInvocationJournal("storage_unavailable")
        snapshot = journal.snapshot()
        self.assertEqual(snapshot["status"], "unavailable")
        self.assertEqual(snapshot["category"], "storage_unavailable")
        self.assertEqual(snapshot["recovery"]["status"], "unavailable")
        self.assertFalse(snapshot["recovery"]["replayed"])
        self.assertEqual(snapshot["records"], [])



if __name__ == "__main__":
    unittest.main()



class InterruptedRestoreTemporaryDiagnosticsTests(unittest.TestCase):
    def test_inventory_close_error_does_not_escape_diagnostics(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            orphan = root / ".action-invocations-restore-close.tmp"
            orphan.write_bytes(b"evidence")
            real_close = os.close

            def close_then_report_error(fd):
                real_close(fd)
                raise OSError("injected close diagnostic")

            with patch.object(journal_module.os, "close", side_effect=close_then_report_error):
                inventory = journal_module.inspect_interrupted_restore_temps(root)

            self.assertEqual(inventory["status"], "detected")
            self.assertEqual(inventory["count"], 1)
            self.assertEqual(inventory["items"][0]["filename"], orphan.name)

    def test_other_inventory_close_errors_do_not_escape_diagnostics(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            recovery = root / "journal-recovery"
            recovery.mkdir(mode=0o700)
            inspectors = (
                (journal_module.inspect_interrupted_candidate_temps, recovery),
                (journal_module.inspect_unverified_evidence_files, recovery),
                (journal_module.inspect_pre_restore_backups, recovery),
            )
            real_close = os.close

            def close_then_report_error(fd):
                real_close(fd)
                raise OSError("injected close diagnostic")

            for inspector, target in inspectors:
                with self.subTest(inspector=inspector.__name__):
                    with patch.object(journal_module.os, "close", side_effect=close_then_report_error):
                        inventory = inspector(target)
                    self.assertIn(inventory["status"], ("clear", "detected", "unavailable"))
                    self.assertEqual(inventory["count"], len(inventory["items"]))
                    self.assertLessEqual(inventory["count"], 16)

    def test_inventory_classifies_symlink_without_following_target(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / "target"
            target.write_bytes(b"private target")
            orphan = root / ".action-invocations-restore-link.tmp"
            try:
                orphan.symlink_to(target)
            except (OSError, NotImplementedError):
                self.skipTest("Symlinks unavailable")
            inventory = journal_module.inspect_interrupted_restore_temps(root)
            self.assertEqual(inventory["items"][0]["category"], "not_regular")
            self.assertIsNone(inventory["items"][0]["size_bytes"])
            self.assertEqual(target.read_bytes(), b"private target")

    def test_inventory_rejects_symlinked_directory_without_scanning_target(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / "target"
            target.mkdir(mode=0o700)
            orphan = target / ".action-invocations-restore-hidden.tmp"
            orphan.write_bytes(b"must not be inventoried")
            linked = root / "linked"
            try:
                linked.symlink_to(target, target_is_directory=True)
            except (OSError, NotImplementedError):
                self.skipTest("Directory symlinks unavailable")

            inventory = journal_module.inspect_interrupted_restore_temps(linked)

            self.assertEqual(
                inventory,
                {"status": "unavailable", "count": 0, "items": [], "truncated": False},
            )
            self.assertEqual(orphan.read_bytes(), b"must not be inventoried")

    def test_inventory_classifies_oversized_file_from_metadata_only(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            orphan = root / ".action-invocations-restore-large.tmp"
            orphan.write_bytes(b"x" * (journal_module.MAX_BYTES + 1))
            inventory = journal_module.inspect_interrupted_restore_temps(root)
            self.assertEqual(inventory["items"][0]["category"], "oversized")
            self.assertEqual(inventory["items"][0]["size_bytes"], journal_module.MAX_BYTES + 1)

    def test_inventory_ignores_regular_invocation_temporary_files(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            unrelated = root / ".action-invocations-write.tmp"
            unrelated.write_bytes(b"not a restore temp")
            inventory = journal_module.inspect_interrupted_restore_temps(root)
            self.assertEqual(inventory, {"status": "clear", "count": 0, "items": [], "truncated": False})
            self.assertTrue(unrelated.exists())

    def test_inventory_reports_directory_scan_failure_without_guessing(self):
        with patch.object(journal_module.os, "scandir", side_effect=PermissionError("denied")):
            inventory = journal_module.inspect_interrupted_restore_temps("/unavailable")
        self.assertEqual(inventory, {"status": "unavailable", "count": 0, "items": [], "truncated": False})

    def test_unavailable_journal_retains_bounded_artifact_inventory(self):
        inventory = {"status": "detected", "count": 1, "items": [
            {"filename": ".action-invocations-restore-crash.tmp", "size_bytes": 10, "category": "unverified"}
        ]}
        journal = journal_module.UnavailableActionInvocationJournal("storage_unavailable", recovery_artifacts=inventory)
        recovery = journal.snapshot()["recovery"]["orphaned_restore_temps"]
        self.assertEqual(recovery, inventory)
    def test_startup_reports_orphaned_restore_temp_without_modifying_it(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            orphan = root / ".action-invocations-restore-crash.tmp"
            payload = b'{"partial":"restore"}'
            orphan.write_bytes(payload)
            if os.name == "posix":
                orphan.chmod(0o600)
            journal = ActionInvocationJournal(root / "native_action_invocations.json")
            recovery = journal.snapshot()["recovery"]["orphaned_restore_temps"]
            self.assertEqual(recovery["status"], "detected")
            self.assertEqual(recovery["count"], 1)
            self.assertEqual(recovery["items"][0]["filename"], orphan.name)
            self.assertEqual(recovery["items"][0]["category"], "unverified")
            self.assertEqual(orphan.read_bytes(), payload)

    def test_startup_bounds_orphan_restore_temp_inventory(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for index in range(20):
                (root / f".action-invocations-restore-{index}.tmp").write_bytes(b"x")
            journal = ActionInvocationJournal(root / "native_action_invocations.json")
            recovery = journal.snapshot()["recovery"]["orphaned_restore_temps"]
            self.assertEqual(recovery["count"], 16)
            self.assertEqual(len(recovery["items"]), 16)
            self.assertTrue(recovery["truncated"])


class JournalRecoveryBoundedReadTests(unittest.TestCase):
    def test_evidence_inspection_stops_when_file_grows_past_limit(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            recovery = root / "journal-recovery"
            recovery.mkdir(mode=0o700)
            candidate = recovery / "native_action_invocations-test.candidate"
            candidate.write_text(json.dumps({"schema_version": 1, "revision": 0, "records": []}))
            if os.name == "posix":
                candidate.chmod(0o600)
            with patch.object(journal_module.os, "read", return_value=b"x" * (journal_module.MAX_BYTES + 1)):
                with self.assertRaises(ValueError):
                    journal_module.inspect_journal_evidence(root, candidate.name)

    def test_active_preview_read_is_bounded_when_file_grows(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            recovery = root / "journal-recovery"
            recovery.mkdir(mode=0o700)
            candidate = recovery / "native_action_invocations-test.candidate"
            candidate.write_text(json.dumps({"schema_version": 1, "revision": 0, "records": []}))
            if os.name == "posix":
                candidate.chmod(0o600)
            active = root / "native_action_invocations.json"
            active.write_text(json.dumps({"schema_version": 1, "revision": 0, "records": []}))
            if os.name == "posix":
                active.chmod(0o600)
            original_read = os.read
            calls = {"count": 0}
            def bounded_growth_read(fd, size):
                calls["count"] += 1
                if calls["count"] == 1:
                    return original_read(fd, size)
                return b"x" * (journal_module.MAX_BYTES + 1)
            with patch.object(journal_module.os, "read", side_effect=bounded_growth_read):
                with self.assertRaises(ValueError):
                    journal_module.journal_restore_preview(root, active, candidate.name)

class InterruptedCandidateTemporaryDiagnosticsTests(unittest.TestCase):
    def test_inventory_reports_candidate_temp_without_opening_or_modifying_it(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            recovery = root / "journal-recovery"
            recovery.mkdir(mode=0o700)
            orphan = recovery / ".native-action-invocation-candidate-crash.tmp"
            payload = b'{"partial":"candidate"}'
            orphan.write_bytes(payload)
            if os.name == "posix":
                orphan.chmod(0o600)
            inventory = journal_module.inspect_interrupted_candidate_temps(recovery)
            self.assertEqual(inventory["status"], "detected")
            self.assertEqual(inventory["items"][0]["filename"], orphan.name)
            self.assertEqual(inventory["items"][0]["category"], "unverified")
            self.assertEqual(orphan.read_bytes(), payload)

    def test_missing_recovery_directory_is_a_clear_inventory(self):
        with tempfile.TemporaryDirectory() as directory:
            missing = Path(directory) / "journal-recovery"
            inventory = journal_module.inspect_interrupted_candidate_temps(missing)
            self.assertEqual(inventory, {"status": "clear", "count": 0, "items": [], "truncated": False})

    def test_inventory_ignores_published_candidates_and_unrelated_files(self):
        with tempfile.TemporaryDirectory() as directory:
            recovery = Path(directory)
            (recovery / "native_action_invocations-valid.candidate").write_bytes(b"candidate")
            (recovery / ".native-action-invocation-other.tmp").write_bytes(b"unrelated")
            inventory = journal_module.inspect_interrupted_candidate_temps(recovery)
            self.assertEqual(inventory, {"status": "clear", "count": 0, "items": [], "truncated": False})

    def test_inventory_classifies_symlinks_without_following_them(self):
        with tempfile.TemporaryDirectory() as directory:
            recovery = Path(directory)
            target = recovery / "target"
            target.write_bytes(b"do not read")
            orphan = recovery / ".native-action-invocation-candidate-link.tmp"
            try:
                orphan.symlink_to(target)
            except (OSError, NotImplementedError):
                self.skipTest("Symlinks unavailable")
            inventory = journal_module.inspect_interrupted_candidate_temps(recovery)
            self.assertEqual(inventory["items"][0]["category"], "not_regular")
            self.assertIsNone(inventory["items"][0]["size_bytes"])
            self.assertEqual(target.read_bytes(), b"do not read")

    def test_inventory_rejects_symlinked_recovery_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            actual = root / "actual"
            actual.mkdir(mode=0o700)
            (actual / ".native-action-invocation-candidate-hidden.tmp").write_bytes(b"private")
            link = root / "journal-recovery"
            try:
                link.symlink_to(actual, target_is_directory=True)
            except (OSError, NotImplementedError):
                self.skipTest("Directory symlinks unavailable")
            inventory = journal_module.inspect_interrupted_candidate_temps(link)
            self.assertEqual(inventory, {"status": "unavailable", "count": 0, "items": [], "truncated": False})

    @unittest.skipUnless(os.name == "posix", "POSIX directory permissions required")
    def test_inventory_rejects_recovery_directory_with_broad_permissions(self):
        with tempfile.TemporaryDirectory() as directory:
            recovery = Path(directory) / "journal-recovery"
            recovery.mkdir(mode=0o700)
            recovery.chmod(0o755)
            try:
                inventory = journal_module.inspect_interrupted_candidate_temps(recovery)
                self.assertEqual(inventory["status"], "unavailable")
            finally:
                recovery.chmod(0o700)

    def test_inventory_is_bounded_and_signals_truncation(self):
        with tempfile.TemporaryDirectory() as directory:
            recovery = Path(directory)
            for index in range(20):
                (recovery / f".native-action-invocation-candidate-{index}.tmp").write_bytes(b"x")
            inventory = journal_module.inspect_interrupted_candidate_temps(recovery)
            self.assertEqual(inventory["count"], 16)
            self.assertTrue(inventory["truncated"])

    def test_startup_includes_candidate_temp_inventory(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            recovery = root / "journal-recovery"
            recovery.mkdir(mode=0o700)
            orphan = recovery / ".native-action-invocation-candidate-crash.tmp"
            orphan.write_bytes(b"partial")
            snapshot = ActionInvocationJournal(root / "native_action_invocations.json").snapshot()
            self.assertEqual(snapshot["recovery"]["orphaned_candidate_temps"]["items"][0]["filename"], orphan.name)


class JournalStartupStatusTests(unittest.TestCase):
    def test_clean_startup_is_explicitly_reported_as_completed(self):
        with tempfile.TemporaryDirectory() as directory:
            snapshot = ActionInvocationJournal(Path(directory) / "empty.json").snapshot()
            self.assertEqual(snapshot["status"], "healthy")
            self.assertTrue(snapshot["recovery"]["initialization_complete"])
            self.assertEqual(snapshot["recovery"]["status"], "clear")
            self.assertEqual(snapshot["recovery"]["interrupted_count"], 0)
            self.assertFalse(snapshot["recovery"]["replayed"])
            self.assertTrue(snapshot["recovery"]["initialized_at"])


class JournalEvidencePreservationTests(unittest.TestCase):
    def test_invalid_source_is_copied_privately_and_never_modified(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "native_action_invocations.json"
            original = b'{"schema_version":999,"records":[]}'
            source.write_bytes(original)
            result = preserve_corrupt_journal_evidence(source)
            self.assertEqual(result["status"], "preserved")
            evidence = root / "journal-recovery" / result["filename"]
            self.assertEqual(evidence.read_bytes(), original)
            self.assertEqual(source.read_bytes(), original)
            self.assertTrue(result["source_unchanged"])
            if os.name == "posix":
                self.assertEqual(evidence.stat().st_mode & 0o777, 0o600)
                self.assertEqual((root / "journal-recovery").stat().st_mode & 0o777, 0o700)

    def test_oversized_source_is_not_copied_or_changed(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "native_action_invocations.json"
            source.write_bytes(b"x" * (4 * 1024 * 1024 + 1))
            result = preserve_corrupt_journal_evidence(source)
            self.assertEqual(result["status"], "not_preserved")
            self.assertEqual(result["category"], "source_unsafe")
            self.assertEqual(source.stat().st_size, 4 * 1024 * 1024 + 1)
            quarantine = Path(directory) / "journal-recovery"
            self.assertTrue(not quarantine.exists() or list(quarantine.iterdir()) == [])

    def test_symlink_source_is_never_followed_or_copied(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / "target.json"
            target.write_text("sensitive target")
            source = root / "native_action_invocations.json"
            try:
                source.symlink_to(target)
            except (OSError, NotImplementedError):
                self.skipTest("Symlinks unavailable")
            result = preserve_corrupt_journal_evidence(source)
            self.assertEqual(result["status"], "not_preserved")
            self.assertEqual(target.read_text(), "sensitive target")
            quarantine = root / "journal-recovery"
            self.assertTrue(not quarantine.exists() or list(quarantine.iterdir()) == [])


class JournalCandidateAtomicPublicationTests(unittest.TestCase):
    def _fixture(self, root):
        source = root / "source.json"
        # Candidate publication is an atomicity test, not a malformed-schema
        # test: use a structurally valid journal so the visible candidate can
        # also be inspected as a valid restore source.
        source.write_bytes(b'{"schema_version":1,"revision":0,"records":[]}')
        evidence = preserve_corrupt_journal_evidence(source)
        return evidence, root / "journal-recovery"

    def test_partial_candidate_write_never_publishes_candidate(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            evidence, recovery = self._fixture(root)
            real_write = os.write
            calls = {"count": 0}
            def fail_after_partial(fd, data):
                calls["count"] += 1
                if calls["count"] == 1:
                    return real_write(fd, data[:4])
                raise OSError("injected partial candidate write")
            with patch.object(journal_module.os, "write", side_effect=fail_after_partial):
                with self.assertRaises(OSError):
                    create_journal_restore_candidate(root, evidence["filename"])
            self.assertEqual([p.name for p in recovery.iterdir()], [evidence["filename"]])

    def test_fatal_partial_candidate_write_closes_and_removes_hidden_temporary(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            evidence, recovery = self._fixture(root)
            real_write = os.write
            calls = {"count": 0}

            def fail_after_partial(fd, data):
                calls["count"] += 1
                if calls["count"] == 1:
                    return real_write(fd, data[:4])
                raise SystemExit("injected fatal candidate write")

            with patch.object(journal_module.os, "write", side_effect=fail_after_partial):
                with self.assertRaisesRegex(SystemExit, "fatal candidate write"):
                    create_journal_restore_candidate(root, evidence["filename"])
            self.assertEqual([p.name for p in recovery.iterdir()], [evidence["filename"]])
            self.assertEqual(list(recovery.glob(".*.tmp")), [])
            self.assertEqual(list(recovery.glob("*.candidate")), [])

    def test_candidate_file_fsync_failure_cleans_hidden_temporary(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            evidence, recovery = self._fixture(root)
            with patch.object(journal_module.os, "fsync", side_effect=OSError("injected candidate fsync")):
                with self.assertRaises(OSError):
                    create_journal_restore_candidate(root, evidence["filename"])
            self.assertEqual([p.name for p in recovery.iterdir()], [evidence["filename"]])

    def test_candidate_temp_cleanup_failure_is_reported_and_not_published(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            evidence, recovery = self._fixture(root)
            with patch.object(journal_module.os, "fsync", side_effect=OSError("injected candidate fsync")), \
                 patch.object(journal_module.os, "unlink", side_effect=PermissionError("injected cleanup failure")):
                with self.assertRaises(journal_module.JournalCandidateCleanupError) as raised:
                    create_journal_restore_candidate(root, evidence["filename"])
            self.assertTrue(raised.exception.filename.startswith(".native-action-invocation-candidate-"))
            self.assertTrue((recovery / raised.exception.filename).exists())
            self.assertFalse(any(p.name.endswith(".candidate") for p in recovery.iterdir()))

    def test_candidate_rename_failure_cleans_hidden_temporary(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            evidence, recovery = self._fixture(root)
            with patch.object(journal_module.os, "rename", side_effect=OSError("injected publish failure")):
                with self.assertRaises(OSError):
                    create_journal_restore_candidate(root, evidence["filename"])
            self.assertEqual([p.name for p in recovery.iterdir()], [evidence["filename"]])

    def test_directory_sync_failure_reports_complete_visible_candidate(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            evidence, recovery = self._fixture(root)
            real_fsync = os.fsync
            calls = {"count": 0}
            def fail_directory_sync(fd):
                calls["count"] += 1
                if calls["count"] == 2:
                    raise OSError("injected candidate directory fsync")
                return real_fsync(fd)
            with patch.object(journal_module.os, "fsync", side_effect=fail_directory_sync):
                with self.assertRaises(journal_module.JournalCandidateDurabilityUncertain) as raised:
                    create_journal_restore_candidate(root, evidence["filename"])
            candidate = recovery / raised.exception.filename
            self.assertTrue(candidate.exists())
            self.assertEqual(hashlib.sha256(candidate.read_bytes()).hexdigest(), raised.exception.sha256)
            self.assertTrue(journal_module.inspect_journal_evidence(root, raised.exception.filename)["valid"])


class JournalValidatedRestoreTests(unittest.TestCase):
    def _fixture(self, root):
        active = root / "native_action_invocations.json"
        active.write_text("corrupt original")
        source = root / "candidate.json"
        doc = {
            "schema_version": 1,
            "revision": 7,
            "records": [
                {"job_id": "job-pending", "action_id": "action-a", "queue_id": "default",
                 "status": "pending", "created_at": "2026-12-23T10:00:00Z", "updated_at": "2026-12-23T10:00:00Z"},
                {"job_id": "job-done", "action_id": "action-b", "queue_id": "default",
                 "status": "completed", "created_at": "2026-12-23T10:00:00Z", "updated_at": "2026-12-23T10:01:00Z"},
            ],
        }
        original = json.dumps(doc, separators=(",", ":")).encode()
        source.write_bytes(original)
        evidence = preserve_corrupt_journal_evidence(source)
        return active, evidence, original

    def _pinned_directory_fixture(self, root, active_dir):
        active_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
        active = active_dir / "native_action_invocations.json"
        active.write_text("corrupt original")
        source = root / "candidate.json"
        document = {
            "schema_version": 1,
            "revision": 7,
            "records": [
                {"job_id": "job-pending", "action_id": "action-a", "queue_id": "default",
                 "status": "pending", "created_at": "2026-12-23T10:00:00Z", "updated_at": "2026-12-23T10:00:00Z"}
            ],
        }
        source.write_text(json.dumps(document, separators=(",", ":")))
        evidence = preserve_corrupt_journal_evidence(source)
        return active, evidence

    def test_restore_temp_is_removed_when_fatal_initial_file_sync_fails(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            active, evidence, _ = self._fixture(root)
            active_before = active.read_bytes()
            candidate = create_journal_restore_candidate(root, evidence["filename"])
            preview = journal_restore_preview(root, active, candidate["filename"])
            with patch.object(journal_module.os, "fsync", side_effect=SystemExit("fatal restore temp fsync")):
                with self.assertRaisesRegex(SystemExit, "fatal restore temp fsync"):
                    restore_journal_evidence(root, active, candidate["filename"],
                                              preview["sha256"], preview["active_sha256"])
            self.assertEqual(active.read_bytes(), active_before)
            leftovers = [item.name for item in root.iterdir()
                         if item.name.startswith(".action-invocations-restore-")]
            self.assertEqual(leftovers, [])

    def test_restore_temp_is_removed_when_initial_file_sync_fails(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            active, evidence, _ = self._fixture(root)
            active_before = active.read_bytes()
            candidate = create_journal_restore_candidate(root, evidence["filename"])
            preview = journal_restore_preview(root, active, candidate["filename"])
            with patch.object(journal_module.os, "fsync", side_effect=OSError("injected temp fsync failure")):
                with self.assertRaises(OSError):
                    restore_journal_evidence(root, active, candidate["filename"],
                                              preview["sha256"], preview["active_sha256"])
            self.assertEqual(active.read_bytes(), active_before)
            leftovers = [item.name for item in root.iterdir()
                         if item.name.startswith(".action-invocations-restore-")]
            self.assertEqual(leftovers, [])

    def test_restore_temp_descriptor_is_closed_and_temp_removed_when_fchmod_fails(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            active, evidence, _ = self._fixture(root)
            active_before = active.read_bytes()
            candidate = create_journal_restore_candidate(root, evidence["filename"])
            preview = journal_restore_preview(root, active, candidate["filename"])
            with patch.object(journal_module.os, "fchmod", side_effect=OSError("injected chmod failure")):
                with self.assertRaises(OSError):
                    restore_journal_evidence(root, active, candidate["filename"],
                                              preview["sha256"], preview["active_sha256"])
            self.assertEqual(active.read_bytes(), active_before)
            leftovers = [item.name for item in root.iterdir()
                         if item.name.startswith(".action-invocations-restore-")]
            self.assertEqual(leftovers, [])

    def test_restore_reports_temp_name_when_cleanup_itself_fails(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            active, evidence, _ = self._fixture(root)
            active_before = active.read_bytes()
            candidate = create_journal_restore_candidate(root, evidence["filename"])
            preview = journal_restore_preview(root, active, candidate["filename"])
            with patch.object(journal_module.os, "fchmod", side_effect=OSError("injected chmod failure")), \
                 patch.object(journal_module.os, "unlink", side_effect=PermissionError("injected unlink failure")):
                with self.assertRaises(journal_module.JournalRestoreTemporaryCleanupError) as raised:
                    restore_journal_evidence(root, active, candidate["filename"],
                                              preview["sha256"], preview["active_sha256"])
            self.assertTrue(raised.exception.filename.startswith(".action-invocations-restore-"))
            self.assertEqual(raised.exception.operation_error, "OSError")
            self.assertEqual(raised.exception.cleanup_error, "PermissionError")
            self.assertTrue((root / raised.exception.filename).exists())
            self.assertEqual(active.read_bytes(), active_before)

    def test_restore_rename_stays_in_pinned_directory_if_parent_path_is_swapped(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            active_dir = root / "active-data"
            active_dir.mkdir(mode=0o700)
            active, evidence = self._pinned_directory_fixture(root, active_dir)
            candidate = create_journal_restore_candidate(root, evidence["filename"])
            preview = journal_restore_preview(root, active, candidate["filename"])
            attacker_dir = root / "attacker-data"
            attacker_dir.mkdir(mode=0o700)
            attacker_active = attacker_dir / active.name
            attacker_active.write_bytes(b"attacker-controlled journal")
            held_dir = root / "active-data-held"
            real_replace = os.replace
            swapped = {"done": False}

            def swap_parent_then_replace(src, dst, **kwargs):
                if not swapped["done"]:
                    os.rename(active_dir, held_dir)
                    active_dir.symlink_to(attacker_dir, target_is_directory=True)
                    swapped["done"] = True
                return real_replace(src, dst, **kwargs)

            with patch.object(journal_module.os, "replace", side_effect=swap_parent_then_replace):
                result = restore_journal_evidence(root, active, candidate["filename"],
                                                   preview["sha256"], preview["active_sha256"])
            self.assertTrue(result["restored"])
            self.assertEqual(attacker_active.read_bytes(), b"attacker-controlled journal")
            installed = json.loads((held_dir / active.name).read_text())
            self.assertEqual(installed["records"][0]["status"], "interrupted")
            self.assertTrue((root / "journal-recovery" / result["active_backup"]["filename"]).exists())

    def test_restore_forensic_backup_stays_in_pinned_recovery_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            active_dir = root / "active-data"
            active, evidence = self._pinned_directory_fixture(root, active_dir)
            candidate = create_journal_restore_candidate(root, evidence["filename"])
            preview = journal_restore_preview(root, active, candidate["filename"])
            recovery = root / "journal-recovery"
            held_recovery = root / "journal-recovery-held"
            attacker_recovery = root / "attacker-recovery"
            attacker_recovery.mkdir(mode=0o700)
            real_open = os.open
            calls = {"recovery_directory": 0}
            swapped = {"done": False}

            def swap_recovery_path_after_open(path, flags, *args, **kwargs):
                is_recovery_directory = (
                    isinstance(path, (str, Path)) and Path(path) == recovery
                    and bool(flags & getattr(os, "O_DIRECTORY", 0))
                )
                if is_recovery_directory:
                    calls["recovery_directory"] += 1
                fd = real_open(path, flags, *args, **kwargs)
                if is_recovery_directory and calls["recovery_directory"] == 3 and not swapped["done"]:
                    os.rename(recovery, held_recovery)
                    recovery.symlink_to(attacker_recovery, target_is_directory=True)
                    swapped["done"] = True
                return fd

            with patch.object(journal_module.os, "open", side_effect=swap_recovery_path_after_open):
                result = restore_journal_evidence(root, active, candidate["filename"],
                                                  preview["sha256"], preview["active_sha256"])
            self.assertTrue(result["restored"])
            self.assertTrue(swapped["done"])
            self.assertTrue((held_recovery / result["active_backup"]["filename"]).exists())
            self.assertEqual(list(attacker_recovery.iterdir()), [])

    def test_restore_rejects_symlinked_active_parent_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            real_dir = root / "real-data"
            real_dir.mkdir(mode=0o700)
            active, evidence = self._pinned_directory_fixture(root, real_dir)
            candidate = create_journal_restore_candidate(root, evidence["filename"])
            preview = journal_restore_preview(root, active, candidate["filename"])
            linked_dir = root / "linked-data"
            linked_dir.symlink_to(real_dir, target_is_directory=True)
            linked_active = linked_dir / active.name
            with self.assertRaises(OSError):
                restore_journal_evidence(root, linked_active, candidate["filename"],
                                         preview["sha256"], preview["active_sha256"])
            self.assertTrue(active.exists())

    def test_preview_and_confirmed_restore_mark_active_records_interrupted(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            active, evidence, original = self._fixture(root)
            candidate = create_journal_restore_candidate(root, evidence["filename"])
            preview = journal_restore_preview(root, active, candidate["filename"])
            self.assertTrue(preview["valid"])
            self.assertEqual(preview["status_counts"]["pending"], 1)
            self.assertEqual(preview["active_outcomes_to_mark_interrupted"], 1)
            result = restore_journal_evidence(root, active, candidate["filename"],
                                               preview["sha256"], preview["active_sha256"])
            self.assertTrue(result["restart_required"])
            self.assertFalse(result["replayed"])
            self.assertEqual(result["interrupted_count"], 1)
            installed_bytes = active.read_bytes()
            self.assertEqual(result["sha256"], hashlib.sha256(installed_bytes).hexdigest())
            self.assertNotEqual(result["sha256"], preview["sha256"])
            restored = json.loads(installed_bytes)
            self.assertEqual(restored["records"][0]["status"], "interrupted")
            self.assertEqual(restored["records"][1]["status"], "completed")
            self.assertEqual((root / "journal-recovery" / evidence["filename"]).read_bytes(), original)
            self.assertIsNotNone(result["active_backup"])
            active_backup = root / "journal-recovery" / result["active_backup"]["filename"]
            self.assertEqual(active_backup.read_bytes(), b"corrupt original")
            self.assertEqual(result["active_backup"]["sha256"], hashlib.sha256(b"corrupt original").hexdigest())
            self.assertEqual(stat.S_IMODE(active_backup.stat().st_mode), 0o600)
            restarted = ActionInvocationJournal(active).snapshot()
            self.assertEqual(restarted["recovery"]["status"], "clear")
            self.assertEqual(restarted["records"][0]["status"], "interrupted")

    def test_parent_directory_fsync_failure_reports_visible_replacement_and_backup(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            active, evidence, _ = self._fixture(root)
            original_active = active.read_bytes()
            candidate = create_journal_restore_candidate(root, evidence["filename"])
            preview = journal_restore_preview(root, active, candidate["filename"])
            real_fsync = os.fsync
            calls = {"count": 0}

            def fail_target_directory_sync(fd):
                calls["count"] += 1
                if calls["count"] == 4:
                    raise OSError("injected target directory fsync failure")
                return real_fsync(fd)

            with patch.object(journal_module.os, "fsync", side_effect=fail_target_directory_sync):
                with self.assertRaises(journal_module.JournalRestoreDurabilityUncertain) as raised:
                    restore_journal_evidence(root, active, candidate["filename"],
                                             preview["sha256"], preview["active_sha256"])

            error = raised.exception
            self.assertEqual(error.filename, candidate["filename"])
            self.assertTrue(error.sha256)
            self.assertIsNotNone(error.active_backup)
            backup = root / "journal-recovery" / error.active_backup["filename"]
            self.assertEqual(backup.read_bytes(), original_active)
            self.assertEqual(error.active_backup["sha256"], hashlib.sha256(original_active).hexdigest())
            restored = json.loads(active.read_text())
            self.assertEqual(restored["records"][0]["status"], "interrupted")
            self.assertNotEqual(active.read_bytes(), original_active)

    def test_fatal_active_backup_read_error_survives_fatal_descriptor_close(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            active, evidence, _ = self._fixture(root)
            active_bytes = active.read_bytes()
            real_close = os.close
            calls = {"count": 0}

            def close_then_fail(fd):
                calls["count"] += 1
                real_close(fd)
                if calls["count"] == 1:
                    raise KeyboardInterrupt("secondary close failure")

            with patch.object(journal_module.os, "read", side_effect=SystemExit("primary backup read failure")), \
                 patch.object(journal_module.os, "close", side_effect=close_then_fail):
                with self.assertRaisesRegex(SystemExit, "primary backup read failure"):
                    journal_module._preserve_active_journal_snapshot(
                        active, root, hashlib.sha256(active_bytes).hexdigest())
            recovery = root / "journal-recovery"
            self.assertEqual([path.name for path in recovery.iterdir()], [evidence["filename"]])
            self.assertEqual(active.read_bytes(), active_bytes)

    def test_active_journal_growth_during_backup_is_bounded_and_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            active, evidence, _ = self._fixture(root)
            active_bytes = active.read_bytes()
            with patch.object(journal_module.os, "read", return_value=b"x" * (journal_module.MAX_BYTES + 1)):
                with self.assertRaises(ValueError):
                    journal_module._preserve_active_journal_snapshot(
                        active, root, hashlib.sha256(active_bytes).hexdigest())
            recovery = root / "journal-recovery"
            self.assertEqual([path.name for path in recovery.iterdir()], [evidence["filename"]])
            self.assertEqual(active.read_bytes(), active_bytes)

    def test_partial_active_backup_write_is_removed_without_touching_source(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            active, evidence, _ = self._fixture(root)
            active_bytes = active.read_bytes()
            real_write = os.write
            calls = {"count": 0}

            def fail_after_partial_write(fd, data):
                calls["count"] += 1
                if calls["count"] == 1:
                    return real_write(fd, data[:5])
                raise OSError("injected backup write failure")

            with patch.object(journal_module.os, "write", side_effect=fail_after_partial_write):
                with self.assertRaises(OSError):
                    journal_module._preserve_active_journal_snapshot(
                        active, root, hashlib.sha256(active_bytes).hexdigest())
            recovery = root / "journal-recovery"
            self.assertEqual([path.name for path in recovery.iterdir()], [evidence["filename"]])
            self.assertEqual(active.read_bytes(), active_bytes)

    def test_fatal_partial_active_backup_write_removes_incomplete_evidence(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            active, evidence, _ = self._fixture(root)
            active_bytes = active.read_bytes()
            real_write = os.write
            calls = {"count": 0}

            def fail_after_partial_write(fd, data):
                calls["count"] += 1
                if calls["count"] == 1:
                    return real_write(fd, data[:5])
                raise SystemExit("fatal backup write failure")

            with patch.object(journal_module.os, "write", side_effect=fail_after_partial_write):
                with self.assertRaisesRegex(SystemExit, "fatal backup write failure"):
                    journal_module._preserve_active_journal_snapshot(
                        active, root, hashlib.sha256(active_bytes).hexdigest())
            recovery = root / "journal-recovery"
            self.assertEqual([path.name for path in recovery.iterdir()], [evidence["filename"]])
            self.assertEqual(active.read_bytes(), active_bytes)

    def test_file_fsync_failure_retains_complete_backup_as_uncertain_evidence(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            active, evidence, _ = self._fixture(root)
            active_bytes = active.read_bytes()
            with patch.object(journal_module.os, "fsync", side_effect=OSError("injected file fsync failure")):
                with self.assertRaises(OSError):
                    journal_module._preserve_active_journal_snapshot(
                        active, root, hashlib.sha256(active_bytes).hexdigest())
            recovery = root / "journal-recovery"
            backups = [path for path in recovery.iterdir() if path.name != evidence["filename"]]
            self.assertEqual(len(backups), 1)
            self.assertEqual(backups[0].read_bytes(), active_bytes)
            self.assertEqual(active.read_bytes(), active_bytes)

    def test_fatal_backup_descriptor_close_retains_complete_evidence(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            active, evidence, _ = self._fixture(root)
            active_bytes = active.read_bytes()
            real_close = os.close
            calls = {"count": 0}

            def close_then_fail(fd):
                calls["count"] += 1
                real_close(fd)
                if calls["count"] == 2:
                    raise SystemExit("fatal backup close failure")

            with patch.object(journal_module.os, "close", side_effect=close_then_fail):
                with self.assertRaises(journal_module.JournalRestoreBackupDurabilityUncertain) as raised:
                    journal_module._preserve_active_journal_snapshot(
                        active, root, hashlib.sha256(active_bytes).hexdigest())
            backup = root / "journal-recovery" / raised.exception.filename
            self.assertEqual(backup.read_bytes(), active_bytes)
            self.assertEqual(raised.exception.sha256, hashlib.sha256(active_bytes).hexdigest())
            self.assertEqual(active.read_bytes(), active_bytes)

    def test_directory_fsync_failure_retains_complete_backup_as_uncertain_evidence(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            active, evidence, _ = self._fixture(root)
            active_bytes = active.read_bytes()
            real_fsync = os.fsync
            calls = {"count": 0}

            def fail_directory_sync(fd):
                calls["count"] += 1
                if calls["count"] == 2:
                    raise OSError("injected directory fsync failure")
                return real_fsync(fd)

            with patch.object(journal_module.os, "fsync", side_effect=fail_directory_sync):
                with self.assertRaises(OSError):
                    journal_module._preserve_active_journal_snapshot(
                        active, root, hashlib.sha256(active_bytes).hexdigest())
            recovery = root / "journal-recovery"
            backups = [path for path in recovery.iterdir() if path.name != evidence["filename"]]
            self.assertEqual(len(backups), 1)
            self.assertEqual(backups[0].read_bytes(), active_bytes)
            self.assertEqual(active.read_bytes(), active_bytes)

    def test_restore_rejects_stale_preview_and_keeps_active_file_unchanged(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            active, evidence, _ = self._fixture(root)
            candidate = create_journal_restore_candidate(root, evidence["filename"])
            preview = journal_restore_preview(root, active, candidate["filename"])
            active.write_text("operator changed active journal")
            before = active.read_bytes()
            with self.assertRaises(ValueError):
                restore_journal_evidence(root, active, candidate["filename"],
                                         preview["sha256"], preview["active_sha256"])
            self.assertEqual(active.read_bytes(), before)

    def test_invalid_evidence_is_rejected_without_installing(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            active = root / "native_action_invocations.json"
            active.write_text("corrupt")
            quarantine = root / "journal-recovery"
            quarantine.mkdir(mode=0o700)
            evidence_path = quarantine / "native_action_invocations-bad.candidate"
            evidence_path.write_text('{"schema_version":999,"revision":0,"records":[]}')
            if os.name == "posix":
                evidence_path.chmod(0o600)
            with self.assertRaises(ValueError):
                journal_restore_preview(root, active, evidence_path.name)
            self.assertEqual(active.read_text(), "corrupt")


class JournalRepairCandidateTests(unittest.TestCase):
    def test_candidate_is_separate_private_copy_and_evidence_is_unchanged(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "bad.json"
            original = b'{"schema_version":999,"revision":0,"records":[]}'
            source.write_bytes(original)
            evidence = preserve_corrupt_journal_evidence(source)
            candidate = create_journal_restore_candidate(root, evidence["filename"])
            self.assertEqual(candidate["status"], "created")
            candidate_path = root / "journal-recovery" / candidate["filename"]
            self.assertTrue(candidate["filename"].endswith(".candidate"))
            self.assertEqual(candidate_path.read_bytes(), original)
            self.assertEqual((root / "journal-recovery" / evidence["filename"]).read_bytes(), original)
            self.assertEqual(source.read_bytes(), original)
            if os.name == "posix":
                self.assertEqual(candidate_path.stat().st_mode & 0o777, 0o600)

    def test_candidate_creation_rejects_non_evidence_filename(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(ValueError):
                create_journal_restore_candidate(directory, "../outside.evidence")


class JournalRestartProcessIntegrationTests(unittest.TestCase):
    def test_batch_shutdown_write_failures_reconcile_every_unresolved_invocation(self):
        from action_queue import ActionQueueScheduler

        with tempfile.TemporaryDirectory() as directory:
            active = Path(directory) / "native_action_invocations.json"
            durable = ActionInvocationJournal(active)

            class TerminalWriteFailingJournal:
                unavailable = False

                def record(self, job_id, action_id, queue_id, status, **kwargs):
                    if status in {"cancelled", "completed", "failed", "timed_out", "unsupported", "not_enabled"}:
                        raise OSError("simulated terminal persistence failure")
                    return durable.record(job_id, action_id, queue_id, status, **kwargs)

            scheduler = ActionQueueScheduler(
                default_capacity=5, default_workers=1,
                invocation_journal=TerminalWriteFailingJournal(),
            )
            running_started = threading.Event()
            release_running = threading.Event()
            pending_ids = []
            pending_runner_calls = []
            try:
                running_id = scheduler.submit(
                    "recovery-blocker",
                    lambda _cancel: (running_started.set(), release_running.wait(2)),
                )
                self.assertTrue(running_started.wait(1))
                for index in range(3):
                    pending_ids.append(scheduler.submit(
                        f"recovery-pending-{index}",
                        lambda _cancel: pending_runner_calls.append("ran"),
                    ))

                scheduler.shutdown(cancel_pending=True, wait=False)
                release_running.set()
                scheduler.shutdown(cancel_pending=True, wait=True, timeout=2)

                self.assertTrue(scheduler.is_stopped)
                self.assertEqual(pending_runner_calls, [])
                before_restart = durable.snapshot()
                records = {item["job_id"]: item for item in before_restart["records"]}
                self.assertEqual(records[running_id]["status"], "running")
                self.assertEqual(
                    [records[job_id]["status"] for job_id in pending_ids],
                    ["pending", "pending", "pending"],
                )
                self.assertTrue(scheduler.lifecycle_snapshot()["invocation_journal_degraded"])

                # Construction performs startup reconciliation exactly once.
                # A second explicit call would correctly report "clear" because
                # the pending/running records have already been durably interrupted.
                restarted = ActionInvocationJournal(active)
                recovery = restarted.snapshot()["recovery"]
                self.assertEqual(recovery["status"], "recovered")
                self.assertEqual(recovery["interrupted_count"], 4)
                after_restart = {
                    item["job_id"]: item for item in restarted.snapshot()["records"]
                }
                self.assertEqual(
                    {after_restart[job_id]["status"] for job_id in [running_id, *pending_ids]},
                    {"interrupted"},
                )
            finally:
                release_running.set()
                scheduler.shutdown(cancel_pending=True, wait=True, timeout=2)


    def test_fresh_application_process_reconciles_then_uses_recovered_journal(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            active = root / "native_action_invocations.json"
            doc = {
                "schema_version": 1, "revision": 4,
                "records": [
                    {"job_id": "old-pending", "action_id": "old-action", "queue_id": "default",
                     "status": "pending", "created_at": "2026-12-23T10:00:00Z", "updated_at": "2026-12-23T10:00:00Z"},
                    {"job_id": "old-running", "action_id": "old-action", "queue_id": "default",
                     "status": "running", "created_at": "2026-12-23T10:01:00Z", "updated_at": "2026-12-23T10:01:00Z"},
                    {"job_id": "old-completed", "action_id": "old-action", "queue_id": "default",
                     "status": "completed", "created_at": "2026-12-23T09:00:00Z", "updated_at": "2026-12-23T09:01:00Z"},
                ],
            }
            active.write_text(json.dumps(doc, separators=(",", ":")))
            if os.name == "posix":
                active.chmod(0o600)
            script = r'''
import json, time
import webapp
journal = webapp.ACTION_INVOCATION_JOURNAL
snapshot = journal.snapshot()
assert snapshot["status"] == "healthy", snapshot
assert snapshot["recovery"]["status"] == "recovered", snapshot
assert snapshot["recovery"]["interrupted_count"] == 2, snapshot
records = {item["job_id"]: item for item in snapshot["records"]}
assert records["old-pending"]["status"] == "interrupted", records
assert records["old-running"]["status"] == "interrupted", records
assert records["old-completed"]["status"] == "completed", records
runtime = webapp.get_runtime()
scheduler = runtime.native_action_service.scheduler
assert scheduler._invocation_journal is journal
assert not scheduler.lifecycle_snapshot()["invocation_journal_degraded"]
executed = []
job_id = scheduler.submit("post-restart-action", lambda cancel: executed.append("new-run"))
deadline = time.monotonic() + 3
while time.monotonic() < deadline:
    job = next((item for item in scheduler.snapshot(include_completed=True)["jobs"] if item["id"] == job_id), None)
    if job and job["status"] in {"completed", "failed", "cancelled", "timed_out"}:
        break
    time.sleep(0.01)
assert job["status"] == "completed", job
assert executed == ["new-run"], executed
after = {item["job_id"]: item for item in journal.snapshot()["records"]}
assert after["old-pending"]["status"] == "interrupted"
assert after["old-running"]["status"] == "interrupted"
assert after[job_id]["status"] == "completed"
runtime.native_action_service.shutdown(cancel_pending=True, wait=True, timeout=3)
'''
            env = dict(os.environ)
            env["APP_DATA_DIR"] = str(root)
            env["WEB_AUTH_MODE"] = "lan"
            env["WEB_UI_TOKEN"] = "journal-restart-test-token-1234567890"
            repo_root = str(Path(__file__).resolve().parents[1])
            env["PYTHONPATH"] = repo_root + os.pathsep + env.get("PYTHONPATH", "")
            completed = subprocess.run([sys.executable, "-c", script], cwd=repo_root,
                                       env=env, capture_output=True, text=True, timeout=20)
            self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)

    def test_invalid_startup_journal_keeps_runtime_scheduler_fail_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            active = root / "native_action_invocations.json"
            original = b'{"schema_version":1,"revision":0,"records":[invalid]}'
            active.write_bytes(original)
            if os.name == "posix":
                active.chmod(0o600)
            script = r'''
import hashlib, json, os
from pathlib import Path
import webapp
from action_invocation_journal import UnavailableActionInvocationJournal
assert isinstance(webapp.ACTION_INVOCATION_JOURNAL, UnavailableActionInvocationJournal)
snapshot = webapp.ACTION_INVOCATION_JOURNAL.snapshot()
assert snapshot["category"] == "unsafe_or_invalid_document", snapshot
evidence = snapshot["evidence"]
assert evidence["status"] == "preserved", evidence
evidence_path = Path(os.environ["APP_DATA_DIR"]) / "journal-recovery" / evidence["filename"]
assert evidence_path.is_file()
assert hashlib.sha256(evidence_path.read_bytes()).hexdigest() == evidence["sha256"]
assert (Path(os.environ["APP_DATA_DIR"]) / "native_action_invocations.json").read_bytes() == b'{"schema_version":1,"revision":0,"records":[invalid]}'
runtime = webapp.get_runtime()
scheduler = runtime.native_action_service.scheduler
assert scheduler._invocation_journal is webapp.ACTION_INVOCATION_JOURNAL
assert scheduler.lifecycle_snapshot()["invocation_journal_degraded"]
called = []
try:
    scheduler.submit("must-stay-blocked", lambda cancel: called.append(True))
except OSError:
    pass
else:
    raise AssertionError("degraded startup scheduler accepted work")
assert not called
runtime.native_action_service.shutdown(cancel_pending=True, wait=True, timeout=3)
'''
            env = dict(os.environ)
            env["APP_DATA_DIR"] = str(root)
            env["WEB_AUTH_MODE"] = "lan"
            env["WEB_UI_TOKEN"] = "journal-restart-test-token-1234567890"
            repo_root = str(Path(__file__).resolve().parents[1])
            env["PYTHONPATH"] = repo_root + os.pathsep + env.get("PYTHONPATH", "")
            completed = subprocess.run([sys.executable, "-c", script], cwd=repo_root,
                                       env=env, capture_output=True, text=True, timeout=20)
            self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)


class JournalRestoreStrictValidationTests(unittest.TestCase):
    def _write_candidate(self, root, document):
        recovery = root / "journal-recovery"
        recovery.mkdir(mode=0o700, exist_ok=True)
        path = recovery / "native_action_invocations-test.candidate"
        path.write_text(json.dumps(document, separators=(",", ":")))
        if os.name == "posix":
            path.chmod(0o600)
        return path

    def _base(self):
        return {
            "schema_version": 1, "revision": 1,
            "records": [{
                "job_id": "job-a", "action_id": "action-a", "queue_id": "default",
                "status": "interrupted", "created_at": "2026-12-23T10:00:00Z",
                "updated_at": "2026-12-23T10:01:00Z",
            }],
        }

    def test_rejects_malformed_and_out_of_order_timestamps(self):
        mutations = [
            lambda item: item.update(created_at="not-a-timestamp"),
            lambda item: item.update(updated_at="2026-12-23T09:00:00Z"),
            lambda item: item.update(created_at="2026-12-23T10:00:00"),
        ]
        for mutate in mutations:
            with self.subTest(mutate=mutate), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                document = self._base()
                mutate(document["records"][0])
                candidate = self._write_candidate(root, document)
                with self.assertRaises(ValueError):
                    journal_restore_preview(root, root / "active.json", candidate.name)

    def test_rejects_duplicate_ids_unknown_fields_and_invalid_acknowledgement(self):
        mutations = []
        def duplicate(doc):
            doc["records"].append(dict(doc["records"][0]))
        mutations.append(duplicate)
        def unknown_field(doc):
            doc["records"][0]["arguments"] = {"unsafe": True}
        mutations.append(unknown_field)
        def bad_ack(doc):
            doc["records"][0]["status"] = "completed"
            doc["records"][0]["acknowledged_at"] = "2026-12-23T10:02:00Z"
        mutations.append(bad_ack)
        for mutate in mutations:
            with self.subTest(mutate=mutate), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                document = self._base()
                mutate(document)
                candidate = self._write_candidate(root, document)
                with self.assertRaises(ValueError):
                    journal_restore_preview(root, root / "active.json", candidate.name)

    def test_rejects_boolean_schema_and_revision_overflow(self):
        for field, value in (("schema_version", True), ("schema_version", 1.0), ("revision", 2**63 - 1)):
            with self.subTest(field=field), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                document = self._base()
                document[field] = value
                candidate = self._write_candidate(root, document)
                if field == "schema_version":
                    with self.assertRaises(ValueError):
                        journal_restore_preview(root, root / "active.json", candidate.name)
                else:
                    preview = journal_restore_preview(root, root / "active.json", candidate.name)
                    with self.assertRaises(ValueError):
                        restore_journal_evidence(root, root / "active.json", candidate.name,
                                                 preview["sha256"], preview["active_sha256"])



class JournalRestoreBackupBoundaryTests(unittest.TestCase):
    def _fixture(self, root):
        active = root / "native_action_invocations.json"
        active.write_text("corrupt original")
        source = root / "candidate.json"
        document = {
            "schema_version": 1,
            "revision": 7,
            "records": [
                {"job_id": "job-pending", "action_id": "action-a", "queue_id": "default",
                 "status": "pending", "created_at": "2026-12-23T10:00:00Z", "updated_at": "2026-12-23T10:00:00Z"},
                {"job_id": "job-done", "action_id": "action-b", "queue_id": "default",
                 "status": "completed", "created_at": "2026-12-23T10:00:00Z", "updated_at": "2026-12-23T10:01:00Z"},
            ],
        }
        original = json.dumps(document, separators=(",", ":")).encode()
        source.write_bytes(original)
        evidence = preserve_corrupt_journal_evidence(source)
        return active, evidence, original

    def test_backup_directory_sync_failure_aborts_before_replacement(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            active, evidence, _ = self._fixture(root)
            original_active = active.read_bytes()
            candidate = create_journal_restore_candidate(root, evidence["filename"])
            preview = journal_restore_preview(root, active, candidate["filename"])
            real_fsync = os.fsync
            calls = {"count": 0}

            def fail_recovery_directory_sync(fd):
                calls["count"] += 1
                # Restore temp file, backup file, then recovery directory.
                if calls["count"] == 3:
                    raise OSError("injected forensic directory sync failure")
                return real_fsync(fd)

            with patch.object(journal_module.os, "fsync", side_effect=fail_recovery_directory_sync):
                with self.assertRaises(OSError):
                    restore_journal_evidence(root, active, candidate["filename"],
                                             preview["sha256"], preview["active_sha256"])

            self.assertEqual(active.read_bytes(), original_active)
            recovery = root / "journal-recovery"
            backups = [item for item in recovery.iterdir() if item.name != evidence["filename"]
                       and item.name != candidate["filename"]]
            self.assertEqual(len(backups), 1)
            self.assertEqual(backups[0].read_bytes(), original_active)
            leftovers = [item for item in root.iterdir()
                         if item.name.startswith(".action-invocations-restore-")]
            self.assertEqual(leftovers, [])

    def test_replace_failure_after_durable_backup_preserves_both_originals(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            active, evidence, _ = self._fixture(root)
            original_active = active.read_bytes()
            candidate = create_journal_restore_candidate(root, evidence["filename"])
            candidate_bytes = (root / "journal-recovery" / candidate["filename"]).read_bytes()
            preview = journal_restore_preview(root, active, candidate["filename"])

            with patch.object(journal_module.os, "replace",
                              side_effect=OSError("injected final replacement failure")):
                with self.assertRaises(OSError):
                    restore_journal_evidence(root, active, candidate["filename"],
                                             preview["sha256"], preview["active_sha256"])

            self.assertEqual(active.read_bytes(), original_active)
            self.assertEqual((root / "journal-recovery" / candidate["filename"]).read_bytes(),
                             candidate_bytes)
            recovery = root / "journal-recovery"
            backups = [item for item in recovery.iterdir()
                       if item.name.startswith("native_action_invocations-pre-restore-")]
            self.assertEqual(len(backups), 1)
            self.assertEqual(backups[0].read_bytes(), original_active)
            leftovers = [item.name for item in root.iterdir()
                         if item.name.startswith(".action-invocations-restore-")]
            self.assertEqual(leftovers, [])


    def test_candidate_descriptor_is_closed_if_directory_cleanup_fails(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            active, evidence, _ = JournalRestoreBackupBoundaryTests()._fixture(root)
            candidate = create_journal_restore_candidate(root, evidence["filename"])
            candidate_path = root / "journal-recovery" / candidate["filename"]
            preview = journal_restore_preview(root, active, candidate["filename"])
            original_active = active.read_bytes()
            original_candidate = candidate_path.read_bytes()

            real_open = os.open
            real_close = os.close
            opened_candidate_fd = None
            directory_closes = 0

            def track_open(path, flags, *args, **kwargs):
                nonlocal opened_candidate_fd
                fd = real_open(path, flags, *args, **kwargs)
                if path == candidate["filename"] and kwargs.get("dir_fd") is not None:
                    opened_candidate_fd = fd
                return fd

            def close_second_recovery_directory_then_raise(fd):
                nonlocal directory_closes
                is_directory = stat.S_ISDIR(os.fstat(fd).st_mode)
                if is_directory:
                    directory_closes += 1
                real_close(fd)
                if is_directory and directory_closes == 2:
                    raise OSError("injected restore recovery-directory close failure")

            with patch.object(journal_module.os, "open", side_effect=track_open), \
                    patch.object(journal_module.os, "close", side_effect=close_second_recovery_directory_then_raise):
                with self.assertRaises(OSError):
                    restore_journal_evidence(root, active, candidate["filename"],
                                             preview["sha256"], preview["active_sha256"])

            self.assertIsNotNone(opened_candidate_fd)
            with self.assertRaises(OSError):
                os.fstat(opened_candidate_fd)
            self.assertEqual(active.read_bytes(), original_active)
            self.assertEqual(candidate_path.read_bytes(), original_candidate)


    def test_target_directory_close_failure_reports_durability_uncertain_after_replace(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            active, evidence, _ = JournalRestoreBackupBoundaryTests()._fixture(root)
            original_active = active.read_bytes()
            candidate = create_journal_restore_candidate(root, evidence["filename"])
            preview = journal_restore_preview(root, active, candidate["filename"])
            root_info = root.stat()
            real_close = os.close
            injected = {"done": False}

            def close_target_directory_then_raise(fd):
                info = os.fstat(fd)
                is_target_directory = (
                    stat.S_ISDIR(info.st_mode)
                    and (info.st_dev, info.st_ino) == (root_info.st_dev, root_info.st_ino)
                )
                real_close(fd)
                if is_target_directory and not injected["done"]:
                    injected["done"] = True
                    raise OSError("injected target directory close failure")

            with patch.object(journal_module.os, "close", side_effect=close_target_directory_then_raise):
                with self.assertRaises(journal_module.JournalRestoreDurabilityUncertain) as raised:
                    restore_journal_evidence(root, active, candidate["filename"],
                                             preview["sha256"], preview["active_sha256"])

            self.assertTrue(injected["done"])
            error = raised.exception
            self.assertEqual(error.filename, candidate["filename"])
            self.assertTrue(error.sha256)
            self.assertIsNotNone(error.active_backup)
            self.assertNotEqual(active.read_bytes(), original_active)
            restored = json.loads(active.read_text())
            self.assertEqual(restored["records"][0]["status"], "interrupted")
            backup = root / "journal-recovery" / error.active_backup["filename"]
            self.assertEqual(backup.read_bytes(), original_active)


    def test_recovery_directory_close_failure_reports_completed_backup_identity(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            active, evidence, _ = self._fixture(root)
            original_active = active.read_bytes()
            candidate = create_journal_restore_candidate(root, evidence["filename"])
            preview = journal_restore_preview(root, active, candidate["filename"])
            recovery = root / "journal-recovery"
            recovery_stat = recovery.stat()
            real_close = os.close
            injected = {"done": False}

            def close_recovery_directory_then_raise(fd):
                try:
                    info = os.fstat(fd)
                except OSError:
                    info = None
                is_target = (
                    info is not None
                    and stat.S_ISDIR(info.st_mode)
                    and (info.st_dev, info.st_ino) == (recovery_stat.st_dev, recovery_stat.st_ino)
                )
                has_backup = any(
                    item.name.startswith("native_action_invocations-pre-restore-")
                    for item in recovery.iterdir()
                )
                real_close(fd)
                if is_target and has_backup and not injected["done"]:
                    injected["done"] = True
                    raise OSError("injected recovery directory close failure")

            with patch.object(journal_module.os, "close",
                              side_effect=close_recovery_directory_then_raise):
                with self.assertRaises(journal_module.JournalRestoreBackupDurabilityUncertain) as raised:
                    restore_journal_evidence(root, active, candidate["filename"],
                                             preview["sha256"], preview["active_sha256"])

            self.assertTrue(injected["done"])
            error = raised.exception
            backup = recovery / error.filename
            self.assertEqual(backup.read_bytes(), original_active)
            self.assertEqual(error.size_bytes, len(original_active))
            self.assertEqual(error.sha256, hashlib.sha256(original_active).hexdigest())
            self.assertEqual(active.read_bytes(), original_active)


    def test_backup_descriptor_close_failure_reports_preserved_backup_identity(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            active, evidence, _ = JournalRestoreBackupBoundaryTests()._fixture(root)
            original_active = active.read_bytes()
            candidate = create_journal_restore_candidate(root, evidence["filename"])
            preview = journal_restore_preview(root, active, candidate["filename"])
            candidate_path = root / "journal-recovery" / candidate["filename"]
            candidate_before = candidate_path.read_bytes()
            real_open = os.open
            real_close = os.close
            backup_fds = set()

            def track_backup_open(path, flags, *args, **kwargs):
                fd = real_open(path, flags, *args, **kwargs)
                if isinstance(path, str) and path.startswith("native_action_invocations-pre-restore-"):
                    backup_fds.add(fd)
                return fd

            def close_backup_then_raise(fd):
                real_close(fd)
                if fd in backup_fds:
                    backup_fds.remove(fd)
                    raise OSError("injected pre-restore backup close failure")

            with patch.object(journal_module.os, "open", side_effect=track_backup_open), \
                    patch.object(journal_module.os, "close", side_effect=close_backup_then_raise):
                with self.assertRaises(journal_module.JournalRestoreBackupDurabilityUncertain) as raised:
                    restore_journal_evidence(root, active, candidate["filename"],
                                             preview["sha256"], preview["active_sha256"])

            error = raised.exception
            backup = root / "journal-recovery" / error.filename
            self.assertEqual(backup.read_bytes(), original_active)
            self.assertEqual(error.size_bytes, len(original_active))
            self.assertEqual(error.sha256, hashlib.sha256(original_active).hexdigest())
            self.assertEqual(active.read_bytes(), original_active)


class PreRestoreBackupInventoryTests(unittest.TestCase):
    def test_startup_reports_preserved_pre_restore_backups_without_opening_them(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            recovery = root / "journal-recovery"
            recovery.mkdir(mode=0o700)
            backup = recovery / "native_action_invocations-pre-restore-crash.evidence"
            backup.write_bytes(b"forensic bytes")
            backup.chmod(0o600)
            before = backup.stat()
            snapshot = ActionInvocationJournal(root / "journal.json").snapshot()
            inventory = snapshot["recovery"]["pre_restore_backups"]
            self.assertEqual(inventory["status"], "detected")
            self.assertEqual(inventory["count"], 1)
            self.assertEqual(inventory["items"][0]["filename"], backup.name)
            self.assertEqual(inventory["items"][0]["category"], "legacy_checksum_unanchored")
            self.assertEqual(inventory["items"][0]["checksum_status"], "computed_unanchored")
            self.assertEqual(backup.read_bytes(), b"forensic bytes")
            after = backup.stat()
            self.assertEqual((before.st_ino, before.st_size, before.st_mtime_ns),
                             (after.st_ino, after.st_size, after.st_mtime_ns))

    def test_inventory_ignores_unrelated_and_symlink_entries(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            recovery = root / "journal-recovery"
            recovery.mkdir(mode=0o700)
            unrelated = recovery / "other.evidence"
            unrelated.write_bytes(b"ignore")
            target = recovery / "target"
            target.write_bytes(b"do not follow")
            link = recovery / "native_action_invocations-pre-restore-link.evidence"
            link.symlink_to(target)
            inventory = journal_module.inspect_pre_restore_backups(recovery)
            self.assertEqual(inventory["count"], 1)
            self.assertEqual(inventory["items"][0]["category"], "not_regular")
            self.assertEqual(target.read_bytes(), b"do not follow")

    def test_inventory_is_bounded_and_signals_truncation(self):
        with tempfile.TemporaryDirectory() as directory:
            recovery = Path(directory) / "journal-recovery"
            recovery.mkdir(mode=0o700)
            for index in range(18):
                (recovery / f"native_action_invocations-pre-restore-{index}.evidence").write_bytes(b"x")
            inventory = journal_module.inspect_pre_restore_backups(recovery)
            self.assertEqual(inventory["count"], 16)
            self.assertEqual(len(inventory["items"]), 16)
            self.assertTrue(inventory["truncated"])

    def test_symlinked_or_permissive_recovery_directory_is_unavailable(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            real = root / "real"
            real.mkdir(mode=0o700)
            link = root / "linked"
            link.symlink_to(real, target_is_directory=True)
            self.assertEqual(journal_module.inspect_pre_restore_backups(link)["status"], "unavailable")
            if os.name == "posix":
                real.chmod(0o755)
                self.assertEqual(journal_module.inspect_pre_restore_backups(real)["status"], "unavailable")


class PreRestoreBackupChecksumVerificationTests(unittest.TestCase):
    def test_backup_filename_checksum_is_verified_without_modifying_evidence(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            recovery = root / "journal-recovery"
            recovery.mkdir(mode=0o700)
            payload = b"immutable forensic evidence"
            expected = hashlib.sha256(payload).hexdigest()
            backup = recovery / f"native_action_invocations-pre-restore-test-{expected}.evidence"
            backup.write_bytes(payload)
            backup.chmod(0o600)
            before = backup.stat()
            result = journal_module.inspect_pre_restore_backups(recovery)
            item = result["items"][0]
            self.assertEqual(item["checksum_status"], "verified")
            self.assertEqual(item["category"], "checksum_match")
            self.assertEqual(item["sha256"], expected)
            self.assertEqual(backup.read_bytes(), payload)
            after = backup.stat()
            self.assertEqual((before.st_ino, before.st_size, before.st_mtime_ns),
                             (after.st_ino, after.st_size, after.st_mtime_ns))

    def test_modified_backup_is_reported_as_checksum_mismatch(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            recovery = root / "journal-recovery"
            recovery.mkdir(mode=0o700)
            original = b"original evidence"
            expected = hashlib.sha256(original).hexdigest()
            backup = recovery / f"native_action_invocations-pre-restore-test-{expected}.evidence"
            backup.write_bytes(b"tampered evidence")
            backup.chmod(0o600)
            item = journal_module.inspect_pre_restore_backups(recovery)["items"][0]
            self.assertEqual(item["checksum_status"], "mismatch")
            self.assertEqual(item["category"], "checksum_mismatch")
            self.assertEqual(item["sha256"], hashlib.sha256(b"tampered evidence").hexdigest())

    def test_new_active_backup_name_embeds_recorded_digest(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            recovery = root / "journal-recovery"
            recovery.mkdir(mode=0o700)
            active = root / "active.json"
            payload = b"active journal bytes"
            active.write_bytes(payload)
            digest = hashlib.sha256(payload).hexdigest()
            recovery_fd = os.open(recovery, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
            try:
                result = journal_module._preserve_active_journal_snapshot(
                    active, root, digest, recovery_directory_fd=recovery_fd)
            finally:
                os.close(recovery_fd)
            self.assertTrue(result["filename"].endswith(digest + ".evidence"))
            item = journal_module.inspect_pre_restore_backups(recovery)["items"][0]
            self.assertEqual(item["checksum_status"], "verified")
            self.assertEqual(item["sha256"], digest)


class ForensicBackupPromotionSafetyTests(unittest.TestCase):
    def test_checksum_mismatched_backup_cannot_be_promoted_to_candidate(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            recovery = root / "journal-recovery"
            recovery.mkdir(mode=0o700)
            original = b'{"schema_version":1,"revision":0,"records":[]}'
            expected = hashlib.sha256(original).hexdigest()
            backup = recovery / f"native_action_invocations-pre-restore-test-{expected}.evidence"
            backup.write_bytes(b'{"schema_version":1,"revision":0,"records":[]} ')
            backup.chmod(0o600)
            before = backup.read_bytes()
            with self.assertRaises(journal_module.JournalEvidenceChecksumMismatch) as raised:
                create_journal_restore_candidate(root, backup.name)
            self.assertEqual(raised.exception.expected_sha256, expected)
            self.assertEqual(raised.exception.actual_sha256, hashlib.sha256(before).hexdigest())
            self.assertEqual(backup.read_bytes(), before)
            self.assertEqual(list(recovery.glob("*.candidate")), [])

    def test_verified_backup_can_be_copied_without_changing_original(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            recovery = root / "journal-recovery"
            recovery.mkdir(mode=0o700)
            payload = json.dumps({"schema_version": 1, "revision": 0, "records": []},
                                 separators=(",", ":")).encode()
            digest = hashlib.sha256(payload).hexdigest()
            backup = recovery / f"native_action_invocations-pre-restore-test-{digest}.evidence"
            backup.write_bytes(payload)
            backup.chmod(0o600)
            result = create_journal_restore_candidate(root, backup.name)
            self.assertEqual(result["status"], "created")
            self.assertEqual(backup.read_bytes(), payload)
            candidate = recovery / result["filename"]
            self.assertEqual(candidate.read_bytes(), payload)
            self.assertEqual(result["sha256"], digest)


class JournalSnapshotMetadataRaceTests(unittest.TestCase):
    @staticmethod
    def _changed_ctime(info):
        from types import SimpleNamespace
        return SimpleNamespace(
            st_mode=info.st_mode, st_dev=info.st_dev, st_ino=info.st_ino,
            st_size=info.st_size, st_mtime_ns=info.st_mtime_ns,
            st_ctime_ns=info.st_ctime_ns + 1,
        )

    def test_backup_inventory_rejects_metadata_change_during_hash(self):
        with tempfile.TemporaryDirectory() as directory:
            recovery = Path(directory)
            payload = b"snapshot race"
            digest = hashlib.sha256(payload).hexdigest()
            backup = recovery / f"native_action_invocations-pre-restore-race-{digest}.evidence"
            backup.write_bytes(payload)
            backup.chmod(0o600)
            original_fstat = os.fstat
            calls = 0

            def changing_fstat(fd):
                nonlocal calls
                calls += 1
                info = original_fstat(fd)
                return self._changed_ctime(info) if calls == 3 else info

            with patch.object(journal_module.os, "fstat", side_effect=changing_fstat):
                item = journal_module.inspect_pre_restore_backups(recovery)["items"][0]
            self.assertEqual(item["checksum_status"], "not_verified")
            self.assertEqual(item["category"], "changed_or_unreadable")
            self.assertEqual(backup.read_bytes(), payload)

    def test_candidate_copy_rejects_source_metadata_change(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            recovery = root / "journal-recovery"
            recovery.mkdir(mode=0o700)
            payload = json.dumps({"schema_version": 1, "revision": 0, "records": []},
                                 separators=(",", ":")).encode()
            digest = hashlib.sha256(payload).hexdigest()
            backup = recovery / f"native_action_invocations-pre-restore-race-{digest}.evidence"
            backup.write_bytes(payload)
            backup.chmod(0o600)
            original_fstat = os.fstat
            calls = 0

            def changing_fstat(fd):
                nonlocal calls
                calls += 1
                info = original_fstat(fd)
                return self._changed_ctime(info) if calls == 3 else info

            with patch.object(journal_module.os, "fstat", side_effect=changing_fstat):
                with self.assertRaises(OSError):
                    create_journal_restore_candidate(root, backup.name)
            self.assertEqual(backup.read_bytes(), payload)
            self.assertEqual(list(recovery.glob("*.candidate")), [])


class JournalEvidencePreservationFailureTests(unittest.TestCase):
    def test_recovery_directory_permission_failure_is_reported_as_preservation_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "native_action_invocations.json"
            original = b'{"schema_version":999,"revision":0,"records":[]}'
            source.write_bytes(original)

            with patch.object(Path, "mkdir", side_effect=PermissionError("injected recovery directory denial")):
                result = preserve_corrupt_journal_evidence(source)

            self.assertEqual(result["status"], "not_preserved")
            self.assertEqual(result["category"], "preservation_failed")
            self.assertTrue(result["source_unchanged"])
            self.assertEqual(source.read_bytes(), original)
            self.assertFalse((root / "journal-recovery").exists())


class UnverifiedEvidenceInventoryTests(unittest.TestCase):
    def test_startup_reports_partial_evidence_copy_without_opening_or_modifying_it(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            recovery = root / "journal-recovery"
            recovery.mkdir(mode=0o700)
            partial = recovery / "native_action_invocations-20261224T120000-abcd.evidence"
            payload = b"partial forensic copy"
            partial.write_bytes(payload)
            before = partial.stat()

            snapshot = ActionInvocationJournal(root / "native_action_invocations.json").snapshot()
            inventory = snapshot["recovery"]["unverified_evidence_files"]

            self.assertEqual(inventory["status"], "detected")
            self.assertEqual(inventory["count"], 1)
            self.assertEqual(inventory["items"][0]["filename"], partial.name)
            self.assertEqual(inventory["items"][0]["category"], "unverified")
            self.assertEqual(partial.read_bytes(), payload)
            after = partial.stat()
            self.assertEqual((before.st_ino, before.st_size, before.st_mtime_ns),
                             (after.st_ino, after.st_size, after.st_mtime_ns))


    def test_inventory_reports_symlink_entries_without_following_them(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            recovery = root / "journal-recovery"
            recovery.mkdir(mode=0o700)
            target = recovery / "target"
            target.write_bytes(b"do not follow")
            link = recovery / "native_action_invocations-link.evidence"
            link.symlink_to(target)
            inventory = journal_module.inspect_unverified_evidence_files(recovery)
            self.assertEqual(inventory["status"], "detected")
            self.assertEqual(inventory["items"][0]["category"], "not_regular")
            self.assertEqual(target.read_bytes(), b"do not follow")

    def test_inventory_is_bounded_and_signals_truncation(self):
        with tempfile.TemporaryDirectory() as directory:
            recovery = Path(directory) / "journal-recovery"
            recovery.mkdir(mode=0o700)
            for index in range(18):
                (recovery / f"native_action_invocations-{index}.evidence").write_bytes(b"x")
            inventory = journal_module.inspect_unverified_evidence_files(recovery)
            self.assertEqual(inventory["count"], 16)
            self.assertEqual(len(inventory["items"]), 16)
            self.assertTrue(inventory["truncated"])

    def test_symlinked_recovery_directory_is_unavailable(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            real = root / "real"
            real.mkdir(mode=0o700)
            link = root / "journal-recovery"
            link.symlink_to(real, target_is_directory=True)
            inventory = journal_module.inspect_unverified_evidence_files(link)
            self.assertEqual(inventory["status"], "unavailable")

    def test_unavailable_journal_preserves_unverified_evidence_inventory(self):
        inventory = {"status": "unavailable", "count": 0, "items": [], "truncated": False}
        journal = journal_module.UnavailableActionInvocationJournal(evidence_artifacts=inventory)
        self.assertEqual(journal.snapshot()["recovery"]["unverified_evidence_files"], inventory)

    def test_inventory_rejects_recovery_directory_with_broad_permissions(self):
        if os.name != "posix":
            self.skipTest("POSIX directory permission contract")
        with tempfile.TemporaryDirectory() as directory:
            recovery = Path(directory) / "journal-recovery"
            recovery.mkdir(mode=0o700)
            (recovery / "native_action_invocations-partial.evidence").write_bytes(b"partial")
            recovery.chmod(0o755)
            inventory = journal_module.inspect_unverified_evidence_files(recovery)
            self.assertEqual(inventory["status"], "unavailable")
            self.assertEqual(inventory["items"], [])

    def test_inventory_treats_absent_recovery_directory_as_clear(self):
        with tempfile.TemporaryDirectory() as directory:
            recovery = Path(directory) / "journal-recovery"
            inventory = journal_module.inspect_unverified_evidence_files(recovery)
            self.assertEqual(inventory, {"status": "clear", "count": 0, "items": [], "truncated": False})


class PreRestoreBackupOwnedDirectoryCloseTests(unittest.TestCase):
    def test_owned_directory_close_failure_reports_completed_backup_identity(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            recovery = root / "journal-recovery"
            recovery.mkdir(mode=0o700)
            active = root / "active.json"
            payload = b"active journal bytes"
            active.write_bytes(payload)
            digest = hashlib.sha256(payload).hexdigest()
            recovery_info = recovery.stat()
            real_close = os.close

            def close_then_report_error(fd):
                try:
                    info = os.fstat(fd)
                except OSError:
                    return real_close(fd)
                if (info.st_dev, info.st_ino) == (recovery_info.st_dev, recovery_info.st_ino):
                    real_close(fd)
                    raise OSError("injected owned directory close failure")
                return real_close(fd)

            with patch.object(journal_module.os, "close", side_effect=close_then_report_error):
                with self.assertRaises(journal_module.JournalRestoreBackupDurabilityUncertain) as raised:
                    journal_module._preserve_active_journal_snapshot(
                        active, root, digest
                    )

            self.assertEqual(raised.exception.size_bytes, len(payload))
            self.assertEqual(raised.exception.sha256, digest)
            backup = recovery / raised.exception.filename
            self.assertEqual(backup.read_bytes(), payload)
            self.assertEqual(hashlib.sha256(backup.read_bytes()).hexdigest(), digest)
            self.assertEqual(active.read_bytes(), payload)


class PreRestoreBackupSyncUncertaintyTests(unittest.TestCase):
    def _assert_sync_failure_preserves_backup_identity(self, fail_on_directory):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            recovery = root / "journal-recovery"
            recovery.mkdir(mode=0o700)
            active = root / "active.json"
            payload = b"active journal bytes requiring durable backup"
            active.write_bytes(payload)
            digest = hashlib.sha256(payload).hexdigest()
            recovery_info = recovery.stat()
            real_fsync = os.fsync
            failed = False

            def fail_selected_sync(fd):
                nonlocal failed
                info = os.fstat(fd)
                is_directory = stat.S_ISDIR(info.st_mode)
                matches = is_directory if fail_on_directory else stat.S_ISREG(info.st_mode)
                if matches and not failed:
                    failed = True
                    raise OSError("injected backup sync failure")
                return real_fsync(fd)

            with patch.object(journal_module.os, "fsync", side_effect=fail_selected_sync):
                with self.assertRaises(journal_module.JournalRestoreBackupDurabilityUncertain) as raised:
                    journal_module._preserve_active_journal_snapshot(active, root, digest)

            self.assertTrue(failed)
            self.assertEqual(raised.exception.size_bytes, len(payload))
            self.assertEqual(raised.exception.sha256, digest)
            backup = recovery / raised.exception.filename
            self.assertEqual(backup.read_bytes(), payload)
            self.assertEqual(hashlib.sha256(backup.read_bytes()).hexdigest(), digest)
            self.assertEqual(active.read_bytes(), payload)

    def test_backup_file_sync_failure_reports_preserved_backup_identity(self):
        self._assert_sync_failure_preserves_backup_identity(False)

    def test_recovery_directory_sync_failure_reports_preserved_backup_identity(self):
        self._assert_sync_failure_preserves_backup_identity(True)


class CandidatePublishedDirectoryCloseTests(unittest.TestCase):
    def test_directory_close_failure_reports_published_candidate_identity(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            recovery = root / "journal-recovery"
            recovery.mkdir(mode=0o700)
            payload = json.dumps(
                {"schema_version": 1, "revision": 0, "records": []},
                separators=(",", ":"),
            ).encode()
            evidence_name = "native_action_invocations-preserved.evidence"
            evidence = recovery / evidence_name
            evidence.write_bytes(payload)
            evidence.chmod(0o600)
            recovery_info = recovery.stat()
            real_close = os.close
            injected = False

            def close_directory_then_raise(fd):
                nonlocal injected
                try:
                    info = os.fstat(fd)
                except OSError:
                    return real_close(fd)
                if (info.st_dev, info.st_ino) == (recovery_info.st_dev, recovery_info.st_ino):
                    real_close(fd)
                    if not injected:
                        injected = True
                        raise OSError("injected candidate directory close failure")
                    return None
                return real_close(fd)

            with patch.object(journal_module.os, "close", side_effect=close_directory_then_raise):
                with self.assertRaises(journal_module.JournalCandidateDurabilityUncertain) as raised:
                    create_journal_restore_candidate(root, evidence_name)

            self.assertTrue(injected)
            candidate = recovery / raised.exception.filename
            self.assertTrue(candidate.is_file())
            self.assertEqual(candidate.read_bytes(), payload)
            self.assertEqual(raised.exception.sha256, hashlib.sha256(payload).hexdigest())
            self.assertEqual(evidence.read_bytes(), payload)


class CandidateDescriptorCloseNoRetryTests(unittest.TestCase):
    def test_failed_candidate_file_close_is_not_retried(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            recovery = root / "journal-recovery"
            recovery.mkdir(mode=0o700)
            evidence_name = "native_action_invocations-preserved.evidence"
            evidence = recovery / evidence_name
            payload = json.dumps(
                {"schema_version": 1, "revision": 0, "records": []},
                separators=(",", ":"),
            ).encode()
            evidence.write_bytes(payload)
            evidence.chmod(0o600)
            real_open = os.open
            real_close = os.close
            destination_fd = None
            close_attempts = 0

            def capture_destination_open(path, flags, *args, **kwargs):
                nonlocal destination_fd
                fd = real_open(path, flags, *args, **kwargs)
                if isinstance(path, str) and path.startswith(".native-action-invocation-candidate-"):
                    destination_fd = fd
                return fd

            def fail_after_closing_destination(fd):
                nonlocal close_attempts
                if destination_fd is not None and fd == destination_fd:
                    close_attempts += 1
                    real_close(fd)
                    raise OSError("injected ambiguous candidate descriptor close")
                return real_close(fd)

            with patch.object(journal_module.os, "open", side_effect=capture_destination_open):
                with patch.object(journal_module.os, "close", side_effect=fail_after_closing_destination):
                    with self.assertRaisesRegex(OSError, "ambiguous candidate descriptor close"):
                        create_journal_restore_candidate(root, evidence_name)

            self.assertEqual(close_attempts, 1)
            self.assertEqual(evidence.read_bytes(), payload)
            self.assertEqual(list(recovery.glob("*.candidate")), [])
            self.assertEqual(list(recovery.glob(".*.tmp")), [])


class CandidateCleanupErrorPrecedenceTests(unittest.TestCase):
    def test_directory_close_failure_does_not_mask_temporary_cleanup_error(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            recovery = root / "journal-recovery"
            recovery.mkdir(mode=0o700)
            evidence_name = "native_action_invocations-preserved.evidence"
            evidence = recovery / evidence_name
            payload = json.dumps(
                {"schema_version": 1, "revision": 0, "records": []},
                separators=(",", ":"),
            ).encode()
            evidence.write_bytes(payload)
            evidence.chmod(0o600)
            recovery_info = recovery.stat()
            real_close = os.close
            real_fsync = os.fsync
            real_unlink = os.unlink

            def fail_candidate_sync(fd):
                info = os.fstat(fd)
                if stat.S_ISREG(info.st_mode) and info.st_ino != evidence.stat().st_ino:
                    raise OSError("injected candidate file sync failure")
                return real_fsync(fd)

            def fail_temp_unlink(path, *args, **kwargs):
                if isinstance(path, str) and path.startswith(".native-action-invocation-candidate-"):
                    raise OSError("injected temporary cleanup failure")
                return real_unlink(path, *args, **kwargs)

            def close_directory_then_raise(fd):
                try:
                    info = os.fstat(fd)
                except OSError:
                    return real_close(fd)
                if (info.st_dev, info.st_ino) == (recovery_info.st_dev, recovery_info.st_ino):
                    real_close(fd)
                    raise OSError("injected recovery directory close failure")
                return real_close(fd)

            with patch.object(journal_module.os, "fsync", side_effect=fail_candidate_sync):
                with patch.object(journal_module.os, "unlink", side_effect=fail_temp_unlink):
                    with patch.object(journal_module.os, "close", side_effect=close_directory_then_raise):
                        with self.assertRaises(journal_module.JournalCandidateCleanupError) as raised:
                            create_journal_restore_candidate(root, evidence_name)

            self.assertTrue(raised.exception.filename.startswith(".native-action-invocation-candidate-"))
            self.assertEqual(raised.exception.operation_error, "OSError")
            self.assertEqual(raised.exception.cleanup_error, "OSError")
            self.assertTrue(any(recovery.glob(".*.tmp")))
            self.assertEqual(evidence.read_bytes(), payload)


class CandidateSourceReadErrorPrecedenceTests(unittest.TestCase):
    def test_source_descriptor_close_failure_does_not_mask_read_error(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            recovery = root / "journal-recovery"
            recovery.mkdir(mode=0o700)
            evidence_name = "native_action_invocations-preserved.evidence"
            evidence = recovery / evidence_name
            payload = json.dumps(
                {"schema_version": 1, "revision": 0, "records": []},
                separators=(",", ":"),
            ).encode()
            evidence.write_bytes(payload)
            evidence.chmod(0o600)
            real_open = os.open
            real_read = os.read
            real_close = os.close
            source_fd = None
            source_close_attempts = 0

            def capture_source_open(path, flags, *args, **kwargs):
                nonlocal source_fd
                fd = real_open(path, flags, *args, **kwargs)
                if path == evidence_name:
                    source_fd = fd
                return fd

            def fail_source_read(fd, size):
                if source_fd is not None and fd == source_fd:
                    raise OSError("injected preserved evidence read failure")
                return real_read(fd, size)

            def close_source_then_raise(fd):
                nonlocal source_close_attempts
                if source_fd is not None and fd == source_fd:
                    source_close_attempts += 1
                    real_close(fd)
                    raise OSError("injected source descriptor close failure")
                return real_close(fd)

            with patch.object(journal_module.os, "open", side_effect=capture_source_open):
                with patch.object(journal_module.os, "read", side_effect=fail_source_read):
                    with patch.object(journal_module.os, "close", side_effect=close_source_then_raise):
                        with self.assertRaisesRegex(OSError, "preserved evidence read failure"):
                            create_journal_restore_candidate(root, evidence_name)

            self.assertEqual(source_close_attempts, 1)
            self.assertEqual(evidence.read_bytes(), payload)
            self.assertEqual(list(recovery.glob("*.candidate")), [])
            self.assertEqual(list(recovery.glob(".*.tmp")), [])


class RestoreCandidateSourceReadErrorPrecedenceTests(unittest.TestCase):
    def test_candidate_close_failure_does_not_mask_restore_read_error(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            active, evidence, _ = JournalRestoreBackupBoundaryTests()._fixture(root)
            candidate = create_journal_restore_candidate(root, evidence["filename"])
            preview = journal_restore_preview(root, active, candidate["filename"])
            candidate_path = root / "journal-recovery" / candidate["filename"]
            candidate_before = candidate_path.read_bytes()
            real_open = os.open
            real_read = os.read
            real_close = os.close
            candidate_opens = 0
            restore_source_fd = None
            source_close_attempts = 0

            def capture_restore_candidate(path, flags, *args, **kwargs):
                nonlocal candidate_opens, restore_source_fd
                fd = real_open(path, flags, *args, **kwargs)
                if path == candidate["filename"]:
                    candidate_opens += 1
                    if candidate_opens == 2:
                        restore_source_fd = fd
                return fd

            def fail_restore_candidate_read(fd, size):
                if restore_source_fd is not None and fd == restore_source_fd:
                    raise OSError("injected restore candidate read failure")
                return real_read(fd, size)

            def close_restore_candidate_then_raise(fd):
                nonlocal source_close_attempts
                if restore_source_fd is not None and fd == restore_source_fd:
                    source_close_attempts += 1
                    real_close(fd)
                    raise OSError("injected restore candidate close failure")
                return real_close(fd)

            with patch.object(journal_module.os, "open", side_effect=capture_restore_candidate):
                with patch.object(journal_module.os, "read", side_effect=fail_restore_candidate_read):
                    with patch.object(journal_module.os, "close", side_effect=close_restore_candidate_then_raise):
                        with self.assertRaisesRegex(OSError, "restore candidate read failure"):
                            restore_journal_evidence(
                                root, active, candidate["filename"],
                                preview["sha256"], preview["active_sha256"],
                            )

            self.assertEqual(candidate_opens, 2)
            self.assertEqual(source_close_attempts, 1)
            self.assertEqual(active.read_text(), "corrupt original")
            self.assertEqual(candidate_path.read_bytes(), candidate_before)
            self.assertEqual(
                [p.name for p in root.iterdir() if p.name.startswith(".action-invocations-restore-")],
                [],
            )


class JournalRestorePreviewClosePrecedenceTests(unittest.TestCase):
    def test_active_preview_read_error_is_not_masked_by_close_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            active, evidence, _ = JournalRestoreBackupBoundaryTests()._fixture(root)
            candidate = create_journal_restore_candidate(root, evidence["filename"])
            real_open = os.open
            real_read = os.read
            real_close = os.close
            active_fd = None
            close_attempts = 0

            def capture_active_open(path, flags, *args, **kwargs):
                nonlocal active_fd
                fd = real_open(path, flags, *args, **kwargs)
                if Path(path) == active:
                    active_fd = fd
                return fd

            def fail_active_read(fd, size):
                if active_fd is not None and fd == active_fd:
                    raise OSError("injected active preview read failure")
                return real_read(fd, size)

            def close_active_then_raise(fd):
                nonlocal close_attempts
                if active_fd is not None and fd == active_fd:
                    close_attempts += 1
                    real_close(fd)
                    raise OSError("injected active preview close failure")
                return real_close(fd)

            with patch.object(journal_module.os, "open", side_effect=capture_active_open):
                with patch.object(journal_module.os, "read", side_effect=fail_active_read):
                    with patch.object(journal_module.os, "close", side_effect=close_active_then_raise):
                        with self.assertRaisesRegex(OSError, "active preview read failure"):
                            journal_restore_preview(root, active, candidate["filename"])

            self.assertEqual(close_attempts, 1)
            self.assertEqual(active.read_text(), "corrupt original")


class ActiveBackupSourceClosePrecedenceTests(unittest.TestCase):
    def test_backup_source_read_error_is_not_masked_by_close_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            active, _, _ = JournalRestoreBackupBoundaryTests()._fixture(root)
            active_bytes = active.read_bytes()
            expected_hash = hashlib.sha256(active_bytes).hexdigest()
            real_open = os.open
            real_read = os.read
            real_close = os.close
            source_fd = None
            close_attempts = 0

            def capture_active_open(path, flags, *args, **kwargs):
                nonlocal source_fd
                fd = real_open(path, flags, *args, **kwargs)
                if Path(path) == active:
                    source_fd = fd
                return fd

            def fail_active_read(fd, size):
                if source_fd is not None and fd == source_fd:
                    raise OSError("injected active backup read failure")
                return real_read(fd, size)

            def close_active_then_raise(fd):
                nonlocal close_attempts
                if source_fd is not None and fd == source_fd:
                    close_attempts += 1
                    real_close(fd)
                    raise OSError("injected active backup close failure")
                return real_close(fd)

            with patch.object(journal_module.os, "open", side_effect=capture_active_open):
                with patch.object(journal_module.os, "read", side_effect=fail_active_read):
                    with patch.object(journal_module.os, "close", side_effect=close_active_then_raise):
                        with self.assertRaisesRegex(OSError, "active backup read failure"):
                            journal_module._preserve_active_journal_snapshot(
                                active, root, expected_hash
                            )

            self.assertEqual(close_attempts, 1)
            self.assertEqual(active.read_bytes(), active_bytes)
            recovery = root / "journal-recovery"
            self.assertFalse(any(p.name.startswith("native_action_invocations-pre-restore-")
                                 for p in recovery.iterdir()))


class RestoreActiveConfirmationReadPrecedenceTests(unittest.TestCase):
    def test_active_read_error_is_not_masked_by_descriptor_close_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            active, evidence, _ = JournalRestoreBackupBoundaryTests()._fixture(root)
            candidate = create_journal_restore_candidate(root, evidence["filename"])
            preview = journal_restore_preview(root, active, candidate["filename"])
            active_before = active.read_bytes()
            real_open, real_read, real_close = os.open, os.read, os.close
            active_fd = None
            close_attempts = 0

            def capture_active(path, flags, *args, **kwargs):
                nonlocal active_fd
                fd = real_open(path, flags, *args, **kwargs)
                if Path(path) == active:
                    active_fd = fd
                return fd

            def fail_active_read(fd, size):
                if active_fd is not None and fd == active_fd:
                    raise OSError("injected active confirmation read failure")
                return real_read(fd, size)

            def close_active_then_raise(fd):
                nonlocal close_attempts
                if active_fd is not None and fd == active_fd:
                    close_attempts += 1
                    real_close(fd)
                    raise OSError("injected active confirmation close failure")
                return real_close(fd)

            with patch.object(journal_module.os, "open", side_effect=capture_active):
                with patch.object(journal_module.os, "read", side_effect=fail_active_read):
                    with patch.object(journal_module.os, "close", side_effect=close_active_then_raise):
                        with self.assertRaisesRegex(OSError, "active confirmation read failure"):
                            restore_journal_evidence(
                                root, active, candidate["filename"],
                                preview["sha256"], preview["active_sha256"],
                            )

            self.assertEqual(close_attempts, 1)
            self.assertEqual(active.read_bytes(), active_before)
            self.assertFalse(any(p.name.startswith(".action-invocations-restore-")
                                 for p in root.iterdir()))


class RestorePinnedActiveVerificationPrecedenceTests(unittest.TestCase):
    def test_pinned_read_error_is_not_masked_by_descriptor_close_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            active, evidence, _ = JournalRestoreBackupBoundaryTests()._fixture(root)
            candidate = create_journal_restore_candidate(root, evidence["filename"])
            preview = journal_restore_preview(root, active, candidate["filename"])
            active_before = active.read_bytes()
            real_open, real_read, real_close = os.open, os.read, os.close
            active_opens = 0
            pinned_fd = None
            close_attempts = 0

            def capture_active(path, flags, *args, **kwargs):
                nonlocal active_opens, pinned_fd
                fd = real_open(path, flags, *args, **kwargs)
                if Path(path) == active or path == active.name:
                    active_opens += 1
                    if active_opens == 2:
                        pinned_fd = fd
                return fd

            def fail_pinned_read(fd, size):
                if pinned_fd is not None and fd == pinned_fd:
                    raise OSError("injected pinned verification read failure")
                return real_read(fd, size)

            def close_pinned_then_raise(fd):
                nonlocal close_attempts
                if pinned_fd is not None and fd == pinned_fd:
                    close_attempts += 1
                    real_close(fd)
                    raise OSError("injected pinned verification close failure")
                return real_close(fd)

            with patch.object(journal_module.os, "open", side_effect=capture_active):
                with patch.object(journal_module.os, "read", side_effect=fail_pinned_read):
                    with patch.object(journal_module.os, "close", side_effect=close_pinned_then_raise):
                        with self.assertRaisesRegex(OSError, "pinned verification read failure"):
                            restore_journal_evidence(
                                root, active, candidate["filename"],
                                preview["sha256"], preview["active_sha256"],
                            )

            self.assertEqual(active_opens, 2)
            self.assertEqual(close_attempts, 1)
            self.assertEqual(active.read_bytes(), active_before)
            self.assertFalse(any(p.name.startswith(".action-invocations-restore-")
                                 for p in root.iterdir()))


class JournalEvidencePreviewClosePrecedenceTests(unittest.TestCase):
    def test_evidence_read_error_is_not_masked_by_descriptor_close_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            _, evidence, _ = JournalRestoreBackupBoundaryTests()._fixture(root)
            evidence_path = root / "journal-recovery" / evidence["filename"]
            evidence_before = evidence_path.read_bytes()
            real_open, real_read, real_close = os.open, os.read, os.close
            evidence_fd = None
            close_attempts = 0

            def capture_evidence_open(path, flags, *args, **kwargs):
                nonlocal evidence_fd
                fd = real_open(path, flags, *args, **kwargs)
                if path == evidence["filename"]:
                    evidence_fd = fd
                return fd

            def fail_evidence_read(fd, size):
                if evidence_fd is not None and fd == evidence_fd:
                    raise OSError("injected evidence preview read failure")
                return real_read(fd, size)

            def close_evidence_then_raise(fd):
                nonlocal close_attempts
                if evidence_fd is not None and fd == evidence_fd:
                    close_attempts += 1
                    real_close(fd)
                    raise OSError("injected evidence preview close failure")
                return real_close(fd)

            with patch.object(journal_module.os, "open", side_effect=capture_evidence_open):
                with patch.object(journal_module.os, "read", side_effect=fail_evidence_read):
                    with patch.object(journal_module.os, "close", side_effect=close_evidence_then_raise):
                        with self.assertRaisesRegex(OSError, "evidence preview read failure"):
                            journal_module.inspect_journal_evidence(root, evidence["filename"])

            self.assertEqual(close_attempts, 1)
            self.assertEqual(evidence_path.read_bytes(), evidence_before)


class JournalEvidenceDirectoryOpenPrecedenceTests(unittest.TestCase):
    def test_evidence_open_error_is_not_masked_by_directory_close_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            _, evidence, _ = JournalRestoreBackupBoundaryTests()._fixture(root)
            recovery = root / "journal-recovery"
            evidence_path = recovery / evidence["filename"]
            evidence_before = evidence_path.read_bytes()
            real_open, real_close = os.open, os.close
            directory_fd = None
            close_attempts = 0

            def fail_evidence_open(path, flags, *args, **kwargs):
                nonlocal directory_fd
                if Path(path) == recovery:
                    directory_fd = real_open(path, flags, *args, **kwargs)
                    return directory_fd
                if path == evidence["filename"]:
                    raise OSError("injected evidence preview open failure")
                return real_open(path, flags, *args, **kwargs)

            def close_directory_then_raise(fd):
                nonlocal close_attempts
                if directory_fd is not None and fd == directory_fd:
                    close_attempts += 1
                    real_close(fd)
                    raise OSError("injected evidence directory close failure")
                return real_close(fd)

            with patch.object(journal_module.os, "open", side_effect=fail_evidence_open):
                with patch.object(journal_module.os, "close", side_effect=close_directory_then_raise):
                    with self.assertRaisesRegex(OSError, "evidence preview open failure"):
                        journal_module.inspect_journal_evidence(root, evidence["filename"])

            self.assertEqual(close_attempts, 1)
            self.assertEqual(evidence_path.read_bytes(), evidence_before)


class JournalEvidenceDoubleCloseFailureTests(unittest.TestCase):
    def test_both_descriptor_close_failures_remain_in_exception_chain(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            _, evidence, _ = JournalRestoreBackupBoundaryTests()._fixture(root)
            recovery = root / "journal-recovery"
            real_open, real_close = os.open, os.close
            directory_fd = None
            evidence_fd = None
            close_attempts = {"directory": 0, "evidence": 0}

            def capture_descriptors(path, flags, *args, **kwargs):
                nonlocal directory_fd, evidence_fd
                fd = real_open(path, flags, *args, **kwargs)
                if Path(path) == recovery:
                    directory_fd = fd
                elif path == evidence["filename"]:
                    evidence_fd = fd
                return fd

            def close_then_raise(fd):
                if fd == directory_fd:
                    close_attempts["directory"] += 1
                    real_close(fd)
                    raise OSError("injected recovery directory close failure")
                if fd == evidence_fd:
                    close_attempts["evidence"] += 1
                    real_close(fd)
                    raise OSError("injected evidence descriptor close failure")
                return real_close(fd)

            with patch.object(journal_module.os, "open", side_effect=capture_descriptors):
                with patch.object(journal_module.os, "close", side_effect=close_then_raise):
                    with self.assertRaisesRegex(OSError, "recovery directory close failure") as raised:
                        journal_module.inspect_journal_evidence(root, evidence["filename"])

            self.assertEqual(close_attempts, {"directory": 1, "evidence": 1})
            self.assertIsNotNone(raised.exception.__cause__)
            self.assertRegex(str(raised.exception.__cause__), "evidence descriptor close failure")


class JournalReadStreamClosePrecedenceTests(unittest.TestCase):
    def test_json_parse_error_is_not_masked_by_stream_close_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "invocations.json"
            journal = ActionInvocationJournal(path)
            path.write_text("{", encoding="utf-8")
            if os.name == "posix":
                path.chmod(0o600)
            real_fdopen = os.fdopen
            close_attempts = []

            class CloseFailingStream:
                def __init__(self, stream):
                    self.stream = stream

                def read(self, *args, **kwargs):
                    return self.stream.read(*args, **kwargs)

                def fileno(self):
                    return self.stream.fileno()

                def close(self):
                    close_attempts.append(True)
                    self.stream.close()
                    raise OSError("injected journal stream close failure")

            def wrapped_fdopen(*args, **kwargs):
                return CloseFailingStream(real_fdopen(*args, **kwargs))

            with patch.object(journal_module.os, "fdopen", side_effect=wrapped_fdopen):
                with self.assertRaises(json.JSONDecodeError) as raised:
                    journal._read()

            self.assertEqual(len(close_attempts), 1)
            self.assertIsInstance(raised.exception.__cause__, OSError)
            self.assertRegex(str(raised.exception.__cause__), "stream close failure")


    def test_json_parse_error_is_not_masked_by_fatal_stream_close(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "invocations.json"
            journal = ActionInvocationJournal(path)
            path.write_text("{", encoding="utf-8")
            path.chmod(0o600)
            real_fdopen = os.fdopen

            class FatalCloseStream:
                def __init__(self, stream):
                    self.stream = stream

                def read(self, *args, **kwargs):
                    return self.stream.read(*args, **kwargs)

                def fileno(self):
                    return self.stream.fileno()

                def close(self):
                    self.stream.close()
                    raise SystemExit("fatal stream close failure")

            with patch.object(journal_module.os, "fdopen",
                              side_effect=lambda *a, **k: FatalCloseStream(real_fdopen(*a, **k))):
                with self.assertRaises(json.JSONDecodeError) as raised:
                    journal._read()
            self.assertIsInstance(raised.exception.__cause__, SystemExit)

class JournalRawDescriptorClosePrecedenceTests(unittest.TestCase):
    def test_fdopen_error_is_not_masked_by_fatal_raw_descriptor_close(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "invocations.json"
            journal = ActionInvocationJournal(path)
            path.write_text('{"schema_version":1,"revision":0,"records":[]}', encoding="utf-8")
            if os.name == "posix":
                path.chmod(0o600)
            real_open, real_close = os.open, os.close
            journal_fd = None

            def capture_open(target, flags, *args, **kwargs):
                nonlocal journal_fd
                fd = real_open(target, flags, *args, **kwargs)
                if Path(target) == path:
                    journal_fd = fd
                return fd

            def close_then_fail(fd):
                if fd == journal_fd:
                    real_close(fd)
                    raise SystemExit("fatal raw descriptor close failure")
                return real_close(fd)

            with patch.object(journal_module.os, "open", side_effect=capture_open):
                with patch.object(journal_module.os, "fdopen", side_effect=ValueError("primary fdopen failure")):
                    with patch.object(journal_module.os, "close", side_effect=close_then_fail):
                        with self.assertRaisesRegex(ValueError, "primary fdopen failure") as raised:
                            journal._read()
            self.assertIsInstance(raised.exception.__cause__, SystemExit)

    def test_fdopen_error_is_not_masked_by_raw_descriptor_close_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "invocations.json"
            journal = ActionInvocationJournal(path)
            path.write_text('{"schema_version":1,"revision":0,"records":[]}', encoding="utf-8")
            if os.name == "posix":
                path.chmod(0o600)
            real_open, real_close = os.open, os.close
            journal_fd = None
            close_attempts = []

            def capture_open(target, flags, *args, **kwargs):
                nonlocal journal_fd
                fd = real_open(target, flags, *args, **kwargs)
                if Path(target) == path:
                    journal_fd = fd
                return fd

            def close_then_raise(fd):
                if fd == journal_fd:
                    close_attempts.append(fd)
                    real_close(fd)
                    raise OSError("injected raw descriptor close failure")
                return real_close(fd)

            with patch.object(journal_module.os, "open", side_effect=capture_open):
                with patch.object(journal_module.os, "fdopen", side_effect=ValueError("injected fdopen failure")):
                    with patch.object(journal_module.os, "close", side_effect=close_then_raise):
                        with self.assertRaisesRegex(ValueError, "fdopen failure") as raised:
                            journal._read()

            self.assertEqual(len(close_attempts), 1)
            self.assertIsInstance(raised.exception.__cause__, OSError)
            self.assertRegex(str(raised.exception.__cause__), "raw descriptor close failure")


class JournalBoundedReadRaceTests(unittest.TestCase):
    def test_file_growth_during_read_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "invocations.json"
            journal = ActionInvocationJournal(path)
            path.write_text('{"schema_version":1,"revision":0,"records":[]}', encoding="utf-8")
            if os.name == "posix":
                path.chmod(0o600)
            real_fdopen = os.fdopen

            class GrowingStream:
                def __init__(self, stream):
                    self.stream = stream

                def read(self, size):
                    self.asserted_size = size
                    data = self.stream.read(size)
                    with path.open("ab") as target:
                        target.write(b" " * 8)
                    return data

                def fileno(self):
                    return self.stream.fileno()

                def close(self):
                    return self.stream.close()

            with patch.object(journal_module.os, "fdopen", side_effect=lambda *a, **k: GrowingStream(real_fdopen(*a, **k))):
                with self.assertRaisesRegex(ValueError, "changed while being read"):
                    journal._read()

    def test_same_size_content_change_during_read_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "invocations.json"
            journal = ActionInvocationJournal(path)
            original = b'{"schema_version":1,"revision":0,"records":[]}'
            path.write_bytes(original)
            if os.name == "posix":
                path.chmod(0o600)
            initial_mtime_ns = path.stat().st_mtime_ns
            real_fdopen = os.fdopen

            class RewritingStream:
                def __init__(self, stream):
                    self.stream = stream

                def read(self, size):
                    data = self.stream.read(size)
                    replacement = b'{"schema_version":1,"revision":1,"records":[]}'
                    self.asserted_same_size = len(replacement) == len(original)
                    with path.open("r+b") as target:
                        target.write(replacement)
                        target.flush()
                        os.fsync(target.fileno())
                    # Force a deterministic metadata change even on filesystems
                    # whose timestamp resolution is coarser than this test's run.
                    os.utime(path, ns=(initial_mtime_ns, initial_mtime_ns + 2_000_000_000))
                    return data

                def fileno(self):
                    return self.stream.fileno()

                def close(self):
                    return self.stream.close()

            with patch.object(journal_module.os, "fdopen", side_effect=lambda *a, **k: RewritingStream(real_fdopen(*a, **k))):
                with self.assertRaisesRegex(ValueError, "changed while being read"):
                    journal._read()

    def test_read_is_limited_to_max_bytes_plus_one(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "invocations.json"
            journal = ActionInvocationJournal(path)
            path.write_text('{"schema_version":1,"revision":0,"records":[]}', encoding="utf-8")
            if os.name == "posix":
                path.chmod(0o600)
            real_fdopen = os.fdopen
            requested = []

            class RecordingStream:
                def __init__(self, stream):
                    self.stream = stream

                def read(self, size):
                    requested.append(size)
                    return self.stream.read(size)

                def fileno(self):
                    return self.stream.fileno()

                def close(self):
                    return self.stream.close()

            with patch.object(journal_module.os, "fdopen", side_effect=lambda *a, **k: RecordingStream(real_fdopen(*a, **k))):
                self.assertEqual(journal._read()["records"], [])

            self.assertEqual(requested, [journal_module.MAX_BYTES + 1])


class JournalWriteRawDescriptorCleanupTests(unittest.TestCase):
    def _exercise_setup_failure(self, failure_patch):
        with tempfile.TemporaryDirectory() as directory:
            journal = ActionInvocationJournal(Path(directory) / "invocations.json")
            real_mkstemp = tempfile.mkstemp
            real_close = os.close
            captured = []
            close_attempts = []

            def capture_mkstemp(*args, **kwargs):
                fd, name = real_mkstemp(*args, **kwargs)
                captured.append((fd, name))
                return fd, name

            def tracked_close(fd):
                if captured and fd == captured[0][0]:
                    close_attempts.append(fd)
                return real_close(fd)

            with patch.object(journal_module.tempfile, "mkstemp", side_effect=capture_mkstemp):
                with patch.object(journal_module.os, "close", side_effect=tracked_close):
                    with failure_patch:
                        with self.assertRaises(OSError):
                            journal._write(journal_module.ActionInvocationJournal._empty())

            self.assertEqual(len(captured), 1)
            self.assertEqual(close_attempts, [captured[0][0]])
            self.assertFalse(Path(captured[0][1]).exists())
            with self.assertRaises(OSError):
                os.fstat(captured[0][0])

    def test_fchmod_error_is_not_masked_by_fatal_raw_descriptor_close(self):
        real_close = os.close
        calls = {"count": 0}

        def close_then_fail(fd):
            calls["count"] += 1
            real_close(fd)
            if calls["count"] == 1:
                raise SystemExit("secondary raw descriptor close failure")

        with tempfile.TemporaryDirectory() as directory:
            journal = ActionInvocationJournal(Path(directory) / "invocations.json")
            with patch.object(journal_module.os, "fchmod", side_effect=OSError("primary fchmod failure")), \
                 patch.object(journal_module.os, "close", side_effect=close_then_fail):
                with self.assertRaisesRegex(OSError, "primary fchmod failure"):
                    journal._write(journal._empty())

    def test_fchmod_failure_closes_raw_temp_descriptor(self):
        self._exercise_setup_failure(
            patch.object(journal_module.os, "fchmod", side_effect=OSError("injected fchmod failure"))
        )

    def test_fdopen_failure_closes_raw_temp_descriptor(self):
        self._exercise_setup_failure(
            patch.object(journal_module.os, "fdopen", side_effect=OSError("injected fdopen failure"))
        )


class JournalWriteStreamClosePrecedenceTests(unittest.TestCase):
    def test_write_error_is_not_masked_by_fatal_temporary_cleanup_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            journal = ActionInvocationJournal(Path(directory) / "invocations.json")
            with patch.object(journal_module.os, "fdopen", side_effect=OSError("primary journal write setup failure")), \
                 patch.object(journal_module.os, "unlink", side_effect=SystemExit("secondary temp cleanup failure")):
                with self.assertRaisesRegex(OSError, "primary journal write setup failure"):
                    journal._write(journal._empty())

    def test_write_error_is_not_masked_by_stream_close_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "invocations.json"
            journal = ActionInvocationJournal(target)
            real_fdopen = os.fdopen
            streams = []

            class FailingStream:
                def __init__(self, stream):
                    self.stream = stream

                def write(self, data):
                    raise OSError("injected journal write failure")

                def flush(self):
                    return self.stream.flush()

                def fileno(self):
                    return self.stream.fileno()

                def close(self):
                    self.stream.close()
                    raise OSError("injected journal stream close failure")

            def wrapped_fdopen(*args, **kwargs):
                stream = FailingStream(real_fdopen(*args, **kwargs))
                streams.append(stream)
                return stream

            with patch.object(journal_module.os, "fdopen", side_effect=wrapped_fdopen):
                with self.assertRaisesRegex(OSError, "journal write failure") as raised:
                    journal._write(journal_module.ActionInvocationJournal._empty())

            self.assertEqual(len(streams), 1)
            self.assertIsInstance(raised.exception.__cause__, OSError)
            self.assertRegex(str(raised.exception.__cause__), "stream close failure")
            self.assertFalse(target.exists())
            self.assertFalse(any(p.name.startswith(".action-invocations-") for p in Path(directory).iterdir()))


class JournalDirectorySyncClosePrecedenceTests(unittest.TestCase):
    def test_directory_fsync_error_is_not_masked_by_directory_close_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "invocations.json"
            journal = ActionInvocationJournal(target)
            real_open, real_fsync, real_close = os.open, os.fsync, os.close
            directory_fd = None
            close_attempts = []

            def capture_directory_open(path, flags, *args, **kwargs):
                nonlocal directory_fd
                fd = real_open(path, flags, *args, **kwargs)
                if Path(path) == Path(directory):
                    directory_fd = fd
                return fd

            def fail_directory_fsync(fd):
                if directory_fd is not None and fd == directory_fd:
                    raise OSError("injected directory fsync failure")
                return real_fsync(fd)

            def close_directory_then_raise(fd):
                if directory_fd is not None and fd == directory_fd:
                    close_attempts.append(fd)
                    real_close(fd)
                    raise OSError("injected directory close failure")
                return real_close(fd)

            with patch.object(journal_module.os, "open", side_effect=capture_directory_open):
                with patch.object(journal_module.os, "fsync", side_effect=fail_directory_fsync):
                    with patch.object(journal_module.os, "close", side_effect=close_directory_then_raise):
                        with self.assertRaisesRegex(OSError, "directory fsync failure") as raised:
                            journal._write(journal_module.ActionInvocationJournal._empty())

            self.assertEqual(len(close_attempts), 1)
            self.assertIsInstance(raised.exception.__cause__, OSError)
            self.assertRegex(str(raised.exception.__cause__), "directory close failure")
            # Replacement already happened: the new journal is visible even
            # though directory-entry durability could not be confirmed.
            self.assertTrue(target.exists())
            self.assertFalse(any(p.name.startswith(".action-invocations-") for p in Path(directory).iterdir()))


def test_journal_restore_waits_for_shared_journal_lock(tmp_path, monkeypatch):
    import threading
    import time
    import action_invocation_journal as journal_module

    active_path = tmp_path / "native_action_invocations.json"
    first = journal_module.ActionInvocationJournal(active_path)
    second = journal_module.ActionInvocationJournal(active_path)
    entered = threading.Event()
    release = threading.Event()
    restored = threading.Event()

    def fake_restore(*args, **kwargs):
        entered.set()
        return {"restored": True}

    monkeypatch.setattr(journal_module, "_restore_journal_evidence_unlocked", fake_restore)

    def hold_lock():
        with first._guard():
            release.set()
            time.sleep(0.15)

    holder = threading.Thread(target=hold_lock)
    holder.start()
    assert release.wait(2)

    def restore():
        result = journal_module.restore_journal_evidence(
            tmp_path, active_path, "candidate.candidate", "a" * 64, "b" * 64
        )
        assert result == {"restored": True}
        restored.set()

    worker = threading.Thread(target=restore)
    worker.start()
    assert not entered.wait(0.05)
    holder.join(2)
    worker.join(2)
    assert entered.is_set()
    assert restored.is_set()


class InterruptedInvocationOpaqueReviewTests(unittest.TestCase):
    def _journal_with_interrupted(self, root):
        path = Path(root) / "native_action_invocations.json"
        document = {
            "schema_version": 1,
            "revision": 7,
            "records": [
                {"job_id": "private-job-123", "action_id": "welcome-action",
                 "queue_id": "default", "status": "interrupted",
                 "created_at": "2026-12-26T10:00:00Z",
                 "updated_at": "2026-12-26T10:01:00Z"},
                {"job_id": "private-job-456", "action_id": "shoutout-action",
                 "queue_id": "priority", "status": "interrupted",
                 "created_at": "2026-12-26T10:02:00Z",
                 "updated_at": "2026-12-26T10:03:00Z"},
            ],
        }
        path.write_text(json.dumps(document), encoding="utf-8")
        if os.name == "posix":
            path.chmod(0o600)
        return ActionInvocationJournal(path), path

    def test_review_uses_opaque_references_and_acknowledgement_is_durable_idempotent(self):
        with tempfile.TemporaryDirectory() as directory:
            journal, path = self._journal_with_interrupted(directory)
            before = journal.interrupted_review_snapshot()
            self.assertEqual(len(before["records"]), 2)
            serialized = json.dumps(before)
            self.assertNotIn("private-job-123", serialized)
            self.assertNotIn("private-job-456", serialized)
            references = [item["reference"] for item in before["records"]]
            self.assertTrue(all(len(value) == 64 for value in references))
            self.assertEqual(len(set(references)), 2)

            first = journal.acknowledge_interrupted_references([references[0]])
            self.assertTrue(first["state_changed"])
            self.assertFalse(first["replayed"])
            self.assertEqual(first["revision"], 8)
            second = journal.acknowledge_interrupted_references([references[0]])
            self.assertFalse(second["state_changed"])
            self.assertEqual(second["revision"], 8)

            reopened = ActionInvocationJournal(path)
            after = reopened.interrupted_review_snapshot()
            acknowledged = [item for item in after["records"] if item["acknowledged"]]
            self.assertEqual(len(acknowledged), 1)
            raw = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual({item["status"] for item in raw["records"]}, {"interrupted"})
            self.assertEqual(raw["revision"], 8)

    def test_rejects_unknown_malformed_duplicate_and_non_interrupted_references(self):
        with tempfile.TemporaryDirectory() as directory:
            journal, _ = self._journal_with_interrupted(directory)
            reference = journal.interrupted_review_snapshot()["records"][0]["reference"]
            for values in (["bad"], [reference, reference], ["0" * 64], []):
                with self.subTest(values=values):
                    with self.assertRaises(ValueError):
                        journal.acknowledge_interrupted_references(values)
            self.assertEqual(journal.snapshot()["revision"], 7)

    def test_persistence_failure_does_not_report_acknowledgement_or_replay(self):
        with tempfile.TemporaryDirectory() as directory:
            journal, path = self._journal_with_interrupted(directory)
            reference = journal.interrupted_review_snapshot()["records"][0]["reference"]
            with patch.object(journal, "_write", side_effect=OSError("simulated disk failure")):
                with self.assertRaises(OSError):
                    journal.acknowledge_interrupted_references([reference])
            raw = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(raw["revision"], 7)
            self.assertNotIn("acknowledged_at", raw["records"][0])
            self.assertEqual({item["status"] for item in raw["records"]}, {"interrupted"})

    def test_record_fails_closed_when_revision_is_exhausted(self):
        with tempfile.TemporaryDirectory() as directory:
            journal, path = self._journal_with_interrupted(directory)
            raw = json.loads(path.read_text(encoding="utf-8"))
            raw["revision"] = 2**63 - 1
            before = json.loads(json.dumps(raw))
            path.write_text(json.dumps(raw), encoding="utf-8")
            if os.name == "posix":
                path.chmod(0o600)
            journal = ActionInvocationJournal(path)
            with self.assertRaises(OSError):
                journal.record("new-job", "new-action", "default", "pending")
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), before)

    def test_recovery_fails_closed_when_revision_is_exhausted(self):
        with tempfile.TemporaryDirectory() as directory:
            journal, path = self._journal_with_interrupted(directory)
            raw = json.loads(path.read_text(encoding="utf-8"))
            raw["records"][0]["status"] = "pending"
            raw["revision"] = 2**63 - 1
            before = json.loads(json.dumps(raw))
            path.write_text(json.dumps(raw), encoding="utf-8")
            if os.name == "posix":
                path.chmod(0o600)
            # Construction performs startup recovery; revision exhaustion
            # must fail closed during that single initialization pass.
            with self.assertRaises(OSError):
                ActionInvocationJournal(path)
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), before)

    def test_job_id_acknowledgement_revision_exhaustion_fails_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            journal, path = self._journal_with_interrupted(directory)
            raw = json.loads(path.read_text(encoding="utf-8"))
            raw["revision"] = 2**63 - 1
            path.write_text(json.dumps(raw), encoding="utf-8")
            if os.name == "posix":
                path.chmod(0o600)
            journal = ActionInvocationJournal(path)
            with self.assertRaises(OSError):
                journal.acknowledge_interrupted(["private-job-123"])
            after = json.loads(path.read_text(encoding="utf-8"))
            self.assertNotIn("acknowledged_at", after["records"][0])
            self.assertEqual(after["revision"], 2**63 - 1)

    def test_job_id_acknowledgement_preserves_timestamp_order_when_clock_moves_backwards(self):
        with tempfile.TemporaryDirectory() as directory:
            journal, path = self._journal_with_interrupted(directory)
            raw = json.loads(path.read_text(encoding="utf-8"))
            raw["records"][0]["updated_at"] = "2099-01-01T00:00:00Z"
            path.write_text(json.dumps(raw), encoding="utf-8")
            if os.name == "posix":
                path.chmod(0o600)
            journal = ActionInvocationJournal(path)
            with patch("action_invocation_journal._now", return_value="2026-01-01T00:00:00Z"):
                journal.acknowledge_interrupted(["private-job-123"])
            reviewed = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(reviewed["records"][0]["acknowledged_at"], "2099-01-01T00:00:00Z")

    def test_revision_exhaustion_fails_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            journal, path = self._journal_with_interrupted(directory)
            raw = json.loads(path.read_text(encoding="utf-8"))
            raw["revision"] = 2**63 - 1
            path.write_text(json.dumps(raw), encoding="utf-8")
            if os.name == "posix":
                path.chmod(0o600)
            journal = ActionInvocationJournal(path)
            reference = journal.interrupted_review_snapshot()["records"][0]["reference"]
            with self.assertRaises(OSError):
                journal.acknowledge_interrupted_references([reference])
            after = json.loads(path.read_text(encoding="utf-8"))
            self.assertNotIn("acknowledged_at", after["records"][0])


    def test_acknowledgement_preserves_timestamp_order_when_clock_moves_backwards(self):
        with tempfile.TemporaryDirectory() as directory:
            journal, path = self._journal_with_interrupted(directory)
            raw = json.loads(path.read_text(encoding="utf-8"))
            raw["records"][0]["updated_at"] = "2099-01-01T00:00:00Z"
            path.write_text(json.dumps(raw), encoding="utf-8")
            if os.name == "posix":
                path.chmod(0o600)
            journal = ActionInvocationJournal(path)
            reference = next(item["reference"] for item in journal.interrupted_review_snapshot()["records"]
                             if item["action_id"] == "welcome-action")
            journal.acknowledge_interrupted_references([reference])
            reopened = ActionInvocationJournal(path)
            reviewed = next(item for item in reopened.interrupted_review_snapshot()["records"]
                            if item["action_id"] == "welcome-action")
            self.assertTrue(reviewed["acknowledged"])
            self.assertEqual(reviewed["acknowledged_at"], "2099-01-01T00:00:00Z")


    def test_review_paginates_all_retained_interrupted_records_and_validates_bounds(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "native_action_invocations.json"
            records = []
            for index in range(125):
                stamp = f"2026-12-26T10:{index // 60:02d}:{index % 60:02d}Z"
                records.append({
                    "job_id": f"interrupted-{index:03d}", "action_id": f"action-{index:03d}",
                    "queue_id": "default", "status": "interrupted",
                    "created_at": stamp, "updated_at": stamp,
                })
            path.write_text(json.dumps({"schema_version": 1, "revision": 3, "records": records}),
                            encoding="utf-8")
            if os.name == "posix":
                path.chmod(0o600)
            journal = ActionInvocationJournal(path)
            first = journal.interrupted_review_snapshot(page=1, page_size=50)
            second = journal.interrupted_review_snapshot(page=2, page_size=50)
            third = journal.interrupted_review_snapshot(page=3, page_size=50)
            self.assertEqual([len(first["records"]), len(second["records"]), len(third["records"])],
                             [50, 50, 25])
            self.assertEqual(first["total"], 125)
            self.assertTrue(first["has_more"])
            self.assertTrue(second["has_more"])
            self.assertFalse(third["has_more"])
            references = [item["reference"] for page in (first, second, third) for item in page["records"]]
            self.assertEqual(len(references), len(set(references)))
            self.assertEqual(len(references), 125)
            for page, page_size in ((0, 50), (True, 50), (1, 0), (1, 101), (1, True)):
                with self.assertRaises(ValueError):
                    journal.interrupted_review_snapshot(page=page, page_size=page_size)


    def test_cursor_is_invalidated_when_newer_records_arrive_during_browsing(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "native_action_invocations.json"
            records = []
            for index in range(5):
                stamp = f"2026-12-26T10:00:0{index}Z"
                records.append({
                    "job_id": f"cursor-job-{index}", "action_id": f"cursor-action-{index}",
                    "queue_id": "default", "status": "interrupted",
                    "created_at": stamp, "updated_at": stamp,
                })
            path.write_text(json.dumps({"schema_version": 1, "revision": 1, "records": records}),
                            encoding="utf-8")
            if os.name == "posix":
                path.chmod(0o600)
            journal = ActionInvocationJournal(path)
            first = journal.interrupted_review_snapshot(page_size=2)
            first_refs = {item["reference"] for item in first["records"]}
            self.assertTrue(first["has_more"])
            self.assertIsInstance(first["next_cursor"], str)
            self.assertEqual(first["next_cursor"].count("|"), 2)
            self.assertTrue(first["next_cursor"].startswith("1|"))

            doc = journal._read()
            doc["revision"] += 1
            doc["records"].append({
                "job_id": "arrived-after-page-one", "action_id": "new-arrival",
                "queue_id": "default", "status": "interrupted",
                "created_at": "2026-12-26T11:00:00Z",
                "updated_at": "2026-12-26T11:00:00Z",
            })
            journal._write(doc)

            with self.assertRaisesRegex(ValueError, "changed while browsing"):
                journal.interrupted_review_snapshot(page_size=2, cursor=first["next_cursor"])

            with self.assertRaises(ValueError):
                journal.interrupted_review_snapshot(cursor="invalid")


    def test_cursor_pages_remain_disjoint_without_journal_mutations(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "native_action_invocations.json"
            records = []
            for index in range(5):
                stamp = f"2026-12-26T10:00:0{index}Z"
                records.append({
                    "job_id": f"stable-cursor-{index}", "action_id": f"stable-action-{index}",
                    "queue_id": "default", "status": "interrupted",
                    "created_at": stamp, "updated_at": stamp,
                })
            path.write_text(json.dumps({"schema_version": 1, "revision": 9, "records": records}),
                            encoding="utf-8")
            if os.name == "posix":
                path.chmod(0o600)
            journal = ActionInvocationJournal(path)
            first = journal.interrupted_review_snapshot(page_size=2)
            second = journal.interrupted_review_snapshot(page_size=2, cursor=first["next_cursor"])
            third = journal.interrupted_review_snapshot(page_size=2, cursor=second["next_cursor"])
            refs = [item["reference"] for page in (first, second, third) for item in page["records"]]
            self.assertEqual(len(refs), 5)
            self.assertEqual(len(set(refs)), 5)
            self.assertFalse(third["has_more"])
